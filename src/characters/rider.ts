/**
 * Worn cloth that lies on a simulated one: the knight's mantle on his cape. It is skinned, so it follows the shoulders. The cape swings away from the back, and without this it swallows the torn edge of the mantle.
 * Every frame, after the cape has moved: vertices of the loose lower part that lie less than GAP outside the cape are lifted off it, outwards from the axis of the body. Nothing is simulated: the same pose and the same cape give the same picture.
 */
import * as THREE from 'three/webgpu';
import type { Cloth } from './cloth';
import type { Rig } from './rig';
import { restReader } from './model';
import { vRot, vRotInv } from './qmath';

/** m at human scale: how far the loose edge stays above the cape, and the most it is lifted */
const GAP = .006, MOST = .075;
const smooth = (a: number, b: number, x: number): number => { const t = Math.min(1, Math.max(0, (x - a) / (b - a))); return t * t * (3 - 2 * t); };
const W = new Float64Array(9);

export class Rider {
  private readonly pos: THREE.BufferAttribute; private readonly at: Int32Array; private readonly bind: Float32Array; private readonly free: Float32Array; private readonly twin: Int32Array; private readonly near: Int32Array[] = [];
  private readonly bone: Int16Array; private readonly weight: Float64Array; private readonly off: Float64Array; private readonly out: Float64Array;
  private readonly mate: Int32Array; private readonly lift: Float64Array; private readonly next: Float64Array; private readonly dir: Float64Array; private readonly P: Float32Array; private readonly N: Float32Array; private readonly cols: number; private readonly rows: number;

  /** from, to: heights in the rest pose between which the cloth gets loose. Above lie strap, clasps and plates */
  constructor(private readonly rig: Rig, model: THREE.Object3D, mesh: THREE.SkinnedMesh, below: Cloth, from: number, to: number) {
    const G = mesh.geometry, old = G.attributes.position, ix = G.index!, { skinIndex: si, skinWeight: sw } = G.attributes, read = restReader(mesh, model), V = new THREE.Vector3(), pick: number[] = [], rest: number[] = [], place = new Map<number, number>();
    const own = new Float32Array(old.count * 3); for (let i = 0; i < old.count; i++) { own[i * 3] = old.getX(i); own[i * 3 + 1] = old.getY(i); own[i * 3 + 2] = old.getZ(i); read(i, V); if (V.y < from && V.z < 0) { place.set(i, pick.length); pick.push(i); rest.push(V.x, V.y, V.z); } }
    this.pos = new THREE.BufferAttribute(own, 3).setUsage(THREE.DynamicDrawUsage) as THREE.BufferAttribute; G.setAttribute('position', this.pos);
    const n = pick.length, C = below.mesh.geometry.attributes, uv = C.uv; let c = 1; while (c < uv.count && Math.abs(uv.getY(c) - uv.getY(0)) < 1e-4) c++; this.cols = c; this.rows = uv.count / c; this.P = C.position.array as Float32Array; this.N = C.normal.array as Float32Array;
    this.at = Int32Array.from(pick); this.bind = new Float32Array(n * 3); this.free = new Float32Array(n); this.twin = new Int32Array(n); this.bone = new Int16Array(n * 4); this.weight = new Float64Array(n * 4); this.off = new Float64Array(n * 12); this.out = new Float64Array(n * 12);
    this.mate = new Int32Array(n).fill(-1); this.lift = new Float64Array(n); this.next = new Float64Array(n); this.dir = new Float64Array(n * 3);
    const first = new Map<string, number>(), bones = mesh.skeleton.bones.map(b => rig.need(b.name));
    pick.forEach((i, k) => {
      const x = rest[k * 3], y = rest[k * 3 + 1], z = rest[k * 3 + 2], l = Math.hypot(x, z + .02) || 1; this.bind.set(own.subarray(i * 3, i * 3 + 3), k * 3); this.free[k] = 1 - smooth(to, from, y);
      for (let b = 0; b < 4; b++) { const j = this.bone[k * 4 + b] = bones[si.getComponent(i, b)]; this.weight[k * 4 + b] = sw.getComponent(i, b); W[0] = x - rig.restMP[j * 3]; W[1] = y - rig.restMP[j * 3 + 1]; W[2] = z - rig.restMP[j * 3 + 2]; vRotInv(this.off, (k * 4 + b) * 3, rig.restMQ, j * 4, W, 0); W[0] = x / l; W[1] = 0; W[2] = (z + .02) / l; vRotInv(this.out, (k * 4 + b) * 3, rig.restMQ, j * 4, W, 0); }
      const key = [x, y, z].map(q => Math.round(q * 5e3)).join(); const f = first.get(key); this.twin[k] = f ?? k; if (f === undefined) first.set(key, k); // the seams of the texture split vertices: they move together
    });
    const sets = pick.map(() => new Set<number>()); for (let t = 0; t < ix.count; t += 3) for (let e = 0; e < 3; e++) { const p = place.get(ix.getX(t + e)), q = place.get(ix.getX(t + (e + 1) % 3)); if (p === undefined || q === undefined) continue; const a = this.twin[p], b = this.twin[q]; if (a !== b) { sets[a].add(b); sets[b].add(a); } }
    for (const s of sets) this.near.push(Int32Array.from(s));
  }
  /** the body has been put somewhere: look for the nearest points of the cape everywhere */
  forget(): void { this.mate.fill(-1); }

  draw(): void {
    const { rig, at, bind, free, twin, near, bone, weight, off, out, mate, lift, next, dir, P, N, cols: C, rows: R } = this, n = at.length, o = this.pos.array as Float32Array;
    for (let k = 0; k < n; k++) {
      lift[k] = 0; if (twin[k] !== k) continue; let x = 0, y = 0, z = 0, u = 0, v = 0, w = 0;
      for (let b = 0; b < 4; b++) { const g = weight[k * 4 + b]; if (g <= 0) continue; const j = bone[k * 4 + b]; vRot(W, 0, rig.mq, j * 4, off, (k * 4 + b) * 3); x += (rig.mp[j * 3] + W[0]) * g; y += (rig.mp[j * 3 + 1] + W[1]) * g; z += (rig.mp[j * 3 + 2] + W[2]) * g; vRot(W, 0, rig.mq, j * 4, out, (k * 4 + b) * 3); u += W[0] * g; v += W[1] * g; w += W[2] * g; }
      const l = Math.sqrt(u * u + v * v + w * w) || 1; dir[k * 3] = u /= l; dir[k * 3 + 1] = v /= l; dir[k * 3 + 2] = w /= l;
      // nearest point of the cape: downhill from the one of the last frame
      let m = mate[k], best = Infinity;
      if (m < 0) for (let j = 0; j < C * R; j++) { const d = (P[j * 3] - x) ** 2 + (P[j * 3 + 1] - y) ** 2 + (P[j * 3 + 2] - z) ** 2; if (d < best) { best = d; m = j; } }
      else { best = (P[m * 3] - x) ** 2 + (P[m * 3 + 1] - y) ** 2 + (P[m * 3 + 2] - z) ** 2; for (let go = true; go;) { go = false; const r = Math.floor(m / C), c = m % C; for (let a = Math.max(0, r - 1); a <= Math.min(R - 1, r + 1); a++) for (let b = Math.max(0, c - 2); b <= Math.min(C - 1, c + 2); b++) { const j = a * C + b, d = (P[j * 3] - x) ** 2 + (P[j * 3 + 1] - y) ** 2 + (P[j * 3 + 2] - z) ** 2; if (d < best - 1e-12) { best = d; m = j; go = true; } } } }
      mate[k] = m; const c = m % C; if (c === 0 || c === C - 1) continue; // beside the cape
      const e = m * 3; let up = N[e] * u + N[e + 1] * v + N[e + 2] * w; const s = up < 0 ? -1 : 1; up = Math.max(.45, up * s); const h = ((x - P[e]) * N[e] + (y - P[e + 1]) * N[e + 1] + (z - P[e + 2]) * N[e + 2]) * s;
      if (h < GAP && h > -MOST) lift[k] = Math.min(MOST, (GAP - h) / up);
    }
    // what is lifted takes its surroundings along
    for (let pass = 0; pass < 3; pass++) { for (let k = 0; k < n; k++) { if (twin[k] !== k) continue; const a = near[k]; let s = 0; for (let j = 0; j < a.length; j++) s += lift[a[j]]; next[k] = Math.max(lift[k], a.length ? s / a.length : 0); } for (let k = 0; k < n; k++) lift[k] = next[k]; }
    for (let k = 0; k < n; k++) {
      const t = twin[k], l = lift[t] * free[t], i = at[k] * 3; let x = 0, y = 0, z = 0;
      if (l > 1e-5) for (let b = 0; b < 4; b++) { const g = weight[t * 4 + b]; if (g <= 0) continue; const j = bone[t * 4 + b]; vRotInv(W, 0, rig.mq, j * 4, dir, t * 3); vRot(W, 3, rig.restMQ, j * 4, W, 0); x += W[3] * g; y += W[4] * g; z += W[5] * g; } // back into the rest pose
      o[i] = bind[k * 3] + x * l; o[i + 1] = bind[k * 3 + 1] + y * l; o[i + 2] = bind[k * 3 + 2] + z * l;
    }
    this.pos.needsUpdate = true;
  }
}
