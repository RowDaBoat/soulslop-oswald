/**
 * The room at runtime: loads the dungeon with its baked light, sets up torches, moon and reflections, answers collision questions, moves the gate and
 * hides the side of the room the camera stands behind.
 */
import * as THREE from 'three/webgpu';
import { GLTFLoader, type GLTF } from 'three/addons/loaders/GLTFLoader.js';
import { HDRLoader } from 'three/addons/loaders/HDRLoader.js';
import { MeshoptDecoder } from 'three/addons/libs/meshopt_decoder.module.js';
import type { ArenaData, Frame, IArena, World } from '../core/types';
import { env } from '../render/env';
import { baked } from '../render/materials/arena';
import { rig } from '../render/rig';
import { captureBeam, captureWater } from './beam';
import { Cutaway } from './cutaway';

/** The room is nothing without any one of its files: say which one is missing. The start of the game turns this into a message for the player */
async function need<T>(load: { loadAsync(url: string): Promise<unknown> }, url: string): Promise<T> {
  try {
    return await load.loadAsync(url) as T;
  } catch (e) {
    throw new Error(`the room cannot be built, ${url} is missing or broken${e instanceof Error ? ` (${e.message})` : ''}`);
  }
}

const lightmap = (t: THREE.Texture): THREE.Texture => {
  t.colorSpace = THREE.NoColorSpace;
  t.flipY = false;
  t.generateMipmaps = false;
  t.minFilter = t.magFilter = THREE.LinearFilter;
  t.channel = 1;
  t.needsUpdate = true;
  return t;
};

/** half planes of a convex polygon, normals pointing inwards */
interface Edge { nx: number; nz: number; d: number }
const edges = (points: [number, number][]): Edge[] => {
  const n = points.length, cx = points.reduce((a, p) => a + p[0], 0) / n, cz = points.reduce((a, p) => a + p[1], 0) / n;
  return points.map((a, i) => {
    const b = points[(i + 1) % n], l = Math.hypot(b[0] - a[0], b[1] - a[1]);
    let nx = (b[1] - a[1]) / l, nz = (a[0] - b[0]) / l;
    if ((cx - a[0]) * nx + (cz - a[1]) * nz < 0) { nx = -nx; nz = -nz; }
    return { nx, nz, d: a[0] * nx + a[1] * nz };
  });
};

/** The portcullis. Modelled open or closed, both work: closed is where its lowest point touches the floor. */
class Gate {
  private readonly closed: number; private readonly height: number;
  private at = 0; private want = 0; private speed = 0;
  constructor(private readonly node: THREE.Object3D) {
    const low = new THREE.Box3().setFromObject(node).min.y;
    this.closed = node.position.y - Math.max(0, low - .02);
    this.height = Number(node.userData.openHeight) || 3.1;
    this.place();
  }
  move(open: boolean): void { this.want = open ? 1 : 0; this.speed = 0; }
  update(dt: number): void {
    if (this.at === this.want && !this.speed) return;
    if (this.want) this.at = Math.min(1, this.at + dt / 1.7); // winched up, slow at both ends
    else { // falls, bounces once
      this.speed += dt * 7;
      this.at -= this.speed * dt;
      if (this.at <= 0) { this.at = 0; this.speed = this.speed > 1.2 ? this.speed * -.16 : 0; }
    }
    this.place();
  }
  private place(): void {
    const k = this.want ? this.at * this.at * (3 - 2 * this.at) : this.at;
    this.node.position.y = this.closed + k * this.height;
    this.node.updateMatrix();
    this.node.updateMatrixWorld(true);
  }
}

/** The open sky over the hole in the vault. Added after the pictures from above are taken, there it would stand between the moon and the floor. */
function addSky(group: THREE.Object3D): void {
  const m = new THREE.MeshStandardMaterial(), sky = new THREE.Mesh(new THREE.CircleGeometry(18, 24).rotateX(Math.PI / 2).translate(0, 17, 0), m);
  m.name = 'env_sky_above';
  sky.name = 'Sky';
  group.add(sky);
  sky.updateMatrixWorld(true);
}

/** `base`: folder of arena.json, dungeon.glb, lm_direct.webp, lm_indirect.hdr and reflection.hdr */
export async function loadArena(w: World, base = `${import.meta.env.BASE_URL}assets/env/`): Promise<IArena> {
  const [data, room, direct, indirect, reflection] = await Promise.all([
    need<ArenaData>(new THREE.FileLoader().setResponseType('json'), base + 'arena.json'),
    need<GLTF>(new GLTFLoader().setMeshoptDecoder(MeshoptDecoder), base + 'dungeon.glb'),
    need<ImageBitmap>(new THREE.ImageBitmapLoader(), base + 'lm_direct.webp'), // unpacked beside the main thread, its pixels are given back after the upload
    need<THREE.Texture>(new HDRLoader(), base + 'lm_indirect.hdr'),
    need<THREE.Texture>(new HDRLoader(), base + 'reflection.hdr'),
  ]);
  baked.direct = lightmap(new THREE.Texture(direct));
  baked.indirect = lightmap(indirect);

  const group = new THREE.Group();
  group.name = 'Arena';
  group.add(room.scene);
  w.scene.add(group);
  group.updateMatrixWorld(true);
  const cut = new Cutaway(room.scene, data.cameraHull);
  rig.setTorches(data.torches);
  rig.setMoon(data.moon);

  const hx = Math.max(...data.cameraHull.map(p => Math.abs(p[0]))), hz = Math.max(...data.cameraHull.map(p => Math.abs(p[1])));
  env.boxMin.value.set(-hx, 0, -hz);
  env.boxMax.value.set(hx, 11.5, hz);
  captureWater(w.renderer, group);
  await captureBeam(w.renderer, group);
  addSky(group);
  w.render.adopt(group, 'arena');
  env.fromEquirect(w.renderer, reflection);

  const door = group.getObjectByName('Gate') ?? group.getObjectByName('Portcullis'), gate = door ? new Gate(door) : null;
  w.events?.on('gate', e => gate?.move(e.open));
  // static from here on: no matrix work per frame
  group.traverse(o => { o.matrixAutoUpdate = false; });
  group.matrixWorldAutoUpdate = false;

  const floor = edges(data.floor);
  return {
    data, group,
    setStyle() {},
    update(f: Frame) {
      gate?.update(f.dt);
      cut.update(w.camera.position, (w.camRig?.mode ?? 'cinematic') === 'cinematic', f.realDt);
    },
    isCut: (x, z) => cut.darkAt(x, z) > .5,
    darkAt: (x, z) => cut.darkAt(x, z),
    collide(p, r) {
      let hit = false;
      for (const e of floor) {
        const d = p.x * e.nx + p.z * e.nz - e.d - r;
        if (d < 0) { p.x -= e.nx * d; p.z -= e.nz * d; hit = true; }
      }
      for (const c of data.colliders) {
        const dx = p.x - c.x, dz = p.z - c.z, l = Math.hypot(dx, dz), m = c.r + r;
        if (l < m && l > 1e-5) { p.x = c.x + dx / l * m; p.z = c.z + dz / l * m; hit = true; }
      }
      return hit;
    },
  };
}
