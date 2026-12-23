/**
 * The audio module on its own, without the game: a small stand-in for the world, one case per game event, offline rendering for measurements.
 *   http://localhost:5173/src/audio/lab/index.html
 * window.lab is used by art/audio/prove.mjs.
 */
import { Matrix4, Vector3 } from 'three/webgpu';
import { EventBus, type GameEvents } from '../../core/events';
import type { ArenaData, FlowState, HitInfo, Projectile, StyleName, World } from '../../core/types';
import { Sound } from '..';
import { RATE } from '../bank';
import { SOUNDS } from '../sounds';
import { loadWorklets } from '../worklets';

/* ------------------------------------------------------------- stand-in world */

const v = (x: number, y: number, z: number) => new Vector3(x, y, z);
const CLIPS: Record<string, { duration: number; events: { t: number; n: string }[] }> = { rise: { duration: 3.4, events: [] }, roar: { duration: 2.63, events: [{ t: .733, n: 'whoosh' }, { t: 1.9, n: 'impact' }] }, drink: { duration: 1.5, events: [{ t: .95, n: 'drink' }] } };
interface Stage { w: World; sound: Sound; knight: Vector3; oswald: Vector3; tip: Vector3; emit: EventBus['emit']; hp(share: number): void; to(state: FlowState): void }

function stage(data: ArenaData, style: StyleName, flow: FlowState, bare: boolean): Stage {
  const knight = v(0, 0, 1.5), oswald = v(0, 0, 4.4), tip = v(.9, .2, 3.2), events = new EventBus(), cam = new Matrix4().lookAt(v(.3, 2.1, -2.6), v(0, 1.4, 4), v(0, 1, 0)).setPosition(.3, 2.1, -2.6);
  const body = (p: Vector3) => ({ root: { position: p }, animator: { has: (c: string) => c in CLIPS, meta: (c: string) => CLIPS[c], clip: null, clipTime: 0 }, weapon: (s: { base: Vector3; tip: Vector3 }) => { s.tip.copy(tip); return s; } });
  const w = {
    events, style, flow, paused: false, device: 'mouse', camera: { matrixWorld: cam }, camRig: { mode: 'orbit' }, combat: { projectiles: [], shockwaves: [] },
    arena: { data: bare ? { ...data, torches: [] } : data }, player: { hp: 100, maxHp: 100, alive: true, character: body(knight) }, boss: { hp: 1000, maxHp: 1000, alive: true, phase: 1, character: body(oswald) },
  } as unknown as World;
  const sound = new Sound(); sound.setStyle(style);
  return { w, sound, knight, oswald, tip, emit: events.emit.bind(events), hp: s => { w.player.hp = w.player.maxHp * s; (w.player as { alive: boolean }).alive = s > 0; }, to: state => { const prev = w.flow; w.flow = state; events.emit('flow', { state, prev }); } };
}

/* ------------------------------------------------------------ one case per event */

interface Case { /** with torches, drips and music */ whole?: boolean; /** what a listener should notice */ is: 'sound' | 'music' | 'silence' | 'mute'; /** seconds to listen */ t: number; from?: FlowState; /** seconds of game before the event */ lead?: number; go(s: Stage): void; /** called every frame after the event */ then?(s: Stage, t: number): void }
const hit = (s: Stage, o: Partial<HitInfo>) => s.emit('hit', { target: 'boss', kind: 'light', outcome: 'hit', damage: 40, lethal: false, point: o.target === 'player' ? v(0, 1.2, 1.8) : v(0, 1.3, 3.8), dir: v(0, 0, 1), ...o });
let ids = 1;
const ring = (s: Stage, p: Partial<Projectile> = {}): Projectile => ({ id: ids++, alive: true, phase: 'held', age: 0, pos: v(.8, 2.4, 4), vel: v(0, 0, 0), radius: .3, ...p });
const fly = (p: { pos: Vector3 }, t: number) => { p.pos.z = 4 - t * 9; p.pos.x = .8 - t * .5; };
let bolt: Projectile;

/** Typed so that a new event in events.ts makes the type check fail here until it has a case */
const CASES: Record<keyof GameEvents, Record<string, Case>> = {
  'flow': {
    title: { is: 'music', t: 6, from: 'loading', go: s => s.to('title') }, intro: { is: 'sound', t: 6, from: 'title', go: s => s.to('intro') }, fight: { is: 'music', t: 12, from: 'intro', go: s => s.to('fight') },
    victory: { is: 'music', t: 12, from: 'fight', lead: 4, go: s => { s.w.boss.hp = 0; s.to('victory'); } }, defeat: { is: 'music', t: 12, from: 'fight', lead: 4, go: s => { s.hp(0); s.to('defeat'); } }, retry_prompt: { is: 'mute', t: 3, from: 'defeat', go: s => s.to('retry_prompt') },
  },
  'style': { swap: { is: 'sound', t: 2, go: s => { const n = s.w.style === 'souls' ? 'retro' : 'souls'; s.w.style = n; s.sound.setStyle(n); s.emit('style', { style: n }); } } },
  'lock': { on: { is: 'sound', t: 1, go: s => s.emit('lock', { target: {} as never, prev: null }) }, off: { is: 'sound', t: 1, go: s => s.emit('lock', { target: null, prev: { alive: true } as never }) }, 'off, he is dead': { is: 'silence', t: 1, go: s => s.emit('lock', { target: null, prev: { alive: false } as never }) } },
  'player:attack': { light: { is: 'sound', t: 1.2, go: s => s.emit('player:attack', { kind: 'light', combo: 2 }) }, heavy: { is: 'sound', t: 1.4, go: s => s.emit('player:attack', { kind: 'heavy', combo: 0 }) } },
  'player:whoosh': { light: { is: 'sound', t: 1, go: s => s.emit('player:whoosh', { kind: 'light' }) }, heavy: { is: 'sound', t: 1.4, go: s => s.emit('player:whoosh', { kind: 'heavy' }) } },
  'player:trail': { on: { is: 'sound', t: 1.4, go: s => s.emit('player:trail', { on: true, kind: 'light' }) } },
  'player:block': { on: { is: 'sound', t: 1, go: s => s.emit('player:block', { on: true }) }, off: { is: 'sound', t: 1, go: s => s.emit('player:block', { on: false }) } },
  'player:guardbreak': { x: { is: 'sound', t: 3, go: s => s.emit('player:guardbreak', { point: v(0, 1.2, 1.8) }) } },
  'player:parry': { x: { is: 'sound', t: 1, go: s => s.emit('player:parry', {}) } },
  'player:drink': { start: { is: 'sound', t: 2, go: s => s.emit('player:drink', { phase: 'start', left: 3 }) }, heal: { is: 'sound', t: 4, go: s => s.emit('player:drink', { phase: 'heal', left: 2 }) }, empty: { is: 'sound', t: 1, go: s => s.emit('player:drink', { phase: 'empty', left: 0 }) }, interrupted: { is: 'sound', t: 1.4, go: s => s.emit('player:drink', { phase: 'interrupted', left: 2 }) } },
  'player:step': { walk: { is: 'sound', t: .9, go: s => s.emit('player:step', { point: v(0, 0, 1.5), speed: 1.4 }) }, run: { is: 'sound', t: .9, go: s => s.emit('player:step', { point: v(0, 0, 1.5), speed: 4.4 }) } },
  'player:exhausted': { x: { is: 'sound', t: 2.4, go: s => s.emit('player:exhausted', {}) } },
  'player:death': { x: { is: 'sound', t: 7, go: s => { s.hp(0); s.emit('player:death', {}); } } },
  'boss:telegraph': { mace_light: { is: 'sound', t: 2.6, go: s => s.emit('boss:telegraph', { attack: 'mace_light' }) }, mace_heavy: { is: 'sound', t: 3.4, go: s => s.emit('boss:telegraph', { attack: 'mace_heavy' }) }, circlet: { is: 'sound', t: 3.4, go: s => s.emit('boss:telegraph', { attack: 'circlet' }) } },
  'boss:whoosh': { mace_down: { is: 'sound', t: 2, go: s => s.emit('boss:whoosh', { kind: 'mace_down' }) }, mace_up: { is: 'sound', t: 2, go: s => s.emit('boss:whoosh', { kind: 'mace_up' }) }, mace_circle: { is: 'sound', t: 2.6, go: s => s.emit('boss:whoosh', { kind: 'mace_circle' }) }, mace_slam: { is: 'sound', t: 2, go: s => s.emit('boss:whoosh', { kind: 'mace_slam' }) } },
  'boss:trail': { on: { is: 'sound', t: 2, go: s => s.emit('boss:trail', { on: true, kind: 'mace_down' }) } },
  'boss:impact': { light: { is: 'sound', t: 3.4, go: s => s.emit('boss:impact', { point: v(0, 0, 2.6), kind: 'mace_down', power: 1 }) }, slam: { is: 'sound', t: 5.5, go: s => s.emit('boss:impact', { point: v(0, 0, 2.6), kind: 'mace_slam', power: 2 }) } },
  'boss:drag': { x: { is: 'sound', t: 2.4, go: s => s.emit('boss:drag', { on: true }), then: (s, t) => { s.tip.set(.9 - t, .1, 3.2); if (t > 1.2 && t < 1.23) s.emit('boss:drag', { on: false }); } } },
  'boss:step': { x: { is: 'sound', t: 1.8, go: s => s.emit('boss:step', { point: v(.3, 0, 4.2) }) } },
  'boss:stagger': { x: { is: 'sound', t: 3.2, go: s => s.emit('boss:stagger', { point: v(0, 1.6, 4.2) }) } },
  'boss:rise': { x: { is: 'sound', t: 8, go: s => s.emit('boss:rise', {}) } },
  'boss:death': { x: { is: 'sound', t: 8, go: s => { s.w.boss.hp = 0; s.emit('boss:death', {}); } } },
  'boss:phase': { two: { is: 'music', t: 12, from: 'fight', lead: 6, go: s => { (s.w.boss as { phase: number }).phase = 2; s.emit('boss:phase', { phase: 2 }); } } },
  'hit': {
    'boss light': { is: 'sound', t: 2, go: s => hit(s, {}) }, 'boss light finisher': { is: 'sound', t: 2.4, go: s => { s.emit('player:attack', { kind: 'light', combo: 2 }); hit(s, {}); } }, 'boss heavy': { is: 'sound', t: 2.6, go: s => hit(s, { kind: 'heavy', damage: 80 }) }, 'boss lethal': { is: 'sound', t: 3, go: s => hit(s, { kind: 'heavy', damage: 80, lethal: true }) }, 'boss own circlet': { is: 'sound', t: 2.4, go: s => hit(s, { kind: 'circlet' }) },
    'player hit': { is: 'sound', t: 2.4, go: s => hit(s, { target: 'player', kind: 'mace_down', damage: 100 }) }, 'player slam': { is: 'sound', t: 2.4, go: s => hit(s, { target: 'player', kind: 'mace_slam', damage: 180 }) }, 'player lethal': { is: 'sound', t: 2.4, go: s => hit(s, { target: 'player', kind: 'mace_down', damage: 100, lethal: true }) },
    'blocked': { is: 'sound', t: 2.2, go: s => hit(s, { target: 'player', kind: 'mace_down', outcome: 'blocked', damage: 10 }) }, 'blocked slam': { is: 'sound', t: 2.6, go: s => hit(s, { target: 'player', kind: 'mace_slam', outcome: 'blocked', damage: 30 }) }, 'blocked circlet': { is: 'sound', t: 2.2, go: s => hit(s, { target: 'player', kind: 'circlet', outcome: 'blocked', damage: 5 }) },
    'parried': { is: 'sound', t: 5, go: s => hit(s, { target: 'player', kind: 'mace_down', outcome: 'parried', damage: 0 }) }, 'parried circlet': { is: 'sound', t: 5, go: s => hit(s, { target: 'player', kind: 'circlet', outcome: 'parried', damage: 0 }) }, 'parry failed': { is: 'sound', t: 2.4, go: s => hit(s, { target: 'player', kind: 'mace_down', outcome: 'parry_failed', damage: 60 }) },
  },
  'shockwave': { x: { is: 'sound', t: 4, go: s => s.emit('shockwave', { id: 1, alive: true, center: v(0, 0, 2.6), radius: 0, maxRadius: 8, age: 0 }) } },
  'circlet:conjure': { x: { is: 'sound', t: 3, go: s => { bolt = ring(s); s.emit('circlet:conjure', bolt); } } },
  'circlet:shoot': { x: { is: 'sound', t: 2.6, go: s => { bolt = ring(s, { phase: 'flying' }); s.emit('circlet:shoot', bolt); }, then: (_, t) => { if (t < 1.6) fly(bolt, t); } } },
  'circlet:burst': { player: { is: 'sound', t: 3, go: s => s.emit('circlet:burst', { ...ring(s, { pos: v(0, 1.2, 1.8) }), by: 'player' }) }, wall: { is: 'sound', t: 3, go: s => s.emit('circlet:burst', { ...ring(s, { pos: v(0, 1.2, -9) }), by: 'wall' }) }, boss: { is: 'sound', t: 3, go: s => s.emit('circlet:burst', { ...ring(s, { pos: v(0, 1.6, 4) }), by: 'boss' }) } },
  'reset': { x: { is: 'mute', t: 2.5, from: 'fight', lead: 4, go: s => s.emit('reset', {}) } },
  'device': { x: { is: 'silence', t: .5, go: s => s.emit('device', { device: 'gamepad' }) } },
  'thud': { 'knight kneels': { is: 'sound', t: 1.4, go: s => s.emit('thud', { who: 'player', kind: 'kneel', point: v(0, 0, 1.5) }) }, 'knight falls': { is: 'sound', t: 2.4, go: s => s.emit('thud', { who: 'player', kind: 'thud', point: v(0, 0, 1.5) }) }, 'Oswald kneels': { is: 'sound', t: 3, go: s => s.emit('thud', { who: 'boss', kind: 'kneel', point: v(0, 0, 4) }) }, 'Oswald falls': { is: 'sound', t: 4.5, go: s => s.emit('thud', { who: 'boss', kind: 'thud', point: v(0, 0, 4) }) } },
  'gate': { open: { is: 'sound', t: 3.4, go: s => s.emit('gate', { open: true }) }, close: { is: 'sound', t: 4.5, go: s => s.emit('gate', { open: false }) } },
  'loading': { x: { is: 'silence', t: .5, go: s => s.emit('loading', { progress: .5 }) } },
  'pause': { on: { is: 'sound', t: 1.2, go: s => s.emit('pause', { on: true }) }, off: { is: 'sound', t: 1.2, go: s => s.emit('pause', { on: false }) } },
  'ui:command': { retry: { is: 'sound', t: 1.6, go: s => s.emit('ui:command', { cmd: 'retry' }) } },
  'ui:move': { x: { is: 'sound', t: .6, go: s => s.emit('ui:move', {}) } },
  'failure': { lost: { is: 'mute', t: 1, go: s => s.emit('failure', { kind: 'lost', detail: '' }) } },
  'skip:ask': { first: { is: 'mute', t: 1, go: s => s.emit('skip:ask', { seconds: 3 }) } },
  'style:wait': { asked: { is: 'mute', t: 1, go: s => s.emit('style:wait', { style: 'retro' }) } },
};
/** things that follow from the state of the world, not from an event */
const STATES: Record<string, Case> = {
  heartbeat: { is: 'sound', t: 4, from: 'fight', go: s => s.hp(.12) }, room: { is: 'music', t: 60, whole: true, from: 'title', go: () => {} },
};

/* ------------------------------------------------------------- offline rendering */

export interface Take { left: Float32Array; right: Float32Array; count: Record<string, number>; voices: number; ms: number }
const arena: Promise<ArenaData> = fetch('/assets/env/arena.json').then(r => r.json());
const FPS = 60;

/** plays the game's clock against an offline context: one stop per displayed frame */
export async function render(seconds: number, frame: (t: number, dt: number, n: number) => void, make: (ctx: OfflineAudioContext) => Promise<Sound>): Promise<Take> {
  const ctx = new OfflineAudioContext(2, Math.ceil(seconds * RATE), RATE), sound = await make(ctx), t0 = performance.now(); let n = 0, voices = 0, last = 0;
  const stop = (): void => {
    const t = Math.ceil((n + 1) / FPS * RATE / 128) * 128 / RATE; if (t >= seconds) return;
    void ctx.suspend(t).then(() => { n++; frame(t, t - last, n); last = t; voices = Math.max(voices, sound.engine?.active ?? 0); stop(); void ctx.resume(); });
  };
  stop(); const b = await ctx.startRendering();
  return { left: b.getChannelData(0), right: b.getChannelData(1), count: { ...sound.engine?.count }, voices, ms: performance.now() - t0 };
}

const shared: { bank?: Sound['bank'] } = {};
async function ready(s: Stage): Promise<void> {
  // all takes share one set of decoded files
  if (shared.bank) Object.assign(s.sound, { bank: shared.bank }); else shared.bank = s.sound.bank;
  s.sound.attach(s.w); await Promise.all([shared.bank.all('souls'), shared.bank.all('retro')]);
}
/** drips, chains and groans would spoil the measurement of one sound */
const calm = (s: Stage) => { if (s.sound.director) Object.assign(s.sound.director, { dripAt: 1e9, chainAt: 1e9, groanAt: 1e9 }); };

const EVENT = .25;
async function take(c: Case, style: StyleName, solo: boolean): Promise<Take> {
  const s = stage(await arena, style, c.from ?? 'fight', solo), at = EVENT + (c.lead ?? 0); await ready(s); let done = false;
  return render(at + c.t, t => {
    if (!done && t >= at) { done = true; c.go(s); } else if (done) c.then?.(s, t - at);
    if (solo) calm(s); s.sound.update({ dt: 1 / FPS, realDt: 1 / FPS, time: t, frame: 0 });
  }, async ctx => {
    await s.sound.build(ctx); const e = s.sound.engine!; if (solo && (c.is === 'sound' || c.is === 'silence')) e.musicBus.gain.value = e.ambienceBus.gain.value = 0;
    return s.sound;
  });
}

const pack = (t: Take) => { const n = t.left.length, i = new Int16Array(n * 2); for (let k = 0; k < n; k++) { i[k * 2] = Math.max(-1, Math.min(1, t.left[k])) * 32767; i[k * 2 + 1] = Math.max(-1, Math.min(1, t.right[k])) * 32767; } const u = new Uint8Array(i.buffer); let s = ''; for (let k = 0; k < u.length; k += 32768) s += String.fromCharCode(...u.subarray(k, k + 32768)); return btoa(s); };
/** the loudest 400 ms after `at` in LUFS (ITU-R BS.1770) */
function momentary(t: Take, at: number): number {
  const n = t.left.length, sum = new Float64Array(n + 1), z = [t.left, t.right].map(() => new Float64Array(8)); let best = 0;
  for (let i = 0; i < n; i++) {
    let e = 0; for (let c = 0; c < 2; c++) { const s = z[c], x = (c ? t.right : t.left)[i], y = 1.53512485958697 * x - 2.69169618940638 * s[0] + 1.19839281085285 * s[1] + 1.69065929318241 * s[2] - .73248077421585 * s[3], q = y - 2 * s[2] + s[3] + 1.99004745483398 * s[4] - .99007225036621 * s[5]; s[1] = s[0]; s[0] = x; s[3] = s[2]; s[2] = y; s[5] = s[4]; s[4] = q; e += q * q; }
    sum[i + 1] = sum[i] + e;
  }
  const w = 19200; for (let i = Math.floor(at * RATE); i + w <= n; i += 480) best = Math.max(best, sum[i + w] - sum[i]); return Math.round((-.691 + 10 * Math.log10(best / w + 1e-12)) * 10) / 10;
}
/** peak, power and length of what an event added */
function measure(t: Take, at: number) {
  const W = 480, n = Math.floor(t.left.length / W), env = new Float32Array(n), from = Math.floor(at * RATE / W); let peak = 0, before = 0;
  for (let i = 0; i < n; i++) { let e = 0; for (let k = i * W; k < (i + 1) * W; k++) { const a = t.left[k], b = t.right[k]; e += a * a + b * b; peak = Math.max(peak, Math.abs(a), Math.abs(b)); } env[i] = e / W / 2; if (i < from - 1) before = Math.max(before, env[i]); }
  const d = (x: number) => Math.round(100 * Math.log10(x + 1e-12)) / 10; let top = 0; for (let i = from; i < n; i++) top = Math.max(top, env[i]); let first = -1, last = -1; for (let i = Math.max(0, from - 1); i < n; i++) if (env[i] > top * .003 && env[i] > 1e-8) { if (first < 0) first = i; last = i; }
  return { peak: d(peak * peak), loud: d(top), lufs: momentary(t, at), before: d(before), onset: first < 0 ? null : Math.round((first * W / RATE - at) * 1000), length: first < 0 ? 0 : Math.round((last - first + 1) * W / RATE * 100) / 100 };
}

const lab = {
  list: () => [...Object.entries(CASES).flatMap(([k, o]) => Object.entries(o).map(([n, c]) => ({ event: k, name: n, is: c.is, lead: c.lead ?? 0 }))), ...Object.entries(STATES).map(([n, c]) => ({ event: '(state)', name: n, is: c.is, lead: c.lead ?? 0 }))],
  sounds: () => Object.keys(SOUNDS),
  manifest: async () => { const s = stage(await arena, 'souls', 'title', true); await ready(s); const b = shared.bank!; return { ...b.manifest, shift: b.shift, durations: Object.fromEntries([...b.tracks].map(([k, x]) => [k, [x.duration, x.sampleRate, x.numberOfChannels]])) }; },
  async measure(event: string, name: string, style: StyleName) { const c = event === '(state)' ? STATES[name] : CASES[event as keyof GameEvents][name], t = await take(c, style, !c.whole); return { ...measure(t, EVENT + (c.lead ?? 0)), count: t.count, voices: t.voices }; },
  async wav(event: string, name: string, style: StyleName) { const c = event === '(state)' ? STATES[name] : CASES[event as keyof GameEvents][name]; return pack(await take(c, style, !c.whole)); },
  /** nothing may happen, and nothing may fail, before the first gesture */
  async asleep() {
    const s = stage(await arena, 'souls', 'title', false); let errors = 0; const old = console.error; console.error = (...a: unknown[]) => { errors++; old(...a); };
    try { for (const o of Object.values(CASES)) for (const c of Object.values(o)) c.go(s); s.sound.update({ dt: .016, realDt: .016, time: 0, frame: 0 }); s.sound.setVolume(.4); await ready(s); for (const o of Object.values(CASES)) for (const c of Object.values(o)) { c.go(s); c.then?.(s, .1); } s.sound.update({ dt: .016, realDt: .016, time: 0, frame: 0 }); } finally { console.error = old; }
    return { errors, engine: s.sound.engine !== null };
  },
  /** the look changes in the middle of music, loops and blows. Returns the audio and the moments of change */
  async swap() {
    const s = stage(await arena, 'souls', 'fight', false); await ready(s); const at = [16, 18.5, 21, 23.5]; let k = 0, step = 0;
    const t = await render(26, t => {
      if (k < at.length && t >= at[k]) { k++; const n = s.w.style === 'souls' ? 'retro' : 'souls'; s.w.style = n; s.sound.setStyle(n); }
      if (t > 15 && t - step > .5) { step = t; s.emit('player:step', { point: s.knight, speed: 4 }); } if (Math.abs(t - 15.5) < .009) s.emit('boss:drag', { on: true });
      s.sound.update({ dt: 1 / FPS, realDt: 1 / FPS, time: t, frame: 0 });
    }, async ctx => { await s.sound.build(ctx); return s.sound; });
    return { pcm: pack(t), at };
  },
  /** the live path: a real AudioContext as after a click, recorded behind the limiter */
  async live(seconds = 6) {
    const s = stage(await arena, 'souls', 'title', false); await ready(s); s.sound.unlock(); for (let i = 0; i < 100 && !s.sound.engine; i++) await new Promise(r => setTimeout(r, 50));
    const e = s.sound.engine!, ctx = e.ctx as AudioContext; await loadWorklets(ctx); const tape = new AudioWorkletNode(ctx, 'oswald-tape', { numberOfInputs: 1, numberOfOutputs: 1, channelCount: 2, channelCountMode: 'explicit' }); e.out.connect(tape); tape.connect(ctx.destination); const parts: Float32Array[] = [];
    const end = new Promise<void>(r => { tape.port.onmessage = m => { if (m.data) parts.push(m.data as Float32Array); else r(); }; });
    s.to('intro'); const t0 = performance.now(); let k = 0; const say = [() => s.to('fight'), () => hit(s, {}), () => hit(s, { target: 'player', kind: 'mace_down', outcome: 'parried', damage: 0 }), () => s.emit('boss:impact', { point: v(0, 0, 2.6), kind: 'mace_slam', power: 2 })];
    while (performance.now() - t0 < seconds * 1000) { await new Promise(r => setTimeout(r, 16)); s.sound.update({ dt: .016, realDt: .016, time: 0, frame: 0 }); if (performance.now() - t0 > (k + 1) * 900 && k < say.length) say[k++](); }
    tape.port.postMessage(0); await end; const n = parts.reduce((a, p) => a + p.length, 0) / 2, t: Take = { left: new Float32Array(n), right: new Float32Array(n), count: { ...e.count }, voices: 0, ms: 0 }; let i = 0; for (const p of parts) for (let k = 0; k < p.length; k += 2, i++) { t.left[i] = p[k]; t.right[i] = p[k + 1]; }
    const state = ctx.state; await ctx.close(); return { pcm: pack(t), state, count: t.count, seconds: n / RATE };
  },
};
(window as unknown as { lab: typeof lab; __ready: boolean }).lab = lab;

/* -------------------------------------------------------------- buttons for people */

async function page(): Promise<void> {
  const s = stage(await arena, 'souls', 'title', false); await ready(s); let now: Case | null = null, t0 = 0; const $ = (q: string) => document.querySelector(q) as HTMLElement, top = $('#top'), cases = $('#cases');
  const button = (where: HTMLElement, text: string, go: (b: HTMLButtonElement) => void) => { const b = document.createElement('button'); b.textContent = text; b.onclick = () => { s.sound.unlock(); go(b); }; where.append(b); return b; };
  button(top, 'Look: souls', b => { CASES.style.swap.go(s); b.textContent = `Look: ${s.w.style}`; }); const vol = document.createElement('input'); vol.type = 'range'; vol.value = '80'; vol.oninput = () => s.sound.setVolume(+vol.value / 100); s.sound.setVolume(.8); top.append(vol);
  for (const [k, o] of [...Object.entries(CASES), ['state of the world', STATES] as const]) { const h = document.createElement('h2'); h.textContent = k; const row = document.createElement('div'); cases.append(h, row); for (const [n, c] of Object.entries(o)) button(row, n, () => { s.hp(1); now = c; t0 = performance.now(); c.go(s); }); }
  const bar = $('#meter i'), data = new Float32Array(1024); let tap: AnalyserNode | null = null;
  const tick = () => { requestAnimationFrame(tick); now?.then?.(s, (performance.now() - t0) / 1000); s.sound.update({ dt: 1 / 60, realDt: 1 / 60, time: 0, frame: 0 }); const e = s.sound.engine; if (e && !tap) { tap = e.ctx.createAnalyser(); tap.fftSize = 1024; e.out.connect(tap); } if (tap) { tap.getFloatTimeDomainData(data); let m = 0; for (const x of data) m = Math.max(m, Math.abs(x)); bar.style.width = `${Math.max(0, 100 + 20 * Math.log10(m + 1e-5))}%`; } };
  tick();
}
void page().then(() => { (window as unknown as { __ready: boolean }).__ready = true; }, e => { console.error(e); });
