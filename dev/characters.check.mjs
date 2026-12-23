// Runs the automated checks of the character runtime in a real browser: node dev/characters.check.mjs [events,feet,bare,...]
// Without a list everything runs, on two pages at once.
import { BASE, ensureServer, launch, open } from '../tools/lib/browser.mjs';
const jobs = process.argv[2] ? [process.argv[2]] : ['continuity', 'cloth,layers,belt', 'turns,lookat,helpers,calm', 'events,cliptime,hitstop,blows', 'bindpose,haste,legs,spin,rootmotion,feet,pushed', 'retro,weapon,iron,asking,repeat']; await ensureServer(); const b = await launch(); const t = Date.now(); let bad = 0, n = 0, errors = 0;
const tell = x => { n++; if (!x.ok) bad++; console.log(`${x.ok ? 'ok  ' : 'FAIL'} ${x.name}\n     ${x.info}`); };
const run = async only => {
  const p = await open(b, '/dev/characters.html?check=1&id=knight&ui=0&only=' + only, { width: 900, height: 700, timeout: 600000 }), r = (await p.evaluate('window.__checks')) ?? []; if (!r.length) bad++;
  r.forEach(tell); if (only.split(',').includes('speed')) tell(await garbage(p)); errors += p.errors.length; await p.context().close();
};
/** Everything both characters allocate per frame, also what is collected at once, and what is still there afterwards */
async function garbage(p) {
  const N = 2500, s = await p.context().newCDPSession(p), used = async () => { await s.send('HeapProfiler.collectGarbage'); return (await s.send('Runtime.getHeapUsage')).usedSize; };
  await s.send('HeapProfiler.enable'); await p.evaluate('window.__fight(4000, false)'); const before = await used();
  await s.send('HeapProfiler.startSampling', { samplingInterval: 512, includeObjectsCollectedByMajorGC: true, includeObjectsCollectedByMinorGC: true }); await p.evaluate(`window.__fight(${N}, false)`); const { profile } = await s.send('HeapProfiler.stopSampling');
  const kept = (await used() - before) / N, by = new Map(); let all = 0; (function walk(x) { all += x.selfSize; by.set(x.callFrame.functionName, (by.get(x.callFrame.functionName) ?? 0) + x.selfSize); x.children.forEach(walk); })(profile.head);
  return { name: 'garbage of both characters', ok: all / N < 10240 && kept < 64, // 4 to 8 KB, depending on what the engine inlines in this run
     info: `${(all / N / 1024).toFixed(1)} KB per frame, all of it numbers in passing (mostly ${[...by].sort((a, b) => b[1] - a[1]).slice(0, 3).map(([k, v]) => `${k} ${(v / N / 1024).toFixed(1)}`).join(', ')}). ${kept.toFixed(0)} bytes per frame stay` };
}
/** Weapons, flask and cloth are optional: with a model that has none of them everything has to go on, with the agreed weapon sizes */
async function bare(id) {
  const p = await b.newPage({ viewport: { width: 480, height: 480 } }), says = []; p.on('pageerror', e => says.push(String(e))); p.on('console', m => { if (m.type() === 'error') says.push(m.text()); }); let cut = 0;
  await p.route(`**/assets/characters/${id}.glb*`, async r => {
    const a = await (await r.fetch()).body(), n = a.readUInt32LE(12), j = JSON.parse(a.subarray(20, 20 + n).toString()), off = new Set(j.nodes.flatMap((x, k) => /^(Sword|Shield|Mace|Flask|Cloth)/.test(x.name ?? '') ? [k] : [])); cut = off.size;
    for (const x of [...j.nodes, ...j.scenes]) for (const k of ['children', 'nodes']) if (x[k]) { x[k] = x[k].filter(c => !off.has(c)); if (!x[k].length) delete x[k]; }
    let t = Buffer.from(JSON.stringify(j)); t = Buffer.concat([t, Buffer.alloc(-t.length & 3, 32)]); const head = Buffer.from(a.subarray(0, 20)); head.writeUInt32LE(a.length - n + t.length, 8); head.writeUInt32LE(t.length, 12); await r.fulfill({ body: Buffer.concat([head, t, a.subarray(20 + n)]), contentType: 'model/gltf-binary' });
  });
  let r = null; try {
    await p.goto(`${BASE}/dev/characters.html?id=${id}&ui=0&manual=1&seq=1`); await p.waitForFunction('window.__ready === true', null, { timeout: 60000 });
    r = await p.evaluate(() => { const S = window.__stage, c = S.chars[0], w = { base: new S.THREE.Vector3(), tip: new S.THREE.Vector3() }, seen = new Set(); let bad = 0, low = 9, high = 0; for (let i = 0; i < 1500; i++) { S.step(1); for (const v of c.rig.mp) if (!Number.isFinite(v)) bad++; const l = c.weapon(w).base.distanceTo(w.tip) / c.scale; low = Math.min(low, l); high = Math.max(high, l); seen.add(c.animator.clip ?? 'gaits'); } c.showFlask(true); c.showFlask(false); return { bad, low, high, cloths: c.attachments.length, seen: seen.size }; });
  } catch (e) { says.push(String(e).slice(0, 300)); }
  const want = id === 'knight' ? .82 : 1.05; tell({ name: `goes on without weapons, flask and cloth, ${id}`, ok: !!r && cut > 3 && !r.bad && !r.cloths && Math.abs(r.low - want) < 1e-3 && Math.abs(r.high - want) < 1e-3 && !says.length, info: r ? `${cut} nodes taken out of the model. 25 s of the scripted sequence, ${r.seen} clips: weapon ${r.low.toFixed(3)} to ${r.high.toFixed(3)} m long (agreed ${want}), ${r.cloths} cloths, ${r.bad} bad numbers${says.length ? '. ' + says[0] : ''}` : says.join(' | ') }); await p.close();
}
const ask = process.argv[2]?.split(',') ?? null; if (ask?.includes('bare')) { jobs[0] = ask.filter(k => k !== 'bare').join(','); if (!jobs[0]) jobs.length = 0; }
await Promise.all([0, 1].map(async () => { while (jobs.length) await run(jobs.shift()); })); if (!ask || ask.includes('bare')) await Promise.all(['knight', 'oswald'].map(bare)); if (!ask) await run('retry,speed'); // alone: they measure time
console.log(`${n - bad} of ${n} passed in ${((Date.now() - t) / 1000).toFixed(1)} s, page errors: ${errors}`); await b.close(); process.exit(bad || !n || errors ? 1 : 0);
