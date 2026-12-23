/** Loading: one shared GLTFLoader, one download per file, and copies that share geometry, textures and a single skeleton per skin. */
import * as THREE from 'three/webgpu';
import { GLTFLoader, type GLTF } from 'three/addons/loaders/GLTFLoader.js';
import { MeshoptDecoder } from 'three/addons/libs/meshopt_decoder.module.js';
import type { ClipLibrary } from '../core/types';
import { vRotInv, type Arr } from './qmath';
import type { Rig } from './rig';

const loader = new GLTFLoader(); loader.setMeshoptDecoder(MeshoptDecoder);
const files = new Map<string, Promise<unknown>>();
const once = <T>(url: string, get: () => Promise<T>): Promise<T> => {
  let p = files.get(url) as Promise<T> | undefined;
  if (!p) { p = get().catch(e => { files.delete(url); throw new Error(`could not load ${url}: ${e?.message ?? e}`); }); files.set(url, p); }
  return p;
};
/** public/ files, also when the game is deployed in a sub folder */
export const asset = (path: string) => `${import.meta.env.BASE_URL}assets/${path}`;
export const loadGLB = (url: string): Promise<GLTF> => once(url, () => loader.loadAsync(url));
/** through three's loader: it finds what the start of the game has already downloaded */
export const loadLibrary = (url: string): Promise<ClipLibrary> => once(url, () => new THREE.FileLoader().setResponseType('json').loadAsync(url) as unknown as Promise<ClipLibrary>);

/** Copy of a loaded scene. Meshes that shared a skeleton share its copy too, so the bone matrices are computed and uploaded once. */
export function instantiate(src: THREE.Object3D): THREE.Object3D {
  const copy = src.clone(true), twin = new Map<THREE.Object3D, THREE.Object3D>(), skeletons = new Map<string, THREE.Skeleton>();
  const pair = (a: THREE.Object3D, b: THREE.Object3D) => { twin.set(a, b); a.children.forEach((c, i) => pair(c, b.children[i])); }; pair(src, copy);
  twin.forEach((b, a) => {
    const from = a as THREE.SkinnedMesh, to = b as THREE.SkinnedMesh; if (!from.isSkinnedMesh) return;
    // exporters write one skin per mesh even when all of them use the same bones and bind pose: merge those as well
    const key = from.skeleton.bones.map(x => x.uuid).join() + from.skeleton.boneInverses.map(m => m.elements.map(e => e.toFixed(4)).join()).join('|');
    let s = skeletons.get(key); if (!s) { s = new THREE.Skeleton(from.skeleton.bones.map(x => twin.get(x) as THREE.Bone), from.skeleton.boneInverses); skeletons.set(key, s); }
    to.bind(s, from.bindMatrix);
  });
  return copy;
}

/**
 * Reads the vertices of a mesh in the space of the model, whatever node transform, bind matrix or quantisation the exporter put in between.
 * Call while the rig still stands in its rest pose.
 */
export function restReader(mesh: THREE.Mesh, model: THREE.Object3D): (i: number, out: THREE.Vector3) => THREE.Vector3 {
  model.updateWorldMatrix(true, true); const inv = new THREE.Matrix4().copy(model.matrixWorld).invert(), pos = mesh.geometry.attributes.position, m = mesh as THREE.SkinnedMesh;
  if (!m.isSkinnedMesh) { const M = new THREE.Matrix4().multiplyMatrices(inv, mesh.matrixWorld); return (i, out) => out.fromBufferAttribute(pos, i).applyMatrix4(M); }
  const { skinIndex: si, skinWeight: sw } = mesh.geometry.attributes, by = m.skeleton.bones.map((b, j) => new THREE.Matrix4().multiplyMatrices(inv, b.matrixWorld).multiply(m.skeleton.boneInverses[j]).multiply(m.bindMatrix));
  return (i, out) => { let b = 0, w = -1; for (let k = 0; k < 4; k++) { const x = sw.getComponent(i, k); if (x > w) { w = x; b = si.getComponent(i, k); } } return out.fromBufferAttribute(pos, i).applyMatrix4(by[b]); };
}

export interface WeaponSocket {
  bone: number;
  /** haft or blade root, and tip, in the frame of the socket bone */
  base: Arr; tip: Arr;
  /** the outermost points of what is modelled, in the same frame: enough to know how high the whole thing is over the floor */
  hull: Arr;
  node: THREE.Object3D | null;
}
const DEFAULTS: Record<string, [string, number, number]> = { Sword: ['weapon_r', .10, .92], Mace: ['weapon_r', .10, 1.15] };

/** Finds a weapon and its hit segment. Call while the rig still stands in its rest pose and the model is unscaled at the origin. */
export function findWeapon(rig: Rig, scene: THREE.Object3D, name: 'Sword' | 'Mace'): WeaponSocket {
  const [socket, b, t] = DEFAULTS[name], bone = rig.need(socket), node = attachRigid(rig, scene, name, bone);
  const base: Arr = new Float64Array([0, b, 0]), tip: Arr = new Float64Array([0, t, 0]);
  const read = (n: string, out: Arr) => {
    const o = scene.getObjectByName(n); if (!o) return; o.updateWorldMatrix(true, false); const v = new THREE.Vector3().setFromMatrixPosition(o.matrixWorld);
    const d: Arr = new Float64Array([v.x - rig.restMP[bone * 3], v.y - rig.restMP[bone * 3 + 1], v.z - rig.restMP[bone * 3 + 2]]); vRotInv(out, 0, rig.restMQ, bone * 4, d, 0);
  };
  read(name + '_base', base); read(name + '_tip', tip);
  return { bone, base, tip, hull: node ? outline(rig, scene, node, bone) : new Float64Array([...base, ...tip]), node };
}

/** The farthest vertices of a prop in 26 directions, in the frame of the bone that carries it. Call while the rig still stands in its rest pose */
function outline(rig: Rig, scene: THREE.Object3D, node: THREE.Object3D, bone: number): Arr {
  const P: number[] = [], v = new THREE.Vector3(), d: Arr = new Float64Array(3), out: number[] = [];
  node.traverse(o => { const m = o as THREE.Mesh; if (!m.isMesh) return; const read = restReader(m, scene); for (let i = 0; i < m.geometry.attributes.position.count; i++) { read(i, v); d[0] = v.x - rig.restMP[bone * 3]; d[1] = v.y - rig.restMP[bone * 3 + 1]; d[2] = v.z - rig.restMP[bone * 3 + 2]; vRotInv(d, 0, rig.restMQ, bone * 4, d, 0); P.push(d[0], d[1], d[2]); } });
  for (let k = 0; k < 27; k++) {
    const x = k % 3 - 1, y = Math.floor(k / 3) % 3 - 1, z = Math.floor(k / 9) - 1; let best = -Infinity, at = -1; if (k === 13) continue;
    for (let i = 0; i < P.length; i += 3) { const h = P[i] * x + P[i + 1] * y + P[i + 2] * z; if (h > best) { best = h; at = i; } }
    if (at < 0) continue; let known = false; for (let i = 0; i < out.length; i += 3) if (Math.hypot(out[i] - P[at], out[i + 1] - P[at + 1], out[i + 2] - P[at + 2]) < .012) known = true; if (!known) out.push(P[at], P[at + 1], P[at + 2]);
  }
  return new Float64Array(out);
}

/** A prop that is neither skinned nor below a bone would stay behind when the body moves: hang it on its socket. */
export function attachRigid(rig: Rig, scene: THREE.Object3D, name: string, bone: number): THREE.Object3D | null {
  const o = scene.getObjectByName(name); if (!o || bone < 0) return o ?? null;
  if ((o as THREE.SkinnedMesh).isSkinnedMesh) return o;
  let p: THREE.Object3D | null = o.parent; while (p && !(p as THREE.Bone).isBone) p = p.parent;
  let skinned = false; o.traverse(c => { if ((c as THREE.SkinnedMesh).isSkinnedMesh) skinned = true; });
  if (!p && !skinned) rig.nodes[bone].attach(o);
  return o;
}
