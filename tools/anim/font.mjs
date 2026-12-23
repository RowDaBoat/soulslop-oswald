// Letters for the labels in the pictures, drawn with the monospace font of this machine: node font.mjs out.raw   (draw.py does that once and keeps them in art/anim/cache)
import fs from 'node:fs'; import sharp from 'sharp';
const out = [];
for (const [px, w, h] of [[13, 8, 16], [18, 11, 22]]) {
  let t = ''; for (let c = 32; c < 127; c++) t += `<text x="${(c - 32) * w * 2 + w}" y="${Math.round(h * .78)}" text-anchor="middle" font-family="Menlo, DejaVu Sans Mono, Consolas, monospace" font-weight="bold" font-size="${px}" fill="#fff">&#${c};</text>`;
  out.push(await sharp(Buffer.from(`<svg xmlns="http://www.w3.org/2000/svg" width="${95 * w * 2}" height="${h}"><rect width="100%" height="100%" fill="#000"/>${t}</svg>`)).greyscale().raw().toBuffer());
}
fs.writeFileSync(process.argv[2], Buffer.concat(out));
