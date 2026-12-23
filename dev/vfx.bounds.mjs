// The box that is really filled in every frame of the smoke sheets, so that the shader does not have to paint the empty part of a card. Writes src/vfx/core/bounds.ts.
//   node dev/vfx.bounds.mjs          (again whenever dev/vfx.tex.mjs has baked new smoke)
import fs from 'node:fs'; import path from 'node:path'; import { fileURLToPath } from 'node:url'; import sharp from 'sharp';
const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..'), out = {};
for (const [name, cols, rows] of [['smoke_burst', 8, 8], ['smoke_wisp', 8, 8]]) {
  const { data, info } = await sharp(path.join(root, `public/assets/vfx/souls/${name}_a.webp`)).raw().toBuffer({ resolveWithObject: true }), W = info.width / cols, H = info.height / rows, box = [];
  for (let k = 0; k < cols * rows; k++) { const x0 = (k % cols) * W, y0 = Math.floor(k / cols) * H; let l = W, r = 0, t = H, b = 0; for (let y = 0; y < H; y++) for (let x = 0; x < W; x++) if (data[((y0 + y) * info.width + x0 + x) * info.channels + 2] > 5) { l = Math.min(l, x); r = Math.max(r, x + 1); t = Math.min(t, y); b = Math.max(b, y + 1); } box.push([l / W, 1 - b / H, r / W, 1 - t / H]); }
  const pad = .025, c = v => Math.round(Math.min(1, Math.max(0, v)) * 1000) / 1000; // the shader mixes two neighbouring frames, so each entry holds both
  out[name] = box.map((a, k) => { const n = box[Math.min(k + 1, box.length - 1)]; return [c(Math.min(a[0], n[0]) - pad), c(Math.min(a[1], n[1]) - pad), c(Math.max(a[2], n[2]) + pad), c(Math.max(a[3], n[3]) + pad)]; });
  console.log(name, 'painted area', (out[name].reduce((s, b) => s + (b[2] - b[0]) * (b[3] - b[1]), 0) / out[name].length * 100).toFixed(0) + '% of the card');
}
fs.writeFileSync(path.join(root, 'src/vfx/core/bounds.ts'), `/** Filled part of every frame of the smoke sheets: left, bottom, right, top in uv of the frame. Written by dev/vfx.bounds.mjs, do not edit. */\nexport const SMOKE_BOX: Record<'smoke_burst' | 'smoke_wisp', number[]> = {\n${Object.entries(out).map(([k, v]) => `  ${k}: [${v.flat().join(', ')}],`).join('\n')}\n};\n`);
