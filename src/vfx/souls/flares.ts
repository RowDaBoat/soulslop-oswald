/** Short-lived sheets of light: glows, cracks of light, ground glow, the golden explosion, the jet over a crater. A ring of 40 cards, their whole life is computed from the time they were lit.
 *  None of them has an outline that an eye could name: a circle or a straight ray in the air is a sticker, not a blow. */
import * as THREE from 'three/webgpu';
import { ORDER, soulsOnly, softFade } from '../../render/api';
import { abs, atan, attributeArray, cameraPosition, cos, exp, float, Fn, If, instanceIndex, length, max, min, mix, normalize, positionGeometry, pow, select, sin, smoothstep, texture, varying, vec2, vec3, vec4, fract, N } from '../core/tsl';
import { camRight, camUp, fxMaterial } from '../core/blend';
import type { Ctx } from '../core/ctx';
import { fxMesh, quads, rng, touch } from '../core/util';
import { cell } from './smoke';
import { goldHeat } from './gold';

export const enum F { glow = 0, star = 1, floor = 2, burst = 3, geyser = 4, drip = 5 }
const NUM = 40;

export class Flares {
  readonly mesh: THREE.Mesh; private arr = new Float32Array(NUM * 16); private attr: THREE.BufferAttribute; private i = 0; private lo = 1e9; private hi = -1; private until = -1;
  constructor(private ctx: Ctx, noise: THREE.Texture, burst: THREE.Texture) {
    const data: N = attributeArray(this.arr, 'vec4'); this.attr = data.value; this.attr.setUsage(THREE.DynamicDrawUsage); for (let i = 0; i < NUM; i++) { this.arr[i * 16 + 3] = -100; this.arr[i * 16 + 7] = .001; }
    const vU: N = varying(vec4(0), 'vFlU'), vC: N = varying(vec4(0), 'vFlC'), vS: N = varying(vec4(0), 'vFlS');
    const position = Fn(() => {
      const o = instanceIndex.mul(4), a = data.element(o).toVar(), b = data.element(o.add(1)).toVar(), c = data.element(o.add(2)).toVar(), d = data.element(o.add(3)).toVar(), age = select(b.w.lessThan(0), ctx.wall, ctx.time).sub(a.w).toVar(), t = age.div(abs(b.w)).toVar(), kind = c.z.toVar(), q = positionGeometry.xy.mul(2).toVar(), p = a.xyz.toVar();
      const s = mix(c.x, c.y, float(1).sub(pow(float(1).sub(min(t, 1)), 2.6))).mul(.5).toVar(), cs = cos(c.w).toVar(), sn = sin(c.w).toVar(), rx = q.x.mul(cs).sub(q.y.mul(sn)), ry = q.x.mul(sn).add(q.y.mul(cs)), toCam = normalize(cameraPosition.sub(p)).toVar();
      const card = p.add(camRight.mul(rx).add(camUp.mul(ry).mul(select(kind.greaterThan(2.5), d.w, 1))).mul(s)), flat = p.add(vec3(rx, 0, ry).mul(s)), h = normalize(vec3(toCam.x, 0, toCam.z)), jet = p.add(vec3(h.z, 0, h.x.negate()).mul(q.x.mul(s).mul(d.w))).add(vec3(0, q.y.add(1).mul(s), 0));
      vU.assign(vec4(q, t, age)); vC.assign(vec4(b.xyz, kind)); vS.assign(vec4(fract(a.w.mul(7.31).add(float(instanceIndex).mul(.37))), s, d.w, 0));
      const at = select(kind.lessThan(1.5), card, select(kind.lessThan(2.5), flat, select(kind.lessThan(3.5), card, select(kind.lessThan(4.5), jet, flat))));
      return select(t.lessThan(1).and(age.greaterThanEqual(0)), at, vec3(0, -900, 0));
    })();
    const rgba = Fn(() => {
      const q = vU.xy.toVar(), t = vU.z.toVar(), h = float(1).sub(t).toVar(), kind = vC.w, r = length(q).toVar(), sd = vS.x, edge = smoothstep(1, .7, r).toVar(), I = float(0).toVar(), W = float(0).toVar(), H = vec3(0).toVar(), a = atan(q.y, q.x).toVar();
      If(kind.lessThan(.5), () => { I.assign(exp(r.mul(r).mul(-5)).add(exp(r.mul(-3.2)).mul(.35)).mul(edge).mul(h.mul(h))); })
        // a crack of light: splinters of very different length that bend, fork and break off, around a small white core
        .ElseIf(kind.lessThan(1.5), () => {
          const u = a.div(6.2832), n = texture(noise, vec2(u.add(sd), r.mul(.20).add(sd.mul(3)))).level(0).toVar(), bend = n.x.sub(.5).mul(r).mul(.34), v = texture(noise, vec2(u.add(bend).add(sd.mul(5)), r.mul(.11).add(sd.mul(7)))).level(0).z.toVar(), v2 = texture(noise, vec2(u.sub(bend).mul(2).add(sd), r.mul(.24).add(sd))).level(0).z;
          const far = smoothstep(.35, .95, texture(noise, vec2(u.add(sd.mul(2)), sd)).level(1).x).mul(.75).add(.22).toVar(), run = smoothstep(far, far.mul(.35), r.div(mix(.62, 1, t))).toVar();
          I.assign(pow(v, 5).mul(1.5).add(pow(v2, 7).mul(.8)).mul(run).mul(exp(r.mul(-1.6))).add(exp(r.mul(r).mul(-34)).mul(2.6).mul(vS.z)).add(exp(r.mul(-7)).mul(.35)).mul(pow(h, 1.4)).mul(edge)); W.assign(exp(r.mul(-7)).mul(min(vS.z, 1)));
        })
        .ElseIf(kind.lessThan(2.5), () => { const n = texture(noise, q.mul(vS.y.mul(.22)).add(sd)).level(0); I.assign(exp(r.mul(r).mul(-4.2)).mul(edge).mul(pow(h, 1.7)).mul(n.x.mul(.9).add(n.z.mul(.5)).add(.25))); })
        .ElseIf(kind.lessThan(3.5), () => { const u = q.mul(.5).add(.5), fr = t.mul(46.99), k = fract(fr), s = mix(texture(burst, cell(u, fr, 8, 6)).level(0), texture(burst, cell(u, fr.add(1), 8, 6)).level(0), k).toVar(); H.assign(goldHeat(s.y.mul(1.15).add(.12)).mul(s.x.mul(s.x)).mul(smoothstep(1, .9, t)).mul(1.35)); })
        .ElseIf(kind.lessThan(4.5), () => { const y = q.y.mul(.5).add(.5).toVar(), n = texture(noise, vec2(q.x.mul(.42).add(sd), y.mul(.35).sub(vU.w.mul(1.9)).add(sd))).level(0), n2 = texture(noise, vec2(q.x.mul(.9).add(sd.mul(3)), y.mul(.22).sub(vU.w.mul(2.6)))).level(0).z, prof = pow(max(float(1).sub(abs(q.x)), 0), 1.3), top = float(1).sub(y), e = y.mul(.8).add(t.mul(.55)); H.assign(goldHeat(smoothstep(e, e.add(.42), n.x.mul(.5).add(n2.mul(.5)).add(.1)).mul(prof).mul(top.mul(.8).add(.25)).mul(h.mul(.7).add(.3)).mul(.95)).mul(smoothstep(0, .05, y)).mul(h).mul(.5)); })
        .Else(() => { const w = mix(.10, .035, t), a1 = exp(abs(r.sub(.9)).div(w).mul(-2)), a2 = exp(abs(r.sub(.56)).div(w).mul(-2)).mul(.5).mul(smoothstep(.05, .3, t)); I.assign(a1.add(a2).mul(pow(h, 1.6)).mul(smoothstep(1, .96, r)).mul(float(.35).add(max(q.y, 0).mul(.9)))); });
      const soft = softFade(select(kind.greaterThan(1.5).and(kind.lessThan(2.5)).or(kind.greaterThan(4.5)), .01, .3)), white = vec3(max(vC.x, max(vC.y, vC.z)));
      return vec4(mix(vC.xyz, white, min(W, 1)).mul(I).add(vC.xyz.mul(H)).mul(soft), 0);
    })();
    this.mesh = soulsOnly(fxMesh('flares', quads(NUM), fxMaterial('flares', rgba, position, { react: .3 }), ORDER.glow));
  }
  /** kind, place, colour (HDR; for burst and geyser a multiplier of their own gold), life in s, size at start and end (m), then per kind: rotation, aspect (star: strength of its white core, burst: height / width, geyser: width / height).
   *  wall: it ages by the wall clock, so it goes on fading while a hit-stop holds the fight, and what was hit can be seen in the frozen picture */
  add(kind: F, p: THREE.Vector3, r: number, g: number, b: number, life: number, s0: number, s1: number, o?: { rot?: number; aspect?: number; lift?: number; delay?: number; wall?: boolean }) {
    const k = this.i, j = k * 16, s = this.arr; this.i = (k + 1) % NUM; const wall = o?.wall === true, born = (wall ? this.ctx.w : this.ctx.t) + (o?.delay ?? 0); s[j] = p.x; s[j + 1] = p.y + (o?.lift ?? 0); s[j + 2] = p.z; s[j + 3] = born; s[j + 4] = r; s[j + 5] = g; s[j + 6] = b; s[j + 7] = wall ? -life : life; s[j + 8] = s0; s[j + 9] = s1; s[j + 10] = kind; s[j + 11] = o?.rot ?? rng.f() * 6.283; s[j + 15] = o?.aspect ?? 1; this.lo = Math.min(this.lo, k); this.hi = Math.max(this.hi, k); this.until = Math.max(this.until, this.ctx.t + (o?.delay ?? 0) + life);
  }
  get live() { return this.ctx.t < this.until; }
  update() { if (this.hi < 0) return; touch(this.attr, this.lo * 16, (this.hi - this.lo + 1) * 16); this.lo = 1e9; this.hi = -1; }
  clear() { for (let i = 0; i < NUM; i++) this.arr[i * 16 + 3] = -100; this.lo = 0; this.hi = NUM - 1; this.until = -1; }
}
