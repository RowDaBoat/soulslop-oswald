/** Glow: halves the picture step by step and adds the steps back up. The first steps make the tight core, the last ones the wide halo. */
import * as THREE from 'three/webgpu';
import { makeRT, Pass, quadUV } from '../gpu';
import { Fn, float, int, max, mix, renderGroup, texture, textureSize, uniform, vec2, vec3, vec4 } from '../tsl';

const LEVELS = 6;
const uni = (v: any): any => uniform(v).setGroup(renderGroup);

export class Bloom {
  private readonly down = Array.from({ length: LEVELS }, (_, i) => makeRT('bloom ' + i)); private readonly up = Array.from({ length: LEVELS }, (_, i) => makeRT('bloom up ' + i));
  private readonly downPass: Pass[] = []; private readonly upPass: Pass[] = [];
  /** the first step of the last frame */
  private past = makeRT('bloom past'); private readonly pastNode: any; private readonly keep = uni(0); private fresh = true;
  /** nodes that read step 0, which alternates with `past` */
  private readonly first: any[] = [];
  /** weight of each size, sharp to wide */
  readonly weights = [.42, .30, .22, .20, .22, .26].map(uni);
  get texture(): THREE.Texture { return this.up[0].texture; }

  constructor(src: THREE.Texture) {
    const source = texture(src), at = (t: any, st: any): any => t.sample(st).level(0).rgb;
    this.pastNode = texture(this.past.texture);
    const step = (i: number): any => {
      const n = texture(this.down[i].texture);
      if (i === 0) this.first.push(n);
      return n;
    };

    /** 13 reads in five overlapping boxes. `tame`: bright single pixels count less, so sparks do not flicker */
    const shrink = (t: any, tame: boolean): any => {
      const o: any = vec2(1).div(vec2(textureSize(t, int(0)))).toVar(), S = (x: number, y: number): any => at(t, quadUV.add(vec2(x, y).mul(o))), sum: any = vec3(0).toVar(), ws: any = float(0).toVar();
      const g = [-2, 0, 2].map(y => [-2, 0, 2].map(x => S(x, y).toVar()));
      const box = (a: any, b: any, c: any, d: any, w: number): void => {
        const m: any = a.add(b).add(c).add(d).mul(.25).toVar(), k: any = tame ? float(w).div(max(max(m.r, m.g), m.b).mul(.35).add(1)) : float(w);
        sum.addAssign(m.mul(k));
        ws.addAssign(k);
      };
      box(S(-1, -1), S(1, -1), S(-1, 1), S(1, 1), .5);
      for (const [x, y] of [[0, 0], [1, 0], [0, 1], [1, 1]]) box(g[y][x], g[y][x + 1], g[y + 1][x], g[y + 1][x + 1], .125);
      return sum.div(ws);
    };
    for (let i = 0; i < LEVELS; i++) this.downPass.push(new Pass('bloom down ' + i, Fn(() => {
      const c: any = shrink(i ? step(i - 1) : source, i === 0).max(0).toVar();
      return vec4(i ? c : mix(c, at(this.pastNode, quadUV), this.keep), 1);
    })()));

    for (let i = LEVELS - 1; i >= 0; i--) this.upPass[i] = new Pass('bloom up ' + i, Fn(() => {
      const own: any = at(step(i), quadUV).mul(this.weights[i]);
      if (i === LEVELS - 1) return vec4(own, 1);
      const t = texture(this.up[i + 1].texture), o: any = vec2(1).div(vec2(textureSize(t, int(0)))).mul(1.1).toVar();
      let sum: any = vec3(0);
      for (let y = -1; y <= 1; y++) for (let x = -1; x <= 1; x++) sum = sum.add(at(t, quadUV.add(vec2(x, y).mul(o))).mul((2 - Math.abs(x)) * (2 - Math.abs(y)) / 16));
      return vec4(own.add(sum), 1);
    })());
  }

  resize(w: number, h: number): void {
    for (let i = 0; i < LEVELS; i++) {
      w = Math.max(2, w >> 1);
      h = Math.max(2, h >> 1);
      this.down[i].setSize(w, h);
      this.up[i].setSize(w, h);
      if (i === 0) this.past.setSize(w, h);
    }
    this.fresh = true;
  }
  /** `history`: the source trembles with the sub-pixel offsets of the TAA, so the first step is averaged over a few frames */
  render(r: THREE.WebGPURenderer, history: boolean): void {
    const t = this.past;
    this.past = this.down[0];
    this.down[0] = t;
    this.pastNode.value = this.past.texture;
    this.keep.value = history && !this.fresh ? .55 : 0;
    this.fresh = false;
    for (const n of this.first) n.value = this.down[0].texture;
    for (let i = 0; i < LEVELS; i++) this.downPass[i].render(r, this.down[i]);
    for (let i = LEVELS - 1; i >= 0; i--) this.upPass[i].render(r, this.up[i]);
  }
}
