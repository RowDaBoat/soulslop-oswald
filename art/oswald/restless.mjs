#!/usr/bin/env node
/**
 * Does the cloth hang still when he stands still? The runtime's own check ("comes to rest") looks at one situation, this one at many:
 * a random clip or walk of 1.2 to 3.8 s, 3.2 s of standing, then 1.2 s in which every point of every cloth is watched at 60 fps, with the usual wind.
 * A jump = a point changes its step from one frame to the next by more than 6 mm at human scale (12 mm on Oswald). Wind and breathing stay far below that.
 *
 *   node art/oswald/restless.mjs [--who oswald|knight] [--glb FILE] [--solver FILE.ts] [--seeds 5,77,123] [--n 60] [--list]
 *
 * --glb     measures a model that is not in place yet
 * --solver  tries another src/characters/cloth.ts without touching the game: only the browser of this test gets it
 * --list    names every situation with a jump: which clip came before, which point, how often
 * About 30 s for three seeds of 60 situations, one browser with one page per seed. Two runs with the same model and solver give the same numbers.
 */
import fs from 'node:fs'; import { ensureServer, launch, open } from '../../tools/lib/browser.mjs';
const A = process.argv.slice(2), opt = (n, d) => { const i = A.indexOf('--' + n); return i < 0 ? d : A[i + 1]; }, who = opt('who', 'oswald'), glb = opt('glb'), solver = opt('solver'), seeds = opt('seeds', '5,77,123').split(',').map(Number), N = Number(opt('n', 60));
await ensureServer(); let code = null;
if (solver) { // compiled like the dev server does it, with the addresses it uses for the imports
  const { transformWithOxc } = await import('vite'), served = await (await fetch('http://localhost:5173/src/characters/cloth.ts')).text(), head = l => /^import .* from /.test(l), r = await transformWithOxc(fs.readFileSync(solver, 'utf8'), new URL('../../src/characters/cloth.ts', import.meta.url).pathname, { sourcemap: false });
  code = [...served.split('\n').filter(head), ...r.code.split('\n').filter(l => !head(l))].join('\n');
}
/** runs inside the page of the checks, next to their helpers (make, frame, rng, names) */
const watch = seed => `	async restless() {
      const c = await make('${who}', true), S = c.scale, L = names(c).filter(n => n !== 'death'), r = rng(${seed}), pieces = c.attachments, h = 1 / 60, rows = [];
      for (let j = 0; j < ${N}; j++) {
        const clip = L[Math.floor(r() * L.length)], walk = r() < .4, vx = (r() - .5) * 2 * S, vz = (r() - .3) * 2 * S, turn = (r() - .5) * 3, long = 1.2 + r() * 2.6, run = (secs, f) => { for (let i = 0; i < secs * 60; i++) { f?.(i, 0); c.update(frame(h)); f?.(i, 1); } };
        c.animator.toLocomotion(.2); if (!walk) c.animator.play(clip, { restart: true, fade: .15 });
        run(long, (i, after) => { if (!walk || after) return; c.root.rotation.y += turn * h; const a = Math.sin(c.root.rotation.y), b = Math.cos(c.root.rotation.y); c.root.position.x += (vz * a - vx * b) * h; c.root.position.z += (vz * b + vx * a) * h; c.animator.setLocomotion(vx, vz); });
        c.animator.setLocomotion(0, 0); c.animator.toLocomotion(.35); run(3.2);
        const last = pieces.map(p => p.p.slice()), was = pieces.map(p => new Float64Array(p.p.length)), top = pieces.map(p => ({ name: p.mesh.name, cols: p.cols, most: 0, at: 0, jumps: 0 }));
        run(1.2, (i, after) => { if (after) pieces.forEach((p, k) => { const t = top[k]; for (let q = 0; q < p.p.length; q++) { const d = p.p[q] - last[k][q], w = i > 1 ? Math.abs(d - was[k][q]) : 0; if (w > t.most) { t.most = w; t.at = q / 3 | 0; } if (w > .006 * S) t.jumps++; was[k][q] = d; last[k][q] = p.p[q]; } }); });
        rows.push({ what: walk ? 'walk' : clip, long, top });
      }
      window.__restless = { S, rows }; return [];
    },
`;
const b = await launch(), all = await Promise.all(seeds.map(async seed => {
  const x = await b.newContext({ viewport: { width: 640, height: 480 } });
  if (glb) await x.route(`**/characters/${who}.glb*`, r => r.fulfill({ path: glb, contentType: 'model/gltf-binary' }));
  if (code) await x.route('**/src/characters/cloth.ts*', r => r.fulfill({ contentType: 'text/javascript', body: code }));
  await x.route('**/dev/characters.checks.ts*', async r => { const a = await r.fetch(), t = await a.text(); if (!t.includes('\tasync cloth() {')) throw new Error('dev/characters.checks.ts has changed: cloth() not found'); await r.fulfill({ response: a, body: t.replace('\tasync cloth() {', m => watch(seed) + m) }); });
  const p = await open({ newContext: async () => x, newPage: () => x.newPage() }, '/dev/characters.html?check=1&id=knight&ui=0&only=restless', { width: 640, height: 480, timeout: 900000 }), q = await p.evaluate('window.__restless'); if (!q) throw new Error('no result: ' + JSON.stringify(p.errors)); return { seed, ...q };
})); await b.close();
const mm = v => (v * 1000).toFixed(1).padStart(6), S = all[0].S, total = all.reduce((s, a) => s + a.rows.length, 0);
console.log(`${who}, ${total} situations (seeds ${seeds.join(', ')}), jumps of more than ${(6 * S).toFixed(0)} mm while he stands`);
for (const k of all[0].rows[0].top.keys()) { const t = all.flatMap(a => a.rows.map(r => r.top[k])), bad = t.filter(q => q.jumps); console.log(`${t[0].name.padEnd(14)} in ${String(bad.length).padStart(3)} situations, ${String(t.reduce((s, q) => s + q.jumps, 0)).padStart(6)} jumps, the largest ${mm(Math.max(...t.map(q => q.most)))} mm   (${all.map(a => a.rows.filter(r => r.top[k].jumps).length).join(' / ')} per seed)`); }
if (A.includes('--list')) for (const a of all) a.rows.forEach((r, i) => { for (const t of r.top) if (t.jumps) console.log(`  seed ${a.seed}, ${String(i).padStart(2)}: after ${r.long.toFixed(2)} s of ${r.what.padEnd(11)} ${t.name} column ${t.at % t.cols} row ${Math.floor(t.at / t.cols)}, ${mm(t.most)} mm, ${t.jumps} times`); });
