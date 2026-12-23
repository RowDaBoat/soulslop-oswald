/** Loading screen and the page of the last resort. Markup and words of both live in index.html (made from art/index.template.html), so they are there before any script has arrived. This part drives them. */
import type { HudState } from './state';

type Fail = (kind: string, detail: string, look?: string) => void;

export class Boot {
  /** the game cannot start or go on, the page says why */
  failed = false;
  private readonly el = document.getElementById('boot'); private readonly word = this.el?.querySelector('.word') ?? null; private readonly size = this.el?.querySelector('.size') ?? null;
  private told = 0; private shown = 0; private out = 0; private last = '';
  constructor(private readonly s: HudState) {}

  /** The share comes from two places, the files and the shaders, and never goes back on the screen. bytes: how many of them are here, and how many there are */
  report(p: number, label?: string, bytes?: [number, number]): void {
    if (p >= 0) this.told = Math.max(this.told, Math.min(1, p));                                    // a share of nothing is NaN
    if (this.word && label && this.word.textContent !== label) this.word.textContent = label;
    const mb = bytes ? `${Math.round(bytes[0] / 1e6)} of ${Math.round(bytes[1] / 1e6)} MB` : '\u00a0'; if (this.size && this.size.textContent !== mb) this.size.textContent = mb;
  }

  fail(kind: string, detail: string): void {
    this.failed = true; (window as { __fail?: Fail }).__fail?.(kind, detail, document.getElementById('hud')?.dataset.style);
  }

  update(dt: number): void {
    const el = this.el, s = this.s; if (!el || this.out >= 1) return;
    const goal = s.flow !== 'loading' ? 1 : this.told; this.shown += (goal - this.shown) * Math.min(1, dt * 5); if (goal === 1 && this.shown > 0.995) this.shown = 1;
    const p = this.shown.toFixed(3); if (p !== this.last) { this.last = p; el.style.setProperty('--p', p); }
    if (s.flow !== 'loading' && this.shown > 0.97) {
      this.out = Math.min(1, this.out + dt / 0.9); el.style.opacity = String((1 - this.out) ** 1.5); if (this.out >= 1) el.remove();
    }
  }
}
