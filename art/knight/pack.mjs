// Puts the baked textures into the GLB that Blender exported and checks the result (from art/smith/pack.mjs).  node pack.mjs raw.glb manifest.json out.glb
import { NodeIO } from '@gltf-transform/core';
import { ALL_EXTENSIONS, KHRMaterialsEmissiveStrength } from '@gltf-transform/extensions';
import { dedup, prune } from '@gltf-transform/functions';
import sharp from 'sharp'; import fs from 'node:fs'; import path from 'node:path';
const [raw, manifest, out] = process.argv.slice(2); const man = JSON.parse(fs.readFileSync(manifest, 'utf8'));
const io = new NodeIO().registerExtensions(ALL_EXTENSIONS); const doc = await io.read(raw), root = doc.getRoot(); sharp.concurrency(4);
const Q = { base: { quality: 90, smartSubsample: true, alphaQuality: 90 }, normal: { quality: 93, smartSubsample: true }, orm: { quality: 90, smartSubsample: true }, emit: { quality: 88, smartSubsample: true } };
// lossy WebP keeps red (x of the normal) at half the resolution: rms error 11.5 of 255 on the plates, near-lossless 1.7. The weapons have texels to spare and stay lossy
const OWN = /^(plate|mail|cape|tabard|mantle|doublet)_/;
const cache = new Map(), sizes = [];
const tex = (file, slot) => { if (!cache.has(file)) cache.set(file, (async () => { const im = sharp(file, { limitInputPixels: false }), m = await im.metadata(); const b = await im.webp(man.mode === 'final' && slot === 'normal' && OWN.test(path.basename(file)) ? { effort: 3, nearLossless: true, quality: 40 } : { effort: man.mode === 'final' ? 5 : 1, ...Q[slot] }).toBuffer(); sizes.push([path.basename(file), m.width, b.length]); return doc.createTexture(path.basename(file, '.png')).setMimeType('image/webp').setImage(b).setURI(path.basename(file, '.png') + '.webp'); })()); return cache.get(file); };
const strength = doc.createExtension(KHRMaterialsEmissiveStrength);
for (const m of root.listMaterials()) {
  const d = man.materials[m.getName()]; if (!d) { console.log('WARNING material without textures:', m.getName()); continue; }
  const f = d.files; m.setBaseColorFactor([1, 1, 1, 1]).setMetallicFactor(1).setRoughnessFactor(1).setDoubleSided(!!d.double).setExtras(d.extras);
  const [b, n, o, e] = await Promise.all([f.base && tex(f.base, 'base'), f.normal && tex(f.normal, 'normal'), f.orm && tex(f.orm, 'orm'), f.emit && d.extras.glow && tex(f.emit, 'emit')]);
  if (b) m.setBaseColorTexture(b); if (n) m.setNormalTexture(n); if (o) m.setMetallicRoughnessTexture(o).setOcclusionTexture(o);
  // one sheet per cloth, never tiled: without clamping the opaque top row bleeds into the torn hem as a dotted line
  if (/_cloth_/.test(m.getName())) for (const i of [m.getBaseColorTextureInfo(), m.getNormalTextureInfo(), m.getMetallicRoughnessTextureInfo(), m.getOcclusionTextureInfo()]) i?.setWrapS(33071).setWrapT(33071);
  if (e) { m.setEmissiveTexture(e).setEmissiveFactor([1, 1, 1]).setExtension('KHR_materials_emissive_strength', strength.createEmissiveStrength().setEmissiveStrength(d.emissive)); }
  if (d.alpha) m.setAlphaMode(d.alphaMode || 'MASK'); if (d.alpha && m.getAlphaMode() === 'MASK') m.setAlphaCutoff(.5);
}
await doc.transform(dedup(), prune({ keepLeaves: true, keepExtras: true, keepAttributes: true }));
// The mantle lies ON the cape. The runtime builds the outline that pushes the cape outwards from every skinned mesh, except those under a node called Cloth_* (colliders.ts, SKIP), and simulates only meshes of that name.
// So the mantle hangs in a plain group Cloth_Mantle: without it the cape is pushed 3 to 4 cm away from the back, swallows the torn edge of the mantle and loses its pleats there
for (const n of root.listNodes()) if (n.getName() === 'Knight_mantle') { const up = n.getParentNode(), g = doc.createNode('Cloth_Mantle'); if (up) { up.removeChild(n); up.addChild(g); } else for (const s of root.listScenes()) if (s.listChildren().includes(n)) { s.removeChild(n); s.addChild(g); } g.addChild(n); }
fs.mkdirSync(path.dirname(out), { recursive: true }); const tmp = out + '.tmp.glb'; await io.write(tmp, doc); fs.renameSync(tmp, out);
// ---- report and contract checks
let tris = 0; const rows = []; const names = new Set(root.listNodes().map(n => n.getName()));
for (const n of root.listNodes()) { const m = n.getMesh(); if (!m) continue; let t = 0; for (const p of m.listPrimitives()) t += (p.getIndices()?.getCount() ?? p.getAttribute('POSITION').getCount()) / 3; tris += t; rows.push(`  ${n.getName().padEnd(24)} ${String(t).padStart(7)} tris  ${n.getSkin() ? 'skinned ' : 'child of ' + (n.getParentNode()?.getName() ?? '-')}  [${m.listPrimitives().map(p => p.getMaterial()?.getName() + ':' + p.listSemantics().join('/')).join('  ')}]`); }
console.log(`${out}  ${(fs.statSync(out).size / 1e6).toFixed(1)} MB, ${tris} triangles, ${root.listMaterials().length} materials`); console.log(rows.join('\n'));
console.log('  textures ' + sizes.map(([n, w, b]) => `${n} ${w}px ${(b / 1e6).toFixed(2)}MB`).join(', '));
const need = ['root', 'pelvis', 'head', 'weapon_r', 'weapon_l', 'shield_l', 'pauldron_l', 'couter_l', 'poleyn_l', 'tasset_f_l', 'tasset_b_l', ...(man.id === 'knight' ? ['Sword', 'Sword_base', 'Sword_tip', 'Shield', 'Flask'] : man.id === 'oswald' ? ['Mace', 'Mace_base', 'Mace_tip'] : [])], miss = need.filter(n => !names.has(n));
const limit = { knight: 70000, oswald: 110000 }[man.id]; if (limit && tris > limit) console.log(`  OVER BUDGET: ${tris} of ${limit} triangles`); if (miss.length) console.log('  MISSING contract nodes: ' + miss.join(', ')); if (!root.listSkins().length) console.log('  MISSING skin');
