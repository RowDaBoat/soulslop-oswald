/** Every state of the hud with fake data over a still picture of the game.
 *  /dev/ui.html?state=fight&style=souls|retro&size=1920x1080&t=2.5&device=mouse|gamepad&bg=0
 *  state = one of STATES below, or `sheet` for all of them side by side.
 *  With `t` the page steps the hud to that second and stops there, with `still` to the second that shows the state best.
 *  Without either the hud runs live. window.__ui = { world, hud, step(n, dt), scene, flow(state) } for scripts. */
import { CFG } from '../src/core/config';
import { ENDING } from '../src/core/config.ending';
import { EventBus } from '../src/core/events';
import type { FlowState, World } from '../src/core/types';
import { createHud } from '../src/ui';
import { h } from '../src/ui/anim';

const q = new URLSearchParams(location.search);
const style = q.get('style') === 'retro' ? 'retro' : 'souls';
const other = style === 'souls' ? 'retro' : 'souls';
const device = q.get('device') === 'gamepad' ? 'gamepad' : 'mouse';

/** the part of the world that the hud reads */
type Fake = {
  flow: FlowState; style: 'souls' | 'retro'; paused: boolean; device: 'mouse' | 'gamepad'; events: EventBus;
  player: any; boss: any; camRig: any;
};
interface Scene {
  /** the second that shows the state best */
  at: number;
  begin?(w: Fake): void;
  /** once(t) is true exactly once, as soon as the second t is reached */
  tick?(w: Fake, t: number, once: (at: number) => boolean): void;
}

const flow = (w: Fake, f: FlowState) => { const prev = w.flow; w.flow = f; w.events.emit('flow', { state: f, prev }); };
const fight = (w: Fake) => flow(w, 'fight');
const strike = (w: Fake, n = 100) => { w.boss.hp = Math.max(0, w.boss.hp - n); };
const settle = 3.4;   // the reveal of the boss bar is over
const { victory: WON, defeat: LOST } = ENDING;

const STATES: Record<string, Scene> = {
  loading: {
    at: 0.8, begin: w => { w.flow = 'loading'; },
    tick: (w, t) => w.events.emit('loading', { progress: Math.min(0.999, t * 0.72), label: 'Forging the armour', bytes: [Math.min(1, t) * 112e6, 112e6] }),
  },
  ...Object.fromEntries((['nogpu', 'lost', 'assets', 'error'] as const).map(kind => [kind, {
    at: 0.5, begin: fight, tick: (w: Fake, _t: number, once: (at: number) => boolean) => { if (once(0.3)) w.events.emit('failure', { kind, detail: 'the cause in the words of the program' }); },
  }])),
  title: { at: 4.5, begin: w => flow(w, 'title') },
  intro: { at: 4, begin: w => { flow(w, 'title'); flow(w, 'intro'); } },
  ask: { at: 4.6, begin: w => { flow(w, 'title'); flow(w, 'intro'); }, tick: (w, _t, once) => { if (once(4)) w.events.emit('skip:ask', { seconds: 3 }); } },
  reveal: { at: 1.35, begin: fight },
  fight: {
    at: settle + 1.4, begin: fight,
    tick: (w, _t, once) => {
      if (once(settle)) { w.boss.hp = 1500; w.player.hp = 620; w.player.stamina = 74; }
      if (once(settle + 1)) { strike(w); w.player.stamina = 54; }
    },
  },
  hits: {
    at: settle + 0.75, begin: fight,
    tick: (w, _t, once) => {
      if (once(settle - 1)) { w.boss.hp = 1800; w.player.hp = 700; }
      if (once(settle)) { strike(w); w.player.stamina = 80; }
      if (once(settle + 0.4)) { strike(w, 200); w.player.stamina = 42; w.player.hp = 500; }
    },
  },
  low: {
    at: settle + 0.95, begin: fight,
    tick: (w, _t, once) => {
      if (once(settle - 1)) { w.boss.hp = 640; w.player.hp = 175; w.player.stamina = 38; w.player.potions = 1; }
      if (once(settle + 0.8)) w.player.hp = 100;
    },
  },
  exhausted: {
    at: settle + 0.1, begin: fight,
    tick: (w, _t, once) => {
      if (once(1)) { w.player.stamina = 4; w.player.hp = 560; }
      if (once(settle)) w.events.emit('player:exhausted', {});
    },
  },
  drink: {
    at: settle + 0.75, begin: fight,
    tick: (w, _t, once) => {
      if (once(settle - 1)) w.player.hp = 260;
      if (once(settle)) w.events.emit('player:drink', { phase: 'start', left: 5 });
      if (once(settle + 0.55)) { w.player.potions--; w.player.hp = 660; w.events.emit('player:drink', { phase: 'heal', left: 4 }); }
    },
  },
  empty: {
    at: settle + 1.6, begin: fight,
    tick: (w, _t, once) => {
      if (once(0.1)) { w.player.potions = 0; w.player.hp = 330; }
      if (once(settle + 1.5)) w.events.emit('player:drink', { phase: 'empty', left: 0 });
    },
  },
  locked: { at: settle + 0.8, begin: fight, tick: (w, _t, once) => { if (once(settle)) w.camRig.mode = 'target'; } },
  heavy: { at: settle + 4, begin: fight, tick: (w, _t, once) => { if (once(1)) w.camRig.mode = 'target'; } },
  parry: { at: settle + 0.3, begin: fight, tick: (w, _t, once) => { if (once(settle)) w.events.emit('hit', { target: 'player', outcome: 'parried', kind: 'light', damage: 0 } as never); } },
  broken: { at: settle + 0.3, begin: fight, tick: (w, _t, once) => { if (once(settle)) { w.player.stamina = 0; w.events.emit('player:guardbreak', {} as never); } } },
  victory: {
    at: WON.words + 1.4, begin: fight,
    tick: (w, _t, once) => { if (once(0)) { w.player.hp = 300; w.player.potions = 2; w.boss.hp = 0; flow(w, 'victory'); } },
  },
  defeat: {
    at: LOST.words + 1.4, begin: fight,
    tick: (w, _t, once) => { if (once(0)) { w.player.hp = 0; w.boss.hp = 700; w.player.potions = 0; flow(w, 'defeat'); } },
  },
  retry: {
    at: LOST.prompt + 1.4, begin: fight,
    tick: (w, _t, once) => {
      if (once(0)) { w.player.hp = 0; w.boss.hp = 700; flow(w, 'defeat'); }
      if (once(LOST.prompt)) flow(w, 'retry_prompt');
    },
  },
  retrywin: {
    at: WON.prompt + 1.4, begin: fight,
    tick: (w, _t, once) => {
      if (once(0)) { w.boss.hp = 0; flow(w, 'victory'); }
      if (once(WON.prompt)) flow(w, 'retry_prompt');
    },
  },
  pause: {
    at: settle + 1, begin: fight,
    tick: (w, _t, once) => {
      if (once(settle)) { w.boss.hp = 1300; w.player.hp = 500; w.paused = true; w.events.emit('pause', { on: true }); }
    },
  },
  swap: {
    at: settle + 0.8, begin: w => { w.style = other; w.events.emit('style', { style: other }); fight(w); },
    tick: (w, _t, once) => { if (once(settle)) { w.style = style; w.events.emit('style', { style }); } },
  },
  wait: { at: settle + 0.8, begin: fight, tick: (w, _t, once) => { if (once(settle)) w.events.emit('style:wait', { style: other }); } },
};

const name = q.get('state') ?? 'fight';
const [sw, sh] = (q.get('size') ?? '').split('x').map(Number);
if (name === 'sheet') sheet(); else await single();

async function single(): Promise<void> {
  const stage = document.getElementById('stage')!, W = sw || innerWidth, H = sh || innerHeight, k = Math.min(1, innerWidth / W, innerHeight / H);
  stage.style.width = W + 'px'; stage.style.height = H + 'px';
  if (k < 1) stage.style.transform = `scale(${k})`;
  if (q.get('bg') !== '0') stage.style.backgroundImage = `url(./ui.bg${style === 'retro' ? '-retro' : ''}.webp)`;

  // the loading screen and the page of the last resort live in index.html, take them from there, with the script that belongs to them
  const doc = new DOMParser().parseFromString(await (await fetch('/index.html')).text(), 'text/html');
  for (const s of doc.querySelectorAll('head style')) document.head.append(document.importNode(s, true));
  for (const id of ['boot', 'fail']) { const e = document.importNode(doc.getElementById(id)!, true); e.style.position = 'absolute'; stage.append(e); }
  const script = document.createElement('script'); script.textContent = doc.querySelector('script:not([type])')!.textContent; document.head.append(script);
  if (name !== 'loading') document.getElementById('boot')?.remove();

  const w: Fake = {
    flow: 'loading', style, paused: false, device, events: new EventBus(),
    player: {
      hp: CFG.player.maxHp, maxHp: CFG.player.maxHp, stamina: 100, maxStamina: 100, potions: Number(q.get('potions') ?? 5), maxPotions: 5,
      state: 'idle', blocking: false, alive: true,
    },
    boss: { hp: CFG.boss.maxHp, maxHp: CFG.boss.maxHp, state: 'pressure', alive: true, targets: [{ id: 'oswald' }] },
    camRig: { mode: 'orbit', target: { id: 'oswald' } },
  };
  await Promise.all(['500 20px "Hud Display"', '500 20px "Hud Text"', 'italic 20px "Hud Text"'].map(f => document.fonts.load(f)));
  const hud = createHud(stage), scene = STATES[name] ?? STATES.fight, done = new Set<number>();
  let t = 0, frame = 0;
  hud.init(w as unknown as World); scene.begin?.(w);
  const once = (at: number) => t >= at && !done.has(at) && !!done.add(at);
  const step = (n: number, dt = 1 / 60) => {
    for (let i = 0; i < n; i++) { scene.tick?.(w, t, once); hud.update({ dt, realDt: dt, time: t, frame: frame++ }); t += dt; }
  };
  Object.assign(window as any, { __ui: { world: w, hud, step, scene, flow: (f: FlowState) => flow(w, f) } });
  await (hud as any).ready; await document.fonts.ready;

  if (q.has('t') || q.has('still')) step(Math.round((q.has('t') ? Number(q.get('t')) : scene.at) * 60));
  else {
    let last = performance.now();
    const loop = (now: number) => { step(1, Math.min(0.05, (now - last) / 1000)); last = now; requestAnimationFrame(loop); };
    requestAnimationFrame(loop); links();
  }
  requestAnimationFrame(() => requestAnimationFrame(() => { (window as any).__ready = true; }));
}

/** links to every state, the other look and the other device */
function links(): void {
  const to = (o: Record<string, string>, text: string) => {
    const p = new URLSearchParams(q); for (const k in o) p.set(k, o[k]);
    return h('a', { href: '?' + p }, text);
  };
  document.body.append(h('div', { id: 'bar' }, ...[...Object.keys(STATES), 'sheet'].map(s => (s === name ? h('b', null, s) : to({ state: s }, s))),
    h('br'), to({ style: other }, 'swap look'), to({ device: device === 'gamepad' ? 'mouse' : 'gamepad' }, 'swap device')));
}

/** all states side by side, each a frozen page of its own */
function sheet(): void {
  document.getElementById('stage')!.remove(); document.body.style.overflow = 'auto';
  const W = sw || 1920, H = sh || 1080, cols = Number(q.get('cols') ?? 4), cw = Math.floor((innerWidth - 6 * (cols + 1)) / cols), k = cw / W;
  const names = q.get('only')?.split(',') ?? Object.keys(STATES), grid = h('div', { id: 'sheet', style: `grid-template-columns:repeat(${cols},${cw}px)` });
  let left = names.length;
  for (const n of names) {
    const page = document.createElement('iframe'); page.width = String(W); page.height = String(H); page.style.transform = `scale(${k})`;
    page.src = `?state=${n}&style=${style}&still=1&device=${device}`;
    const wait = () => {
      if (!(page.contentWindow as any)?.__ready) setTimeout(wait, 60);
      else if (!--left) (window as any).__ready = true;
    };
    page.onload = wait;
    grid.append(h('figure', { style: `height:${Math.round(H * k)}px` }, page, h('figcaption', null, n)));
  }
  document.body.append(grid);
}
