// Pictures from the art director's viewer (dev/viewer.html) of any export, without delivering it first:
//   node art/knight/viewer.mjs in.glb out.png 480x640 4 "idle .3 q .5 1.05 studio; block 1 bq .85 3 dungeon; idle .3 front .5 1.05 studio style=retro"      clip time view height(0..1 of the figure) zoom(1 = whole figure) light [more query parameters]
// This viewer does not turn the helper bones (pauldrons, couters, knee cops, tassets) and does not simulate cloth: in posed clips plates cut each other that do not touch in the game. Judge motion with view.mjs
import { launch, BASE, ensureServer } from '../../tools/lib/browser.mjs'; import sharp from 'sharp'; import { existsSync } from 'node:fs';
const [glb, out, size, cols, list] = process.argv.slice(2), [W, H] = size.split('x').map(Number), jobs = list.split(';').map(s => s.trim()).filter(Boolean).map(s => s.split(/\s+/)); await ensureServer(); const b = await launch(), pics = []; let next = 0, bad = 0;
await Promise.all(Array.from({ length: Math.min(3, jobs.length) }, async () => {
  while (next < jobs.length) {
    const i = next++, [clip, t, view, y, zoom, light, ...more] = jobs[i], p = await (await b.newContext({ viewport: { width: W, height: H } })).newPage(); p.on('console', m => { if (m.type() === 'error') { bad++; console.log(m.text().slice(0, 200)); } });
    await p.route('**/characters/knight.glb*', r => r.fulfill({ path: glb, contentType: 'model/gltf-binary' }));
    await p.route('**/assets/retro/*.png*', r => { const f = (process.env.RETRO ? process.env.RETRO + '/' : new URL('./retro/', import.meta.url).pathname) + r.request().url().split('/').pop().split('?')[0]; return existsSync(f) ? r.fulfill({ path: f, contentType: 'image/png' }) : r.continue(); });      // the retro textures of the last bake
    await p.goto(`${BASE}/dev/viewer.html?model=/assets/characters/knight.glb&anims=/assets/anims/knight.glb&clip=${clip}&t=${t}&light=${light}&view=${view}&y=${y}&zoom=${zoom}${more.map(q => '&' + q).join('')}`, { waitUntil: 'commit', timeout: 120000 }); await p.waitForFunction('window.__ready === true', null, { timeout: 120000 });
    pics[i] = await p.screenshot(); await p.context().close();
  }
}));
await b.close(); const n = pics.length, C = Math.min(+cols, n), R = Math.ceil(n / C); await sharp({ create: { width: C * W, height: R * H, channels: 3, background: '#000' } }).composite(pics.map((input, i) => ({ input, left: (i % C) * W, top: Math.floor(i / C) * H }))).png().toFile(out); console.log(out, n, 'pictures, errors:', bad);
