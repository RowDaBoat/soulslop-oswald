// Downloads the CC0 sources into art/dungeon/cache/src (about 110 MB). Files that exist are kept.
//   node art/dungeon/fetch.mjs            credits: docs/credits/dungeon.md
import fs from 'node:fs'; import path from 'node:path'; import { fileURLToPath } from 'node:url';
const HERE = path.dirname(fileURLToPath(import.meta.url)), OUT = path.join(HERE, 'cache/src'), headers = { 'user-agent': 'Mozilla/5.0' };
const TEXTURES = ['rock_2', 'rock_boulder_dry', 'worn_mossy_plasterwall', 'castle_wall_slates', 'brown_mud_rocks_01', 'rust_coarse_01', 'weathered_brown_planks', 'thatch_roof_angled'];
const MODELS = { gothic_statue: '2k', antique_estoc: '1k', brass_candleholders: '1k', kite_shield: '1k', lion_head: '1k', treasure_chest: '1k', wooden_barrels_01: '1k', wooden_bucket_01: '1k', wooden_crate_01: '1k', wooden_stool_02: '1k' };
const MINT = { skeleton: 'anatomical-human-skeleton', skull: 'anatomical-human-skull' };

async function save(url, file) {
  if (fs.existsSync(file)) return;
  const r = await fetch(url, { headers }); if (!r.ok) throw new Error(`${r.status} ${url}`);
  fs.mkdirSync(path.dirname(file), { recursive: true }); fs.writeFileSync(file, Buffer.from(await r.arrayBuffer())); console.log(path.relative(OUT, file));
}
const files = async id => (await fetch('https://api.polyhaven.com/files/' + id, { headers })).json();
async function texture(id) {
  const d = await files(id);
  for (const map of ['Diffuse', 'nor_gl', 'arm', 'Displacement']) { const f = d[map]?.['2k']; if (f) await save((f.jpg ?? f.png).url, path.join(OUT, 'tex', `${id}_${map}.${f.jpg ? 'jpg' : 'png'}`)); }
}
async function model(id, res) {
  const g = (await files(id)).gltf[res].gltf; await save(g.url, path.join(OUT, 'models', id, id + '.gltf'));
  for (const [rel, f] of Object.entries(g.include)) if (!rel.includes('..') && !path.isAbsolute(rel)) await save(f.url, path.join(OUT, 'models', id, rel));
}
await Promise.all([...TEXTURES.map(texture), ...Object.entries(MODELS).map(([id, res]) => model(id, res)), ...Object.entries(MINT).map(([k, slug]) => save(`https://mint.gg/free-3d-models/download/${slug}.glb`, path.join(OUT, k, 'm.glb')))]);
console.log('sources complete in', OUT);
