/** Stage for the character runtime.
 *  ?id=knight|oswald|both &clip=name (&t=seconds: frozen there) &seq=1 scripted sequence &loco=x,z walks at that velocity (m/s, right and forward) &turn=rad/s
 *  &debug=helpers,weapon,colliders,cloth,feet &style=retro &view=front|q|ql|side|back|bq|top &zoom=1 &y=.55 &light=studio|dungeon &sun=x,z (where the key light stands) &ui=0
 *  &film=24@0.05 film strip: 24 pictures, 0.05 s apart (&cols=8 &from=seconds) &manual=1 only __stage.step(n, dt) advances &check=1 automated checks
 *  &stack=1 uses the game's render stack and arena instead of the plain lights */
import * as THREE from 'three/webgpu';
import { RoomEnvironment } from 'three/addons/environments/RoomEnvironment.js';
import type { ClipEvent, Frame, World } from '../src/core/types';
import { CFG } from '../src/core/config';
import { EventBus } from '../src/core/events';
import { loadCharacter, type Character } from '../src/characters';
import { DebugView } from './characters.debug';

const q = new URLSearchParams(location.search), num = (k: string, d: number) => Number(q.get(k) ?? d), flag = (k: string) => q.has(k) && q.get(k) !== '0';
const $ = <T extends HTMLElement>(id: string) => document.getElementById(id) as T;
const ui = $('ui'); if (q.get('ui') === '0' || flag('film')) ui.style.display = 'none'; const left = ui.style.display === 'none' ? 0 : 250;

/* ------------------------------------------------------------------- stage */
const film = q.get('film'), [shots, gap] = (film ?? '0@0').split('@').map(Number), cols = num('cols', Math.min(8, shots || 1));
const tileW = film ? Math.floor(innerWidth / cols) : innerWidth - left, tileH = film ? Math.floor(innerHeight / Math.ceil(shots / cols)) : innerHeight;
const stack = flag('stack');
const w = { scene: new THREE.Scene(), camera: new THREE.PerspectiveCamera(num('fov', 32), tileW / tileH, .05, 200), events: new EventBus(), flow: 'fight', style: 'souls', paused: false, device: 'mouse' } as unknown as World;
let draw: (f: Frame) => void; const SUN = q.get('sun')?.split(',').map(Number) ?? [-5, 6];
if (stack) {
  const { createRenderStack } = await import('../src/render'), { loadArena } = await import('../src/arena');
  w.render = createRenderStack(); w.renderer = w.render.createRenderer?.() ?? new THREE.WebGPURenderer({ antialias: true }); await w.renderer.init(); w.renderer.frameAutoUpdate = false; await w.render.init(w); w.render.resize(tileW, tileH); w.arena = await loadArena(w);
  draw = f => { w.arena.update(f); w.renderer.updateFrame(f.realDt); w.render.render(f); };
} else {
  const r = w.renderer = new THREE.WebGPURenderer({ antialias: true }); r.setSize(tileW, tileH); r.toneMapping = THREE.AgXToneMapping; r.shadowMap.enabled = true; await r.init(); r.frameAutoUpdate = false;
  const dungeon = q.get('light') === 'dungeon', s = w.scene; s.background = new THREE.Color(dungeon ? 0x07090c : 0x30343b);
  s.environment = new THREE.PMREMGenerator(r).fromScene(new RoomEnvironment(), .04).texture; s.environmentIntensity = dungeon ? .1 : .5;
  const key = new THREE.DirectionalLight(dungeon ? 0xffa257 : 0xfff0dc, dungeon ? 3.4 : 2.8), rim = new THREE.DirectionalLight(0x9fc0ff, dungeon ? 2.2 : 1.5); key.name = 'key'; s.add(key, key.target, rim, rim.target);
  key.castShadow = true; key.shadow.mapSize.set(2048, 2048); key.shadow.bias = -.0004; key.shadow.normalBias = .015; const c = key.shadow.camera; c.left = c.bottom = -5.5; c.right = c.top = 5.5; c.near = .1; c.far = 40; c.updateProjectionMatrix();
  // half-metre tiles: sliding feet are obvious on them
  const cv = document.createElement('canvas'); cv.width = cv.height = 256; const g = cv.getContext('2d')!; g.fillStyle = '#4b4f57'; g.fillRect(0, 0, 256, 256); g.fillStyle = '#5b606a'; g.fillRect(0, 0, 128, 128); g.fillRect(128, 128, 128, 128); g.strokeStyle = '#2d3036'; g.lineWidth = 3; g.strokeRect(0, 0, 256, 256); g.strokeRect(128, -5, 200, 266); g.strokeRect(-5, 128, 266, 200);
  const tx = new THREE.CanvasTexture(cv); tx.wrapS = tx.wrapT = THREE.RepeatWrapping; tx.repeat.set(80, 80); tx.anisotropy = 8; tx.colorSpace = THREE.SRGBColorSpace;
  const floor = new THREE.Mesh(new THREE.PlaneGeometry(80, 80), new THREE.MeshStandardNodeMaterial({ map: tx, roughness: .9 })); floor.rotation.x = -Math.PI / 2; floor.receiveShadow = true; s.add(floor);
  w.render = { style: 'souls', adopt() {}, setStyle() {} } as unknown as World['render'];
  draw = f => { const c = focus(FOCUS);
    const e = 5.5 + (chars.length > 1 ? Math.ceil(chars[0].root.position.distanceTo(chars[1].root.position) / 2 - 1.6) : 0), o = key.shadow.camera; if (o.right !== e) { o.left = o.bottom = -e; o.right = o.top = e; o.updateProjectionMatrix(); } // the shadows reach as far as the two are apart
    key.position.set(c.x + SUN[0], c.y + 8, c.z + SUN[1]); key.target.position.copy(c); rim.position.set(c.x + 5, c.y + 5, c.z - 7); rim.target.position.copy(c); r.updateFrame(f.realDt); r.render(s, w.camera); };
}
const canvas = w.renderer.domElement; canvas.style.cssText += `;position:fixed;left:${left}px;top:0`; document.body.append(canvas);

/* --------------------------------------------------------------- characters */
const id = q.get('id') ?? 'both', chars: Character[] = [];
for (const c of ['knight', 'oswald'] as const) if (id === c || id === 'both') chars.push(await loadCharacter(c, w) as Character);
const log: string[] = []; let clock = 0, frame = 0;
/** vx, vz, turn = what is wanted, x, z = the velocity he has: characters speed up and brake as in the game */
interface Actor { c: Character; vx: number; vz: number; x: number; z: number; turn: number; loop: string | null; sip?: boolean }
const actors: Actor[] = chars.map((c, i) => {
  c.root.position.set(chars.length > 1 ? (i ? 1.6 : -1.1) : 0, 0, chars.length > 1 && i ? -.6 : 0); c.setStyle(q.get('style') === 'retro' ? 'retro' : 'souls'); c.reset();
  c.animator.onEvent((e: ClipEvent, n: string) => { log.push(`${clock.toFixed(2)} ${c.id[0]} ${n}/${e.n}${e.data ? ' ' + JSON.stringify(e.data) : ''}`); if (log.length > 14) log.shift(); });
  return { c, vx: 0, vz: 0, x: 0, z: 0, turn: num('turn', 0), loop: null };
});
if (q.get('style') === 'retro') w.render.setStyle('retro');
const debug = new DebugView(w.scene, chars); for (const d of (q.get('debug') ?? '').split(',')) if (d) debug.show[d] = true;

/* ------------------------------------------------------------------ camera */
const VIEW: Record<string, [number, number]> = { front: [0, .06], q: [-.62, .16], ql: [.62, .16], side: [-Math.PI / 2, .06], left: [Math.PI / 2, .06], back: [Math.PI, .14], bq: [Math.PI - .7, .22], bl: [Math.PI + .7, .22], top: [0, 1.45] };
let [camYaw, camPitch] = VIEW[q.get('view') ?? 'q'] ?? VIEW.q; let zoom = num('zoom', 1); const FOCUS = new THREE.Vector3(), eye = new THREE.Vector3();
const fixed = q.get('follow') === '0' ? new THREE.Vector3(num('cx', 0), 0, num('cz', 0)) : null;
function focus(o: THREE.Vector3) { const tall = Math.max(...chars.map(c => c.scale)) * 1.85; o.set(0, 0, 0); if (fixed) o.copy(fixed); else { for (const c of chars) o.addScaledVector(c.root.position, 1 / chars.length); } o.y = tall * num('y', .52); return o; }
function placeCamera() {
  const tall = Math.max(...chars.map(c => c.scale)) * 1.85, wide = chars.length > 1 ? 4.6 : tall * .9, cam = w.camera, t = Math.tan(cam.fov * Math.PI / 360); let d = Math.max(tall, wide / cam.aspect) / 2 / t * 1.25; focus(FOCUS);
  // two of them walk apart in the scripted loop: step back until both are in the picture
  if (chars.length > 1 && !fixed) { const sn = Math.sin(camYaw), cs = Math.cos(camYaw); for (const c of chars) { const x = c.root.position.x - FOCUS.x, z = c.root.position.z - FOCUS.z, near = x * sn + z * cs, high = Math.max(FOCUS.y, c.scale * 1.85 - FOCUS.y) * 1.15 + Math.abs(near * Math.sin(camPitch)); d = Math.max(d, Math.max((Math.abs(x * cs - z * sn) + c.scale * 1.1) / cam.aspect, high) / t + near * Math.cos(camPitch)); } }
  d /= zoom; eye.set(Math.sin(camYaw) * Math.cos(camPitch), Math.sin(camPitch), Math.cos(camYaw) * Math.cos(camPitch)).multiplyScalar(d).add(FOCUS); eye.y = Math.max(.05, eye.y); cam.position.copy(eye); cam.lookAt(FOCUS);
}
canvas.addEventListener('pointermove', e => { if (e.buttons) { camYaw -= e.movementX * .006; camPitch = Math.min(1.5, Math.max(-.3, camPitch + e.movementY * .006)); } });
canvas.addEventListener('wheel', e => { zoom = Math.min(8, Math.max(.2, zoom * Math.exp(-e.deltaY * .001))); }, { passive: true });

/* ------------------------------------------------------------------ script */
/** [seconds, what happens]. Runs in a loop for every character on stage. */
type Cue = [number, (a: Actor) => void];
const go = (x: number, z: number, turn = 0) => (a: Actor) => { a.vx = x * a.c.scale; a.vz = z * a.c.scale; a.turn = turn; if (a.c.animator.clip) a.c.animator.toLocomotion(.2); };
const play = (n: string, o = {}) => (a: Actor) => { a.vx = a.vz = a.turn = 0; a.c.animator.play(n, { restart: true, ...o }); };
const upper = (n: string) => (a: Actor) => a.c.animator.play(n, { layer: 'upper', restart: true });
const hit = (s: number) => (a: Actor) => a.c.animator.flinch(new THREE.Vector3(.4, 0, -1).applyAxisAngle(new THREE.Vector3(0, 1, 0), a.c.root.rotation.y), s);
const SCRIPT: Record<string, Cue[]> = {
  knight: [[1.2, go(0, 0)], [1.6, go(0, 1.6)], [2.2, go(0, 4.6)], [1, go(0, 4.6, 2.2)], [.8, go(0, 0)], [1.5, play('light_1')], [1.2, play('light_2')], [1.9, play('light_3')], [2.2, play('heavy_1')], [.8, go(0, 0)],
    [.6, upper('block')], [1.6, go(0, 1.8)], [1.6, go(1.8, 0)], [.7, upper('block_hit')], [1.3, a => { upper('block')(a); go(0, -1.6)(a); }], [.8, a => { a.c.animator.stopUpper(); go(-3, 0)(a); }], [1, go(2.2, 2.2)],
    [1.6, a => { go(0, 1.2)(a); a.c.showFlask(true); upper('drink')(a); }], [1, a => { a.c.showFlask(false); a.c.animator.stopUpper(); go(0, 0)(a); }], [.8, hit(1)], [1.4, play('hit_light')], [2, play('hit_heavy')], [1, go(0, 0)], [5.5, play('death')]],
  oswald: [[2, play('kneel')], [2.4, play('rise', { fade: .3 })], [1, go(0, 0)], [2.6, go(0, 1.15)], [1.6, go(1.1, 0)], [1.6, go(-1.1, 0)], [1.4, go(0, -1)], [1.6, go(0, 0, 1.6)], [.8, hit(1)], [10, play('mace_light')], [6.6, play('mace_heavy')], [3.6, play('circlet')], [4.2, play('stagger')], [3, play('roar')], [1, go(0, 0)], [4, play('death')]],
};
const cursor = new Map<Actor, { i: number; t: number }>();
function direct(dt: number) {
  for (const a of actors) {
    const s = SCRIPT[a.c.id]; let k = cursor.get(a); if (!k) { k = { i: -1, t: 0 }; cursor.set(a, k); } k.t -= dt;
    if (k.t <= 0) { k.i = (k.i + 1) % s.length; if (k.i === 0) { a.c.root.position.set(chars.length > 1 ? (a === actors[1] ? 1.6 : -1.1) : 0, 0, 0); a.c.root.rotation.y = 0; a.c.reset(); } k.t += s[k.i][0]; s[k.i][1](a); }
  }
}

/* -------------------------------------------------------------------- loop */
let running = !flag('manual') && !film && !q.has('t'), seq = flag('seq'), speed = num('speed', 1), look = flag('look'); const cpu: number[] = []; const lookP = new THREE.Vector3();
function step(dt: number) {
  clock += dt; frame++; if (seq) direct(dt); const f: Frame = { dt, realDt: dt, time: clock, frame };
  const t0 = performance.now();
  for (const a of actors) {
    const c = a.c, m = c.rootMotion, yaw = c.root.rotation.y += (a.turn + c.rootYaw / Math.max(dt, 1e-6) * (dt > 0 ? 1 : 0)) * dt, moving = !c.animator.clip;
    const wx = moving ? a.vx : 0, wz = moving ? a.vz : 0, ex = wx - a.x, ez = wz - a.z, e = Math.hypot(ex, ez), most = (c.id === 'oswald' ? CFG.boss.accel : wx || wz ? CFG.player.accel : CFG.player.brake) * dt, g = e > most ? most / e : 1; a.x += ex * g; a.z += ez * g;
    c.root.position.add(m); const s = Math.sin(yaw), k = Math.cos(yaw); c.root.position.x += (a.z * s - a.x * k) * dt; c.root.position.z += (a.z * k + a.x * s) * dt;
    if (a.loop && c.animator.clip === a.loop && c.animator.clipDone) c.animator.play(a.loop, { restart: true, fade: .15 });
    c.animator.setLocomotion(a.x, a.z); if (look) c.lookAt(lookP.copy(w.camera.position)); else c.lookAt(null); const sip = c.animator.clip === 'drink' || c.animator.upperClip === 'drink'; if (sip !== a.sip) { a.sip = sip; c.showFlask(sip); } c.update(f);
  }
  cpu.push(performance.now() - t0); if (cpu.length > 120) cpu.shift();
}
function render(dt = 0) { placeCamera(); debug.update(); draw({ dt, realDt: Math.max(dt, 1 / 60), time: clock, frame }); }
/** shows a clip at a fixed time */
function scrub(name: string, t: number) { for (const a of actors) if (a.c.animator.has(name)) { a.vx = a.vz = 0; a.c.animator.play(name, { fade: 0, restart: true, startAt: t, speed: 0 }); } for (let i = 0; i < 2; i++) step(1 / 60); render(); }

const loco = q.get('loco')?.split(',').map(Number); if (loco) for (const a of actors) { a.vx = loco[0]; a.vz = loco[1]; }
const start = q.get('clip'); if (start && !q.has('t')) for (const a of actors) if (a.c.animator.has(start)) { a.loop = q.get('once') ? null : start; a.c.animator.play(start, { fade: 0, restart: true, speed }); }
if (q.has('upper')) for (const a of actors) a.c.animator.play(q.get('upper')!, { layer: 'upper', fade: 0 });
if (start && q.has('t')) scrub(start, num('t', 0));

const stage = { THREE, w, chars, actors, debug, step(n = 1, dt = 1 / 60) { for (let i = 0; i < n; i++) step(dt); render(dt); }, scrub, render, play: (n: string, o = {}) => actors.forEach(a => a.c.animator.has(n) && a.c.animator.play(n, { restart: true, ...o })), set: (o: { vx?: number; vz?: number; turn?: number; look?: boolean; seq?: boolean; run?: boolean }) => { for (const a of actors) { a.vx = o.vx ?? a.vx; a.vz = o.vz ?? a.vz; a.turn = o.turn ?? a.turn; } look = o.look ?? look; seq = o.seq ?? seq; running = o.run ?? running; },
  cpu: () => { const s = [...cpu].sort((a, b) => a - b); return { median: s[s.length >> 1], p95: s[Math.floor(s.length * .95)] }; } };
(window as any).__stage = stage;

if (film) {
  const cv = $<HTMLCanvasElement>('film'), g = cv.getContext('2d')!; cv.width = innerWidth; cv.height = innerHeight; cv.style.display = 'block'; g.font = '11px ui-monospace,Menlo,monospace';
  const sub = Math.max(1, Math.round(gap * 60)), pre = Math.round(num('from', 0) * 60); for (let i = 0; i < pre; i++) step(1 / 60);
  const script = q.get('do') ? new Function('stage', 'i', q.get('do')!) : null;
  for (let i = 0; i < shots; i++) {
    script?.(stage, i); if (i) for (let k = 0; k < sub; k++) step(gap / sub); render();
    const x = (i % cols) * tileW, y = Math.floor(i / cols) * tileH; g.drawImage(canvas, x, y, tileW, tileH); g.fillStyle = '#ffd38a'; const a = chars[0].animator; g.fillText(`${(i * gap + num('from', 0)).toFixed(2)}${a.clip ? ` ${a.clip} ${a.clipTime.toFixed(2)}` : ''}`, x + 5, y + 14);
    if (i % 4 === 3) await new Promise(r => setTimeout(r));
  }
  (window as any).__ready = true;
} else if (flag('check')) {
  const { runChecks } = await import('./characters.checks'); const out = $('report'); out.style.display = 'block'; out.textContent = 'running ...';
  const res = await runChecks(q.get('only')); out.innerHTML = res.map(r => `<span class="${r.ok ? 'ok' : 'bad'}">${r.ok ? 'ok  ' : 'FAIL'}</span> ${r.name}\n     ${r.info}`).join('\n'); (window as any).__checks = res; (window as any).__ready = true;
} else {
  panel(); let last = 0, n = 0;
  w.renderer.setAnimationLoop((now: number) => { const dt = last ? Math.min((now - last) / 1000, .1) : 1 / 60; last = now; if (running) step(dt * speed); if (!flag('manual') || n < 4) render(dt); if (n % 6 === 0) readout(); if (++n === 4) (window as any).__ready = true; });
}

/* ------------------------------------------------------------------- panel */
function panel() {
  if (ui.style.display === 'none') return; const names = [...new Set(chars.flatMap(c => [...c.clips.keys()]))];
  ui.innerHTML = `<label>character <select id="who">${['knight', 'oswald', 'both'].map(x => `<option${x === id ? ' selected' : ''}>${x}</option>`).join('')}</select></label>
    <h1>sequence</h1><button id="seq">scripted loop</button><button id="style">retro</button><button id="look">look at me</button>
    <h1>clip</h1><div id="clips">${names.map(n => `<button data-c="${n}">${n}</button>`).join('')}</div><input type="range" id="scrub" min="0" max="1" step="0.001" value="0"><button id="run">pause</button><button id="walk">locomotion</button>
    <h1>walk (right, forward, turn)</h1><input type="range" id="vx" min="-4" max="4" step=".1" value="0"><input type="range" id="vz" min="-3" max="5" step=".1" value="0"><input type="range" id="turn" min="-6" max="6" step=".1" value="0">
    <h1>speed</h1><input type="range" id="speed" min="0" max="2" step=".05" value="${speed}">
    <h1>overlay</h1><button data-u="block">block</button><button data-u="block_hit">block hit</button><button data-u="drink">drink</button><button id="noup">none</button><button id="flinch">flinch</button>
    <h1>show</h1>${['helpers', 'weapon', 'colliders', 'cloth', 'feet', 'bones'].map(d => `<label><input type="checkbox" data-d="${d}"${debug.show[d] ? ' checked' : ''}>${d}</label>`).join('')}
    <h1>state</h1><div id="read"></div><h1>events</h1><div id="log"></div>`;
  let clip = start ?? names[0]; const on = (i: string, f: () => void) => { $(i).onclick = f; }, val = (i: string) => Number($<HTMLInputElement>(i).value);
  $<HTMLSelectElement>('who').onchange = e => { q.set('id', (e.target as HTMLSelectElement).value); location.search = q.toString(); };
  ui.querySelectorAll<HTMLButtonElement>('[data-c]').forEach(b => { b.onclick = () => { clip = b.dataset.c!; seq = false; running = true; for (const a of actors) if (a.c.animator.has(clip)) { a.loop = clip; a.vx = a.vz = a.turn = 0; a.c.animator.play(clip, { restart: true }); } }; });
  ui.querySelectorAll<HTMLButtonElement>('[data-u]').forEach(b => { b.onclick = () => actors.forEach(a => a.c.animator.has(b.dataset.u!) && a.c.animator.play(b.dataset.u!, { layer: 'upper', restart: true })); });
  ui.querySelectorAll<HTMLInputElement>('[data-d]').forEach(b => { b.onchange = () => { debug.show[b.dataset.d!] = b.checked; }; });
  $('scrub').oninput = () => { running = seq = false; const c = chars.find(x => x.clips.has(clip)); if (c) scrub(clip, val('scrub') * c.animator.meta(clip).duration); };
  on('run', () => { running = !running; if (running) for (const a of actors) if (a.c.animator.clip) a.c.animator.play(a.c.animator.clip, { restart: true, fade: 0, startAt: a.c.animator.clipTime }); }); on('seq', () => { seq = !seq; running = true; cursor.clear(); }); on('look', () => { look = !look; });
  on('style', () => { for (const c of chars) c.setStyle(c.style === 'retro' ? 'souls' : 'retro'); w.render.setStyle(chars[0].style); }); on('walk', () => { running = true; for (const a of actors) { a.loop = null; a.c.animator.toLocomotion(); } });
  for (const k of ['vx', 'vz', 'turn'] as const) $(k).oninput = () => { running = true; for (const a of actors) { a[k] = val(k); a.loop = null; a.c.animator.toLocomotion(); } }; $('speed').oninput = () => { speed = val('speed'); };
  on('noup', () => actors.forEach(a => a.c.animator.stopUpper())); on('flinch', () => actors.forEach(hit(1)));
}
function readout() {
  if (ui.style.display === 'none' || !$('read')) return; $('log').textContent = log.join('\n'); const c = stage.cpu();
  $('read').textContent = `cpu ${c.median?.toFixed(3)} ms  p95 ${c.p95?.toFixed(3)}\n` + chars.map(x => { const m = x.animator.mix(), f = x.body.footState(); return `${x.id}\n ${m.full.map(v => `${v.name} ${v.w.toFixed(2)} @${v.t.toFixed(2)}`).join('\n ')}\n up ${m.upper.map(v => `${v.name} ${v.w.toFixed(2)}`).join(' | ')}\n ${m.ways.filter(v => v.w > .01).map(v => `${v.name} ${v.w.toFixed(2)}`).join('  ')}\n phase ${(m.phase % 1).toFixed(2)} pace ${m.pace.toFixed(2)} stretch ${x.animator.stretch.toFixed(2)}\n feet ${f.map(v => `${v.mode} ${v.off.toFixed(2)}`).join('  ')}`; }).join('\n');
  document.getElementById('seq')?.classList.toggle('on', seq); document.getElementById('look')?.classList.toggle('on', look); document.getElementById('style')?.classList.toggle('on', chars[0].style === 'retro');
}
