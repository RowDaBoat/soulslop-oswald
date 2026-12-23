/** Pictures of the room from above, taken once at load: which part of the moonlight comes through the hole in the vault, and where water stands on the floor. */
import * as THREE from 'three/webgpu';
import { makeRT, Pass, quadUV } from '../render/gpu';
import { baked } from '../render/materials/arena';
import { rig } from '../render/rig';
import { Fn, float, positionWorld, texture, vec2, vec4 } from '../render/tsl';

/** draws `group` alone with one flat material */
function shoot(r: THREE.WebGPURenderer, group: THREE.Object3D, cam: THREE.Camera, target: THREE.RenderTarget, node: any, clear: number, visible?: (m: THREE.Mesh) => boolean): void {
  const mat = new THREE.NodeMaterial(), scene = new THREE.Scene(), parent = group.parent, hidden: THREE.Object3D[] = [];
  mat.side = THREE.DoubleSide;
  mat.blending = THREE.NoBlending;
  mat.fragmentNode = vec4(node, 0, 0, 1);
  scene.overrideMaterial = mat;
  scene.add(group);
  if (visible) group.traverse(o => { if ((o as THREE.Mesh).isMesh && o.visible && !visible(o as THREE.Mesh)) { o.visible = false; hidden.push(o); } });
  const old = r.getRenderTarget(), color = r.getClearColor(new THREE.Color()), alpha = r.getClearAlpha();
  r.setClearColor(new THREE.Color(clear, clear, clear), 1);
  r.setRenderTarget(target);
  r.render(scene, cam);
  r.setRenderTarget(old);
  r.setClearColor(color, alpha);
  for (const o of hidden) o.visible = true;
  parent?.add(group);
  mat.dispose();
}

const N = 512, HALF = 6, STEP = 2 * HALF / N;

interface Spot { x0: number; x1: number; y0: number; y1: number; /** sum of brightness, weighted middle, standard deviation */ sum: number; x: number; y: number; sx: number; sy: number }
/** the largest connected bright area. Slivers of light that leak past the walls would otherwise blow up the box around it */
function largestSpot(at: (x: number, y: number) => number): Spot {
  const seen = new Uint8Array(N * N), stack = new Int32Array(N * N);
  let best: Spot = { x0: 0, x1: 0, y0: 0, y1: 0, sum: 0, x: 0, y: 0, sx: 0, sy: 0 };
  for (let start = 0; start < N * N; start++) {
    if (seen[start] || at(start % N, start / N | 0) < 24) continue;
    const s: Spot = { x0: N, x1: 0, y0: N, y1: 0, sum: 0, x: 0, y: 0, sx: 0, sy: 0 };
    let n = 1, xx = 0, yy = 0;
    stack[0] = start;
    seen[start] = 1;
    while (n) {
      const i = stack[--n], x = i % N, y = i / N | 0, v = at(x, y);
      s.x0 = Math.min(s.x0, x); s.x1 = Math.max(s.x1, x); s.y0 = Math.min(s.y0, y); s.y1 = Math.max(s.y1, y);
      s.sum += v; s.x += v * x; s.y += v * y; xx += v * x * x; yy += v * y * y;
      for (let k = 0; k < 4; k++) {
        const u = x + (k === 0 ? 1 : k === 1 ? -1 : 0), w = y + (k === 2 ? 1 : k === 3 ? -1 : 0), j = w * N + u;
        if (u < 0 || w < 0 || u >= N || w >= N || seen[j] || at(u, w) < 24) continue;
        seen[j] = 1;
        stack[n++] = j;
      }
    }
    if (s.sum <= best.sum) continue;
    s.x /= s.sum; s.y /= s.sum;
    s.sx = Math.sqrt(Math.max(1, xx / s.sum - s.x * s.x)); s.sy = Math.sqrt(Math.max(1, yy / s.sum - s.y * s.y));
    best = s;
  }
  return best;
}

/** The outline of the hole becomes a soft stencil for the moonlight on moving things and in the air, and tells how small the moon's shadow map may be. */
export async function captureBeam(r: THREE.WebGPURenderer, group: THREE.Object3D): Promise<boolean> {
  const cam = new THREE.OrthographicCamera(-HALF, HALF, HALF, -HALF, .5, 40), moon = rig.moon.cam;
  cam.position.copy(moon.position);
  cam.quaternion.copy(moon.quaternion);
  cam.updateMatrixWorld(true);
  const flat = { format: THREE.RedFormat, type: THREE.UnsignedByteType } as const;
  const raw = makeRT('beam', { ...flat, depth: true }), half = makeRT('beam x', flat), done = makeRT('beam xy', flat);
  for (const t of [raw, half, done]) t.setSize(N, N);
  // white where the first thing that the light meets is low: floor, rubble, foot of a pier
  shoot(r, group, cam, raw, positionWorld.y.lessThan(4.6).select(float(1), float(0)), 1);

  const blur = (src: THREE.Texture, x: number, y: number) => Fn(() => {
    let sum: any = float(0), all = 0;
    for (let k = -6; k <= 6; k++) { const g = Math.exp(-k * k / 14); sum = sum.add(texture(src).sample(quadUV.add(vec2(x * k / N, y * k / N))).level(0).r.mul(g)); all += g; }
    return vec4(sum.div(all), 0, 0, 1);
  })();
  new Pass('beam blur x', blur(raw.texture, 1, 0)).render(r, half);
  new Pass('beam blur y', blur(half.texture, 0, 1)).render(r, done);

  const d = await r.readRenderTargetPixelsAsync(done, 0, 0, N, N) as Uint8Array, stride = Math.ceil(N / 256) * 256;
  raw.dispose();
  half.dispose();
  const hole = largestSpot((x, y) => d[y * stride + x]), open = hole.sum / 255 * STEP * STEP, found = open > .5 && open < 90;
  if (found) {
    const X = (x: number) => x * STEP - HALF, Y = (y: number) => HALF - y * STEP, b = rig.beam, pad = .4;
    b.minX = X(hole.x0) - pad; b.maxX = X(hole.x1 + 1) + pad; b.minY = Y(hole.y1 + 1) - pad; b.maxY = Y(hole.y0) + pad;
    b.x = X(hole.x + .5); b.y = Y(hole.y + .5); b.rx = hole.sx * 2 * STEP; b.ry = hole.sy * 2 * STEP;
    rig.cookieTex.value = done.texture;
    // the hole itself: follow the middle of the beam up to the vault
    const p = new THREE.Vector3(b.x, b.y, 0).applyMatrix4(cam.matrixWorld), dir = rig.moonDir.value as THREE.Vector3;
    rig.skyPos.value.copy(p.addScaledVector(dir, (11 - p.y) / dir.y));
  } else {
    done.dispose();
    console.info(`arena: no usable hole in the vault (${open.toFixed(1)} m2 open), using a round one`);
  }
  rig.fitShadow();
  return found;
}

/** Flat water meshes are never drawn. Their height goes into a map that the floor compares itself with, so a puddle ends exactly at every stone. */
export function captureWater(r: THREE.WebGPURenderer, group: THREE.Object3D): void {
  const water: THREE.Mesh[] = [], box = new THREE.Box3();
  group.traverse(o => { const m = o as THREE.Mesh; if (m.isMesh && /water/i.test((m.material as THREE.Material).name ?? '')) { water.push(m); box.expandByObject(m); } });
  if (!water.length) return;
  box.expandByScalar(.3);
  const w = box.max.x - box.min.x, h = box.max.z - box.min.z, k = Math.min(40, 1024 / Math.max(w, h));
  const map = makeRT('water level', { format: THREE.RedFormat, type: THREE.HalfFloatType, depth: true });
  map.setSize(Math.ceil(w * k), Math.ceil(h * k));
  const cam = new THREE.OrthographicCamera(-w / 2, w / 2, h / 2, -h / 2, .1, 60);
  cam.position.set((box.min.x + box.max.x) / 2, 40, (box.min.z + box.max.z) / 2);
  cam.up.set(0, 0, -1);
  cam.lookAt(cam.position.x, 0, cam.position.z);
  cam.updateMatrixWorld(true);
  shoot(r, group, cam, map, positionWorld.y, -100, m => water.includes(m));
  baked.water.value = map.texture;
  baked.waterArea.value.set(box.min.x, box.min.z, w, h);
  for (const m of water) m.removeFromParent();
}
