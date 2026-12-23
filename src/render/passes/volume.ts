/**
 * Air: the moon beam (marched only inside its own column, characters cut shadows into it), warm glow around the fires (solved exactly, no steps),
 * and a cold haze near the floor. Output: rgb = light scattered towards the camera, a = how much of what is behind still arrives.
 */
import * as THREE from 'three/webgpu';
import { env } from '../env';
import { makeRT, Pass, texel } from '../gpu';
import { rig } from '../rig';
import { noise3 } from '../tex';
import { Fn, If, Loop, abs, atan, dot, exp, float, int, length, max, min, mix, normalize, renderGroup, screenUV, select, smoothstep, textureLoad, uniform, vec2, vec3, vec4 } from '../tsl';
import { frameNoise, toWorld, view, viewPos } from '../view';

const uni = (v: any, t?: string): any => uniform(v, t).setGroup(renderGroup);

export class Volume {
  readonly rt = makeRT('air');
  private readonly pass: Pass;
  /** light scattered per metre: beam, glow of the fires, haze */
  readonly beam = uni(.0098); readonly halo = uni(.0018); readonly haze = uni(.018);
  /** the glow of a fire is flat over this many flame radii, so that the painted flame in its middle stays visible */
  readonly core = uni(2.6);
  readonly hazeColor = uni(new THREE.Vector3(.030, .042, .070));
  /** how uneven the beam is: slow smoke, and streaks along the light */
  readonly smoke = uni(.55); readonly streaks = uni(.6);
  /** nothing scatters above this height (the vault) */
  readonly top = uni(11.6);
  /** samples of the moon beam per pixel */
  readonly steps = uni(22, 'int');
  private readonly box = uni(new THREE.Vector4(-3, -3, 3, 3)); private readonly toMoon = uni(new THREE.Matrix4());

  constructor(z: THREE.Texture) {
    this.pass = new Pass('air', Fn(() => {
      const depth: any = textureLoad(z, texel).r.toVar(), toPixel: any = viewPos(screenUV, depth).toVar();
      const O: any = view.pos, D: any = normalize(toWorld(toPixel).sub(O)).toVar(), dy: any = select(abs(D.y).lessThan(1e-3), float(1e-3), D.y).toVar();
      // there is air in the room only: the lens may stand outside, and where a side of the room is missing the ray leaves it again
      const flat: any = select(abs(D.xz).lessThan(1e-4), vec2(1e-4), D.xz), w0: any = env.boxMin.xz.sub(O.xz).div(flat), w1: any = env.boxMax.xz.sub(O.xz).div(flat), enter: any = min(w0, w1), leave: any = max(w0, w1);
      const from: any = max(enter.x, enter.y).max(0).toVar(), hit: any = length(toPixel).toVar(), far: any = select(hit.greaterThan(60), min(leave.x, leave.y).max(from), hit).toVar();
      const L: any = vec3(0).toVar(), noise: any = frameNoise(2).toVar();

      // haze: density falls off with height, integrated exactly along the ray
      const fall = .42, path: any = far.sub(from).max(0).toVar(), dense: any = exp(O.y.add(dy.mul(from)).max(0).mul(-fall)).mul(exp(dy.mul(path).mul(-fall)).oneMinus()).div(dy.mul(fall)).clamp(0, 40);
      const through: any = exp(dense.mul(this.haze).add(path.mul(.0028)).negate()).toVar();
      L.addAssign(this.hazeColor.mul(through.oneMinus()));

      // fires: the light of a point, integrated over the visible part of the ray. A lens right next to a fire would see glow in every direction, a veil over
      // the whole fight: it fades out there
      const glow = (at: any, col: any, k: any, core: any, reach: number): void => {
        const q: any = O.sub(at.xyz).toVar(), b: any = dot(q, D).toVar(), h: any = length(q.sub(D.mul(b))).max(core).toVar();
        const sum: any = atan(far.add(b).div(h)).sub(atan(b.div(h))).div(h), fade: any = h.div(at.w.mul(reach)).oneMinus().clamp(0, 1);
        L.addAssign(col.xyz.mul(sum.mul(fade.mul(fade)).mul(this.halo.mul(k)).mul(smoothstep(.7, 4.6, length(q)).mul(.94).add(.06))));
      };
      Loop({ start: int(0), end: rig.torchCount, type: 'int', condition: '<' }, ({ i }: any) => {
        const c: any = rig.torchCol.element(i);
        glow(rig.torchPos.element(i), c, rig.torchShown.element(i), c.w.mul(this.core), .5);
      });
      Loop({ start: int(0), end: int(4), type: 'int', condition: '<' }, ({ i }: any) => {
        const c: any = rig.fxCol.element(i);
        // the flash of a blow (light 2) is there for the stone: in the air it would hang behind Oswald like a sun and eat his outline
        If(c.x.add(c.y).add(c.z).greaterThan(1e-3), () => glow(rig.fxPos.element(i), c, select(i.equal(2), float(.12), float(.7)), float(.3), .5));
      });

      // moon beam: clip the ray to the column of light, then walk through it
      const o: any = this.toMoon.mul(vec4(O, 1)).xy.toVar(), d0: any = this.toMoon.mul(vec4(D, 0)).xy.toVar(), d: any = select(abs(d0).lessThan(1e-4), float(1e-4), d0);
      const a: any = this.box.xy.sub(o).div(d), b: any = this.box.zw.sub(o).div(d), near: any = min(a, b), away: any = max(a, b);
      const ceiling: any = this.top.sub(O.y).div(dy), floor: any = O.y.negate().div(dy);
      const t0: any = max(max(near.x, near.y), max(min(ceiling, floor), 0)).toVar(), t1: any = min(min(away.x, away.y), min(max(ceiling, floor), far)).toVar();
      If(t1.greaterThan(t0), () => {
        const dt: any = t1.sub(t0).div(float(this.steps)).toVar(), sum: any = float(0).toVar();
        Loop({ start: int(0), end: this.steps, type: 'int', condition: '<', name: 's' }, ({ s }: any) => {
          const t: any = t0.add(float(s).add(noise).mul(dt)).toVar(), p: any = O.add(D.mul(t)).toVar(), open: any = rig.cookie(p).toVar();
          If(open.greaterThan(.002), () => {
            const u: any = rig.moon.coord(p).toVar(), inside: any = u.x.greaterThan(0).and(u.x.lessThan(1)).and(u.y.greaterThan(0)).and(u.y.lessThan(1));
            const lit: any = select(inside, rig.moon.cmp.sample(u.xy).level(0).compare(u.z.sub(.0004)), float(1));
            // smoke drifts slowly through the beam; torn edges of the hole and dust draw streaks along it
            const drift: any = vec3(view.time.mul(.012), view.time.mul(-.021), view.time.mul(.009)), q: any = o.add(d0.mul(t));
            const big: any = noise3(p.mul(.17).add(drift)).x, small: any = noise3(p.mul(.46).sub(drift.mul(1.7))).y, ray: any = noise3(vec3(q.mul(.62), p.y.mul(.018).add(view.time.mul(.011)))).x;
            const smoke: any = big.mul(1.3).add(small.mul(.7)).sub(.05).max(.05), streak: any = smoothRise(ray);
            // strong up in the vault, next to nothing up to Oswald's crown: his black armour has to stay black in it. And a thin veil on the lit stones
            const low: any = mix(float(.04), float(1.08), smoothstep(3.4, 7.6, p.y)).add(exp(p.y.mul(-5)).mul(.16));
            sum.addAssign(open.mul(lit).mul(mix(float(1), smoke, this.smoke)).mul(mix(float(1), streak, this.streaks)).mul(low).mul(smoothstep(.3, 4.5, t))); // and none right before the lens
          });
        });
        const mu: any = dot(D, rig.moonDir), g = .42, phase: any = float(1 - g * g).div(float(1 + g * g).sub(mu.mul(2 * g)).max(.05).pow(1.5)).mul(.5).add(.6);
        L.addAssign(rig.moonCol.mul(sum.mul(dt).mul(this.beam).mul(phase)));
      });
      return vec4(L, through);
    })());
  }
  resize(w: number, h: number): void { this.rt.setSize(w, h); }
  render(r: THREE.WebGPURenderer): void {
    const b = rig.beam;
    this.box.value.set(b.minX, b.minY, b.maxX, b.maxY);
    this.toMoon.value.copy(rig.moon.cam.matrixWorldInverse);
    this.pass.render(r, this.rt);
  }
}
/** noise around .5 to a contrasty 0.25..1.75 */
const smoothRise = (n: any): any => n.sub(.30).div(.40).clamp(0, 1).mul(1.5).add(.25);
