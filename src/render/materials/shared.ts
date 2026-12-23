/**
 * One node graph for all materials of the same make. What differs between them, pictures and numbers, is read from the material that is being drawn. So three builds
 * and the driver compiles one shader where there would be twenty with the same text and other numbers in it: that is most of the time a first start takes.
 *
 *   const graph = make('cloth', () => { const tint = own(o => o.color, new THREE.Color()); ... return { color, output }; });
 *   material._own = { ...ownOf(src), what else the graph asks for };
 */
import * as THREE from 'three/webgpu';
import { dot, uniform, uniformTexture, uv, vec3, vec4 } from '../tsl';

/** what a glTF material brings along. A graph may ask for more, see `own` */
export interface Own {
  base: THREE.Texture; normal: THREE.Texture; glowMap: THREE.Texture;
  /** occlusion, roughness, metal in r, g, b, as glTF packs them */
  orm: THREE.Texture;
  color: THREE.Color; bump: THREE.Vector2; rough: number; metal: number; ao: number;
  /** colour times strength */
  emissive: THREE.Color;
}
/** The underscores keep three from looking for nodes in there: it would take each material for a new kind. `_shadow` = what stands in for the material in shadow maps */
export type Shared<T extends Own = Own> = THREE.NodeMaterial & { _own: T; _shadow?: THREE.NodeMaterial };

/** Stands in for a missing picture. Filtered and repeated like the pictures of a glTF file, for three these belong to the shader */
const pixel = (name: string, ...rgb: number[]): THREE.DataTexture => {
  const t = new THREE.DataTexture(new Uint8Array([...rgb, 255]), 1, 1);
  t.name = name;
  t.wrapS = t.wrapT = THREE.RepeatWrapping;
  t.magFilter = THREE.LinearFilter;
  t.minFilter = THREE.LinearMipmapLinearFilter;
  t.needsUpdate = true;
  return t;
};
const WHITE = pixel('white', 255, 255, 255), FLAT = pixel('flat', 128, 128, 255);

export const ownOf = (src: THREE.MeshStandardMaterial): Own => ({
  base: src.map ?? WHITE, normal: src.normalMap ?? FLAT, orm: src.roughnessMap ?? src.metalnessMap ?? src.aoMap ?? WHITE, glowMap: src.emissiveMap ?? WHITE,
  color: src.color, bump: src.normalScale, rough: src.roughness, metal: src.metalness, ao: src.aoMap ? src.aoMapIntensity : 0, emissive: src.emissive.clone().multiplyScalar(src.emissiveIntensity),
});

/** a number, colour or vector of the material that is being drawn */
export const own = <T extends Own>(get: (o: T) => unknown, like: unknown = 0): any => uniform(like).onObjectUpdate(({ material }: { material: Shared<T> }) => get(material._own));
/** one of its pictures at the first set of texture coordinates */
export const ownMap = (get: (o: Own) => THREE.Texture, like: THREE.Texture): any => {
  const t = uniformTexture(like);
  t.uvNode = uv();
  return t.onObjectUpdate(({ material }: { material: Shared }) => get(material._own));
};

const graphs = new Map<string, unknown>();
/** builds a graph once per key */
export const make = <G>(key: string, build: () => G): G => {
  let g = graphs.get(key);
  if (!g) graphs.set(key, g = build());
  return g as G;
};

/** the usual channels as nodes, new ones for every graph */
export const channels = () => {
  const orm = ownMap(o => o.orm, WHITE), lean: any = ownMap(o => o.normal, FLAT).xy.mul(2).sub(1).toVar();
  return {
    color: ownMap(o => o.base, WHITE).mul(vec4(own(o => o.color, new THREE.Color()), 1)) as any,
    /** x, y and z of the normal map, -1..1. The packed one has only x and y */
    bump: vec3(lean, dot(lean, lean).oneMinus().max(0).sqrt()) as any, bumpScale: own(o => o.bump, new THREE.Vector2()),
    rough: orm.g.mul(own(o => o.rough)) as any,
    metal: orm.b.mul(own(o => o.metal)) as any,
    ao: orm.r.sub(1).mul(own(o => o.ao)).add(1) as any,
    emissive: ownMap(o => o.glowMap, WHITE).rgb.mul(own(o => o.emissive, new THREE.Color())) as any,
  };
};

/** Gives a material its stand-in for shadow maps. One of its own and not three's override material: so it can be compiled ahead */
export function castAs(m: Shared, color: any): void {
  const s = m._shadow = new THREE.NodeMaterial() as Shared;
  s.name = 'shadow';
  s.side = m.shadowSide ?? m.side;
  s.alphaTest = m.alphaTest;
  s.blending = THREE.NoBlending;
  s.lights = s.fog = false;
  s.colorNode = color;
  s._own = m._own;
}
