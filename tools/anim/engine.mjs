// The same contact sheet as `anim sheet`, but rendered by the game's own pipeline with the real character (dev/viewer.html does the work).
//   node tools/anim/engine.mjs job.json        called by  anim engine
import fs from 'node:fs'; import { ensureServer, launch, open } from '../lib/browser.mjs';
const J = JSON.parse(fs.readFileSync(process.argv[2], 'utf8')); await ensureServer(); const b = await launch(); let bad = 0;
const url = `/dev/viewer.html?model=${J.model}&anims=/${J.anims}&clip=${J.clip}&t=0&light=${J.light}&settle=4${J.style === 'retro' ? '&style=retro' : ''}`;
const p = await open(b, url, { width: J.w, height: J.h }); const t0 = Date.now();
const r = await p.evaluate(async J => {
  const V = window.__viewer, T = V.THREE, canvas = V.w.renderer.domElement, mix = V.mixers[0], cam = V.cam, bone = {}; if (!mix) return { error: 'the clip was not found in the file' };
  V.root.traverse(o => { if (o.isBone && !bone[o.name]) bone[o.name] = o; });
  // armour helper bones, exactly like the runtime: slerp(rest, driver relative to its rest, k)
  const H = []; for (const [h, d, k] of [['pauldron', 'upperarm', .55], ['couter', 'lowerarm', .5], ['poleyn', 'calf', .5], ['tasset_f', 'thigh', .6], ['tasset_b', 'thigh', .35]]) for (const s of ['l', 'r']) { const a = bone[`${h}_${s}`], c = bone[`${d}_${s}`]; if (a && c) H.push({ a, c, k }); }
  mix.stopAllAction(); V.root.traverse(o => { if (o.isSkinnedMesh && !V.posed) { o.skeleton.pose(); V.posed = true; } }); for (const h of H) { h.a0 = h.a.quaternion.clone(); h.c0 = h.c.quaternion.clone().invert(); } const act = mix._actions[0]; act.play();
  // stand-in weapons on the sockets while the model has no real ones
  for (const s of J.standins) {
    if (V.root.getObjectByName(s.name) || !bone[s.socket]) continue; const g = new T.BufferGeometry(); g.setAttribute('position', new T.Float32BufferAttribute(s.pos, 3)); g.setAttribute('normal', new T.Float32BufferAttribute(s.nor, 3)); g.setAttribute('uv', new T.Float32BufferAttribute(Array.from({ length: s.pos.length / 3 * 2 }, (_, i) => i % 2 ? s.pos[(i >> 1) * 3 + 1] : s.pos[(i >> 1) * 3] + s.pos[(i >> 1) * 3 + 2]), 2));
    const m = new T.Mesh(g, new T.MeshStandardMaterial({ color: new T.Color(...s.col), metalness: .75, roughness: .42, side: T.DoubleSide })); m.name = s.name; m.castShadow = true; m.frustumCulled = false; const G = new T.Group(); G.name = s.name; G.add(m); bone[s.socket].add(G); V.root.updateMatrixWorld(true); V.stack.adopt(G, 'character');
  }
  const flask = V.root.getObjectByName('Flask'), sword = V.root.getObjectByName('Sword'); if (flask) flask.visible = false; const q = new T.Quaternion(), id = new T.Quaternion();
  if (J.floor) { // a plain floor so that contacts can be judged
    const g = new T.PlaneGeometry(14, 14, 1, 1).rotateX(-Math.PI / 2), c = document.createElement('canvas'); c.width = c.height = 128; const x = c.getContext('2d'); x.fillStyle = '#74706a'; x.fillRect(0, 0, 128, 128); x.strokeStyle = '#4c4a47'; x.lineWidth = 3; x.strokeRect(0, 0, 128, 128);
    const t = new T.CanvasTexture(c); t.wrapS = t.wrapT = T.RepeatWrapping; t.repeat.set(28, 28); t.colorSpace = T.SRGBColorSpace; t.anisotropy = 8; const m = new T.Mesh(g, new T.MeshStandardMaterial({ map: t, roughness: .85 })); m.name = 'floor'; m.receiveShadow = true; const G = new T.Group(); G.add(m); V.w.scene.add(G); V.stack.adopt(G, 'prop');
  }
  const cols = J.cols, rows = Math.ceil(J.cells.length / cols), out = document.createElement('canvas'); out.width = cols * J.w; out.height = rows * J.h + 20; const c2 = out.getContext('2d'); c2.fillStyle = '#101216'; c2.fillRect(0, 0, out.width, out.height);
  let k = 0, wait = 0; const render = V.stack.render.bind(V.stack);
  const set = c => {
    mix.setTime(Math.min(c.t, act.getClip().duration - 1e-4));                                        // at its very end a clip would start again
    for (const h of H) { q.copy(h.c.quaternion).multiply(h.c0); h.a.quaternion.copy(id.identity().slerp(q, h.k)).multiply(h.a0); }            // same rule as setHelpers() in src/characters/procedural.ts
    if (flask && sword) { flask.visible = !!c.flask; sword.visible = !c.flask; }
    cam.fov = c.fov; cam.near = .05; cam.far = 200; cam.up.set(...(c.up ?? [0, 1, 0])); cam.position.set(...c.eye); cam.lookAt(...c.at); cam.updateProjectionMatrix(); V.root.updateMatrixWorld(true);
  };
  await new Promise(done => {
    V.stack.render = f => {
      while (k < J.cells.length && !J.cells[k]) k++;
      if (k >= J.cells.length) { render(f); done(); return; }
      set(J.cells[k]); render(f); if (++wait < J.settle) return; wait = 0; const c = J.cells[k], x = (k % cols) * J.w, y = Math.floor(k / cols) * J.h + 20; c2.drawImage(canvas, x, y, J.w, J.h);
      c2.fillStyle = '#e8e8ea'; c2.font = '600 16px monospace'; c2.fillText(c.label, x + 6, y + 18); c2.font = '12px monospace'; c2.fillStyle = '#e6bb4d'; (c.marks ?? []).forEach((m, i) => c2.fillText(m, x + J.w - 7.3 * m.length - 6, y + 16 + 13 * i)); if (c.view) { c2.fillStyle = '#8c939c'; c2.fillText(c.view, x + 6, y + J.h - 8); }
      k++;
    };
  });
  c2.fillStyle = '#e8e8ea'; c2.font = '13px monospace'; c2.fillText(J.title, 6, 14); return { png: out.toDataURL('image/png') };
}, J);
if (r.error) { console.error(r.error); bad = 1; } else fs.writeFileSync(J.out, Buffer.from(r.png.split(',')[1], 'base64'));
for (const e of p.errors) { console.log(e); bad = 1; } console.log(`${J.cells.filter(Boolean).length} pictures in ${((Date.now() - t0) / 1000).toFixed(1)} s`); await b.close(); process.exit(bad);
