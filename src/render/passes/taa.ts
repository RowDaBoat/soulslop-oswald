/** Temporal anti-aliasing that can also upscale. Gathers the jittered pictures of the last frames: still things trust the past, fast or glowing things trust the present. */
import * as THREE from 'three/webgpu';
import { makeRT, Pass, quadUV } from '../gpu';
import { Fn, abs, dot, float, floor, ivec2, length, max, min, mix, renderGroup, select, smoothstep, texture, textureLoad, uniform, vec2, vec3, vec4 } from '../tsl';
import { view } from '../view';

const uni = (v: any): any => uniform(v).setGroup(renderGroup);
const top = (c: any): any => max(max(c.r, c.g), c.b);
/** squeezes bright values so that one hot pixel cannot rule its neighbourhood, and back */
const squeeze = (c: any): any => c.div(top(c).add(1)), unsqueeze = (c: any): any => c.div(float(1).sub(top(c)).max(1e-3));
/** brightness and two colour axes: boxes around colours are tighter there */
const toY = (c: any): any => vec3(dot(c, vec3(.25, .5, .25)), dot(c, vec3(.5, 0, -.5)), dot(c, vec3(-.25, .5, -.25)));
const toRGB = (c: any): any => { const t = c.x.sub(c.z); return vec3(t.add(c.y), c.x.add(c.z), t.sub(c.y)); };

export class TAA {
  private now = makeRT('taa a');
  private past = makeRT('taa b');
  private readonly pass: Pass;
  private readonly history: any;
  private readonly valid = uni(0);
  private fresh = true;
  /** share of the new picture on a still image */
  readonly weight = uni(.07);

  /** the finished picture. Until the next `render` it is also the picture of the last frame, reflections use that */
  get texture(): THREE.Texture { return this.now.texture; }

  /** `z` = view depth, `motion` = screen motion since the last frame, `effects`.a = how much see-through and glowing things cover a pixel */
  constructor(scene: THREE.Texture, z: THREE.Texture, motion: THREE.Texture, effects: THREE.Texture) {
    this.history = texture(this.past.texture);
    this.pass = new Pass('taa', Fn(() => {
      const st: any = quadUV, last: any = ivec2(view.size).sub(1), p: any = st.mul(view.size).toVar(), c0: any = p.sub(view.jitterPx).sub(.5).round().toVar();
      const at = (x: number, y: number): any => ivec2(c0).add(ivec2(x, y)).clamp(ivec2(0), last);

      // the 3 x 3 new samples around this pixel: filtered value, range and spread of their colours
      const sum: any = vec3(0).toVar(), ws: any = float(0).toVar(), m1: any = vec3(0).toVar(), m2: any = vec3(0).toVar(), lo: any = vec3(1e3).toVar(), hi: any = vec3(-1e3).toVar();
      const near: any = float(1e3).toVar(), nearest: any = vec3(0).toVar(), zoom: any = view.out.x.div(view.size.x).clamp(1, 1.8).toVar(), z2: any = zoom.mul(zoom).toVar(), off: any = p.sub(c0).sub(view.jitterPx).sub(.5).toVar();
      for (let y = -1; y <= 1; y++) for (let x = -1; x <= 1; x++) {
        const c: any = toY(squeeze(textureLoad(scene, at(x, y)).rgb.max(0).min(400))).toVar(), d: any = off.sub(vec2(x, y)), d2: any = dot(d, d).mul(z2).toVar(), k: any = d2.mul(-.55).add(1).max(0).toVar(), w: any = k.mul(k).mul(k).toVar();
        sum.addAssign(c.mul(w)); ws.addAssign(w);
        m1.addAssign(c); m2.addAssign(c.mul(c));
        lo.assign(min(lo, c)); hi.assign(max(hi, c));
        nearest.assign(select(d2.lessThan(near), c, nearest)); near.assign(min(near, d2));
      }
      const color: any = select(ws.greaterThan(.02), sum.div(ws.max(1e-4)), nearest).toVar();

      // motion of the closest thing nearby, so that edges move with what they belong to
      const best: any = at(0, 0).toVar(), bestZ: any = textureLoad(z, best).r.toVar();
      for (const [x, y] of [[-1, -1], [1, -1], [-1, 1], [1, 1]]) {
        const t: any = at(x, y).toVar(), d: any = textureLoad(z, t).r.toVar();
        best.assign(select(d.greaterThan(bestZ), t, best));
        bestZ.assign(max(bestZ, d));
      }
      const v: any = textureLoad(motion, best).xy.toVar(), back: any = st.sub(v.mul(vec2(.5, -.5))).toVar(), inside: any = back.greaterThanEqual(0).all().and(back.lessThanEqual(1).all());

      // the past at that place, sharp: Catmull-Rom in five reads
      const S: any = view.out, q: any = back.mul(S), c1: any = floor(q.sub(.5)).add(.5).toVar(), f: any = q.sub(c1).toVar();
      const w0: any = f.mul(f.mul(f.mul(-.5).add(1)).sub(.5)), w1: any = f.mul(f).mul(f.mul(1.5).sub(2.5)).add(1), w2: any = f.mul(f.mul(f.mul(-1.5).add(2)).add(.5)), w3: any = f.mul(f).mul(f.mul(.5).sub(.5)), w12: any = w1.add(w2).toVar();
      const t0: any = c1.sub(1).div(S).toVar(), t3: any = c1.add(2).div(S).toVar(), t12: any = c1.add(w2.div(w12)).div(S).toVar();
      const past = (x: any, y: any): any => squeeze(this.history.sample(vec2(x, y)).level(0).rgb.max(0));
      const ka: any = w12.x.mul(w0.y).toVar(), kb: any = w0.x.mul(w12.y).toVar(), kc: any = w12.x.mul(w12.y).toVar(), kd: any = w3.x.mul(w12.y).toVar(), ke: any = w12.x.mul(w3.y).toVar();
      const h: any = past(t12.x, t0.y).mul(ka).add(past(t0.x, t12.y).mul(kb)).add(past(t12.x, t12.y).mul(kc)).add(past(t3.x, t12.y).mul(kd)).add(past(t12.x, t3.y).mul(ke)).div(ka.add(kb).add(kc).add(kd).add(ke)).max(0);

      // keep only a past that could have been seen here today
      const old: any = toY(h).toVar(), px: any = length(v.mul(S).mul(.5)).toVar(), mean: any = m1.div(9).toVar(), dev: any = m2.div(9).sub(mean.mul(mean)).max(0).sqrt();
      const e: any = dev.mul(mix(float(1.35), float(.85), px.div(12).clamp(0, 1))).add(1e-4).toVar(), bl: any = max(lo, mean.sub(e)).toVar(), bh: any = min(hi, mean.add(e)).toVar();
      const mid: any = bl.add(bh).mul(.5).toVar(), ext: any = bh.sub(bl).mul(.5).add(1e-4), dv: any = old.sub(mid).toVar(), u: any = abs(dv.div(ext)).toVar();
      const kept: any = mid.add(dv.div(max(max(u.x, u.y), u.z).max(1))).toVar();

      // still picture: long memory. moving, see-through and glowing things: short memory. Less of the new while a pixel has no sample of its own (upscaling)
      const jump: any = abs(kept.x.sub(color.x)).div(max(max(kept.x, color.x), .08)).clamp(0, 1), own: any = mix(near.mul(-.9).exp(), float(1), .35);
      let k: any = this.weight.mul(own).mul(mix(float(1.25), float(.55), jump)).add(px.div(60).clamp(0, .22));
      k = max(k, smoothstep(.02, .7, texture(effects).sample(st).level(0).a).mul(.62));
      k = select(inside.and(this.valid.greaterThan(.5)), k, float(1)).clamp(0, 1);
      return vec4(unsqueeze(toRGB(mix(kept, color, k)).max(0)).min(400), 1);
    })());
  }

  reset(): void { this.fresh = true; }
  resize(w: number, h: number): void {
    if (this.now.width === w && this.now.height === h) return;
    this.now.setSize(w, h);
    this.past.setSize(w, h);
    this.fresh = true;
  }
  render(r: THREE.WebGPURenderer): void {
    const t = this.now;
    this.now = this.past;
    this.past = t;
    this.history.value = this.past.texture;
    this.valid.value = this.fresh || !view.history.value ? 0 : 1;
    this.fresh = false;
    this.pass.render(r, this.now);
  }
}
