/** Small helpers for time driven DOM motion. Everything the hud shows is a pure function of its state and clocks, so a swap of the theme,
 *  a paused game or a stepped test (`?manual=1`) always lands on the right picture. */

export const clamp01 = (x: number) => (x < 0 ? 0 : x > 1 ? 1 : x);
/** 0 before a, 1 after b, linear between */
export const seg = (t: number, a: number, b: number) => clamp01((t - a) / (b - a));
export const lerp = (a: number, b: number, k: number) => a + (b - a) * k;
export const outCubic = (x: number) => 1 - (1 - x) ** 3;
export const outQuint = (x: number) => 1 - (1 - x) ** 5;
export const smooth = (x: number) => x * x * (3 - 2 * x);
/** in and out again: rises over [a,b], holds, falls over [c,d] */
export const window4 = (t: number, a: number, b: number, c: number, d: number) => Math.min(smooth(seg(t, a, b)), 1 - smooth(seg(t, c, d)));

/** values for Box.transform: a shift in px, a scale */
export const move = (x: number, y = 0) => `translate3d(${x.toFixed(2)}px,${y.toFixed(2)}px,0)`;
export const scale = (k: number) => `scale(${k.toFixed(4)})`;

/** An element whose style is only touched when a value really changes. */
export class Box<E extends HTMLElement = HTMLElement> {
  private op = 1; private tf = ''; private pv = ''; private tx: string | null = null; private hidden = false;
  constructor(readonly el: E) {}
  /** 0 also takes the element out of painting and compositing */
  opacity(v: number): void {
    const q = v <= 0.002 ? 0 : v >= 0.998 ? 1 : Math.round(v * 250) / 250; if (q === this.op) return;
    this.op = q; this.el.style.opacity = q === 1 ? '' : String(q);
    if ((q === 0) !== this.hidden) { this.hidden = q === 0; this.el.style.visibility = this.hidden ? 'hidden' : ''; }
  }
  transform(v: string): void { if (v !== this.tf) { this.tf = v; this.el.style.transform = v; } }
  /** one css variable per element, e.g. '--s' */
  prop(name: string, v: string): void { if (v !== this.pv) { this.pv = v; this.el.style.setProperty(name, v); } }
  text(v: string): void { if (v !== this.tx) { this.tx = v; this.el.textContent = v; } }
}

/** element factory: h('div.a.b', { attr }, ...children) */
export function h(sel: string, attrs?: Record<string, string> | null, ...kids: (Node | string)[]): HTMLElement {
  const [tag, ...cls] = sel.split('.'); const e = document.createElement(tag || 'div'); if (cls.length) e.className = cls.join(' ');
  if (attrs) for (const k in attrs) e.setAttribute(k, attrs[k]);
  for (const k of kids) e.append(k); return e;
}
/** element from markup, for inline svg */
export function markup(html: string): HTMLElement {
  const t = document.createElement('template'); t.innerHTML = html.trim(); return t.content.firstElementChild as HTMLElement;
}
