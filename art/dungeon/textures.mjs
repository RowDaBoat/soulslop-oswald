// Grades the CC0 scans into one family of cold, dirty stone and writes WebP sets into cache/tex.
//   node art/dungeon/textures.mjs [set...]      sources: cache/src/tex/<id>_{Diffuse,nor_gl,arm}.jpg (see fetch.mjs)
import sharp from 'sharp'; import fs from 'node:fs'; import path from 'node:path'; import { fileURLToPath } from 'node:url';
const HERE = path.dirname(fileURLToPath(import.meta.url)), SRC = process.env.TEX_SRC || path.join(HERE, 'cache/src/tex'), OUT = path.join(HERE, 'cache/tex'); fs.mkdirSync(OUT, { recursive: true });
const S = JSON.parse(fs.readFileSync(path.join(HERE, 'materials.json'), 'utf8')).sets;
const lin = new Float32Array(256).map((_, i) => { const c = i / 255; return c <= .04045 ? c / 12.92 : ((c + .055) / 1.055) ** 2.4; });
const enc = c => { c = Math.min(1, Math.max(0, c)); return 255 * (c <= .0031308 ? c * 12.92 : 1.055 * c ** (1 / 2.4) - .055) + .5; };
const find = (id, m) => ['jpg', 'png'].map(e => path.join(SRC, `${id}_${m}.${e}`)).find(f => fs.existsSync(f));
async function raw(f, n) { const { data } = await sharp(f).resize(n, n, { kernel: 'lanczos3' }).removeAlpha().toColourspace('srgb').raw().toBuffer({ resolveWithObject: true }); return data; }
async function one(name, s) {
  const n = s.size || 2048, N = n * n;
  if (s.id) {
    const a = await raw(find(s.id, 'Diffuse'), n), arm = await raw(find(s.id, 'arm'), n); let m = 0; for (let i = 0; i < N; i++) m += .2126 * lin[a[i * 3]] + .7152 * lin[a[i * 3 + 1]] + .0722 * lin[a[i * 3 + 2]]; m /= N;
    const o = Buffer.alloc(N * 3), t = s.mean, L = .2126 * t[0] + .7152 * t[1] + .0722 * t[2], g = s.gamma ?? 1, sat = s.sat ?? 1, ao = s.ao ?? .5; let hi = 0;
    for (let i = 0; i < N; i++) {
      const r = lin[a[i * 3]], gg = lin[a[i * 3 + 1]], b = lin[a[i * 3 + 2]], y = Math.max(1e-4, .2126 * r + .7152 * gg + .0722 * b); let k = (y / m) ** g; if (s.knee) k = k > s.knee ? s.knee + (k - s.knee) * .35 : k; k *= 1 - ao * (1 - arm[i * 3] / 255);
      const f = (c, q) => q * k * (1 + sat * (c / y - 1)); o[i * 3] = enc(f(r, t[0])); o[i * 3 + 1] = enc(f(gg, t[1])); o[i * 3 + 2] = enc(f(b, t[2])); hi = Math.max(hi, k);
    }
    await sharp(o, { raw: { width: n, height: n, channels: 3 } }).webp({ quality: s.q ?? 86, smartSubsample: true, effort: 4 }).toFile(path.join(OUT, name + '_albedo.webp'));
    const ro = s.rough ?? [0, 1], me = s.metal ?? null, orm = Buffer.alloc(N * 3); for (let i = 0; i < N; i++) { orm[i * 3] = arm[i * 3]; orm[i * 3 + 1] = 255 * Math.min(1, Math.max(.03, ro[0] + ro[1] * arm[i * 3 + 1] / 255)); orm[i * 3 + 2] = me ? 255 * Math.min(1, Math.max(0, me[0] + me[1] * (arm[i * 3 + 1] / 255))) : 0; }
    await sharp(orm, { raw: { width: n, height: n, channels: 3 } }).webp({ quality: 82, smartSubsample: true, effort: 4 }).toFile(path.join(OUT, name + '_orm.webp'));
    await sharp(find(s.id, 'nor_gl')).resize(n, n).webp({ quality: s.nq ?? 88, smartSubsample: true, effort: 4 }).toFile(path.join(OUT, name + '_normal.webp'));
  }
  console.log(name, ['albedo', 'normal', 'orm'].map(m => { const f = path.join(OUT, `${name}_${m}.webp`); return fs.existsSync(f) ? `${m} ${(fs.statSync(f).size / 1024) | 0}k` : ''; }).join(' '));
}
// ---- props: many small CC0 scans in one picture (box = x, y, size in pixels, origin top left)
const CFG = JSON.parse(fs.readFileSync(path.join(HERE, 'materials.json'), 'utf8')), ROOT = path.join(HERE, 'cache/src');
const vnoise = (n, cells, seed) => { let r = seed; const rnd = () => (r = (r * 16807) % 2147483647) / 2147483647, g = Float32Array.from({ length: cells * cells }, rnd), o = new Float32Array(n * n), sm = t => t * t * (3 - 2 * t); for (let y = 0; y < n; y++) for (let x = 0; x < n; x++) { const u = x / n * cells, v = y / n * cells, i = u | 0, j = v | 0, a = sm(u - i), b = sm(v - j), q = (p, k) => g[(k % cells) * cells + p % cells]; o[y * n + x] = (q(i, j) * (1 - a) + q(i + 1, j) * a) * (1 - b) + (q(i, j + 1) * (1 - a) + q(i + 1, j + 1) * a) * b; } return o; };
async function glbMaps(f) { const { NodeIO } = await import('@gltf-transform/core'), { ALL_EXTENSIONS } = await import('@gltf-transform/extensions'); const d = await new NodeIO().registerExtensions(ALL_EXTENSIONS).read(f), m = d.getRoot().listMaterials()[0]; return { diff: Buffer.from(m.getBaseColorTexture().getImage()), nor: Buffer.from(m.getNormalTexture().getImage()), arm: Buffer.from(m.getMetallicRoughnessTexture().getImage()) }; }
async function atlas(name, A) {
  const [W, H] = A.size, al = [], no = [], or = [];
  for (const [k, s] of Object.entries(A.tiles)) {
    const [x, y, n] = s.box, N = n * n; let m; if (s.glb) m = await glbMaps(path.join(ROOT, s.glb)); else { const g = e => ['jpg', 'png'].map(q => path.join(ROOT, `${s.src}_${e}_${s.res}.${q}`)).find(f => fs.existsSync(f)); m = { diff: g('diff'), nor: g('nor_gl'), arm: g('arm') ?? g('rough') }; }
    const a = await raw(m.diff, n), q = await raw(m.arm, n), t = s.mean, sat = s.sat ?? .6, gm = s.gamma ?? 1, ro = s.rough ?? [.1, .9]; let mean = 0; for (let i = 0; i < N; i++) mean += .2126 * lin[a[i * 3]] + .7152 * lin[a[i * 3 + 1]] + .0722 * lin[a[i * 3 + 2]]; mean /= N;
    const n1 = vnoise(n, 7, 11), n2 = vnoise(n, 23, 5), n3 = vnoise(n, 90, 3), o = Buffer.alloc(N * 3), p = Buffer.alloc(N * 3);
    for (let i = 0; i < N; i++) {
      const r = lin[a[i * 3]], g = lin[a[i * 3 + 1]], b = lin[a[i * 3 + 2]], L = Math.max(1e-4, .2126 * r + .7152 * g + .0722 * b), ao = s.split ? 1 : q[i * 3] / 255, rough = q[i * 3 + 1] / 255; let v = Math.min(3, (L / mean) ** gm) * (1 - (s.ao ?? .5) * (1 - ao)); const st = s.stain ? s.stain * Math.min(1, Math.max(0, (n1[i] * .5 + n2[i] * .32 + n3[i] * .18 - .40) * 3.2)) : 0;
      const f = (c, w, d) => { let e = w * v * (1 + sat * (c / L - 1)); return enc(e * (1 - st) + e * st * d); }; o[i * 3] = f(r, t[0], .62); o[i * 3 + 1] = f(g, t[1], .48); o[i * 3 + 2] = f(b, t[2], .36);
      p[i * 3] = 255 * ao; p[i * 3 + 1] = 255 * Math.min(1, Math.max(.05, ro[0] + ro[1] * rough + st * .15)); p[i * 3 + 2] = s.metal === 0 || s.split ? 0 : q[i * 3 + 2];
    }
    const R = { raw: { width: n, height: n, channels: 3 } }, png = b => sharp(b, R).png({ compressionLevel: 1 }).toBuffer(); al.push({ input: await png(o), left: x, top: y }); or.push({ input: await png(p), left: x, top: y }); no.push({ input: await sharp(m.nor).resize(n, n).removeAlpha().png({ compressionLevel: 1 }).toBuffer(), left: x, top: y }); void k;
  }
  const mk = (bg, L, map, q) => sharp({ create: { width: W, height: H, channels: 3, background: bg } }).composite(L).webp({ quality: q, smartSubsample: true, effort: 4 }).toFile(path.join(OUT, `${name}_${map}.webp`));
  await mk({ r: 40, g: 36, b: 32 }, al, 'albedo', 86); await mk({ r: 128, g: 128, b: 255 }, no, 'normal', 88); await mk({ r: 255, g: 200, b: 0 }, or, 'orm', 82); console.log('atlas', name, ['albedo', 'normal', 'orm'].map(m => (fs.statSync(path.join(OUT, `${name}_${m}.webp`)).size / 1024 | 0) + 'k').join(' '));
}
const names = process.argv.slice(2), want = k => !names.length || names.includes(k);
for (const [k, s] of Object.entries(S)) if (want(k) && s.id) await one(k, s);      // sets without an id are painted
for (const [k, s] of Object.entries(CFG.atlases)) if (want(k)) await atlas(k, s);
if (['vault', 'cloth', 'coal', 'plaster'].some(want)) await (await import('./painted.mjs')).default({ OUT, raw, find, lin, enc, want, sets: S });
