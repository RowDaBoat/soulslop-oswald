// Portraits of Oswald inside the real game: its hall, its torches, its film curve, its effects. engine.mjs is quicker, this one is the truth.
// With --glb a model is shown that has not been delivered yet, in the retro style together with the atlases in art/oswald/retro (or --pictures FOLDER; oswald_*.png and mace*.png, what is missing comes from the game).
//   node art/oswald/portrait.mjs OUT.png "clip@t:view[,height[,cx,cy,cz]];..." [--at x,z,yaw in degrees] [--size 760x860] [--cols 3] [--fov 30] [--style retro] [--glb /abs/work.glb [--pictures /abs/folder]] [--settle 40] [--enemy 137,9]
// --enemy: where the (invisible) player stands, degrees from the way Oswald faces (+ = his left) and metres. Below 110 degrees Oswald turns his head to him
// clip@t, view, height and c mean the same as in engine.mjs (metres at human scale, c relative to his hips, height above the floor)
import { ensureServer, launch, open } from '../../tools/lib/browser.mjs'; import { IN_PAGE } from '../../tools/qa/page.mjs'; import sharp from 'sharp'; import fs from 'node:fs'; import path from 'node:path'; const HERE = import.meta.dirname;
const [out, list, ...rest] = process.argv.slice(2), o = {}; for (let i = 0; i < rest.length; i++) if (rest[i].startsWith('--')) o[rest[i].slice(2)] = rest[i + 1]?.startsWith('--') || rest[i + 1] === undefined ? '1' : rest[++i];
const V = { front: [0, 4], q: [-38, 10], ql: [38, 10], side: [-90, 4], sider: [90, 4], back: [180, 8], bq: [-142, 12], bql: [142, 12], low: [0, -14], lowq: [-32, -14], lowql: [32, -14] };
const shots = list.split(';').map(s => { const [a, b] = s.trim().split(/:(.*)/s), [clip, t] = a.split('@'), p = b.split(','); const [az, el] = V[p[0]] ?? p[0].split('/').map(Number); return { clip, t: +(t ?? 0), az, el, h: +(p[1] ?? 2.3), c: [+(p[2] ?? 0), +(p[3] ?? .98), +(p[4] ?? 0)] }; });
const [width, height] = (o.size ?? '760x860').split('x').map(Number), cols = +(o.cols ?? Math.min(3, shots.length)), [ax, az, ayaw] = (o.at ?? '0,2,180').split(',').map(Number); await ensureServer(); const b = await launch();
if (o.glb) { const make = b.newContext.bind(b); b.newContext = async (...a) => { const c = await make(...a); await c.route('**/characters/oswald.glb*', r => r.fulfill({ path: o.glb, contentType: 'model/gltf-binary' })); if (o.style === 'retro') await c.route(/\/assets\/retro\/(oswald_|mace)\w*\.png/, r => { const f = path.join(o.pictures ?? path.join(HERE, 'retro'), path.basename(new URL(r.request().url()).pathname)); return fs.existsSync(f) ? r.fulfill({ path: f, contentType: 'image/png' }) : r.continue(); }); return c; }; }
const p = await open(b, `/?dev=1&manual=1&skip=1&passive=1${o.style ? '&style=' + o.style : ''}`, { width, height, timeout: 150000, quiet: true }); await p.evaluate(IN_PAGE); const tiles = [];
await p.addStyleTag({ content: 'body *:not(canvas):not(:has(canvas)){visibility:hidden!important}' }); await p.evaluate(() => { for (const c of document.querySelectorAll('canvas')) if (c.clientWidth < innerWidth / 2) c.style.setProperty('visibility', 'hidden', 'important'); });      // no hud
for (const s of shots) {
  const info = await p.evaluate(async ({ s, at, fov, settle, enemy }) => {
    const Q = window.QA, G = Q.G, W = Q.W, c = W.boss.character, R = Math.PI / 180; Q.drawing(false); const [side, far] = enemy; Q.reset({ px: at[0] + far * Math.sin((at[2] + side) * R), pz: at[1] + far * Math.cos((at[2] + side) * R), bx: at[0], bz: at[1], frozen: true });
    G.teleport('boss', at[0], at[1], at[2] * R); W.player.character.root.visible = false; G.step(2, 1 / 60);
    if (s.clip !== 'idle') c.animator.play(s.clip, { fade: 0, restart: true, startAt: s.t, speed: 0 }); else c.animator.play('idle', { fade: 0, restart: true, startAt: s.t, speed: 0 }); G.step(settle, 1 / 60);
    const k = c.scale, a = s.az * R + at[2] * R, e = s.el * R, V3 = W.camera.position.constructor, pel = c.worldPos('pelvis', new V3()), cy = Math.cos(at[2] * R), sy = Math.sin(at[2] * R);
    const look = new V3(pel.x + (s.c[0] * cy + s.c[2] * sy) * k, s.c[1] * k, pel.z + (-s.c[0] * sy + s.c[2] * cy) * k), d = s.h * k / 2 / Math.tan(fov / 2 * R), eye = new V3(Math.sin(a) * Math.cos(e), Math.sin(e), Math.cos(a) * Math.cos(e)).multiplyScalar(d).add(look); eye.y = Math.max(.22, eye.y);
    W.camRig.playShot((t, q) => { q.pos.copy(eye); q.look.copy(look); q.fov = fov; q.roll = 0; }); G.step(2, 1 / 240); Q.drawing(true); for (let i = 0; i < 18; i++) { G.step(1, i < 2 ? 1 / 240 : 0); await new Promise(r => setTimeout(r, 12)); }
    return [c.animator.clip, +c.animator.clipTime.toFixed(2)];
  }, { s, at: [ax, az, ayaw], fov: +(o.fov ?? 30), settle: +(o.settle ?? 40), enemy: (o.enemy ?? '137.5,9').split(',').map(Number) }); await p.waitForTimeout(250); tiles.push(await p.screenshot()); if (o.v) console.log(info);
}
await sharp({ create: { width: width * cols, height: height * Math.ceil(tiles.length / cols), channels: 3, background: '#000' } }).composite(tiles.map((input, i) => ({ input, left: (i % cols) * width, top: Math.floor(i / cols) * height }))).png().toFile(out);
console.log('WROTE', out, 'errors:', p.errors.length, p.errors.slice(0, 2).join(' | ')); await b.close();
