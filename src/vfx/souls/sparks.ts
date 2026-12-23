/** Everything small that glows or flies: sparks, embers, motes, ash flakes, drops. One draw call for all of them. */
import * as THREE from 'three/webgpu';
import { ORDER, soulsOnly, softFade } from '../../render/api';
import { abs, cameraPosition, clamp, cos, cross, exp, float, floor, Fn, fract, max, min, mix, normalize, positionGeometry, pow, select, sin, smoothstep, varying, vec2, vec3, vec4, N } from '../core/tsl';
import { camRight, camUp, fxMaterial, pixelAt } from '../core/blend';
import { Particles } from '../core/particles';
import type { Ctx } from '../core/ctx';
import { fxMesh, quads, randCone, randDir, rng } from '../core/util';

export const enum K { spark = 0, ember = 1, mote = 2, flake = 3, drop = 4 }
/** glow radius in units of the core */
const G = 3.6;

export interface SparkLook { speed: number; angle: number; life: number; size: number; r: number; g: number; b: number; cool?: number; spread?: number; bounce?: number; grav?: number; drag?: number; stretch?: number; curl?: number; delay?: number }

export class Sparks {
  readonly ps: Particles; readonly mesh: THREE.Mesh;
  constructor(ctx: Ctx, flow: THREE.Texture, capacity = 10240) {
    const ps = (this.ps = new Particles(capacity, 1400, flow));
    const vQ: N = varying(vec4(0), 'vSpQ'), vC: N = varying(vec4(0), 'vSpC'), vK: N = varying(vec4(0), 'vSpK');
    const position = Fn(() => {
      const [a, b, c, d, e, f] = ps.pack(), t = a.w.div(max(b.w, 1e-4)).toVar(), kind = floor(d.x).toVar(), cooling = fract(d.x).mul(2), q = positionGeometry.xy.mul(2).toVar(), p = a.xyz.toVar();
      const toCam = cameraPosition.sub(p).toVar(), px = pixelAt(p).toVar(), size0 = c.w.mul(mix(1, e.w, t)).toVar(), w = max(size0, px.mul(.62)).toVar(), thin = size0.div(w).toVar();
      const sp = b.xyz.length().toVar(), dir = b.xyz.div(max(sp, 1e-3)).toVar(), side = normalize(cross(dir, toCam).add(vec3(1e-5, 0, 0))).toVar(), half = min(sp.mul(e.x).mul(.5), a.w.mul(sp).mul(.5).add(.002)).toVar(), reach = w.mul(G).toVar();
      // a long trail runs out into a point behind the spark, or a shower of them looks like a box of matches
      const needle = mix(1, mix(float(.12), float(1), smoothstep(-1, .9, q.y)), smoothstep(1.5, 5, half.div(w)));
      const streak = p.sub(dir.mul(half)).add(side.mul(q.x.mul(reach).mul(needle))).add(dir.mul(q.y.mul(half.add(reach))));
      const an = d.w.mul(6.283).add(a.w.mul(d.w.sub(.5)).mul(select(kind.equal(K.flake), 14, 1.2))).toVar(), cs = cos(an).toVar(), sn = sin(an).toVar(), r = vec2(q.x.mul(cs).sub(q.y.mul(sn)), q.x.mul(sn).add(q.y.mul(cs))).toVar();
      // flakes tumble: one axis of the square shrinks and grows
      const tum = select(kind.equal(K.flake), abs(sin(a.w.mul(d.w.mul(9).add(3)).add(d.w.mul(40)))).mul(.85).add(.15), 1), rr = vec2(q.x.mul(tum).mul(cs).sub(q.y.mul(sn)), q.x.mul(tum).mul(sn).add(q.y.mul(cs)));
      const card = p.add(camRight.mul(select(kind.equal(K.flake), rr.x, r.x).mul(reach))).add(camUp.mul(select(kind.equal(K.flake), rr.y, r.y).mul(reach)));
      const long = kind.lessThan(.5).or(kind.greaterThan(3.5)), on = a.w.greaterThan(0).and(t.lessThan(1));
      const h = float(1).sub(t).toVar(), ramp = mix(vec3(1), vec3(pow(h, .3), pow(h, 1.05), pow(h, 2.3)), cooling), env = select(long, pow(h, .8), smoothstep(0, .12, t).mul(smoothstep(0, .4, h)));
      // burning iron crackles, embers glimmer
      const tw = select(kind.equal(K.ember), sin(ctx.time.mul(d.w.mul(17).add(9)).add(d.w.mul(90))).mul(.35).add(.72), select(kind.lessThan(.5), sin(a.w.mul(d.w.mul(60).add(35)).add(d.w.mul(90))).mul(.28).add(.86), 1));
      vQ.assign(vec4(q, half.div(half.add(reach)), w)); vC.assign(vec4(c.xyz.mul(ramp).mul(env).mul(tw).mul(thin.mul(thin.mul(.5).add(.5))), f.w.mul(env))); vK.assign(vec4(kind, t, d.w, thin));
      return select(on, select(long, streak, card), vec3(0, -900, 0));
    })();
    const rgba = Fn(() => {
      const q = vQ.xy.toVar(), kind = vK.x.toVar(), L = vQ.z, long = kind.lessThan(.5).or(kind.greaterThan(3.5));
      const y = max(abs(q.y).sub(L), 0).div(max(float(1).sub(L), 1e-3)), ds = vec2(q.x, y).length().mul(G).toVar(), dc = q.length().mul(G).toVar(), dd = select(long, ds, dc).toVar();
      const edge = float(1).sub(smoothstep(G * .72, G, dd)).toVar(), core = exp(dd.mul(dd).mul(-1.5)).toVar(), halo = exp(dd.mul(-1.55)).mul(.17).toVar();
      const tail = mix(1, smoothstep(-1.05, .75, q.y), select(L.greaterThan(.3), 1, 0)), glow = core.add(halo).mul(edge).mul(select(long, tail, 1)).toVar();
      const x = abs(q.x).toVar(), yy = abs(q.y).toVar();
      // flake: a torn square, dark, with a burning rim that eats inwards
      const k = vK.y, an = q.x.mul(5.1).add(vK.z.mul(37)), bump = sin(an).mul(.13).add(sin(q.y.mul(7.3).add(vK.z.mul(91))).mul(.13)), m = max(x, yy).mul(1.9).add(bump).toVar(), body = float(1).sub(smoothstep(.82, .92, m)).toVar(), rim = smoothstep(float(.72).sub(k.mul(.8)), .92, m).mul(body).toVar();
      const lit = vC.xyz.mul(glow).mul(softFade(vQ.w.mul(2.5).add(.02))).toVar();
      const flake = vec4(vC.xyz.mul(rim.mul(rim)).add(vec3(.040, .036, .032)).mul(body), body).mul(clamp(vC.w, 0, 1));
      // blood: whole at the head, torn into beads behind it, with a wet light on the thick end. A drop thinner than a pixel is only a tint
      const beads = smoothstep(.30, .62, sin(q.y.mul(vK.z.mul(9).add(6)).add(vK.z.mul(60))).mul(.5).add(.5).add(smoothstep(-.35, .8, q.y))), wet = smoothstep(.93, 1, exp(vec2(q.x.add(.12), q.y.sub(L.mul(.75))).length().mul(-.55))).mul(.07);
      const drop = vec4(vC.xyz.add(wet), 1).mul(smoothstep(.22, .62, core)).mul(beads).mul(clamp(vC.w, 0, 1)).mul(vK.w);
      return select(kind.equal(K.flake), flake, select(kind.greaterThan(3.5), drop, vec4(lit, 0)));
    })();
    this.mesh = soulsOnly(fxMesh('sparks', quads(capacity), fxMaterial('sparks', rgba, position, { react: .9 }), ORDER.spark));
  }

  /* ---------- presets, each a one-liner for the choreography */
  private v = new THREE.Vector3(); private d = new THREE.Vector3();
  /** hot metal sparks: fast, heavy, bouncing, cooling from white to red. Most are small and dim, a few are thick and white, no two alike */
  sparks(p: THREE.Vector3, axis: THREE.Vector3, n: number, o: SparkLook) {
    for (let i = 0; i < n; i++) { const v = randCone(this.v, axis, o.angle), s = o.speed * (.18 + .82 * Math.pow(rng.f(), 1.6)), j = o.spread ?? .04, q = rng.f(), k = .4 + 1.3 * q * q; randDir(this.d);
      this.ps.emit(p.x + this.d.x * j, Math.max(.02, p.y + this.d.y * j), p.z + this.d.z * j, v.x * s, v.y * s, v.z * s, o.life * (.35 + .65 * rng.f()), o.r * k, o.g * k, o.b * k, o.size * (.45 + .55 * rng.f() + .6 * q * q), K.spark, o.cool ?? .9, o.drag ?? 1.4, o.grav ?? 11, rng.f(), o.stretch ?? .028, o.curl ?? 0, o.bounce ?? .45, .5, -1, 0, 0, 1, o.delay ?? 0); }
  }
  /** glowing dust that drifts up and dies slowly */
  embers(p: THREE.Vector3, n: number, o: { spread: number; up: number; life: number; size: number; r: number; g: number; b: number; cool?: number; curl?: number; delay?: number; flat?: boolean; out?: number }) {
    for (let i = 0; i < n; i++) { const d = randDir(this.d), q = o.spread * Math.cbrt(rng.f()), k = .5 + rng.f(), out = o.out ?? 0; this.ps.emit(p.x + d.x * q, Math.max(.03, p.y + (o.flat ? rng.f() * .05 : d.y * q)), p.z + d.z * q, d.x * out * rng.f(), o.up * (.4 + rng.f()) + d.y * out * .3, d.z * out * rng.f(), o.life * (.5 + .5 * rng.f()), o.r * k, o.g * k, o.b * k, o.size * (.5 + rng.f()), K.ember, o.cool ?? .8, 1.1, 0, rng.f(), 0, o.curl ?? 2.4, 0, .35, -1, 0, 0, 1, (o.delay ?? 0) * rng.f()); }
  }
}
