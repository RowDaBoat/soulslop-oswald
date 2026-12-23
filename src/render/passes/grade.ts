/** Last step of the souls look: lens, sharpening, glow, exposure, film curve, colour, grain, and the full-screen feedback of the game. */
import { Vector3 } from 'three/webgpu';
import { rippleUv } from '../api';
import { lum } from '../materials/souls';
import { Fn, If, dot, float, fract, length, max, min, mix, renderGroup, sRGBTransferOETF, screenCoordinate, screenUV, sin, smoothstep, uniform, vec2, vec3, vec4 } from '../tsl';
import { view } from '../view';

const uni = (v: any): any => uniform(v).setGroup(renderGroup);
/** smoothed copies of render.fx */
export const fxU = { damage: uni(0), lowHealth: uni(0), death: uni(0), heal: uni(0), focus: uni(0) };
/** the knobs of the grade */
export const grade = {
  exposure: uni(1.6), contrast: uni(1), saturation: uni(1.04), bloom: uni(.085), sharpen: uni(.35), grain: uni(1), vignette: uni(.7), aberration: uni(1),
  /** colour of the shadows and of the lights */
  shadows: uni(new Vector3(.90, .985, 1.14)), lights: uni(new Vector3(1.05, 1.0, .925)),
};

/** ACES fitted (Hill): deep toe, warm roll-off into white */
export const film = (c: any): any => {
  const m = vec3(dot(c, vec3(.59719, .35458, .04823)), dot(c, vec3(.07600, .90834, .01566)), dot(c, vec3(.02840, .13383, .83777))).toVar();
  const o = m.mul(m.add(.0245786)).sub(.000090537).div(m.mul(m.mul(.983729).add(.4329510)).add(.238081)).toVar();
  return vec3(dot(o, vec3(1.60475, -.53108, -.07367)), dot(o, vec3(-.10208, 1.10813, -.00605)), dot(o, vec3(-.00327, -.07276, 1.07602))).clamp(0, 1);
};

/** src: HDR picture node, bloom: glow picture node. Returns the display-ready colour. */
export function gradeNode(src: any, bloom: any): any {
  return Fn(() => {
    const at: any = screenUV.toVar(), st: any = rippleUv(at).toVar(), px: any = vec2(1).div(view.out).toVar();
    const c0: any = at.sub(.5).toVar(), aspect: any = view.out.x.div(view.out.y), r: any = length(c0.mul(vec2(aspect.mul(.62), 1))).toVar(); // 0 in the middle, about 1 in the corners
    const S = (p: any): any => src.sample(p).level(0).rgb;

    // a trace of colour fringing, only towards the edge
    const m0: any = S(st).toVar();
    If(r.greaterThan(.36), () => {
      const shift: any = c0.mul(smoothstep(.36, .95, r)).mul(grade.aberration.mul(.0016).add(fxU.damage.mul(.006))).toVar();
      m0.assign(vec3(S(st.add(shift)).r, m0.g, S(st.sub(shift)).b));
    });

    // sharpening against the four neighbours, as strong as the local contrast allows. In a squeezed space, so that fires do not ring
    const squeeze = (c: any): any => c.div(lum(c).add(1)), unsqueeze = (c: any): any => c.div(float(1).sub(lum(c)).max(.02));
    const n: any = squeeze(S(st.sub(vec2(0, px.y)))).toVar(), s: any = squeeze(S(st.add(vec2(0, px.y)))).toVar(), w: any = squeeze(S(st.sub(vec2(px.x, 0)))).toVar(), e: any = squeeze(S(st.add(vec2(px.x, 0)))).toVar(), m: any = squeeze(m0).toVar();
    const lo: any = min(min(min(n, s), min(w, e)), m).toVar(), hi: any = max(max(max(n, s), max(w, e)), m).toVar();
    const k: any = lum(min(lo, float(1).sub(hi)).div(hi.max(1e-4)).clamp(0, 1).sqrt()).mul(-.2).mul(grade.sharpen).toVar();
    const c: any = unsqueeze(n.add(s).add(w).add(e).mul(k).add(m).div(k.mul(4).add(1)).clamp(lo, hi)).max(0).toVar();
    c.addAssign(bloom.sample(st).level(0).rgb.mul(grade.bloom));

    // losing health drains the colour out of the world, a parry keeps it in the middle only
    c.assign(mix(c, vec3(lum(c)), fxU.death.mul(.75).add(fxU.lowHealth.mul(.34)).add(fxU.focus.mul(smoothstep(.2, .9, r)).mul(.35)).clamp(0, 1)));
    const dim: any = smoothstep(.28, 1.12, r.add(fxU.focus.mul(.10)).add(fxU.death.mul(.12))), vignette: any = float(1).sub(dim.mul(grade.vignette.mul(.62).add(fxU.focus.mul(.2)).add(fxU.lowHealth.mul(.2)))).toVar();
    c.mulAssign(vignette.mul(vignette).mul(grade.exposure).mul(float(1).sub(fxU.death.mul(.45))));
    // the flask: firelight wells up from the edges and warms the whole picture. As light before the film curve, so that it glows instead of veiling
    const rim: any = smoothstep(.30, .98, r).toVar();
    c.assign(c.mul(vec3(.42, .24, .02).mul(fxU.heal).add(1)).add(vec3(1, .40, .055).mul(rim.mul(rim).mul(.36).add(.006)).mul(fxU.heal)));

    // cool shadows, warm lights: before the curve, so that it stays smooth
    c.mulAssign(mix(grade.shadows, grade.lights, smoothstep(.015, .55, lum(c))));
    const d: any = film(c.mul(.92)).toVar();
    d.assign(mix(vec3(lum(d)), d, grade.saturation));
    d.assign(mix(d, d.mul(d).mul(float(3).sub(d.mul(2))), grade.contrast.mul(.16)).max(0)); // a gentle S gives the mid-tones body

    // red edge for damage and low health
    const beat: any = sin(view.time.mul(5.2)).mul(.5).add(.5);
    d.assign(mix(d, vec3(.42, .012, .008).mul(lum(d).mul(1.6).add(.25)), rim.mul(fxU.damage.mul(.85).add(fxU.lowHealth.mul(beat.mul(.25).add(.42)))).clamp(0, .9)));

    // film grain, strongest in the dark mid-tones, plus one step of noise against banding
    const g: any = sRGBTransferOETF(d.clamp(0, 1)).toVar(), l: any = lum(g).toVar(), move: any = fract(view.time.mul(7.13)).mul(311.7);
    const noise = (a: number, b: number): any => fract(sin(dot(screenCoordinate.xy.add(move).add(a), vec2(12.9898, 78.233)).mul(.017)).mul(43758.5453 + b));
    const grain: any = noise(0, 0).add(noise(19.7, 3.1)).sub(1).toVar();
    g.addAssign(grain.mul(grade.grain.mul(.020).mul(l.mul(l.oneMinus()).mul(3).add(.12)).add(1 / 255)));
    return vec4(g, 1);
  })();
}
