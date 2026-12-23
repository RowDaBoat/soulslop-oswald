// The finished build, as a player gets it: built into a temporary folder, served from the root of a server and from a folder below it, started in a fresh browser profile and played until the
// fight stands. Every missing file, every console message, every request outside of its own folder and a start that hangs is a failure.
//   node tools/qa/dist.mjs [--build 0 --site DIR] [--shots DIR]
import { execFileSync } from 'node:child_process'; import http from 'node:http'; import fs from 'node:fs'; import os from 'node:os'; import path from 'node:path'; import { fileURLToPath } from 'node:url';
import { launch } from '../lib/browser.mjs';

const a = {}; for (let i = 2; i < process.argv.length; i += 2) a[process.argv[i].slice(2)] = process.argv[i + 1];
const ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '../..'), SITE = a.site ?? fs.mkdtempSync(path.join(os.tmpdir(), 'oswald-site-')), GAME = path.join(SITE, 'some', 'folder');
const TYPES = { '.html': 'text/html', '.js': 'text/javascript', '.css': 'text/css', '.json': 'application/json', '.webp': 'image/webp', '.png': 'image/png', '.woff2': 'font/woff2', '.glb': 'model/gltf-binary', '.wasm': 'application/wasm', '.m4a': 'audio/mp4', '.ogg': 'audio/ogg', '.mp3': 'audio/mpeg' };
const t0 = Date.now(), sec = () => ((Date.now() - t0) / 1000).toFixed(0) + ' s'; let bad = 0;
if (a.build !== '0') { execFileSync('npx', ['vite', 'build', '--outDir', GAME, '--emptyOutDir', '--logLevel', 'warn'], { cwd: ROOT, stdio: 'inherit' }); console.log('built after ' + sec()); }

const serve = root => new Promise(ok => { const s = http.createServer((q, r) => { s.files ??= new Map(); let u = decodeURIComponent(new URL(q.url, 'http://x').pathname); if (u.endsWith('/')) u += 'index.html'; const f = path.join(root, path.normalize(u));
  fs.stat(f, (e, st) => { if (e || !st.isFile()) { r.writeHead(404); r.end('not here'); return; } r.writeHead(200, { 'content-type': TYPES[path.extname(f)] ?? 'application/octet-stream', 'content-length': st.size }); if (q.method === 'HEAD') { r.end(); return; } s.files.set(u, (s.files.get(u) ?? 0) + 1); s.bytes = (s.bytes ?? 0) + st.size; fs.createReadStream(f).pipe(r); }); }); s.listen(0, '127.0.0.1', () => ok(s)); });
const [atRoot, below] = [await serve(GAME), await serve(SITE)], url = s => `http://127.0.0.1:${s.address().port}/`; const b = await launch();
try {
  await Promise.all([['root of a server', url(atRoot), atRoot], ['folder below it', url(below) + 'some/folder/', below]].map(async ([name, u, s]) => {
    const c = await b.newContext({ viewport: { width: 1280, height: 720 } }), p = await c.newPage(), wrong = [];
    p.on('response', r => { if (r.status() >= 400) wrong.push(`${r.status()} ${r.url()}`); }); p.on('requestfailed', r => wrong.push('failed ' + r.url())); p.on('request', r => { if (/^http/.test(r.url()) && !r.url().startsWith(u)) wrong.push('outside of its folder ' + r.url()); });
    p.on('console', m => { if (/error|warning/.test(m.type())) wrong.push(`${m.type()}: ${m.text().slice(0, 200)}`); }); p.on('pageerror', e => wrong.push('exception: ' + String(e).slice(0, 200)));
    const t = Date.now(); await p.goto(u); const up = await p.waitForFunction(() => window.__ready === true, null, { timeout: 90000 }).then(() => true, () => false), title = (Date.now() - t) / 1000; if (!up) wrong.push('the title never came');
    if (a.shots) { fs.mkdirSync(a.shots, { recursive: true }); await p.screenshot({ path: path.join(a.shots, `dist_${name.split(' ')[0]}_title.jpg`), type: 'jpeg', quality: 90 }); }
    let bar = false; if (up) { await p.waitForTimeout(600); await p.keyboard.press('Enter'); bar = await p.waitForFunction(() => [...document.querySelectorAll('body *')].some(e => /^oswald, gilded dark knight$/i.test(e.textContent.trim()) && !e.children.length && e.checkVisibility({ opacityProperty: true })), null, { timeout: 40000, polling: 250 }).then(() => true, () => false); if (!bar) wrong.push('the fight never began');
      await p.waitForTimeout(1500); if (a.shots) await p.screenshot({ path: path.join(a.shots, `dist_${name.split(' ')[0]}_fight.jpg`), type: 'jpeg', quality: 90 }); if (await p.evaluate(() => '__game' in window)) wrong.push('the test handle is open without ?dev=1'); }
    const mb = (s.bytes ?? 0) / 1048576, twice = [...(s.files ?? [])].filter(([, n]) => n > 1).map(([f]) => f); if (mb > 120) wrong.push('more than 120 MB'); if (twice.length) wrong.push('fetched more than once: ' + twice.slice(0, 5).join(' ')); if (wrong.length) bad++;
    console.log(`${wrong.length ? 'FAIL' : 'pass'}  ${name}: title after ${title.toFixed(1)} s, ${s.files?.size ?? 0} files, ${mb.toFixed(1)} MB${bar ? ', fight begins' : ''}`); for (const w of [...new Set(wrong)].slice(0, 12)) console.log('        ' + w); if (new Set(wrong).size > 12) console.log(`        ... ${new Set(wrong).size} in all`);
    await c.close(); }));
} finally { await b.close(); atRoot.close(); below.close(); if (!a.site) fs.rmSync(SITE, { recursive: true, force: true }); }
console.log(sec()); process.exit(bad ? 1 : 0);
