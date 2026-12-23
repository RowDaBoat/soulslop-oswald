/** Physically based materials of the souls look. One shading function for everything: all lights, masks, shadows and the split between direct and ambient light live here. */
import * as THREE from 'three/webgpu';
import { bodies } from '../bodies';
import { env } from '../env';
import { FLAME2, LightGrid, NEAR_MAX } from '../lightgrid';
import { rig, softShadow } from '../rig';
import {
  Break, DFGLUT, Fn, If, Loop, PI, TBNViewMatrix, abs, bool, cameraPosition, cameraViewMatrix, dFdx, dFdy, dot, float, int, length, mix, mrt, mx_fractal_noise_float,
  normalWorldGeometry, normalize, positionGeometry, positionWorld, property, reflect, renderGroup, select, smoothstep, uniform, vec2, vec3, vec4, velocity,
} from '../tsl';
import { frameNoise } from '../view';

const uni = (v: any, t?: string): any => uniform(v, t).setGroup(renderGroup);
/** second and third colour target of the opaque pass */
const gbufOut: any = property('vec4', 'sGbuf'), ambientOut: any = property('vec4', 'sAmbient');
/** what every souls material writes besides its colour */
export const soulsMRT: any = mrt({ gbuf: gbufOut, ambient: ambientOut, velocity });

/** A glowing blade or a burning mace head is as large as an arm. `GLOW2` (square metres) is added to the squared distance, so that armour next to it does not burn out,
 *  and `GLOW` (metres, over 2.4) widens the highlight, so that wet stone shows a soft glow instead of a white spike brighter than the blade itself */
const GLOW2 = .4, GLOW = .24 / 2.4;

/** the knobs of the look */
export const look = {
  ambient: uni(1), rim: uni(2), wet: uni(1), detail: uni(1), torch: uni(1),
  /** share of the baked bounce light that is turned towards moonlight blue, and a cold minimum everywhere */
  cool: uni(.8), fill: uni(new THREE.Vector3(.055, .082, .135)),
  /** colourfulness of the stone. Grey stone lets the fire be orange and the night be blue */
  stone: uni(.6),
  /** soft cold light from above the viewer's shoulder, on characters only: black armour still shows its plates from behind */
  hero: uni(2.4),
  /** the sharp second reflection of polished plate: how much of a flame it throws back, and how much of the lit room */
  polish: uni(.2), mirror: uni(3),
  /** nothing on the wet floor mirrors a flame brighter than this, or it turns into a white hole in the stone */
  blaze: uni(2.2),
};

export const lum = (c: any): any => dot(c, vec3(.2126, .7152, .0722));
/** unit vector to two numbers in -1..1 and back */
export const octEncode = (n: any): any => {
  const p = n.xy.div(abs(n.x).add(abs(n.y)).add(abs(n.z))), s = p.greaterThanEqual(0).select(vec2(1), vec2(-1));
  return n.z.lessThan(0).select(p.yx.abs().oneMinus().mul(s), p);
};
export const octDecode = (e: any): any => {
  const z = float(1).sub(abs(e.x)).sub(abs(e.y)).toVar(), t = z.negate().max(0), s = e.greaterThanEqual(0).select(vec2(-1), vec2(1));
  return normalize(vec3(e.add(s.mul(t)), z));
};

export interface Surface {
  albedo: any; metal: any; rough: any;
  /** baked occlusion, 1 = open */
  ao: any;
  /** world normal with all maps applied */
  normal: any;
  emissive?: any;
  /** 0..1 light shining through (cape) */
  thin?: number;
  /** share of all torch light and of moon light that arrives; light from other surfaces (radiance of a white wall) */
  torchMask?: any; moonMask?: any; indirect?: any;
  /** 0..1 how much this pixel wants a real reflection of the scene */
  mirror?: any;
  character?: boolean;
  /** no light at all, only `emissive` */
  dark?: boolean;
}

/** Lights the surface, fills the targets and returns the value for `material.outputNode`. Must run inside Fn. */
export function shade(s: Surface): any {
  if (s.dark) {
    ambientOut.assign(vec4(0));
    gbufOut.assign(vec4(octEncode(normalize(cameraViewMatrix.mul(vec4(s.normal, 0)).xyz)), 1, 0));
    return vec4(s.emissive, 0);
  }
  const P: any = positionWorld, N: any = s.normal.toVar(), V: any = normalize(cameraPosition.sub(P)).toVar(), NoV: any = abs(dot(N, V)).clamp(.02, 1).toVar();
  const albedo: any = s.albedo.toVar(), metal: any = float(s.metal).toVar(), diff: any = albedo.mul(metal.oneMinus()).toVar();
  // wool tints what its fibres scatter: with the colourless reflection of leather or paint a crimson cape turns pink in moonlight
  const plain: any = s.character ? mix(vec3(.04), albedo.mul(.3).add(.012), smoothstep(.84, .95, float(s.rough))) : vec3(.04), f0: any = mix(plain, albedo, metal).toVar();
  // highlights of small bumps flicker: widen the lobe by how much the normal turns within this pixel
  const nx: any = dFdx(N), ny: any = dFdy(N), vary: any = dot(nx, nx).add(dot(ny, ny)).mul(.5).min(.22);
  const al: any = float(s.rough).clamp(.045, 1).pow(2), a2: any = al.mul(al).add(vary).clamp(2e-5, 1).toVar(), alpha: any = a2.sqrt().toVar(), rough: any = alpha.sqrt().toVar();
  /** what the two bodies leave of the light around them */
  const body: any = vec2(1).toVar();
  const D: any = vec3(0).toVar(), S: any = vec3(0).toVar(), R: any = reflect(V.negate(), N).toVar();
  const thin = s.thin ?? 0;

  /** GGX highlight, already multiplied with the cosine. A2 = alpha squared, `norm` makes up for a lobe that was widened */
  const lobe = (L: any, E: any, A2: any, A: any, norm: any, F0: any = f0): any => {
    const NoL: any = dot(N, L).clamp(0, 1).toVar(), H: any = normalize(L.add(V)), NoH: any = dot(N, H).clamp(0, 1), k: any = dot(V, H).clamp(0, 1).oneMinus().toVar(), k2: any = k.mul(k).toVar();
    const d: any = NoH.mul(NoH).mul(A2.sub(1)).add(1), D: any = A2.div(d.mul(d).mul(PI)).mul(norm), vis: any = float(.5).div(mix(NoL.mul(NoV).mul(2), NoL.add(NoV), A).max(1e-4));
    return E.mul(F0.add(F0.oneMinus().mul(k2.mul(k2).mul(k)))).mul(D.mul(vis).mul(NoL).min(48));
  };
  const matte = (L: any, E: any): void => {
    const n: any = dot(N, L);
    D.addAssign(E.mul(n.clamp(0, 1).add(thin ? n.negate().clamp(0, 1).mul(thin) : 0)));
  };

  // which fires need their shadow map here? only pixels that face the fire and whose line to it passes a character
  const fireShadow: any[] = rig.fire.map((map, k) => {
    const out: any = float(1).toVar();
    If(rig.fireWeight[k].greaterThan(.001), () => {
      const T: any = rig.torchPos.element(rig.fireIndex[k].max(0)).toVar(), d: any = P.sub(T.xyz).toVar(), dd: any = dot(d, d).toVar();
      If(dd.lessThan(T.w.mul(T.w)).and(thin ? bool(true) : dot(d, N).lessThan(0)), () => {
        const near: any = bool(false).toVar();
        for (let c = 0; c < 2; c++) {
          const q: any = bodies.hulls.element(c), h: any = dot(q.xyz.sub(T.xyz), d).div(dd).clamp(0, 1), off: any = q.xyz.sub(T.xyz).sub(d.mul(h));
          near.assign(near.or(dot(off, off).lessThan(q.w.mul(q.w).mul(1.1))));
        }
        If(near, () => {
          const u: any = map.coord(P.add(normalWorldGeometry.mul(.018))), dist: any = dd.sqrt();
          out.assign(softShadow(map, u, { taps: 5, blockers: 0, minR: float(.030).div(dist).add(.0014), maxR: .01, spread: 1, bias: float(.0011).div(dist), noise: frameNoise(k + 3) }));
          out.assign(mix(float(1), out, rig.fireWeight[k]));
        });
      });
    });
    return out;
  });

  const mask: any = (s.torchMask ? float(s.torchMask) : float(1)).mul(look.torch).toVar();
  /** one torch: vector to it, distance and light that arrives, all shadows included */
  const torch = (i: any): { tc: any; d: any; dist: any; L: any; geo: any; shadow: any } => {
    const tp: any = rig.torchPos.element(i).toVar(), d: any = tp.xyz.sub(P).toVar(), d2: any = dot(d, d).toVar(), q: any = d2.div(tp.w.mul(tp.w)).min(1), win: any = q.mul(q).oneMinus(), dist: any = d2.sqrt().toVar();
    let shadow: any = float(1);
    for (let k = 0; k < fireShadow.length; k++) shadow = shadow.mul(select(i.equal(rig.fireIndex[k]), fireShadow[k], float(1)));
    return { tc: rig.torchCol.element(i), d, dist, L: d.div(dist).toVar(), geo: win.mul(win).div(d2.add(FLAME2)).toVar(), shadow };
  };
  /** its highlight. A flame is a ball, not a point: aim at its spot nearest to the mirror direction */
  const glint = (t: { d: any; dist: any }, rad: any, E: any): void => {
    const c: any = R.mul(dot(t.d, R)).sub(t.d), aim: any = normalize(t.d.add(c.mul(rad.div(length(c).max(1e-4)).clamp(0, 1)))).toVar();
    const spot = (E: any, a: any, F0?: any): any => { const wide: any = a.div(a.add(rad.div(t.dist.mul(2.4))).clamp(0, 1)); return lobe(aim, E, a.mul(a), a, wide.mul(wide).max(.02), F0); };
    if (s.character) {
      // polished plate: a sharp reflection of the flames lies over the soft sheen of the steel. Black armour lives from these small hot spots
      S.addAssign(spot(E, alpha));
      S.addAssign(spot(E.mul(metal), vary.sqrt().mul(.7).max(.04), vec3(look.polish)));
    } else {
      const hot: any = spot(E, alpha).toVar();
      S.addAssign(hot.div(lum(hot).div(look.blaze).add(1)));
    }
  };
  if (s.character) { // armour shows every torch by itself
    Loop({ start: int(0), end: rig.torchCount, type: 'int', condition: '<' }, ({ i }: any) => {
      const t = torch(i), E: any = t.tc.xyz.mul(t.geo.mul(t.shadow).mul(mask)).toVar();
      If(E.x.greaterThan(.002), () => {
        matte(t.L, E);
        glint(t, t.tc.w, E);
      });
    });
  } else { // stone: far torches come from the grid, near ones one by one
    const far: any = rig.grid.far(P).toVar(), sumL: any = far.xyz.toVar(), sumE: any = far.w.toVar(), unit: any = rig.grid.color.x.max(1e-3);
    for (let k = 0; k < fireShadow.length; k++) If(fireShadow[k].lessThan(.996), () => { // take the light that a character blocks out of the sum
      const t = torch(rig.fireIndex[k].max(0)), e: any = t.tc.x.div(unit).mul(t.geo).mul(rig.grid.share(t.dist)).mul(fireShadow[k].oneMinus()).toVar();
      sumE.subAssign(e);
      sumL.subAssign(t.L.mul(e));
    });
    sumE.assign(sumE.max(0));
    D.addAssign(rig.grid.color.mul(LightGrid.onto(N, sumL, sumE).mul(mask)));
    const list: any = rig.grid.near(P).toVar();
    Loop({ start: int(0), end: int(NEAR_MAX), type: 'int', condition: '<' }, ({ i }: any) => {
      const n: any = int(list.element(i)).toVar();
      If(n.equal(0), () => { Break(); });
      const t = torch(n.sub(1)), e: any = t.geo.mul(t.shadow).mul(rig.grid.share(t.dist).oneMinus()).toVar();
      matte(t.L, t.tc.xyz.mul(e.mul(mask)));
      const u: any = e.mul(t.tc.x).div(unit).mul(dot(N, t.L).greaterThan(0).select(float(1), float(0))).toVar();
      sumE.addAssign(u);
      sumL.addAssign(t.L.mul(u));
    });
    // smooth, wet stone mirrors the flames themselves; they leave the sum of the wide highlight for that
    const sharp: any = smoothstep(.34, .22, alpha).toVar();
    If(sharp.greaterThan(.004), () => {
      const t2: any = al.mul(3.1).pow(2), edge: any = float(1).sub(t2).div(t2.add(1)).toVar();
      Loop({ start: int(0), end: rig.torchCount, type: 'int', condition: '<' }, ({ i }: any) => {
        const d: any = rig.torchPos.element(i).xyz.sub(P).toVar(), w: any = smoothstep(edge.sub(.12), edge.add(.05), dot(R, d).div(length(d))).mul(sharp).toVar();
        If(w.greaterThan(.004), () => {
          const t = torch(i), e: any = t.geo.mul(t.shadow).mul(w).toVar(), u: any = e.mul(t.tc.x).div(unit).toVar();
          sumE.subAssign(u);
          sumL.subAssign(t.L.mul(u));
          glint(t, t.tc.w, t.tc.xyz.mul(e.mul(mask).mul(rig.torchShown.element(i)))); // a lamp on a wall that is not drawn has no mirror image
        });
      });
    });
    body.assign(bodies.shade(P, N, sumL, sumE));
    D.mulAssign(body.y);
    If(sumE.greaterThan(1e-3), () => {
      const l: any = length(sumL).max(1e-5).toVar(), A: any = a2.add(l.div(sumE).oneMinus().clamp(0, 1).mul(.6)).clamp(0, 1).toVar();
      S.addAssign(lobe(sumL.div(l), rig.grid.color.mul(sumE.mul(mask).mul(body.y)), A, A.sqrt(), float(1)));
    });
  }
  Loop({ start: int(0), end: int(4), type: 'int', condition: '<' }, ({ i }: any) => {
    const tp: any = rig.fxPos.element(i), tc: any = rig.fxCol.element(i), d: any = tp.xyz.sub(P).toVar(), d2: any = dot(d, d).toVar();
    If(d2.lessThan(tp.w.mul(tp.w)).and(tc.x.add(tc.y).add(tc.z).greaterThan(1e-4)), () => {
      const q: any = d2.div(tp.w.mul(tp.w)), win: any = q.mul(q).oneMinus(), E: any = tc.xyz.mul(win.mul(win).mul(body.x).div(d2.add(GLOW2))).toVar(), dist: any = d2.sqrt().max(1e-3).toVar(), L: any = d.div(dist).toVar();
      const wide: any = alpha.max(.05).add(float(GLOW).div(dist)).min(1).toVar();
      matte(L, E);
      S.addAssign(lobe(L, E, wide.mul(wide), wide, float(1)));
    });
  });
  { // moon, through the hole in the vault
    const L: any = rig.moonDir, open: any = (s.moonMask ? float(s.moonMask) : rig.cookie(P)).toVar();
    If(open.greaterThan(.004).and(thin ? bool(true) : dot(N, L).greaterThan(0)), () => {
      const u: any = rig.moon.coord(P.add(normalWorldGeometry.mul(.012)));
      const lit: any = softShadow(rig.moon, u, { taps: 8, blockers: 5, minR: .0011, maxR: .024, spread: .34, bias: float(.00022), noise: frameNoise(1) });
      const E: any = rig.moonCol.mul(open.mul(lit).mul(s.moonMask ? rig.moonBoost(P) : float(1))).toVar();
      matte(L, E);
      S.addAssign(lobe(L, E, a2.max(.0016), alpha.max(.04), float(1)));
    });
  }
  D.mulAssign(1 / Math.PI);
  const dfg: any = DFGLUT({ roughness: rough, dotNV: NoV }).toVar(), again: any = f0.mul(float(1).div(dfg.x.add(dfg.y).max(.1)).sub(1)).add(1).toVar(); // energy lost between rough facets
  S.mulAssign(again);

  // ---- light without a direction of its own. Goes to its own target, because the screen-space occlusion of the next pass belongs on it
  const irr: any = (s.indirect ?? env.irradiance(P, N).mul(look.ambient)).toVar(), envSpec: any = f0.mul(dfg.x).add(dfg.y);
  let around: any = env.radiance(P, mix(R, N, a2), rough);
  if (s.indirect) around = around.mul(lum(irr).div(lum(env.irradiance(P, N)).max(1e-3)).clamp(.04, 2.2)); // the picture was taken in the middle of the room, corners are darker
  const open: any = NoV.add(s.ao).pow(alpha.mul(-16).sub(1).exp2()).sub(1).add(s.ao).clamp(0, 1), horizon: any = dot(R, normalWorldGeometry).mul(1.6).add(1).clamp(0, 1);
  const soft: any = around.mul(envSpec).mul(horizon.mul(horizon)).toVar();
  { // the night sky seen through the hole: weak, wide and cold, it models everything near the middle from above
    const d: any = rig.skyPos.xyz.sub(P).toVar(), d2: any = dot(d, d).toVar(), L: any = d.div(d2.sqrt()).toVar();
    const inside: any = smoothstep(1.6, -.4, max2(abs(P.x).sub(env.boxMax.x), abs(P.z).sub(env.boxMax.z)));
    const E: any = rig.skyCol.mul(L.y.clamp(0, 1).mul(inside)).div(d2.add(4)).toVar();
    irr.addAssign(E.mul(dot(N, L).mul(.82).add(.18).clamp(0, 1)).mul(1 / Math.PI));
    soft.addAssign(lobe(L, E, a2.max(.018), alpha.max(.134), float(1)).mul(again));
  }
  if (s.character) {
    // polished plate again: walls in firelight glow along its edges
    soft.addAssign(env.radiance(P, R, float(.28)).mul(NoV.oneMinus().pow(5).add(.02)).mul(horizon.mul(horizon)).mul(look.mirror.mul(metal)));
    // a thin cold edge, strongest against the dark above and behind
    const e: any = NoV.oneMinus().pow(3);
    soft.addAssign(vec3(.30, .42, .66).mul(e.mul(N.y.mul(.5).add(.62).clamp(0, 1)).mul(look.rim).mul(f0.mul(1.4).add(.10)).mul(.55)));
    // and the wide soft one that films call the hero light
    const L: any = normalize(V.add(vec3(cameraViewMatrix[0][0], cameraViewMatrix[1][0], cameraViewMatrix[2][0]).mul(-.55)).add(vec3(0, 1.0, 0))), E: any = vec3(.60, .78, 1.12).mul(look.hero).toVar();
    irr.addAssign(E.mul(dot(N, L).mul(.6).add(.4).clamp(0, 1)).mul(1 / Math.PI));
    soft.addAssign(lobe(L, E, a2.max(.10), alpha.max(.316), float(1)).mul(again));
  }
  const aD: any = diff.mul(irr).mul(s.ao.mul(body.x)), aS: any = soft.mul(open).mul(body.x).toVar(), ambient: any = aD.add(aS).toVar();

  const glow: any = (s.emissive ?? vec3(0)).toVar(), all: any = diff.mul(D).add(S).add(glow).toVar();
  ambientOut.assign(vec4(ambient, lum(aS).div(lum(ambient).max(1e-5)).clamp(0, 1)));
  gbufOut.assign(vec4(octEncode(normalize(cameraViewMatrix.mul(vec4(N, 0)).xyz)), rough, s.mirror ?? float(0)));
  return vec4(all, lum(glow).div(lum(all).max(1e-4)).clamp(0, .99));
}
const max2 = (a: any, b: any): any => a.max(b);

/* ------------------------------------------------------------ helpers shared by the material builders */

/** tangent-space normal of a map plus finer detail (xy), as view normal for `material.normalNode`. `t` = the channels of shared.ts */
export const mappedNormal = (t: { bump: any; bumpScale: any }, fine: any | null = null): any => {
  const n: any = t.bump.toVar(), xy: any = n.xy.mul(t.bumpScale);
  return TBNViewMatrix.mul(vec3(fine ? xy.add(fine) : xy, n.z)).normalize();
};

/** how far a point is from burning away: noise in the bind pose against the dissolve value. `unit` = metres per geometry unit */
const burn = (d: any, unit: any, octaves = 3): any => mx_fractal_noise_float(positionGeometry.mul(float(unit).mul(5)), octaves).mul(.5).add(.5).sub(d.mul(1.15).sub(.05));
/** what is drawn of a surface: `start` (the gap in front of the lens) without the burnt part (`d` = dissolve value, null = does not burn) */
export const maskOf = (start: any, d: any, unit: any, octaves?: number): any => d === null ? start : Fn(() => {
  const k: any = bool(start).toVar();
  If(d.greaterThan(.001), () => { k.assign(k.and(burn(d, unit, octaves).greaterThan(0))); });
  return k;
})();
/** The same for a shadow map, as colour. One octave: nobody sees the frayed edge of a hole in a shadow, and the noise is most of what the shadow maps of a burning body cost */
export const shadowColor = (d: any, unit: any, alpha: any): any => Fn(() => {
  maskOf(true, d, unit, 1).not().discard();
  return vec4(0, 0, 0, alpha);
})();
/** 1 on the glowing rim of the burnt area */
export const burnEdge = (d: any, unit: any, w = .045): any => {
  const e: any = float(0).toVar();
  If(d.greaterThan(.001), () => { e.assign(smoothstep(w, w * .28, burn(d, unit))); });
  return e;
};
