/**
 * The animation state machine.
 *
 * THREE.AnimationMixer samples the tracks and blends the gaits, but it never runs a clock of its own: this class owns all times and weights, hands them
 * to the mixer and calls `mixer.update(0)`, once for every clip that takes part in a fade. That buys what a fight needs:
 *  - Fades form a stack. Every new clip starts at weight 0 on top of whatever is on screen and eases to 1, and the weights below it share the rest.
 *    They always add up to 1, however often a transition is interrupted, so nothing pops and the bind pose never shines through.
 *    Every joint stays on the arc on which its fade began. A mixer always takes the shorter way round, so an arm in full swing would flip sides
 *    in the moment in which both clips point in opposite directions.
 *    A body that has far to go takes longer than it was asked to, arms and legs longest: whoever is hit in mid-swing is torn round, the sword drags behind, and the feet catch up.
 *    A clip that is restarted while it is still fading out runs as a second, independent instance. What another clip interrupts loses its speed at once.
 *  - Time jumps from event to event. Within one update the clock stops exactly at each clip event, so events fire once, in order, at any
 *    frame rate, and a clip started from inside a callback starts at that very moment and gets the rest of the step.
 *  - Root motion is integrated along the root path of each clip with the fade weights sampled on a fixed time grid: the distance does not
 *    depend on the frame rate.
 *
 * Two stacks: `full` (locomotion or whole-body clips) and `upper` (overlays on spine, arms and head). The mixer writes into plain arrays,
 * not into bones, so the procedural layer can start from the untouched clip pose every frame.
 */
import * as THREE from 'three/webgpu';
import type { ClipEvent, ClipMeta, IAnimator, PlayOptions } from '../core/types';
import { curveAt, gaitTime, hipsAt, pathAt, type Clip, type ClipInstance } from './clips';
import { clamp, follow, len2, len3, qAngle, qCopy, qFromVec, qInvMul, qMul, qNormalize, smooth01, smoothRamp, vRot, vRotInv, type Arr } from './qmath';
import type { Rig } from './rig';

const BASE = 0, LOCO = 1, CLIP = 2, MAX_VOICES = 10;
/** root motion weights are evaluated in cells of this length (s) */
const CELL = 1 / 120;
const EPS = 1e-9;
/** a clip that is broken off loses its speed with this time constant (s) */
const BREAK = .035;

class Voice {
  kind = BASE; clip: Clip | null = null; inst: ClipInstance | null = null;
  /** animator clock at which the fade began, and its length */
  start = 0; fade = 0;
  time = 0; speed = 1;
  /** animator clock at which another clip broke this one off: from then on it only runs down */
  cut = Infinity;
  /** next event to fire */
  next = 0;
  /** share of the picture, all voices of a stack add up to 1. a = eased progress of its own fade */
  w = 0; a = 1;
  /** how every joint of this voice was turned against the pose below it, last time (see lay) */
  readonly rel: Arr; known = false;
  /** how long the body, the left and the right arm, the left and the right leg take for the fade, and the longest of them */
  readonly takes: Arr = new Float64Array(5); long = 0;
  constructor(joints: number) { this.rel = new Float64Array(joints * 4); }
}

class Stack {
  readonly v: Voice[]; n = 0;
  constructor(joints: number) { this.v = Array.from({ length: MAX_VOICES }, () => new Voice(joints)); }
  get top(): Voice { return this.v[this.n - 1]; }
  push(kind: number, clip: Clip | null, inst: ClipInstance | null, start: number, fade: number, time: number, speed: number): Voice {
    if (this.n === MAX_VOICES) this.dropBottom();
    const v = this.v[this.n++]; v.kind = kind; v.clip = clip; v.inst = inst; v.start = start; v.fade = fade; v.time = time; v.speed = speed; v.w = 0; v.next = 0; v.known = false; v.long = fade; v.cut = Infinity;
    if (clip) while (v.next < clip.events.length && clip.events[v.next].t < time - EPS) v.next++;
    return v;
  }
  dropBottom(): void {
    const x = this.v[0]; if (x.inst) release(x.inst); x.inst = null; x.clip = null;
    for (let i = 1; i < this.n; i++) this.v[i - 1] = this.v[i]; this.v[this.n - 1] = x; this.n--;
  }
  weigh(clock: number): void {
    let rest = 1;
    for (let i = this.n - 1; i >= 0; i--) {
      const v = this.v[i], a = i === 0 ? 1 : v.fade <= 1e-6 ? 1 : smooth01((clock - v.start) / v.fade);
      v.w = rest * a; v.a = a; rest *= 1 - a;
    }
  }
  /** forgets voices that are completely covered */
  prune(clock: number): void {
    let k = 0; for (let i = this.n - 1; i > 0; i--) { const v = this.v[i]; if (v.fade <= 1e-6 || (v.known && clock - v.start >= v.long)) { k = i; break; } }
    while (k-- > 0) this.dropBottom();
  }
  clear(): void { while (this.n) this.dropBottom(); }
}
const release = (i: ClipInstance) => { i.busy = false; };
/** height of the hips in a clip, 1 = standing upright */
const hipsUp = (c: Clip, t: number) => curveAt(c.hipHeight, 1, 0, c.samples, t);
/** how much of a gait is left when he goes slower than it was made for: slow steps are short, not in slow motion */
const share = (speed: number, natural: number) => speed >= natural ? 1 : Math.pow(speed / natural, .6);
/** like follow, but arrives */
const glide = (s: Arr, target: number, omega: number, dt: number) => { follow(s, 0, target, omega, dt); if (Math.abs(s[0] - target) < 1e-6 && Math.abs(s[1]) < 1e-5) { s[0] = target; s[1] = 0; } };

/** where the mixer writes: looks like a bone to PropertyBinding, but is only a view into the pose arrays */
class Slot4 { constructor(private a: Arr, private i: number) {}
  fromArray(b: ArrayLike<number>, o: number) { const { a, i } = this; a[i] = b[o]; a[i + 1] = b[o + 1]; a[i + 2] = b[o + 2]; a[i + 3] = b[o + 3]; return this; }
  toArray(b: number[], o: number) { const { a, i } = this; b[o] = a[i]; b[o + 1] = a[i + 1]; b[o + 2] = a[i + 2]; b[o + 3] = a[i + 3]; return b; } }
class Slot3 { constructor(private a: Arr, private i: number) {}
  fromArray(b: ArrayLike<number>, o: number) { const { a, i } = this; a[i] = b[o]; a[i + 1] = b[o + 1]; a[i + 2] = b[o + 2]; return this; }
  toArray(b: number[], o: number) { const { a, i } = this; b[o] = a[i]; b[o + 1] = a[i + 1]; b[o + 2] = a[i + 2]; return b; } }

/** one clip of the blend space. w = its share in the legs, u = in the upper body. aw, au = what the speed asks for, sw, su = the way there: share and its speed */
interface Way { clip: Clip; inst: ClipInstance; w: number; u: number; aw: number; au: number; readonly sw: Arr; readonly su: Arr; time: number }

export interface AnimatorTuning {
  /** how quickly the body feels a change of its speed, how quickly the legs change from one gait into another, and how quickly they turn under the body, 1/s */
  agility: number; settle: number; pivot: number;
  /** the fastest the body may be thrown from one clip into another: how quickly chest and arms turn (rad/s), and the hips move (m/s, human scale) */
  swing: number; shove: number;
}

export class Animator implements IAnimator {
  timeScale = 1;
  /** seconds this animator has lived, in its own (scaled) time */
  clock = 0;
  readonly mixer: THREE.AnimationMixer;
  /** the pose as the clips have it, local, written by sample() */
  readonly q: Arr; readonly p: Arr;
  /** what the mixer wrote. It only writes values that changed, so nobody may touch these */
  private readonly rawQ: Arr; private readonly rawP: Arr;
  /** root motion of the last advance() in character space, human scale. Yaw only from clips that end facing another way */
  moveX = 0; moveZ = 0; moveYaw = 0;
  /** how firmly the clips plant the left and the right foot, and how much of each leg belongs to the gaits, 0..1. Both follow the legs, which may take longer than the fade */
  readonly planted: Arr = new Float64Array(2); readonly striding: Arr = new Float64Array(2);
  /** the same in the last picture. The gait that sets off looks at it, and at feet: where the balls of the feet were */
  readonly stood: Arr = new Float64Array(2);
  private asked = false;
  /** height of the hips in the current mix, 1 = standing upright */
  hipLevel = 1;
  /** share of locomotion in the lower body and how much of that is walking or running instead of standing */
  locoWeight = 1; moving = 0;
  /** 0..1: how far the legs still are from the gait they are changing into */
  unsettled = 0;
  /** stride length relative to the clips that is needed to match the ground speed. The foot layer applies it */
  stretch = 1; canStretch = 0;
  /** true between track_off and track_on: the direction of the strike is locked */
  locked = false;
  /** balls of the feet as the clips place them, character space: left x, z, right x, z. Written by the foot layer, used to start a walk on the right foot */
  readonly feet: Arr = new Float64Array(4);
  /** counts clip changes of the whole body, for whoever has to react to a cut */
  changes = 0;
  onFlinch: (dir: THREE.Vector3, strength: number) => void = () => {};

  private readonly full: Stack; private readonly upper: Stack;
  /** the pose of the whole-body clips, while overlays are laid over it */
  private readonly underQ: Arr; private readonly underP: Arr;
  private readonly cbs: ((e: ClipEvent, clip: string) => void)[] = [];
  private readonly missing = new Set<string>();
  private readonly spine: number[]; private readonly pelvis: number; private readonly thighs: number[];
  /** the big joints of left arm, right arm, left leg, right leg, and which bone belongs to them: 0 = none, 1..4 in that order */
  private readonly limbs: number[][]; private readonly limb: Uint8Array;

  private readonly idle: Way; private readonly ways: Way[] = [];
  private readonly walkF: Way | null; private readonly runF: Way | null; private readonly walkB: Way | null; private readonly strafeL: Way | null; private readonly strafeR: Way | null;
  private readonly sx: Arr = new Float64Array(2); private readonly sz: Arr = new Float64Array(2); private readonly sl: Arr = new Float64Array([1, 0]); private wantStretch = 1;
  private tx = 0; private tz = 0; private phase = .5; private stepNo = 2; private cadence = 0; private pace = 1; private walking = false;
  /** where the legs point, seen from the body: radians to the right, eased, and its speed. And whether they walk backwards */
  private readonly veer: Arr = new Float64Array(2); private wantVeer = 0; private rear = false;

  constructor(private readonly rig: Rig, private readonly clips: Map<string, Clip>, private readonly scale: number, private readonly tune: AnimatorTuning) {
    this.q = Float64Array.from(rig.restQ); this.p = Float64Array.from(rig.restP); this.rawQ = Float64Array.from(rig.restQ); this.rawP = Float64Array.from(rig.restP);
    this.full = new Stack(rig.n); this.upper = new Stack(rig.n); this.underQ = new Float64Array(rig.n * 4); this.underP = new Float64Array(rig.n * 3);
    const children = rig.names.map((name, i) => ({ name, uuid: name, children: [], quaternion: new Slot4(this.rawQ, i * 4), position: new Slot3(this.rawP, i * 3) }));
    this.mixer = new THREE.AnimationMixer({ name: '', uuid: 'pose', children } as unknown as THREE.Object3D);
    this.spine = ['spine_01', 'spine_02', 'spine_03'].map(b => rig.need(b)); this.pelvis = rig.need('pelvis'); this.thighs = ['thigh_l', 'thigh_r'].map(b => rig.need(b));
    this.limbs = [['clavicle_', 'upperarm_', 'lowerarm_', 'hand_'], ['thigh_', 'calf_', 'foot_']].flatMap(c => ['l', 'r'].map(s => c.map(b => rig.need(b + s)))); this.limb = new Uint8Array(rig.n); this.limbs.forEach((a, k) => this.limb.fill(k + 1, a[0], rig.end[a[0]]));
    // two instances of everything up front: a restart crossfades with itself. More are made when somebody really needs them
    for (const c of clips.values()) { this.make(c); this.make(c); }
    const way = (n: string): Way | null => { const c = clips.get(n); if (!c) return null; const w: Way = { clip: c, inst: this.acquire(c), w: 0, u: 0, aw: 0, au: 0, sw: new Float64Array(2), su: new Float64Array(2), time: 0 }; this.ways.push(w); return w; };
    const idle = way('idle') ?? way(clips.keys().next().value!); if (!idle) throw new Error('character has no clips'); this.idle = idle;
    const gait = (n: string) => { const w = clips.get(n)?.gait ? way(n) : null; return w; };
    this.walkF = gait('walk_f'); this.runF = gait('run_f'); this.walkB = gait('walk_b'); this.strafeL = gait('strafe_l'); this.strafeR = gait('strafe_r');
    this.full.push(LOCO, null, null, 0, 0, 0, 1); this.upper.push(BASE, null, null, 0, 0, 0, 1);
    this.arrive(); this.sample(); this.stood.set(this.planted);
  }

  /* ------------------------------------------------------------ public API */

  play(name: string, o: PlayOptions = {}): void {
    const c = this.clips.get(name); if (!c) { this.warn(name); return; }
    const upper = o.layer === 'upper', st = upper ? this.upper : this.full, cur = st.top, speed = Math.max(0, o.speed ?? 1);
    if (cur.kind === CLIP && cur.clip === c && !o.restart && !ended(cur)) { if (o.speed !== undefined) cur.speed = speed; return; }
    const fade = Math.max(0, o.fade ?? .15);
    if (!upper) { this.stopUpper(fade); this.changes++; this.locked = false; for (const s of [this.full, this.upper]) for (let i = 0; i < s.n; i++) { const v = s.v[i]; if (v.kind === CLIP && v.cut === Infinity) v.cut = this.clock; } }
    st.push(CLIP, c, this.acquire(c), this.clock, fade, clamp(o.startAt ?? 0, 0, c.duration), speed);
    if (fade <= 1e-6) st.prune(this.clock);
  }
  stopUpper(fade = .2): void {
    if (this.upper.top.kind === BASE) return;
    this.upper.push(BASE, null, null, this.clock, Math.max(0, fade), 0, 1); if (fade <= 1e-6) this.upper.prune(this.clock);
  }
  setLocomotion(x: number, z: number): void { this.tx = x / this.scale; this.tz = z / this.scale; }
  toLocomotion(fade = .2): void {
    const f = this.full; if (f.top.kind === LOCO) return;
    let alive = false; for (let i = 0; i < f.n; i++) if (f.v[i].kind === LOCO) alive = true;
    if (!alive) { // nothing of it is on screen: it may jump to the present speed
      this.sx[0] = this.tx; this.sz[0] = this.tz; this.sx[1] = this.sz[1] = 0; this.rear = this.tz < -.4 * Math.abs(this.tx); this.weighLoco(); this.veer[0] = this.wantVeer; this.veer[1] = 0; this.arrive(); this.walking = this.moving > .02; if (this.walking) this.pickPhase();
    }
    f.push(LOCO, null, null, this.clock, Math.max(0, fade), 0, 1); this.locked = false; this.changes++; if (fade <= 1e-6) f.prune(this.clock);
  }
  get clip(): string | null { const t = this.full.top; return t.kind === CLIP ? t.clip!.name : null; }
  get clipTime(): number { const t = this.full.top; return t.kind === CLIP ? t.time : 0; }
  get clipDone(): boolean { const t = this.full.top; return t.kind !== CLIP || ended(t); }
  get upperClip(): string | null { const t = this.upper.top; return t.kind === CLIP ? t.clip!.name : null; }
  get upperTime(): number { const t = this.upper.top; return t.kind === CLIP ? t.time : 0; }
  has(clip: string): boolean { return this.clips.has(clip); }
  meta(clip: string): ClipMeta { const c = this.clips.get(clip); if (c) return c.meta; this.warn(clip); return NO_CLIP; }
  onEvent(cb: (e: ClipEvent, clip: string) => void): void { this.cbs.push(cb); }
  flinch(dir: THREE.Vector3, strength: number): void { this.onFlinch(dir, strength); }

  /** forget everything and stand still. Afterwards the same input gives the same poses again, digit by digit: the clock starts from zero too */
  reset(): void {
    this.full.clear(); this.upper.clear(); this.clock = 0; this.phase = .5; this.stepNo = 2; this.pace = 1; this.planted.fill(0); this.feet.fill(0); this.stretch = 1; this.canStretch = 0; this.full.push(LOCO, null, null, this.clock, 0, 0, 1); this.upper.push(BASE, null, null, this.clock, 0, 0, 1);
    this.tx = this.tz = 0; this.sx.fill(0); this.sz.fill(0); this.veer.fill(0); this.rear = false; this.idle.time = 0; this.walking = false; this.locked = false; this.moveX = this.moveZ = this.moveYaw = 0; this.changes++;
    this.arrive(); this.sample(); this.stood.set(this.planted);
  }

  /* ----------------------------------------------------------------- clock */

  /** Runs the clocks by dt seconds of game time: events, fades, root motion. The pose follows in sample(). */
  advance(dt: number): void {
    this.moveX = this.moveZ = this.moveYaw = 0;
    let left = Math.max(0, dt) * this.timeScale;
    for (let guard = 0; guard < 200; guard++) {
      this.weighLoco();
      const f = this.full.top, u = this.upper.top; let wait = Infinity, who = 0;
      if (f.kind === CLIP) { wait = until(f); who = 1; } else { wait = this.untilStep(); who = 3; }
      if (u.kind === CLIP) { const d = until(u); if (d < wait) { wait = d; who = 2; } }
      if (wait > left + EPS) break;
      if (wait > 0) { this.step(Math.min(wait, left)); left = Math.max(0, left - wait); }
      if (who === 3) this.fireStep(); else this.fire(who === 1 ? f : u, who === 1);
    }
    if (left > 0) this.step(left);
    this.weighLoco(); // the picture shows the shares of now, not those from before the last part of this step
    this.full.prune(this.clock); this.upper.prune(this.clock);
  }

  private fire(v: Voice, full: boolean): void {
    const e = v.clip!.events[v.next++]; if (!e) return; // FP guard: a loop that has to wrap first
    v.time = v.clip!.loop ? v.time : Math.max(v.time, e.t);
    if (full) { if (e.n === 'track_off') this.locked = true; else if (e.n === 'track_on') this.locked = false; }
    this.emit(e, v.clip!.name);
  }
  private emit(e: ClipEvent, clip: string): void {
    for (let i = 0; i < this.cbs.length; i++) try { this.cbs[i](e, clip); } catch (err) { console.error(`[clip event ${clip}/${e.n}]`, err); }
  }
  private step(h: number): void {
    const c0 = this.clock, c1 = c0 + h, f = this.full, u = this.upper;
    let path = false; for (let i = 0; i < f.n; i++) if (f.v[i].clip?.path) path = true;
    if (path) for (let a = c0; a < c1 - 1e-12;) {
      const cell = Math.floor(a / CELL + 1e-6); let b = Math.min(c1, (cell + 1) * CELL); if (b <= a) b = c1;
      f.weigh((cell + .5) * CELL); LEG.fill(0);
      for (let i = 0; i < f.n; i++) { const v = f.v[i]; if (v.clip?.path && v.w > 0) this.travel(v.clip, v.time + ran(v, c0, a), v.time + ran(v, c0, b), v.w); }
      // seen from the heading the body had when this update began
      const yaw = this.moveYaw + LEG[2] * .5, cs = Math.cos(yaw), sn = Math.sin(yaw); this.moveX += LEG[0] * cs + LEG[1] * sn; this.moveZ += LEG[1] * cs - LEG[0] * sn; this.moveYaw += LEG[2];
      a = b;
    }
    this.clock = c1;
    for (let i = 0; i < f.n; i++) tick(f.v[i], c0, c1);
    for (let i = 0; i < u.n; i++) tick(u.v[i], c0, c1);
    this.tickLoco(h);
  }
  private travel(c: Clip, a: number, b: number, w: number): void {
    const d = c.duration;
    if (c.loop) while (b >= d) { this.leg(c, a, d, w); a = 0; b -= d; } else { if (a > d) a = d; if (b > d) b = d; }
    this.leg(c, a, b, w);
  }
  private leg(c: Clip, a: number, b: number, w: number): void {
    if (b <= a) return; pathAt(c.path!, a, A); pathAt(c.path!, b, B);
    const yaw = (A[2] + B[2]) * .5, x = B[0] - A[0], z = B[1] - A[1], cs = Math.cos(yaw), sn = Math.sin(yaw);
    LEG[0] += (x * cs - z * sn) * w; LEG[1] += (x * sn + z * cs) * w; LEG[2] += (B[2] - A[2]) * w;
  }

  /* ------------------------------------------------------------ locomotion */

  /**
   * The blend space. Input: velocity (x = right, z = forward, human scale), smoothed. Neighbouring directions are mixed so that the resulting
   * stride points exactly where the body goes, slow movement mixes in standing (shorter steps, not slow motion), and the common cadence
   * is chosen so that the ground passes at the speed the body really has.
   * The shares ease from one mix into the next. Whoever goes left and then right comes through standing still, for a moment much too short to stand:
   * without that way of their own the feet would shoot together below him and apart again.
   * The legs may point elsewhere than the chest (steer), the blend space is then seen from the legs. The upper body stays with the clips made for the direction.
   */
  private weighLoco(): void {
    this.aimLoco(); const W = this.ways; let far = 0; for (let i = 0; i < W.length; i++) { const y = W[i]; y.w = y.sw[0]; y.u = y.su[0]; far += Math.abs(y.aw - y.w); } this.moving = 1 - this.idle.w; this.unsettled = Math.min(1, far * .5);
    // Speed the body has right now, along the direction the legs are walking. When he sets off, the steps are still short: that is no reason to hurry them, a planted foot can wait
    const x = this.sx[0], z = this.sz[0], s = len2(x, z), natural = GAIT[0]; if (s < 1e-4) { this.cadence = 0; this.wantStretch = this.stretch = this.sl[0] = 1; this.sl[1] = 0; return; }
    const v = Math.max(0, (this.tx * x + this.tz * z) / s), m = Math.max(this.moving, share(v, natural)), need = m > 1e-4 ? v / (natural * m) : 0;
    // half of a mismatch goes into the length of the steps, half into their rhythm. The length changes slowly, legs do not grow at once
    this.wantStretch = clamp(Math.pow(need, .42), .82, 1.32); this.stretch = 1 + (this.sl[0] - 1) * this.canStretch;
    // never freeze in mid-stride: a sudden stop finishes the step it is in
    this.pace = clamp(need / this.stretch, m > .05 ? .6 * clamp(1 - v / s, 0, 1) : 0, 1.9); this.cadence = GAIT[1] * this.pace;
  }
  /** the shares the present speed asks for */
  private aimLoco(): void {
    const x = this.sx[0], z = this.sz[0], s = len2(x, z), W = this.ways; for (let i = 0; i < W.length; i++) W[i].aw = W[i].au = 0;
    if (s < 1e-4 || !(this.walkF ?? this.runF)) { this.idle.aw = this.idle.au = 1; this.wantVeer = 0; return; }
    this.steer(x, z, s);
    const a = this.veer[0], turned = Math.abs(a) > 1e-5, ca = turned ? Math.cos(a) : 1, sa = turned ? Math.sin(a) : 0;
    if (turned) this.gaits(x, z, s, true); this.gaits(x * ca - z * sa, z * ca + x * sa, s, false); const m = share(s, GAIT[0]);
    for (let i = 0; i < W.length; i++) { const y = W[i]; y.aw *= m; y.au = turned ? y.au * m : y.aw; } this.idle.aw += 1 - m; this.idle.au += 1 - m;
  }
  /** the shares are where they should be, without a way there: nobody sees it */
  private arrive(): void {
    this.aimLoco(); for (let i = 0; i < this.ways.length; i++) { const y = this.ways[i]; y.sw[0] = y.aw; y.su[0] = y.au; y.sw[1] = y.su[1] = 0; } this.weighLoco();
  }
  /** Shares of the gaits for a movement (x right, z forward), for the legs or for the upper body. GAIT: natural speed and cadence of that mix */
  private gaits(x: number, z: number, s: number, up: boolean): void {
    const front = (this.walkF ?? this.runF)!, back = this.walkB ?? front, side = (x > 0 ? this.strafeR : this.strafeL) ?? front; let Lz: number, Cz: number, run = 0;
    if (z >= 0 && this.runF && this.walkF) {
      const a = this.walkF.clip.gait!, b = this.runF.clip.gait!; run = b.speed > a.speed ? clamp((s - a.speed) / (b.speed - a.speed), 0, 1) : s > a.speed ? 1 : 0;
      Lz = a.stride + (b.stride - a.stride) * run; Cz = a.cadence + (b.cadence - a.cadence) * run;
    } else { const g = (z >= 0 ? front : back).clip.gait!; Lz = g.stride; Cz = g.cadence; }
    const gx = side.clip.gait!, kz = Math.abs(z) / s / Lz, kx = Math.abs(x) / s / gx.stride, sum = kz + kx, wz = kz / sum, wx = kx / sum, C = wz * Cz + wx * gx.cadence;
    GAIT[0] = C / sum; GAIT[1] = C; const one = z >= 0 ? run > 0 ? this.walkF! : front : back;
    if (up) { side.au += wx; one.au += wz * (1 - run); if (run > 0) this.runF!.au += wz * run; } else { side.aw += wx; one.aw += wz * (1 - run); if (run > 0) this.runF!.aw += wz * run; }
  }
  /**
   * Where should the legs point? Straight ahead as long as the clips can do it. But
   *  - whoever goes back and to the side walks backwards along that line. A mix of a backward walk and a sidestep is no gait: their feet run against each other
   *  - a sidestep that would have to hurry, or to crawl, gives way to turned hips and legs that run or walk ahead, that is how people circle an enemy
   * The choice between forwards and backwards has some play, so that circling with a little retreat does not flip the hips to and fro.
   */
  private steer(x: number, z: number, s: number): void {
    const b = Math.atan2(Math.abs(x), z), flat = Math.min(b, Math.PI / 2); let v = b - flat;
    if (!this.walkB) this.rear = false; else if (this.rear ? b < 1.75 : b > 2) this.rear = !this.rear;
    if (this.rear) v = b - Math.PI;
    else if (flat > 1e-3) {
      this.gaits(x < 0 ? -s * Math.sin(flat) : s * Math.sin(flat), s * Math.cos(flat), s, false); for (let i = 0; i < this.ways.length; i++) this.ways[i].aw = 0;
      const pace = s / GAIT[0], side = (x < 0 ? this.strafeL : this.strafeR)?.clip.gait, slower = side ? smoothRamp((this.walkF ?? this.runF)!.clip.gait!.speed / side.speed, .85, .65) : 0;
      v += flat * Math.max(smoothRamp(pace, 1.75, 2.2), slower * smoothRamp(pace, .77, .62));
    }
    this.wantVeer = (x < 0 ? -v : v) * smoothRamp(s, .15, .6);
  }
  private tickLoco(h: number): void {
    const w = this.tune.agility; follow(this.sx, 0, this.tx, w, h); follow(this.sz, 0, this.tz, w, h); follow(this.sl, 0, this.wantStretch, w, h); follow(this.veer, 0, this.wantVeer, this.tune.pivot, h);
    for (let i = 0; i < this.ways.length; i++) { const y = this.ways[i]; glide(y.sw, y.aw, this.tune.settle, h); glide(y.su, y.au, this.tune.settle, h); }
    if (Math.abs(this.sx[0]) < 1e-5 && this.tx === 0) this.sx[0] = 0; if (Math.abs(this.sz[0]) < 1e-5 && this.tz === 0) this.sz[0] = 0;
    const go = this.moving > .02 || len2(this.tx, this.tz) > .05;
    if (go && !this.walking) { this.weighLoco(); this.pickPhase(); } this.walking = go;
    this.idle.time += h; while (this.idle.time >= this.idle.clip.duration) this.idle.time -= this.idle.clip.duration;
    this.phase += this.cadence * h;
  }
  private untilStep(): number {
    if (this.cadence < 1e-6 || !this.walking) return Infinity; const d = this.stepNo * .5 - this.phase; return d <= 0 ? 0 : d / this.cadence;
  }
  private fireStep(): void {
    const right = this.stepNo % 2 === 0; this.phase = Math.max(this.phase, this.stepNo * .5); this.stepNo++;
    if (this.phase > 4096) { this.phase -= 4096; this.stepNo -= 8192; }
    if (this.moving < .3) return;
    let top: Way | null = null; for (let i = 0; i < this.ways.length; i++) { const y = this.ways[i]; if (y !== this.idle && (!top || y.w > top.w)) top = y; }
    if (!top) return; const n = right ? 'step_r' : 'step_l', e = top.clip.events; for (let i = 0; i < e.length; i++) if (e[i].n === n) { this.emit(e[i], top.clip.name); return; }
    this.emit(right ? STEP_R : STEP_L, top.clip.name);
  }
  /** starts the cycle at the moment whose feet are closest to where the feet are now */
  private pickPhase(): void {
    let top: Way | null = null; for (let i = 0; i < this.ways.length; i++) { const y = this.ways[i]; if (y !== this.idle && (!top || y.aw > top.aw)) top = y; }
    if (!top || top.aw <= 0) top = this.walkF ?? this.ways[this.ways.length - 1]; const g = top.clip.gait; if (!g) return;
    let best = g.start, cost = Infinity; const N = 32, c = top.clip, F = this.feet;
    for (let k = 0; k < N; k++) {
      const ph = k / N * g.cycles, i = Math.min(c.samples - 1, Math.round(gaitTime(c, ph) * 60)) * 4; let e = 0;
      for (let j = 0; j < 4; j++) { const d = c.feet[i + j] - F[j]; e += d * d; }
      e += .05 * (Math.abs(c.contact[i / 2] - this.stood[0]) + Math.abs(c.contact[i / 2 + 1] - this.stood[1]));
      if (e < cost) { cost = e; best = ph; }
    }
    this.phase = best; this.stepNo = Math.floor(best * 2 + 1e-6) + 1;
  }
  /** acceleration to the right and forward, and forward speed (human scale). What the body has to lean against */
  push(o: Arr): void { const w = this.locoWeight; o[0] = this.sx[1] * w; o[1] = this.sz[1] * w; o[2] = this.sz[0] * w; }
  /** unit direction in which the legs are walking, character space (+X = left) */
  heading(o: Arr): void { const x = -this.sx[0], z = this.sz[0], l = len2(x, z); if (l < 1e-6) { o[0] = 0; o[1] = 1; } else { o[0] = x / l; o[1] = z / l; } }
  /** a foot was put down by the foot layer while turning on the spot */
  announceStep(left: boolean): void { this.emit(left ? STEP_L : STEP_R, this.idle.clip.name); }

  /* ------------------------------------------------------------------ pose */

  /** Samples the present mix into q and p. asked: somebody wants to know where things are in the middle of an update. Then nothing is remembered, the picture must not depend on who asks for what */
  sample(asked = false): void {
    this.asked = asked; const f = this.full, u = this.upper, W = this.ways, n = this.rig.n; f.weigh(this.clock); u.weigh(this.clock);
    let over = 0; for (let i = 0; i < u.n; i++) if (u.v[i].kind === CLIP) over += u.v[i].w;
    const keep = 1 - over, plant = this.planted, stride = this.striding; let loco = 0, level = 0; plant.fill(0); stride.fill(0); ASKED.fill(0);
    // from the oldest voice to the newest, each is laid over what is there already
    for (let i = 0; i < f.n; i++) {
      const v = f.v[i], t = i > 0 ? this.clock - v.start : Infinity; if (i > 0 && v.a <= 0) continue;
      if (v.kind === CLIP) { feed(v.inst!, v.time, 1, 1); this.mixer.update(0); hush(v.inst!); level += v.w * hipsUp(v.clip!, v.time); }
      else {
        loco += v.w; for (let k = 0; k < W.length; k++) { const y = W[k]; y.time = y === this.idle ? this.idle.time : gaitTime(y.clip, this.phase); feed(y.inst, y.time, y.w, y.u); if (y.w > 0) level += v.w * y.w * hipsUp(y.clip, y.time); }
        this.mixer.update(0); for (let k = 0; k < W.length; k++) hush(W[k].inst);
      }
      this.lay(v, t, this.rawQ, this.rawP, 0, n);
      for (let s = 0; s < 2; s++) { const a = t < v.long ? smooth01(t / v.takes[3 + s]) : 1, c = this.contact(v, s); plant[s] += (c - plant[s]) * a; ASKED[s] += c * v.w; stride[s] += ((v.kind === LOCO ? 1 : 0) - stride[s]) * a; }
    }
    // a foot lets go as soon as the new clip wants it to, but it does not stand before its leg has arrived
    for (let s = 0; s < 2; s++) plant[s] = Math.min(plant[s], ASKED[s]);
    this.locoWeight = loco; this.hipLevel = level;
    if (over > 0 || u.n > 1) {
      const a = this.spine[0], b = this.rig.end[a]; if (u.n > 1) { this.underQ.set(this.q); this.underP.set(this.p); } // everything from the first joint of the spine upwards
      for (let i = 0; i < u.n; i++) {
        const v = u.v[i]; if (i > 0 && v.a <= 0) continue;
        if (v.kind === CLIP) { feed(v.inst!, v.time, 0, 1); this.mixer.update(0); hush(v.inst!); this.lay(v, i > 0 ? this.clock - v.start : Infinity, this.rawQ, this.rawP, a, b); }
        else if (i > 0) this.lay(v, this.clock - v.start, this.underQ, this.underP, a, b);
      }
    }
    const veer = this.veer[0] * (stride[0] + stride[1]) * .5, own = Math.abs(this.veer[0]) > 1e-5 ? loco * keep : 0;
    if (over > 1e-4 || own > 1e-4) {
      // The overlay's chest was authored on its own hips. Undo what the walking hips add, but let a little of the sway through.
      // Hips that are turned far away (an overlay on somebody who is lying down) are left alone.
      const r = this.rig, root = r.parent[this.pelvis], sp = this.spine[0] * 4; qMul(H, 0, this.q, root * 4, this.q, this.pelvis * 4); let x = 0, y = 0, z = 0;
      for (let i = 0; i < u.n; i++) {
        const v = u.v[i]; if (v.kind !== CLIP || v.w <= 0) continue; hipsAt(v.clip!, v.time, H, 4); qInvMul(H, 8, H, 0, H, 4);
        const s = len3(H[8], H[9], H[10]), a = 2 * Math.atan2(s, Math.abs(H[11])), k = s < 1e-9 ? 0 : (H[11] < 0 ? -a : a) / s * .85 * v.w * (1 - smoothRamp(a, 1.5, 2.9)); x += H[8] * k; y += H[9] * k; z += H[10] * k;
      }
      if (own > 1e-4) { // legs of one gait under the upper body of another
        this.gaitHips(4, true); this.gaitHips(12, false); qInvMul(H, 8, H, 12, H, 4);
        const s = len3(H[8], H[9], H[10]), k = s < 1e-9 ? 0 : 2 * Math.atan2(s, Math.abs(H[11])) * (H[11] < 0 ? -own : own) / s; x += H[8] * k; y += H[9] * k; z += H[10] * k;
      }
      qFromVec(H, 12, x, y, z); qMul(H, 16, H, 12, this.q, sp); for (let k = 0; k < 4; k++) this.q[sp + k] = H[16 + k];
    }
    if (Math.abs(veer) > 1e-5) this.turnLegs(-veer);
    for (let i = 0; i < this.q.length; i += 4) qNormalize(this.q, i); // packed keys are a little too long or short, a scene graph would turn that into a scale
  }
  /**
   * Lays the pose Q, P of a voice over the present one, bones from .. to, t seconds after its fade began (Infinity: it covers everything).
   * At the beginning every joint takes the shorter way to the new clip. If both clips then move so that this becomes the longer way, the joint
   * still keeps going round the way it began.
   */
  private lay(v: Voice, t: number, Q: Arr, P: Arr, from: number, to: number): void {
    const q = this.q, p = this.p, R = v.rel, known = v.known, takes = v.takes, keep = !this.asked;
    if (t === Infinity || (known && t >= v.long)) { for (let i = from * 4, e = to * 4; i < e; i++) q[i] = Q[i]; for (let i = from * 3, e = to * 3; i < e; i++) p[i] = P[i]; return; }
    if (!known) this.reach(v, Q, P, from);
    for (let k = 0; k < 5; k++) PART[k] = smooth01(t / takes[k]); const body = PART[0], limb = this.limb;
    for (let j = from, i = from * 4; j < to; j++, i += 4) {
      const a = PART[limb[j]]; if (a >= 1) { q[i] = Q[i]; q[i + 1] = Q[i + 1]; q[i + 2] = Q[i + 2]; q[i + 3] = Q[i + 3]; continue; }
      qInvMul(H, 0, q, i, Q, i); const same = known ? H[0] * R[i] + H[1] * R[i + 1] + H[2] * R[i + 2] + H[3] * R[i + 3] : H[3], sign = same < 0 ? -1 : 1;
      const x = H[0] * sign, y = H[1] * sign, z = H[2] * sign, w = H[3] * sign, s = Math.sqrt(x * x + y * y + z * z); if (keep) { R[i] = x; R[i + 1] = y; R[i + 2] = z; R[i + 3] = w; } if (s < 1e-9) continue;
      const h = Math.atan2(s, w) * a, k = Math.sin(h) / s; H[4] = x * k; H[5] = y * k; H[6] = z * k; H[7] = Math.cos(h); qMul(H, 8, q, i, H, 4); q[i] = H[8]; q[i + 1] = H[9]; q[i + 2] = H[10]; q[i + 3] = H[11];
    }
    // the legs carry the hips: were these to rise before the legs stretch, both feet would leave the floor
    const lift = (PART[3] + PART[4]) * .5, b = this.pelvis * 3; for (let i = from * 3, e = to * 3; i < e; i++) p[i] += (P[i] - p[i]) * (i >= b && i < b + 3 ? lift : body);
    if (keep) v.known = true;
  }
  /**
   * How long does this fade take? As long as gameplay says, unless hips, chest, arms or legs have so far to go that they would have to move faster than a body in armour can:
   * who is hit in the middle of a swing, or parries in the middle of a stride, would be in the other pose within three frames. An eased fade is one and a half times as fast in the middle as on average.
   * Only the picture takes longer. Root motion and all weights keep to the time that was asked for, and no blow lands before the arm has arrived.
   */
  private reach(v: Voice, Q: Arr, P: Arr, from: number): void {
    const q = this.q, p = this.p, b = this.pelvis * 3, far = this.tune.swing / 1.5, most = v.fade + .16, parent = this.rig.parent, chest = this.spine[2]; H[0] = H[1] = H[2] = H[4] = H[5] = H[6] = 0; H[3] = H[7] = 1;
    for (let i = chest; i >= from; i = parent[i]) { qMul(H, 8, q, i * 4, H, 0); qCopy(H, 0, H, 8); qMul(H, 8, Q, i * 4, H, 4); qCopy(H, 4, H, 8); }
    const turn = qAngle(H, 0, H, 4), shift = from > this.pelvis ? 0 : len3(P[b] - p[b], P[b + 1] - p[b + 1], P[b + 2] - p[b + 2]) * this.rig.unit * 1.5 / this.tune.shove;
    const body = v.long = v.takes[0] = clamp(Math.max(turn / (far * .6), shift), v.fade, most); // the head is a long way from the hips
    // the legs hang on the hips, and below a gait they may be turned besides (veer)
    const legs = from <= this.pelvis, hips = legs ? qAngle(q, this.pelvis * 4, Q, this.pelvis * 4) + Math.abs(this.veer[0] * ((v.kind === LOCO ? 1 : 0) - (this.striding[0] + this.striding[1]) * .5)) : 0;
    for (let k = 0; k < 4; k++) {
      if (k > 1 && !legs) { v.takes[k + 1] = body; continue; }
      const J = this.limbs[k]; let bend = 0; for (let j = 0; j < J.length; j++) bend = Math.max(bend, qAngle(q, J[j] * 4, Q, J[j] * 4));
      const d = v.takes[k + 1] = clamp(k > 1 ? (hips + bend) / (far * .67) : (turn + bend) / far, body, most); if (d > v.long) v.long = d;
    }
  }
  /** how the hips of the present mix of gaits are turned, as the legs or as the upper body has it. Neighbouring gaits are close together, a plain average does */
  private gaitHips(o: number, up: boolean): void {
    H[o] = H[o + 1] = H[o + 2] = H[o + 3] = 0;
    for (let k = 0; k < this.ways.length; k++) {
      const y = this.ways[k], w = up ? y.u : y.w; if (w <= 0) continue; hipsAt(y.clip, y.time, H, 8);
      const s = H[o] * H[8] + H[o + 1] * H[9] + H[o + 2] * H[10] + H[o + 3] * H[11] < 0 ? -w : w; for (let c = 0; c < 4; c++) H[o + c] += H[8 + c] * s;
    }
    qNormalize(H, o);
  }
  /**
   * Turns the legs by yaw about the vertical under a chest that keeps its direction: the hips go along for a good half of the way, the rest is in the
   * hip joints, and the three joints of the spine twist back.
   */
  private turnLegs(yaw: number): void {
    const r = this.rig, q = this.q, p = this.pelvis * 4, root = r.parent[this.pelvis] * 4, hips = clamp(yaw * .62, -.96, .96), b = this.pelvis * 3;
    qMul(H, 0, q, root, q, p); // hips as they were
    // their way over the ground turns with the legs
    H[4] = this.p[b]; H[5] = this.p[b + 1]; H[6] = this.p[b + 2]; vRot(H, 8, q, root, H, 4); const cs = Math.cos(yaw), sn = Math.sin(yaw), x = H[8], z = H[10]; H[8] = x * cs + z * sn; H[10] = z * cs - x * sn; vRotInv(H, 4, q, root, H, 8); this.p[b] = H[4]; this.p[b + 1] = H[5]; this.p[b + 2] = H[6];
    for (let s = 0; s < 2; s++) { const t = this.thighs[s] * 4; qMul(H, 4, H, 0, q, t); qFromVec(H, 8, 0, yaw - hips, 0); qMul(H, 12, H, 8, H, 4); qInvMul(H, 4, H, 0, H, 12); qCopy(q, t, H, 4); }
    // from the hips up every joint takes back its share
    let below = hips; qCopy(H, 16, H, 0);
    for (let i = 0; i < 3; i++) { const s = this.spine[i] * 4, rest = i === 0 ? hips * .6 : i === 1 ? hips * .25 : 0; qMul(H, 4, H, 16, q, s); qFromVec(H, 8, 0, rest - below, 0); qMul(H, 12, H, 8, H, 4); qInvMul(H, 8, H, 16, H, 12); qCopy(H, 16, H, 4); qCopy(q, s, H, 8); below = rest; }
    qFromVec(H, 8, 0, hips, 0); qMul(H, 12, H, 8, H, 0); qInvMul(H, 8, q, root, H, 12); qCopy(q, p, H, 8);
  }
  /** how firmly a voice plants the left (0) or the right (1) foot */
  private contact(v: Voice, s: number): number {
    if (v.kind === CLIP) return curveAt(v.clip!.contact, 2, s, v.clip!.samples, v.time);
    let c = 0; for (let k = 0; k < this.ways.length; k++) { const y = this.ways[k]; if (y.w > 0) c += y.w * curveAt(y.clip.contact, 2, s, y.clip.samples, y.time); } return c;
  }

  /* ------------------------------------------------------------- instances */

  private make(c: Clip): ClipInstance {
    // same track objects, another clip identity: the mixer then gives us an independent action
    const act = (tr: THREE.KeyframeTrack[]) => { const a = this.mixer.clipAction(new THREE.AnimationClip(c.name, c.duration, tr)); a.play(); a.enabled = false; return a; };
    const i: ClipInstance = { lower: act(c.lowerTracks), upper: act(c.upperTracks), busy: false }; c.instances.push(i); return i;
  }
  private acquire(c: Clip): ClipInstance {
    let r: ClipInstance | null = null; for (let i = 0; i < c.instances.length; i++) if (!c.instances[i].busy) { r = c.instances[i]; break; }
    r ??= this.make(c); r.busy = true; return r;
  }
  private warn(name: string): void { if (!this.missing.has(name)) { this.missing.add(name); console.warn(`[characters] no clip called "${name}"`); } }

  /* ------------------------------------------------------------ inspection */

  /** what is on screen right now, for the test stage */
  mix(): { full: { name: string; w: number; t: number }[]; upper: { name: string; w: number; t: number }[]; ways: { name: string; w: number; t: number }[]; phase: number; pace: number; veer: number } {
    const list = (s: Stack) => s.v.slice(0, s.n).map(v => ({ name: v.kind === CLIP ? v.clip!.name : v.kind === LOCO ? '(locomotion)' : '(none)', w: v.w, t: v.time }));
    return { full: list(this.full), upper: list(this.upper), ways: this.ways.map(y => ({ name: y.clip.name, w: y.w, t: y.time })), phase: this.phase, pace: this.pace, veer: this.veer[0] };
  }
}

const NO_CLIP: ClipMeta = { duration: .001, loop: false, speed: 0, events: [] };
const STEP_L: ClipEvent = { t: 0, n: 'step_l' }, STEP_R: ClipEvent = { t: 0, n: 'step_r' };
const A: Arr = new Float64Array(3), B: Arr = new Float64Array(3), H: Arr = new Float64Array(20), LEG: Arr = new Float64Array(3), GAIT: Arr = new Float64Array(2), PART: Arr = new Float64Array(5), ASKED: Arr = new Float64Array(2);

const ended = (v: Voice) => !v.clip!.loop && v.time >= v.clip!.duration - 1e-6;
/** the mixer shall leave it out again */
function hush(i: ClipInstance): void { i.lower.enabled = i.upper.enabled = false; }
/** seconds until the next event of a voice */
function until(v: Voice): number {
  const c = v.clip!, e = c.events; let d: number;
  if (v.next < e.length) d = e[v.next].t - v.time; else if (c.loop && e.length) d = c.duration - v.time + e[0].t; else return Infinity;
  return d <= 0 ? 0 : v.speed > 0 ? d / v.speed : Infinity;
}
/** how far a clip gets between two times of the animator's clock */
const ran = (v: Voice, a: number, b: number) => v.cut === Infinity ? (b - a) * v.speed : v.speed * BREAK * (Math.exp((v.cut - a) / BREAK) - Math.exp((v.cut - b) / BREAK));
function tick(v: Voice, a: number, b: number): void {
  const c = v.clip; if (!c) return; v.time += ran(v, a, b);
  if (c.loop) { while (v.time >= c.duration - EPS) { v.time = Math.max(0, v.time - c.duration); v.next = 0; } } else if (v.time > c.duration) v.time = c.duration;
}
function feed(i: ClipInstance, t: number, lower: number, upper: number): void {
  const l = i.lower, u = i.upper;
  // 1.001: a hair above 1 in sum, so that rounding can never make the mixer add the bind pose
  if (lower > 1e-6) { l.enabled = true; l.weight = lower * 1.001; l.time = t; } else l.enabled = false;
  if (upper > 1e-6) { u.enabled = true; u.weight = upper * 1.001; u.time = t; } else u.enabled = false;
}
