/**
 * The retro look: the same choreography as the souls set, told with sprites. Big stars, crisp rings, chunky dust, four or five colours each.
 * Here is everything that lasts and is moved every frame. What an event sets off once is in `blows.ts`, the building blocks are in `kit.ts`.
 * Gold is Oswald's colour, cyan the player's: no picture of light may break that rule.
 */
import * as THREE from 'three/webgpu';
import { dissolve, ORDER, retroSize } from '../../render/api';
import { aura as auraAt, soul, wheelAt } from '../../render/materials/retro.kit';
import { rig as lamps } from '../../render/rig';
import { view as lens } from '../../render/view';
import type { RetroTextures, Strip } from '../core/assets';
import type { Ctx } from '../core/ctx';
import type { Rig } from '../core/rig';
import { clamp, damp, hyp, randDir } from '../core/util';
import type { SoulsSet } from '../souls';
import type { LockPoint } from '../souls/marker';
import { Bats } from './bats';
import { Lurkers } from './lurkers';
import { Blows } from './blows';
import { Kit, TAU, UP, V } from './kit';
import { RetroFloor, retroGate, RetroGleam, retroMist, trail, TrailClock, wake } from './shapes';
import { Sprite, Sprites } from './sprites';

const WAVE = 64, MOTES = 64, STARS = 5, AURA = ['aura36', 'aura48', 'aura64', 'aura88', 'aura120'], CIRCLET = ['circlet32', 'circlet44', 'circlet64', 'circlet92'], EYES = ['eye8', 'eye12', 'eye18', 'eye28'];
/** least distance between the two eyes, console pixels, for each of their sizes. So there is always something dark between them */
const APART = [3, 4, 6, 8];
interface Ring { ring: Sprite; glow: Sprite; /** seconds since it left the last picture of itself behind */ echo: number }
interface Flame { p: THREE.Vector3; phase: number; group: number; big: boolean; candle: boolean; lean: THREE.Vector2 }
interface Fire { f: Flame; s: Sprite; glow: Sprite; acc: number; /** 0..1: its side of the room sinks into the dark, 1 = gone */ dark: number; /** height of the picture at rest */ tall: number; /** follows the gust that presses it down, a little late */ late: number }
/** The wheel that hangs from the vault is iron before a dark ceiling, nobody would see it. Here its candles burn, except for a few that have gone out */
function wheel(room: THREE.Object3D | undefined): Flame[] {
  const tops: THREE.Vector3[] = [], out: Flame[] = [];
  room?.traverse(o => { if ((o as THREE.Mesh).isMesh && /^wax_vault/.test(o.name)) { const a = (o as THREE.Mesh).geometry.attributes.position; for (let i = 0; i < a.count; i++) tops.push(V().fromBufferAttribute(a, i).applyMatrix4(o.matrixWorld)); } });
  tops.sort((a, b) => b.y - a.y);
  if (tops.length) { const b = new THREE.Box3().setFromPoints(tops), c = b.getCenter(V()); wheelAt.value.set(c.x, b.min.y - .35, c.z, (b.max.x - b.min.x) / 2 + .2); }
  for (const p of tops) if (p.y > tops[0].y - .25 && out.every(f => f.p.distanceTo(p) > .4)) out.push({ p, phase: out.length * 1.7, group: out.length & 7, big: false, candle: true, lean: new THREE.Vector2() });
  return out;
}
/** a picture whose number the owner sets: its own clock stands still */
const HELD = 1e-6;

export class RetroSet {
  readonly group = new THREE.Group(); readonly s: Sprites; readonly top: Sprites; readonly floor: RetroFloor; readonly gleam: RetroGleam; readonly trails: THREE.Mesh[]; readonly kit: Kit; readonly blows: Blows;
  private readonly bats: Bats; private readonly lurkers: Lurkers; private readonly gate: THREE.Mesh; private readonly swordClock = new TrailClock(.7); private readonly maceClock = new TrailClock(4.5);
  private readonly aura: Sprite; private readonly auras: Strip[]; private readonly crowns: Strip[]; private readonly gazes: Strip[]; private readonly wicks: Strip[]; private aside = false; private readonly auraGlow: Sprite; private readonly eyes: Sprite[]; private readonly gaze: Sprite; private readonly eyeWas = [V(), V()]; private readonly rings: Ring[]; private readonly wave: Sprite[]; private readonly motes: Sprite[];
  private readonly fires: Fire[]; private readonly marker: Sprite; private readonly stars: Sprite[];
  private readonly d = V(); private readonly e = V(); private readonly none = V(); /** the head of the mace as it is drawn */ private readonly tip = V();
  /** places on the blade where a star winks, they move with it: `u` = how far from the hilt */ private readonly winks = Array.from({ length: 4 }, () => ({ p: V(), u: 0 })); private wink = 0;
  /** what comes at a rate: 1 = the next one is due */
  private readonly due = { ember: 0, tele: 0, drag: 0, glint: 0, big: 0, heal: 0, soul: 0, burn: 0, boom: 0, eye: 0, dragDust: 0, blade: 0, gate: 0 };
  private telegraph: unknown = null; /** seconds since he drank */ private healT = 9;
  /** seconds since the second phase began. He roars when his breath leaves him */ private roarT = 9; private roared = true;
  private dead = false; /** the light has left his body */ private fallen = false;

  constructor(private readonly ctx: Ctx, private readonly rig: Rig, private readonly souls: SoulsSet, private readonly lock: LockPoint, t: RetroTextures) {
    this.group.name = 'vfx_retro';
    this.group.userData.set = this;
    const s = (this.s = new Sprites(1100, t, 'sprites', ORDER.spark, ctx.view)), kit = (this.kit = new Kit(ctx, s));
    this.top = new Sprites(4, t, 'top', ORDER.marker, ctx.view, true);
    this.floor = new RetroFloor(ctx, t, souls.impacts, souls.scar, souls.shock);
    this.gleam = new RetroGleam(ctx, t);
    this.gate = retroGate(ctx, t, souls.gate);
    this.trails = [
      trail(t, 'sword_trail', souls.sword.ribbon, this.swordClock, { life: .28, long: 2.6, ramp: 'cyan', from: .44, torn: .5, cover: .60, gain: 1.15, edge: .90, hot: .55 }),
      trail(t, 'mace_trail', souls.mace.ribbon, this.maceClock, { life: .28, long: 3.2, ramp: 'aureate', from: 0, round: .30, torn: 1, cover: .60, gain: 1.15, edge: 2, hot: 0 }),
      wake(t, 'ring_trail', souls.circlets.ribbon, ctx.time, .34, 'aureate')];
    this.group.add(this.floor.impacts, this.floor.scar, this.floor.wave, retroMist(ctx, t, souls.mist), this.gate, this.gleam.mesh, ...this.trails, s.mesh, this.top.mesh);

    // what is always there
    this.fires = [...souls.fire.flames, ...wheel(ctx.world.arena?.group)].map((f, i) => {
      const q = s.hold(f.candle ? 'wick' : f.big ? 'brazier' : i % 2 ? 'torch2' : 'torch', f.candle ? .26 : f.big ? 1.95 : 1.42), glow = s.hold('glow', f.candle ? .7 : f.big ? 3.6 : 2.5);
      q.x = glow.x = f.p.x; q.y = f.p.y - (f.candle ? .03 : f.big ? .14 : .06); q.z = glow.z = f.p.z; q.foot = .5; q.from = f.phase; q.whole = f.candle ? .2 : 0; q.near = .05; q.layer = 2;
      glow.y = f.p.y + (f.candle ? .06 : .4); glow.cover = 0; glow.layer = 1; glow.whole = 0; glow.r = 1; glow.g = .34; glow.b = .10; glow.near = .3;
      return { f, s: q, glow, acc: kit.r.f(), dark: 0, tall: q.size, late: 0 };
    });
    this.motes = Array.from({ length: MOTES }, () => { const q = s.hold('px', .016); q.whole = 0; q.layer = 3; q.r = .55; q.g = .95; q.b = 1.2; q.cover = 0; q.near = 0; return q; });
    this.auras = AURA.map(k => s.strip[k]); this.crowns = CIRCLET.map(k => s.strip[k]); this.gazes = EYES.map(k => s.strip[k]); this.wicks = ['wick8', 'wick'].map(k => s.strip[k]);
    this.aura = s.hold('aura64', 1.5); this.aura.cover = .55; this.aura.near = 0; this.aura.layer = 1; this.aura.whole = .75; this.aura.soft = .1;
    this.auraGlow = s.hold('glow', 2); this.auraGlow.cover = 0; this.auraGlow.layer = 1; this.auraGlow.near = .2; this.auraGlow.under = true; this.auraGlow.r = 1; this.auraGlow.g = .60; this.auraGlow.b = .12;
    this.gaze = s.hold('glow', .5); this.gaze.cover = 0; this.gaze.layer = 4; this.gaze.near = .15; this.gaze.g = .03; this.gaze.b = .05;
    this.eyes = [0, 1].map(() => { const q = s.hold('eye12', .30); q.near = .16; q.layer = 5; q.whole = .3; q.loop = false; q.gain = 1.3; q.fps = HELD; return q; });
    this.rings = Array.from({ length: souls.circlets.slots.length }, () => {
      const ring = s.hold('circlet64', 1.2), glow = s.hold('glow', 2.0);
      ring.layer = 4; ring.whole = .75; ring.near = .2; ring.gain = 1.2; glow.cover = 0; glow.layer = 1; glow.r = 1; glow.g = .55; glow.b = .12; ring.alpha = glow.alpha = 0;
      return { ring, glow, echo: 0 };
    });
    this.wave = Array.from({ length: WAVE }, (_, i) => { const q = s.hold('tongue', 1.15); q.foot = .5; q.ay = 1; q.from = (i * 5) % 8; q.whole = 0; q.near = .15; q.flip = i % 3 === 0; q.alpha = 0; q.cover = .8; q.gain = 1.15; q.layer = 2; return q; });
    this.stars = Array.from({ length: STARS }, (_, i) => { const q = s.hold('glint_xl_aureate', .5); q.from = i; q.fps = 9; q.alpha = 0; q.layer = 5; q.gain = 1.3; return q; });
    this.marker = this.top.hold('lock', 1); this.marker.whole = .4; this.marker.alpha = 0; this.marker.near = 0; this.marker.gain = 1.15;
    const bats = (this.bats = new Bats(s)), lurkers = (this.lurkers = new Lurkers(kit));
    const b = (this.blows = new Blows(kit, rig, this.floor, { scare: () => { bats.scare(); lurkers.scare(); } }));

    ctx.on('boss:impact', x => { b.impact(x.point, x.power); this.maceClock.stop(); });
    ctx.on('shockwave', x => b.shock(x.center));
    ctx.on('hit', x => b.hit(x));
    ctx.on('player:guardbreak', x => b.guardBreak(x.point));
    ctx.on('player:parry', () => b.ready());
    ctx.on('player:step', x => b.step(x.point, x.speed));
    ctx.on('boss:step', x => b.stomp(x.point));
    ctx.on('thud', x => { b.thud(x.point, x.who === 'boss', x.kind); if (x.who === 'boss' && x.kind === 'thud' && this.dead) this.burst(); });
    ctx.on('circlet:conjure', p => b.conjure(p));
    ctx.on('circlet:shoot', p => b.shoot(p));
    ctx.on('circlet:burst', p => b.shatter(p));
    ctx.on('player:drink', x => { if (x.phase === 'heal') { this.healT = 0; b.heal(); } });
    ctx.on('boss:rise', () => b.rise(this.tip));
    ctx.on('boss:phase', x => { if (x.phase === 2) { this.roarT = 0; this.roared = false; } });
    ctx.on('boss:death', () => { this.dead = true; this.fallen = false; });
    ctx.on('reset', () => this.clear());
    souls.drips.listener = (x, z, h, fall) => this.drip(x, z, h, fall);
  }
  clear(): void {
    this.s.clear(); this.floor.clear(); this.blows.clear(); this.bats.clear(); this.lurkers.clear();
    this.healT = this.roarT = 9; this.roared = true; this.fallen = this.dead = false;
    for (const k of Object.keys(this.due) as (keyof typeof this.due)[]) this.due[k] = 0;
  }

  update(dt: number, real: number, visible: boolean): void {
    const { ctx, rig, souls, s, bats } = this, w = ctx.world, now = ctx.t, shown = visible || w.flow === 'loading';
    this.blows.update(real);
    if (!this.roared && (this.roarT += dt) >= this.breath()) { this.roared = true; if (rig.ready && rig.bossAlive) this.blows.roar(); }
    this.fire(dt, w.camera.position);
    if (shown) this.moonDust(now);
    this.swordClock.set(rig.swordShown.time, souls.sword.ribbon.way);
    this.maceClock.set(rig.maceShown.time, souls.mace.ribbon.way);
    this.swordClock.follow(rig.sword.seg.tip, rig.sword.trail, dt, real); this.maceClock.follow(rig.mace.seg.tip, rig.mace.trail, dt, real);
    if (rig.ready) { this.blade(dt, now); this.mace(dt); this.eye(dt, w.camera.position); this.daze(now); this.circlets(dt, now); this.ends(dt); this.potion(dt); }
    this.shockwave(now);
    this.lockOn();
    bats.update(dt);
    if (rig.ready) this.lurkers.update(dt, rig.feet);
    this.door(dt);
    this.floor.update(dt, souls.impacts.mesh.visible, souls.scar.mesh.visible);
    this.trails[0].visible = souls.sword.trail.visible; this.trails[1].visible = souls.mace.trail.visible; this.trails[2].visible = souls.circlets.trails.visible;
    s.update(dt, real, shown, w.camera); this.top.update(dt, real, shown, w.camera);
  }

  /* ------------------------------------------------------------ the room */
  private fire(dt: number, eye: THREE.Vector3): void {
    const { s, kit } = this, { r } = kit, arena = this.ctx.world.arena, gap = Math.max(lens.gap.value as number, .001);
    for (const o of this.fires) {
      const { f } = o, tx = eye.x - f.p.x, tz = eye.z - f.p.z, l = hyp(tx, tz) + 1e-3, k = Math.round(clamp(lamps.flicker[f.group] ?? 1, .4, 1.5) * 5) / 5;
      o.s.ax = tz / l * f.lean.x * .9; o.s.az = -tx / l * f.lean.x * .9; o.s.ay = 1; o.s.gain = .95 + .30 * k;
      // a fire right in front of the lens goes with its basket, one on a side of the room that is cut away goes with its wall
      const far = hyp(tx, eye.y - f.p.y, tz) / gap, dark = o.dark = arena?.darkAt?.(f.p.x, f.p.z) ?? 0, here = dark > .7 ? 0 : (far > 1.9 ? 1 : far > 1.4 ? .5 : 0) * (dark > .2 ? .5 : 1);
      // a gust presses it down, when it is over the flame shoots up for a moment: every heavy blow and his roar go through all fires of the hall
      const free = (o.late = damp(o.late, f.lean.y, 2.4, dt)) - f.lean.y;
      o.s.size = o.tall * Math.round(clamp(1 + free * (free > 0 ? 3 : 1.3), .5, 1.5) * 8) / 8;
      o.s.alpha = here; o.glow.alpha = ((f.candle ? .12 : .17) + .09 * k) * here;
      if (f.candle) o.s.strip = kit.fitting(this.wicks, o.s.strip, f.p, o.s.size);
      if (dt <= 0 || f.candle || here === 0) continue;
      o.acc += dt * (f.big ? 7 : 2.2) * (1 + Math.abs(f.lean.x) * 6);
      if (o.acc <= 1) continue;
      o.acc -= Math.floor(o.acc);
      const wide = f.big ? .3 : .08, q = s.spawn('px', f.p.x + r.n() * wide, f.p.y + .3 + r.f() * (f.big ? .8 : .5), f.p.z + r.n() * wide, .022);
      q.vy = .7 + r.f() * .7; q.vx = o.s.ax * 2; q.vz = o.s.az * 2; q.sway = .07; q.swayHz = .7; q.phase = r.f(); q.life = .7 + r.f() * (f.big ? 1.5 : .9); q.ramp = kit.R.fire; q.gain = 1.2; q.whole = 0; q.layer = 3; q.of = o;
    }
  }
  /** dust that blinks in the moonbeam */
  private moonDust(now: number): void {
    const P = this.ctx.moonP.value as THREE.Vector3, D = this.ctx.moonD.value as THREE.Vector3;
    for (let i = 0; i < MOTES; i++) {
      const q = this.motes[i], a = i * 2.399 + now * (.02 + .03 * ((i * 7) % 5) / 5), r = Math.sqrt(((i * 13) % MOTES) / MOTES) * 1.75, h = ((i * .618) % 1 * 9 + now * -.06 * (1 + (i % 3))) % 9, y = h < 0 ? h + 9 : h, b = Math.sin(now * (1.1 + (i % 7) * .23) + i * 1.7);
      q.x = P.x + D.x / D.y * y + Math.cos(a) * r; q.y = y; q.z = P.z + D.z / D.y * y + Math.sin(a) * r; q.alpha = b > .55 ? 1 : b > .15 ? .5 : 0;
    }
  }
  /** a drop from the vault: `fall` = seconds it takes, 0 = it lands now */
  private drip(x: number, z: number, h: number, fall: number): void {
    const { s } = this, { r } = this.kit;
    if (fall > 0) { const q = s.spawn('drop', x, h, z, .16); q.grav = 9.8; q.life = fall; q.whole = 0; q.near = 0; return; }
    const q = s.spawn('splash', x, .01, z, .15); q.foot = .5; q.near = .05; q.whole = .5; q.alpha = .8;
    for (let i = 0; i < 3; i++) { const p = s.spawn('px', x, .03, z, .016); p.vx = r.n() * .8; p.vy = 1 + r.f() * .7; p.vz = r.n() * .8; p.grav = 9.8; p.life = .3; p.r = .5; p.g = .9; p.b = 1; }
  }
  /** the fog in the doorway. It goes with its wall when the camera looks in from there */
  private door(dt: number): void {
    const { souls: { gate: g }, due } = this, { r } = this.kit, arena = this.ctx.world.arena;
    this.gate.visible = g.mesh.visible && !arena?.isCut?.(0, g.z);
    if (!this.gate.visible || dt <= 0) return;
    due.gate += dt * (3 + 40 * (g.uPass.value as number) + (g.uK.value < 1 ? 60 : 0));
    while (due.gate > 1) {
      due.gate -= 1;
      const star = r.f() < .3, x = r.r(-.45, .45) * g.w, y = r.f() * g.h * .8, q = star ? this.kit.glint(x, y, g.z + .12, .34, 'cyan') : this.s.spawn('px', x, y, g.z + .12, .022);
      q.vz = .3 + r.f() * .4; q.vy = .2; q.life = star ? .5 : 1.2; if (!star) { q.r = .5; q.g = .9; q.b = 1.2; q.whole = 0; }
    }
  }

  /* ------------------------------------------------------------ marks of the fight */
  /** The marker keeps its size on the screen: one texel, one pixel. When he locks on, the four arrows fly in from far out */
  private lockOn(): void {
    const L = this.lock, m = this.marker, fly = L.snap > .72 ? 0 : L.snap > .42 ? 1 : L.snap > .2 ? 2 : -1;
    m.strip = this.top.strip[fly < 0 ? 'lock' : 'lock_in']; m.from = Math.max(0, fly); m.fps = fly < 0 ? 5 : HELD;
    m.x = L.pos.x; m.y = L.pos.y; m.z = L.pos.z; m.alpha = L.k > .02 ? Math.min(1, Math.ceil(L.k * 4) / 4) : 0;
    m.size = L.size * 2 / (retroSize.value as THREE.Vector2).y * m.strip.h;
  }
  /** one ring of fire tongues that thins out while it grows */
  private shockwave(now: number): void {
    const c = this.souls.shock.uC.value as THREE.Vector4, k = this.souls.shock.uK.value as number, R = c.z - .12, every = R < 1.3 ? 4 : R < 3.4 ? 2 : 1;
    for (let i = 0; i < WAVE; i++) {
      const q = this.wave[i];
      if (k <= .02 || i % every) { q.alpha = 0; continue; }
      const a = i / WAVE * TAU;
      q.x = c.x + Math.cos(a) * R; q.y = 0; q.z = c.y + Math.sin(a) * R; q.alpha = Math.ceil(k * 4) / 4; q.size = 1.35 * c.w * (.72 + .28 * Math.sin(i * 2.4 + now * 13));
    }
  }

  /* ------------------------------------------------------------ the sword */
  /** gleam and winking stars */
  private blade(dt: number, now: number): void {
    const { rig, due, kit } = this, { r } = kit, w = rig.sword, g = rig.swordShown.seg, on = rig.ghost();
    soul.value = Math.ceil(rig.breath.v * 4) / 4;
    (this.gleam.a.value as THREE.Vector3).copy(g.base); (this.gleam.b.value as THREE.Vector3).copy(g.tip);
    this.gleam.k.value = on * (.55 + .12 * Math.round(Math.sin(now * 3.2) * 2) / 2 + rig.slash.v * .6);
    for (const k of this.winks) k.p.lerpVectors(g.base, g.tip, k.u);
    if (dt <= 0) return;
    due.blade += dt * on * (1.1 + rig.slash.v * Math.min(w.speed, 20) * 1.1);
    while (due.blade > 1) {
      due.blade -= 1;
      const u = .2 + .8 * r.f(), x = g.base.x + (g.tip.x - g.base.x) * u, y = g.base.y + (g.tip.y - g.base.y) * u, z = g.base.z + (g.tip.z - g.base.z) * u, fast = rig.slash.v > .3, speck = fast && r.f() < .6, q = speck ? this.s.spawn('px', x, y, z, .022) : kit.glint(x, y, z, .4, 'cyan');
      q.near = .12; q.layer = 5; q.gain = 1.3;
      if (fast) { q.vx = w.vel.x * .12; q.vy = w.vel.y * .12; q.vz = w.vel.z * .12; q.drag = 2; }
      else { const k = this.winks[this.wink = (this.wink + 1) % this.winks.length]; k.u = u; k.p.set(x, y, z); q.at = k.p; q.x = q.y = q.z = 0; q.fps = 12; q.life = q.strip.n / 12; }
      if (speck) { q.whole = 0; q.life = .35 + r.f() * .4; q.ramp = kit.R.cyan; }
    }
  }

  /* ------------------------------------------------------------ the mace */
  private mace(dt: number): void {
    const { rig, due, kit, s, tip } = this, { r } = kit, m = rig.mace, k = rig.aura(), on = k > .04, Q = .19 * this.ctx.world.boss.character.scale;
    tip.copy(rig.maceShown.seg.tip);
    (auraAt.value as THREE.Vector4).set(tip.x, tip.y, tip.z, on ? k : 0);
    // the nimbus trails a hand's breadth behind a fast mace and sits on it when it stands still, also in a hit-stop
    const lag = dt > 0 ? Math.min(.012, .10 / Math.max(m.speed, .01)) : 0, A = this.aura, G = this.auraGlow;
    A.x = tip.x - m.vel.x * lag; A.y = Math.max(tip.y - m.vel.y * lag, .12); A.z = tip.z - m.vel.z * lag;
    A.alpha = on ? Math.min(1, Math.ceil(k * 3) / 3) * .85 : 0; A.size = 1.36 + .20 * Math.min(k, 2.4); A.strip = kit.fitting(this.auras, A.strip, tip, A.size); A.fps = 11 + 5 * k; A.gain = .8 + .3 * Math.min(k, 2);
    G.x = tip.x; G.y = tip.y; G.z = tip.z; G.alpha = on ? .12 + .08 * Math.min(k, 2.4) : 0; G.size = 2.0 + .5 * k;
    if (dt <= 0) return;
    due.ember += dt * (on ? 9 * k + Math.min(m.speed, 25) * 3.2 * rig.swing.v : 0);
    while (due.ember > 1) {
      due.ember -= 1;
      const d = randDir(this.d, r), f = rig.swing.v * .2 * r.f(), q = s.spawn('px', tip.x + d.x * Q, tip.y + d.y * Q, tip.z + d.z * Q, r.f() < .3 ? .04 : .022);
      q.vx = m.vel.x * f + d.x * .3; q.vy = m.vel.y * f + .4 + r.f() * .5; q.vz = m.vel.z * f + d.z * .3; q.drag = 1; q.sway = .05; q.swayHz = .8; q.phase = r.f(); q.life = .5 + r.f() * .9; q.ramp = kit.R.aureate; q.gain = 1.3; q.whole = 0; q.layer = 4;
    }
    due.glint += dt * (on ? 2.4 + 3 * rig.gather.v : 0);
    if (due.glint > 1) { due.glint -= 1; const d = randDir(this.d, r), q = kit.glint(tip.x, tip.y, tip.z, .46, 'aureate'); q.at = tip; q.x = d.x * Q * 1.6; q.y = d.y * Q * 1.6; q.z = d.z * Q * 1.6; q.near = .35; q.fps = 13; q.life = q.strip.n / 13; }
    this.gather(dt);
    if (this.souls.mace.scraping > 0) this.scrape(dt);
  }
  /** gold is pulled together before he strikes */
  private gather(dt: number): void {
    const { rig, due, kit, s, tip } = this, { r } = kit, m = rig.mace, tele = rig.telegraph && rig.telegraph !== 'circlet' ? rig.telegraph : null, fresh = this.telegraph !== tele;
    this.telegraph = tele;
    if (!tele) return;
    const heavy = tele === 'mace_heavy', h = Math.min(1, rig.teleTime / (heavy ? 1.6 : 1));
    if (fresh) { const q = kit.big('ting_aureate', this.none, 1.9, 7, 1.7); q.at = tip; q.soft = 0; q.fps = 13; q.life = 7 / 13; due.big = 0; }
    due.tele += dt * (heavy ? 62 : 44) * (.4 + h);
    while (due.tele > 1) {
      due.tele -= 1;
      const d = randDir(this.d, r), out = .8 + r.f() * (heavy ? 1.3 : .9), turn = 3 + 2 * h, q = s.spawn('px', tip.x + d.x * out, Math.max(.05, tip.y + d.y * out), tip.z + d.z * out, r.f() < .3 ? .036 : .024);
      q.vx = m.vel.x * .7 - d.z * turn; q.vy = m.vel.y * .7; q.vz = m.vel.z * .7 + d.x * turn; q.to = tip; q.pull = 44; q.drag = 1.2; q.line = .035; q.life = .55; q.ramp = kit.R.aureate; q.gain = 1.4; q.whole = 0; q.layer = 4;
    }
    if ((due.big += dt) <= (heavy ? .34 : .6)) return;
    due.big = 0;
    const q = kit.halo(tip, 2.6 + h * .8, 5, .9 + .5 * h, 20, 0, 'aureate'); // runs backwards, into the mace. Its first picture is a solid disc, it stops before that
    q.back = true; q.under = false; q.life = (q.strip.n - 1) / 20; q.x = q.y = q.z = 0; q.at = tip; q.soft = 0; q.near = .1;
  }
  /** the head is dragged over the floor */
  private scrape(dt: number): void {
    const { due, kit } = this, { r } = kit, c = this.souls.mace.contact, m = this.rig.mace, v = hyp(m.vel.x, m.vel.z), b = this.e.set(-m.vel.x, 0, -m.vel.z);
    if (v > .1) b.multiplyScalar(1 / v);
    b.y = .6; b.normalize();
    due.drag += dt * (55 + 40 * Math.min(v, 5));
    const n = Math.floor(due.drag); due.drag -= n;
    kit.sparks(c, b, n, .75, 4 + v * 1.2, .7, 'gold', .024, .5);
    if ((due.dragDust += dt * 9) > 1) { due.dragDust = 0; kit.puff(c.x + r.n() * .2, .16, c.z + r.n() * .2, .5, b.x * .8, .5, b.z * .8, .8); }
  }

  /* ------------------------------------------------------------ his head */
  private eye(dt: number, cam: THREE.Vector3): void {
    const { rig, due, s, kit } = this, light = this.souls.eyes.flick, m = this.ctx.world.camera.matrixWorld.elements, A = rig.eyes[0], B = rig.eyes[1], mid = this.e.addVectors(A, B).multiplyScalar(.5), drop = (due.eye += dt) > .03;
    if (drop) due.eye = 0;
    const facing = ((cam.x - mid.x) * rig.eyeDir.x + (cam.y - mid.y) * rig.eyeDir.y + (cam.z - mid.z) * rig.eyeDir.z) / (cam.distanceTo(mid) + 1e-3), near = A.distanceToSquared(cam) < B.distanceToSquared(cam) ? 0 : 1;
    // from the side the bridge of the helm hides one of them
    this.aside = facing < (this.aside ? .56 : .48);
    // how far B lies to the right of A and above it in the picture, and how far it shall: whole pixels, and never so close that the two melt into one
    const x = B.x - A.x, y = B.y - A.y, z = B.z - A.z, right = x * m[0] + y * m[1] + z * m[2], up = x * m[4] + y * m[5] + z * m[6], shown = kit.fitting(this.gazes, this.eyes[0].strip, mid, .30), px = kit.pixel(mid, 0);
    const wide = this.aside ? right : Math.sign(right || 1) * Math.max(APART[this.gazes.indexOf(shown)], Math.round(Math.abs(right) / px)) * px, high = Math.round(up / px) * px;
    const mood = light > 2.1 ? 3 : light > 1.45 ? 2 : light > .5 ? 1 : 0, flicker = Math.floor(this.ctx.t * 11) % 2, open = light > .08 && facing > .05, G = this.gaze;
    // a breath of red light on the dark behind the bars. More of it turns the gold around them pink
    G.x = mid.x; G.y = mid.y; G.z = mid.z; G.size = .42 + .10 * mood; G.alpha = open ? mood > 2 ? .20 : .06 + .02 * mood : 0;
    for (let i = 0; i < 2; i++) {
      const q = this.eyes[i], e = rig.eyes[i], r = (i - .5) * wide, u = (i - .5) * high;
      q.x = mid.x + m[0] * r + m[4] * u; q.y = mid.y + m[1] * r + m[5] * u; q.z = mid.z + m[2] * r + m[6] * u;
      q.strip = shown; q.alpha = open && (!this.aside || i === near) ? 1 : 0; q.from = mood * 2 + flicker; q.flip = (i === 1) !== right > 0;
      // a red line stays in the air when he moves his head fast
      const was = this.eyeWas[i], v = dt > 1e-4 ? e.distanceTo(was) / dt : 0;
      if (drop && q.alpha && v > 1.1 && v < 60) { const p = s.spawn('px', e.x, e.y, e.z, .045); p.life = .2; p.r = 1; p.g = .02; p.b = .12; p.near = .16; p.whole = 0; p.grow = .008; p.layer = 4; p.fade = 1; p.cover = .3; p.gain = 1.2; }
      was.copy(e);
    }
  }
  /** stars circle over his head while he is dazed */
  private daze(now: number): void {
    const { rig } = this, on = rig.limp.v > .16 && rig.bossAlive, h = this.e.addVectors(rig.eyes[0], rig.eyes[1]).multiplyScalar(.5);
    for (let i = 0; i < STARS; i++) { const q = this.stars[i], a = now * 4.2 + i / STARS * TAU; q.alpha = on ? 1 : 0; q.x = h.x + Math.cos(a) * .62; q.y = h.y + .62 + Math.sin(a * 2) * .07; q.z = h.z + Math.sin(a) * .62; }
  }
  /** seconds from the start of his gesture until his breath leaves him */
  private breath(): number { const a = this.ctx.world.boss.character.animator; return a.has('roar') ? a.meta('roar').events.find(e => e.n === 'whoosh')?.t ?? .7 : .6; }

  /* ------------------------------------------------------------ his circlets */
  private circlets(dt: number, now: number): void {
    const { kit, s } = this, { r } = kit, slots = this.souls.circlets.slots;
    for (let i = 0; i < slots.length; i++) {
      const c = slots[i], o = this.rings[i], live = c.mode === 1 && !!c.p;
      if (!live) { o.ring.alpha = o.glow.alpha = 0; continue; }
      const fly = c.p!.phase === 'flying', made = Math.ceil(c.made * 5) / 5;
      o.ring.x = o.glow.x = c.pos.x; o.ring.y = o.glow.y = c.pos.y; o.ring.z = o.glow.z = c.pos.z;
      o.ring.alpha = 1; o.ring.size = 1.25 * (.25 + .75 * made); o.ring.strip = kit.fitting(this.crowns, o.ring.strip, c.pos, o.ring.size); o.ring.fps = fly ? 24 : 15; o.glow.alpha = (.22 + .07 * Math.round(Math.sin(now * 19 + i))) * made;
      if (dt <= 0 || (o.echo += dt) <= (fly ? .042 : .11)) continue;
      o.echo = 0;
      const d = randDir(this.d, r), x = c.pos.x + d.x * .42, y = c.pos.y + d.y * .42, z = c.pos.z + d.z * .42;
      if (!fly) { kit.glint(x, y, z, .4, 'aureate'); continue; }
      // it leaves pictures of itself behind, and gold dust
      const e = s.spawn('circlet64', c.pos.x, c.pos.y, c.pos.z, 1.2);
      e.strip = o.ring.strip; e.from = Math.floor(o.ring.age * 24) % o.ring.strip.n; e.fps = HELD; e.life = .26; e.fade = 1; e.r = 1; e.g = .55; e.b = .22; e.cover = .25; e.alpha = .7; e.grow = .8; e.layer = 3; e.whole = .75; e.near = 0;
      const star = r.f() < .3, q = star ? kit.glint(x, y, z, .4, 'aureate') : s.spawn('px', x, y, z, .026);
      if (!star) { q.whole = 0; q.life = .6; q.ramp = kit.R.aureate; q.gain = 1.3; q.grav = 2; }
      q.vx = c.vel.x * .15; q.vy = c.vel.y * .15; q.vz = c.vel.z * .15;
    }
  }

  /* ------------------------------------------------------------ he drinks */
  /** two threads of stars wind up around him, hearts of light rise */
  private potion(dt: number): void {
    if (this.healT > 1.5) return;
    this.healT += dt;
    const t = this.healT, f = this.rig.feet, { kit, due } = this, { r } = kit;
    if (t >= .95) return;
    due.heal += dt * 46;
    while (due.heal > 1) {
      due.heal -= 1;
      if (r.f() < .62) {
        const u = clamp(t / .9 + r.n() * .05), a = u * 11 + (r.f() < .5 ? 0 : Math.PI), q = kit.glint(f.x + Math.cos(a) * .55, .15 + u * 1.9, f.z + Math.sin(a) * .55, .42, 'cyan');
        q.vy = .35; q.fps = 13; q.life = q.strip.n / 13; q.near = .05;
      } else {
        const a = r.f() * TAU, d = .25 + r.f() * .45, q = this.s.spawn('heal', f.x + Math.cos(a) * d, .2 + r.f() * 1.2, f.z + Math.sin(a) * d, .2);
        q.vy = 1.0 + r.f() * .6; q.life = .8 + r.f() * .4; q.loop = true; q.fade = .4; q.gain = 1.25; q.near = .1; q.layer = 5; q.whole = .5;
      }
    }
  }

  /* ------------------------------------------------------------ the end */
  private burst(): void { if (this.fallen) return; this.fallen = true; this.blows.burst(); }
  private ends(dt: number): void {
    if (dt <= 0) return;
    const { souls, rig, kit, due, s } = this, { r } = kit, gone = souls.ending.knightTime;
    // the knight: pale souls rise around him
    if (gone > .8 && gone < 4.4 && (due.soul += dt * 6.5) > 1) {
      due.soul -= 1;
      const c = rig.chest, q = s.spawn('soul', c.x + r.n() * .8, .1 + r.f() * .3, c.z + r.n() * .8, .5 + .6 * r.f() * r.f());
      q.loop = true; q.foot = .5; q.vy = .55 + r.f() * .6; q.alpha = .85; q.sway = .12; q.swayHz = .5; q.phase = r.f(); q.life = 2.2; q.fade = .5; q.from = r.f() * 8; q.gain = 1.2; q.near = .3; q.cover = .5; q.layer = 4; q.whole = .5;
      kit.glints(c, 2, .6, 'cyan', .4, .4);
    }
    // Oswald: the light bursts out of him when his body strikes the floor (`thud`), after that he burns away
    const b = dissolve.oswald.value as number;
    if (!this.dead || b <= 0) return;
    this.burst();
    if (b >= 1) return;
    due.burn += dt * 170 * (Math.sin(Math.min(1, b * 1.05) * Math.PI) * .8 + .2);
    while (due.burn > 1) {
      due.burn -= 1;
      const v = souls.ending.surface(this.e), flake = r.f() < .22, q = s.spawn(flake ? 'flake' : 'px', v.x, Math.max(.03, v.y), v.z, flake ? .15 : r.f() < .35 ? .045 : .024);
      q.vx = (v.x - rig.bossChest.x) * .4 + r.n() * .4; q.vz = (v.z - rig.bossChest.z) * .4 + r.n() * .4; q.vy = r.f() < .3 ? 1.8 + r.f() * 2.2 : .7 + r.f() * 1.1; q.sway = .09; q.swayHz = .6; q.phase = r.f(); q.life = 1.3 + r.f() * 1.8; q.layer = 4;
      if (flake) { q.loop = true; q.from = r.f() * 4; q.fps = 9; q.fade = .3; q.whole = .5; } else { q.ramp = kit.R.gold; q.gain = 1.3; q.whole = 0; }
    }
    // small explosions run over him, in front of him, as every great enemy of an arcade ends
    if ((due.boom += dt * (4 + 9 * b)) <= 1 || b > .97) return;
    due.boom -= 1;
    const v = souls.ending.surface(this.e), k = .8 + r.f() * .9, size = 1.0 * k + .4;
    v.y = Math.max(v.y, size * .40);
    kit.blast(v, size, 5, 1.2, 18).under = false; kit.light(v, 2.4 * k, .3, 1.1, .5, .1); kit.puff(v.x, v.y, v.z, .9, r.n(), 1.1, r.n(), .8, .1, true);
    if (r.f() < .4) kit.big('burst_gold', v, 1.4 * k, 6, 1.3);
    if (r.f() < .5) kit.coins(v, UP, 2);
  }
}
