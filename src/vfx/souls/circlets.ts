/** Oswald's thrown magic: ornate rings of light. Each is built from about eighty small pieces of real geometry, so it can fly together in his hand, spin like a gyroscope and break apart. */
import * as THREE from 'three/webgpu';
import { mergeGeometries } from 'three/addons/utils/BufferGeometryUtils.js';
import type { GameEvents } from '../../core/events';
import type { Projectile } from '../../core/types';
import { ORDER, soulsOnly, softFade } from '../../render/api';
import { abs, attribute, attributeArray, atan, cameraPosition, clamp, cos, cross, dot, exp, float, Fn, instanceIndex, int, length, mix, normalGeometry, normalize, positionGeometry, positionWorld, pow, select, sin, smoothstep, texture, varying, vec2, vec3, vec4, N } from '../core/tsl';
import { camRight, camUp, fxMaterial } from '../core/blend';
import type { Ctx } from '../core/ctx';
import { Ribbon } from '../core/ribbon';
import type { Stage } from '../core/stage';
import { clamp as clampN, fxMesh, quads, rng, touch } from '../core/util';
import { F, Flares } from './flares';
import { GOLD, goldHeat } from './gold';
import { K, Sparks } from './sparks';

/** unit ring in the xy plane. `part` = centre of the piece + its random number, `kind` = 0 crown, 1 gyroscope ring, 2 heart */
function crown(): THREE.BufferGeometry {
  const out: THREE.BufferGeometry[] = []; let seed = 1; const rnd = () => { const v = Math.sin(seed++ * 127.1) * 43758.5453; return v - Math.floor(v); };
  const put = (g: THREE.BufferGeometry, kind: number) => { const q = g.index ? g.toNonIndexed() : g; q.computeVertexNormals(); q.computeBoundingBox(); const c = q.boundingBox!.getCenter(new THREE.Vector3()), n = q.attributes.position.count, p = new Float32Array(n * 4), k = new Float32Array(n), r = rnd(); for (let i = 0; i < n; i++) { p.set([c.x, c.y, c.z, r], i * 4); k[i] = kind; } q.setAttribute('part', new THREE.BufferAttribute(p, 4)); q.setAttribute('kind', new THREE.BufferAttribute(k, 1)); q.deleteAttribute('uv'); out.push(q); };
  /** a piece of a hoop with a diamond profile: w wide along the radius, h thick */
  const arc = (r: number, w: number, h: number, a0: number, a1: number, steps: number, kind: number, tilt = 0) => {
    const v: number[] = [], prof = [[w, 0], [0, h], [-w, 0], [0, -h]], P = (s: number, k: number) => { const a = a0 + (a1 - a0) * s / steps, q = prof[k & 3], R = r + q[0]; return [Math.cos(a) * R, Math.sin(a) * R, q[1]]; };
    for (let s = 0; s < steps; s++) for (let k = 0; k < 4; k++) v.push(...P(s, k), ...P(s + 1, k), ...P(s + 1, k + 1), ...P(s, k), ...P(s + 1, k + 1), ...P(s, k + 1)); for (const s of [0, steps]) { const [a, b, c, d] = [0, 1, 2, 3].map(k => P(s, k)); if (s) v.push(...a, ...b, ...c, ...a, ...c, ...d); else v.push(...a, ...c, ...b, ...a, ...d, ...c); }
    const g = new THREE.BufferGeometry(); g.setAttribute('position', new THREE.Float32BufferAttribute(v, 3)); if (tilt) g.rotateX(tilt); put(g, kind); };
  const gem = (r: number, a: number, long: number, wide: number, thick: number, kind: number, tilt = 0) => { const g = new THREE.OctahedronGeometry(1, 0); g.scale(long, wide, thick); g.translate(r, 0, 0); g.rotateZ(a); if (tilt) g.rotateX(tilt); put(g, kind); };
  const T = Math.PI * 2; for (let i = 0; i < 16; i++) { const a = i / 16 * T, w = T / 16; arc(.88, .075, .045, a + .025, a + w - .025, 4, 0); gem(i % 2 ? 1.08 : 1.17, a + w / 2, i % 2 ? .10 : .23, i % 2 ? .035 : .055, .03, 0); if (i % 2 === 0) gem(.985, a, .045, .045, .045, 0); }
  for (let i = 0; i < 8; i++) { const a = i / 8 * T; arc(.735, .014, .014, a + .05, a + T / 8 - .05, 5, 0); gem(.76, a, .05, .02, .02, 0); }
  for (let i = 0; i < 12; i++) { const a = i / 12 * T; arc(.60, .034, .028, a + .03, a + T / 12 - .03, 3, 1); if (i % 3 === 0) gem(.60, a, .05, .05, .075, 1); }
  for (let i = 0; i < 6; i++) gem(.10, i / 6 * T, .10, .035, .035, 2); return mergeGeometries(out);
}
/** turns v around a unit axis */
const spin = (v: N, axis: N, a: N): N => { const c = cos(a), s = sin(a); return v.mul(c).add(cross(axis, v).mul(s)).add(axis.mul(dot(axis, v).mul(float(1).sub(c)))); };

const SLOTS = 6, LIFE = .42, BREAK = .85;
interface Slot { id: number; p: Projectile | null; mode: number; pos: THREE.Vector3; vel: THREE.Vector3; axis: THREE.Vector3; age: number; r: number; spin: number; seed: number; made: number }

export class Circlets {
  readonly rings: THREE.Mesh; readonly halos: THREE.Mesh; readonly trails: THREE.Mesh; readonly ribbon = new Ribbon(44, 4, 2, SLOTS * 3); private arr = new Float32Array(SLOTS * 12); private attr: THREE.BufferAttribute; readonly slots: Slot[] = Array.from({ length: SLOTS }, (_, i) => ({ id: -1, p: null, mode: 0, pos: new THREE.Vector3(0, -900, 0), vel: new THREE.Vector3(), axis: new THREE.Vector3(0, 0, 1), age: 0, r: .34, spin: 0, seed: i * .37 % 1, made: 0 }));
  private a = new THREE.Vector3(); private b = new THREE.Vector3(); private c = new THREE.Vector3(); private d = new THREE.Vector3(); private acc = 0; private quiet = 9;
  constructor(private ctx: Ctx, private stage: Stage, private sparks: Sparks, private flares: Flares, noise: THREE.Texture, flow: THREE.Texture) {
    const data: N = attributeArray(this.arr, 'vec4'); this.attr = data.value; this.attr.setUsage(THREE.DynamicDrawUsage); const g0 = crown(), g = new THREE.InstancedBufferGeometry(); for (const k in g0.attributes) g.setAttribute(k, g0.attributes[k]); g.instanceCount = SLOTS; g.boundingSphere = new THREE.Sphere(new THREE.Vector3(), 1e4);
    const get = () => { const o = instanceIndex.mul(3); return [data.element(o).toVar(), data.element(o.add(1)).toVar(), data.element(o.add(2)).toVar()]; }, vR: N = varying(vec4(0), 'vCiR'), vN: N = varying(vec3(0), 'vCiN'), vL: N = varying(vec3(0), 'vCiL');
    const position = Fn(() => {
      const [A, B, C] = get(), part: N = attribute('part', 'vec4').toVar(), kind: N = attribute('kind', 'float').toVar(), mode = A.w, R = C.x, sp = C.y, rnd = part.w, broken = mode.greaterThan(1.5).toVar(), t = B.w.toVar(), tb = select(broken, t, float(0)).toVar(), as = select(broken, float(1), t).toVar();
      const k = smoothstep(rnd.mul(.55), rnd.mul(.55).add(.45), as).toVar(), loc = positionGeometry.sub(part.xyz).toVar(), nn = normalGeometry.toVar(), axis = normalize(vec3(sin(rnd.mul(91)), cos(rnd.mul(57)), sin(rnd.mul(33)).add(.1))).toVar();
      const tumble = float(1).sub(k).mul(rnd.mul(8).add(3)).add(tb.mul(rnd.mul(16).add(5))).toVar(); loc.assign(spin(loc, axis, tumble)); nn.assign(spin(nn, axis, tumble)); loc.mulAssign(k.mul(select(broken, smoothstep(BREAK, BREAK * .35, tb.mul(rnd.mul(.5).add(.75))), float(1))));
      const c = part.xyz.mul(float(1).add(float(1).sub(k).mul(rnd.mul(1.8).add(1.1)))).toVar(); c.assign(spin(c, vec3(0, 0, 1), float(1).sub(k).mul(2.6))); c.z.addAssign(float(1).sub(k).mul(rnd.sub(.5)).mul(2.2)); const p = c.add(loc).toVar();
      // three hoops, three speeds
      const gy = select(kind.greaterThan(1.5), sp.mul(-2.3), select(kind.greaterThan(.5), sp.mul(1.35), float(0))).toVar(), ga = normalize(select(kind.greaterThan(1.5), vec3(.3, 1, .2), vec3(1, .25, 0))); p.assign(spin(p, ga, gy)); nn.assign(spin(nn, ga, gy)); const own = select(kind.lessThan(.5), sp, sp.mul(-.6)); p.assign(spin(p, vec3(0, 0, 1), own)); nn.assign(spin(nn, vec3(0, 0, 1), own));
      const Z = B.xyz, X = normalize(cross(vec3(0, 1, .02), Z).add(vec3(1e-4, 0, 0))).toVar(), Y = cross(Z, X).toVar(), W = (v: N) => X.mul(v.x).add(Y.mul(v.y)).add(Z.mul(v.z)), w = A.xyz.add(W(p).mul(R)).toVar(), out = W(normalize(part.xyz.add(vec3(0, 0, 1e-3)))).toVar();
      w.addAssign(out.mul(tb.mul(rnd.mul(3.4).add(1.6)).mul(exp(tb.mul(-1.6))))); w.addAssign(vec3(sin(rnd.mul(77)), cos(rnd.mul(43)).mul(.6).add(.55), sin(rnd.mul(19))).mul(tb.mul(1.7))); w.y.subAssign(tb.mul(tb).mul(3.6));
      vR.assign(vec4(rnd, k, tb.div(BREAK), kind)); vN.assign(W(nn)); vL.assign(vec3(C.w, positionGeometry.xy)); return select(mode.greaterThan(.5), w, vec3(0, -900, 0));
    })();
    const rgba = Fn(() => {
      const n = normalize(vN).toVar(), v = normalize(cameraPosition.sub(positionWorld)), f = abs(dot(n, v)).toVar(), k = vR.y, tb = vR.z.toVar(), an = atan(vL.z, vL.y), engr = texture(noise, vec2(an.mul(1.9), length(vL.yz).mul(3))).z, shim = texture(noise, vec2(an.mul(.32).add(ctx.time.mul(.7)), vR.x)).x;
      const heat = float(.34).add(pow(float(1).sub(f), 2.2).mul(.36)).add(engr.mul(.17)).add(smoothstep(.6, .92, shim).mul(.42)).add(float(1).sub(k).mul(.35)).add(vR.w.greaterThan(1.5).select(float(.35), float(0))).toVar(); heat.assign(mix(heat, float(1.15), exp(tb.mul(-14)).mul(tb.greaterThan(0).select(float(1), float(0))))); heat.mulAssign(float(1).sub(tb.mul(.75)));
      return vec4(goldHeat(heat).mul(.62).mul(vL.x).mul(smoothstep(0, .25, k)), smoothstep(.2, .9, k).mul(.55).mul(float(1).sub(tb)));
    })();
    this.rings = soulsOnly(fxMesh('circlets', g, fxMaterial('circlets', rgba, position, { react: .5 }), ORDER.glow));
    const vQ: N = varying(vec4(0), 'vChQ'); const hpos = Fn(() => { const [A, B, C] = get(), q = positionGeometry.xy.mul(2).toVar(), s = C.x.mul(3.1); vQ.assign(vec4(q, A.w, B.w)); return select(A.w.greaterThan(.5).and(A.w.lessThan(1.5)), A.xyz.add(camRight.mul(q.x).add(camUp.mul(q.y)).mul(s)), vec3(0, -900, 0)); })();
    const hrgb = Fn(() => { const r = length(vQ.xy).toVar(), a = atan(vQ.y, vQ.x).div(6.2832), n = texture(noise, vec2(a.mul(4), ctx.time.mul(.25).sub(r.mul(.3)))).z, ray = pow(n, 3).mul(1.4), g1 = exp(r.mul(r).mul(-9)).mul(.16), g2 = exp(r.mul(-4.6)).mul(ray).mul(.42), hub = exp(r.mul(r).mul(-150)).mul(1.5); return vec4(vec3(1, .6, .17).mul(g1.add(g2)).add(vec3(1, .82, .5).mul(hub)).mul(smoothstep(1, .5, r)).mul(clamp(vQ.w, 0, 1)).mul(softFade(.25)), 0); })();
    this.halos = soulsOnly(fxMesh('circlet_halo', quads(SLOTS), fxMaterial('circlet_halo', hrgb, hpos, { react: .15 }), ORDER.glow));
    // two threads drawn by opposite points of the spinning crown, and a soft tail
    const vA: N = varying(vec4(0), 'vCtA'), vB: N = varying(float(0), 'vCtB');
    const tpos = Fn(() => { const c = this.ribbon.curve(), y = positionGeometry.y, a = ctx.time.sub(c.t).div(LIFE).toVar(), p = mix(c.a, c.b, y).toVar(), k = clamp(a, 0, 1.3); const f = texture(flow, p.xz.mul(.6).add(ctx.time.mul(.1))).level(2).xy.mul(2).sub(1); p.addAssign(vec3(f.x, f.y.mul(.5).add(.15), f.y).mul(k.mul(k).mul(.22))); vA.assign(vec4(a, y, c.k, c.t)); vB.assign(select(int(instanceIndex).mod(3).equal(2), float(1), float(0))); return p; })();
    const trgb = Fn(() => { const a = vA.x.toVar(), y = abs(vA.y.sub(.5)).mul(2).toVar(), life = clamp(float(1).sub(a), 0, 1).toVar(), n = texture(noise, vec2(vA.w.mul(1.3), vA.y.mul(.3).add(vB.mul(.5)))).toVar(), eat = a.mul(1.05).sub(.15), d = smoothstep(eat, eat.add(.3), n.x.mul(.55).add(n.z.mul(.45))).toVar(), thin = smoothstep(1, .1, y), wide = exp(y.mul(y).mul(-4.5)).mul(smoothstep(1, .8, y)).mul(.34);
      const heat = d.mul(life).mul(mix(thin, wide, vB)).toVar(); return vec4(goldHeat(heat.mul(.95)).mul(mix(float(.8), float(.5), vB)).mul(vA.z).mul(softFade(.1)), 0); })();
    this.trails = soulsOnly(fxMesh('circlet_trail', this.ribbon.geometry, fxMaterial('circlet_trail', trgb, tpos, { react: .6 }), ORDER.trail));
    const e = ctx; e.on('circlet:conjure', p => this.conjure(p)); e.on('circlet:shoot', p => this.shoot(p)); e.on('circlet:burst', p => this.burst(p));
  }
  private find(id: number) { for (const s of this.slots) if (s.id === id && s.mode === 1) return s; return null; }
  private conjure(p: Projectile) {
    let s = this.slots[0]; for (const o of this.slots) if (o.mode === 0) { s = o; break; } else if (o.mode === 2 && (s.mode !== 2 || o.age > s.age)) s = o; const i = this.slots.indexOf(s); s.id = p.id; s.p = p; s.mode = 1; s.age = 0; s.r = p.radius; s.pos.copy(p.pos); s.vel.set(0, 0, 0); s.axis.set(0, .25, 1).normalize(); s.spin = rng.f() * 6; s.made = 0; for (let k = 0; k < 3; k++) this.ribbon.reset(i * 3 + k);
    for (let n = 0; n < 46; n++) { const a = rng.f() * 6.283, q = .45 + rng.f() * .6, k = .6 + rng.f() * .8, h = rng.n() * .4; this.sparks.ps.emit(p.pos.x + Math.cos(a) * q, p.pos.y + h, p.pos.z + Math.sin(a) * q, -Math.sin(a) * 2.6, .2, Math.cos(a) * 2.6, .28 + rng.f() * .22, GOLD.hot[0] * k, GOLD.hot[1] * k, GOLD.hot[2] * k, .0055, K.spark, 0, 1.4, 0, rng.f(), .04, 0, 0, 1, 1 + (i % 3), 30, 3.2, 1); }
  }
  private shoot(p: Projectile) { const s = this.find(p.id); if (!s) { this.conjure(p); return; } s.made = 1;
    // it leaves the hand: a blink of light, and the sparks that held it stay behind
    this.flares.add(F.star, s.pos, 3.3, 2, .66, .09, .34, .62); this.stage.bang(s.pos, 8, .05, 1, .66, .25, 0); const back = this.b.copy(p.vel); if (back.lengthSq() > .01) back.normalize().negate(); else back.set(0, 1, 0);
    this.sparks.sparks(s.pos, back, 34, { speed: 3.4, angle: 1.1, life: .45, size: .005, r: 11, g: 6.6, b: 2, spread: s.r * .7, bounce: .4 }); }
  private burst(p: GameEvents['circlet:burst']) {
    const s = this.find(p.id); if (s) { s.mode = 2; s.age = 0; s.p = null; s.pos.copy(p.pos); } const at = this.a.copy(p.pos), v = this.b.copy(p.vel), sp = v.length(); if (sp > .1) v.multiplyScalar(1 / sp); else v.set(0, 1, 0); const big = p.by === 'player' || p.by === 'boss' ? 1.25 : p.by === 'timeout' ? .6 : 1; const { flares: f, sparks: q } = this;
    f.add(F.star, at, 4.4 * big, 2.75 * big, big, .10, .42 * big, .83 * big); f.add(F.burst, at, .36 * big, .33 * big, .29 * big, .55, 1.0 * big, 2.0 * big); f.add(F.glow, at, 1.28 * big, .72 * big, .2 * big, .26, .36, 1.3 * big); this.stage.bang(at, 16 * big, .055, 1, .66, .24, 0); this.stage.ripple(at, .008 * big, 1.0, .3);
    q.sparks(at, this.c.copy(v).multiplyScalar(-1), Math.round(60 * big), { speed: 7, angle: 1.7, life: .7, size: .006, r: 13, g: 8, b: 2.6, spread: .12, bounce: .5 }); q.embers(at, Math.round(30 * big), { spread: .3, up: .3, out: 2.6, life: 1.5, size: .010, r: GOLD.gold[0], g: GOLD.gold[1], b: GOLD.gold[2] }); q.embers(at, 12, { spread: .3, up: .1, out: 1.8, life: .8, size: .017, r: 6, g: 4.2, b: 1.9, cool: .5 });
  }
  clear() { for (const s of this.slots) { s.mode = 0; s.id = -1; s.p = null; } this.ribbon.reset(); this.quiet = 0; }
  update(dt: number) {
    const loading = this.ctx.world.flow === 'loading', now = this.ctx.t; let any = false, light = 0; const L = this.a.set(0, 0, 0); this.ribbon.begin(now); const chest = this.ctx.world.player?.character.root.position;
    for (let i = 0; i < SLOTS; i++) {
      const s = this.slots[i], o = i * 12, A = this.arr; if (s.mode === 1 && (!s.p || s.p.id !== s.id || !s.p.alive)) { s.mode = 2; s.age = 0; } if (s.mode) { any = true; s.age += dt; }
      if (s.mode === 1 && s.p) {
        const p = s.p, fly = p.phase === 'flying'; s.pos.copy(p.pos); s.vel.copy(p.vel); s.made = Math.min(1, s.made + dt / .42); s.spin += dt * (fly ? 12.5 : 7 + 5 * s.made);
        // in the hand it hangs open towards his victim, in flight it leans into the wind
        const d = this.d; if (fly && p.vel.lengthSq() > .1) d.copy(p.vel).normalize(); else if (chest) d.set(chest.x - s.pos.x, chest.y + 1.2 - s.pos.y, chest.z - s.pos.z).normalize(); else d.set(0, 0, 1); d.x += Math.sin(now * 3.1 + s.seed * 9) * .22; d.y += Math.cos(now * 2.6 + s.seed * 7) * .25; d.normalize(); s.axis.lerp(d, 1 - Math.exp(-dt * 14)).normalize();
        const X = this.b.set(s.axis.z, 0, -s.axis.x), xl = X.length(); if (xl > 1e-3) X.multiplyScalar(1 / xl); else X.set(1, 0, 0); const Y = this.c.crossVectors(s.axis, X), str = fly ? Math.min(1, p.age * 9) : 0; const cs = Math.cos(s.spin), sn = Math.sin(s.spin);
        for (let k = 0; k < 2; k++) { const g = k ? -1 : 1, r0 = s.r * .84 * g, r1 = s.r * 1.02 * g; V1.copy(s.pos).addScaledVector(X, cs * r0).addScaledVector(Y, sn * r0); V2.copy(s.pos).addScaledVector(X, cs * r1).addScaledVector(Y, sn * r1); this.ribbon.set(i * 3 + k, V1, V2, str); } V1.copy(s.pos).addScaledVector(Y, -s.r * .8); V2.copy(s.pos).addScaledVector(Y, s.r * .8); this.ribbon.set(i * 3 + 2, V1, V2, str);
        const e = s.made * (fly ? 1 : .8); light += e; L.addScaledVector(s.pos, e); this.sparks.ps.attractors[1 + (i % 3)].set(s.pos.x, s.pos.y, s.pos.z, s.r * .5);
        this.acc += dt * (fly ? 95 : 34); while (this.acc > 1) { this.acc -= 1; const a = rng.f() * 6.283, c = Math.cos(a), q = Math.sin(a), k = .5 + rng.f() * .8, t = 2.4; this.sparks.ps.emit(s.pos.x + (X.x * c + Y.x * q) * s.r, s.pos.y + (X.y * c + Y.y * q) * s.r, s.pos.z + (X.z * c + Y.z * q) * s.r, (-X.x * q + Y.x * c) * t + p.vel.x * .25, (-X.y * q + Y.y * c) * t + p.vel.y * .25 + .2, (-X.z * q + Y.z * c) * t + p.vel.z * .25, .4 + rng.f() * .7, GOLD.gold[0] * k, GOLD.gold[1] * k, GOLD.gold[2] * k, .005 + rng.f() * .006, rng.f() < .5 ? K.spark : K.ember, .8, 1.6, 1.2, rng.f(), .03, 2, 0, .4); }
      } else for (let k = 0; k < 3; k++) { V1.copy(s.pos); this.ribbon.set(i * 3 + k, V1, V1, 0); }
      if (s.mode === 2 && s.age > BREAK * 1.3) s.mode = 0;
      A[o] = s.pos.x; A[o + 1] = s.pos.y; A[o + 2] = s.pos.z; A[o + 3] = s.mode; A[o + 4] = s.axis.x; A[o + 5] = s.axis.y; A[o + 6] = s.axis.z; A[o + 7] = s.mode === 2 ? s.age : s.made; A[o + 8] = s.r; A[o + 9] = s.spin; A[o + 10] = s.seed; A[o + 11] = clampN(s.age * 8);
    }
    this.quiet = any ? 0 : this.quiet + dt; const on = this.quiet < .6 || loading; this.rings.visible = this.halos.visible = any || loading; this.trails.visible = on; if (on) touch(this.attr, 0, this.arr.length);
    if (light > 0) { this.stage.glow = 5.5 * Math.min(light, 2) * (1 + .12 * Math.sin(now * 23)); this.stage.glowPos.copy(L).multiplyScalar(1 / light); }
  }
}
const V1 = new THREE.Vector3(), V2 = new THREE.Vector3();
