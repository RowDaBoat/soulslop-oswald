/** The hud: one state, two looks. Reads the world, listens to events, draws. It changes nothing in the game: what is set in the pause panel goes to core/settings, the rest are 'ui:command' events. */
import { gamepads } from '../core/input';
import type { FlowState, Frame, IHud, StyleName, World } from '../core/types';
import { Box, clamp01, h, seg, smooth } from './anim';
import { Boot } from './boot';
import type { Item } from './menu';
import { RetroTheme } from './retro/theme';
import { SoulsTheme } from './souls/theme';
import { HudState } from './state';
import type { HudTheme } from './theme';
import './hud.css';

/** here the mouse turns the camera, an arrow on the picture means nothing */
const PLAYING: readonly FlowState[] = ['intro', 'fight', 'victory', 'defeat', 'retry_prompt'];
const KEYS: Record<string, readonly ['move' | 'step', 1 | -1]> = {
  ArrowUp: ['move', -1], KeyW: ['move', -1], ArrowDown: ['move', 1], KeyS: ['move', 1], ArrowLeft: ['step', -1], KeyA: ['step', -1], ArrowRight: ['step', 1], KeyD: ['step', 1],
};
/** buttons of the standard pad. A direction that is held goes on after a moment */
const PAD = { a: 0, b: 1, up: 12, down: 13, left: 14, right: 15 }, HOLD = 0.4, AGAIN = 0.09;

export class Hud implements IHud {
  /** pictures and typefaces are there */
  readonly ready: Promise<unknown>;
  readonly state = new HudState(); readonly root = h('div.hud', { id: 'hud' });
  /** Two sheets between the picture of the game and the hud, see dusk() */
  private readonly burn = new Box(h('div.dusk.burn')); private readonly shade = new Box(h('div.dusk'));
  private readonly themes: Record<StyleName, HudTheme>; private style: StyleName; private w: World | null = null; private boot: Boot;
  private dpr = 0; private canvasH = 0; private dirty = true; private started = false; private arrow = true;
  private dragged: HTMLElement | null = null; private readonly padWas = new Set<number>(); private padT = 0; private padPaused = false;

  constructor(parent: HTMLElement) {
    this.style = new URLSearchParams(location.search).get('style') === 'retro' ? 'retro' : 'souls';
    const souls = new SoulsTheme(), retro = new RetroTheme(); this.themes = { souls, retro };
    this.root.append(souls.el, retro.el); parent.append(this.burn.el, this.shade.el, this.root); this.burn.opacity(0); this.shade.opacity(0); this.apply();
    new ResizeObserver(() => { this.dirty = true; }).observe(this.root); this.boot = new Boot(this.state); this.fit();
    // the typefaces may arrive after the first layout, and the places of the letters depend on them
    const faces = ['500 20px "Hud Display"', '500 20px "Hud Text"'].map(f => document.fonts.load(f)), again = () => { this.dirty = true; };
    this.ready = Promise.all([souls.ready, ...faces]).then(again, again).then(() => { for (const t of Object.values(this.themes)) t.warm?.(); });
    for (const t of Object.values(this.themes)) this.wire(t.panel);
    const m = this.state.menu; m.command = cmd => this.w?.events.emit('ui:command', { cmd }); m.moved = () => this.w?.events.emit('ui:move', {});
  }

  init(w: World): void {
    this.w = w; if (this.started) return; this.started = true; const s = this.state, ev = w.events; if (w.style) this.setStyle(w.style);
    ev.on('style', e => this.setStyle(e.style)); ev.on('style:wait', e => { s.wish = e.style; s.wishT = 0; }); ev.on('flow', e => s.enter(e.state));
    ev.on('skip:ask', e => { s.askT = 0; s.askFor = e.seconds; });
    ev.on('player:exhausted', () => { s.exhaustedT = 0; }); ev.on('player:guardbreak', () => { s.brokenT = 0; });
    ev.on('player:attack', e => { if (e.kind === 'heavy') s.learn('heavy'); }); ev.on('player:parry', () => s.learn('parry'));
    ev.on('player:drink', e => {
      if (e.phase === 'start') s.drinkT = 0; else if (e.phase === 'heal') s.healT = 0; else if (e.phase === 'empty') s.emptyT = 0; else s.drinkT = 1e9;
    });
    ev.on('hit', e => { if (e.target === 'player' && e.outcome === 'parried') s.parryT = 0; });
    ev.on('loading', e => this.boot.report(e.progress, e.label, e.bytes)); ev.on('failure', e => this.boot.fail(e.kind, e.detail));
  }

  /** first call at start: no caption. Later calls are swaps and show the wipe and the name of the look */
  setStyle(style: StyleName): void {
    this.state.wish = null; if (style === this.style) return; this.style = style; if (this.state.flow !== 'loading') this.state.swapT = 0; this.apply();
    this.themes[style].update(this.state, 0);
  }

  update(f: Frame): void {
    if (this.dirty || devicePixelRatio !== this.dpr || (this.w?.renderer?.domElement.height ?? 0) !== this.canvasH) this.fit();
    const s = this.state, dt = f.realDt > 0 ? Math.min(0.1, f.realDt) : 0; s.read(this.w, dt); this.pad(dt); this.boot.update(dt);
    this.themes[this.style].update(s, dt); this.dusk(s);
    // the panel has the keyboard while it is open: Input leaves keys alone whose target lies in [data-ui]
    const panel = this.themes[this.style].panel; if (s.paused && !this.boot.failed && document.activeElement !== panel) panel.focus({ preventScroll: true });
    const arrow = s.device === 'mouse' && (s.paused || !PLAYING.includes(s.flow));
    if (arrow !== this.arrow) { this.arrow = arrow; document.documentElement.style.cursor = arrow ? '' : 'none'; }
  }

  /**
   * The light goes when a fight has ended, like a lens that closes: stones and mist sink into the dark, flames stay orange and embers bright. Black alone, laid over a finished picture, turns yellow fire
   * into olive mud. The first sheet is black in soft light, which squares every colour: .9 stays .8, .3 falls to .1. The second takes a little from everything.
   */
  private dusk(s: HudState): void {
    const end = s.flow === 'victory' || s.flow === 'defeat' || s.flow === 'retry_prompt', k = end ? smooth(seg(s.endT, s.won ? 4.4 : 1, s.won ? 6.6 : 3)) * (1 - s.calm) : 0;
    this.burn.opacity(k * (s.won ? 0.6 : 0.8)); this.shade.opacity(k * (s.won ? 0.06 : 0.1));
  }

  private apply(): void {
    this.themes.souls.el.style.display = this.style === 'souls' ? '' : 'none';
    this.themes.retro.el.style.display = this.style === 'retro' ? '' : 'none'; this.root.dataset.style = this.style;
  }

  private fit(): void {
    const W = this.root.clientWidth || innerWidth, H = this.root.clientHeight || innerHeight; this.dirty = false; if (!W || !H) return;
    this.dpr = devicePixelRatio;
    // both looks measure, so that a swap has nothing left to do
    const hid = this.style === 'souls' ? this.themes.retro.el : this.themes.souls.el; hid.style.display = ''; hid.style.visibility = 'hidden';
    // pixels of the game's canvas per css pixel: the retro hud takes the size of its own pixels from it
    const cv = this.w?.renderer?.domElement; this.canvasH = cv?.height ?? 0;
    const canvasDpr = this.canvasH ? this.canvasH / H : Math.min(this.dpr, Math.sqrt(5e6 / (W * H)));
    for (const t of Object.values(this.themes)) t.layout(W, H, this.dpr, canvasDpr);
    hid.style.display = 'none'; hid.style.visibility = '';
  }

  /* ---------------------------------------------------- the pause panel: pointer, keys, pad */

  private wire(p: HTMLElement): void {
    const m = this.state.menu, part = (e: Event, what: string) => (e.target as Element).closest<HTMLElement>(`[data-${what}]`), item = (e: Event) => part(e, 'item')?.dataset.item as Item | undefined;
    const slide = (e: PointerEvent) => { const r = this.dragged!.getBoundingClientRect(); m.slide(m.item, clamp01((e.clientX - r.left) / r.width)); };
    p.addEventListener('pointermove', e => {
      if (this.dragged) { slide(e); return; }
      const i = item(e); if (i && (e.movementX || e.movementY)) m.select(i);                       // a resting mouse does not take the choice from the arrow keys
    });
    p.addEventListener('pointerdown', e => {
      const i = item(e); if (i) m.select(i); const s = e.button === 0 ? part(e, 'slide') : null;
      if (s) { this.dragged = s; s.setPointerCapture(e.pointerId); slide(e); }
    });
    for (const n of ['pointerup', 'pointercancel', 'lostpointercapture']) p.addEventListener(n, () => { this.dragged = null; });
    p.addEventListener('click', e => {
      const i = item(e), pick = part(e, 'pick'), step = part(e, 'step'); if (!i || !this.state.paused || part(e, 'slide')) return;
      if (pick) m.pick(i, Number(pick.dataset.pick)); else if (step) m.step(Number(step.dataset.step), i); else m.press(i);
    });
    p.addEventListener('keydown', e => {
      if (e.metaKey || e.ctrlKey || e.altKey) return; const k = KEYS[e.code];
      if (k) m[k[0]](k[1]); else if (e.code === 'Tab') m.move(e.shiftKey ? -1 : 1);
      else if (e.code === 'Enter' || e.code === 'NumpadEnter' || e.code === 'Space') { if (!e.repeat) m.press(); } else return;
      e.preventDefault();
    });
  }

  /** The pad is only read for what belongs to the hud. A chooses, B goes back to the fight, the cross and the left stick walk through the entries. After a failure A loads the page again */
  private pad(dt: number): void {
    const s = this.state, on = s.paused || this.boot.failed; if (!on) { this.padPaused = false; return; }
    const pads = gamepads(), axis = (i: number, sign: number) => pads.some(p => p?.mapping === 'standard' && (p.axes[i] ?? 0) * sign > 0.6);
    const down = (b: number) => pads.some(p => p?.mapping === 'standard' && p.buttons[b]?.pressed), was = this.padWas;
    const held = (b: number) => down(b) || (b === PAD.up ? axis(1, -1) : b === PAD.down ? axis(1, 1) : b === PAD.left ? axis(0, -1) : b === PAD.right ? axis(0, 1) : false);
    // what is held while the panel opens was not meant for it
    if (!this.padPaused) { this.padPaused = true; was.clear(); for (const b of Object.values(PAD)) if (held(b)) was.add(b); this.padT = HOLD; return; }
    this.padT -= dt; const again = this.padT <= 0;
    for (const b of Object.values(PAD)) {
      const now = held(b), fresh = now && !was.has(b), way = b >= PAD.up; if (now) was.add(b); else was.delete(b);
      if (!fresh && !(now && way && again)) continue; this.padT = fresh ? HOLD : AGAIN;
      if (this.boot.failed) { if (b === PAD.a) location.reload(); } else if (b === PAD.a) s.menu.press(); else if (b === PAD.b) s.menu.command('resume');
      else if (b === PAD.up || b === PAD.down) s.menu.move(b === PAD.up ? -1 : 1); else s.menu.step(b === PAD.left ? -1 : 1);
      if (!s.paused || this.w?.paused === false) return;
    }
  }
}
