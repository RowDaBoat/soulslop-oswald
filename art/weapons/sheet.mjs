// Contact sheet from the engine: several poses and cameras per page load.
//   node art/weapons/sheet.mjs OUT.png COLS WxH "QUERY" shot [shot ...] [+ "QUERY" shot ...]
// QUERY = viewer parameters, e.g. "model=/art/weapons/export/test/knight.glb&anims=/assets/anims/knight.glb&clip=block&light=dungeon"
// &detail=0..1 in QUERY: strength of the engine's own metal detail map for this picture
// &lift=metres raises the model (arena light), &mine=1 with &stage=1 puts export/test/{knight,oswald}.glb (from attach.mjs) into the real room
// shot  = t:focus:dx,dy,dz:dist[:fov]   focus = bone or node name (weapon_r, shield_l, head, pelvis) or x,y,z   d = direction from the focus to the camera (z+ = the character's front)
import { createRequire } from 'node:module'; import { existsSync } from 'node:fs'; import path from 'node:path'; import { fileURLToPath } from 'node:url';
const ROOT = path.join(path.dirname(fileURLToPath(import.meta.url)), '../..'), sharp = createRequire(path.join(ROOT, 'package.json'))('sharp'); const { ensureServer, launch, BASE } = await import(path.join(ROOT, 'tools/lib/browser.mjs'));
// like tools/lib/browser.mjs open(), with patience for a machine under heavy load
async function open(browser, url, size) {
  const page = await (await browser.newContext({ viewport: size })).newPage(); page.errors = []; page.setDefaultTimeout(240000);
  page.on('console', m => { const t = m.type(); if (t === 'error' || (t === 'warning' && /webgpu|shader|TSL|THREE|validation/i.test(m.text()))) page.errors.push(`[${t}] ${m.text().slice(0, 300)}`); }); page.on('pageerror', e => page.errors.push('[pageerror] ' + String(e.stack || e).slice(0, 500)));
  await page.route('**/assets/retro/*.png', r => { const f = path.join(ROOT, 'art/weapons/retro', path.basename(new URL(r.request().url()).pathname)); return existsSync(f) ? r.fulfill({ path: f }) : r.continue(); });      // my retro textures before they are copied to public/
  if (/mine=1/.test(url)) await page.route(/assets\/characters\/(knight|oswald)\.glb/, r => { const f = path.join(ROOT, 'art/weapons/export/test', path.basename(new URL(r.request().url()).pathname)); return existsSync(f) ? r.fulfill({ path: f, contentType: 'model/gltf-binary' }) : r.continue(); });
  await page.goto(BASE + url, { waitUntil: 'commit' }); await page.waitForFunction('window.__ready === true', null, { polling: 250 }); return page;
}
const [out, cols, cell, ...rest] = process.argv.slice(2), [w, h] = cell.split('x').map(Number), jobs = []; for (const a of rest) if (a !== '+') a.includes('=') ? jobs.push({ q: a, shots: [] }) : jobs.at(-1).shots.push(a);
let k = 0; for (const j of jobs) j.shots = j.shots.map(s => { const [t, f, d, r, fov] = s.split(':'); return { i: k++, t: +t, f, d: d.split(',').map(Number), r: +r, fov: +(fov || 30), label: `${/clip=(\w+)/.exec(j.q)?.[1] ?? ''} ${t}` }; });
await ensureServer(); const b = await launch(), pics = []; let next = 0, bad = 0;
await Promise.all(Array.from({ length: Math.min(3, jobs.length) }, async () => { while (next < jobs.length) {
  const j = jobs[next++], p = await open(b, '/dev/viewer.html?' + j.q, { width: w, height: h }); const dt = /detail=([\d.]+)/.exec(j.q); if (dt) await p.evaluate(async v => { (await import('/src/render/materials/souls.ts')).look.detail.value = v; }, +dt[1]);
  const up = /lift=([\d.]+)/.exec(j.q); if (up) await p.evaluate(v => { __viewer.root.position.y = v; }, +up[1]);
  for (const s of j.shots) {
    await p.evaluate(async s => {
      const v = window.__viewer, T = v.THREE; for (const m of v.mixers) m.setTime(s.t); (v.w?.scene ?? v.root).updateMatrixWorld(true); const c = new T.Vector3(), a = s.f.split(',').map(Number);
      if (a.length === 3 && a.every(x => !isNaN(x))) c.fromArray(a); else { const o = v.root.getObjectByName(s.f) ?? v.w?.scene.getObjectByName(s.f); if (!o) throw new Error('no node ' + s.f); o.getWorldPosition(c); }
      v.cam.fov = s.fov; v.cam.near = .02; v.cam.updateProjectionMatrix(); v.cam.position.copy(new T.Vector3(...s.d).normalize().multiplyScalar(s.r).add(c)); v.cam.lookAt(c); v.cam.updateMatrixWorld(true); if (v.frames) await v.frames(10); else await new Promise(r => { let n = 0; const f = () => ++n > 10 ? r() : requestAnimationFrame(f); f(); });
    }, s); pics.push({ s, b: await p.screenshot() });
  }
  bad += p.errors.length; if (p.errors.length) console.log(j.q, p.errors.slice(0, 3)); await p.context().close();
} })); await b.close();
const rows = Math.ceil(k / cols), txt = t => Buffer.from(`<svg width="${w}" height="22"><text x="6" y="16" font-family="Menlo" font-size="13" fill="#9ab">${t}</text></svg>`);
await sharp({ create: { width: w * cols, height: h * rows, channels: 3, background: '#000' } }).composite(pics.flatMap(({ s, b }) => { const left = (s.i % cols) * w, top = Math.floor(s.i / cols) * h; return [{ input: b, left, top }, { input: txt(s.label), left, top }]; })).png().toFile(out); console.log(out, w * cols, h * rows, 'errors', bad);
