/** The pause panel as a list of entries: what is chosen, what a key, a button or the pointer changes. Both looks only draw it, the hud feeds it. */
import { setSetting, settings, type Settings } from '../core/settings';
import { TEXT } from './controls';

export type Item = 'resume' | 'restart' | 'volume' | 'mouse' | 'invert' | 'quality';
export const ITEMS: readonly Item[] = ['resume', 'restart', 'volume', 'mouse', 'invert', 'quality'];

/** Speeds of the mouse, close together where a little makes a difference. Twenty of them, as many as the volume has steps: both are bars of twenty cells */
const SPEEDS = [0.25, 0.3, 0.35, 0.4, 0.5, 0.6, 0.7, 0.8, 0.9, 1, 1.1, 1.25, 1.4, 1.6, 1.8, 2, 2.25, 2.5, 2.75, 3];
export const CELLS = SPEEDS.length;
const QUALITY = ['low', 'medium', 'high'] as const;
const clamp = (x: number, a: number, b: number) => Math.max(a, Math.min(b, x));

export class Menu {
  /** number of the chosen entry */
  at = 0;
  /** while he only walks in there is nothing to begin again */
  canRestart = true;
  command: (cmd: 'resume' | 'retry') => void = () => {};
  /** another entry is chosen, or a value has made a step that can be seen: it ticks */
  moved: () => void = () => {};

  get item(): Item { return ITEMS[this.at]; }
  usable(i: Item): boolean { return i !== 'restart' || this.canRestart; }
  open(canRestart: boolean): void { this.at = 0; this.canRestart = canRestart; }

  select(i: Item): void { if (this.usable(i) && i !== this.item) { this.at = ITEMS.indexOf(i); this.moved(); } }
  move(d: number): void { do this.at = (this.at + d + ITEMS.length) % ITEMS.length; while (!this.usable(this.item)); this.moved(); }

  /** Enter, A or a click on the words of an entry */
  press(i: Item = this.item): void {
    if (!this.usable(i)) return;
    if (i === 'resume') this.command('resume'); else if (i === 'restart') this.command('retry');
    else { const o = this.options(i); if (o.length) this.pick(i, (this.chosen(i) + 1) % o.length); }
  }
  /** left and right */
  step(d: number, i: Item = this.item): void {
    if (i === 'volume') this.volume(settings.volume + d / CELLS);
    else if (i === 'mouse') this.set('mouse', SPEEDS[clamp(this.speed + d, 0, CELLS - 1)]);
    else if (this.options(i).length) this.pick(i, clamp(this.chosen(i) + d, 0, this.options(i).length - 1));
  }

  /* ---- entries with a slider */
  /** how much of the bar is full, 0..1 */
  share(i: Item): number { return i === 'volume' ? settings.volume : (this.speed + 1) / CELLS; }
  slide(i: Item, share: number): void { if (i === 'volume') this.volume(share); else if (i === 'mouse') this.set('mouse', SPEEDS[clamp(Math.round(share * CELLS) - 1, 0, CELLS - 1)]); }
  number(i: Item): string { return i === 'volume' ? String(Math.round(settings.volume * 100)) : settings.mouse.toFixed(2).replace(/0$/, ''); }
  private get speed(): number { let b = 0; SPEEDS.forEach((v, k) => { if (Math.abs(v - settings.mouse) < Math.abs(SPEEDS[b] - settings.mouse)) b = k; }); return b; }
  private volume(v: number): void {
    const cell = () => Math.round(settings.volume * CELLS), was = cell(); setSetting('volume', Math.round(clamp(v, 0, 1) * 100) / 100); if (cell() !== was) this.moved();
  }
  private set<K extends keyof Settings>(key: K, v: Settings[K]): void { if (settings[key] !== v) { setSetting(key, v); this.moved(); } }

  /* ---- entries with a few words to choose from */
  options(i: Item): readonly string[] { return i === 'invert' ? TEXT.tilt : i === 'quality' ? TEXT.quality : []; }
  chosen(i: Item): number { return i === 'invert' ? Number(settings.invertY) : QUALITY.indexOf(settings.quality ?? 'high'); }
  pick(i: Item, n: number): void { if (n === this.chosen(i)) return; if (i === 'invert') this.set('invertY', n === 1); else if (i === 'quality') this.set('quality', QUALITY[n]); }
}
