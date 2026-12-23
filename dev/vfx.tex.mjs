// Draws the data textures of the souls effects: tiling noise, cracks in the stone, the rune circle. Output: public/assets/vfx/souls/*.png|webp
//   node dev/vfx.tex.mjs [noise,cracks,runes]
import fs from 'node:fs'; import sharp from 'sharp';
const OUT = 'public/assets/vfx/souls/'; fs.mkdirSync(OUT, { recursive: true });
const want = (process.argv[2] ?? 'noise,cracks,runes').split(',');
const rng = s => () => { s |= 0; s = s + 0x6D2B79F5 | 0; let t = Math.imul(s ^ s >>> 15, 1 | s); t = t + Math.imul(t ^ t >>> 7, 61 | t) ^ t; return ((t ^ t >>> 14) >>> 0) / 4294967296; };
const clamp = (x, a = 0, b = 1) => Math.max(a, Math.min(b, x)), ss = (a, b, x) => { const t = clamp((x - a) / (b - a)); return t * t * (3 - 2 * t); };

/* ------------------------------------------------------------------ noise */
const h2 = (x, y, s) => { let h = Math.imul(x, 374761393) + Math.imul(y, 668265263) + Math.imul(s, 1274126177); h = Math.imul(h ^ h >>> 13, 1274126177); return ((h ^ h >>> 16) >>> 0) / 4294967296; };
const wrap = (a, p) => ((a % p) + p) % p;
const perlin = (x, y, p, s) => { const xi = Math.floor(x), yi = Math.floor(y), fx = x - xi, fy = y - yi, f = t => t * t * t * (t * (t * 6 - 15) + 10), g = (i, j) => { const a = h2(wrap(xi + i, p), wrap(yi + j, p), s) * Math.PI * 2; return Math.cos(a) * (fx - i) + Math.sin(a) * (fy - j); };
  const u = f(fx), v = f(fy); return ((g(0, 0) * (1 - u) + g(1, 0) * u) * (1 - v) + (g(0, 1) * (1 - u) + g(1, 1) * u) * v) * 1.5; };
const worley = (x, y, p, s) => { const xi = Math.floor(x), yi = Math.floor(y); let d = 9; for (let j = -1; j < 2; j++) for (let i = -1; i < 2; i++) { const cx = wrap(xi + i, p), cy = wrap(yi + j, p), dx = xi + i + h2(cx, cy, s) - x, dy = yi + j + h2(cx, cy, s + 7) - y; d = Math.min(d, dx * dx + dy * dy); } return Math.sqrt(d); };
const fbm = (f, x, y, p, oct, s) => { let a = .5, r = 0, n = 0; for (let i = 0; i < oct; i++) { r += a * f(x, y, p, s + i * 13); n += a; x *= 2; y *= 2; p *= 2; a *= .52; } return r / n; };
/** equalises the histogram, so that a threshold t keeps exactly the share t of the area */
const equalise = a => { const idx = Array.from(a.keys()).sort((i, j) => a[i] - a[j]), o = new Float32Array(a.length); idx.forEach((i, k) => { o[i] = k / (a.length - 1); }); return o; };
async function noise() {
  const N = 256, mk = f => { const a = new Float32Array(N * N); for (let y = 0; y < N; y++) for (let x = 0; x < N; x++) a[y * N + x] = f(x / N, y / N); return a; };
  const soft = equalise(mk((u, v) => fbm(perlin, u * 4, v * 4, 4, 5, 1)));
  const billow = equalise(mk((u, v) => -fbm(worley, u * 5, v * 5, 5, 4, 5)));
  const ridge = equalise(mk((u, v) => { const wx = fbm(perlin, u * 4, v * 4, 4, 3, 21) * .16, wy = fbm(perlin, u * 4, v * 4, 4, 3, 41) * .16; let a = .5, r = 0, x = (u + wx) * 4, y = (v + wy) * 4, p = 4; for (let i = 0; i < 4; i++) { r += a * Math.pow(1 - Math.abs(perlin(x, y, p, 60 + i)) * 1.35, 3); x *= 2; y *= 2; p *= 2; a *= .5; } return r; }));
  const px = Buffer.alloc(N * N * 3); for (let i = 0; i < N * N; i++) { px[i * 3] = soft[i] * 255; px[i * 3 + 1] = billow[i] * 255; px[i * 3 + 2] = ridge[i] * 255; }
  await sharp(px, { raw: { width: N, height: N, channels: 3 } }).png({ compressionLevel: 9 }).toFile(OUT + 'noise.png');
  // curl of a potential: a tiling flow field, plus a slow independent noise in blue
  const pot = mk((u, v) => fbm(perlin, u * 4, v * 4, 4, 3, 91)), b = equalise(mk((u, v) => fbm(perlin, u * 3, v * 3, 3, 4, 131))), q = Buffer.alloc(N * N * 3); let mx = 0; const gx = new Float32Array(N * N), gy = new Float32Array(N * N);
  for (let y = 0; y < N; y++) for (let x = 0; x < N; x++) { const i = y * N + x, a = (X, Y) => pot[wrap(Y, N) * N + wrap(X, N)]; gx[i] = a(x, y + 1) - a(x, y - 1); gy[i] = -(a(x + 1, y) - a(x - 1, y)); mx = Math.max(mx, Math.abs(gx[i]), Math.abs(gy[i])); }
  for (let i = 0; i < N * N; i++) { q[i * 3] = (gx[i] / mx * .5 + .5) * 255; q[i * 3 + 1] = (gy[i] / mx * .5 + .5) * 255; q[i * 3 + 2] = b[i] * 255; }
  await sharp(q, { raw: { width: N, height: N, channels: 3 } }).png({ compressionLevel: 9 }).toFile(OUT + 'flow.png'); console.log('noise, flow');
}

/* ------------------------------------------- distance fields from strokes */
class Field {
  constructor(n, range, inside) { this.n = n; this.range = range; this.inside = inside; this.d = new Float32Array(n * n).fill(1e9); this.a = new Float32Array(n * n); this.w = new Float32Array(n * n); }
  /** a tapered stroke in unit coordinates (-1..1), half widths in pixels, a = attribute carried along */
  seg(ax, ay, bx, by, wa, wb, a0, a1) { const n = this.n, S = n / 2, x0 = (ax + 1) * S, y0 = (ay + 1) * S, x1 = (bx + 1) * S, y1 = (by + 1) * S, R = this.range + Math.max(wa, wb) + 1, dx = x1 - x0, dy = y1 - y0, L = dx * dx + dy * dy || 1e-9;
    for (let y = Math.max(0, Math.floor(Math.min(y0, y1) - R)); y <= Math.min(n - 1, Math.ceil(Math.max(y0, y1) + R)); y++) for (let x = Math.max(0, Math.floor(Math.min(x0, x1) - R)); x <= Math.min(n - 1, Math.ceil(Math.max(x0, x1) + R)); x++) {
      const px = x + .5 - x0, py = y + .5 - y0, t = clamp((px * dx + py * dy) / L), d = Math.hypot(px - dx * t, py - dy * t) - (wa + (wb - wa) * t), i = y * n + x; if (d < this.d[i]) { this.d[i] = d; this.a[i] = a0 + (a1 - a0) * t; this.w[i] = wa + (wb - wa) * t; } } }
  arc(cx, cy, r, a0, a1, w, f = () => 0, step = .03) { const k = Math.max(2, Math.ceil(Math.abs(a1 - a0) / step)); for (let i = 0; i < k; i++) { const p = a0 + (a1 - a0) * i / k, q = a0 + (a1 - a0) * (i + 1) / k; this.seg(cx + Math.cos(p) * r, cy + Math.sin(p) * r, cx + Math.cos(q) * r, cy + Math.sin(q) * r, w, w, f(p), f(q)); } }
  /** 1 = deep inside, `edge` = on the outline, 0 = `range` pixels away */
  value(i) { return clamp(1 - (this.d[i] + this.inside) / (this.range + this.inside)); }
}

/* ----------------------------------------------------------------- cracks */
async function cracks(name, seed, n = 1024) {
  const r = rng(seed), g = () => (r() + r() + r() - 1.5) * 1.1547, F = new Field(n, 34, 5), W = n / 1024; let segs = 0;
  // real stone breaks in straight runs with sharp kinks, not in smooth curves
  const walk = (x, y, dir, len, w, arr, depth, pull) => { const L = len; let run = 0, a = dir; while (len > 0 && Math.hypot(x, y) < .97) { if (run <= 0) { a = dir + g() * (.34 + depth * .12); if (r() < .16) a += (r() < .5 ? -1 : 1) * (.5 + r() * .5); run = .03 + r() * .07; const out = Math.atan2(y, x); if (pull) dir += Math.atan2(Math.sin(out - dir), Math.cos(out - dir)) * .25 + g() * .1; }
      const st = Math.min(.014 + r() * .012, len), nx = x + Math.cos(a) * st, ny = y + Math.sin(a) * st, k = Math.pow(len / L, .65), k2 = Math.pow(Math.max(0, len - st) / L, .65), jag = () => .78 + r() * .5; F.seg(x, y, nx, ny, w * k * jag() * W, w * k2 * jag() * W, arr, arr + st); segs++;
      x = nx; y = ny; arr += st; len -= st; run -= st; if (depth < 3 && r() < (depth ? .1 : .16) && len > .05) walk(x, y, a + (r() < .5 ? -1 : 1) * (.45 + r() * .75), len * (.22 + r() * .45), w * k * .62, arr, depth + 1, r() < .35); } };
  const M = 11, mains = []; for (let i = 0; i < M; i++) { const a = (i + (r() - .5) * .62) / M * Math.PI * 2; mains.push(a); const big = r() < .45; walk(Math.cos(a) * .02, Math.sin(a) * .02, a, big ? .78 + r() * .2 : .34 + r() * .34, big ? 6.4 : 4.6, 0, 0, true); }
  // crushed middle, and rings of slabs that snapped between the main cracks
  for (let i = 0; i < 26; i++) { const a = r() * 6.283, q = .03 + r() * .13; walk(Math.cos(a) * q, Math.sin(a) * q, r() * 6.283, .05 + r() * .08, 3.4, q, 2, false); }
  for (const [q, p] of [[.12, .9], [.21, .72], [.34, .55], [.5, .34], [.68, .16]]) for (let i = 0; i < M; i++) if (r() < p) { let a0 = mains[i], a1 = mains[(i + 1) % M] + (i === M - 1 ? 6.283 : 0), x = Math.cos(a0) * q, y = Math.sin(a0) * q; const k = Math.ceil((a1 - a0) * q / .05), q1 = q * (.86 + r() * .3); for (let j = 1; j <= k; j++) { const t = j / k, a = a0 + (a1 - a0) * t, rr = (q + (q1 - q) * t) * (1 + g() * .06), nx = Math.cos(a) * rr, ny = Math.sin(a) * rr; F.seg(x, y, nx, ny, 2.6 * W * (1 - q * .7), 2.6 * W * (1 - q * .7), q + .06, q + .06); x = nx; y = ny; } }
  const px = Buffer.alloc(n * n * 3); for (let i = 0; i < n * n; i++) { px[i * 3] = F.value(i) * 255; px[i * 3 + 1] = clamp(F.a[i] / 1.1) * 255; px[i * 3 + 2] = clamp(F.w[i] / 7 / W) * 255; }
  await sharp(px, { raw: { width: n, height: n, channels: 3 } }).webp({ quality: 92, smartSubsample: true, effort: 5 }).toFile(OUT + name + '.webp'); console.log(name, segs, 'strokes');
}

/* ------------------------------------------------------------------ runes */
async function runes(n = 1024) {
  const r = rng(77), F = new Field(n, 26, 5), T = Math.PI * 2, order = i => (i * 7 % 24) / 24;
  // letters on a 2 x 4 lattice: a stave and slanted strokes, never a horizontal one, as if cut across the grain of wood
  const glyph = (cx, cy, ang, s, ph) => { const P = (u, v) => [cx + (u * Math.cos(ang) - v * Math.sin(ang)) * s, cy + (u * Math.sin(ang) + v * Math.cos(ang)) * s], line = (a, b, c, d, w = 3.0) => { const p = P(a, b), q = P(c, d); F.seg(p[0], p[1], q[0], q[1], w, w * .8, ph, ph); };
    const st = r() < .75 ? [r() < .5 ? -.42 : 0] : [-.42, .42]; for (const x of st) line(x, -1, x, 1); const k = 2 + Math.floor(r() * 2); for (let i = 0; i < k; i++) { const x = st[Math.floor(r() * st.length)], y = [-1, -.5, 0, .5, 1][Math.floor(r() * 5)], sd = x > 0 ? -1 : x < 0 ? 1 : r() < .5 ? -1 : 1, dy = (r() < .5 ? -1 : 1) * .5, y2 = Math.abs(y + dy) > 1 ? y - dy : y + dy; line(x, y, x + sd * .84, y2); if (r() < .4) line(x + sd * .84, y2, x, y2 + (y2 - y)); } };
  const by = a => ((a / T) % 1 + 1) % 1; F.arc(0, 0, .955, 0, T, 2.6, by); F.arc(0, 0, .915, 0, T, 1.2, by); F.arc(0, 0, .715, 0, T, 2.2, by); F.arc(0, 0, .685, 0, T, 1.0, by);
  for (let i = 0; i < 24; i++) { const a = i / 24 * T; glyph(Math.cos(a) * .815, Math.sin(a) * .815, a + Math.PI / 2, .062, order(i)); const b = a + T / 48; F.arc(Math.cos(b) * .815, Math.sin(b) * .815, .007, 0, T, 1.8, () => order(i), .9); }
  // the crown: eight spear points between two small rings, each a blade of two strokes
  F.arc(0, 0, .40, 0, T, 1.8, by); F.arc(0, 0, .365, 0, T, 1.0, by); for (let i = 0; i < 8; i++) { const a = i / 8 * T, q = i % 2 ? .56 : .66, c = Math.cos, s = Math.sin, e = .115, ph = i / 8; const tip = [c(a) * q, s(a) * q], l = [c(a - e) * .43, s(a - e) * .43], m = [c(a + e) * .43, s(a + e) * .43], h = [c(a) * .47, s(a) * .47]; F.seg(l[0], l[1], tip[0], tip[1], 2.2, .9, ph, ph); F.seg(m[0], m[1], tip[0], tip[1], 2.2, .9, ph, ph); F.seg(h[0], h[1], c(a) * (q - .05), s(a) * (q - .05), 1.4, .7, ph, ph); if (i % 2 === 0) F.arc(c(a) * .7, s(a) * .7, .011, 0, T, 1.6, () => ph, .8); }
  for (let i = 0; i < 48; i++) { const a = (i + .5) / 48 * T, k = i % 4 === 1 ? .034 : .018; F.seg(Math.cos(a) * .36, Math.sin(a) * .36, Math.cos(a) * (.36 - k), Math.sin(a) * (.36 - k), 1.3, .6, by(a), by(a)); }
  const px = Buffer.alloc(n * n * 3); for (let i = 0; i < n * n; i++) { px[i * 3] = F.value(i) * 255; px[i * 3 + 1] = F.a[i] * 255; px[i * 3 + 2] = 0; }
  await sharp(px, { raw: { width: n, height: n, channels: 3 } }).webp({ quality: 92, smartSubsample: true, effort: 5 }).toFile(OUT + 'runes.webp'); console.log('runes');
}
const t = Date.now(); await Promise.all([want.includes('noise') && noise(), want.includes('cracks') && cracks('cracks_a', 1234), want.includes('cracks') && cracks('cracks_b', 98), want.includes('runes') && runes()].filter(Boolean)); console.log(Date.now() - t, 'ms');
