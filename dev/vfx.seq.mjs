// Contact sheets of effects: one picture with many moments, because an effect can only be judged as a sequence.
//   node dev/vfx.seq.mjs --fx parry --t 0.15,0.17,0.2,0.3,0.5 [--style souls,retro] [--size 640x360] [--cols 4] [--cam x,y,z,tx,ty,tz] [--fov 45] [--warm 2] [--out dir] [--url "extra=1"] [--par 2]
//   several effects at once:  --jobs '[{"fx":"parry","t":"0.15,0.2"}, ...]'   --range 0.1:1.0:0.05 instead of --t.  Jobs with the same look, size and url share one page.
import fs from 'node:fs'; import os from 'node:os'; import path from 'node:path'; import sharp from 'sharp';
import { ensureServer, launch, open } from '../tools/lib/browser.mjs';
const a = {}; for (let i = 2; i < process.argv.length; i += 2) a[process.argv[i].slice(2)] = process.argv[i + 1];
const jobs = []; for (const j of a.jobs ? JSON.parse(a.jobs) : [{}]) for (const style of (j.style ?? a.style ?? 'souls').split(',')) for (const fx of (j.fx ?? a.fx).split(',')) jobs.push({ size: '640x360', ...a, ...j, style, fx });
const out = a.out ?? path.join(os.tmpdir(), 'vfx', 'seq'); fs.mkdirSync(out, { recursive: true });
const times = j => { if (j.range) { const [s, e, d] = j.range.split(':').map(Number), r = []; for (let t = s; t <= e + 1e-6; t += d) r.push(+t.toFixed(4)); return r; } return String(j.t ?? '0.1,0.2,0.3,0.5,0.8,1.2').split(',').map(Number); };
// split into at most `par` pages, long lists of the same kind are shared out
const par = Number(a.par ?? 2), groups = new Map(); for (const j of jobs) { const k = [j.style, j.size, j.url ?? ''].join('|'); if (!groups.has(k)) groups.set(k, []); groups.get(k).push(j); }
let lists = [...groups.values()]; while (lists.length < par) { lists.sort((x, y) => y.length - x.length); if (lists[0].length < 2) break; const l = lists.shift(), h = Math.ceil(l.length / 2); lists.push(l.slice(0, h), l.slice(h)); }
await ensureServer(); const b = await launch(); let next = 0, bad = 0;
/** a page whose GPU process died answers nothing: give up instead of waiting for ever */
const within = (ms, p) => { let h; return Promise.race([p, new Promise((_, no) => { h = setTimeout(() => no(new Error('no answer for ' + ms / 1000 + ' s')), ms); })]).finally(() => clearTimeout(h)); };
await Promise.all(Array.from({ length: Math.min(par, lists.length) }, async () => {
  while (next < lists.length) {
    const L = lists[next++], j0 = L[0], [w, h] = j0.size.split('x').map(Number), url = `/dev/vfx.html?manual=1&hud=0&fx=${j0.fx}&style=${j0.style}${j0.url ? '&' + j0.url : ''}`; let p = null;
    for (let k = 0; k < 6 && !p; k++) { p = await open(b, url, { width: w, height: h, timeout: 150000, quiet: true, wait: 'window.__ready === true || document.title === "failed"' }); if (await p.evaluate(() => !!window.__vfx)) break; console.log('page did not start:', p.errors.slice(0, 2).join(' | ').slice(0, 400)); await p.context().close(); p = null; await new Promise(r => setTimeout(r, 12000)); } // another author is saving a file
    if (!p) { bad++; continue; }
    for (const j of L) try {
      const T = times(j), t0 = Date.now(), cols = Number(j.cols ?? Math.min(4, T.length)), rows = Math.ceil(T.length / cols), name = `${j.name ?? j.fx}_${j.style}.png`, shots = [];
      await within(90000, p.evaluate(([fx, cam, fov, warm]) => { window.__vfx.go(fx, cam?.split(',').map(Number), fov ? Number(fov) : undefined); if (warm) window.__vfx.seek(0, warm); }, [j.fx, j.cam, j.fov, Number(j.warm ?? 0)]));
      for (const t of T) { await within(90000, p.evaluate(t => window.__vfx.seek(t), t)); const png = await within(60000, p.screenshot()); shots.push(await sharp(png).composite([{ input: Buffer.from(`<svg width="90" height="18"><rect width="58" height="16" fill="#000" fill-opacity=".55"/><text x="4" y="12" font-family="Menlo" font-size="11" fill="#fff">${t.toFixed(3)}</text></svg>`), left: 0, top: 0 }]).png().toBuffer()); }
      await sharp({ create: { width: cols * w, height: rows * h, channels: 3, background: '#000' } }).composite(shots.map((input, i) => ({ input, left: (i % cols) * w, top: Math.floor(i / cols) * h }))).png().toFile(path.join(out, name)); console.log(`${path.join(out, name)} ${cols * w}x${rows * h} ${((Date.now() - t0) / 1000).toFixed(1)}s`);
    } catch (e) { bad++; console.log(j.fx, 'failed', String(e).slice(0, 300)); }
    const errs = [...new Set(p.errors)]; for (const e of errs.slice(0, 8)) console.log('  ', e.slice(0, 900)); bad += errs.length ? 1 : 0; await within(15000, p.context().close()).catch(() => {});
  }
}));
await within(15000, b.close()).catch(() => {}); process.exit(bad ? 1 : 0);
