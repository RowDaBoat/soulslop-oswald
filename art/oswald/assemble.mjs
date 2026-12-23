// Last step: geometry from finish.py + its textures + mace from art/weapons + eye empties -> public/assets/characters/oswald.glb
//   node art/oswald/assemble.mjs RAW.glb MANIFEST.json OUT.glb [--draft] [--no-mace] [--mace FOLDER: corrected copies of its pictures, remace.py]
import { NodeIO } from '@gltf-transform/core';
import { ALL_EXTENSIONS, KHRMaterialsEmissiveStrength } from '@gltf-transform/extensions';
import { mergeDocuments, dedup, prune, unpartition } from '@gltf-transform/functions';
import sharp from 'sharp'; import fs from 'node:fs'; import path from 'node:path'; import { fileURLToPath } from 'node:url';
const HERE = path.dirname(fileURLToPath(import.meta.url)), ROOT = path.join(HERE, '../..'); const [raw, manifest, out, ...opt] = process.argv.slice(2); const draft = opt.includes('--draft');
const io = new NodeIO().registerExtensions(ALL_EXTENSIONS); const doc = await io.read(raw), root = doc.getRoot(); const node = n => root.listNodes().find(x => x.getName() === n); sharp.concurrency(3);
// ---- textures. Lossy WebP stores red and green of a normal map at different resolutions, so the small ones are kept (nearly) lossless and the big one gets the highest quality
const man = JSON.parse(fs.readFileSync(manifest, 'utf8')), cache = new Map(), sizes = [], strength = doc.createExtension(KHRMaterialsEmissiveStrength);
const tex = (file, slot) => {
  if (!cache.has(file)) cache.set(file, (async () => {
    const im = sharp(file, { limitInputPixels: false }), { width } = await im.metadata(); const o = draft ? { quality: 85, effort: 1 } : slot === 'normal' ? (width <= 1024 ? { nearLossless: true, quality: 50, effort: 4 } : { quality: 96, smartSubsample: true, effort: 4 }) : { quality: slot === 'orm' ? 90 : 92, alphaQuality: 95, smartSubsample: true, effort: 4 };
    const b = await im.webp(o).toBuffer(), n = path.basename(file, '.png'); sizes.push(`${n} ${width}px ${(b.length / 1e6).toFixed(2)}MB`); return doc.createTexture(n).setMimeType('image/webp').setImage(b).setURI(n + '.webp');
  })()); return cache.get(file);
};
for (const m of root.listMaterials()) {
  const d = man.materials[m.getName()]; if (!d) { console.log('WARNING material without textures:', m.getName()); continue; }
  const f = d.files; m.setBaseColorFactor([1, 1, 1, 1]).setMetallicFactor(1).setRoughnessFactor(1).setDoubleSided(!!d.double).setExtras(d.extras || {}); const [b, n, o, e] = await Promise.all(['base', 'normal', 'orm', 'emit'].map(k => f[k] && tex(f[k], k)));
  if (b) m.setBaseColorTexture(b); if (n) m.setNormalTexture(n); if (o) m.setMetallicRoughnessTexture(o).setOcclusionTexture(o); if (e) m.setEmissiveTexture(e).setEmissiveFactor([1, 1, 1]).setExtension('KHR_materials_emissive_strength', strength.createEmissiveStrength().setEmissiveStrength(d.emissive ?? 1));
  if (d.alpha) m.setAlphaMode('MASK').setAlphaCutoff(.5);
}
console.log('  textures', sizes.join(', '));
// ---- eyes: empties in the space of the head joint. EYES holds rest pose world positions in glTF axes (y up, +z = his front)
const inv = m => { const r = [m[0], m[1], m[2], m[4], m[5], m[6], m[8], m[9], m[10]], t = [m[12], m[13], m[14]]; return p => { const q = [p[0] - t[0], p[1] - t[1], p[2] - t[2]]; return [r[0] * q[0] + r[1] * q[1] + r[2] * q[2], r[3] * q[0] + r[4] * q[1] + r[5] * q[2], r[6] * q[0] + r[7] * q[1] + r[8] * q[2]]; }; };
const eyes = JSON.parse(fs.readFileSync(path.join(HERE, 'eyes.json'), 'utf8')), head = node('head'); const toHead = inv(head.getWorldMatrix());
for (const [n, p] of Object.entries(eyes)) { node(n)?.dispose(); head.addChild(doc.createNode(n).setTranslation(toHead(p))); }
// ---- mace: same node names, rigid to the socket. The exporter stands it upright under "Display", here it lies along the socket's own +Y
if (!opt.includes('--no-mace')) {
  const m = await io.read(path.join(ROOT, 'art/weapons/export/mace.glb')); const map = mergeDocuments(doc, m); const mace = map.get(m.getRoot().listNodes().find(n => n.getName() === 'Mace')), disp = map.get(m.getRoot().listNodes().find(n => n.getName() === 'Display'));
  for (const n of ['Mace', 'Mace_base', 'Mace_tip']) root.listNodes().filter(x => x.getName() === n && x !== mace && x.getParentNode() !== mace).forEach(x => x.dispose());
  const own = opt[opt.indexOf('--mace') + 1], K = { base: 'BaseColor', normal: 'Normal', orm: 'MetallicRoughness', emit: 'Emissive' };      // his own copies of the pictures. chrome is the mirrored sky of the 1997 look: less of it, or black turns lavender
  if (opt.includes('--mace')) for (const mt of root.listMaterials().filter(x => /^mace(_runes)?$/.test(x.getName()))) { mt.setExtras({ ...mt.getExtras(), chrome: .45 }); for (const [k, slot] of Object.entries(K)) { const f = path.join(own, `${mt.getName()}_${k}.png`); if (!fs.existsSync(f)) continue; const t = await tex(f, k); mt[`set${slot}Texture`](t); if (k === 'orm') mt.setOcclusionTexture(t); } }
  // Blender object space (x, y, z) was written as (x, z, -y): turn it back so that local +Y runs from grip to tip
  const h = Math.SQRT1_2; mace.setRotation([h, 0, 0, h]).setTranslation([0, 0, 0]); node('weapon_r').addChild(mace); disp.dispose(); const scenes = root.listScenes(); scenes.slice(1).forEach(s => s.dispose()); root.setDefaultScene(scenes[0]);
}
// ---- the engine divides by the texture density of every material: no primitive may have a collapsed UV map
for (const m of root.listMeshes()) for (const p of m.listPrimitives()) {
  const P = p.getAttribute('POSITION'), U = p.getAttribute('TEXCOORD_0'), I = p.getIndices().getArray(); if (!U) continue; let a = 0; const x = [0, 0], y = [0, 0], z = [0, 0];
  for (let i = 0; i < I.length; i += 3) { U.getElement(I[i], x); U.getElement(I[i + 1], y); U.getElement(I[i + 2], z); a += Math.abs((y[0] - x[0]) * (z[1] - x[1]) - (z[0] - x[0]) * (y[1] - x[1])); }
  if (a < 1e-7) { const q = [0, 0, 0]; for (let i = 0; i < P.getCount(); i++) { P.getElement(i, q); U.setElement(i, [(q[0] * 4) % 1, (q[1] * 4) % 1]); } console.log('  planar UV for', p.getMaterial()?.getName()); }
}
await doc.transform(dedup(), prune({ keepLeaves: true, keepExtras: true, keepAttributes: true, keepSolidTextures: true }), unpartition());
const tmp = out + '.tmp.glb'; fs.mkdirSync(path.dirname(out), { recursive: true }); await io.write(tmp, doc); fs.renameSync(tmp, out);
let tris = 0; for (const n of root.listNodes()) { const m = n.getMesh(); if (m) { let t = 0; for (const p of m.listPrimitives()) t += p.getIndices().getCount() / 3; tris += t; console.log(`  ${n.getName().padEnd(20)} ${String(t).padStart(7)} tris  ${n.getSkin() ? 'skinned' : 'child of ' + n.getParentNode()?.getName()}  ${m.listPrimitives().map(p => p.getMaterial()?.getName()).join(', ')} ${JSON.stringify(n.getExtras())}`); } }
console.log(`${out} ${(fs.statSync(out).size / 1e6).toFixed(1)} MB, ${tris} triangles, ${root.listMaterials().length} materials`); for (const n of ['Eye_l', 'Eye_r', 'Mace', 'Mace_base', 'Mace_tip']) if (!node(n)) console.log('MISSING', n); if (tris > 110000) console.log(`OVER BUDGET by ${tris - 110000} triangles`);
