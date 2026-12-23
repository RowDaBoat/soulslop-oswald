/**
 * The room of the retro look is painted, not filtered. Every modelled stone is a little picture of its own: whole texels, a light upper edge, a dark lower one,
 * clusters instead of noise, now and then a crack or a neighbouring hue. Vault, rubble, plaster, bones and wood wear painted tiles (art/smith/retro_room.mjs).
 */
import * as THREE from 'three/webgpu';
import { snappedClip } from '../api';
import { rig } from '../rig';
import { noise3 } from '../tex';
import {
  Fn, If, Loop, abs, attribute, cameraPosition, dFdx, dFdy, diffuseColor, dot, float, floor, fwidth, hash, int, ivec2, length, max, min, mix, mod, normalViewGeometry, normalWorldGeometry, normalize,
  positionWorld, renderGroup, round, select, sin, smoothstep, step, texture, textureLoad, uniformArray, uv, varying, vec2, vec3, vec4,
} from '../tsl';
import { lensGap, view } from '../view';
import { baked, basin, hasBake, inTheWay, wetness } from './arena';
import { barClip, barLight, layBars } from './bars';
import { measure } from './measure';
import { layPieces } from './pieces';
import { chrome } from './retro';
import { blobShade, dressed, drawnOf, fogged, isPainted, lightAt, onTexel, pal, paint, picture, pulse, sieve, surface, swim, texels, vivid, wheelAt, type Drawn } from './retro.kit';
import { channels, make, own } from './shared';
import { lum } from './souls';

/** texels per metre on everything that is built of stone */
const GRAIN = 24;

/* ------------------------------------------------------------------ stones */

/** eight steps from the joint to the edge that catches the light. The first of every kind is the common one, the others are its neighbours */
const RAMPS = {
  wall: ['180e34 382668 573e90 7659ae 9478c8 b094de d0b8f2 f4e6ff', '180e34 2e2c70 484a98 646ab8 828cd0 a4b0e4 c8d4f6 f0f6ff', '180e34 46245e 6c3a80 90529c b070b4 cc94cc e8bce4 ffe6fa'],
  trim: ['160f32 34306c 505494 6e78b4 8c9acc acbae0 d0dcf2 f8fcff', '160f32 3e2e6c 5e4c94 7e6cb4 9e8ecc beb0e0 dcd2f2 fcf6ff', '160f32 2c3a6c 465e94 6080b0 7ca0c8 9cbedc c4def0 f4fcff'],
  floor: ['081a2c 104448 206a5c 389478 58b494 80ceac b0eac8 ecfff0', '081a2c 143e54 286878 408c94 62acac 8accc4 bce8dc f0fff8', '081a2c 1c4c38 34784c 509c60 74ba78 9cd494 c8efb4 f4ffdc', '081a2c 24405c 3c6480 58869c 7aa8b4 a0c6cc cae4e2 f4fffc'],
  moss: ['06141c 0c2c2c 164a3c 24684a 3c8854 66a85c a0cc6c e0f09c'],
  bone: ['2c1236 60344c 98664e c89c66 e8ca8c faecc0 fffce8 ffffff'],
};
const rows: string[] = [], ROW = {} as Record<keyof typeof RAMPS, number>;
for (const k in RAMPS) { const q = k as keyof typeof RAMPS; ROW[q] = rows.length; rows.push(...RAMPS[q]); }
const colours = uniformArray(rows.flatMap(r => r.split(' ').map(h => { const c = new THREE.Color('#' + h); return new THREE.Vector3(c.r, c.g, c.b); })), 'vec3').setGroup(renderGroup);

/** the face of a stone, 64 x 64 texels that tile. R = tone (128 = as it is, 32 a step), G = cracks (255 the gap, 128 its lit lip), B = noise for ragged borders */
let faceMap: THREE.DataTexture | null = null;
function makeFace(): THREE.DataTexture {
  const n = 64, tone = new Int8Array(n * n), crack = new Uint8Array(n * n), d = new Uint8Array(n * n * 4), at = (x: number, y: number): number => ((y % n + n) % n) * n + ((x % n + n) % n);
  let seed = 7;
  const rnd = (): number => { seed = Math.imul(seed ^ seed >>> 15, 0x2c1b3c6d) + 0x9e3779b9 | 0; seed = Math.imul(seed ^ seed >>> 12, 0x297a2d39); return ((seed ^ seed >>> 15) >>> 0) / 4294967296; };
  const clouds = (cell: number): ((x: number, y: number) => number) => {
    const m = n / cell, L = Array.from({ length: m * m }, rnd), g = (x: number, y: number): number => L[((y % m + m) % m) * m + ((x % m + m) % m)], s = (t: number): number => t * t * (3 - 2 * t);
    return (x, y) => { const u = x / cell, v = y / cell, i = Math.floor(u), j = Math.floor(v), a = s(u - i), b = s(v - j); return (g(i, j) * (1 - a) + g(i + 1, j) * a) * (1 - b) + (g(i, j + 1) * (1 - a) + g(i + 1, j + 1) * a) * b; };
  };
  const big = clouds(16), small = clouds(4);
  for (let y = 0; y < n; y++) for (let x = 0; x < n; x++) { const v = big(x, y) * .55 + small(x, y) * .45; tone[at(x, y)] = v < .38 ? -1 : v > .64 ? 1 : 0; }
  for (let i = 0; i < 46; i++) { const x = rnd() * n | 0, y = rnd() * n | 0, l = 2 + rnd() * 4 | 0, s = rnd() < .6 ? -1 : 1; for (let k = 0; k < l; k++) tone[at(x + k, y)] = s; }
  for (let i = 0; i < 30; i++) { const x = rnd() * n | 0, y = rnd() * n | 0; tone[at(x, y)] = -2; if (rnd() < .6) tone[at(x + 1, y)] = -2; tone[at(x, y - 1)] = 1; }
  for (let i = 0; i < 7; i++) {
    let x = rnd() * n, y = rnd() * n, a = rnd() * 6.28;
    for (let k = 0, l = 9 + rnd() * 14; k < l; k++) { crack[at(Math.round(x), Math.round(y))] = 255; const u = at(Math.round(x), Math.round(y) - 1); if (!crack[u]) crack[u] = 128; a += (rnd() - .5) * 1.5; x += Math.cos(a); y += Math.sin(a); }
  }
  for (let i = 0; i < n * n; i++) { d[i * 4] = 128 + tone[i] * 32; d[i * 4 + 1] = crack[i]; d[i * 4 + 2] = rnd() * 255; d[i * 4 + 3] = 255; }
  const t = new THREE.DataTexture(d, n, n);
  t.name = 'retro stone';
  t.needsUpdate = true;
  return t;
}

/** Colour of a modelled stone at the current texel. `kind` = first row of its colours, how many it has, share of cracked stones. `mask` = weathering of the corner, y moss, z dirt (nearly 1 in a joint), w soot */
const stoneSkin = (kind: any, mask: any): { texel: any; colour: any } => {
  const p: any = attribute('_piece', 'vec4').toVar(), both: any = round(p.z.mul(32767)).toVar(), n: any = vec2(mod(both, 128), floor(both.div(128))).toVar(), t: any = p.xy.mul(256).toVar();
  const luck: any = p.w.abs().toVar(), r1: any = luck.mul(7.13).fract(), r2: any = luck.mul(31.7).fract(), r3: any = luck.mul(91.3).fract().toVar(), r4: any = luck.mul(57.1).fract().toVar();
  const cell: any = floor(t).clamp(vec2(0), n.sub(1)).toVar(), face: any = textureLoad(faceMap ??= makeFace(), ivec2(mod(cell.add(floor(vec2(r1, r2).mul(64))), 64))).toVar(), rough: any = face.b.sub(.5);
  const shift: any = round(face.r.mul(255).sub(128).div(32)).toVar(), whole: any = shift.greaterThan(-.5).select(float(1), float(0)), flat: any = step(0, p.w);
  // where a texel is smaller than a pixel of the console, edges and joints lose their contrast instead of glittering while the camera moves
  const fine: any = float(1).div(max(length(dFdx(t)), length(dFdy(t))).mul(3).max(1)).clamp(.25, 1).toVar(), edge = (d: any): any => d.lessThan(.5).select(fine, float(0));
  const tone: any = float(4).add(shift).add(select(r3.lessThan(.2), float(-1), select(r3.greaterThan(.86), float(1), float(0)))).toVar();
  // light comes from the upper left. Where a corner is chipped the light edge is missing
  If(n.y.greaterThan(2.5), () => {
    tone.addAssign(edge(n.y.sub(1).sub(cell.y)).mul(whole.mul(2)).mul(flat.mul(.5).add(.5)).sub(edge(cell.y).mul(flat.add(1))));
    tone.addAssign(edge(cell.x).mul(whole).sub(edge(n.x.sub(1).sub(cell.x))).mul(flat));
  });
  const gap: any = face.g.mul(r4.lessThan(kind.z).select(float(1), float(0))).mul(flat);
  tone.assign(select(gap.greaterThan(.8), float(1), select(gap.greaterThan(.3), tone.add(1), tone)));
  tone.subAssign(mask.w.mul(3).add(mask.x.mul(.9)).add(rough.mul(.8)));
  tone.assign(mix(tone, select(mask.z.greaterThan(.72), float(0), select(mask.z.greaterThan(.56), min(tone, 1.4), tone)), smoothstep(.2, .7, fine)));
  tone.assign(round(tone).clamp(0, 7));
  const hue: any = r1.lessThan(.70).select(float(0), floor(r2.mul(kind.y.sub(1))).add(1)), row: any = select(mask.y.mul(smoothstep(6, 4, positionWorld.y)).add(rough.mul(.5)).greaterThan(.5), float(ROW.moss), kind.x.add(hue));
  return { texel: t, colour: colours.element(int(row.mul(8).add(tone))) };
};

/* --------------------------------------------------------------------- sky */

/** the night of a paperback cover: ink blue above, violet at the horizon, banks of moonlit cloud, stars of one pixel, a moon far too large */
const paintedSky = (): any => {
  const d: any = normalize(positionWorld.sub(cameraPosition)), q: any = d.mul(34), id: any = floor(q), h: any = hash(id.x.add(id.y.mul(157)).add(id.z.mul(811)).add(90000)).toVar();
  const at: any = vec3(h.mul(7.13).fract(), h.mul(31.7).fract(), h.mul(91.3).fract()).mul(.6).add(.2), size: any = length(fwidth(q)).mul(1.1), star: any = length(q.sub(id).sub(at)).lessThan(size).select(h.mul(13.7).fract().mul(1.2).add(.3), float(0));
  const cloud: any = smoothstep(.42, .78, noise3(d.mul(vec3(1.3, 3.1, 1.3)).add(vec3(view.time.mul(.002), 0, 0))).x).toVar();
  const m: any = dot(d, rig.moonDir).max(0).toVar(), disc: any = step(.9975, m), spots: any = smoothstep(.52, .60, noise3(d.mul(9)).y).mul(.28).oneMinus();
  const sky: any = mix(vec3(.018, .115, .30), vec3(.010, .035, .155), smoothstep(.02, .36, d.y)).add(vec3(.030, .095, .240).mul(cloud)).add(vec3(1, 1, .8).mul(star.mul(smoothstep(.35, .1, cloud)).mul(step(.55, h))));
  return mix(sky.add(vec3(.05, .30, .42).mul(m.pow(60).mul(.9).add(m.pow(12).mul(.25)))), vec3(.74, 1.0, .98).mul(spots), disc);
};

/** Metres between a window and the painted night behind it. So near that whoever fights in the hall always has the moon and the towers in their windows */
const BEHIND = 4, TEXEL = .0625;
/** The picture lives: clouds drift behind the towers and over the moon, stars twinkle, now and then one falls. All of it in the texels of the picture (art/smith/retro_room.mjs, env_sky) */
const nightWindow = (): any => {
  const d: any = normalize(positionWorld.sub(cameraPosition)), along: any = abs(normalWorldGeometry.z).greaterThan(.5), hit: any = positionWorld.add(d.mul(float(BEHIND).div(along.select(abs(d.z), abs(d.x)).max(.05)))).toVar();
  const u: any = along.select(hit.x, hit.z.add(9)).toVar(), scene: any = picture(vec2(float(12).sub(u).div(24), float(10).sub(hit.y).div(10).clamp(.004, .996))).rgb.toVar(), front: any = scene.r.greaterThan(scene.g).toVar();
  const at: any = vec2(u, hit.y).div(TEXEL).toVar(), cell: any = floor(at).toVar(), dot1: any = max(fwidth(at.x), fwidth(at.y)).mul(1.6).max(.5).toVar(); // half a texel, but never less than half a pixel of the console
  const bank = (up: number): any => noise3(vec3(cell.x.mul(.011).add(view.time.mul(.007)), cell.y.add(up).mul(.046), 1.7)).x.mul(.78).add(noise3(vec3(cell.x.mul(.04).add(view.time.mul(.012)), cell.y.add(up).mul(.13), 5.1)).x.mul(.22));
  const thick: any = bank(0).add(mod(cell.x.add(cell.y), 2).sub(.5).mul(.035)).toVar(), cloud: any = smoothstep(.54, .66, thick).toVar(), lit: any = cloud.greaterThan(.17).and(bank(2).lessThan(.555));
  const id: any = floor(at.div(11)), h: any = hash(id.x.add(id.y.mul(157)).add(9000)).toVar(), q: any = abs(at.sub(id.mul(11)).sub(floor(vec2(h.mul(7.13).fract(), h.mul(31.7).fract()).mul(9)).add(1.5))).toVar(), wink: any = sin(view.time.mul(h.mul(3).add(1.3)).add(h.mul(40))).toVar();
  const star: any = max(q.x, q.y).lessThan(dot1).select(wink.mul(.4).add(.75), float(0)).max(min(q.x, q.y).lessThan(dot1).and(max(q.x, q.y).lessThan(wink.mul(3))).and(h.greaterThan(.72)).select(float(.45), float(0))).mul(step(.30, h));
  // a falling star, every eleven seconds, in one of the two windows
  const turn: any = view.time.div(11), r: any = hash(floor(turn).add(77)).toVar(), age: any = turn.fract().mul(11).toVar(), way: any = vec2(r.mul(71).fract().greaterThan(.5).select(float(-.82), float(.82)), -.57).toVar();
  const rel: any = cell.add(.5).mul(TEXEL).sub(vec2(r.greaterThan(.5).select(float(6.6), float(-6.6)).sub(way.x.mul(1.6)), r.mul(13).fract().mul(1.2).add(8.2)).add(way.mul(age.mul(6.5)))).toVar(), back: any = dot(rel, way).negate().toVar(), off: any = abs(rel.x.mul(way.y).sub(rel.y.mul(way.x)));
  const fall: any = age.lessThan(.7).and(back.greaterThan(0)).and(back.lessThan(1.3)).and(off.lessThan(dot1.mul(TEXEL))).select(back.div(1.3).oneMinus(), float(0));
  const night: any = mix(scene.add(vec3(.85, .95, 1).mul(star.mul(lum(scene).lessThan(.16).select(float(1), float(0))))), lit.select(vec3(.20, .42, .78), vec3(.045, .10, .34)), round(cloud.mul(3)).div(3).mul(lum(scene).greaterThan(.3).select(float(.34), float(.72)))).add(vec3(.8, 1, 1).mul(fall));
  return front.select(scene.mul(scene.r.greaterThan(.2).select(float(1.5), float(1))), night);
};

/* -------------------------------------------------------------- everything */

/** mirrored fires on wet stone: exact sideways, long towards the viewer, like lanterns on a painted river. rgb = colour, a = how much of it */
const streaks = (P: any, V: any): any => {
  const heat: any = float(0).toVar(), side: any = normalize(V.xz).negate().toVar(), gone: any = length(P.sub(cameraPosition)).max(.3).toVar(), row: any = floor(gone.log2().mul(26)).toVar();
  const sway: any = sin(row.mul(1.9).add(view.time.mul(1.7))).mul(.018).toVar();
  Loop({ start: int(0), end: rig.torchCount, type: 'int', condition: '<' }, ({ i }: any) => {
    const t: any = rig.torchPos.element(i), d: any = t.xyz.sub(P).toVar(), flat: any = length(d.xz).max(.2).toVar(), q: any = flat.div(t.w.mul(1.15)).toVar();
    If(q.lessThan(1), () => {
      const across: any = abs(d.x.mul(side.y).sub(d.z.mul(side.x)).div(flat).add(sway)), front: any = smoothstep(.2, .8, dot(d.xz, side).div(flat));
      const slope: any = abs(d.y.div(flat).sub(V.y.div(length(V.xz).max(.05))));
      heat.addAssign(smoothstep(.085, .012, across).mul(front).mul(smoothstep(1.1, .02, slope)).mul(q.oneMinus().pow(.6)).mul(rig.torchCol.element(i).x.mul(.045).min(1.5)).mul(sin(row.mul(2.7)).greaterThan(-.35).select(float(1), float(0))).mul(smoothstep(1.6, 4.5, gone)));
    });
  });
  const tone: any = floor(heat.min(1.2).mul(5).add(.4)).div(5).toVar();
  return vec4(mix(pal.ember, mix(pal.fire, pal.core, smoothstep(.6, 1.2, tone)), smoothstep(.1, .5, tone)), tone.mul(.85).min(.9));
};

/** what a graph of this file reads from its material */
interface Thing extends Drawn {
  /** built of single stones: see `stoneSkin` */
  stones: THREE.Vector3;
  /** colours of what nobody has painted: 0 = the violets of the room, 1 = its own hue in flat tones, 2 = ivory */
  make: number;
  /** Light of its own, and how much of its hue it keeps in that. The dead and their bars have to be found in the dark, and where a slab is missing one sees earth and not a black hole */
  self: THREE.Vector3; keep: number;
  /** 1 = iron, 1 = water in a basin */
  iron: number; vessel: number;
}
const night = () => make('retro night', () => {
  const m = new THREE.NodeMaterial();
  m.vertexNode = snappedClip;
  m.outputNode = Fn(() => vec4(isPainted().select(nightWindow(), paintedSky()), 1))();
  return m;
});
/** `stones` = built of single stones, `melts` = in front of the lens, `bake` = has a place in the baked light */
const graphOf = (stones: boolean, melts: boolean, textured: boolean, bake: boolean) => make(`retro room ${stones} ${melts} ${textured} ${bake}`, () => {
  const m = new THREE.NodeMaterial(), T = channels(), st: any = textured ? swim(uv(), .20) : vec2(0), Nv: any = varying(normalViewGeometry, 'v_retroNormal');
  if (!stones) m.colorNode = surface(st);
  m.vertexNode = melts ? barClip : snappedClip;
  if (melts) m.maskNode = lensGap(.8, 1.7, sieve);

  m.outputNode = Fn(() => {
    const mask: any = attribute('_mask', 'vec4').toVar(), skin = stones ? stoneSkin(own<Thing>(o => o.stones, new THREE.Vector3()), mask) : null;
    const on = onTexel(skin ? skin.texel : textured ? st.mul(texels()) : positionWorld.xz.mul(GRAIN));
    const P: any = on(positionWorld).toVar(), Ng: any = normalWorldGeometry, N: any = normalize(Ng.add(on(Ng).sub(Ng).clamp(-.35, .35))).toVar(), up: any = smoothstep(.6, .9, N.y).toVar();
    let a: any;
    if (skin) a = skin.colour.toVar();
    else {
      const raw: any = diffuseColor.rgb.toVar(), v: any = lum(raw).div(.20).toVar(); // about 1 for the average stone
      const k: any = v.pow(.85).mul(.62), ramp: any = mix(mix(vec3(.05, .02, .15), vec3(.33, .21, .62), smoothstep(.10, .58, k)), vec3(.80, .60, .92), smoothstep(.62, 1.25, k));
      const tint: any = own<Thing>(o => o.tint, new THREE.Vector3()), how: any = own<Thing>(o => o.make), l: any = lum(raw).max(.001), flat: any = round(l.sqrt().mul(6)).max(.6).div(6).pow(2);
      const ivory: any = colours.element(int(round(smoothstep(.02, .42, l).mul(5)).add(ROW.bone * 8 + 1))).mul(1.7), hue: any = vivid(raw.mul(flat.div(l)), 1.8).pow(vec3(.85)).mul(1.6).mul(tint.mul(.5).add(.6));
      a = isPainted().select(raw.mul(tint), select(how.greaterThan(1.5), ivory, select(how.greaterThan(.5), hue, ramp))).toVar();
    }

    const lm: any = bake ? on(uv(1)).toVar() : null, D: any = bake ? texture(baked.direct!, lm).level(0).toVar() : null;
    const light: any = lightAt(P, N, D ? D.r.mul(1.2).min(1) : float(1), D ? D.g : rig.cookie(P)).toVar();
    if (D) light.mulAssign(D.b.mul(.8).add(.2));
    if (bake && baked.indirect) light.a.addAssign(lum(texture(baked.indirect, lm).level(0).rgb).mul(.30));

    const c: any = paint(a, light).mul(mix(float(1), blobShade(P), up)).toVar(), glare: any = light.rgb.add(pal.fire.mul(light.a.min(1.5))).toVar();
    const shine: any = smoothstep(.3, .8, T.metal).mul(own<Thing>(o => o.chrome));
    c.assign(mix(c, a.mul(chrome(normalize(Nv))).mul(glare).mul(1.6), shine));
    if (!stones) c.assign(max(c, mix(vec3(lum(a)), a, own<Thing>(o => o.keep)).mul(own<Thing>(o => o.self, new THREE.Vector3()))));
    // Iron has a light edge from the left. From afar a bar is a line of one tone (bars.ts says which ones are dark). Next to a fire it stays black before the bright wall
    if (melts) c.assign(max(c, vec3(.19, .15, .31).mul(own<Thing>(o => o.iron)).mul(smoothstep(.30, .06, light.a)).mul(mix(
      smoothstep(.42, .60, dot(normalize(Nv), normalize(vec3(-.74, .44, .50)))), barLight.mul(.72), smoothstep(6, 9, length(P.sub(cameraPosition)))))));
    // The wheel in the vault carries its own light: warm iron that gets lost in the dark up the chain, and wax that glows
    const high: any = P.y.sub(wheelAt.y), wheel: any = melts ? length(P.xz.sub(wheelAt.xz)).lessThan(wheelAt.w).and(high.greaterThan(0)).toVar() : null;
    if (melts) c.assign(wheel.select(mix(vec3(.85, .46, .17), mix(vec3(.17, .062, .024), vec3(.03, .016, .045), smoothstep(.5, 1.3, high)), own<Thing>(o => o.iron)), c));

    // puddles: a flat bright mirror with moving glints
    const vessel: any = own<Thing>(o => o.vessel), w: any = max(wetness(P, N, float(0), mask.x), vec2(vessel)).toVar(), wet: any = w.y.mul(smoothstep(1.4, .8, P.y).max(vessel)), V: any = normalize(cameraPosition.sub(P)), W: any = floor(P.mul(22)).div(22);
    const glint: any = sin(W.x.mul(5).add(view.time.mul(1.4))).mul(sin(W.z.mul(6.1).sub(view.time))).mul(.5).add(.5).pow(10);
    c.assign(mix(c, c.mul(.5).add(glare.mul(vec3(.15, .25, .36)).mul(V.y.max(0).oneMinus().mul(1.5).add(.35))).add(glare.mul(glint).mul(.25)), wet.mul(.85)));
    // and long streaks of fire in everything that is damp, broken into a few flat tones
    const film: any = max(w.x.mul(.45).add(.35), wet).mul(up).mul(smoothstep(1.2, .4, P.y)).toVar();
    If(film.greaterThan(.02), () => {
      const s: any = streaks(P, V).toVar();
      c.assign(mix(c, s.rgb, s.a.mul(film)));
    });
    if (!stones) c.addAssign(vivid(T.emissive.mul(pulse()), 1.3).min(3));
    return vec4(fogged(c), wheel ? wheel.select(float(.8), float(1)) : 1);
  })();
  return m;
});

/** first row of its colours, how many it has, share of cracked stones */
const BUILT: [RegExp, keyof typeof RAMPS, number][] = [[/floor/i, 'floor', .34], [/trim/i, 'trim', .16], [/stone$/i, 'wall', .16]];

export function retroArena(src: THREE.MeshStandardMaterial, mesh: THREE.Mesh): THREE.Material {
  const name = src.name, built = BUILT.find(b => b[0].test(name)), bones = /bone$|skel|skull/i.test(name), marble = /statue/i.test(name), wall = /bonewall/i.test(name), dirt = /dirt/i.test(name);
  const lay = built ? (m: THREE.Mesh): void => layPieces(m, GRAIN) : inTheWay.test(name) ? (m: THREE.Mesh): void => layBars(m, /iron|chain/i.test(name)) : null;
  if (lay) {
    // all meshes with this material share the shader, so all of them need the attribute
    let top: THREE.Object3D = mesh;
    while (top.parent) top = top.parent;
    top.traverse(o => { if ((o as THREE.Mesh).isMesh && (o as THREE.Mesh).material === src) lay(o as THREE.Mesh); });
  }
  const g = mesh.geometry.attributes, data = drawnOf(src, measure(mesh).uvPerMetre, GRAIN, .5);
  if (wall) data.tint.multiplyScalar(1.7); // the ossuary lies deep in its niche
  return dressed<Thing>(src, /sky/i.test(name) ? night() : graphOf(!!built && !!g._piece, inTheWay.test(name), !!g.uv, hasBake(mesh)), {
    ...data, stones: built ? new THREE.Vector3(ROW[built[1]], RAMPS[built[1]].length, built[2]) : new THREE.Vector3(),
    make: bones || marble ? 2 : /wood|door|prop|iron|metal|chain|rust|gold|cloth|moss|candle|wax|barrel|chest/i.test(name) ? 1 : 0,
    self: bones || marble ? new THREE.Vector3(.26, .24, .33) : wall ? new THREE.Vector3(.20, .17, .24) : new THREE.Vector3().setScalar(dirt ? .20 : 0), keep: dirt ? 1 : .6,
    iron: /iron|chain/i.test(name) ? 1 : 0, vessel: basin.test(name) ? 1 : 0,
  });
}
