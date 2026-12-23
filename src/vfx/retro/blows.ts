/** What a moment of the fight sets off, once: the mace on the floor, steel on steel, steps, his magic, the roar, the end. */
import * as THREE from 'three/webgpu';
import type { GameEvents } from '../../core/events';
import type { Projectile } from '../../core/types';
import { struck } from '../../render/materials/retro.kit';
import type { Rig } from '../core/rig';
import { randCone, randDir } from '../core/util';
import { type Kit, TAU, UP, V } from './kit';
import type { RetroFloor } from './shapes';

/** a picture of light at the contact is gone after so many seconds of the wall clock, whatever the hit-stop does */
const FLASH = 48;

export class Blows {
  private readonly a = V(); private readonly b = V(); private readonly c = V(); private readonly d = V(); private readonly none = V();
  /** seconds since something struck him, by the wall clock */ private readonly hurt = { knight: 9, oswald: 9 };
  constructor(private readonly kit: Kit, private readonly rig: Rig, private readonly floor: RetroFloor, /** all that lives here and is afraid of him */ private readonly animals: { scare(): void }) {}

  clear(): void { this.hurt.knight = this.hurt.oswald = 9; }
  /** Who was struck is nothing but light for two pictures, then half of it for one more. Arcade machines did it that way, and one sees at once who paid */
  update(real: number): void {
    for (const who of ['knight', 'oswald'] as const) { const t = (this.hurt[who] += real); struck[who].value = t < .034 ? 1 : t < .052 ? .4 : 0; }
  }

  /* ------------------------------------------------------------ the mace meets the floor */
  /** `power` 1 = he strikes, 2 = he slams, which brings the shockwave */
  impact(at: THREE.Vector3, power: number): void {
    const { kit } = this, { r } = kit, slam = power > 1.5, S = 1 + power * .5, p = this.a.set(at.x, .05, at.z), h = this.b.set(at.x, .45 + .25 * power, at.z), e = kit.ctx.world.camera.matrixWorld.elements;
    for (const q of [kit.blast(h, .9 + .6 * power, 4, 1.2, 28), kit.star(h, 2.0 + 1.4 * power, 5, 1.3, 30), kit.light(h, 2.4 * S, .16, .9, .46, .10)]) q.wall = true;
    if (slam) { const q = kit.halo(h, 4.8, 5, 1.3, 20); q.from = 1; q.life = (q.strip.n - 1) / 20; q.wall = true; } else this.floor.pulse(at.x, at.z, .4, 15, .30);
    for (let i = 0; i < (slam ? 3 : 1); i++) { const side = i === 1 ? 1 : i ? -1 : 0; kit.pillar(p.x + e[0] * side, p.z + e[2] * side, (1.5 + power) * (i ? .62 : 1), 17, i ? .06 + .03 * i : 0); }
    kit.ring(at, 6 + 2 * power, .5 * S, .24 * S, .55 * S, 4.2 + 1.8 * power, .6, .95, true);
    if (slam) for (let i = 0; i < 5; i++) kit.puff(at.x + r.n() * .8 * S, .35 + r.f() * .5 * S, at.z + r.n() * .6 * S, .6 * S, r.n() * .8, 1.3 + r.f(), r.n() * .8, .7, .12 + .2 * r.f(), true).under = true;
    kit.sparks(p, UP, 22 + 18 * power, 1.05, 8 + 2.4 * power, 1.0, 'aureate', .026, .45, 13);
    kit.sparks(p, UP, 10 + 8 * power, 1.5, 11, .55, 'fire', .022, .5, 14);
    kit.embers(h, 16 + 14 * power, S, 2.6, 1.0, 2.2, 'aureate', .3);
    kit.glints(h, 3 + 3 * power, 1.7 * S, 'aureate', .6);
    if (slam) this.animals.scare();
  }
  shock(at: THREE.Vector3): void { const p = this.a.set(at.x, .6, at.z); this.kit.halo(p, 7.2, 5, 1.2, 15, .07); this.kit.light(p, 5, .2, .9, .46, .10); }

  /* ------------------------------------------------------------ steel on steel, steel on flesh */
  hit(e: GameEvents['hit']): void {
    const { kit } = this, p = this.a.copy(e.point), d = this.b.copy(e.dir), magic = e.kind === 'circlet' || e.kind === 'shockwave';
    if (e.target === 'boss') {
      this.hurt.oswald = 0;
      if (e.kind === 'circlet') kit.coins(p, UP, 6); else this.cut(p, d, e.kind === 'heavy');
      return;
    }
    const away = this.c.copy(d).multiplyScalar(-1); away.y += .3; away.normalize();
    if (e.outcome === 'parried') this.parried(p, away);
    else if (e.outcome === 'blocked') this.blocked(p, away, magic);
    else this.wound(p, d, magic);
  }
  /** The big moment: a flash at the shield that is over at once, and a great star behind both of them, in front of which he reels */
  private parried(p: THREE.Vector3, away: THREE.Vector3): void {
    const { kit } = this, f = kit.star(p, 1.8, 6, 1.4, 60), s = kit.star(p, 4.8, 4, 1.25, 15);
    f.wall = true; f.under = false; s.from = 1; s.life = 6 / 15;
    kit.halo(p, 4.8, 5, 1.2, 14, .02); kit.halo(p, 1.9, 5, 1.2, 14, .10, 'cyan').under = false; kit.light(p, 3.4, .2, 1.0, .72, .3);
    const q = kit.big('ting_aureate', p, 1.2, 7, 1.5, .10); q.fps = 16; q.life = 7 / 16;
    kit.sparks(p, away, 46, 1.35, 11, .9, 'gold', .026, .62, 11); kit.sparks(p, UP, 20, 1.9, 6.5, 1.2, 'gold', .034, .66, 10); kit.sparks(p, away, 12, .8, 14, 1.3, 'cyan', .026, .6, 11);
    kit.glints(p, 9, 1.25, 'aureate', .55, .6); kit.glints(p, 4, .9, 'cyan', .5, .5);
  }
  private blocked(p: THREE.Vector3, away: THREE.Vector3, magic: boolean): void {
    const { kit } = this, { r } = kit, q = kit.big(magic ? 'burst_aureate' : 'burst_steel', p, 1.15, 5, 1.0);
    q.fps = FLASH; q.wall = true; kit.light(p, 2.0, .12, .8, .5, .22);
    kit.sparks(p, away, magic ? 20 : 15, 1.5, 6.5, .5, magic ? 'aureate' : 'steel', .022, .4, 13);
    for (let i = 0; i < 2; i++) kit.puff(p.x + r.n() * .2, p.y + r.n() * .2, p.z + r.n() * .2, .45, away.x * 1.2 + r.n(), .2, away.z * 1.2 + r.n(), .8);
    if (magic) { kit.halo(p, 1.9, 5, 1.2, 18, 0, 'aureate').under = false; kit.glints(p, 5, .7, 'aureate', .35, .45); }
  }
  /** he is hurt: red and short */
  private wound(p: THREE.Vector3, d: THREE.Vector3, magic: boolean): void {
    const { kit } = this, { r } = kit, b = kit.big('burst_pink', p, 1.15, 5, 1.1), out = this.c.copy(d);
    this.hurt.knight = 0; b.fps = FLASH; b.wall = true; kit.light(p, 2.2, .12, 1, .16, .28);
    if (magic) { kit.halo(p, 2.2, 5, 1.2, 18, 0, 'aureate').under = false; kit.embers(p, 16, .4, 2, .5, 1.2, 'aureate'); }
    out.y += .3; out.normalize();
    for (let i = 0; i < 15; i++) {
      const v = randCone(this.d, out, .95, r), k = 2 + r.f() * 3.2, q = kit.s.spawn('px', p.x, p.y, p.z, r.f() < .4 ? .045 : .028);
      q.vx = v.x * k; q.vy = v.y * k + 1; q.vz = v.z * k; q.grav = 12; q.life = .5 + r.f() * .35; q.r = .80; q.g = .012; q.b = .09; q.whole = 0; q.layer = 4;
    }
    kit.sparks(p, out, 8, 1, 6, .4, 'steel');
  }
  guardBreak(at: THREE.Vector3): void {
    const { kit } = this, { r } = kit, p = this.a.copy(at), f = kit.star(p, 1.8, 6, 1.3, 60, 0, 'pink');
    f.wall = true; f.under = false; kit.star(p, 3.8, 4, 1.1, 17, 0, 'pink'); kit.halo(p, 3.8, 5, 1.2, 14, .03, 'pink'); kit.big('ting_gold', p, 1.2, 7, 1.4, .05); kit.light(p, 3, .16, 1.1, .25, .3);
    kit.sparks(p, UP, 26, 2.1, 7, .8, 'fire', .026, .5);
    for (let i = 0; i < 4; i++) kit.puff(p.x + r.n() * .3, p.y - .3 + r.n() * .3, p.z + r.n() * .3, .6, r.n() * 2.4, .4, r.n() * 2.4, .8);
  }
  /** the blade leaves a bright bow on the black plate, gold flies, a breath of dark smoke comes out of the armour */
  private cut(p: THREE.Vector3, d: THREE.Vector3, heavy: boolean): void {
    const { kit } = this, { r } = kit, k = heavy ? 1.5 : 1, m = kit.ctx.world.camera.matrixWorld.elements, x = d.x * m[0] + d.y * m[1] + d.z * m[2], y = d.x * m[4] + d.y * m[5] + d.z * m[6];
    const q = kit.big('cut_cyan', p, heavy ? 1.15 : .85, 6, 1.45), f = kit.big('burst_cyan', p, .95 * k, 5, 1.15);
    q.flip = x < 0; q.rot = Math.atan2(y, x) + (q.flip ? Math.PI : 0); q.fps = heavy ? 24 : 28; q.life = 7 / q.fps; f.fps = FLASH; f.wall = true;
    kit.light(p, 2.2 * k, .12, .3, .8, 1.3);
    if (heavy) { kit.star(p, 3.0, 5, 1.1, 24, 0, 'cyan'); kit.halo(p, 3.2, 5, 1.1, 16, .03, 'cyan'); const w = kit.big('ting_cyan', p, 1.3, 7, 1.5, .03); w.fps = 17; w.life = 7 / 17; }
    const o = this.c.copy(d).multiplyScalar(.7); o.y += .5; o.normalize();
    kit.sparks(p, o, heavy ? 26 : 15, 1.1, 7.5, .65, 'steel', .024, .5); kit.coins(p, o, heavy ? 8 : 4, heavy ? 1.2 : 1); kit.embers(p, heavy ? 14 : 8, .25, 2.2, .5, 1.0, 'cyan'); kit.glints(p, heavy ? 4 : 2, .6, 'cyan', .3, .4);
    for (let i = 0; i < (heavy ? 3 : 2); i++) kit.puff(p.x + r.n() * .25, p.y + r.n() * .25, p.z + r.n() * .25, .5 * k, d.x * 1.8 + r.n() * .8, .8 + r.f() * .5, d.z * 1.8 + r.n() * .8, .36, .04 * i, true);
  }
  /** he raises the shield to parry */
  ready(): void {
    const k = this.kit.ctx.world.player?.character; if (!k) return;
    k.worldPos('hand_l', this.a); const q = this.kit.big('glint_xl_cyan', this.a, .7, 5, 1.2, .08); q.fps = 18; q.life = 7 / 18;
  }

  /* ------------------------------------------------------------ feet and falls */
  /** the floor is wet: a little puff, no cloud */
  step(at: THREE.Vector3, speed: number): void {
    if (speed < 1.5) return;
    const { r } = this.kit, q = this.kit.s.spawn('dust_s', at.x + r.n() * .06, .09, at.z + r.n() * .06, .24 + .08 * r.f());
    q.vx = r.n() * .6; q.vy = .2; q.vz = r.n() * .6; q.drag = 2; q.fps = 13; q.life = 6 / 13; q.r = q.g = q.b = .62; q.alpha = speed > 4 ? .75 : .5; q.flip = r.f() < .5; q.layer = 0; q.whole = .5;
  }
  stomp(at: THREE.Vector3): void { this.kit.ring(at, 5, .3, .12, .44, 2, .2, .7); }
  thud(at: THREE.Vector3, boss: boolean, kind: GameEvents['thud']['kind']): void {
    const { kit } = this, knee = kind === 'kneel', k = (boss ? 1 : .62) * (knee ? .6 : 1);
    kit.ring(at, knee ? 6 : 9, .4 * k, .2 * k, .8 * k, 2.8 * k, .35, .85);
    kit.sparks(this.c.set(at.x, .08, at.z), UP, boss ? 12 : 6, 1.4, 4, .5, 'steel');
    if (!boss) return;
    if (!knee) this.floor.pulse(at.x, at.z, .3, 7, .35, .7);
    kit.coins(this.c.setY(.5), UP, knee ? 4 : 10);
  }

  /* ------------------------------------------------------------ his magic */
  conjure(p: Projectile): void {
    const { kit } = this;
    kit.big('ting_aureate', p.pos, 1.2, 6, 1.4).fps = 14;
    for (let i = 0; i < 16; i++) {
      const a = i / 16 * TAU, q = kit.s.spawn('px', p.pos.x + Math.cos(a) * .8, p.pos.y + kit.r.n() * .4, p.pos.z + Math.sin(a) * .8, .022);
      q.vx = -Math.sin(a) * 2.6; q.vz = Math.cos(a) * 2.6; q.to = p.pos; q.pull = 26; q.drag = 1.2; q.line = .04; q.life = .5; q.ramp = kit.R.aureate; q.gain = 1.4; q.whole = 0;
    }
  }
  shoot(p: Projectile): void { this.kit.big('burst_aureate', p.pos, 1.5, 5, 1.3).fps = 26; this.kit.halo(p.pos, 1.9, 5, 1.2, 18, 0, 'aureate').under = false; }
  shatter(p: GameEvents['circlet:burst']): void {
    const { kit } = this, { r } = kit, k = p.by === 'player' || p.by === 'boss' ? 1.25 : p.by === 'timeout' ? .7 : 1, at = this.a.copy(p.pos), back = this.b.copy(p.vel).multiplyScalar(-1);
    kit.big('shatter', at, 1.5, 6, 1.3); kit.big('burst_aureate', at, 1.9 * k, 5, 1.3).fps = 26; kit.halo(at, 3.0 * k, 5, 1.1, 18, .02, 'aureate'); kit.light(at, 2.8 * k, .2, 1.0, .58, .12);
    if (back.lengthSq() < .01) back.set(0, 1, 0);
    kit.sparks(at, back.normalize(), Math.round(18 * k), 1.6, 7, .7, 'aureate', .024, .5);
    for (let i = 0; i < 9; i++) {
      const d = randDir(this.d, r), v = 2 + r.f() * 2.6, q = kit.s.spawn('splinter', at.x, at.y, at.z, .16);
      q.vx = d.x * v; q.vy = Math.abs(d.y) * v + 1.2; q.vz = d.z * v; q.grav = 10; q.bounce = .5; q.from = r.f() * 4; q.fps = 14; q.life = .9 + r.f() * .7; q.fade = .3; q.gain = 1.2; q.layer = 4; q.whole = .5;
    }
    kit.glints(at, 6, .9, 'aureate', .4);
  }

  /* ------------------------------------------------------------ he drinks, he wakes, he roars, he falls */
  heal(): void {
    const { kit, rig } = this, p = rig.chest, q = kit.light(p, 3.8, 1.15, .16, .55, .85);
    kit.star(p, 2.6, 1, 1.0, 16, 0, 'cyan'); kit.halo(p, 3.2, 1, 1.0, 14, .05, 'cyan'); q.rays = 14; q.spin = .55; q.layer = .5; q.fade = .7; q.cover = .45;
  }
  /** a winking star in each eye */
  private eyes(ramp: string, size: number, gain: number, delay: number): void {
    for (const e of this.rig.eyes) { const q = this.kit.big(this.kit.sharp('glint', 16, e, size, '_' + ramp), this.none, size, 7, gain, delay); q.at = e; q.near = .22; q.soft = 0; q.fps = 9; q.life = 7 / 9; }
  }
  rise(tip: THREE.Vector3): void {
    for (const q of [this.kit.big('burst_aureate', this.none, 2.2, 5, 1.2, .2), this.kit.halo(tip, 3.6, 5, 1.1, 15, .25, 'aureate')]) { q.x = q.y = q.z = 0; q.at = tip; q.soft = 0; }
    this.eyes('pink', .5, 1.6, .5);
  }
  /** His second phase begins: rings of sound leave the helm, embers fly, the bats flee. The blow that ends the gesture brings its own fire */
  roar(): void {
    const { kit, rig } = this, h = this.b.addVectors(rig.eyes[0], rig.eyes[1]).multiplyScalar(.5);
    for (let i = 0; i < 4; i++) kit.halo(h, 3.4 + i * 1.6, 5, 1.2, 15, i * .16, i % 2 ? 'aureate' : 'fire').soft = .3;
    kit.star(h, 4.6, 4, 1.1, 13, 0, 'fire'); kit.light(h, 4.2, .5, 1.1, .3, .10); this.eyes('red', .6, 1.7, 0);
    kit.embers(h, 70, .7, 5.5, .8, 1.8, 'fire', .5, .026); kit.glints(rig.bossChest, 9, 1.7, 'aureate', .6);
    this.floor.pulse(rig.bossFeet.x, rig.bossFeet.z, .5, 13, .6); this.animals.scare();
  }
  /** The light leaves him: a sun behind the fallen giant, fire from the floor, and all his gold goes up into the air */
  burst(): void {
    const { kit } = this, p = this.a.copy(this.rig.bossChest); p.y = Math.max(p.y, 1.5);
    kit.star(p, 8.0, 6, 1.7, 9); kit.blast(p, 4.0, 5, 1.3, 13); kit.halo(p, 11, 5, 1.4, 9);
    for (let i = 0; i < 3; i++) { kit.pillar(p.x + (i === 1 ? 1.1 : i ? -1.1 : 0), p.z, i ? 4.4 : 7.5, 9, i * .08); kit.halo(p, 4 + i * 2.6, 5, 1.3, 11, i * .12); }
    const sun = kit.light(p, 10, 1.9, 1.1, .62, .16); sun.rays = 18; sun.spin = .4; sun.fade = .8; sun.layer = 3; sun.near = .2; sun.soft = 1.1; sun.cover = .3; kit.light(p, 11, 1.1, 1.3, .7, .2);
    kit.embers(p, 90, 1.6, 4, 1.2, 3.2, 'aureate', .3, .026); kit.glints(p, 22, 2.4, 'aureate', 1.4, .7); kit.coins(p, UP, 48, 2); this.floor.pulse(p.x, p.z, .4, 11, 1.0); this.animals.scare();
  }
}
