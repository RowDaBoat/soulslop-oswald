// Makes the raw clip file small: rotations as 16 bit, equal arrays stored once, everything meshopt-compressed. Superfluous keys are gone already (export.py, thin).
//   node tools/anim/pack.mjs raw.glb out.glb        called by  anim build
import fs from 'node:fs'; import zlib from 'node:zlib';
import { NodeIO } from '@gltf-transform/core'; import { EXTMeshoptCompression } from '@gltf-transform/extensions'; import { dedup } from '@gltf-transform/functions';
import { MeshoptDecoder, MeshoptEncoder } from 'meshoptimizer';
const [, , src, out] = process.argv; await MeshoptEncoder.ready; await MeshoptDecoder.ready;
const io = new NodeIO().registerExtensions([EXTMeshoptCompression]).registerDependencies({ 'meshopt.encoder': MeshoptEncoder, 'meshopt.decoder': MeshoptDecoder });
const doc = await io.read(src); const keys = doc.getRoot().listAnimations().reduce((s, a) => s + a.listSamplers().reduce((q, x) => q + x.getInput().getCount(), 0), 0);
const done = new Set();
for (const a of doc.getRoot().listAnimations()) for (const c of a.listChannels()) {
  const o = c.getSampler().getOutput(); if (c.getTargetPath() !== 'rotation' || done.has(o)) continue; done.add(o);
  const f = o.getArray(), q = new Int16Array(f.length); for (let i = 0; i < f.length; i++) q[i] = Math.round(Math.max(-1, Math.min(1, f[i])) * 32767); o.setArray(q).setNormalized(true);
}
await doc.transform(dedup());
doc.createExtension(EXTMeshoptCompression).setRequired(true).setEncoderOptions({ method: EXTMeshoptCompression.EncoderMethod.QUANTIZE });
await io.write(out, doc); const b = fs.readFileSync(out);
console.log(`${keys} keys, ${(b.length / 1024).toFixed(0)} KB (${(zlib.gzipSync(b).length / 1024).toFixed(0)} KB over the wire)`);
