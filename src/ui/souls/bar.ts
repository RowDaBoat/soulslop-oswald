/** A bar of the souls look: a sunken well, a pale ghost and the fill, both moved by transforms only, inside an engraved frame. */
import { Box, h, markup, move } from '../anim';
import { barFrame } from './ornaments';

export class SoulsBar {
  readonly el: HTMLElement; readonly well = h('div.well'); readonly fill = new Box(h('div.fill')); readonly ghost = new Box(h('div.ghost'));
  private frame: HTMLElement | null = null; private w = 1; private dpr = 1; private a = -1; private b = -1;
  constructor(kind: string, private readonly root: 'left' | 'right') {
    this.el = h(`div.bar.${kind}`); this.well.append(this.ghost.el, this.fill.el); this.el.append(this.well);
  }
  layout(w: number, height: number, dpr: number, frame: 'left' | 'right' | 'both'): void {
    this.w = w; this.dpr = dpr; this.a = this.b = -1;
    this.el.style.width = w + 'px'; this.el.style.height = height + 'px';
    this.frame?.remove(); this.el.append(this.frame = markup(barFrame(w, height, 1 / dpr, frame)));
  }
  /** both 0..1. Writes only when the picture changes by a device pixel */
  set(value: number, ghost: number): void {
    const n = this.w * this.dpr, a = value <= 0 ? 0 : Math.max(1, Math.round(value * n)), b = Math.round(ghost * n), s = this.root === 'right' ? 1 : -1;
    if (a !== this.a) { this.a = a; this.fill.transform(move(s * (n - a) / this.dpr)); }
    if (b !== this.b) { this.b = b; this.ghost.transform(move(s * (n - b) / this.dpr)); }
  }
}
