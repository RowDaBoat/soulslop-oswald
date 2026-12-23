/** What the player may set in the pause panel. Kept in the browser. The hud writes, whoever needs a value reads it every time or listens. */
export type PictureQuality = 'high' | 'medium' | 'low';
export interface Settings {
  /** 0..1 */
  volume: number;
  /** multiplies the turn of the camera per mouse count, .25..3 */
  mouse: number;
  invertY: boolean;
  /** null: nobody has chosen, the renderer decides. `?quality=` in the address wins over it */
  quality: PictureQuality | null;
}

const STORE = 'oswald.settings', DEFAULTS: Settings = { volume: .8, mouse: 1, invertY: false, quality: null };
const between = (v: unknown, a: number, b: number, otherwise: number) => typeof v === 'number' && v >= a && v <= b ? v : otherwise;

function load(): Settings {
  let o: Partial<Settings> = {};
  try { o = JSON.parse(localStorage.getItem(STORE) ?? '{}') ?? {}; } catch { /* storage may be blocked or hold rubbish */ }
  return {
    volume: between(o.volume, 0, 1, DEFAULTS.volume), mouse: between(o.mouse, .25, 3, DEFAULTS.mouse), invertY: o.invertY === true,
    quality: (['high', 'medium', 'low'] as const).find(q => q === o.quality) ?? null,
  };
}

const values = load(), listeners = new Set<(key: keyof Settings) => void>();
export const settings: Readonly<Settings> = values;
export function setSetting<K extends keyof Settings>(key: K, value: Settings[K]): void {
  if (values[key] === value) return;
  values[key] = value;
  try { localStorage.setItem(STORE, JSON.stringify(values)); } catch { /* see above */ }
  for (const l of listeners) l(key);
}
export function onSetting(l: (key: keyof Settings) => void): () => void { listeners.add(l); return () => listeners.delete(l); }
