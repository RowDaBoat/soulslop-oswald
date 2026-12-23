/**
 * A smooth ribbon behind something that moves fast. Every frame one cross-section (two points) is recorded; the vertex shader runs a time-aware Hermite curve through the
 * recorded frames, `sub` steps between two of them, so that a blade that turns 40 degrees per frame still leaves a clean arc. Nothing is rebuilt on the CPU.
 * Layout, 3 x vec4 per section: point a, time - point b, strength - metres travelled so far, a number of the owner, -, -
 */
import * as THREE from 'three/webgpu';
import { attributeArray, floor, instanceIndex, int, max, min, mix, positionGeometry, uniform, N } from './tsl';
import { grid, hyp, touch } from './util';

const F = 12;
/** a cross-section shorter than this has no direction */
const THIN = 1e-4;

export class Ribbon {
  readonly geometry: THREE.BufferGeometry; private arr: Float32Array; private attr: THREE.BufferAttribute; private data: N; private uHead: N = uniform(0, 'int'); private head = 0; private before = 0; private last = -1; private quiet: number[]; private empty: boolean[]; /** metres the first ribbon has travelled so far, see `curve().way` */ way = 0;
  /** true while any recorded cross-section could still be visible */
  get live() { for (let i = 0; i < this.count; i++) if (this.quiet[i] < this.frames) return true; return false; }
  /** `count` ribbons share one buffer and one draw call; the shader tells them apart by instanceIndex */
  constructor(readonly frames = 48, readonly sub = 5, rows = 1, readonly count = 1, private minStep = 1 / 125) {
    this.arr = new Float32Array(frames * F * count); this.data = attributeArray(this.arr, 'vec4'); this.attr = this.data.value; this.attr.setUsage(THREE.DynamicDrawUsage); this.geometry = grid((frames - 1) * sub, rows, count > 1 ? count : 0); this.quiet = new Array(count).fill(frames); this.empty = new Array(count).fill(true);
  }
  /** opens the section of this frame. Call once per frame, then `set` for every ribbon */
  begin(now: number): void {
    // on fast displays the newest section is moved along until it is worth a new one
    const prev = (this.head + this.frames - 1) % this.frames; if (this.last < 0 || now - this.arr[prev * F + 3] >= this.minStep || now < this.last) this.head = (this.head + 1) % this.frames; this.before = (this.head + this.frames - 1) % this.frames; this.last = now; this.uHead.value = this.head;
  }
  /** a, b = the two ends of the cross-section, k = strength 0..1, own = whatever the owner wants to find again in `curve().own` */
  set(i: number, a: THREE.Vector3, b: THREE.Vector3, k: number, own = 0): void {
    if (this.empty[i]) { for (let f = 0; f < this.frames; f++) this.write(i, f, a, b, 0, this.last - ((this.head - f + this.frames) % this.frames) * .012 - (f === this.head ? 0 : 1e-4), 0, own); if (i === 0) this.way = 0; this.empty[i] = false; this.quiet[i] = this.frames; touch(this.attr, i * this.frames * F, this.frames * F); return; }
    const o = (i * this.frames + this.before) * F, s = this.arr, way = .5 * hyp(a.x + b.x - s[o] - s[o + 4], a.y + b.y - s[o + 1] - s[o + 5], a.z + b.z - s[o + 2] - s[o + 6]);
    this.write(i, this.head, a, b, k, this.last, s[o + 8] + way, own); if (i === 0) this.way = s[o + 8] + way; this.quiet[i] = k > 1e-3 ? 0 : this.quiet[i] + 1; touch(this.attr, (i * this.frames + this.head) * F, F);
  }
  /** for a single ribbon */
  push(a: THREE.Vector3, b: THREE.Vector3, k: number, now: number, own = 0): void { this.begin(now); this.set(0, a, b, k, own); }
  private write(i: number, f: number, a: THREE.Vector3, b: THREE.Vector3, k: number, now: number, way: number, own: number) { const o = (i * this.frames + f) * F, s = this.arr; s[o] = a.x; s[o + 1] = a.y; s[o + 2] = a.z; s[o + 3] = now; s[o + 4] = b.x; s[o + 5] = b.y; s[o + 6] = b.z; s[o + 7] = k; s[o + 8] = way; s[o + 9] = own; }
  /** forget everything: after a teleport or when a pooled ribbon gets a new owner */
  reset(i = -1): void { for (let k = 0; k < this.count; k++) if (i < 0 || i === k) { this.empty[k] = true; this.quiet[k] = this.frames; } }

  /** Vertex shader: cross-section at this vertex. `a`,`b` = its ends, `t` = time it was recorded, `k` = strength, `way` = metres travelled up to there, `own` = the owner's number, `run` = direction of travel of its middle (backwards in time, not normalised).
   *  The cross-section keeps the length it was recorded with: the two curves alone would come closer to each other in the middle of a wide turn, and a blade of light that breathes looks like cloth */
  curve(): { a: N; b: N; t: N; k: N; way: N; own: N; run: N } {
    const n = this.frames, c = positionGeometry.x.mul(n - 1).toVar(), i = min(floor(c), n - 2).toVar(), f = c.sub(i).toVar(), base = this.count > 1 ? int(instanceIndex).mul(n) : int(0);
    const at = (o: number) => { const k = max(0, min(int(i).add(o), n - 1)), j = base.add(this.uHead.sub(k).add(n * 2).mod(n)).mul(3).toVar(); return [this.data.element(j).toVar(), this.data.element(j.add(1)).toVar(), j]; };
    const [a0, b0] = at(-1), [a1, b1, j1] = at(0), [a2, b2, j2] = at(1), [a3, b3] = at(2), f2 = f.mul(f).toVar(), f3 = f2.mul(f).toVar();
    const span = a2.w.sub(a1.w).toVar(), r1 = span.div(min(a2.w.sub(a0.w), -1e-5)).toVar(), r2 = span.div(min(a3.w.sub(a1.w), -1e-5)).toVar();
    const h00 = f3.mul(2).sub(f2.mul(3)).add(1).toVar(), h10 = f3.sub(f2.mul(2)).add(f).toVar(), h01 = f2.mul(3).sub(f3.mul(2)).toVar(), h11 = f3.sub(f2).toVar(), d00 = f2.sub(f).mul(6).toVar(), d10 = f2.mul(3).sub(f.mul(4)).add(1).toVar(), d11 = f2.mul(3).sub(f.mul(2)).toVar();
    const her = (p0: N, p1: N, p2: N, p3: N) => p1.xyz.mul(h00).add(p2.xyz.sub(p0.xyz).mul(r1).mul(h10)).add(p2.xyz.mul(h01)).add(p3.xyz.sub(p1.xyz).mul(r2).mul(h11));
    const run = (p0: N, p1: N, p2: N, p3: N) => p1.xyz.sub(p2.xyz).mul(d00).add(p2.xyz.sub(p0.xyz).mul(r1).mul(d10)).add(p3.xyz.sub(p1.xyz).mul(r2).mul(d11));
    const a = her(a0, a1, a2, a3).toVar(), raw = her(b0, b1, b2, b3).sub(a).toVar(), long = raw.length().toVar(), want = mix(b1.xyz.sub(a1.xyz).length(), b2.xyz.sub(a2.xyz).length(), f), b = a.add(raw.mul(want.div(max(long, THIN)).min(4))).toVar();
    const far = mix(this.data.element(j1.add(2)).xy, this.data.element(j2.add(2)).xy, f).toVar();
    return { a, b, t: mix(a1.w, a2.w, f).toVar(), k: mix(b1.w, b2.w, f).toVar(), way: far.x, own: far.y, run: run(a0, a1, a2, a3).add(run(b0, b1, b2, b3)).toVar() };
  }
}
