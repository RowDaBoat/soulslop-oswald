/**
 * The body as the cloth feels it. Measured from the vertices of whatever model is loaded, so a cape lies on the real back plate:
 *  - the trunk is a tube of 18 slices, each with its own outline (distance from the axis in 32 directions), bending with the spine;
 *  - below the belt that outline is made anew every frame from skinned vertices: the hem of the mail and the tassets swing with the thighs;
 *  - single thorns on the back and studs on the hem are soft humps in it, so that a cloth hangs over their tips instead of being pierced;
 *  - thighs, calves, feet, upper arms and forearms are round cones, knee and elbow plates and heels balls;
 *  - the shield is a thin curved sheet with the outline of the real one.
 * Everything is kept in world space for the beginning and the end of the frame; the solver asks for positions in between.
 */
import * as THREE from 'three/webgpu';
import type { Stand } from './procedural';
import { restReader } from './model';
import { clamp, len2, qNormalize, vRot, vRotInv, type Arr } from './qmath';
import type { Rig } from './rig';

export const SLICES = 18, SIDES = 32;
/** monotonous stand-in for the angle of (x, z), 0..4, without trigonometry */
export function diamond(x: number, z: number): number { const s = Math.abs(x) + Math.abs(z); if (s < 1e-12) return 0; const c = x / s; return z >= 0 ? 1 - c : 3 + c; }

export interface Limb { name: string; bone: number; /** ends in the frame of the bone, radii in metres at human scale */ a: Arr; b: Arr; ra: number; rb: number }
/** The shield in the frame of its socket (contract: +Y up, +Z out of its face), metres at human scale */
export interface Plate {
  bone: number;
  /** middle of the outline */
  mid: Arr;
  /** height of the sheet above the socket's plane at (x, y), counted from the middle: b0 + b1 x + b2 y + b3 x^2 + b4 y^2 */
  bow: Arr;
  /** distance of the rim in SIDES directions, twice over: radius() reads it like two equal slices. far = the largest */
  rim: Float64Array; far: number;
}
const SKIP = /^(Cloth_|Sword|Shield|Mace|Flask)/;
const TRUNK = /^(pelvis|spine_0[123]|clavicle_[lr])$/, HEM = /^(pelvis|thigh_[lr]|tasset_[fb]_[lr])$/;
const LIMBS: [string, string, RegExp][] = (['l', 'r'] as const).flatMap(s => [
  [`thigh_${s}`, `calf_${s}`, new RegExp(`^(thigh|poleyn)_${s}$`)], [`calf_${s}`, `foot_${s}`, new RegExp(`^calf_${s}$`)], [`foot_${s}`, `ball_${s}`, new RegExp(`^(foot|ball)_${s}$`)],
  [`upperarm_${s}`, `lowerarm_${s}`, new RegExp(`^upperarm_${s}$`)], [`lowerarm_${s}`, `hand_${s}`, new RegExp(`^(lowerarm|couter)_${s}$`)],
] as [string, string, RegExp][]);

const BALLS = /^(poleyn|couter)_[lr]$/;

export class Colliders {
  readonly limbs: Limb[] = []; readonly plate: Plate | null;
  /** limb ends in world space, 6 numbers each: at the beginning of the frame, at its end */
  readonly from: Float64Array; readonly to: Float64Array;
  /** slices: centre (3), right (3), up (3), front (3) in world space. The axes are unit vectors. The last one is not a slice but the shield */
  readonly sliceFrom = new Float64Array(SLICES * 12 + 12); readonly sliceTo = new Float64Array(SLICES * 12 + 12);
  /** outline of every slice at the beginning and the end of the frame, metres at human scale. 0 = nothing there. Only the first `low` slices change */
  readonly outlineFrom = new Float64Array(SLICES * SIDES); readonly outlineTo = new Float64Array(SLICES * SIDES); private readonly fixed = new Float64Array(SLICES * SIDES); low = 0;
  /** where the open lower edge is in each direction, in slices: what hangs below it may slip in under it */
  readonly edge = new Float64Array(SIDES);
  /** The same without the tassets, for a cloth that was modelled below them: hips, mail and thighs carry it, the plates hang over it */
  readonly bareFrom = new Float64Array(SLICES * SIDES); readonly bareTo = new Float64Array(SLICES * SIDES); readonly bareEdge = new Float64Array(SIDES); private readonly hPlate: Uint8Array;
  // vertices of the hem: bones, weights, offsets. The studs on it come last, they count only when the cloths have been made
  private hems: number; private readonly plain: number; private readonly hBone: Int16Array; private readonly hW: Float64Array; private readonly hOff: Float64Array;
  /** height between two slices, human scale */
  readonly gap: number;
  /** rest pose: centre of each slice in character space, and which two bones carry it */
  readonly rest = new Float64Array(SLICES * 3); private readonly boneA = new Int16Array(SLICES); private readonly boneB = new Int16Array(SLICES); private readonly mix = new Float64Array(SLICES);
  /** the slices in character space for the present pose, laid out like sliceTo, and the first one that does not simply stand on the hips */
  private readonly local = new Float64Array(SLICES * 12); private bent = 0;
  scale = 1;
  /** largest radius of the trunk in this frame, human scale */
  widest = 0; private broad = 0; private last = 0;
  /** vertices of the trunk and of the tassets in the rest pose, kept until the cloths are made */
  private skin: number[] = []; private plates: number[] = [];

  constructor(private readonly rig: Rig, model: THREE.Object3D) {
    const groups = new Map<string, number[]>(), trunk: number[] = [], hem: Hem[] = [], V = new THREE.Vector3(), belt = rig.restMP[rig.need('pelvis') * 3 + 1];
    const put = (bone: string) => { for (const [name, , who] of LIMBS) if (who.test(bone)) { let g = groups.get(name); if (!g) groups.set(name, g = []); g.push(V.x, V.y, V.z); } if (BALLS.test(bone)) { let g = groups.get(bone); if (!g) groups.set(bone, g = []); g.push(V.x, V.y, V.z); } };
    model.traverse(o => {
      const m = o as THREE.SkinnedMesh; if (!m.isMesh) return; let holder = ''; for (let p: THREE.Object3D | null = o; p && p !== model; p = p.parent) { if (SKIP.test(p.name)) return; if (!holder && (p as THREE.Bone).isBone) holder = p.name; }
      const read = restReader(m, model), n = m.geometry.attributes.position.count;
      if (m.isSkinnedMesh) {
        const { skinIndex: si, skinWeight: sw } = m.geometry.attributes, bones = m.skeleton.bones;
        for (let i = 0; i < n; i++) {
          let b = 0, w = -1; for (let k = 0; k < 4; k++) { const x = sw.getComponent(i, k); if (x > w) { w = x; b = si.getComponent(i, k); } } read(i, V); const name = bones[b]?.name ?? ''; put(name); const loose = (V.y < belt + .06 || name.startsWith('tasset')) && HEM.test(name) && !(w > .9 && (name === 'pelvis' || name.startsWith('thigh'))); // a leg by itself is a cone, the belt never moves
          if (loose) hem.push({ x: V.x, y: V.y, z: V.z, bones: [0, 1, 2, 3].map(k => rig.idx(bones[si.getComponent(i, k)]?.name ?? '')), weights: [0, 1, 2, 3].map(k => sw.getComponent(i, k)) }); else if (TRUNK.test(name)) trunk.push(V.x, V.y, V.z);
        }
      } else if (holder) for (let i = 0; i < n; i++) { read(i, V); put(holder); if (TRUNK.test(holder)) trunk.push(V.x, V.y, V.z); }
    });
    const chosen = this.fitTrunk(trunk, hem); this.skin = trunk; this.gap = chosen.gap; const studs = this.hems = chosen.hem.length; this.hBone = new Int16Array(this.hems * 4); this.hW = new Float64Array(this.hems * 4); this.hOff = new Float64Array(this.hems * 12); const plate = (h: Hem) => h.bones.reduce((s, b, k) => s + (b >= 0 && rig.names[b].startsWith('tasset') ? h.weights[k] : 0), 0) > .3; this.hPlate = Uint8Array.from(chosen.hem, h => plate(h) ? 1 : 0); for (const h of hem) if (plate(h)) this.plates.push(h.x, h.y, h.z);
    chosen.hem.forEach((h, i) => { let sum = 0; h.bones.forEach((b, k) => { if (b >= 0) sum += h.weights[k]; }); h.bones.forEach((b, k) => { this.hBone[i * 4 + k] = b; this.hW[i * 4 + k] = b < 0 || !sum ? 0 : h.weights[k] / sum; if (b < 0) return; W[0] = h.x - rig.restMP[b * 3]; W[1] = h.y - rig.restMP[b * 3 + 1]; W[2] = h.z - rig.restMP[b * 3 + 2]; vRotInv(this.hOff, (i * 4 + k) * 3, rig.restMQ, b * 4, W, 0); }); });
    this.hems = this.plain = chosen.plain; this.broad = Math.max(...this.fixed); this.swing(rig.restMQ, rig.restMP); this.outlineFrom.set(this.outlineTo); this.bareFrom.set(this.bareTo);
    this.done = () => { this.hems = studs; this.skin = []; this.plates = []; this.swing(rig.restMQ, rig.restMP); this.outlineFrom.set(this.outlineTo); this.bareFrom.set(this.bareTo); };
    for (const [a, b] of LIMBS) this.fitLimb(a, b, groups.get(a) ?? []); for (const [name, v] of groups) if (BALLS.test(name)) this.fitBall(name, v);
    // the heel lies behind the ankle, where the cone of the foot does not reach: it would come through a cape that lies over a kneeling or falling man
    for (const s of ['l', 'r']) { const a = rig.need(`foot_${s}`) * 3, v = groups.get(`foot_${s}`) ?? []; this.fitBall(`foot_${s}`, v.filter((_, k) => { const z = v[k - k % 3 + 2] - rig.restMP[a + 2], y = v[k - k % 3 + 1] - rig.restMP[a + 1]; return z < 0 && z > -.09 && y < -.01; })); }
    this.from = new Float64Array(this.limbs.length * 6); this.to = new Float64Array(this.limbs.length * 6); this.plate = this.fitPlate(model);
  }

  private fitPlate(model: THREE.Object3D): Plate | null {
    const node = model.getObjectByName('Shield'), r = this.rig, bone = r.idx('shield_l'); if (!node || bone < 0) return null;
    const P: number[] = [], V = new THREE.Vector3(), o: Arr = new Float64Array(6);
    node.traverse(m => { if (!(m as THREE.Mesh).isMesh) return; const read = restReader(m as THREE.Mesh, model), n = (m as THREE.Mesh).geometry.attributes.position.count; for (let i = 0; i < n; i++) { read(i, V); o[0] = V.x - r.restMP[bone * 3]; o[1] = V.y - r.restMP[bone * 3 + 1]; o[2] = V.z - r.restMP[bone * 3 + 2]; vRotInv(o, 3, r.restMQ, bone * 4, o, 0); P.push(o[3], o[4], o[5]); } });
    if (P.length < 150) return null; const span = (k: number) => { let a = Infinity, b = -Infinity; for (let i = k; i < P.length; i += 3) { a = Math.min(a, P[i]); b = Math.max(b, P[i]); } return [a, b]; }, [x0, x1] = span(0), [y0, y1] = span(1), mid: Arr = Float64Array.of((x0 + x1) / 2, (y0 + y1) / 2, 0);
    // The sheet through most of the vertices, found again and again without those that are too far from it: straps, grip and boss
    const zs = P.filter((_, i) => i % 3 === 2).sort((a, b) => a - b), B: Arr = new Float64Array(5); B[0] = zs[zs.length >> 1]; const at = (x: number, y: number) => B[0] + B[1] * x + B[2] * y + B[3] * x * x + B[4] * y * y;
    for (let round = 0; round < 8; round++) {
      const M = Array.from({ length: 5 }, () => new Float64Array(6)), near = round < 3 ? .07 : .03; for (let i = 0; i < P.length; i += 3) { const x = P[i] - mid[0], y = P[i + 1] - mid[1], z = P[i + 2]; if (Math.abs(z - at(x, y)) > near) continue; const t = [1, x, y, x * x, y * y, z]; for (let a = 0; a < 5; a++) for (let b = 0; b < 6; b++) M[a][b] += t[a] * t[b]; }
      for (let a = 0; a < 5; a++) { M[a][a] += 1e-6; for (let b = 0; b < 5; b++) { if (b === a) continue; const f = M[b][a] / M[a][a]; for (let c = a; c < 6; c++) M[b][c] -= M[a][c] * f; } } for (let a = 0; a < 5; a++) B[a] = M[a][5] / M[a][a];
    }
    const rim = new Float64Array(SIDES * 2); let far = 0; for (let i = 0; i < P.length; i += 3) { const x = P[i] - mid[0], y = P[i + 1] - mid[1]; if (Math.abs(P[i + 2] - at(x, y)) > .035) continue; const d = len2(x, y), a = Math.round(diamond(x, y) / 4 * SIDES) % SIDES; if (d > rim[a]) rim[a] = d; if (d > far) far = d; }
    for (let a = 0; a < SIDES; a++) rim[SIDES + a] = rim[a] = rim[a] || Math.max(rim[(a + 1) % SIDES], rim[(a + SIDES - 1) % SIDES]); return { bone, mid, bow: B, rim, far };
  }

  private fitTrunk(v: number[], hem: Hem[]): { gap: number; hem: Hem[]; plain: number } {
    const r = this.rig, y = (b: string) => r.restMP[r.need(b) * 3 + 1], z = (b: string) => r.restMP[r.need(b) * 3 + 2], names = ['pelvis', 'spine_01', 'spine_02', 'spine_03', 'neck_01'];
    const ends = hem.map(h => h.y).sort((a, b) => a - b), lowest = ends.length > 50 ? ends[Math.floor(ends.length * .02)] : 9;
    const y0 = Math.min(y('pelvis') - .17, Math.max(y('pelvis') - .42, lowest - .02)), y1 = y('neck_01') + .015, gap = (y1 - y0) / (SLICES - 1), ys = names.map(y), zs = names.map(z), closed = y('pelvis') - .1; 
    // the slices that are made anew every frame: up to the belt, or to the highest strap or buckle that swings with a tasset
    let high = y('pelvis') + .05 - .6 * gap; for (const h of hem) if (h.bones.some((b, k) => b >= 0 && h.weights[k] > .5 && r.names[b].startsWith('tasset'))) high = Math.max(high, h.y); this.low = Math.min(SLICES - 1, Math.floor((high - y0) / gap + .6) + 1);
    for (let s = 0; s < SLICES; s++) {
      const h = y0 + gap * s; let k = 0; while (k < 3 && h > (ys[k] + ys[k + 1]) / 2 + .02) k++; // the bone whose middle is closest
      const mid = (i: number) => (ys[i] + ys[i + 1]) / 2; let a = k, b = k, m = 0; const c = mid(k);
      if (h > c && k < 3) { b = k + 1; m = (h - c) / (mid(k + 1) - c); } else if (h < c && k > 0) { a = k - 1; b = k; m = (h - mid(k - 1)) / (c - mid(k - 1)); }
      this.boneA[s] = r.need(names[a]); this.boneB[s] = r.need(names[b]); this.mix[s] = Math.min(1, Math.max(0, m));
      let zc = zs[0]; for (let i = 0; i < 4; i++) if (h >= ys[i]) zc = zs[i] + (zs[i + 1] - zs[i]) * Math.min(1, (h - ys[i]) / (ys[i + 1] - ys[i]));
      // centre between belly and back, not on the spine
      let lo = Infinity, hi = -Infinity; for (let i = 0; i < v.length; i += 3) if (Math.abs(v[i + 1] - h) < gap * .8 && Math.abs(v[i]) < .06) { lo = Math.min(lo, v[i + 2]); hi = Math.max(hi, v[i + 2]); }
      this.rest[s * 3] = 0; this.rest[s * 3 + 1] = h; this.rest[s * 3 + 2] = h > closed && hi > lo + .05 ? (lo + hi) / 2 : zc;
    }
    const hips = r.need('pelvis'); this.bent = SLICES; for (let s = SLICES - 1; s >= 0; s--) if (this.boneA[s] !== hips || (this.boneB[s] !== hips && this.mix[s] > 0)) this.bent = s;
    // outline: nearly the outermost vertex in every direction. Spikes are few vertices, the plate below them is what the cloth lies on
    const bins: number[][] = Array.from({ length: SLICES * SIDES }, () => []), loose: { d: number; h: Hem }[][] = Array.from({ length: SLICES * SIDES }, () => []);
    const where = (px: number, py: number, pz: number) => { const s = Math.round((py - y0) / gap); if (s < 0 || s >= SLICES) return -1; const dz = pz - this.rest[s * 3 + 2]; dist = Math.hypot(px, dz); return dist < .03 || dist > .42 ? -1 : s * SIDES + Math.round(diamond(px, dz) / 4 * SIDES) % SIDES; }; let dist = 0;
    for (let i = 0; i < v.length; i += 3) { const k = where(v[i], v[i + 1], v[i + 2]); if (k >= 0) bins[k].push(dist); }
    for (const h of hem) { const k = where(h.x, h.y, h.z); if (k >= 0) loose[k].push({ d: dist, h }); }
    const O = this.fixed, raw = new Float64Array(O.length), open = (s: number) => y0 + gap * s < closed;
    for (let i = 0; i < raw.length; i++) { const b = bins[i].sort((p, q) => p - q); raw[i] = b.length >= 3 ? b[Math.floor((b.length - 1) * .88)] : 0; }
    for (let pass = 0; pass < 12; pass++) for (let s = 0; s < SLICES; s++) if (!open(s)) for (let a = 0; a < SIDES; a++) { // close gaps from the neighbours
      const i = s * SIDES + a; if (raw[i] > 0) continue; let sum = 0, n = 0; for (const [ds, da] of [[0, 1], [0, -1], [1, 0], [-1, 0]]) { const t = s + ds; if (t < 0 || t >= SLICES) continue; const x = raw[t * SIDES + (a + da + SIDES) % SIDES]; if (x > 0) { sum += x; n++; } } if (n) raw[i] = sum / n;
    }
    for (let i = 0; i < raw.length; i++) if (!(raw[i] > 0)) raw[i] = open(Math.floor(i / SIDES)) ? 0 : .13;
    for (let s = 0; s < SLICES; s++) for (let a = 0; a < SIDES; a++) { const own = raw[s * SIDES + a], at = (t: number, b: number) => raw[Math.min(SLICES - 1, Math.max(0, t)) * SIDES + (b + SIDES) % SIDES] || own; O[s * SIDES + a] = own ? own * .4 + (at(s, a - 1) + at(s, a + 1)) * .2 + (at(s - 1, a) + at(s + 1, a)) * .1 : 0; }
    const most: Hem[] = [], studs: Hem[] = []; for (const b of loose) if (b.length) { b.sort((p, q) => p.d - q.d); const own = b[Math.floor((b.length - 1) * .88)], top = b[b.length - 1]; most.push(own.h); if (top.d > own.d + .006) studs.push(top.h); }
    this.outlineTo.set(O); this.bareTo.set(O); return { gap, hem: [...most, ...studs], plain: most.length };
  }

  /** The slices for a pose, in character space: rotation since the rest pose of both bones, blended, and the centre carried along by both */
  private frames(mq: Arr, mp: Arr): void {
    const r = this.rig, L = this.local;
    for (let s = 0; s < SLICES; s++) {
      const a = this.boneA[s], b = this.boneB[s], m = this.mix[s], o = s * 12;
      qInvRest(r, mq, a, W, 4); qInvRest(r, mq, b, W, 8); const sg = W[4] * W[8] + W[5] * W[9] + W[6] * W[10] + W[7] * W[11] < 0 ? -1 : 1; for (let c = 0; c < 4; c++) W[12 + c] = W[4 + c] * (1 - m) + W[8 + c] * m * sg; qNormalize(W, 12);
      for (let c = 0; c < 3; c++) { W[16 + c] = this.rest[s * 3 + c] - r.restMP[a * 3 + c]; W[20 + c] = this.rest[s * 3 + c] - r.restMP[b * 3 + c]; } vRot(W, 24, W, 4, W, 16); vRot(W, 28, W, 8, W, 20);
      for (let c = 0; c < 3; c++) { L[o + c] = (mp[a * 3 + c] + W[24 + c]) * (1 - m) + (mp[b * 3 + c] + W[28 + c]) * m; W[16] = c === 0 ? 1 : 0; W[17] = c === 1 ? 1 : 0; W[18] = c === 2 ? 1 : 0; vRot(L, o + 3 + c * 3, W, 12, W, 16); }
    }
  }
  /** The outline below the belt for a pose: every vertex of the hem raises the outline where it is, and a little less around it, so nothing jumps when it wanders on to the next direction. Studs stand alone: they get a soft hump */
  private swing(mq: Arr, mp: Arr): void {
    this.frames(mq, mp); const L = this.local, bent = this.bent;
    const r = this.rig, p = this.boneA[0], T = this.outlineTo, U = this.bareTo, { hBone, hW, hOff, hPlate, low, rest, plain } = this, ig = 1 / this.gap, up = r.restMP[p * 3 + 1] - rest[1], fore = r.restMP[p * 3 + 2], side = r.restMP[p * 3]; let wide = this.broad; for (let i = 0; i < low * SIDES; i++) T[i] = U[i] = this.fixed[i];
    qInvRest(r, mq, p, W, 4);
    for (let i = 0; i < this.hems; i++) {
      let x = 0, y = 0, z = 0; for (let k = i * 4; k < i * 4 + 4; k++) { const w = hW[k]; if (w <= 0) continue; const j = hBone[k]; vRot(W, 0, mq, j * 4, hOff, k * 3); x += (mp[j * 3] + W[0]) * w; y += (mp[j * 3 + 1] + W[1]) * w; z += (mp[j * 3 + 2] + W[2]) * w; }
      W[0] = x - mp[p * 3]; W[1] = y - mp[p * 3 + 1]; W[2] = z - mp[p * 3 + 2]; vRotInv(W, 8, W, 4, W, 0); const h0 = (W[9] + up) * ig; if (h0 < -1.5 || h0 > low + 1) continue;
      // At the belt the slices follow the spine as well, which may be twisted and bent far away from the hips: look at the vertex the way the cloth will (Cloth.trunk).
      // Where a bend squeezes the slices it may fit into two of them, and the cloth may look into either
      const belt = h0 >= bent - 1, stud = i >= plain, plate = hPlate[i] === 1, c0 = h0 > 0 ? Math.floor(h0) : 0, first = belt ? Math.max(0, c0 - 2) : c0, last = belt ? Math.min(SLICES - 2, c0 + 2) : c0;
      for (let c = first; c <= last; c++) {
        let h = h0, dx = 0, dz = 0;
        if (belt) {
          const q = c * 12, j = q + 12, lo = (x - L[q]) * L[q + 6] + (y - L[q + 1]) * L[q + 7] + (z - L[q + 2]) * L[q + 8], hi = (L[j] - x) * L[j + 6] + (L[j + 1] - y) * L[j + 7] + (L[j + 2] - z) * L[j + 8]; if (lo < 0 || hi < 0 || lo + hi < 1e-9) continue;
          const e = lo / (lo + hi), f = 1 - e, ox = x - L[q] * f - L[j] * e, oy = y - L[q + 1] * f - L[j + 1] * e, oz = z - L[q + 2] * f - L[j + 2] * e; h = c + e; if (h > low + .5) continue;
          dx = ox * (L[q + 3] * f + L[j + 3] * e) + oy * (L[q + 4] * f + L[j + 4] * e) + oz * (L[q + 5] * f + L[j + 5] * e); dz = ox * (L[q + 9] * f + L[j + 9] * e) + oy * (L[q + 10] * f + L[j + 10] * e) + oz * (L[q + 11] * f + L[j + 11] * e);
        } else { const e = h > 0 ? h - c : 0; dx = W[8] + side; dz = W[10] + fore - rest[c * 3 + 2] * (1 - e) - rest[c * 3 + 5] * e; }
        const d = Math.sqrt(dx * dx + dz * dz); if (d < .04) continue; if (d > wide) wide = d;
        const a = diamond(dx, dz) * (SIDES / 4), s1 = Math.min(low - 1, Math.floor(h + 2)), b0 = Math.ceil(a - 2), b1 = Math.floor(a + 2);
        for (let s = Math.max(0, Math.ceil(h - 2)); s <= s1; s++) for (let b = b0; b <= b1; b++) { const q = (h - s) * (h - s) + (a - b) * (a - b); if (q >= 4) continue; const u = q > 1.6 ? (q - 1.6) / 2.4 : 0, v = stud ? d + .006 - .022 * q : d - .008 * q - .25 * u * u * (3 - 2 * u), k = s * SIDES + ((b + SIDES) & SIDES - 1); if (v > T[k]) T[k] = v; if (!plate && v > U[k]) U[k] = v; }
      }
    }
    for (let a = 0; a < SIDES; a++) { this.edge[a] = opening(T, a, low); this.bareEdge[a] = opening(U, a, low); }
    this.widest = Math.max(wide, this.last); this.last = wide;
  }

  /**
   * Thorns and buckles under a cape are too few to count in the outline, but they would come through it. The cape hangs over their tips as over a ridge.
   * Only what the modelled cape covers counts, not what lies on top of it. cape: grid in character space, C columns, its free rows begin with `first`.
   * fine: also the rims of plates count, which are only millimetres high. For cloths that lie close to the hips
   */
  ridge(cape: Arr, C: number, first: number, fine: boolean): void {
    const v = this.skin, O = this.fixed, plain = Float64Array.from(O), R = this.rest, top = fine ? .004 : .01;
    for (let i = 0; i < v.length; i += 3) {
      const h = (v[i + 1] - R[1]) / this.gap, s = Math.floor(h), f = h - s; if (s < 0 || s >= SLICES - 1) continue; const x = v[i], y = v[i + 1], axis = R[s * 3 + 2] * (1 - f) + R[s * 3 + 5] * f, z = v[i + 2] - axis, d = len2(x, z), own = radius(plain, s, f, x, z); if (own < NONE || d < own + (fine ? .002 : .02) || d > .42) continue;
      let near = -1, best = .017; for (let q = first * C * 3; q < cape.length; q += 3) { const e = (cape[q] - x) ** 2 + (cape[q + 1] - y) ** 2 + (cape[q + 2] - v[i + 2]) ** 2; if (e < best) { best = e; near = q; } } if (near < 0) continue;
      // how far does it stand out of the modelled cloth?
      const c = near / 3 % C, l = c > 0 ? near - 3 : near, r = c < C - 1 ? near + 3 : near, u = near - C * 3, b = near + C * 3 < cape.length ? near + C * 3 : near, ax = cape[r] - cape[l], ay = cape[r + 1] - cape[l + 1], az = cape[r + 2] - cape[l + 2], bx = cape[b] - cape[u], by = cape[b + 1] - cape[u + 1], bz = cape[b + 2] - cape[u + 2], nx = ay * bz - az * by, ny = az * bx - ax * bz, nz = ax * by - ay * bx, n = Math.hypot(nx, ny, nz) * Math.sign(nx * x + nz * z) || 1;
      if (((x - cape[near]) * nx + (y - cape[near + 1]) * ny + (v[i + 2] - cape[near + 2]) * nz) / n > .004) continue;
      const a = diamond(x, z) * (SIDES / 4), a0 = Math.round(a), s0 = Math.round(h); for (let t = Math.max(0, s0 - 2); t <= s0 + 2 && t < SLICES; t++) for (let b = a0 - 2; b <= a0 + 2; b++) { const q = (h - t) * (h - t) + (a - b) * (a - b); if (q < 4) { const k = t * SIDES + (b + SIDES) % SIDES; O[k] = Math.max(O[k], d + top - .022 * q); } }
    }
    for (let i = this.low * SIDES; i < O.length; i++) this.outlineFrom[i] = this.outlineTo[i] = this.bareFrom[i] = this.bareTo[i] = O[i]; this.broad = Math.max(...O);
  }
  /**
   * How much of a thread of a modelled cloth (down from its pin, metres at human scale) is hidden by the belt or a plate that lies on top of it? Column c of C, not farther than `rows` rows.
   * Every vertex that lies outside the thread is looked up on it; the series of them ends where the next one is far away: that is a pouch or a chain, not what holds the cloth
   */
  private hidden(cloth: Arr, C: number, c: number, rows: number): number {
    const v = this.skin, axis = this.rest[Math.min(SLICES - 1, this.low) * 3 + 2], on: number[] = []; let way = 0, deep = 0;
    for (let r = 0; r < rows; r++) {
      const i = (r * C + c) * 3, j = i + C * 3, ux = cloth[j] - cloth[i], uy = cloth[j + 1] - cloth[i + 1], uz = cloth[j + 2] - cloth[i + 2], L = Math.hypot(ux, uy, uz), d = Math.hypot(cloth[i], cloth[i + 2] - axis), nx = cloth[i] / d, nz = (cloth[i + 2] - axis) / d;
      for (let k = 0; k < v.length; k += 3) {
        const x = v[k] - cloth[i], y = v[k + 1] - cloth[i + 1], z = v[k + 2] - cloth[i + 2], t = (x * ux + y * uy + z * uz) / (L * L); if (t < (r ? 0 : -.6) || t > 1) continue;
        const ox = x - ux * t, oz = z - uz * t, out = ox * nx + oz * nz, off = ox * nz - oz * nx; if (out > .001 && out < .06 && off < .015 && off > -.015) on.push(way + t * L);
      }
      way += L;
    }
    on.sort((p, q) => p - q); for (const s of on) if (s > deep + .045) break; else if (s > deep) deep = s; return deep;
  }
  /** the same for all columns. A single thread between two hidden ones is hidden as well: the vertices of a belt are far apart */
  cover(cloth: Arr, C: number, rows: number): number[] {
    const d = Array.from({ length: C }, (_, c) => this.hidden(cloth, C, c, rows)); return d.map((x, c) => Math.max(x, Math.min(d[c > 0 ? c - 1 : 1], d[c < C - 1 ? c + 1 : C - 2])));
  }
  /** share of the columns of a modelled cloth over which a tasset hangs */
  covered(cloth: Arr, C: number): number {
    const v = this.plates, axis = this.rest[Math.min(SLICES - 1, this.low) * 3 + 2]; let columns = 0;
    for (let c = 0; c < C; c++) {
      let points = 0; for (let i = (C * 2 + c) * 3; i < cloth.length; i += C * 3) {
        const d = Math.hypot(cloth[i], cloth[i + 2] - axis), nx = cloth[i] / d, nz = (cloth[i + 2] - axis) / d; for (let k = 0; k < v.length; k += 3) { const x = v[k] - cloth[i], y = v[k + 1] - cloth[i + 1], z = v[k + 2] - cloth[i + 2], out = x * nx + z * nz, off = x * nz - z * nx; if (out > .01 && out < .09 && off < .015 && off > -.015 && y < .02 && y > -.02) { points++; break; } }
      }
      if (points > 2) columns++;
    }
    return columns / C;
  }
  /** To be called when all cloths are made: they are measured against the plain body, so that thorns and studs which stick through the modelled cloth do not stay in it */
  readonly done: () => void;

  private fitLimb(from: string, to: string, v: number[]): void {
    const r = this.rig, i = r.need(from), j = r.need(to), A = [0, 1, 2].map(k => r.restMP[i * 3 + k]), B = [0, 1, 2].map(k => r.restMP[j * 3 + k] + (from.startsWith('foot') ? .4 * (r.restMP[j * 3 + k] - r.restMP[i * 3 + k]) : 0)), D = B.map((x, k) => x - A[k]), L2 = D[0] ** 2 + D[1] ** 2 + D[2] ** 2, ends = [A, B], radius = [.07, .05];
    // each half of the limb: where is its middle, how thick is it?
    for (let e = 0; e < 2; e++) {
      const pts: number[] = []; for (let k = 0; k < v.length; k += 3) { const t = ((v[k] - A[0]) * D[0] + (v[k + 1] - A[1]) * D[1] + (v[k + 2] - A[2]) * D[2]) / L2; if (e ? t > .55 && t < 1.02 : t > .02 && t < .45) pts.push(v[k] - A[0] - D[0] * t, v[k + 1] - A[1] - D[1] * t, v[k + 2] - A[2] - D[2] * t); }
      if (pts.length < 60) continue; const c = [0, 0, 0], lo = [9, 9, 9], hi = [-9, -9, -9]; for (let k = 0; k < pts.length; k++) { lo[k % 3] = Math.min(lo[k % 3], pts[k]); hi[k % 3] = Math.max(hi[k % 3], pts[k]); } for (let k = 0; k < 3; k++) c[k] = (lo[k] + hi[k]) / 2; const l = Math.hypot(c[0], c[1], c[2]); if (l > .035) for (let k = 0; k < 3; k++) c[k] *= .035 / l;
      const d: number[] = []; for (let k = 0; k < pts.length; k += 3) d.push(Math.hypot(pts[k] - c[0], pts[k + 1] - c[1], pts[k + 2] - c[2])); d.sort((a, b) => a - b); radius[e] = Math.min(.14, d[Math.floor(d.length * .8)]); ends[e] = ends[e].map((x, k) => x + c[k]);
    }
    const local = (p: number[]) => { const o: Arr = new Float64Array(3); vRotInv(o, 0, r.restMQ, i * 4, Float64Array.from(p.map((x, k) => x - r.restMP[i * 3 + k])), 0); return o; };
    this.limbs.push({ name: from, bone: i, a: local(ends[0]), b: local(ends[1]), ra: radius[0], rb: radius[1] });
  }

  /** a knee or elbow cop with its wing, bound to a helper bone, or a heel */
  private fitBall(name: string, v: number[]): void {
    if (v.length < 90) return; const r = this.rig, i = r.need(name), c = [0, 0, 0]; for (let k = 0; k < 3; k++) { const s = v.filter((_, j) => j % 3 === k).sort((a, b) => a - b); c[k] = (s[Math.floor(s.length * .04)] + s[Math.floor(s.length * .96)]) / 2; }
    const d: number[] = []; for (let k = 0; k < v.length; k += 3) d.push(Math.hypot(v[k] - c[0], v[k + 1] - c[1], v[k + 2] - c[2])); d.sort((a, b) => a - b);
    const o: Arr = new Float64Array(3); vRotInv(o, 0, r.restMQ, i * 4, Float64Array.from(c.map((x, k) => x - r.restMP[i * 3 + k])), 0); const R = Math.min(.15, d[Math.floor(d.length * .9)]); this.limbs.push({ name, bone: i, a: o, b: o, ra: R, rb: R });
  }

  /** The pose is final: move everything. start = there is no previous frame to come from */
  update(at: Stand, start: boolean): void {
    this.scale = at.scale; if (!start) { this.from.set(this.to); this.sliceFrom.set(this.sliceTo); this.outlineFrom.set(this.outlineTo); this.bareFrom.set(this.bareTo); }
    const r = this.rig; this.swing(r.mq, r.mp); const cs = Math.cos(at.yaw), sn = Math.sin(at.yaw);
    for (let i = 0; i < this.limbs.length; i++) { const l = this.limbs[i]; r.point(l.bone, l.a, 0, W, 0); place(this.to, i * 6, at, cs, sn); r.point(l.bone, l.b, 0, W, 0); place(this.to, i * 6 + 3, at, cs, sn); }
    const L = this.local, o = this.sliceTo;
    for (let s = 0; s < SLICES * 12; s += 12) { W[0] = L[s]; W[1] = L[s + 1]; W[2] = L[s + 2]; place(o, s, at, cs, sn); for (let k = s + 3; k < s + 12; k += 3) { o[k] = L[k] * cs + L[k + 2] * sn; o[k + 1] = L[k + 1]; o[k + 2] = L[k + 2] * cs - L[k] * sn; } }
    if (this.plate) {
      const b = this.plate.bone, o = this.sliceTo, q = SLICES * 12; r.point(b, this.plate.mid, 0, W, 0); place(o, q, at, cs, sn);
      for (let c = 0; c < 3; c++) { W[16] = c === 0 ? 1 : 0; W[17] = c === 1 ? 1 : 0; W[18] = c === 2 ? 1 : 0; vRot(W, 0, r.mq, b * 4, W, 16); const k = q + 3 + c * 3; o[k] = W[0] * cs + W[2] * sn; o[k + 1] = W[1]; o[k + 2] = W[2] * cs - W[0] * sn; }
    }
    if (start) { this.from.set(this.to); this.sliceFrom.set(this.sliceTo); this.outlineFrom.set(this.outlineTo); this.bareFrom.set(this.bareTo); }
  }

  /** distance from the trunk's outline in the rest pose, for use before the first update. Negative = inside. bare: without the tassets */
  restClearance(x: number, y: number, z: number, bare: boolean): number {
    const h = (y - this.rest[1]) / this.gap; if (h < 0 || h >= SLICES - 1) return Infinity; const s = Math.floor(h), f = h - s, zc = this.rest[s * 3 + 2] * (1 - f) + this.rest[s * 3 + 5] * f; const R = radius(bare ? this.bareTo : this.outlineTo, s, f, x, z - zc); return R < NONE ? Infinity : Math.hypot(x, z - zc) - R;
  }
  /** wireframe for the test stage */
  debug(view: { show: Record<string, boolean>; line(a: THREE.Vector3, b: THREE.Vector3, c: THREE.Color): void }): void {
    if (!view.show.colliders) return; const A = new THREE.Vector3(), B = new THREE.Vector3(), col = new THREE.Color(.95, .75, .2), S = this.sliceTo, U = new THREE.Vector3(), V = new THREE.Vector3(), D = new THREE.Vector3();
    for (let s = 0; s < SLICES; s++) { const at = (a: number, o: THREE.Vector3) => { const r = this.outlineTo[s * SIDES + a % SIDES] * this.scale, u = (a % SIDES) / SIDES * 4, x = u < 2 ? 1 - u : u - 3, z = u < 2 ? 1 - Math.abs(x) : Math.abs(x) - 1, l = Math.hypot(x, z), q = s * 12; return o.set(S[q] + (S[q + 3] * x + S[q + 9] * z) / l * r, S[q + 1] + (S[q + 4] * x + S[q + 10] * z) / l * r, S[q + 2] + (S[q + 5] * x + S[q + 11] * z) / l * r); }; for (let a = 0; a < SIDES; a++) view.line(at(a, A), at(a + 1, B), col); }
    if (this.plate) { // the shield: rim and two lines across
      const { rim, bow: O } = this.plate, q = SLICES * 12, k = this.scale, on = (x: number, y: number, o: THREE.Vector3) => { const z = O[0] + O[1] * x + O[2] * y + O[3] * x * x + O[4] * y * y; return o.set(S[q] + (S[q + 3] * x + S[q + 6] * y + S[q + 9] * z) * k, S[q + 1] + (S[q + 4] * x + S[q + 7] * y + S[q + 10] * z) * k, S[q + 2] + (S[q + 5] * x + S[q + 8] * y + S[q + 11] * z) * k); };
      const edge = (a: number, f: number, o: THREE.Vector3) => { const u = (a % SIDES) / SIDES * 4, x = u < 2 ? 1 - u : u - 3, y = u < 2 ? 1 - Math.abs(x) : Math.abs(x) - 1, l = Math.hypot(x, y), d = rim[a % SIDES] * f; return on(x / l * d, y / l * d, o); };
      for (let a = 0; a < SIDES; a++) view.line(edge(a, 1, A), edge(a + 1, 1, B), col); for (let a = 0; a < SIDES / 2; a += SIDES / 4) for (let k = -4; k < 4; k++) view.line(edge(k < 0 ? a + SIDES / 2 : a, Math.abs(k) / 4, A), edge(k + 1 <= 0 ? a + SIDES / 2 : a, Math.abs(k + 1) / 4, B), col);
    }
    this.limbs.forEach((l, i) => { A.fromArray(this.to, i * 6); B.fromArray(this.to, i * 6 + 3); D.subVectors(B, A).normalize(); U.set(1, 0, 0).cross(D); if (U.lengthSq() < .01) U.set(0, 0, 1).cross(D); U.normalize(); V.crossVectors(D, U); const P = new THREE.Vector3(), Q = new THREE.Vector3(), R = new THREE.Vector3();
      for (let k = 0; k <= 4; k++) { const t = k / 4, r = (l.ra + (l.rb - l.ra) * t) * this.scale; P.lerpVectors(A, B, t); for (let a = 0; a < 16; a++) { const x = a / 16 * 6.2832, y = (a + 1) / 16 * 6.2832; view.line(Q.copy(P).addScaledVector(U, Math.cos(x) * r).addScaledVector(V, Math.sin(x) * r), R.copy(P).addScaledVector(U, Math.cos(y) * r).addScaledVector(V, Math.sin(y) * r), col); } } });
  }
}
/** outline O between slice s and s + 1 in direction (x, z), human scale. Below NONE there is nothing */
export function radius(O: Float64Array, s: number, f: number, x: number, z: number): number {
  const u = diamond(x, z) * (SIDES / 4), i = Math.floor(u), g = u - i, a = i % SIDES, b = (i + 1) % SIDES, p = s * SIDES, q = p + SIDES; return (O[p + a] * (1 - g) + O[p + b] * g) * (1 - f) + (O[q + a] * (1 - g) + O[q + b] * g) * f;
}
export const NONE = .05;
function opening(T: Float64Array, a: number, low: number): number { let s = 0; while (s < low - 1 && T[s * SIDES + a] < NONE) s++; const t = T[s * SIDES + a]; return s - (s ? clamp((t - NONE) / (t + 1e-6), 0, 1) : 0); }
interface Hem { x: number; y: number; z: number; bones: number[]; weights: number[] }
const W: Arr = new Float64Array(32);
/** the point in W, character space, to the world */
function place(o: Float64Array, i: number, at: Stand, cs: number, sn: number): void { const x = W[0], z = W[2], k = at.scale; o[i] = at.x + (x * cs + z * sn) * k; o[i + 1] = at.y + W[1] * k; o[i + 2] = at.z + (z * cs - x * sn) * k; }
/** o = turn of bone b since the rest pose, in character space */
function qInvRest(r: Rig, m: Arr, b: number, o: Arr, i: number): void {
  const q = r.restMQ, k = b * 4, ax = m[k], ay = m[k + 1], az = m[k + 2], aw = m[k + 3], bx = -q[k], by = -q[k + 1], bz = -q[k + 2], bw = q[k + 3];
  o[i] = aw * bx + ax * bw + ay * bz - az * by; o[i + 1] = aw * by - ax * bz + ay * bw + az * bx; o[i + 2] = aw * bz + ax * by - ay * bx + az * bw; o[i + 3] = aw * bw - ax * bx - ay * by - az * bz;
}
