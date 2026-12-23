/**
 * Proves with measurements that the sound works, inside headless Chrome. Nothing is played: offline contexts, and a muted browser for the two live checks.
 *
 *   node art/audio/prove.mjs <out folder> [events] [swap] [live] [fight] [start] [--seconds=100] [--seed=7] [--skill=good] [--style=souls] [--name=fight]
 *
 *   events  one take per case of src/audio/lab/lab.ts, that is every event of events.ts, in both looks: is there a sound, when, how loud, how long
 *   swap    the look changes four times in the middle of music, loops and steps
 *   live    a real AudioContext after unlock(), recorded behind the limiter
 *   fight   the real game, a bot fights, the game's clock drives the offline context: exactly what a player hears. Once per look.
 *           Ends ten seconds after victory or defeat, or after --seconds
 *   start   the page as a player opens it and a real key. An ear in front of the loudspeaker: nothing before the key, sound after it, no complaints
 *
 * Writes <out>/events.json and wav files. art/audio/build/check.py reads and draws them.
 */
import fs from 'node:fs'; import path from 'node:path';
import { BASE, ensureServer, launch } from '../../tools/lib/browser.mjs';

const args = process.argv.slice(2), out = path.resolve(args.find(a => !a.startsWith('--')) ?? '.'), want = args.filter(a => !a.startsWith('--')).slice(1), opt = Object.fromEntries(args.filter(a => a.startsWith('--')).map(a => a.slice(2).split('=')));
const doit = k => !want.length || want.includes(k); fs.mkdirSync(out, { recursive: true });
const wav = (file, b64) => { const d = Buffer.from(b64, 'base64'), h = Buffer.alloc(44); h.write('RIFF', 0); h.writeUInt32LE(36 + d.length, 4); h.write('WAVEfmt ', 8); h.writeUInt32LE(16, 16); h.writeUInt16LE(1, 20); h.writeUInt16LE(2, 22); h.writeUInt32LE(48000, 24); h.writeUInt32LE(192000, 28); h.writeUInt16LE(4, 32); h.writeUInt16LE(16, 34); h.write('data', 36); h.writeUInt32LE(d.length, 40); fs.writeFileSync(path.join(out, file), Buffer.concat([h, d])); };

/** patient: the machine may be busy with other things */
async function open(url, ready = 240000) {
  const page = await (await browser.newContext({ viewport: { width: 320, height: 200 } })).newPage(); page.setDefaultTimeout(0); page.errors = [];
  page.on('console', m => { if (m.type() === 'error') { page.errors.push(m.text().slice(0, 400)); console.log('[error]', m.text().slice(0, 400)); } }); page.on('pageerror', e => { page.errors.push(String(e.stack || e).slice(0, 600)); console.log('[pageerror]', String(e.stack || e).slice(0, 600)); });
  await page.goto(BASE + url, { timeout: ready }); await page.waitForFunction('window.__ready === true', null, { timeout: ready }); return page;
}
await ensureServer(); const browser = await launch(); let bad = 0; const fail = m => { bad++; console.log('FAIL', m); };
try {
  if (doit('events') || doit('swap') || doit('live')) {
    const page = await open('/src/audio/lab/index.html');
    const m = await page.evaluate(() => window.lab.manifest()); console.log(`version ${m.version}, decoder shift souls ${(m.shift.souls * 1000).toFixed(2)} ms, retro ${(m.shift.retro * 1000).toFixed(2)} ms`);
    for (const [k, t] of Object.entries(m.tracks)) for (const s of ['souls', 'retro']) { const [d, r, c] = m.durations[`${k}.${s}`] ?? []; if (!d) fail(`track ${k}.${s} missing`); else if (t.loop && t.loop[1] + .1 > d) fail(`${k}.${s} loop end ${t.loop[1]} too close to the end ${d}`); else console.log(`  ${k}.${s} ${d.toFixed(2)} s ${r} Hz ${c} ch${t.loop ? ` loop ${t.loop.map(x => x.toFixed(2)).join('..')}` : ''}`); }
    if (doit('events')) {
      const a = await page.evaluate(() => window.lab.asleep()); console.log('before unlock:', a); if (a.errors || a.engine) fail('not silent before unlock');
      const list = await page.evaluate(() => window.lab.list()), names = await page.evaluate(() => window.lab.sounds()), heard = { souls: new Set(), retro: new Set() }, rows = [];
      for (const style of ['souls', 'retro']) for (const c of list) {
        const r = await page.evaluate(([e, n, s]) => window.lab.measure(e, n, s), [c.event, c.name, style]); for (const k of Object.keys(r.count)) heard[style].add(k); rows.push({ ...c, style, ...r });
        const what = `${style} ${c.event} / ${c.name}`; let note = '';
        if (r.peak > -1.3) note = 'above the ceiling'; else if (c.is === 'sound' && r.loud < -52) note = 'too quiet'; else if (c.is === 'sound' && r.onset > 120 && !/rise|death|gate/.test(c.event)) note = 'late'; else if (c.is === 'silence' && r.loud > -90) note = 'should be silent'; else if (!c.lead && c.is === 'sound' && r.before > -80) note = 'sound before the event';
        if (note) fail(`${what}: ${note}`); console.log(what.padEnd(46), `peak ${String(r.peak).padStart(6)}  loud ${String(r.loud).padStart(6)}  ${String(r.lufs).padStart(6)} LUFS  after ${String(r.onset).padStart(4)} ms  for ${String(r.length).padStart(5)} s  ${Object.entries(r.count).map(([k, n]) => n > 1 ? `${k}x${n}` : k).join(' ')}`);
      }
      for (const s of ['souls', 'retro']) { const never = names.filter(n => !heard[s].has(n)); console.log(`${s}: ${heard[s].size} of ${names.length} sounds heard. Never: ${never.join(' ') || 'none'}`); if (never.length) fail(`${s}: never heard ${never}`); }
      fs.writeFileSync(path.join(out, 'events.json'), JSON.stringify(rows));
    }
    if (doit('swap')) { const r = await page.evaluate(() => window.lab.swap()); wav('swap.wav', r.pcm); fs.writeFileSync(path.join(out, 'swap.json'), JSON.stringify(r.at)); console.log('swap.wav, changes at', r.at.join(' ')); }
    if (doit('live')) { const r = await page.evaluate(() => window.lab.live()); wav('live.wav', r.pcm); console.log('live.wav', r.state, r.seconds.toFixed(1), 's', r.count); if (r.state !== 'running') fail('the live context does not run'); }
    for (const e of page.errors) { bad++; void e; } await page.context().close();
  }
  if (doit('fight')) for (const style of opt.style ? [opt.style] : ['souls', 'retro']) {
    const page = await open(`/?dev=1&manual=1&seed=${opt.seed ?? 7}&style=${style}`, 600000);
    const r = await page.evaluate(async ([seconds, skill, seed]) => {
      const G = window.__game, w = G.world, s = w.audio, FPS = 60; let last = seconds; await s.bank.all('souls'); await s.bank.all('retro'); const ctx = new OfflineAudioContext(2, seconds * 48000, 48000); await s.build(ctx); G.clearLog(); const marks = [], f = { dt: 1 / FPS, realDt: 1 / FPS, time: 0, frame: 0 }; let n = 0, most = 0, sum = 0, began = false, busy = 0; const t0 = performance.now();
      w.events.on('flow', e => { marks.push([ctx.currentTime, e.state]); if (e.state === 'victory' || e.state === 'defeat') last = Math.min(last, ctx.currentTime + 10); }); w.events.on('boss:phase', e => marks.push([ctx.currentTime, 'phase ' + e.phase]));
      const said = []; for (const k of ['hit', 'boss:impact', 'boss:telegraph', 'boss:rise', 'gate', 'thud', 'boss:death', 'player:death', 'player:drink', 'circlet:shoot', 'circlet:burst', 'shockwave']) w.events.on(k, e => said.push([Math.round(ctx.currentTime * 1000) / 1000, k, e.outcome ?? e.attack ?? e.kind ?? e.phase ?? '', e.target ?? e.who ?? '']));
      const swings = [], play = s.engine.play.bind(s.engine); s.engine.play = (id, o) => { if (o?.meet !== undefined) swings.push([ctx.currentTime, id, o.meet]); return play(id, o); };
      const stop = () => { const t = Math.ceil((n + 1) / FPS * 48000 / 128) * 128 / 48000; if (t >= seconds) return; void ctx.suspend(t).then(() => {
        n++; if (!began && t > 3) { began = true; G.press('any'); G.bot(skill, seed); }
        if (ctx.currentTime < last) G.sim(1); w.camera.updateMatrixWorld(); const a = performance.now(); s.update(f); busy += performance.now() - a; const v = s.engine.active; most = Math.max(most, v); sum += v; stop(); void ctx.resume(); }); };
      stop(); const b = await ctx.startRendering(), len = Math.round(last * 48000), L = b.getChannelData(0).subarray(0, len), R = b.getChannelData(1).subarray(0, len), i = new Int16Array(L.length * 2); for (let k = 0; k < L.length; k++) { i[k * 2] = Math.max(-1, Math.min(1, L[k])) * 32767; i[k * 2 + 1] = Math.max(-1, Math.min(1, R[k])) * 32767; }
      const u = new Uint8Array(i.buffer); let o = ''; for (let k = 0; k < u.length; k += 32768) o += String.fromCharCode(...u.subarray(k, k + 32768));
      return { pcm: btoa(o), marks, said, swings, most, mean: sum / n, update: busy / n, count: s.engine.count, ms: performance.now() - t0, end: G.state().flow, bossHp: G.state().boss.hp, hp: G.state().player.hp };
    }, [+(opt.seconds ?? 100), opt.skill ?? 'good', +(opt.seed ?? 7)]);
    const name = `${opt.name ?? 'fight'}-${style}`; wav(`${name}.wav`, r.pcm); delete r.pcm; fs.writeFileSync(path.join(out, `${name}.json`), JSON.stringify(r)); console.log(`${name}.wav  voices at most ${r.most}, on average ${r.mean.toFixed(1)}, update ${r.update.toFixed(3)} ms, rendered in ${(r.ms / 1000).toFixed(0)} s, ends in '${r.end}'`, r.marks.map(m => `${m[1]}@${m[0].toFixed(1)}`).join('  '), '\n  ', Object.entries(r.count).sort((a, b) => b[1] - a[1]).map(([k, n]) => `${k} ${n}`).join(', '));
    // is a swing loudest when it lands? What the director aimed at, against what then happened
    const late = (id, event, who) => r.swings.filter(x => x[1] === id).map(x => { const h = r.said.find(y => y[1] === event && (!who || y[3] === who) && y[0] > x[0] && y[0] < x[0] + (who === 'boss' ? .3 : 1.2)); return h ? Math.round((x[0] + x[2] - h[0]) * 1000) : null; }).filter(x => x !== null).sort((a, b) => a - b);
    for (const [id, event, who] of [['mace_whoosh', 'hit', 'player'], ['mace_circle', 'hit', 'player'], ['sw_light', 'hit', 'boss'], ['sw_heavy', 'hit', 'boss']]) { const d = late(id, event, who); if (d.length) console.log(`   ${id}: ${d.length} swings that landed, loudest ${d[0]}..${d[d.length - 1]} ms (median ${d[d.length >> 1]}) from the blow`); }
    for (const e of page.errors) { bad++; void e; } await page.context().close();
  }
  if (doit('start')) {
    const page = await (await browser.newContext({ viewport: { width: 640, height: 360 } })).newPage(), said = []; page.setDefaultTimeout(0);
    page.on('console', m => { if (m.type() === 'error' || (m.type() === 'warning' && /audio/i.test(m.text()))) said.push(m.text().slice(0, 300)); }); page.on('pageerror', e => said.push(String(e.stack || e).slice(0, 400)));
    await page.addInitScript(() => {
      const ear = window.__ear = { made: [], tap: null }, AC = window.AudioContext, connect = AudioNode.prototype.connect;
      window.AudioContext = class extends AC { constructor(o) { super(o); ear.made.push(this); } };
      AudioNode.prototype.connect = function (to, ...r) { if (to instanceof AudioDestinationNode && this.context instanceof AC) { ear.tap = this.context.createAnalyser(); ear.tap.fftSize = 32768; connect.call(this, ear.tap); } return connect.call(this, to, ...r); };
    });
    const hear = () => page.evaluate(() => { const { made, tap } = window.__ear; let s = 0; if (tap) { const d = new Float32Array(tap.fftSize); tap.getFloatTimeDomainData(d); for (const x of d) s += x * x; s /= d.length; } return { contexts: made.length, state: made[0]?.state ?? 'none', level: Math.round(100 * Math.log10(s + 1e-12)) / 10 }; });
    await page.goto(BASE + '/', { timeout: 300000 }); await page.waitForFunction('window.__ready === true', null, { timeout: 300000 }); await page.waitForTimeout(2000); const before = await hear(), level = []; let now;
    await page.keyboard.press('Enter'); for (let i = 0; i < 20; i++) { await page.waitForTimeout(1000); now = await hear(); level.push(now.level); } await page.screenshot({ path: path.join(out, 'start.png') });
    console.log('start: before the key', before, ' after it', now.state, ' level every second', level.join(' '));
    if (before.contexts) fail('an AudioContext before the first key'); if (now.state !== 'running' || now.contexts !== 1) fail(`${now.contexts} contexts, ${now.state}`); if (Math.min(...level.slice(2)) < -60) fail('silence after the first key'); for (const e of said) fail(e); await page.context().close();
  }
} finally { await browser.close(); }
console.log(bad ? `${bad} problems` : 'all good'); process.exit(bad ? 1 : 0);
