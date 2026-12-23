/** Turns glTF materials into the two looks. */
import * as THREE from 'three/webgpu';
import type { MaterialRole, StyleName } from '../../core/types';
import { arenaMaterial } from './arena';
import { characterMaterial } from './character';

type Mat = THREE.Material | THREE.Material[];
export interface LookSet { souls: Mat; retro: Mat }
/** meshes that share a glTF material also share the two that are made from it */
const cache = new Map<string, THREE.Material>();
/** the mace tells them apart */
export const whoIs = (root: THREE.Object3D): 'knight' | 'oswald' => root.getObjectByName('Mace') || root.getObjectByName('Mace_1') ? 'oswald' : 'knight';
const each = (m: Mat, f: (x: THREE.Material) => THREE.Material): Mat => Array.isArray(m) ? m.map(f) : f(m);

export function buildLooks(root: THREE.Object3D, role: MaterialRole, looks: Map<THREE.Mesh, LookSet>, style: StyleName): void {
  root.updateWorldMatrix(true, true);
  const who = whoIs(root);
  root.traverse(o => {
    const m = o as THREE.Mesh, src = m.material;
    if (!m.isMesh || looks.has(m)) return;
    if ((Array.isArray(src) ? src[0] : src as any).isNodeMaterial) return; // somebody's own material
    const make = (look: StyleName): Mat => each(src, s => {
      const cloth = /^Cloth_|cape|cloth/i.test(m.name + ' ' + s.name), key = [look, s.uuid, role, who, cloth, !!m.geometry.attributes.uv1].join();
      let k = cache.get(key);
      if (!k) {
        const std = s as THREE.MeshStandardMaterial;
        cache.set(key, k = role === 'arena' ? arenaMaterial(std, m, look) : characterMaterial(std, m, { look, who, cloth, role }));
      }
      return k;
    });
    const set: LookSet = { souls: make('souls'), retro: make('retro') };
    looks.set(m, set);
    m.material = set[style] as any;
  });
}
