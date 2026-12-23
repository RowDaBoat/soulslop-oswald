// cache/dungeon_raw.glb + cache/tex + materials.json -> public/assets/env/dungeon.glb
//   node art/dungeon/pack.mjs [--out file]
import { NodeIO, PropertyType } from '@gltf-transform/core';
import { ALL_EXTENSIONS, EXTMeshoptCompression, KHRMaterialsEmissiveStrength, KHRMeshQuantization, KHRTextureTransform, EXTTextureWebP } from '@gltf-transform/extensions';
import { MeshoptEncoder, MeshoptDecoder } from 'meshoptimizer';
import fs from 'node:fs'; import path from 'node:path'; import { fileURLToPath } from 'node:url';
const HERE = path.dirname(fileURLToPath(import.meta.url)), arg = (k, d) => { const i = process.argv.indexOf(k); return i < 0 ? d : process.argv[i + 1]; };
const OUT = arg('--out', path.join(HERE, '../../public/assets/env/dungeon.glb')), TEX = path.join(HERE, 'cache/tex'), CFG = JSON.parse(fs.readFileSync(path.join(HERE, 'materials.json'), 'utf8'));
await MeshoptEncoder.ready; await MeshoptDecoder.ready;
const io = new NodeIO().registerExtensions(ALL_EXTENSIONS).registerDependencies({ 'meshopt.encoder': MeshoptEncoder, 'meshopt.decoder': MeshoptDecoder });
const doc = await io.read(path.join(HERE, 'cache/dungeon_raw.glb')), root = doc.getRoot(); doc.createExtension(EXTTextureWebP).setRequired(true); doc.createExtension(KHRMeshQuantization).setRequired(true);
const cache = new Map(), texture = (set, map) => { const f = path.join(TEX, `${set}_${map}.webp`); if (!fs.existsSync(f)) return null; if (!cache.has(f)) cache.set(f, doc.createTexture(`${set}_${map}`).setImage(new Uint8Array(fs.readFileSync(f))).setMimeType('image/webp')); return cache.get(f); };
for (const m of root.listMaterials()) {
  const s = CFG.materials[m.getName()]; if (!s) { console.warn('no spec for material', m.getName()); continue; }
  m.setRoughnessFactor(s.rough ?? 1).setMetallicFactor(s.metal ?? 0).setDoubleSided(!!s.double);
  if (s.tex) { m.setBaseColorTexture(texture(s.tex, 'albedo')).setNormalTexture(texture(s.tex, 'normal')).setMetallicRoughnessTexture(texture(s.tex, 'orm')).setOcclusionTexture(texture(s.tex, 'orm')).setNormalScale(s.normal ?? 1).setOcclusionStrength(s.occlusion ?? 1); m.setRoughnessFactor(1); }
  if (s.color) m.setBaseColorFactor([...s.color, s.alpha ?? 1]); if (s.alpha !== undefined && s.alpha < 1) m.setAlphaMode('BLEND');
  if (s.mask) m.setAlphaMode('MASK').setAlphaCutoff(s.mask);
  if (s.emissive) m.setEmissiveFactor(s.emissive.map(x => Math.min(1, x))); if (s.emissiveStrength) m.setExtension('KHR_materials_emissive_strength', doc.createExtension(KHRMaterialsEmissiveStrength).createEmissiveStrength().setEmissiveStrength(s.emissiveStrength)); if (s.emit) m.setEmissiveTexture(texture(s.tex, 'emit'));
  const ex = {}; for (const k of ['retroTint', 'chrome', 'glow']) if (s[k] !== undefined) ex[k] = s[k]; m.setExtras(ex);
}
// quantise by hand: positions share one grid, so no seams open between meshes and node transforms stay readable
const buf = root.listBuffers()[0], snorm = (v, n) => Math.round(Math.max(-1, Math.min(1, v)) * n); let tris = 0, verts = 0;
for (const mesh of root.listMeshes()) for (const p of mesh.listPrimitives()) {
  const N = p.getAttribute('NORMAL'), A = N.getArray(), n = new Int8Array(N.getCount() * 4); for (let i = 0; i < N.getCount(); i++) for (let k = 0; k < 3; k++) n[i * 4 + k] = snorm(A[i * 3 + k], 127);
  const n3 = new Int8Array(N.getCount() * 3); for (let i = 0; i < N.getCount(); i++) for (let k = 0; k < 3; k++) n3[i * 3 + k] = n[i * 4 + k]; N.setArray(n3).setNormalized(true);
  const U = p.getAttribute('TEXCOORD_1'); if (U) { const a = U.getArray(), q = new Uint16Array(a.length); for (let i = 0; i < a.length; i++) q[i] = Math.round(Math.max(0, Math.min(1, a[i])) * 65535); U.setArray(q).setNormalized(true); }
  const T = p.getAttribute('TEXCOORD_0').getArray(); for (let i = 0; i < T.length; i++) T[i] = Math.fround(Math.round(T[i] * 2048) / 2048);
  const P = p.getAttribute('POSITION').getArray(); for (let i = 0; i < P.length; i++) P[i] = Math.fround(Math.round(P[i] * 4096) / 4096);
  verts += N.getCount(); tris += p.getIndices().getCount() / 3; void buf;
}
const { reorder } = await import('@gltf-transform/functions'); await doc.transform(reorder({ encoder: MeshoptEncoder, target: 'size' }));
doc.createExtension(EXTMeshoptCompression).setRequired(true).setEncoderOptions({ method: EXTMeshoptCompression.EncoderMethod.QUANTIZE });
root.getDefaultScene()?.setExtras(CFG.notes ?? {}); root.getAsset().generator = 'art/dungeon/build.py';
await io.write(OUT, doc); const mb = f => (fs.statSync(f).size / 1e6).toFixed(1), tex = [...cache.values()].reduce((a, t) => a + t.getImage().byteLength, 0) / 1e6;
console.log(`PACKED ${path.relative(process.cwd(), OUT)} ${mb(OUT)} MB (textures ${tex.toFixed(1)}), ${tris} triangles, ${verts} vertices, ${root.listMeshes().length} meshes, ${root.listMaterials().length} materials`); void PropertyType; void KHRTextureTransform;
