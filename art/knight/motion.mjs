// Writes the clips as plain numbers for motion.py: every bone's local position and rotation at 30 frames a second.  node art/knight/motion.mjs OUT.json [clips.glb]
import { NodeIO } from '@gltf-transform/core'; import { ALL_EXTENSIONS } from '@gltf-transform/extensions'; import { MeshoptDecoder } from 'meshoptimizer'; import fs from 'node:fs'; import { fileURLToPath } from 'node:url';
const [out, file = fileURLToPath(new URL('../../public/assets/anims/knight.glb', import.meta.url))] = process.argv.slice(2); await MeshoptDecoder.ready;
const doc = await new NodeIO().registerExtensions(ALL_EXTENSIONS).registerDependencies({ 'meshopt.decoder': MeshoptDecoder }).read(file), root = doc.getRoot();
const nodes = root.listNodes(), at = new Map(nodes.map((n, i) => [n, i])), parent = nodes.map(() => -1); nodes.forEach((n, i) => n.listChildren().forEach(c => parent[at.get(c)] = i));
const R = x => Math.round(x * 1e6) / 1e6, rest = nodes.map(n => [...n.getTranslation(), ...n.getRotation()].map(R)), clips = {};
for (const a of root.listAnimations()) {
  const ch = a.listChannels().map(c => { const s = c.getSampler(); return { n: at.get(c.getTargetNode()), rot: c.getTargetPath() === 'rotation', skip: c.getTargetPath() === 'scale', t: s.getInput(), v: s.getOutput() }; }).filter(c => !c.skip);
  const end = Math.max(...ch.map(c => c.t.getScalar(c.t.getCount() - 1))), frames = [];
  for (let f = 0; f <= Math.round(end * 30); f++) {
    const T = f / 30, P = rest.map(r => r.slice());
    for (const c of ch) {
      const N = c.t.getCount(); let i = 0; while (i < N - 2 && c.t.getScalar(i + 1) <= T) i++; const j = Math.min(i + 1, N - 1), a0 = c.t.getScalar(i), a1 = c.t.getScalar(j), k = a1 > a0 ? Math.min(1, Math.max(0, (T - a0) / (a1 - a0))) : 0, A = c.v.getElement(i, []), B = c.v.getElement(j, []);
      if (c.rot) { const s = A.reduce((x, y, q) => x + y * B[q], 0) < 0 ? -1 : 1, q = A.map((y, m) => y * (1 - k) + s * B[m] * k), l = Math.hypot(...q); q.forEach((y, m) => P[c.n][3 + m] = R(y / l)); } else A.forEach((y, m) => P[c.n][m] = R(y * (1 - k) + B[m] * k));
    }
    frames.push(P);
  }
  clips[a.getName()] = frames;
}
fs.writeFileSync(out, JSON.stringify({ names: nodes.map(n => n.getName()), parent, rest, clips })); console.log(Object.entries(clips).map(([k, v]) => `${k} ${v.length}`).join(', '));
