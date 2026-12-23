/** The room breathes: fire, embers and thin smoke over the torches, dust that lights up in the moonbeam, mist on the floor, water from the vault, the fog in the doorway. */
import * as THREE from 'three/webgpu';
import { dissolve, frameNoise, ORDER, sceneViewZ, soulsOnly, softFade } from '../../render/api';
import { view as lens } from '../../render/view';
import { rig as lamps } from '../../render/rig';
import { abs, attributeArray, cameraPosition, clamp, cos, dot, exp, float, Fn, fract, hash, instanceIndex, int, length, Loop, max, min, mix, mod, normalize, positionGeometry, positionView, pow, select, sin, smoothstep, sqrt, step, texture, uniform, varying, vec2, vec3, vec4, N } from '../core/tsl';
import { camRight, camUp, fxMaterial, pixelAt } from '../core/blend';
import type { Ctx } from '../core/ctx';
import type { Rig } from '../core/rig';
import { insideRoom } from '../core/sides';
import type { SoulsTextures } from '../core/assets';
import { hyp, clamp as clampN, damp, fxMesh, grid, quads, Rng, rng, smooth, touch } from '../core/util';
import { F, Flares } from './flares';
import { cell, type Smoke } from './smoke';
import { K, Sparks } from './sparks';

/* what is thrown again and again, as constants: nothing is allocated while the game runs */
const LEVEL = { rot: 0 };
const SPLASH = { speed: 1.5, angle: .7, life: .3, size: .0032, r: .9, g: 1.05, b: 1.3, spread: .01, cool: 0, bounce: 0, grav: 9.8, stretch: .014, drag: .2 };

/** seconds after the beginning of his roar until he lets his voice go (`whoosh` of the clip) */ const ROAR = .73;

/* ------------------------------------------------------------------ fire */
interface Flame { p: THREE.Vector3; h: number; phase: number; group: number; big: boolean; candle: boolean; lean: THREE.Vector2; acc: number; puff: number; /** 0..1: the side of the room it stands on has sunk into the dark, because the lens is behind it */ dark: number }
const flame = (p: THREE.Vector3, h: number, phase: number, group = 0, big = false, candle = false): Flame => ({ p, h, phase, group, big, candle, lean: new THREE.Vector2(), acc: phase % 1, puff: phase * .37 % 1, dark: 0 });
/** where the room wants fire: the `Flame_*` empties of the model, else the light list */
export function findFlames(ctx: Ctx): Flame[] {
  const T = ctx.world.arena?.data?.torches ?? [], out: Flame[] = [], r = new Rng(9), v = new THREE.Vector3(), nodes: THREE.Object3D[] = []; ctx.world.arena?.group?.traverse(o => { if (/^Flame_[a-z]+_\d+$/.test(o.name)) nodes.push(o); });
  const add = (p: THREE.Vector3, kind: string, group: number, k = 1) => out.push(flame(p.clone(), (kind === 'brazier' ? 1.6 : kind === 'candle' ? .16 : 1.15) * k, r.f() * 64, group & 7, kind === 'brazier', kind === 'candle'));
  if (nodes.length) for (const n of nodes) { n.getWorldPosition(v); let best = T[0], bd = 1e9; for (const t of T) { const d = hyp(t.pos[0] - v.x, t.pos[1] - v.y, t.pos[2] - v.z); if (d < bd) { bd = d; best = t; } } const kind = /candle/i.test(n.name) ? 'candle' : /brazier/i.test(n.name) ? 'brazier' : bd < 1.6 ? best.kind : 'candle'; add(v, kind, best?.group ?? 0); }
  else for (const t of T) add(v.set(t.pos[0], t.pos[1] - .12, t.pos[2]), t.kind, t.group); return out.slice(0, 96);
}
export class Fire {
  readonly meshes: THREE.Mesh[] = []; readonly flames: Flame[]; /** the flames on a burning body, see Ctx.pyre */ private body: Flame[]; private sets: { list: Flame[]; arr: Float32Array; attr: THREE.BufferAttribute }[] = []; private gustP = new THREE.Vector3(); private gust = 0; /** seconds since the last gust, how strong it was, and seconds until he roars */ private since = 9; private force = 0; private howl = 0;
  constructor(private ctx: Ctx, private sparks: Sparks, private wisp: Smoke, t: SoulsTextures) {
    this.flames = findFlames(ctx); this.body = ctx.pyre.map((o, i) => flame(o.p, 0, i * 11.3 % 64)); const build = (list: Flame[], map: THREE.Texture, name: string, aspect: number, base: number, gold = false) => {
      const n = Math.max(1, list.length), arr = new Float32Array(n * 8), data: N = attributeArray(arr, 'vec4'), attr = data.value as THREE.BufferAttribute; attr.setUsage(THREE.DynamicDrawUsage); this.sets.push({ list, arr, attr }); const vU: N = varying(vec4(0), 'vFi' + name), vN: N = varying(float(1), 'vFn' + name);
      const position = Fn(() => { const a = data.element(instanceIndex.mul(2)).toVar(), b = data.element(instanceIndex.mul(2).add(1)).toVar(), q = positionGeometry, to = cameraPosition.sub(a.xyz), side = normalize(vec3(to.z, 0, to.x.negate())), y = q.y.add(.5).sub(base).toVar(), bend = max(y, 0).mul(max(y, 0)); vN.assign(smoothstep(lens.gap.mul(.9), lens.gap.mul(1.9), length(to))); /* like the basket under it, a flame right in front of the lens melts away */ vU.assign(vec4(q.xy.add(.5), b.x, b.y)); return select(a.w.greaterThan(.001).and(vN.greaterThan(.004)), a.xyz.add(side.mul(q.x.mul(a.w).mul(aspect))).add(vec3(0, y.mul(a.w).mul(b.w.oneMinus()), 0)).add(side.mul(b.z.mul(bend).mul(a.w))), vec3(0, -900, 0)); })();
      const rgba = Fn(() => { const fr = vU.z.toVar(), u = vec2(select(vU.w.lessThan(0), vU.x.oneMinus(), vU.x), vU.y), k = fract(fr), s = mix(texture(map, cell(u, mod(fr, 64), 8, 8)), texture(map, cell(u, mod(fr.add(1), 64), 8, 8)), k).toVar(), e = s.x.mul(s.x).toVar(), h = s.y.toVar();
        const c = gold ? mix(mix(vec3(1, .26, .02), vec3(1, .50, .10), smoothstep(.10, .40, h)), vec3(1, .80, .42), smoothstep(.42, .80, h)) : mix(mix(vec3(1, .13, .008), vec3(1, .34, .045), smoothstep(.10, .40, h)), vec3(1, .66, .24), smoothstep(.42, .80, h)); /* Oswald burns with his own fire */ const blue = smoothstep(.24, .07, u.y).mul(smoothstep(.02, .3, s.x)); return vec4(c.mul(e.mul(3.7).add(s.x.mul(.5)).mul(smoothstep(-.05, .30, u.y).mul(.55).add(.45))).add(vec3(.05, .13, .5).mul(blue).mul(.10)).mul(abs(vU.w)), clamp(s.x.mul(1.05), 0, gold ? .34 : .86)).mul(smoothstep(0, .03, u.x).mul(smoothstep(1, .97, u.x))).mul(softFade(.12)).mul(vN); })();
      this.meshes.push(soulsOnly(fxMesh('fire_' + name, quads(n), fxMaterial('fire_' + name, rgba, position, { react: .35 }), ORDER.glow))); };
    build(this.flames.filter(f => !f.big), t.torch, 'torch', .5, .07); build(this.flames.filter(f => f.big), t.brazier, 'brazier', 1, .05); build(this.body, t.torch, 'body', .62, .06, true);
    const e = ctx; e.on('boss:impact', x => this.blow(x.point, x.power * .7)); e.on('shockwave', x => this.blow(x.center, 1.1)); e.on('boss:phase', x => { if (x.phase === 2) this.howl = ROAR; }); e.on('reset', () => { this.howl = 0; });
  }
  /** a gust of air makes every flame duck away, and then it flares up */
  blow(p: THREE.Vector3, k: number) { this.gustP.copy(p); this.gust = Math.max(this.gust, k); this.since = 0; this.force = k; }
  update(dt: number) {
    const ctx = this.ctx, cam = ctx.world.camera.position; this.gust = damp(this.gust, 0, 3.4, dt); this.since += dt; if (this.howl > 0 && (this.howl -= dt) <= 0) { const r = ctx.world.boss?.character?.root.position; if (r) this.blow(r, 1.6); } const up = Math.min(1, this.force * .7) * smooth(.2, .55, this.since) * (1 - smooth(.8, 2.4, this.since)), room = ctx.world.arena; let burns = false; for (let i = 0; i < this.body.length; i++) { const h = this.body[i].h = ctx.pyre[i].h; if (h > 0) burns = true; } if (burns && !this.meshes[2].visible) this.blow(ctx.pyre[0].p, 1.5); /* the light that breaks out of him goes through every fire of the hall */ this.meshes[2].visible = burns || ctx.world.flow === 'loading'; for (let k = 0; k < this.sets.length; k++) { const s = this.sets[k]; for (let i = 0; i < s.list.length; i++) {
        const f = s.list[i], fl = lamps.flicker[f.group] ?? 1, o = i * 8, A = s.arr, dx = f.p.x - this.gustP.x, dz = f.p.z - this.gustP.z, d = hyp(dx, dz) + .1, cx = cam.x - f.p.x, cz = cam.z - f.p.z, cl = hyp(cx, cz) + 1e-3, away = (dx * cz - dz * cx) / (d * cl), g = this.gust * clampN(1.5 - d / 16, 0, 1); f.lean.x = damp(f.lean.x, away * g * 1.1, g > f.lean.y ? 14 : 5, dt); f.lean.y = damp(f.lean.y, g * .5, 12, dt);
        A[o] = f.p.x; A[o + 1] = f.p.y; A[o + 2] = f.p.z; if (room && s.list !== this.body) f.dark = room.darkAt(f.p.x, f.p.z); A[o + 3] = f.dark >= 1 ? 0 : f.h * (.93 + .1 * fl) * (1 + .3 * up); A[o + 4] = (ctx.t * (f.candle ? 17 : 30) + f.phase) % 64; A[o + 5] = (f.phase % 2 < 1 ? -1 : 1) * (.62 + .42 * fl) * (1 - f.lean.y * .5) * (1 + .45 * up) * (1 - f.dark); A[o + 6] = f.lean.x; A[o + 7] = Math.min(.6, f.lean.y);
        if (dt <= 0 || f.candle || f.dark > .3 || s.list === this.body) continue; f.acc += dt * (f.big ? 8 : 2.6) * (1 + g * 9); if (f.acc > 1) { f.acc -= Math.floor(f.acc); const k = .5 + rng.f() * .9, w = f.big ? .24 : .06; this.sparks.ps.emit(f.p.x + rng.n() * w, f.p.y + .12 + rng.f() * f.h * .35, f.p.z + rng.n() * w, rng.n() * .25 + dx / d * g * 3, .75 + rng.f() * .9, rng.n() * .25 + dz / d * g * 3, .8 + rng.f() * (f.big ? 1.9 : 1.2), 4.4 * k, 1.7 * k, .28 * k, .004 + rng.f() * .0055, K.ember, .85, .7, -.7, rng.f(), 0, 3.6, 0, .3, -2); }
        f.puff += dt * (f.big ? .9 : .45); if (f.puff > 1) { f.puff -= 1; const k = .75 + .5 * rng.f(); this.wisp.ps.emit(f.p.x + rng.n() * .03, f.p.y + f.h * .72, f.p.z + rng.n() * .03, rng.n() * .03, .55 * (.5 + rng.f()), rng.n() * .03, 3 * (.65 + .5 * rng.f()), .10 * k, .095 * k, .09 * k, (f.big ? 1.5 : .85) * (.7 + .6 * rng.f()), 0, 0, .5, 0, rng.f(), rng.r(-.5, .5), .5, 0, 1.7, -2, 0, 0, .30 * (.7 + .5 * rng.f())); }
      } touch(s.attr, 0, s.arr.length); }
  }
}

/* ------------------------------------------------------------------ dust in the light */
export class Motes {
  readonly mesh: THREE.Mesh; constructor(ctx: Ctx) {
    const BEAM = 900, NEAR = 120, vQ: N = varying(vec2(0), 'vMoQ'), vC: N = varying(vec3(0), 'vMoC');
    const position = Fn(() => {
      const i = float(instanceIndex), h1 = hash(i.add(11)).toVar(), h2 = hash(i.add(733)).toVar(), h3 = hash(i.add(1571)).toVar(), h4 = hash(i.add(2917)).toVar(), t = ctx.time, q = positionGeometry.xy.mul(2).toVar(), beam = instanceIndex.lessThan(BEAM).toVar(), p = vec3(0).toVar();
      const wob = vec3(sin(t.mul(h2.mul(.35).add(.12)).add(h1.mul(50))), sin(t.mul(h3.mul(.3).add(.1)).add(h4.mul(60))), cos(t.mul(h4.mul(.33).add(.11)).add(h3.mul(40)))).mul(.32);
      const L = 11, s = fract(h1.add(t.mul(h3.sub(.62).mul(.018)))).mul(L), a = h2.mul(6.2832).add(t.mul(h4.sub(.4).mul(.05))), r = sqrt(h3).mul(3.0), foot = ctx.moonP.xyz, up = ctx.moonD.xyz; const pb = foot.add(up.mul(s.div(max(up.y, .2)))).add(vec3(cos(a).mul(r), 0, sin(a).mul(r))).add(wob);
      const B = 6.5, pc = vec3(h1, h2, h3).mul(B * 2).add(vec3(t.mul(.05).mul(h4.sub(.3)), t.mul(-.03).mul(h4), t.mul(.04).mul(h4.sub(.6)))).add(wob).toVar(), rel = pc.sub(cameraPosition); const wrap = fract(rel.div(B * 2)).mul(B * 2).sub(B).add(cameraPosition); p.assign(select(beam, pb, wrap));
      const to = cameraPosition.sub(p).toVar(), dist = length(to).toVar(), size0 = h4.mul(h4).mul(h4).mul(.0022).add(.0012), w = max(size0, pixelAt(p).mul(.55)).toVar(), thin = size0.div(w), mu = dot(to.div(dist), up), E = vec3(0).toVar();
      E.addAssign(lamps.moonCol.xyz.mul(lamps.cookie(p)).mul(pow(mu.mul(-.5).add(.5), 2).mul(2.4).add(.8)));
      Loop({ start: int(0), end: ctx.uLights, type: 'int', condition: '<' }, ({ i: k }: N) => { const l = ctx.uLightPos.element(k), d = l.xyz.sub(p), d2 = dot(d, d).add(.15), f = float(1).sub(min(d2.div(l.w.mul(l.w)), 1)); E.addAssign(ctx.uLightCol.element(k).xyz.mul(f.mul(f).div(d2)).mul(.16)); });
      const tw = abs(sin(t.mul(h2.mul(1.9).add(.5)).add(h1.mul(90)))).mul(.8).add(.25), fade = smoothstep(2, 5, dist).mul(smoothstep(select(beam, float(26), float(6.4)), select(beam, float(14), float(3.8)), dist)).mul(smoothstep(-.02, .15, p.y)).mul(insideRoom(p, .4, .4)); vC.assign(min(E.mul(tw).mul(fade).mul(thin.mul(thin)).mul(h2.mul(h2).mul(select(beam, float(.42), float(.20))).add(select(beam, float(.10), float(.03)))), vec3(.4))); /* dust, not snow: never brighter than the wall behind it */ vQ.assign(q);
      return p.add(camRight.mul(q.x).add(camUp.mul(q.y)).mul(w.mul(2.6))); })();
    const rgba = Fn(() => { const r = length(vQ); return vec4(vC.mul(exp(r.mul(r).mul(-5.5))).mul(smoothstep(1, .8, r)).mul(softFade(.05)), 0); })(); this.mesh = soulsOnly(fxMesh('motes', quads(BEAM + NEAR), fxMaterial('motes', rgba, position, { react: .5 }), ORDER.glow));
  }
}

/* ------------------------------------------------------------------ mist on the floor */
export class Mist {
  readonly mesh: THREE.Mesh; readonly uHole: N = uniform(new THREE.Vector4(0, 0, 0, 0)); /** x, z of the doorway, how closed it is, half its width: fog runs out of it over the floor */ readonly uGate: N = uniform(new THREE.Vector4(0, -99, 0, 1.5)); /** how thick it is */ readonly uDense: N = uniform(3.2); /** x, z of the hips of both fighters */ private uKnight: N = uniform(new THREE.Vector2(0, -99)); private uOswald: N = uniform(new THREE.Vector2(0, -99)); private hips = new THREE.Vector3(); private hole = 0; private r = 0; static H = .62;
  constructor(private ctx: Ctx, noise: THREE.Texture) {
    const H = Mist.H, vL: N = varying(vec3(0), 'vMiL'), vP: N = varying(vec3(0), 'vMiP'), geo = grid(26, 30);
    const spillAt = (p: N): N => smoothstep(3.6, .1, length(vec2(max(abs(p.x.sub(this.uGate.x)).sub(this.uGate.w), 0), p.z.sub(this.uGate.y)))).mul(this.uGate.z);
    const position = Fn(() => { const p = vec3(positionGeometry.x.sub(.5).mul(23), H, positionGeometry.y.sub(.5).mul(27)).toVar(), E = vec3(0).toVar(), at = vec3(p.x, .3, p.z).toVar(); Loop({ start: int(0), end: ctx.uLights, type: 'int', condition: '<' }, ({ i }: N) => { const l = ctx.uLightPos.element(i), c = ctx.uLightCol.element(i), d = l.xyz.sub(at), d2 = dot(d, d).add(.6), f = float(1).sub(min(d2.div(l.w.mul(l.w)), 1)); E.addAssign(c.xyz.mul(f.mul(f).div(d2)).mul(c.w.mul(-.88).add(1))); }); E.mulAssign(.044); E.addAssign(ctx.ambient.mul(.55)); E.addAssign(vec3(.40, .54, .80).mul(spillAt(p).mul(.42))); vL.assign(E); vP.assign(p); return p; })();
    const rgba = Fn(() => {
      const V = vP.sub(cameraPosition).toVar(), dist = length(V).toVar(), D = V.div(dist).toVar(), z = positionView.z.negate(), behind = sceneViewZ.negate().sub(z).mul(dist.div(z)).toVar(), run = min(float(H).div(max(D.y.negate(), .02)), min(behind, 7)).toVar(), sum = float(0).toVar(), beam = float(0).toVar(); const STEPS = 6, st = run.div(STEPS).toVar(), jit = frameNoise(3).toVar();
      for (let k = 0; k < STEPS; k++) { const p = vP.add(D.mul(st.mul(jit.mul(.6).add(k + .2)))).toVar(), h = p.y.div(H), n = texture(noise, p.xz.mul(.085).add(vec2(ctx.time.mul(.0075), ctx.time.mul(.0042)))).level(0).x, n2 = texture(noise, p.xz.mul(.23).sub(vec2(ctx.time.mul(.013), ctx.time.mul(-.006))).add(h.mul(.05))).level(0).y; const spill = spillAt(p).toVar(), d = smoothstep(h.mul(.40).add(.50), h.mul(.40).add(.88), n.mul(.80).add(n2.mul(.36))).mul(smoothstep(1, .72, h)).add(smoothstep(.22, .80, n.mul(.45).add(n2.mul(.55))).mul(smoothstep(.98, .12, h)).mul(spill).mul(.5)).toVar(), /* thin at the top, or the layer ends in a line */ q = length(p.xz.sub(this.uHole.xy)); d.mulAssign(mix(float(1), smoothstep(this.uHole.z.mul(.65), this.uHole.z.add(.01), q), this.uHole.w));
        d.mulAssign(smoothstep(.35, 1.35, length(p.xz.sub(this.uKnight))).mul(smoothstep(.6, 2.0, length(p.xz.sub(this.uOswald)))).mul(.92).add(.08)); // it gives way to bodies, so that they stand on the stone
        sum.addAssign(d); beam.addAssign(d.mul(lamps.cookie(p))); }
      const dens = sum.mul(st).mul(this.uDense).mul(.5), a = float(1).sub(exp(dens.negate())).mul(.62).mul(smoothstep(.5, 2.2, dist)).mul(insideRoom(vP.add(D.mul(run.mul(.5))), 1.4, 2.8)).toVar() /* it thins out before the walls, or it stands in front of the cells as a pane */, lit = vL.add(lamps.moonCol.xyz.mul(beam.div(max(sum, .001)).mul(.02))); return vec4(lit.mul(a), a.mul(.7)); })();
    this.mesh = soulsOnly(fxMesh('mist', geo, fxMaterial('mist', rgba, position, { react: 0 }), ORDER.mist)); const e = ctx; const push = (p: THREE.Vector3, k: number) => { (this.uHole.value as THREE.Vector4).set(p.x, p.z, .3, 0); this.hole = 1; this.r = 2.5 + 4 * k; }; e.on('boss:impact', x => push(x.point, x.power)); e.on('thud', x => { if (x.kind !== 'kneel') push(x.point, x.who === 'boss' ? .35 : 0); }); e.on('reset', () => { this.hole = 0; });
  }
  update(dt: number) {
    const w = this.ctx.world, v = this.hips; if (w.player?.character && w.boss?.character) { w.player.character.worldPos('pelvis', v); (this.uKnight.value as THREE.Vector2).set(v.x, v.z); w.boss.character.worldPos('pelvis', v); (this.uOswald.value as THREE.Vector2).set(v.x, v.z + (dissolve.oswald.value >= 1 ? -99 : 0)); }
    const u = this.uHole.value as THREE.Vector4; this.hole = Math.max(0, this.hole - dt * .3); u.z = damp(u.z, this.r, 5, dt); u.w = smoothN(this.hole);
  }
}
const smoothN = (x: number) => { const t = clampN(x * 1.6); return t * t * (3 - 2 * t); };

/* ------------------------------------------------------------------ water */
/** Drops from the vault. They fall where water stands: only there a ring belongs to them */
export class Drips {
  private spots: { x: number; y: number; z: number; wait: number; fall: number; h: number }[] = []; private p = new THREE.Vector3(); private up = new THREE.Vector3(0, 1, 0);
  /** told about every drop: where, from which height, and the seconds it falls; 0 seconds = it lands */ listener: ((x: number, z: number, h: number, seconds: number) => void) | null = null;
  constructor(private sparks: Sparks, private flares: Flares) {}
  /** Looks for the wide puddles: corners of stones that lie under the water, where the artist painted the floor damp (the same rule as `wetness` in render/materials/arena.ts), with others like that around them. Call once, when the room is there */
  find(room: THREE.Object3D) {
    const T: THREE.Triangle[] = [], stones: THREE.Mesh[] = [], v = this.p, wet: { x: number; y: number; z: number }[] = [];
    room.traverse(o => { const m = o as THREE.Mesh; if (!m.isMesh || !/floor/.test(m.name)) return; m.updateWorldMatrix(true, false); const g = m.geometry, p = g.attributes.position, ix = g.index; if (!/water/.test(m.name)) { if (g.attributes._mask) stones.push(m); return; }
      for (let i = 0; ix && i < ix.count; i += 3) { const at = (k: number) => v.fromBufferAttribute(p, ix.getX(i + k)).applyMatrix4(m.matrixWorld).clone(); T.push(new THREE.Triangle(at(0), at(1), at(2))); } });
    /** height of the water there */ const level = (x: number, z: number) => { for (const { a, b, c } of T) { const d = (b.z - c.z) * (a.x - c.x) + (c.x - b.x) * (a.z - c.z), k = ((b.z - c.z) * (x - c.x) + (c.x - b.x) * (z - c.z)) / d, l = ((c.z - a.z) * (x - c.x) + (a.x - c.x) * (z - c.z)) / d; if (k >= 0 && l >= 0 && k + l <= 1) return k * a.y + l * b.y + (1 - k - l) * c.y; } return -99; };
    for (const m of stones) { const p = m.geometry.attributes.position, k = m.geometry.attributes._mask, n = m.geometry.attributes.normal; for (let i = 0; i < p.count; i++) { if (k.getX(i) < .4 || n.getY(i) < .7) continue; v.fromBufferAttribute(p, i).applyMatrix4(m.matrixWorld); const y = level(v.x, v.z); if (y - v.y > .004) wet.push({ x: v.x, y, z: v.z }); } }
    const r = new Rng(31); for (let k = 0; k < 600 && wet.length && this.spots.length < 9; k++) { const o = wet[Math.floor(r.f() * wet.length)]; if (wet.filter(q => hyp(q.x - o.x, q.z - o.z) < .4).length > 4 && this.spots.every(s => hyp(s.x - o.x, s.z - o.z) > 1.1)) this.spots.push({ ...o, wait: r.f() * 5, fall: -1, h: 9.6 }); }
  }
  update(dt: number) {
    for (let i = 0; i < this.spots.length; i++) {
      const s = this.spots[i]; if (s.fall >= 0) { s.fall -= dt; if (s.fall < 0) { this.listener?.(s.x, s.z, 0, 0); this.p.set(s.x, s.y + .008, s.z); this.flares.add(F.drip, this.p, .28, .34, .44, .7, .04, .30, LEVEL); this.sparks.sparks(this.p, this.up, 5, SPLASH); s.fall = -1; s.wait = 1.6 + rng.f() * 6; } continue; }
      s.wait -= dt; if (s.wait > 0) continue; const g = 9.8, T = Math.sqrt(2 * s.h / g); s.fall = T; this.listener?.(s.x, s.z, s.h, T); this.sparks.ps.emit(s.x, s.h, s.z, 0, 0, 0, T, .55, .64, .82, .0036, K.spark, 0, 0, g, rng.f(), .018, 0, 0, 1);
    }
  }
}

/* ------------------------------------------------------------------ the fog in the doorway */
export class FogGate {
  readonly mesh: THREE.Mesh; /** 1 = closed, falls to 0 when it burns away */ readonly uK: N = uniform(1); readonly uP: N = uniform(new THREE.Vector3(0, 0, -99)); private want = 1; private k = 1; private pass = 0; readonly uPass: N = uniform(0); /** 0 while its side of the room is dark */ private uShow: N = uniform(1); private acc = 0; z = -12.95; w = 3.1; h = 4.3;
  constructor(private ctx: Ctx, private rig: Rig, private sparks: Sparks, noise: THREE.Texture, flow: THREE.Texture) {
    const g = ctx.world.arena?.group?.getObjectByName?.('Gate'); if (g) { const b = new THREE.Box3().setFromObject(g), s = b.getSize(new THREE.Vector3()); if (s.x > .5 && s.y > .5) { this.w = Math.min(6, s.x * 1.02); this.h = Math.min(7, s.y * 1.02); this.z = b.min.z - .10; } }
    const W = this.w, H = this.h, wp: N = varying(vec3(0), 'vFgP'), vE: N = varying(vec3(0), 'vFgE'); const position = Fn(() => { const q = positionGeometry, p = vec3(q.x.sub(.5).mul(W * 1.12), q.y.mul(H * 1.04), this.z).toVar(), d = length(p.xy.sub(vec2(this.uP.x, 1))).toVar(); p.z.addAssign(this.uPass.mul(exp(d.mul(d).mul(-.9))).mul(.45)); wp.assign(p); const E = vec3(0).toVar(); // the torches beside the door and whatever flashes in the room
      Loop({ start: int(0), end: ctx.uLights, type: 'int', condition: '<' }, ({ i }: N) => { const l = ctx.uLightPos.element(i), v = l.xyz.sub(p), d2 = dot(v, v).add(.9), f = float(1).sub(min(d2.div(l.w.mul(l.w)), 1)); E.addAssign(ctx.uLightCol.element(i).xyz.mul(f.mul(f).div(d2))); }); vE.assign(E); return p; })();
    const rgba = Fn(() => {
      const p = wp.toVar(), y = p.y.toVar(), t = ctx.time, V = p.sub(cameraPosition).toVar(), sl = V.xy.div(max(abs(V.z), .35)).clamp(-1.4, 1.4).mul(select(V.z.lessThan(0), float(1), float(-1))).toVar();
      const spring = H * .56, rise = H - spring, over = max(y.sub(spring), 0).div(rise), half = select(y.lessThan(spring), float(1), pow(max(float(1).sub(over.mul(over)), 0), .62)), inside = smoothstep(half, half.sub(.16), abs(p.x.div(W * .5))).mul(smoothstep(0, .12, half)).toVar(); // pointed arch
      const e = p.xy.sub(this.uP.xy).toVar(), d = length(e.mul(vec2(1, .62))).toVar(), cut = float(1).sub(this.uK).mul(1.5).toVar(), through = float(1).toVar(), glow = float(0).toVar(), first = float(0).toVar();
      const drag = vec2(e.y.mul(e.x.div(abs(e.x).add(.35))).negate(), abs(e.x)).mul(exp(d.mul(-1.5))).mul(this.uPass).mul(1.5).toVar(); // whoever steps through turns the fog outwards on both sides
      // three sheets of fog one behind the other: they slide against each other when the camera moves. Each is pulled along a slow field of eddies, so it draws out into wisps instead of scrolling past like water
      for (let k = 0; k < 3; k++) {
        const q = p.xy.add(sl.mul(k * .42)).add(vec2(k * 3.7, k * 1.9)).toVar(), w = texture(flow, q.mul(.085 + k * .02).add(vec2(t.mul(.004 + k * .002), t.mul(-.006)))).level(1).xy.mul(2).sub(1).add(drag).toVar(), u = q.mul(vec2(.128, .112)).mul(1 + k * .28).add(vec2(t.mul(k % 2 ? .006 : -.005), t.mul(-.008 - k * .003))).toVar();
        const f1 = fract(t.mul(.085).add(k * .31)).toVar(), f2 = fract(f1.add(.5)).toVar(), m = abs(f1.mul(2).sub(1)).toVar(), s1 = u.sub(w.mul(f1.mul(.17))).toVar(), s2 = u.add(.37).sub(w.mul(f2.mul(.17))).toVar(), at = (c: number): N => mix(texture(noise, s1.mul(c)).level(0), texture(noise, s2.mul(c)).level(0), m), A = at(1).toVar(), B = at(2.7).toVar();
        const n = A.x.mul(.56).add(A.y.mul(.20)).add(B.x.mul(.24)).sub(.5).mul(float(1.45).sub(abs(m.sub(.5)).mul(.9))).add(.5).toVar(); if (k === 0) first.assign(n);
        const den = smoothstep(.20, .92, n).mul(.50).add(.10).mul(smoothstep(cut.sub(.18), cut.add(.14), n.add(.32 - k * .04))).toVar(), lit = smoothstep(.22, .95, n).mul(.70).add(.13); glow.addAssign(through.mul(den).mul(lit)); through.mulAssign(float(1).sub(den));
      }
      const foot = smoothstep(-.12, .75, y.add(first.sub(.5).mul(1.1))).mul(.72).add(.28); // the hem is torn, what is missing there lies on the floor (see Mist)
      const keep = inside.mul(foot).mul(this.uShow).mul(smoothstep(.7, 2.6, length(V))) /* the lens that comes through the doorway is not smothered */.mul(mix(float(1), smoothstep(.10, 1.0, d.add(first.sub(.5).mul(.6))), this.uPass)).mul(softFade(.10)).toVar(), rim = exp(abs(d.sub(.66).add(first.sub(.5).mul(.3))).mul(-6)).mul(this.uPass).mul(.9), burn = exp(abs(first.add(.32).sub(cut)).mul(-22)).mul(step(.02, cut)).mul(1.6);
      const tone = vec3(.40, .54, .80).add(vE.mul(.045)), c = tone.mul(glow).mul(1.45).add(vec3(1, .88, .70).mul(rim.mul(.55))).add(vec3(1, .70, .30).mul(burn)); return vec4(c.mul(keep), float(1).sub(through).mul(keep)); })();
    this.mesh = soulsOnly(fxMesh('fog_gate', grid(20, 26), fxMaterial('fog_gate', rgba, position, { react: .1 }), ORDER.smoke - 1)); const e = ctx; e.on('boss:death', () => { this.want = 0; }); e.on('reset', () => { this.want = this.k = 1; });
  }
  update(dt: number) { this.k = this.want < this.k ? Math.max(0, this.k - dt * .28) : this.want; this.uK.value = this.k; const show = this.uShow.value = 1 - (this.ctx.world.arena?.darkAt(0, this.z) ?? 0); this.mesh.visible = (this.k > .001 && show > 0) || this.ctx.world.flow === 'loading'; const c = this.rig.chest, d = Math.abs(c.z - this.z), near = this.rig.ready ? clampN(1 - (d - .1) / 1.3) : 0; this.pass = damp(this.pass, near, near > this.pass ? 9 : 1.4, dt); this.uPass.value = this.pass; if (near > 0) (this.uP.value as THREE.Vector3).set(c.x, 1.05, c.z);
    this.acc += dt * (this.k * 5 + this.pass * 60 + (this.want < this.k ? 90 : 0)) * (this.k > 0 && show > .7 ? 1 : 0); while (this.acc > 1) { this.acc -= 1; const k = .4 + rng.f() * .7; this.sparks.ps.emit(rng.r(-.46, .46) * this.w, rng.f() * this.h * .85, this.z + .1, rng.n() * .15, .12 + rng.f() * .25, .12 + rng.f() * .4 + this.pass * .9, 1.6 + rng.f() * 1.6, 1.7 * k, 1.75 * k, 1.9 * k, .004 + rng.f() * .006, K.ember, 0, .8, -.1, rng.f(), 0, 1.4, 0, .3, -2); } }
}
