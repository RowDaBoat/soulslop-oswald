/** Listens to the game and decides what is heard. One place for the whole sound design: which event, which layers, how loud, what steps back for it. */
import { CFG } from '../core/config';
import { ENDING } from '../core/config.ending';
import type { GameEvents } from '../core/events';
import { clamp, ramp } from '../core/math';
import type { ClipEvent, IAnimator, Segment, StyleName, World } from '../core/types';
import type { Engine, Loop, Spot } from './engine';
import type { Score } from './score';

/** below this share of his health the knight hears his own heart */
const FEAR = .32;
/** something that is heard so many seconds after the flow has changed */
type Cue = [number, () => void];

export class Director {
  private combo = 0; private drag: Loop | null = null; private readonly mace: Spot = { x: 0, y: 0, z: 0 }; private readonly seg: Segment | null = null;
  private readonly rings = new Map<number, Loop>(); private torches: Loop[] = []; private fire: Loop | null = null;
  /** what is still to come in an ending, and the clock for it. It stands still in a pause, like everything else that belongs to an ending */
  private plan: Cue[] = []; private since = 0;
  private beatAt = 0; private dripAt = 3; private chainAt = 9; private groanAt = 21; private clock = 0; private seed = 99;

  constructor(private w: World, private e: Engine, private score: Score, makeSegment: () => Segment) { this.seg = makeSegment(); }

  private chance(p: number) { this.seed = Math.imul(this.seed ^ this.seed >>> 15, 0x2c1b3c6d) + 0x6d2b79f5 | 0; return ((this.seed ^ this.seed >>> 13) >>> 0) / 4294967296 < p; }
  private between(a: number, b: number) { this.chance(0); return a + (b - a) * (((this.seed ^ this.seed >>> 11) >>> 0) / 4294967296); }
  private get boss(): Spot { return this.w.boss.character.root.position; }

  private get pace() { return this.w.boss.phase === 2 ? CFG.boss.rage.attackSpeed : 1; }
  /** the next mark of this kind in a clip, seconds in the clip */
  private mark(a: IAnimator, clip: string, n: ClipEvent['n'], from: number): number | undefined { return a.has(clip) ? a.meta(clip).events.find(e => e.n === n && e.t > from - .02)?.t : undefined; }
  /** Seconds from now until the weapon meets somebody, so that a swing is loudest just then, however the animation is timed.
   *  @param share how far into the stretch in which the weapon hurts: about the middle, later when it comes down from above */
  private strike(a: IAnimator, pace: number, share: number, otherwise: number): number {
    const t = a.clipTime, on = a.clip ? this.mark(a, a.clip, 'hit_on', t) : undefined, off = on === undefined ? undefined : this.mark(a, a.clip!, 'hit_off', on);
    return on === undefined || off === undefined || on - t > .6 ? otherwise : (on + (off - on) * share - t) / pace;
  }

  /** sound may be switched on in the middle of the game: catch up with what is going on */
  start(): void {
    const { w } = this; this.light(); this.score.enter(w.flow, w.flow); if (w.flow === 'fight' && w.boss.phase === 2) this.score.rage();
    for (const p of w.combat?.projectiles ?? []) if (p.alive) this.ring(p.id, p.pos, p.phase === 'held');
  }

  /** The sounds of the other look are here now: what runs in both looks at once gets its second half */
  join(style: StyleName): void { this.light(); this.score.join(style); }
  private light(): void {
    for (const t of this.torches) t.stop(1.6);
    this.torches = this.w.arena.data.torches.filter(t => t.kind !== 'candle').map(t => this.e.loop('torch', { at: { x: t.pos[0], y: t.pos[1], z: t.pos[2] }, db: t.kind === 'brazier' ? 3 : 0, pitch: this.between(-1.5, 1.5), fade: 1.2 }));
  }

  /* ------------------------------------------------------------- the two endings */

  /**
   * The blow stands alone. Oswald's cry breaks off in the hall, then there is nothing but iron on stone: his knees, his mace, see 'thud' and 'boss:drag'. He falls on his face, and with
   * that the light bursts out of him on the great hit of the music. He burns away under it, and what he was goes over to the knight.
   */
  private won(): Cue[] {
    const { e, boss, score } = this, E = ENDING.victory;
    return [
      [1, () => e.hush('b_death', 1.2)],
      [E.hit - score.lead('victory'), () => score.sting('victory', E.hit - this.since)],
      [E.burst - .6, () => { e.play('mace_whoosh', { at: boss, meet: .56, pitch: -7, db: -4 }); }],          // the air that so big a body pushes away
      [E.burst, () => { e.play('shockwave', { at: boss, pitch: -2, db: -3 }); e.play('circlet_burst', { at: boss, pitch: -6 }); this.fire = e.loop('torch', { at: boss, db: 16, pitch: -4, fade: .3 }); }],
      [E.burst + .42, () => { e.play('b_plate', { at: boss, db: 3 }); }], [E.burst + .95, () => { e.play('b_plate', { at: boss, db: 0 }); }],
      [E.burnt - .7, () => { e.play('heal', { pitch: -5, db: -7 }); }], [E.burnt, () => this.fire?.stop(1.4)],
    ];
  }
  /** The knight falls. The march drowns, his heart beats twice more, he lies on the stones. Then the great hit under the words, and Oswald laughs */
  private lost(): Cue[] {
    const { e, score } = this, E = ENDING.defeat;
    return [
      [.75, () => { e.play('heart', { db: -1 }); }], [1.75, () => { e.play('heart', { db: -6, pitch: -1 }); }],
      [E.hit - score.lead('defeat'), () => score.sting('defeat', E.hit - this.since)], [E.laugh, () => { e.play('b_laugh', { at: this.boss, db: 2 }); e.duck(-4, 2.6, 1.6); }],
    ];
  }

  readonly on: { [K in keyof GameEvents]?: (e: GameEvents[K]) => void } = {
    /* ------------------------------------------------------------- the knight */
    'player:attack': ({ kind, combo }) => {
      const { e } = this; this.combo = combo;
      e.play('cloth'); e.play('plate', { delay: .06 });
      if (kind === 'heavy') e.play('p_heavy', { delay: .1 }); else if (combo === 2 || this.chance(.5)) e.play('p_effort', { delay: .05 });
    },
    'player:whoosh': ({ kind }) => { this.e.play(kind === 'heavy' ? 'sw_heavy' : 'sw_light', { meet: this.strike(this.w.player.character.animator, 1, .4, .12), pitch: this.combo === 2 ? -1.2 : 0, db: this.combo === 2 ? 1 : 0 }); },
    'player:trail': ({ on, kind }) => { if (on) this.e.play('sw_ghost', { pitch: kind === 'heavy' ? -3 : 0, db: kind === 'heavy' ? 2 : 0 }); },
    'player:block': ({ on }) => { this.e.play(on ? 'shield_up' : 'shield_down'); this.e.play('plate', { db: -2, delay: .05 }); },
    'player:parry': () => { this.e.play('parry_try'); this.e.play('cloth'); },
    'player:guardbreak': ({ point }) => { const { e } = this; e.play('guard_break', { at: point }); e.play('p_hurt', { delay: .14, pitch: -.5 }); e.duck(-7, .22, .9); },
    'player:drink': ({ phase }) => {
      const { e } = this;
      if (phase === 'start') {
        // the flask reaches his mouth a little before the potion works
        const at = (this.mark(this.w.player.character.animator, 'drink', 'drink', 0) ?? .9) / CFG.player.drinkPace;
        e.play('uncork', { delay: Math.min(.12, at * .15) }); e.play('drink', { delay: Math.max(.2, at - .55) });
      } else if (phase === 'heal') e.play('heal'); else if (phase === 'empty') e.play('flask_empty'); else e.play('flask_drop');
    },
    'player:step': ({ point, speed }) => {
      const run = ramp(speed, 1.4, 4.4); this.e.play('step', { at: point, db: -6 + 6 * run }); if (this.chance(.35 + .4 * run)) this.e.play('plate', { db: -5 + 5 * run, delay: .02 });
    },
    'player:exhausted': () => { this.e.play('p_breath'); },
    'player:death': () => { const { e } = this; e.play('p_death', { delay: .06 }); e.play('plate', { delay: .3 }); },

    /* ----------------------------------------------------------------- Oswald */
    'boss:telegraph': ({ attack }) => {
      const { e, boss } = this;
      // the warning grows until the weapon starts to move
      if (attack === 'circlet') e.play('tell_circlet', { at: boss, follow: true });
      else e.play(attack === 'mace_heavy' ? 'tell_heavy' : 'tell_light', { at: boss, follow: true, meet: (this.mark(this.w.boss.character.animator, attack, 'whoosh', 0) ?? 1.6) / this.pace });
      e.play('b_plate', { at: boss, delay: .05 });
      if (attack === 'mace_heavy' || this.chance(.7)) e.play('b_grunt', { at: boss, delay: attack === 'circlet' ? .1 : .18, pitch: attack === 'mace_heavy' ? -1.5 : 0, db: attack === 'mace_heavy' ? 2 : 0 });
    },
    'boss:whoosh': ({ kind }) => {
      const { e, boss } = this, meet = this.strike(this.w.boss.character.animator, this.pace, kind === 'mace_down' || kind === 'mace_slam' ? .56 : .4, .35);
      if (kind === 'mace_circle') e.play('mace_circle', { at: boss, follow: true, meet }); else e.play('mace_whoosh', { at: boss, follow: true, meet, pitch: kind === 'mace_slam' ? -3 : kind === 'mace_up' ? 1.2 : 0, db: kind === 'mace_slam' ? 2 : 0 });
    },
    'boss:trail': ({ on, kind }) => { if (on) this.e.play('mace_glow', { at: this.boss, follow: true, pitch: kind === 'mace_slam' ? -4 : kind === 'mace_circle' ? 2 : 0 }); },
    'boss:impact': ({ point, kind, power }) => {
      const { e } = this;
      if (kind === 'mace_slam' || power > 1.5) { e.play('mace_slam', { at: point }); e.duck(-9, .3, 1.3); return; }
      e.play('mace_hit', { at: point }); if (this.w.boss.state !== 'roar') e.duck(-4.5, .12, .6);              // in the roar the choir comes in with this blow
    },
    'boss:drag': ({ on }) => {
      this.drag?.stop(.16); this.drag = null; if (!on) return;
      this.follow(); this.drag = this.e.loop('mace_drag', { at: this.mace, follow: true, fade: .06 });
    },
    'boss:step': ({ point }) => { this.e.play('b_step', { at: point }); if (this.chance(.6)) this.e.play('b_plate', { at: this.boss, delay: .05 }); },
    'boss:stagger': ({ point }) => { const { e, boss } = this; e.play('b_stagger', { at: boss, delay: .1 }); e.play('b_plate', { at: point, delay: .2, db: 4 }); },
    'boss:rise': () => {
      // iron, a horn that climbs under the ground, and he roars. Then a breath of silence: the music waits for the fight
      const { e, boss } = this, a = this.w.boss.character.animator, d = a.has('rise') ? a.meta('rise').duration : 3, left = Math.max(.4, d - (a.clip === 'rise' ? a.clipTime : 0));
      for (const k of [0, .22, .45]) e.play('b_plate', { at: boss, delay: .1 + left * k, db: 5 });
      e.play('tell_heavy', { at: boss, pitch: -5, db: -3 }); e.play('b_roar', { at: boss, delay: Math.max(.15, left * .3), index: 0 });
    },
    'boss:phase': ({ phase }) => {
      if (phase !== 2) return;
      // he draws breath, roars, and strikes the floor. His clip knows when
      const { e, boss } = this, a = this.w.boss.character.animator, t = a.clip === 'roar' ? a.clipTime : 0, breath = Math.max(.1, (this.mark(a, 'roar', 'whoosh', 0) ?? .3) - t), blow = this.mark(a, 'roar', 'impact', 0);
      e.play('tell_heavy', { at: boss, follow: true, meet: breath, pitch: -3, db: -3 }); e.play('b_roar', { at: boss, delay: breath - .04, index: 1, db: 2 });
      this.score.rage(blow === undefined ? undefined : blow - t);
    },
    'boss:death': () => { this.e.play('b_death', { at: this.boss, delay: .12, db: -3 }); },

    /* ------------------------------------------------------------------ blows */
    'hit': h => {
      const { e } = this, at = h.point, magic = h.kind === 'circlet' || h.kind === 'shockwave';
      if (h.target === 'boss') {
        if (magic) { e.play('b_hurt', { at: this.boss }); e.duck(-4, .1, .6); return; }
        const last = h.kind === 'heavy' ? this.combo === 1 : this.combo === 2;
        e.play(h.kind === 'heavy' ? 'hit_heavy' : 'hit_light', { at }); if (last || h.lethal) e.play('hit_finisher', { at, delay: .012 });
        if (!h.lethal && this.chance(h.kind === 'heavy' ? .8 : last ? .6 : .22)) e.play('b_hurt', { at: this.boss, delay: .06 });
        e.duck(h.lethal ? -14 : h.kind === 'heavy' || last ? -5 : -2.5, h.lethal ? 1 : .1, h.lethal ? 1.5 : .5); return;
      }
      switch (h.outcome) {
        case 'parried': e.play('parry', { at, pitch: magic ? 3 : 0 }); e.duck(-10, .45, 1.6); break;
        case 'blocked': {
          const big = h.kind === 'mace_slam'; e.play(big ? 'block_heavy' : 'block', { at, db: magic ? -4 : 0 }); if (big || this.chance(.45)) e.play('p_effort', { delay: .08, pitch: -1 });
          e.duck(big ? -7 : -4, .12, .7); break;
        }
        case 'parry_failed': e.play('parry_fail', { at }); e.play('player_hit', { at, db: -4, delay: .015 }); if (!h.lethal) e.play('p_hurt', { delay: .07 }); e.duck(-6, .16, .8); break;
        case 'hit': {
          const big = h.damage >= 150 || h.lethal; e.play('player_hit', { at, db: magic ? -4 : big ? 1 : 0, pitch: big ? -1.5 : 0 }); if (!h.lethal) e.play('p_hurt', { delay: .05, pitch: big ? -1 : 0, db: big ? 1.5 : 0 });
          e.duck(big ? -9 : -6, .18, .9); break;
        }
      }
    },
    'thud': ({ who, kind, point }) => {
      const { e } = this;
      if (who === 'boss') { e.play(kind === 'thud' ? 'b_fall' : 'b_kneel', { at: point }); e.play('b_plate', { at: point, delay: .08, db: 4 }); return; }
      e.play(kind === 'kneel' ? 'body_kneel' : 'body_fall', { at: point, db: kind === 'land' ? -4 : 0 }); e.play('plate', { delay: .05, db: 4 }); if (kind !== 'kneel') { e.play('plate', { delay: .2, db: 3 }); e.play('shield_down', { delay: .13, db: 3 }); }
    },

    /* ------------------------------------------------------------------ magic */
    'shockwave': s => { this.e.play('shockwave', { at: s.center }); },
    'circlet:conjure': p => { this.e.play('conjure', { at: p.pos, follow: true }); this.ring(p.id, p.pos, true); },
    'circlet:shoot': p => { this.e.play('throw', { at: p.pos, follow: true }); const r = this.rings.get(p.id); if (r) r.level(0, .04); else this.ring(p.id, p.pos, false); },
    'circlet:burst': p => { this.rings.get(p.id)?.stop(.1); this.rings.delete(p.id); this.e.play('circlet_burst', { at: p.pos, db: p.by === 'timeout' ? -8 : p.by === 'wall' ? -2 : 0 }); },

    /* ------------------------------------------------------ room and interface */
    'gate': ({ open }) => { const a = this.w.arena.data; this.e.play(open ? 'gate_open' : 'gate_close', { at: { x: a.playerEntry.x, y: 2, z: (a.playerSpawn.z + a.playerEntry.z) / 2 } }); },
    // letting go is the player's own doing. A dead man is let go by the camera, and that moment belongs to the blow
    'lock': ({ target, prev }) => { if (target) this.e.play('lock_on', { pitch: prev ? 2 : 0 }); else if (prev?.alive && this.w.flow === 'fight') this.e.play('lock_off'); },
    'style': () => { this.e.play('ui_style'); },
    'ui:command': () => { this.e.play('ui_confirm'); }, 'ui:move': () => { this.e.play('lock_off', { pitch: 5, db: -3 }); },
    'pause': ({ on }) => { this.e.play('ui_pause', { pitch: on ? 0 : 3 }); this.e.hold(on); this.score.pause(on); },
    'flow': ({ state, prev }) => {
      if (state === 'intro' && prev !== 'loading') this.e.play(prev === 'title' ? 'ui_start' : 'ui_confirm');
      if (state === 'fight') { this.e.hush('b_roar', .5); this.e.hush('tell_heavy', .4); }           // a skipped entrance: nothing covers the first blow of the march
      this.score.enter(state, prev); this.since = 0; this.plan = (state === 'victory' ? this.won() : state === 'defeat' ? this.lost() : []).sort((a, b) => a[0] - b[0]);
    },
    'reset': () => { this.e.silence(.2); this.plan = []; this.fire?.stop(.2); this.drag?.stop(.05); this.drag = null; for (const r of this.rings.values()) r.stop(.05); this.rings.clear(); this.combo = 0; this.score.reset(); },
  };

  private ring(id: number, pos: Spot, held: boolean): void { this.rings.get(id)?.stop(.03); this.rings.set(id, this.e.loop('circlet_loop', { at: pos, follow: true, db: held ? -7 : 0, fade: .25 })); }
  private somewhere(): Spot { const a = this.w.arena.data.floor[0], r = Math.max(6, Math.hypot(a[0], a[1]) * .8); return { x: this.between(-r, r), y: this.between(0, 4), z: this.between(-r, r) }; }
  private follow(): void { const s = this.w.boss.character.weapon(this.seg!).tip; this.mace.x = s.x; this.mace.y = 0; this.mace.z = s.z; }

  update(dt: number): void {
    const { w, e } = this, p = w.player; this.clock += dt;
    e.listen(w.camera.matrixWorld.elements, p && w.flow !== 'title' && w.camRig?.mode !== 'cinematic' ? p.character.root.position : null);
    if (this.drag) this.follow();
    if (!w.paused) { this.since += dt; while (this.plan.length && this.plan[0][0] <= this.since) this.plan.shift()![1](); }
    e.update();

    const low = w.flow === 'fight' && p.alive ? clamp((FEAR - p.hp / p.maxHp) / FEAR, 0, 1) : 0; this.score.update(low);
    const now = e.now;
    if (low > 0 && !w.paused) { if (this.beatAt < now) { e.play('heart', { db: -6 + 6 * Math.min(1, low * 1.6) }); this.beatAt = Math.max(now, this.beatAt + .001) + 60 / (64 + 58 * low); } } else this.beatAt = 0;

    // the room lives its own life
    if (w.flow === 'loading') return; const busy = w.flow === 'fight' ? 2.2 : 1;
    if (this.clock > this.dripAt) { this.dripAt = this.clock + this.between(.7, 3.4) * busy; e.play('drip', { at: this.somewhere() }); }
    if (this.clock > this.chainAt) { this.chainAt = this.clock + this.between(9, 22) * busy; e.play('chain', { at: this.somewhere() }); }
    if (this.clock > this.groanAt) { this.groanAt = this.clock + this.between(24, 50) * busy; e.play('groan', { at: this.somewhere() }); }
  }
}
