/** Armour, cloth and weapons. */
import * as THREE from 'three/webgpu';
import type { StyleName } from '../../core/types';
import { dissolve, glow } from '../api';
import { detail } from '../tex';
import { Fn, diffuseColor, float, normalWorld, uv, vec3 } from '../tsl';
import { frameNoise, lensGap, lensLine } from '../view';
import { measure } from './measure';
import { retroCharacter } from './retro';
import { castAs, channels, make, own, ownOf, type Own, type Shared } from './shared';
import { burnEdge, look, mappedNormal, maskOf, shade, shadowColor, soulsMRT } from './souls';

export interface CharacterInfo { look: StyleName; who: 'knight' | 'oswald'; cloth: boolean; role: 'character' | 'prop' | 'arena' }
/** what the artists may write into the extras of a glTF material */
interface Extras {
  glow?: keyof typeof glow;
  /** 0..1 strength of the shared hammer marks and scratches. 1 = forged plate, 0 = none */
  detail?: number;
}

/** copies what a node material needs to know from the glTF one */
export function inherit(m: THREE.NodeMaterial, src: THREE.MeshStandardMaterial): void {
  m.name = src.name;
  m.userData = src.userData;
  m.side = src.side;
  m.shadowSide = src.side === THREE.DoubleSide ? THREE.DoubleSide : THREE.FrontSide;
  m.alphaTest = src.alphaTest;
  m.transparent = src.transparent;
  m.opacity = src.opacity;
  m.depthWrite = src.depthWrite;
  m.vertexColors = src.vertexColors;
  m.lights = m.fog = false; // light and air are ours
}

/** where a figure melts in front of the lens, metres: gone and whole */
const GAP = { knight: [.35, .85], oswald: [.55, 1.3] } as const;
/** what is not drawn of a character or a weapon: burnt parts, and parts that touch the lens. `noise` = dither of the look */
export function melt(m: THREE.NodeMaterial, info: CharacterInfo, d: any, unit: any, noise: any): void {
  const [none, whole] = GAP[info.who];
  m.maskNode = maskOf(info.who === 'oswald' && info.role === 'character' ? lensGap(none, whole, noise).and(lensLine(float(1), noise)) : lensGap(none, whole, noise), info.role === 'character' ? d : null, unit);
}

/** what a graph of this file reads from its material */
interface Part extends Own {
  /** hammer marks: strength, and how often they repeat per unit of the texture space */
  marks: number; grain: number;
  /** metres per geometry unit, how much has burnt away, what makes it glow, see GAP */
  metres: number; gone: { value: number }; glow: { value: number } | null; gap: readonly [number, number];
  /** 1 = thins out between lens and knight */
  thins: number;
}
/** `mapped` = has a normal map and a texture space of a known size, `burns` = belongs to a fighter */
const graphOf = (cloth: boolean, mapped: boolean, burns: boolean) => make(`character ${cloth} ${mapped} ${burns}`, () => {
  const T = channels(), metal: any = cloth ? float(0) : T.metal, marks = own<Part>(o => o.marks), gone = own<Part>(o => o.gone.value), metres = own<Part>(o => o.metres);
  // hammer marks and scratches in real size. Not on cloth, and not where the texture space has no size (glowing eyes)
  const fine: any = mapped && !cloth ? detail(uv().mul(own<Part>(o => o.grain))) : null;
  return {
    color: T.color,
    normal: mapped ? mappedNormal(T, fine ? fine.xy.sub(.5).mul(2).mul(marks).mul(metal.mul(.8).add(.1)).mul(look.detail) : null) : null,
    mask: maskOf(burns ? lensGap(own<Part>(o => o.gap[0]), own<Part>(o => o.gap[1]), frameNoise(5)).and(lensLine(own<Part>(o => o.thins), frameNoise(5))) : lensGap(own<Part>(o => o.gap[0]), own<Part>(o => o.gap[1]), frameNoise(5)), burns ? gone : null, metres),
    shadow: burns ? shadowColor(gone, metres, T.color.a) : null,
    output: Fn(() => {
      let albedo: any = diffuseColor.rgb, rough: any = float(T.rough), emissive: any = T.emissive.mul(own<Part>(o => o.glow ? o.glow.value : 1));
      if (fine) {
        const scratch: any = fine.w.mul(metal).mul(marks);
        rough = rough.add(fine.z.sub(.5).mul(.42).mul(marks).mul(metal)).max(own<Part>(o => o.marks > 0 ? .12 : 0)).min(1);
        albedo = albedo.mul(scratch.mul(.55).add(1)).add(scratch.mul(.035)); // bare metal shows in the scratches
      }
      if (burns) emissive = emissive.add(vec3(1, .5, .12).mul(burnEdge(gone, metres).mul(9)));
      return shade({ albedo, metal, rough, ao: T.ao, emissive, normal: normalWorld, thin: cloth ? .45 : 0, character: true });
    })(),
  };
});

export function characterMaterial(src: THREE.MeshStandardMaterial, mesh: THREE.Mesh, info: CharacterInfo): THREE.Material {
  for (const t of [src.map, src.normalMap, src.roughnessMap, src.metalnessMap, src.emissiveMap]) if (t) t.anisotropy = 8;
  if (info.look === 'retro') return retroCharacter(src, mesh, info);
  const m = new THREE.NodeMaterial() as Shared<Part>, M = measure(mesh), ex = (src.userData ?? {}) as Extras, sized = !!mesh.geometry.attributes.uv && M.uvPerMetre >= .01, burns = info.role === 'character';
  const g = graphOf(info.cloth, sized && !!src.normalMap, burns);
  inherit(m, src);
  m._own = {
    ...ownOf(src), marks: sized ? ex.detail ?? 1 : 0, grain: sized ? 1 / (M.uvPerMetre * .62) : 1, metres: M.metres, gone: dissolve[info.who], glow: ex.glow ? glow[ex.glow] : null, gap: GAP[info.who], thins: info.who === 'oswald' ? 1 : 0,
  };
  m.colorNode = g.color;
  m.normalNode = g.normal;
  m.maskNode = g.mask;
  m.outputNode = g.output;
  m.mrtNode = soulsMRT;
  if (g.shadow) castAs(m, g.shadow);
  return m;
}
