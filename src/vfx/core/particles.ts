/**
 * GPU particles. The CPU writes new particles into a small staging buffer, one compute pass copies them into a ring, another one moves everything:
 * gravity, drag, turbulence, bounces on the floor, attraction and swirl around a few moving points. Drawing is up to the owner (see `pack`).
 *
 * Layout, 6 x vec4 per particle:
 *   0  position xyz, age (negative = born later)      1  velocity xyz, life
 *   2  colour rgb (linear, HDR), size (m)             3  kind + cooling / 2, drag (1/s), gravity (m/s2, positive falls), seed 0..1
 *   4  stretch (s of travel) or start angle, turbulence (m/s2), bounce 0..1, size at the end of life relative to the start
 *   5  attractor index, -1 = none, -2 = none and it comes from a fire on the wall: it goes out when that side of the room sinks into the dark; attraction (m/s2), swirl (m/s round the attractor), alpha
 */
import { darkNear } from './sides';
import { touch } from './util';
import * as THREE from 'three/webgpu';
import { Fn, If, N, attributeArray, cos, exp, float, fract, instanceIndex, instancedArray, int, max, mix, select, sin, texture, uint, uniform, uniformArray, vec2, vec3, vec4 } from './tsl';

export const STRIDE = 6;
export const ATTRACTORS = 6;

export class Particles {
  readonly data: N; readonly capacity: number;
  /** xyz = point, w = particles closer than this vanish (0 = never) */
  readonly attractors = Array.from({ length: ATTRACTORS }, () => new THREE.Vector4());
  readonly nodes: N[];
  private stage: Float32Array; private stageAttr: THREE.BufferAttribute; private max: number; private n = 0;
  private uHead = uniform(0, 'uint'); private uDt = uniform(0); private uTime = uniform(0); private spawnNode: N; private simNode: N; private wait = 0; private time = 0;
  /** particles that could not be spawned because the staging buffer was full (should stay 0) */ dropped = 0;

  constructor(capacity: number, maxSpawn: number, flow: THREE.Texture) {
    this.capacity = capacity; this.max = maxSpawn; const data = (this.data = instancedArray(capacity * STRIDE, 'vec4'));
    this.stage = new Float32Array(maxSpawn * STRIDE * 4); const st = attributeArray(this.stage, 'vec4'); this.stageAttr = st.value; this.stageAttr.setUsage(THREE.DynamicDrawUsage); const uAtt = uniformArray(this.attractors, 'vec4');
    this.spawnNode = Fn(() => { const d = this.uHead.add(instanceIndex).mod(uint(capacity)).mul(STRIDE).toVar(), s = instanceIndex.mul(STRIDE).toVar(); for (let k = 0; k < STRIDE; k++) data.element(d.add(k)).assign(st.element(s.add(k))); })().compute(maxSpawn).setName('vfx spawn');
    this.simNode = Fn(() => {
      const i = instanceIndex.mul(STRIDE).toVar(), a = data.element(i).toVar(), b = data.element(i.add(1)).toVar(), dt = this.uDt;
      If(a.w.lessThan(b.w), () => {
        const age = a.w.add(dt).toVar();
        If(age.lessThanEqual(0), () => { data.element(i).assign(vec4(a.xyz, age)); }).Else(() => {
          const c = data.element(i.add(3)).toVar(), d = data.element(i.add(4)).toVar(), e = data.element(i.add(5)).toVar(), p = a.xyz.toVar(), v = b.xyz.toVar();
          v.y.subAssign(c.z.mul(dt));
          If(d.y.greaterThan(0), () => {
            const f = float(.19), o = c.w.mul(3.7), u1 = p.xz.mul(f).add(vec2(this.uTime.mul(.031).add(o), o)), u2 = p.xy.mul(f.mul(1.13)).add(vec2(o, this.uTime.mul(-.043))), u3 = p.zy.mul(f.mul(2.6)).add(vec2(this.uTime.mul(.09), o));
            const q1 = texture(flow, u1).level(0).xy.mul(2).sub(1), q2 = texture(flow, u2).level(0).xy.mul(2).sub(1), q3 = texture(flow, u3).level(0).xy.mul(2).sub(1);
            v.addAssign(vec3(q1.x.add(q2.x), q2.y.add(q3.y.mul(.6)), q1.y.add(q3.x.mul(.6))).mul(d.y.mul(dt)));
          });
          If(e.x.greaterThan(-.5), () => {
            const t = uAtt.element(int(e.x.add(.5))).toVar(), r = t.xyz.sub(p).toVar(), l = max(r.length(), .02).toVar();
            v.addAssign(r.div(l).mul(e.y.mul(dt)));
            If(e.z.abs().greaterThan(.001), () => { const h = max(r.xz.length(), .05), tan = vec3(r.z.negate(), 0, r.x).div(h).mul(e.z), k = float(1).sub(exp(dt.mul(-5))); v.x.assign(mix(v.x, tan.x.add(r.x.mul(1.2)), k)); v.z.assign(mix(v.z, tan.z.add(r.z.mul(1.2)), k)); });
            If(t.w.greaterThan(0).and(l.lessThan(t.w)), () => { age.assign(b.w); });
          });
          If(e.x.lessThan(-1.5), () => { age.assign(select(darkNear(p).greaterThan(.5), b.w, age)); });
          v.mulAssign(exp(c.y.mul(dt).negate())); p.addAssign(v.mul(dt));
          If(d.z.greaterThan(0).and(p.y.lessThan(.012)).and(v.y.lessThan(0)), () => { p.y.assign(.012); const j = fract(sin(age.mul(91.7).add(c.w.mul(437.1))).mul(4371.3)).toVar(); v.y.assign(v.y.negate().mul(d.z).mul(j.mul(.7).add(.55))); const w = j.sub(.5).mul(1.1), cs = cos(w), sn = sin(w); v.xz.assign(vec2(v.x.mul(cs).sub(v.z.mul(sn)), v.x.mul(sn).add(v.z.mul(cs))).mul(.68)); });
          data.element(i).assign(vec4(p, age)); data.element(i.add(1)).assign(vec4(v, b.w));
        });
      });
    })().compute(capacity).setName('vfx move');
    // everything starts dead: age 1, life 0
    const arr = (data.value as THREE.BufferAttribute).array as Float32Array; for (let i = 0; i < capacity; i++) arr[i * STRIDE * 4 + 3] = 1;
    this.nodes = [this.spawnNode, this.simNode];
  }

  /** queue one particle. Arguments in the order of the layout above */
  emit(px: number, py: number, pz: number, vx: number, vy: number, vz: number, life: number, r: number, g: number, b: number, size: number, kind: number, cooling: number, drag: number, gravity: number, seed: number,
    stretch = 0, curl = 0, bounce = 0, grow = 1, attractor = -1, attract = 0, swirl = 0, alpha = 1, delay = 0): void {
    if (this.n >= this.max) { this.dropped++; return; }
    const o = this.n++ * STRIDE * 4, s = this.stage;
    s[o] = px; s[o + 1] = py; s[o + 2] = pz; s[o + 3] = -delay; s[o + 4] = vx; s[o + 5] = vy; s[o + 6] = vz; s[o + 7] = life; s[o + 8] = r; s[o + 9] = g; s[o + 10] = b; s[o + 11] = size;
    s[o + 12] = kind + Math.min(cooling, .99) * .5; s[o + 13] = drag; s[o + 14] = gravity; s[o + 15] = seed; s[o + 16] = stretch; s[o + 17] = curl; s[o + 18] = bounce; s[o + 19] = grow; s[o + 20] = attractor; s[o + 21] = attract; s[o + 22] = swirl; s[o + 23] = alpha;
  }

  /** kills everything on the next update */
  clear(): void { this.n = 0; this.wait = 1e3; }

  /** adds the passes of this frame to `list`. While hidden only the clock runs, the missed time is caught up later. */
  update(dt: number, list: N[], visible = true): void {
    this.time = (this.time + dt) % 1000; this.wait += dt; if (!visible) { this.n = 0; return; }
    this.uDt.value = this.wait; this.uTime.value = this.time; this.wait = 0; if (this.uDt.value > 0) list.push(this.simNode);
    if (this.n) { this.spawnNode.count = this.n; this.stageAttr.updateRanges.length = 0; touch(this.stageAttr, 0, this.n * STRIDE * 4); this.uHead.value = this.cursor; this.cursor = (this.cursor + this.n) % this.capacity; this.n = 0; list.push(this.spawnNode); }
  }
  private cursor = 0;

  /** the six vectors of the particle of this instance, for a vertex shader */
  pack(): N[] { const i = instanceIndex.mul(STRIDE); return [0, 1, 2, 3, 4, 5].map(k => this.data.element(i.add(k)).toVar()); }
}
