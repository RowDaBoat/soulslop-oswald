/** Every light of the game in one place: torches, effect lights, moon, night sky, shadow maps. Both looks read the same uniforms. */
import * as THREE from 'three/webgpu';
import type { ArenaData, Frame, IArena } from '../core/types';
import { vfxLights } from './api';
import { LightGrid } from './lightgrid';
import { float, ivec2, length, max, mix, renderGroup, select, smoothstep, texture, textureLoad, uniform, uniformArray, vec2, vec4 } from './tsl';

export const MAX_TORCH = 16, FIRE_SLOTS = 2;
/** layer that only shadow cameras look at */
const CASTER_LAYER = 3;

const vectors = (n: number) => Array.from({ length: n }, () => new THREE.Vector4());
const arr = (v: THREE.Vector4[]): any => uniformArray(v, 'vec4').setGroup(renderGroup);
const uni = (v: any, t?: string): any => uniform(v, t).setGroup(renderGroup);

/* ------------------------------------------------------------ shadow maps */

/** clip space to texture space */
const TO_UV = new THREE.Matrix4().set(.5, 0, 0, .5, 0, -.5, 0, .5, 0, 0, 1, 0, 0, 0, 0, 1);

/** A shadow map that is drawn exactly once per frame, before everything else. */
export class ShadowView {
  readonly rt: THREE.RenderTarget;
  readonly depth: THREE.DepthTexture;
  readonly matrix = uni(new THREE.Matrix4());
  /** texture node for `.compare()` */
  readonly cmp: any;

  constructor(readonly cam: THREE.OrthographicCamera | THREE.PerspectiveCamera, readonly size: number, name: string) {
    const d = this.depth = new THREE.DepthTexture(size, size);
    d.name = name;
    d.compareFunction = THREE.LessEqualCompare;
    d.minFilter = d.magFilter = THREE.LinearFilter;
    d.type = THREE.UnsignedIntType;
    this.rt = new THREE.RenderTarget(size, size, { count: 0, depthBuffer: true, samples: 0, depthTexture: d } as any);
    cam.layers.set(CASTER_LAYER);
    this.cmp = texture(d);
  }

  place(pos: THREE.Vector3, target: THREE.Vector3): void {
    this.cam.position.copy(pos);
    this.cam.lookAt(target);
    this.cam.updateMatrixWorld(true);
  }

  render(r: THREE.WebGPURenderer, scene: THREE.Scene): void {
    const c = this.cam;
    if ((c as any).coordinateSystem !== r.coordinateSystem) { (c as any).coordinateSystem = r.coordinateSystem; c.updateProjectionMatrix(); }
    this.matrix.value.multiplyMatrices(TO_UV, c.projectionMatrix).multiply(c.matrixWorldInverse);
    const target = r.getRenderTarget(), mrt = r.getMRT(), clear = r.autoClear, background = scene.background, auto = scene.matrixWorldAutoUpdate;
    scene.background = null; scene.matrixWorldAutoUpdate = false;
    r.setMRT(null); r.setRenderTarget(this.rt); r.autoClear = true;
    r.render(scene, c);
    scene.background = background; scene.matrixWorldAutoUpdate = auto;
    r.setRenderTarget(target); r.setMRT(mrt); r.autoClear = clear;
  }

  /** light-space uv and depth of a world position */
  coord(p: any): any {
    const c: any = this.matrix.mul(vec4(p, 1)).toVar();
    return c.xyz.div(c.w);
  }
}

const GOLDEN = 2.399963229728653;
export interface SoftShadow {
  taps: number;
  /** samples that look for the caster, 0 = fixed radius `minR` */
  blockers: number;
  /** filter radius in map widths */
  minR: any; maxR: any;
  /** map widths of blur per unit of depth between caster and surface */
  spread: any;
  bias: any; noise: any;
}
/** Soft shadow with contact hardening: sharp where the caster touches the surface, wide far away. 1 = lit. */
export const softShadow = (v: ShadowView, uvz: any, o: SoftShadow): any => {
  const p: any = uvz.toVar(), z: any = p.z.sub(o.bias).toVar(), turn: any = o.noise.mul(Math.PI * 2).toVar();
  const spiral = (i: number, n: number, radius: any): any => {
    const a: any = turn.add(i * GOLDEN);
    return p.xy.add(vec2(a.cos(), a.sin()).mul(float(radius).mul(Math.sqrt((i + .5) / n))));
  };
  let radius: any = float(o.minR);
  if (o.blockers > 0) {
    let sum: any = float(0), n: any = float(0);
    for (let i = 0; i < o.blockers; i++) {
      const d: any = textureLoad(v.depth, ivec2(spiral(i, o.blockers, o.maxR).clamp(0, .9999).mul(v.size))).r.toVar(), hit: any = d.lessThan(z).select(float(1), float(0));
      sum = sum.add(d.mul(hit));
      n = n.add(hit);
    }
    const found: any = n.toVar(), mean: any = sum.div(max(found, 1));
    radius = found.greaterThan(.5).select(z.sub(mean).mul(o.spread).clamp(o.minR, o.maxR), float(o.minR)).toVar();
  }
  let lit: any = float(0);
  for (let i = 0; i < o.taps; i++) lit = lit.add(v.cmp.sample(spiral(i, o.taps, radius)).compare(z));
  const inside = p.x.greaterThan(0).and(p.x.lessThan(1)).and(p.y.greaterThan(0)).and(p.y.lessThan(1)).and(p.z.greaterThan(0)).and(p.z.lessThan(1));
  return select(inside, lit.div(o.taps), float(1));
};

/* ------------------------------------------------------------------ lights */

/** smooth 1D noise in 0..1 */
const wave = (x: number, seed: number): number => {
  const i = Math.floor(x), f = x - i, u = f * f * (3 - 2 * f), h = (k: number) => { const v = Math.sin((k + seed * 57.3) * 127.1) * 43758.5453; return v - Math.floor(v); };
  return h(i) * (1 - u) + h(i + 1) * u;
};

export class Rig {
  /** torches: position + range; colour * candela * flicker + radius of the flame */
  readonly tPos = vectors(MAX_TORCH); readonly tCol = vectors(MAX_TORCH);
  readonly torchPos = arr(this.tPos); readonly torchCol = arr(this.tCol); readonly torchCount = uni(0, 'int');
  /** 1, or less for a torch on a side of the room that is not drawn because the lens stands behind it. Its light on the stones stays, the fire itself is not there */
  private readonly shown = new Array<number>(MAX_TORCH).fill(1); readonly torchShown: any = uniformArray(this.shown, 'float').setGroup(renderGroup);
  /** the same torches summed up on a grid, for everything that does not need each one by itself */
  readonly grid = new LightGrid(); private gridBase = 1;
  /** the four lights of vfx, same layout */
  readonly ePos = vectors(4); readonly eCol = vectors(4);
  readonly fxPos = arr(this.ePos); readonly fxCol = arr(this.eCol);

  /** unit vector towards the moon, and its irradiance */
  readonly moonDir = uni(new THREE.Vector3(.2, 1, -.25).normalize()); readonly moonCol = uni(new THREE.Vector3());
  /** the moon is the lead actor of this room: how much brighter than in arena.json it shines */
  moonGain = 5.2;
  readonly moon: ShadowView;
  /** 1 inside the beam, 1 / gain where the sky reaches other places (rubble in the breach, stairs behind the gate): they stay as dim as arena.json says */
  private readonly beamUv = uni(new THREE.Vector4(.5, .5, .2, .2)); private readonly rest = uni(1 / this.moonGain);
  /** outline of the hole in the vault, seen from the moon */
  readonly cookieTex: any; readonly cookieMatrix = uni(new THREE.Matrix4());
  /** lit area in the frame of the moon camera, metres: box around it, middle, and radii of the ellipse that fits it best */
  readonly beam = { minX: -2.6, maxX: 2.6, minY: -2.6, maxY: 2.6, x: 0, y: 0, rx: 2.2, ry: 2.2 };
  /** the night sky seen through the hole: where the hole is, and its radiant intensity straight down */
  readonly skyPos = uni(new THREE.Vector3(0, 11, 0)); readonly skyCol = uni(new THREE.Vector3(.50, .68, 1).multiplyScalar(74));

  /** shadow maps of the fires nearest to the fight */
  readonly fire: ShadowView[]; readonly fireIndex: any[]; readonly fireWeight: any[]; fireShadows = FIRE_SLOTS;
  private readonly slot: { torch: number; w: number; stays: boolean }[];

  /** brightness of each flicker group, vfx may read it */
  readonly flicker: number[] = [1, 1, 1, 1, 1, 1, 1, 1];
  /** no flicker, for measurements and the studio of the viewer */
  steady = false;
  readonly torches: ArenaData['torches'] = [];
  /** the figures that throw shadows, their meshes and what these wear while a shadow map is drawn */
  readonly casterRoots: THREE.Object3D[] = [];
  private readonly casters: { mesh: THREE.Mesh; shadow: THREE.Mesh['material']; worn: THREE.Mesh['material'] }[] = [];
  private readonly base: { col: THREE.Vector3; aim: THREE.Vector3 }[] = [];
  private readonly focus = new THREE.Vector3(0, 1, 0); private readonly tmp = new THREE.Vector3(); private t = 0;

  constructor() {
    // three has one set of lights per scene and takes a view with other lights for a reason to build every material again: all cameras see the same ones
    for (const l of Object.values(vfxLights)) l.layers.enable(CASTER_LAYER);
    this.moon = new ShadowView(new THREE.OrthographicCamera(-3, 3, 3, -3, .5, 24), 2048, 'moon shadow');
    this.fire = Array.from({ length: FIRE_SLOTS }, (_, i) => new ShadowView(new THREE.PerspectiveCamera(112, 1, .35, 16), 1024, 'fire shadow ' + i));
    this.fireIndex = this.fire.map(() => uni(-1, 'int'));
    this.fireWeight = this.fire.map(() => uni(0));
    this.slot = this.fire.map(() => ({ torch: -1, w: 0, stays: false }));
    // until the real hole is captured: a round one with a soft rim, 12 m picture
    const n = 128, d = new Uint8Array(n * n);
    for (let y = 0; y < n; y++) for (let x = 0; x < n; x++) {
      const r = Math.hypot((x + .5) / n - .5, (y + .5) / n - .5) * 12, s = Math.min(1, Math.max(0, (2.35 - r) / .3));
      d[y * n + x] = 255 * s * s * (3 - 2 * s);
    }
    const c = new THREE.DataTexture(d, n, n, THREE.RedFormat);
    c.magFilter = c.minFilter = THREE.LinearFilter;
    c.needsUpdate = true;
    this.cookieTex = texture(c);
    this.setMoon({ pos: [3.5, 16, -4], target: [0, 0, .5], color: [.55, .68, 1], intensity: 3.2 });
  }

  setMoon(m: ArenaData['moon']): void {
    const p = new THREE.Vector3(...m.pos), t = new THREE.Vector3(...m.target);
    this.moonDir.value.copy(p).sub(t).normalize();
    this.moonCol.value.set(...m.color).multiplyScalar(m.intensity * this.moonGain);
    this.rest.value = 1 / this.moonGain;
    this.moon.place(p, t);
    this.fitCookie(6);
  }
  private cookieHalf = 6;
  /** `half` = half the width of the cookie picture in metres, centred on the axis of the moon camera */
  fitCookie(half: number): void {
    this.cookieHalf = half;
    const p = new THREE.OrthographicCamera(-half, half, half, -half, .5, 40);
    p.coordinateSystem = THREE.WebGPUCoordinateSystem;
    p.updateProjectionMatrix();
    this.cookieMatrix.value.multiplyMatrices(TO_UV, p.projectionMatrix).multiply(this.moon.cam.matrixWorldInverse);
  }
  /** shrinks the moon's shadow map to the lit area: fixed in the world, so it never shimmers. Call after changing `beam` */
  fitShadow(margin = .35): void {
    const c = this.moon.cam as THREE.OrthographicCamera, b = this.beam;
    c.left = b.minX - margin; c.right = b.maxX + margin; c.bottom = b.minY - margin; c.top = b.maxY + margin;
    c.near = .5; c.far = 26;
    c.updateProjectionMatrix();
    const k = 1 / (2 * this.cookieHalf);
    this.beamUv.value.set(.5 + b.x * k, .5 - b.y * k, b.rx * k, b.ry * k);
  }
  /** how much of the moon's extra brightness a world position gets */
  moonBoost(p: any): any {
    const c: any = this.cookieMatrix.mul(vec4(p, 1)).xy.sub(this.beamUv.xy).div(this.beamUv.zw);
    return mix(float(1), this.rest, smoothstep(1.3, 1.9, length(c)));
  }

  /** art direction of the fires: they reach less far than in arena.json, so that they stay islands in a cold room, and burn a little redder */
  readonly fireLook = { reach: .72, gain: 1.1, green: .75, blue: .58 };

  setTorches(defs: ArenaData['torches']): void {
    const k = this.fireLook, n = Math.min(MAX_TORCH, defs.length);
    const list = defs.map(t => ({ ...t, range: t.range * k.reach, intensity: t.intensity * k.gain, color: [t.color[0], t.color[1] * k.green, t.color[2] * k.blue] as [number, number, number] }));
    this.torches.length = this.base.length = 0;
    this.torches.push(...list.slice(0, n));
    this.torchCount.value = n;
    for (let i = 0; i < n; i++) {
      const t = list[i], [x, y, z] = t.pos, col = new THREE.Vector3(...t.color).multiplyScalar(t.intensity);
      this.tPos[i].set(x, y, z, t.range);
      this.tCol[i].set(col.x, col.y, col.z, t.kind === 'candle' ? .03 : t.kind === 'brazier' ? .2 : .13);
      this.base.push({ col, aim: new THREE.Vector3(x * .1, .9, z * .1) });
    }
    this.gridBase = Math.max(1e-3, this.base.reduce((a, b) => a + b.col.x, 0));
    this.grid.build(this.torches);
  }

  /** moves the brightness of the flames, reads the effect lights, picks the fires that cast shadows. dt is game time. */
  update(f: Frame, arena?: IArena): void {
    this.t += f.dt;
    const t = this.t;
    for (let g = 0; g < this.flicker.length; g++) this.flicker[g] = this.steady ? 1 : .78 + .24 * wave(t * 1.7, g) + .16 * wave(t * 5.1, g + 9) + .12 * wave(t * 13, g + 23) - .04;
    const all = (this.grid.color.value as THREE.Vector3).set(0, 0, 0);
    for (let i = 0; i < this.torches.length; i++) {
      const k = this.flicker[this.torches[i].group & 7], b = this.base[i].col, c = this.tCol[i];
      c.x = b.x * k; c.y = b.y * k * (.94 + .06 * k); c.z = b.z * k * k; // a dimmer flame is a redder flame
      this.shown[i] = 1 - (arena?.darkAt?.(this.tPos[i].x, this.tPos[i].z) ?? 0);
      all.x += c.x; all.y += c.y; all.z += c.z;
    }
    all.divideScalar(this.gridBase);
    this.effect(0, vfxLights.sword); this.effect(1, vfxLights.mace); this.effect(2, vfxLights.flash); this.effect(3, vfxLights.magic);
    this.pickFires(f.realDt || 1 / 60);
  }
  private effect(i: number, l: THREE.PointLight): void {
    l.updateWorldMatrix(true, false);
    const e = l.matrixWorld.elements, k = l.visible ? l.intensity : 0;
    this.ePos[i].set(e[12], e[13], e[14], l.distance || 12);
    this.eCol[i].set(l.color.r * k, l.color.g * k, l.color.b * k, .06);
  }

  /** light of torch i in the middle of the fight */
  private score(i: number): number {
    const p = this.tPos[i], F = this.focus, d2 = (p.x - F.x) ** 2 + (p.y - 1) ** 2 + (p.z - F.z) ** 2;
    return this.base[i].col.x / Math.max(d2, 4) * Math.max(0, 1 - d2 / (p.w * p.w));
  }
  /** a slot stays with its fire until others are clearly stronger, then fades over */
  private pickFires(dt: number): void {
    const n = this.torches.length, F = this.focus, C = this.casterRoots;
    if (!n) return;
    if (C.length) {
      F.set(0, 0, 0);
      for (let i = 0; i < C.length; i++) { const e = C[i].matrixWorld.elements; F.x += e[12] / C.length; F.z += e[14] / C.length; }
    }
    // the strongest fires of this place get the shadow maps, those that have one already are preferred
    let chosen = 0;
    for (let k = 0; k < this.fireShadows; k++) {
      let best = -1, top = 0;
      for (let i = 0; i < n; i++) {
        if (chosen & (1 << i)) continue;
        const v = this.score(i) * (this.slot.some(x => x.torch === i) ? 1.35 : 1);
        if (v > top) { top = v; best = i; }
      }
      if (best >= 0) chosen |= 1 << best;
    }
    for (const slot of this.slot) if (slot.torch >= 0 && chosen & (1 << slot.torch)) { slot.w = Math.min(1, slot.w + dt * 2.5); chosen &= ~(1 << slot.torch); slot.stays = true; } else slot.stays = false;
    for (let s = 0; s < this.fire.length; s++) {
      const slot = this.slot[s];
      if (!slot.stays && (slot.w -= dt * 2.5) <= 0) {
        slot.w = 0;
        slot.torch = chosen ? 31 - Math.clz32(chosen) : -1;
        if (slot.torch >= 0) {
          chosen &= ~(1 << slot.torch);
          const p = this.tPos[slot.torch];
          this.fire[s].place(this.tmp.set(p.x, p.y, p.z), this.base[slot.torch].aim);
        }
      }
      this.fireIndex[s].value = slot.torch;
      this.fireWeight[s].value = slot.w * slot.w * (3 - 2 * slot.w);
    }
  }
  /** jump to the final state without fades, for the first picture and for tests */
  settle(): void { for (let k = 0; k < 4; k++) this.pickFires(10); }

  addCaster(mesh: THREE.Mesh, shadow: THREE.Mesh['material']): void {
    mesh.layers.enable(CASTER_LAYER);
    this.casters.push({ mesh, shadow, worn: shadow });
  }
  /** draws all maps, also those that have no fire at the moment: for the frames that warm everything up */
  warming = false;
  renderShadows(r: THREE.WebGPURenderer, scene: THREE.Scene): void {
    for (const c of this.casters) { c.worn = c.mesh.material; c.mesh.material = c.shadow; }
    this.moon.render(r, scene);
    for (let s = 0; s < this.fire.length; s++) if (this.warming || this.slot[s].torch >= 0 && this.slot[s].w > 0) this.fire[s].render(r, scene);
    for (const c of this.casters) c.mesh.material = c.worn;
  }

  /** what the hole in the vault lets through at a world position, 0..1. Right for everything below the vault. */
  cookie(p: any): any {
    const c: any = this.cookieMatrix.mul(vec4(p, 1)).xyz.toVar(), inside = c.x.greaterThan(0).and(c.x.lessThan(1)).and(c.y.greaterThan(0)).and(c.y.lessThan(1));
    return select(inside, this.cookieTex.sample(c.xy).level(0).r, float(0));
  }
}
export const rig = new Rig();
