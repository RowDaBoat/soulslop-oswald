/** Drawing in whole game pixels: bitmap text with colour ramps, hard outlines and bevels, sprites from letter maps. Results are cached canvases. */
import type { BitFont } from './fonts';
import { PAL } from './sprites';

export type Cv = HTMLCanvasElement;
export const canvas = (w: number, h: number): Cv => {
  const c = document.createElement('canvas'); c.width = Math.max(1, w); c.height = Math.max(1, h); return c;
};
export const ctx = (c: Cv) => c.getContext('2d')!;
const rgb = (h: string) => [parseInt(h.slice(1, 3), 16), parseInt(h.slice(3, 5), 16), parseInt(h.slice(5, 7), 16)] as const;

/** The pixels of a picture, read from a copy: a canvas that is read itself loses its place on the graphics card */
export function bits(cv: Cv): ImageData {
  const c = canvas(cv.width, cv.height).getContext('2d', { willReadFrequently: true })!; c.drawImage(cv, 0, 0); return c.getImageData(0, 0, cv.width, cv.height);
}

/** a bit mask with its size */
interface Mask { w: number; h: number; d: Uint8Array }
const at = (m: Mask, x: number, y: number) => (x >= 0 && y >= 0 && x < m.w && y < m.h ? m.d[y * m.w + x] : 0);

/** doubles a mask and rounds its steps (EPX), so that large letters keep the density of the small ones */
function twice(m: Mask): Mask {
  const o: Mask = { w: m.w * 2, h: m.h * 2, d: new Uint8Array(m.w * m.h * 4) };
  for (let y = 0; y < m.h; y++) for (let x = 0; x < m.w; x++) {
    const p = at(m, x, y), a = at(m, x, y - 1), b = at(m, x + 1, y), c = at(m, x - 1, y), d = at(m, x, y + 1); let q = [p, p, p, p];
    if (c === a && c !== d && a !== b) q[0] = a; if (a === b && a !== c && b !== d) q[1] = b; if (d === c && d !== b && c !== a) q[2] = c;
    if (b === d && b !== a && d !== c) q[3] = d;
    const i = y * 2 * o.w + x * 2; o.d[i] = q[0]; o.d[i + 1] = q[1]; o.d[i + o.w] = q[2]; o.d[i + o.w + 1] = q[3];
  }
  return o;
}

export function measure(f: BitFont, text: string, gap = 0): number {
  let w = 0; for (const c of text) w += (c === ' ' ? f.space : f.g[c]?.[1] ?? f.space) + gap; return w - gap;
}

function mask(f: BitFont, text: string, gap: number): Mask {
  const ext = measure(f, text, gap) + 4, m: Mask = { w: ext, h: f.h, d: new Uint8Array(ext * f.h) }; let x = 0;
  for (const c of text) {
    const g = f.g[c]; if (!g) { x += f.space + gap; continue; }
    const [w, adv, rows] = g, n = (w + 3) >> 2;
    for (let y = 0; y < f.h; y++) {
      const v = parseInt(rows.slice(y * n, y * n + n) || '0', 16);
      for (let i = 0; i < w; i++) if ((v >> (n * 4 - 1 - i)) & 1 && x + i < m.w) m.d[y * m.w + x + i] = 1;
    }
    x += adv + gap;
  }
  // the picture ends with the last letter, so that centred lines and lines on the right margin sit exactly
  const used = (i: number) => { for (let y = 0; y < m.h; y++) if (m.d[y * m.w + i]) return true; return false; }; let w = m.w;
  while (w > 1 && !used(w - 1)) w--;
  const o: Mask = { w, h: m.h, d: new Uint8Array(w * m.h) }; for (let y = 0; y < m.h; y++) o.d.set(m.d.subarray(y * m.w, y * m.w + w), y * w); return o;
}

export interface Ink {
  /** colours from the top row to the bottom row, stretched over the cap height */
  ramp: readonly string[];
  /** bevel: colour of edges that look up-left / down-right, blended over the ramp */
  hi?: string; lo?: string;
  /** rings around the letters, from the inside out */
  outline?: readonly string[];
  shadow?: string; shadowAt?: readonly [number, number];
  gap?: number; double?: boolean;
}
const inks = new Map<Ink, number>(), texts = new Map<string, Cv>();

/** text as a picture. The letters start at (pad, pad) with pad = number of outlines */
export function ink(f: BitFont, text: string, s: Ink): Cv {
  let id = inks.get(s); if (id === undefined) inks.set(s, (id = inks.size)); const key = `${id}|${f.h}|${text}`; const hit = texts.get(key);
  if (hit) return hit;
  if (texts.size > 400) texts.clear();
  let m = mask(f, text, s.gap ?? 0); if (s.double) m = twice(m);
  const pad = s.outline?.length ?? 0, [sx, sy] = s.shadow ? s.shadowAt ?? [1, 1] : [0, 0], W = m.w + pad * 2 + sx, H = m.h + pad * 2 + sy;
  const cv = canvas(W, H), c = ctx(cv), im = c.createImageData(W, H), p = im.data;
  const cap = (s.double ? 2 : 1) * f.base, ramp = s.ramp.map(rgb), hi = s.hi ? rgb(s.hi) : null, lo = s.lo ? rgb(s.lo) : null,
    rings = (s.outline ?? []).map(rgb), sh = s.shadow ? rgb(s.shadow) : null;
  const put = (x: number, y: number, k: readonly number[]) => { const i = (y * W + x) * 4; p[i] = k[0]; p[i + 1] = k[1]; p[i + 2] = k[2]; p[i + 3] = 255; };
  // grow the shape ring by ring
  const lvl = new Uint8Array(W * H); for (let y = 0; y < m.h; y++) for (let x = 0; x < m.w; x++) if (m.d[y * m.w + x]) lvl[(y + pad) * W + x + pad] = 1;
  for (let r = 0; r < pad; r++) {
    const src = lvl.slice();
    for (let y = 0; y < H - sy; y++) for (let x = 0; x < W - sx; x++) {
      if (src[y * W + x]) continue; let n = 0;
      for (let j = -1; j <= 1 && !n; j++) for (let i = -1; i <= 1; i++) {
        if ((i && j && r) || y + j < 0 || y + j >= H || x + i < 0 || x + i >= W) continue; if (src[(y + j) * W + x + i]) { n = 1; break; }
      }
      if (n) lvl[y * W + x] = r + 2;
    }
  }
  if (sh) for (let y = H - 1; y >= sy; y--) for (let x = W - 1; x >= sx; x--) if (!lvl[y * W + x] && lvl[(y - sy) * W + x - sx]) put(x, y, sh);
  for (let y = 0; y < H; y++) for (let x = 0; x < W; x++) {
    const l = lvl[y * W + x]; if (!l) continue; if (l > 1) { put(x, y, rings[l - 2]); continue; }
    const mx = x - pad, my = y - pad, t = Math.min(0.999, Math.max(0, my / cap)); let k: readonly number[] = ramp[Math.floor(t * ramp.length)];
    if (hi && (!at(m, mx, my - 1) || !at(m, mx - 1, my))) k = hi; else if (lo && (!at(m, mx, my + 1) || !at(m, mx + 1, my))) k = lo; put(x, y, k);
  }
  c.putImageData(im, 0, 0); texts.set(key, cv); return cv;
}

/** a sprite from letter rows. swap replaces palette letters, e.g. { R: '#fff' } */
export function sprite(art: { full?: string; half?: string; flip?: string }, swap?: Record<string, string>): Cv {
  const kind = art.half ? 'half' : art.flip ? 'flip' : 'full'; let rows = (art[kind] as string).replace(/^\n/, '').split('\n');
  if (kind === 'half') rows = rows.map(r => r + [...r].reverse().join('')); else if (kind === 'flip') rows = [...rows, ...rows.slice().reverse()];
  const cv = canvas(rows[0].length, rows.length), c = ctx(cv);
  rows.forEach((r, y) => { for (let x = 0; x < r.length; x++) { const k = swap?.[r[x]] ?? PAL[r[x]]; if (k) { c.fillStyle = k; c.fillRect(x, y, 1, 1); } } });
  return cv;
}
/** where a letter sits in a sprite: list of [x, y] */
export function pixelsOf(art: { full?: string; half?: string }, letter: string): [number, number][] {
  let rows = (art.half ?? art.full ?? '').replace(/^\n/, '').split('\n'); if (art.half) rows = rows.map(r => r + [...r].reverse().join(''));
  const o: [number, number][] = []; rows.forEach((r, y) => { for (let x = 0; x < r.length; x++) if (r[x] === letter) o.push([x, y]); }); return o;
}
/** the same picture in one flat colour */
export function flat(src: Cv, colour: string): Cv {
  const o = canvas(src.width, src.height), c = ctx(o); c.drawImage(src, 0, 0); c.globalCompositeOperation = 'source-in'; c.fillStyle = colour;
  c.fillRect(0, 0, o.width, o.height); return o;
}
/** ordered dither: true where a pixel of the given density (0..1) is set */
const B4 = [0, 8, 2, 10, 12, 4, 14, 6, 3, 11, 1, 9, 15, 7, 13, 5];
export const dither = (x: number, y: number, k: number) => k * 16 > B4[(y & 3) * 4 + (x & 3)] + 0.5;
