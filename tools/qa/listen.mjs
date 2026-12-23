// Listens to the real mix for minutes, in real time, and reports what no ear should have to find: broken numbers (NaN), hiss, clicks, gaps, and processing time or voices that pile up.
//   node tools/qa/listen.mjs [--minutes 4] [--bots good,novice] [--styles souls,retro]
// Every bot plays in every look, fight after fight, all at the same time. A bot that has won or lost begins again.
import { ensureServer, launch, open } from '../lib/browser.mjs';
const a = {}; for (let i = 2; i < process.argv.length; i += 2) a[process.argv[i].slice(2)] = process.argv[i + 1];
const minutes = Number(a.minutes ?? 4), bots = (a.bots ?? 'good,novice').split(','), styles = (a.styles ?? 'souls,retro').split(',');
await ensureServer(); const b = await launch(); let bad = 0;
const PROBE = `registerProcessor('probe', class extends AudioWorkletProcessor {
  constructor() { super(); this.z(); this.p = 0; } z() { this.n = this.nan = this.peak = this.e = this.h = 0; }
  process(i) { const c = i[0][0]; if (!c) return true; for (let k = 0; k < c.length; k++) { const v = c[k]; if (!Number.isFinite(v)) { this.nan++; continue; } const d = v - this.p; this.p = v; this.e += v * v; this.h += d * d; const m = Math.abs(v); if (m > this.peak) this.peak = m; }
    this.n += c.length; if (this.n >= sampleRate / 4) { this.port.postMessage([currentTime, Math.sqrt(this.e / this.n), this.h / (this.e + 1e-12), this.peak, this.nan]); this.z(); } return true; } });`;
await Promise.all(styles.flatMap(s => bots.map(async (bot, k) => {
  const name = `${s} ${bot}`, p = await open(b, `/?dev=1&skip=1&bot=${bot}&seed=${7 + k}&style=${s}`, { width: 640, height: 360, quiet: true, timeout: 120000 });
  await p.mouse.click(300, 200); await p.waitForFunction(() => __game.g.w.audio.director, null, { timeout: 60000 });
  await p.evaluate(async src => { const A = __game.g.w.audio, c = A.engine.ctx; await c.audioWorklet.addModule(URL.createObjectURL(new Blob([src], { type: 'text/javascript' }))); const n = new AudioWorkletNode(c, 'probe'); window.HEARD = []; n.port.onmessage = e => HEARD.push(e.data); A.engine.out.connect(n);
    window.T0 = [c.currentTime, performance.now()]; }, PROBE);
  const rows = []; let last = [0, 0];
  for (let t = 0; t < minutes * 6; t++) {
    await p.waitForTimeout(10000);
    const r = await p.evaluate(() => { const A = __game.g.w.audio, c = A.engine.ctx, H = window.HEARD; window.HEARD = []; const st = c.playbackStats ?? c.playoutStats;
      return { H, flow: __game.g.w.flow, voices: A.engine.active, audio: c.currentTime - T0[0], wall: (performance.now() - T0[1]) / 1000, under: st ? (st.underrunDuration ?? st.fallbackFramesDuration) : null, state: c.state }; });
    const max = i => r.H.reduce((m, x) => Math.max(m, x[i]), 0), nan = r.H.reduce((m, x) => m + x[4], 0), hiss = r.H.filter(x => x[1] > .02 && x[2] > .35).length;
    const lag = (r.wall - r.audio) - last[0]; last = [r.wall - r.audio]; if (nan || hiss > 2) bad++;
    rows.push(`${name.padEnd(13)} ${String((t + 1) * 10).padStart(4)} s ${r.flow.padEnd(12)} voices ${String(r.voices).padStart(3)}  rms max ${max(1).toFixed(3)}  peak ${max(3).toFixed(2)}  hiss ${hiss}/${r.H.length} (${max(2).toFixed(2)})  NaN ${nan}  lost ${lag.toFixed(2)} s  underrun ${r.under?.toFixed?.(2)}  ${r.state}`); console.log(rows.at(-1));
    if (r.flow === 'retry_prompt') await p.mouse.click(300, 200), await p.keyboard.press('Space'), await p.keyboard.press('Enter');
  }
  if (p.errors.length) { bad++; console.log(name, p.errors.slice(0, 3)); }
})));
await b.close(); console.log(bad ? `${bad} bad stretches` : 'nothing but music'); process.exit(bad ? 1 : 0);
