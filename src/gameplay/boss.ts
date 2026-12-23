/**
 * Oswald. Between attacks he walks the player down: straight at him while there is distance, slowly round him when he is in reach, and never
 * lets him out of his sight. When the pause is over he picks an attack by distance, chance and what he did last, closes in if the player is out
 * of its reach, and commits. What he may still correct during an attack is written in the clip (track_on / track_off).
 * Whoever strikes him again and again gets his answer at once. At half life he finishes what he is doing, roars, and from then on he hardly pauses.
 */
import * as THREE from 'three/webgpu';
import { CFG } from '../core/config';
import { angleTo, approach, approachAngle, clamp, flatDistance, lerp, ramp, yawOf } from '../core/math';
import type { AttackKind, ClipEvent, Frame, IBoss, ICharacter, Projectile, Segment, Targetable } from '../core/types';
import type { Game } from './context';
import { ClipClock, Strike, eventTime, measureClips, travel, type ClipShape, type StrikeShape } from './clips';

const B = CFG.boss;
/** m between the two when their bodies touch */
const TOUCH = CFG.player.radius + B.radius;
export type BossState = 'dormant' | 'rise' | 'pressure' | 'attack' | 'stagger' | 'roar' | 'dead';
export type AttackName = 'mace_light' | 'mace_heavy' | 'circlet';
export const ATTACKS: AttackName[] = ['mace_light', 'mace_heavy', 'circlet'];

const v1 = new THREE.Vector3(), v2 = new THREE.Vector3(), seg: Segment = { base: new THREE.Vector3(), tip: new THREE.Vector3() };
/** a line of the choice table: between two distances */
const between = (c: { d: readonly [number, number]; w: readonly [number, number] }, d: number) => lerp(c.w[0], c.w[1], ramp(d, c.d[0], c.d[1]));

export class Boss implements IBoss {
  readonly maxHp = B.maxHp; hp: number = B.maxHp; state: BossState = 'dormant'; phase: 1 | 2 = 1;
  yaw = Math.PI; readonly vel = new THREE.Vector3();
  readonly strike = new Strike();
  readonly targets: Targetable[];
  /** reach and lunge of his attacks, and how far he reels and falls, measured from the clips */
  readonly shapes: Record<string, ClipShape>;
  /** for tests: stands still and does nothing of his own will */
  private hold = false;
  /** history of chosen attacks, newest last */
  readonly history: AttackName[] = [];
  attack: AttackName | null = null;
  /** how often the running attack has fixed its aim. 0 = he still raises the mace for the first blow */
  locks = 0;
  gaze = 0;

  private readonly clock = new ClipClock();
  private tracking = false; private trailOn = false; private dragging = false; private kind: AttackKind = 'mace_down';
  private free = false; private speed = 1;
  private held: Projectile | null = null; private readonly handPos = new THREE.Vector3();
  // pressure
  private wait = 1; private plan: AttackName | null = null; private planAge = 0; private fromAfar = false; private side = 1; private sideTime = 0; private farTime = 0; private behind = 0;
  /** what he had to take since he last raised the mace, in blows of 100 % */
  private provoked = 0;
  /** half of his life is gone, the roar is still to come */
  private turning = false;
  /** the dragging step: metres still to go besides the root motion, metres done, still allowed to correct its length */
  private lungeLeft = 0; private stepped = 0;
  /** m/s he steps back to make room for his mace */
  private retreat = 0;
  /** clip time of the last blow or throw of the running attack, and of the latest one that is over */
  private lastBlow = 0; private struck = 0;
  /** seconds of wall time since his death */
  private gone = 0;
  private readonly landed: ClipEvent[] = [];

  constructor(private g: Game, readonly character: ICharacter) {
    this.shapes = measureClips(character, [...ATTACKS, 'stagger', 'death'], 1.75, c => c === 'mace_heavy' ? 'mace_slam' : 'mace_down');
    const point = (id: string, label: string, bone: string, up: number): Targetable => { const self = this; return { id, label, get alive() { return self.alive; }, position: o => { character.worldPos(bone, o); o.y += up; return o; } }; };
    this.targets = [point('chest', 'Chest', 'spine_03', .1), point('head', 'Helm', 'head', .2), point('hips', 'Hips', 'pelvis', 0)];
    character.animator.onEvent(e => {
      if (e.n !== 'step_l' && e.n !== 'step_r') return;
      const p = character.worldPos(e.n === 'step_l' ? 'foot_l' : 'foot_r', new THREE.Vector3()); p.y = 0; g.w.events.emit('boss:step', { point: p });
    });
  }

  get pos() { return this.character.root.position; }
  get alive() { return this.state !== 'dead'; }
  /** cannot be wounded before the fight */
  get vulnerable() { return this.state !== 'dormant' && this.state !== 'rise'; }
  /** something one can bump into: until he has burnt away */
  get solid() { return this.alive || this.gone < CFG.ending.victory.burnt; }
  get combat() { return { clip: this.clock.clip, t: this.clock.t, attack: this.attack, tracking: this.tracking, plan: this.plan, wait: this.wait, speed: this.speed, provoked: this.provoked, striking: this.strike.open ? this.strike.kind : null }; }
  chest(out: THREE.Vector3) { return this.character.worldPos('spine_03', out); }
  /** seconds until he thinks about the next attack */
  pause(seconds: number) { this.wait = seconds; this.plan = null; }
  private get toPlayer() { return yawOf(this.g.player.pos.x - this.pos.x, this.g.player.pos.z - this.pos.z); }
  private get distance() { return flatDistance(this.pos, this.g.player.pos); }

  reset(x: number, z: number, yaw: number) {
    this.hp = B.maxHp; this.phase = 1; this.vel.set(0, 0, 0); this.clock.stop(); this.strike.cancel(); this.attack = this.plan = null; this.history.length = 0;
    this.tracking = this.trailOn = this.dragging = this.free = this.turning = false; this.held = null; this.wait = .6; this.farTime = this.behind = this.provoked = this.gone = 0; this.speed = 1; this.lungeLeft = this.retreat = this.gaze = 0;
    this.character.rootMotionScale = 1; this.character.animator.timeScale = 1; this.character.animator.stopUpper(0);
    this.place(x, z, yaw); this.sleep();
  }
  place(x: number, z: number, yaw = this.yaw) { this.pos.set(x, 0, z); this.yaw = yaw; this.character.root.rotation.y = yaw; this.vel.set(0, 0, 0); this.character.reset?.(); }

  /* --------------------------------------------------------------- for tests */

  /** he stands still and does nothing until it is taken back */
  freeze(on: boolean) { this.hold = on; if (on && (this.state === 'attack' || this.state === 'roar')) this.settle(); this.vel.set(0, 0, 0); this.plan = null; }
  /** begins an attack now, whatever the distance and whatever he is doing */
  strikeNow(a: AttackName): boolean {
    if (this.state === 'dead' || this.state === 'dormant') return false;
    if (this.state !== 'pressure') this.settle();
    this.plan = null; this.begin(a); return true;
  }
  /** forgets what he did and wanted before: from here on only the random numbers decide */
  forget() { this.history.length = 0; this.plan = null; this.sideTime = this.farTime = this.behind = this.planAge = this.provoked = 0; this.side = 1; }
  restore(hp: number) { this.hp = hp; if (hp > B.maxHp * B.rage.at) { this.phase = 1; this.turning = false; } }

  /* ------------------------------------------------------------- the entrance */

  sleep() { this.state = 'dormant'; this.character.animator.play('kneel', { fade: 0, restart: true }); this.clock.stop(); }
  /** from kneeling to his full height. `from` skips the first part of the clip. Returns the seconds it takes. */
  rise(from = 0): number {
    const an = this.character.animator, m = an.meta('rise'), at = m.duration * from; this.state = 'rise';
    an.play('rise', { fade: from > 0 ? .5 : .3, startAt: at, restart: true }); this.clock.start('rise', m, 1, at); this.free = false;
    this.g.w.events.emit('boss:rise', {}); return m.duration - at;
  }
  /** stands ready at once */
  wake() { if (this.state === 'dormant' || this.state === 'rise') { this.state = 'pressure'; this.clock.stop(); this.character.animator.toLocomotion(.3); } }

  /* ------------------------------------------------------------------- steps */

  update(f: Frame) { this.step(f); this.pose(f); }

  step(f: Frame) {
    if (this.state === 'dead') this.gone += f.realDt;
    const dt = f.dt; if (dt <= 0) return; const over = this.free || this.clock.done;
    switch (this.state) {
      case 'rise': if (over) { this.state = 'pressure'; this.clock.stop(); this.character.animator.toLocomotion(.35); } break;
      case 'pressure': if (this.hold) this.vel.set(0, 0, 0); else if (this.turning && this.g.player.alive) this.roar(); else this.press(dt); break;
      case 'attack': if (over || this.hasEnough()) this.attackOver(); break;
      case 'stagger': if (over) { this.settle(); this.wait = this.pace() * B.pace.opened; } break;
      case 'roar': if (over) { this.settle(); if (!this.g.passive && this.g.player.alive) this.begin('mace_heavy'); } break;
    }
    this.clock.advance(dt, this.onClip);
    if (this.state === 'attack') this.steer(dt);
    if (this.state === 'dead' && this.clock.t >= B.fall.time) this.character.rootMotionScale = 1;
    if (this.state === 'roar' && this.tracking) this.yaw = approachAngle(this.yaw, this.toPlayer, B.rage.face * dt);
    if (this.state !== 'pressure') this.vel.multiplyScalar(Math.exp(-9 * dt));
    this.move(dt);
  }

  pose(f: Frame) {
    const ch = this.character, s = Math.sin(this.yaw), c = Math.cos(this.yaw);
    ch.root.rotation.y = this.yaw;
    ch.animator.setLocomotion(-this.vel.x * c + this.vel.z * s, this.vel.x * s + this.vel.z * c);
    // his eyes stay on the player except while he strikes or reels
    const watch = this.state === 'pressure' || this.state === 'rise' || (this.state === 'attack' && (this.tracking || !this.strike.open));
    if (this.state === 'dormant' && this.gaze > 0) ch.lookAt(this.g.w.camera.position, this.gaze);
    else ch.lookAt(watch && this.g.player.alive ? this.g.player.chest(v1) : null, this.state === 'attack' ? .7 : 1);
    ch.update(f);
    if (this.held) { this.palm(this.handPos); this.held.pos.copy(this.handPos); }
    // the mace is where it is drawn only now
    for (const e of this.landed) {
      this.maceOnFloor(v1); const kind = (e.data?.k as AttackKind | undefined) ?? this.kind;
      if (e.n === 'impact') { ch.showNow?.(); this.g.player.character.showNow?.(); this.g.w.events.emit('boss:impact', { point: v1.clone(), kind, power: kind === 'mace_slam' ? 2 : 1 }); }
      else this.g.combat.shockwave(v1, this.strike.serial);
    }
    this.landed.length = 0;
  }

  private move(dt: number) {
    v1.copy(this.pos); const s = Math.sin(this.yaw), c = Math.cos(this.yaw);
    this.pos.addScaledVector(this.vel, dt).add(v2.copy(this.character.rootMotion).setY(0));
    let more = -this.retreat * dt; if (this.lungeLeft > 0) { const l = Math.min(this.lungeLeft, B.lunge.speed * dt); this.lungeLeft -= l; more += l; }
    this.pos.x += s * more; this.pos.z += c * more;
    this.pos.y = 0; if (this.state === 'attack' && this.locks > 0) this.stepped += Math.max(0, (this.pos.x - v1.x) * s + (this.pos.z - v1.z) * c);
    if (this.g.w.arena.collide(this.pos, B.radius) && this.state === 'pressure') { v2.subVectors(this.pos, v1).divideScalar(dt); if (v2.length() < this.vel.length()) this.vel.lerp(v2.setY(0), .5); }
  }

  /* ---------------------------------------------------------------- pressure */

  private get rage() { return this.phase === 2; }
  /** he turns faster after somebody at his back */
  private whirl(away: number) { return lerp(1, B.whirl.by, ramp(away, B.whirl.from, B.whirl.full)); }
  private pace() { const p = this.g.rng.range(B.pace.min, B.pace.max); return this.rage ? p * B.rage.pace : p; }

  private press(dt: number) {
    const p = this.g.player, d = this.distance, off = angleTo(this.yaw, this.toPlayer), away = Math.abs(off), rage = this.rage, k = rage ? B.rage.speed : 1, H = B.hurry;
    if (!p.alive) { this.vel.multiplyScalar(Math.exp(-4 * dt)); this.yaw = approachAngle(this.yaw, this.toPlayer, .8 * dt); return; }

    // somebody runs round him to stay at his back
    this.behind = away > B.flank.angle && d < B.flank.within ? this.behind + dt : 0; const flanked = this.behind > B.flank.after;

    if (this.g.w.flow === 'fight') this.wait -= dt * Math.max(p.state === 'drink' ? H.drink : 1, flanked ? H.behind : 1, d < H.near ? H.close : 1);
    if (this.provoked >= B.greed.blows) this.wait = Math.min(this.wait, B.greed.wait);
    this.farTime = d > B.choice.far ? this.farTime + dt : 0;
    if (!this.g.passive && !this.plan && this.wait <= 0) this.intend(this.choose(d), d);
    if (this.plan) {
      this.planAge += dt;
      // cannot get at him with that one: then with something that reaches him
      if (this.planAge > B.reachFor.after && !this.fromAfar) this.intend(this.plan === 'mace_heavy' || this.g.rng.chance(B.reachFor.circlet) ? 'circlet' : 'mace_heavy', 99);
      // no use waiting until he has turned: the last blow of the light sequence goes all the way round
      if (flanked && this.plan !== 'mace_light') this.intend('mace_light', d);
      const near = d <= this.startRange(this.plan), faced = away < B.aim.angle + Math.max(0, this.planAge - B.aim.patience) * B.aim.slack;
      if (near && (flanked || faced)) { this.begin(this.plan); return; }
    }

    // turn: the body follows the player all the time, a player behind his back makes him whirl round
    this.yaw = approachAngle(this.yaw, this.toPlayer, B.turnRate * (rage ? B.rage.turn : 1) * lerp(.55, 1, ramp(away, .1, .9)) * this.whirl(away) * dt);

    // walk
    const D = B.drift, W = B.hunt, hunting = this.plan !== null || d > B.preferredRange + D.edge[1];
    let fwd = 0, side = 0;
    if (hunting) {
      // to where the player will be
      const pace = lerp(B.walkSpeed, B.approachSpeed, ramp(d, B.approachFrom[0], B.approachFrom[1])) * k * ramp(Math.cos(off), .1, .8), ahead = clamp((d - W.beyond) * W.lead, 0, W.most);
      const cut = clamp(angleTo(this.yaw, yawOf(p.pos.x + p.vel.x * ahead - this.pos.x, p.pos.z + p.vel.z * ahead - this.pos.z)), -W.cut, W.cut) * ramp(Math.cos(off), .1, .8);
      fwd = pace * Math.cos(cut); side = -pace * Math.sin(cut);
    }
    else {
      // round the player, leaning on him
      if ((this.sideTime -= dt) <= 0) { this.side = this.g.rng.chance(D.straight) ? 0 : this.g.rng.sign(); this.sideTime = this.g.rng.range(D.change[0], D.change[1]); }
      side = this.side * D.speed * k; fwd = d > B.preferredRange + D.edge[0] ? D.on * k : d < D.tooNear ? D.off : D.lean;
    }
    const s = Math.sin(this.yaw), c = Math.cos(this.yaw);
    v1.set(s * fwd - c * side, 0, c * fwd + s * side); v2.subVectors(v1, this.vel); const l = v2.length(), step = B.accel * dt;
    if (l > step) this.vel.addScaledVector(v2, step / l); else this.vel.copy(v1);
  }

  private intend(a: AttackName, d: number) { this.plan = a; this.planAge = 0; this.fromAfar = d > B.reachFor.afar && a !== 'mace_light'; }

  /** how far away the player may be when an attack begins, so that it can still land */
  startRange(a: AttackName): number {
    // the wave of the slam reaches much further than the mace
    if (a === 'circlet' || (a === 'mace_heavy' && this.fromAfar)) return 99;
    const s = this.shapes[a].strikes[0], S = B.startSlack;
    // what he covers while he winds up counts half, most players step back. The light sequence may begin early: its second blow comes with a step
    return Math.max(S.least, s.reach + travel(this.shapes[a], 0, s.contact) * S.run + S[a]);
  }

  weights(d: number): Record<AttackName, number> {
    const C = B.choice, w: Record<AttackName, number> = { mace_light: between(C.mace_light, d), mace_heavy: between(C.mace_heavy, d) * between(C.crowded, d), circlet: between(C.circlet, d) };
    // the same thing twice in a row is rare, three times does not happen
    const h = this.history, last = h[h.length - 1], twice = last !== undefined && h[h.length - 2] === last;
    if (last) w[last] *= twice ? 0 : C.twice;
    if (this.farTime > C.after && !twice) w.circlet += C.fleeing;        // somebody runs away
    return w;
  }
  private choose(d: number): AttackName {
    const w = this.weights(d); let r = this.g.rng.next() * (w.mace_light + w.mace_heavy + w.circlet);
    for (const a of ATTACKS) if ((r -= w[a]) <= 0) return a;
    return 'mace_light';
  }

  /* ----------------------------------------------------------------- attacks */

  private begin(a: AttackName) {
    const an = this.character.animator, m = an.meta(a); this.state = 'attack'; this.attack = a; this.plan = null; this.free = this.tracking = false; this.locks = this.lungeLeft = this.stepped = this.retreat = this.provoked = this.struck = 0;
    this.speed = this.rage ? B.rage.attackSpeed : 1; this.character.rootMotionScale = 1;
    an.play(a, { fade: .28, restart: true, speed: this.speed }); this.clock.start(a, m, this.speed);
    this.history.push(a); if (this.history.length > 200) this.history.shift();
    this.kind = a === 'mace_heavy' ? 'mace_slam' : 'mace_down'; this.lastBlow = m.duration; for (const e of m.events) if (e.n === 'hit_off' || e.n === 'shoot') this.lastBlow = e.t;
    this.g.w.events.emit('boss:telegraph', { attack: a });
  }

  /** Turning and stepping while the clip still allows it, so that the head of the mace comes down on the player: not behind him, not in front of him */
  private steer(dt: number) {
    const shape = this.shapes[this.attack!], p = this.g.player, t = this.clock.t, turn = this.rage ? B.rage.turn : 1; if (!p.alive) { this.retreat = 0; return; }
    let next: StrikeShape | null = null; for (const s of shape.strikes) if (s.on > t) { next = s; break; }
    if (this.strike.open) { if (this.strike.kind === 'mace_circle') for (const s of shape.strikes) if (s.on <= t && s.off >= t) this.yaw += Math.sign(s.round) * B.circle.spin * dt; }
    else if (next?.kind === 'mace_circle') this.yaw = approachAngle(this.yaw, this.toPlayer, B.circle.track * turn * dt);
    // too near for his mace: he makes room as long as he raises it
    const above = next?.kind === 'mace_down' || next?.kind === 'mace_slam', land = next ? (above ? next.land : next.reach) - (B.land[next.kind] ?? 0) : 0;
    const short = this.tracking && this.locks === 0 && next ? land + Math.max(0, travel(shape, t, next.contact)) * B.makeRoom.step - this.distance : 0;
    this.retreat = approach(this.retreat, short > 0 ? Math.min(B.makeRoom.speed, short * 6) : 0, B.makeRoom.accel * dt);
    if (!this.tracking || !next) return;
    // From above he strikes where the player is, so a step aside is an answer. The stroke that goes across is aimed at where he will be: walking on does not help, changing the direction does
    // `want` = the way he still has to come. A step back does not end at once, he drifts on while it dies out
    const ahead = above ? 0 : (next.contact - t) / this.speed, want = this.distance + this.retreat * this.retreat / (2 * B.makeRoom.accel) - land;
    const off = angleTo(this.yaw, yawOf(p.pos.x + p.vel.x * ahead - this.pos.x, p.pos.z + p.vel.z * ahead - this.pos.z) - next.bearing), away = Math.abs(off);
    this.yaw = approachAngle(this.yaw, this.yaw + off, (above ? B.trackRate : B.chaseRate) * turn * lerp(.5, 1, ramp(away, .05, .5)) * this.whirl(away) * dt);
    // the next strike decides how far he has to come: stretch or shorten the root motion that is left until then
    const left = travel(shape, t, next.contact);
    if (this.attack === 'mace_light' && this.locks > 0) {
      const need = Math.max(0, clamp(want, Math.min(B.lunge.min - this.stepped, this.distance - TOUCH), B.lunge.max - this.stepped));
      this.character.rootMotionScale = left > .12 ? clamp(need / left, .1, 2.4) : 1;
      this.lungeLeft = Math.max(0, need - left * this.character.rootMotionScale);  // clips without enough travel get the rest from here
    } else if (left > .12) this.character.rootMotionScale = clamp(want, 0, left + B.reachOut) / left;
  }

  /** He does not wait for the end of the clip when its blows are over and the player has struck him again and again. And he does not go on beating a dead man */
  private hasEnough(): boolean {
    const t = this.clock.t; if (this.strike.open) return false;
    if (this.g.player.alive) return this.provoked >= B.greed.blows && t > this.lastBlow + B.greed.rest[this.attack!];
    if (t > this.lastBlow || t < this.struck + B.mercy.after) return false;
    for (const s of this.shapes[this.attack!].strikes) if (s.on > t && s.on < t + B.mercy.falling) return false;
    return true;
  }
  private attackOver() {
    this.settle();
    this.wait = this.pace();
    if (this.rage && this.g.rng.chance(B.rage.chain)) this.wait = B.pace.again;   // no breath: straight into the next one
  }
  private settle() {
    this.quiet(); this.state = 'pressure'; this.attack = null; this.clock.stop(); this.character.rootMotionScale = 1; this.lungeLeft = this.retreat = this.sideTime = 0;
    this.character.animator.toLocomotion(.4);
  }

  /** Half of his life is gone: he turns on the player and roars. Nothing stops him, but he can be wounded. The slam follows */
  private roar() {
    const an = this.character.animator, own = an.has('roar'), clip = own ? 'roar' : 'rise', m = an.meta(clip), at = own ? 0 : m.duration * .62;
    this.quiet(); this.turning = false; this.tracking = true; this.phase = 2; this.state = 'roar'; this.attack = this.plan = null; this.speed = 1; this.lungeLeft = this.retreat = 0;
    an.play(clip, { fade: .35, startAt: at, restart: true }); this.clock.start(clip, m, 1, at);
    this.g.w.events.emit('boss:phase', { phase: 2 });
  }

  /** ends everything an attack may have switched on */
  private quiet() {
    this.trail(false); this.drag(false); this.strike.cancel(); this.tracking = this.free = false;
    if (this.held) { this.g.combat.burst(this.held, 'timeout'); this.held = null; }
  }
  private trail(on: boolean) { if (on !== this.trailOn) { this.trailOn = on; this.g.w.events.emit('boss:trail', { on, kind: this.kind }); } }
  private drag(on: boolean) { if (on !== this.dragging) { this.dragging = on; this.g.w.events.emit('boss:drag', { on }); } }

  private onClip = (e: ClipEvent, frac: number) => {
    const ev = this.g.w.events, k = e.data?.k as AttackKind | undefined;
    switch (e.n) {
      case 'track_on': this.tracking = true; this.stepped = 0; break;
      case 'track_off': this.tracking = false; this.locks++; break;
      case 'whoosh': if (this.state !== 'roar') ev.emit('boss:whoosh', { kind: this.nextKind() }); break;   // in the roar it is his breath, no weapon
      case 'trail_on': this.kind = this.nextKind(); this.trail(true); break;
      case 'trail_off': this.trail(false); break;
      case 'hit_on': this.kind = k ?? this.kind; this.strike.begin(this.kind, frac); break;
      case 'hit_off': this.strike.end(frac); this.struck = e.t; break;
      case 'drag_on': this.drag(true); break;
      case 'drag_off': this.drag(false); break;
      case 'impact': if (this.state === 'roar') this.tracking = false; this.landed.push(e); break;
      case 'shockwave': this.landed.push(e); break;
      case 'conjure': if (this.held) this.g.combat.burst(this.held, 'timeout'); this.palm(v1); this.held = this.g.combat.conjure(v1); break;
      case 'shoot': { const i = Number(e.data?.i ?? 0), p = this.held; this.held = null; this.struck = e.t; if (p) this.g.combat.shoot(p, i % 3 === 0 ? -1 : i % 3 === 1 ? 1 : 0); break; }
      case 'cancel': this.free = true; break;
      case 'kneel': case 'thud': case 'land': { const point = this.character.worldPos('pelvis', new THREE.Vector3()); point.y = 0; ev.emit('thud', { who: 'boss', kind: e.n, point }); break; }
    }
  };
  /** kind of the strike a sound or trail belongs to: the one that is running or comes next in the clip */
  private nextKind(): AttackKind {
    const m = this.clock.meta; if (!m) return this.kind;
    let k = this.kind as string; for (const e of m.events) if (e.n === 'hit_on') { k = String(e.data?.k ?? k); if (e.t >= this.clock.t - .02) break; }
    return k as AttackKind;
  }
  private maceOnFloor(out: THREE.Vector3) { this.character.weapon(seg); return out.copy(seg.tip).setY(0); }
  /** middle of the open left hand */
  private palm(out: THREE.Vector3) { this.character.worldPos('hand_l', out); this.character.worldPos('middle_01_l', v2); return out.lerp(v2, 1.6); }

  /* --------------------------------------------------------------- being hit */

  /** returns true when that was the last blow. He does not stop for a scratch: the body only jolts. */
  suffer(damage: number, dir: THREE.Vector3, strength: number): boolean {
    this.hp = Math.max(0, this.hp - damage); this.provoked += damage / 100; this.character.animator.flinch(dir, strength);
    if (this.phase === 1 && this.hp <= B.maxHp * B.rage.at) this.turning = true;
    return this.hp <= 0;
  }

  /** his mace was turned aside: the sequence breaks and he stands open */
  parried(point: THREE.Vector3) {
    if (!this.alive) return;
    this.quiet(); this.landed.length = 0; const an = this.character.animator, m = an.meta('stagger');
    const speed = clamp(eventTime(m, 'cancel', .9) / B.parryStagger, .7, 1.4);
    // The blow ends where the shield met it: the old clip stands still while it fades, or the mace would finish its way through the knight. And it comes back up his arms
    if (an.clip && !an.clipDone) an.play(an.clip, { speed: 0 });
    an.play('stagger', { fade: .18, restart: true, speed }); this.clock.start('stagger', m, speed);
    v1.subVectors(this.pos, point).setY(0); if (v1.lengthSq() > 1e-6) an.flinch(v1.normalize(), 1);
    // thrown back, but not out of the reach of the answer
    const back = -travel(this.shapes.stagger, 0, B.reel.time);
    this.state = 'stagger'; this.attack = this.plan = null; this.character.rootMotionScale = back > B.reel.far ? B.reel.far / back : 1; this.lungeLeft = this.retreat = 0; this.vel.set(0, 0, 0);
    this.g.w.events.emit('boss:stagger', { point: point.clone() });
  }

  die() {
    if (this.state === 'dead') return;
    this.quiet(); this.hp = 0; this.state = 'dead'; this.attack = this.plan = null; this.turning = false; this.vel.set(0, 0, 0); this.lungeLeft = this.retreat = this.gone = 0;
    // he falls on his face, towards the knight: the last blow drives him so far back that there is room for all of him
    const D = B.fall, shape = this.shapes.death, back = -travel(shape, 0, D.time), end = travel(shape, 0, shape.duration) + shape.head;
    this.character.rootMotionScale = back > .1 ? clamp(1 + (end + D.gap - this.distance) / back, 1, D.most) : 1;
    this.character.animator.play('death', { fade: .15, restart: true }); this.clock.start('death', this.character.animator.meta('death'));
    this.g.combat.burstAll(); this.g.w.events.emit('boss:death', {});
  }
}
