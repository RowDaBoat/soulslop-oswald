/**
 * The knight. One state at a time, and an attack is a promise: from the press until `chain_open` nothing but the blow happens,
 * from `chain_open` a follow-up may start, from `cancel` anything else. A press that comes while he is busy waits for him, the newest one counts.
 *
 * A step runs in two halves so that both fighters move before either is posed:
 *   step()  commands, states, clip events, walking        pose()  animation
 */
import * as THREE from 'three/webgpu';
import { CFG } from '../core/config';
import { angleTo, approach, approachAngle, clamp, flatDistance, smooth, yawOf } from '../core/math';
import type { Command } from '../core/input';
import type { AttackKind, ClipEvent, Frame, HitOutcome, ICharacter, IPlayer } from '../core/types';
import type { Game } from './context';
import type { Capsule, Guard } from './combat';
import { ClipClock, Strike, eventTime, measureClips, type ClipShape } from './clips';

const P = CFG.player, HALF_ARC = P.blockArcDeg / 2 * Math.PI / 180;
export type PlayerState = 'enter' | 'idle' | 'move' | 'attack' | 'block' | 'parry' | 'drink' | 'hurt' | 'knockdown' | 'guardbreak' | 'dead';
type Swing = 'light' | 'heavy';
type Action = Swing | 'parry' | 'potion';

/** Which swing follows which, by the place where the blade was left: [last kind][new kind][last combo]. After low left comes the back cut, after high right the chop or the first heavy */
const NEXT: Record<Swing, Record<Swing, readonly number[]>> = { light: { light: [1, 2, 0], heavy: [1, 0, 0] }, heavy: { light: [1, 2], heavy: [1, 0] } };

/** the cut out of the run. It ends like the first light one, so the same swings follow */
const LEAP = 'run_attack';

const v1 = new THREE.Vector3(), v2 = new THREE.Vector3(), v3 = new THREE.Vector3();

export class Player implements IPlayer {
  readonly maxHp = P.maxHp; readonly maxStamina = P.maxStamina; readonly maxPotions = P.potions;
  hp: number = P.maxHp; potions: number = P.potions; state: PlayerState = 'idle';
  yaw = 0; readonly vel = new THREE.Vector3();
  readonly strike = new Strike<Swing>();
  /** the flow decides when the player listens to the controls */
  controllable = false;
  /** for tests */
  immortal = false;
  /** scripted walk (entrance): towards this point at this speed */
  walkTo: { x: number; z: number; speed: number } | null = null;

  /** May fall below zero: a blow you could not quite afford is paid back before anything else. */
  private sta: number = P.maxStamina;
  private readonly knock = new THREE.Vector3();
  private readonly clock = new ClipClock(); private readonly upper = new ClipClock();
  private buffered: Action | null = null; private bufferAge = 0;
  private chainOpen = false; private free = false; private tracking = false; private trailOn = false;
  private kind: Swing = 'light'; private combo = 0; private sinceAttack = 99;
  /** what the running swing followed on, in case a heavy one replaces it, and whether that is about to happen */
  private readonly prior = { kind: 'light' as Swing, combo: 0, goesOn: false }; private regrip = false;
  /** metres this swing may still carry him to his target */
  private lunge = 0;
  private raised = 0; private armTired = false; private asked = false;
  private parryOpen = false; private grace = 0; private drank = false; private flaskOut = false; private joltOver = false;
  private readonly guardInfo: Guard = { state: 'none', shield: null };
  private readonly shield: Capsule = { a: new THREE.Vector3(), b: new THREE.Vector3(), r: .35 };

  /** reach and lunge of his swings, measured from the clips */
  readonly shapes: Record<string, ClipShape>;

  constructor(private g: Game, readonly character: ICharacter) {
    this.shapes = measureClips(character, ['light_1', 'light_2', 'light_3', 'heavy_1', 'heavy_2', LEAP], 3, c => c.startsWith('heavy') ? 'heavy' : 'light');
    character.animator.onEvent(e => {
      if (e.n !== 'step_l' && e.n !== 'step_r') return;
      const point = character.worldPos(e.n === 'step_l' ? 'foot_l' : 'foot_r', new THREE.Vector3()); point.y = 0;
      g.w.events.emit('player:step', { point, speed: Math.hypot(this.vel.x, this.vel.z) });
    });
  }

  get pos() { return this.character.root.position; }
  get alive() { return this.state !== 'dead'; }
  get blocking() { return this.state === 'block'; }
  get stamina() { return Math.max(0, this.sta); }
  set stamina(v: number) { this.sta = v; }
  /** real value, below zero while in debt */
  get staminaDebt() { return Math.min(0, this.sta); }
  /** nothing can hurt him: thrown to the ground, just staggered, or walking in */
  get untouchable() { return this.grace > 0 || (this.state === 'knockdown' && !this.free) || this.state === 'enter' || this.state === 'dead'; }
  /** may not be interrupted by his own controls right now */
  get committed() { return this.state === 'attack' ? !this.free : this.state === 'parry' || this.state === 'hurt' || this.state === 'guardbreak' || this.state === 'knockdown' ? !this.free : this.state === 'drink'; }
  get combat() { return { clip: this.clock.clip, t: this.clock.t, chainOpen: this.chainOpen, free: this.free, combo: this.combo, buffered: this.buffered, parryOpen: this.parryOpen, tracking: this.tracking }; }

  chest(out: THREE.Vector3) { return this.character.worldPos('spine_03', out); }

  reset(x: number, z: number, yaw: number) {
    this.hp = P.maxHp; this.sta = P.maxStamina; this.potions = P.potions; this.state = 'idle';
    this.vel.set(0, 0, 0); this.knock.set(0, 0, 0); this.clock.stop(); this.upper.stop(); this.strike.cancel();
    this.buffered = null; this.chainOpen = this.free = this.tracking = this.trailOn = this.armTired = this.parryOpen = this.drank = false;
    this.combo = 0; this.sinceAttack = 99; this.raised = 0; this.grace = 0; this.walkTo = null; this.asked = this.regrip = false; this.lunge = 0;
    this.flask(false); this.character.animator.stopUpper(0); this.character.animator.toLocomotion(0); this.character.animator.timeScale = 1;
    this.place(x, z, yaw);
  }
  place(x: number, z: number, yaw = this.yaw) {
    this.pos.set(x, 0, z); this.yaw = yaw; this.character.root.rotation.y = yaw; this.vel.set(0, 0, 0); this.knock.set(0, 0, 0);
    this.character.reset?.();
  }

  /* ---------------------------------------------------------------- commands */

  command(c: Command) {
    if (!this.controllable || !this.alive) return;
    // a heavy blow takes two buttons, and the mouse is often a moment ahead of the shift: then it was meant instead of the light one that has just begun
    if (c === 'heavy' && !this.regrip && this.state === 'attack' && this.kind === 'light' && this.clock.t < P.regrip) { this.sta += P.light.stamina; this.regrip = true; }
    if (c === 'light' || c === 'heavy' || c === 'parry' || c === 'potion') { this.buffered = c; this.bufferAge = 0; }
  }
  /** The newest press waits until he can answer it. Only when he lies on the ground or his guard is broken, and when he is doing that very thing already, it goes stale */
  private get waiting(): boolean {
    const b = this.buffered;
    switch (this.state) {
      case 'attack': return b === 'light' || b === 'heavy' ? !this.chainOpen : !this.free;
      case 'hurt': return !this.free;
      case 'parry': return !this.free && b !== 'parry';
      case 'drink': return !this.free && b !== 'potion';
      default: return false;
    }
  }

  update(f: Frame) { this.step(f); this.pose(f); }

  step(f: Frame) {
    const dt = f.dt; if (dt <= 0) return;
    this.sta = Math.min(P.maxStamina, this.sta + P.staminaRegen * dt);
    this.grace = Math.max(0, this.grace - dt); if (this.state !== 'attack') this.sinceAttack += dt;
    if (this.armTired && this.sta >= P.blockAgain) this.armTired = false;
    if (this.state === 'hurt' && this.clock.t >= P.hurtTime) this.free = true;
    const asks = this.wantsBlock; if (asks && !this.asked && this.armTired) this.g.w.events.emit('player:exhausted', {}); this.asked = asks;   // a tired arm says so
    this.decide();
    if (this.buffered && !this.waiting && (this.bufferAge += dt) > P.inputBuffer) this.buffered = null;
    this.clock.advance(dt, this.onFull); this.upper.advance(dt, this.onUpper);
    if (this.state === 'block') { this.raised += dt; this.sta -= P.blockDrain * dt; if (this.sta <= 0) this.lowerTiredArm(); }
    this.turn(dt); this.walk(dt);
  }

  pose(f: Frame) {
    const ch = this.character, s = Math.sin(this.yaw), c = Math.cos(this.yaw);
    ch.root.rotation.y = this.yaw;
    ch.animator.setLocomotion(-this.vel.x * c + this.vel.z * s, this.vel.x * s + this.vel.z * c);
    const t = this.g.cam.target;
    if (!this.alive || this.state === 'knockdown' || this.state === 'enter') ch.lookAt(null);
    else if (t) ch.lookAt(t.position(v1), .8);
    else if (this.g.boss.alive && flatDistance(this.pos, this.g.boss.pos) < 11 && Math.abs(angleTo(this.yaw, yawOf(this.g.boss.pos.x - this.pos.x, this.g.boss.pos.z - this.pos.z))) < 1.2) ch.lookAt(this.g.boss.chest(v1), .5);
    else ch.lookAt(null);
    ch.update(f);
  }

  /* ------------------------------------------------------------------ states */

  private get moving() { const m = this.g.input.move; return this.controllable && Math.hypot(m.x, m.y) > .15; }
  private get wantsBlock() { return this.controllable && this.g.input.block; }

  /** the only place that starts clips from the player's own will */
  private decide() {
    switch (this.state) {
      case 'idle': case 'move':
        if (this.act()) return;
        this.state = this.moving || this.walkTo ? 'move' : 'idle'; return;
      case 'block':
        if (this.upper.clip === 'block_hit' && (this.joltOver || this.upper.done)) { this.upper.stop(); this.character.animator.play('block', { layer: 'upper', fade: .15, restart: false }); }
        if (this.act()) return;
        if (!this.wantsBlock) this.lower(); return;
      case 'attack':
        if (this.regrip) { this.regrip = false; if (this.attack('heavy', this.prior.goesOn, true)) return; }
        if (this.chainOpen && (this.buffered === 'light' || this.buffered === 'heavy') && this.attack(this.buffered, true)) return;
        this.recover(); return;
      case 'parry': case 'hurt': case 'guardbreak': case 'knockdown': this.recover(); return;
      case 'drink':
        if (this.free) { this.endDrink(); this.state = 'idle'; if (!this.act()) this.state = this.moving ? 'move' : 'idle'; } return;
      case 'enter': case 'dead': return;
    }
  }

  /** a full-body clip is running out: everything is allowed again */
  private recover() {
    if (!this.free && !this.clock.done) return;
    if (this.act()) return;
    if (this.moving || this.clock.done) {
      this.character.animator.toLocomotion(this.clock.done ? .22 : .26);
      this.clock.stop(); this.trail(false); this.tracking = this.chainOpen = this.free = this.parryOpen = false; this.state = this.moving ? 'move' : 'idle';
    }
  }

  /** the buffered command first, then the shield. true = a new state began */
  private act(): boolean {
    const c = this.buffered;
    if (c === 'light' || c === 'heavy') { if (this.attack(c, false)) return true; }
    else if (c === 'parry') { if (this.parry()) return true; }
    else if (c === 'potion') { if (this.drink()) return true; }
    if (this.wantsBlock && this.state !== 'block' && !this.armTired) { this.raise(); return true; }
    return false;
  }

  private leave() {                                                     // whatever ran before gives way
    if (this.state === 'block') this.lower(true);
    this.trail(false); this.strike.cancel(); this.upper.stop();
    this.chainOpen = this.free = this.tracking = this.parryOpen = false;
  }

  private spend(n: number): boolean {
    this.buffered = null;
    if (this.sta <= 0) { this.g.w.events.emit('player:exhausted', {}); return false; }
    this.sta -= n; return true;
  }

  /** @param instead this swing takes the place of the one that has just begun */
  private attack(kind: Swing, chained: boolean, instead = false): boolean {
    if (!this.spend(P[kind].stamina)) return false;
    const an = this.character.animator, last = this.prior, leap = kind === 'light' && this.canLeap;
    if (!instead) { last.kind = this.kind; last.combo = this.combo; last.goesOn = chained || this.sinceAttack < P.comboReset; }
    this.combo = last.goesOn && !leap ? NEXT[last.kind][kind][last.combo] : 0;
    this.leave(); this.kind = kind; this.sinceAttack = 0; this.regrip = false;
    const clip = leap ? LEAP : `${kind}_${this.combo + 1}`;
    const runs = kind === 'heavy' && !chained && !instead ? P.runOn * Math.min(1, Math.hypot(this.vel.x, this.vel.z) / P.runSpeed) : 0;
    an.stopUpper(.1); an.play(clip, { fade: (chained ? .09 : .11) + runs, restart: true }); this.clock.start(clip, an.meta(clip));
    this.state = 'attack'; this.aim(); this.lunge = this.g.boss.state === 'stagger' ? P.lunge.riposte : P.lunge.far;
    this.g.w.events.emit('player:attack', { kind, combo: this.combo });
    return true;
  }

  /** in the full run, with the way free for it */
  private get canLeap(): boolean {
    return this.state === 'move' && this.vel.x * Math.sin(this.yaw) + this.vel.z * Math.cos(this.yaw) >= P.leap.from && this.shapes[LEAP] !== undefined && this.room(this.yaw) >= P.leap.room;
  }

  private parry(): boolean {
    if (!this.spend(P.parryStamina)) return false;
    this.leave(); const an = this.character.animator;
    an.stopUpper(.06); an.play('parry', { fade: .05, restart: true }); this.clock.start('parry', an.meta('parry'));
    this.state = 'parry'; this.tracking = true; this.g.w.events.emit('player:parry', {});
    return true;
  }

  private drink(): boolean {
    this.buffered = null;
    if (this.potions <= 0) { this.g.w.events.emit('player:drink', { phase: 'empty', left: 0 }); return false; }
    this.leave(); const an = this.character.animator;
    if (an.clip) an.toLocomotion(.15); this.clock.stop();
    an.play('drink', { layer: 'upper', fade: .15, restart: true, speed: P.drinkPace }); this.upper.start('drink', an.meta('drink'), P.drinkPace);
    this.state = 'drink'; this.drank = false; this.flask(true); this.g.w.events.emit('player:drink', { phase: 'start', left: this.potions });
    return true;
  }
  private endDrink() { this.flask(false); this.character.animator.stopUpper(.18); this.upper.stop(); this.free = false; }
  private flask(on: boolean) { if (on !== this.flaskOut) { this.flaskOut = on; this.character.showFlask(on); } }

  private raise() {
    this.leave(); const an = this.character.animator; if (an.clip) an.toLocomotion(.12); this.clock.stop();
    an.play('block', { layer: 'upper', fade: .09, restart: false }); this.state = 'block'; this.raised = 0;
    this.g.w.events.emit('player:block', { on: true });
  }
  private lower(quick = false) {
    if (this.state !== 'block') return;
    this.character.animator.stopUpper(quick ? .08 : .16); this.upper.stop(); this.state = 'idle'; this.raised = 0;
    this.g.w.events.emit('player:block', { on: false });
  }
  /** held the shield until the arm gave way: it sinks and stays down for a moment. No stagger, nobody hit it. */
  private lowerTiredArm() { this.sta = Math.min(this.sta, 0); this.armTired = true; this.g.w.events.emit('player:exhausted', {}); this.lower(); }

  private trail(on: boolean) { if (on !== this.trailOn) { this.trailOn = on; this.g.w.events.emit('player:trail', { on, kind: this.kind }); } }

  /* ------------------------------------------------------------- clip events */

  private onFull = (e: ClipEvent, frac: number) => {
    const ev = this.g.w.events;
    switch (e.n) {
      case 'track_on': this.tracking = true; break;
      case 'track_off': this.tracking = false; break;
      case 'whoosh': ev.emit('player:whoosh', { kind: this.kind }); break;
      case 'trail_on': this.trail(true); break;
      case 'trail_off': this.trail(false); break;
      case 'hit_on': this.strike.begin(this.kind, frac); break;
      case 'hit_off': this.strike.end(frac); break;
      case 'chain_open': this.chainOpen = true; break;
      case 'cancel': this.free = true; this.chainOpen = this.state === 'attack'; break;
      case 'parry_on': this.parryOpen = true; break;
      case 'parry_off': this.parryOpen = false; this.tracking = false; break;
      case 'kneel': case 'thud': case 'land': this.thud(e.n); break;
    }
  };
  private onUpper = (e: ClipEvent) => {
    if (this.upper.clip === 'block_hit') { if (e.n === 'cancel') this.joltOver = true; return; }
    if (this.state !== 'drink') return;
    if (e.n === 'drink' && !this.drank) {
      this.drank = true; this.potions--; this.hp = Math.min(P.maxHp, this.hp + P.maxHp * P.potionHeal);
      this.g.w.events.emit('player:drink', { phase: 'heal', left: this.potions });
    } else if (e.n === 'cancel') this.free = true;
  };
  private thud(kind: 'kneel' | 'thud' | 'land') { const point = this.character.worldPos('pelvis', new THREE.Vector3()); point.y = 0; this.g.w.events.emit('thud', { who: 'player', kind, point }); }

  /* ----------------------------------------------------------------- walking */

  /** yaw he should face now, or null if nothing in particular */
  private wantedYaw(): number | null {
    const c = this.g.cam;
    return c.target ? yawOf(c.focus.x - this.pos.x, c.focus.z - this.pos.z) : null;
  }
  private wish(out: THREE.Vector3): number {                            // wanted direction in the world, returns 0..1
    if (this.walkTo) { out.set(this.walkTo.x - this.pos.x, 0, this.walkTo.z - this.pos.z); const l = out.length(); if (l < .05) return 0; out.multiplyScalar(1 / l); return 1; }
    const m = this.g.input.move, l = Math.min(1, Math.hypot(m.x, m.y)); if (!this.controllable || l < .05) return 0;
    const c = this.g.cam;
    if (c.target) v2.subVectors(c.focus, this.pos).setY(0).normalize(); else c.forward(v2);
    out.set(v2.x * m.y - v2.z * m.x, 0, v2.z * m.y + v2.x * m.x).normalize();
    return l;
  }

  /** where a swing goes: the locked target, else the stick, else Oswald if he is roughly there anyway */
  private aimYaw = 0;
  private aim() {
    const lock = this.wantedYaw(); if (lock !== null) { this.aimYaw = lock; return; }
    const want = this.wish(v3) > .3 ? yawOf(v3.x, v3.z) : this.yaw, b = this.g.boss; this.aimYaw = want;
    if (b.alive && flatDistance(b.pos, this.pos) < P.assistRange) { const y = yawOf(b.pos.x - this.pos.x, b.pos.z - this.pos.z); if (Math.abs(angleTo(want, y)) < P.assistAngle) this.aimYaw = y; }
  }

  private turn(dt: number) {
    const s = this.state;
    if (s === 'attack' || s === 'parry') { if (this.tracking) { this.aim(); this.yaw = approachAngle(this.yaw, this.aimYaw, P.attackTurnRate * dt); } return; }
    if (s !== 'idle' && s !== 'move' && s !== 'block' && s !== 'drink' && s !== 'enter') return;
    const lock = this.walkTo ? null : this.wantedYaw();
    if (lock !== null) this.yaw = approachAngle(this.yaw, lock, P.turnRate * dt);
    else if (this.wish(v3) > .1) this.yaw = approachAngle(this.yaw, yawOf(v3.x, v3.z), P.turnRate * dt);
  }

  private walk(dt: number) {
    const s = this.state, mobile = s === 'idle' || s === 'move' || s === 'block' || s === 'drink' || s === 'enter', locked = !!this.g.cam.target && !this.walkTo;
    let mag = mobile ? this.wish(v3) : 0;
    if (mag > 0) {
      let speed: number = P.runSpeed;
      if (this.walkTo) speed = Math.min(this.walkTo.speed, flatDistance(this.pos, v1.set(this.walkTo.x, 0, this.walkTo.z)) * 3.5 + .15);
      else if (s === 'block') speed = P.blockSpeed;
      else if (s === 'drink') speed = P.drinkSpeed;
      else if (locked) { const m = this.g.input.move, l = Math.hypot(m.x, m.y) || 1, x = m.x / l, y = m.y / l, fwd = y > 0 ? P.lockForward : P.lockBack; speed = 1 / Math.hypot(x / P.lockStrafe, y / fwd); }
      if (!locked) {
        // free running: at once in the direction of the stick, but slowly while the body still has to come round
        mag *= clamp(.35 + .65 * Math.cos(angleTo(this.yaw, yawOf(v3.x, v3.z))), .1, 1);
      }
      v3.multiplyScalar(speed * mag);
    } else v3.set(0, 0, 0);
    if (s === 'attack') this.reachOut(dt);
    else {
      // constant acceleration towards the wanted velocity
      v2.subVectors(v3, this.vel); const dv = v2.length(), step = (mag > 0 ? P.accel : P.brake) * dt;
      if (dv > step) this.vel.addScaledVector(v2, step / dv); else this.vel.copy(v3);
    }

    v1.copy(this.pos);
    this.pos.addScaledVector(this.vel, dt).addScaledVector(this.knock, dt); this.knock.multiplyScalar(Math.exp(-P.knock.fade * dt)); if (this.knock.lengthSq() < 1e-4) this.knock.set(0, 0, 0);
    this.pos.add(v2.copy(this.character.rootMotion).setY(0)); if (s === 'attack') this.pos.addScaledVector(this.stride, dt);
    if (s !== 'enter' && this.g.w.arena.collide(this.pos, P.radius) && mag > 0) {
      // running against a wall: the legs do what the body really does
      v2.subVectors(this.pos, v1).divideScalar(dt); const real = Math.hypot(v2.x, v2.z), want = this.vel.length();
      if (real < want) { v2.setY(0); this.vel.lerp(v2, .5); }
    }
    this.pos.y = 0;
  }

  /** m/s the running swing carries him, besides momentum and root motion */
  private readonly stride = new THREE.Vector3();
  /**
   * The way to the target while he swings. What is left of a run carries him on through the cut, sideways it ends at once. What the blade then still lacks to reach whoever he aims at
   * is spread over the wind-up, gently at both ends, so that he stands again when the blade comes. Neither takes him into the giant.
   */
  private reachOut(dt: number) {
    const L = P.lunge, shape = this.shapes[this.clock.clip!], strike = shape.strikes[0], t = this.clock.t, yaw = this.tracking ? this.aimYaw : this.yaw, s = Math.sin(yaw), c = Math.cos(yaw), room = this.room(yaw);
    let run = this.vel.x * s + this.vel.z * c; const side = approach(this.vel.x * c - this.vel.z * s, 0, P.brake * dt);
    const brake = run > 0 && t < strike.contact + P.attackCarry ? clamp(run * run / (2 * Math.max(room, .01)), P.attackBrake, P.brake) : P.brake;
    run = approach(run, 0, brake * dt); this.vel.set(s * run + c * side, 0, c * run - s * side);

    this.stride.set(0, 0, 0); const left = strike.on - t; if (left < 0 || this.lunge <= 0 || !this.g.boss.alive) { this.lunge = 0; return; }
    const roll = left * brake < run ? run * left - brake * left * left / 2 : run * run / (2 * brake);
    const need = this.g.combat.missing(shape, t, this.pos, yaw, roll, this.lunge + L.far); if (need === Infinity) return;
    const u0 = smooth(clamp((t - dt) / strike.on, 0, 1)), u1 = smooth(clamp(t / strike.on, 0, 1)), go = Math.min(Math.min(need, this.lunge) * (u1 - u0) / Math.max(1 - u0, 1e-4), L.speed * dt, room);
    this.lunge -= go; this.stride.set(s * go / dt, 0, c * go / dt);
  }

  /** metres he can go in this direction until the two bodies touch */
  private room(yaw: number): number {
    const b = this.g.boss, s = Math.sin(yaw), c = Math.cos(yaw), dx = b.pos.x - this.pos.x, dz = b.pos.z - this.pos.z, on = dx * s + dz * c, off = dx * c - dz * s, near = P.lunge.near;
    return b.alive && on > 0 && Math.abs(off) < near ? Math.max(0, on - Math.sqrt(near * near - off * off)) : Infinity;
  }

  /* ------------------------------------------------------------- being hit */

  /** How well he is covered against something that comes from `source` */
  guard(source: THREE.Vector3): Guard {
    const g = this.guardInfo; g.state = 'none'; g.shield = null;
    const covered = this.state === 'block' ? this.raised >= P.blockRaise : this.state === 'parry';
    if (!covered || Math.abs(angleTo(this.yaw, yawOf(source.x - this.pos.x, source.z - this.pos.z))) > HALF_ARC) return g;
    g.state = this.state === 'block' ? 'block' : this.parryOpen ? 'parry' : 'parry_late';
    if (g.state !== 'parry_late') {
      // the volume the shield covers in front of the chest. A parry reaches out to meet the weapon
      const c = this.shield, ahead = g.state === 'parry' ? .3 + P.parryCatch * .5 : .38, sx = Math.sin(this.yaw), sz = Math.cos(this.yaw);
      c.r = g.state === 'parry' ? .35 + P.parryCatch * .5 : .34;
      c.a.set(this.pos.x + sx * ahead, .75, this.pos.z + sz * ahead); c.b.set(c.a.x, 1.5, c.a.z); g.shield = c;
    }
    return g;
  }
  /** middle of the shield's outer face, where sparks fly */
  shieldFace(out: THREE.Vector3) {
    const b = this.character.bones.shield_l;
    if (!b) return this.chest(out).add(v2.set(Math.sin(this.yaw), 0, Math.cos(this.yaw)).multiplyScalar(.4));
    const e = b.matrixWorld.elements, l = Math.hypot(e[8], e[9], e[10]) || 1; return out.set(e[12] + e[8] / l * .09, e[13] + e[9] / l * .09, e[14] + e[10] / l * .09);
  }

  /** consequences of a blow for body and stamina. `negated` = damage the guard took away */
  suffer(outcome: HitOutcome, kind: AttackKind, damage: number, negated: number, dir: THREE.Vector3, source: THREE.Vector3, point: THREE.Vector3) {
    if (!this.immortal) this.hp = Math.max(0, this.hp - damage);
    const K = P.knock;
    // away from the source, bent a little by the way the blow goes
    v1.subVectors(this.pos, source).setY(0); if (v1.lengthSq() < 1e-6) v1.set(0, 0, 1); v1.normalize(); v2.copy(dir).setY(0); if (v2.lengthSq() > 1e-6) v1.addScaledVector(v2.normalize(), K.bend).normalize();
    if (outcome === 'parried') { this.free = true; this.knock.copy(v1).multiplyScalar(K.parried); return; }
    if (outcome === 'blocked') {
      this.knock.copy(v1).multiplyScalar(K.blocked + negated / 100 * K.blockedPer100); this.sta -= P.blockHitStamina * negated / 100;
      this.character.animator.flinch(dir, clamp(negated / 150, .3, 1));
      if (this.hp <= 0) return;
      if (this.sta <= 0) this.guardBreak(point);
      else { const an = this.character.animator; an.play('block_hit', { layer: 'upper', fade: .04, restart: true }); this.upper.start('block_hit', an.meta('block_hit')); this.joltOver = false; }
      return;
    }
    this.interrupt(); if (this.hp <= 0) return;
    const down = damage >= P.knockdownFrom, an = this.character.animator, clip = down ? 'hit_heavy' : 'hit_light';
    this.knock.copy(v1).multiplyScalar(down ? K.down : kind === 'shockwave' ? K.wave : K.hurt);
    an.play(clip, { fade: .05, restart: true }); this.clock.start(clip, an.meta(clip));
    this.state = down ? 'knockdown' : 'hurt'; this.grace = down ? eventTime(an.meta(clip), 'cancel', .85) + P.downGrace : P.hurtGrace;
    // thrown to the ground he falls away from the blow
    if (down) this.yaw = yawOf(-v1.x, -v1.z);
  }

  private guardBreak(point: THREE.Vector3) {
    this.interrupt(); const an = this.character.animator;
    an.play('guard_break', { fade: .05, restart: true }); this.clock.start('guard_break', an.meta('guard_break')); this.state = 'guardbreak'; this.armTired = true;
    this.g.w.events.emit('player:guardbreak', { point: point.clone() });
  }

  /** a blow ends whatever he was doing */
  private interrupt() {
    if (this.state === 'drink') { const wasted = !this.drank; this.endDrink(); if (wasted) this.g.w.events.emit('player:drink', { phase: 'interrupted', left: this.potions }); }
    this.leave(); this.character.animator.stopUpper(.06); this.buffered = null; this.vel.set(0, 0, 0);
  }

  die() {
    if (this.state === 'dead') return;
    this.interrupt(); this.hp = 0; this.state = 'dead'; const an = this.character.animator;
    an.play('death', { fade: .1, restart: true }); this.clock.start('death', an.meta('death')); this.g.w.events.emit('player:death', {});
  }
}
