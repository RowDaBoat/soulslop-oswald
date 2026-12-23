// Puts the baked textures into the GLB that Blender exported and checks the result. Called by bake.py:  node pack.mjs raw.glb manifest.json out.glb
import { NodeIO } from '@gltf-transform/core';
import { ALL_EXTENSIONS, KHRMaterialsEmissiveStrength } from '@gltf-transform/extensions';
import { dedup, prune } from '@gltf-transform/functions';
import sharp from 'sharp'; import fs from 'node:fs'; import path from 'node:path';
const [raw, manifest, out] = process.argv.slice(2); const man = JSON.parse(fs.readFileSync(manifest, 'utf8'));
const io = new NodeIO().registerExtensions(ALL_EXTENSIONS); const doc = await io.read(raw), root = doc.getRoot(); sharp.concurrency(4);
const Q = { base: { quality: 90, smartSubsample: true, alphaQuality: 90 }, normal: { quality: 93, smartSubsample: true }, orm: { quality: 90, smartSubsample: true }, emit: { quality: 88, smartSubsample: true } };
const cache = new Map(), sizes = [];
    // lossy WebP stores red (x) at half the resolution of green (y), fine relief needs better than that
const tex = (file, slot) => { if (!cache.has(file)) cache.set(file, (async () => { const im = sharp(file, { limitInputPixels: false }), m = await im.metadata(); const fine = man.mode === 'final' && slot === 'normal' && m.width <= 2048 ? { nearLossless: true, quality: 40 } : Q[slot], b = await im.webp({ effort: man.mode === 'final' ? 4 : 1, ...fine }).toBuffer(); sizes.push([path.basename(file), m.width, b.length]); return doc.createTexture(path.basename(file, '.png')).setMimeType('image/webp').setImage(b).setURI(path.basename(file, '.png') + '.webp'); })()); return cache.get(file); };
const strength = doc.createExtension(KHRMaterialsEmissiveStrength);
for (const m of root.listMaterials()) {
  const d = man.materials[m.getName()]; if (!d) { console.log('WARNING material without textures:', m.getName()); continue; }
  const f = d.files; m.setBaseColorFactor([1, 1, 1, 1]).setMetallicFactor(1).setRoughnessFactor(1).setDoubleSided(!!d.double).setExtras(d.extras || {});
  const [b, n, o, e] = await Promise.all([f.base && tex(f.base, 'base'), f.normal && tex(f.normal, 'normal'), f.orm && tex(f.orm, 'orm'), f.emit && tex(f.emit, 'emit')]);
  if (b) m.setBaseColorTexture(b); if (n) m.setNormalTexture(n); if (o) m.setMetallicRoughnessTexture(o).setOcclusionTexture(o);
  if (e) { m.setEmissiveTexture(e).setEmissiveFactor([1, 1, 1]).setExtension('KHR_materials_emissive_strength', strength.createEmissiveStrength().setEmissiveStrength(d.emissive ?? 1)); }
  if (d.alpha) { m.setAlphaMode(d.alphaMode || 'MASK'); if (m.getAlphaMode() === 'MASK') m.setAlphaCutoff(.5); }
}
await doc.transform(dedup(), prune({ keepLeaves: true, keepExtras: true, keepAttributes: true, keepSolidTextures: true }));
fs.mkdirSync(path.dirname(out), { recursive: true }); const tmp = out + '.tmp.glb'; await io.write(tmp, doc); fs.renameSync(tmp, out);
// ---- report and contract checks
let tris = 0; const rows = []; const names = new Set(root.listNodes().map(n => n.getName()));
for (const n of root.listNodes()) { const m = n.getMesh(); if (!m) continue; let t = 0; for (const p of m.listPrimitives()) t += (p.getIndices()?.getCount() ?? p.getAttribute('POSITION').getCount()) / 3; tris += t; rows.push(`  ${n.getName().padEnd(24)} ${String(t).padStart(7)} tris  ${n.getSkin() ? 'skinned ' : 'child of ' + (n.getParentNode()?.getName() ?? '-')}  [${m.listPrimitives().map(p => p.getMaterial()?.getName() + ':' + p.listSemantics().join('/')).join('  ')}]`); }
console.log(`${out}  ${(fs.statSync(out).size / 1e6).toFixed(1)} MB, ${tris} triangles, ${root.listMaterials().length} materials`); console.log(rows.join('\n'));
console.log('  textures ' + sizes.map(([n, w, b]) => `${n} ${w}px ${(b / 1e6).toFixed(2)}MB`).join(', '));
const need = ['root', 'pelvis', 'head', 'weapon_r', 'weapon_l', 'shield_l', 'pauldron_l', 'couter_l', 'poleyn_l', 'tasset_f_l', 'tasset_b_l', ...(man.id === 'knight' ? ['Sword', 'Sword_base', 'Sword_tip', 'Shield', 'Flask'] : man.id === 'oswald' ? ['Mace', 'Mace_base', 'Mace_tip'] : [])], miss = need.filter(n => !names.has(n));
const limit = { knight: 70000, oswald: 110000 }[man.id]; if (limit && tris > limit) console.log(`  OVER BUDGET: ${tris} of ${limit} triangles`); for (const [n, w] of sizes) if (w > (man.id === 'oswald' && /^plate_/.test(n) ? 4096 : 2048)) console.log(`  OVER BUDGET: ${n} is ${w} px`);
for (const n of root.listNodes()) if (/^Cloth_/.test(n.getName()) && n.getMesh()) for (const p of n.getMesh().listPrimitives()) { const u = p.getAttribute('TEXCOORD_0'), v = u.getMinNormalized([]).concat(u.getMaxNormalized([])); if (v.some((x, i) => Math.abs(x - (i > 1)) > .002)) console.log(`  WRONG UV: ${n.getName()} covers ${v.map(x => x.toFixed(2))} instead of 0..1`); if (!n.getExtras().cols) console.log(`  MISSING cols/rows: ${n.getName()}`); }
if (miss.length) console.log('  MISSING contract nodes: ' + miss.join(', ')); if (!root.listSkins().length) console.log('  MISSING skin');
