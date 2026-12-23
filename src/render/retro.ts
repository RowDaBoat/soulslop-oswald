/**
 * The retro look: about 240 lines, 15-bit colour with an ordered pattern, enlarged in exact whole steps, seen on a good arcade tube.
 * Solid things are drawn at three times that size first. Of every 3 x 3 samples the one nearest to their mean survives, so thin joints and edges stay
 * crisp but stop crawling. Transparents are then drawn at the final pixel size, sprite texels and screen pixels match.
 */
import * as THREE from 'three/webgpu';
import type { Frame } from '../core/types';
import { LAYER, ORDER, retroOnly, retroSize, rippleUv, sceneDepthTexture } from './api';
import { makeRT, Pass, quadUV, texel, type Profiler } from './gpu';
import { aura, blobs, nudge, pal, SAMPLES as SS } from './materials/retro';
import { beamHere } from './materials/retro.kit';
import { lum } from './materials/souls';
import { fxU } from './passes/grade';
import { rig } from './rig';
import {
  Fn, If, cameraPosition, distance, dot, float, floor, fract, ivec2, length, max, mix, mod, normalWorldGeometry, normalize, positionWorld, property, renderGroup, sRGBTransferEOTF, sRGBTransferOETF,
  screenCoordinate, screenUV, sin, smoothstep, texture, textureLoad, uniform, vec2, vec3, vec4,
} from './tsl';
import { noiseFrame, view, viewZOf } from './view';

const uni = (v: any, t?: string): any => uniform(v, t).setGroup(renderGroup);
export class RetroPipeline {
  private readonly big = makeRT('output', { depth: true, linear: false }); private readonly bigDepth = new THREE.DepthTexture(4, 4);
  private readonly small = makeRT('output', { depth: true, linear: false }); private readonly depth = new THREE.DepthTexture(4, 4);
  /** for the effects: how far away the picture is at this pixel, and whether it is a fighter */ private readonly vz = makeRT('view z', { format: THREE.RGFormat, type: THREE.FloatType, linear: false });
  private readonly haloA = makeRT('halo a'); private readonly haloB = makeRT('halo b');
  private readonly pick: Pass; private readonly zPass: Pass; private readonly blurX: Pass; private readonly blurY: Pass; private readonly out: THREE.RenderPipeline;
  /** screen pixels per console pixel, and how much of the last one is cut off at the right and lower edge */
  private readonly zoom = uni(6); private readonly crop = new THREE.Vector2(1, 1);
  /** strength of the tube, 0..1 */
  readonly crt = uni(1);
  private readonly m = new THREE.Matrix4(); private readonly P = new THREE.Matrix4(); private readonly PI = new THREE.Matrix4(); private readonly v = new THREE.Vector3(); private readonly clear = new THREE.Color(); private readonly black = new THREE.Color();
  private shaft: THREE.Object3D | null = null;
  private readonly feet: { bone: THREE.Object3D; r: number }[] = []; private readonly sprites: { root: THREE.Object3D; shift: THREE.Vector2; x: number; y: number }[] = []; private casters = 0;

  constructor(private readonly r: THREE.WebGPURenderer, private readonly prof: Profiler) {
    this.bigDepth.type = this.depth.type = THREE.FloatType;
    this.big.depthTexture = this.bigDepth;
    this.small.depthTexture = this.depth;

    // 3 x 3 to 1: keep the sample that is closest to the average, with its depth. three evaluates the depth first, so the choice is made there
    const picked: any = property('vec3', 'pickedColor'), figure: any = property('float', 'pickedFigure');
    const choose: any = Fn(() => {
      const at = Array.from({ length: SS * SS }, (_, i) => texel.mul(SS).add(ivec2(i % SS, Math.floor(i / SS)))), c = at.map(p => textureLoad(this.big.texture, p).rgb.toVar());
      const q = c.map(x => x.div(max(max(x.r, x.g), x.b).add(1)).toVar()), mean: any = q.reduce((a, b) => a.add(b)).div(SS * SS).toVar();
      const best: any = float(9).toVar(), col: any = vec3(0).toVar(), take: any = at[0].toVar();
      for (let i = 0; i < at.length; i++) {
        const d: any = distance(q[i], mean).toVar();
        If(d.lessThan(best), () => { best.assign(d); col.assign(c[i]); take.assign(at[i]); });
      }
      // Part of it is plain average, more in the distance: bars and trims thinner than a pixel become faint lines there instead of loose dots. Close to the lens hardly any,
      // there the texels of the walls are larger than a pixel and stay square. Fighters move all the time, on them the average keeps thin borders from boiling
      const z: any = textureLoad(this.bigDepth, take).r.toVar(), zc: any = viewZOf(z).negate().toVar(), fighter = (p: any): any => textureLoad(this.big.texture, p).a.lessThan(.75);
      const soft: any = fighter(take).select(smoothstep(2, 8, zc).mul(.55).add(.35), smoothstep(5, 15, zc).mul(.62).add(.3));
      picked.assign(mix(col, mean.div(float(1).sub(max(max(mean.r, mean.g), mean.b)).max(.02)), soft));
      // a dark line around fighters, one pixel wide, wherever something stands clearly behind them
      const beside = (x: number, y: number): any => texel.add(ivec2(x, y)).mul(SS).add(1).max(ivec2(0)), ahead = (x: number, y: number): any => zc.add(viewZOf(textureLoad(this.bigDepth, beside(x, y)).r));
      const near = [[1, 0], [-1, 0], [0, 1], [0, -1]], wide = [[2, 0], [-2, 0], [0, 2], [0, -2], [1, 1], [-1, 1], [1, -1], [-1, -1]];
      let ink: any = float(0);
      for (const [x, y] of near) ink = max(ink, fighter(beside(x, y)).select(smoothstep(.25, .4, ahead(x, y)), float(0)));
      picked.mulAssign(mix(float(1), float(.10), ink));
      figure.assign(max(ink, fighter(take).select(float(1), textureLoad(this.big.texture, take).a.lessThan(.9).select(float(.3), float(0)))));
      // The aura of the mace: a golden line, bright inside and dark outside, that follows the iron exactly. Light runs along it in steps
      If(aura.w.greaterThan(.02), () => {
        const gold = (p: any): any => textureLoad(this.big.texture, p).a.lessThan(.375), ring = (l: number[][]): any => { let k: any = float(0); for (const [x, y] of l) k = max(k, gold(beside(x, y)).and(ahead(x, y).greaterThan(0)).select(float(1), float(0))); return k; };
        const inside: any = ring(near).toVar(), outside: any = ring(wide).toVar(), p: any = vec2(texel), run: any = floor(sin(p.x.mul(.42).sub(p.y.mul(.31)).sub(view.time.mul(9))).mul(1.5).add(1.5)).toVar(), k: any = aura.w.min(1);
        const line: any = mix(vec3(.62, .28, .02), vec3(1.7, .95, .16), run.mul(.5)).toVar(), own: any = gold(take);
        picked.assign(mix(picked, own.select(picked, line.mul(.42)), outside.mul(k).mul(.8)));
        picked.assign(mix(picked, own.select(picked, run.greaterThan(1.5).select(vec3(2.6, 2.1, .95), line)), inside.mul(k)));
      });
      return z;
    })();
    this.pick = new Pass('retro pick', vec4(picked, figure));
    this.pick.mat.depthNode = choose;
    this.pick.mat.depthWrite = true;
    this.zPass = new Pass('retro z', vec4(viewZOf(textureLoad(this.depth, texel).r), textureLoad(this.small.texture, texel).a, 0, 1));

    const src: any = texture(this.small.texture), a: any = texture(this.haloA.texture), bright = (c: any): any => c.mul(smoothstep(.75, 1.7, max(max(c.r, c.g), c.b)));
    const blur = (read: (p: any) => any, dir: any): any => {
      let sum: any = vec3(0), all = 0;
      for (let k = -4; k <= 4; k++) { const g = Math.exp(-k * k / 9); sum = sum.add(read(quadUV.add(dir.mul(k * 1.5).div(retroSize))).mul(g)); all += g; }
      return vec4(sum.div(all), 1);
    };
    this.blurX = new Pass('halo x', Fn(() => blur(p => bright(src.sample(p).level(0).rgb.min(4)), vec2(1, 0)))());
    this.blurY = new Pass('halo y', Fn(() => blur(p => a.sample(p).level(0).rgb, vec2(0, 1)))());
    this.out = new THREE.RenderPipeline(r, this.screen());
    this.out.outputColorTransform = false;
  }

  /** picture tube */
  private screen(): any {
    /** one console pixel: grade, then 5 bits per channel with a 4 x 4 pattern. In and out: gamma encoded */
    const pixel = (p: any): any => {
      const q: any = p.clamp(vec2(0), retroSize.sub(1)).toVar(), c: any = textureLoad(this.small.texture, ivec2(q)).rgb.max(0).toVar();
      c.divAssign(max(max(max(c.r, c.g), c.b).sub(.78), 0).mul(.60).add(1)); // roll off the brightest without losing their hue
      c.assign(mix(vec3(lum(c)), c, float(1.14).sub(fxU.death.mul(.95)).sub(fxU.lowHealth.mul(.45))).max(0));
      const g: any = sRGBTransferOETF(c.clamp(0, 1)).toVar();
      g.assign(mix(g, g.mul(g).mul(float(3).sub(g.mul(2))), .42)); // contrast
      const st: any = q.add(.5).div(retroSize), r: any = length(st.sub(.5).mul(vec2(1.15, 1))).mul(1.42).toVar();
      g.mulAssign(smoothstep(.62, 1.25, r).mul(-.34).add(1));
      const beat: any = sin(view.time.mul(5.2)).mul(.22).add(.62);
      g.assign(mix(g, vec3(.95, .06, .10).mul(lum(g).mul(.7).add(.3)), smoothstep(.45, 1.02, r).mul(fxU.damage.add(fxU.lowHealth.mul(beat))).clamp(0, .85)));
      g.assign(g.mul(fxU.heal.mul(.12).add(1)).add(vec3(.08, .52, 1).mul(smoothstep(.42, 1.05, r)).mul(fxU.heal).mul(.55)));
      g.mulAssign(fxU.death.mul(-.5).add(1));
      const two = (x: any): any => { const t: any = mod(x, 2); return t.x.mul(2).add(t.y.mul(3)).sub(t.x.mul(t.y).mul(4)); };
      const cell: any = mod(floor(q), 4), order: any = two(cell).mul(4).add(two(floor(cell.div(2)))).add(.5).div(16);
      return floor(g.mul(31).add(order)).div(31).clamp(0, 1);
    };
    const halo: any = texture(this.haloB.texture);
    return Fn(() => {
      const st: any = rippleUv(screenUV).toVar(), p: any = st.mul(view.out).div(this.zoom).toVar(), f: any = fract(p), c: any = sRGBTransferEOTF(pixel(floor(p))).toVar();
      // rows with a soft dark gap, a breath of red-green-blue stripes, light spilling out of bright areas
      const big: any = smoothstep(2.5, 4, this.zoom).mul(this.crt), row: any = f.y.sub(.5).abs().mul(2), stripe: any = mod(floor(screenCoordinate.x), 3);
      const mask = (i: number): any => stripe.sub(i).abs().lessThan(.5).select(float(1.07), float(.965));
      c.mulAssign(row.mul(row).mul(row).mul(-.24).mul(big).add(1).mul(1.06));
      c.mulAssign(mix(vec3(1), vec3(mask(0), mask(1), mask(2)), big.mul(.6)));
      c.addAssign(halo.sample(p.div(retroSize)).level(0).rgb.mul(.17));
      return vec4(sRGBTransferOETF(c.clamp(0, 1)), 1);
    })();
  }

  resize(w: number, h: number): void {
    // both even: the middle of the picture has to lie between two pixels, everything that is set on whole pixels counts from there
    const k = Math.max(1, Math.floor(h / 240 + .49)), rw = Math.ceil(w / k / 2) * 2, rh = Math.ceil(h / k / 2) * 2;
    this.zoom.value = k;
    this.big.setSize(rw * SS, rh * SS);
    this.small.setSize(rw, rh);
    this.vz.setSize(rw, rh);
    this.haloA.setSize(rw >> 1, rh >> 1);
    this.haloB.setSize(rw >> 1, rh >> 1);
    retroSize.value.set(rw, rh);
    this.crop.set(w / (rw * k), h / (rh * k));
    view.out.value.set(w, h);
  }

  /** The moon shaft the way it was done then: three nested transparent shells */
  private buildShaft(scene: THREE.Scene): void {
    if (this.shaft) return;
    const m = new THREE.MeshBasicNodeMaterial({ side: THREE.DoubleSide, transparent: true, depthWrite: false, blending: THREE.AdditiveBlending, fog: false });
    m.name = 'retro shaft';
    m.forceSinglePass = true;
    m.outputNode = Fn(() => {
      const away: any = cameraPosition.sub(positionWorld), facing: any = dot(normalize(away), normalWorldGeometry).abs(), y: any = positionWorld.y, near: any = smoothstep(1.5, 8, length(away));
      const streak: any = sin(positionWorld.x.mul(3.1).add(positionWorld.z.mul(2.3)).add(view.time.mul(.35))).mul(.25).add(.75);
      return vec4(pal.moon.mul(facing.pow(1.6).mul(.125)).mul(smoothstep(1.5, 9, y).mul(.94).add(.08)).mul(streak).mul(near).mul(beamHere), 1);
    })();
    const b = rig.beam, cam = rig.moon.cam, axis = (x: number, y: number, z: number) => new THREE.Vector3(x, y, z).transformDirection(cam.matrixWorld);
    const up = axis(0, 0, 1), foot = new THREE.Vector3(b.x, b.y, 0).applyMatrix4(cam.matrixWorld);
    foot.addScaledVector(up, -foot.y / up.y);
    const g = new THREE.CylinderGeometry(1, 1, 1, 24, 1, true).translate(0, .5, 0), group = this.shaft = new THREE.Group();
    group.name = 'retro moon shaft';
    for (const k of [1, .68, .36]) {
      const o = new THREE.Mesh(g, m);
      o.matrixAutoUpdate = false;
      o.matrix.makeBasis(axis(1, 0, 0).multiplyScalar(b.rx * k), up.clone().multiplyScalar(13), axis(0, 1, 0).multiplyScalar(b.ry * k)).setPosition(foot);
      o.renderOrder = ORDER.mist - 1;
      o.frustumCulled = false;
      group.add(o);
    }
    scene.add(retroOnly(group));
  }

  /** who is there: feet and hips for the round shadows, roots for the place on the pixel grid */
  private meet(): void {
    if (this.casters !== rig.casterRoots.length) {
      this.casters = rig.casterRoots.length;
      this.feet.length = this.sprites.length = 0;
      for (const root of rig.casterRoots) {
        this.sprites.push({ root, shift: nudge[root.getObjectByName('Mace') || root.getObjectByName('Mace_1') ? 'oswald' : 'knight'].value, x: 0, y: 0 });
        const s = root.getWorldScale(this.v).x;
        for (const [name, r] of [['foot_l', .30], ['foot_r', .30], ['pelvis', .62]] as const) { const bone = root.getObjectByName(name); if (bone) this.feet.push({ bone, r: r * s }); }
      }
    }
  }

  /** round shadows follow the feet and the hips */
  private placeShadows(): void {
    for (let i = 0; i < blobs.length; i++) {
      const f = this.feet[i];
      if (!f) { blobs[i].set(0, 9, 0, .001); continue; }
      const e = f.bone.matrixWorld.elements, lift = Math.max(0, e[13] - f.r * 1.8);
      blobs[i].set(e[12], lift, e[14], f.r * Math.max(.55, 1 - lift * .25));
    }
  }

  /** Puts the middle of each fighter on a whole pixel. He keeps his pixel until he is clearly on the next one, or he would jump to and fro on the border between two */
  private placeSprites(cam: THREE.PerspectiveCamera): void {
    const w = this.small.width, h = this.small.height;
    for (const s of this.sprites) {
      const p = this.v.setFromMatrixPosition(s.root.matrixWorld);
      p.y += 1.2;
      p.project(cam);
      const x = p.x * w / 2, y = p.y * h / 2;
      if (Math.abs(x - s.x) > .9) s.x = Math.round(x);
      if (Math.abs(y - s.y) > .9) s.y = Math.round(y);
      s.shift.set((s.x - x) * 2 / w, (s.y - y) * 2 / h);
    }
  }

  /** the picture is a little larger than the canvas when its height is no multiple of the pixel size: shift the projection so that nothing moves */
  private widen(cam: THREE.PerspectiveCamera): void {
    const a = this.crop.x, b = this.crop.y;
    this.P.copy(cam.projectionMatrix);
    this.PI.copy(cam.projectionMatrixInverse);
    cam.projectionMatrix.premultiply(this.m.set(a, 0, 0, a - 1, 0, b, 0, 1 - b, 0, 0, 1, 0, 0, 0, 0, 1));
    cam.projectionMatrixInverse.copy(cam.projectionMatrix).invert();
  }

  render(scene: THREE.Scene, cam: THREE.PerspectiveCamera, _f: Frame): void {
    const r = this.r, layers = cam.layers.mask, background = scene.background, clear = r.autoClear, auto = scene.matrixWorldAutoUpdate, alpha = r.getClearAlpha(), fog = pal.fog.value as THREE.Vector3;
    r.getClearColor(this.clear);
    this.buildShaft(scene);
    noiseFrame.value = 0;
    view.near.value = cam.near;
    view.far.value = cam.far;
    scene.background = null;
    cam.layers.set(LAYER.both);
    cam.layers.enable(LAYER.retro);
    sceneDepthTexture.value = this.vz.texture;
    cam.updateMatrixWorld();
    scene.updateMatrixWorld();
    scene.matrixWorldAutoUpdate = false;
    this.meet();
    this.placeShadows();
    this.widen(cam);
    this.placeSprites(cam);
    this.prof.section('retro scene', () => {
      r.setClearColor(this.black.setRGB(fog.x, fog.y, fog.z, THREE.LinearSRGBColorSpace), 1);
      r.setRenderTarget(this.big); r.transparent = false; r.autoClear = true; r.render(scene, cam); r.transparent = true;
      this.pick.render(r, this.small);
      this.zPass.render(r, this.vz);
      r.setRenderTarget(this.small); r.opaque = false; r.autoClear = false; r.render(scene, cam); r.opaque = true; r.autoClear = clear;
      r.setRenderTarget(null);
      r.setClearColor(this.clear, alpha);
    });
    cam.projectionMatrix.copy(this.P);
    cam.projectionMatrixInverse.copy(this.PI);
    this.prof.section('retro screen', () => { this.blurX.render(r, this.haloA); this.blurY.render(r, this.haloB); this.out.render(); });
    scene.background = background;
    cam.layers.mask = layers;
    scene.matrixWorldAutoUpdate = auto;
  }
}
