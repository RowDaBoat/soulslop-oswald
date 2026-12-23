// The 1997 textures: tex/<material>_{base,orm}.png -> retro/<material>.png, at most 128 px, flat strong colours. (Copy them to public/assets/retro/.)
//   node art/weapons/retro.mjs [prop ...]
// Every big pixel takes ONE of the materials below it (iron, gold, the rest), so inlays stay crisp instead of turning into brown mud. Iron becomes steel without a hue, Oswald's becomes black, gilding pure yellow.
import { createRequire } from 'node:module'; import path from 'node:path'; import { fileURLToPath } from 'node:url'; import { readFileSync, mkdirSync } from 'node:fs';
const HERE = path.dirname(fileURLToPath(import.meta.url)), sharp = createRequire(path.join(HERE, '../../package.json'))('sharp'), names = process.argv.slice(2).length ? process.argv.slice(2) : ['sword', 'shield', 'flask', 'mace'];
const lin = Float32Array.from({ length: 256 }, (_, i) => { const x = i / 255; return x <= .04045 ? x / 12.92 : ((x + .055) / 1.055) ** 2.4; }), srgb = x => { x = Math.min(Math.max(x, 0), 1); return x <= .0031308 ? x * 12.92 : 1.055 * x ** (1 / 2.4) - .055; };
const ramp = (stops, v) => { for (let i = 1; i < stops.length; i++) if (v <= stops[i][0] || i === stops.length - 1) { const [a, ca] = stops[i - 1], [b, cb] = stops[i], t = Math.min(Math.max((v - a) / (b - a), 0), 1); return ca.map((x, k) => x + (cb[k] - x) * t); } };
const STEEL = [[.015, [.010, .007, .018]], [.055, [.030, .026, .042]], [.14, [.095, .092, .115]], [.34, [.300, .310, .345]], [.62, [.760, .780, .820]]], BLACK = [[.015, [.0015, .0012, .0024]], [.055, [.010, .0075, .015]], [.14, [.024, .0185, .032]], [.34, [.070, .056, .080]], [.62, [.296, .254, .279]]];
const GOLD = [[.02, [.120, .030, .030]], [.09, [.480, .190, .025]], [.24, [.900, .540, .075]], [.50, [1, .860, .340]]];
const IRON = { mace: BLACK, mace_runes: BLACK }, LEATHER = { mace: [[.008, [.016, .008, .026]], [.030, [.038, .018, .044]], [.075, [.092, .046, .070]], [.16, [.200, .115, .120]]] };      // Oswald's grips stay black, brown would look like camouflage cloth
mkdirSync(path.join(HERE, 'retro'), { recursive: true });
for (const n of names) for (const [mat, d] of Object.entries(JSON.parse(readFileSync(path.join(HERE, 'tex', n + '.json'), 'utf8')).materials)) {
  const A = await sharp(d.files.base).ensureAlpha().raw().toBuffer({ resolveWithObject: true }), O = await sharp(d.files.orm).removeAlpha().raw().toBuffer(), W = A.info.width, H = A.info.height, w = Math.min(128, W), k = W / w, h = Math.max(Math.round(H / k), 1), out = Buffer.alloc(w * h * 4), kind = new Uint8Array(w * h), pick = [];
  for (let y = 0; y < h; y++) for (let x = 0; x < w; x++) {
    const S = [[0, 0, 0, 0], [0, 0, 0, 0], [0, 0, 0, 0]]; let al = 0, N = 0;
    for (let j = Math.floor(y * k); j < Math.min((y + 1) * k, H); j++) for (let i = Math.floor(x * k); i < (x + 1) * k; i++) {
      const p = (j * W + i) * 4, r = lin[A.data[p]], g = lin[A.data[p + 1]], b = lin[A.data[p + 2]], m = O[(j * W + i) * 3 + 2] > 70, L = .3 * r + .59 * g + .11 * b, c = m ? (r > b * 2.1 && L > .035 ? 1 : 0) : 2, s = S[c]; s[0] += r; s[1] += g; s[2] += b; s[3]++; al += A.data[p + 3]; N++;
    }
    const c = [S[0][3], S[1][3] * 1.6, S[2][3]].reduce((a, v, i, l) => v > l[a] ? i : a, 0), [r, g, b, q] = S[c]; kind[y * w + x] = c; pick.push([S, al / N, c]);
  }
  // gold is borders and inlay, never a lonely dot: dots glitter when he stands still
  const lone = i => { let n = 0; for (const d of [-w - 1, -w, -w + 1, -1, 1, w - 1, w, w + 1]) if (kind[i + d] === 1) n++; return kind[i] === 1 && n < 2 && pick[i][0][0][3] > 0; };
  for (let i = 0; i < w * h; i++) {
    const [S, alpha] = pick[i], c = lone(i) ? 0 : pick[i][2], [r, g, b, q] = S[c], rgb = [r / q, g / q, b / q], L = .3 * rgb[0] + .59 * rgb[1] + .11 * rgb[2]; let o;
    if (c === 0) o = ramp(IRON[mat] ?? STEEL, L); else if (c === 1) o = ramp(GOLD, L); else if (LEATHER[mat]) o = ramp(LEATHER[mat], L);
    else { const s = 1.45, dark = Math.min(Math.max(1 - L / .10, 0), 1) ** 2 * .5; o = rgb.map((v, i) => Math.max(L + (v - L) * s, 0) * 1.75 * (1 - dark) + [.045, .020, .085][i] * dark); }
    const p = i * 4; for (let j = 0; j < 3; j++) out[p + j] = Math.round(Math.round(srgb(o[j]) * 31) / 31 * 255); out[p + 3] = d.alpha ? Math.min(Math.max(alpha * 1.5, 50), 190) : 255;
  }
  await sharp(out, { raw: { width: w, height: h, channels: 4 } }).png().toFile(path.join(HERE, 'retro', mat + '.png')); console.log('retro', mat, w, h);
}
