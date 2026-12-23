/** What fighters and room of the retro look share: the palette, light as a designed colour ramp, painted textures, one graph for many materials. */
import * as THREE from 'three/webgpu';
import { glow, sceneDepthTexture } from '../api';
import { rig } from '../rig';
import {
  Fn, If, Loop, dFdx, dFdy, dot, float, floor, fwidth, int, ivec2, length, log2, max, min, mix, mod, modelViewProjection, positionView, positionWorld, renderGroup, screenCoordinate, select, smoothstep, uniform, uniformArray, varying, vec3, vec4,
} from '../tsl';
import { inherit } from './character';
import { own, ownMap, ownOf, type Own, type Shared } from './shared';
import { lum } from './souls';

export const uni = (v: any, t?: string): any => uniform(v, t).setGroup(renderGroup);
const rgb = (r: number, g: number, b: number) => uni(new THREE.Vector3(r, g, b));
/** the palette, linear colours. Blue belongs to the player, gold to Oswald, violet and teal to the room, red to danger and to the cape */
export const pal = {
  /** light where no fire reaches: from above and from below */
  sky: rgb(.080, .185, .43), ground: rgb(.115, .035, .20),
  /** torch light far away, near, very near */
  ember: rgb(.80, .10, .22), fire: rgb(1.75, .58, .07), core: rgb(2.3, 1.45, .38),
  moon: rgb(.36, 1.10, 1.45), fog: rgb(.040, .016, .105), fogNear: uni(10), fogFar: uni(36),
  /** always-on light from the viewer's upper left, on characters only: fighters must read against anything */
  key: rgb(.78, .74, .72),
};
/** solid things are drawn with this many samples per console pixel, along each side */
export const SAMPLES = 3;
/** 4 x 4 pattern for solid things that thin out in front of the lens: 0..1, in whole console pixels. In single samples it would be noise after nine of them have become one */
export const sieve: any = Fn(() => {
  const p: any = floor(screenCoordinate.xy.div(SAMPLES)), two = (v: any): any => { const m: any = mod(v, 2); return m.x.mul(2).add(m.y.mul(3)).sub(m.x.mul(m.y).mul(4)); };
  return two(p).mul(4).add(two(floor(p.div(2)))).add(.5).div(16);
})();
/** soft dark spots on the floor under feet and hips: x, height above the floor, z, radius. Filled by the pipeline */
export const blobs = Array.from({ length: 6 }, () => new THREE.Vector4(0, 9, 0, .001));
const blobNode = uniformArray(blobs, 'vec4').setGroup(renderGroup);
/** 1 = no shadow of a fighter at this point of the floor */
export const blobShade = (P: any): any => {
  let k: any = float(1);
  for (let i = 0; i < blobs.length; i++) {
    const b: any = blobNode.element(i), d: any = length(P.xz.sub(b.xz)).div(b.w);
    k = k.mul(float(1).sub(smoothstep(1, .30, d).mul(smoothstep(1.5, 0, b.y)).mul(smoothstep(1.2, 0, P.y)).mul(.70)));
  }
  return k;
};

/** All light at a point: rgb = everything but the torches, a = heat of the torches. `fires` and `moon` = share that is not blocked */
export const lightAt = (P: any, N: any, fires: any, moon: any): any => {
  const heat: any = float(0).toVar(), c: any = mix(pal.ground, pal.sky, N.y.mul(.5).add(.5)).toVar();
  Loop({ start: int(0), end: rig.torchCount, type: 'int', condition: '<' }, ({ i }: any) => {
    const t: any = rig.torchPos.element(i), d: any = t.xyz.sub(P).toVar(), l: any = length(d).max(.05).toVar(), q: any = l.div(t.w.mul(.72)).toVar();
    If(q.lessThan(1), () => {
      // candles stand in rows: their light is softer than that of a torch and reaches further
      const lamp: any = rig.torchCol.element(i), row: any = lamp.w.lessThan(.05), near: any = float(1).sub(q).pow(row.select(float(1.2), float(1.6))).div(q.mul(q).mul(row.select(float(2.2), float(7))).add(row.select(float(.5), float(.30))));
      heat.addAssign(lamp.x.mul(row.select(float(.034), float(.0165))).mul(near).mul(dot(N, d.div(l)).mul(.70).add(.30).max(0)));
    });
  });
  Loop({ start: int(0), end: int(4), type: 'int', condition: '<' }, ({ i }: any) => {
    const t: any = rig.fxPos.element(i), e: any = rig.fxCol.element(i);
    If(e.x.add(e.y).add(e.z).greaterThan(1e-3), () => {
      const d: any = t.xyz.sub(P).toVar(), l: any = length(d).max(.05), q: any = l.div(t.w);
      If(q.lessThan(1), () => {
        // cold light has its own colour, warm light joins the ramp of the fires
        const m: any = max(max(e.x, e.y), e.z), hue: any = e.xyz.div(m), warm: any = hue.x.sub(hue.z).mul(1.6).clamp(0, 1), k: any = float(1).sub(q).pow(2).mul(dot(N, d.div(l)).mul(.6).add(.4).max(0));
        c.addAssign(hue.mul(hue).mul(m.mul(.15).min(3)).mul(k).mul(warm.oneMinus()));
        heat.addAssign(m.mul(.055).min(1.6).mul(k).mul(warm));
      });
    });
  });
  c.addAssign(pal.moon.mul(dot(N, rig.moonDir).max(0)).mul(moon));
  return vec4(c, heat.mul(fires));
};
/** Colour `a` in that light. Fire paints with the brightness of the surface and little of its hue: orange light on violet stone must be orange, not pink. Strong colours keep theirs: the cape stays crimson. */
export const paint = (a: any, light: any): any => {
  const heat: any = light.a, flame: any = mix(mix(pal.ember, pal.fire, smoothstep(.05, .34, heat)), pal.core, smoothstep(.7, 2, heat)).mul(heat.div(heat.mul(.30).add(1)));
  const hi: any = max(max(a.r, a.g), a.b), own: any = mix(float(.22), float(.80), smoothstep(.55, .85, hi.sub(min(min(a.r, a.g), a.b)).div(hi.max(.02))).mul(smoothstep(.0, .12, a.r.sub(a.b))));
  return a.mul(light.rgb).add(mix(vec3(lum(a)).mul(1.25), a, own).mul(flame));
};

/** A fighter is a sprite, he moves over the picture in whole pixels: everything on him is shifted by the same part of a pixel (in clip space, set by the pipeline).
 *  Rounding every corner by itself would make the gold lines on his armour crawl as soon as the camera breathes. */
export const nudge = { knight: uni(new THREE.Vector2()), oswald: uni(new THREE.Vector2()) };
export const spriteClip = (who: keyof typeof nudge): any => vec4(modelViewProjection.xy.add(nudge[who].mul(modelViewProjection.w)), modelViewProjection.zw);

/** Set by the effects. Where the golden aura burns: the head of the mace as it is drawn, and how strong. What is close to it gets a golden outline instead of a dark one */
export const aura = uni(new THREE.Vector4(0, -90, 0, 0));
/** Set by the effects too: the life of the knight, 1..0. The light of his blade and of his eyes goes out with it */
export const soul = uni(1);
/** Set by the effects: the wheel with the candles in the vault, x, lowest y, z, radius. Its iron stands dark before the moonbeam */
export const wheelAt = uni(new THREE.Vector4(0, 99, 0, 0));
/** What is drawn at this pixel, the picture pass writes it down: 1 = a fighter or his dark outline, .3 = the wheel in the vault, 0 = the room */
const here: any = (sceneDepthTexture as any).load(ivec2(screenCoordinate.xy)).g;
/** For the effects: great flashes leave the fighters out, so that both stand in front of them as figures */
export const figureHere: any = here.greaterThan(.4);
/** how much of the moonbeam lies over this pixel. Black iron stays black in the middle of the hall */
export const beamHere: any = mix(float(1), float(.12), here.mul(4).min(1));
/** Set by the effects. 1 = the fighter is nothing but light: the first pictures after a blow, the way arcade machines did it */
export const struck = { knight: uni(0), oswald: uni(0) };

export const vivid = (c: any, s: any): any => max(mix(vec3(lum(c)), c, s), 0);
export const fogged = (c: any): any => mix(c, pal.fog.mul(positionWorld.y.mul(.08).add(.75)), smoothstep(pal.fogNear, pal.fogFar, positionView.z.negate()).mul(.92));

/* ---------------------------------------------------------------- textures */

/**
 * The smaller sizes of a painted picture. An average would turn black plates with gold borders into brown noise. Here every texel belongs wholly to the family of colours
 * (gold, red, the rest) that covers most of its place, and takes the mean of that family: borders stay gold or vanish, plates stay black. With `ink` the
 * darkest tones are a family as well: the skulls of the ossuary keep their eyes.
 */
function withSizes(img: CanvasImageSource & { width: number; height: number }, ink: boolean): THREE.DataTexture {
  const g = new OffscreenCanvas(img.width, img.height).getContext('2d', { willReadFrequently: true })!;
  g.drawImage(img, 0, 0);
  const base = g.getImageData(0, 0, img.width, img.height), levels = [{ data: new Uint8Array(base.data.buffer), width: img.width, height: img.height }];
  /** per texel and family: how many texels of the picture, and the sum of their colours; at the end opaque ones and all of them */
  const SIZE = 18, SOLID = 16, ALL = 17;
  let w = img.width, h = img.height, sum = new Float32Array(w * h * SIZE);
  for (let i = 0; i < w * h; i++) {
    const r = base.data[i * 4], y = base.data[i * 4 + 1], b = base.data[i * 4 + 2], solid = base.data[i * 4 + 3] > 127, k = ink && r + y + b < 150 ? 12 : r > 90 && r > b * 1.5 ? y > r * .5 ? 0 : 4 : 8, o = i * SIZE;
    if (solid) { sum[o + k] = 1; sum[o + k + 1] = r; sum[o + k + 2] = y; sum[o + k + 3] = b; sum[o + SOLID] = 1; }
    sum[o + ALL] = 1;
  }
  while (Math.min(w, h) > 4) {
    const W = w >> 1, H = h >> 1, next = new Float32Array(W * H * SIZE), out = new Uint8Array(W * H * 4);
    for (let y = 0; y < H; y++) for (let x = 0; x < W; x++) {
      const o = (y * W + x) * SIZE;
      for (let j = Math.floor(y * h / H); j < (y + 1) * h / H; j++) for (let i = Math.floor(x * w / W); i < (x + 1) * w / W; i++) for (let k = 0, p = (j * w + i) * SIZE; k < SIZE; k++) next[o + k] += sum[p + k];
      const plain = next[o + 12] > next[o + 8] ? 12 : 8, k = next[o] * .85 > next[o + 4] && next[o] * .85 > next[o + plain] ? 0 : next[o + 4] > next[o + plain] ? 4 : plain, n = next[o + k] || 1, q = (y * W + x) * 4;
      out[q] = next[o + k + 1] / n; out[q + 1] = next[o + k + 2] / n; out[q + 2] = next[o + k + 3] / n; out[q + 3] = next[o + SOLID] / next[o + ALL] * 255;
    }
    levels.push({ data: out, width: W, height: H });
    w = W; h = H; sum = next;
  }
  const t = new THREE.DataTexture(levels[0].data, img.width, img.height);
  t.mipmaps = levels;
  return t;
}

/** Painted textures arrive as files, `list.json` beside them says which there are (art/smith writes it). A material without one uses its souls texture at a coarse grain. */
export const pending: Promise<unknown>[] = [];
export interface Painted { map: THREE.Texture; /** 0 until the file is there */ on: number; readonly size: THREE.Vector2; /** it is read one size smaller than usual: a texel is never finer than a pixel of the console. The narrow blade keeps more of its drawing */ readonly bias: number }
const FOLDER = `${import.meta.env.BASE_URL}assets/retro/`, known = new Map<string, Painted>(), blank = new THREE.DataTexture(new Uint8Array([255, 255, 255, 255]), 1, 1);
/** square texels. For three this belongs to the shader, so it has to be the same for every picture that may take this place */
const square = (t: THREE.Texture): void => {
  t.wrapS = t.wrapT = THREE.RepeatWrapping;
  t.magFilter = THREE.NearestFilter;
  t.minFilter = THREE.NearestMipmapNearestFilter;
  t.needsUpdate = true;
};
square(blank);
/** the same for a souls map, those are read like all pictures of a glTF file */
const plain = blank.clone();
plain.magFilter = THREE.LinearFilter;
plain.minFilter = THREE.LinearMipmapLinearFilter;
plain.needsUpdate = true;
let names: Promise<Set<string>> | null = null;
function handmade(name: string): Painted {
  let p = known.get(name)!;
  if (p) return p;
  known.set(name, p = { map: blank, on: 0, size: new THREE.Vector2(1, 1), bias: /sword/i.test(name) ? .4 : 1.2 });
  pending.push((async () => {
    names ??= new THREE.FileLoader().setResponseType('json').loadAsync(FOLDER + 'list.json').then(l => new Set(l as unknown as string[]), () => new Set<string>());
    const all = await names, file = all.has('retro_' + name) ? 'retro_' + name : name; // drawn by hand for this look, or derived from the souls maps
    if (!all.has(file)) return;
    const img = await new THREE.ImageLoader().loadAsync(`${FOLDER}${encodeURIComponent(file)}.png`).catch(() => null);
    if (!img) return; // the derived look stays
    const t = withSizes(img, /bonewall/.test(name));
    t.name = name;
    t.colorSpace = THREE.SRGBColorSpace;
    square(t);
    p.size.set(img.width, img.height);
    p.map = t;
    p.on = 1;
  })());
  return p;
}

/* ----------------------------------------------- one graph, many materials */

/** what the artists may write into the extras of a glTF material */
interface Extras { retroTint?: [number, number, number]; chrome?: number; glow?: keyof typeof glow }
/** What the graphs of this look read from the material that is being drawn, besides the usual channels (shared.ts says why) */
export interface Drawn extends Own {
  picture: Painted;
  /** for what nobody has painted: which size of the souls map is read, and how many texels it has */
  lod: number; grid: THREE.Vector2;
  /** strength of the painted sphere map on metal */
  chrome: number;
  tint: THREE.Vector3; pulse: { value: number } | null;
}
/** `dense` = texels per metre */
export function drawnOf(src: THREE.MeshStandardMaterial, uvPerMetre: number, dense: number, chrome: number): Drawn {
  const ex = src.userData as Extras, size = Math.max((src.map?.image as { width?: number } | undefined)?.width ?? 1024, 4), lod = Math.max(0, Math.round(Math.log2(Math.max(1, size * uvPerMetre / dense)))), n = size / 2 ** lod;
  return { ...ownOf(src), picture: handmade(src.name), lod, grid: new THREE.Vector2(n, n), chrome: ex.chrome ?? chrome, tint: new THREE.Vector3(...ex.retroTint ?? [1, 1, 1]), pulse: ex.glow ? glow[ex.glow] : null };
}
/** a material that borrows the nodes of `graph` and brings its own pictures and numbers */
export function dressed<T extends Drawn>(src: THREE.MeshStandardMaterial, graph: THREE.NodeMaterial, data: T): THREE.Material {
  const m = new THREE.NodeMaterial() as Shared<T>;
  inherit(m, src);
  m._own = data;
  m.colorNode = graph.colorNode;
  m.maskNode = graph.maskNode;
  m.vertexNode = graph.vertexNode;
  m.outputNode = graph.outputNode;
  return m;
}

export const isPainted = (): any => own<Drawn>(o => o.picture.on).greaterThan(.5);
/** the painted picture of the material at `st` */
export const picture = (st: any): any => {
  const t: any = ownMap(o => (o as Drawn).picture.map, blank);
  t.uvNode = st;
  t.biasNode = own<Drawn>(o => o.picture.bias);
  return t;
};
/** how many texels its picture has, or the grid in which its souls map is read */
export const texels = (): any => own<Drawn>(o => o.picture.on ? o.picture.size : o.grid, new THREE.Vector2());
/** Colour of the material at `st`. Without a painted picture the souls map in square texels, coarser in the distance so that nothing glitters */
export const surface = (st: any): any => {
  const n: any = own<Drawn>(o => o.grid.x), g: any = fwidth(st.mul(n)), far: any = floor(log2(max(g.x, g.y).max(1)).add(.5)).clamp(0, 5).toVar(), cells: any = n.div(far.exp2()), raw: any = ownMap(o => o.base, plain);
  raw.uvNode = floor(st.mul(cells)).add(.5).div(cells);
  raw.levelNode = far.add(own<Drawn>(o => o.lod));
  return isPainted().select(picture(st), raw.mul(vec4(own<Drawn>(o => o.color, new THREE.Color()), 1)));
};
export const pulse = (): any => own<Drawn>(o => o.pulse ? o.pulse.value : 1);

/** a hint of the texture swim of consoles without perspective correction */
export const swim = (st: any, k: number): any => {
  const w: any = modelViewProjection.w;
  return mix(st, varying(st.mul(w)).div(varying(w)), k);
};

/**
 * Everything on a surface happens in whole texels, light and shadow included: that makes a wall look painted instead of filtered.
 * `t` = place on the surface in texels. Returns a function that gives the value of anything smooth at the middle of the current texel.
 */
export const onTexel = (t: any): ((v: any) => any) => {
  const x: any = dFdx(t).toVar(), y: any = dFdy(t).toVar(), e: any = floor(t).add(.5).sub(t).toVar(), d: any = x.x.mul(y.y).sub(x.y.mul(y.x)).toVar(), safe: any = select(d.abs().greaterThan(1e-7), d, float(1e7));
  const a: any = e.x.mul(y.y).sub(e.y.mul(y.x)).div(safe).clamp(-40, 40).toVar(), b: any = x.x.mul(e.y).sub(x.y.mul(e.x)).div(safe).clamp(-40, 40).toVar();
  return v => v.add(dFdx(v).mul(a)).add(dFdy(v).mul(b));
};
