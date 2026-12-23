// Remove meshopt/quantization compression so Blender can import a GLB.
// node tools/glb-unpack.mjs OUT_DIR file1.glb file2.glb ...
import { NodeIO } from '@gltf-transform/core';
import { ALL_EXTENSIONS, EXTMeshoptCompression } from '@gltf-transform/extensions';
import { dequantize } from '@gltf-transform/functions';
import { MeshoptDecoder } from 'meshoptimizer';
import fs from 'node:fs'; import path from 'node:path';
await MeshoptDecoder.ready;
const io = new NodeIO().registerExtensions(ALL_EXTENSIONS).registerDependencies({ 'meshopt.decoder': MeshoptDecoder });
const [out, ...files] = process.argv.slice(2); fs.mkdirSync(out, { recursive: true });
let ok = 0;
for (const f of files) {
  try {
    const doc = await io.read(f);
    for (const e of doc.getRoot().listExtensionsUsed()) if (e.extensionName === EXTMeshoptCompression.EXTENSION_NAME) e.dispose();
    await doc.transform(dequantize());
    await io.write(path.join(out, path.basename(f)), doc); ok++;
  } catch (e) { console.log('FAIL', f, String(e).slice(0, 160)); }
}
console.log('unpacked', ok, 'of', files.length);
