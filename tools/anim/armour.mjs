// The outside of the real armour as a few points per bone, for the floor check:  node tools/anim/armour.mjs public/assets/characters/knight.glb out.json      called by checks.py when the character is newer
import fs from 'node:fs'; import { NodeIO } from '@gltf-transform/core'; import { ALL_EXTENSIONS } from '@gltf-transform/extensions'; import { MeshoptDecoder } from 'meshoptimizer';
const [, , src, out] = process.argv; await MeshoptDecoder.ready;
const doc = await new NodeIO().registerExtensions(ALL_EXTENSIONS).registerDependencies({ 'meshopt.decoder': MeshoptDecoder }).read(src), bones = {}, joints = {};
const mul = (m, v) => [m[0] * v[0] + m[4] * v[1] + m[8] * v[2] + m[12], m[1] * v[0] + m[5] * v[1] + m[9] * v[2] + m[13], m[2] * v[0] + m[6] * v[1] + m[10] * v[2] + m[14]];
for (const node of doc.getRoot().listNodes()) {
  const mesh = node.getMesh(), skin = node.getSkin(); if (!mesh || !skin || /cloth|glow/i.test(node.getName())) continue;                                       // cloth has its own simulation
  const list = skin.listJoints(), rest = list.map(j => j.getWorldMatrix()), inv = skin.getInverseBindMatrices(), ibm = list.map((_, i) => inv.getElement(i, []));
  list.forEach((j, i) => { joints[j.getName()] = { p: rest[i].slice(12, 15), parent: j.getParentNode()?.getName() }; });
  for (const p of mesh.listPrimitives()) {
    const V = p.getAttribute('POSITION'), J = p.getAttribute('JOINTS_0'), W = p.getAttribute('WEIGHTS_0'), v = [], q = [], w = [];
    for (let i = 0; i < V.getCount(); i++) {
      V.getElement(i, v); J.getElement(i, q); W.getElement(i, w); let x = [0, 0, 0], s = 0, top = 0;
      for (let k = 0; k < 4; k++) if (w[k] > 0) { const a = mul(rest[q[k]], mul(ibm[q[k]], v)); for (let c = 0; c < 3; c++) x[c] += a[c] * w[k]; s += w[k]; if (w[k] > w[top]) top = k; }
      (bones[list[q[top]].getName()] ??= []).push(x.map(c => c / s));
    }
  }
}
/** without spikes, they may sink into the floor: around a spike the neighbours form a line, on a plate a surface. Works on one point per 8 mm cell */
function plates(pts) {
  const cell = new Map(); for (const p of pts) { const k = p.map(x => Math.round(x / .008)).join(); if (!cell.has(k)) cell.set(k, p); } const q = [...cell.values()]; if (q.length < 40) return q;
  const flat = q.filter(p => {
    let n = 0; const m = [0, 0, 0], c = [0, 0, 0, 0, 0, 0];
    for (const o of q) { const x = o[0] - p[0], y = o[1] - p[1], z = o[2] - p[2]; if (x * x + y * y + z * z > .035 ** 2) continue; n++; m[0] += x; m[1] += y; m[2] += z; c[0] += x * x; c[1] += y * y; c[2] += z * z; c[3] += x * y; c[4] += x * z; c[5] += y * z; }
    const [a, b, d, e, f, g] = [c[0] / n - (m[0] / n) ** 2, c[1] / n - (m[1] / n) ** 2, c[2] / n - (m[2] / n) ** 2, c[3] / n - m[0] * m[1] / n / n, c[4] / n - m[0] * m[2] / n / n, c[5] / n - m[1] * m[2] / n / n];
    const t = (a + b + d) / 3, r2 = ((a - t) ** 2 + (b - t) ** 2 + (d - t) ** 2 + 2 * (e * e + f * f + g * g)) / 6, r = Math.sqrt(r2); if (r < 1e-9) return true;                                  // eigenvalues of the spread around this point
    const det = ((a - t) * ((b - t) * (d - t) - g * g) - e * (e * (d - t) - g * f) + f * (e * g - (b - t) * f)) / (r2 * r) / 2, h = Math.acos(Math.max(-1, Math.min(1, det))) / 3, big = t + 2 * r * Math.cos(h), small = t + 2 * r * Math.cos(h + 2.0944);
    return (3 * t - big - small) / big > .2;
  });
  return flat.length > 20 ? flat : q;
}
// the outermost point in 60 directions
const N = 60, dirs = Array.from({ length: N }, (_, i) => { const y = 1 - 2 * (i + .5) / N, r = Math.sqrt(1 - y * y), a = i * 2.399963; return [r * Math.cos(a), y, r * Math.sin(a)]; }), res = {};
for (const [b, all] of Object.entries(bones)) {
  const pts = /^(hand|thumb|index|middle|ring|pinky)/.test(b) ? all : plates(all), set = new Set();
  for (const d of dirs) { let best = -9, at = 0; pts.forEach((p, i) => { const v = p[0] * d[0] + p[1] * d[1] + p[2] * d[2]; if (v > best) { best = v; at = i; } }); set.add(at); }
  res[b] = [...set].map(i => pts[i].map(x => +x.toFixed(4)));
}
fs.writeFileSync(out, JSON.stringify({ joints, points: res })); console.log(`${Object.values(res).reduce((s, a) => s + a.length, 0)} points on ${Object.keys(res).length} bones`);
