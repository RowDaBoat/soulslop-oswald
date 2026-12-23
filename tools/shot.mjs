// Screenshot any page of the game with the real GPU.
//   node tools/shot.mjs --url "/dev/viewer.html?model=/assets/characters/knight.glb" --out a.png [--size 1280x720] [--wait "expr"] [--eval "js"] [--after 0.5]
//   node tools/shot.mjs --jobs jobs.json     jobs = [{url,out,size,wait,eval,after}, ...]   runs 3 at a time in one browser
// --eval runs in the page before the picture is taken (may be async), its result is printed. --after waits N seconds of real time.
import fs from 'node:fs'; import { ensureServer, launch, open } from './lib/browser.mjs';
const a = {}; for (let i = 2; i < process.argv.length; i += 2) a[process.argv[i].slice(2)] = process.argv[i + 1];
const jobs = a.jobs ? JSON.parse(fs.readFileSync(a.jobs, 'utf8')) : [a];
await ensureServer(); const b = await launch(); let next = 0, bad = 0;
await Promise.all(Array.from({ length: Math.min(3, jobs.length) }, async () => {
  while (next < jobs.length) {
    const j = jobs[next++]; const [width, height] = (j.size || '1280x720').split('x').map(Number); const t0 = Date.now();
    const p = await open(b, j.url, { width, height, wait: j.wait || undefined });
    if (j.eval) try { const r = await p.evaluate(j.eval); if (r !== undefined) console.log(j.out, 'eval ->', JSON.stringify(r)?.slice(0, 1500)); } catch (e) { console.log(j.out, 'eval failed', String(e).slice(0, 400)); bad++; }
    if (j.after) await p.waitForTimeout(Number(j.after) * 1000);
    if (j.out) await p.screenshot({ path: j.out });
    console.log(`${j.out} ${Date.now() - t0}ms errors:${p.errors.length}`); bad += p.errors.length ? 1 : 0; await p.context().close();
  }
}));
await b.close(); process.exit(bad ? 1 : 0);
