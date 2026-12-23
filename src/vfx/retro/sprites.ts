/**
 * The sprite machine of the retro look. The CPU moves a pool of small pictures, sorts them and hands them to one draw call. The shader puts every picture on whole
 * console pixels and, where asked, at a whole multiple of its drawn size, so that the art stays as crisp as it was painted. Flipbooks run at 10 to 24 pictures a second.
 */
import * as THREE from 'three/webgpu';
import { bayer4, retroOnly, retroSize } from '../../render/api';
import { figureHere } from '../../render/materials/retro.kit';
import { beforeKnight } from '../core/blend';
import { abs, atan, attributeArray, cameraPosition, cameraProjectionMatrix, cameraViewMatrix, cameraWorldMatrix, clamp, cos, cross, float, floor, Fn, fract, instanceIndex, length, log2, max, min, normalize, positionGeometry, Discard, select, sin, texture, varying, vec2, vec3, vec4, N } from '../core/tsl';
import type { Ramp, RetroTextures, Strip } from '../core/assets';
import { hyp, fxMesh, quads, touch } from '../core/util';

export interface PxOptions { side?: THREE.Side; depthTest?: boolean; vertex?: N; position?: N }
/** Same blending as in the souls set: rgb is added, alpha says how much of what lies behind is covered. No second target here. */
export function pxMaterial(name: string, rgba: N, o: PxOptions = {}): THREE.MeshBasicNodeMaterial {
  const m = new THREE.MeshBasicNodeMaterial(); m.name = 'vfx_retro_' + name; m.transparent = true; m.depthWrite = false; m.depthTest = o.depthTest ?? true; m.fog = false; m.side = o.side ?? THREE.DoubleSide; m.forceSinglePass = true; m.toneMapped = false;
  m.blending = THREE.CustomBlending; m.blendEquation = THREE.AddEquation; m.blendSrc = THREE.OneFactor; m.blendDst = THREE.OneMinusSrcAlphaFactor; m.blendSrcAlpha = THREE.OneFactor; m.blendDstAlpha = THREE.OneMinusSrcAlphaFactor;
  m.colorNode = vec4(rgba); if (o.vertex) m.vertexNode = o.vertex; if (o.position) m.positionNode = o.position; return m;
}

/** One picture in the world. Change any field after `spawn`, the defaults are those of a short effect that stands still. */
export class Sprite {
  strip!: Strip; x = 0; y = 0; z = 0; vx = 0; vy = 0; vz = 0;
  /** height of the frame in metres, now and at the end of its life */ size = 1; grow = 1;
  age = 0; life = 1; /** pictures per second, 0 = as drawn */ fps = 0; /** first picture */ from = 0; loop = false; /** plays backwards */ back = false;
  /** turn on the screen, radians and radians per second */ rot = 0; spin = 0; flip = false;
  /** stands on this axis instead of facing the camera. (0,0,0) = off */ ax = 0; ay = 0; az = 0;
  /** > 0: a line along the flight, this many seconds long */ line = 0;
  drag = 0; grav = 0; bounce = 0; /** its picture once it has come to rest on the floor */ flat: Strip | null = null; /** share of the life at the end in which it blinks */ blink = 0; /** sideways wobble in metres and its speed */ sway = 0; swayHz = 1; phase = 0;
  /** flies to this point and vanishes there */ to: THREE.Vector3 | null = null; pull = 0;
  /** sticks to this point, x y z are the offset */ at: THREE.Vector3 | null = null; /** goes out together with this fire */ of: { dark: number } | null = null;
  r = 1; g = 1; b = 1; /** colours over the life, bright to dark, instead of r g b */ ramp: Ramp | null = null; gain = 1;
  /** 0 = added to the picture, 1 = painted over it */ cover = 1; alpha = 1; /** share of the life in which it fades, in four steps */ fade = 0;
  /** metres closer to the camera than its place */ near = .1; /** drawn at whole multiples of its size if it is at least this large (1 = one texel per pixel). 0 = any size */ whole = .7;
  /** only for `glow`: a wheel of this many rays instead of a pool of light */ rays = 0; /** 0 = x y z is the middle, .5 = the foot */ foot = 0; /** metres above the floor over which it crumbles, 0 = hard cut */ soft = 0; /** drawn after everything with a lower number */ layer = 2;
  /** both fighters stay in front of it, wherever it is */ under = false; /** ages by the wall clock, so that a flash is over before a hit-stop is */ wall = false; /** stays through a reset */ keep = false; dead = false; key = 0; depth = 1;
  reset(s: Strip) {
    this.strip = s; this.vx = this.vy = this.vz = 0; this.size = this.grow = 1; this.age = 0; this.fps = this.from = 0; this.loop = s.loop; this.back = false; this.life = s.loop ? 1 : s.n / s.fps; this.rot = this.spin = 0; this.flip = false; this.ax = this.ay = this.az = 0; this.line = 0; this.drag = this.grav = this.bounce = this.blink = this.sway = 0; this.flat = null; this.swayHz = 1; this.phase = 0;
    this.to = this.at = this.of = null; this.pull = 0; this.r = this.g = this.b = 1; this.ramp = null; this.gain = 1; this.cover = 1; this.alpha = 1; this.fade = 0; this.near = .1; this.whole = .7; this.foot = this.soft = this.rays = 0; this.layer = 2; this.keep = this.dead = this.wall = this.under = false; return this;
  }
}

const F = 28; // floats per sprite
export class Sprites {
  readonly mesh: THREE.Mesh; readonly strip: Record<string, Strip>; readonly ramp: Record<string, Ramp>; /** sprites that found no room (should stay 0) */ dropped = 0; count = 0;
  private live: Sprite[]; private spare = new Sprite(); private arr: Float32Array; private attr: THREE.BufferAttribute; private geo: THREE.InstancedBufferGeometry; private pool: Strip;
  /** view = metres from the lens to the player */
  constructor(readonly cap: number, readonly t: RetroTextures, name: string, order: number, view: N, onTop = false) {
    this.strip = t.strip; this.ramp = t.ramp; this.pool = t.strip.glow; this.live = Array.from({ length: cap }, () => new Sprite()); this.arr = new Float32Array(cap * F); const data: N = attributeArray(this.arr, 'vec4'); this.attr = data.value; this.attr.setUsage(THREE.DynamicDrawUsage); this.geo = quads(1);
    const rows = Object.keys(t.ramp).length, vU: N = varying(vec2(0), 'vRsU'), vC: N = varying(vec4(0), 'vRsC'), vL: N = varying(vec4(0), 'vRsL'), vZ: N = varying(vec3(0), 'vRsZ'), vB: N = varying(float(0), 'vRsB'), vP: N = varying(vec3(0), 'vRsP');
    const vertex = Fn(() => {
      const o = instanceIndex.mul(7), [A, B, C, D, E, G, H] = [0, 1, 2, 3, 4, 5, 6].map(k => data.element(o.add(k)).toVar()), q = positionGeometry.xy.toVar(), to = cameraPosition.sub(A.xyz).toVar(), dist = max(length(to), .05).toVar();
      const c = cameraViewMatrix.mul(vec4(A.xyz.add(to.mul(clamp(A.w.div(dist), -4, .8))), 1)).xyz.toVar(), z = max(c.z.negate(), .05).toVar(), P = cameraProjectionMatrix, px = z.mul(2).div(P.element(1).y.mul(retroSize.y)).toVar();
      const texel = max(C.y.div(D.w), 1e-6).toVar(), r = texel.div(px).toVar(), k = select(C.w.greaterThan(0).and(r.greaterThan(C.w)), max(floor(r.add(.5)), 1).div(r), float(1)).toVar(), speck = D.z.lessThan(5), w = max(select(speck, min(C.x, px.mul(2.6)), C.x.mul(k)), px).toVar(), h = max(select(speck.and(D.w.lessThan(5)), min(C.y, px.mul(2.6)), C.y.mul(k)), px).toVar();
      const ex = q.x.mul(w).toVar(), ey = q.y.add(C.z).mul(h).toVar(), cs = cos(B.w), sn = sin(B.w), U = cameraViewMatrix.mul(vec4(B.xyz, 0)).xyz.toVar(), R = normalize(cross(U, c.negate()).add(vec3(1e-6, 0, 0)));
      const p = c.add(select(length(B.xyz).greaterThan(.01), R.mul(ex).add(normalize(U.add(vec3(0, 1e-6, 0))).mul(ey)), vec3(ex.mul(cs).sub(ey.mul(sn)), ex.mul(sn).add(ey.mul(cs)), 0)));
      const clip = P.mul(vec4(p, 1)).toVar(), mid = P.mul(vec4(c, 1)).toVar(), half = retroSize.mul(.5), n = mid.xy.div(mid.w).mul(half).toVar(), d = floor(n.add(.5)).sub(n).div(half); clip.xy.addAssign(d.mul(clip.w)); const near = min(D.z.greaterThan(8).select(C.y, float(0)), 1.7).toVar(); vP.assign(cameraWorldMatrix.mul(vec4(p, 1)).xyz); vZ.assign(vec3(G.w, H.x, select(near.greaterThan(.3), clamp(z.sub(near.mul(.36)).div(near.mul(.36)), 0, 1), float(1)).mul(select(H.y.greaterThan(.5), clamp(z.div(view).sub(.42).mul(1.9), .18, 1), float(1)))));
      vU.assign(D.xy.add(vec2(select(G.y.greaterThan(.5), q.x.oneMinus().sub(.5), q.x.add(.5)), float(.5).sub(q.y)).mul(D.zw))); vC.assign(vec4(E.xyz.mul(G.x), E.w.mul(G.x))); vL.assign(vec4(clamp(floor(log2(max(px.div(texel.mul(k)), 1)).add(.5)), 0, 4), q, G.z)); vB.assign(H.z);
      return select(G.x.greaterThan(.001), clip, vec4(0, 0, -9, 1)); })();
    const rgba = Fn(() => { // it crumbles where it meets the floor, in front of the lens, and where it hides the knight from it
      Discard(vZ.x.greaterThan(0).and(vP.y.lessThan(vZ.x.mul(bayer4))).or(vZ.z.mul(beforeKnight(vP, 0)).lessThan(bayer4.mul(.98).add(.01))).or(vB.greaterThan(.5).and(figureHere))); const raw = texture(t.map, vU.div(vec2(...t.size))).level(vL.x).toVar(), tone = texture(t.ramps, vec2(raw.r.div(max(raw.a, .01)), vZ.y.add(.5).div(rows))).level(0).rgb, s = vec4(select(vZ.y.greaterThan(-.5), tone.mul(raw.a), raw.rgb), raw.a).toVar(), f = clamp(float(1).sub(length(vL.yz).mul(2)), 0, 1).toVar();
      // pools and wheels of light: flat steps with dithered seams, always at the size of a screen pixel
      const an = atan(vL.z, vL.y).div(6.28318).add(.5).mul(vL.w).toVar(), odd = floor(an).mod(2), ray = abs(fract(an).sub(.5)).mul(2).lessThan(odd.mul(.22).add(.42)).select(f.sub(odd.mul(.16)).mul(1.15), float(0)), glow = floor(max(select(vL.w.greaterThan(1.5), ray, f.mul(f)), 0).mul(9).add(bayer4)).div(9).toVar();
      return select(vL.w.greaterThan(.5), vec4(vC.xyz.mul(glow), vC.w.mul(glow)), vec4(s.rgb.mul(vC.xyz), s.a.mul(vC.w))); })();
    this.mesh = retroOnly(fxMesh('retro_' + name, this.geo, pxMaterial(name, rgba, { vertex, depthTest: !onTop }), order));
  }

  /** A new picture of `strip` at x y z, `size` metres high. Returns it, so that the caller sets what differs from the defaults. */
  spawn(strip: string, x: number, y: number, z: number, size: number): Sprite {
    const st = this.strip[strip]; if (this.count >= this.cap) { this.dropped++; return this.spare.reset(st); }
    const s = this.live[this.count++].reset(st); s.x = x; s.y = y; s.z = z; s.size = size; return s;
  }
  /** a picture that stays until the end of the game. The owner moves it; alpha 0 hides it */
  hold(strip: string, size: number): Sprite { const s = this.spawn(strip, 0, -90, 0, size); s.keep = true; s.life = Infinity; s.loop = true; return s; }
  clear() { for (let i = 0; i < this.count; i++) if (!this.live[i].keep) this.live[i].dead = true; }

  update(dt: number, real: number, visible: boolean, cam: THREE.Camera) {
    const L = this.live, e = cam.matrixWorldInverse.elements;
    for (let i = 0; i < this.count; i++) {
      const s = L[i]; s.age += s.wall ? real : dt; if (s.dead || s.age >= s.life || s.of !== null && s.of.dark > .5) { const q = L[--this.count]; L[this.count] = s; L[i] = q; i--; continue; }
      if (dt > 0 && s.age > 0) {
        if (s.to) { const dx = s.to.x - s.x, dy = s.to.y - s.y, dz = s.to.z - s.z, l = Math.sqrt(dx * dx + dy * dy + dz * dz) + 1e-4, k = s.pull * dt / l; s.vx += dx * k; s.vy += dy * k; s.vz += dz * k; if (l < .14 + dt * hyp(s.vx, s.vy, s.vz) * .6) { s.dead = true; } }
        if (s.drag) { const k = 1 / (1 + s.drag * dt); s.vx *= k; s.vy *= k; s.vz *= k; } s.vy -= s.grav * dt; s.x += s.vx * dt; s.y += s.vy * dt; s.z += s.vz * dt; s.rot += s.spin * dt;
        if (s.bounce && s.y < .02 && s.vy < 0) { s.y = .02; s.vy *= -s.bounce; s.vx *= .72; s.vz *= .72; if (s.vy < .35) { s.vy = 0; s.bounce = 0; s.grav = 0; s.vx *= .3; s.vz *= .3; if (s.flat) { s.strip = s.flat; s.fps = 5; s.y = .04; s.vx = s.vz = 0; } } }
      }
      if (!visible) continue; let x = s.x, y = s.y, z = s.z; if (s.at) { x += s.at.x; y += s.at.y; z += s.at.z; } s.depth = -(e[2] * x + e[6] * y + e[10] * z + e[14]); s.key = s.layer * 1000 - s.depth;
    }
    if (!visible) return;
    // nearly in order from the last frame, so a plain insertion sort is the fastest there is
    for (let i = 1; i < this.count; i++) { const s = L[i], k = s.key; let j = i - 1; while (j >= 0 && L[j].key > k) { L[j + 1] = L[j]; j--; } L[j + 1] = s; }
    const A = this.arr; let n = 0;
    for (let i = 0; i < this.count; i++) {
      const s = L[i]; if (s.age < 0 || s.depth < .12 || s.alpha <= 0) continue; const st = s.strip, t = s.age / s.life, left = 1 - t; if (left < s.blink && Math.floor(s.age * 24) % 2) continue; const fps = s.fps || st.fps; let f = Math.floor(s.age * fps + s.from); if (s.back) f = st.n - 1 - f; f = s.loop ? ((f % st.n) + st.n) % st.n : f < 0 ? 0 : f >= st.n ? st.n - 1 : f;
      const o = n++ * F, size = s.life === Infinity ? s.size : s.size * (1 + (s.grow - 1) * t); let w = size * st.w / st.h, h = size, x = s.x, y = s.y, z = s.z, ax = s.ax, ay = s.ay, az = s.az;
      if (s.line > 0) { const v = Math.sqrt(s.vx * s.vx + s.vy * s.vy + s.vz * s.vz); if (v > .05) { ax = s.vx / v; ay = s.vy / v; az = s.vz / v; } else ay = 1; w = size; h = size + v * s.line; }
      if (s.at) { x += s.at.x; y += s.at.y; z += s.at.z; } if (s.sway) { const p = s.age * s.swayHz + s.phase; x += Math.sin(p * 6.283) * s.sway; z += Math.cos(p * 5.1) * s.sway; }
      let r = s.r, g = s.g, b = s.b; if (s.ramp) { const c = s.ramp, k = Math.max(0, Math.min(c.n - 1, Math.floor(left * c.n))) * 3; r = c.rgb[k]; g = c.rgb[k + 1]; b = c.rgb[k + 2]; }
      A[o] = x; A[o + 1] = y; A[o + 2] = z; A[o + 3] = s.near; A[o + 4] = ax; A[o + 5] = ay; A[o + 6] = az; A[o + 7] = s.rot; A[o + 8] = w; A[o + 9] = h; A[o + 10] = s.foot; A[o + 11] = s.whole; A[o + 12] = st.at[f * 2]; A[o + 13] = st.at[f * 2 + 1]; A[o + 14] = st.w; A[o + 15] = st.h;
      A[o + 16] = r * s.gain; A[o + 17] = g * s.gain; A[o + 18] = b * s.gain; A[o + 19] = s.cover; A[o + 20] = s.alpha * (s.fade > 0 && left < s.fade ? Math.ceil(left / s.fade * 4) / 4 : 1); A[o + 21] = s.flip ? 1 : 0; A[o + 22] = s.rays || (st === this.pool ? 1 : 0); A[o + 23] = s.soft; A[o + 24] = st.pal; A[o + 25] = s.layer === 0 ? 1 : 0; A[o + 26] = s.under ? 1 : 0;
    }
    if (n === 0) { A[20] = 0; n = 1; } this.geo.instanceCount = n; touch(this.attr, 0, n * F);
  }
}
