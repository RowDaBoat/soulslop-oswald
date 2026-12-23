/**
 * Who hits whom, and what comes of it.
 *
 * Weapons are the real segments of the rig, swept from the last step to this one along an arc and tested against capsules on the bones.
 * One swing hits a target once. Guarding works only within the frontal arc: a raised shield takes 75 %, an open parry everything, a parry
 * that came too early or too late still takes 25 %.
 */
import * as THREE from 'three/webgpu';
import { CFG, DMG } from '../core/config';
import { clamp, closestSegments, flatDistance, ramp } from '../core/math';
import type { AttackKind, Frame, HitInfo, HitOutcome, ICharacter, ICombat, Projectile, Segment, ShockwaveState } from '../core/types';
import type { Game } from './context';
import { CUT, travel, type ClipShape, type Strike } from './clips';

const V = () => new THREE.Vector3();
const UP = new THREE.Vector3(0, 1, 0);

export interface Capsule { a: THREE.Vector3; b: THREE.Vector3; r: number }

/** capsules between joints: [from bone, to bone, radius at human scale, extension beyond the second joint in metres] */
type CapsuleDef = [string, string, number, number?];
const KNIGHT_BODY: CapsuleDef[] = [['pelvis', 'neck_01', .27], ['neck_01', 'head', .17, .16], ['thigh_l', 'foot_l', .13], ['thigh_r', 'foot_r', .13]];
const OSWALD_BODY: CapsuleDef[] = [['pelvis', 'neck_01', .29], ['neck_01', 'head', .18, .16], ['thigh_l', 'foot_l', .15], ['thigh_r', 'foot_r', .15], ['upperarm_l', 'lowerarm_l', .12], ['upperarm_r', 'lowerarm_r', .12]];

export class Body {
  readonly capsules: Capsule[];
  constructor(private ch: ICharacter, private defs: CapsuleDef[]) { this.capsules = defs.map(d => ({ a: V(), b: V(), r: d[2] * ch.scale })); }
  update() {
    for (let i = 0; i < this.defs.length; i++) {
      const d = this.defs[i], c = this.capsules[i];
      this.ch.worldPos(d[0], c.a); this.ch.worldPos(d[1], c.b);
      if (d[3]) { const l = c.a.distanceTo(c.b); if (l > 1e-4) c.b.addScaledVector(t1.copy(c.b).sub(c.a), d[3] * this.ch.scale / l); }
    }
  }
}

const t1 = V(), t2 = V(), t3 = V(), t4 = V(), sa = V(), sb = V(), c1 = V(), c2 = V(), d0 = V(), d1 = V();

/** result of the last successful sweep */
const contact = { point: V(), dir: V() };

/** where the weapon was one step ago */
class Trace {
  readonly prev: Segment = { base: V(), tip: V() }; readonly cur: Segment = { base: V(), tip: V() }; private fresh = true;
  sample(ch: ICharacter) {
    this.prev.base.copy(this.cur.base); this.prev.tip.copy(this.cur.tip); ch.weapon(this.cur);
    if (this.fresh) { this.prev.base.copy(this.cur.base); this.prev.tip.copy(this.cur.tip); this.fresh = false; }
  }
  reset() { this.fresh = true; }
  /** weapon at u (0 = last step, 1 = now): the grip moves straight, the blade turns */
  at(u: number, base: THREE.Vector3, tip: THREE.Vector3) {
    base.lerpVectors(this.prev.base, this.cur.base, u);
    d0.subVectors(this.prev.tip, this.prev.base); d1.subVectors(this.cur.tip, this.cur.base);
    const l0 = d0.length(), l1 = d1.length(); tip.lerpVectors(d0, d1, u);
    const l = tip.length(); if (l > 1e-5) tip.multiplyScalar((l0 + (l1 - l0) * u) / l);
    tip.add(base);
  }
}

export interface Guard { state: 'none' | 'block' | 'parry' | 'parry_late'; /** the shield as a capsule, larger while a parry is open */ shield: Capsule | null }

const MAX_CIRCLETS = 8, MAX_WAVES = 3;
/** how finely missing() feels its way forward, m. Thinner than the thinnest limb */
const FEEL = .1;

export class Combat implements ICombat {
  readonly projectiles: Projectile[] = []; readonly shockwaves: ShockwaveState[] = [];
  readonly playerBody: Body; readonly bossBody: Body;
  private sword = new Trace(); private mace = new Trace();
  private nextId = 1;
  /** slam serial whose direct hit already reached the player: its shockwave spares him */
  private spared = -1; private waveOwner = new Map<number, number>(); private waveHit = new Set<number>();
  /** serial of a blow from above whose haft lies on the knight already. It strikes when the head has come down */
  private falling = -1;

  constructor(private g: Game) {
    this.playerBody = new Body(g.player.character, KNIGHT_BODY); this.bossBody = new Body(g.boss.character, OSWALD_BODY);
    for (let i = 0; i < MAX_CIRCLETS; i++) this.projectiles.push({ id: 0, alive: false, phase: 'burst', age: 0, pos: V(), vel: V(), radius: CFG.boss.circlet.radius, reflected: false });
    for (let i = 0; i < MAX_WAVES; i++) this.shockwaves.push({ id: 0, alive: false, center: V(), radius: 0, maxRadius: 0, age: 0 });
  }

  reset() {
    for (const p of this.projectiles) p.alive = false;
    for (const s of this.shockwaves) s.alive = false;
    this.sword.reset(); this.mace.reset(); this.waveOwner.clear(); this.waveHit.clear(); this.spared = this.falling = -1;
  }

  /** somebody was teleported: a weapon does not sweep the way in between */
  forget() { this.sword.reset(); this.mace.reset(); }

  update(f: Frame) {
    const { player, boss } = this.g;
    this.playerBody.update(); this.bossBody.update();
    this.sword.sample(player.character); this.mace.sample(boss.character);
    if (f.dt > 0) {
      this.swordVsBoss(); player.strike.flush();
      this.maceVsPlayer(); boss.strike.flush();
      this.updateCirclets(f.dt); this.updateWaves(f.dt);
    }
  }

  /* ----------------------------------------------------------------- sweep */

  /** deepest contact found so far at one position of the weapon */
  private depth = Infinity; private readonly onBody = V(); private readonly onWeapon = V();
  /** The weapon sa-sb against one capsule: its whole length with the radius of blade or haft, the end again with the radius of the head. */
  private touch(c: Capsule, radius: number, tipRadius: number): boolean {
    let d = Math.sqrt(closestSegments(sa, sb, c.a, c.b, c1, c2)) - radius - c.r; t1.copy(c1); t2.copy(c2);
    if (tipRadius > radius) { const e = Math.sqrt(closestSegments(sb, sb, c.a, c.b, c1, c2)) - tipRadius - c.r; if (e < d) { d = e; t1.copy(c1); t2.copy(c2); } }
    if (d > 0 || d >= this.depth) return false;
    this.depth = d; this.onWeapon.copy(t1);
    this.onBody.subVectors(t1, t2); const l = this.onBody.length(); if (l > 1e-4) this.onBody.multiplyScalar(Math.min(c.r, l) / l); this.onBody.add(t2);
    return true;
  }

  /**
   * First contact of a swept weapon with a set of capsules. `radius` is the thickness of blade or haft, `tipRadius` of the head.
   * Fills `contact`.
   */
  private sweep(tr: Trace, from: number, to: number, radius: number, tipRadius: number, caps: Capsule[], shield: Capsule | null): boolean {
    const move = Math.max(tr.prev.tip.distanceTo(tr.cur.tip), tr.prev.base.distanceTo(tr.cur.base)) * Math.max(to - from, 0);
    const n = clamp(Math.ceil(move / .1), 1, 24);
    for (let i = 0; i <= n; i++) {
      const u = from + (to - from) * i / n; tr.at(u, sa, sb);
      this.depth = Infinity; let hit = shield !== null && this.touch(shield, radius, tipRadius);
      if (!hit) for (const c of caps) if (this.touch(c, radius, tipRadius)) hit = true;   // the shield is in front: what meets it does not reach the body in the same instant
      if (!hit) continue;
      contact.point.copy(this.onBody);
      // speed of the point of the weapon that touched
      const L = sa.distanceTo(sb), k = L > 1e-4 ? clamp(sa.distanceTo(this.onWeapon) / L, 0, 1) : 1;
      tr.at(Math.max(0, u - .5), sa, sb); t2.lerpVectors(sa, sb, k); tr.at(Math.min(1, u + .5), sa, sb); t4.lerpVectors(sa, sb, k);
      contact.dir.subVectors(t4, t2);
      return true;
    }
    return false;
  }

  /**
   * How many metres farther ahead he has to be for this swing to go into Oswald: 0 if it does so from here, Infinity if `most` is not enough.
   * The blade is where the clip has it in every picture of the strike, Oswald where he is now.
   * @param t clip time the swing has reached @param roll metres he still covers by himself besides the clip
   */
  missing(shape: ClipShape, t: number, from: THREE.Vector3, yaw: number, roll: number, most: number): number {
    for (let m = 0; ; m += FEEL) {
      if (this.bites(shape, t, from, yaw, roll + m)) {
        if (m === 0) return 0; let lo = m - FEEL, hi = m;
        for (let i = 0; i < 4; i++) { const mid = (lo + hi) / 2; if (this.bites(shape, t, from, yaw, roll + mid)) hi = mid; else lo = mid; }
        return hi;
      }
      if (m >= most) return Infinity;
    }
  }
  private bites(shape: ClipShape, t: number, from: THREE.Vector3, yaw: number, ahead: number): boolean {
    const cut = shape.strikes[0].cut, bite = CFG.player.lunge.bite, s = Math.sin(yaw), c = Math.cos(yaw);
    for (let i = 0; i < cut.length; i += CUT) {
      const f = ahead + travel(shape, t, cut[i]), bz = cut[i + 3] + f, tz = cut[i + 6] + f;
      sa.set(from.x + cut[i + 1] * c + bz * s, cut[i + 2], from.z + bz * c - cut[i + 1] * s); sb.set(from.x + cut[i + 4] * c + tz * s, cut[i + 5], from.z + tz * c - cut[i + 4] * s);
      for (const q of this.bossBody.capsules) { const r = Math.max(.02, q.r - bite); if (closestSegments(sa, sb, q.a, q.b, c1, c2) < r * r) return true; }
    }
    return false;
  }

  /** the picture of a contact belongs to this very moment, also in the look that holds its poses for a while */
  private show() { this.g.player.character.showNow?.(); this.g.boss.character.showNow?.(); }

  private emitHit(target: HitInfo['target'], kind: AttackKind, outcome: HitOutcome, damage: number, lethal: boolean, point: THREE.Vector3, dir: THREE.Vector3) {
    this.g.w.events.emit('hit', { target, kind, outcome, damage, lethal, point: point.clone(), dir: dir.clone() });
  }

  /* ---------------------------------------------------------------- weapons */

  private swordVsBoss() {
    const { player, boss } = this.g, s = player.strike as Strike<'light' | 'heavy'>;
    if (!s.open || s.hit || !boss.alive || !boss.vulnerable) return;
    if (!this.sweep(this.sword, s.from, s.to, .11, .11, this.bossBody.capsules, null)) return;
    s.hit = true;
    if (contact.dir.lengthSq() < 1e-6) contact.dir.subVectors(boss.pos, player.pos);
    contact.dir.normalize();
    const blow = CFG.player[s.kind], lethal = boss.suffer(blow.damage, contact.dir, blow.jolt);
    this.g.loop.hitStop(blow.stop); this.show();
    this.emitHit('boss', s.kind, 'hit', blow.damage, lethal, contact.point, contact.dir);
    if (lethal) boss.die();
  }

  private maceVsPlayer() {
    const { player, boss } = this.g, s = boss.strike, B = CFG.boss;
    if (!s.open || s.hit || !player.alive || player.untouchable) return;
    const guard = player.guard(boss.pos), met = this.sweep(this.mace, s.from, s.to, B.maceHaft, B.maceHead, this.playerBody.capsules, guard.shield);
    // A blow from above comes with its head, not with the haft that is on the helm two pictures earlier. A shield meets it where it meets it
    if ((s.kind === 'mace_down' || s.kind === 'mace_slam') && !guard.shield && !s.closing && this.mace.cur.tip.y > B.crush) { if (met) this.falling = s.serial; return; }
    if (!met) { if (this.falling !== s.serial) return; player.chest(contact.point); contact.dir.subVectors(this.mace.cur.tip, this.mace.prev.tip); }
    s.hit = true;
    if (contact.dir.lengthSq() < 1e-6) contact.dir.subVectors(player.pos, boss.pos);
    contact.dir.normalize();
    if (s.kind === 'mace_slam') this.spared = s.serial;
    const outcome = this.strikePlayer(s.kind as AttackKind, contact.point, contact.dir, boss.pos);
    if (outcome === 'parried') boss.parried(contact.point);
  }

  /** The rules of blocking and parrying. Returns what happened, null if the player cannot be hurt right now. */
  strikePlayer(kind: AttackKind, point: THREE.Vector3, dir: THREE.Vector3, source: THREE.Vector3): HitOutcome | null {
    const { player, loop } = this.g; if (!player.alive || player.untouchable) return null;
    const P = CFG.player, full = CFG.boss.damage[kind] * DMG, guard = player.guard(source).state;
    let outcome: HitOutcome = 'hit', negate = 0;
    if (guard === 'parry') { outcome = 'parried'; negate = P.parryNegate; }
    else if (guard === 'block') { outcome = 'blocked'; negate = P.blockNegate; }
    else if (guard === 'parry_late') { outcome = 'parry_failed'; negate = P.parryFailNegate; }
    const damage = full * (1 - negate), lethal = !player.immortal && damage >= player.hp - 1e-6;
    // keep the point where the picture needs it: on the shield if it took the blow
    if (outcome === 'parried' || outcome === 'blocked') player.shieldFace(t4), point = t4;
    player.suffer(outcome, kind, damage, full * negate, dir, source, point);
    if (outcome === 'parried') { loop.hitStop(P.parryStop); loop.slowMotion(P.parrySlow.to, P.parrySlow.hold, P.parrySlow.ease); }
    else loop.hitStop(Math.min(P.hitStop.from + damage / 100 * P.hitStop.per100, P.hitStop.most));
    this.show();
    this.emitHit('player', kind, outcome, damage, lethal, point, dir);
    if (lethal) player.die();
    return outcome;
  }

  /* ---------------------------------------------------------------- circlets */

  /** appears in Oswald's free hand */
  conjure(pos: THREE.Vector3): Projectile | null {
    const p = this.projectiles.find(q => !q.alive); if (!p) return null;
    p.id = this.nextId++; p.alive = true; p.phase = 'held'; p.age = 0; p.reflected = false; p.pos.copy(pos); p.vel.set(0, 0, 0);
    this.g.w.events.emit('circlet:conjure', p); return p;
  }
  /** side: -1 | 0 | 1, the circlet leaves to that side and curves back towards the player */
  shoot(p: Projectile, side: number) {
    if (!p.alive || p.phase !== 'held') return;
    const C = CFG.boss.circlet; this.foresee(p.pos, C.speed, t1);
    d0.subVectors(t1, p.pos); const far = ramp(d0.length(), C.fanFrom[0], C.fanFrom[1]);   // near him there is no room for a curve
    d0.normalize(); d0.applyAxisAngle(UP, side * C.fan * far); d0.y += .1 * far; d0.normalize();
    p.vel.copy(d0).multiplyScalar(C.speed); p.phase = 'flying'; p.age = 0;
    this.g.w.events.emit('circlet:shoot', p);
  }
  /** where the player will be when something of this speed arrives from there, if he just walks on */
  private foresee(from: THREE.Vector3, speed: number, out: THREE.Vector3) {
    const { player } = this.g; player.chest(out); return out.addScaledVector(player.vel, Math.min(out.distanceTo(from) / speed, .9) * CFG.boss.circlet.lead);
  }
  burst(p: Projectile, by: 'player' | 'wall' | 'timeout' | 'parry' | 'block' | 'boss') {
    if (!p.alive) return; p.phase = 'burst'; p.alive = false;
    this.g.w.events.emit('circlet:burst', Object.assign({}, p, { by, pos: p.pos.clone(), vel: p.vel.clone() }));
  }
  burstAll(by: 'timeout' = 'timeout') { for (const p of this.projectiles) if (p.alive) this.burst(p, by); }

  private updateCirclets(dt: number) {
    const { player, boss, w } = this.g, C = CFG.boss.circlet;
    for (const p of this.projectiles) {
      if (!p.alive) continue;
      p.age += dt;
      if (p.phase === 'held') continue;                                // Oswald carries it
      // steer: a limited turn towards the place where the player will be. The last bit it flies on straight. So walking on does not help,
      // changing the direction at the right moment does
      const speed = p.reflected ? C.reflectSpeed : C.speed;
      if (p.reflected) boss.chest(t1); else this.foresee(p.pos, speed, t1);
      t2.subVectors(t1, p.pos); const dist = t2.length();
      const rate = p.reflected ? C.reflectTurn : player.alive ? C.turnRate * clamp((dist - C.blindRange) / 1.2, 0, 1) : 0;
      if (dist > 1e-3 && rate > 0) {
        t2.multiplyScalar(1 / dist); d0.copy(p.vel).normalize();
        const a = Math.acos(clamp(d0.dot(t2), -1, 1));
        if (a > 1e-4) { const k = Math.min(1, rate * dt / a); t3.crossVectors(d0, t2); if (t3.lengthSq() < 1e-8) t3.copy(UP); d0.applyAxisAngle(t3.normalize(), a * k); }
        p.vel.copy(d0).multiplyScalar(speed);
      }
      t3.copy(p.pos); p.pos.addScaledVector(p.vel, dt);                // t3 = where it was
      if (p.reflected) {
        const hit = this.touches(t3, p.pos, p.radius, this.bossBody.capsules);
        if (hit && boss.alive) {
          const dmg = C.reflectDamage * DMG; d1.copy(p.vel).normalize(); const lethal = boss.suffer(dmg, d1, C.reflectJolt);
          this.g.loop.hitStop(C.reflectStop); this.show(); this.emitHit('boss', 'circlet', 'hit', dmg, lethal, contact.point, d1); this.burst(p, 'boss');
          if (lethal) boss.die();
          continue;
        }
      } else if (player.alive && !player.untouchable) {
        const guard = player.guard(p.pos), shield = guard.shield;
        const hit = (shield && this.touches(t3, p.pos, p.radius, [shield])) || this.touches(t3, p.pos, p.radius, this.playerBody.capsules);
        if (hit) {
          d1.copy(p.vel).normalize(); const o = this.strikePlayer('circlet', c1.copy(contact.point), d1, t3);
          if (o === 'parried') { p.reflected = true; p.age = 0; boss.chest(t1); p.vel.subVectors(t1, p.pos).normalize().multiplyScalar(C.reflectSpeed); }
          else this.burst(p, o === 'blocked' ? 'block' : 'player');
          continue;
        }
      }
      t2.copy(p.pos);
      if (w.arena.collide(t2, p.radius) || p.pos.y < p.radius * .5) this.burst(p, 'wall');
      else if (p.age > C.life) this.burst(p, 'timeout');
    }
  }
  /** moving sphere against capsules, fills contact.point */
  private touches(from: THREE.Vector3, to: THREE.Vector3, r: number, caps: Capsule[]): boolean {
    for (const c of caps) {
      const d = Math.sqrt(closestSegments(from, to, c.a, c.b, c1, c2)); if (d > r + c.r) continue;
      contact.point.subVectors(c1, c2); const l = contact.point.length(); if (l > 1e-4) contact.point.multiplyScalar(Math.min(c.r, l) / l); contact.point.add(c2);
      return true;
    }
    return false;
  }

  /* --------------------------------------------------------------- shockwave */

  shockwave(center: THREE.Vector3, slamSerial: number) {
    const s = this.shockwaves.find(q => !q.alive) ?? this.shockwaves[0], S = CFG.boss.shockwave;
    s.id = this.nextId++; s.alive = true; s.center.copy(center).setY(0); s.radius = .3; s.maxRadius = S.maxRadius; s.age = 0;
    this.waveOwner.set(s.id, slamSerial); this.g.w.events.emit('shockwave', s);
  }
  private updateWaves(dt: number) {
    const { player, boss } = this.g, S = CFG.boss.shockwave;
    for (const s of this.shockwaves) {
      if (!s.alive) continue;
      const r0 = s.radius; s.age += dt; s.radius += S.speed * dt;
      const d = flatDistance(player.pos, s.center), R = CFG.player.radius;
      // The ring passed over him in this step. When Oswald is dead it only runs out
      if (boss.alive && !this.waveHit.has(s.id) && this.waveOwner.get(s.id) !== this.spared && player.alive && !player.untouchable && d + R > r0 && d - R < s.radius && player.pos.y < S.height) {
        this.waveHit.add(s.id);
        d1.subVectors(player.pos, s.center).setY(0); if (d1.lengthSq() < 1e-6) d1.set(0, 0, 1); d1.normalize();
        c1.copy(player.pos).addScaledVector(d1, -R * .8).setY(.55);
        // it comes from where the mace struck, but whoever has stepped aside holds his shield towards Oswald: either will do
        this.strikePlayer('shockwave', c1, d1, player.guard(s.center).state !== 'none' ? s.center : boss.pos);
      }
      if (s.radius >= s.maxRadius) { s.alive = false; this.waveOwner.delete(s.id); this.waveHit.delete(s.id); }
    }
  }
}
