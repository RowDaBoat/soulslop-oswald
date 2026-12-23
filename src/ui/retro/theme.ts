/** The retro look of the hud: a 16-bit arcade overlay in whole game pixels on two small canvases, the bars below and full-screen pictures above.
 *  Everything moves in steps and is drawn again only when it changed, so a quiet frame costs next to nothing. */
import { h } from '../anim';
import { TEXT } from '../controls';
import { ITEMS } from '../menu';
import type { HudState } from '../state';
import type { HudTheme } from '../theme';
import { FightHud } from './fight';
import { canvas, ctx } from './pixels';
import './retro.css';
import { Screens, type Spot } from './screens';

export class RetroTheme implements HudTheme {
  readonly el = h('div.retro'); private readonly low = canvas(1, 1); private readonly top = canvas(1, 1);
  /** a canvas has nothing to click on, so invisible elements lie above the entries of the pause window */
  readonly panel = h('div.touch', { 'data-ui': 'pause', tabindex: '-1', role: 'dialog', 'aria-label': TEXT.paused }); private readonly spots = new Map<Spot, { el: HTMLElement; at: string }>();
  private readonly fight = new FightHud(ctx(this.low)); private readonly screens = new Screens(ctx(this.top), (what, x, y, w, hh) => this.put(what, x, y, w, hh));
  /** css pixels per game pixel */
  private px = 4; private live = true;

  constructor() {
    this.low.className = this.top.className = 'px'; this.el.append(this.low, this.top, this.panel);
    for (const id of ITEMS) {
      const spot = (what: Spot, attrs: Record<string, string>) => { const el = h('div', attrs); this.panel.append(el); this.spots.set(what, { el, at: '' }); };
      spot(id, { 'data-item': id });
      if (id === 'volume' || id === 'mouse') spot(`${id}.slide`, { 'data-item': id, 'data-slide': '' });
      if (id === 'invert' || id === 'quality') { spot(`${id}.-1`, { 'data-item': id, 'data-step': '-1' }); spot(`${id}.1`, { 'data-item': id, 'data-step': '1' }); }
    }
    this.pointer(false);
  }

  layout(cw: number, ch: number, dpr: number, canvasDpr: number): void {
    // The hud has the pixels of the picture below it: resize() in render/retro.ts divides the canvas into about 240 lines, from the upper left corner.
    // Whole device pixels keep them crisp, and at least 340 columns are needed for all bars. The last column and row may be cut.
    const step = Math.max(1, Math.floor(ch * canvasDpr / 240 + 0.49)), dw = Math.round(cw * dpr), dh = Math.round(ch * dpr);
    const p = Math.max(1, Math.min(Math.round(step * dpr / canvasDpr), Math.floor(dw / 340))), W = Math.ceil(dw / p), H = Math.ceil(dh / p);
    this.px = p / dpr;
    for (const c of [this.low, this.top]) { c.width = W; c.height = H; c.style.width = W * this.px + 'px'; c.style.height = H * this.px + 'px'; }
    this.fight.layout(W, H); this.screens.layout(W, H);
  }

  warm(): void { this.screens.warm(); }

  update(s: HudState): void { this.fight.update(s); this.screens.update(s); if (s.paused !== this.live) this.pointer(s.paused); }

  private put(what: Spot, x: number, y: number, w: number, hh: number): void {
    const s = this.spots.get(what)!, at = [x, y, w, hh].map(v => v * this.px + 'px'), id = at.join(); if (id === s.at) return; s.at = id;
    [s.el.style.left, s.el.style.top, s.el.style.width, s.el.style.height] = at;
  }
  private pointer(on: boolean): void { this.live = on; this.low.style.visibility = on ? 'hidden' : ''; this.panel.style.visibility = on ? '' : 'hidden'; this.panel.style.pointerEvents = on ? 'auto' : 'none'; }
}
