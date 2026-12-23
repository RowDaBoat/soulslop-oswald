/**
 * Turns the clips of a GLB plus their ClipLibrary entry into something the animator can blend without surprises:
 *  - every clip gets a track for every bone that any clip animates, so a missing track can never let the bind pose through;
 *  - loops that do not close (a missing last frame is common) are closed by spreading the error over the last quarter;
 *  - horizontal root motion is taken out of the pose here, once, and kept as a path. Blending poses can then never move the body twice;
 *  - what else the root bone does (a full turn, a jump) is handed to the pelvis, so the whole tumble of the body lives in one bone;
 *  - tracks are split into a lower body (root, pelvis, legs) and an upper body part;
 *  - feet are analysed: when is which foot planted, how fast does the ground pass under a locomotion clip, where in the cycle do the feet land.
 */
import * as THREE from 'three/webgpu';
import type { ClipEvent, ClipLibrary, ClipMeta } from '../core/types';
import { qCopy, qFromVec, qInvMul, qMul, qPow, qSlerp, vRotInv, wrapPi, type Arr } from './qmath';
import type { Rig } from './rig';

/** samples per second of the derived curves (root path, hips, foot contacts). The clips are authored at 60 */
export const RATE = 60;
const HELPER = /^(pauldron|couter|poleyn|tasset_[fb])_[lr]$/;
const LOWER = /^(root|pelvis|(thigh|calf|foot|ball)_[lr])$/;
/** locomotion clips and the way they travel in character space (+Z forward, +X the character's own left) */
export const TRAVEL: Record<string, [number, number]> = { walk_f: [0, 1], run_f: [0, 1], walk_b: [0, -1], strafe_l: [1, 0], strafe_r: [-1, 0] };

export interface ClipInstance { lower: THREE.AnimationAction; upper: THREE.AnimationAction; busy: boolean }

/** Horizontal path of the root bone, sampled at RATE, in character space. */
export interface RootPath {
  x: Float64Array; z: Float64Array;
  /** heading change taken out of the pose, null when the clip keeps its own yaw */
  yaw: Float64Array | null;
}
export interface Gait {
  /** direction of travel in character space */
  dx: number; dz: number;
  /** gait cycles (right step to right step) per pass of the clip */
  cycles: number;
  /** times at which right, left, right, left ... foot lands. Length 2 * cycles */
  marks: Float64Array;
  /** metres per gait cycle and cycles per second at natural speed, human scale */
  stride: number; cadence: number; speed: number;
  /** speed the feet really have on the ground (0 = could not be measured) and the one the library claims */
  measured: number; claimed: number;
  /** true when the library's step events disagree with the feet and the measured landings are used instead */
  resynced: boolean;
  /** gait phase that looks most like standing: where a walk begins */
  start: number;
}
export interface Clip {
  name: string; meta: ClipMeta; duration: number; loop: boolean; events: readonly ClipEvent[];
  lowerTracks: THREE.KeyframeTrack[]; upperTracks: THREE.KeyframeTrack[]; instances: ClipInstance[];
  path: RootPath | null;
  samples: number;
  /** orientation of the pelvis in character space, 4 per sample: overlays keep their chest direction with it */
  hips: Float64Array;
  /** height of the pelvis relative to the rest pose, one per sample */
  hipHeight: Float32Array;
  /** foot planted 0..1, left and right, 2 per sample */
  contact: Float32Array;
  /** ball of the foot in character space (x, z) for left and right, 4 per sample */
  feet: Float32Array;
  gait: Gait | null;
  /** largest gap in degrees between the last and the first frame before it was closed (loops only) */
  seam: number;
}

interface Keys { t: Float32Array; v: Float32Array }

const T: Arr = new Float64Array(32);

function locate(t: Float32Array, x: number): number { // index of the key at or before x
  let a = 0, b = t.length - 1; if (x >= t[b]) return b;
  while (b - a > 1) { const m = (a + b) >> 1; if (t[m] <= x) a = m; else b = m; }
  return a;
}
function sampleQ(k: Keys, x: number, o: Arr, i: number): void {
  const a = locate(k.t, x), b = Math.min(a + 1, k.t.length - 1), f = a === b ? 0 : Math.max(0, (x - k.t[a]) / (k.t[b] - k.t[a]));
  for (let c = 0; c < 4; c++) { T[c] = k.v[a * 4 + c]; T[4 + c] = k.v[b * 4 + c]; } qSlerp(o, i, T, 0, T, 4, f);
}
function sampleV(k: Keys, x: number, o: Arr, i: number): void {
  const a = locate(k.t, x), b = Math.min(a + 1, k.t.length - 1), f = a === b ? 0 : Math.max(0, (x - k.t[a]) / (k.t[b] - k.t[a]));
  for (let c = 0; c < 3; c++) o[i + c] = k.v[a * 3 + c] + (k.v[b * 3 + c] - k.v[a * 3 + c]) * f;
}

/** Keys of a track, resampled when it is not linear. Always a private copy: exporters share arrays between tracks. */
function readKeys(track: THREE.KeyframeTrack, duration: number): Keys {
  const size = track.getValueSize();
  if (track.getInterpolation() === THREE.InterpolateLinear) return { t: Float32Array.from(track.times), v: Float32Array.from(track.values) };
  const n = Math.round(duration * RATE) + 1, t = new Float32Array(n), v = new Float32Array(n * size), it = (track as any).createInterpolant(new Float32Array(size));
  for (let i = 0; i < n; i++) { t[i] = Math.min(duration, i / RATE); v.set(it.evaluate(t[i]), i * size); }
  return { t, v };
}
/** a track that never changes becomes a single key: cheap to evaluate */
function collapse(k: Keys, size: number, eps: number): Keys {
  for (let i = size; i < k.v.length; i++) if (Math.abs(k.v[i] - k.v[i % size]) > eps) return k;
  return { t: k.t.slice(0, 1), v: k.v.slice(0, size) };
}

/** makes the last key equal to the first. Returns the gap that was there (radians or metres) */
function closeLoop(k: Keys, rot: boolean): number {
  const n = k.t.length; if (n < 3) return 0;
  const size = rot ? 4 : 3, last = (n - 1) * size, d = k.t[n - 1], from = d * .75; let gap = 0;
  if (rot) {
    for (let c = 0; c < 4; c++) { T[c] = k.v[last + c]; T[4 + c] = k.v[c]; } qInvMul(T, 8, T, 0, T, 4);
    gap = 2 * Math.atan2(Math.hypot(T[8], T[9], T[10]), Math.abs(T[11]));
  } else { for (let c = 0; c < 3; c++) { T[8 + c] = k.v[c] - k.v[last + c]; gap = Math.max(gap, Math.abs(T[8 + c])); } }
  if (gap < 1e-5) return gap;
  for (let i = 1; i < n; i++) {
    if (k.t[i] < from) continue;
    const u = (k.t[i] - from) / (d - from), s = u * u * (3 - 2 * u), o = i * size;
    if (rot) { qPow(T, 12, T, 8, s); for (let c = 0; c < 4; c++) T[c] = k.v[o + c]; qMul(T, 16, T, 0, T, 12); for (let c = 0; c < 4; c++) k.v[o + c] = T[16 + c]; }
    else for (let c = 0; c < 3; c++) k.v[o + c] += T[8 + c] * s;
  }
  return gap;
}

/**
 * Reads a track the way three's own interpolants do. One small class for turns and for places: the browser can build it right into the mixer's loop,
 * and no number object is made per track and frame.
 */
class Reader {
  settings: unknown = null; private at = 0;
  constructor(private readonly t: Float32Array, private readonly v: Float32Array, private readonly size: number, public resultBuffer: Arr) {}
  evaluate(x: number): Arr {
    const { t, v, size, resultBuffer: o } = this, last = t.length - 1; let i = this.at;
    while (i < last && t[i + 1] <= x) i++; while (i > 0 && t[i] > x) i--; this.at = i; const a = i * size;
    if (i === last || x <= t[i]) { for (let c = 0; c < size; c++) o[c] = v[a + c]; return o; }
    let f = (x - t[i]) / (t[i + 1] - t[i]), g = 1 - f; const b = a + size;
    if (size === 4) {
      const d = v[a] * v[b] + v[a + 1] * v[b + 1] + v[a + 2] * v[b + 2] + v[a + 3] * v[b + 3], e = d < 0 ? -d : d;
      if (e < .9995) { const h = Math.acos(e), n = 1 / Math.sin(h); g = Math.sin(g * h) * n; f = Math.sin(f * h) * n; } if (d < 0) f = -f;
    }
    for (let c = 0; c < size; c++) o[c] = v[a + c] * g + v[b + c] * f; return o;
  }
}
function track(name: string, k: Keys, size: number): THREE.KeyframeTrack {
  const tr = new (size === 4 ? THREE.QuaternionKeyframeTrack : THREE.VectorKeyframeTrack)(name, k.t as any, k.v as any); (tr as any).createInterpolant = (o: Arr) => new Reader(tr.times, tr.values, size, o); return tr;
}

export function prepareClips(anims: THREE.AnimationClip[], lib: ClipLibrary, rig: Rig): Map<string, Clip> {
  const out = new Map<string, Clip>(), raw = new Map<string, { q: Map<number, Keys>; p: Map<number, Keys>; seam: number }>();
  const turned = new Set<number>(), moved = new Set<number>(), root = rig.need('root'), pelvis = rig.need('pelvis');

  // 1. read the tracks
  for (const [name, meta] of Object.entries(lib.clips)) {
    const a = anims.find(c => c.name === name);
    if (!a) { console.warn(`[characters] clip "${name}" is in the library but not in the GLB`); continue; }
    if (Math.abs(a.duration - meta.duration) > 1.5 / RATE) console.warn(`[characters] clip "${name}": the library says ${meta.duration} s, the GLB ${a.duration.toFixed(4)} s`);
    const q = new Map<number, Keys>(), p = new Map<number, Keys>(); let seam = 0;
    for (const tr of a.tracks) {
      const dot = tr.name.lastIndexOf('.'), bone = tr.name.slice(0, dot), prop = tr.name.slice(dot + 1), i = rig.idx(bone);
      if (i < 0 || HELPER.test(bone)) continue;
      if (prop === 'quaternion') {
        const k = readKeys(tr, meta.duration); if (meta.loop) seam = Math.max(seam, closeLoop(k, true)); q.set(i, collapse(k, 4, 1e-6)); turned.add(i);
      } else if (prop === 'position') {
        const k = readKeys(tr, meta.duration); if (meta.loop && i !== root) closeLoop(k, false);
        const c = collapse(k, 3, 1e-6); p.set(i, c);
        // Blender writes a location channel for every keyed bone. Only those that really leave the rest position are worth blending
        let off = 0; for (let j = 0; j < c.v.length; j++) off = Math.max(off, Math.abs(c.v[j] - rig.restP[i * 3 + j % 3])); if (off > 5e-4 || i === pelvis) moved.add(i);
      }
    }
    raw.set(name, { q, p, seam: seam * 180 / Math.PI });
  }
  turned.add(root); turned.add(pelvis);

  // Mirrored exports happen: when the planted feet of both strafes run with the body instead of against it, the two clips carry each other's name.
  const L = raw.get('strafe_l'), R = raw.get('strafe_r');
  if (L && R && groundFlow(rig, L.q, L.p, lib.clips.strafe_l.duration) > .1 && groundFlow(rig, R.q, R.p, lib.clips.strafe_r.duration) < -.1) {
    console.warn('[characters] strafe_l and strafe_r are swapped in the animation file. Using them the right way round'); raw.set('strafe_l', R); raw.set('strafe_r', L);
    const a = lib.clips.strafe_l, b = lib.clips.strafe_r; lib = { ...lib, clips: { ...lib.clips, strafe_l: b, strafe_r: a } };
  }

  // 2. complete them, take the root motion out, split
  for (const [name, r] of raw) {
    const meta = lib.clips[name], d = meta.duration, samples = Math.max(2, Math.round(d * RATE) + 1);
    const restQ = (i: number): Keys => ({ t: new Float32Array([0]), v: Float32Array.from(rig.restQ.subarray(i * 4, i * 4 + 4)) });
    const restP = (i: number): Keys => ({ t: new Float32Array([0]), v: Float32Array.from(rig.restP.subarray(i * 3, i * 3 + 3)) });
    const q = new Map<number, Keys>(), p = new Map<number, Keys>();
    for (const i of turned) q.set(i, r.q.get(i) ?? restQ(i));
    for (const i of moved) p.set(i, r.p.get(i) ?? restP(i));
    const path = extractRoot(rig, root, r.q.get(root) ?? restQ(root), r.p.get(root) ?? restP(root), d, samples, q, p); flattenRoot(rig, root, pelvis, d, samples, q, p);

    const lowerTracks: THREE.KeyframeTrack[] = [], upperTracks: THREE.KeyframeTrack[] = [];
    for (const [i, k] of q) (LOWER.test(rig.names[i]) ? lowerTracks : upperTracks).push(track(rig.names[i] + '.quaternion', k, 4));
    for (const [i, k] of p) (LOWER.test(rig.names[i]) ? lowerTracks : upperTracks).push(track(rig.names[i] + '.position', k, 3));

    // the end of a loop is its beginning
    const events = meta.events.map(e => ({ ...e, t: meta.loop && e.t >= d - 1e-3 ? 0 : Math.min(Math.max(0, e.t), d) })).sort((a, b) => a.t - b.t);
    const c: Clip = { name, meta, duration: d, loop: meta.loop, events, lowerTracks, upperTracks, instances: [], path, samples, seam: r.seam,
      hips: new Float64Array(samples * 4), hipHeight: new Float32Array(samples), contact: new Float32Array(samples * 2), feet: new Float32Array(samples * 4), gait: null };
    analyseFeet(rig, c, q, p); out.set(name, c);
  }
  const idle = out.get('idle'); for (const c of out.values()) if (c.gait && idle) c.gait.start = startPhase(c, c.gait, idle);
  rig.toRest(); rig.fk();
  return out;
}

/** Splits the root bone's motion into a horizontal path (returned) and what stays in the pose (written to q and p). */
function extractRoot(rig: Rig, root: number, kq: Keys, kp: Keys, d: number, n: number, q: Map<number, Keys>, p: Map<number, Keys>): RootPath | null {
  if (kq.t.length === 1 && kp.t.length === 1) return null;
  const x = new Float64Array(n), z = new Float64Array(n), yaw = new Float64Array(n), W = new Float64Array(16);
  const Q: Keys = { t: new Float32Array(n), v: new Float32Array(n * 4) }, P: Keys = { t: new Float32Array(n), v: new Float32Array(n * 3) };
  // the armature object sits at the origin without rotation (contract), so the root bone's parent space is character space
  let prev = 0, far = 0, turn = 0;
  for (let i = 0; i < n; i++) {
    const t = Math.min(d, i / RATE); Q.t[i] = P.t[i] = t;
    sampleQ(kq, t, W, 0); sampleV(kp, t, W, 4);
    for (let c = 0; c < 4; c++) Q.v[i * 4 + c] = W[c];
    x[i] = W[4] - rig.restP[root * 3]; z[i] = W[6] - rig.restP[root * 3 + 2];
    P.v[i * 3] = rig.restP[root * 3]; P.v[i * 3 + 1] = W[5]; P.v[i * 3 + 2] = rig.restP[root * 3 + 2];
    // heading: where did the rest pose's +Z go?
    for (let c = 0; c < 3; c++) W[8 + c] = -rig.restQ[root * 4 + c]; W[11] = rig.restQ[root * 4 + 3]; qMul(W, 12, W, 0, W, 8);
    const fx = 2 * (W[12] * W[14] + W[15] * W[13]), fz = 1 - 2 * (W[12] * W[12] + W[13] * W[13]), h = Math.atan2(fx, fz);
    yaw[i] = i ? yaw[i - 1] + wrapPi(h - prev) : h; prev = h;
    far = Math.max(far, Math.hypot(x[i] - x[0], z[i] - z[0])); turn = Math.max(turn, Math.abs(yaw[i] - yaw[0]));
  }
  // A turn that ends where it began (a full circle with the mace) belongs to the pose, a turn that leaves the body facing elsewhere does not.
  const net = Math.abs(wrapPi(yaw[n - 1] - yaw[0])) > .35, takeYaw = net && turn > .05;
  if (takeYaw) for (let i = 0; i < n; i++) {
    qFromVec(W, 0, 0, -(yaw[i] - yaw[0]), 0); for (let c = 0; c < 4; c++) W[4 + c] = Q.v[i * 4 + c]; qMul(W, 8, W, 0, W, 4); for (let c = 0; c < 4; c++) Q.v[i * 4 + c] = W[8 + c];
  }
  q.set(root, collapse(Q, 4, 1e-6)); const cp = collapse(P, 3, 1e-6); if (cp.t.length > 1 || p.has(root)) p.set(root, cp);
  if (far < 1e-3 && !takeYaw) return null;
  const x0 = x[0], z0 = z[0], y0 = yaw[0]; for (let i = 0; i < n; i++) { x[i] -= x0; z[i] -= z0; yaw[i] -= y0; }
  return { x, z, yaw: takeYaw ? yaw : null };
}

/** Moves everything the root bone still does into the pelvis and leaves the root bone at rest. */
function flattenRoot(rig: Rig, root: number, pelvis: number, d: number, n: number, q: Map<number, Keys>, p: Map<number, Keys>): void {
  const kq = q.get(root)!, kp = p.get(root), hq = q.get(pelvis)!, hp = p.get(pelvis), W: Arr = new Float64Array(12); let still = kq.t.length === 1 && (!kp || kp.t.length === 1);
  if (still) for (let c = 0; c < 4; c++) if (Math.abs(kq.v[c] - rig.restQ[root * 4 + c]) > 1e-5 || (kp && c < 3 && Math.abs(kp.v[c] - rig.restP[root * 3 + c]) > 1e-5)) still = false;
  if (still || rig.parent[pelvis] !== root) return;
  const Q: Keys = { t: new Float32Array(n), v: new Float32Array(n * 4) }, P: Keys = { t: new Float32Array(n), v: new Float32Array(n * 3) }; rig.toRest();
  for (let i = 0; i < n; i++) {
    const t = Math.min(d, i / RATE); Q.t[i] = P.t[i] = t;
    sampleQ(kq, t, W, 0); qCopy(rig.q, root * 4, W, 0); if (kp) sampleV(kp, t, rig.p, root * 3); sampleQ(hq, t, W, 0); qCopy(rig.q, pelvis * 4, W, 0); if (hp) sampleV(hp, t, rig.p, pelvis * 3); rig.fk(root, root + 1); rig.fk(pelvis, pelvis + 1);
    qInvMul(W, 0, rig.restMQ, root * 4, rig.mq, pelvis * 4); for (let c = 0; c < 4; c++) Q.v[i * 4 + c] = W[c];
    for (let c = 0; c < 3; c++) W[4 + c] = rig.mp[pelvis * 3 + c] - rig.restMP[root * 3 + c]; vRotInv(W, 8, rig.restMQ, root * 4, W, 4); for (let c = 0; c < 3; c++) P.v[i * 3 + c] = W[8 + c] / rig.unit;
  }
  q.set(pelvis, collapse(Q, 4, 1e-6)); p.set(pelvis, collapse(P, 3, 1e-6)); q.set(root, { t: new Float32Array([0]), v: Float32Array.from(rig.restQ.subarray(root * 4, root * 4 + 4)) }); if (kp) p.set(root, { t: new Float32Array([0]), v: Float32Array.from(rig.restP.subarray(root * 3, root * 3 + 3)) });
}

/** mean sideways speed (+X = the character's left) of a foot while it is down */
function groundFlow(rig: Rig, q: Map<number, Keys>, p: Map<number, Keys>, d: number): number {
  const n = Math.round(d * RATE) + 1, W: Arr = new Float64Array(8), chain = ['root', 'pelvis', ...['l', 'r'].flatMap(s => [`thigh_${s}`, `calf_${s}`, `foot_${s}`, `ball_${s}`])].map(b => rig.need(b)), balls = [rig.need('ball_l'), rig.need('ball_r')], x = [new Float64Array(n), new Float64Array(n)], y = [new Float64Array(n), new Float64Array(n)];
  rig.toRest();
  for (let i = 0; i < n; i++) {
    for (const b of chain) { const kq = q.get(b), kp = p.get(b); if (kq) { sampleQ(kq, i / RATE, W, 0); qCopy(rig.q, b * 4, W, 0); } if (kp) sampleV(kp, i / RATE, rig.p, b * 3); rig.fk(b, b + 1); }
    for (let s = 0; s < 2; s++) { x[s][i] = rig.mp[balls[s] * 3]; y[s][i] = rig.mp[balls[s] * 3 + 1]; }
  }
  let sum = 0, w = 0; for (let s = 0; s < 2; s++) { const lo = Math.min(...y[s]); for (let i = 1; i < n; i++) if (y[s][i] < lo + .025) { sum += (x[s][i] - x[s][i - 1]) * RATE; w++; } }
  return sum / Math.max(1, w);
}

/** Poses the legs at every sample and derives hips, contacts and, for locomotion, the gait. */
function analyseFeet(rig: Rig, c: Clip, q: Map<number, Keys>, p: Map<number, Keys>): void {
  const n = c.samples, W: Arr = new Float64Array(8), sides = ['l', 'r'], pel = rig.need('pelvis');
  const chain = ['root', 'pelvis', ...sides.flatMap(s => [`thigh_${s}`, `calf_${s}`, `foot_${s}`, `ball_${s}`])].map(b => rig.need(b));
  const ball = sides.map(s => rig.need(`ball_${s}`)), foot = sides.map(s => rig.need(`foot_${s}`));
  const bx = [new Float64Array(n), new Float64Array(n)], by = [new Float64Array(n), new Float64Array(n)], bz = [new Float64Array(n), new Float64Array(n)], ay = [new Float64Array(n), new Float64Array(n)];
  rig.toRest();
  for (let i = 0; i < n; i++) {
    const t = Math.min(c.duration, i / RATE);
    for (const b of chain) { const kq = q.get(b), kp = p.get(b); if (kq) { sampleQ(kq, t, W, 0); qCopy(rig.q, b * 4, W, 0); } if (kp) sampleV(kp, t, rig.p, b * 3); rig.fk(b, b + 1); }
    qCopy(c.hips, i * 4, rig.mq, pel * 4); c.hipHeight[i] = rig.mp[pel * 3 + 1] / rig.restMP[pel * 3 + 1];
    for (let s = 0; s < 2; s++) {
      bx[s][i] = rig.mp[ball[s] * 3]; by[s][i] = rig.mp[ball[s] * 3 + 1] - rig.restMP[ball[s] * 3 + 1]; bz[s][i] = rig.mp[ball[s] * 3 + 2]; ay[s][i] = rig.mp[foot[s] * 3 + 1] - rig.restMP[foot[s] * 3 + 1];
      c.feet[i * 4 + s * 2] = bx[s][i]; c.feet[i * 4 + s * 2 + 1] = bz[s][i];
    }
  }
  const at = (i: number) => c.loop ? ((i % (n - 1)) + n - 1) % (n - 1) : Math.min(Math.max(i, 0), n - 1);
  // speed of the ball of the foot relative to the character, central difference
  const vel = (a: Float64Array, i: number) => { const l = at(i - 1), r = at(i + 1), span = c.loop ? 2 : Math.max(1, r - l); return (a[r] - a[l]) * RATE / span; };
  const travel = TRAVEL[c.name], lo = [Infinity, Infinity]; for (let s = 0; s < 2; s++) for (let i = 0; i < n; i++) lo[s] = Math.min(lo[s], by[s][i]);
  /** how fast the ball of a foot runs back under the body, against the direction of travel */
  const back = (s: number, i: number) => -(vel(bx[s], i) * travel[0] + vel(bz[s], i) * travel[1]);
  let gx = 0, gz = 0, measured = 0;
  if (travel && c.loop) {
    // How fast does the ground pass? Feet that were locked to it move back at one steady speed: take that plateau.
    const med: number[] = [];
    for (let s = 0; s < 2; s++) {
      let top = 0; const v: number[] = []; for (let i = 0; i < n - 1; i++) if (by[s][i] < lo[s] + .045) { const b = back(s, i); v.push(b); top = Math.max(top, b); }
      const flat = v.filter(x => x > .5 * top).sort((a, b) => a - b); if (flat.length >= 4 && top > .1) med.push(flat[flat.length >> 1]);
    }
    const level = med.length === 2 && Math.abs(med[0] - med[1]) < .4 * Math.max(med[0], med[1]) ? (med[0] + med[1]) / 2 : 0;
    // Library walks have no plateau, the body surges over each foot. What counts for the way is then the mean speed of the foot that carries it, not the fastest moment.
    let sum = 0, all = 0, even = 0;
    for (let i = 0; i < n - 1; i++) {
      let v = -Infinity; for (let s = 0; s < 2; s++) if (by[s][i] < lo[s] + .045) v = Math.max(v, back(s, i));
      if (v === -Infinity) continue; sum += v; all++; if (Math.abs(v - level) < .1 * level) even++;
    }
    measured = even > .4 * all ? level : Math.max(0, sum / Math.max(1, all));
    const speed = measured > .05 && (c.meta.speed <= 0 || Math.abs(measured / c.meta.speed - 1) > (even > .4 * all ? .04 : .12)) ? measured : c.meta.speed;
    gx = -travel[0] * speed; gz = -travel[1] * speed;
    c.gait = { dx: travel[0], dz: travel[1], cycles: 1, marks: new Float64Array([0, c.duration / 2]), stride: speed * c.duration, cadence: 1 / c.duration, speed, measured, claimed: c.meta.speed, resynced: false, start: .5 };
  }
  // planted = low, and moving with the ground
  const speed = Math.hypot(gx, gz), slow = travel ? .15 + .6 * speed : .5;
  const down = [new Uint8Array(n), new Uint8Array(n)], low = [new Uint8Array(n), new Uint8Array(n)];
  for (let s = 0; s < 2; s++) {
    const floor = travel ? Math.max(0, Math.min(.05, lo[s])) : 0; // some gaits never quite touch the floor
    for (let i = 0; i < n; i++) {
      let wx = gx, wz = gz; low[s][i] = by[s][i] - floor < .055 && ay[s][i] < .16 ? 1 : 0;
      if (c.path) { // the ground moves backwards under a body that is carried by its root
        const l = at(i - 1), r = at(i + 1), k = RATE / Math.max(1, r - l), yaw = c.path.yaw ? c.path.yaw[i] : 0, px = (c.path.x[r] - c.path.x[l]) * k, pz = (c.path.z[r] - c.path.z[l]) * k;
        wx = -(px * Math.cos(yaw) - pz * Math.sin(yaw)); wz = -(px * Math.sin(yaw) + pz * Math.cos(yaw));
      }
      const x = vel(bx[s], i), z = vel(bz[s], i);
      if (!c.gait) down[s][i] = low[s][i] && Math.hypot(x - wx, z - wz) < slow ? 1 : 0;
      else { const b = back(s, i); down[s][i] = low[s][i] && b > speed - slow && Math.hypot(x + b * travel[0], z + b * travel[1]) < slow ? 1 : 0; } // however far the body surges ahead
    }
  }
  if (c.gait) {
    // A foot stands until it leaves the floor or overtakes the body, and as long as the other one has not come down: only runners are ever without one.
    const m = n - 1; let last = -1;
    for (let k = 0; k < 2 * m; k++) {
      const i = k % m, p = (i + m - 1) % m; for (let s = 0; s < 2; s++) if (!down[s][i] && down[s][p] && low[s][i] && back(s, i) > -.05) down[s][i] = 1;
      if (last >= 0 && !down[0][i] && !down[1][i]) { if (low[last][i]) down[last][i] = 1; else last = -1; }
      if (down[0][i] !== down[1][i]) last = down[0][i] ? 0 : 1; else if (down[0][i]) { const q = (i + 1) % m; last = down[0][q] ? 0 : 1; }
    }
    down[0][m] = down[0][0]; down[1][m] = down[1][0];
  }
  for (let s = 0; s < 2; s++) {
    // drop flicker shorter than 3 samples, then soften the edges
    for (let i = 0; i < n; i++) if (down[s][i] !== down[s][at(i - 1)] && (down[s][i] !== down[s][at(i + 1)] || down[s][i] !== down[s][at(i + 2)]) && i > 0 && i < n - 2) down[s][i] = down[s][at(i - 1)];
    for (let i = 0; i < n; i++) { let a = 0; for (let k = -2; k <= 2; k++) a += down[s][at(i + k)]; c.contact[i * 2 + s] = a / 5; }
  }
  if (c.gait) findSteps(c, c.gait, down, n - 1);
}

/** Landing times of the feet. The library's step events are used when they agree with the feet, otherwise the feet win. */
function findSteps(c: Clip, g: Gait, down: Uint8Array[], n: number): void {
  const ev = (name: string) => c.events.filter(e => e.n === name).map(e => e.t), R = ev('step_r'), L = ev('step_l');
  const land = (s: number) => { // start of each contact
    const o: number[] = []; for (let i = 0; i < n; i++) if (down[s][i] && !down[s][(i + n - 1) % n]) { let k = 0; while (k < n && down[s][(i + k) % n]) k++; if (k >= 5) o.push(i / RATE); } return o;
  };
  const mr = land(1), ml = land(0), d = c.duration, gap = (a: number, b: number) => { const x = Math.abs(a - b) % d; return Math.min(x, d - x); };
  const far = (a: number[], b: number[]) => a.length !== b.length ? Infinity : Math.max(...a.map(x => Math.min(...b.map(y => gap(x, y)))));
  const usable = R.length > 0 && R.length === L.length, seen = mr.length > 0 && mr.length === ml.length;
  let r = R, l = L;
  if (seen && (!usable || Math.max(far(R, mr), far(L, ml)) > .14 * d / mr.length)) { r = mr; l = ml; g.resynced = true; }
  else if (!usable) return;
  // alternate, starting with a right step
  const all = [...r.map(t => ({ t, k: 0 })), ...l.map(t => ({ t, k: 1 }))].sort((a, b) => a.t - b.t);
  const first = all.findIndex(x => x.k === 0), seq = [...all.slice(first), ...all.slice(0, first)];
  if (seq.some((x, i) => x.k !== i % 2)) { g.resynced = false; return; }
  g.cycles = r.length; g.marks = Float64Array.from(seq.map(x => x.t)); g.stride = g.speed * d / g.cycles; g.cadence = g.cycles / d;
}

/** gait phase (in cycles) -> clip time. The feet of all clips land at phase k and k + 1/2, so blended cycles never fight each other. */
export function gaitTime(c: Clip, phase: number): number {
  const g = c.gait!, m = g.marks, n = m.length; let x = (phase % g.cycles) * 2; if (x < 0) x += n;
  let i = Math.floor(x); const f = x - i; if (i >= n) i = 0;
  let a = m[i], b = i + 1 < n ? m[i + 1] : m[0]; if (b <= a) b += c.duration;
  let t = a + (b - a) * f; if (t >= c.duration) t -= c.duration; return t < 0 ? 0 : t;
}

function startPhase(c: Clip, g: Gait, idle: Clip): number {
  let best = .5, cost = Infinity;
  for (let k = 0; k < 48; k++) {
    const ph = k / 48 * g.cycles, i = Math.min(c.samples - 1, Math.round(gaitTime(c, ph) * RATE)); let e = 0;
    for (let j = 0; j < 4; j++) { const x = c.feet[i * 4 + j] - idle.feet[j]; e += x * x; }
    // standing means both feet on the floor
    e += .08 * (2 - c.contact[i * 2] - c.contact[i * 2 + 1]);
    if (e < cost) { cost = e; best = ph; }
  }
  return best;
}

/** root path at time t (clamped) */
export function pathAt(p: RootPath, t: number, o: Arr): void {
  const x = Math.max(0, t * RATE), n = p.x.length - 1; let i = Math.floor(x); if (i >= n) { o[0] = p.x[n]; o[1] = p.z[n]; o[2] = p.yaw ? p.yaw[n] : 0; return; }
  const f = x - i; o[0] = p.x[i] + (p.x[i + 1] - p.x[i]) * f; o[1] = p.z[i] + (p.z[i + 1] - p.z[i]) * f; o[2] = p.yaw ? p.yaw[i] + (p.yaw[i + 1] - p.yaw[i]) * f : 0;
}
/** interpolated scalar curve, `stride` values per sample */
export function curveAt(a: Float32Array, stride: number, off: number, n: number, t: number): number {
  const x = Math.max(0, t * RATE); const i = Math.floor(x); if (i >= n - 1) return a[(n - 1) * stride + off];
  const f = x - i; return a[i * stride + off] * (1 - f) + a[(i + 1) * stride + off] * f;
}
export function hipsAt(c: Clip, t: number, o: Arr, j: number): void {
  const x = Math.max(0, t * RATE), i = Math.min(Math.floor(x), c.samples - 1), k = Math.min(i + 1, c.samples - 1); qSlerp(o, j, c.hips, i * 4, c.hips, k * 4, x - i > 1 ? 1 : x - i);
}
