// Oswald's face as the icon of the program: node desktop/build/icon.mjs picture.png x y size
import sharp from 'sharp'; const [f, x, y, s] = process.argv.slice(2), N = 1024, M = 100, W = N - 2 * M, R = 185, here = new URL('./icon.png', import.meta.url).pathname;
const mask = Buffer.from(`<svg width="${W}" height="${W}"><rect width="${W}" height="${W}" rx="${R}"/></svg>`);
const rim = Buffer.from(`<svg width="${W}" height="${W}"><defs><linearGradient id="g" x2="0" y2="1"><stop stop-color="#f3d68a"/><stop offset="1" stop-color="#6d4a17"/></linearGradient><radialGradient id="v" cy=".42" r=".72"><stop offset=".45" stop-opacity="0"/><stop offset="1" stop-opacity=".85"/></radialGradient></defs><rect width="${W}" height="${W}" fill="url(#v)"/><rect x="9" y="9" width="${W - 18}" height="${W - 18}" rx="${R - 9}" fill="none" stroke="url(#g)" stroke-width="18"/></svg>`);
const face = await sharp(f).extract({ left: +x, top: +y, width: +s, height: +s }).resize(W, W, { kernel: 'lanczos3' }).modulate({ brightness: 1.25, saturation: 1.1 }).sharpen({ sigma: 1.6 }).toBuffer();
const art = await sharp(face).composite([{ input: rim }, { input: mask, blend: 'dest-in' }]).png().toBuffer();
await sharp({ create: { width: N, height: N, channels: 4, background: '#0000' } }).composite([{ input: art, left: M, top: M }]).png().toFile(here); console.log(here);
