/** The souls look: composition and choreography. Every event of the fight becomes light, sparks, dust and stone here.
 *  Two rules hold for all blows. Light is a blink and stays small, what remains is matter: sparks that fall, stones that roll, cracks that cool. And nothing stands between the player and Oswald longer than that blink. */
import * as THREE from 'three/webgpu';
import type { GameEvents } from '../../core/events';
import type { Segment } from '../../core/types';
import type { SoulsTextures } from '../core/assets';
import type { Ctx } from '../core/ctx';
import type { Rig } from '../core/rig';
import type { Stage } from '../core/stage';
import type { N } from '../core/tsl';
import { SMOKE_BOX } from '../core/bounds';
import { rng } from '../core/util';
import type { Debris } from './debris';
import { F, Flares } from './flares';
import { GOLD } from './gold';
import { Impacts, Scar, Shockwave } from './ground';
import { MaceFx } from './mace';
import { DUSTY, Smoke, WISPY } from './smoke';
import { K, Sparks } from './sparks';
import { SwordFx } from './sword';
import { Circlets } from './circlets';
import { Eyes } from './eyes';
import { Ending, Potion } from './soul';
import { LockPoint, Marker } from './marker';
import { Drips, Fire, FogGate, Mist, Motes } from './air';
import { Wounds } from './wound';
import { CFG } from '../../core/config';

const UP = new THREE.Vector3(0, 1, 0), V = () => new THREE.Vector3(), WAVE = CFG.boss.shockwave;

// what a blow throws around. Constants, so that it allocates nothing
/** light that fades by the wall clock: the hit-stop shows the wound and not the flash */
const BLINK = { wall: true }, /** fire that is pressed flat: no higher than his knees */ LOW = { wall: true, rot: 0, aspect: .42 };
const CUT = {
  sparks: { speed: 10.5, angle: 1.15, life: .8, size: .0060, r: 20, g: 12, b: 5, spread: .05, bounce: .5, stretch: .021 }, sparksHeavy: { speed: 12.5, angle: 1.2, life: .95, size: .0060, r: 19, g: 11.5, b: 4.8, spread: .09, bounce: .55, stretch: .022 },
  chips: { spread: .12, up: 1.3, out: 3.6, life: .95, size: .011, r: 13, g: 6.2, b: 1.6 }, ghost: { spread: .2, up: .5, out: 2.2, life: 1.0, size: .0075, r: 1.0, g: 2.3, b: 4.6, cool: 0, curl: 3 },
  smoke: { spread: .16, size: .7, grow: 2, life: 1.1, up: .7, out: .5, r: .045, g: .042, b: .055, alpha: .6, upright: true, dir: V(), push: 1.4, drag: 2.2, curl: 1.2 },
};
const SLAM = {
  fountain: { speed: 0, angle: 1.0, life: 1.2, size: .0085, r: 14, g: 8.4, b: 2.9, spread: .3, bounce: .42, stretch: .020 }, spray: { speed: 0, angle: 1.5, life: .8, size: .0062, r: 12, g: 6.4, b: 1.7, spread: .34, bounce: .5, stretch: .022, grav: 14 },
  rise: { spread: 1.0, up: 1.1, out: 2.6, life: 3.0, size: .011, r: GOLD.gold[0], g: GOLD.gold[1], b: GOLD.gold[2], curl: 3.2 }, glimmer: { spread: 2.0, up: .35, life: 4.4, size: .009, r: GOLD.hot[0], g: GOLD.hot[1], b: GOLD.hot[2], curl: 1.6, flat: true, delay: 1.2 },
};
/** Dust is dark, lies low and is gone while he still pulls the mace out of the floor */
const DUST = {
  /** pushed outwards over the floor: thick for a moment, then it rolls away and thins out */ skirt: { spread: .12, size: .95, grow: 2.1, life: .75, up: .05, out: .12, r: .26, g: .228, b: .195, alpha: .5, low: .42, fall: 1.4, dir: V(), push: 8, drag: 3.6, curl: .5 },
  /** jumps up where the stone broke, and falls back at once */ plume: { spread: .3, size: .62, grow: 1.7, life: .42, up: 1.2, out: 1.0, r: .22, g: .2, b: .175, alpha: .8, low: .7, fall: .9, drag: 3.6 },
  /** hangs in the light of the coals, hardly there */ haze: { spread: 1.0, size: 1.1, grow: 1.8, life: 1.6, up: .05, out: .5, r: .16, g: .145, b: .125, alpha: .10, low: .34, drag: 1.2, delay: .15 },
  /** torn off by the front of the shockwave */ wave: { spread: .1, size: .55, grow: 2.4, life: .8, up: .1, out: .1, r: .19, g: .17, b: .145, alpha: .3, low: .45, fall: 1, dir: V(), push: 5, drag: 2.8 },
  step: { spread: .06, size: .4, grow: 2.4, life: .85, up: .14, out: .5, r: .42, g: .40, b: .38, alpha: .3, low: .55, flat: true }, body: { spread: .2, size: .4, grow: 2, life: .6, up: .1, out: .9, r: .20, g: .19, b: .18, alpha: .22, dir: V(), push: 1.6 },
};
/** stones. `slam` and `down` break them out of the floor, the others only make lie-about gravel jump */
const STONE = {
  slam: { chips: 90, rocks: 15, speed: 9.5, size: .25, spread: .75, up: .74, hot: 1 }, down: { chips: 52, rocks: 7, speed: 7, size: .14, spread: .45, up: .72, hot: .8 }, wave: { chips: 60, rocks: 5, speed: 2.7, size: .06, spread: 6.4, up: .9, from: .9, wave: WAVE.speed },
  shout: { chips: 56, rocks: 4, speed: 2.3, size: .06, spread: 4.8, up: .92, from: .5, wave: 9 }, parry: { chips: 14, rocks: 0, speed: 2.4, size: .05, spread: .7, up: .75, from: .15, wave: 6 }, fall: { chips: 48, rocks: 9, speed: 4.4, size: .12, spread: 1.2, up: .72 }, knee: { chips: 16, rocks: 1, speed: 2.4, size: .06, spread: .5, up: .55 }, stamp: { chips: 4, rocks: 0, speed: 1.3, size: .05, spread: .4, up: .9 },
};
const PARRY = {
  /** thin and white, thrown off the haft and off the rim of the shield as the crack of light runs along them */ run: { size: .0036, r: 26, g: 18.5, b: 9 },
  /** the crown that stays in the air through the slow motion and rains down */ rain: { speed: 9.5, angle: 1.15, life: 1.7, size: .0074, r: 24, g: 15.5, b: 6, spread: .05, bounce: .62, stretch: .030, grav: 9.5, drag: .7 }, glow: { spread: .2, up: .5, out: 3.0, life: 1.7, size: .008, r: 7, g: 4.8, b: 2, curl: 2.6 },
};
const SHIELD = {
  rim: { speed: 9, angle: .95, life: .6, size: .0066, r: 17, g: 8.8, b: 2.8, spread: .1, bounce: .4, stretch: .024, grav: 12, drag: .8 }, front: { speed: 7.5, angle: 1.5, life: .5, size: .0060, r: 11, g: 6, b: 2, spread: .1, bounce: .35, stretch: .022, grav: 13 }, /** the guard bursts open: iron on iron, all around */ burst: { speed: 12.5, angle: 2.2, life: 1.0, size: .0066, r: 20, g: 11, b: 3.8, spread: .14, bounce: .5, stretch: .024 },
};
const ARMOUR = { speed: 6.5, angle: 1.0, life: .45, size: .005, r: 12, g: 6.8, b: 2.6, spread: .08, bounce: .4 }, SCUFF = { speed: 3.2, angle: 1.4, life: .5, size: .0045, r: 8, g: 4.4, b: 1.5, spread: .4 };
/** gold splashes off the knight when magic hits him or his shield */
const SPLASH = { spread: .32, up: .6, out: 2.2, life: 1.3, size: .009, r: GOLD.gold[0], g: GOLD.gold[1], b: GOLD.gold[2] };
/** blood is nearly black, a breath of it hangs in the air for a moment */
const BLOOD = { spread: .06, size: .35, grow: 1.7, life: .4, up: .05, out: .5, r: .10, g: .008, b: .006, alpha: .4, dir: V(), push: 1.3, drag: 3 };
/** His roar in seconds since the gesture began (the times of his clip): the voice breaks out, breaks off */
const ROAR = { voice: .73, end: 1.75, rise: { spread: 2.4, up: 1.9, out: .5, life: 2.2, size: .010, r: GOLD.hot[0], g: GOLD.hot[1], b: GOLD.hot[2], curl: 3, flat: true, delay: .25 } };

export class SoulsSet {
  readonly group = new THREE.Group(); readonly sparks: Sparks; readonly dust: Smoke; readonly wisp: Smoke; readonly flares: Flares; readonly sword: SwordFx; readonly mace: MaceFx; readonly impacts: Impacts; readonly scar: Scar; readonly shock: Shockwave; readonly wounds: Wounds; readonly circlets: Circlets; readonly eyes: Eyes; readonly potion: Potion; readonly ending: Ending; readonly marker: Marker; readonly fire: Fire; readonly motes: Motes; readonly mist: Mist; readonly drips: Drips; readonly gate: FogGate; private passes: N[] = [];
  private a = V(); private b = V(); private c = V(); private f = V(); private q = V(); private line = V(); private eye = V(); private glare = V(); private seg: Segment = { base: V(), tip: V() }; private front = 0;
  /** While a hit-stop holds the fight, what is in the air flies on, or a shower of sparks turns into glass beads. How fast, and until when on the wall clock */ private drift = 0; private driftEnd = -1;
  /** seconds since he began to roar, -1 = he is silent. And what is due of the embers around him */ private roar = -1; private due = 0;
  /** light that stays on both bodies for a moment after a parry, 0..1, and where it stands */ private after = 0; private afterAt = V();

  constructor(private ctx: Ctx, private rig: Rig, private stage: Stage, private debris: Debris, lock: LockPoint, t: SoulsTextures) {
    this.group.name = 'vfx_souls'; this.group.userData.set = this; this.sparks = new Sparks(ctx, t.flow); this.dust = new Smoke(ctx, 'dust', 384, { a: t.dustA, b: t.dustB, box: SMOKE_BOX.smoke_burst, aspect: 1 }, DUSTY, t.flow, t.noise); this.wisp = new Smoke(ctx, 'wisp', 192, { a: t.wispA, b: t.wispB, box: SMOKE_BOX.smoke_wisp, aspect: 144 / 252 }, WISPY, t.flow, t.noise); this.flares = new Flares(ctx, t.noise, t.burst);
    this.sword = new SwordFx(ctx, rig, this.sparks, t.noise, t.flow); this.mace = new MaceFx(ctx, rig, this.sparks, this.dust, t.noise, t.flow); this.impacts = new Impacts(ctx, t); this.scar = new Scar(ctx, t); this.shock = new Shockwave(ctx, t, WAVE.height); this.wounds = new Wounds(ctx, t.noise);
    this.circlets = new Circlets(ctx, stage, this.sparks, this.flares, t.noise, t.flow); this.eyes = new Eyes(ctx, rig, t.noise); this.potion = new Potion(ctx, rig, stage, this.sparks, this.flares, t.noise); this.ending = new Ending(ctx, rig, stage, this.sparks, this.wisp, this.flares); this.marker = new Marker(ctx, lock);
    this.fire = new Fire(ctx, this.sparks, this.wisp, t); this.motes = new Motes(ctx); this.mist = new Mist(ctx, t.noise); this.drips = new Drips(this.sparks, this.flares); this.gate = new FogGate(ctx, rig, this.sparks, t.noise, t.flow);
    this.group.add(...this.fire.meshes, this.motes.mesh, this.mist.mesh, this.gate.mesh, this.circlets.rings, this.circlets.halos, this.circlets.trails, this.eyes.points, this.eyes.streaks, this.potion.helix, this.marker.mesh, this.impacts.mesh, this.scar.mesh, this.shock.floor, this.shock.curtain, this.wounds.mesh, this.dust.mesh, this.wisp.mesh, this.sparks.mesh, this.flares.mesh, this.sword.trail, this.sword.glow, this.mace.aura, this.mace.halo, this.mace.trail);
    const e = ctx; e.on('boss:impact', x => this.impact(x.point, x.power)); e.on('shockwave', x => this.wave(x.center)); e.on('hit', x => this.hit(x)); e.on('player:guardbreak', x => this.guardBreak(x.point)); e.on('player:step', x => this.step(x.point, x.speed)); e.on('boss:step', x => this.stamp(x.point));
    e.on('thud', x => this.fall(x.point, x.who === 'boss', x.kind)); e.on('boss:phase', x => { if (x.phase === 2) this.breathe(); }); e.on('boss:death', () => this.scar.die()); e.on('reset', () => this.clear());
  }
  async precompile(r: THREE.WebGPURenderer) { await r.compileComputeAsync([...this.sparks.ps.nodes, ...this.dust.ps.nodes, ...this.wisp.ps.nodes]); }
  clear() { this.sparks.ps.clear(); this.dust.ps.clear(); this.wisp.ps.clear(); this.flares.clear(); this.impacts.clear(); this.scar.clear(); this.wounds.clear(); this.sword.ribbon.reset(); this.mace.ribbon.reset(); this.eyes.ribbon.reset(); this.circlets.clear(); this.potion.clear(); this.ending.clear(); this.roar = this.driftEnd = -1; this.after = 0; }

  /** a hit-stop begins: everything in the air goes on with this much of its speed */
  private flyOn(speed: number) { this.drift = speed; this.driftEnd = this.ctx.w + .2; }
  /** a ring of dust that is pushed outwards over the floor. `from`: radius it starts with (m), `push`: m/s. `pale`: in the calm light of the torches dust shows because it is paler than the floor, in the fire of a blow because it is darker */
  private ring(at: THREE.Vector3, n: number, from: number, push: number, size: number, life: number, alpha: number, pale = 1.9) {
    const o = DUST.skirt, p = this.f, turn = rng.f(); o.push = push; o.size = size; o.life = life; o.alpha = alpha; o.r = .26 * pale; o.g = .228 * pale; o.b = .195 * pale; for (let i = 0; i < n; i++) { const a = (i + turn + rng.f() * .8) / n * 6.283, c = Math.cos(a), s = Math.sin(a); o.dir.set(c, .02, s); this.dust.puff(p.set(at.x + c * from, .1, at.z + s * from), 1, o); }
  }

  /* ------------------------------------------------------------ the mace meets the floor */
  private impact(at: THREE.Vector3, power: number) {
    const { flares: f, sparks: s, dust, stage } = this, heavy = power > 1.5, k = heavy ? 1.4 : 1, p = this.a.set(at.x, .04, at.z), low = this.b.set(at.x, .3, at.z); this.flyOn(.3);
    this.impacts.add(at.x, at.z, 1.35 + 1.75 * power, power, 1); stage.ripple(p, .010 + .014 * power, 1.1 + .7 * power, .5);
    // a white core for the length of a blink, and fire that the head presses out sideways
    f.add(F.star, low, 2.4, 1.4, .48, .10, .5 * k, 1.5 * k, BLINK); f.add(F.glow, low, .40, .21, .055, .15, .8 * k, 1.9 * k, BLINK); f.add(F.burst, low, .30, .25, .20, .30 + .06 * power, .8 * k, 2.3 * k, LOW);
    // sparks: a hot fountain, and a flat spray that skids over the stone
    SLAM.fountain.speed = 8.5 + 4 * power; SLAM.spray.speed = 11 + 3 * power; s.sparks(p, UP, 80 + 70 * power, SLAM.fountain); s.sparks(p, UP, 90 + 60 * power, SLAM.spray); s.embers(low, 40 + 50 * power, SLAM.rise); s.embers(p, 20 + 24 * power, SLAM.glimmer);
    this.ring(p, heavy ? 40 : 28, .3 * k, 5.5 + 2.2 * power, 1.05 * k, .85 + .1 * power, 1.5, 1); dust.puff(p, heavy ? 10 : 5, DUST.plume); dust.puff(p, heavy ? 6 : 4, DUST.haze); this.debris.burst(p, heavy ? STONE.slam : STONE.down);
  }
  /** the ring of fire runs out from the crater, and whatever lies about on the floor jumps when it comes by */
  private wave(at: THREE.Vector3) { this.front = .4; this.debris.burst(this.a.set(at.x, .02, at.z), STONE.wave); }
  /** sparks and dust that the front tears out of the floor */
  private feedWave(dt: number) {
    const w = this.ctx.world.combat?.shockwaves; if (!w || dt <= 0) return; for (let j = 0; j < w.length; j++) { const s = w[j]; if (!s.alive) continue; const n = Math.ceil(s.radius * 260 * dt), fade = 1 - .6 * s.radius / s.maxRadius;
      for (let i = 0; i < n; i++) { const a = rng.f() * 6.283, c = Math.cos(a), q = Math.sin(a), k = (.5 + .8 * rng.f()) * fade, up = 1.2 + rng.f() * 3.4, out = 3 + rng.f() * 6; this.sparks.ps.emit(s.center.x + c * s.radius, .04, s.center.z + q * s.radius, c * out, up, q * out, .35 + rng.f() * .5, 11 * k, 6 * k, 1.7 * k, .004 + rng.f() * .005, K.spark, .9, 1.4, 12, rng.f(), .022, 0, .4, .5); }
      this.front += n * .055; while (this.front > 1) { this.front -= 1; const a = rng.f() * 6.283, o = DUST.wave, r = s.radius - .25; o.dir.set(Math.cos(a), .05, Math.sin(a)); o.alpha = .3 * fade; this.dust.puff(this.c.set(s.center.x + o.dir.x * r, .12, s.center.z + o.dir.z * r), 1, o); } }
  }

  /* ------------------------------------------------------------ steel on steel, steel on flesh */
  /** flash of a blow. It stands `off` metres away from the body it belongs to: far enough that the armour is lit and not burnt out, near enough that it stays the light of this one place */
  private flash(p: THREE.Vector3, body: THREE.Vector3, cd: number, half: number, r: number, g: number, b: number, off = .75) { const q = this.f.set(p.x - body.x, 0, p.z - body.z), l = q.length(); if (l > .01) q.multiplyScalar(off / l); else q.set(0, 0, 0); this.stage.bang(q.add(p), cd, half, r, g, b, off * .25); }
  private hit(e: GameEvents['hit']) {
    const p = this.a.copy(e.point), d = this.b.copy(e.dir); this.flyOn(e.outcome === 'parried' ? .35 : 1); if (e.target === 'boss') { if (e.kind !== 'circlet') this.cut(p, d, e.kind === 'heavy'); return; }
    if (e.outcome === 'parried') this.parry(p, d); else if (e.outcome === 'blocked') this.block(p, d, e.kind); else this.hurt(p, d, e.kind);
  }
  /** The reward of the whole fight. Everything stops, a crack of white gold runs from the shield up the haft and round the rim, both of them stand in its light, and then it rains sparks for as long as time is slow */
  private parry(p: THREE.Vector3, d: THREE.Vector3) {
    const { flares: f, sparks: s, stage, rig, seg } = this, { player, boss, camera } = this.ctx.world, bone = player.character.bones.shield_l, out = this.c.copy(d).setY(0).negate().normalize(); this.flash(p, rig.chest, 130, .07, 1, .84, .54); stage.ripple(p, .017, 1.5, .4); this.after = 1; this.afterAt.copy(p).addScaledVector(out, .35).setY(p.y + .3);
    // the head of the mace and the shield hide the place where they meet: the light stands half a metre before it, drawn smaller by the same measure
    const far = camera.position.distanceTo(p), z = Math.max(.5, 1 - .6 / Math.max(far, 1.2)), g = this.glare.copy(camera.position).sub(p).setLength(.6).add(p); f.add(F.star, g, 6.5, 4.7, 2.3, .14, .7 * z, 1.9 * z, BLINK); f.add(F.glow, g, 1.3, .9, .4, .2, .5 * z, 1.7 * z, BLINK);
    // along the mace, from where it struck down to his hands. `rig` saw it before this blow, so its place is asked for once more
    boss.character.weapon(seg); const { r, g: G, b, size } = PARRY.run, dir = this.line.subVectors(seg.tip, seg.base), len = dir.length(); dir.multiplyScalar(1 / len); const at = Math.min(len, Math.max(0, this.q.subVectors(p, seg.base).dot(dir)));
    for (let i = 0; i < 130; i++) { const h = rng.f(), x = i < 26 ? h * (len + .15 - at) : -h * (at + .75), y = at + x, k = .5 + rng.f(), v = this.eye.set(rng.n(), rng.n(), rng.n()).multiplyScalar(6), run = Math.sign(x) * (1.5 + 2.5 * rng.f());
      s.ps.emit(seg.base.x + dir.x * y, seg.base.y + dir.y * y, seg.base.z + dir.z * y, v.x + dir.x * run, v.y + dir.y * run + 1.2, v.z + dir.z * run, .22 + .4 * rng.f(), r * k, G * k, b * k, size * k, K.spark, .85, 1.6, 10, rng.f(), .017, 0, .5, .5, -1, 0, 0, 1, Math.abs(x) / 24); }
    const q = this.q.set(p.x, 0, p.z); this.ring(q, 30, .4, 7.5, .95, .8, .8); this.debris.burst(q, STONE.parry);
    // round the shield: a crown in the plane of it, so it stands between the two and hides neither
    const X = this.b, Y = this.eye, Z = this.f.copy(out); if (bone) { X.set(1, 0, 0).transformDirection(bone.matrixWorld); Y.set(0, 1, 0).transformDirection(bone.matrixWorld); Z.set(0, 0, 1).transformDirection(bone.matrixWorld); this.wounds.add(player.character, p, dir, Z, .5, .34, .3, bone); } else { Y.copy(UP); X.crossVectors(UP, out); }
    for (let i = 0; i < 240; i++) { const a = rng.f() * 6.283, c = Math.cos(a), t = Math.sin(a), h = rng.f(), k = .35 + 1.3 * h * h, v = 3 + 13 * Math.pow(rng.f(), 1.4), w = .8 + 2.4 * rng.f(), x = c * .26, y = t * .36;
      s.ps.emit(p.x + X.x * x + Y.x * y, p.y + X.y * x + Y.y * y, p.z + X.z * x + Y.z * y, (X.x * c + Y.x * t) * v + Z.x * w, (X.y * c + Y.y * t) * v + Z.y * w + .8, (X.z * c + Y.z * t) * v + Z.z * w, .4 + .9 * rng.f(), r * k, G * k, b * k, size * (.55 + k), K.spark, .9, 1.1, 10, rng.f(), .008 + .018 * rng.f(), 0, .55, .5, -1, 0, 0, 1, .035 * rng.f()); }
    out.multiplyScalar(.45).setY(1).normalize(); s.sparks(p, out, 70, PARRY.rain); s.embers(p, 40, PARRY.glow);
  }
  /** Dull and short: the shield swallows it. The player stands behind the shield, so most of the sparks leave along its face and fly out past the rim on both sides. The blow goes through him into the floor */
  private block(p: THREE.Vector3, d: THREE.Vector3, kind: string) {
    const { flares: f, sparks: s } = this, gold = kind === 'circlet' || kind === 'shockwave', back = this.c.copy(d).negate(); back.y += .1; back.normalize(); this.flash(p, this.rig.chest, gold ? 24 : 18, .045, 1, .70, .36);
    f.add(F.star, p, 2.4, 1.4, .55, .10, .35, .8, BLINK); f.add(F.glow, p, 1.0, .55, .2, .14, .35, 1.0, BLINK); const side = this.line.crossVectors(UP, back).normalize(), q = this.q; for (let i = 0; i < 2; i++) { s.sparks(q.copy(p).addScaledVector(side, .2), side, 48, SHIELD.rim); side.negate(); } s.sparks(p, back, 34, SHIELD.front); s.sparks(q.copy(p).setY(p.y + .25), UP, 22, SHIELD.rim);
    this.ring(this.rig.feet, 12, .2, 3.4, .6, .6, .5); if (gold) s.embers(p, 22, SPLASH);
  }
  /** the arm with the shield is torn aside: much more iron than at a block, and he is pushed back over the floor */
  private guardBreak(at: THREE.Vector3) {
    const p = this.a.copy(at), { flares: f, sparks: s, stage } = this; this.flash(p, this.rig.chest, 36, .05, 1, .66, .34); stage.ripple(p, .013, 1.2, .38); f.add(F.star, p, 3.4, 1.9, .7, .11, .45, 1.1, BLINK); f.add(F.glow, p, 1.5, .8, .28, .18, .4, 1.3, BLINK);
    s.sparks(p, UP, 230, SHIELD.burst); s.embers(p, 34, CUT.chips); this.ring(this.rig.feet, 22, .3, 5.5, .8, .75, .8); this.debris.burst(this.rig.feet, STONE.knee);
  }
  /** Iron cuts iron: sparks along the way of the blade, a glowing scar on the plate, and something dark leaks out of him. The light is a blink */
  private cut(p: THREE.Vector3, d: THREE.Vector3, heavy: boolean) {
    const { flares: f, sparks: s, wisp, stage, rig } = this, k = heavy ? 1.5 : 1, cam = this.ctx.world.camera.position, eye = this.eye.copy(cam).sub(p).normalize(), out = this.c.subVectors(rig.chest, p).setY(0).normalize(); out.y = .2; this.wounds.add(this.ctx.world.boss.character, p, d, out.normalize(), heavy ? .9 : .52, heavy ? .6 : .32, .6);
    // sparks go where the blade goes, but off the plate: what flew into him would be seen by nobody
    const axis = this.line.copy(d).addScaledVector(out, -d.dot(out)).normalize().multiplyScalar(.75).addScaledVector(out, .6); axis.y += .35; axis.normalize();
    // The sparks start a hand's breadth in front of the armour and the light half a metre: such a flash glares over an arm or a tasset that hangs in front of the place, instead of being cut to pieces by it. It is drawn smaller by the same measure, so nothing changes on the screen
    p.addScaledVector(eye, .2); const g = this.glare.copy(p).addScaledVector(eye, .4), z = k * Math.max(.5, 1 - .4 / Math.max(cam.distanceTo(p), .8));
    this.flash(p, rig.bossChest, heavy ? 7 : 4, .045, .72, .86, 1, .4); if (heavy) stage.ripple(p, .012, 1.2, .32); f.add(F.star, g, 2.6, 3.1, 4.0, .10, .28 * z, .62 * z, BLINK); f.add(F.glow, g, .42 * k, .72 * k, 1.15 * k, .15, .3 * z, .88 * z, BLINK);
    s.sparks(p, axis, heavy ? 190 : 110, heavy ? CUT.sparksHeavy : CUT.sparks); if (heavy) s.embers(p, 16, CUT.chips);
    s.embers(p, heavy ? 22 : 10, CUT.ghost); const w = CUT.smoke; w.size = .7 * k; w.dir.copy(d); wisp.puff(p, heavy ? 4 : 2, w);
  }
  /** restrained: iron sparks off his plates, some fine dark drops, no two alike, and a breath of red */
  private hurt(p: THREE.Vector3, d: THREE.Vector3, kind: string) {
    const { flares: f, sparks: s } = this, gold = kind === 'circlet' || kind === 'shockwave', o = this.c.copy(d); this.flash(p, this.rig.chest, gold ? 22 : 10, .045, 1, .6, .3); f.add(F.glow, p, .85, .4, .13, .14, .3, .85, BLINK); o.y += .25; o.normalize(); s.sparks(p, o, 30, ARMOUR); if (gold) s.embers(p, 30, SPLASH);
    for (let i = 0; i < 26; i++) { const v = 1.2 + rng.f() * 3.6, u = rng.f(), k = .5 + rng.f(); s.ps.emit(p.x + rng.n() * .16, p.y + rng.n() * .16, p.z + rng.n() * .16, o.x * v + rng.n() * 1.8, o.y * v + rng.f() * 1.6, o.z * v + rng.n() * 1.8, .4 + rng.f() * .5, .13 * k, .007 * k, .005 * k, .003 + u * u * u * .016, K.drop, 0, .8, 11, rng.f(), .008 + .006 * rng.f(), 0, 0, .7, -1, 0, 0, 1); }
    BLOOD.dir.copy(d); this.dust.puff(p, 2, BLOOD); DUST.body.dir.copy(d); this.dust.puff(p, 2, DUST.body);
  }

  /* ------------------------------------------------------------ feet and falling bodies */
  private step(at: THREE.Vector3, speed: number) { const k = Math.min(1, speed / 5), o = DUST.step; if (k < .3) return; o.size = .3 + .14 * k; o.alpha = .3 * k; this.dust.puff(this.a.set(at.x, .05, at.z), 2, o); }
  /** half a ton in every step: the grit around his boot jumps */
  private stamp(at: THREE.Vector3) { this.ring(at, 9, .16, 2.6, .55, .6, .42); this.debris.burst(at, STONE.stamp); }
  /** a knee or a whole body in armour hits the floor. The dust runs out from under it and leaves the body free */
  private fall(at: THREE.Vector3, boss: boolean, kind: GameEvents['thud']['kind']) {
    const p = this.a.set(at.x, .06, at.z), whole = kind !== 'kneel', k = (boss ? 1 : .55) * (whole ? 1 : .6); this.ring(p, Math.round(12 + 14 * k), whole ? .5 * k + .15 : .15, 2.2 + 4.2 * k, .55 + .6 * k, .6 + .35 * k, .6 + .7 * k);
    if (boss && whole) this.stage.ripple(p, .010, .9, .35); this.debris.burst(p, boss && whole ? STONE.fall : boss ? STONE.knee : STONE.stamp); SCUFF.spread = .5 * k; this.sparks.sparks(p, UP, Math.round(24 * k), SCUFF);
  }

  /* ------------------------------------------------------------ half of his life is gone */
  /** he draws breath: gold creeps through the joints of the floor towards him, embers are sucked in */
  private breathe() { this.roar = this.due = 0; this.impacts.roar(this.rig.bossFeet.x, this.rig.bossFeet.z); }
  /** his voice breaks out: a wall of air runs over the floor, everything loose jumps, the cracks tear open and throw their embers up */
  private shout() {
    const { rig, stage, sparks: s } = this, p = this.a.copy(rig.bossFeet).setY(.05); stage.ripple(rig.bossChest, .019, 1.9, .7); stage.bang(p, 70, .10, 1, .60, .2, .9); this.ring(p, 44, .8, 12, 1.25, .95, 1.1); this.debris.burst(p, STONE.shout); s.embers(p, 130, ROAR.rise); SLAM.spray.speed = 9; s.sparks(p, UP, 70, SLAM.spray);
  }
  private rage(dt: number) {
    if (this.roar < 0) return; const { rig, stage } = this, was = this.roar, t = (this.roar += dt), h = rig.fury(), c = rig.bossChest, p = rig.bossFeet; if (!rig.bossAlive || t > 3) { this.roar = -1; return; }
    this.sparks.ps.attractors[5].set(c.x, c.y, c.z, .5); if (was < ROAR.voice && t >= ROAR.voice) this.shout(); if (t > .2 && 30 * h > stage.glow) { stage.glow = 30 * h; stage.glowPos.set(p.x, .5, p.z); }
    this.due += dt * (t < ROAR.voice ? 260 * h : t < ROAR.end ? 90 : 0); for (; this.due > 1; this.due--) {
      const a = rng.f() * 6.283, r = t < ROAR.voice ? 1.2 + 2.6 * rng.f() : .5 + 2.6 * rng.f(), x = Math.cos(a), z = Math.sin(a), g = rng.f() < .4 ? GOLD.hot : GOLD.gold, k = .6 + .8 * rng.f(), inward = t < ROAR.voice;
      this.sparks.ps.emit(p.x + x * r, .05 + (inward ? rng.f() * 1.6 : 0), p.z + z * r, inward ? -z * 1.6 : 0, inward ? .2 : 1.4 + 2.2 * rng.f(), inward ? x * 1.6 : 0, inward ? .8 : 1.2 + rng.f(), g[0] * k, g[1] * k, g[2] * k, .006 + .007 * rng.f(), inward ? K.spark : K.ember, .6, inward ? 1.4 : .9, inward ? 0 : -.4, rng.f(), .02, 2.6, 0, .4, inward ? 5 : -1, inward ? 15 : 0, 0, 1); }
  }

  update(dt: number, real: number, visible: boolean) {
    const { ctx, passes, stage } = this, own = dt > 0 ? dt : ctx.world.paused || ctx.w > this.driftEnd ? 0 : real * this.drift; this.sword.update(dt, own); this.mace.update(dt); this.scar.update(dt, this.mace.scraping > 0, this.mace.contact); this.impacts.update(dt, this.rig.fury()); this.shock.update(); this.feedWave(dt); this.wounds.update(); this.circlets.update(dt); this.eyes.update(dt); this.potion.update(dt); this.ending.update(dt); this.rage(dt);
    if (this.after > .02) { this.after *= Math.exp(-4.5 * real); const cd = 46 * this.after; if (cd > stage.glow) { stage.glow = cd; stage.glowPos.copy(this.afterAt); } }
    this.marker.update(); this.fire.update(dt); this.gate.update(dt); (this.mist.uGate.value as THREE.Vector4).set(0, this.gate.z, this.gate.uK.value as number, this.gate.w * .5); this.mist.update(dt); this.drips.update(dt); this.flares.update(); if (visible && own !== dt) this.debris.update(own);
    passes.length = 0; this.sparks.ps.update(own, passes, visible); this.dust.ps.update(own, passes, visible); this.wisp.ps.update(own, passes, visible); if (passes.length) ctx.world.renderer.compute(passes);
  }
}
