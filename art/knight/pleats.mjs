// How deep are the folds of the cape once the game has simulated it?  node art/knight/pleats.mjs in.glb "idle=.5; walk_f@.6; run_f@.6"
// Prints per clip, for five heights: fold depth (valley to crest, mm; median of all folds) and the number of folds, first of the modelled shape, then of the drawn cloth.
import { launch, BASE, ensureServer } from '../../tools/lib/browser.mjs';
const [glb, list = 'idle=.5'] = process.argv.slice(2); await ensureServer(); const b = await launch(), page = await (await b.newContext({ viewport: { width: 320, height: 240 } })).newPage();
await page.route('**/characters/knight.glb*', r => r.fulfill({ path: glb, contentType: 'model/gltf-binary' })); await page.goto(`${BASE}/dev/characters.html?id=knight&ui=0&manual=1`, { waitUntil: 'commit', timeout: 300000 }); await page.waitForFunction('window.__ready === true', null, { timeout: 300000 });
const shots = list.split(';').map(s => s.trim()).filter(Boolean).map(s => { const hold = s.includes('='), [clip, t] = s.split(/[=@]/); return { clip, t: +t || 0, hold, name: s }; });
const got = await page.evaluate(async shots => {
  const st = window.__stage, c = st.chars[0], out = []; let mesh = null; c.root.traverse(o => { if (o.isMesh && /cape/i.test(o.name) && o.geometry.attributes.position.count > 600) mesh = o; });
  for (const s of shots) { c.root.position.set(0, 0, 0); c.root.rotation.y = 0; c.reset(); if (s.hold) { st.scrub(s.clip, s.t); st.step(90); } else { st.play(s.clip, { fade: 0 }); st.step(Math.round(s.t * 60)); } st.render(); out.push({ name: s.name, p: Array.from(mesh.geometry.attributes.position.array), uv: mesh.geometry.attributes.uv ? Array.from(mesh.geometry.attributes.uv.array) : null }); }
  return out;
}, shots);
for (const g of got) {
  const n = g.p.length / 3, us = []; for (let i = 0; i < n; i++) { if (i && Math.abs(g.uv[i * 2 + 1] - g.uv[1]) > 1e-4) break; us.push(g.uv[i * 2]); } const C = us.length, R = n / C, row = f => { const r = Math.round(f * (R - 1)); return Array.from({ length: C }, (_, c) => { const i = (r * C + c) * 3; return [g.p[i], g.p[i + 2]]; }); };
  const L = [.15, .3, .5, .7, .95].map(f => { const q = row(f), k = Math.round(C / 7), d = q.map(([x, z], i) => { let sx = 0, sz = 0, w = 0; for (let j = -k; j <= k; j++) { const a = q[Math.min(C - 1, Math.max(0, i + j))]; sx += a[0]; sz += a[1]; w++; } const a = q[Math.max(0, i - 2)], b = q[Math.min(C - 1, i + 2)], tx = b[0] - a[0], tz = b[1] - a[1], l = Math.hypot(tx, tz) || 1; return ((x - sx / w) * tz - (z - sz / w) * tx) / l * 1000; });
    const e = []; for (let i = 1; i < C - 1; i++) if ((d[i] - d[i - 1]) * (d[i + 1] - d[i]) <= 0) e.push(d[i]); const s = []; for (let i = 1; i < e.length; i++) if (Math.abs(e[i] - e[i - 1]) > 4) s.push(Math.abs(e[i] - e[i - 1])); s.sort((a, b) => a - b); return `${Math.round(f * 100)}%: ${s.length ? s[s.length >> 1].toFixed(0) : 0} mm x${(s.length / 2).toFixed(1)}`; });
  console.log(g.name.padEnd(12), `${C}x${R}`, L.join('   '));
}
await b.close();
