/**
 * The 1997 look. Unlit node materials that know the torches only as numbers: light is a designed colour ramp (indigo > magenta > orange > yellow), metal is a
 * painted sphere map, texels stay square, vertices sit on whole pixels. Here: the fighters. The room is in retro.room.ts, what both share in retro.kit.ts.
 */
import * as THREE from 'three/webgpu';
import { dissolve } from '../api';
import { rig } from '../rig';
import { Fn, If, abs, diffuseColor, distance, dot, float, floor, fwidth, max, mix, mx_fractal_noise_float, normalGeometry, normalViewGeometry, normalWorldGeometry, normalize, positionGeometry, positionView, positionWorld, select, smoothstep, texture, uv, varying, vec2, vec3, vec4 } from '../tsl';
import { melt, type CharacterInfo } from './character';
import { measure } from './measure';
import { SAMPLES, aura, dressed, drawnOf, fogged, isPainted, lightAt, pal, paint, pulse, sieve, soul, spriteClip, struck, surface, swim, vivid, type Drawn } from './retro.kit';
import { channels, make, own } from './shared';
import { lum } from './souls';
import { lensLine } from '../view';

export { aura, blobs, nudge, pal, pending, SAMPLES } from './retro.kit';
export { retroArena } from './retro.room';

/** painted chrome: a dark sky that gets lighter towards the horizon, one hard line of light, black below it, a dull glow from the floor */
let chromeMap: THREE.DataTexture | null = null;
function makeChrome(): THREE.DataTexture {
  const n = 64, d = new Uint8Array(n * n * 4);
  const blend = (a: number[], b: number[], t: number) => a.map((v, i) => v + (b[i] - v) * Math.min(1, Math.max(0, t)));
  for (let y = 0; y < n; y++) for (let x = 0; x < n; x++) {
    const u = (x + .5) / n * 2 - 1, v = 1 - (y + .5) / n * 2, r = Math.hypot(u, v), h = v + Math.sin(u * 5.2) * .045;
    const c = h > .56 ? blend([92, 96, 112], [30, 30, 42], (h - .56) / .44) : h > .24 ? blend([164, 170, 184], [92, 96, 112], (h - .24) / .32) : h > .04 ? blend([255, 255, 255], [196, 202, 214], (h - .04) / .2)
      : h > -.14 ? blend([10, 8, 14], [34, 28, 38], (h + .14) / .18) : h > -.34 ? blend([112, 92, 88], [70, 58, 62], (-h - .14) / .2) : blend([70, 58, 62], [18, 14, 24], (-h - .34) / .5);
    const edge = r > .86 ? 1 + (r - .86) * 2.4 : 1, s = Math.max(0, 1 - ((u + .38) ** 2 + (v - .42) ** 2) / .022);
    for (let k = 0; k < 3; k++) d[(y * n + x) * 4 + k] = Math.min(255, c[k] * edge + s * 255);
    d[(y * n + x) * 4 + 3] = 255;
  }
  const t = new THREE.DataTexture(d, n, n, THREE.RGBAFormat);
  t.colorSpace = THREE.SRGBColorSpace;
  t.magFilter = t.minFilter = THREE.LinearFilter;
  t.needsUpdate = true;
  t.name = 'retro chrome';
  return t;
}
export const chrome = (n: any): any => texture(chromeMap ??= makeChrome(), n.xy.mul(vec2(.47, -.47)).add(.5)).level(0).rgb;

/* --------------------------------------------------------------- materials */

const burn = (unit: any): any => mx_fractal_noise_float(positionGeometry.mul(unit.mul(5)), 3).mul(.5).add(.5);
/** the two hard burning edges of the dissolve: rgb + 1 where they are */
const burnSteps = (d: any, unit: any): any => {
  const c: any = vec4(0).toVar();
  If(d.greaterThan(.001), () => {
    const b: any = burn(unit).sub(d.mul(1.15).sub(.05));
    c.assign(select(b.lessThan(.03), vec4(1, .9, .3, 1), select(b.lessThan(.075), vec4(1, .45, .1, 1), vec4(0))));
  });
  return c;
};
/** The eye slit of the knight's helm in the pose his model was built in, metres: how high it is, how far it reaches to the side, where his eyes are. In the model it is 8 mm high and falls between two
 *  pixels from the front. So it is drawn the way a sprite painter would: never thinner than a pixel, with a glint of light in each eye */
const SLIT = { y: 1.693, reach: .105, eye: .036, front: .04 };
const face = (c: any): void => {
  const p: any = positionGeometry, x: any = abs(p.x), up: any = abs(p.y.sub(SLIT.y)), half: any = fwidth(p.y).mul(SAMPLES * .8).clamp(.011, .022), dark: any = vec3(.004, .004, .012);
  const slit: any = p.z.greaterThan(SLIT.front).and(up.lessThan(half)).and(x.lessThan(SLIT.reach)).and(x.greaterThan(.008)), lining: any = p.z.lessThan(SLIT.front).and(up.lessThan(.03)).and(normalGeometry.z.greaterThan(.5));
  c.assign(select(slit, select(abs(x.sub(SLIT.eye)).lessThan(half.mul(.75)), mix(dark, vec3(.52, .84, 1.05), soul), dark), select(lining, dark, c)));
};
/** what the graph of a fighter and of what he carries reads from its material */
interface Figure extends Drawn {
  /** metres per geometry unit */
  metres: number;
  /** 1 = plates of the knight: dark steel without a hue, however blue their painter mixed them. Blue belongs to the blade, violet and teal to the room */
  cold: number;
  /** 1 = the sword: its blade shines by itself */
  gleam: number;
  /** 1 = the plates of which the knight's helm is a part */
  helm: number;
  /** share of the torches' heat that reaches it, and how hard that is held down. The mace hangs in its own fire and would glow brown, Oswald would turn orange in every blow: both are black iron, the light is around them */
  heat: THREE.Vector2;
  mace: number;
  /** tells the pipeline what to draw around it: .5 a dark line, 1 nothing. Below 0: glass, there alpha is what it always is */
  tag: number;
}
/** `burns` = belongs to the body that burns away at the end */
const graphOf = (info: CharacterInfo, burns: boolean, textured: boolean) => make(`retro figure ${info.who} ${burns} ${textured}`, () => {
  const m = new THREE.NodeMaterial(), T = channels(), D = dissolve[info.who], metres = own<Figure>(o => o.metres), cold = own<Figure>(o => o.cold), mace = own<Figure>(o => o.mace);
  m.colorNode = surface(textured ? swim(uv(), .12) : vec2(0));
  melt(m, info, D, metres, sieve.mul(.95).add(.05)); // so that two pixels of sixteen are left of Oswald where he stands before the knight
  m.vertexNode = spriteClip(info.who);
  const N: any = normalWorldGeometry, lit: any = varying(Fn(() => lightAt(positionWorld, N, float(1), rig.cookie(positionWorld)))(), 'v_retroLight'), Nv: any = varying(normalViewGeometry, 'v_retroNormal');

  m.outputNode = Fn(() => {
    const raw: any = diffuseColor.rgb.toVar(), n: any = normalize(Nv).toVar(), light: any = vec4(lit).toVar();
    // stronger, lighter colours than the realistic texture has; black becomes ink violet instead of a grey hole
    const derived: any = vivid(raw, 1.7).pow(vec3(.86)).mul(1.25).mul(mix(vec3(.70, .56, 1.25), vec3(1), smoothstep(.03, .22, max(max(raw.r, raw.g), raw.b)))).add(vec3(.008, .006, .030));
    const distant: any = smoothstep(7, 17, positionView.z.negate()).toVar(), a: any = isPainted().select(raw, derived).mul(own<Figure>(o => o.tint, new THREE.Vector3())).toVar(), steel: any = smoothstep(.25, .75, T.metal).toVar();
    const grey: any = lum(a), blue: any = smoothstep(.2, .6, a.b.sub(a.r).div(a.b.max(.01)));
    a.assign(mix(a, vec3(.98, .97, 1.06).mul(mix(grey.pow(1.5), grey, blue)), steel.mul(cold).mul(a.b.greaterThan(a.r.mul(.9)).select(float(1), float(0)))));
    const heat: any = own<Figure>(o => o.heat, new THREE.Vector2());
    light.a.assign(light.a.mul(heat.x).div(light.a.mul(heat.y).add(1)));
    const key: any = pal.key.mul(dot(n, normalize(vec3(-.45, .62, .64))).max(0)).mul(distant.mul(1.3).add(1)), all: any = vec4(mix(light.rgb, vec3(lum(light.rgb)), .65).add(key), light.a).toVar(), glare: any = all.rgb.add(pal.fire.mul(all.a.min(1.5)).mul(.7)).toVar();
    const shine: any = steel.mul(own<Figure>(o => o.chrome)).mul(distant.mul(-.45).add(1)).toVar(), // less chrome far away, there it only glitters
      hue: any = a.div(max(max(a.r, a.g), a.b).max(.02)), mirror: any = chrome(n);
    // bright steel and gold show all of the chrome. Black iron shows its one hard line of light and stays black beside it: a soft sheen, or one in the colour of the fires, is a brown plate
    const bright: any = smoothstep(.05, .30, max(max(a.r, a.g), a.b)).toVar(), gilt: any = smoothstep(.10, .18, a.g.div(a.r.max(.02))).mul(smoothstep(.25, .55, a.r.sub(a.b).div(a.r.max(.02)))).mul(bright).toVar();
    const metal: any = a.mul(.7).add(hue.mul(bright).mul(.12)).mul(mirror.mul(lum(mirror).pow(mix(mix(.5, 1.15, cold), .5, gilt))).mul(mix(mix(2.1, 3.6, cold), 2.1, gilt))).mul(glare.mul(.7).add(.35)).add(paint(a, all).mul(.40)).add(vec3(.17, .16, .20).mul(smoothstep(.42, .95, lum(mirror))).mul(lum(all.rgb).add(.30)).mul(bright.oneMinus()));
    const c: any = mix(paint(a, all), metal, shine).toVar(), edge: any = float(1).sub(abs(n.z)).pow(2.5);
    // form in four flat steps, as a sprite is shaded: light from the upper left, a clear shadow side. It holds plates, gold and cloth together where the texture alone is a pattern
    const form: any = floor(dot(n, normalize(vec3(-.50, .60, .62))).mul(.5).add(.5).mul(4).clamp(0, 3.99)).mul(.27).add(.34).toVar();
    // gold keeps glowing on the shadow side and turns to copper there, half as bright it would be brown
    const shade: any = mix(form, float(1), gilt.mul(.38)).toVar();
    c.assign(max(c, a.mul(gilt).mul(.72)).mul(vec3(shade, shade.pow(gilt.mul(.45).add(1)), shade.pow(gilt.mul(.9).add(1)))));
    // The blade is the brightest thing about the knight: nearly white along the edges, blue in the fuller. Lit like the rest of him it would be darker than the floor in the moonlight
    if (info.who === 'knight') c.assign(mix(c, mix(vec3(.08, .36, 1.2), vec3(.95, 1.35, 1.6), smoothstep(.15, .60, a.g)).mul(form.mul(.35).add(.72)), steel.mul(smoothstep(.5, .8, a.b.sub(a.r).div(a.b.max(.01)))).mul(own<Figure>(o => o.gleam)).mul(soul)));
    // a thin line of light around him, gold on the gold of the boss, silver for the knight, weaker in the distance. On black iron it is a cold sheen
    c.addAssign(mix(info.who === 'oswald' ? vec3(.13, .12, .17) : vec3(.60, .66, .80), vec3(1.0, .52, .14), gilt).mul(edge.mul(N.y.mul(.4).add(.6)).mul(distant.mul(-.42).add(.6))));
    c.addAssign(vivid(T.emissive.mul(pulse()), 1.3).min(3));
    if (info.who === 'knight' && burns) If(own<Figure>(o => o.helm).greaterThan(.5), () => face(c));
    if (burns) { const b: any = burnSteps(D, metres).toVar(); c.assign(mix(c, b.rgb.mul(1.7), b.a)); }
    // struck: Oswald flashes in the white of hot metal, the knight in pure red. Any lighter red is the colour of skin, and he would stand there naked
    c.assign(mix(c, (info.who === 'oswald' ? vec3(1.5, 1.42, 1.2) : vec3(1.25, .03, .06)).mul(form), struck[info.who]));
    // .25 = the golden line of the aura, where it burns around the head of the mace. No line of any kind around the pixels that are left of him and of the mace where they thin out
    const whole: any = info.who === 'oswald' ? lensLine(float(1), float(.9)).toVar() : null, tag: any = whole ? select(whole, own<Figure>(o => o.tag), float(1)) : own<Figure>(o => o.tag), inAura: any = (whole ? whole.and(mace.greaterThan(.5)) : mace.greaterThan(.5)).and(aura.w.greaterThan(.02)).and(distance(positionWorld, aura.xyz).lessThan(.40));
    return vec4(fogged(c), select(tag.lessThan(0), diffuseColor.a, select(inAura, float(.25), tag)));
  })();
  return m;
});

export function retroCharacter(src: THREE.MeshStandardMaterial, mesh: THREE.Mesh, info: CharacterInfo): THREE.Material {
  const M = measure(mesh), boss = info.who === 'oswald', mace = /^mace/i.test(src.name), chip = src.name === 'stone_chip', sword = /sword/i.test(src.name), data = drawnOf(src, M.uvPerMetre, boss ? 52 : 84, .85);
  if (chip) data.tint.multiply(new THREE.Vector3(2.0, 1.75, 2.3)); // splinters are small: a dark line around them would be all one sees of them, light stone is what flies
  // his eyes are painted by the effects (vfx/retro, `eye`), pixel by pixel. What glows behind the bars of the helm is only the ember they burn in
  if (src.userData.glow === 'red') { data.tint.multiplyScalar(.3); data.emissive.setRGB(.42, .02, .03); }
  return dressed<Figure>(src, graphOf(info, info.role === 'character', !!mesh.geometry.attributes.uv), {
    ...data, metres: M.metres, cold: !boss && !sword ? 1 : 0, gleam: sword ? 1 : 0, helm: /^knight_plate/.test(src.name) ? 1 : 0, heat: mace ? new THREE.Vector2(.3, 0) : new THREE.Vector2(1, boss ? .9 : 0), mace: mace ? 1 : 0, tag: src.transparent ? -1 : chip ? 1 : .5,
  });
}
