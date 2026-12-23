/** Reflections of the scene on wet stone. Half resolution, only where the floor asks for it. Looks things up in the finished picture of the last frame, so fire and magic mirror too. */
import * as THREE from 'three/webgpu';
import { makeRT, Pass, texel } from '../gpu';
import { octDecode } from '../materials/souls';
import { Break, Fn, If, Loop, dot, float, int, ivec2, length, min, mix, normalize, reflect, renderGroup, screenUV, select, smoothstep, texture, textureLoad, uniform, vec2, vec3, vec4 } from '../tsl';
import { frameNoise, screenOf, toWorld, view, viewPos } from '../view';
import { halfTexel } from './ao';

/** a reflected ray ends after this many metres */
const REACH = 11;

export class SSR {
  /** rgb = mirrored light, a = how much of the room's picture it replaces. `tmp` is the smoothed one */
  readonly rt = makeRT('ssr'); readonly tmp = makeRT('ssr tmp');
  /** samples along a ray */
  readonly steps: any = uniform(30, 'int').setGroup(renderGroup);
  private readonly pass: Pass; private readonly soft: Pass; private readonly past: any;

  constructor(z: THREE.Texture, gbuf: THREE.Texture) {
    this.past = texture(new THREE.Texture());
    this.pass = new Pass('ssr', Fn(() => {
      const out: any = vec4(0).toVar(), g: any = textureLoad(gbuf, halfTexel).toVar();
      If(g.w.greaterThan(.02).and(view.history.greaterThan(.5)), () => {
        const st: any = screenUV, pz: any = textureLoad(z, texel).r.toVar(), P: any = viewPos(st, pz).toVar(), V: any = normalize(P.negate()).toVar(), N: any = octDecode(g.xy).toVar(), n0: any = frameNoise(4).toVar(), n1: any = frameNoise(5).toVar();
        // one ray, spread by the roughness
        const ph: any = n0.mul(Math.PI * 2), spread: any = n1.sqrt().mul(g.z.mul(g.z)).mul(.9), H: any = normalize(N.add(vec3(ph.cos(), ph.sin(), ph.mul(2).sin()).mul(spread))).toVar(), R: any = reflect(V.negate(), H).toVar();
        const len: any = select(R.z.greaterThan(0), min(float(REACH), P.z.negate().sub(.12).div(R.z.max(1e-3))), float(REACH)).toVar(); // not behind the camera
        const A: any = P.add(N.mul(pz.negate().mul(.0022))).add(R.mul(.015)).toVar(), B: any = P.add(R.mul(len)).toVar();
        const ua: any = screenOf(A).toVar(), ub: any = screenOf(B).toVar(), ka: any = float(1).div(A.z).toVar(), kb: any = float(1).div(B.z).toVar(), half: any = view.size.mul(.5).toVar();
        // stop at the edge of the picture so that no step is wasted
        const du: any = ub.sub(ua).toVar(), room = (d: any, u: any): any => select(d.greaterThan(0), float(1).sub(u), u).div(d.abs().max(1e-5)), end: any = min(min(room(du.x, ua.x), room(du.y, ua.y)), 1).toVar();
        const depthAt = (e: any): any => textureLoad(z, ivec2(ua.add(du.mul(e)).clamp(0, .9999).mul(half))).r, rayAt = (e: any): any => float(1).div(mix(ka, kb, e));
        const hit: any = float(-1).toVar(), prev: any = float(0).toVar();
        Loop({ start: int(0), end: this.steps, type: 'int', condition: '<' }, ({ i }: any) => {
          const s: any = float(i).add(n1.mul(.9).add(.1)).div(float(this.steps)).toVar(), e: any = s.mul(s.mul(.45).add(.55)).mul(end).toVar(), rz: any = rayAt(e).toVar(), behind: any = depthAt(e).sub(rz).toVar();
          If(behind.greaterThan(0).and(behind.lessThan(rz.sub(rayAt(prev)).abs().mul(1.2).add(.25))), () => { hit.assign(e); Break(); });
          prev.assign(e);
        });
        If(hit.greaterThan(0), () => {
          const a: any = prev.toVar(), b: any = hit.toVar();
          for (let k = 0; k < 4; k++) { // halve the last step
            const m: any = a.add(b).mul(.5).toVar(), inside: any = depthAt(m).greaterThan(rayAt(m));
            b.assign(select(inside, m, b));
            a.assign(select(inside, a, m));
          }
          const u: any = ua.add(du.mul(b)).toVar(), hp: any = viewPos(u, depthAt(b)).toVar();
          // where was that point in the last picture?
          const pc: any = view.prevVP.mul(vec4(toWorld(hp), 1)).toVar(), pu: any = pc.xy.div(pc.w).mul(vec2(.5, -.5)).add(.5).toVar();
          const edge: any = smoothstep(0, .09, pu.x).mul(smoothstep(1, .91, pu.x)).mul(smoothstep(0, .07, pu.y)).mul(smoothstep(1, .93, pu.y));
          const F: any = dot(N, V).clamp(0, 1).oneMinus().pow(5).mul(.96).add(.04), fade: any = float(1).sub(length(hp.sub(P)).div(REACH)).clamp(0, 1).sqrt(), sure: any = edge.mul(fade).mul(g.w).toVar();
          out.assign(vec4(this.past.sample(pu).level(0).rgb.min(24).mul(F).mul(sure), sure));
        });
      });
      return out;
    })());

    // small tent, most of the smoothing is done over time
    this.soft = new Pass('ssr soft', Fn(() => {
      const last: any = ivec2(view.size.mul(.5)).sub(1), c: any = textureLoad(z, texel).r.toVar(), sum: any = textureLoad(this.rt.texture, texel).mul(2).toVar(), ws: any = float(2).toVar();
      for (const [x, y] of [[1, 0], [-1, 0], [0, 1], [0, -1], [0, 2], [0, -2]]) {
        const p: any = texel.add(ivec2(x, y)).clamp(ivec2(0), last).toVar(), q: any = textureLoad(z, p).r.sub(c).abs().lessThan(c.negate().mul(.05)).select(float(1), float(0));
        sum.addAssign(textureLoad(this.rt.texture, p).mul(q));
        ws.addAssign(q);
      }
      return sum.div(ws);
    })());
  }
  resize(w: number, h: number): void {
    this.rt.setSize(w, h);
    this.tmp.setSize(w, h);
  }
  render(r: THREE.WebGPURenderer, past: THREE.Texture): void {
    this.past.value = past;
    this.pass.render(r, this.rt);
    this.soft.render(r, this.tmp);
  }
}
