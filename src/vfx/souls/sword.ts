/** The knight's sword: a ghost of light behind every swing, a faint breath of it at rest. */
import * as THREE from 'three/webgpu';
import { ORDER, soulsOnly, softFade } from '../../render/api';
import { abs, cameraPosition, clamp, cross, exp, float, Fn, max, min, mix, normalize, positionGeometry, pow, select, smoothstep, step, texture, uniform, varying, vec2, vec3, vec4, N } from '../core/tsl';
import { fxMaterial } from '../core/blend';
import type { Ctx } from '../core/ctx';
import type { Rig } from '../core/rig';
import { Ribbon } from '../core/ribbon';
import { fxMesh, quads, rng } from '../core/util';
import { K, Sparks } from './sparks';

/** seconds a piece of the trail lives, and the metres the middle of the blade travels until the trail is as wide as the blade: a swing begins as a line at the tip and opens like a crescent */
const LIFE = .36, OPEN = 1.5;

export class SwordFx {
  /** 18 steps between two frames: in the fastest blow the blade turns by a quarter of a circle in two of them, and a corner in a line of light is seen at once */
  readonly ribbon = new Ribbon(52, 18, 8); readonly trail: THREE.Mesh; readonly glow: THREE.Mesh;
  private uA: N = uniform(new THREE.Vector3()); private uB: N = uniform(new THREE.Vector3()); private uI: N = uniform(0); /** when the blade last left something behind: the end of a finished swing frays from there */ private uEnd: N = uniform(-9); /** metres the middle of the blade has travelled in this swing */ private run = 0; /** the last hit-stop: when it began and how long the trail has gone on fading in it. And the way of the ribbon so far, m */ private uHold: N = uniform(new THREE.Vector3(-9, 0, 0)); private mid = new THREE.Vector3(); private m = new THREE.Vector3(); private acc = 0; private tip = new THREE.Vector3(); private base = new THREE.Vector3();
  constructor(private ctx: Ctx, private rig: Rig, private sparks: Sparks, noise: THREE.Texture, flow: THREE.Texture) {
    const vA: N = varying(vec4(0), 'vSwA'), vB: N = varying(vec2(0), 'vSwB');
    const position = Fn(() => {
      const c = this.ribbon.curve(), v = positionGeometry.y.toVar(), a = ctx.time.sub(c.t).add(select(c.t.greaterThan(this.uHold.x.add(1e-4)), float(0), this.uHold.y)).div(LIFE).toVar(), p = mix(c.a, c.b, v).toVar();
      // the older part comes loose: it drifts and lifts like breath in cold air. Only the broad eddies move it, small ones would crumple the bow
      const f1 = texture(flow, p.xz.mul(.55).add(vec2(ctx.time.mul(.11), 0))).level(4.5).xy.mul(2).sub(1), f2 = texture(flow, p.xy.mul(.8).add(vec2(.3, ctx.time.mul(-.16)))).level(4.5).xy.mul(2).sub(1), k = pow(clamp(a, 0, 1.5), 1.5).mul(.2).toVar();
      p.addAssign(vec3(f1.x.add(f2.x), f2.y.add(.25), f1.y).mul(k)); p.subAssign(normalize(c.b.sub(c.a).add(vec3(0, 1e-5, 0))).mul(k.mul(.35).mul(v.oneMinus())));
      vA.assign(vec4(a, v, c.k, c.t)); vB.assign(vec2(c.way, c.own)); return p;
    })();
    const rgba = Fn(() => {
      const a = vA.x.toVar(), v = vA.y.toVar(), k = vA.z.toVar(), t = vA.w.toVar(), life = clamp(float(1).sub(a), 0, 1).toVar();
      // threads run along the sweep: long features on its way, fine ones across the blade
      const w = vB.x.toVar(), grow = clamp(vB.y.div(OPEN), 0, 1).toVar(), n1 = texture(noise, vec2(w.mul(.16), v.mul(.9).add(w.mul(.06)))).x, n2 = texture(noise, vec2(w.mul(.21).sub(ctx.time.mul(.08)), v.mul(2.3).sub(w.mul(.22)))).z, n3 = texture(noise, vec2(w.mul(.46), v.mul(4.1).add(w.mul(.15)).add(.3))).z;
      const n = n1.mul(.5).add(n2.mul(.32)).add(n3.mul(.18)).toVar(), eat = a.mul(1.15).add(v.oneMinus().mul(.42)).sub(.22).toVar(), dens = smoothstep(eat, eat.add(.26), n).toVar(), from = max(eat, .10).toVar(), thread = smoothstep(from.add(.12), from.add(.58), n2.mul(.62).add(n3.mul(.45))).toVar(); // the threads are there from the first moment on, or a fresh blow is a pane of glass
      const tail = exp(max(this.uHold.z.sub(w), 0).mul(-.8)).toVar(), k1 = min(k, 1).mul(pow(grow, .7)).mul(mix(.35, 1, tail)).toVar(), arc = exp(abs(v.sub(.972)).mul(mix(float(-110), float(-58), grow))).mul(smoothstep(0, .8, grow)).toVar(), wide = exp(abs(v.sub(.95)).mul(-8)).toVar(), fresh = exp(a.mul(-9)).toVar(), v3 = v.mul(v).mul(v).toVar(), open = smoothstep(float(1.02).sub(k1), float(1.4).sub(k1), v.add(.36)).toVar(); // a swing begins and ends in a point at the tip, and gets thin and faint with every metre behind the blade: seen from the side, a whole bow of even light would be a dome of glass
      const torn = smoothstep(-.012, .004, this.uEnd.sub(ctx.time.sub(this.uEnd).mul(1.5).min(.14).mul(n2.mul(.8).add(.5))).sub(t)).max(step(ctx.time.sub(this.uEnd), .009));
      // the light lies on the way of the tip. Further in there is hardly more than a breath of it, or it hides the one he fights
      const I = dens.mul(v3).mul(.04).add(thread.mul(v3).mul(.40)).add(wide.mul(dens).mul(thread.mul(.75).add(.25)).mul(.40)).add(arc.mul(dens.mul(.7).add(.3)).mul(2.1).mul(pow(life, 1.4))).add(fresh.mul(v3).mul(.07)).mul(pow(life, 1.25)).mul(k).mul(open).mul(torn).mul(mix(.12, 1, tail)).toVar();
      const col = mix(vec3(.18, .47, 1), vec3(.55, .82, 1), clamp(I.mul(.6).add(arc.mul(.55)).add(fresh.mul(.2)), 0, 1)), edge = smoothstep(0, .06, v).mul(smoothstep(1, .985, v));
      return vec4(col.mul(I).mul(edge).mul(softFade(.12)).mul(1.35), 0);
    })();
    this.trail = soulsOnly(fxMesh('sword_trail', this.ribbon.geometry, fxMaterial('sword_trail', rgba, position, { react: .65 }), ORDER.trail));

    // at rest: a thin sleeve of light round the blade that breathes from guard to tip
    const vG: N = varying(vec3(0), 'vSwG');
    const gpos = Fn(() => { const ax = this.uB.sub(this.uA).toVar(), L = ax.length().toVar(), d = ax.div(max(L, 1e-3)).toVar(), q = positionGeometry.xy.mul(2).toVar(), R = float(.15), y = q.y.mul(L.mul(.5).add(R)), side = normalize(cross(d, cameraPosition.sub(this.uA)).add(vec3(1e-5, 0, 0))); vG.assign(vec3(q.x, y.div(L.mul(.5)), L.mul(.5).div(R))); return this.uA.add(this.uB).mul(.5).add(d.mul(y)).add(side.mul(q.x.mul(R))); })();
    const grgba = Fn(() => { const y = vG.y, over = max(abs(y).sub(1), 0).mul(vG.z), r = vec2(vG.x, over).length().toVar(), along = y.mul(.5).add(.5).toVar(), n = texture(noise, vec2(along.mul(.55).sub(ctx.time.mul(.21)), vG.x.mul(.3).add(ctx.time.mul(.05)))), br = n.x.mul(.75).add(.4), core = exp(r.mul(-13)).mul(.8), halo = exp(r.mul(-4.2)).mul(.23).mul(n.y.mul(.9).add(.45)); const fall = smoothstep(1, .55, r), taper = mix(1, .55, along);
      return vec4(mix(vec3(.34, .62, 1), vec3(.72, .92, 1), core).mul(core.add(halo)).mul(br).mul(fall).mul(taper).mul(this.uI).mul(softFade(.05)), 0); })();
    this.glow = soulsOnly(fxMesh('sword_glow', quads(1), fxMaterial('sword_glow', grgba, gpos, { react: .15 }), ORDER.glow));
  }
  /** `own`: the time of what is in the air, it goes on while a hit-stop holds the blade */
  update(dt: number, own: number) {
    const { rig, ctx } = this, s = rig.sword, loading = ctx.world.flow === 'loading'; if (!rig.ready) return; const d = s.dir, on = rig.ghost(), cut = rig.slash.v;
    this.base.copy(s.seg.base).addScaledVector(d, -.02); this.tip.copy(s.seg.tip).addScaledVector(d, .035); const k = cut * Math.min(1, Math.max(0, (s.speed - 2.5) / 5)), m = this.m.addVectors(this.base, this.tip).multiplyScalar(.5), way = m.distanceTo(this.mid); this.mid.copy(m); if (k > .05) { this.run = ctx.t - this.uEnd.value > .08 ? 0 : this.run + way; this.uEnd.value = ctx.t; } this.ribbon.push(this.base, this.tip, k, ctx.t, this.run); this.trail.visible = this.ribbon.live || loading;
    const h = this.uHold.value as THREE.Vector3; if (dt === 0 && own > 0) { if (h.x !== ctx.t) h.set(ctx.t, 0, 0); h.y += own; } h.z = this.ribbon.way;
    (this.uA.value as THREE.Vector3).copy(s.seg.base); (this.uB.value as THREE.Vector3).copy(s.seg.tip); this.uI.value = on * (1.3 + .2 * Math.sin(ctx.t * 1.7) + cut * 1.3); this.glow.visible = on > .004 || loading;
    // rare motes that peel off the steel
    this.acc += dt * on * (1.6 + cut * Math.min(s.speed, 20) * 3.2); while (this.acc > 1) { this.acc -= 1; const u = .15 + .85 * rng.f(), x = s.seg.base.x + (s.seg.tip.x - s.seg.base.x) * u, y = s.seg.base.y + (s.seg.tip.y - s.seg.base.y) * u, z = s.seg.base.z + (s.seg.tip.z - s.seg.base.z) * u, w = cut * .16, b = .7 + rng.f() * 1.6;
      this.sparks.ps.emit(x + rng.n() * .02, y + rng.n() * .02, z + rng.n() * .02, s.vel.x * w * rng.f() + rng.n() * .1, s.vel.y * w * rng.f() + .1 + rng.f() * .16, s.vel.z * w * rng.f() + rng.n() * .1, .9 + rng.f() * 1.3, .42 * b, .72 * b, 1 * b, .0034 + rng.f() * .004, K.ember, 0, 1.5, 0, rng.f(), 0, 1.5, 0, .3); }
  }
  /** strength of the shared blue light, in candela. In a blow the blade is a hand's breadth from his armour: with more than this he would stand there like a ghost himself */
  light(): number { return this.rig.ghost() * (2.7 + .35 * Math.sin(this.ctx.t * 2.1) + .2 * Math.sin(this.ctx.t * 5.3) + this.rig.slash.v * 2.6); }
}
