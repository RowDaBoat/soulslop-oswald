// Shared by the play tests. Every test file runs alone (`node tools/tests/player.mjs`) or side by side through run.mjs.
//   GAME_URL=http://127.0.0.1:5191 node tools/tests/player.mjs      another server
//   PREPARE=/abs/path/x.mjs node tools/tests/boss.mjs               x.mjs exports prepare(page): changes the page before the checks, for trying clips or numbers
// A check whose name ends in "(clip)" can only be repaired in the animation it names, everything else is a matter of the rules.
// The game runs with ?manual=1: nothing moves unless the test says so, and everything is repeatable (seeded).
import { ensureServer, launch, open, BASE } from '../lib/browser.mjs';

const TITLE = 'Oswald, Gilded Dark Knight';

/** a browser with patience: on a busy machine a page may need longer than the usual 30 seconds to load */
export async function browser() {
  const b = await launch(), make = b.newContext.bind(b);
  b.newContext = async o => { const c = await make(o); c.setDefaultNavigationTimeout(90000); return c; }; return b;
}

export async function start(name, { query = '', width = 640, height = 360, manual = true, skip = true } = {}) {
  const t0 = Date.now(); await ensureServer(); const chrome = await browser();
  const page = await open(chrome, `/?dev=1&seed=1${skip ? '&skip=1' : ''}${manual ? '&manual=1' : ''}${query}`, { width, height, timeout: 90000 });
  // several projects on this machine use port 5173: never test the wrong game
  if (await page.title() !== TITLE) { console.log(`FAIL ${name}: ${BASE} serves "${await page.title()}", not our game`); process.exit(1); }
  if (!await page.evaluate(() => !!window.__game)) { console.log(`FAIL ${name}: the game did not start`); process.exit(1); }
  if (process.env.PREPARE) await (await import(process.env.PREPARE)).prepare(page);
  await page.evaluate(helpers);
  return new Suite(name, chrome, page, t0);
}

/** runs in the page */
function helpers() {
  const G = window.__game, deg = Math.PI / 180;
  window.T = {
    /** a clean fight in a known position. passive: Oswald only walks. frozen: he does not even think */
    fresh({ seed = 1, passive = true, player = [0, -4, 0], boss = [0, 6, 180], hold = false, hp } = {}) {
      G.bot(null); G.input(null); G.set({ immortal: false, passive }); G.g.flow.fightNow(); G.seed(seed); G.g.boss.pause(1); G.teleport({ player, boss }); G.bossFrozen(hold);
      if (hp) G.set({ hp }); G.view(player[2] ?? 0); G.sim(2); G.clearLog(); return G.state();
    },
    wrap: a => { a = (a + Math.PI) % (2 * Math.PI); return a <= 0 ? a + Math.PI : a - Math.PI; },
    deg,
    /** run n frames and collect f(state) */
    trace(n, f, each) { const o = []; for (let i = 0; i < n; i++) { each?.(i); o.push(f(G.sim(1), i)); } return o; },
    log: k => G.log.filter(e => e.k === k),
  };
}

class Suite {
  constructor(name, browser, page, t0) { this.name = name; this.browser = browser; this.page = page; this.t0 = t0; this.pass = 0; this.bad = []; }
  /** evaluate in the page. G = __game, T = helpers are in reach */
  run(fn, arg) { return this.page.evaluate(`(${wrap(typeof fn === "string" ? fn : fn.toString())})(${JSON.stringify(arg) ?? 'undefined'})`); }
  ok(label, cond, info = '') { if (cond) this.pass++; else this.bad.push(label); console.log(`  ${cond ? 'ok  ' : 'FAIL'} ${label}${info !== '' ? `   ${typeof info === 'string' ? info : JSON.stringify(info)}` : ''}`); return !!cond; }
  near(label, got, want, tol) { return this.ok(label, typeof got === 'number' && Math.abs(got - want) <= tol, `${fmt(got)} (want ${fmt(want)} +-${fmt(tol)})`); }
  section(s) { console.log(` ${s}`); }
  async end() {
    this.ok('no errors in the console', this.page.errors.length === 0, this.page.errors.slice(0, 3).join(' | '));
    const s = ((Date.now() - this.t0) / 1000).toFixed(1);
    console.log(this.bad.length ? `FAIL ${this.name}: ${this.bad.length} of ${this.pass + this.bad.length} checks failed in ${s} s: ${this.bad.join('; ')}` : `PASS ${this.name}: ${this.pass} checks in ${s} s`);
    // a graceful close of a WebGPU Chrome can take half a minute: leaving ends our own browser at once
    process.exit(this.bad.length ? 1 : 0);
  }
}
const wrap = fn => `(arg) => { const G = window.__game, T = window.T; return (${fn})(arg); }`;
export const fmt = x => typeof x === 'number' ? String(Math.round(x * 1000) / 1000) : String(x);
