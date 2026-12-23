/** The souls look, pass by pass:
 *  shadows > opaque (light, normals, ambient, motion) > half depth > AO, air, reflections (half size) > combine > transparents > TAA > bloom > grade */
import * as THREE from 'three/webgpu';
import { fxaa } from 'three/addons/tsl/display/FXAANode.js';
import { smaa } from 'three/addons/tsl/display/SMAANode.js';
import { LAYER, sceneDepthTexture } from './api';
import { makeRT, Pass, Profiler, texel } from './gpu';
import { lum, octDecode, octEncode } from './materials/souls';
import { AO, halfTexel } from './passes/ao';
import { Bloom } from './passes/bloom';
import { gradeNode } from './passes/grade';
import { SSR } from './passes/ssr';
import { TAA } from './passes/taa';
import { Volume } from './passes/volume';
import { rig } from './rig';
import {
  Fn, If, dot, emissive, float, floor, fract, ivec2, max, mix, mrt, normalView, normalize, output, outputStruct, property, renderGroup, roughness, screenUV, smoothstep, texture, textureLoad,
  uniform, vec2, vec4, velocity,
} from './tsl';
import { beginView, dropHistory, endView, noiseFrame, unjittered, view, viewPos, viewZOf } from './view';

export type AAMode = 'taa' | 'smaa' | 'fxaa' | 'none';
export type Quality = 'high' | 'medium' | 'low';
/** what the levels of quality differ in, besides the size of the picture and of the textures. `ssrSteps` 0 = wet stone mirrors only the picture of the empty room */
const QUALITY: Record<Quality, { aoSlices: number; aoSteps: number; volumeSteps: number; ssrSteps: number; fireShadows: number }> = {
  high: { aoSlices: 2, aoSteps: 5, volumeSteps: 22, ssrSteps: 30, fireShadows: 2 },
  medium: { aoSlices: 2, aoSteps: 3, volumeSteps: 14, ssrSteps: 20, fireShadows: 1 },
  low: { aoSlices: 1, aoSteps: 4, volumeSteps: 9, ssrSteps: 0, fireShadows: 0 },
};
const uni = (v: any): any => uniform(v).setGroup(renderGroup);

/** what transparents write next to their colour: glow source, and how much the temporal filter should trust the present */
const transparentMRT = mrt({
  bloom: Fn((_: any, b: any) => {
    const o: any = output, m: any = max(max(o.r, o.g), o.b), add = b.material.blending === THREE.AdditiveBlending;
    return vec4(o.rgb.mul(smoothstep(.7, 2.2, m)), add ? o.a.mul(m.mul(2.5).clamp(0, 1)) : o.a);
  })(),
});
transparentMRT.setBlendMode('bloom', new THREE.BlendMode(THREE.MaterialBlending));

/** Depth of a pixel. Hair-thin cracks between the stones show the void behind the room: they take the depth of the wall around them, so that haze lies over them as well. A crack has
 *  wall on both sides, the edge of the floor towards an open side of the room has not. */
const depthAt = (depth: THREE.Texture, at: any): any => Fn(() => {
  const p: any = at.toVar(), d: any = textureLoad(depth, p).r.toVar();
  If(d.greaterThanEqual(1), () => {
    const wall: any = float(0).toVar(), last: any = ivec2(view.size).sub(1), near = (x: number, y: number): any => textureLoad(depth, p.add(ivec2(x, y)).clamp(ivec2(0), last)).r;
    for (const [x, y] of [[2, 0], [0, 2], [6, 3], [-6, 3]]) {
      const a: any = near(x, y).toVar(), b: any = near(-x, -y).toVar();
      wall.assign(max(wall, max(a, b).lessThan(1).select(max(a, b), float(0))));
    }
    d.assign(wall.greaterThan(0).select(wall, d));
  });
  return d;
})();

const MONO = { format: THREE.RedFormat, type: THREE.FloatType, linear: false } as const;

export class SoulsPipeline {
  /** opaque pass: colour + share that glows, normal + roughness + wish to mirror, ambient light, motion */
  private readonly solid = makeRT('output', { count: 4, depth: true, linear: false });
  private readonly depth = new THREE.DepthTexture(4, 4);
  /** the picture everything comes together in, and what glows in it */
  private readonly scene = makeRT('output', { count: 2, depth: true });
  /** view depth in full and in half size */
  private readonly z = makeRT('view z', MONO); private readonly halfZ = makeRT('half z', MONO);
  private readonly solidMRT: any;
  private readonly halfPass: Pass; private readonly zPass: Pass; private readonly combine: Pass;
  readonly ao: AO; readonly air: Volume; readonly ssr: SSR; readonly taa: TAA; readonly bloom: Bloom;
  /** input of the grade, last pass to the screen */
  private readonly src: any; private readonly last: THREE.RenderPipeline;
  /** graded picture for the edge filters that work on it (fxaa, smaa) */
  private readonly graded: THREE.RenderTarget | null = null; private readonly gradePass: Pass | null = null;

  /** how strongly the occlusion also darkens direct light: contact shadows for the fires without a shadow map */
  readonly aoDirect = uni(.42);
  readonly ssrOn = uni(1);
  private w = 4; private h = 4;

  constructor(private readonly r: THREE.WebGPURenderer, readonly aa: AAMode, private readonly prof: Profiler) {
    const [color, gbuf, ambient, motion] = this.solid.textures, glow = this.scene.textures[1];
    gbuf.name = 'gbuf';
    ambient.name = 'ambient';
    motion.name = 'velocity';
    motion.format = THREE.RGFormat;
    glow.name = 'bloom';
    this.depth.type = THREE.FloatType;
    this.depth.name = 'depth';
    this.solid.depthTexture = this.depth;
    this.scene.depthTexture = this.depth; // owned and sized by the opaque target
    // plain three.js materials that nobody adopted still get sensible values
    this.solidMRT = mrt({
      output: vec4(output.rgb, lum(emissive).div(lum(output.rgb).max(1e-3)).clamp(0, .99)),
      gbuf: vec4(octEncode(normalView), max(roughness, .05), 0), ambient: vec4(0), velocity,
    });
    for (const t of ['output', 'gbuf', 'ambient', 'velocity']) this.solidMRT.setClearColor(t, 0x000000, 0);

    const half = this.halfZ.texture;
    this.halfPass = new Pass('half z', vec4(viewZOf(depthAt(this.depth, halfTexel)), 0, 0, 1));
    this.zPass = new Pass('view z', vec4(viewZOf(depthAt(this.depth, texel)), 0, 0, 1));
    this.ao = new AO(half, gbuf);
    this.air = new Volume(half);
    this.ssr = new SSR(half, gbuf);
    this.combine = new Pass('combine', this.combineNode(color, gbuf, ambient, half));
    this.taa = new TAA(this.scene.texture, this.z.texture, motion, glow);
    this.bloom = new Bloom(glow);

    this.src = texture(aa === 'taa' ? this.taa.texture : this.scene.texture);
    const picture = gradeNode(this.src, texture(this.bloom.texture));
    if (aa === 'fxaa' || aa === 'smaa') {
      this.graded = makeRT('graded', { type: THREE.UnsignedByteType });
      this.gradePass = new Pass('grade', picture);
      const t = texture(this.graded.texture);
      this.last = new THREE.RenderPipeline(r, aa === 'fxaa' ? fxaa(t) : smaa(t));
    } else this.last = new THREE.RenderPipeline(r, picture);
    this.last.outputColorTransform = false;
  }

  /** puts light, occlusion, reflections and air together. The half-size pictures are enlarged along the edges of the depth. */
  private combineNode(color: THREE.Texture, gbuf: THREE.Texture, ambientTex: THREE.Texture, halfZ: THREE.Texture): any {
    const glowOut: any = property('vec4', 'combineGlow'); // second target, filled along the way
    const main: any = Fn(() => {
      const z: any = textureLoad(this.z.texture, texel).r.toVar(), o: any = textureLoad(color, texel).toVar(), g: any = textureLoad(gbuf, texel).toVar(), a: any = textureLoad(ambientTex, texel).toVar();
      const last: any = ivec2(view.size.mul(.5)).sub(1), f: any = vec2(texel).add(.5).mul(.5).sub(.5).toVar(), i0: any = ivec2(floor(f)).toVar(), fr: any = fract(f).toVar(), tol: any = z.negate().mul(.012).add(.004).toVar();
      const ws: any = float(1e-5).toVar(), ao: any = float(1e-5).toVar(), air: any = vec4(0, 0, 0, 1e-5).toVar(), mirror: any = vec4(0).toVar();
      for (const [x, y] of [[0, 0], [1, 0], [0, 1], [1, 1]]) {
        const p: any = i0.add(ivec2(x, y)).clamp(ivec2(0), last).toVar(), b: any = (x ? fr.x : fr.x.oneMinus()).mul(y ? fr.y : fr.y.oneMinus()).add(.002);
        const w: any = b.div(textureLoad(halfZ, p).r.sub(z).abs().div(tol).add(.05).pow(1.5)).toVar();
        ws.addAssign(w);
        ao.addAssign(textureLoad(this.ao.rt.texture, p).r.mul(w));
        air.addAssign(textureLoad(this.air.rt.texture, p).mul(w));
        mirror.addAssign(textureLoad(this.ssr.tmp.texture, p).mul(w));
      }
      ao.divAssign(ws);
      air.divAssign(ws);
      mirror.divAssign(ws);
      mirror.mulAssign(this.ssrOn);

      const N: any = octDecode(g.xy), V: any = normalize(viewPos(screenUV, z).negate()), NoV: any = dot(N, V).clamp(0, 1), alpha: any = g.z.mul(g.z);
      const shine: any = NoV.add(ao).pow(alpha.mul(-16).sub(1).exp2()).sub(1).add(ao).clamp(0, 1).toVar(); // occlusion of what is mirrored
      const direct: any = o.rgb.mul(mix(mix(float(1), ao, this.aoDirect), float(1), o.a));
      const ambient: any = a.rgb.mul(mix(ao, shine, a.a)).mul(float(1).sub(a.a.mul(mirror.a))); // a real reflection replaces the one from the room's picture
      const c: any = direct.add(ambient).add(mirror.rgb.mul(mix(shine, 1, .5))).mul(air.a).add(air.rgb);
      const peak: any = max(max(o.r, o.g), o.b), glow: any = o.rgb.mul(o.a).add(o.rgb.mul(smoothstep(5, 30, peak).mul(.16))).mul(air.a);
      glowOut.assign(vec4(glow.min(500), 0));
      return vec4(c.min(500), 1);
    })();
    return outputStruct(main, glowOut);
  }

  /** numbers only, no other shaders: can change at any moment */
  setQuality(quality: Quality): void {
    const q = QUALITY[quality];
    this.ao.slices.value = q.aoSlices;
    this.ao.steps.value = q.aoSteps;
    this.air.steps.value = q.volumeSteps;
    this.ssr.steps.value = q.ssrSteps;
    this.ssrOn.value = q.ssrSteps ? 1 : 0;
    rig.fireShadows = q.fireShadows;
  }
  /** w, h: size of the scene. ow, oh: size of the finished picture */
  resize(w: number, h: number, ow: number, oh: number): void {
    this.w = w;
    this.h = h;
    for (const t of [this.solid, this.scene, this.z]) t.setSize(w, h);
    this.halfZ.setSize(w >> 1, h >> 1);
    this.ao.resize(w >> 1, h >> 1);
    this.air.resize(w >> 1, h >> 1);
    this.ssr.resize(w >> 1, h >> 1);
    this.bloom.resize(w, h);
    if (this.aa === 'taa') this.taa.resize(ow, oh);
    this.graded?.setSize(ow, oh);
  }
  get size(): [number, number] { return [this.w, this.h]; }
  /** forgets the last frames, after a cut or a swap of the look */
  reset(): void {
    this.taa.reset();
    dropHistory();
  }
  setBackground(hex: number): void { this.solidMRT.setClearColor('output', new THREE.Color(hex), 0); }

  private solidOn(): void {
    const r = this.r;
    r.setMRT(this.solidMRT);
    r.setRenderTarget(this.solid);
    r.transparent = false;
    r.autoClear = true;
  }
  private transparentOn(): void {
    const r = this.r;
    r.setMRT(transparentMRT as any);
    r.setRenderTarget(this.scene);
    r.opaque = false;
    r.autoClear = false;
    sceneDepthTexture.value = this.z.texture;
  }
  private off(clear: boolean): void {
    const r = this.r;
    r.setMRT(null);
    r.setRenderTarget(null);
    r.opaque = r.transparent = true;
    r.autoClear = clear;
  }

  render(scene: THREE.Scene, cam: THREE.PerspectiveCamera, frame: number): void {
    const r = this.r, P = this.prof, temporal = this.aa === 'taa';
    const background = scene.background, layers = cam.layers.mask, auto = scene.matrixWorldAutoUpdate, clear = r.autoClear;
    scene.matrixWorldAutoUpdate = false; // the stack has done that
    scene.background = null;
    noiseFrame.value = temporal ? frame % 64 : 0;
    P.section('shadows', () => rig.renderShadows(r, scene));

    beginView(cam, this.w, this.h, frame, temporal);
    velocity.setProjectionMatrix(unjittered);
    cam.layers.set(LAYER.both);
    cam.layers.enable(LAYER.souls);
    P.section('opaque', () => { this.solidOn(); r.render(scene, cam); this.off(clear); });
    P.section('depth', () => { this.halfPass.render(r, this.halfZ); this.zPass.render(r, this.z); });
    P.section('ao', () => this.ao.render(r));
    P.section('air', () => this.air.render(r));
    if (this.ssrOn.value) P.section('ssr', () => this.ssr.render(r, temporal ? this.taa.texture : this.scene.texture));
    P.section('combine', () => {
      r.autoClearDepth = false; // the opaque depth stays for the transparents
      this.combine.render(r, this.scene);
      r.autoClearDepth = true;
    });
    P.section('transparent', () => { this.transparentOn(); r.render(scene, cam); this.off(clear); });
    velocity.setProjectionMatrix(null as any);
    endView(cam);

    if (temporal) {
      P.section('taa', () => this.taa.render(r));
      this.src.value = this.taa.texture;
    }
    P.section('bloom', () => this.bloom.render(r, temporal));
    P.section('grade', () => {
      this.gradePass?.render(r, this.graded);
      r.setRenderTarget(null);
      this.last.render();
    });
    scene.background = background;
    cam.layers.mask = layers;
    scene.matrixWorldAutoUpdate = auto;
    r.autoClear = clear;
  }
}
