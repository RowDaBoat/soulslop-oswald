/** What a blade leaves on iron: a short scar that glows and cools. It is projected on whatever armour lies there, so it breaks over edges and rivets, and it stays on the plate while he moves. */
import * as THREE from 'three/webgpu';
import type { ICharacter } from '../../core/types';
import { ORDER, sceneWorldPosition, soulsOnly } from '../../render/api';
import { abs, attributeArray, clamp, Discard, dot, exp, float, Fn, instanceIndex, length, max, mix, positionGeometry, pow, select, smoothstep, texture, varying, vec2, vec3, vec4, N } from '../core/tsl';
import { fxMaterial } from '../core/blend';
import type { Ctx } from '../core/ctx';
import { fxMesh, rng, touch } from '../core/util';
import { goldHeat } from './gold';
import { boxes } from './ground';

const NUM = 6, LIFE = 1.7;
/** what a blow can land on: every bone and the one at its other end */
const PARTS: [string, string][] = [['pelvis', 'spine_02'], ['spine_02', 'neck_01'], ['neck_01', 'head'], ['clavicle_l', 'upperarm_l'], ['clavicle_r', 'upperarm_r'], ['upperarm_l', 'lowerarm_l'], ['upperarm_r', 'lowerarm_r'], ['lowerarm_l', 'hand_l'], ['lowerarm_r', 'hand_r'], ['thigh_l', 'calf_l'], ['thigh_r', 'calf_r'], ['calf_l', 'foot_l'], ['calf_r', 'foot_r']];
interface Mark { bone: THREE.Object3D | null; /** middle and both directions in the space of the bone */ p: THREE.Vector3; x: THREE.Vector3; y: THREE.Vector3; long: number; wide: number; deep: number; end: number }

export class Wounds {
  readonly mesh: THREE.Mesh; private arr = new Float32Array(NUM * 16); private attr: THREE.BufferAttribute; private i = 0; private until = -1; private a = new THREE.Vector3(); private b = new THREE.Vector3(); private c = new THREE.Vector3(); private inv = new THREE.Matrix4();
  private marks: Mark[] = Array.from({ length: NUM }, () => ({ bone: null, p: new THREE.Vector3(), x: new THREE.Vector3(1, 0, 0), y: new THREE.Vector3(0, 1, 0), long: 1, wide: 1, deep: 1, end: -1 }));
  constructor(private ctx: Ctx, noise: THREE.Texture) {
    // middle and time; along the cut and half its length; across and half its width; into the body and how deep it is painted
    const data: N = attributeArray(this.arr, 'vec4'); this.attr = data.value; this.attr.setUsage(THREE.DynamicDrawUsage); const [vC, vX, vY, vZ] = ['C', 'X', 'Y', 'Z'].map(k => varying(vec4(0), 'vWo' + k)) as N[]; this.clear();
    const position = Fn(() => { const o = instanceIndex.mul(4), c = data.element(o).toVar(), x = data.element(o.add(1)).toVar(), y = data.element(o.add(2)).toVar(), z = data.element(o.add(3)).toVar(), q = positionGeometry, on = ctx.time.sub(c.w).lessThan(LIFE); vC.assign(c); vX.assign(x); vY.assign(y); vZ.assign(z); return select(on, c.xyz.add(x.xyz.mul(x.w.mul(q.x))).add(y.xyz.mul(y.w.mul(q.y.mul(2)))).add(z.xyz.mul(z.w.mul(q.z))), vec3(0, -900, 0)); })();
    const rgba = Fn(() => {
      const e = sceneWorldPosition.sub(vC.xyz).toVar(), x = dot(e, vX.xyz).div(vX.w).toVar(), y = dot(e, vY.xyz).div(vY.w).toVar(), z = dot(e, vZ.xyz).div(vZ.w).toVar(); Discard(max(max(abs(x), abs(y)), abs(z)).greaterThan(1));
      const age = ctx.time.sub(vC.w).toVar(), sd = vC.x.mul(3.1).add(vC.w), n = texture(noise, vec2(x.mul(.21).add(sd), sd)).level(1).toVar(), n2 = texture(noise, vec2(x.mul(vX.w).mul(2.3), y.mul(vY.w).mul(1.1)).add(sd)).level(0).toVar();
      // it goes in hard, runs out thin and wavers a little. The iron glows out from the edges inwards
      const k = pow(max(float(1).sub(x.mul(x)), 0), 1.5).mul(smoothstep(-1.05, -.4, x).mul(.5).add(.5)).toVar(), wide = k.mul(n.y.mul(.085).add(n2.x.mul(.05)).add(.024)).add(1e-3).toVar(), across = abs(y.add(n.x.sub(.5).mul(.30)).add(n2.y.sub(.5).mul(.06))).div(wide).toVar();
      const heat = clamp(exp(age.mul(-3.8)).mul(1.2).sub(.07), 0, 1.1).mul(k.mul(.5).add(.5)).toVar(), core = smoothstep(1, .35, across.add(age.mul(.5))), hot = goldHeat(heat.mul(n2.z.mul(.6).add(.62)).sub(across.mul(across).mul(.25))).mul(core).mul(1.15);
      const fresh = exp(age.mul(-16)).toVar(), glow = exp(length(vec2(x.mul(.8), y.mul(1.6))).mul(-3.2)).mul(k).toVar(), bleed = vec3(1, .40, .08).mul(glow).mul(heat.mul(heat)).mul(.8).add(vec3(.75, .9, 1.25).mul(glow).mul(fresh).mul(1.6));
      const black = smoothstep(1.5, .5, across).mul(.72).mul(smoothstep(LIFE, LIFE * .45, age)), g = smoothstep(1, .55, abs(z)).mul(smoothstep(1, .8, abs(y))); return vec4(hot.add(bleed), black).mul(g); })();
    this.mesh = soulsOnly(fxMesh('wounds', boxes(NUM), fxMaterial('wounds', rgba, position, { side: THREE.BackSide, depthTest: false, react: .6 }), ORDER.decal + 2));
  }
  private near(p: THREE.Vector3, who: ICharacter): THREE.Object3D | null {
    let best: THREE.Object3D | null = null, least = 1e9; for (const [from, to] of PARTS) { const u = who.bones[from], v = who.bones[to]; if (!u || !v) continue; const a = this.a.setFromMatrixPosition(u.matrixWorld), b = this.b.setFromMatrixPosition(v.matrixWorld).sub(a), t = Math.min(1, Math.max(0, this.c.subVectors(p, a).dot(b) / Math.max(b.lengthSq(), 1e-6))), d = this.c.addScaledVector(b, -t).lengthSq(); if (d < least) { least = d; best = u; } } return best;
  }
  /** Struck at p. `along`: direction of the cut, `out`: away from the armour, both unit vectors. Lengths in metres. `bone`: what it is fixed to, without it the nearest part of him */
  add(who: ICharacter, p: THREE.Vector3, along: THREE.Vector3, out: THREE.Vector3, long: number, wide: number, deep: number, bone: THREE.Object3D | null = this.near(p, who)) {
    if (!bone) return; const k = this.i, m = this.marks[k], inv = this.inv.copy(bone.matrixWorld).invert(); this.i = (k + 1) % NUM; m.bone = bone; m.p.copy(p).applyMatrix4(inv); m.x.copy(along).addScaledVector(out, -along.dot(out)).normalize(); m.y.crossVectors(out, m.x).normalize(); m.x.transformDirection(inv); m.y.transformDirection(inv); m.long = long * .5 * rng.r(.85, 1.15); m.wide = wide * .5; m.deep = deep * .5; m.end = this.until = this.ctx.t + LIFE; this.arr[k * 16 + 3] = this.ctx.t;
  }
  /** they ride on his plates */
  update() {
    const now = this.ctx.t; this.mesh.visible = now < this.until || this.ctx.world.flow === 'loading'; if (now >= this.until) return; const { a, b, c, arr: s } = this;
    for (let i = 0; i < NUM; i++) { const m = this.marks[i], o = i * 16; if (!m.bone || now >= m.end) continue; const e = m.bone.matrixWorld; a.copy(m.x).transformDirection(e); b.copy(m.y).transformDirection(e); c.crossVectors(a, b); s[o + 4] = a.x; s[o + 5] = a.y; s[o + 6] = a.z; s[o + 7] = m.long; s[o + 8] = b.x; s[o + 9] = b.y; s[o + 10] = b.z; s[o + 11] = m.wide; s[o + 12] = c.x; s[o + 13] = c.y; s[o + 14] = c.z; s[o + 15] = m.deep; a.copy(m.p).applyMatrix4(e); s[o] = a.x; s[o + 1] = a.y; s[o + 2] = a.z; }
    touch(this.attr, 0, s.length);
  }
  clear() { for (let i = 0; i < NUM; i++) { this.arr[i * 16 + 3] = -100; this.marks[i].end = -1; } touch(this.attr, 0, this.arr.length); this.until = -1; }
}
