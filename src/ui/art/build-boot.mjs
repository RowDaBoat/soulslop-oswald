// Writes index.html from index.template.html: the rose window as inline svg, pixel art and pixel letters as data uris.
// node src/ui/art/build-boot.mjs [output file]
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import sharp from 'sharp';
import { ARCADE } from '../retro/fonts.ts';
import { OSWALD, PAL } from '../retro/sprites.ts';
import { roseWindow } from '../souls/ornaments.ts';

const here = path.dirname(fileURLToPath(import.meta.url)), root = path.resolve(here, '../../..');
const hex = h => [1, 3, 5].map(i => parseInt(h.slice(i, i + 2), 16));

/** a picture = [width, height, rgba] */
async function png([width, height, d]) {
  const file = await sharp(Buffer.from(d), { raw: { width, height, channels: 4 } }).png({ palette: true, compressionLevel: 9 }).toBuffer();
  return 'data:image/png;base64,' + file.toString('base64');
}

/** the left half of a sprite in letters, mirrored */
function sprite(half) {
  const rows = half.replace(/^\n/, '').split('\n').map(r => r + [...r].reverse().join(''));
  const w = rows[0].length, h = rows.length, d = new Uint8Array(w * h * 4);
  rows.forEach((r, y) => [...r].forEach((c, x) => { if (PAL[c]) d.set([...hex(PAL[c]), 255], (y * w + x) * 4); }));
  return [w, h, d];
}

/** a line of the arcade font with a colour ramp and an outline of one pixel */
function text(t) {
  const ramp = ['#fffbe8', '#fff3b0', '#ffe470', '#ffc83c', '#f8a828', '#e07c18', '#b85410', '#8a3a10'].map(hex);
  const w = t.length * 8 + 1, h = 10, m = new Uint8Array(w * h), d = new Uint8Array(w * h * 4);
  [...t].forEach((c, i) => {
    const g = ARCADE.g[c]; if (!g) return;
    const [cw, , rows] = g, n = (cw + 3) >> 2;
    for (let y = 0; y < 8; y++) {
      const v = parseInt(rows.slice(y * n, y * n + n), 16);
      for (let x = 0; x < cw; x++) if ((v >> (n * 4 - 1 - x)) & 1) m[(y + 1) * w + i * 8 + x + 1] = 1;
    }
  });
  const near = (x, y) => {
    for (let j = -1; j < 2; j++) for (let i = -1; i < 2; i++) {
      if (x + i >= 0 && x + i < w && y + j >= 0 && y + j < h && m[(y + j) * w + x + i]) return true;
    }
    return false;
  };
  for (let y = 0; y < h; y++) for (let x = 0; x < w; x++) {
    const c = m[y * w + x] ? ramp[y - 1] : near(x, y) ? [20, 9, 31] : null;
    if (c) d.set([...c, 255], (y * w + x) * 4);
  }
  return [w, h, d];
}

// a light each: petal i gets --i, every other one is ruby
let i = 0;
const rose = roseWindow(12).replace(/<path class="petal"/g, () => `<path class="petal${i % 2 ? ' o' : ''}" style="--i:${i++}"`);
const helm = sprite(OSWALD.half), now = text('NOW LOADING');
// the icon of the tab: the helm in the middle of 32 x 32
const pad = 32, icon = new Uint8Array(pad * pad * 4), [w, h, d] = helm;
for (let y = 0; y < h; y++) icon.set(d.subarray(y * w * 4, (y + 1) * w * 4), ((y + 2) * pad + 3) * 4);

const html = fs.readFileSync(path.join(here, 'index.template.html'), 'utf8')
  .replace('%ROSE%', rose).replace('%ARCADE%', 'data:font/woff2;base64,' + fs.readFileSync(path.join(here, 'arcade.woff2')).toString('base64')).replace('%HELM%', await png(helm)).replace('%NOW%', await png(now))
  .replaceAll('%NOWW%', String(now[0])).replaceAll('%HELMW%', String(helm[0])).replace('%ICON%', await png([pad, pad, icon]));
fs.writeFileSync(process.argv[2] ?? path.join(root, 'index.html'), html);
console.log('index.html', html.length);
