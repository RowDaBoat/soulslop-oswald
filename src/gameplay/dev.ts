/**
 * window.__game, only with ?dev=1. For automated tests, for the other authors, for tuning.
 *
 *   URL: ?dev=1  &skip=1 straight into the fight  &manual=1 the game only moves through step/sim  &passive=1 Oswald never strikes
 *        &style=retro  &seed=7 repeatable fight  &bot=1 (or novice, average, good, expert) a bot plays, real time or stepped
 *
 *   __game.step(n = 1, dt = 1/60)              n displayed frames with effects, sound and hud, the last one is drawn. Synchronous.
 *                                              May be awaited: then it also waits until the picture is on the screen and gives back state()
 *   __game.settle(seconds = 1)                 the fight stands still while hud, camera and lasting effects run on, then it is drawn. For pictures: lets the wipe
 *                                              of a style swap or a fading caption go by without changing the moment
 *   __game.sim(n, dt = 1/60)                   the same without effects and picture: rules only, many times faster than real time. Returns state()
 *   __game.until("s.boss.state === 'stagger'", 10)   sim until the expression about the state s is true (at most so many seconds). Returns the state or null
 *   __game.state()                             plain snapshot of everything
 *   __game.set({ playerHp, stamina, potions, bossHp, immortal, passive, bossWait })      hp is short for playerHp. Health for a dead fighter starts a new battle
 *   __game.teleport('player' | 'boss', x, z, yaw?)     radians. Or both at once in degrees: teleport({ player: [x, z, yawDeg?], boss: [x, z, yawDeg?] })
 *   __game.look(yaw, pitch?)                   orbit camera in radians, looking along yaw. __game.view(yawDeg, pitchDeg?) also ends the lock
 *   __game.input({ move: [x, y], look: [dx, dy], block: true })   held until changed, null gives the controls back. look is used up in one frame
 *   __game.press('light' | 'heavy' | 'parry' | 'potion' | 'lock' | 'switch' | 'style' | 'pause' | 'any' | 'confirm' | 'retry', x?, y?)
 *   __game.bossAttack('mace_light' | 'mace_heavy' | 'circlet')    begins at once, also when he is passive or frozen. false if he cannot
 *   __game.passive(on)  he walks and turns but never strikes      __game.bossFrozen(on)  he does nothing at all
 *   __game.kill('boss' | 'player')   __game.rng(seed)   __game.bot('average' | null)
 *   __game.log                                 every game event since clearLog(): { t, k, ...data }     __game.hits() only the hits
 *   __game.world                               the World, __game.g the inner Game
 */
import { CFG } from '../core/config';
import type { Command } from '../core/input';
import type { GameEvents } from '../core/events';
import type { Switches } from './index';
import type { Game } from './context';
import type { AttackName } from './boss';
import { createBot, SKILLS, type BotSkill } from './bot';

export interface Hooks { mode: { fx: boolean; draw: boolean }; advance(realDt: number): void; setBot(b: ((dt: number) => void) | null): void }

const r3 = (x: number) => Math.round(x * 1000) / 1000;
/** events carry vectors and live objects, the log keeps plain numbers */
function plain(e: unknown): Record<string, unknown> {
  const o: Record<string, unknown> = {};
  for (const [k, v] of Object.entries(e as object)) {
    if (v && typeof v === 'object') { const p = v as { isVector3?: boolean; x: number; y: number; z: number; id?: unknown }; o[k] = p.isVector3 ? [r3(p.x), r3(p.y), r3(p.z)] : p.id ?? null; }
    else o[k] = typeof v === 'number' ? r3(v) : v;
  }
  return o;
}

export function expose(g: Game, h: Hooks, sw: Switches) {
  const { w } = g, log: ({ t: number; k: string } & Record<string, unknown>)[] = [];
  const emit = w.events.emit.bind(w.events);
  w.events.emit = <K extends keyof GameEvents>(k: K, e: GameEvents[K]) => { if (log.length < 50000) log.push({ t: r3(g.loop.time), k, ...plain(e) }); emit(k, e); };

  const state = () => {
    const p = g.player, b = g.boss, c = w.camera, pc = p.combat, bc = b.combat, pa = p.character.animator, ba = b.character.animator;
    return {
      t: g.loop.time, frame: g.loop.frame, flow: w.flow, paused: w.paused, style: w.style, device: w.device, dist: Math.hypot(p.pos.x - b.pos.x, p.pos.z - b.pos.z),
      player: { x: p.pos.x, y: p.pos.y, z: p.pos.z, yaw: p.yaw, hp: p.hp, stamina: p.stamina, debt: p.staminaDebt, potions: p.potions, state: p.state, vx: p.vel.x, vz: p.vel.z, speed: Math.hypot(p.vel.x, p.vel.z), blocking: p.blocking, untouchable: p.untouchable, committed: p.committed, ...pc, clip: pc.clip ?? pa.clip, clipTime: pc.clip ? pc.t : pa.clipTime, animClip: pa.clip, animT: pa.clipTime, upperClip: pa.upperClip },
      boss: { x: b.pos.x, y: b.pos.y, z: b.pos.z, yaw: b.yaw, hp: b.hp, state: b.state, phase: b.phase, walk: Math.hypot(b.vel.x, b.vel.z), ...bc, clip: bc.clip ?? ba.clip, clipTime: bc.clip ? bc.t : ba.clipTime, animClip: ba.clip, animT: ba.clipTime },
      cam: { x: c.position.x, y: c.position.y, z: c.position.z, fov: c.fov, ...g.cam.info },
      projectiles: g.combat.projectiles.filter(q => q.alive).map(q => ({ id: q.id, phase: q.phase, x: q.pos.x, y: q.pos.y, z: q.pos.z, vx: q.vel.x, vy: q.vel.y, vz: q.vel.z, reflected: q.reflected })),
      shockwaves: g.combat.shockwaves.filter(s => s.alive).map(s => ({ id: s.id, radius: s.radius, x: s.center.x, z: s.center.z })),
    };
  };
  type State = ReturnType<typeof state>;

  const sim = (n = 1, dt = 1 / 60) => { const m = { ...h.mode }; h.mode.fx = h.mode.draw = false; try { for (let i = 0; i < n; i++) h.advance(dt); } finally { Object.assign(h.mode, m); } return state(); };
  /** resolves when what was drawn is on the screen. Costs nothing unless somebody waits for it */
  const shown = { then(ok: (s: State) => void) { requestAnimationFrame(() => requestAnimationFrame(() => ok(state()))); } } as PromiseLike<State>;
  const rad = (d?: number) => d === undefined ? undefined : d * Math.PI / 180;
  type Place = [number, number, number?];
  const api = {
    world: w, w, g, CFG, log, state, sim, switches: sw,
    step(n = 1, dt = 1 / 60): PromiseLike<State> { const m = { ...h.mode }; try { for (let i = 0; i < n; i++) { h.mode.fx = true; h.mode.draw = i === n - 1; h.advance(dt); } } finally { Object.assign(h.mode, m); } return shown; },
    settle(seconds = 1): PromiseLike<State> { const n = Math.max(1, Math.round(seconds * 60)); g.loop.hitStop(n / 60); return this.step(n); },
    until(cond: string | ((s: State) => boolean), max = 10, dt = 1 / 60): State | null {
      const f = typeof cond === 'function' ? cond : new Function('s', 'g', `return (${cond})`) as (s: State, g: Game) => boolean;
      for (let t = 0; t <= max; t += dt) { const s = state(); if (f(s, g)) return s; sim(1, dt); } return null;
    },
    set(o: { hp?: number; playerHp?: number; stamina?: number; potions?: number; bossHp?: number; immortal?: boolean; passive?: boolean; bossWait?: number }) {
      const hp = o.hp ?? o.playerHp;
      if (w.flow !== 'loading' && ((!g.player.alive && (hp ?? 0) > 0) || (!g.boss.alive && (o.bossHp ?? 0) > 0))) g.flow.fightNow();   // the dead do not get up again: a new battle begins
      if (hp !== undefined) g.player.hp = hp; if (o.stamina !== undefined) g.player.stamina = o.stamina; if (o.potions !== undefined) g.player.potions = o.potions;
      if (o.bossHp !== undefined) g.boss.restore(o.bossHp); if (o.immortal !== undefined) g.player.immortal = o.immortal; if (o.passive !== undefined) g.passive = o.passive;
      if (o.bossWait !== undefined) g.boss.pause(o.bossWait); return state();
    },
    teleport(who: 'player' | 'boss' | { player?: Place; boss?: Place }, x = 0, z = 0, yaw?: number) {
      const o = typeof who === 'object' ? who : null, p = o ? o.player : who === 'player' ? [x, z, yaw] as Place : undefined, b = o ? o.boss : who === 'boss' ? [x, z, yaw] as Place : undefined;
      if (p) { g.player.place(p[0], p[1], o ? rad(p[2]) : p[2]); g.cam.jump(); } if (b) { g.boss.place(b[0], b[1], o ? rad(b[2]) : b[2]); if (g.cam.target) g.cam.jump(); }
      g.combat.forget(); return state();
    },
    look(yaw: number, pitch?: number) { if (g.cam.target) g.cam.lockOn(null); g.cam.snap(yaw, pitch ?? g.cam.pitch); },
    passive(on: boolean) { if (g.passive && !on) g.boss.pause(g.rng.range(CFG.boss.pace.min, CFG.boss.pace.max)); g.passive = on; },
    bossFrozen(on: boolean) { g.boss.freeze(on); },
    rng(seed: number) { g.rng.seed(seed); g.boss.forget(); },
    view(yawDeg: number, pitchDeg = 9) { g.cam.snap(yawDeg * Math.PI / 180, pitchDeg * Math.PI / 180); },
    input(o: { move?: [number, number]; look?: [number, number]; block?: boolean } | null) { g.input.script = o ? { ...o } : null; },
    press(c: Command, x = 0, y = 0) { g.input.push(c, x, y); if (c !== 'any' && c !== 'retry' && c !== 'style' && c !== 'confirm') g.input.push('any'); },
    bossAttack(a: AttackName) { return g.boss.strikeNow(a); },
    kill(who: 'boss' | 'player') { if (who === 'boss') { if (g.boss.alive) g.boss.die(); } else if (g.player.alive) g.player.die(); },
    seed(n: number) { this.rng(n); },
    bot(skill: keyof typeof SKILLS | BotSkill | null, seed = 1) { h.setBot(skill ? createBot(g, typeof skill === 'string' ? SKILLS[skill] ?? SKILLS.average : skill, seed) : null); if (!skill) g.input.script = null; },
    clearLog() { log.length = 0; },
    hits: () => log.filter(e => e.k === 'hit'),
  };
  (window as unknown as { __game: typeof api }).__game = api;
  if (sw.bot) api.bot((sw.bot in SKILLS ? sw.bot : 'good') as keyof typeof SKILLS, sw.seed);
  return api;
}
