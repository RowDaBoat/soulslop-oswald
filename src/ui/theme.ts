import type { HudState } from './state';
/** One look of the hud. Both exist from the start, only one is shown and updated. */
export interface HudTheme {
  readonly el: HTMLElement;
  /** The pause panel, takes pointer and keys while paused. An element for each entry carries data-item, inside of it a slider is marked data-slide, a word to choose data-pick, an arrow data-step */
  readonly panel: HTMLElement;
  /** prepares pictures while the game loads */
  warm?(): void;
  /** size in css pixels, device pixels per css pixel, pixels of the game's canvas per css pixel */
  layout(w: number, h: number, dpr: number, canvasDpr: number): void;
  update(s: HudState, dt: number): void;
}
