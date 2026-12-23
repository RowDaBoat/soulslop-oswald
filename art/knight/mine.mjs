// Shows a knight that is not delivered yet in any tool of the project that opens the game:   KNIGHT_GLB=/abs/file.glb node --import ./art/knight/mine.mjs tools/qa/film.mjs --out DIR --scenes lockmove
// Every page of the shared browser helper then gets this file instead of public/assets/characters/knight.glb, and the retro pictures of art/knight/retro instead of the published ones. Nothing in public/ changes
import { chromium } from 'playwright-core'; import { existsSync } from 'node:fs';
const glb = process.env.KNIGHT_GLB; if (!glb || !existsSync(glb)) throw new Error('KNIGHT_GLB is not a file: ' + glb);
const launch = chromium.launch.bind(chromium);
chromium.launch = async (...a) => {
  const b = await launch(...a), context = b.newContext.bind(b);
  b.newContext = async o => {
    const c = await context(o); await c.route('**/characters/knight.glb*', r => r.fulfill({ path: glb, contentType: 'model/gltf-binary' }));
    await c.route('**/assets/retro/*.png*', r => { const f = new URL('./retro/' + r.request().url().split('/').pop().split('?')[0], import.meta.url).pathname; return existsSync(f) ? r.fulfill({ path: f, contentType: 'image/png' }) : r.continue(); }); return c;
  }; return b;
};
