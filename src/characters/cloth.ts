/**
 * Cloth: a grid of points in world space, small steps of position based dynamics (one pass over the constraints per sub-step of about 2 ms).
 * Tuned as heavy, wet wool: it barely stretches, folds softly along the pleats it was modelled with, swings slowly, loses its ripples fast.
 *
 *  - the top row is pinned to the bones it is weighted to, the next rows may only wander a little from where those bones would carry them;
 *  - threads resist stretching, only weakly squeezing; diagonals and second neighbours give shear and bending stiffness, with the modelled shape as rest;
 *  - every point is tethered to its pin, so no jerk can pull the cloth long;
 *  - it slides over the measured body (colliders.ts) and the floor with friction, stays on its side of the shield, and a cape lies on the skirt below it;
 *  - what hangs from the belt is clamped where belt, buckle and lames cover it, and comes out below their edge; a tabard modelled under the tassets stays under them;
 *  - air drag acts on the surface, gusts are slow; part of the character's own motion is taken along rigidly, or a cape would crack like a whip in a lunge and stand out like a rope in a spin.
 * What is drawn is a smooth surface through the points, three times as fine.
 */
import * as THREE from 'three/webgpu';
import { diamond, NONE, radius, SIDES, SLICES, type Colliders } from './colliders';
import { restReader } from './model';
import type { Stand } from './procedural';
import { clamp, len3, noise, qFromVec, qMul, qMulInv, smoothRamp, vRot, vRotInv, wrapPi, type Arr } from './qmath';
import type { Rig } from './rig';

/** may be set per mesh through custom properties of the same name (glTF extras) */
export interface ClothTuning {
  /** air drag, 1/m. Light cloth 2, heavy wool .6 */
  drag: number;
  /** strength of the draught, m/s */
  gust: number;
  /** resistance against folding along the columns and across them, 1/s^2 */
  bendV: number; bendH: number;
  /** resistance of the weave against leaning over, 1/s^2 */
  shear: number;
  /** how fast neighbouring threads calm each other, 1/s */
  calm: number;
  /** 1 = lies below the tassets, 0 = above them, -1 = decided from the modelled shape */
  tucked: number;
  /** share of the character's movement and turning that carries the cloth along */
  carry: number; carryTurn: number;
  /** general loss of motion, 1/s */
  damp: number;
}
export const WOOL: ClothTuning = { drag: .6, gust: .55, bendV: 1000, bendH: 2600, shear: 5200, calm: 16, tucked: -1, carry: .7, carryTurn: .55, damp: 2.4 };

/** rows below the pins that are kept near the body, and how far they may stray in units of the row distance: on the shoulders, at the belt (tassets lift what hangs there) */
const GUIDED = [0, .3, .8, 1.6], LOOSE = [0, .95, 2.6];
/** m/s at human scale: how fast a cloth that has got between the thighs comes out again. Faster, and it is spat out */
const OUT = 1.45;
const MAX_STEP = 1 / 360, FINE = 3, TAPS = 6;
/** m at human scale: over this length the lower end of the trunk fades out */
const END = .02;
/** share of a spin on the heel that the cloth is given. With less it lags half a turn behind and lies across his belly like a rope */
const SPIN = .85;
/** m at human scale: a body whose pins are all as near as this to those of a known rest stands in the same pose */
const SAME = .03;
/** A cloth at rest, seen from the body: points, guided rows, and what has been found out about every point */
interface Rest { p: Float64Array; pins: Float64Array; slice: Uint8Array; facing: Int8Array; mate: Uint16Array }

export class Cloth {
  /** what is drawn. Lives under the character's root and takes the place, name and material of the modelled grid */
  readonly mesh: THREE.Mesh;
  readonly cols: number; readonly rows: number; readonly n: number;
  /** points, their places one sub-step ago, velocities: world space */
  readonly p: Float64Array; private readonly o: Float64Array; private readonly v: Float64Array; private readonly nor: Float64Array;
  private readonly lenV: Float64Array; private readonly lenH: Float64Array; private readonly lenA: Float64Array; private readonly lenB: Float64Array; private readonly foldV: Float64Array; private readonly foldH: Float64Array;
  private readonly tether: Float64Array;
  /** room that the modelled shape lacks to every collider, near the pins: a cape modelled into the armour of the shoulders is not pushed out of it. Further down it has to lie on the plates */
  private readonly slack: Float64Array; private readonly slackL: Float64Array;
  private readonly slice: Uint8Array; private readonly home: Float64Array;
  // guided rows: bones and offsets, places at the beginning and the end of the frame
  private readonly guided: number; private readonly gBone: Int16Array; private readonly gW: Float64Array; private readonly gOff: Float64Array; private readonly gA: Float64Array; private readonly gB: Float64Array; private readonly gR: Float64Array;
  readonly restP: Float64Array;
  private readonly S = new Float64Array(SLICES * 12 + 12); private readonly Sp = new Float64Array(SLICES * 12 + 12); private readonly S0 = new Float64Array(SLICES * 12 + 12); private readonly L: Float64Array; private readonly Lp: Float64Array; private readonly L0: Float64Array;
  /** outline of the trunk at the moment of the sub-step, at the beginning and the end of the frame, and its lower edge */
  private readonly O: Float64Array; private readonly O0: Float64Array; private readonly O1: Float64Array; private readonly edge: Float64Array;
  /** modelled below the tassets: they hang over it */
  readonly tucked: boolean;
  /** 1 = clamped under the belt, meets nothing */
  private readonly held: Uint8Array;
  /** what cloth, pins and colliders share of the body's motion in this frame: cos, sin, pivot x, z, shift x, y, z */
  private readonly frame = new Float64Array([1, 0, 0, 0, 0, 0, 0]);
  private readonly tune: ClothTuning; private readonly k: number; private time = 0; private readonly seed: number;
  private lx = 0; private ly = 0; private lz = 0; private lyaw = 0; private readonly limbs: number[] = [];
  /** where the trunk was one frame ago: the place of the bone it hangs on (world x, z), and how the hips were turned. spin: how fast the hips have been turning lately while the root stands, rad/s */
  private readonly hub: number; private readonly hips: number; private hx = 0; private hz = 0; private readonly hq: Arr = new Float64Array([0, 0, 0, 1]); private spin = 0;
  /** how it hangs in the poses in which a fight begins */
  private readonly rests: Rest[] = [];
  /** speed of the air along the normal of each point, seen from the moving frame */
  private readonly wind: Float64Array;
  /** points that can touch each limb (then, two more rows, the trunk and the shield) during this frame, and how many they are */
  private readonly near: Uint16Array; private readonly count: Uint16Array;
  /** the side of the shield a point is on: -1 behind it, 1 in front of it, 0 not near it */
  private readonly facing: Int8Array;
  /** distance kept from the body, m at human scale. The outermost layer keeps a little more, so that a cape lies over a skirt */
  private readonly thick: number;
  /** hangs from the belt, not from the shoulders; hangs at the back */
  readonly belt: boolean; readonly behind: boolean;
  // The cloth below this one: which of its points is the nearest, its places at the beginning and the end of the frame. Then, for the points that may touch it, the tangent plane: outward direction,
  // height at the beginning, how much it rises, how it moves
  private below: Cloth | null = null; private mate = new Uint16Array(0); private uA = new Float64Array(0); private uB = new Float64Array(0); private face = new Float64Array(0); private list = new Uint16Array(0); private lying = 0; private margin = 0;
  // smooth surface
  private readonly fc: number; private readonly fr: number; private readonly tc: { i: Int16Array; w: Float64Array }; private readonly tr: { i: Int16Array; w: Float64Array }; private readonly half: Float64Array;
  private readonly pos: THREE.BufferAttribute; private readonly nrm: THREE.BufferAttribute; private readonly side: number;
  /** overrides the strength of the draught, m/s */
  gust: number | null = null;

  constructor(private readonly rig: Rig, private readonly body: Colliders, model: THREE.Object3D, source: THREE.Mesh, scale: number, seed: number) {
    const g = source.geometry, grid = readGrid(source, model); if (!g || !grid) throw new Error(`${source.name} is not a clean grid`);
    const { cols: C, rows: R, vertex } = grid, N = this.n = C * R; this.cols = C; this.rows = R; this.k = scale; this.seed = seed;
    const own = source.userData as Partial<ClothTuning>; this.tune = { ...WOOL }; for (const key of Object.keys(WOOL) as (keyof ClothTuning)[]) if (typeof own[key] === 'number') this.tune[key] = own[key]!;
    const A = () => new Float64Array(N), A3 = () => new Float64Array(N * 3);
    this.hips = rig.need('pelvis'); this.p = A3(); this.o = A3(); this.v = A3(); this.nor = A3(); this.wind = A(); this.lenV = A(); this.lenH = A(); this.lenA = A(); this.lenB = A(); this.foldV = A(); this.foldH = A(); this.tether = A(); this.slack = A(); this.slice = new Uint8Array(N); this.held = new Uint8Array(N); this.home = new Float64Array(N * 2); this.restP = A3();

    // modelled shape in character space
    const V = new THREE.Vector3(), read = restReader(source, model), skinned = (source as THREE.SkinnedMesh).isSkinnedMesh; for (let i = 0; i < N; i++) { read(vertex[i], V); this.restP[i * 3] = V.x; this.restP[i * 3 + 1] = V.y; this.restP[i * 3 + 2] = V.z; }
    const P = this.restP, arms = P[1] > 1.25, hidden = arms ? null : body.cover(P, C, 3), row = hidden ? relay(P, C, R, hidden) : null, dist = (a: number, b: number) => Math.hypot(P[a * 3] - P[b * 3], P[a * 3 + 1] - P[b * 3 + 1], P[a * 3 + 2] - P[b * 3 + 2]) * scale;
    let low = Infinity; this.thick = arms ? .018 : .011; this.belt = !arms; this.hub = arms ? rig.need('spine_03') : this.hips; let mz = 0; for (let i = 0; i < N; i++) mz += P[i * 3 + 2] / N; this.behind = mz < rig.restMP[rig.need('pelvis') * 3 + 2];
    for (let r = 0; r < R; r++) for (let c = 0; c < C; c++) {
      const i = r * C + c; low = Math.min(low, P[i * 3 + 1]);
      if (r + 1 < R) this.lenV[i] = dist(i, i + C); if (c + 1 < C) this.lenH[i] = dist(i, i + 1); if (r + 1 < R && c + 1 < C) { this.lenA[i] = dist(i, i + C + 1); this.lenB[i + 1] = dist(i + 1, i + C); } if (r + 2 < R) this.foldV[i] = dist(i, i + 2 * C); if (c + 2 < C) this.foldH[i] = dist(i, i + 2);
      this.tether[i] = r ? this.tether[i - C] + this.lenV[i - C] : 0;
    }
    for (let i = 0; i < N; i++) this.tether[i] *= 1.012;

    // Above or below the tassets? A tabard that only reaches under them with its edges stays there. A skirt that is wider than that would have to go right through them, so it lies on top
    const under = arms ? 0 : body.covered(P, C); this.tucked = this.tune.tucked < 0 ? under > .1 && under < .6 : this.tune.tucked > 0; this.O0 = this.tucked ? body.bareFrom : body.outlineFrom; this.O1 = this.tucked ? body.bareTo : body.outlineTo; this.edge = this.tucked ? body.bareEdge : body.edge;

    // what it hangs from: the weights of the top row, for a few rows down
    const guide = arms ? GUIDED : LOOSE, G = this.guided = Math.min(R - 1, guide.length); this.gBone = new Int16Array(C * 4); this.gW = new Float64Array(C * 4); this.gOff = new Float64Array(C * G * 12); this.gA = new Float64Array(C * G * 3); this.gB = new Float64Array(C * G * 3); this.gR = new Float64Array(C * G);
    const bones = skinned ? (source as THREE.SkinnedMesh).skeleton.bones : null;
    for (let c = 0; c < C; c++) {
      let sum = 0; for (let k = 0; k < 4; k++) { const b = bones ? rig.idx(bones[g.attributes.skinIndex.getComponent(vertex[c], k)]?.name ?? '') : k === 0 ? rig.need(P[1] > 1.15 ? 'spine_03' : 'pelvis') : -1, w = bones ? g.attributes.skinWeight.getComponent(vertex[c], k) : 1; this.gBone[c * 4 + k] = b; this.gW[c * 4 + k] = b < 0 ? 0 : w; sum += this.gW[c * 4 + k]; }
      if (sum <= 0) { this.gBone[c * 4] = rig.need('spine_03'); this.gW[c * 4] = sum = 1; }
      for (let k = 0; k < 4; k++) { this.gW[c * 4 + k] /= sum; const b = this.gBone[c * 4 + k]; if (b < 0) continue; for (let r = 0; r < G; r++) { const i = r * C + c; for (let x = 0; x < 3; x++) W[x] = P[i * 3 + x] - rig.restMP[b * 3 + x]; vRotInv(this.gOff, (i * 4 + k) * 3, rig.restMQ, b * 4, W, 0); } }
      for (let r = 1; r < G; r++) this.gR[r * C + c] = guide[r] * this.lenV[(r - 1) * C + c];
      if (hidden && hidden[c] > 0) { this.gR[C + c] = .003 * scale; this.held[C + c] = 1; } // clamped under the belt, down to its lower edge
    }

    // which limbs can it ever meet, and how much room is there in the modelled shape?
    const H: Arr = new Float64Array(6);
    body.limbs.forEach((l, i) => { if (/thigh/.test(l.name) ? low < .95 : /calf|poleyn|foot/.test(l.name) ? low < .62 : arms) this.limbs.push(i); });
    this.slackL = new Float64Array(N * this.limbs.length); this.near = new Uint16Array(N * (this.limbs.length + 2)); this.count = new Uint16Array(this.limbs.length + 2); this.facing = new Int8Array(N); this.L = new Float64Array(body.limbs.length * 6); this.Lp = new Float64Array(body.limbs.length * 6); this.L0 = new Float64Array(body.limbs.length * 6);
    for (let i = 0; i < N; i++) {
      const x = P[i * 3], y = P[i * 3 + 1], z = P[i * 3 + 2]; const free = body.restClearance(x, y, z, this.tucked), held = scale * (1 - smoothRamp(Math.floor(i / C), 1, arms ? 4 : 3)); this.slack[i] = Math.min(0, (Number.isFinite(free) ? free : 1) - this.thick) * held;
      const s = clamp(Math.floor((y - body.rest[1]) / body.gap), 0, SLICES - 2); this.slice[i] = s; const dz = z - body.rest[s * 3 + 2], l = Math.hypot(x, dz) || 1; this.home[i * 2] = x / l; this.home[i * 2 + 1] = dz / l;
      this.limbs.forEach((k, j) => {
        const L = body.limbs[k]; vRot(H, 0, rig.restMQ, L.bone * 4, L.a, 0); vRot(H, 3, rig.restMQ, L.bone * 4, L.b, 0); for (let c = 0; c < 6; c++) H[c] += rig.restMP[L.bone * 3 + c % 3];
        const dx = H[3] - H[0], dy = H[4] - H[1], dq = H[5] - H[2], t = clamp(((x - H[0]) * dx + (y - H[1]) * dy + (z - H[2]) * dq) / (dx * dx + dy * dy + dq * dq + 1e-12), 0, 1); const d = Math.hypot(x - H[0] - dx * t, y - H[1] - dy * t, z - H[2] - dq * t) - (L.ra + (L.rb - L.ra) * t); this.slackL[i * this.limbs.length + j] = Math.min(0, d - this.thick) * held;
      });
    }

    body.ridge(P, C, Math.min(arms ? 3 : 1, R - 1), !arms); this.O = new Float64Array(this.O1);

    // the smooth surface
    const fc = this.fc = (C - 1) * FINE + 1, fr = this.fr = (R - 1) * FINE + 1; this.tc = taps(C, fc); this.tr = taps(R, fr); this.half = new Float64Array(R * fc * 3);
    const geo = new THREE.BufferGeometry(); this.pos = new THREE.BufferAttribute(new Float32Array(fc * fr * 3), 3); this.nrm = new THREE.BufferAttribute(new Float32Array(fc * fr * 3), 3); geo.setAttribute('position', this.pos); geo.setAttribute('normal', this.nrm);
    for (const [name, a] of Object.entries(g.attributes)) {
      if (/^(position|normal|tangent|skin|joints|weights)/.test(name)) continue; const size = a.itemSize, out = new Float32Array(fc * fr * size);
      for (let r = 0; r < fr; r++) for (let c = 0; c < fc; c++) { const y = Math.min(r / FINE, R - 1.0001), x = Math.min(c / FINE, C - 1.0001), i = Math.floor(y), j = Math.floor(x), fy = y - i, fx = x - j; for (let k = 0; k < size; k++) { const at = (q: number, s: number) => { if (!row) return a.getComponent(vertex[q * C + s], k); const u = row[q * C + s], v = Math.min(R - 2, Math.floor(u)), e = u - v; return a.getComponent(vertex[v * C + s], k) * (1 - e) + a.getComponent(vertex[(v + 1) * C + s], k) * e; }; out[(r * fc + c) * size + k] = (at(i, j) * (1 - fx) + at(i, j + 1) * fx) * (1 - fy) + (at(i + 1, j) * (1 - fx) + at(i + 1, j + 1) * fx) * fy; } }
      geo.setAttribute(name, new THREE.BufferAttribute(out, size));
    }
    // normals and winding like the modelled mesh
    let s = 0; const nn = g.attributes.normal; if (nn) for (let r = 0; r + 1 < R; r++) for (let c = 0; c + 1 < C; c++) { const i = r * C + c, ux = P[i * 3 + 3] - P[i * 3], uy = P[i * 3 + 4] - P[i * 3 + 1], uz = P[i * 3 + 5] - P[i * 3 + 2], j = i + C, vx = P[j * 3] - P[i * 3], vy = P[j * 3 + 1] - P[i * 3 + 1], vz = P[j * 3 + 2] - P[i * 3 + 2]; V.fromBufferAttribute(nn, vertex[i]); s += (uy * vz - uz * vy) * V.x + (uz * vx - ux * vz) * V.y + (ux * vy - uy * vx) * V.z; }
    this.side = s < 0 ? -1 : 1; const idx = new Uint16Array((fc - 1) * (fr - 1) * 6); let q = 0;
    for (let r = 0; r + 1 < fr; r++) for (let c = 0; c + 1 < fc; c++) { const a = r * fc + c, b = a + 1, d = a + fc, e = d + 1; if (this.side > 0) { idx[q++] = a; idx[q++] = b; idx[q++] = d; idx[q++] = b; idx[q++] = e; idx[q++] = d; } else { idx[q++] = a; idx[q++] = d; idx[q++] = b; idx[q++] = b; idx[q++] = d; idx[q++] = e; } }
    geo.setIndex(new THREE.BufferAttribute(idx, 1)); this.mesh = new THREE.Mesh(geo, source.material); this.mesh.name = source.name; this.mesh.userData = { ...source.userData }; this.mesh.castShadow = this.mesh.receiveShadow = true; this.mesh.frustumCulled = false; this.mesh.renderOrder = source.renderOrder;
  }

  /* ---------------------------------------------------------------- frame */

  /** The body has been put somewhere: the cloth hangs still on it at once. How it hangs in a pose in which fights begin is known, any other pose costs as much time as two pictures */
  settle(at: Stand): void {
    this.hang(at, this.gB); let known: Rest | null = null, best = SAME * this.k;
    for (const r of this.rests) { carry(r.pins, this.gA, at); let d = 0; for (let i = 0; i < this.gA.length; i++) d = Math.max(d, Math.abs(this.gA[i] - this.gB[i])); if (d < best) { best = d; known = r; } }
    this.v.fill(0); this.time = this.spin = 0; this.remember(at); if (!known) { this.calm(at); return; } // the draught starts anew as well: the same fight looks the same twice
    carry(known.p, this.p, at); this.o.set(this.p); carry(known.pins, this.gB, at); this.gA.set(this.gB); this.slice.set(known.slice); this.facing.set(known.facing); this.mate.set(known.mate); if (this.below) this.uB.set(this.below.p);
  }
  /** Works out how it hangs in the pose the body stands in now, at the origin and facing +Z, and remembers it: another second without a draught, until nothing falls any more */
  keep(at: Stand): void {
    this.settle(at); const gust = this.gust; this.gust = 0; for (let i = 0; i < 60; i++) this.step(1 / 60, at); this.gust = gust;
    this.rests.push({ p: this.p.slice(), pins: this.gB.slice(), slice: this.slice.slice(), facing: this.facing.slice(), mate: this.mate.slice() });
  }
  /** hangs the cloth on the body as modelled and lets it come to rest in no time */
  private calm(at: Stand): void {
    this.gA.set(this.gB); this.place(at); this.facing.fill(0); this.o.set(this.p); if (this.below) this.meet(this.below);
    this.frame.fill(0); this.frame[0] = 1; for (let i = 0; i < 50; i++) this.run(1 / 30, 9, 0, 0, 0, 3); this.v.fill(0);
  }

  step(dt: number, at: Stand): void {
    dt = Math.min(dt, .1); const dx = at.x - this.lx, dy = at.y - this.ly, dz = at.z - this.lz, cut = at.cut, a = cut ? 1 : this.tune.carry, F = this.frame; let turn = wrapPi(at.yaw - this.lyaw);
    // A twist of the trunk swings the cloth. But when he spins on his heel the root stands and the hips go round: that is a turn like any other
    if (!cut) { const own = wrapPi(this.turned(at) - turn); this.spin += (own / dt - this.spin) * (1 - Math.exp(-dt / .15)); turn = turn * this.tune.carryTurn + own * SPIN * smoothRamp(Math.abs(this.spin), 2, 6); }
    // The solver works in a frame that shares part of the body's motion (of a jump, all of it): cloth, pins and colliders are carried there first, the rest of the motion happens in the sub-steps.
    F[0] = Math.cos(turn); F[1] = Math.sin(turn); F[2] = cut ? this.lx : this.hx; F[3] = cut ? this.lz : this.hz; F[4] = dx * a; F[5] = dy * a; F[6] = dz * a;
    ride(this.p, F, 3, 1); ride(this.v, F, 3, 0); this.gA.set(this.gB); ride(this.gA, F, 3, 1); if (this.below) { this.uA.set(this.uB); ride(this.uA, F, 3, 1); this.uB.set(this.below.p); if (cut) this.uA.set(this.uB); } if (cut) { F.fill(0); F[0] = 1; } // the colliders have jumped already
    this.remember(at); this.hang(at, this.gB); if (cut) this.gA.set(this.gB);
    const n = clamp(Math.ceil(dt / MAX_STEP - .05), 1, 18), s = cut ? 0 : a / dt; this.time += dt; this.run(dt, n, dx * s, dy * s, dz * s, 0);
    // never let one bad number spread
    let sum = 0; for (let i = 0; i < this.p.length; i++) sum += this.p[i]; if (!(Math.abs(sum) < 1e8)) this.settle(at);
  }

  /** lays this cloth over another one, which has to be moved before it in every frame */
  over(below: Cloth): void {
    const n = below.n; this.below = below; this.mate = new Uint16Array(this.n); this.uA = new Float64Array(n * 3); this.uB = new Float64Array(n * 3); this.face = new Float64Array(this.n * 8); this.list = new Uint16Array(this.n);
  }
  private meet(U: Cloth): void {
    const { p, mate, uB } = this; uB.set(U.p); this.uA.set(uB);
    for (let i = 0; i < this.n; i++) { let best = Infinity; for (let j = 0; j < U.n; j++) { const d = (p[i * 3] - uB[j * 3]) ** 2 + (p[i * 3 + 1] - uB[j * 3 + 1]) ** 2 + (p[i * 3 + 2] - uB[j * 3 + 2]) ** 2; if (d < best) { best = d; mate[i] = j; } } }
  }

  private remember(at: Stand): void {
    const { rig, k } = this, j = this.hub * 3, cs = Math.cos(at.yaw), sn = Math.sin(at.yaw); this.lx = at.x; this.ly = at.y; this.lz = at.z; this.lyaw = at.yaw;
    this.hx = at.x + (rig.mp[j] * cs + rig.mp[j + 2] * sn) * k; this.hz = at.z + (rig.mp[j + 2] * cs - rig.mp[j] * sn) * k; qFromVec(W, 0, 0, at.yaw, 0); qMul(this.hq, 0, W, 0, rig.mq, this.hips * 4);
  }
  /** How far the hips have turned about the vertical since the last frame. In a spin they do that while the root stands still */
  private turned(at: Stand): number { qFromVec(W, 0, 0, at.yaw, 0); qMul(W, 4, W, 0, this.rig.mq, this.hips * 4); qMulInv(W, 8, W, 4, this.hq, 0); return wrapPi(2 * Math.atan2(W[9], W[11])); }
  /** where the bones carry the top rows, world space */
  private hang(at: Stand, out: Float64Array): void {
    const { rig, gBone, gW, gOff, cols: C, k } = this, cs = Math.cos(at.yaw), sn = Math.sin(at.yaw);
    for (let r = 0; r < this.guided; r++) for (let c = 0; c < C; c++) {
      const i = r * C + c; let x = 0, y = 0, z = 0;
      for (let b = 0; b < 4; b++) { const w = gW[c * 4 + b]; if (w <= 0) continue; const j = gBone[c * 4 + b]; vRot(W, 0, rig.mq, j * 4, gOff, (i * 4 + b) * 3); x += (rig.mp[j * 3] + W[0]) * w; y += (rig.mp[j * 3 + 1] + W[1]) * w; z += (rig.mp[j * 3 + 2] + W[2]) * w; }
      out[i * 3] = at.x + (x * cs + z * sn) * k; out[i * 3 + 1] = at.y + y * k; out[i * 3 + 2] = at.z + (z * cs - x * sn) * k;
    }
  }
  /** the whole modelled shape, carried by the bones of the top row */
  private place(at: Stand): void {
    const { rig, gBone, gW, restP, cols: C, k, p } = this, cs = Math.cos(at.yaw), sn = Math.sin(at.yaw);
    for (let i = 0; i < this.n; i++) {
      const c = i % C; let x = 0, y = 0, z = 0;
      for (let b = 0; b < 4; b++) { const w = gW[c * 4 + b]; if (w <= 0) continue; const j = gBone[c * 4 + b]; for (let q = 0; q < 3; q++) W[q] = restP[i * 3 + q] - rig.restMP[j * 3 + q]; vRotInv(W, 3, rig.restMQ, j * 4, W, 0); vRot(W, 6, rig.mq, j * 4, W, 3); x += (rig.mp[j * 3] + W[6]) * w; y += (rig.mp[j * 3 + 1] + W[7]) * w; z += (rig.mp[j * 3 + 2] + W[8]) * w; }
      p[i * 3] = at.x + (x * cs + z * sn) * k; p[i * 3 + 1] = Math.max(at.y + .01 * k, at.y + y * k); p[i * 3 + 2] = at.z + (z * cs - x * sn) * k;
    }
  }

  /* --------------------------------------------------------------- solver */

  /** cx, cy, cz: velocity of the moving frame. quiet: extra damping, 1/s */
  private run(dt: number, n: number, cx: number, cy: number, cz: number, quiet: number): void {
    const { p, o, v, nor, wind, cols: C, rows: R, n: N, k, tune, body, gA, gB } = this, h = dt / n, ih = 1 / h, T = this.time, S = this.S, L = this.L, S0 = this.S0, L0 = this.L0, floor = this.ly + .008 * k;
    S0.set(body.sliceFrom); L0.set(body.from); ride(S0, this.frame, 12, 1); ride(L0, this.frame, 3, 1); S.set(S0); L.set(L0);
    // air: a slow draught that wanders, now and then a gust. It acts along the normal of the cloth, which is taken once per frame
    this.normals(); this.gather(dt); this.lying = this.below ? this.layer(this.below) : 0;
    const gust = (this.gust ?? tune.gust) * (.5 + .5 * noise(T * .21, this.seed + 1) + 1.6 * smoothRamp(noise(T * .13, this.seed + 2), .25, .8)), way = 1.7 * noise(T * .07, 9) + 2.1, wx = Math.sin(way) * gust, wz = Math.cos(way) * gust, wy = .18 * gust * noise(T * .3, 4) - cy;
    for (let r = 1, i = C; r < R; r++) for (let c = 0; c < C; c++, i++) { const g = 1 + .45 * Math.sin(T * 1.7 + r * .35 + c * .5); wind[i] = (wx * g - cx) * nor[i * 3] + wy * nor[i * 3 + 1] + (wz * g - cz) * nor[i * 3 + 2]; }
    // Compliance / h^2 of every kind of thread. These numbers travel to the loops in an array: as arguments each would become an object in every sub-step
    const f2 = 1 / (h * h); K[RIGID] = 0; K[YARN] = f2 / 22000; K[SHEAR] = f2 / tune.shear; K[FOLD] = f2 / tune.bendV; K[ROLL] = f2 / tune.bendH; K[CALM] = (1 - Math.exp(-tune.calm * h)) * .5; K[LEAD] = 1 - Math.exp(-70 * h); K[EASE] = OUT * k * h;
    // A giant who moves as fast as a man throws his cloth twice as hard: his hips drop faster than free fall when he runs. Belt cloths therefore fall as at human size, a cape half as much more
    const slow = Math.exp(-(tune.damp + quiet) * h), fall = 9.81 * (this.belt ? k : Math.sqrt(k)) * h, top = 11 * Math.sqrt(k), top2 = top * top;
    for (let s = 1; s <= n; s++) {
      const u = s / n; this.Sp.set(S); this.Lp.set(L); lerp(S, S0, body.sliceTo, s, n, S.length); lerp(L, L0, body.to, s, n, L.length); lerp(this.O, this.O0, this.O1, s, n, body.low * SIDES);
      for (let i = 0; i < C * 3; i++) { const q = gA[i] + (gB[i] - gA[i]) * u; v[i] = (q - p[i]) * ih; o[i] = p[i]; p[i] = q; }
      for (let r = 1, i = C, a = C * 3; r < R; r++) {
        const open = tune.drag * (.45 + .75 * r / R) * h; // the back shelters the upper part from the wind
        for (let c = 0; c < C; c++, i++, a += 3) {
          let x = v[a] * slow, y = v[a + 1] * slow - fall, z = v[a + 2] * slow; const nx = nor[a], ny = nor[a + 1], nz = nor[a + 2], f = wind[i] - x * nx - y * ny - z * nz, m = Math.min(.5, open * Math.abs(f)) * f; x += m * nx; y += m * ny; z += m * nz;
          const q = x * x + y * y + z * z; if (q > top2) { const t = top / Math.sqrt(q); x *= t; y *= t; z *= t; }
          const X = p[a], Y = p[a + 1], Z = p[a + 2]; o[a] = X; o[a + 1] = Y; o[a + 2] = Z; p[a] = X + x * h; p[a + 1] = Y + y * h; p[a + 2] = Z + z * h;
        }
      }
      this.tethers();
      down(p, this.lenV, C, R, 1, 0, RIGID, YARN); across(p, this.lenH, C, R, 1, RIGID, YARN); down(p, this.lenA, C, R, 1, 1, SHEAR, SHEAR); down(p, this.lenB, C, R, 1, -1, SHEAR, SHEAR); down(p, this.foldV, C, R, 2, 0, FOLD, FOLD); across(p, this.foldH, C, R, 2, ROLL, ROLL);
      if (!this.belt) this.lead(s, n); this.sheet(); if (this.lying) this.lie(s, n); this.trunk(); for (let j = 0; j < this.limbs.length; j++) if (this.count[j]) this.limb(j); if (this.belt) this.lead(s, n); // a belt is stronger than what pushes from below
      for (let a = C * 3; a < N * 3; a += 3) if (p[a + 1] < floor) { // lying on the ground
        const d = floor - p[a + 1], x = p[a] - o[a] + cx * h, z = p[a + 2] - o[a + 2] + cz * h, l = Math.sqrt(x * x + z * z), m = l > 1e-9 ? Math.min(1, .75 * d / l) : 0, e = d - Math.max(0, o[a + 1] - p[a + 1]); p[a] -= x * m; p[a + 2] -= z * m; p[a + 1] = floor; if (e > 0) o[a + 1] += e;
      }
      for (let i = C * 3; i < N * 3; i++) v[i] = (p[i] - o[i]) * ih;
      if (this.belt) this.ballast(); sootheDown(v, C, R); sootheAcross(v, C, R); // threads rub against each other: that is what makes wool heavy
    }
    for (let i = 0; i < 12 && this.limit() > 1.03; i++); // once is enough, unless a knee kicks it or he lies on it
  }
  /** the first rows stay close to where the body carries them */
  private lead(s: number, n: number): void {
    const { p, gA, gB, gR } = this, u = s / n;
    for (let i = this.cols, e = this.guided * i; i < e; i++) { const a = i * 3, m = gR[i], x = gA[a] + (gB[a] - gA[a]) * u, y = gA[a + 1] + (gB[a + 1] - gA[a + 1]) * u, z = gA[a + 2] + (gB[a + 2] - gA[a + 2]) * u, dx = p[a] - x, dy = p[a + 1] - y, dz = p[a + 2] - z, d = dx * dx + dy * dy + dz * dz; if (d > m * m) { const q = m / Math.sqrt(d); p[a] = x + dx * q; p[a + 1] = y + dy * q; p[a + 2] = z + dz * q; } }
  }
  /** Tabards and skirts have lead in the hem: what a rising knee throws up loses its swing before it flies over the belt. Only while the body is more or less upright.
   *  The ramps are written out: a function would hand back an object for every number */
  private ballast(): void {
    const { p, v, S, tether, cols: C, rows: R } = this, ux = S[6], uy = S[7], uz = S[8], e = (uy - .35) / .35, g = e < 1 ? e : 1, most = K[LEAD] * g * g * (3 - 2 * g); if (e <= 0) return; // slice 0 stands on the hips
    for (let r = 1, i = C, a = C * 3; r < R; r++) for (let c = 0, b = 0; c < C; c++, i++, a += 3, b += 3) {
      const t = ((p[a] - p[b]) * ux + (p[a + 1] - p[b + 1]) * uy + (p[a + 2] - p[b + 2]) * uz) / tether[i]; if (t < -.6) continue; const w = (v[a] - v[b]) * ux + (v[a + 1] - v[b + 1]) * uy + (v[a + 2] - v[b + 2]) * uz; if (w <= 0) continue;
      const f = t < -.2 ? (t + .6) * 2.5 : 1, q = w * most * f * f * (3 - 2 * f); v[a] -= ux * q; v[a + 1] -= uy * q; v[a + 2] -= uz * q;
    }
  }
  /** Wool does not give. Whatever a violent jerk has pulled longer than a tenth is shortened before anybody sees it, from the pins downwards */
  private limit(): number {
    const { p, lenH, lenV, cols: C, rows: R } = this, most = 1.1; let worst = 1;
    for (let r = 1; r < R; r++) {
      const a0 = r * C * 3; for (let way = 0; way < 2; way++) for (let k = 0; k + 1 < C; k++) { // threads across: from the left and from the right
        const c = way ? C - 2 - k : k, a = a0 + c * 3, b = a + 3, dx = p[b] - p[a], dy = p[b + 1] - p[a + 1], dz = p[b + 2] - p[a + 2], d2 = dx * dx + dy * dy + dz * dz, L = lenH[r * C + c] * most; if (d2 <= L * L) continue;
        const d = Math.sqrt(d2), q = (1 - L / d) * .5; if (d / L > worst) worst = d / L; p[a] += dx * q; p[a + 1] += dy * q; p[a + 2] += dz * q; p[b] -= dx * q; p[b + 1] -= dy * q; p[b + 2] -= dz * q;
      }
      for (let c = 0, b = a0, a = a0 - C * 3; c < C; c++, a += 3, b += 3) { const dx = p[b] - p[a], dy = p[b + 1] - p[a + 1], dz = p[b + 2] - p[a + 2], d2 = dx * dx + dy * dy + dz * dz, L = lenV[(r - 1) * C + c] * most; if (d2 > L * L) { const q = L / Math.sqrt(d2); if (1 / q > worst) worst = 1 / q; p[b] = p[a] + dx * q; p[b + 1] = p[a + 1] + dy * q; p[b + 2] = p[a + 2] + dz * q; } }
    }
    return worst;
  }
  /** Which points can come near which part of the body before this frame is over? Only those are tested in the sub-steps */
  private gather(dt: number): void {
    const { p, v, near, count, held, cols: C, n: N, k, limbs, L0, S0, body } = this, M = limbs.length, to = body.to, st = body.sliceTo; let m = 0; for (let a = C * 3; a < N * 3; a += 3) { const q = v[a] * v[a] + v[a + 1] * v[a + 1] + v[a + 2] * v[a + 2]; if (q > m) m = q; }
    m = this.margin = Math.sqrt(m) * dt + 5 * dt * dt + .02 * k;
    for (let j = 0; j < M + 2; j++) {
      if (j > M && !body.plate) { count[j] = 0; break; }
      let x0 = Infinity, x1 = -Infinity, y0 = Infinity, y1 = -Infinity, z0 = Infinity, z1 = -Infinity, R: number;
      if (j < M) { const l = body.limbs[limbs[j]], q = limbs[j] * 6; R = Math.max(l.ra, l.rb); for (let e = q; e < q + 6; e += 3) { x0 = Math.min(x0, L0[e], to[e]); x1 = Math.max(x1, L0[e], to[e]); y0 = Math.min(y0, L0[e + 1], to[e + 1]); y1 = Math.max(y1, L0[e + 1], to[e + 1]); z0 = Math.min(z0, L0[e + 2], to[e + 2]); z1 = Math.max(z1, L0[e + 2], to[e + 2]); } }
      else if (j > M) { const q = SLICES * 12; R = body.plate!.far; x0 = Math.min(S0[q], st[q]); x1 = Math.max(S0[q], st[q]); y0 = Math.min(S0[q + 1], st[q + 1]); y1 = Math.max(S0[q + 1], st[q + 1]); z0 = Math.min(S0[q + 2], st[q + 2]); z1 = Math.max(S0[q + 2], st[q + 2]); }
      else { R = body.widest; for (let e = 0; e < SLICES * 12; e += 12) { x0 = Math.min(x0, S0[e], st[e]); x1 = Math.max(x1, S0[e], st[e]); y0 = Math.min(y0, S0[e + 1], st[e + 1]); y1 = Math.max(y1, S0[e + 1], st[e + 1]); z0 = Math.min(z0, S0[e + 2], st[e + 2]); z1 = Math.max(z1, S0[e + 2], st[e + 2]); } }
      R = (R + this.thick) * k + m; x0 -= R; x1 += R; y0 -= R; y1 += R; z0 -= R; z1 += R; let n = 0; const at = j * N;
      for (let i = C, a = C * 3; i < N; i++, a += 3) if (!held[i] && p[a] > x0 && p[a] < x1 && p[a + 1] > y0 && p[a + 1] < y1 && p[a + 2] > z0 && p[a + 2] < z1) near[at + n++] = i; else if (j > M) this.facing[i] = 0; count[j] = n;
    }
  }
  /** no point may be farther from its pin than the length of the cloth between them */
  private tethers(): void {
    const { p, tether, cols: C, rows: R } = this;
    for (let r = 1, i = C, a = C * 3; r < R; r++) for (let c = 0, b = 0; c < C; c++, i++, a += 3, b += 3) { const m = tether[i], dx = p[a] - p[b], dy = p[a + 1] - p[b + 1], dz = p[a + 2] - p[b + 2], d = dx * dx + dy * dy + dz * dz; if (d > m * m) { const q = m / Math.sqrt(d); p[a] = p[b] + dx * q; p[a + 1] = p[b + 1] + dy * q; p[a + 2] = p[b + 2] + dz * q; } }
  }
  private normals(): void {
    const { p, nor, cols: C, rows: R } = this;
    for (let r = 0; r < R; r++) for (let c = 0; c < C; c++) {
      const i = (r * C + c) * 3, l = c > 0 ? i - 3 : i, q = c < C - 1 ? i + 3 : i, t = r > 0 ? i - C * 3 : i, b = r < R - 1 ? i + C * 3 : i, ux = p[q] - p[l], uy = p[q + 1] - p[l + 1], uz = p[q + 2] - p[l + 2], vx = p[b] - p[t], vy = p[b + 1] - p[t + 1], vz = p[b + 2] - p[t + 2];
      const x = uy * vz - uz * vy, y = uz * vx - ux * vz, z = ux * vy - uy * vx, m = 1 / (Math.sqrt(x * x + y * y + z * z) + 1e-12); nor[i] = x * m; nor[i + 1] = y * m; nor[i + 2] = z * m;
    }
  }

  /** out of the trunk, along the direction from its axis */
  private trunk(): void {
    const { p, o, S, Sp, O, slack, slice, home, body, k, near, limbs, n: N } = this, th = this.thick * k, most = .02 * k, low = body.low, edge = this.edge, far = body.widest * k + th, at = limbs.length * N, last = at + this.count[limbs.length];
    for (let t = at; t < last; t++) {
      const i = near[t], a = i * 3, px = p[a], py = p[a + 1], pz = p[a + 2]; let s = slice[i], q = 0, j = 0, lo = 0, hi = 0;
      // Between which two slices, and where? Measured from both of them, so that nothing falls through where a bend of the body spreads them apart
      for (let t = 0; t < 5; t++) { q = s * 12; j = q + 12; lo = (px - S[q]) * S[q + 6] + (py - S[q + 1]) * S[q + 7] + (pz - S[q + 2]) * S[q + 8]; hi = (S[j] - px) * S[j + 6] + (S[j + 1] - py) * S[j + 7] + (S[j + 2] - pz) * S[j + 8]; if (lo < 0 && s > 0) s--; else if (hi < 0 && s < SLICES - 2) s++; else break; }
      slice[i] = s; if (lo < 0 || hi < 0 || lo + hi < 1e-9) continue;
      const f = lo / (lo + hi), e = 1 - f, dx = px - S[q] * e - S[j] * f, dy = py - S[q + 1] * e - S[j + 1] * f, dz = pz - S[q + 2] * e - S[j + 2] * f, X = S[q + 3] * e + S[j + 3] * f, Y = S[q + 4] * e + S[j + 4] * f, Z = S[q + 5] * e + S[j + 5] * f, FX = S[q + 9] * e + S[j + 9] * f, FY = S[q + 10] * e + S[j + 10] * f, FZ = S[q + 11] * e + S[j + 11] * f;
      let x = dx * X + dy * Y + dz * Z, z = dx * FX + dy * FY + dz * FZ; const d2 = x * x + z * z; if (d2 > far * far) continue; const d = Math.sqrt(d2);
      const bare = radius(O, s, f, x, z); let r = bare * k + th + slack[i]; if (d >= r || bare < NONE) continue;
      // deep inside, the way out is the side it belongs to
      const sunk = (.5 - d / r) * 2.5, part = sunk > 0 ? (sunk < 1 ? sunk : 1) : 0, lost = part * part * (3 - 2 * part); let ux = d > 1e-9 ? x / d : 0, uz = d > 1e-9 ? z / d : 0; if (lost > 0) { ux += (home[i * 2] - ux) * lost; uz += (home[i * 2 + 1] - uz) * lost; const l = Math.sqrt(ux * ux + uz * uz); if (l < 1e-6) { ux = home[i * 2]; uz = home[i * 2 + 1]; } else { ux /= l; uz /= l; } r = radius(O, s, f, ux, uz) * k + th + slack[i]; }
      let m = r - (x * ux + z * uz); if (m <= 0) continue;
      if (s < low && m > .03 * k) { const v = diamond(x, z) * (SIDES / 4), h = (s + f - edge[Math.floor(v) % SIDES]) * body.gap * k; m *= smoothRamp(h * 1.6 + .03 * k - m, 0, .04 * k); if (m <= 0) continue; } // came in from below, under the hem: leave it there
      if (s === 0 && lo < END * k) m *= lo / (END * k); // below the hips there is nothing: a point that hangs there would be thrown out in one step and left alone in the next
      if (m > most) m = most; const nx = X * ux + FX * uz, ny = Y * ux + FY * uz, nz = Z * ux + FZ * uz;
      contact(p, o, a, nx, ny, nz, m, (S[q] - Sp[q]) * e + (S[j] - Sp[j]) * f, (S[q + 1] - Sp[q + 1]) * e + (S[j + 1] - Sp[j + 1]) * f, (S[q + 2] - Sp[q + 2]) * e + (S[j + 2] - Sp[j + 2]) * f, .35, s < low ? K[EASE] : most);
    }
  }
  /**
   * The shield is thin and swings fast. A point stays on the side it came from, so the shield can push the cloth along but never pass through it. When it comes
   * edge on, its rim pushes the cloth ahead; what is far inside the outline by then has been somewhere else, and gets the side it is on now.
   */
  private sheet(): void {
    const { p, o, S, Sp, body, k, near, facing, n: N } = this, P = body.plate, row = this.limbs.length + 1, at = row * N, last = at + this.count[row]; if (!P || last === at) return;
    const { bow: B, rim, far } = P, q = SLICES * 12, il = 1 / len3(S[q + 9], S[q + 10], S[q + 11]), nx = S[q + 9] * il, ny = S[q + 10] * il, nz = S[q + 11] * il, ik = 1 / k, thick = .012 + this.thick, half = thick * k, lip = Math.max(half, .036 * k), reach = (far + .05) * (far + .05);
    for (let t = at; t < last; t++) {
      const i = near[t], a = i * 3, dx = p[a] - S[q], dy = p[a + 1] - S[q + 1], dz = p[a + 2] - S[q + 2], x = (dx * S[q + 3] + dy * S[q + 4] + dz * S[q + 5]) * ik, y = (dx * S[q + 6] + dy * S[q + 7] + dz * S[q + 8]) * ik, d2 = x * x + y * y; let f = facing[i];
      if (d2 > reach) { facing[i] = 0; continue; } const d = Math.sqrt(d2), out = radius(rim, 0, 0, x, y) - d; if (out < (f ? -.04 : -thick)) { facing[i] = 0; continue; }
      const z = (B[0] + B[1] * x + B[2] * y + B[3] * x * x + B[4] * y * y) * k, h = dx * nx + dy * ny + dz * nz - z; let m: number, ux = nx, uy = ny, uz = nz;
      if (f === 0 && h < lip && h > -lip && out < .07) { m = (out + thick) * k; const c = x / d, s = y / d; ux = S[q + 3] * c + S[q + 6] * s; uy = S[q + 4] * c + S[q + 7] * s; uz = S[q + 5] * c + S[q + 8] * s; }
      else { if (f === 0) f = facing[i] = h < 0 ? -1 : 1; m = half - h * f; if (m <= 0) continue; if (m > .15 * k) { facing[i] = -f; continue; } ux *= f; uy *= f; uz *= f; }
      const X = x * k, Y = y * k; contact(p, o, a, ux, uy, uz, m, S[q] - Sp[q] + (S[q + 3] - Sp[q + 3]) * X + (S[q + 6] - Sp[q + 6]) * Y + (S[q + 9] - Sp[q + 9]) * z, S[q + 1] - Sp[q + 1] + (S[q + 4] - Sp[q + 4]) * X + (S[q + 7] - Sp[q + 7]) * Y + (S[q + 10] - Sp[q + 10]) * z, S[q + 2] - Sp[q + 2] + (S[q + 5] - Sp[q + 5]) * X + (S[q + 8] - Sp[q + 8]) * Y + (S[q + 11] - Sp[q + 11]) * z, .3, m);
    }
  }
  /**
   * Where does the cloth below lie, seen from each point of this one? Outside is away from the axis of the body, as in trunk(). The cloth itself cannot tell: its pleats are as steep as they are wide, its hem may be crumpled
   * or twisted. The surface is the hull of the points around, each with a dome on it: it changes smoothly when another point becomes the nearest, and is round at the edge. Returns how many points may touch it
   */
  private layer(U: Cloth): number {
    const { p, mate, uA, uB, face, list, S, cols: C, n: N, k, margin } = this, c1 = U.cols, r1 = U.rows, row = c1 * 3, reach = .02 * k * k, bend = 1 / (.16 * k), gap = .012 * k, deep = .11 * k, ig = 1 / (this.body.gap * k); let m = 0;
    for (let i = C, a = C * 3; i < N; i++, a += 3) {
      const x = p[a], y = p[a + 1], z = p[a + 2], j = mate[i]; let c = j % c1, r = (j - c) / c1, b = j * 3, dx = uA[b] - x, dy = uA[b + 1] - y, dz = uA[b + 2] - z, d = dx * dx + dy * dy + dz * dz;
      for (let hop = 0; hop < 6; hop++) { // walk on to the nearest
        let way = 0; for (let w = 1; w < 5; w++) { if (w === 1 ? c === 0 : w === 2 ? c === c1 - 1 : w === 3 ? r === 0 : r === r1 - 1) continue; const q = b + (w === 1 ? -3 : w === 2 ? 3 : w === 3 ? -row : row); dx = uA[q] - x; dy = uA[q + 1] - y; dz = uA[q + 2] - z; const e = dx * dx + dy * dy + dz * dz; if (e < d) { d = e; way = w; } }
        if (!way) break; if (way === 1) c--; else if (way === 2) c++; else if (way === 3) r--; else r++; b = (r * c1 + c) * 3;
      }
      mate[i] = r * c1 + c; if (d > reach) continue;
      const h0 = ((x - S[0]) * S[6] + (y - S[1]) * S[7] + (z - S[2]) * S[8]) * ig, g0 = h0 > 0 ? Math.min(h0, SLICES - 1.001) : 0, q0 = Math.floor(g0) * 12, q1 = q0 + 12, f = g0 - Math.floor(g0), e = 1 - f, vx = S[q0 + 6] * e + S[q1 + 6] * f, vy = S[q0 + 7] * e + S[q1 + 7] * f, vz = S[q0 + 8] * e + S[q1 + 8] * f;
      let nx = x - S[q0] * e - S[q1] * f, ny = y - S[q0 + 1] * e - S[q1 + 1] * f, nz = z - S[q0 + 2] * e - S[q1 + 2] * f; const up = nx * vx + ny * vy + nz * vz; nx -= vx * up; ny -= vy * up; nz -= vz * up; const l = Math.sqrt(nx * nx + ny * ny + nz * nz); if (l < 1e-9) continue; nx /= l; ny /= l; nz /= l;
      let from = -Infinity, to = -Infinity, sx = 0, sy = 0, sz = 0;
      for (let s = r > 0 ? r - 1 : 0; s <= r + 1 && s < r1; s++) for (let t = 0; t < c1; t++) { // all of the row: where pleats are deep, columns far apart lie side by side
        const q = (s * c1 + t) * 3; dx = uA[q] - x; dy = uA[q + 1] - y; dz = uA[q + 2] - z; const h = dx * nx + dy * ny + dz * nz, sink = (dx * dx + dy * dy + dz * dz - h * h) * bend, g = (uB[q] - x) * nx + (uB[q + 1] - y) * ny + (uB[q + 2] - z) * nz - sink; if (h - sink > from) { from = h - sink; sx = dx - h * nx; sy = dy - h * ny; sz = dz - h * nz; } if (g > to) to = g;
      }
      if ((from < -gap - margin && to < -gap - margin) || from > deep) continue; const lean = 2 * bend * smoothRamp(Math.sqrt(sx * sx + sy * sy + sz * sz), .03 * k, .06 * k); sx = nx - lean * sx; sy = ny - lean * sy; sz = nz - lean * sz; const w = 1 / Math.sqrt(sx * sx + sy * sy + sz * sz); nx = sx * w; ny = sy * w; nz = sz * w; from *= w; to *= w; // beyond the edge it leans over with the dome
      const o = m * 8, h = x * nx + y * ny + z * nz + gap; list[m++] = i; face[o] = nx; face[o + 1] = ny; face[o + 2] = nz; face[o + 3] = h + from; face[o + 4] = to - from; face[o + 5] = uB[b] - uA[b]; face[o + 6] = uB[b + 1] - uA[b + 1]; face[o + 7] = uB[b + 2] - uA[b + 2];
    }
    return m;
  }
  private lie(s: number, n: number): void {
    const { p, o, face, list, lying, k } = this, u = s / n, w = 1 / n, most = .02 * k;
    for (let t = 0, f = 0; t < lying; t++, f += 8) { const a = list[t] * 3, x = face[f], y = face[f + 1], z = face[f + 2], m = face[f + 3] + face[f + 4] * u - p[a] * x - p[a + 1] * y - p[a + 2] * z; if (m > 0) contact(p, o, a, x, y, z, m < most ? m : most, face[f + 5] * w, face[f + 6] * w, face[f + 7] * w, .3, most); }
  }
  /** out of a round cone */
  private limb(j: number): void {
    const { p, o, L, Lp, slackL, k, near, n: N } = this, id = this.limbs[j], M = this.limbs.length, q = id * 6, l = this.body.limbs[id], th = this.thick * k, ra = l.ra * k + th, rb = l.rb * k + th, most = .025 * k;
    const ax = L[q], ay = L[q + 1], az = L[q + 2], bx = L[q + 3] - ax, by = L[q + 4] - ay, bz = L[q + 5] - az, il = 1 / (bx * bx + by * by + bz * bz + 1e-12);
    for (let g = j * N, last = g + this.count[j]; g < last; g++) {
      const i = near[g], a = i * 3, x = p[a], y = p[a + 1], z = p[a + 2]; let t = ((x - ax) * bx + (y - ay) * by + (z - az) * bz) * il; t = t < 0 ? 0 : t > 1 ? 1 : t; const dx = x - ax - bx * t, dy = y - ay - by * t, dz = z - az - bz * t, r = ra + (rb - ra) * t + slackL[i * M + j], d2 = dx * dx + dy * dy + dz * dz; if (r <= 0 || d2 >= r * r || d2 < 1e-12) continue;
      const d = Math.sqrt(d2), m = Math.min(most, r - d), id_ = 1 / d, e = 1 - t;
      contact(p, o, a, dx * id_, dy * id_, dz * id_, m, (L[q] - Lp[q]) * e + (L[q + 3] - Lp[q + 3]) * t, (L[q + 1] - Lp[q + 1]) * e + (L[q + 4] - Lp[q + 4]) * t, (L[q + 2] - Lp[q + 2]) * e + (L[q + 5] - Lp[q + 5]) * t, .3, most);
    }
  }

  /* -------------------------------------------------------------- drawing */

  /** writes the smooth surface, in the frame of the character's root */
  draw(at: Stand): void {
    const { p, half: H, tc, tr, cols: C, rows: R, fc, fr } = this, P = this.pos.array as Float32Array, Q = this.nrm.array as Float32Array, cs = Math.cos(at.yaw), sn = Math.sin(at.yaw), ik = 1 / this.k, side = this.side;
    for (let r = 0; r < R; r++) for (let c = 0; c < fc; c++) {
      let x = 0, y = 0, z = 0; for (let t = 0, i = c * TAPS; t < TAPS; t++, i++) { const w = tc.w[i], a = (r * C + tc.i[i]) * 3; x += p[a] * w; y += p[a + 1] * w; z += p[a + 2] * w; }
      x = (x - at.x) * ik; y = (y - at.y) * ik; z = (z - at.z) * ik; const o = (r * fc + c) * 3; H[o] = x * cs - z * sn; H[o + 1] = y; H[o + 2] = x * sn + z * cs;
    }
    for (let r = 0, o = 0; r < fr; r++) {
      const i = r * TAPS, i0 = tr.i[i] * fc * 3, i1 = tr.i[i + 1] * fc * 3, i2 = tr.i[i + 2] * fc * 3, i3 = tr.i[i + 3] * fc * 3, i4 = tr.i[i + 4] * fc * 3, i5 = tr.i[i + 5] * fc * 3, w0 = tr.w[i], w1 = tr.w[i + 1], w2 = tr.w[i + 2], w3 = tr.w[i + 3], w4 = tr.w[i + 4], w5 = tr.w[i + 5];
      for (let c = 0; c < fc * 3; c++, o++) P[o] = H[i0 + c] * w0 + H[i1 + c] * w1 + H[i2 + c] * w2 + H[i3 + c] * w3 + H[i4 + c] * w4 + H[i5 + c] * w5;
    }
    const row = fc * 3;
    for (let r = 0; r < fr; r++) for (let c = 0; c < fc; c++) {
      const i = (r * fc + c) * 3, a = c > 0 ? i - 3 : i, b = c < fc - 1 ? i + 3 : i, t = r > 0 ? i - row : i, d = r < fr - 1 ? i + row : i, ux = P[b] - P[a], uy = P[b + 1] - P[a + 1], uz = P[b + 2] - P[a + 2], vx = P[d] - P[t], vy = P[d + 1] - P[t + 1], vz = P[d + 2] - P[t + 2];
      const x = uy * vz - uz * vy, y = uz * vx - ux * vz, z = ux * vy - uy * vx, m = side / (Math.sqrt(x * x + y * y + z * z) + 1e-20); Q[i] = x * m; Q[i + 1] = y * m; Q[i + 2] = z * m;
    }
    this.pos.needsUpdate = this.nrm.needsUpdate = true;
  }

  /** For tests. stretch: longest thread below the pinned row, and which one (close to the pins: compared with how far the bones pull those apart), long: farthest from a pin (1 = natural length), speed: m/s, depth: deepest point below the skin (m, human scale), inside: points deeper than 1.5 cm */
  measure(): { stretch: number; at: string; long: number; depth: number; inside: number; speed: number } {
    const { p, v, cols: C, rows: R, n: N, k, lenV, lenH, body, limbs } = this, o = { stretch: 0, at: '', long: 0, depth: 0, inside: 0, speed: 0 }, dist = (a: number, b: number) => Math.hypot(p[a * 3] - p[b * 3], p[a * 3 + 1] - p[b * 3 + 1], p[a * 3 + 2] - p[b * 3 + 2]);
    const thread = (i: number, j: number, rest: number) => { const s = dist(i, j) / rest; if (s > o.stretch) { o.stretch = s; o.at = `${Math.floor(i / C)}/${i % C} ${j > i + 1 ? 'down' : 'across'}`; } };
    for (let i = 0; i < N; i++) { const c = i % C; if (i + C < N) thread(i, i + C, lenV[i]); if (i >= C && c + 1 < C) thread(i, i + 1, lenH[i] * (i < C * 3 ? Math.max(1, dist(c, c + 1) / lenH[c]) : 1)); if (i >= C) { o.long = Math.max(o.long, dist(i, c) / this.tether[i]); o.speed = Math.max(o.speed, Math.hypot(v[i * 3], v[i * 3 + 1], v[i * 3 + 2])); } }
    const S = body.sliceTo, L = body.to, D = new Float64Array(3);
    for (let i = C; i < N; i++) if (!this.held[i]) {
      const x = p[i * 3], y = p[i * 3 + 1], z = p[i * 3 + 2]; let d = 0;
      limbs.forEach((id, j) => { const q = id * 6, l = body.limbs[id], bx = L[q + 3] - L[q], by = L[q + 4] - L[q + 1], bz = L[q + 5] - L[q + 2], t = clamp(((x - L[q]) * bx + (y - L[q + 1]) * by + (z - L[q + 2]) * bz) / (bx * bx + by * by + bz * bz + 1e-12), 0, 1); d = Math.max(d, l.ra + (l.rb - l.ra) * t + Math.min(0, this.slackL[i * limbs.length + j] / k + this.thick) - Math.hypot(x - L[q] - bx * t, y - L[q + 1] - by * t, z - L[q + 2] - bz * t) / k); });
      for (let s = 0; s + 1 < SLICES; s++) {
        const q = s * 12, j = q + 12, lo = (x - S[q]) * S[q + 6] + (y - S[q + 1]) * S[q + 7] + (z - S[q + 2]) * S[q + 8], hi = (S[j] - x) * S[j + 6] + (S[j + 1] - y) * S[j + 7] + (S[j + 2] - z) * S[j + 8]; if (lo < 0 || hi < 0 || lo + hi < 1e-9) continue; const f = lo / (lo + hi), e = 1 - f; for (let a = 0; a < 3; a++) D[a] = p[i * 3 + a] - S[q + a] * e - S[j + a] * f;
        let X = 0, Z = 0; for (let a = 0; a < 3; a++) { X += D[a] * (S[q + 3 + a] * e + S[j + 3 + a] * f); Z += D[a] * (S[q + 9 + a] * e + S[j + 9 + a] * f); } const l = Math.hypot(X, Z) / k; const O = radius(this.O1, s, f, X, Z); if (l < body.widest && O > NONE) d = Math.max(d, O + Math.min(0, this.slack[i] / k + this.thick) - l);
      }
      o.depth = Math.max(o.depth, d); if (d > .015) o.inside++;
    }
    return o;
  }

  /** wireframe for the test stage */
  debug(view: { show: Record<string, boolean>; line(a: THREE.Vector3, b: THREE.Vector3, c: THREE.Color): void }): void {
    if (!view.show.cloth) return; const { p, cols: C, rows: R } = this, A = new THREE.Vector3(), B = new THREE.Vector3(), warp = new THREE.Color(.2, .8, 1), weft = new THREE.Color(.1, .4, .6), pin = new THREE.Color(1, .3, .2);
    for (let r = 0; r < R; r++) for (let c = 0; c < C; c++) { const i = r * C + c; A.fromArray(p, i * 3); if (r + 1 < R) view.line(A, B.fromArray(p, (i + C) * 3), warp); if (c + 1 < C) view.line(A, B.fromArray(p, (i + 1) * 3), r ? weft : pin); }
  }
}

const W: Arr = new Float64Array(12);
const RIGID = 0, YARN = 1, SHEAR = 2, FOLD = 3, ROLL = 4, CALM = 5, LEAD = 6, EASE = 7, K = new Float64Array(8);
/** Carries triples into the moving frame. Of every `each` numbers the first three are a point (if point = 1), the others directions */
function ride(a: Float64Array, F: Float64Array, each: number, point: number): void {
  const c = F[0], s = F[1], px = F[2], pz = F[3], dx = F[4], dy = F[5], dz = F[6]; if (s === 0 && dx === 0 && dy === 0 && dz === 0) return;
  for (let i = 0; i < a.length; i += 3) { if (point && i % each === 0) { const x = a[i] - px, z = a[i + 2] - pz; a[i] = px + x * c + z * s + dx; a[i + 1] += dy; a[i + 2] = pz + z * c - x * s + dz; } else { const x = a[i], z = a[i + 2]; a[i] = x * c + z * s; a[i + 2] = z * c - x * s; } }
}
/** from = places seen from the body, to = the same in the world */
function carry(from: Float64Array, to: Float64Array, at: Stand): void { const c = Math.cos(at.yaw), s = Math.sin(at.yaw); for (let i = 0; i < from.length; i += 3) { const x = from[i], z = from[i + 2]; to[i] = at.x + x * c + z * s; to[i + 1] = at.y + from[i + 1]; to[i + 2] = at.z + z * c - x * s; } }
/** o = the way from a to b, s of m steps done. Whole numbers go in, so that no number object is made for the share */
function lerp(o: Float64Array, a: Float64Array, b: Float64Array, s: number, m: number, n: number): void { const u = s / m; for (let i = 0; i < n; i++) o[i] = a[i] + (b[i] - a[i]) * u; }

/**
 * One pass over all pairs (r, c) - (r + dr, c + dc): both ends move towards their natural distance. Row 0 is pinned. pull and push = where in K the
 * compliance against stretching and squeezing is found. Neighbouring turns of the inner loop never touch the same point, so the processor can overlap them.
 */
function down(p: Float64Array, rest: Float64Array, C: number, R: number, dr: number, dc: number, pull: number, push: number): void {
  const step = (dr * C + dc) * 3, c0 = dc < 0 ? -dc : 0, c1 = dc > 0 ? C - dc : C;
  for (let r = 0; r + dr < R; r++) {
    const free = r ? 2 : 1, kl = 1 / (free + K[pull]), kp = 1 / (free + K[push]), up = r ? 1 : 0;
    for (let c = c0, i = r * C + c0, a = i * 3; c < c1; c++, i++, a += 3) {
      const b = a + step, ax = p[a], ay = p[a + 1], az = p[a + 2], bx = p[b], by = p[b + 1], bz = p[b + 2], dx = bx - ax, dy = by - ay, dz = bz - az, d = Math.sqrt(dx * dx + dy * dy + dz * dz + 1e-18), e = d - rest[i], q = (e > 0 ? kl : kp) * e / d, u = q * up;
      p[a] = ax + dx * u; p[a + 1] = ay + dy * u; p[a + 2] = az + dz * u; p[b] = bx - dx * q; p[b + 1] = by - dy * q; p[b + 2] = bz - dz * q;
    }
  }
}
function across(p: Float64Array, rest: Float64Array, C: number, R: number, dc: number, pull: number, push: number): void {
  const step = dc * 3, kl = 1 / (2 + K[pull]), kp = 1 / (2 + K[push]), row = C * 3;
  for (let c = 0; c + dc < C; c++) for (let r = 1, i = C + c, a = i * 3; r < R; r++, i += C, a += row) {
    const b = a + step, ax = p[a], ay = p[a + 1], az = p[a + 2], bx = p[b], by = p[b + 1], bz = p[b + 2], dx = bx - ax, dy = by - ay, dz = bz - az, d = Math.sqrt(dx * dx + dy * dy + dz * dz + 1e-18), e = d - rest[i], q = (e > 0 ? kl : kp) * e / d;
    p[a] = ax + dx * q; p[a + 1] = ay + dy * q; p[a + 2] = az + dz * q; p[b] = bx - dx * q; p[b + 1] = by - dy * q; p[b + 2] = bz - dz * q;
  }
}
/** neighbours pull each other towards a common velocity */
function sootheDown(v: Float64Array, C: number, R: number): void {
  const row = C * 3, k = K[CALM]; for (let b = row; b < row * 2; b++) v[b] -= (v[b] - v[b - row]) * k;
  for (let b = row * 2, n = row * R; b < n; b++) { const a = b - row, x = (v[b] - v[a]) * k; v[a] += x; v[b] -= x; }
}
function sootheAcross(v: Float64Array, C: number, R: number): void {
  const row = C * 3, k = K[CALM]; for (let c = 3; c < row; c++) for (let b = row + c, n = row * R; b < n; b += row) { const a = b - 3, x = (v[b] - v[a]) * k; v[a] += x; v[b] -= x; }
}
/** Pushes a point out by m along n. (mx, my, mz) = how the surface moved in this sub-step. Friction mu. What was inside before is corrected without giving it speed, and by no more than `ease` at once */
function contact(p: Float64Array, o: Float64Array, a: number, nx: number, ny: number, nz: number, m: number, mx: number, my: number, mz: number, mu: number, ease: number): void {
  const dx = p[a] - o[a] - mx, dy = p[a + 1] - o[a + 1] - my, dz = p[a + 2] - o[a + 2] - mz, un = dx * nx + dy * ny + dz * nz, met = un < 0 ? ease - un : ease; if (m > met) m = met;
  const tx = dx - nx * un, ty = dy - ny * un, tz = dz - nz * un, l = Math.sqrt(tx * tx + ty * ty + tz * tz), f = l > 1e-10 ? Math.min(.5, mu * m / l) : 0; // never sticks completely: it would let go with a jerk
  p[a] += nx * m - tx * f; p[a + 1] += ny * m - ty * f; p[a + 2] += nz * m - tz * f;
  const e = m + (un < 0 ? un : 0); if (e > 0) { o[a] += nx * e; o[a + 1] += ny * e; o[a + 2] += nz * e; }
}

/** Weights of a cubic B-spline through n points, sampled at m places, sharpened so that it runs (almost) through the points, ends included */
function taps(n: number, m: number): { i: Int16Array; w: Float64Array } {
  const I = new Int16Array(m * TAPS), Wt = new Float64Array(m * TAPS), K = .75 / 6;
  for (let k = 0; k < m; k++) {
    const x = k * (n - 1) / (m - 1), i = Math.min(n - 2, Math.floor(x)), f = x - i, f2 = f * f, f3 = f2 * f, b = [(1 - 3 * f + 3 * f2 - f3) / 6, (4 - 6 * f2 + 3 * f3) / 6, (1 + 3 * f + 3 * f2 - 3 * f3) / 6, f3 / 6], sum = new Float64Array(n);
    // a point beyond the end is the mirror image of the one before it
    const add = (q: number, w: number) => { if (q < 0) { sum[0] += 2 * w; sum[Math.min(n - 1, -q)] -= w; } else if (q > n - 1) { sum[n - 1] += 2 * w; sum[Math.max(0, 2 * (n - 1) - q)] -= w; } else sum[q] += w; };
    for (let t = 0; t < 4; t++) { const q = i - 1 + t; if (q <= 0 || q >= n - 1) add(q, b[t]); else { add(q, b[t] * (1 + 2 * K)); add(q - 1, -b[t] * K); add(q + 1, -b[t] * K); } }
    let c = 0; for (let q = 0; q < n && c < TAPS; q++) if (Math.abs(sum[q]) > 1e-12) { I[k * TAPS + c] = q; Wt[k * TAPS + c++] = sum[q]; } while (c < TAPS) I[k * TAPS + c++] = i;
  }
  return { i: I, w: Wt };
}

/**
 * Lays the rows of a grid that hangs from a belt anew: the first one below the pins runs along the lower edge of whatever lies on the cloth (hidden: how far down that is in each column, m),
 * because there the cloth bends. The others share the rest of each thread evenly. P is changed, the result tells on which row of the modelled grid each point lies now
 */
function relay(P: Float64Array, C: number, R: number, hidden: number[]): Float64Array {
  const old = Float64Array.from(P), at = new Float64Array(C * R), d = (a: number, b: number) => Math.hypot(old[a * 3] - old[b * 3], old[a * 3 + 1] - old[b * 3 + 1], old[a * 3 + 2] - old[b * 3 + 2]);
  for (let k = 0; k < C; k++) for (let c = 0; c < C; c++) for (const n of [c - 1, c + 1]) if (n >= 0 && n < C) hidden[c] = Math.min(hidden[c], hidden[n] + .7 * d(c, n)); // no steps
  for (let c = 0; c < C; c++) {
    const S = [0]; for (let r = 1; r < R; r++) S.push(S[r - 1] + d((r - 1) * C + c, r * C + c)); if (hidden[c] < .3 * S[1]) hidden[c] = 0; else hidden[c] = Math.min(hidden[c], S[3]);
    const edge = hidden[c] || S[1], each = (S[R - 1] - edge) / (R - 2);
    for (let r = 1; r < R; r++) { const s = edge + each * (r - 1); let q = 0; while (q < R - 2 && S[q + 1] < s) q++; const e = Math.min(1, (s - S[q]) / (S[q + 1] - S[q])), i = r * C + c; at[i] = q + e; for (let k = 0; k < 3; k++) P[i * 3 + k] = old[(q * C + c) * 3 + k] * (1 - e) + old[((q + 1) * C + c) * 3 + k] * e; }
  }
  return at;
}
/** Which vertex sits at which place of the grid? Row 0 is the pinned one. Vertices may be in any order and may be split. The UV set that spans the grid may be any of them */
export function readGrid(mesh: THREE.Mesh, model: THREE.Object3D): { cols: number; rows: number; vertex: Uint32Array } | null {
  const A = mesh.geometry.attributes, read = restReader(mesh, model), P = new THREE.Vector3();
  for (const name of ['uv', 'uv1', 'uv2', 'uv3']) {
    const uv = A[name]; if (!uv) continue; const n = uv.count, U: number[] = [], V: number[] = []; let u0 = Infinity, u1 = -Infinity, v0 = Infinity, v1 = -Infinity; for (let i = 0; i < n; i++) { const u = uv.getX(i), v = uv.getY(i); U.push(u); V.push(v); u0 = Math.min(u0, u); u1 = Math.max(u1, u); v0 = Math.min(v0, v); v1 = Math.max(v1, v); }
    const distinct = (a: number[], span: number) => { const s = [...a].sort((x, y) => x - y); let c = 1; for (let i = 1; i < s.length; i++) if (s[i] - s[i - 1] > span * .004) c++; return c; };
    const cols = Number(mesh.userData.cols) || distinct(U, u1 - u0), rows = Number(mesh.userData.rows) || distinct(V, v1 - v0); if (cols < 3 || rows < 4 || cols * rows > n) continue;
    const vertex = new Uint32Array(cols * rows).fill(0xffffffff); let used = 0, off = 0;
    for (let i = 0; i < n; i++) { const x = (U[i] - u0) / (u1 - u0) * (cols - 1), y = (V[i] - v0) / (v1 - v0) * (rows - 1), c = Math.round(x), r = Math.round(y), k = r * cols + c; off = Math.max(off, Math.abs(x - c), Math.abs(y - r)); if (vertex[k] === 0xffffffff) { vertex[k] = i; used++; } }
    if (used < cols * rows || off > .3) continue;
    // the texture runs either way in v, depending on the exporter: the pinned row is the higher one
    let top = 0; for (let c = 0; c < cols; c++) top += read(vertex[c], P).y - read(vertex[(rows - 1) * cols + c], P).y;
    if (top < 0) { const f = new Uint32Array(vertex.length); for (let r = 0; r < rows; r++) for (let c = 0; c < cols; c++) f[r * cols + c] = vertex[(rows - 1 - r) * cols + c]; vertex.set(f); }
    return { cols, rows, vertex };
  }
  return null;
}
