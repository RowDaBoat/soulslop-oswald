/** Warm light that heals, and the end of both fighters. */
import * as THREE from 'three/webgpu';
import { CFG } from '../../core/config';
import { dissolve, ORDER, soulsOnly, softFade } from '../../render/api';
import { abs, attributeArray, cameraPosition, clamp as clampG, cos, cross, exp, float, Fn, fract, instanceIndex, max, mix, normalize, positionGeometry, pow, select, sin, smoothstep, texture, uniform, varying, vec2, vec3, vec4, N } from '../core/tsl';
import { fxMaterial } from '../core/blend';
import type { Ctx } from '../core/ctx';
import type { Rig } from '../core/rig';
import type { Stage } from '../core/stage';
import { clamp, fxMesh, grid, hyp, rng, smooth, touch } from '../core/util';
import { F, Flares } from './flares';
import { GOLD } from './gold';
import type { Smoke } from './smoke';
import { K, Sparks } from './sparks';

const FLOOR = { rot: 0, lift: .05 };
/** the light of a wisp: x runs from its head (0) to the end of its tail (1), y from the middle (0) to the edge (1). A thin warm core in a soft glow: a hard line would look like wire */
const wispLight = (x: N, y: N, tint: N, core: N): N => { const c = exp(y.mul(y).mul(-26)); return mix(tint, core, c).mul(c.mul(3.4).add(exp(y.mul(y).mul(-4.5)).mul(.62))).mul(pow(x.oneMinus(), 2.2)).mul(smoothstep(1, .7, y)).mul(softFade(.04)); };
/** how wide it is along its length, 0..1 */
const wispWidth = (x: N): N => pow(smoothstep(0, .16, x), .5).mul(pow(x.oneMinus(), .7));

/** while the potion works, wisps of warm light rise around the knight, each at its own height and pace */
export class Potion {
  readonly helix: THREE.Mesh; private uC: N = uniform(new THREE.Vector3()); private uTop: N = uniform(new THREE.Vector3()); private uT: N = uniform(9); /** seconds since the potion began to work */ t = 9; private acc = 0;
  constructor(private ctx: Ctx, private rig: Rig, private stage: Stage, private sparks: Sparks, private flares: Flares, noise: THREE.Texture) {
    const vA: N = varying(vec4(0), 'vPoA'); const TURN = 1.5, TAIL = .24;
    const at = (u: N, turn: N, wide: N): N => { const an = u.mul(TURN * 6.2832).add(turn).sub(this.uT.mul(2.6)), r = sin(u.mul(3.1416)).mul(.15).add(.36).add(wide).sub(u.mul(.12)), lean = this.uTop.sub(this.uC).mul(u.mul(1.3)); return vec3(cos(an).mul(r).add(lean.x), u.mul(1.95).add(.06), sin(an).mul(r).add(lean.z)); }; /* round him as he stands, bent back or not */
    const position = Fn(() => {
      const x = positionGeometry.x, y = positionGeometry.y.sub(.5).mul(2), id = float(instanceIndex), h = fract(id.mul(.618)).toVar(), g = fract(id.mul(.755).add(.2)).toVar();
      const way = clampG(clampG(this.uT.sub(h.mul(.55)).div(h.mul(-.2).add(1.05)), 0, 1).mul(1 + TAIL).sub(x.mul(TAIL)), 0, 1).toVar(), u = g.mul(.38).add(way.mul(.60)).toVar(), turn = id.mul(2.4), wide = h.mul(.16);
      const p = at(u, turn, wide).toVar(), w = this.uC.add(p).toVar(), side = normalize(cross(at(u.add(.01), turn, wide).sub(p), cameraPosition.sub(w)).add(vec3(1e-5, 0, 0)));
      vA.assign(vec4(x, y, id, way)); return w.add(side.mul(y.mul(wispWidth(x)).mul(.058))); })();
    const rgba = Fn(() => { const n = texture(noise, vec2(vA.w.mul(1.6).sub(this.uT.mul(.7)), vA.z.mul(.3))); return vec4(wispLight(vA.x, abs(vA.y).toVar(), vec3(1, .45, .11), vec3(1, .70, .32)).mul(n.x.mul(.30).add(.16)).mul(smoothstep(0, .14, vA.w)).mul(smoothstep(1, .55, vA.w)), 0); })();
    this.helix = soulsOnly(fxMesh('potion', grid(24, 2, 9), fxMaterial('potion', rgba, position, { react: .5 }), ORDER.trail));
    ctx.on('player:drink', e => { if (e.phase === 'heal') this.heal(); });
  }
  private tc = new THREE.Vector3();
  /** level direction from the knight to the camera: the light stands on the side we see */
  private toCam() { const c = this.ctx.world.camera.position, p = this.rig.chest; return this.tc.set(c.x - p.x, 0, c.z - p.z).normalize(); }
  private heal() { this.t = 0; this.flares.add(F.glow, this.rig.chest, .62, .35, .12, .55, .5, 1.7); this.flares.add(F.floor, this.rig.feet, .34, .17, .045, 1.0, .5, 1.8, FLOOR); }
  clear() { this.t = 9; }
  update(dt: number) {
    const on = this.t < 1.7, c = this.uC.value as THREE.Vector3; this.helix.visible = on || this.ctx.world.flow === 'loading'; if (!on) { this.uT.value = 9; return; } this.t += dt; this.uT.value = this.t; c.copy(this.rig.feet); (this.uTop.value as THREE.Vector3).copy(this.rig.chest); const k = Math.min(1, this.t * 6) * Math.max(0, 1 - this.t / 1.5); this.stage.glow = Math.max(this.stage.glow, 6 * k); this.stage.glowPos.copy(this.rig.chest).addScaledVector(this.toCam(), .55); this.sparks.ps.attractors[4].set(c.x, 1, c.z, 0);
    this.acc += dt * 120 * (this.t < .95 ? 1 : 0); while (this.acc > 1) { this.acc -= 1; const a = rng.f() * 6.283, r = .32 + rng.f() * .3, q = .5 + rng.f() * .9; this.sparks.ps.emit(c.x + Math.cos(a) * r, .05 + rng.f() * .7, c.z + Math.sin(a) * r, 0, .8 + rng.f() * 1.1, 0, .9 + rng.f() * .9, 3.2 * q, 1.75 * q, .55 * q, .006 + rng.f() * .007, K.ember, .4, .25, -.2, rng.f(), 0, .7, 0, .3, 4, .4, 1.5, 1); }
  }
}

/**
 * What leaves a fallen fighter: wisps of light, a soft head and a short tail that sways. Oswald's rise from the burning body in a wide arc and go into the breast of the one who beat him; the
 * knight's are blue, wind up slowly and are lost in the dark. Each follows a curve that is known from the start, so the strip is laid along it in the vertex shader and nothing has to be remembered.
 */
class Threads {
  static readonly N = 24; readonly mesh: THREE.Mesh; private arr = new Float32Array(Threads.N * 16); private attr: THREE.BufferAttribute; private uTo: N = uniform(new THREE.Vector3()); private uT: N = uniform(-1); private uTint: N = uniform(new THREE.Color()); private uCore: N = uniform(new THREE.Color()); private last = 0;
  constructor(private ctx: Ctx) {
    const data: N = attributeArray(this.arr, 'vec4'); this.attr = data.value; const vA: N = varying(vec4(0), 'vThA');
    const position = Fn(() => {
      const i = instanceIndex.mul(4), a = data.element(i).toVar(), b = data.element(i.add(1)).toVar(), c = data.element(i.add(2)).toVar(), e = data.element(i.add(3)).toVar(), x = positionGeometry.x, y = positionGeometry.y.sub(.5).mul(2), t = clampG(this.uT.sub(a.w).div(max(b.w, .01)), 0, 1).toVar(), to = mix(e.xyz, this.uTo, e.w).toVar(), tail = mix(float(.19), float(.12), e.w); /* a part of its way: a longer one looks like bent wire */
      const head = pow(t, mix(float(.8), float(1.5), e.w)).mul(tail.add(1)).toVar(), u = clampG(head.sub(x.mul(tail)), 0, 1).toVar(), v = u.oneMinus().toVar();
      const sway = vec3(sin(u.mul(17).add(c.w)), sin(u.mul(23).add(c.w.mul(2.3))).mul(.7), cos(u.mul(14).add(c.w.mul(1.7)))).mul(u.mul(v).mul(.34));
      const p = a.xyz.mul(v.mul(v).mul(v)).add(b.xyz.mul(v.mul(v).mul(u).mul(3))).add(c.xyz.mul(v.mul(u).mul(u).mul(3))).add(to.mul(u.mul(u).mul(u))).add(sway).toVar(), run = b.xyz.sub(a.xyz).mul(v.mul(v)).add(c.xyz.sub(b.xyz).mul(v.mul(u).mul(2))).add(to.sub(c.xyz).mul(u.mul(u)));
      const wide = wispWidth(x).mul(.046); vA.assign(vec4(x, y, c.w, mix(v.mul(v), float(.62), e.w).mul(smoothstep(0, .12, u)))); return select(t.greaterThan(0).and(t.lessThan(1)), p.add(normalize(cross(run, cameraPosition.sub(p)).add(vec3(1e-5, 0, 0))).mul(y.mul(wide))), vec3(0, -900, 0)); })();
    const rgba = Fn(() => vec4(wispLight(vA.x, abs(vA.y).toVar(), this.uTint, this.uCore).mul(vA.w).mul(sin(vA.x.mul(21).add(vA.z).sub(this.uT.mul(9))).mul(.25).add(.75)), 0))();
    this.mesh = soulsOnly(fxMesh('threads', grid(24, 2, Threads.N), fxMaterial('threads', rgba, position, { react: .7 }), ORDER.trail));
  }
  private put(i: number, k: number, x: number, y: number, z: number, w: number) { const o = i * 16 + k * 4, s = this.arr; s[o] = x; s[o + 1] = y; s[o + 2] = z; s[o + 3] = w; if (k === 1) this.last = Math.max(this.last, s[o - 1] + w); }
  /** from points on the burning body (`from` gives one) around the knight into his breast */
  toKnight(from: (out: THREE.Vector3) => THREE.Vector3, to: THREE.Vector3) {
    (this.uTint.value as THREE.Color).setRGB(1, .55, .16); (this.uCore.value as THREE.Color).setRGB(1, .82, .50); const v = new THREE.Vector3(); this.last = 0;
    for (let i = 0; i < Threads.N; i++) {
      from(v); const dx = to.x - v.x, dz = to.z - v.z, l = Math.sqrt(dx * dx + dz * dz) + .01, ux = dx / l, uz = dz / l, side = (i % 2 ? 1 : -1) * (.5 + rng.f() * 1.5), on = .2 + rng.f() * 1.2;
      this.put(i, 0, v.x, Math.max(.1, v.y), v.z, .6 + 1.5 * i / Threads.N + rng.f() * .12); this.put(i, 1, v.x - ux * .8 - uz * side, 1.6 + rng.f() * 1.8, v.z - uz * .8 + ux * side, 1 + rng.f() * .5);
      this.put(i, 2, to.x + ux * on - uz * side * 1.1, to.y + .4 + rng.f() * 1.3, to.z + uz * on + ux * side * 1.1, rng.f() * 6.28); this.put(i, 3, 0, 0, 0, 1); }
    touch(this.attr, 0, this.arr.length);
  }
  /** up out of the knight and away */
  toHeaven(at: THREE.Vector3) {
    (this.uTint.value as THREE.Color).setRGB(.12, .40, 1.1); (this.uCore.value as THREE.Color).setRGB(.15, .40, .82); this.last = 0;
    for (let i = 0; i < Threads.N; i++) { const a = rng.f() * 6.283, c = Math.cos(a), s = Math.sin(a), r = .25 + rng.f() * .5, h = 2.4 + rng.f() * 1.8, x = at.x + rng.n() * .35, z = at.z + rng.n() * .35;
      this.put(i, 0, x, Math.max(.12, at.y - .1), z, i * .16 + rng.f() * .15); this.put(i, 1, x + c * r, h * .38, z + s * r, 2.1 + rng.f() * 1.1); this.put(i, 2, x - s * r * 1.3, h * .68, z + c * r * 1.3, rng.f() * 6.28); this.put(i, 3, x - c * r * .6, h, z - s * r * .6, 0); }
    touch(this.attr, 0, this.arr.length);
  }
  /** t = seconds since they were let go. Returns how much of it is just arriving, 0..1 */
  update(t: number, to: THREE.Vector3): number { const on = t > 0 && t < this.last; this.mesh.visible = on || this.ctx.world.flow === 'loading'; this.uT.value = on ? t : -1; if (!on) return 0; (this.uTo.value as THREE.Vector3).copy(to); return smooth(1.4, 2.2, t) * (1 - smooth(this.last - .4, this.last, t)); }
}

const ASH = { spread: .2, size: 1.3, grow: 2, life: 2.6, up: .8, out: .1, r: .10, g: .085, b: .07, alpha: .5, upright: true, curl: .8 }, COLUMN = { aspect: .62, rot: 0 };
/** game seconds after the knight's death until it leaves him: he lies on the floor by then */ const MOURN = 1.5;
const SHAFT = { speed: 15, angle: .22, life: .42, size: .0062, r: 24, g: 15, b: 6, spread: .03, bounce: 0, stretch: .085, grav: 0, drag: 5, cool: .5 };
const SEAM = { speed: 6.5, angle: .5, life: .95, size: .0068, r: 17, g: 10.5, b: 3.9, spread: .05, bounce: .45, stretch: .026, grav: 9 };
/**
 * Oswald's end. With the last blow the light leaves him and he falls dark. When his body strikes the stone it breaks out of every seam of the armour, the fire eats him up where he lies, coals
 * keep his outline on the floor for a while, and the embers rise into the vault. Then there is nothing left to draw of him until the next battle.
 */
export class Ending {
  /** seconds of wall time after the last blow until the light breaks out of him, and how long he burns then. In truth his fall decides: `time` is set to WAIT when his body strikes the floor */
  static readonly WAIT = CFG.ending.victory.burst; static readonly BURN = CFG.ending.victory.burnt - CFG.ending.victory.burst;
  readonly threads: Threads;
  /** seconds since the last blow, -1 while he lives; the same for the knight */ get time() { return this.open ? this.t : Math.min(this.t, Ending.WAIT - .001); } get knightTime() { return this.kt; }
  private t = -1; private kt = -1; private w = 0; private struck = false; private open = false; private picks: { m: THREE.SkinnedMesh; i: number }[] = []; private tongues: { pick: number; from: number; to: number; h: number }[] = []; private v = new THREE.Vector3(); private mid = new THREE.Vector3(); private axis = new THREE.Vector3(); private acc = 0; private kacc = 0; private puff = 0;
  constructor(private ctx: Ctx, private rig: Rig, private stage: Stage, private sparks: Sparks, private wisp: Smoke, private flares: Flares) {
    this.threads = new Threads(ctx); ctx.on('boss:death', () => { this.t = 0; this.struck = this.open = false; }); ctx.on('thud', e => { if (e.who === 'boss' && e.kind === 'thud' && this.t >= 0) this.struck = true; }); ctx.on('player:death', () => { this.kt = 0; });
  }
  /** remembers vertices spread evenly over his surface (by area), so that burning costs a handful of skinned points per frame */
  bind() {
    const root = this.ctx.world.boss?.character?.root; if (!root) return; this.picks = []; const all: { m: THREE.SkinnedMesh; n: number }[] = []; let sum = 0; root.updateMatrixWorld(true); root.traverse(o => { const m = o as THREE.SkinnedMesh; if (m.isMesh && m.geometry?.attributes.position) { const n = m.geometry.attributes.position.count; m.geometry.computeBoundingBox(); const s = m.geometry.boundingBox!.getSize(new THREE.Vector3()), w = Math.sqrt(n) * (s.x * s.y + s.y * s.z + s.z * s.x + .002); all.push({ m, n: w }); sum += w; } });
    for (const a of all) { const k = Math.max(3, Math.round(900 * a.n / Math.max(sum, 1e-6))), c = a.m.geometry.attributes.position.count; for (let i = 0; i < k; i++) this.picks.push({ m: a.m, i: rng.int(c) }); }
  }
  private posed(k: number, out: THREE.Vector3): THREE.Vector3 { const p = this.picks[k]; p.m.getVertexPosition(p.i, out); return out.applyMatrix4(p.m.matrixWorld); }
  /** a random point on his armour, posed */
  surface(out: THREE.Vector3): THREE.Vector3 { if (!this.picks.length) this.bind(); return this.picks.length ? this.posed(rng.int(this.picks.length), out) : out.copy(this.rig.bossChest); }
  /** nothing of him is drawn any more, in the picture and in three shadow maps, once he has burnt away */
  private show(on: boolean) { const r = this.ctx.world.boss?.character?.root; if (r) r.visible = on; }
  clear() { this.t = this.kt = -1; dissolve.oswald.value = 0; dissolve.knight.value = 0; this.show(true); for (const f of this.ctx.pyre) f.h = 0; }

  update(dt: number) {
    const real = this.ctx.world.paused ? 0 : this.ctx.w - this.w; this.w = this.ctx.w; if (this.kt >= 0) this.mourn(dt); if (this.t >= 0) this.t += real; const got = this.threads.update(this.kt >= 0 ? this.kt - MOURN : this.t >= 0 && this.open ? this.t - Ending.WAIT : -1, this.rig.chest); if (got > 0 && this.kt < 0) { this.stage.glow = Math.max(this.stage.glow, 6 * got); const e = this.ctx.world.camera.matrixWorld.elements; this.stage.glowPos.copy(this.rig.chest); this.stage.glowPos.x += e[0] * .75 - e[8] * .25; this.stage.glowPos.y += .35; this.stage.glowPos.z += e[2] * .75 - e[10] * .25; /* beside him: it shines on his edges */ } if (this.t < 0 || dissolve.oswald.value >= 1) return;
    if (!this.open) { if (!this.struck && this.t < Ending.WAIT + .4) return; this.burst(); }
    const d = clamp((this.t - Ending.WAIT) / Ending.BURN), c = this.mid; dissolve.oswald.value = d < 1 ? .20 * smooth(0, .06, d) + .34 * d + .46 * smooth(.74, 1, d) : 1; /* he keeps his shape while he burns, what is only a net of glowing threads goes quickly */ if (d >= 1) { this.show(false); for (const f of this.ctx.pyre) f.h = 0; return; }
    const fire = smooth(0, .05, d) * (1 - smooth(.70, 1, d)), T = this.ctx.w; this.stage.glow = Math.max(this.stage.glow, 26 * fire * (1 + .16 * Math.sin(T * 17) + .1 * Math.sin(T * 29)) + 150 * Math.exp((Ending.WAIT - this.t) * 5) /* the air around him takes the light of the burst and lets it go slowly */); this.stage.glowPos.set(c.x, .85, c.z);
    for (let i = 0; i < this.tongues.length; i++) { const q = this.tongues[i], f = this.ctx.pyre[i]; f.h = q.h * smooth(q.from, q.from + .10, d) * (1 - smooth(q.to - .26, q.to, d)); if (f.h > 0) { this.posed(q.pick, f.p); f.p.y = Math.max(.02, f.p.y - .06); } }
    this.acc += real * (180 + 760 * fire); let n = Math.min(64, Math.floor(this.acc)); this.acc -= Math.floor(this.acc); while (n-- > 0) this.ember(this.surface(this.v), c);
    this.puff += real * 6 * fire; if (this.puff > 1) { this.puff -= 1; this.wisp.puff(this.surface(this.v), 1, ASH); }
  }
  /** what comes off him: most of it rises, some flakes of ash tumble, and what lay on the stone stays there as a coal */
  private ember(v: THREE.Vector3, c: THREE.Vector3) {
    const q = rng.f(), k = .7 + .8 * rng.f(), ps = this.sparks.ps, y = Math.max(.02, v.y);
    if (q < .16) ps.emit(v.x, .02, v.z, 0, 0, 0, 2.2 + rng.f() * 3.4, GOLD.hot[0] * k, GOLD.hot[1] * .8 * k, GOLD.hot[2] * .6 * k, .006 + rng.f() * .008, K.ember, .9, 2, 0, rng.f(), 0, 0, 0, .5);
    else if (q < .28) ps.emit(v.x, y, v.z, (v.x - c.x) * .3 + rng.n() * .3, .5 + rng.f() * 1.1, (v.z - c.z) * .3 + rng.n() * .3, 1.8 + rng.f() * 2.2, 5.5, 2.0, .3, .004 + rng.f() * rng.f() * .009, K.flake, .75, .7, -.4, rng.f(), 0, 2.6, 0, .45);
    else { const fast = rng.f(), s = rng.f(), big = s * s * s * s; ps.emit(v.x, y, v.z, (v.x - c.x) * .1 + rng.n() * .25, .6 + 2.4 * fast * fast, (v.z - c.z) * .1 + rng.n() * .25, 2.2 + rng.f() * 2.4 + big * 2, GOLD.hot[0] * 1.9 * k, GOLD.hot[1] * 1.8 * k, GOLD.hot[2] * 1.7 * k, .0035 + big * .016, K.ember, .75, .5, -.9 - .5 * fast, rng.f(), 0, 3.6, 0, .4); }
  }
  /** his body has struck the floor: all the light that was in him comes out at once */
  private burst() {
    this.t = Ending.WAIT; this.open = true; this.acc = this.puff = 0; if (!this.picks.length) this.bind(); const { flares: f, sparks: s, stage, mid: c, v } = this, o = this.ctx.world.boss?.character; c.copy(this.rig.bossChest); if (o) c.lerp(o.worldPos('pelvis', v), .5);
    this.lay(); this.threads.toKnight(this.near, this.rig.chest); const h = v, me = this.rig.chest, away = 1.1 / (hyp(c.x - me.x, c.z - me.z) + .2); h.set(c.x + (c.x - me.x) * away, .55, c.z + (c.z - me.z) * away); stage.bang(h, 560, .12, 1, .56, .19, 1.2); /* the light of it stands on the far side of him: the knight gets a burning edge, and his cape is not burnt out */ h.set(c.x, .55, c.z); stage.ripple(h, .016, 1.3, .7);
    f.add(F.glow, h, 2.3, 1.3, .44, .5, 2.4, 7.5); f.add(F.burst, h, 1.15, 1.0, .80, .95, 3.0, 7.0); f.add(F.burst, h.setY(1.1), .55, .48, .40, 1.25, 2.0, 5.6); f.add(F.floor, h.setY(0), 1.5, .80, .20, 1.4, 2.4, 9, FLOOR); f.add(F.geyser, h, .9, .84, .72, 1.5, 2.4, 5.4, COLUMN);
    // it shoots out of the joints of the armour, away from him
    for (let i = 0; i < 60; i++) { const p = this.surface(this.v); if (p.y < .1) p.y = .1; const a = this.axis.set(p.x - c.x + rng.n() * .4, .4 + rng.f() * 1.3, p.z - c.z + rng.n() * .4).normalize(); s.sparks(p, a, 3, SEAM); s.sparks(p, a, 2, SHAFT); }
    s.embers(h.set(c.x, .4, c.z), 170, { spread: 1.1, up: 3.0, out: 1.6, life: 4.6, size: .010, r: GOLD.hot[0], g: GOLD.hot[1], b: GOLD.hot[2], curl: 1.6 }); s.embers(h, 150, { spread: .8, up: 7.5, out: 1.1, life: 3.4, size: .008, r: GOLD.white[0], g: GOLD.white[1], b: GOLD.white[2], curl: 1.1 });
  }
  private near = (out: THREE.Vector3) => this.surface(out).lerp(this.mid, .3);
  /** chooses where the flames stand: spread over the whole body, on top of it rather than under it */
  private lay() {
    const T = this.tongues, P = this.ctx.pyre, v = this.v; T.length = 0; if (!this.picks.length) return;
    for (let i = 0; i < P.length; i++) { let best = 0, score = -1; for (let j = 0; j < 14; j++) { const k = rng.int(this.picks.length); this.posed(k, v); let near = 1.2; for (let m = 0; m < i; m++) near = Math.min(near, Math.hypot(P[m].p.x - v.x, P[m].p.z - v.z)); const q = near + Math.min(v.y, .7) * .5; if (q > score) { score = q; best = k; } }
      this.posed(best, P[i].p); const from = i < 12 ? -.08 : rng.f() * .3; T.push({ pick: best, from, to: .58 + rng.f() * .40, h: .42 + .75 * rng.f() }); }
  }

  /** the knight's end is quiet: the light of his sword goes out, and what was in him leaves as fine blue dust and a few threads */
  private mourn(dt: number) {
    const was = this.kt; this.kt += dt; if (was < MOURN && this.kt >= MOURN) this.threads.toHeaven(this.rig.chest); if (this.kt < MOURN || this.kt > MOURN + 3.6) return; this.kacc += dt * 80;
    while (this.kacc > 1) { this.kacc -= 1; const c = this.rig.chest, a = rng.f() * 6.283, r = .55 * Math.sqrt(rng.f()), q = .3 + rng.f() * .6, s = rng.f(); this.sparks.ps.emit(c.x + Math.cos(a) * r, Math.max(.08, c.y - .2 + rng.n() * .2), c.z + Math.sin(a) * r, 0, .3 + rng.f() * .7, 0, 1.9 + rng.f() * 2.2, 2.4 * q, 5.4 * q, 10.5 * q, .0042 + s * s * s * .011, K.ember, 0, .5, -.18, rng.f(), 0, 1.3, 0, .3); }
  }
}
