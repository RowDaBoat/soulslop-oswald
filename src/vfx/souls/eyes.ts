/** Two burning points behind the slits of the helm. When he throws his head round they draw two short threads in the dark. */
import * as THREE from 'three/webgpu';
import { ORDER, soulsOnly, softFade } from '../../render/api';
import { abs, attributeArray, cameraPosition, clamp as clampG, dot, exp, float, Fn, instanceIndex, length, mix, normalize, positionGeometry, smoothstep, texture, uniform, varying, vec2, vec3, vec4, max, N } from '../core/tsl';
import { camRight, camUp, fxMaterial, pixelAt } from '../core/blend';
import type { Ctx } from '../core/ctx';
import type { Rig } from '../core/rig';
import { Ribbon } from '../core/ribbon';
import { clamp, fxMesh, quads, smooth, touch } from '../core/util';

const LIFE = .11;
export class Eyes {
  readonly points: THREE.Mesh; readonly streaks: THREE.Mesh; readonly ribbon = new Ribbon(30, 4, 2, 2); private arr = new Float32Array(8); private attr: THREE.BufferAttribute; private uDir: N = uniform(new THREE.Vector3(0, 0, 1)); private uI: N = uniform(0); private prev = [new THREE.Vector3(), new THREE.Vector3()]; private a = new THREE.Vector3(); private b = new THREE.Vector3(); /** brightness, 0 asleep .. 1 awake .. 3 about to strike */ flick = 1; private ease = [0, 0];
  constructor(private ctx: Ctx, private rig: Rig, noise: THREE.Texture) {
    const data: N = attributeArray(this.arr, 'vec4'); this.attr = data.value; this.attr.setUsage(THREE.DynamicDrawUsage); const vQ: N = varying(vec4(0), 'vEyQ');
    const position = Fn(() => { const p = data.element(instanceIndex).xyz.toVar(), q = positionGeometry.xy.mul(2).toVar(), to = normalize(cameraPosition.sub(p)).toVar(), face = smoothstep(-.12, .35, dot(to, this.uDir)), R = max(float(.21), pixelAt(p).mul(8)); vQ.assign(vec4(q, face, R)); return p.add(this.uDir.mul(.035)).add(to.mul(.05)).add(camRight.mul(q.x.mul(R)).add(camUp.mul(q.y.mul(R)))); })();
    const rgba = Fn(() => { const q = vQ.xy, r = length(q).toVar(), fl = texture(noise, vec2(ctx.time.mul(.9), float(instanceIndex).mul(.37))).x.mul(.5).add(.75), slit = exp(length(q.mul(vec2(9, 21))).mul(-1.5)), core = exp(length(q.mul(vec2(20, 40))).mul(-1.2)), glow = exp(r.mul(-6.5)).mul(.34), lens = exp(abs(q.y).mul(-46)).mul(exp(abs(q.x).mul(-4.2))).mul(.5); const edge = smoothstep(1, .55, r), I = this.uI.mul(vQ.z).mul(fl);
      return vec4(vec3(1, .035, .012).mul(slit.mul(7).add(glow)).add(vec3(1, .05, .02).mul(lens.mul(clampG(this.uI.sub(.6), 0, 3)))).add(vec3(1, .42, .22).mul(core).mul(15)).mul(edge).mul(I).mul(softFade(.03)), 0); })();
    this.points = soulsOnly(fxMesh('eyes', quads(2), fxMaterial('eyes', rgba, position, { react: .5, bloom: 1.5 }), ORDER.spark));
    const vA: N = varying(vec4(0), 'vErA'); const tpos = Fn(() => { const c = this.ribbon.curve(), y = positionGeometry.y; vA.assign(vec4(ctx.time.sub(c.t).div(LIFE), y, c.k, 0)); return mix(c.a, c.b, y); })();
    const trgb = Fn(() => { const life = clampG(float(1).sub(vA.x), 0, 1), y = abs(vA.y.sub(.5)).mul(2), w = max(life, .02), k = smoothstep(w, w.mul(.2), y).mul(life.mul(life)); return vec4(mix(vec3(1, .03, .01), vec3(1, .07, .02), k.mul(life)).mul(k).mul(vA.z).mul(2.4), 0); })(); // they end in a point
    this.streaks = soulsOnly(fxMesh('eye_streaks', this.ribbon.geometry, fxMaterial('eye_streaks', trgb, tpos, { react: .8, bloom: 1.4 }), ORDER.trail));
  }
  update(dt: number) {
    const r = this.rig, loading = this.ctx.world.flow === 'loading'; if (!r.ready) return; const I = r.gaze() * (1 + r.eye.v * 1.5 + r.rage.v * .55 + r.fury() * 1.2) * (1 - r.limp.v * .75); this.flick = I; this.uI.value = I; (this.uDir.value as THREE.Vector3).copy(r.eyeDir); this.points.visible = I > .01 || loading; this.ribbon.begin(this.ctx.t);
    for (let i = 0; i < 2; i++) { const e = r.eyes[i], p = this.prev[i], v = dt > 1e-4 ? e.distanceTo(p) / dt : 0; if (v > 24) { this.ribbon.reset(i); this.ease[i] = 0; } /* he was put into another pose: no streak across the cut */ else this.ease[i] += (v - this.ease[i]) * (1 - Math.exp(-dt * 30)); p.copy(e); const face = this.a.subVectors(this.ctx.world.camera.position, e).normalize().dot(r.eyeDir), k = Math.min(1, I) * clamp((this.ease[i] - 3) / 6) * clamp(r.awake.v * 3 - 2) * smooth(.05, .45, face); /* eyes that have just opened draw no lines, nor does the back of his helm */ this.a.copy(e).addScaledVector(r.eyeDir, .06); this.b.copy(this.a); this.a.y += .012; this.b.y -= .012; this.ribbon.set(i, this.a, this.b, k); const o = i * 4; this.arr[o] = e.x; this.arr[o + 1] = e.y; this.arr[o + 2] = e.z; this.arr[o + 3] = 1; }
    this.streaks.visible = this.ribbon.live || loading; touch(this.attr, 0, 8);
  }
}
