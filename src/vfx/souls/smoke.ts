/** Dust and smoke from the baked fluid flipbooks. Each frame stores how much light arrives from the right, left, above, below and the front, so every puff is lit by the torches, the moon and
 *  the moving effect lights around it instead of having a painted-on shade. */
import * as THREE from 'three/webgpu';
import { ORDER, soulsOnly, softFade } from '../../render/api';
import { cameraPosition, cameraProjectionMatrix, clamp, cos, dot, float, floor, Fn, fract, If, int, length, log2, Loop, max, min, mix, mod, normalize, positionGeometry, pow, screenSize, select, sin, smoothstep, sqrt, texture, uniformArray, varying, vec2, vec3, vec4, N } from '../core/tsl';
import { camRight, camUp, fxMaterial } from '../core/blend';
import { Particles } from '../core/particles';
import type { Ctx } from '../core/ctx';
import { fxMesh, quads, randDir, rng } from '../core/util';

/** uv of one frame of a sheet that is read row by row from the top left */
export const cell = (uv: N, frame: N, cols: number, rows: number): N => { const f = floor(frame).toVar(); return vec2(mod(f, cols).add(uv.x), float(rows).sub(floor(f.div(cols))).sub(1).add(uv.y)).div(vec2(cols, rows)); };

/** the two sheets of a fluid, the filled part of every frame, width of a frame / its height */
export interface Sheet { a: THREE.Texture; b: THREE.Texture; box: number[]; aspect: number }
export interface Air {
  /** frame of the sheet a puff is born with. The very first ones of a burst are a tight ball with a crisp edge */ first: number;
  /** Square metres added to the distance of a light. The burning head of the mace lies in the middle of the dust of its own blow: a small number makes a golden wall of it, and Oswald stands behind that wall */ soft: number;
  /** how much of the flash of a blow it takes, 0..1. A flash is there to show the iron, not the air */ flash: number; /** how early bright light stops to make it brighter */ dim: number;
  /** stone dust is thick: so many layers of the baked smoke lie one behind the other in every puff */ layers: number;
}
/** stone dust, and the thin smoke over fires and wounds */
export const DUSTY: Air = { first: 9, soft: 7, flash: .3, dim: 1, layers: 2.4 }, WISPY: Air = { first: 0, soft: 1.3, flash: 1, dim: .6, layers: 1 };

/** light that reaches a point, split over the six directions of a card (right, up, towards the camera). Call in the vertex shader. */
function sixLights(ctx: Ctx, p: N, R: N, U: N, F: N, air: Air): N[] {
  const out = Array.from({ length: 6 }, () => vec3(0).toVar());
  const add = (dir: N, e: N) => { const r = dot(dir, R).toVar(), u = dot(dir, U).toVar(), f = dot(dir, F).toVar(); [r, r.negate(), u, u.negate(), f, f.negate()].forEach((k, i) => out[i].addAssign(e.mul(max(k, 0)))); };
  Loop({ start: int(0), end: ctx.uLights, type: 'int', condition: '<' }, ({ i }: N) => { const l = ctx.uLightPos.element(i).toVar(), g = ctx.uLightCol.element(i).toVar(), c = g.xyz.mul(mix(1, air.flash, g.w)), d = l.xyz.sub(p).toVar(), d2 = dot(d, d).add(.05).toVar(), w = float(1).sub(min(d2.div(l.w.mul(l.w)), 1)).toVar(); add(d.div(sqrt(d2)), c.mul(w.mul(w).div(d2.add(air.soft)))); });
  // moonbeam
  const h = p.sub(ctx.moonP).toVar(), off = h.sub(ctx.moonD.mul(dot(h, ctx.moonD))).length(); add(ctx.moonD, ctx.moonC.mul(smoothstep(ctx.moonR.mul(1.25), ctx.moonR.mul(.6), off)));
  return out;
}

export interface Puff {
  spread: number; size: number; /** final size / first size */ grow: number; life: number; /** rise in m/s */ up: number; /** speed away from the point */ out: number; r: number; g: number; b: number; alpha: number;
  /** height of a puff / its width. Dust that a blow pushes over the floor is wide and low and lies on it */ low?: number;
  /** how quickly the first thickness goes: 0 = it holds until the last half of its life, 2 = most of it is gone after a third */ fall?: number;
  flat?: boolean; drag?: number; delay?: number; curl?: number; upright?: boolean; dir?: THREE.Vector3; push?: number;
}

export class Smoke {
  readonly ps: Particles; readonly mesh: THREE.Mesh;
  constructor(ctx: Ctx, name: string, capacity: number, { a, b, box, aspect }: Sheet, air: Air, flow: THREE.Texture, noise: THREE.Texture) {
    const boxes: N = uniformArray(Array.from({ length: box.length / 4 }, (_, i) => new THREE.Vector4().fromArray(box, i * 4)), 'vec4');
    const ps = (this.ps = new Particles(capacity, 220, flow)), vU: N = varying(vec4(0), 'vSmU'), vC: N = varying(vec4(0), 'vSmC'), /** texels per pixel; metres in which it melts into what stands behind it; place on the card, 0 in the middle, 1 where low dust ends */ vD: N = varying(vec4(0), 'vSmD'), L = [0, 1, 2, 3, 4, 5].map(i => varying(vec3(0), 'vSmL' + i));
    const frame = (t: N): N => t.mul(62.99 - air.first).add(air.first);
    const position = Fn(() => {
      // two slots that smoke does not need for itself: 1 - `low` lies in the cooling, `fall` in the attraction
      const [a0, b0, c, d, e, f] = ps.pack(), t = a0.w.div(max(b0.w, 1e-4)).toVar(), p = a0.xyz.toVar(), on = a0.w.greaterThan(0).and(t.lessThan(1)), low = float(1).sub(d.x.mul(2)), size = c.w.mul(mix(1, e.w, t.mul(float(2).sub(t)))).toVar();
      const an = e.x.add(a0.w.mul(d.w.sub(.5)).mul(.5)).toVar(), cs = cos(an).toVar(), sn = sin(an).toVar(), R = camRight.mul(cs).add(camUp.mul(sn)).toVar(), U = camUp.mul(cs).sub(camRight.mul(sn)).toVar(), F = normalize(cameraPosition.sub(p)).toVar();
      const away = cameraPosition.sub(p).length().toVar(), open = smoothstep(ctx.view.mul(.40), ctx.view.mul(.98), away).mul(mix(.12, 1, smoothstep(1.2, .5, size.div(away)))).mul(smoothstep(.35, 1.4, away)).toVar();
      const fit = boxes.element(int(frame(t.clamp(0, 1)))).toVar(), q = mix(fit.xy, fit.zw, positionGeometry.xy.add(.5)).sub(.5).toVar(), /* only the filled part of the frame */ flip = select(fract(d.w.mul(7)).greaterThan(.5), -1, 1).toVar();
      sixLights(ctx, p, R.mul(flip), U, F, air).forEach((l, i) => L[i].assign(l)); vU.assign(vec4(q.x.add(.5), q.y.add(.5), t, d.w));
      const al = f.w.mul(smoothstep(0, .03, t)).mul(smoothstep(1, .55, t)).mul(pow(clamp(float(1).sub(t), .001, 1), max(f.y, 0))).mul(open).toVar(); vC.assign(vec4(c.xyz, al));
      // dust that lies on the floor is close to it everywhere: with the soft edge of a cloud nothing of it would be left. Its outline melts instead, seen from above the crisp edge of the baked smoke is a flake of paper
      vD.assign(vec4(clamp(log2(away.mul(512).div(cameraProjectionMatrix.element(1).element(1).mul(screenSize.y).mul(max(size, .01)))), 0, 5), low.mul(.38).add(.07), positionGeometry.xy.mul(min(low.oneMinus().mul(3.6), 2))));
      // low dust swells upwards, its lower edge stays on the floor
      return select(on.and(al.greaterThan(.016)), p.add(R.mul(q.x.mul(flip).mul(size).mul(aspect))).add(U.mul(q.y.mul(size).mul(low))).add(vec3(0, size.sub(c.w).mul(low).mul(low.oneMinus()).mul(.4), 0)), vec3(0, -900, 0));
    })();
    const rgba = Fn(() => {
      const u = vU.xy, fr = frame(vU.z).toVar(), k = fract(fr), c0 = cell(u, fr, 8, 8).toVar(), c1 = cell(u, fr.add(1), 8, 8).toVar();
      const A = mix(texture(a, c0).level(vD.x), texture(a, c1).level(vD.x), k).xyz.toVar(), al = A.z.toVar(), out = vec4(0).toVar();
      If(al.greaterThan(.012), () => { // the rest of the work only where there is smoke
        const B = texture(b, select(k.lessThan(.5), c0, c1)).level(vD.x).xyz.toVar();
        const lit = L[0].mul(A.x).add(L[1].mul(A.y)).add(L[2].mul(B.x)).add(L[3].mul(B.y)).add(L[4].mul(B.z)).add(L[5].mul(al.mul(float(1.05).sub(al)))).mul(.42).add(ctx.ambient.mul(al.mul(.35).add(B.x.mul(.65)))).toVar();
        lit.divAssign(dot(lit, vec3(.3, .55, .15)).mul(air.dim).add(1)); // a cloud never outshines the thing that lights it
        // it frays instead of only fading
        const n = texture(noise, u.mul(.6).add(vU.w)).level(0).y, w = smoothstep(vU.z.mul(.62).sub(.12), vU.z.mul(.62).add(.3), al.mul(.62).add(n.mul(.42))), o = min(vC.w, 1).mul(softFade(vD.y)).mul(w).mul(smoothstep(1, .15, length(vD.zw))).toVar();
        const cover = pow(al.oneMinus(), air.layers).oneMinus().toVar(); out.assign(vec4(vC.xyz.mul(lit).mul(cover.div(al)), cover).mul(o));
      });
      return out;
    })();
    this.mesh = soulsOnly(fxMesh(name, quads(capacity), fxMaterial(name, rgba, position), ORDER.smoke));
  }
  private d = new THREE.Vector3();
  /** a few puffs around a point */
  puff(p: THREE.Vector3, n: number, o: Puff) {
    const low = o.low ?? 1; for (let i = 0; i < n; i++) { const d = randDir(this.d); if (o.flat) d.y = Math.abs(d.y) * .15; const k = .75 + .5 * rng.f(), s = o.spread * Math.cbrt(rng.f()), q = o.out * (.45 + .75 * rng.f()), size = o.size * (.7 + .6 * rng.f()), push = (o.push ?? 0) * (.68 + .5 * rng.f());
      this.ps.emit(p.x + d.x * s, Math.max(size * low * .2, p.y + d.y * s * low), p.z + d.z * s, d.x * q + (o.dir ? o.dir.x * push : 0), d.y * q * .5 * low + o.up * (.5 + rng.f()) + (o.dir ? o.dir.y * push : 0), d.z * q + (o.dir ? o.dir.z * push : 0), o.life * (.65 + .5 * rng.f()), o.r * k, o.g * k, o.b * k, size, 0, 1 - low, o.drag ?? 1.6, 0, rng.f(), low < 1 ? rng.r(-.14, .14) : o.upright ? rng.r(-.5, .5) : rng.f() * 6.283, o.curl ?? .5, 0, o.grow, -1, o.fall ?? 0, 0, o.alpha * (.7 + .5 * rng.f()), (o.delay ?? 0) * rng.f()); }
  }
}
