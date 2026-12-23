/**
 * Everything that is added to the clips every frame, in character space (Y up, +Z forward, +X the character's own left, metres at human scale):
 * feet that stay where they were put, weight shifts, flinches, breathing, a look at the enemy, hands that hold on to what they hold, and the armour helper bones.
 *
 * It always starts from the untouched clip pose, so nothing here can accumulate. All springs are either closed-form or sub-stepped.
 * pose(0) re-evaluates the pose without letting time pass: that is how gameplay gets an exact weapon position inside an event callback. It keeps nothing that the next picture would read.
 */
import type { Animator } from './animator';
import type { WeaponSocket } from './model';
import { clamp, follow, len2, len3, noise, qCopy, qFromTo, qFromVec, qInvMul, qMul, qMulInv, qPow, qSlerp, smoothRamp, swingTwistY, vCopy, vRot, vRotInv, wrapPi, type Arr } from './qmath';
import type { Rig } from './rig';

export interface BodyTuning {
  /** seconds a corrective step takes */
  stepTime: number;
  /** a foot that has let go of its place: how quickly it goes to where its clip has it (1/s), and how high it is lifted on a long way (m) */
  glide: number; clear: number;
  /** how much the body sinks into every footfall (m) */
  footfall: number;
  /** multiplies the lean into acceleration and turns */
  lean: number;
  /** eigenfrequency of the torso in Hz: lower = heavier */
  torso: number;
  /** multiplies every flinch */
  give: number;
  /** 0..1: how much of a blow from above gets into his knees */
  buckle: number;
}

/** where the body stands in the world. Set by the character before pose() */
export interface Stand {
  x: number; y: number; z: number; yaw: number; yawRate: number; scale: number;
  /** how fast it is moved over the ground, character space (m/s, human scale) */
  goX: number; goZ: number;
  /** put somewhere else since the last update: nothing may be interpolated across that */
  cut: boolean;
}

const FREE = 0, LOCKED = 1, STEP = 2;
/** how fast a foot that starts to travel comes off the floor, m/s. As fast as clips put one down, or it would skim over the floor before it lands */
const LIFT = 1.2;
/** how fast the heel comes up when the leg gets too short, and the knee swings sideways, rad/s */
const ROLL = 12;
/** how fast a hand gives up what it was held to, 1/s */
const RELEASE = 6;
/** The deepest that a weapon gets into the stone, m: the clips plant it 4.8 cm deep, mixes of clips would go 15. The last CUSHION of it brake the weapon, because an arm that is stopped dead flings its elbow about */
const DEEP = -.07, CUSHION = .025;

/** distance of two bones in the rest pose */
function span(rig: Rig, a: number, b: number): number { const R = rig.restMP; return Math.hypot(R[a * 3] - R[b * 3], R[a * 3 + 1] - R[b * 3 + 1], R[a * 3 + 2] - R[b * 3 + 2]); }
/** The way a knee or an elbow bends, in the frame of the bone above it, read from the rest pose. (dx, dz): the way it bends when the limb is straight there, or bent backwards */
function hinge(out: Arr, rig: Rig, top: number, mid: number, end: number, dx: number, dz: number): void {
  const R = rig.restMP, h = top * 3, k = mid * 3, e = end * 3, ex = R[e] - R[h], ey = R[e + 1] - R[h + 1], ez = R[e + 2] - R[h + 2], on = ((R[k] - R[h]) * ex + (R[k + 1] - R[h + 1]) * ey + (R[k + 2] - R[h + 2]) * ez) / (ex * ex + ey * ey + ez * ez);
  let x = R[k] - R[h] - ex * on, y = R[k + 1] - R[h + 1] - ey * on, z = R[k + 2] - R[h + 2] - ez * on; if (Math.hypot(x, y, z) < .006 || z * dz < 0) { x = dx; y = 0; z = dz; }
  const l = Math.hypot(x, y, z); V[0] = x / l; V[1] = y / l; V[2] = z / l; vRotInv(out, 0, rig.restMQ, top * 4, V, 0);
}

class Foot {
  mode = FREE;
  /** displayed minus animated: x, z and heading, each with its velocity. Character space */
  readonly ox: Arr = new Float64Array(2); readonly oz: Arr = new Float64Array(2); readonly oh: Arr = new Float64Array(2);
  /** where it is locked or where the step began: world x, z, heading */
  lx = 0; lz = 0; lh = 0; u = 0; reach = 0; rest = 0;
  /** how far the foot has fallen behind the turning body: metres plus a fifth of the angle */
  lag = 0;
  /** height the clip had the ball of the foot at when it was locked, and how much too short the leg was last time */
  ly = 0; short = 0; roll = 0; from = 0;
  /** where the ball of the foot was seen last, world (Infinity = nowhere yet), and how fast it goes over the ground (m/s, human scale) */
  px = Infinity; pz = 0; pace = 0;
  /** 0..1, eased: how much the hips care about this foot */
  readonly grip: Arr = new Float64Array(2);
  /** height above the clip during a corrective step, and its velocity */
  readonly raise: Arr = new Float64Array(2);
  readonly thigh: number; readonly calf: number; readonly foot: number; readonly ball: number; readonly up: number; readonly low: number;
  /** the way the knee bends, in the frame of the thigh */
  readonly knee: Arr = new Float64Array(3);
  /** by how much the clips bend it past that, about the line from hip to ankle (rad), remembered while the leg is too straight to tell. And how it is shown */
  aside = 0; swivel = 0;
  /** nothing is known about it yet: the first picture takes over what the clip has */
  fresh = true;
  constructor(rig: Rig, side: string, readonly left: boolean) {
    this.thigh = rig.need('thigh_' + side); this.calf = rig.need('calf_' + side); this.foot = rig.need('foot_' + side); this.ball = rig.need('ball_' + side);
    this.up = span(rig, this.thigh, this.calf); this.low = span(rig, this.calf, this.foot); const R = rig.restMP, e = this.foot * 3, b = this.ball * 3;
    hinge(this.knee, rig, this.thigh, this.calf, this.foot, R[b] - R[e], R[b + 2] - R[e + 2]); // a straight leg bends towards the toes
  }
  /** how far the ankle may be from the hip before the hips have to give: a little less than straight, or as straight as the clip has it */
  reachable(had: number): number { const l = this.up + this.low; return Math.max(l * .985, Math.min(had, l * .998)); }
  clear() { this.mode = FREE; this.ox.fill(0); this.oz.fill(0); this.oh.fill(0); this.raise.fill(0); this.grip.fill(0); this.u = this.rest = this.short = this.roll = this.lag = this.pace = this.aside = this.swivel = 0; this.px = Infinity; this.fresh = true; }
}

/** an arm whose hand is told where to be */
class Arm {
  readonly upper: number; readonly fore: number; readonly hand: number; readonly knuckle: number; readonly a: number; readonly b: number;
  /** the way the elbow bends, in the frame of the upper arm */
  readonly elbow: Arr = new Float64Array(3);
  /** 0..1: how firmly the hand is held (it grips at once, but lets go gently), and where: position and orientation, in character space for the right hand, seen from the weapon for the left one */
  share = 0; private held = 0; readonly at: Arr = new Float64Array(7);
  constructor(rig: Rig, side: string) {
    this.upper = rig.need('upperarm_' + side); this.fore = rig.need('lowerarm_' + side); this.hand = rig.need('hand_' + side); const k = rig.idx('middle_01_' + side); this.knuckle = k < 0 ? this.hand : k;
    this.a = span(rig, this.upper, this.fore); this.b = span(rig, this.fore, this.hand); hinge(this.elbow, rig, this.upper, this.fore, this.hand, 0, -1);
  }
  grip(share: number, dt: number): void { this.share = Math.max(share, this.held - RELEASE * dt); if (dt > 0) this.held = this.share; }
  clear(): void { this.share = this.held = 0; }
}

/** driver, helper, share */
const HELPERS: [string, string, number][] = [['upperarm', 'pauldron', .55], ['lowerarm', 'couter', .5], ['calf', 'poleyn', .5], ['thigh', 'tasset_f', .6], ['thigh', 'tasset_b', .35]];

export class Procedural {
  /** 0..1: how much the look target is wanted, and where it is in the world */
  lookWeight = 0; readonly look: Arr = new Float64Array(3);
  /** share of breathing, look-at and foot corrections that is left. The character fades it when he dies */
  alive = 1;
  footLock = true;
  /** exhaustion 0..1: deeper, faster breath */
  effort = 0;

  private readonly feet: Foot[]; private readonly left: Arm; private readonly right: Arm; private readonly helpers: { d: number; h: number; k: number }[] = [];
  private readonly pelvis: number; private readonly spine: number[]; private readonly neck: number; private readonly head: number;
  private readonly clav: number[]; private readonly arm: number[]; private readonly headFwd: Arr = new Float64Array(3); private readonly chestFwd: Arr = new Float64Array(3);
  // springs
  private readonly tilt: Arr = new Float64Array(6);            // torso flinch: rotation vector (x, y, z) and its velocity
  private readonly nod: Arr = new Float64Array(6);             // the head's answer to it
  private readonly sway: Arr = new Float64Array(6);            // the arms' answer
  private readonly shove: Arr = new Float64Array(6);           // hips: x, y, z offset and velocity
  private readonly lean: Arr = new Float64Array(4);            // forward, right, and velocities
  private readonly rate: Arr = new Float64Array(2);            // how fast the body turns, eased
  private readonly weight: Arr = new Float64Array(4);          // hips over the standing leg while the other one steps: x, its velocity, z, its velocity
  private readonly goes: Arr = new Float64Array(4);            // how fast it is moved over the ground while both feet stand, eased: x, its velocity, z, its velocity (m/s, human scale)
  private readonly hipYaw: Arr = new Float64Array(2); private readonly ik: Arr = new Float64Array(2);
  private readonly lookYaw: Arr = new Float64Array(2); private readonly lookPitch: Arr = new Float64Array(2); private readonly lookOn: Arr = new Float64Array(2); private readonly chestShare: Arr = new Float64Array([1, 0]);
  private readonly firm: Arr = new Float64Array(2);            // how firmly the weapon keeps to the path of a stroke, and its velocity
  private breath = 0; private time = 0; private hits = 0; private drop = 0;
  /** how high the clip has the lowest point of the weapon, and how much (0..1) the weapon has to be where the clip has it */
  private low = Infinity; private fast = 0;
  /** steps to tell of: 1 left, 2 right */
  private landed = 0;

  constructor(private readonly rig: Rig, private readonly anim: Animator, private readonly tune: BodyTuning, private readonly weapon: WeaponSocket | null = null) {
    const n = (b: string) => rig.need(b);
    this.pelvis = n('pelvis'); this.spine = [n('spine_01'), n('spine_02'), n('spine_03')]; this.neck = n('neck_01'); this.head = n('head');
    this.clav = [n('clavicle_l'), n('clavicle_r')]; this.arm = [n('upperarm_l'), n('upperarm_r')]; this.feet = [new Foot(rig, 'l', true), new Foot(rig, 'r', false)]; this.left = new Arm(rig, 'l'); this.right = new Arm(rig, 'r');
    V[0] = 0; V[1] = 0; V[2] = 1; vRotInv(this.headFwd, 0, rig.restMQ, this.head * 4, V, 0); vRotInv(this.chestFwd, 0, rig.restMQ, this.spine[2] * 4, V, 0);
    for (const s of ['l', 'r']) for (const [d, h, k] of HELPERS) { const a = rig.idx(`${d}_${s}`), b = rig.idx(`${h}_${s}`); if (a >= 0 && b >= 0) this.helpers.push({ d: a, h: b, k }); }
    this.ik[0] = 1;
    anim.onEvent(e => {
      if (e.n === 'step_l' || e.n === 'step_r') this.shove[4] -= tune.footfall * (anim.moving > .5 ? 26 : 16) * this.alive;
      else if (e.n === 'impact') { this.shove[4] -= tune.footfall * 40; this.tilt[3] -= .9; } // his own blow comes back up the arms
      else if (e.n === 'thud' || e.n === 'land') this.shove[4] -= tune.footfall * 40;
    });
  }

  /** dir: the way the blow travels, character space. strength 1 = a solid hit */
  hit(dx: number, dy: number, dz: number, strength: number): void {
    const flat = len2(dx, dz), l = len3(dx, dy, dz) || 1, s = strength * this.tune.give, k = Math.min(1.25 / l, 1 / (flat || 1)), down = Math.max(0, -dy / l) * this.tune.buckle * s; dx *= k; dz *= k; this.hits++;
    const twist = (this.hits % 2 ? 1 : -1) * (.55 + .3 * noise(this.hits * 1.7, 5)) - dx * .5;
    // up x dir = the axis that tips the body the way it is pushed. A blow from above folds him instead: the knees give, hips back, head down
    this.tilt[3] += dz * 4 * s + 2 * down; this.tilt[4] += twist * 3.4 * s; this.tilt[5] += -dx * 4 * s;
    this.shove[3] += dx * 1.1 * s; this.shove[4] -= .32 * s + 1.1 * down; this.shove[5] += dz * 1.1 * s - .35 * down;
  }

  reset(): void {
    for (const a of [this.tilt, this.nod, this.sway, this.shove, this.lean, this.rate, this.weight, this.goes, this.firm, this.hipYaw, this.lookYaw, this.lookPitch, this.lookOn]) a.fill(0);
    this.breath = this.time = this.hits = 0; this.drop = this.landed = 0; this.ik[0] = 1; this.ik[1] = 0; this.chestShare[0] = 1; this.chestShare[1] = 0; this.feet[0].clear(); this.feet[1].clear(); this.left.clear(); this.right.clear(); this.alive = 1; this.effort = 0; this.lookWeight = 0;
  }

  /** Tells of the steps that the foot layer finished in this update. Only when the pose is complete: whoever hears of a step asks where the foot is, and an answer needs a whole pose */
  announce(): void { const l = this.landed; this.landed = 0; if (l & 1) this.anim.announceStep(true); if (l & 2) this.anim.announceStep(false); }

  /** nothing throws him about and no foot is on its way: all that moves is his breath */
  get calm(): boolean {
    const T = this.tilt, S = this.shove, a = this.feet[0].mode, b = this.feet[1].mode; for (let j = 3; j < 6; j++) if (Math.abs(T[j]) > .06 || Math.abs(S[j]) > .03) return false;
    return a !== STEP && b !== STEP;
  }

  /** the body was moved by magic: feet must not remember where they stood */
  releaseFeet(): void { this.feet[0].clear(); this.feet[1].clear(); }

  /** bare = clip pose plus helper bones only (used while gameplay measures the clips) */
  pose(dt: number, at: Stand, bare = false): void {
    const r = this.rig, a = this.anim; r.q.set(a.q); r.p.set(a.p); r.fk();
    if (bare) { this.setHelpers(); r.fk(); return; }
    if (dt > 0) this.tick(dt, at);
    this.readFeet(dt, at); this.readHands(dt);
    this.setHips(dt);
    this.setSpine(dt, at);
    this.setHands();
    this.setLegs(dt);
    this.setHelpers();
    r.fk();
  }

  /* --------------------------------------------------------------- springs */

  private tick(dt: number, at: Stand): void {
    const a = this.anim, t = this.tune; this.time += dt;
    // what the legs do to the body: speeding up, braking, running a curve
    const push = LEAN; a.push(push); const side = push[0] - clamp(at.yawRate, -6, 6) * push[2], k = .0085 * t.lean * this.alive;
    const lf = clamp(push[1] * k, -.13, .16), lr = clamp(side * k, -.13, .13);
    const n = Math.max(1, Math.ceil(dt * 240)), h = dt / n, w = t.torso * 6.2832, w2 = w * w, c = 2 * .42 * w, wn = w * 1.55, wn2 = wn * wn, cn = 2 * .34 * wn, wa = w * 1.2, wa2 = wa * wa, ca = 2 * .4 * wa;
    const wl = w * .62, wl2 = wl * wl, cl = 2 * .7 * wl, wp = w * 1.25, wp2 = wp * wp, cp = 2 * .55 * wp, T = this.tilt, N = this.nod, A = this.sway, S = this.shove, L = this.lean;
    for (let i = 0; i < n; i++) {
      for (let j = 0; j < 3; j++) {
        // the head and the arms hang on the torso: they feel its acceleration, backwards
        const acc = -w2 * T[j] - c * T[j + 3]; T[j + 3] += acc * h; T[j] += T[j + 3] * h;
        N[j + 3] += (-wn2 * N[j] - cn * N[j + 3] - acc * .65) * h; N[j] += N[j + 3] * h;
        A[j + 3] += (-wa2 * A[j] - ca * A[j + 3] - acc * .6) * h; A[j] += A[j + 3] * h;
        S[j + 3] += (-wp2 * S[j] - cp * S[j + 3]) * h; S[j] += S[j + 3] * h;
      }
      L[2] += (wl2 * (lf - L[0]) - cl * L[2]) * h; L[0] += L[2] * h; L[3] += (wl2 * (lr - L[1]) - cl * L[3]) * h; L[1] += L[3] * h;
    }
    for (let j = 0; j < 3; j++) { T[j] = clamp(T[j], -.6, .6); N[j] = clamp(N[j], -.5, .5); A[j] = clamp(A[j], -.6, .6); S[j] = clamp(S[j], -.2, .2); }
    // breath: slow at rest, deep and quick after a fight
    this.breath += dt * (.24 + .42 * this.effort + .02 * noise(this.time * .3, 2)); this.effort = Math.max(0, this.effort - dt * .13);
    follow(this.lookOn, 0, this.lookWeight * this.alive, 14, dt); follow(this.chestShare, 0, a.locked ? 0 : 1, 16, dt);
  }

  /* ------------------------------------------------------------------ feet */

  /** Decides where both feet belong. Results: target ankle and foot orientation in GOAL. */
  private readFeet(dt: number, at: Stand): void {
    const r = this.rig, an = this.anim, cs = Math.cos(at.yaw), sn = Math.sin(at.yaw), S = at.scale;
    // lying, kneeling, falling: hands off the feet
    const want = this.footLock ? smoothRamp(an.hipLevel, .42, .6) * this.alive : 0; if (dt > 0) follow(this.ik, 0, want, 14, dt); const on = clamp(this.ik[0], 0, 1);
    an.canStretch = on; an.heading(DIR);
    const standing = Math.max(an.striding[0], an.striding[1]) * an.moving < .15 && an.planted[0] > .6 && an.planted[1] > .6; let turn = 0;
    // Turning on the spot: the faster he turns, the quicker the steps, and the farther ahead they are put down, so that the legs are twisted as much before as after
    if (dt > 0) follow(this.rate, 0, standing ? at.yawRate : 0, 12, dt); const omega = this.rate[0], lead = clamp(omega * .26, -.5, .5), lc = Math.cos(lead), ls = Math.sin(lead); let shiftX = 0, shiftZ = 0;
    // The same when he is moved in the middle of an action while both feet stand, a giant who makes room for his weapon: quicker steps, put down as far ahead as they will stay behind
    if (dt > 0) { const on = standing && an.clip ? 1 : 0; follow(this.goes, 0, at.goX * on, 16, dt); follow(this.goes, 2, at.goZ * on, 16, dt); }
    const pace = len2(this.goes[0], this.goes[2]), quick = 1 / (1 + .38 * Math.abs(omega) + .7 * pace), stride = Math.min(this.tune.stepTime * quick * .6, .2 / Math.max(pace, 1e-3)), sx = this.goes[0] * stride, sz = this.goes[2] * stride;
    for (let s = 0; s < 2; s++) {
      const f = this.feet[s], other = this.feet[1 - s], b = f.ball * 3, e = f.foot * 3, plant = an.planted[s], walk = an.striding[s] * an.moving, wide = (an.stretch - 1) * walk * on;
      let ax = r.mp[b], az = r.mp[b + 2], px = f.ox[0], pz = f.oz[0], ph = f.oh[0]; const hx = ax - r.mp[e], hz = az - r.mp[e + 2]; // p: how far the foot is from where the clip has it
      // heading = turn about the vertical since the rest pose. Well defined even for a foot that stands on its toes
      qMulInv(Q, 0, r.mq, f.foot * 4, r.restMQ, f.foot * 4); const head = wrapPi(2 * Math.atan2(Q[1], Q[3]));
      if (wide !== 0) { // longer or shorter strides, measured from below the hips
        const d = (ax - r.mp[this.pelvis * 3]) * DIR[0] + (az - r.mp[this.pelvis * 3 + 2]) * DIR[1]; ax += wide * d * DIR[0]; az += wide * d * DIR[1];
      }
      f.rest -= dt;
      if (f.mode !== FREE) {
        // world point -> character space
        const wx = (f.lx - at.x) / S, wz = (f.lz - at.z) / S, x = wx * cs - wz * sn, z = wx * sn + wz * cs;
        let ox = x - ax, oz = z - az, oh = wrapPi(f.lh - at.yaw - head); const far = len2(ox, oz), aim = Math.abs(oh);
        // where the next step belongs, seen from where the clip has the foot
        const nx = ax * lc + az * ls - ax + sx, nz = az * lc - ax * ls - az + sz, ahead = len2(nx, nz), away = len2(ox - nx, oz - nz), behind = Math.abs(oh - lead); if (dt > 0) f.lag = away + behind * .2;
        if (dt > 0 && (plant < .35 || on < .3 || far > .38 || aim > 1.2 || r.mp[b + 1] > f.ly + .03 || (f.short > .03 && !standing))) this.letGo(f); // keeps the offset it had: the foot glides back to its clip
        else {
          if (f.mode === STEP) {
            f.u = Math.min(1, f.u + dt / (this.tune.stepTime * quick * (.75 + .25 * clamp(f.reach / .3, 0, 1)))); const k = 1 - f.u * f.u * f.u * (f.u * (f.u * 6 - 15) + 10);
            ox = nx + (ox - nx) * k; oz = nz + (oz - nz) * k; oh = lead + (oh - lead) * k; const arc = Math.sin(Math.PI * f.u), up = arc * (.022 + .16 * clamp(f.reach, 0, .4)) + f.from * k; if (dt > 0) f.raise[1] = clamp((up - f.raise[0]) / dt, -1, 1); f.raise[0] = up;
            const e = other.ball * 3; shiftX = (r.mp[e] - r.mp[this.pelvis * 3]) * .34 * arc; shiftZ = (r.mp[e + 2] - r.mp[this.pelvis * 3 + 2]) * .2 * arc;
          }
          if (dt > 0) {
            f.ox[1] = (ox - f.ox[0]) / dt; f.oz[1] = (oz - f.oz[0]) / dt; f.oh[1] = (oh - f.oh[0]) / dt;
            if (f.mode === STEP) { if (f.u >= 1) { this.lock(f, ax + nx, az + nz, head + lead, at, cs, sn); f.rest = .05 * quick; if (f.reach > .06) this.landed |= f.left ? 1 : 2; } }
            else if (standing && other.mode !== STEP && f.rest <= 0 && other.rest <= 0 && (away > .1 + ahead || behind > Math.max(.42, .3 + Math.abs(lead)) || f.short > .02) && f.lag >= other.lag - .02) { f.mode = STEP; f.u = 0; f.reach = away + behind * .15; f.from = f.raise[0]; }
            f.ox[0] = ox; f.oz[0] = oz; f.oh[0] = oh;
          }
          px = ox; pz = oz; ph = oh;
        }
      }
      if (dt > 0) {
        // A foot that travels is off the floor. Many clips, and even more so mixes of clips, let it skim, and the eye takes that for skating
        if (f.mode !== STEP) { follow(f.raise, 0, 0, 28, dt); if (f.mode === FREE) { const need = Math.max(clamp((f.pace - .15) * .035, 0, .028 + .035 * an.unsettled) * walk, this.tune.clear * clamp(len2(f.ox[0], f.oz[0]) / .25, 0, 1)) * on - Math.max(-.012, r.mp[b + 1] - r.restMP[b + 1]); if (need > f.raise[0]) { f.raise[0] = Math.min(need, f.raise[0] + LIFT * dt); f.raise[1] = 0; } } }
        follow(f.grip, 0, f.mode === FREE ? 0 : 1, 26, dt);
      }
      if (f.mode === FREE && dt > 0) {
        const g = this.tune.glide; follow(f.ox, 0, 0, g, dt); follow(f.oz, 0, 0, g, dt); follow(f.oh, 0, 0, g, dt);
        px = f.ox[0]; pz = f.oz[0]; ph = f.oh[0];
        if (plant > .65 && f.rest <= 0 && on > .5 && len2(px, pz) < .16 && Math.abs(ph) < .5) { this.lock(f, ax + px, az + pz, head + ph, at, cs, sn); f.ly = r.mp[b + 1]; }
      }
      // goal of the ankle: put the ball of the foot down first, the ankle follows from the foot's own roll
      const ox = ax - r.mp[b] + px * on, oz = az - r.mp[b + 2] + pz * on, oh = ph * on, g = s * 8, c = Math.cos(oh), n = Math.sin(oh);
      let up = f.raise[0] * on; const low = r.restMP[b + 1] - .012 - r.mp[b + 1]; if (low > 0) up += low * on; // never through the floor
      GOAL[g] = r.mp[b] + ox - (hx * c + hz * n); GOAL[g + 1] = r.mp[e + 1] + up; GOAL[g + 2] = r.mp[b + 2] + oz - (hz * c - hx * n);
      qFromVec(Q, 0, 0, oh, 0); qMul(GOAL, g + 4, Q, 0, r.mq, f.foot * 4); qMul(TOE, s * 4, Q, 0, r.mq, f.ball * 4);
      BALL[s * 3] = r.mp[b] + ox; BALL[s * 3 + 1] = r.mp[b + 1] + up; BALL[s * 3 + 2] = r.mp[b + 2] + oz;
      turn += oh * .5;
      if (dt > 0) { an.feet[s * 2] = r.mp[b] + ox; an.feet[s * 2 + 1] = r.mp[b + 2] + oz; an.stood[s] = plant; const x = at.x + (BALL[s * 3] * cs + BALL[s * 3 + 2] * sn) * S, z = at.z + (BALL[s * 3 + 2] * cs - BALL[s * 3] * sn) * S; f.pace = at.cut || f.px === Infinity ? 0 : Math.min(8, len2(x - f.px, z - f.pz) / (dt * S)); f.px = x; f.pz = z; }
    }
    if (dt > 0) { follow(this.hipYaw, 0, clamp(turn * .55, -.4, .4), 16, dt); follow(this.weight, 0, shiftX, 15, dt); follow(this.weight, 2, shiftZ, 15, dt); }
  }
  private lock(f: Foot, x: number, z: number, head: number, at: Stand, cs: number, sn: number): void {
    f.mode = LOCKED; f.lx = at.x + (x * cs + z * sn) * at.scale; f.lz = at.z + (z * cs - x * sn) * at.scale; f.lh = at.yaw + head;
  }
  private letGo(f: Foot): void { f.mode = FREE; f.rest = Math.max(f.rest, .08); f.ox[1] = clamp(f.ox[1], -6, 6); f.oz[1] = clamp(f.oz[1], -6, 6); f.oh[1] = clamp(f.oh[1], -12, 12); }

  /** Weight shifts of the pelvis: lean, shove, sinking into a step, and low enough that both feet can reach their goal. */
  private setHips(dt: number): void {
    const r = this.rig, p = this.pelvis, S = this.shove, L = this.lean, on = clamp(this.ik[0], 0, 1), al = this.alive, h = r.mp[p * 3 + 1];
    // lean about the feet: the hips travel a little, the trunk tilts
    const dx = (S[0] - Math.sin(L[1]) * h * .3 + this.weight[0]) * on, dz = (S[2] + Math.sin(L[0]) * h * .3 + this.weight[2]) * on;
    let dy = clamp(S[1], -.09, .03) * on, need = 0;
    for (let s = 0; s < 2; s++) {
      const f = this.feet[s], t = f.thigh * 3, g = s * 8, e = f.foot * 3, grip = clamp(f.grip[0], 0, 1), X = r.mp[t] + dx, Y = r.mp[t + 1] + dy, Z = r.mp[t + 2] + dz; if (dt > 0) f.short = 0; if (grip <= 0 && f.roll <= 0) continue;
      const max = f.reachable(len3(r.mp[e] - r.mp[t], r.mp[e + 1] - r.mp[t + 1], r.mp[e + 2] - r.mp[t + 2])), far = grip > 0 && len3(GOAL[g] - X, GOAL[g + 1] - Y, GOAL[g + 2] - Z) > max; if (!far && f.roll <= 0) continue;
      // Too far. First the heel comes up and the foot rolls over its ball, the way a trailing foot does ...
      const B = s * 3, hx = BALL[B] - GOAL[g], hz = BALL[B + 2] - GOAL[g + 2], l = len2(hx, hz), v = GOAL[g + 1] - BALL[B + 1]; let want = 0;
      if (far && l > .03) {
        // in the plane of the foot, seen from its ball: the hip is at (along, high), the ankle at (u, w)
        const ux = hx / l, uz = hz / l, px = X - BALL[B], pz = Z - BALL[B + 2], high = Y - BALL[B + 1], along = px * ux + pz * uz, reach = max * max - (px * px + pz * pz - along * along);
        let a = 0, b = .62 * grip * smoothRamp(along + l, -.05, .12) * smoothRamp(l, .03, .08), k = b; // nothing left to roll for a foot that points straight down
        for (let i = 0; i < 10; i++) { // smallest angle that will do, or all there is
          const sk = Math.sin(k), ck = Math.cos(k), u = v * sk - l * ck, w = v * ck + l * sk;
          if ((u - along) * (u - along) + (w - high) * (w - high) > reach) { if (i === 0) break; a = k; } else b = k; k = i === 9 ? b : (a + b) * .5;
        }
        want = b;
      }
      if (dt > 0) f.roll = want > f.roll ? Math.min(want, f.roll + ROLL * dt) : Math.max(want, f.roll - ROLL * dt); // quick, but not from one picture to the next: a leg at its end needs a lot of roll for the last centimetre
      if (f.roll > 0 && l > .03) {
        const b = f.roll, ux = hx / l, uz = hz / l, sk = Math.sin(b), ck = Math.cos(b), u = v * sk - l * ck; GOAL[g] = BALL[B] + ux * u; GOAL[g + 1] = BALL[B + 1] + v * ck + l * sk; GOAL[g + 2] = BALL[B + 2] + uz * u;
        qFromVec(Q, 0, uz * b, 0, -ux * b); qMul(Q, 4, Q, 0, GOAL, g + 4); qCopy(GOAL, g + 4, Q, 4);
      }
      if (!far) continue;
      // ... then the hips come down a little. What is still missing makes the foot let go or take a step.
      const x = GOAL[g] - X, z = GOAL[g + 2] - Z, flat = x * x + z * z, down = flat < max * max ? Y - GOAL[g + 1] - Math.sqrt(max * max - flat) : 1; need = Math.max(need, clamp(down, 0, .07) * grip); if (dt > 0) f.short = Math.max(0, down - .07);
    }
    const sink = need * on; if (dt > 0) this.drop = sink + (this.drop - sink) * Math.exp((sink > this.drop ? -32 : -9) * dt);
    dy -= this.drop;
    this.shift(dx, dy, dz);
    qFromVec(Q, 0, (L[0] * .4 + this.tilt[0] * .22) * al, this.hipYaw[0] * on + this.tilt[1] * .15 * al, (L[1] * .4 + this.tilt[2] * .22) * al);
    r.fk(p, p + 1); qMul(Q, 4, Q, 0, r.mq, p * 4); r.setModelRotation(p, Q, 4);
  }

  /** moves the hips, and with them all that hangs on them. The way is in character space, the bone's position in its parent's frame */
  private shift(x: number, y: number, z: number): void {
    const r = this.rig, p = this.pelvis * 3, par = r.parent[this.pelvis], k = 1 / r.unit; V[0] = x; V[1] = y; V[2] = z; if (par >= 0) vRotInv(V, 0, r.mq, par * 4, V, 0); for (let c = 0; c < 3; c++) r.p[p + c] += V[c] * k;
  }

  /* ----------------------------------------------------------------- trunk */

  private setSpine(dt: number, at: Stand): void {
    const r = this.rig, al = this.alive, T = this.tilt, L = this.lean, N = this.nod, A = this.sway, back = -this.hipYaw[0] * clamp(this.ik[0], 0, 1);
    const air = Math.sin(this.breath * 6.2832), deep = (.011 + .03 * this.effort) * al, inhale = (air + .25 * Math.sin(this.breath * 12.566 + .6)) * deep;
    for (let i = 0; i < 3; i++) {
      const b = this.spine[i], k = i === 0 ? .2 : .3; r.fk(b, b + 1);
      qFromVec(Q, 0, (L[0] * .2 + T[0] * (k + .02)) * al - (i ? inhale * .6 : 0), back / 3 + T[1] * (.25 + .05 * i) * al, (L[1] * .2 + T[2] * (k + .02)) * al);
      qMul(Q, 4, Q, 0, r.mq, b * 4); r.setModelRotation(b, Q, 4);
    }
    // where is the enemy, seen from the head as the clip (and all of the above) holds it?
    const on = this.lookOn[0]; let yaw = 0, pitch = 0; const chest = this.spine[2];
    r.fk(this.neck, this.neck + 1); r.fk(this.head, this.head + 1);
    if (on > 1e-3 || Math.abs(this.lookYaw[0]) + Math.abs(this.lookPitch[0]) > 1e-4) {
      const cs = Math.cos(at.yaw), sn = Math.sin(at.yaw), wx = (this.look[0] - at.x) / at.scale, wz = (this.look[2] - at.z) / at.scale, h = this.head * 3;
      const x = wx * cs - wz * sn - r.mp[h], z = wx * sn + wz * cs - r.mp[h + 2], y = (this.look[1] - at.y) / at.scale - r.mp[h + 1];
      vRot(V, 0, r.mq, this.head * 4, this.headFwd, 0); vRot(V, 3, r.mq, chest * 4, this.chestFwd, 0);
      const flat = len2(x, z), ty = Math.atan2(x, z), tp = Math.atan2(y, Math.max(flat, .25)), hy = Math.atan2(V[0], V[2]), hp = Math.asin(clamp(V[1], -1, 1)), cy = Math.atan2(V[3], V[5]);
      // the neck turns about 65 degrees to either side of the chest. Beyond that he gives up smoothly instead of flipping sides
      const off = wrapPi(ty - cy), seen = (1 - smoothRamp(Math.abs(off), 1.9, 2.5)) * smoothRamp(len2(V[0], V[2]), .15, .4);
      yaw = clamp(wrapPi(cy + clamp(off, -1.35, 1.35) - hy), -1.5, 1.5) * on * seen; pitch = clamp(clamp(tp, -.75, .65) - hp, -.8, .8) * on * seen;
    }
    if (dt > 0) { follow(this.lookYaw, 0, yaw, 13, dt); follow(this.lookPitch, 0, pitch, 13, dt); }
    yaw = this.lookYaw[0]; pitch = this.lookPitch[0];
    const c = this.chestShare[0] * .24, n = .32, d = 1 - c - n; // chest, neck, head share the turn
    this.gaze(chest, yaw * c, pitch * c * .6, 0, 0, 0);
    r.fk(this.neck, this.neck + 1);
    // the head stays level while the body leans, and whips when the body is hit
    this.gaze(this.neck, yaw * n, pitch * n, (N[0] * .5 - L[0] * .35) * al + inhale * .4, N[1] * .5 * al, (N[2] * .5 - L[1] * .35) * al);
    r.fk(this.head, this.head + 1);
    this.gaze(this.head, yaw * d, pitch * (1 - n - c * .6), (N[0] * .5 - L[0] * .35) * al + inhale * .4, N[1] * .5 * al, (N[2] * .5 - L[1] * .35) * al);
    // shoulders rise with the breath, arms lag behind a jolt
    for (let s = 0; s < 2; s++) {
      const b = this.clav[s], u = this.arm[s], sg = s === 0 ? 1 : -1; r.fk(b, b + 1);
      qFromVec(Q, 0, 0, 0, sg * inhale * .9); qMul(Q, 4, Q, 0, r.mq, b * 4); r.setModelRotation(b, Q, 4); r.fk(u, u + 1);
      qFromVec(Q, 0, A[0] * al, A[1] * .6 * al, A[2] * al - sg * inhale * .5); qMul(Q, 4, Q, 0, r.mq, u * 4); r.setModelRotation(u, Q, 4);
    }
  }

  /** turns bone b by yaw about the vertical, pitch about the axis across the present line of sight, plus a free rotation vector */
  private gaze(b: number, yaw: number, pitch: number, x: number, y: number, z: number): void {
    const r = this.rig; if (Math.abs(yaw) + Math.abs(pitch) + Math.abs(x) + Math.abs(y) + Math.abs(z) < 1e-7) return;
    vRot(V, 0, r.mq, b * 4, b === this.spine[2] ? this.chestFwd : this.headFwd, 0); const l = len2(V[0], V[2]), fx = l > .05 ? V[0] / l : 0, fz = l > .05 ? V[2] / l : 1; pitch *= smoothRamp(l, .08, .35); // somebody who looks at the sky has no such axis
    qFromVec(Q, 0, x - pitch * fz, y, z + pitch * fx); qFromVec(Q, 4, 0, yaw, 0); qMul(Q, 8, Q, 4, Q, 0); qMul(Q, 12, Q, 8, r.mq, b * 4); r.setModelRotation(b, Q, 12);
  }

  /* ----------------------------------------------------------------- hands */

  /**
   * Where does the clip have the weapon, and who holds it? Jolts, breath, a turning chest and sinking hips hang the arms somewhere else than the clip has them. In the air nobody minds, but it
   * would lift a mace out of its crater or push it through the stone. So while the clip has the weapon on the floor, the right hand goes back to where the clip has it: the body moves, the iron lies.
   * The same while a stroke is live: whoever hits him then shakes him, but the blow goes on as if nothing had happened. And iron is heavy: when he is thrown back it hangs behind.
   * A left hand that holds the haft holds on to it, wherever the haft goes.
   */
  private readHands(dt: number): void {
    const r = this.rig, w = this.weapon; if (!w) return; const p = w.bone * 3, q = w.bone * 4, R = this.right, L = this.left;
    this.low = this.lowest(w); if (dt > 0) follow(this.firm, 0, this.anim.locked ? 1 : 0, 80, dt); this.fast = Math.max(1 - smoothRamp(this.low, .06, .3), clamp(this.firm[0], 0, 1));
    R.grip(Math.max(this.fast, .8 * smoothRamp(len3(this.tilt[0], this.tilt[1], this.tilt[2]), .01, .1)), dt); vCopy(R.at, 0, r.mp, R.hand * 3); qCopy(R.at, 3, r.mq, R.hand * 4); r.point(w.bone, w.tip, 0, HELD, 0);
    // a fist that is closed round the haft has its knuckles 4 cm from the axis, an empty hand never comes closer than 13
    const k = L.knuckle * 3, e = L.hand * 3; V[0] = r.mp[k] - r.mp[p]; V[1] = r.mp[k + 1] - r.mp[p + 1]; V[2] = r.mp[k + 2] - r.mp[p + 2]; vRotInv(V, 0, r.mq, q, V, 0); L.grip((1 - smoothRamp(len2(V[0], V[2]), .05, .11)) * (1 - smoothRamp(Math.abs(V[1] - .12), .5, .6)), dt);
    if (L.share > 0) { V[0] = r.mp[e] - r.mp[p]; V[1] = r.mp[e + 1] - r.mp[p + 1]; V[2] = r.mp[e + 2] - r.mp[p + 2]; vRotInv(L.at, 0, r.mq, q, V, 0); qInvMul(L.at, 3, r.mq, q, r.mq, L.hand * 4); }
  }
  private setHands(): void {
    const r = this.rig, w = this.weapon, R = this.right, L = this.left; if (!w) return;
    // on the floor or close to it: where the clip has it. Higher up: as much of that as it takes to stay a hand's breadth above the floor, however hard he is hit
    r.fk(R.upper, r.end[R.upper]); const free = this.lowest(w), least = Math.min(this.low, .08); if (free < least) R.share = Math.max(R.share, (least - free) / (this.low - free));
    // arm and haft together are too short: the iron holds, and he is jerked back
    if (this.fast > 0) {
      const u = R.upper * 3, x = HELD[0] - r.mp[u], y = HELD[1] - r.mp[u + 1], z = HELD[2] - r.mp[u + 2], D = len3(x, y, z), miss = (D - (R.a + R.b) * .998 - len3(HELD[0] - R.at[0], HELD[1] - R.at[1], HELD[2] - R.at[2])) * this.fast / D;
      if (miss > 0) { this.shift(x * miss, y * miss, z * miss); for (let i = this.pelvis * 3; i < r.end[this.pelvis] * 3; i += 3) { r.mp[i] += x * miss; r.mp[i + 1] += y * miss; r.mp[i + 2] += z * miss; } }
    }
    if (R.share >= 1e-3) {
      const over = DEEP + CUSHION - this.low; if (over > 0) { const up = over - CUSHION * (1 - Math.exp(-over / CUSHION)); R.at[1] += up; HELD[1] += up; }
      // the haft swings about the head of the weapon, whose far end may dig in: then all of it comes up
      for (let i = 0; i < 3; i++) { this.reach(R, R.at, R.share, true); r.fk(R.upper, r.end[R.upper]); const up = DEEP - this.lowest(w); if (up < .002) break; R.at[1] += up; HELD[1] += up; }
    }
    if (L.share >= 1e-3) { r.fk(L.upper, r.end[L.upper]); r.point(w.bone, L.at, 0, GRIP, 0); qMul(GRIP, 3, r.mq, w.bone * 4, L.at, 3); this.reach(L, GRIP, L.share, false); }
  }
  /** height of the lowest point of the weapon over the floor. The height of a point is one row of the rotation matrix */
  private lowest(w: WeaponSocket): number {
    const m = this.rig.mq, q = w.bone * 4, H = w.hull, x = m[q], y = m[q + 1], z = m[q + 2], s = m[q + 3], hx = 2 * (x * y + z * s), hy = 1 - 2 * (x * x + z * z), hz = 2 * (y * z - x * s); let low = Infinity;
    for (let i = 0; i < H.length; i += 3) { const h = H[i] * hx + H[i + 1] * hy + H[i + 2] * hz; if (h < low) low = h; } return low + this.rig.mp[w.bone * 3 + 1];
  }
  /** Brings the hand of an arm to G (position, orientation), a share of the way. iron: the head of what is in the hand belongs to HELD and stays there, even if the arm is too short: then the haft swings about it, towards him */
  private reach(A: Arm, G: Arr, share: number, iron: boolean): void {
    const r = this.rig, P = r.mp, u = A.upper * 3, f = A.fore * 3, e = A.hand * 3, l = A.a + A.b;
    for (let c = 0; c < 3; c++) { LEG[c] = P[e + c] - P[u + c]; LEG[3 + c] = LEG[c] + (G[c] - P[e + c]) * share; LEG[6 + c] = P[f + c] - P[u + c]; }
    const had = len3(LEG[0], LEG[1], LEG[2]), want = len3(LEG[3], LEG[4], LEG[5]); if (had < 1e-5 || want < 1e-5) return; LEG[3] /= want; LEG[4] /= want; LEG[5] /= want;
    // an arm that is pulled longer than the clip has it eases into its end stop
    const from = clamp(had, l * .93, l * .998), zone = l * .9995 - from, d = Math.max(Math.abs(A.a - A.b) + .02, want > from ? from + zone * (1 - Math.exp(-(want - from) / zone)) : want);
    qSlerp(Q, 20, r.mq, A.hand * 4, G, 3, share);
    if (iron && want - d > 1e-5) {
      // T = the head of the weapon seen from the shoulder. The hand goes where the arm is long enough and the haft too: a triangle, in the plane it is in already. If even that is too short, the iron is dragged along
      for (let c = 0; c < 3; c++) V[c] = HELD[c] - G[c]; vRotInv(V, 0, G, 3, V, 0); vRot(V, 0, Q, 20, V, 0); const haft = len3(V[0], V[1], V[2]), tx = LEG[3] * want + V[0], ty = LEG[4] * want + V[1], tz = LEG[5] * want + V[2], D = len3(tx, ty, tz);
      if (haft > .05 && D > .05) {
        const a = clamp((d * d - haft * haft + D * D) / (2 * D), -d, d), h = Math.sqrt(d * d - a * a), on = (LEG[3] * tx + LEG[4] * ty + LEG[5] * tz) / D; let x = LEG[3] - tx / D * on, y = LEG[4] - ty / D * on, z = LEG[5] - tz / D * on; const l = len3(x, y, z); if (l > 1e-6) { x /= l; y /= l; z /= l; }
        LEG[3] = (tx / D * a + x * h) / d; LEG[4] = (ty / D * a + y * h) / d; LEG[5] = (tz / D * a + z * h) / d; V[3] = tx - LEG[3] * d; V[4] = ty - LEG[4] * d; V[5] = tz - LEG[5] * d; qFromTo(Q, 0, V, 0, V, 3); qMul(Q, 24, Q, 0, Q, 20); qCopy(Q, 20, Q, 24);
      }
    }
    // the elbow stays on the side where the clip has it. A straight arm has none: there its hinge decides
    const on = (LEG[6] * LEG[0] + LEG[7] * LEG[1] + LEG[8] * LEG[2]) / (had * had); for (let c = 0; c < 3; c++) V[c] = LEG[6 + c] - LEG[c] * on;
    const h = .02 * (1 - smoothRamp(len3(V[0], V[1], V[2]), .01, .05)); if (h > 0) { vRot(V, 3, r.mq, A.upper * 4, A.elbow, 0); for (let c = 0; c < 3; c++) V[c] += V[3 + c] * h; }
    if (!this.fold(A.upper, A.fore, A.a, A.b, d)) return;
    r.setModelRotation(A.upper, Q, 4); r.setModelRotation(A.fore, Q, 16); r.setModelRotation(A.hand, Q, 20);
  }

  /* ------------------------------------------------------------------ legs */

  private setLegs(dt: number): void {
    const w = clamp(this.ik[0], 0, 1); if (w < 1e-3) return;
    for (let s = 0; s < 2; s++) { const f = this.feet[s]; this.rig.fk(f.thigh, this.rig.end[f.thigh]); this.leg(f, s * 8, w, dt); }
  }
  /** two-bone IK in character space. Keeps the plane in which the clip bends the knee */
  private leg(f: Foot, g: number, w: number, dt: number): void {
    const r = this.rig, P = r.mp, h = f.thigh * 3, k = f.calf * 3, e = f.foot * 3, a = f.up, b = f.low;
    // LEG holds vectors: 0 hip to ankle as the clip has it, 3 direction of the goal, 6 hip to knee, and in fold(): 9 where the knee goes, 12 the shin once the thigh has turned, 15 where the shin goes.
    // Blend the goal with the pose, not the joint angles: the foot travels straight
    for (let c = 0; c < 3; c++) { LEG[c] = P[e + c] - P[h + c]; LEG[3 + c] = LEG[c] + (GOAL[g + c] - P[e + c]) * w; LEG[6 + c] = P[k + c] - P[h + c]; }
    let d = len3(LEG[3], LEG[4], LEG[5]); if (d < 1e-5) return; LEG[3] /= d; LEG[4] /= d; LEG[5] /= d;
    // soft end stop: the knee never snaps straight. A foot on the floor gets where it has to be up to the last millimetre, one in the air need not: its leg eases into the end stop from where the clip has it
    const max = a + b, had = len3(LEG[0], LEG[1], LEG[2]), soft = f.reachable(had), hold = clamp(f.grip[0], 0, 1), from = Math.min(had, soft) + (soft - Math.min(had, soft)) * hold, zone = soft + (max * .9995 - soft) * hold - from;
    if (d > from) d = zone > 1e-5 ? from + zone * (1 - Math.exp(-(d - from) / zone)) : from; d = Math.max(d, Math.abs(a - b) + .02);
    // Direction of the knee, seen along the line from hip to ankle: the way its hinge goes, plus what the clip adds to that. A leg that is nearly straight, or bent the
    // wrong way, says nothing about it: then the knee stays where it was, instead of swinging over to the hinge and back whenever a stride straightens the leg.
    if (had < 1e-5) return; const ax = LEG[0] / had, ay = LEG[1] / had, az = LEG[2] / had; vRot(V, 3, r.mq, f.thigh * 4, f.knee, 0); let on = V[3] * ax + V[4] * ay + V[5] * az; V[3] -= ax * on; V[4] -= ay * on; V[5] -= az * on;
    const hl = len3(V[3], V[4], V[5]); if (hl < 1e-6) return; V[3] /= hl; V[4] /= hl; V[5] /= hl; const sx = ay * V[5] - az * V[4], sy = az * V[3] - ax * V[5], sz = ax * V[4] - ay * V[3];
    const fore = LEG[6] * V[3] + LEG[7] * V[4] + LEG[8] * V[5], side = LEG[6] * sx + LEG[7] * sy + LEG[8] * sz, sure = smoothRamp(fore, .008, .07), aside = Math.atan2(side, Math.max(fore, 1e-6));
    if (dt > 0) { if (f.fresh) f.aside = f.swivel = aside * sure; f.fresh = false; f.aside += (aside - f.aside) * (1 - Math.exp(-40 * sure * dt)); const want = f.aside + (aside - f.aside) * sure; f.swivel += clamp(want - f.swivel, -ROLL * dt, ROLL * dt); }
    const swivel = f.fresh ? aside * sure : f.swivel, ct = Math.cos(swivel), st = Math.sin(swivel); V[0] = V[3] * ct + sx * st; V[1] = V[4] * ct + sy * st; V[2] = V[5] * ct + sz * st;
    if (!this.fold(f.thigh, f.calf, a, b, d)) return;
    if (w < 1) { const k = smoothRamp(w, 0, .5); qSlerp(Q, 4, r.mq, f.thigh * 4, Q, 4, k); qSlerp(Q, 16, r.mq, f.calf * 4, Q, 16, k); qSlerp(Q, 20, r.mq, f.foot * 4, GOAL, g + 4, w); } else qCopy(Q, 20, GOAL, g + 4);
    r.setModelRotation(f.thigh, Q, 4); r.setModelRotation(f.calf, Q, 16); r.setModelRotation(f.foot, Q, 20);
    if (f.roll > 0) { const t = (f.left ? 0 : 1) * 4; if (w < 1) qSlerp(Q, 24, r.mq, f.ball * 4, TOE, t, w); else qCopy(Q, 24, TOE, t); r.setModelRotation(f.ball, Q, 24); } // the toes stay on the floor
  }

  /**
   * The triangle of a limb: its end goes to the distance d along LEG 3, seen from the upper joint. a, b = lengths of the two bones, V = the way the joint between them points, seen across the old line LEG 0.
   * The new orientations are left in Q 4 (upper bone) and Q 16 (lower bone)
   */
  private fold(top: number, mid: number, a: number, b: number, d: number): boolean {
    const r = this.rig; qFromTo(Q, 0, LEG, 0, LEG, 3); vRot(V, 3, Q, 0, V, 0); const on = V[3] * LEG[3] + V[4] * LEG[4] + V[5] * LEG[5]; for (let c = 0; c < 3; c++) V[3 + c] -= LEG[3 + c] * on; const l = len3(V[3], V[4], V[5]); if (l < 1e-7) return false;
    const ca = clamp((a * a + d * d - b * b) / (2 * a * d), -1, 1), sa = Math.sqrt(1 - ca * ca) / l; for (let c = 0; c < 3; c++) { LEG[9 + c] = (LEG[3 + c] * ca + V[3 + c] * sa) * a; LEG[12 + c] = LEG[c] - LEG[6 + c]; LEG[15 + c] = LEG[3 + c] * d - LEG[9 + c]; }
    qFromTo(Q, 0, LEG, 6, LEG, 9); qMul(Q, 4, Q, 0, r.mq, top * 4); vRot(LEG, 12, Q, 0, LEG, 12); qFromTo(Q, 8, LEG, 12, LEG, 15); qMul(Q, 12, Q, 0, r.mq, mid * 4); qMul(Q, 16, Q, 8, Q, 12); return true;
  }

  /* --------------------------------------------------------------- armour */

  /**
   * helper = rest, turned by the share k of what its driver was turned. Up to about 100 degrees that is the plain slerp of the contract.
   * A plain slerp flips sides when the driver passes 180 degrees (an arm overhead plus its roll does), so far out the turn is split into swing and
   * twist, which are both well behaved there, and the two versions are blended.
   */
  private setHelpers(): void {
    const r = this.rig, H = this.helpers;
    for (let i = 0; i < H.length; i++) {
      const { d, h, k } = H[i];
      qMulInv(Q, 0, r.q, d * 4, r.restQ, d * 4); // turn of the driver in the frame both bones share
      const ang = 2 * Math.acos(Math.min(1, Math.abs(Q[3]))), far = smoothRamp(ang, 1.75, 2.6); qPow(Q, 4, Q, 0, k);
      if (far > 0) {
        // twist about the driver's own long axis, seen from its rest frame
        qInvMul(Q, 8, r.restQ, d * 4, r.q, d * 4); swingTwistY(Q, 12, Q, 16, Q, 8);
        // No joint bends back on itself, but if a blend ever does, the plate swings home instead of flipping. The twist of a limb that points backwards is undefined
        const sw = 2 * Math.acos(Math.min(1, Math.abs(Q[15]))), tw = 2 * Math.acos(Math.min(1, Math.abs(Q[19]))), kept = 1 - smoothRamp(sw, 2.1, 2.95);
        qPow(Q, 12, Q, 12, k * kept); qPow(Q, 16, Q, 16, k * kept * (1 - smoothRamp(tw, 2.2, 3.1))); qMul(Q, 20, Q, 12, Q, 16);
        qMul(Q, 24, r.restQ, d * 4, Q, 20); qMulInv(Q, 28, Q, 24, r.restQ, d * 4); qSlerp(Q, 4, Q, 4, Q, 28, far);
      }
      qMul(r.q, h * 4, Q, 4, r.restQ, h * 4);
    }
  }

  /** what the feet are doing, for the test stage */
  footState() { return this.feet.map(f => ({ mode: ['free', 'locked', 'step'][f.mode], off: Math.hypot(f.ox[0], f.oz[0]), turn: f.oh[0], raise: f.raise[0], roll: f.roll, grip: f.grip[0], short: f.short, drop: this.drop })); }
}
const V: Arr = new Float64Array(6), Q: Arr = new Float64Array(32), GOAL: Arr = new Float64Array(16), BALL: Arr = new Float64Array(6), TOE: Arr = new Float64Array(8), DIR: Arr = new Float64Array(2), LEAN: Arr = new Float64Array(3), LEG: Arr = new Float64Array(18);
/** the head of the weapon where the clip has it, and where the left hand belongs */
const HELD: Arr = new Float64Array(3), GRIP: Arr = new Float64Array(7);
