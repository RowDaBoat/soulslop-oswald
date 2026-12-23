/** Draws every sprite of the retro effects, pixel by pixel, and packs them into one sheet.
 *    node dev/vfx.pixels.mjs [preview.png]
 *  Writes public/assets/vfx/retro/fx.png (2048 px wide, a few dozen colours), fx.json (where each frame is) and mist.png (64 px tile).
 *  Every shape is a function (x, y, frame) -> step on a colour ramp. No image is read, everything is made here. */
import fs from 'node:fs';
import sharp from 'sharp';

const OUT = new URL('../public/assets/vfx/retro/', import.meta.url).pathname, S = 2048, TAU = Math.PI * 2;
fs.mkdirSync(OUT, { recursive: true });

/* ------------------------------------------------------------------ colours: dark to bright, as few as possible */
const hex = s => s.split(' ').map(h => [parseInt(h.slice(0, 2), 16), parseInt(h.slice(2, 4), 16), parseInt(h.slice(4, 6), 16)]);
const COLOURS = {
  /* Oswald's magic is gold without any red in it, so that nobody takes it for a torch. Fire and explosions have red shadows */
  aureate: '4a2a08 9a6410 e0a41c ffd84a fff4a8 ffffff',
  gold: '7a1616 d64a08 ff9a0a ffd02a fff48a ffffff',
  fire: '6e0a46 d4183a ff5a14 ffa41c ffe04c fffbd2',
  boom: '2a1458 7a1650 d8400c ff8c10 ffc426 fff07c ffffff',
  cyan: '2420a8 1f5cff 1cb4ff 6cecff ccfcff ffffff',
  pink: '4c0648 b00c58 ff1e5c ff6a80 ffc2bc ffffff',
  smoke: '2c1c58 48348a 6e5cb4 9c90dc d0ccff',
  dust: '6a4a4e 9c7464 cca47c ecd0a4 fff4dc',
  soot: '0a0418 1a0e34 301e54 503884',
  red: '3c0420 a00828 ff1430 ff5a4a ffb8a0 ffffff',
  eyes: '0c0208 a00420 ff1424 ff5230 ffc89a ffffff',
  steel: '6a2c14 d07020 ffc05a fff2c8 ffffff',
  grey: '303030 585858 888888 b8b8b8 e0e0e0 ffffff',
  lurk: '020a08 14603c 2fc06a 8cf79a eaffc8',
  marker: '0a0a24 1f5cff 1cb4ff 6cecff ccfcff ffffff', bat: '07050f 170f28 2c1a46 5a3a80 ff2a40 ffb090',
  /* only used by shaders: the fog in the doorway, the mist on the floor */
  fog: '221448 3a2c90 3f6ad8 6cb8f4 b8ecff ffffff', scar: '1a0c30 7a1650 d8400c ff9a14 ffe04e ffffff',
};
const RAMP = Object.fromEntries(Object.entries(COLOURS).map(([k, v]) => [k, hex(v)]));
/** palette art: the picture stores the step (linear (i + .5) / 8), the game colours it with any of the ramps above, as the consoles did */
RAMP.index = [0, 1, 2, 3, 4, 5].map(i => { const v = (i + .5) / 8, c = Math.round((v < .0031308 ? v * 12.92 : 1.055 * v ** (1 / 2.4) - .055) * 255); return [c, c, c]; });

/* ------------------------------------------------------------------ helpers */
const clamp = (x, a = 0, b = 1) => Math.min(b, Math.max(a, x)), mix = (a, b, t) => a + (b - a) * t, smooth = (a, b, x) => { const t = clamp((x - a) / (b - a)); return t * t * (3 - 2 * t); };
const rand = seed => () => { seed = (seed + 0x6D2B79F5) | 0; let t = Math.imul(seed ^ (seed >>> 15), 1 | seed); t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t; return ((t ^ (t >>> 14)) >>> 0) / 4294967296; };
const BAY = [0, 8, 2, 10, 12, 4, 14, 6, 3, 11, 1, 9, 15, 7, 13, 5], bay = (x, y) => (BAY[(y & 3) * 4 + (x & 3)] + .5) / 16;
const hash = (x, y, s = 0) => { let h = Math.imul(x | 0, 374761393) + Math.imul(y | 0, 668265263) + Math.imul(s | 0, 2147483647); h = Math.imul(h ^ (h >>> 13), 1274126177); return ((h ^ (h >>> 16)) >>> 0) / 4294967296; };
/** value noise, tileable when `wrap` is given */
const noise = (x, y, s = 0, wrap = 0) => { const X = Math.floor(x), Y = Math.floor(y), u = x - X, v = y - Y, w = n => wrap ? ((n % wrap) + wrap) % wrap : n, a = u * u * (3 - 2 * u), b = v * v * (3 - 2 * v); return mix(mix(hash(w(X), w(Y), s), hash(w(X + 1), w(Y), s), a), mix(hash(w(X), w(Y + 1), s), hash(w(X + 1), w(Y + 1), s), a), b); };
/** 0..1 to a step of the ramp; `d` = how wide the dithered seam between two steps is. Below 0 = nothing */
const step = (v, n, x, y, d = 0) => v < 0 ? -1 : Math.min(n - 1, Math.max(0, Math.floor(v * n + (bay(x, y) - .5) * d)));

class Cell {
  constructor(w, h) { this.w = w; this.h = h; this.i = new Int8Array(w * h).fill(-1); this.a = new Uint8Array(w * h).fill(255); this.ramp = null; }
  at(x, y) { return x < 0 || y < 0 || x >= this.w || y >= this.h ? -1 : this.i[y * this.w + x]; }
  put(x, y, v, a = 255) { x = Math.round(x); y = Math.round(y); if (x < 0 || y < 0 || x >= this.w || y >= this.h) return; if (v >= this.i[y * this.w + x]) { this.i[y * this.w + x] = v; this.a[y * this.w + x] = a; } }
  /** single specks go, single holes are filled: the difference between noise and pixel art */
  clean(times = 1) { for (let k = 0; k < times; k++) { const o = this.i.slice(), at = (x, y) => x < 0 || y < 0 || x >= this.w || y >= this.h ? -1 : o[y * this.w + x]; for (let y = 0; y < this.h; y++) for (let x = 0; x < this.w; x++) { const c = at(x, y), q = [at(x - 1, y), at(x + 1, y), at(x, y - 1), at(x, y + 1)], solid = q.filter(v => v >= 0).length; if (c >= 0 && solid === 0) this.i[y * this.w + x] = -1; else if (c < 0 && solid === 4) this.i[y * this.w + x] = Math.min(...q); else if (c >= 0 && q.every(v => v !== c)) { q.sort((a, b) => a - b); if (q[1] === q[2] && q[1] >= 0) this.i[y * this.w + x] = q[1]; } } } return this; }
  /** a dark line around the shape, so that it reads on anything */
  outline(v = 0) { const o = this.i.slice(), at = (x, y) => x < 0 || y < 0 || x >= this.w || y >= this.h ? -1 : o[y * this.w + x]; for (let y = 0; y < this.h; y++) for (let x = 0; x < this.w; x++) if (at(x, y) < 0 && (at(x - 1, y) > v || at(x + 1, y) > v || at(x, y - 1) > v || at(x, y + 1) > v)) this.i[y * this.w + x] = v; return this; }
}
const strips = [];
/** fn(cell, frame, frames) paints; y counts from the top */
function strip(name, ramp, w, h, n, fps, loop, fn) { const cells = []; for (let f = 0; f < n; f++) { const c = new Cell(w, h); c.ramp = RAMP[ramp]; fn(c, f, n); cells.push(c); } strips.push({ name, w, h, n, fps, loop, cells, pal: ramp === 'index' }); }
const each = (c, fn) => { for (let y = 0; y < c.h; y++) for (let x = 0; x < c.w; x++) { const v = fn(x, y, x + .5 - c.w / 2, c.h / 2 - y - .5); if (v !== undefined && v >= 0) c.i[y * c.w + x] = v; } };

/** drawn by hand: one text per picture, rows apart by blanks, a digit = step of the ramp, a point = nothing. `half` = only the right half is written down */
function drawn(name, ramp, w, h, fps, loop, pictures, half = false) { strip(name, ramp, w, h, pictures.length, fps, loop, (c, f) => pictures[f].trim().split(/\s+/).forEach((row, y) => [...row].forEach((k, x) => { if (k === '.') return; if (half) { c.put(w / 2 + x, y, +k); c.put(w / 2 - 1 - x, y, +k); } else c.put(x, y, +k); }))); }

/* ------------------------------------------------------------------ light: bursts, rings, glints */
/** the big spiky star: two frames of growth, then the rays tear off and fly away */
function burst(name, ramp, seed, rays = 9) {
  const r = rand(seed), R = 31, list = []; for (let k = 0; k < rays * 2; k++) { const big = k % 2 === 0; list.push({ a: (k + (r() - .5) * .55) / (rays * 2) * TAU, l: big ? .82 + r() * .18 : .40 + r() * .22, w: big ? 3.4 + r() * 1.4 : 2.3 + r() }); }
  const OUTER = [.50, .88, 1, 1, 1, 1, .98], INNER = [0, 0, 0, .26, .50, .70, .85], WIDE = [1.5, 1.45, 1.1, .85, .62, .42, .30], CORE = [.24, .30, .20, 0, 0, 0, 0], COOL = [0, 0, .10, .26, .42, .56, .70];
  strip(name, ramp, 64, 64, 7, 20, false, (c, f) => { const n = c.ramp.length; each(c, (x, y, X, Y) => { let v = -1; const d = Math.hypot(X, Y) / R; if (d < CORE[f] * (.9 + .16 * noise(x * .35, y * .35, seed))) v = 1.2 - d / CORE[f] * .34;
    for (const q of list) { const L = q.l * R * OUTER[f], u = X * Math.cos(q.a) + Y * Math.sin(q.a), s = Math.abs(X * Math.sin(q.a) - Y * Math.cos(q.a)); if (u < q.l * R * INNER[f] || u > L) continue; const w = q.w * WIDE[f] * Math.pow(1 - u / L, .72) * smooth(q.l * R * INNER[f] - 1, q.l * R * INNER[f] + 5, u) + .35; if (s < w) v = Math.max(v, 1.12 - s / w * .42 - (u / L) * .34); }
    return v < 0 ? -1 : step(clamp(v - COOL[f], .02, 1), n, x, y, .35); }); c.clean(); });
}
/** The same idea with needles instead of leaves, for the big moments. In two sizes: the game takes the one whose texels are no larger than two pixels of the screen */
function nova(name, ramp, seed, m) {
  const r = rand(seed), R = 62 * m, list = []; for (let k = 0; k < 26; k++) { const big = k % 13 === 0 ? 2 : k % 2 === 0 ? 1 : 0; list.push({ a: (k + (r() - .5) * .8) / 26 * TAU, l: big === 2 ? 1 : big ? .66 + r() * .28 : .34 + r() * .22, w: (big === 2 ? 5.2 : big ? 3.6 + r() * 1.2 : 2.6 + r()) * m }); } for (const q of [0, .25, .5, .75]) list.push({ a: q * TAU, l: 1, w: 4.6 * m, cross: true });
  const OUTER = [.62, .95, 1, 1, 1, 1, 1], INNER = [0, 0, 0, .20, .42, .64, .82], WIDE = [1.0, 1.4, 1.15, .9, .66, .45, .30], CORE = [.17, .25, .20, 0, 0, 0, 0], COOL = [0, 0, .08, .24, .40, .55, .70];
  strip(name, ramp, 128 * m, 128 * m, 7, 20, false, (c, f) => { const n = c.ramp.length; each(c, (x, y, X, Y) => { let v = -1; const d = Math.hypot(X, Y) / R; if (d < CORE[f] * (.88 + .2 * noise(x * .2 / m, y * .2 / m, seed))) v = 1.2 - d / CORE[f] * .36;
    for (const q of list) { if (f === 0 && !q.cross) continue; const L = q.l * R * OUTER[f], u = X * Math.cos(q.a) + Y * Math.sin(q.a), s = Math.abs(X * Math.sin(q.a) - Y * Math.cos(q.a)), i0 = q.l * R * INNER[f]; if (u < i0 || u > L) continue; const w = q.w * WIDE[f] * (1 - u / L) ** .8 * smooth(i0 - 1, i0 + 9 * m, u) + .4; if (s < w) v = Math.max(v, 1.12 - s / w * .40 - u / L * .36); }
    return v < 0 ? -1 : step(clamp(v - COOL[f], .02, 1), n, x, y, .35); }); c.clean(); });
}
nova('nova', 'index', 12, 1); nova('nova_xl', 'index', 12, 2);
/** a thin wave that runs ahead of the star */
for (const [name, m] of [['halo', 1], ['halo_xl', 2]]) strip(name, 'index', 128 * m, 128 * m, 6, 20, false, (c, f, n) => { const t = f / (n - 1), R = mix(26, 62, 1 - (1 - t) ** 1.8) * m, th = mix(9, 1.4, t ** .7) * (m > 1 ? 1.5 : 1), N = c.ramp.length; each(c, (x, y, X, Y) => { const d = Math.hypot(X, Y), a = Math.atan2(Y, X) / TAU + .5, s = (R + .5 - d) / th; if (s < 0 || s > 1 || noise(a * 30, f * .3, 21) < smooth(.4, 1.05, t) * .74) return -1; return step(clamp(1.0 - s * .72 - t * .45, .03, 1), N, x, y, .5); }); c.clean(); });
burst('burst', 'index', 5); burst('burst7', 'index', 11, 7); burst('burst6', 'index', 23, 6);

/** a ring that runs outwards, thins and breaks up */
function ring(name, ramp, seed) { strip(name, ramp, 64, 64, 7, 20, false, (c, f, n) => { const t = f / (n - 1), R = mix(9, 30.6, 1 - (1 - t) ** 2), th = mix(7.5, 1.3, t ** .8), N = c.ramp.length; each(c, (x, y, X, Y) => { const d = Math.hypot(X, Y), a = Math.atan2(Y, X) / TAU + .5, gap = noise(a * 22, f * .35, seed), s = (R + .5 - d) / th; if (s < 0 || s > 1) return -1; if (gap < smooth(.45, 1.05, t) * .78) return -1; return step(clamp(1.05 - s * .75 - t * .42, .03, 1), N, x, y, .5); }); c.clean(); }); }
ring('ring', 'index', 3);

/** Four-pointed glint: needles one texel thick that swell towards the middle. L = length of the long rays per frame, D = of the short ones */
function glint(name, ramp, size, L, D) { strip(name, ramp, size, size, L.length, 16, false, (c, f) => { const c0 = size / 2 - 1, l = L[f], d = D[f], hi = c.ramp.length - 1; each(c, (x, y) => { const X = Math.abs(x - c0), Y = Math.abs(y - c0), lo = Math.max(X, Y), sh = Math.min(X, Y); if (lo > l) return X === Y && X <= d ? hi - 2 : -1; const body = l * .17 * (1 - lo / (l * .62)); if (sh === 0 || sh <= body) return (lo < l * .36 && sh <= Math.max(0, body - 1) ? hi : lo < l * .60 ? hi - 1 : lo < l * .84 ? hi - 2 : hi - 3); if (X === Y && X <= d) return X < d * .5 ? hi - 1 : hi - 2; return -1; }); }); }
const SMALL = [1, 3, 5, 6, 4, 2, 1], SD = [0, 0, 1, 2, 1, 0, 0], LARGE = [6, 18, 30, 25, 16, 8, 3], LD = [1, 5, 10, 8, 4, 2, 0];
glint('glint', 'index', 16, SMALL, SD); glint('glint_xl', 'index', 32, [2, 7, 12, 14, 9, 4, 1], [0, 1, 3, 4, 2, 1, 0]); glint('ting', 'index', 64, LARGE, LD);

/** plain squares and dots, tinted by the game */
strip('px', 'grey', 4, 4, 1, 1, true, c => c.i.fill(5));
/** a spark in flight: hot head at the top, cooler tail. Tinted by the game */
strip('comet', 'grey', 4, 16, 1, 1, true, c => each(c, (x, y) => x < 1 || x > 2 ? -1 : y < 4 ? 5 : y < 8 ? 4 : y < 12 ? 3 : 2));

/** light in the air: bands with a dithered seam, added to the picture. Grey, tinted by the game */
strip('glow', 'grey', 64, 64, 1, 1, true, c => each(c, (x, y, X, Y) => { const d = Math.hypot(X, Y) / 31; if (d > 1) return -1; const v = (1 - d) ** 1.6; const s = Math.floor(v * 6 + (bay(x, y) - .5) * .9); c.a[y * 64 + x] = 255; return s <= 0 ? -1 : Math.min(5, s - 1); }));

/* ------------------------------------------------------------------ the golden explosion of the mace: a ball of lobes that swells, darkens from the rim inwards and tears into rags of smoke */
{ const r = rand(77), P = []; for (let k = 0; k < 29; k++) { const ring = k < 7 ? 0 : k < 18 ? 1 : 2, n = [7, 11, 11][ring], a = (k - [0, 7, 18][ring] + r() * .6) / n * TAU; P.push({ a, d0: [1, 6, 9][ring], d1: [8 + r() * 5, 23 + r() * 4, 32 + r() * 6][ring], r: [13 + r() * 3, 10 + r() * 3, 5 + r() * 3.4][ring], h: [r() * .06, .10 + r() * .14, .20 + r() * .16][ring], z: [6 + r() * 3, -3 * r(), -7 * r()][ring] }); }
  for (const [name, m] of [['boom', 1], ['boom_xl', 2]]) strip(name, 'boom', 96 * m, 96 * m, 12, 17, false, (c, f, n) => { const N = c.ramp.length, t = f / (n - 1), each1 = fn => each(c, (x, y, X, Y) => fn(x / m, y / m, X / m, Y / m, x, y)); if (f === 0) { each1((x, y, X, Y) => { const d = Math.hypot(X, Y), lo = Math.max(Math.abs(X), Math.abs(Y)), sh = Math.min(Math.abs(X), Math.abs(Y)); return d < 15 ? 6 : d < 18 || (sh * 4 + lo * .5 < 21) ? 5 : -1; }); return; }
    const go = 1 - (1 - Math.min(1, t * 1.02)) ** 2.8, grow = [0, 1.10, 1.22, 1.24, 1.20, 1.15, 1.10, 1.05, 1.0, .94, .86, .74][f];
    each1((x, y, X, Y, px, py) => { let v = -1, bz = -1e9; P.forEach(p => { const d = mix(p.d0, p.d1, go), q = p.r * grow, dx = X - Math.cos(p.a) * d, dy = Y - Math.sin(p.a) * d * .94 - 6 * t, e = Math.hypot(dx, dy) / q; if (e > 1) return; const h = Math.sqrt(1 - e * e), z = h * q * .8 + p.z; if (z <= bz) return; bz = z; const L = (-dx * .5 + dy * .62) / q * .62 + h * .55, heat = 1.10 - t * 1.06 - p.h; v = heat * .92 + (L - .45) * .34 - (e > .88 ? .15 : 0); });
      if (bz < -1e8) return -1; if (f === 1) v = Math.max(v, 1.12 - Math.hypot(X, Y) / 78); else if (f === 2) v = Math.max(v, .98 - Math.hypot(X, Y) / 50); const hole = noise(x * .115, y * .115 + f * .16, 7) * .66 + noise(x * .29, y * .29, 8) * .34; if (t > .40) { const e = hole - (t - .40) * 1.36; if (e < 0) return -1; if (e < .07 && t < .8) v = Math.max(v, .62 - t * .3); } return step(clamp(v, .01, 1), N, px, py, .18); }); c.clean(2); }); }

/** the pillar of light that shoots out of the floor under a slam */
for (const [name, m] of [['pillar', 1], ['pillar_xl', 2]]) strip(name, 'gold', 64 * m, 128 * m, 9, 18, false, (c, f, n) => { const N = c.ramp.length, H = [.30, .66, .84, .88, .88, .88, .88, .88, .88][f], W = [13, 17, 16, 13.6, 11, 8.6, 6.4, 4.4, 2.6][f], B = [0, 0, 0, 0, .06, .20, .38, .56, .74][f]; each(c, (px, py, PX) => { const x = px / m, y = py / m, X = PX / m, u = (128 - y - .5 / m) / 128, tongue = noise(x * .30, f * .7, 4) * .26 + noise(x * .8, f, 14) * .06 + (1 - Math.min(1, Math.abs(X) / W)) * .18, top = H * (.72 + tongue), foot = W * (1 + 1.6 * Math.exp(-u * 18)); if (u > top || Math.abs(X) > foot || u < B * (.7 + .6 * noise(x * .3, 3, 5))) return -1; const lane = noise(x * .34, u * 5 - f * 1.1, 6) * .7 + noise(x * .9, u * 9 - f * 1.6, 16) * .3, v = 1.08 - Math.abs(X) / foot * .70 - u / top * .32 - f * .045 + (lane - .5) * .42; if (f > 2 && lane < (f - 2) * .10) return -1; return step(clamp(v, .02, 1), N, px, py, .35); }); c.clean(); });

/** a clean cut: a long bent spindle, white, then it thins and breaks. Runs along +x */
function cut(name, ramp, m) { strip(name, ramp, 64 * m, 32 * m, 7, 22, false, (c, f) => { const N = c.ramp.length, L = [12, 26, 31, 31, 31, 30, 28][f] * m, W = [1.4, 3.2, 3.3, 2.6, 1.9, 1.3, .8][f] * m, cool = [0, 0, .06, .18, .34, .50, .64][f]; each(c, (x, y, X, Y) => { const u = X / L; if (Math.abs(u) > 1) return -1; const mid = (11.5 * (1 - u * u) - 5.5) * m, w = W * (1 - Math.abs(u) ** 1.6) + .3, s = Math.abs(Y - mid) / w; if (s > 1) return -1; if (f > 3 && noise(x / m * .20 + 3, f * .2, 12) < (f - 3) * .17 + .06) return -1; const fine = m > 1 ? (noise(x * .05 + 9, y * .7, 13) - .5) * .22 * smooth(1, 4, f) : 0; return step(clamp(1.14 - s * .55 - Math.abs(u) * .16 - cool + fine, .02, 1), N, x, y, .3); }); c.clean(); }); }
cut('cut', 'index', 2);

/* ------------------------------------------------------------------ fire: licks with a round root and a long bent tip, drawn over each other. Every motion is a whole number of turns, so it loops */
/** how deep a point lies in a lick: 1 heart, 0 edge, -1 outside. q = root x y, height, half width, lean, bend of the tip */
const lick = (X, Y, q) => { const s = (Y - q.y) / q.h; if (s < -.2 || s > 1) return -1; const cx = q.x + q.lean * s + q.bend * s * s, w = q.w * (s < .20 ? Math.sqrt(Math.max(0, 1 - ((.20 - s) / .42) ** 2)) : (1 - (s - .20) / .80) ** .82) + .25, d = Math.abs(X - cx) / w; return d > 1 ? -1 : (1 - d ** 1.35) * (1 - Math.max(0, s) * .62); };
/** T = [root x, height, half width] of every lick, back to front. loose = pieces that tear off */
function flame(name, ramp, w, h, n, fps, o) { const r = rand(o.seed), T = o.T.map((q, k) => ({ x: q[0], h: q[1], w: q[2], p: r(), c: 1 + (k % 3 === 1 ? 1 : 0), s: r() })), loose = []; for (let k = 0; k < (o.loose ?? 0); k++) loose.push({ p: (k + r() * .4) / o.loose, x: (r() - .5) * o.wide, s: r(), b: .7 + r() * .6 });
  strip(name, ramp, w, h, n, fps, true, (c, f) => { const N = c.ramp.length, t = f / n; each(c, (x, y, X) => { const Y = h - y - .5; let v = -1; const root = o.root ?? 4; T.forEach((q, k) => { const a = TAU * (t * q.c + q.p), H = q.h * (.80 + .20 * Math.sin(a)), d = lick(X, Y, { x: q.x + Math.sin(a + 1.7) * .7, y: root, h: H, w: q.w * (1 + .08 * Math.sin(a + 2.6)), lean: q.x * -.22, bend: Math.sin(a - .9) * o.sway + Math.sin(TAU * (t + q.s)) * o.sway * .5 }); if (d >= 0) v = Math.max(v, d * (k >= T.length - (o.front ?? 1) ? 1.08 : .92)); });
        if (o.heart) { const e = 1 - ((X / o.heart[0]) ** 2 + ((Y - root - o.heart[1] * .45) / o.heart[1]) ** 2); if (e > 0) v = Math.max(v, .42 + e * .68); }
        for (const q of loose) { const p = (t + q.p) % 1; if (p < .08) continue; const z = 1 - p, d = lick(X, Y, { x: q.x * (1 - p * .3) + Math.sin(TAU * (p + q.s)) * o.sway * .6, y: root + o.lift * (.42 + p * .62), h: (o.lift * .19 * z + 2.6) * q.b, w: (o.wide * .10 * z + .9) * q.b, lean: 0, bend: Math.sin(TAU * (p * 2 + q.s)) * 1.6 }); if (d >= 0) v = Math.max(v, d * (.62 - p * .42)); }
        return v < 0 ? -1 : step(clamp(v * 1.02 - Math.max(0, Y - root) / h * .10, .01, 1), N, x, y, 0); }); c.clean(1); }); }
flame('torch', 'fire', 32, 64, 10, 13, { seed: 4, T: [[-6, 27, 4.4], [6.4, 24, 4.2], [3, 37, 5.2], [-3, 43, 6.0], [0, 27, 6.4]], loose: 3, wide: 13, lift: 48, sway: 4.4, heart: [6.2, 9] });
flame('torch2', 'fire', 32, 64, 10, 13, { seed: 19, T: [[5.8, 29, 4.4], [-6.6, 23, 4.0], [-2.6, 36, 5.4], [2.6, 44, 5.8], [0, 26, 6.6]], loose: 3, wide: 13, lift: 49, sway: 4.6, heart: [6.4, 9] });
flame('brazier', 'fire', 64, 64, 10, 13, { seed: 8, T: [[-19, 17, 4.6], [19, 19, 4.6], [-13, 30, 6.4], [13.5, 27, 6.2], [-6.5, 42, 7.4], [7, 39, 7.4], [0, 47, 8.6], [-9, 20, 6.6], [9.5, 21, 6.6], [0, 27, 8.4]], front: 3, loose: 5, wide: 30, lift: 51, sway: 5, heart: [17, 8] });
flame('wick', 'fire', 8, 16, 6, 11, { seed: 2, T: [[0, 12, 2.6]], sway: 1.2, root: 3, heart: [1.6, 3] });
/** the same candle from afar, one texel per pixel: half of the large one would be a pale spot */
const WICK = ['..... ..1.. ..2.. ..3.. .343. .454. .454. ..3..', '..1.. ..2.. ..2.. .33.. .343. .454. .454. ..3..', '.1... ..... ..2.. ..3.. ..43. .454. .454. ..3..', '..... ...1. ..2.. ..33. .343. .454. .454. ..3..', '...1. ..2.. ..2.. .232. .343. .454. .454. ..3..', '..... ..... ..1.. ..3.. .343. .454. .454. ..3..'];
strip('wick8', 'fire', 6, 8, WICK.length, 11, true, (c, f) => WICK[f].split(' ').forEach((row, y) => [...row].forEach((k, x) => { if (k !== '.') c.put(x, y, +k); })));
flame('tongue', 'gold', 32, 32, 8, 15, { seed: 6, T: [[-7, 14, 3.4], [7.4, 15, 3.4], [-3, 23, 4.2], [3.6, 20, 4.2], [0, 15, 4.8]], loose: 2, wide: 14, lift: 26, sway: 3.2, root: 2, heart: [7, 4] });
flame('soul', 'cyan', 16, 32, 8, 12, { seed: 13, T: [[1.4, 17, 2.8], [-.6, 22, 3.6]], loose: 1, wide: 5, lift: 25, sway: 3.0, root: 4, heart: [2.6, 3.6] });

/** The golden nimbus of the mace: a thin closed ring with short flames that lick outwards from it. The middle stays empty, there hangs the black head. No campfire: the flames are low, stand all around and have no red in them.
 *  In five sizes, because the mace comes near and goes away: the game takes the one that shows one texel per pixel (`fitting` in kit.ts) */
for (const size of [36, 48, 64, 88, 120]) { const r = rand(41), m = size / 96, thick = 1.5 * Math.sqrt(m), LICKS = Math.round(22 * m ** .6), R = 19 * m, T = Array.from({ length: LICKS }, (_, k) => ({ a: (k + (r() - .5) * .7) / LICKS * TAU, p: r(), c: 1 + (k % 3 === 1 ? 1 : 0), s: r(), b: .75 + r() * .5 })).sort((p, q) => Math.sin(q.a) - Math.sin(p.a));
  strip('aura' + size, 'aureate', size, size, 12, 14, true, (c, f, n) => { const N = c.ramp.length, t = f / n; each(c, (x, y, X, Y) => { let v = -1; const e = Math.hypot(X, Y), an = Math.atan2(Y, X) / TAU + .5;
    for (const q of T) { const w = TAU * (t * q.c + q.p), up = Math.sin(q.a), h = (7 + 12 * Math.max(0, up + .15)) * m * q.b * (.70 + .30 * Math.sin(w)), d = lick(X, Y, { x: Math.cos(q.a) * R, y: up * R - 2 * m, h, w: Math.max(1.7, 3.1 * q.b * m ** .8), lean: Math.cos(q.a) * 5 * m, bend: Math.sin(w - 1) * 2.6 * m }); if (d >= 0) v = Math.max(v, d * .80); }
    const wave = noise(an * 9, t * 6, 12, 0) * .5 + noise((1 - an) * 14, t * 6 + 9, 13, 0) * .5, ring = Math.abs(e - R - (wave - .5) * 3.4 * m); if (ring < thick) v = Math.max(v, .98 - ring / thick * .33 - (1 - wave) * .20); if (e < R - 3 * m) return -1;
    return v < 0 ? -1 : step(clamp(v, .01, 1), N, x, y, .10); }); c.clean(1); }); }

/* ------------------------------------------------------------------ smoke and dust */
/** many round lobes, big ones in the middle, small ones around: a cloud, not a stone. Light from the upper left, holes eat it from the inside */
function puff(name, ramp, seed, size, n, o = {}) { const r = rand(seed), P = [{ a: 0, d: 0, r: 6.2, up: 1 }], m = size / 32; for (let k = 0; k < 6; k++) P.push({ a: (k + r() * .7) / 6 * TAU, d: 5.2 + r() * 2.2, r: 3.6 + r() * 2.2, up: r() * 3 }); for (let k = 0; k < 8; k++) P.push({ a: (k + r() * .8) / 8 * TAU, d: 8.6 + r() * 2.6, r: 1.7 + r() * 1.6, up: r() * 3.5 });
  strip(name, ramp, size, size, n, 12, false, (c, f) => { const N = c.ramp.length, t = f / (n - 1), g = mix(.52, 1.08, 1 - (1 - t) ** 2.4), out = mix(.42, 1.26, 1 - (1 - t) ** 2); each(c, (x, y, X, Y) => { let bz = -1, v = -1; for (const p of P) { const dx = X / m - Math.cos(p.a) * p.d * out, dy = Y / m - Math.sin(p.a) * p.d * out * .86 - p.up * t, q = p.r * g, h2 = q * q - dx * dx - dy * dy; if (h2 <= 0) continue; const z = Math.sqrt(h2); if (z > bz) { bz = z; const L = (-dx * .42 + dy * .72) / q + z / q * .42; v = .42 + L * .46 - (z / q < .30 ? .13 : 0) - t * .16; } } if (bz < 0) return -1; const hole = noise(x * .22 / m, y * .22 / m + f * .25, seed) * .6 + noise(x * .5 / m, y * .5 / m, seed + 1) * .4; if (t > .26 && hole < (t - .26) * 1.12) return -1; return step(clamp(v, .01, 1), N, x, y, .35); }); c.clean(o.clean ?? 2); }); }
puff('dust', 'dust', 14, 32, 8); puff('dust2', 'dust', 91, 32, 8); puff('dust_xl', 'dust', 14, 64, 8); puff('dust2_xl', 'dust', 91, 64, 8); puff('dust_s', 'dust', 33, 16, 6, { clean: 1 }); puff('smoke', 'smoke', 52, 32, 9); puff('soot', 'soot', 66, 32, 9); puff('soot2', 'soot', 67, 32, 9);

/* ------------------------------------------------------------------ the circlet: a crown of gold that turns, drawn from eight sides */
{ // points on the surface with normals, thrown at a grid four times as fine, then one sample per pixel by majority
  const pts = []; const add = (p, nr, k) => pts.push([...p, ...nr, k]);
  for (let i = 0; i < 2400; i++) { const a = i / 2400 * TAU, ca = Math.cos(a), sa = Math.sin(a); for (let j = 0; j < 26; j++) { const b = j / 26 * TAU, rr = .74 + Math.cos(b) * .085; add([ca * rr, sa * rr, Math.sin(b) * .085], [ca * Math.cos(b), sa * Math.cos(b), Math.sin(b)], 0); } }
  for (let k = 0; k < 8; k++) { const a = k / 8 * TAU, big = k % 2 === 0, L = big ? .30 : .19, W = big ? .105 : .08; for (let i = 0; i < 72; i++) for (let j = -20; j <= 20; j++) { const u = i / 71, w = W * (1 - u) ** .85 * j / 20, rr = .80 + u * L, z = .05 * (1 - u) * (1 - Math.abs(j) / 20), t = a + w / rr; for (const s of [1, -1]) add([Math.cos(t) * rr, Math.sin(t) * rr, z * s], [Math.cos(a) * .3 - Math.sin(a) * j / 23, Math.sin(a) * .3 + Math.cos(a) * j / 23, s * .8], 1); } }
  for (let k = 0; k < 8; k++) { const a = (k + .5) / 8 * TAU; for (let i = 0; i < 90; i++) for (const w of [.046, .060]) { const q = i / 90 * TAU, c = Math.cos(a) * .60 + Math.cos(q) * w, s = Math.sin(a) * .60 + Math.sin(q) * w; add([c, s, 0], [Math.cos(q), Math.sin(q), .3], 1); } }
  const draw = (c, ang, tilt, fn) => { const N = c.ramp.length, K = 4, W = c.w * K, zb = new Float32Array(W * W).fill(-9), vb = new Float32Array(W * W).fill(-1), ca = Math.cos(ang), sa = Math.sin(ang), ct = Math.cos(tilt), st = Math.sin(tilt); for (const p of pts) { const q = fn ? fn(p) : p; if (!q) continue; const rot = (x, y, z) => { const x1 = x * ca + z * sa, z1 = -x * sa + z * ca; return [x1, y * ct - z1 * st, y * st + z1 * ct]; }, [x, y, z] = rot(q[0], q[1], q[2]), [nx, ny, nz] = rot(q[3], q[4], q[5]), ix = Math.floor((x * .5 * .92 + .5) * W), iy = Math.floor((.5 - y * .5 * .92) * W); if (ix < 0 || iy < 0 || ix >= W || iy >= W) continue; for (const [ox, oy] of [[0, 0], [1, 0], [0, 1], [1, 1]]) { const k = Math.min(W - 1, iy + oy) * W + Math.min(W - 1, ix + ox); if (z > zb[k]) { zb[k] = z; const l = nx * -.45 + ny * .62 + nz * .64, sp = Math.max(0, l) ** 7; vb[k] = clamp(.40 + l * .34 + sp * .5 + (z > 0 ? .06 : -.10), .02, 1); } } }
    each(c, (x, y) => { let s = 0, m = 0; for (let j = 0; j < K; j++) for (let i = 0; i < K; i++) { const v = vb[(y * K + j) * W + x * K + i]; if (v >= 0) { s += v; m++; } } return m < K * K * .34 ? -1 : step(s / m, N, x, y, .15); }); };
  for (const size of [32, 44, 64, 92]) strip('circlet' + size, 'aureate', size, size, 12, 20, true, (c, f, n) => { draw(c, f / n * Math.PI, .30); });
  // it breaks: the crown opens into eight pieces that tumble outwards
  strip('shatter', 'aureate', 64, 64, 7, 18, false, (c, f, n) => { const t = (f + .4) / n, cool = t; draw(c, .35, .2, p => { const a = Math.atan2(p[1], p[0]), k = Math.floor((a / TAU + 1) * 8 + .5), m = k / 8 * TAU, w = Math.abs(((a / TAU + 1) * 8 + .5) % 1 - .5) * 2; if (w > 1.02 - t * .75) return null; const o = t * (.42 + .3 * hash(k & 7, 3)), sp = t * 2.4 * (hash(k & 7, 5) - .5), cx = Math.cos(m) * .75, cy = Math.sin(m) * .75, x = p[0] - cx, y = p[1] - cy, s = 1 - t * .45; return [cx * (1 + o) * .92 + (x * Math.cos(sp) - y * Math.sin(sp)) * s, cy * (1 + o) * .92 + (x * Math.sin(sp) + y * Math.cos(sp)) * s - t * t * .12, p[2] * s, p[3], p[4], p[5]]; }); for (let i = 0; i < c.i.length; i++) if (c.i[i] >= 0) c.i[i] = Math.max(0, c.i[i] - Math.floor(cool * 3)); c.clean(); });
}
/** pieces that tumble: golden splinters, and black plate with a glowing edge */
{ const shape = [[[2, 1], [5, 2], [6, 5], [3, 6]], [[1, 3], [4, 1], [6, 3], [5, 6]], [[2, 3], [6, 3], [6, 4], [2, 4]], [[3, 1], [6, 4], [4, 6], [1, 5]]]; const inside = (P, x, y) => { let s = 0; for (let i = 0; i < P.length; i++) { const [ax, ay] = P[i], [bx, by] = P[(i + 1) % P.length], k = (bx - ax) * (y - ay) - (by - ay) * (x - ax); if (k < 0) s++; } return s === 0 || s === P.length; };
  for (const [name, ramp, a, b, d] of [['splinter', 'aureate', 5, 3, 2], ['flake', 'boom', 5, 0, 3]]) strip(name, ramp, 8, 8, 4, 12, true, (c, f) => { each(c, (x, y) => inside(shape[f], x + .5, y + .5) ? (y < 3 ? a : x + y > 8 ? d : b) : -1); }); }

/* ------------------------------------------------------------------ small signs */
/**
 * Oswald's eyes: slanted coals in dark sockets, painted for the one on the right side of the picture, the other is mirrored. Four sizes, so that they are two from every distance
 * and never one red bar. Four moods with two pictures each: waking, awake, raging (small flames lick out of the corner), about to strike (a flash of light to the side).
 */
function eye(name, w, h, inner, long, tall, body) {
  const rows = body.trim().split(/\s+/), at = (x, y) => { const k = rows[y]?.[x]; return k === undefined || k === '.' ? -1 : +k; }, outer = rows[0].length, top = rows.findIndex(q => q[outer - 1] !== '.');
  strip(name, 'eyes', w, h, 8, 10, true, (c, f) => {
    const mood = f >> 1, odd = f & 1, X0 = w / 2 + inner, Y0 = (h - rows.length) / 2 | 0, mid = (rows.length - 1) / 2;
    each(c, (px, py) => {
      const x = px - X0, y = py - Y0, v = at(x, y);
      if (v >= 0) return mood === 3 ? Math.min(5, v + 2) : mood === 2 ? Math.min(5, v + +(v > 2)) : Math.max(1, v + mood - 1);
      if (mood === 3) { const u = x / (long * (odd ? .8 : 1)), up = Math.abs(y - mid) - rows.length / 2, dx = Math.abs(x - (outer - 1) / 2); if (Math.abs(y - mid) <= .5 && u > 0 && u < 1) return u < .4 ? 4 : u < .7 ? 3 : 2; if (dx <= .5 && up > 0 && up < tall * (odd ? .7 : 1)) return up < tall * .5 ? 3 : 2; }
      if (mood === 2) { const n = top - y, reach = Math.max(1, Math.round(tall * .8)) + (odd ? 1 : 0), lean = Math.round(n * .5) - (odd ? 0 : 1); if (n > 0 && n <= reach && Math.abs(x - (outer - 1) - lean) <= (n < reach * .5 && outer > 3 ? 1 : 0)) return n < reach * .5 ? 3 : 2; }
      return at(x - 1, y) >= 0 || at(x + 1, y) >= 0 || at(x, y - 1) >= 0 || at(x, y + 1) >= 0 ? 0 : -1;
    });
  });
}
eye('eye8', 24, 8, -1, 7, 2, '.2 32'); eye('eye12', 32, 12, -1, 10, 3, '.32 432'); eye('eye18', 48, 18, -2, 14, 4, '..23 .342 3432'); eye('eye28', 72, 28, -3, 21, 6, '....22 ..3332 .34543 34432.');
/** Who lives in the cells: a pair of round eyes with the pupils of a cat, half shut, straight ahead, to the left, to the right. One eye is written down, `_` = where the pupil stands (one of three columns) */
for (const [name, w, h, gap, lid, open, looks] of [
  ['lurk8', 16, 8, 3, '222', '343 3_3 222', [1, 0, 2]],
  ['lurk12', 24, 12, 4, '22222 .111.', '.443. 33_33 33_33 .222.', [2, 1, 3]],
  ['lurk16', 32, 16, 5, '2222222 .11111.', '.44333. 433_333 333_333 333_332 .22222.', [3, 1, 5]],
]) strip(name, 'lurk', w, h, 4, 1, true, (c, f) => {
  const rows = (f ? open : lid).split(' '), n = rows[0].length, x0 = Math.floor((w - 2 * n - gap) / 2), y0 = Math.ceil((h - rows.length) / 2);
  rows.forEach((row, y) => [...row].forEach((k, x) => { if (k === '.') return; const v = row.includes('_') && x === looks[f - 1] ? 0 : k === '_' ? 3 : +k; for (const at of [x0, x0 + n + gap]) c.put(at + x, y0 + y, v); }));
});
/** Lock-on: a jewel of five pixels and four small arrowheads that breathe in and out. 17 x 17 with its dark rim (the cell has one more, so that the middle can lie on a corner between pixels).
 *  `lock_in`: the arrows on their way in, at the moment he locks on */
for (const [name, size, places, loop] of [['lock', 18, [6, 6, 5, 5], true], ['lock_in', 48, [20, 14, 9], false]]) strip(name, 'marker', size, size, places.length, 5, loop, (c, f) => { const o = places[f], m = size / 2 - 1; for (const [x, y] of [[1, 0], [0, 1], [-1, 0], [0, -1]]) { c.put(m + x, m + y, 3); for (const [d, s, v] of [[o + 1, -1, 4], [o + 1, 1, 4], [o + 1, 0, 5], [o, 0, 3]]) c.put(m + x * d + y * s, m + y * d + x * s, v); } c.put(m, m, 5); c.outline(0); });
/** gold that is knocked off the gilded knight: a coin that spins, face to edge to back, and one that lies on the floor */
drawn('coin', 'aureate', 8, 8, 16, true, [
  '........ ..2332.. .235432. .254332. .243332. .233321. ..2211.. ........', '........ ...33... ..3543.. ..3533.. ..3433.. ..3332.. ...21... ........', '........ ...45... ...45... ...35... ...34... ...34... ...23... ........', '........ ...22... ..2332.. ..2343.. ..2333.. ..2332.. ...11... ........',
  '........ ..1222.. .122332. .123342. .122332. .122221. ..1111.. ........', '........ ...22... ..2332.. ..3432.. ..3332.. ..2332.. ...11... ........', '........ ...54... ...54... ...53... ...43... ...43... ...32... ........', '........ ...33... ..3453.. ..3353.. ..3343.. ..2333.. ...12... ........']);
drawn('coin_flat', 'aureate', 8, 8, 5, true, ['........ ........ ........ ..2332.. .234332. ..1221.. ........ ........', '........ ........ ........ ..2354.. .233532. ..1221.. ........ ........']);
/** a bat of the vault: wings up, level, down */
{ const up = '.........22. ........212. .......2112. ......21112. .1....211113 .11..2111113 011.21111113 041211111.13 01111111...3 0111111..... 01111....... 011......... 01.......... ............ ............ ............', level = '............ ............ ............ ............ .1....222... .11.2211122. 011221111112 041111111113 011111111113 01111.11..13 0111...1...3 011....1.... 01.......... 0........... ............ ............', down = '............ ............ ............ ............ .1.......... .11......... 01122....... 041112...... 0111112..... 01111112.... 0111.1112... 011...1112.. 01....1111.. 0......1113. ........13.. ........3...'; drawn('bat', 'bat', 24, 16, 11, true, [up, level, down, level], true); }
/** a drop hits a puddle */
strip('splash', 'cyan', 8, 8, 5, 15, false, (c, f) => { const D = [[[3, 0, 4], [4, 0, 4], [3, 1, 3], [4, 1, 3]], [[1, 1, 3], [3, 2, 4], [4, 3, 4], [6, 1, 3], [3, 0, 2], [4, 0, 2], [2, 0, 2], [5, 0, 2]], [[0, 2, 3], [2, 4, 4], [5, 5, 4], [7, 2, 3], [1, 0, 2], [6, 0, 2]], [[0, 1, 2], [2, 3, 3], [6, 4, 3], [7, 0, 1], [0, 0, 1]], [[1, 1, 1], [6, 2, 2]]]; for (const [x, y, v] of D[f]) c.put(x, 7 - y, v); });
strip('drop', 'cyan', 4, 8, 1, 1, true, c => each(c, (x, y) => (x === 1 || x === 2) ? (y > 5 ? 5 : y > 3 ? 4 : y > 1 ? 3 : 2) : -1));
/** he drinks: hearts that beat */
{ const big = '.22.33.. 2432332. 2543332. 2433321. .23321.. ..221... ...1.... ........', full = '.33.44.. 3543443. 3554443. 3544432. .34432.. ..332... ...2.... ........', small = '........ ..2.3... .24332.. .23321.. ..221... ...1.... ........ ........'; drawn('heal', 'pink', 8, 8, 6, true, [big, full, big, small]); }

/* ------------------------------------------------------------------ floor: circle of runes and cracks. Brightness = when it lights up and how long it stays hot, coloured by the game */
const GLYPH = ['10001 10011 10101 11001 10001 10001 10001', '11110 10001 10001 11110 10100 10010 10001', '00100 01010 10001 00100 00100 00100 00100', '10001 01010 00100 01010 10001 10001 10001', '11111 00001 00010 00100 01000 10000 11111', '10000 11000 10100 10010 10100 11000 10000', '00100 01110 10101 00100 00100 00100 00100', '10001 11011 10101 10101 10001 10001 10001', '11000 10100 10010 10100 11000 10000 10000', '00100 00100 10101 01110 00100 00100 00100', '10010 10010 11110 10010 10010 11010 10110', '01110 10001 10000 01110 00001 10001 01110'].map(g => g.split(' '));
{ const c = new Cell(128, 128), v = new Float32Array(128 * 128).fill(-1), put = (x, y, k) => { x = Math.round(x); y = Math.round(y); if (x >= 0 && y >= 0 && x < 128 && y < 128) v[y * 128 + x] = Math.max(v[y * 128 + x], k); }, circle = (R, k, dash = 0) => { const n = Math.ceil(R * 9); for (let i = 0; i < n; i++) { const a = i / n; if (dash && Math.floor(a * dash) % 2) continue; put(63.5 + Math.cos(a * TAU) * R, 63.5 + Math.sin(a * TAU) * R, k); } }, line = (x0, y0, x1, y1, k0, k1) => { const n = Math.ceil(Math.hypot(x1 - x0, y1 - y0) * 1.5); for (let i = 0; i <= n; i++) put(mix(x0, x1, i / n), mix(y0, y1, i / n), mix(k0, k1, i / n)); };
  circle(62, .9); circle(61, .9); circle(46, .8); circle(43.5, .55, 48); circle(20, .85); circle(19, .85); for (let k = 0; k < 8; k++) { const a = k / 8 * TAU, b = (k + 3) / 8 * TAU; line(63.5 + Math.cos(a) * 42, 63.5 + Math.sin(a) * 42, 63.5 + Math.cos(b) * 42, 63.5 + Math.sin(b) * 42, .7, .7); }
  for (let k = 0; k < 12; k++) { const a = (k + .5) / 12 * TAU, g = GLYPH[k], ca = Math.cos(a), sa = Math.sin(a), hot = .75 + .25 * hash(k, 9); for (let y = 0; y < 7; y++) for (let x = 0; x < 5; x++) if (g[y][x] === '1') for (let s = 0; s < 4; s++) { const u = (x - 2 + (s & 1) * .5) * 1.55, w = 54 + (3 - y - (s >> 1) * .5) * 1.5; put(63.5 + ca * w - sa * u, 63.5 + sa * w + ca * u, hot); } const d = k / 12 * TAU; for (let q = 0; q < 3; q++) put(63.5 + Math.cos(d) * (54 + q - 1), 63.5 + Math.sin(d) * (54 + q - 1), 1); }
  c.gray = v; strips.push({ name: 'runes', w: 128, h: 128, n: 1, fps: 1, loop: true, cells: [c] }); }
for (const [name, seed] of [['crack', 3], ['crack2', 8]]) { const c = new Cell(128, 128), v = new Float32Array(128 * 128).fill(-1), r = rand(seed), put = (x, y, k) => { x = Math.round(x); y = Math.round(y); if (x >= 0 && y >= 0 && x < 128 && y < 128) v[y * 128 + x] = Math.max(v[y * 128 + x], k); };
  const walk = (x, y, a, len, wide, heat, depth) => { let left = 3 + r() * 6, dir = a; for (let i = 0; i < len; i++) { if (--left < 0) { left = 3 + r() * 8; dir = a + (r() - .5) * 1.75; if (depth < 3 && r() < .52) walk(x, y, dir + (r() < .5 ? -1 : 1) * (.6 + r() * .8), (len - i) * (.30 + r() * .36), wide * (1 - i / len) * .62, heat * (1 - i / len * .6) * .94, depth + 1); } x += Math.cos(dir); y += Math.sin(dir); const k = heat * (1 - i / len * .70), w = wide * (1 - i / len); put(x, y, k); if (w > .5) { put(x + 1, y, k * .96); put(x, y + 1, k * .96); } if (w > 1.5) { put(x - 1, y, k * .9); put(x, y - 1, k * .9); put(x + 1, y + 1, k * .9); } } };
  const n = 9; for (let k = 0; k < n; k++) walk(63.5, 63.5, (k + (r() - .5) * .6) / n * TAU, 46 + r() * 22, 3.0, 1, 0);
  for (let k = 0; k < 10; k++) { const a = r() * TAU, q = 9 + r() * 20, b = a + .35 + r() * .5, x0 = 63.5 + Math.cos(a) * q, y0 = 63.5 + Math.sin(a) * q, x1 = 63.5 + Math.cos(b) * q * 1.08, y1 = 63.5 + Math.sin(b) * q * 1.08; for (let i = 0; i <= 26; i++) put(mix(x0, x1, i / 26), mix(y0, y1, i / 26), .72); }
  c.gray = v; strips.push({ name, w: 128, h: 128, n: 1, fps: 1, loop: true, cells: [c] }); }

/* ------------------------------------------------------------------ packing: large ones first, each at the first free place whose coordinates are multiples of a power of two, so that the half-size copies stay clean too */
const GRID = 16, free = [], def = {}, all = strips.flatMap(s => s.cells.map((c, f) => ({ s, c, f }))).sort((a, b) => b.c.h * b.c.w - a.c.h * a.c.w || b.c.h - a.c.h); let T = 0;
const taken = (x, y, w, h) => { for (let j = y; j < y + h; j++) for (let i = x; i < x + w; i++) if (free[j]?.[i]) return true; return false; };
for (const e of all) { const w = Math.ceil(e.c.w / GRID), h = Math.ceil(e.c.h / GRID), step2 = Math.max(1, 2 ** Math.floor(Math.log2(Math.min(w, h)))); place: for (let y = 0; ; y += step2) for (let x = 0; x + w <= S / GRID; x += step2) if (!taken(x, y, w, h)) { for (let j = y; j < y + h; j++) for (let i = x; i < x + w; i++) (free[j] ??= [])[i] = true; e.x = x * GRID; e.y = y * GRID; T = Math.max(T, (y + h) * GRID); break place; } }
T = Math.ceil(T / 128) * 128; const px = Buffer.alloc(S * T * 4);
for (const s of strips) def[s.name] = { w: s.w, h: s.h, fps: s.fps, loop: s.loop, ...(s.pal ? { pal: true } : {}), at: all.filter(e => e.s === s).sort((a, b) => a.f - b.f).map(e => [e.x, e.y]) };
for (const { c, x: X, y: Y } of all) for (let y = 0; y < c.h; y++) for (let x = 0; x < c.w; x++) { const o = ((Y + y) * S + X + x) * 4; if (c.gray) { const g = c.gray[y * c.w + x]; if (g >= 0) { px[o] = px[o + 1] = px[o + 2] = Math.round(clamp(g) * 255); px[o + 3] = 255; } } else { const i = c.i[y * c.w + x]; if (i >= 0) { const k = c.ramp[i]; px[o] = k[0]; px[o + 1] = k[1]; px[o + 2] = k[2]; px[o + 3] = c.a[y * c.w + x]; } } }
await sharp(px, { raw: { width: S, height: T, channels: 4 } }).png({ compressionLevel: 9, effort: 10, palette: false }).toFile(OUT + 'fx.png'); fs.writeFileSync(OUT + 'fx.json', JSON.stringify({ size: [S, T], ramps: COLOURS, sprites: def }));

/** slow clouds in five flat tones, seamless */
{ const n = 64, b = Buffer.alloc(n * n * 4); for (let y = 0; y < n; y++) for (let x = 0; x < n; x++) { const w = (s, k) => noise(x / n * k, y / n * k, s, k), v = w(1, 4) * .5 + w(2, 8) * .3 + w(3, 16) * .2, u = w(5, 5) * .55 + w(6, 10) * .3 + w(7, 20) * .15, o = (y * n + x) * 4; b[o] = Math.round(smooth(.28, .72, v) * 255); b[o + 1] = Math.round(smooth(.28, .72, u) * 255); b[o + 2] = Math.round(hash(x, y, 9) * 255); b[o + 3] = 255; } await sharp(b, { raw: { width: n, height: n, channels: 4 } }).png().toFile(OUT + 'mist.png'); }
console.log(Object.keys(def).length, 'strips,', all.length, 'frames,', S, 'x', T, '-', (fs.statSync(OUT + 'fx.png').size / 1024).toFixed(0), 'kB');

/* a picture to judge the drawing by: every strip in a row, four times as large */
if (process.argv[2]) { const K = 4, rows = []; let w = 0, h = 0; const wrap = 1500; const boxes = []; let bx = 4, by = 4, bh = 0; for (const s of strips) { const W = s.w * s.n + 8; if (bx + W > wrap / 1 && bx > 4) { bx = 4; by += bh + 6; bh = 0; } boxes.push([s, bx, by]); bx += W; bh = Math.max(bh, s.h); w = Math.max(w, bx); } h = by + bh + 6; const buf = Buffer.alloc(w * h * 4); for (let y = 0; y < h; y++) for (let x = 0; x < w; x++) { const o = (y * w + x) * 4; buf[o] = 38; buf[o + 1] = 26; buf[o + 2] = 58; buf[o + 3] = 255; } for (const [s, x0, y0] of boxes) s.cells.forEach((c, f) => { for (let y = 0; y < c.h; y++) for (let x = 0; x < c.w; x++) { const o = ((y0 + y) * w + x0 + f * s.w + x) * 4; let k = null; if (c.gray) { const g = c.gray[y * c.w + x]; if (g >= 0) k = [g * 255, g * 200, g * 90]; } else if (c.i[y * c.w + x] >= 0) k = c.ramp[c.i[y * c.w + x]]; if (k) { buf[o] = k[0]; buf[o + 1] = k[1]; buf[o + 2] = k[2]; } else if (x === 0 || y === 0) { buf[o] = 52; buf[o + 1] = 38; buf[o + 2] = 76; } } }); await sharp(buf, { raw: { width: w, height: h, channels: 4 } }).resize(w * 2, h * 2, { kernel: 'nearest' }).png().toFile(process.argv[2]); console.log('preview', w * 2, 'x', h * 2, boxes.map(([s, x, y]) => `${s.name}@${x * 2},${y * 2}`).join(' ')); void K; void rows; }
