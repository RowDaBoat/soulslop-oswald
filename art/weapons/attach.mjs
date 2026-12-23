// Hangs finished props on a character GLB: rigid children of their sockets, with their own baked materials (glow / chrome extras kept).
//   node art/weapons/attach.mjs BODY.glb OUT.glb sword shield flask            (mace for Oswald)
import { NodeIO } from '@gltf-transform/core';
import { ALL_EXTENSIONS } from '@gltf-transform/extensions';
import { mergeDocuments, dedup, prune, unpartition } from '@gltf-transform/functions';
import { MeshoptDecoder, MeshoptEncoder } from 'meshoptimizer';
import fs from 'node:fs'; import path from 'node:path'; import { fileURLToPath } from 'node:url';
const HERE = path.dirname(fileURLToPath(import.meta.url)), [body, out, ...names] = process.argv.slice(2), SOCKET = { sword: 'weapon_r', mace: 'weapon_r', flask: 'weapon_r', shield: 'shield_l' }, h = Math.SQRT1_2;
await MeshoptDecoder.ready; const io = new NodeIO().registerExtensions(ALL_EXTENSIONS).registerDependencies({ 'meshopt.decoder': MeshoptDecoder, 'meshopt.encoder': MeshoptEncoder });
const doc = await io.read(body), root = doc.getRoot(), find = n => root.listNodes().find(x => x.getName() === n);
for (const n of names) {
  const N = n[0].toUpperCase() + n.slice(1), src = await io.read(path.join(HERE, 'export', n + '.glb')), sn = src.getRoot().listNodes(), map = mergeDocuments(doc, src), o = map.get(sn.find(x => x.getName() === N)), disp = map.get(sn.find(x => x.getName() === 'Display'));
  const mine = new Set([o, ...o.listChildren()]); for (const x of root.listNodes()) if (!mine.has(x) && [N, N + '_base', N + '_tip'].includes(x.getName())) x.dispose();           // placeholders
  o.setRotation([h, 0, 0, h]).setTranslation([0, 0, 0]).setScale([1, 1, 1]); find(SOCKET[n]).addChild(o); disp.dispose();                       // the exporter wrote (x, z, -y), turn it back: +Y runs from grip to tip
}
root.listScenes().slice(1).forEach(s => s.dispose()); root.setDefaultScene(root.listScenes()[0]); await doc.transform(dedup(), prune({ keepLeaves: true, keepExtras: true, keepAttributes: true }), unpartition());
const lonely = p => !p.listParents().some(q => q.propertyType !== 'Root'); let again = true; while (again) { again = false; for (const p of [...root.listMeshes(), ...root.listMaterials(), ...root.listTextures(), ...root.listAccessors()]) if (lonely(p)) { p.dispose(); again = true; } }      // what the replaced props leave behind (prune keeps anything with extras)
fs.mkdirSync(path.dirname(path.resolve(out)), { recursive: true }); const tmp = `${out}.${process.pid}.glb`; await io.write(tmp, doc); fs.renameSync(tmp, out); console.log(out, (fs.statSync(out).size / 1e6).toFixed(1), 'MB', root.listMaterials().map(m => m.getName()).join(' '));
