// Bakes fluid flipbooks for the souls look with the solver in dev/vfx.bake.ts.
//   node dev/vfx.bake.mjs fire_torch[,smoke_burst] [--draft] [--out dir]    writes <name>_a.webp (and _b, _m) plus a preview sheet in the temporary folder of this computer
import fs from 'node:fs'; import os from 'node:os'; import path from 'node:path'; import sharp from 'sharp';
import { ensureServer, launch, open } from '../tools/lib/browser.mjs';
const SCRATCH = path.join(os.tmpdir(), 'vfx', 'bake'), OUT = 'public/assets/vfx/souls';
const args = process.argv.slice(2), draft = args.includes('--draft'), names = args[0].split(','), oi = args.indexOf('--out'), outDir = oi > 0 ? args[oi + 1] : draft ? SCRATCH : OUT;
fs.mkdirSync(SCRATCH, { recursive: true }); fs.mkdirSync(outDir, { recursive: true });

/** indices in the solver's output: 0..3 light from +x -x +y -y, 4 front +z, 5 back -z, 6 alpha, 7 emission, 8 mean heat, 9..10 motion, 11 weight */
const FIRE = { atlases: [[[7, 1 / 26, 0, .5], [8, 1, 0, 1], [6, 1, 0, 1]]] };
const mv = s => [[9, s, .5, 1], [10, s, .5, 1], [11, 1, 0, 1]];
const SMOKE = { atlases: [[[0, 1, 0, 1], [1, 1, 0, 1], [6, 1, 0, 1]], [[2, 1, 0, 1], [3, 1, 0, 1], [4, 1, 0, 1]]] };

export const RECIPES = {
  // a wall torch: teardrop flame that tears into tongues, about 0.36 x 0.72 m in the frame
  fire_torch: { cols: 8, ...FIRE, r: { mode: 'fire', n: [112, 208, 112], out: [128, 256], frames: 64, warm: 80, sub: 4, dt: 1 / 30, loop: 14, buoyHeat: 3000, buoyDens: 0, confine: 17, turb: 1000, turbFreq: .05, cool: 2.85, coolPow: .4, densDecay: 2, drag: .4, expand: 16, iters: 44, sigma: .0,
    view: [12, 4, 100, 180], floor: false, seed: 3.1, a0: .05, a1: .6, a2: .5, source: `
    let c = q - vec3f(P.n.x * .5, 17.0, P.n.z * .5); let a = atan2(c.z, c.x); let nn = fbm(vec3f(cos(a) * 1.2, sin(a) * 1.2, P.t * 2.2 + P.seed)) + .7 * fbm(vec3f(q.xz * .08, P.t * 3.6));
    let R = P.n.x * .15; let d = length(c * vec3f(1.0, 1.7, 1.0)); let m = smoothstep(R, R * .45, d + nn * R * 1.25);
    s.x = max(s.x, m * (0.88 + .35 * nn)); v = mix(v, vec3f(v.x * .85 + 160.0 * fbm(vec3f(q.xz * .04, P.t * 2.0 + 9.0)), 90.0 + 200.0 * nn, v.z * .85), m * .3);` } },
  // a brazier: wide bed of coals, several tongues, about 1.1 x 1.1 m
  fire_brazier: { cols: 8, ...FIRE, r: { mode: 'fire', n: [176, 176, 176], out: [224, 224], frames: 64, warm: 70, sub: 4, dt: 1 / 30, loop: 14, buoyHeat: 2300, buoyDens: 0, confine: 17, turb: 1000, turbFreq: .045, cool: 4.3, coolPow: .4, densDecay: 2, drag: .4, expand: 14, iters: 44, sigma: .0,
    view: [8, 4, 168, 164], floor: false, seed: 8.7, a0: .05, a1: .6, a2: .5, source: `
    let c = q - vec3f(P.n.x * .5, 12.0, P.n.z * .5); let R = P.n.x * .25; let nn = fbm(vec3f(q.x * .04, q.z * .04, P.t * 1.5 + P.seed)) * 1.9 + .5 * fbm(vec3f(q.xz * .1, P.t * 4.0)); let rr = length(c.xz) / R;
    let m = smoothstep(1.0, .6, rr + nn * .4) * smoothstep(-.3, .22, nn + .12 - rr * .12) * smoothstep(11.0 - rr * 9.0, 2.0 - rr * 2.0, abs(c.y));
    s.x = max(s.x, m * (0.86 + .3 * nn)); v = mix(v, vec3f(v.x * .85, 110.0 + 190.0 * nn, v.z * .85), m * .3);` } },
  // a ball of dust thrown outwards that rolls up, thins out and is gone after 2.6 s. Light from six sides
  smoke_burst: { cols: 8, ...SMOKE, r: { mode: 'smoke', n: [176, 176, 176], out: [256, 256], frames: 64, warm: 0, sub: 3, dt: 1 / 24, loop: 0, buoyHeat: 420, buoyDens: 12, confine: 9, turb: 520, turbFreq: .035, cool: .9, coolPow: .5, densDecay: .85, drag: 1.5, expand: 0, iters: 40, sigma: .16, a3: .38,
    view: [4, 4, 172, 172], floor: false, seed: 5.3, source: `
    let c = q - P.n * vec3f(.5, .46, .5); let l = length(c); let dir = c / max(l, .5); let nn = fbm(dir * 2.1 + P.seed) + .5 * fbm(dir * 5.0 + 3.0); let R = P.n.x * .155;
    if (P.t < .085) { let m = smoothstep(R * 1.05, R * .6, l + nn * R * .8); s.y = max(s.y, m * (.75 + .9 * fbm(q * .07 + P.seed))); s.x = max(s.x, m * .55); v = mix(v, dir * (330.0 + 620.0 * nn) + vec3f(0.0, 60.0, 0.0), m * .8); }` } },
  // a thin curl of dark smoke that rises, coils and frays. 2.6 s
  smoke_wisp: { cols: 8, ...SMOKE, r: { mode: 'smoke', n: [128, 224, 128], out: [144, 252], frames: 64, warm: 0, sub: 3, dt: 1 / 24, loop: 0, buoyHeat: 900, buoyDens: 4, confine: 17, turb: 900, turbFreq: .05, cool: .62, coolPow: .6, densDecay: 1.05, drag: 1.0, expand: 0, iters: 40, sigma: .3, a3: .42,
    view: [6, 2, 122, 205], floor: false, seed: 2.2, source: `
    let c = q - vec3f(P.n.x * .5 + 9.0 * sin(P.t * 7.0), 20.0, P.n.z * .5 + 9.0 * cos(P.t * 5.3)); let l = length(c); let nn = fbm(q * .09 + vec3f(0.0, -P.t * 3.0, P.seed)); let k = smoothstep(.7, .1, P.t);
    let m = smoothstep(9.0, 3.0, l + nn * 8.0) * k; s.y = max(s.y, m * (.8 + .8 * nn)); s.x = max(s.x, m * .7); v = mix(v, vec3f(v.x + 120.0 * nn, 150.0, v.z), m * .3);` } },
  // golden magic goes off: a hot ball that opens like a flower, 1.2 s
  burst_magic: { cols: 8, ...FIRE, r: { mode: 'fire', n: [192, 192, 192], out: [256, 256], frames: 48, warm: 0, sub: 5, dt: 1 / 40, loop: 0, buoyHeat: 900, buoyDens: 0, confine: 24, turb: 1700, turbFreq: .05, cool: 1.35, coolPow: .6, densDecay: 2, drag: 2.3, expand: 7, iters: 48, sigma: .0,
    view: [4, 4, 188, 188], floor: false, seed: 6.6, a0: .05, a1: .6, a2: .55, a3: .42, source: `
    let c = q - P.n * vec3f(.5, .46, .5); let l = length(c); let dir = c / max(l, .5); let nn = fbm(dir * 3.1 + P.seed) + .6 * fbm(dir * 7.0 + 3.0); let R = P.n.x * .115;
    if (P.t < .06) { let m = smoothstep(R, R * .5, l + nn * R * .9); s.x = max(s.x, m * (1.05 + .4 * nn)); v = mix(v, dir * (700.0 + 6500.0 * pow(max(nn, 0.0), 1.25)), m * .85); }` } },
};

if (process.argv[1].endsWith('vfx.bake.mjs')) {
  await ensureServer(); const b = await launch();
  for (const name of names) {
    const R = RECIPES[name]; if (!R) throw new Error('no recipe ' + name); const r = structuredClone(R.r);
    if (draft) { const k = .66; r.n = r.n.map(x => Math.round(x * k / 4) * 4); r.view = r.view.map(x => x * k); }
    const p = await open(b, '/dev/vfx.bake.html', { timeout: 20000 }); const t0 = Date.now();
    const res = await p.evaluate(([r, c, a]) => window.__bake(r, c, a), [r, R.cols, R.atlases]);
    console.log(name, `${res.w}x${res.h}`, ((Date.now() - t0) / 1000).toFixed(1) + 's', p.errors.slice(0, 4).join('\n')); console.log('  stats [min max mean p99 p99.9]:', res.stats.map((s, i) => `${i}:${s.map(x => +x.toFixed(2)).join('/')}`).join('  '));
    if (p.errors.length) console.log(await p.evaluate(() => document.getElementById('log').textContent.slice(0, 1500)));
    for (let i = 0; i < res.out.length; i++) { const raw = Buffer.from(res.out[i], 'base64'), f = `${name}_${'abm'[i]}`; const im = sharp(raw, { raw: { width: res.w, height: res.h, channels: 3 } });
      if (draft) await im.png({ compressionLevel: 6 }).toFile(path.join(outDir, f + '.png')); else await im.webp({ quality: 90, smartSubsample: true, effort: 5 }).toFile(path.join(outDir, f + '.webp')); console.log('  wrote', path.join(outDir, f)); }
    await p.context().close();
  }
  await b.close();
}
