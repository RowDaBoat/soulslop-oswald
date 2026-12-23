/**
 * RENDER API FOR EFFECTS. Everything vfx (or anybody else who draws something) needs from the render module.
 *
 * HOW A FRAME IS DRAWN
 *   souls:  opaque + alpha-tested  ->  ambient occlusion, reflections, moonlight shaft and fog are mixed in  ->  YOUR TRANSPARENTS
 *           ->  temporal anti-aliasing  ->  bloom  ->  colour grade  ->  screen
 *   retro:  opaque  ->  YOUR TRANSPARENTS  (both at about 240 lines, `retroSize` has the exact number)  ->  dither to 15 bit  ->  nearest upscale
 *   Transparent = `material.transparent === true`. Set `depthWrite = false`. Fog and the light shaft are already in the picture below you.
 *
 * COLOUR AND BLOOM
 *   Write linear HDR radiance to the normal colour output (`colorNode` of a Basic/Sprite material). 1 = white paper in torch light,
 *   2..6 = glowing, 8..40 = white-hot core. Additive, normal and premultiplied blending all work. No clamping before bloom.
 *   Transparents: whatever is brighter than about 1 blooms by itself. Their second colour target `bloom` changes that (`fxMaterial({ bloom })` in vfx/core/blend.ts): 2 pushes it, 0 keeps it out.
 *   Opaque things: put the glow in `material.emissiveNode`. Only emissive blooms there, a bright lit surface does not.
 *   Fast small things (sparks, ribbons) are drawn before temporal AA. They mark themselves through their alpha/brightness, so they do not ghost.
 *
 * SOFT PARTICLES AND DECALS
 *   material.opacityNode = myAlpha.mul( softFade( 0.4 ) )      fades out within 0.4 m of the opaque surface behind
 *   const p = sceneWorldPosition                               world position of the opaque surface behind this fragment: floor decals, shockwave rings
 *   `sceneViewZ` is the raw view-space Z (negative metres) of that surface. All three are only valid in transparent materials, in both looks.
 *
 * NOISE
 *   `frameNoise( seed )` is 0..1 screen noise that changes every frame in a way the temporal filter averages out. Use it to offset the steps of a ray march:
 *   with a constant offset or a hash of the world position the steps show up as stripes. In retro it stands still.
 *
 * RIGHT IN FRONT OF THE LENS
 *   Torches, bars, weapons and characters melt away in a fine dither when the camera of the game comes too close (a wall pushes it there), so that the fight stays visible.
 *   `material.maskNode = lensGap( 0.8, 1.7, frameNoise() )` does the same for your things: gone at 0.8 m, whole at 1.7 m. In retro use `bayer4` as the noise. Staged shots do not melt.
 *
 * WHO SEES WHAT
 *   soulsOnly( mesh ) / retroOnly( mesh ): the object is only drawn in that look. You do not have to flip `visible` in setStyle (you may).
 *   Everything else is drawn in both. Objects created later than `render.precompile()` hitch once: create pools up front, hide with scale 0 or count 0.
 *
 * ORDER
 *   Transparents are sorted by `renderOrder`, then back to front. Use ORDER.decal < mist < smoke < glow < trail < spark < marker.
 *
 * LIGHTS
 *   `vfxLights.sword | mace | flash | magic` are unshadowed point lights that reach the arena, the characters and the retro materials. Move them in
 *   world space (they sit at the scene root), set `color`, `intensity` (candela, like the torches: 40 is a wall torch) and `distance` (range).
 *   Never add your own THREE.PointLight: the materials here use fixed light sets and would not see it.
 *
 * SCREEN
 *   `ripples.value[i].set( u, v, radius, strength )`, i = 0..3, bends the picture along a ring (u,v in 0..1, v down; radius in screen heights; strength 0 = off,
 *   0.02 = strong). Souls and retro.
 *   `render.fx = { damage, lowHealth, death, heal, focus }`, 0..1 each: full-screen feedback for gameplay and ui.
 *   `dissolve.oswald.value` / `dissolve.knight.value`: 0 = whole, 1 = burnt away. Works in both looks and in the shadows.
 *   `glow.blue | gold | red | fire .value`: brightness of the emissive parts of sword, mace, eyes and flames (material extra `glow`), 1 = as authored.
 */
import * as THREE from 'three/webgpu';
import {
  Fn, cameraWorldMatrix, floor, int, ivec2, modelViewProjection, mod, positionView, screenCoordinate, screenSize, texture, uniform, uniformArray, vec2, vec4,
} from 'three/tsl';

export { frameNoise, lensGap } from './view';

/* ------------------------------------------------------------------ layers */

/** three.js layers. Cameras of the souls pass see `both` + `souls`, of the retro pass `both` + `retro`. */
export const LAYER = { both: 0, souls: 1, retro: 2 } as const;

const setLayer = (o: THREE.Object3D, l: number) => { o.traverse(c => c.layers.set(l)); };
/** The object and everything below it is only drawn in the souls look. */
export function soulsOnly<T extends THREE.Object3D>(o: T): T {
  setLayer(o, LAYER.souls);
  return o;
}
/** The object and everything below it is only drawn in the retro look. */
export function retroOnly<T extends THREE.Object3D>(o: T): T {
  setLayer(o, LAYER.retro);
  return o;
}

/** `renderOrder` bands for transparents. */
export const ORDER = { decal: 10, mist: 20, smoke: 30, glow: 40, trail: 45, spark: 50, marker: 60 } as const;

/* ------------------------------------------------------------- scene depth */

const farTexel = new THREE.DataTexture(new Float32Array([-1000]), 1, 1, THREE.RedFormat, THREE.FloatType);
farTexel.needsUpdate = true;
/** @internal the active pipeline points this at the view-space Z of its opaque pass */
export const sceneDepthTexture = texture(farTexel);

/** View-space Z (negative metres) of the opaque scene behind the current fragment. */
export const sceneViewZ: any = (sceneDepthTexture as any).load(ivec2(screenCoordinate.xy)).r;

/** 0 where the fragment touches the opaque scene, 1 when it is `distance` metres or more in front of it. */
export const softFade = (distance: number | any): any =>
  (positionView.z as any).sub(sceneViewZ).div(distance).saturate();

/** World position of the opaque surface behind the current fragment. */
export const sceneWorldPosition: any = cameraWorldMatrix.mul(vec4((positionView as any).mul(sceneViewZ.div(positionView.z)), 1)).xyz;

/* ------------------------------------------------------------------ lights */

const mk = (name: string, color: number, range: number) => {
  const l = new THREE.PointLight(color, 0, range, 2);
  l.name = 'vfx_' + name;
  return l;
};
/** Effect lights, seen by the arena, both characters and the retro materials. Position in world space. */
export const vfxLights = {
  sword: mk('sword', 0x9fd4ff, 5),
  mace: mk('mace', 0xffb63a, 8),
  flash: mk('flash', 0xffd9a0, 13),
  magic: mk('magic', 0xffc24a, 7),
};

/* ------------------------------------------------------------------ screen */

const rippleValues = [0, 1, 2, 3].map(() => new THREE.Vector4(0.5, 0.5, 0, 0));
/** Rings that bend the picture: 4 x vec4( u, v, radius, strength ). Write to `ripples.value[i]`. */
export const ripples = { value: rippleValues, node: uniformArray(rippleValues, 'vec4') };

/** Bends a screen uv along the active ripples. @internal used by the final pass of both looks */
export const rippleUv = (st: any): any => {
  const aspect = vec2(screenSize.x.div(screenSize.y), 1);
  let r: any = st;
  for (let i = 0; i < 4; i++) {
    const p: any = (ripples.node as any).element(int(i));
    const d: any = st.sub(p.xy).mul(aspect).toConst();
    const l: any = d.length().max(1e-4).toConst();
    const ring: any = l.sub(p.z).div(0.035);
    r = r.add(d.div(l).mul(p.w).mul(ring.mul(ring).negate().exp()).div(aspect));
  }
  return r;
};

/** Brightness of the emissive parts with the material extra `glow`, 1 = as authored. Pulse them freely (0..4). */
export const glow = { blue: uniform(1), gold: uniform(1), red: uniform(1), fire: uniform(1) };
/** 0 = whole, 1 = burnt away. Both looks and the shadows. */
export const dissolve = { oswald: uniform(0), knight: uniform(0) };

/* ------------------------------------------------------------------- retro */

/** size of the current retro picture in its own big pixels */
export const retroSize = uniform(new THREE.Vector2(426, 240));

/** Ordered 4x4 Bayer threshold (0..1) of the current pixel. */
export const bayer4: any = Fn(() => {
  const p: any = mod(floor(screenCoordinate.xy), 4) as any;
  const b2 = (v: any): any => {
    const m: any = mod(v, 2);
    return m.x.mul(2).add(m.y.mul(3)).sub(m.x.mul(m.y).mul(4));
  };
  return b2(p).mul(4).add(b2(floor(p.div(2)))).add(0.5).div(16);
})();

/** Clip-space position rounded to whole retro pixels: the vertex wobble of the retro models */
export const snappedClip: any = Fn(() => {
  const p: any = (modelViewProjection as any).toVar(), half = (retroSize as any).mul(.5);
  // points behind the near plane keep their place, otherwise clipped triangles explode
  const q = p.xy.div(p.w).mul(half).round().div(half).mul(p.w);
  return p.w.greaterThan(0.05).select(vec4(q, p.zw), p);
})();
