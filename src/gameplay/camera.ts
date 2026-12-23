/**
 * Third-person camera.
 *
 * orbit      hangs behind the knight at a fixed distance and turns only when the player turns it
 * target     stands on the line target -> knight, behind him at a fixed distance, and frames both: the knight below the middle, the target above it
 * cinematic  a scripted shot (title, entrance)
 *
 * Walls do not count. The lens keeps its distance and may stand outside the room, the arena opens the side it looks through (src/arena/cutaway.ts).
 *
 * Every mode only says where the camera should ideally be (yaw, elevation, distance, height, tilt). When the mode or the target changes, the
 * jump between the old and the new ideal goes into residuals that die away like critically damped springs. So a hand-over starts from
 * the exact place and speed the camera had, and afterwards the ideal is followed exactly.
 */
import * as THREE from 'three/webgpu';
import { CFG } from '../core/config';
import { Bounce, Residual, angleTo, clamp, damp, flatDistance, lerp, noise1, ramp, smooth, smoother, wrapAngle, yawOf } from '../core/math';
import type { Frame, ICameraRig, Targetable } from '../core/types';
import type { Game } from './context';

const C = CFG.camera, RAD = Math.PI / 180;
/** what must be seen stays this far from the upper and lower edge of the picture. The knight's boots stand higher, above the bar with Oswald's health, unless the raised mace needs the room */
const EDGE = 2.5 * RAD, BAR = 5.5 * RAD;
/** air over the head of the raised mace in metres: its fire wants to be seen as well */
const AIR = .8;
/** the lens never goes lower than this */
const GROUND = .32;
/** A shot is left in one move if that needs no more than so many metres a second and radians of turn. Otherwise the picture cuts to the knight and the lens settles behind him */
const CALM = 8, TURN = 60 * RAD;
/** His voice shakes the room: when in his `roar` it does so, in seconds, and how much */
const ROAR = { from: .7, to: 1.5, shake: .36 } as const;
/** room the lens leaves the knight when it passes him */
const PASS = 1.7;
/** After the last blow the view drifts to the side, so that the one who stands does not hide the one who falls. Slowly, in seconds after the blow, and never faster than `SLOW` */
const DRIFT = { boss: { turn: 23 * RAD, from: .35, to: 3.6 }, player: { turn: 30 * RAD, from: .4, to: 3.8 } } as const, SLOW = 30 * RAD;
/** whoever stands further round than this when the last blow falls is not in the picture, and the camera does not turn to look for him */
const BEHIND = 70 * RAD;

export interface Shot { pos: THREE.Vector3; look: THREE.Vector3; fov: number; roll: number }
export type ShotFn = (t: number, out: Shot) => void;

interface Pose { yaw: number; elev: number; dist: number; height: number }
const LOCKED = { dist: C.lockDistance, height: C.height, elev: Math.asin((C.lockHeight - C.height) / C.lockDistance) } as const;
/** over the fallen knight: near the floor, his body in the lower third and Oswald towering above him */
const LOW = { dist: C.distance, height: 1.3, elev: 0 } as const;

const v1 = new THREE.Vector3(), v2 = new THREE.Vector3(), q1 = new THREE.Quaternion(), q2 = new THREE.Quaternion(), e1 = new THREE.Euler(0, 0, 0, 'YXZ'), m1 = new THREE.Matrix4(), UP = new THREE.Vector3(0, 1, 0), mace = { base: new THREE.Vector3(), tip: new THREE.Vector3() };

export class CameraRig implements ICameraRig {
  mode: 'orbit' | 'target' | 'cinematic' = 'orbit'; target: Targetable | null = null;
  /** what the player set with mouse or stick in orbit mode. pitch > 0 looks down */
  yaw = 0; pitch = .16;
  /** the lock point without the shaking of the animated body */
  readonly focus = new THREE.Vector3();
  private readonly pivot = new THREE.Vector3();
  private readonly ideal: Pose = { yaw: 0, elev: .16, dist: C.distance, height: C.height };
  private idealTilt = 0; private yawSpeed = 0; private lastIdealYaw = 0;
  private readonly rYaw = new Residual(); private readonly rElev = new Residual(); private readonly rDist = new Residual(); private readonly rHeight = new Residual(); private readonly rTilt = new Residual();
  private handover = .5;
  private look = 0; private lookYaw = 0;
  /** he raises the mace for a blow. How far its head got above his crown (radians), the same without haste, and how much wider the lens is for it (degrees) */
  private raising = false; private peak = 0; private over = 0; private wide = 0;
  /** who fell, since when, and how camera and knight stood then. Until the player takes it the view stays with both fighters */
  private fallen: 'boss' | 'player' | null = null; private since = 0; private readonly then: Pose = { yaw: 0, elev: 0, dist: 0, height: 0 }; private readonly stood = new THREE.Vector3();
  /** to which side it drifts, 0 = not at all, the other one is not in view. And how far, until it has arrived */
  private side = 0; private turn = 0;
  // shake. `roar`: seconds since he turned to roar, see ROAR
  private trauma = 0; private decay = 1.7; private clock = 0; private roar = Infinity;
  private readonly kickX = new Bounce(4.2, .5); private readonly kickY = new Bounce(5, .45); private readonly kickZ = new Bounce(4.2, .5); private readonly punch = new Bounce(3.4, .7);
  // cinematic
  private shot: ShotFn | null = null; private shotTime = 0; private readonly out: Shot = { pos: new THREE.Vector3(), look: new THREE.Vector3(), fov: C.fov, roll: 0 };
  private mix = 1; private mixTime = 1; private readonly mixPos = new THREE.Vector3(); private readonly mixLook = new THREE.Vector3(); private mixFov: number = C.fov; private settle = false;

  constructor(private g: Game) {
    // three would switch the camera to the depth range of WebGPU in the middle of the first picture, and whoever keeps a copy of its projection would read half of every distance from then on
    g.w.camera.coordinateSystem = THREE.WebGPUCoordinateSystem; g.w.camera.updateProjectionMatrix();
    const ev = g.w.events, near = (p: THREE.Vector3, full: number, none: number) => 1 - ramp(flatDistance(p, g.player.pos), full, none), down = () => { this.raising = false; this.peak = 0; this.roar = Infinity; };
    ev.on('hit', h => {
      const big = h.damage / 100;
      if (h.target === 'boss') { this.shake(h.kind === 'heavy' ? .42 : .17); this.kick(h.dir, h.kind === 'heavy' ? .55 : .25); if (h.kind === 'heavy') this.punch.v -= 14; }
      else if (h.outcome === 'parried') { this.shake(.42); this.kick(h.dir, .6); this.punch.v -= 38; }
      else if (h.outcome === 'blocked') { this.shake(.3 + big * .25); this.kick(h.dir, .5 + big * .5); }
      else { this.shake(.42 + big * .16); this.kick(h.dir, .9 + big * .4); }
    });
    ev.on('boss:impact', e => { down(); const n = near(e.point, 2.5, 15); this.shake((e.kind === 'mace_slam' ? .62 : .4) * (.25 + .75 * n)); this.kickY.v -= (e.kind === 'mace_slam' ? 1.5 : .8) * n; });
    ev.on('boss:step', e => this.shake(.1 * near(e.point, 2, 9)));
    ev.on('player:guardbreak', () => this.shake(.5));
    ev.on('thud', e => { if (e.who === 'boss') this.shake(e.kind === 'thud' ? .55 : .3); else this.shake(.16); });
    ev.on('boss:telegraph', e => { this.raising = e.attack !== 'circlet'; });
    ev.on('boss:stagger', down); ev.on('reset', down); ev.on('boss:phase', e => { if (e.phase === 2) { this.roar = 0; this.raising = true; } });
    ev.on('boss:death', () => { down(); if (this.target) { this.watch('boss'); this.lockOn(null); } });
    ev.on('player:death', () => this.watch('player'));
  }

  forward(out: THREE.Vector3) { return out.set(Math.sin(this.lookYaw), 0, Math.cos(this.lookYaw)); }

  shake(amount: number, duration?: number) {
    this.trauma = Math.min(1, Math.max(this.trauma, amount) + Math.min(this.trauma, amount) * .35);
    this.decay = duration ? this.trauma / duration : 1.7;
  }
  /** a shove along a world direction with a springy return */
  kick(dir: THREE.Vector3, speed: number) { this.kickX.v += dir.x * speed; this.kickY.v += dir.y * speed * .6; this.kickZ.v += dir.z * speed; }

  /* --------------------------------------------------------------- the lock */

  /** the player pressed Shift or R3 */
  toggleLock() {
    if (this.mode === 'target') { this.lockOn(null); return; }
    if (this.mode !== 'orbit') return;
    const t = this.candidate();
    if (t) this.lockOn(t); else this.recenter();
  }

  /** The best point of a near enemy in view. In view is a matter of direction, not of height: he is a giant, and whoever looks down at the floor before him means him as well */
  private candidate(): Targetable | null {
    const cam = this.g.w.camera, high = cam.fov * RAD / 2, broad = Math.atan(Math.tan(high) * cam.aspect) * 1.05; let best: Targetable | null = null, score = Infinity;
    for (const t of this.g.boss.targets) {
      if (!t.alive) continue;
      t.position(v1); if (flatDistance(v1, this.g.player.pos) > C.lockRange) continue;
      const dx = v1.x - cam.position.x, dz = v1.z - cam.position.z, x = Math.abs(angleTo(this.lookYaw, yawOf(dx, dz))) / broad; if (x > 1) continue;
      const y = Math.min(1, Math.abs(Math.atan2(v1.y - cam.position.y, Math.hypot(dx, dz)) - this.look) / high);
      const s = Math.hypot(x, y) + (t.id === 'chest' ? 0 : .35); if (s < score) { score = s; best = t; }
    }
    return best;
  }

  lockOn(t: Targetable | null) {
    const prev = this.target; if (t === prev) return;
    this.remember();
    this.target = t; this.mode = t ? 'target' : 'orbit';
    if (t) { t.position(this.focus); this.fallen = null; this.handover = prev ? C.switchTime : C.lockTime; }
    else { this.takeView(); this.handover = C.orbitTime; }
    this.carryOver();
    this.g.w.events.emit('lock', { target: t, prev });
  }
  /** orbit mode goes on from where the camera looks now */
  private takeView() { this.yaw = this.lookYaw; this.pitch = clamp(-this.look, C.pitchMin, C.pitchMax); }

  /** middle button (0, 0): the next point. Stick: the one in that direction on the screen */
  switchTarget(x: number, y: number) {
    if (this.mode !== 'target' || !this.target) return;
    const list = this.g.boss.targets.filter(t => t.alive); if (list.length < 2) return;
    const i = list.indexOf(this.target);
    if (x === 0 && y === 0) { this.lockOn(list[(i + 1) % list.length]); return; }
    const cam = this.g.w.camera; this.target.position(v1).project(cam); let best: Targetable | null = null, score = Infinity;
    for (const t of list) {
      if (t === this.target) continue;
      t.position(v2).project(cam); const dx = (v2.x - v1.x) * cam.aspect, dy = v2.y - v1.y, l = Math.hypot(dx, dy) || 1e-3, c = (dx * x + dy * y) / l;
      if (c < .3) continue;
      const s = l / c; if (s < score) { score = s; best = t; }
    }
    this.lockOn(best ?? list[(i + 1) % list.length]);                   // nothing there: simply the next one
  }

  /** nobody to lock on to: look where the knight looks */
  recenter() { this.remember(); this.fallen = null; this.yaw = this.g.player.yaw; this.pitch = .16; this.handover = C.orbitTime; this.carryOver(); }

  private readonly old: Pose = { yaw: 0, elev: 0, dist: 0, height: 0 }; private oldTilt = 0; private oldYawSpeed = 0;
  private remember() { Object.assign(this.old, this.ideal); this.oldTilt = this.idealTilt; this.oldYawSpeed = this.yawSpeed; }
  private carryOver() {
    this.solveIdeal(0); const o = this.old, n = this.ideal;
    this.rYaw.x = wrapAngle(this.rYaw.x + angleTo(n.yaw, o.yaw)); this.rYaw.v += this.oldYawSpeed;
    this.rElev.x += o.elev - n.elev; this.rDist.x += o.dist - n.dist; this.rHeight.x += o.height - n.height;
    this.pendingTilt = true; this.lastIdealYaw = n.yaw; this.yawSpeed = 0;
    // a wide swing takes longer than a small correction
    this.handover *= lerp(1, 1.5, ramp(Math.abs(this.rYaw.x), .6, 2.6));
  }
  private pendingTilt = false;

  /** behind the knight at once, no blending */
  snap(yaw = this.g.player.yaw, pitch = .16) {
    this.yaw = this.lookYaw = this.lastIdealYaw = yaw; this.pitch = pitch; this.pivot.copy(this.g.player.pos); this.yawSpeed = 0; this.fallen = null; this.peak = this.over = this.wide = 0;
    for (const r of [this.rYaw, this.rElev, this.rDist, this.rHeight, this.rTilt]) r.reset();
    for (const b of [this.kickX, this.kickY, this.kickZ, this.punch]) b.reset();
    this.trauma = 0; this.pendingTilt = false; this.mix = 1;
    if (this.target) { const prev = this.target; this.target = null; this.g.w.events.emit('lock', { target: null, prev }); }
    if (this.mode !== 'cinematic') this.mode = 'orbit';
  }

  /** a fighter was put somewhere else: go there with him, keep the view and the lock */
  jump() {
    this.pivot.copy(this.g.player.pos); if (this.target) this.target.position(this.focus);
    for (const r of [this.rYaw, this.rElev, this.rDist, this.rHeight, this.rTilt]) r.reset(); this.pendingTilt = false;
    this.solveIdeal(0); this.lookYaw = this.lastIdealYaw = this.ideal.yaw; this.yawSpeed = 0;
  }

  /* ----------------------------------------------------------- after the last blow */

  /** The fight is over. The view stays with both of them and drifts to the side until the player moves the camera himself or walks away */
  private watch(who: 'boss' | 'player') {
    this.fallen = who; this.since = this.turn = 0; Object.assign(this.then, this.ideal); this.focus.copy(this.g.boss.pos); this.stood.copy(this.g.player.pos);
    // to the side that needs less turning, or if there is no difference to the one where more of the room is behind them
    const turn = DRIFT[who].turn, to = this.line(), a = Math.abs(angleTo(this.lookYaw, to + turn)), b = Math.abs(angleTo(this.lookYaw, to - turn));
    const out = (s: number) => Math.hypot(this.pivot.x - Math.sin(to + s * turn) * C.distance, this.pivot.z - Math.cos(to + s * turn) * C.distance);
    this.side = Math.abs(angleTo(this.lookYaw, to)) > BEHIND ? 0 : Math.abs(a - b) > .2 ? (a < b ? 1 : -1) : out(1) <= out(-1) ? 1 : -1;
  }
  /** direction from the knight to the other one */
  private line() { const dx = this.focus.x - this.pivot.x, dz = this.focus.z - this.pivot.z; return dx * dx + dz * dz > .04 ? yawOf(dx, dz) : this.ideal.yaw; }

  /** where the camera would like to be meanwhile */
  private watching(who: 'boss' | 'player', dt: number) {
    const i = this.ideal, d = DRIFT[who], from = this.then, to = who === 'boss' ? LOCKED : LOW;
    this.since += dt; const k = smoother(ramp(this.since, d.from, Math.max(d.to, d.from + 1.9 * Math.abs(this.turn) / SLOW)));
    // it follows him while he staggers and falls, and rests once it has arrived
    if (k < 1) { this.focus.lerp(this.g.boss.pos, dt > 0 ? 1 - Math.exp(-3 * dt) : 0); this.turn = this.side ? angleTo(from.yaw, this.line() + this.side * d.turn) : 0; }
    i.yaw = wrapAngle(from.yaw + this.turn * k); i.elev = lerp(from.elev, to.elev, k); i.dist = lerp(from.dist, to.dist, k); i.height = lerp(from.height, to.height, k);
  }

  /* ------------------------------------------------------------ scripted shots */

  playShot(fn: ShotFn) { this.shot = fn; this.shotTime = 0; if (this.target) this.lockOn(null); this.fallen = null; this.mode = 'cinematic'; this.mix = 1; }

  /** From the running shot over to the camera of the game: in one move past the knight, or with a cut if the way is too long for the time or leads backwards. 0 = at once */
  endShot(seconds: number) {
    if (this.mode !== 'cinematic') return;
    this.shot = null; this.mode = 'orbit'; this.mix = seconds > 0 ? 0 : 1; this.mixTime = Math.max(seconds, 1e-3);
    this.mixPos.copy(this.out.pos); this.mixLook.copy(this.out.look); this.mixFov = this.out.fov;
    const x = this.pivot.x - Math.sin(this.yaw) * C.distance, z = this.pivot.z - Math.cos(this.yaw) * C.distance, was = yawOf(this.out.look.x - this.out.pos.x, this.out.look.z - this.out.pos.z);
    this.settle = Math.hypot(x - this.out.pos.x, z - this.out.pos.z) > CALM * seconds || Math.abs(angleTo(was, this.yaw)) > TURN;
  }
  get blending() { return this.mix < 1; }

  /** v1 = place of the camera of the game, q1 = its view: replaces both by what is on the way there */
  private leaveShot(dt: number, lens: number): number {
    this.mix = Math.min(1, this.mix + dt / this.mixTime); v2.set(0, 0, -1).applyQuaternion(q1);
    if (this.settle) {
      // cut: a little nearer, lower and to the side, from there it glides into its place
      const k = (1 - this.mix) ** 3, a = this.yaw + .3 * k, near = 1.1 * k; v2.multiplyScalar(12).add(v1);
      const dx = v1.x - this.pivot.x, dz = v1.z - this.pivot.z, r = Math.hypot(dx, dz) - near; v1.set(this.pivot.x - Math.sin(a) * r, v1.y - .5 * k, this.pivot.z - Math.cos(a) * r);
      m1.lookAt(v1, v2, UP); q1.setFromRotationMatrix(m1); return lens;
    }
    // Most of the way goes quickly, the last part behind the knight takes half of the time. Both views aim at points in the hall, so that the picture glides over it and never leaves it
    const k = smoother(this.mix ** .7), P = this.mixPos, L = this.mixLook; v2.multiplyScalar(Math.max(6, v1.distanceTo(L))).add(v1);
    const wx = v1.x - P.x, wz = v1.z - P.z, l = Math.hypot(wx, wz) || 1, nx = wz / l, nz = -wx / l, kx = this.pivot.x - P.x, kz = this.pivot.z - P.z;
    const past = (kx * wx + kz * wz) / (l * l), off = -(kx * nx + kz * nz), side = off < 0 ? -1 : 1;    // where the straight way passes him, and how far beside him
    const round = past > .05 && past < .95 ? Math.max(0, PASS - Math.abs(off)) * side * (k < past ? smooth(k / past) : smooth((1 - k) / (1 - past))) : 0;
    v1.lerpVectors(P, v1, k); v1.x += nx * round; v1.z += nz * round; v2.lerpVectors(L, v2, k);
    m1.lookAt(v1, v2, UP); q1.setFromRotationMatrix(m1);
    return lerp(this.mixFov, lens, k);
  }

  /* ------------------------------------------------------------------ update */

  private solveIdeal(dt: number) {
    const i = this.ideal, t = this.target;
    if (this.mode === 'target' && t) {
      t.position(v1); this.focus.lerp(v1, dt > 0 ? 1 - Math.exp(-9 * dt) : 0);
      const dx = this.focus.x - this.pivot.x, dz = this.focus.z - this.pivot.z;
      if (dx * dx + dz * dz > .04) i.yaw = yawOf(dx, dz);
      Object.assign(i, LOCKED);
    } else {
      i.yaw = this.yaw; i.elev = this.pitch; i.dist = C.distance; i.height = C.height;
      if (this.fallen) this.watching(this.fallen, dt);
    }
  }

  /**
   * Tilt that keeps the target in the upper and the knight in the lower half. The knight's boots and Oswald's crown are always in the picture, and from the moment he raises
   * the mace until it lands its head is, too: that is what the player has to read. At sword's length all of it only fits into a slightly wider lens.
   */
  private frameBoth(h: number, y: number, dt: number): number {
    const b = this.g.boss, away = h + flatDistance(this.focus, this.pivot), crown = Math.atan2(b.pos.y + 2.12 * b.character.scale - y, away) + 1 * RAD, feet = Math.atan2(this.pivot.y - y, h);
    if (this.raising) {
      b.character.weapon(mace); const deep = h + (mace.tip.x - this.pivot.x) * Math.sin(this.lookYaw) + (mace.tip.z - this.pivot.z) * Math.cos(this.lookYaw);
      this.peak = Math.max(this.peak, Math.atan2(mace.tip.y + AIR - y, Math.max(1, deep)) - crown);
    }
    if (dt > 0) this.over = damp(this.over, this.peak, this.raising ? 8.5 : 2.6, dt);
    const top = crown + this.over + EDGE; this.wide = Math.max(0, (top - feet + EDGE) / RAD - C.fov);
    const half = (C.fov + this.wide) * RAD / 2;
    return Math.max(Math.min(Math.atan2(this.focus.y - y, away) - .3 * half, feet - BAR + half), top - half);
  }

  update(f: Frame) {
    const dt = f.realDt, g = this.g, cam = g.w.camera, look = g.input.look;
    this.clock += dt;
    // the pivot follows the knight, a little softer in free movement
    const rate = this.mode === 'target' ? 24 : 16; if (dt > 0) { this.pivot.x = damp(this.pivot.x, g.player.pos.x, rate, dt); this.pivot.z = damp(this.pivot.z, g.player.pos.z, rate, dt); this.pivot.y = damp(this.pivot.y, g.player.pos.y, rate, dt); }
    if (this.mode === 'orbit' && this.mix >= .5) {
      if (this.fallen && (look.x || look.y || (this.fallen === 'boss' && flatDistance(this.stood, g.player.pos) > 1.5))) { this.remember(); this.fallen = null; this.takeView(); this.handover = .8; this.carryOver(); }
      this.yaw = wrapAngle(this.yaw - look.x); this.pitch = clamp(this.pitch + look.y, C.pitchMin, C.pitchMax);
    }
    if (this.mode === 'target' && flatDistance(this.focus, g.player.pos) > C.lockRange + 4) this.lockOn(null);

    this.solveIdeal(dt);
    const i = this.ideal; if (dt > 0) { this.yawSpeed = angleTo(this.lastIdealYaw, i.yaw) / dt; this.lastIdealYaw = i.yaw; }
    const T = this.handover, yaw = this.lookYaw = wrapAngle(i.yaw + this.rYaw.update(T, dt)), elev = i.elev + this.rElev.update(T, dt), dist = i.dist + this.rDist.update(T, dt), height = this.pivot.y + i.height + this.rHeight.update(T, dt);

    // place it. Only the floor may shorten the distance, when the player looks up from below
    const reach = height + dist * Math.sin(elev) < GROUND ? Math.max(.6, (height - GROUND) / -Math.sin(elev)) : dist, h = reach * Math.cos(elev), y = height + reach * Math.sin(elev);
    const tilt = this.mode === 'target' ? this.frameBoth(h, y, dt) : -Math.atan2(y - height, h);
    if (this.mode !== 'target') { this.over = 0; this.wide = damp(this.wide, 0, 2.6, dt); }
    if (this.pendingTilt) { this.pendingTilt = false; this.rTilt.x += this.oldTilt - tilt; }
    this.idealTilt = tilt; this.look = tilt + this.rTilt.update(T, dt);

    v1.set(this.pivot.x - Math.sin(yaw) * h, y, this.pivot.z - Math.cos(yaw) * h); e1.set(this.look, yaw + Math.PI, 0); q1.setFromEuler(e1); let lens = C.fov + this.wide + this.punch.update(dt) * .35;

    if (this.mode === 'cinematic' && this.shot) {
      this.shotTime += dt; this.shot(this.shotTime, this.out);
      v1.copy(this.out.pos); m1.lookAt(this.out.pos, this.out.look, UP); q1.setFromRotationMatrix(m1); if (this.out.roll) q1.multiply(q2.setFromAxisAngle(v2.set(0, 0, 1), this.out.roll)); lens = this.out.fov;
    } else if (this.mix < 1) lens = this.leaveShot(dt, lens);

    this.roar += dt; if (this.roar > ROAR.from && this.roar < ROAR.to) this.trauma = Math.max(this.trauma, ROAR.shake * (1 - ramp(flatDistance(g.boss.pos, g.player.pos), 5, 20)));
    // shake: strength grows with the square of the trauma, so small hits stay small
    this.trauma = Math.max(0, this.trauma - this.decay * dt); const s = this.trauma * this.trauma, n = this.clock * 21;
    if (dt > 0) { v1.x += this.kickX.update(dt); v1.y += this.kickY.update(dt); v1.z += this.kickZ.update(dt); }
    if (s > 1e-5) {
      e1.set(noise1(n, 1) * .045 * s, noise1(n, 2) * .045 * s, noise1(n, 3) * .06 * s); q1.multiply(q2.setFromEuler(e1));
      v1.y += noise1(n, 4) * .12 * s; v1.x += noise1(n, 5) * .1 * s; v1.z += noise1(n, 6) * .1 * s;
    }
    v1.y = Math.max(v1.y, .2);
    cam.position.copy(v1); cam.quaternion.copy(q1);
    if (Math.abs(cam.fov - lens) > 1e-3) { cam.fov = lens; cam.updateProjectionMatrix(); }
    cam.updateMatrixWorld(true);
  }

  /** for tests: the smoothed position of the knight the camera hangs on */
  get pivotPoint(): THREE.Vector3 { return this.pivot; }
  get info() { return { mode: this.mode, yaw: this.lookYaw, pitch: this.mode === 'orbit' ? this.pitch : -this.look, tilt: this.look, target: this.target?.id ?? null, trauma: this.trauma, settling: Math.abs(this.rYaw.x) + Math.abs(this.rTilt.x) + Math.abs(this.rElev.x) }; }
}
