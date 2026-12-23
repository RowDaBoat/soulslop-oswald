// The cape without its painted colours and without its baked shade: what is left is form and real light.  node art/knight/white.mjs in.glb out.glb [material regex]
import { NodeIO } from '@gltf-transform/core'; import { ALL_EXTENSIONS } from '@gltf-transform/extensions'; import sharp from 'sharp';
const [a, b, re = 'cloth_cape'] = process.argv.slice(2); const io = new NodeIO().registerExtensions(ALL_EXTENSIONS); const doc = await io.read(a);
for (const m of doc.getRoot().listMaterials()) {
  if (!new RegExp(re).test(m.getName())) continue; const t = m.getBaseColorTexture(), im = sharp(t.getImage()), s = await im.metadata();
  const al = await sharp(t.getImage()).ensureAlpha().extractChannel(3).raw().toBuffer(), px = Buffer.alloc(s.width * s.height * 4, +(process.argv[5] ?? 84)); for (let i = 0; i < al.length; i++) px[i * 4 + 3] = al[i];
  m.setBaseColorTexture(doc.createTexture('white').setMimeType('image/png').setImage(await sharp(px, { raw: { width: s.width, height: s.height, channels: 4 } }).png().toBuffer())); m.setOcclusionTexture(null); console.log(m.getName(), s.width, s.height);
}
await io.write(b, doc);
