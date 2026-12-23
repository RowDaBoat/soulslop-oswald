/**
 * The two fighters as a few simple shapes, for everything that has to know where they stand without looking at their triangles: which pixels need a shadow map, and the
 * soft dark that a body leaves on the stone around it. Only the moon and two fires have shadow maps and the screen-space occlusion reaches a hand's breadth, so
 * without this a fighter in a dim corner floats.
 */
import * as THREE from 'three/webgpu';
import { dissolve } from './api';
import { If, Loop, atan, dot, float, int, length, max, min, mix, renderGroup, smoothstep, uniform, uniformArray, vec2 } from './tsl';

const vectors = (n: number): THREE.Vector4[] => Array.from({ length: n }, () => new THREE.Vector4());
const list = (v: THREE.Vector4[]): any => uniformArray(v, 'vec4').setGroup(renderGroup);

/** sizes in metres of a body of the knight's height, they grow with the scale of the bones. `arms` = how far the tip of the weapon gets from the hips */
interface Build { arms: number; heel: number; toe: number; foot: number; shin: number; skirt: number; trunk: number }
const BUILD: Record<Who, Build> = {
  knight: { arms: 1.95, heel: .05, toe: .09, foot: .05, shin: .08, skirt: .16, trunk: .20 },
  oswald: { arms: 2.55, heel: .08, toe: .15, foot: .065, shin: .09, skirt: .18, trunk: .23 },
};
type Who = 'knight' | 'oswald';
const BONES = ['pelvis', 'neck_01', 'foot_l', 'ball_l', 'calf_l', 'foot_r', 'ball_r', 'calf_r'] as const;
type Bones = Record<typeof BONES[number], THREE.Object3D>;
/** capsules per body: both feet, both shins, what hangs around the thighs, the trunk */
const PARTS = 6;
/** how far around the hips the darkness of a body of the knight's size reaches */
const REACH = 2.1;

class Bodies {
  /** how much darker than in nature the covered part gets, how strong the directed shadow is, and half the width of the cone it falls in */
  readonly ambient: any = uniform(4).setGroup(renderGroup); readonly direct: any = uniform(1).setGroup(renderGroup); readonly wide: any = uniform(.42).setGroup(renderGroup);
  /** sphere around a body and its weapon, to skip shadow lookups wherever nothing can throw one */
  private readonly hull = vectors(2); readonly hulls = list(this.hull);
  private readonly around = vectors(2); private readonly arounds = list(this.around);
  /** two ends per capsule, w = radius */
  private readonly ends = vectors(2 * PARTS * 2); private readonly capsules = list(this.ends);
  private readonly actors: { who: Who; bones: Bones }[] = [];

  adopt(root: THREE.Object3D, who: Who): void {
    const bones = Object.fromEntries(BONES.map(b => [b, root.getObjectByName(b)]));
    if (this.actors.length < 2 && BONES.every(b => bones[b])) this.actors.push({ who, bones: bones as Bones });
  }

  /** reads the skeletons, their matrices must be up to date */
  update(): void {
    for (let i = 0; i < this.actors.length; i++) {
      const { who, bones } = this.actors[i], B = BUILD[who], p = bones.pelvis.matrixWorld.elements, s = Math.hypot(p[0], p[1], p[2]), at = i * PARTS * 2;
      const r = s * (1 - dissolve[who].value); // what has burnt away darkens nothing
      this.hull[i].set(p[12], p[13], p[14], B.arms * s);
      this.around[i].set(p[12], p[13], p[14], r > 0 ? REACH * s : 0);
      this.foot(at, bones.foot_l, bones.ball_l, B, r);
      this.foot(at + 2, bones.foot_r, bones.ball_r, B, r);
      this.line(at + 4, bones.calf_l, bones.foot_l, B.shin * r);
      this.line(at + 6, bones.calf_r, bones.foot_r, B.shin * r);
      this.line(at + 8, bones.pelvis, bones.pelvis, B.skirt * r);
      const l = bones.calf_l.matrixWorld.elements, k = bones.calf_r.matrixWorld.elements, knees = this.ends[at + 9];
      knees.x = (l[12] + k[12]) / 2; knees.y = (l[13] + k[13]) / 2; knees.z = (l[14] + k[14]) / 2;
      this.line(at + 10, bones.pelvis, bones.neck_01, B.trunk * r);
    }
  }
  private line(k: number, a: THREE.Object3D, b: THREE.Object3D, r: number): void {
    const p = a.matrixWorld.elements, q = b.matrixWorld.elements;
    this.ends[k].set(p[12], p[13], p[14], r);
    this.ends[k + 1].set(q[12], q[13], q[14], r);
  }
  /** from the heel to the tip, both lie off the joints: y of a foot bone points to the toes, z out of the sole */
  private foot(k: number, ankle: THREE.Object3D, ball: THREE.Object3D, B: Build, r: number): void {
    const a = ankle.matrixWorld.elements, b = ball.matrixWorld.elements;
    this.ends[k].set(a[12] + a[8] * .05 - a[4] * B.heel, a[13] + a[9] * .05 - a[5] * B.heel, a[14] + a[10] * .05 - a[6] * B.heel, B.foot * r);
    this.ends[k + 1].set(b[12] - b[8] * .02 + b[4] * B.toe, b[13] - b[9] * .02 + b[5] * B.toe, b[14] - b[10] * .02 + b[6] * B.toe, B.foot * r);
  }

  /**
   * What the bodies leave of the light at a stone: x = light from all around, y = light of the fires. `sumL` and `sumE` are the sums of LightGrid. The part of the light that
   * has a common direction falls in a soft cone and is blocked as a shadow, the rest comes from everywhere and is blocked by the share of the sky that a body covers
   * (a capsule as a glowing tube, solved exactly). Must run inside Fn.
   */
  shade(P: any, N: any, sumL: any, sumE: any): any {
    const covered: any = float(0).toVar(), lit: any = float(1).toVar(), l: any = length(sumL).max(1e-5).toVar(), dir: any = sumL.div(l).toVar(), WIDE = this.wide;
    Loop({ start: int(0), end: int(2), type: 'int', condition: '<', name: 'body' }, ({ body }: any) => {
      const c: any = this.arounds.element(body), near: any = smoothstep(1, .55, length(P.sub(c.xyz)).div(c.w.max(1e-3))).toVar();
      If(near.greaterThan(.001), () => {
        Loop({ start: body.mul(PARTS), end: body.mul(PARTS).add(PARTS), type: 'int', condition: '<', name: 'part' }, ({ part }: any) => {
          const e: any = this.capsules.element(part.mul(2)).toVar(), A: any = e.xyz.sub(P).toVar(), r: any = e.w, AB: any = this.capsules.element(part.mul(2).add(1)).xyz.sub(e.xyz).toVar(), len: any = length(AB).max(1e-3).toVar(), w: any = AB.div(len).toVar();
          const l1: any = dot(A, w).toVar(), l2: any = l1.add(len).toVar(), foot: any = A.sub(w.mul(l1)).toVar(), d: any = length(foot).max(r.mul(.8)).max(.01).toVar(), dd: any = d.mul(d).toVar(), q1: any = l1.mul(l1).add(dd).toVar(), q2: any = l2.mul(l2).add(dd).toVar();
          const across: any = l2.div(d.mul(q2)).sub(l1.div(d.mul(q1))).add(atan(l2.div(d)).sub(atan(l1.div(d))).div(dd)), along: any = d.div(q1).sub(d.div(q2));
          covered.addAssign(across.mul(dot(foot, N)).add(along.mul(dot(w, N))).mul(r.mul(1 / Math.PI)).max(0).mul(near));
          // the point of the axis nearest to the ray towards the light
          const slope: any = dot(w, dir).toVar(), t: any = dot(A, dir).sub(slope.mul(l1)).div(slope.mul(slope).oneMinus().max(1e-4)).max(0), K: any = A.add(w.mul(t.mul(slope).sub(l1).clamp(0, len))).toVar(), far: any = length(K).max(1e-3).toVar();
          const o: any = r.div(far).min(1).toVar(), off: any = float(2).sub(dot(K, dir).div(far).mul(2)).max(0).sqrt().toVar(), wide: any = min(off.add(o), WIDE).sub(max(off.sub(o), WIDE.negate())).div(WIDE.mul(2)).clamp(0, 1);
          const tall: any = slope.mul(slope).oneMinus().max(0).sqrt().mul(len).add(r.mul(2)).div(WIDE.mul(far).mul(2)).min(1);
          lit.mulAssign(wide.mul(tall).mul(near).mul(this.direct).oneMinus().max(0));
        });
      });
    });
    const open: any = covered.mul(this.ambient).negate().exp().toVar();
    return vec2(open, mix(open, lit, l.div(sumE.max(1e-4)).clamp(0, 1)));
  }
}
export const bodies = new Bodies();
