/** Building blocks of the retro hud, all in whole game pixels: segmented bars, windows, dithered veils, button glyphs. */
import { CONTROLS, TEXT, type Part } from '../controls';
import { ARCADE, SMALL } from './fonts';
import { CAPS, GOLD, PLAIN, PLAIN_GOLD } from './inks';
import { canvas, ctx, dither, ink, measure, sprite, type Cv, type Ink } from './pixels';
import { GLYPHS, PAL } from './sprites';

export type C2D = CanvasRenderingContext2D;
const K = PAL.k;
const fill = (c: C2D, colour: string, x: number, y: number, w: number, h: number) => { c.fillStyle = colour; c.fillRect(x, y, w, h); };

/* ------------------------------------------------------------------- bars */

/** the eight rows of a full cell */
const CELL = {
  hp: ['#ffb8a0', '#ff6850', '#ff4038', '#e82838', '#d01c38', '#b01038', '#8a0c30', '#5c0824'],
  boss: ['#ffc0a8', '#ff7858', '#ff4038', '#e42030', '#c01430', '#9c0c30', '#74082c', '#4a0620'],
  stamina: ['#e0ffb0', '#90f068', '#50d850', '#30b84c', '#20984a', '#187844', '#10583c', '#0c4034'],
  ghost: ['#fff8d8', '#ffeca0', '#ffd860', '#ffc040', '#f0a030', '#d08020', '#a86018', '#784010'],
  flash: ['#ffffff', '#ffffff', '#fffbe8', '#fff3c0', '#ffeca0', '#ffdc80', '#f0b850', '#c08830'],
};
export type CellKind = keyof typeof CELL;
const baked = new Map<string, Cv>();
const bake = (id: string, w: number, h: number, paint: (c: C2D) => void): Cv => {
  let cv = baked.get(id); if (!cv) { cv = canvas(w, h); paint(ctx(cv)); baked.set(id, cv); } return cv;
};

/** a row of n full cells, clear between them */
const row = (kind: CellKind, n: number, w: number, h: number): Cv => bake(`${kind}${n}x${w}x${h}`, barWidth(n, w), h, c => {
  const k = CELL[kind];
  for (let i = 0; i < n; i++) {
    const X = i * (w + 1); for (let y = 0; y < h; y++) fill(c, k[Math.min(7, Math.floor(y * 8 / h))], X, y, w, 1);
    if (w > 3) { fill(c, k[0], X, 0, 1, h - 2); fill(c, k[6], X + w - 1, 2, 1, h - 2); }                     // lit edge, shaded edge
  }
});

/** black hull, gold rim with light above and dark below, empty cells */
const hull = (n: number, w: number, h: number): Cv => { const W = barWidth(n, w); return bake(`hull${n}x${w}x${h}`, W + 6, h + 6, c => {
  fill(c, K, 0, 1, W + 6, h + 4); fill(c, K, 1, 0, W + 4, h + 6);
  fill(c, PAL.y, 1, 1, W + 4, 1); fill(c, PAL.Y, 2, 1, Math.round(W * 0.3), 1); fill(c, PAL.Y, 3 + Math.round(W * 0.7), 1, 3, 1);
  fill(c, PAL.G, 1, 2, 1, h + 2); fill(c, PAL.G, W + 4, 2, 1, h + 2); fill(c, PAL.g, 1, h + 4, W + 4, 1); fill(c, K, 2, 2, W + 2, h + 2);
  for (let i = 0; i < n; i++) { fill(c, '#2c1838', 3 + i * (w + 1), 3, w, h); fill(c, '#3e2450', 3 + i * (w + 1), 2 + h, w, 1); }
}); };

export interface Bar {
  x: number; y: number;
  /** n cells of w x h pixels, one pixel between them */
  n: number; w: number; h: number;
  value: number; ghost: number; kind: CellKind;
  /** the cells start at this side */
  from: 'left' | 'right';
  /** colour of the part that was just lost, and of the full part while it flashes */
  lost?: CellKind; lit?: boolean;
}
export const barWidth = (n: number, w: number) => n * (w + 1) - 1;

export function bar(c: C2D, b: Bar): void {
  const { x, y, n, w, h } = b, W = barWidth(n, w), left = b.from === 'left', full = Math.round(b.value * n * w), ghost = Math.round(b.ghost * n * w);
  /** pixels of health to pixels on the screen, the gaps between the cells included */
  const len = (v: number) => (v > 0 ? v + Math.floor((v - 1) / w) : 0),
    strip = (cv: Cv, l: number) => { if (l > 0) c.drawImage(cv, left ? 0 : W - l, 0, l, h, left ? x : x + W - l, y, l, h); };
  c.drawImage(hull(n, w, h), x - 3, y - 3); if (ghost > full) strip(row(b.lost ?? 'ghost', n, w, h), len(ghost)); const l = len(full);
  strip(row(b.lit ? 'flash' : b.kind, n, w, h), l);
  if (full % w) fill(c, '#ffffff', left ? x + l - 1 : x + W - l, y, 1, h - 1);
}

/* ---------------------------------------------------------------- surfaces */

/** a window as in old role-playing games: blue dithered glass, double gold edge, studs in the corners */
export function panel(c: C2D, x: number, y: number, w: number, h: number): void {
  fill(c, K, x + 1, y, w - 2, h); fill(c, K, x, y + 1, w, h - 2);
  fill(c, PAL.y, x + 1, y + 1, w - 2, 1); fill(c, PAL.y, x + 1, y + 1, 1, h - 2); fill(c, PAL.G, x + 1, y + h - 2, w - 2, 1);
  fill(c, PAL.G, x + w - 2, y + 1, 1, h - 2); fill(c, K, x + 2, y + 2, w - 4, h - 4);
  // alpha, blue, green, red
  const glass = [0xff983a2c, 0xff8a3024, 0xff70241c, 0xff541a16], gw = w - 6, gh = h - 6, cv = canvas(gw, gh), g = ctx(cv),
    im = g.createImageData(gw, gh), d = new Uint32Array(im.data.buffer);
  for (let j = 0; j < gh; j++) {
    const t = j / gh * 3, a = Math.floor(t); for (let i = 0; i < gw; i++) d[j * gw + i] = glass[Math.min(3, a + (dither(i, j, t - a) ? 1 : 0))];
  }
  g.putImageData(im, 0, 0); c.drawImage(cv, x + 3, y + 3);
  for (const [i, j] of [[0, 0], [w - 5, 0], [0, h - 5], [w - 5, h - 5]]) {
    fill(c, K, x + i, y + j, 5, 5); fill(c, PAL.Y, x + i + 1, y + j + 1, 3, 3); fill(c, '#e02838', x + i + 2, y + j + 2, 1, 1);
  }
}

const veils = new Map<string, Cv>();
/** darkness whose density runs from a (top) to b (bottom) in eight dithered steps, soft enough to read letters on it */
export function veil(c: C2D, x: number, y: number, w: number, h: number, a: number, b = a): void {
  if (w <= 0 || h <= 0) return; const id = `${w}x${h}|${a}|${b}`; let cv = veils.get(id);
  if (!cv) {
    // the pattern repeats every four pixels
    cv = canvas(w, h); const g = ctx(cv), im = g.createImageData(w, h), d = new Uint32Array(im.data.buffer), four = new Uint32Array(4);
    for (let j = 0; j < h; j++) {
      const q = (a + (b - a) * j / h) * 8, k = Math.floor(q);
      for (let i = 0; i < 4; i++) four[i] = (Math.min(255, (k + (dither(i, j, q - k) ? 1 : 0)) * 32) << 24 | 0x120408) >>> 0;
      for (let i = 0, o = j * w; i < w; i++) d[o + i] = four[i & 3];
    }
    g.putImageData(im, 0, 0); if (veils.size > 16) veils.clear(); veils.set(id, cv);
  }
  c.drawImage(cv, x, y);
}

/* ------------------------------------------------------------------ glyphs */

const glyphs = new Map<string, Cv>();
const glyph = (n: string): Cv => { let g = glyphs.get(n); if (!g) glyphs.set(n, (g = sprite(GLYPHS[n]))); return g; };
const RED = '#ff5838', CYAN = '#58d0ff';

function keycap(c: C2D | null, t: string, x: number, y: number, pad: boolean): number {
  const tw = measure(SMALL, t), w = Math.max(11, tw + 5); if (!c) return w;
  fill(c, K, x + 1, y, w - 2, 11); fill(c, K, x, y + 1, w, 9); fill(c, pad ? '#58d0b0' : '#f0f0ff', x + 1, y + 1, w - 2, 7);
  fill(c, pad ? '#288078' : '#9c98b8', x + 1, y + 8, w - 2, 2);
  c.drawImage(ink(SMALL, t, CAPS), x + Math.round((w - tw + 1) / 2), y + 1); return w;
}
/** shoulder buttons are blue, triggers orange */
function shoulder(c: C2D | null, t: string, x: number, y: number): number {
  const w = 17; if (!c) return w; const [face, light, dark] = t[1] === '2' ? ['#ff9838', '#ffe0a0', '#b04818'] : ['#78a8ff', '#d0e4ff', '#3858b8'];
  fill(c, K, x + 1, y, w - 2, 11); fill(c, K, x, y + 1, w, 10); fill(c, face, x + 1, y + 1, w - 2, 9); fill(c, light, x + 2, y + 1, w - 4, 1);
  fill(c, dark, x + 1, y + 8, w - 2, 2); fill(c, K, t[0] === 'L' ? x + 1 : x + w - 2, y + 1, 1, 1);
  c.drawImage(ink(SMALL, t, CAPS), x + 3, y + 1); return w;
}
function mouse(c: C2D | null, v: string, x: number, y: number): number {
  if (!c) return 9; c.drawImage(glyph('mouse'), x, y);
  if (v === 'left') { fill(c, RED, x + 2, y + 1, 2, 1); fill(c, RED, x + 1, y + 2, 3, 3); }
  else if (v === 'right') { fill(c, RED, x + 5, y + 1, 2, 1); fill(c, RED, x + 5, y + 2, 3, 3); }
  else if (v === 'middle') { fill(c, RED, x + 4, y + 1, 1, 4); fill(c, RED, x + 3, y + 2, 3, 2); }
  else { fill(c, CYAN, x + 3, y + 7, 3, 1); fill(c, CYAN, x + 4, y + 6, 1, 3); }
  return 9;
}
/** the rows of the letters on the sticks, three bits each */
const STICK: Record<string, number[]> = { l: [4, 4, 4, 4, 7], r: [6, 5, 6, 5, 5] };
/** tilted (four lights) or pressed (red) */
function stick(c: C2D | null, v: string, x: number, y: number): number {
  if (!c) return 11; const click = v.endsWith('c'); c.drawImage(glyph('stick'), x, y);
  if (click) { fill(c, RED, x + 3, y + 2, 5, 7); fill(c, RED, x + 2, y + 3, 7, 5); } else for (const [i, j] of [[5, 1], [5, 9], [1, 5], [9, 5]]) fill(c, CYAN, x + i, y + j, 1, 1);
  STICK[v[0]].forEach((bits, j) => { for (let i = 0; i < 3; i++) if (bits & (4 >> i)) fill(c, click ? '#ffffff' : K, x + 4 + i, y + 3 + j, 1, 1); });
  return 11;
}
/** the arms that count are lit */
function dpad(c: C2D | null, v: string, x: number, y: number): number {
  if (!c) return 11; c.drawImage(glyph('dpad'), x, y);
  for (const [i, j] of v === 'up' ? [[4, 1]] : v === 'ud' ? [[4, 1], [4, 7]] : [[1, 4], [7, 4]]) { fill(c, PAL.Y, x + i, y + j, 3, 2); fill(c, PAL.y, x + i, y + j + 2, 3, 1); }
  return 11;
}
/** the four buttons under the right thumb. One of them is meant, or any */
function face(c: C2D | null, v: string, x: number, y: number): number {
  if (c) for (const [i, j, k, n] of [[4, 0, CYAN, ''], [0, 4, '#ff70b0', ''], [8, 4, RED, 'b'], [4, 8, '#78f068', 'a']] as const) {
    const on = v === 'any' || v === n; fill(c, K, x + i, y + j - 1, 4, 5); fill(c, K, x + i - 1, y + j, 6, 3); fill(c, on ? k : '#6c6890', x + i, y + j, 4, 3); if (on) fill(c, '#ffffff', x + i, y + j, 1, 1);
  }
  return 12;
}
/** the button with the blue cross */
function cross(c: C2D | null, x: number, y: number): number {
  if (c) { fill(c, K, x + 2, y, 7, 11); fill(c, K, x, y + 2, 11, 7); fill(c, K, x + 1, y + 1, 9, 9); fill(c, '#48506c', x + 2, y + 1, 7, 9); fill(c, '#48506c', x + 1, y + 2, 9, 7); for (let i = 0; i < 5; i++) { fill(c, '#90c0ff', x + 3 + i, y + 3 + i, 1, 1); fill(c, '#90c0ff', x + 7 - i, y + 3 + i, 1, 1); } }
  return 11;
}
/** two arrow keys: up and down, or left and right */
function arrows(c: C2D | null, v: string, x: number, y: number): number {
  if (c) for (const n of [0, 1]) {
    const X = x + n * 12; keycap(c, '', X, y, false);
    for (let i = 0; i < 3; i++) { const q = n ? 2 - i : i; if (v === 'ud') fill(c, K, X + 5 - q, y + 3 + i, 1 + q * 2, 1); else fill(c, K, X + 4 + i, y + 4 - q, 1, 1 + q * 2); }
  }
  return 23;
}

/** draws one part of a binding and returns its width. c = null only measures. y = top of a row of 11 pixels */
export function part(c: C2D | null, p: Part, x: number, y: number, text: Ink = PLAIN): number {
  if (p[0] !== '@') { const t = p.toUpperCase(); if (c) c.drawImage(ink(SMALL, t, text), x, y + 2); return measure(SMALL, t) - 1; }
  const [kind, v] = p.slice(1).split(':');
  switch (kind) {
    case 'key': return keycap(c, v.toUpperCase(), x, y, false);
    case 'pad': return v.length > 2 ? keycap(c, v.toUpperCase(), x, y, true) : shoulder(c, v, x, y);
    case 'mouse': return mouse(c, v, x, y);
    case 'stick': return stick(c, v, x, y);
    case 'dpad': return dpad(c, v, x, y);
    case 'face': return face(c, v, x, y);
    case 'cross': return cross(c, x, y);
    case 'arrows': return arrows(c, v, x, y);
    default: { const w = keycap(c, 'ANY', x, y, false); return w + 3 + mouse(c, 'left', x + w + 3, y); }
  }
}
/** draws a row of parts and returns its width */
export const binding = (c: C2D | null, parts: readonly Part[], x: number, y: number, text?: Ink): number => {
  let w = 0; for (const p of parts) w += part(c, p, x + w, y, text) + 3; return w - 3;
};

/** How much a list of controls says: signs with their names, signs only, or nothing but what a narrow screen has room for */
export type Fit = 'words' | 'signs' | 'least';
const shorten = (parts: readonly Part[], fit: Fit): Part[] => parts.filter((p, i) =>
  p[0] === '@' || p === '+' || p === 'or' || fit === 'words' || (i === 0 && !(fit === 'least' && parts[1] === '@key:Shift' && p === 'Hold')));

/** the window that lists all controls of one device. low: rows without air between them, for a picture of few lines */
const lists = new Map<string, Cv>();
export function controls(dev: 'kbm' | 'pad', fit: Fit = 'words', low = false): Cv {
  const id = dev + fit + low; let cv = lists.get(id); if (cv) return cv;
  const row = low ? 11 : 12, first = low ? 15 : 21, names = Math.max(...CONTROLS.map(r => measure(SMALL, r.short.toUpperCase()))) + 6, rows = CONTROLS.map(r => shorten(r[dev], fit)), head = ink(ARCADE, TEXT[dev].toUpperCase(), GOLD),
    w = Math.max(names + Math.max(...rows.map(r => binding(null, r, 0, 0))), head.width) + 16, h = first + CONTROLS.length * row + (low ? 2 : 4);
  cv = canvas(w, h); const c = ctx(cv); panel(c, 0, 0, w, h);
  c.drawImage(head, Math.round((w - head.width) / 2), low ? 4 : 7);
  CONTROLS.forEach((r, i) => { const y = first + i * row; c.drawImage(ink(SMALL, r.short.toUpperCase(), PLAIN_GOLD), 8, y + 2); binding(c, rows[i], names + 8, y); });
  lists.set(id, cv); return cv;
}

/** breaks a line into parts of about the same length, none longer than width */
export function wrapped(line: string, width: number): string[] {
  const words = line.toUpperCase().split(' '), wrap = (max: number) => {
    const out = [words[0]];
    for (const w of words.slice(1)) {
      const longer = out[out.length - 1] + ' ' + w;
      if (measure(SMALL, longer) <= max) out[out.length - 1] = longer; else out.push(w);
    }
    return out;
  };
  const least = wrap(width).length; let max = width; while (least > 1 && max > 40 && wrap(max - 4).length === least) max -= 4; return wrap(max);
}

/** small print, centred line by line. pitch: from one line to the next */
export function smallPrint(lines: readonly string[], width: number, look: Ink, pitch: number): Cv {
  const rows = lines.flatMap(line => wrapped(line, width)).map(line => ink(SMALL, line, look)),
    cv = canvas(Math.max(...rows.map(r => r.width)), (rows.length - 1) * pitch + rows[0].height), c = ctx(cv);
  rows.forEach((r, i) => c.drawImage(r, (cv.width - r.width) >> 1, i * pitch)); return cv;
}

/** an icon and a line of text side by side, centred */
export function iconLine(c: C2D, p: Part, text: Cv, W: number, y: number): void {
  const pw = part(null, p, 0, 0), x = Math.round((W - pw - 6 - text.width) / 2); part(c, p, x, y - 1); c.drawImage(text, x + pw + 6, y);
}
