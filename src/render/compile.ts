/**
 * Shaders before they are needed. A frame itself says what it needs: it is run with another `render` that compiles instead of drawing. So shadow maps, both passes of the scene and every
 * full-screen pass are covered, and nobody has to keep a second list of them. three collects all it wants to know inside that call. What a look changes for its frame (materials, layers,
 * targets) is back in place before anything else happens, so the title can be drawn while the other look is still being compiled.
 */
import * as THREE from 'three/webgpu';

/** pipelines the driver was asked for since the page was opened, and those that are ready */
export const made = { asked: 0, ready: 0 };
/** How many the driver may work on at the same time. The page itself needs its compiler too, for every new kind of text or shadow: behind a long queue of ours it stands still for seconds */
let lanes = 6;
const waiting: (() => void)[] = [];
/** Puts the counter and the gate in front of the driver, no other place sees all pipelines. Call once, before anything is compiled */
export function watchPipelines(r: THREE.WebGPURenderer): void {
  const device = (r.backend as any).device as { createRenderPipelineAsync(d: { multisample: object }): Promise<unknown> }, create = device.createRenderPipelineAsync;
  device.createRenderPipelineAsync = async d => {
    made.asked++;
    if (made.asked - made.ready > lanes) {
      d = { ...d, multisample: { ...d.multisample } }; // three fills the same description again for the next one
      await new Promise<void>(go => waiting.push(go));
    }
    try { return await create.call(device, d); } finally {
      made.ready++;
      waiting.shift()?.();
    }
  };
}

/** lets the page draw. The clock is for hidden tabs, they get no frames */
const nextFrame = (): Promise<void> => new Promise(go => {
  requestAnimationFrame(() => setTimeout(go));
  setTimeout(go, 100);
});

/** a model that stands in the scene already but still wears what came out of its file */
const undressed = (o: THREE.Object3D): boolean => (o as THREE.Mesh).isMesh && [(o as THREE.Mesh).material].flat().some(m => !(m as THREE.NodeMaterial).isNodeMaterial);

/** Runs `f` with everything in the scene visible and nothing culled: what stands behind the camera or waits for its moment must not stop the game when it comes. */
export function everything(scene: THREE.Object3D, f: () => void): void {
  const turned: THREE.Object3D[] = [], culled: THREE.Object3D[] = [];
  scene.traverse(o => {
    if (o.visible === undressed(o)) { o.visible = !o.visible; turned.push(o); }
    if (o.frustumCulled) { o.frustumCulled = false; culled.push(o); }
  });
  try { f(); } finally {
    for (const o of turned) o.visible = !o.visible;
    for (const o of culled) o.frustumCulled = true;
  }
}

/** Compiles all that `frame` would draw. It is run many times, once for every different call of `render` in it. `gently`: one thing after the other in short slices, for the time when somebody is looking */
export async function compileFrame(r: THREE.WebGPURenderer, frame: () => void, gently = false): Promise<void> {
  const draw = r.render, instead = (f: (scene: THREE.Object3D, camera: THREE.Camera) => void): void => {
    r.render = f as typeof r.render;
    try { frame(); } finally { r.render = draw; }
  };
  // a pass that is drawn again and again (blurs, faces of a cube) is compiled once
  const seen = new Set<string>(), todo: number[] = [];
  let calls = 0;
  instead(scene => {
    const m = (scene as THREE.Mesh).material as THREE.Material | undefined, t = r.getRenderTarget()?.texture, key = m ? `${m.uuid} ${t?.format} ${t?.type}` : String(calls);
    if (!seen.has(key)) todo.push(calls);
    seen.add(key);
    calls++;
  });

  const jobs: Promise<void>[] = [];
  let slice = performance.now();
  if (gently) lanes = 3;
  for (const k of todo) {
    let i = 0, pass: THREE.NodeMaterial | null = null, vertex: unknown = null;
    instead((scene, camera) => {
      if (i++ !== k) return;
      if ((scene as THREE.QuadMesh).isQuadMesh) vertex = (pass = (scene as THREE.QuadMesh).material as THREE.NodeMaterial).vertexNode;
      const target = r.getRenderTarget(), depth = r.depth;
      if (target) r.depth = target.depthBuffer; // compileAsync would expect a depth buffer everywhere
      jobs.push(r.compileAsync(scene, camera));
      r.depth = depth;
    });
    // three lends this node to a full-screen material only for the moment in which it is drawn, without it the material counts as another one
    if (pass) (pass as THREE.NodeMaterial).vertexNode = vertex as any;
    else if (gently) await jobs[jobs.length - 1];
    if (performance.now() - slice > 8) { await nextFrame(); slice = performance.now(); }
  }
  await Promise.all(jobs);
  if (gently) lanes = 6;
}
