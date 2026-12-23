/** The parts of the retro look that are shapes and not sprites: stepped weapon trails, decals and rings on a grid of floor pixels, mist, the fog in the doorway.
 *  They read the lists of the souls set (ribbons, impacts, scar, wave), so both looks always show the same moment. Everything snaps: time in steps, place in texels, colour on a ramp. */
import * as THREE from 'three/webgpu';
import { bayer4, ORDER, retroOnly, sceneViewZ, sceneWorldPosition } from '../../render/api';
import { rig as lamps } from '../../render/rig';
import { abs, atan, attributeArray, cameraPosition, clamp, cos, cross, Discard, dot, exp, float, floor, Fn, fract, instanceIndex, length, max, mix, normalize, positionGeometry, positionView, select, sin, smoothstep, sqrt, texture, uniform, varying, vec2, vec3, vec4, N } from '../core/tsl';
import { insideRoom } from '../core/sides';
import { camRight } from '../core/blend';
import type { Ctx } from '../core/ctx';
import type { RetroTextures } from '../core/assets';
import type { Ribbon } from '../core/ribbon';
import { fxMesh, grid, touch } from '../core/util';
import { boxes, Impacts, onFloor, Scar, Shockwave } from '../souls/ground';
import type { FogGate, Mist } from '../souls/air';
import { pxMaterial } from './sprites';

/** a colour of a ramp; `i` = 0 darkest .. n-1 brightest */
export const rampAt = (t: RetroTextures, name: string, i: N): N => { const r = t.ramp[name]; return texture(t.ramps, vec2(clamp(floor(i), 0, r.n - 1).add(.5).div(8), (r.row + .5) / Object.keys(t.ramp).length)).level(0).rgb; };
/** 0..1 to a step of the ramp with a dithered seam */
const stepOf = (v: N, n: number, seam = .7): N => floor(clamp(v, 0, .999).mul(n).add(bayer4.sub(.5).mul(seam)));
/** soft clouds. The caller hands in whole texels, so that the shape has steps and the shading none */
const cloud = (t: RetroTextures, p: N): N => texture(t.cloud, p.add(.5).div(64)).level(0);

/* ------------------------------------------------------------------ trails */
interface TrailLook {
  /** an arc ends after so many seconds, and after so many metres: a fast blow would draw a plank through the whole picture otherwise */ life: number; long: number; ramp: string;
  /** where the band begins between hilt and tip */ from: number;
  /** > 0: not a blade but something round of this radius, metres. Its wake is a comet that turns its full width to the lens: a flat band would be seen from its edge in every overhead blow */ round?: number; /** how much it frays into strokes of a brush */ torn: number; cover: number; gain: number;
  /** the outer line of light: where it begins, and for which part of the arc it is there */ edge: number; hot: number;
}
/** What the trails follow: the weapon as it is drawn, in held poses. Time and way of that pose, and how much older than it is all of it shall be */
export class TrailClock {
  readonly time: N = uniform(0); readonly way: N = uniform(0); readonly hurry: N = uniform(0);
  /** the tip in the last picture, its speed (falls slowly after the weapon was braked), and whether it is braked */ private readonly tip = new THREE.Vector3(); private rush = 0; private still = true;
  /** @param haste how many times faster the wake grows old when it runs into the weapon */ constructor(private readonly haste: number) {}
  set(time: number, way: number): void { if (time !== this.time.value) { this.time.value = time; this.way.value = way; } }
  /** Where the weapon is braked its wake runs on into it, by the wall clock: it would hang beside it like a cord or a slab. In the hit-stop of a blow that goes on it stays, that is the picture of the blow */
  follow(tip: THREE.Vector3, swings: boolean, dt: number, real: number): void {
    if (dt > 0) { const v = tip.distanceTo(this.tip) / dt; this.tip.copy(tip); this.rush = Math.max(v, this.rush * Math.exp(-dt * 5)); this.still = !swings || v < this.rush * .3; }
    this.hurry.value = this.still ? Math.min(2, this.hurry.value + real * this.haste) : 0;
  }
  /** something has stopped the weapon: faster than any stroke, so from this picture on it counts as braked, even if the fight stands still now */
  stop(): void { this.rush = 300; }
}
/** A crescent of a few flat colours, or a comet: as wide as the weapon at the steel, from there it runs out to a point. Thin as well where the stroke began. */
export function trail(t: RetroTextures, name: string, ribbon: Ribbon, clock: TrailClock, o: TrailLook): THREE.Mesh {
  const vA: N = varying(vec4(0), 'vRt' + name), n = t.ramp[o.ramp].n;
  const position = Fn(() => {
    const c = ribbon.curve(), v = positionGeometry.y; vA.assign(vec4(c.t, v, c.k, c.way)); if (!o.round) return mix(c.a, c.b, v);
    const p = c.a.add(c.b).mul(.5).toVar(), side = normalize(cross(c.run, cameraPosition.sub(p)).add(camRight.mul(1e-4))).toVar(), along = dot(c.b.sub(c.a), side).mul(.5).toVar();
    return p.add(side.mul(v.sub(.5).mul(2)).mul(sqrt(along.mul(along).add(o.round * o.round)))); })();
  const rgba = Fn(() => {
    const old = clock.time.sub(vA.x).add(clock.hurry).div(o.life), a = clamp(max(old, clock.way.sub(vA.w).div(o.long)), 0, 1.2).toVar(), v = vA.y.toVar(), k = vA.z.toVar(), lens = positionView.z.negate();
    Discard(a.greaterThan(1).or(k.lessThan(.06)).or(vA.x.greaterThan(clock.time.add(.002))).or(smoothstep(1.3, 2.7, lens).lessThan(bayer4))); // it ends at the steel that is drawn, and it is no curtain in front of the lens
    const wide = float(1).sub(a).pow(.72).mul(smoothstep(.06, .6, k)).toVar(), inner = float(1).sub(wide.mul(1 - o.from)).toVar();
    // 0 at the edge that frays, 1 at the edge of the blade or in the middle of the comet
    const y = (o.round ? float(1).sub(abs(v.sub(.5)).mul(2).div(max(wide, .02))) : v.sub(inner).div(max(float(1).sub(inner), .02))).toVar(); Discard(y.lessThan(0));
    // strokes of a brush run along the arc
    const lane = cloud(t, vec2(floor(vA.w.mul(5)).mul(.8), floor(v.mul(13)).mul(7.3))).toVar(); Discard(lane.x.lessThan(a.sub(.18).mul(1.2).mul(o.torn)));
    const L = float(.62).sub(a.mul(.66)).add(y.mul(.24)).add(v.greaterThan(o.edge).and(a.lessThan(o.hot)).select(float(.36), float(0))).add(lane.y.sub(.5).mul(o.torn * .36)).toVar();
    return vec4(rampAt(t, o.ramp, stepOf(L, n, .45)).mul(o.gain), float(o.cover).mul(mix(.55, 1, clamp(L, 0, 1)))); })();
  return retroOnly(fxMesh('retro_' + name, ribbon.geometry, pxMaterial(name, rgba, { position }), ORDER.trail));
}
/** The wake of the flying circlets: two rows of short speed lines on either side, nothing in the middle */
export function wake(t: RetroTextures, name: string, ribbon: Ribbon, now: N, life: number, ramp: string): THREE.Mesh {
  const vA: N = varying(vec4(0), 'vRt' + name), n = t.ramp[ramp].n, facet = 1 / 45;
  const position = Fn(() => { const c = ribbon.curve(), v = positionGeometry.y; vA.assign(vec4(c.t, v, c.k, 0)); return mix(c.a, c.b, v); })();
  const rgba = Fn(() => {
    const tq = floor(vA.x.div(facet)).add(.5).mul(facet).toVar(), a = clamp(now.sub(tq).div(life), 0, 1.2).toVar(), v = vA.y.toVar(), y = float(1).sub(abs(v.sub(.5)).mul(2)).toVar();
    Discard(a.greaterThan(1).or(vA.z.lessThan(.06)).or(a.lessThan(.08)).or(y.lessThan(a.mul(.75))).or(cloud(t, vec2(floor(tq.mul(26)), floor(v.mul(15)).mul(5))).y.lessThan(a.mul(.45).add(.42))));
    const L = float(.78).sub(a.mul(.80)).add(y.sub(.5).mul(.34)).toVar(); Discard(float(1).sub(a).mul(2.4).lessThan(bayer4)); return vec4(rampAt(t, ramp, stepOf(L, n)), mix(.3, .5, clamp(L, 0, 1))); })();
  return retroOnly(fxMesh('retro_' + name, ribbon.geometry, pxMaterial(name, rgba, { position }), ORDER.trail));
}

/* ------------------------------------------------------------------ the floor */
const PULSES = 5; // slot 0 is the real shockwave, the others are rings without damage
export class RetroFloor {
  readonly impacts: THREE.Mesh; readonly scar: THREE.Mesh; readonly wave: THREE.Mesh; private arr = new Float32Array(PULSES * 8); private attr: THREE.BufferAttribute; private pulses = Array.from({ length: PULSES }, () => ({ age: 9, life: 0, speed: 0, r0: 0, x: 0, z: 0, k: 0 })); private next = 1;
  constructor(private ctx: Ctx, t: RetroTextures, impacts: Impacts, scar: Scar, private shock: Shockwave) {
    /* cracks and runes: the brightness in the sheet says how long a texel stays hot, the ramp runs through it like a colour cycle */
    { const vA: N = varying(vec4(0), 'vRfA'), vB: N = varying(vec4(0), 'vRfB'), LIFE = Impacts.LIFE, cellOf = (k: string) => { const s = t.strip[k].at; return vec2(s[0], s[1]); };
      const position = Fn(() => { const a = impacts.data.element(instanceIndex.mul(2)).toVar(), b = impacts.data.element(instanceIndex.mul(2).add(1)).toVar(), q = positionGeometry, age = ctx.time.sub(a.w); vA.assign(vec4(a.xyz, age)); vB.assign(b); return select(age.lessThan(LIFE).and(age.greaterThanEqual(0)), vec3(a.x.add(q.x.mul(a.z)), q.y.mul(.7), a.y.add(q.z.mul(a.z))), vec3(0, -900, 0)); })();
      const rgba = Fn(() => { const p = sceneWorldPosition.toVar(), age = vA.w.toVar(), l = p.xz.sub(vA.xy).div(vA.z).toVar(), power = vB.y; const cs = cos(vB.x), sn = sin(vB.x), q = vec2(l.x.mul(cs).sub(l.y.mul(sn)), l.x.mul(sn).add(l.y.mul(cs))).mul(.5).add(.5).toVar(); Discard(q.x.lessThan(0).or(q.x.greaterThan(1)).or(q.y.lessThan(0)).or(q.y.greaterThan(1)).or(onFloor(p.y).lessThan(.5)));
        const tx = floor(q.mul(128)).add(.5).toVar(), at = (cell: N): N => texture(t.map, cell.add(tx).div(vec2(...t.size))).level(0), crack = at(select(vB.z.greaterThan(.5), cellOf('crack2'), cellOf('crack'))).toVar(), rune = at(cellOf('runes')).toVar(), r = length(tx.div(64).sub(1)).toVar(), wave = sin(age.mul(10).sub(r.mul(9))).mul(.5).add(.5).toVar();
        // cracks run outwards, glow, cool step by step and stay as dark lines
        const open = crack.w.greaterThan(.5).and(r.lessThan(age.mul(9))).toVar(), hold = crack.x.mul(1.35).add(.30).mul(power.mul(.35).add(.65)), hot = float(1).sub(age.div(hold)).toVar(), i = stepOf(hot.mul(.66).add(exp(age.mul(-12)).mul(.4)).add(wave.mul(.14).mul(hot)), 6, .5), dark = rampAt(t, 'scar', float(0)), glow = rampAt(t, 'aureate', i), fade = clamp(float(LIFE).sub(age).div(3), 0, 1), lit = hot.greaterThan(.10);
        const cr = select(lit, vec4(glow, 1), vec4(dark.mul(.8), .85)).mul(open.and(fade.greaterThan(bayer4)).select(float(1), float(0))).toVar();
        // the circle draws itself like the hand of a clock, twice as fast from both sides
        const an = abs(fract(atan(tx.y.sub(64), tx.x.sub(64)).div(6.28318).add(.25)).sub(.5)).mul(2).toVar(), drawn = an.lessThan(age.div(.34)), out = clamp(float(1.15).sub(age).div(.55), 0, 1), born = age.sub(an.mul(.34)).toVar(), heat = float(.62).add(exp(born.mul(-16)).mul(.6)).add(wave.mul(.10)).sub(age.mul(.42)), rs = rune.w.greaterThan(.5).and(drawn).and(out.greaterThan(bayer4)).and(vB.w.greaterThan(.5)), ru = vec4(rampAt(t, 'aureate', stepOf(heat.mul(rune.x.mul(.25).add(.75)), 6, .4)), 1);
        return select(rs, ru, cr); })();
      this.impacts = retroOnly(fxMesh('retro_impacts', boxes(Impacts.COUNT), pxMaterial('impacts', rgba, { position, side: THREE.BackSide, depthTest: false }), ORDER.decal)); }

    /* the furrow */
    { const vA: N = varying(vec4(0), 'vRsA'), vB: N = varying(vec4(0), 'vRsB'), H = .34, LIFE = Scar.LIFE, G = .045;
      const position = Fn(() => { const a = scar.data.element(instanceIndex.mul(2)).toVar(), b = scar.data.element(instanceIndex.mul(2).add(1)).toVar(), q = positionGeometry, d = b.xy.sub(a.xy).toVar(), L = max(length(d), 1e-3).toVar(), u = d.div(L).toVar(), xz = a.xy.add(b.xy).mul(.5).add(u.mul(q.x.mul(L.mul(.5).add(.12)))).add(vec2(u.y.negate(), u.x).mul(q.z.mul(H))); vA.assign(a); vB.assign(b); return select(ctx.time.sub(b.w).lessThan(LIFE).and(ctx.time.greaterThanEqual(a.w)), vec3(xz.x, q.y.mul(.6), xz.y), vec3(0, -900, 0)); })();
      const rgba = Fn(() => { const w = sceneWorldPosition.toVar(), p = floor(w.xz.div(G)).add(.5).mul(G).toVar(), d = vB.xy.sub(vA.xy).toVar(), L = max(length(d), 1e-3).toVar(), u = d.div(L).toVar(), e = p.sub(vA.xy).toVar(), s = dot(e, u).toVar(); Discard(s.lessThan(0).or(s.greaterThan(L)).or(onFloor(w.y).lessThan(.5)));
        const c = cloud(t, p.div(G)).toVar(), off = abs(e.x.mul(u.y.negate()).add(e.y.mul(u.x)).add(c.x.sub(.5).mul(.12))).toVar(), wide = c.y.mul(.07).add(.035).toVar(); Discard(off.greaterThan(wide)); const age = ctx.time.sub(mix(vA.w, vB.w, s.div(L))).toVar(), core = float(1).sub(off.div(wide)), hot = float(1.12).sub(age.div(c.y.mul(.9).add(.7))).toVar(), i = stepOf(hot.mul(.8).add(core.mul(.28)), 6, .6), out = clamp(float(LIFE).sub(age).div(1.8), 0, 1); Discard(out.lessThan(bayer4));
        return select(hot.greaterThan(.12), vec4(rampAt(t, 'aureate', i), 1), vec4(rampAt(t, 'scar', float(0)).mul(.8), .8)); })();
      this.scar = retroOnly(fxMesh('retro_scar', boxes(Scar.COUNT), pxMaterial('scar', rgba, { position, side: THREE.BackSide, depthTest: false }), ORDER.decal)); }

    /* rings of force: bands of flat colour on a grid of floor pixels. The bright edge is the edge that hurts */
    { const data: N = attributeArray(this.arr, 'vec4'); this.attr = data.value; this.attr.setUsage(THREE.DynamicDrawUsage); const vA: N = varying(vec4(0), 'vRwA'), vB: N = varying(vec4(0), 'vRwB'), G = .075;
      const position = Fn(() => { const a = data.element(instanceIndex.mul(2)).toVar(), b = data.element(instanceIndex.mul(2).add(1)).toVar(), q = positionGeometry; vA.assign(a); vB.assign(b); return select(a.w.greaterThan(.001), vec3(a.x.add(q.x.mul(a.z.add(.2))), q.y.mul(.7), a.y.add(q.z.mul(a.z.add(.2)))), vec3(0, -900, 0)); })();
      const rgba = Fn(() => { const w = sceneWorldPosition.toVar(), p = floor(w.xz.div(G)).add(.5).mul(G).toVar(), e = p.sub(vA.xy).toVar(), r = length(e).toVar(), back = vA.z.sub(r).toVar(), wide = vB.x.toVar(); Discard(back.lessThan(0).or(back.greaterThan(wide.mul(1.45))).or(onFloor(w.y).lessThan(.5)));
        const a = atan(e.y, e.x).div(6.28318).toVar(), c = cloud(t, vec2(a.mul(64 * 3), back.mul(9).sub(floor(ctx.time.mul(14)).mul(2)))).toVar(), x = back.div(wide).toVar(), v = float(1).sub(x).add(c.x.sub(.5).mul(.55).mul(smoothstep(.08, .4, x))).toVar(); Discard(v.lessThan(0)); const i = select(back.lessThan(G * 2), vB.y, stepOf(v.mul(.98), 6, .8).min(vB.y)); Discard(vA.w.lessThan(bayer4)); return vec4(rampAt(t, 'gold', i).mul(select(i.greaterThan(4.5), float(1.3), float(1))), mix(.55, .95, clamp(v, 0, 1))); })();
      this.wave = retroOnly(fxMesh('retro_wave', boxes(PULSES), pxMaterial('wave', rgba, { position, side: THREE.BackSide, depthTest: false }), ORDER.decal + 1)); }
  }
  /** a ring without damage: a smaller blow, a landing */
  pulse(x: number, z: number, r0: number, speed: number, life: number, k = 1) { const p = this.pulses[this.next]; this.next = this.next % (PULSES - 1) + 1; p.age = 0; p.life = life; p.speed = speed; p.r0 = r0; p.x = x; p.z = z; p.k = k; }
  clear() { for (const p of this.pulses) p.age = 9; }
  update(dt: number, impacts: boolean, scar: boolean) {
    this.impacts.visible = impacts; this.scar.visible = scar; const c = this.shock.uC.value as THREE.Vector4, k = this.shock.uK.value as number, A = this.arr; A[0] = c.x; A[1] = c.y; A[2] = c.z; A[3] = Math.min(1, k * 1.6); A[4] = 1.15; A[5] = 5; let any = k > .001;
    for (let i = 1; i < PULSES; i++) { const p = this.pulses[i], o = i * 8, t = p.life ? p.age / p.life : 1; p.age += dt; if (t >= 1) { A[o + 3] = 0; continue; } any = true; A[o] = p.x; A[o + 1] = p.z; A[o + 2] = p.r0 + p.speed * p.life * (1 - (1 - t) * (1 - t)) * .5; A[o + 3] = p.k * Math.min(1, (1 - t) * 1.8); A[o + 4] = .30; A[o + 5] = 4; } this.wave.visible = any || this.ctx.world.flow === 'loading'; touch(this.attr, 0, A.length);
  }
}

/* ------------------------------------------------------------------ mist: three storeys of clouds in a few flat tones. They slide over each other a texel at a time, which gives them depth */
export function retroMist(ctx: Ctx, t: RetroTextures, mist: Mist): THREE.Mesh {
  const LAYERS = 3, G = .075, wp: N = varying(vec4(0), 'vRmP'), position = Fn(() => { const j = float(instanceIndex), p = vec3(positionGeometry.x.sub(.5).mul(23), j.mul(.19).add(.10), positionGeometry.y.sub(.5).mul(27)); wp.assign(vec4(p, j)); return p; })();
  const rgba = Fn(() => { const p = floor(wp.xz.div(G)).toVar(), s = ctx.time, j = wp.w.toVar(), move = (x: number, y: number): N => floor(vec2(s.mul(x), s.mul(y)).mul(j.mul(.45).add(.7))), a = cloud(t, p.add(move(3.1, 1.3)).mul(.42).add(j.mul(23))).x, b = cloud(t, p.sub(move(1.7, -1.5)).mul(vec2(.8, 1)).add(j.mul(11))).y, c = cloud(t, p.add(move(1.2, .5)).mul(.13).add(7)).x, u = mist.uHole, q = length(wp.xz.sub(u.xy)), gone = float(1).sub(u.w.mul(smoothstep(u.z.add(.3), u.z.mul(.6), q)));
    const beam = lamps.cookie(vec3(p.x.add(.5).mul(G), wp.y, p.y.add(.5).mul(G))).toVar(), behind = positionView.z.sub(sceneViewZ).toVar(), d = length(wp.xyz.sub(cameraPosition)).toVar(), v = a.mul(.40).add(b.mul(.20)).add(c.mul(.50)).mul(gone).sub(j.mul(.045).add(.43)).div(.38).toVar(); v.mulAssign(clamp(behind.div(.22), 0, 1).mul(smoothstep(1.0, 2.4, d)).mul(insideRoom(wp, 1.4, 2.8)));
    const k = floor(clamp(v, 0, 1).mul(5).add(bayer4)).div(5).toVar(); Discard(k.lessThan(.1)); const al = k.mul(.12), col = mix(vec3(.10, .07, .46), vec3(.17, .25, .95), k).mul(beam.mul(.9).add(1)).toVar(); return vec4(col.mul(al), al.mul(.85)); })();
  return retroOnly(fxMesh('retro_mist', grid(1, 1, LAYERS), pxMaterial('mist', rgba, { position }), ORDER.mist));
}

/* ------------------------------------------------------------------ the fog in the doorway: a wall of slow pixel clouds that opens for the knight */
export function retroGate(ctx: Ctx, t: RetroTextures, g: FogGate): THREE.Mesh {
  const W = g.w, H = g.h, wp: N = varying(vec3(0), 'vRgP'), G = .055, position = Fn(() => { const p = vec3(positionGeometry.x.sub(.5).mul(W * 1.12), positionGeometry.y.mul(H * 1.04), g.z); wp.assign(p); return p; })();
  const rgba = Fn(() => { const c = floor(wp.xy.div(G)).toVar(), p = c.add(.5).mul(G).toVar(), s = ctx.time, spring = H * .56, over = max(p.y.sub(spring), 0).div(H - spring), half = select(p.y.lessThan(spring), float(1), max(float(1).sub(over.mul(over)), 0).pow(.62)); Discard(abs(p.x.div(W * .5)).greaterThan(half));
    const a = cloud(t, c.mul(vec2(.55, .42)).add(vec2(floor(s.mul(-1.6)), floor(s.mul(3.2))))).x, b = cloud(t, c.mul(vec2(1.0, .8)).add(vec2(floor(s.mul(2.4)), floor(s.mul(5.5)).add(9)))).y, d2 = cloud(t, c.mul(.30).add(vec2(floor(s.mul(.8)), floor(s.mul(1.3)).add(31)))).x, n = a.mul(.42).add(b.mul(.24)).add(d2.mul(.40)).toVar();
    const d = length(p.sub(g.uP.xy).mul(vec2(1, .62))).add(b.sub(.5).mul(.32)).toVar(), hole = g.uPass.mul(1.0).toVar(), rim = d.sub(hole.mul(.95)).toVar(), cut = float(1).sub(g.uK).mul(1.45).toVar(), left = n.add(.22).sub(cut).toVar(); Discard(rim.lessThan(0).and(g.uPass.greaterThan(.05)).or(left.lessThan(0).and(cut.greaterThan(.01))));
    const edge = rim.lessThan(.16).and(g.uPass.greaterThan(.05)).or(left.lessThan(.09).and(cut.greaterThan(.01))), near = float(1).sub(clamp(rim.div(.9), 0, 1)).mul(g.uPass), v = n.sub(.5).mul(1.15).add(.60).add(p.y.mul(-.035)).add(near.mul(.16)), i = stepOf(v, 6, .8).clamp(1, 5), al = i.mul(.06).add(.58); return select(edge, vec4(rampAt(t, 'cyan', stepOf(b.mul(.5).add(.55), 6, .5)).mul(1.15), 1), vec4(rampAt(t, 'fog', i).mul(al), al)); })();
  return retroOnly(fxMesh('retro_gate', grid(1, 1), pxMaterial('gate', rgba, { position }), ORDER.smoke - 1));
}

/* ------------------------------------------------------------------ the gleam of the sword: two flat bands of light round the steel that pulse in steps */
export class RetroGleam {
  readonly mesh: THREE.Mesh; readonly a: N = uniform(new THREE.Vector3()); readonly b: N = uniform(new THREE.Vector3()); readonly k: N = uniform(0);
  constructor(ctx: Ctx, t: RetroTextures) {
    const vQ: N = varying(vec2(0), 'vRlQ'), position = Fn(() => { const d = this.b.sub(this.a).toVar(), q = positionGeometry.xy.sub(.5).toVar(), u = normalize(d), c = this.a.add(this.b).mul(.5), side = normalize(u.cross(cameraPosition.sub(c)).add(vec3(1e-5, 0, 0))); vQ.assign(q.mul(2)); return c.add(d.mul(q.y.mul(1.12))).add(side.mul(q.x.mul(.21))); })();
    const rgba = Fn(() => { const y = vQ.y.mul(.5).add(.5), run = fract(y.sub(floor(ctx.time.mul(12)).div(12).mul(.55))).toVar(), w = select(run.lessThan(.16), float(.95), float(.62)).mul(smoothstep(1.02, .78, abs(vQ.y))).toVar(), x = abs(vQ.x).toVar(); Discard(x.greaterThan(w)); const near = x.lessThan(w.mul(.45)); return vec4(select(near, rampAt(t, 'cyan', float(3)).mul(.50), rampAt(t, 'cyan', float(1)).mul(.55)).mul(this.k), 0); })();
    this.mesh = retroOnly(fxMesh('retro_gleam', grid(1, 1), pxMaterial('gleam', rgba, { position }), ORDER.glow));
  }
}
