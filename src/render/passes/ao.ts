/** Ground-truth ambient occlusion at half resolution: horizon search along a few slices, cosine weighted, then a depth-aware blur. */
import * as THREE from 'three/webgpu';
import { makeRT, Pass, texel } from '../gpu';
import { octDecode } from '../materials/souls';
import { Fn, HALF_PI, Loop, PI, abs, acos, cos, cross, dot, float, int, ivec2, length, max, mix, normalize, renderGroup, screenUV, sign, sin, textureLoad, uniform, vec2, vec3, vec4 } from '../tsl';
import { frameNoise, view, viewPos } from '../view';

const uni = (v: any, t?: string): any => uniform(v, t).setGroup(renderGroup);
/** the full-size pixel a half-size pixel stands for: another one of the four in every neighbour, so that nothing thin is missed twice */
export const halfTexel: any = texel.mul(2).add(ivec2(texel.x.add(texel.y).bitAnd(1), texel.y.bitAnd(1)));
const BYTE = { format: THREE.RedFormat, type: THREE.UnsignedByteType };

export class AO {
  readonly raw = makeRT('ao raw', BYTE); readonly tmp = makeRT('ao x', BYTE); readonly rt = makeRT('ao', BYTE);
  /** how far a surface looks for others, metres, and contrast */
  readonly radius = uni(.75); readonly power = uni(1.45);
  /** planes per pixel, and samples to each side of one */
  readonly slices = uni(2, 'int'); readonly steps = uni(5, 'int');
  private readonly main: Pass; private readonly blurX: Pass; private readonly blurY: Pass;

  constructor(z: THREE.Texture, gbuf: THREE.Texture) {
    this.main = new Pass('gtao', Fn(() => {
      const st: any = screenUV.toVar(), pz: any = textureLoad(z, texel).r.toVar(), P: any = viewPos(st, pz).toVar(), V: any = normalize(P.negate()).toVar(), N: any = octDecode(textureLoad(gbuf, halfTexel).xy).toVar();
      const half: any = view.size.mul(.5), px: any = this.radius.div(pz.negate()).div(view.tan.y).mul(half.y).mul(.5).clamp(3, half.y.mul(.22)).toVar(); // search radius in half-size pixels
      const n0: any = frameNoise(0).toVar(), n1: any = frameNoise(7).toVar(), sum: any = float(0).toVar();
      Loop({ start: int(0), end: this.slices, type: 'int', condition: '<' }, ({ i }: any) => {
        // a plane through the view ray, the normal projected into it, and its two horizons
        const phi: any = float(i).add(n0).mul(PI.div(float(this.slices))).toVar(), om: any = vec2(cos(phi), sin(phi)).toVar(), dv: any = vec3(om, 0);
        const od: any = dv.sub(V.mul(dot(dv, V))).toVar(), ax: any = normalize(cross(od, V)).toVar(), pn: any = N.sub(ax.mul(dot(N, ax))).toVar(), pl: any = length(pn).max(1e-4).toVar();
        const n: any = sign(dot(od, pn)).mul(acos(dot(pn, V).div(pl).clamp(0, 1))).toVar(), cn: any = dot(pn, V).div(pl).clamp(0, 1).toVar();
        const l0: any = cos(n.add(HALF_PI)).toVar(), l1: any = cos(n.sub(HALF_PI)).toVar(), h0: any = l0.toVar(), h1: any = l1.toVar();
        const probe = (o: any, low: any): any => {
          const q: any = st.add(o).clamp(0, .9999), D: any = viewPos(q, textureLoad(z, ivec2(q.mul(half))).r).sub(P).toVar(), l: any = length(D).max(1e-4);
          return mix(low, dot(D.div(l), V), float(1).sub(l.div(this.radius)).mul(1.8).clamp(0, 1));
        };
        Loop({ start: int(0), end: this.steps, type: 'int', condition: '<', name: 'j' }, ({ j }: any) => {
          const s: any = float(j).add(n1).div(float(this.steps)).toVar(), off: any = vec2(om.x, om.y.negate()).mul(s.mul(s).mul(px).add(1.3)).div(half).toVar();
          h0.assign(max(h0, probe(off, l0)));
          h1.assign(max(h1, probe(off.negate(), l1)));
        });
        const a0: any = acos(h1.clamp(-1, 1)).negate(), a1: any = acos(h0.clamp(-1, 1)), arc = (h: any): any => cn.add(h.mul(2).mul(sin(n))).sub(cos(h.mul(2).sub(n))).mul(.25);
        sum.addAssign(pl.mul(arc(a0).add(arc(a1))));
      });
      return vec4(sum.div(float(this.slices)).clamp(0, 1).pow(this.power), 0, 0, 1);
    })());

    const blur = (src: THREE.Texture, dx: number, dy: number): any => Fn(() => {
      const c: any = textureLoad(z, texel).r.toVar(), last: any = ivec2(view.size.mul(.5)).sub(1), s: any = textureLoad(src, texel).r.toVar(), w: any = float(1).toVar();
      for (const [k, g] of [[-2, .45], [-1, .8], [1, .8], [2, .45]]) {
        const p: any = texel.add(ivec2(dx * k, dy * k)).clamp(ivec2(0), last).toVar();
        const q: any = float(g).mul(float(1).sub(abs(textureLoad(z, p).r.sub(c)).div(c.negate().mul(.02).add(.02))).clamp(0, 1)).toVar();
        s.addAssign(textureLoad(src, p).r.mul(q));
        w.addAssign(q);
      }
      return vec4(s.div(w), 0, 0, 1);
    })();
    this.blurX = new Pass('ao blur x', blur(this.raw.texture, 1, 0));
    this.blurY = new Pass('ao blur y', blur(this.tmp.texture, 0, 1));
  }
  resize(w: number, h: number): void { for (const t of [this.raw, this.tmp, this.rt]) t.setSize(w, h); }
  render(r: THREE.WebGPURenderer): void {
    this.main.render(r, this.raw);
    this.blurX.render(r, this.tmp);
    this.blurY.render(r, this.rt);
  }
}
