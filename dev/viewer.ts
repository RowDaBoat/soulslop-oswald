/**
 * Look at any GLB in the real engine: the game's own pipelines, materials and lights.
 *
 *  ?model=/assets/x.glb &anims=/assets/anims/x.glb &clip=name &t=seconds
 *  &view=front|q|ql|side|back|bq|top|low &zoom=1 &y=0..1 (look-at height) &spin=1 &play=1
 *  &style=souls|retro
 *  &light=studio (default, even light) | dungeon (dark, warm key and cold rim) | arena (a spot in the real room, &at=x,z &yaw=degrees &size=1)
 *  &stage=1     no model: the real room with both characters facing each other. &kclip= &oclip= &kt= &ot= pick poses, &kpos=x,z &opos=x,z places them,
 *               &kmodel= &omodel= take other models, &kscale= &oscale= other sizes
 *  &cam=x,y,z,tx,ty,tz  free camera (then &fov=, default 55 like the game)
 *  &env=url/    other folder for arena.json and its files
 *  &scale= &quality= &aa=  as in the game
 *
 *  F1 swaps the look. In the page:
 *    __viewer.frames(n)   draws n frames right now without waiting for the screen: quick also on a busy machine
 *    __viewer.shot()      the picture as PNG data URL
 *    __viewer             { w, stack, root, cam, rig, env, THREE, mixers }      __info = numbers about the model
 */
import * as THREE from 'three/webgpu';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import { RoomEnvironment } from 'three/addons/environments/RoomEnvironment.js';
import { MeshoptDecoder } from 'three/addons/libs/meshopt_decoder.module.js';
import { loadArena } from '../src/arena';
import { EventBus } from '../src/core/events';
import type { TorchDef, World } from '../src/core/types';
import { createRenderStack } from '../src/render';
import { env } from '../src/render/env';
import { rig } from '../src/render/rig';

const q = new URLSearchParams(location.search), page = window as any;
const num = (k: string, d: number): number => Number(q.get(k) ?? d);
const list = (k: string, d: number[]): number[] => q.get(k)?.split(',').map(Number) ?? d;
const stage = q.has('stage'), light = stage ? 'arena' : q.get('light') ?? 'studio', free = stage || q.has('cam');

const stack = createRenderStack(), renderer = stack.createRenderer!();
document.body.append(renderer.domElement);
await renderer.init();
renderer.frameAutoUpdate = false; // like the game: draw() announces each frame itself
const scene = new THREE.Scene(), cam = new THREE.PerspectiveCamera(num('fov', free ? 55 : 30), innerWidth / innerHeight, .05, 200);
const w = { renderer, scene, camera: cam, events: new EventBus(), render: stack, flow: 'fight', style: 'souls', paused: false, device: 'mouse' } as unknown as World;
await stack.init(w);
performance.mark('stack');

/* ------------------------------------------------------------ what to look at */

const gltf = new GLTFLoader();
gltf.setMeshoptDecoder(MeshoptDecoder);
const mixers: THREE.AnimationMixer[] = [];
interface Actor { root: THREE.Group; model: THREE.Object3D; clips: THREE.AnimationClip[] }
async function load(url: string, anims: string | null, clip: string | null, t: number): Promise<Actor> {
  const g = await gltf.loadAsync(url), clips = anims ? (await gltf.loadAsync(anims)).animations : g.animations, root = new THREE.Group();
  g.scene.traverse(o => { o.frustumCulled = false; });
  root.add(g.scene);
  if (clip) {
    const c = clips.find(x => x.name === clip);
    if (!c) console.error(`no clip ${clip} in ${clips.map(x => x.name).join(' ')}`);
    else {
      const m = new THREE.AnimationMixer(g.scene);
      m.clipAction(c).play();
      m.setTime(t);
      mixers.push(m);
    }
  }
  return { root, model: g.scene, clips };
}
/** one of the two characters of the stage, with the game's own files unless another model is given */
const actor = (who: 'knight' | 'oswald', k: 'k' | 'o'): Promise<Actor> => {
  const other = q.get(k + 'model');
  return other ? load(other, null, null, 0) : load(`/assets/characters/${who}.glb`, `/assets/anims/${who}.glb`, q.get(k + 'clip') ?? 'idle', num(k + 't', .3));
};

if (light === 'arena') w.arena = await loadArena(w, q.get('env') || undefined);
performance.mark('arena');
let subject: Actor;
if (stage) {
  const [knight, oswald] = await Promise.all([actor('knight', 'k'), actor('oswald', 'o')]), [kx, kz] = list('kpos', [0, -2.4]), [ox, oz] = list('opos', [0, 1.7]);
  knight.root.position.set(kx, 0, kz);
  oswald.root.position.set(ox, 0, oz);
  knight.root.rotation.y = Math.atan2(ox - kx, oz - kz);
  oswald.root.rotation.y = knight.root.rotation.y + Math.PI;
  knight.root.scale.setScalar(num('kscale', 1));
  oswald.root.scale.setScalar(num('oscale', 2));
  for (const c of [knight, oswald]) {
    scene.add(c.root);
    c.root.updateMatrixWorld(true);
    stack.adopt(c.model, 'character');
  }
  subject = knight;
} else {
  subject = await load(q.get('model') ?? '/assets/characters/knight.glb', q.get('anims'), q.get('clip'), num('t', 0));
  if (light === 'arena') {
    const [x, z] = list('at', [0, 0]);
    subject.root.position.set(x, 0, z);
    subject.root.rotation.y = num('yaw', 0) * Math.PI / 180;
    subject.root.scale.setScalar(num('size', 1));
  }
  scene.add(subject.root);
  subject.root.updateMatrixWorld(true);
  stack.adopt(subject.model, 'character');
}
performance.mark('models');

const root = subject.root, box = new THREE.Box3();
root.updateMatrixWorld(true);
root.traverse(o => {
  const m = o as THREE.SkinnedMesh;
  if (m.isSkinnedMesh) { m.computeBoundingBox(); box.union(m.boundingBox!.clone().applyMatrix4(m.matrixWorld)); }
  else if (m.isMesh) box.expandByObject(m);
});
const size = box.getSize(new THREE.Vector3()), middle = box.getCenter(new THREE.Vector3());
middle.y = box.min.y + size.y * num('y', .5);

/* --------------------------------------------------------------------- light */

/** a studio built from the same lights the game has, scaled to the model */
function studio(dark: boolean): void {
  const S = size.y, at = (x: number, y: number, z: number): THREE.Vector3 => new THREE.Vector3(x, y, z).multiplyScalar(S).add(middle);
  const lamp = (x: number, y: number, z: number, color: [number, number, number], lux: number): TorchDef => {
    const p = at(x, y, z);
    return { pos: [p.x, p.y, p.z], color, intensity: lux * p.distanceToSquared(middle), range: 60 * S, kind: 'wall', group: 0 };
  };
  Object.assign(rig.fireLook, { reach: 1, gain: 1, green: 1, blue: 1 });
  rig.setTorches(dark
    ? [lamp(-1.1, .5, 1.2, [1, .56, .22], 8), lamp(1.7, .1, -.6, [1, .5, .18], 3)]
    : [lamp(1.6, .3, 1.2, [.86, .93, 1], 2.2), lamp(0, 1.2, -1.8, [.8, .9, 1], 2.4)]);
  rig.moonGain = 1;
  rig.setMoon({
    pos: (dark ? at(2.2, 2.42, -2.75) : at(-1.98, 2.75, 2.2)).toArray(), target: middle.toArray(),
    color: dark ? [.55, .7, 1] : [1, .97, .92], intensity: dark ? 7 : 5,
  });
  const white = new THREE.DataTexture(new Uint8Array([255]), 1, 1, THREE.RedFormat), e = size.length() * .56, sun = rig.moon.cam as THREE.OrthographicCamera;
  white.needsUpdate = true;
  rig.cookieTex.value = white; // no vault, no hole
  rig.fitCookie(1e4);
  Object.assign(rig.beam, { minX: -e, maxX: e, minY: -e, maxY: e });
  rig.fitShadow(0);
  sun.near = .01;
  sun.far = S * 6 + 2;
  sun.updateProjectionMatrix();
  rig.skyCol.value.set(0, 0, 0);
  rig.steady = true;
  const air = stack.souls.air;
  air.beam.value = air.halo.value = air.haze.value = 0;
  air.hazeColor.value.set(0, 0, 0);
  env.set(new THREE.PMREMGenerator(renderer).fromScene(new RoomEnvironment(), .04).texture);
  env.intensity.value = dark ? .2 : .95;
  env.boxMin.value.setScalar(-1e4);
  env.boxMax.value.setScalar(1e4);
  stack.setBackground(dark ? 0x0c1118 : 0x5b6068);
}
if (light !== 'arena') studio(light === 'dungeon');

/* -------------------------------------------------------------------- camera */

const VIEWS: Record<string, [number, number, number]> = {
  front: [0, .06, 1], q: [-.72, .28, 1], ql: [.72, .28, 1], side: [-1, .05, 0], back: [0, .12, -1], bq: [.72, .3, -1], top: [0, 1, .02], low: [-.5, -.2, 1],
};
if (free) {
  const [x, y, z, tx, ty, tz] = list('cam', [1.9, 1.75, -7.2, -.15, 1.55, 0]);
  cam.position.set(x, y, z);
  cam.lookAt(tx, ty, tz);
} else {
  const dir = new THREE.Vector3(...(VIEWS[q.get('view') ?? 'q'] ?? VIEWS.q)).normalize(), half = Math.max(size.y, Math.max(size.x, size.z) / cam.aspect) / 2;
  if (light === 'arena') dir.applyAxisAngle(new THREE.Vector3(0, 1, 0), root.rotation.y);
  cam.position.copy(middle).addScaledVector(dir, half / Math.tan(cam.fov / 2 * Math.PI / 180) * 1.12 / num('zoom', 1));
  cam.lookAt(middle);
}
const fit = (): void => stack.resize(innerWidth, innerHeight);
addEventListener('resize', fit);
fit();
const setStyle = (s: 'souls' | 'retro'): void => { w.style = s; stack.setStyle(s); };
if (q.get('style') === 'retro') setStyle('retro');
addEventListener('keydown', e => {
  if (e.key !== 'F1') return;
  e.preventDefault();
  setStyle(stack.style === 'souls' ? 'retro' : 'souls');
});

/* ---------------------------------------------------------------------- loop */

if (q.get('precompile') !== '0') await stack.precompile(); // F1 works at once, and other pages in the same browser are not held up by shaders compiled one by one
performance.mark('precompile');
rig.settle();
let frame = 0, time = 0, held = false;
function draw(dt: number): void {
  const f = { dt, realDt: dt, time: time += dt, frame: frame++ };
  renderer.updateFrame(dt);
  if (q.get('spin')) root.rotation.y += dt;
  if (q.get('play')) for (const m of mixers) m.update(dt);
  w.arena?.update(f);
  page.__viewer.tick?.(f);
  stack.render(f);
}
const queue = (renderer.backend as unknown as { device: GPUDevice }).device.queue;
async function frames(n: number, dt = 1 / 60): Promise<void> {
  held = true;
  try {
    for (let i = 0; i < n; i++) {
      draw(dt);
      if (i % 4 === 3) await queue.onSubmittedWorkDone();
    }
    await queue.onSubmittedWorkDone();
  } finally { held = false; }
}
/** a canvas can only be read in the same task that drew it */
const shot = (): string => { draw(0); return renderer.domElement.toDataURL('image/png'); };
page.__viewer = { w, stack, root, cam, rig, env, THREE, mixers, frames, shot };

await frames(num('settle', light === 'arena' ? 24 : 12));
let tri = 0, mesh = 0;
root.traverse(o => {
  const g = (o as THREE.Mesh).isMesh && (o as THREE.Mesh).geometry;
  if (g) { mesh++; tri += (g.index?.count ?? g.attributes.position.count) / 3; }
});
page.__info = { tri, mesh, clips: subject.clips.map(x => `${x.name}:${x.duration.toFixed(2)}`), size: size.toArray().map(x => +x.toFixed(3)) };
performance.mark('ready');

const timer = new THREE.Timer();
renderer.setAnimationLoop(ts => {
  timer.update(ts);
  if (!held) draw(Math.min(timer.getDelta(), .05));
  page.__ready = true; // from now on a normal screenshot shows a picture too
});
