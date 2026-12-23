/** Stone, iron, wood and water of the room, in its baked light. */
import * as THREE from 'three/webgpu';
import type { StyleName } from '../../core/types';
import { rig } from '../rig';
import { noise3 } from '../tex';
import {
  Fn, If, abs, attribute, cameraPosition, cos, diffuseColor, dot, float, floor, fract, hash, length, max, mix, normalWorld, normalWorldGeometry, normalize,
  positionWorld, renderGroup, sin, smoothstep, step, texture, uniform, uv, vec2, vec3,
} from '../tsl';
import { frameNoise, lensGap, view } from '../view';
import { inherit } from './character';
import { retroArena } from './retro';
import { channels, make, ownOf, type Shared } from './shared';
import { look, lum, mappedNormal, shade, soulsMRT } from './souls';

/** what the loader found out about the current arena, filled before its meshes are adopted */
export const baked: {
  direct: THREE.Texture | null; indirect: THREE.Texture | null;
  /** height of the water surface seen from above (metres, very low where there is none), and the area it covers: x0, z0, width, depth */
  water: any; waterArea: any;
} = {
  direct: null, indirect: null,
  water: texture(new THREE.DataTexture(new Float32Array([-1000]), 1, 1, THREE.RedFormat, THREE.FloatType)),
  waterArea: uniform(new THREE.Vector4(-15, -15, 30, 30)).setGroup(renderGroup),
};
baked.water.value.needsUpdate = true;
export const hasBake = (mesh: THREE.Mesh): boolean => !!(baked.direct && mesh.geometry.attributes.uv1);

/** Things that hang on the walls or stand around. The camera may get close to them, so they melt away in front of the lens. Walls and floor never do */
export const inTheWay = /iron|wood|coal|bone|prop|flame|wax|cloth|straw|chain/i;

/** water that stands in a vessel: drawn as it is, always wet */
export const basin = /pool|basin/i;

/** Water on the floor, same formula for both looks. x = damp stone, y = standing water. `cavity` is 1 in the joints, `damp` what the artist painted. The water ends slowly, over the grain of the stone: a narrow edge looks like cut paper */
export const wetness = (P: any, N: any, cavity: any, damp: any = float(0)): any => {
  const up: any = smoothstep(.72, .95, N.y), low: any = smoothstep(.34, .06, P.y);
  const large: any = noise3(vec3(P.x.mul(.083), .31, P.z.mul(.083))).x, small: any = noise3(vec3(P.x.mul(.61), .7, P.z.mul(.61))).y;
  const h: any = large.add(small.sub(.5).mul(.22)).add(cavity.mul(.16)).add(damp.mul(.16)).toVar();
  const film: any = max(smoothstep(.38, .60, h), damp.mul(.85)), thin: any = smoothstep(.60, .80, h).mul(.9);
  const a: any = baked.waterArea, level: any = baked.water.sample(P.xz.sub(a.xy).div(a.zw)).level(0).r;
  const pool: any = smoothstep(-.006, .016, level.sub(P.y)).mul(smoothstep(.15, .5, damp)); // not in every dry joint that happens to lie lower
  return vec2(max(film.mul(up.mul(low)), pool), max(thin.mul(up.mul(low)), pool)).mul(look.wet);
};

/** normal of the water: a slow swell and rings where drops fall from the vault */
const waterNormal = (P: any): any => {
  const t: any = view.time, n: any = vec2(
    sin(P.x.mul(9).add(t.mul(1.3))).add(sin(P.z.mul(7.1).sub(t.mul(1.1)))),
    cos(P.z.mul(8.3).add(t.mul(.9))).add(cos(P.x.mul(6.4).sub(t.mul(1.5)))),
  ).mul(.0028).toVar();
  for (const [size, period] of [[1.7, 3.1], [2.3, 4.7]]) {
    const q: any = P.xz.div(size).add(period), id: any = floor(q).toVar(), r: any = hash(id.x.mul(37).add(id.y.mul(131)).add(9000)).toVar();
    const time: any = t.div(period).add(r), turn: any = floor(time), age: any = fract(time).mul(period).toVar();
    const spot: any = vec2(hash(turn.add(r.mul(977))), hash(turn.add(r.mul(977)).add(51))).mul(.5).add(.25);
    const d: any = fract(q).sub(spot).mul(size).toVar(), l: any = length(d).max(.001).toVar(), x: any = l.sub(age.mul(.30)).toVar();
    const wave: any = sin(x.mul(95)).mul(x.mul(x).mul(-420).exp()).mul(smoothstep(1.5, 0, age)).mul(smoothstep(.55, .2, l));
    n.addAssign(d.div(l).mul(wave).mul(.055));
  }
  return normalize(vec3(n.x, 1, n.y));
};

/** the night outside the windows and above the hole in the vault: deep blue, slow moonlit clouds, a few stars, and the moon for whoever looks up along its beam */
const nightSky = (): any => {
  const d: any = normalize(positionWorld.sub(cameraPosition)), c: any = noise3(d.mul(vec3(.9, 1.7, .9)).add(vec3(view.time.mul(.0016), 0, 0))).toVar(), f: any = noise3(d.mul(vec3(2.7, 4.6, 2.7)).add(.4)).y;
  const cloud: any = smoothstep(.42, .72, c.x.mul(.72).add(f.mul(.34))), cell: any = d.mul(150).toVar(), id: any = floor(cell);
  const h: any = hash(id.x.add(id.y.mul(157)).add(id.z.mul(811)).add(90000)).toVar(), star: any = step(.985, h).mul(smoothstep(.24, .02, length(fract(cell).sub(.5)))).mul(h.mul(977).fract().mul(.8).add(.4));
  const m: any = dot(d, rig.moonDir).max(0).toVar(), disc: any = smoothstep(.99925, .99945, m).mul(f.mul(.5).add(.7)), halo: any = m.pow(420).mul(.55).add(m.pow(28).mul(.10));
  const sky: any = mix(vec3(.030, .050, .105), vec3(.008, .014, .036), smoothstep(-.05, .5, d.y)).add(vec3(.085, .12, .20).mul(cloud)).add(vec3(.62, .72, .95).mul(star.mul(cloud.oneMinus())));
  return sky.add(vec3(.55, .74, 1.05).mul(halo.mul(cloud.mul(.8).add(.6)))).add(vec3(3.4, 3.9, 4.6).mul(disc.mul(cloud.mul(-.45).add(1))));
};

/** what makes the shader of a thing in the room another one than that of its neighbour */
interface Kind {
  sky: boolean; vessel: boolean;
  /** has a normal map, glows, melts in front of the lens */
  mapped: boolean; glows: boolean; melts: boolean;
}
const graphOf = (k: Kind) => make(`arena ${Object.values(k)}`, () => {
  const T = channels();
  return { color: T.color, normal: k.mapped ? mappedNormal(T) : null, mask: k.melts ? lensGap(.8, 1.7, frameNoise(5)) : null, output: Fn(() => {
    if (k.sky) return shade({ albedo: vec3(0), metal: float(0), rough: float(1), ao: float(1), normal: normalWorldGeometry, emissive: nightSky(), dark: true });
    const P: any = positionWorld, Ng: any = normalWorldGeometry, N: any = normalWorld.toVar(), mask: any = attribute('_mask', 'vec4').toVar(), metal: any = float(T.metal);
    let albedo: any = diffuseColor.rgb, rough: any = float(T.rough);
    if (k.vessel) albedo = vec3(.012, .016, .018);

    // the same texture repeats over the whole room: large soft stains, slight changes of hue and of grain hide it
    const a: any = noise3(P.mul(.071)).toVar(), b: any = noise3(P.mul(vec3(.29, .23, .29)).add(.37)).toVar();
    albedo = albedo.mul(a.x.sub(.5).mul(.62).add(b.y.sub(.5).mul(.34)).add(1)).mul(mix(vec3(1.05, 1, .93), vec3(.95, 1, 1.07), a.y));
    albedo = mix(vec3(lum(albedo)), albedo, look.stone.max(metal));
    rough = rough.add(b.x.sub(.5).mul(.16)).add(mask.w.mul(.2)).add(mask.y.mul(.25)).clamp(.05, 1);

    // water: soaks into the stone first, then stands in the hollows
    const cavity: any = float(T.ao).oneMinus().mul(1.4).clamp(0, 1), w: any = (k.vessel ? vec2(1) : wetness(P, Ng, cavity, mask.x)).toVar(), pool: any = w.y;
    const creep: any = smoothstep(1.5, .1, P.y).mul(smoothstep(.45, .7, b.x)).mul(abs(Ng.y).oneMinus()).mul(.6);
    const soak: any = max(max(w.x, creep), mask.x.mul(.8)).mul(metal.oneMinus()).toVar();
    albedo = albedo.mul(soak.mul(-.22).add(1)).mul(pool.mul(-.45).add(1));
    rough = mix(rough, rough.mul(.50), soak);
    rough = mix(rough, float(.05), pool).clamp(.045, 1);
    N.assign(normalize(mix(N, Ng, w.x.mul(.3))));
    If(pool.greaterThan(.01), () => { N.assign(normalize(mix(N, waterNormal(P), pool))); });

    const D: any = texture(baked.direct!, uv(1)).toVar(), I: any = texture(baked.indirect!, uv(1)).rgb;
    return shade({
      albedo, metal, rough, normal: N, emissive: k.glows ? T.emissive : null, indirect: mix(I, vec3(lum(I)).mul(vec3(.66, .84, 1.30)), look.cool).add(look.fill),
      ao: D.b.mul(mix(float(T.ao), float(1), pool)), torchMask: D.r, moonMask: D.g,
      mirror: smoothstep(.72, .95, Ng.y).mul(smoothstep(.42, .10, rough)),
    });
  })() };
});

export function arenaMaterial(src: THREE.MeshStandardMaterial, mesh: THREE.Mesh, style: StyleName): THREE.Material {
  for (const t of [src.map, src.normalMap, src.roughnessMap, src.metalnessMap]) if (t) t.anisotropy = 8;
  if (style === 'retro') return retroArena(src, mesh);
  const m = new THREE.NodeMaterial() as Shared, melts = inTheWay.test(src.name), sky = /sky/i.test(src.name);
  const g = graphOf({ sky, vessel: basin.test(src.name), mapped: !!src.normalMap && !sky, glows: melts || src.emissive.getHex() > 0, melts });
  inherit(m, src);
  m._own = ownOf(src);
  m.colorNode = g.color;
  m.normalNode = g.normal;
  m.maskNode = g.mask;
  m.outputNode = g.output;
  m.mrtNode = soulsMRT;
  return m;
}
