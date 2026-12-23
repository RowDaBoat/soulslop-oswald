/** The lock-on marker: a small cold light on the target, always on top, always the same size. */
import * as THREE from 'three/webgpu';
import { ORDER, soulsOnly } from '../../render/api';
import { abs, clamp, cos, exp, float, Fn, length, max, min, positionGeometry, pow, sin, smoothstep, uniform, varying, vec2, vec3, vec4, N } from '../core/tsl';
import { camRight, camUp, fxMaterial } from '../core/blend';
import type { Ctx } from '../core/ctx';
import { damp, fxMesh, quads } from '../core/util';

export class LockPoint {
  readonly pos = new THREE.Vector3(); /** 0..1 visible */ k = 0; /** 1 right after locking, falls to 0 */ snap = 0; size = 1; private p = new THREE.Vector3(); private neck = new THREE.Vector3(); private had = false;
  constructor(private ctx: Ctx) { ctx.world.events.on('lock', e => { if (e.target) this.snap = 1; }); }
  update(dt: number) {
    const c = this.ctx.world.camRig, t = c?.target, on = !!t && t.alive, boss = this.ctx.world.boss;
    if (on) { t!.position(this.p); if (boss?.targets.includes(t!)) { boss.character.worldPos('spine_03', this.p); boss.character.worldPos('neck_01', this.neck); this.p.lerp(this.neck, .52); } /* at the base of his throat: the emblem on his chest stays free */ if (!this.had || this.k < .02) this.pos.copy(this.p); else { this.pos.lerp(this.p, 1 - Math.exp(-dt * 30)); } }
    this.had = on; this.k = damp(this.k, on ? 1 : 0, on ? 16 : 11, dt); if (!on && this.k < .004) this.k = 0; this.snap = damp(this.snap, 0, 8.5, dt); const cam = this.ctx.world.camera; this.size = Math.max(.3, -this.p.copy(this.pos).applyMatrix4(cam.matrixWorldInverse).z) * Math.tan(cam.fov * Math.PI / 360);
  }
}
export class Marker {
  readonly mesh: THREE.Mesh; private uP: N = uniform(new THREE.Vector3()); private uS: N = uniform(1); private uK: N = uniform(0); private uN: N = uniform(0); private uA: N = uniform(0);
  constructor(private ctx: Ctx, private lock: LockPoint) {
    const vQ: N = varying(vec2(0), 'vMkQ'), HALF = .05; // share of half the picture height
    const position = Fn(() => { const q = positionGeometry.xy.mul(2); vQ.assign(q); return this.uP.add(camRight.mul(q.x).add(camUp.mul(q.y)).mul(this.uS.mul(HALF))); })();
    const rgba = Fn(() => { const q = vQ.toVar(), r = length(q).toVar(), c = cos(this.uA), s = sin(this.uA), p = abs(vec2(q.x.mul(c).sub(q.y.mul(s)), q.x.mul(s).add(q.y.mul(c)))).toVar(), open = this.uN.mul(.42).add(float(1).sub(this.uK).mul(.25)).toVar();
      // a pearl of light and four needles that point at it. Everything has a soft edge: it hangs in the same air as the rest and is not printed on the glass
      const pearl = exp(r.mul(r).mul(-125)), glow = exp(r.mul(-7)).mul(.36), far = max(p.x, p.y).sub(open).sub(.24).toVar(), near = min(p.x, p.y), needle = exp(near.mul(near).div(pow(max(far.mul(-.05).add(.032), .004), 2)).negate()).mul(smoothstep(0, .07, far)).mul(smoothstep(.40, .12, far));
      const edge = smoothstep(1, .8, r), I = pearl.mul(1.6).add(glow).add(needle.mul(1.15)).mul(this.uK).mul(this.uN.mul(1.6).add(1)).mul(edge); return vec4(vec3(.78, .90, 1).mul(I), clamp(exp(r.mul(r).mul(-5)).mul(.5), 0, 1).mul(this.uK).mul(edge)); })();
    this.mesh = soulsOnly(fxMesh('marker', quads(1), fxMaterial('marker', rgba, position, { depthTest: false, react: 1, bloom: .5 }), ORDER.marker));
  }
  update() { const l = this.lock; this.mesh.visible = l.k > 0 || this.ctx.world.flow === 'loading'; (this.uP.value as THREE.Vector3).copy(l.pos); this.uS.value = l.size; this.uK.value = l.k; this.uN.value = l.snap; this.uA.value = Math.PI / 4 + l.snap * 1.2; }
}
