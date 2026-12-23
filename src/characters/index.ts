/** Bodies that move: loading, animation state machine, root motion, armour, look-at, cloth. Owner: characters. */
import type { ICharacter, World } from '../core/types';
import { CFG } from '../core/config';
import { Character } from './character';
import { prepareClips } from './clips';
import { asset, instantiate, loadGLB, loadLibrary } from './model';
import { Rig } from './rig';

export { Character } from './character';

export async function loadCharacter(id: 'knight' | 'oswald', w: World): Promise<ICharacter> {
  const [model, anims, lib] = await Promise.all([loadGLB(asset(`characters/${id}.glb`)), loadGLB(asset(`anims/${id}.glb`)), loadLibrary(asset(`anims/${id}.json`))]);
  const scene = instantiate(model.scene); scene.name = id + '_model';
  scene.traverse(o => { const m = o as THREE_Mesh; if (m.isMesh) { m.castShadow = m.receiveShadow = true; m.frustumCulled = false; } });
  const rig = new Rig(scene), clips = prepareClips(anims.animations, lib, rig);
  const c = new Character(id, scene, rig, clips, id === 'oswald' ? CFG.bossScale : 1, w);
  w.scene.add(c.root); w.render.adopt(scene, 'character');
  c.update({ dt: 0, realDt: 0, time: 0, frame: 0 });
  return c;
}
type THREE_Mesh = import('three/webgpu').Mesh;
