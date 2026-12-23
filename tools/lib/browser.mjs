// Headless Chrome with the real GPU (WebGPU on Metal). Audio is muted and never opens the sound device: tests must not play through the user's speakers,
// and a browser that is killed leaves its open stream behind in macOS' sound service. REAL_AUDIO=1 opens it, still muted (tools/qa/listen.mjs).
import { chromium } from 'playwright-core';
import { execFileSync, spawn } from 'node:child_process';
import path from 'node:path'; import { fileURLToPath } from 'node:url'; import fs from 'node:fs'; import os from 'node:os';
const ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '../..');
export const BASE = process.env.GAME_URL || 'http://localhost:5173';

export async function ensureServer() {
  const up = () => fetch(BASE + '/index.html', { signal: AbortSignal.timeout(1500) }).then(r => r.ok, () => false);
  if (await up()) return;
  const p = spawn('npx', ['vite', '--port', '5173', '--strictPort'], { cwd: ROOT, detached: true, stdio: 'ignore' }); p.unref();
  for (let i = 0; i < 40; i++) { await new Promise(r => setTimeout(r, 250)); if (await up()) return; }
  throw new Error('dev server did not start');
}

/* One page of the game holds several gigabytes. Many tools at once would drive the machine into swapping and spoil every measurement, so all of them share a few places
 * and wait for a free one. A place is a file with the number of the process that holds it. BROWSER_SLOTS changes how many there are. Every new page also waits
 * (two minutes at most) until enough memory is free. */
const SLOTS = Number(process.env.BROWSER_SLOTS) || 5, SLOT_DIR = path.join(os.tmpdir(), 'oswald-browser-slots'), held = new Set();
const alive = pid => { try { process.kill(pid, 0); return true; } catch (e) { return e.code === 'EPERM'; } };
const free = f => { if (held.delete(f)) try { fs.unlinkSync(f); } catch {} };
process.on('exit', () => { for (const f of [...held]) free(f); });
for (const sig of ['SIGINT', 'SIGTERM', 'SIGHUP']) process.once(sig, () => process.exit(130));
async function place() {
  fs.mkdirSync(SLOT_DIR, { recursive: true }); const since = Date.now(); let told = false;
  for (;;) {
    for (let i = 0; i < SLOTS; i++) {
      const f = path.join(SLOT_DIR, String(i));
      try { fs.writeFileSync(f, String(process.pid), { flag: 'wx' }); held.add(f); return f; } catch { /* taken */ }
      try { const pid = Number(fs.readFileSync(f, 'utf8')); if (pid && !alive(pid)) fs.unlinkSync(f); } catch { /* just freed */ }
    }
    if (!told && Date.now() - since > 4000) { told = true; console.error('waiting for a free browser place ...'); }
    await new Promise(r => setTimeout(r, 300 + Math.random() * 400));
  }
}

const freeMemory = () => { try { return Number(/(\d+)%/.exec(execFileSync('memory_pressure', ['-Q'], { encoding: 'utf8' }))?.[1] ?? 100); } catch { return 100; } };   // per cent, macOS only
async function room() {
  for (let i = 0; i < 120 && freeMemory() < 24; i++) { if (i === 3) console.error('waiting for free memory ...'); await new Promise(r => setTimeout(r, 1000)); }
}

export async function launch() {
  const slot = await place(); await room(); const b = await start().catch(e => { free(slot); throw e; });
  b.on('disconnected', () => free(slot)); return b;
}
async function start() {
  return chromium.launch({ channel: 'chrome', headless: true, args: [
    '--enable-unsafe-webgpu', '--enable-gpu', '--use-angle=metal', '--ignore-gpu-blocklist', '--mute-audio', ...(process.env.REAL_AUDIO ? [] : ['--disable-audio-output']),
    '--autoplay-policy=no-user-gesture-required', '--disable-background-timer-throttling', '--disable-renderer-backgrounding', '--force-device-scale-factor=1'] });
}

/** opens a page and collects console errors in page.errors */
export async function open(browser, url, { width = 1280, height = 720, wait = 'window.__ready === true', timeout = 45000, quiet = false } = {}) {
  await room(); const ctx = await browser.newContext({ viewport: { width, height } }); const page = await ctx.newPage(); page.errors = [];
  page.on('console', m => { const t = m.type(); if (t === 'error' || (t === 'warning' && /webgpu|shader|TSL|THREE|validation/i.test(m.text()))) { page.errors.push(`[${t}] ${m.text().slice(0, 500)}`); } });
  page.on('pageerror', e => page.errors.push('[pageerror] ' + String(e.stack || e).slice(0, 700)));
  page.on('requestfailed', r => page.errors.push('[requestfailed] ' + r.url()));
  await page.goto(url.startsWith('http') ? url : BASE + url);
  if (wait) try { await page.waitForFunction(wait, null, { timeout }); } catch (e) { page.errors.push('[timeout] waiting for: ' + wait); }
  if (!quiet) for (const e of page.errors.slice(0, 12)) console.log(e);
  return page;
}
