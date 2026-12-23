// Retro textures for a finished GLB, whoever baked it:   node art/smith/retro.mjs public/assets/characters/knight.glb [--only name,name] [--size 256]
// Unpacks base colour, ORM and normal map of every material and lets retro.py paint public/assets/retro/<material>.png from them. Hand-made ones in art/*/retro/<material>.png win.
import { NodeIO } from '@gltf-transform/core'; import { ALL_EXTENSIONS } from '@gltf-transform/extensions'; import { MeshoptDecoder } from 'meshoptimizer'; import sharp from 'sharp';
import { execFileSync } from 'node:child_process'; import fs from 'node:fs'; import os from 'node:os'; import path from 'node:path'; import { fileURLToPath } from 'node:url'; import { writeList } from './retro_room.mjs';
const HERE = path.dirname(fileURLToPath(import.meta.url)), ROOT = path.join(HERE, '../..'), OUT = path.join(ROOT, 'public/assets/retro'), a = process.argv.slice(2), opt = k => a.includes(k) ? a[a.indexOf(k) + 1] : undefined, only = opt('--only')?.split(',');
const PY = process.env.BLENDER_PYTHON || '/Applications/Blender.app/Contents/Resources/5.1/python/bin/python3.13', tmp = fs.mkdtempSync(path.join(os.tmpdir(), 'retro-')); await MeshoptDecoder.ready;
const root = (await new NodeIO().registerExtensions(ALL_EXTENSIONS).registerDependencies({ 'meshopt.decoder': MeshoptDecoder }).read(a[0])).getRoot(), jobs = [], own = {};
for (const d of fs.readdirSync(path.join(ROOT, 'art'))) { const f = path.join(ROOT, 'art', d, 'retro'); if (fs.existsSync(f)) for (const n of fs.readdirSync(f)) if (n.endsWith('.png')) own[n.slice(0, -4)] = path.join(f, n); }
const KIND = [[/mail/i, 'mail'], [/cape|tabard|cloth|skirt|wool|cloak|hood/i, 'cloth'], [/leather|doublet|under/i, 'auto'], [/wood/i, 'wood'], [/glow|liquid|rune/i, 'glow'], [/glass/i, 'glass']];
for (const m of root.listMaterials()) {
  const name = m.getName(); if (only && !only.includes(name)) continue; if (own[name]) { fs.mkdirSync(OUT, { recursive: true }); fs.copyFileSync(own[name], path.join(OUT, name + '.png')); console.log('  retro', name + '.png', 'hand-made'); continue; }
  const T = { base: m.getBaseColorTexture(), orm: m.getMetallicRoughnessTexture(), normal: m.getNormalTexture() }; if (!T.base) { console.log('  skipped (no texture)', name); continue; }
  let kind = KIND.find(([r]) => r.test(name))?.[1] ?? 'auto'; const j = { name, kind, tile: kind === 'mail', alpha: m.getAlphaMode() === 'MASK' }, meta = await sharp(T.base.getImage()).metadata(); j.w = meta.width; j.h = meta.height;
  j.size = Math.min(Number(opt('--size')) || (j.w >= 2048 || /plate/.test(name) ? 256 : 128), j.w, 256);
  for (const [k, t] of Object.entries(T)) if (t) { j[k] = path.join(tmp, `${name}.${k}`); fs.writeFileSync(j[k], await sharp(t.getImage()).ensureAlpha().toColourspace('srgb').resize(j.w, j.h, { fit: 'fill' }).raw().toBuffer()); }
  // the surface normals of everything that wears this material, so that light from above can be painted in
  const uv = [], nr = []; for (const mesh of root.listMeshes()) for (const p of mesh.listPrimitives()) if (p.getMaterial() === m && p.getAttribute('TEXCOORD_0') && !j.tile) { const U = p.getAttribute('TEXCOORD_0'), N = p.getAttribute('NORMAL'), I = p.getIndices().getArray(), a = [0, 0], b = [0, 0, 0]; for (const i of I) { U.getElement(i, a); N.getElement(i, b); uv.push(a[0], a[1]); nr.push(b[0], b[1], b[2]); } }
  if (uv.length) { j.uv = path.join(tmp, name + '.uv'); j.nrm = path.join(tmp, name + '.nrm'); fs.writeFileSync(j.uv, Buffer.from(new Float32Array(uv).buffer)); fs.writeFileSync(j.nrm, Buffer.from(new Float32Array(nr).buffer)); }
  if (kind === 'cloth') { const s = await sharp(T.base.getImage()).removeAlpha().stats(); const [r, g] = s.channels.map(c => c.mean); j.kind = r > 1.8 * g ? 'cloth_red' : 'cloth_black'; } jobs.push(j);
}
if (jobs.length) { fs.writeFileSync(path.join(tmp, 'jobs.json'), JSON.stringify(jobs)); console.log(execFileSync(PY, [path.join(HERE, 'retro.py'), path.join(tmp, 'jobs.json')]).toString().trimEnd()); } if (a.includes('--keep')) console.log(tmp); else fs.rmSync(tmp, { recursive: true });
writeList();
