// The knight in the real game, whole frames:   node art/knight/game.mjs OUT_FOLDER [glb=/abs/file.glb]      writes game_souls_1.jpg (standing in front of Oswald), game_souls_2.jpg (heavy attack), game_retro.jpg
import { ensureServer, launch, open } from '../../tools/lib/browser.mjs'; import { IN_PAGE, ev } from '../../tools/qa/page.mjs'; import { existsSync } from 'node:fs';
const [out, ...opt] = process.argv.slice(2), o = Object.fromEntries(opt.map(x => x.split('='))); await ensureServer(); const b = await launch(), nc = b.newContext.bind(b); let bad = 0;
if (o.glb) b.newContext = async a => { const c = await nc(a); await c.route('**/characters/knight.glb*', r => r.fulfill({ path: o.glb, contentType: 'model/gltf-binary' })); await c.route('**/assets/retro/*.png*', r => { const f = new URL('./retro/' + r.request().url().split('/').pop().split('?')[0], import.meta.url).pathname; return existsSync(f) ? r.fulfill({ path: f, contentType: 'image/png' }) : r.continue(); }); return c; };
try {
  for (const [style, name, at, attack] of [['souls', 'game_souls_1', [3, -9, 3, -5], 0], ['souls', 'game_souls_2', [-6, 1, -2.2, 1], .62], ['retro', 'game_retro', [3, -9, 3, -5], 0]]) {
    const p = await open(b, `/?dev=1&manual=1&skip=1&passive=1&style=${style}`, { width: 1600, height: 900, quiet: true, timeout: 120000 }); await p.evaluate(IN_PAGE);
    await ev(p, ({ at: [px, pz, bx, bz], attack }) => { QA.reset({ px, pz, bx, bz, frozen: true, look: Math.atan2(bx - px, bz - pz) }); if (attack) { QA.lockOn(); QA.G.press('heavy'); QA.run(attack - .2); } else QA.run(1); QA.drawing(true); for (let i = 0; i < 12; i++) QA.G.step(1, attack ? undefined : 0); }, { at, attack });
    await p.waitForTimeout(250); await p.screenshot({ path: `${out}/${name}.jpg`, type: 'jpeg', quality: 92 }); bad += p.errors.length; for (const e of p.errors.slice(0, 3)) console.log('  ', e); await p.context().close();
  }
} finally { await b.close(); } console.log(out, '3 frames of the game, errors:', bad);
