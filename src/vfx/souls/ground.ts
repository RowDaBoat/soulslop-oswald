/** What happens to the floor: cracks and runes that glow and cool, the scar of the dragged mace, the ring of the shockwave. All of it is projected on whatever the camera sees there, so it follows every uneven slab. */
import * as THREE from 'three/webgpu';
import { ORDER, sceneWorldPosition, soulsOnly, softFade } from '../../render/api';
import { abs, attributeArray, atan, cameraPosition, clamp, cos, cross, dFdx, dFdy, Discard, dot, exp, float, Fn, instanceIndex, length, max, mix, normalize, positionGeometry, positionWorld, pow, select, sin, smoothstep, texture, uniform, varying, vec2, vec3, vec4, N } from '../core/tsl';
import { fxMaterial } from '../core/blend';
import type { Ctx } from '../core/ctx';
import { hyp, fxMesh, grid, rng, smooth, touch } from '../core/util';
import type { SoulsTextures } from '../core/assets';
import { goldHeat } from './gold';

/** a unit cube drawn `n` times */
export const boxes = (n: number): THREE.InstancedBufferGeometry => { const b = new THREE.BoxGeometry(2, 1, 2), g = new THREE.InstancedBufferGeometry(); g.setAttribute('position', b.attributes.position); g.setAttribute('uv', b.attributes.uv); g.setIndex(b.index); g.instanceCount = n; g.boundingSphere = new THREE.Sphere(new THREE.Vector3(), 1e4); return g; };
/** 1 on the floor, 0 a few fingers above it and on everything that stands upright: boots and skirts stay clean */
export const onFloor = (y: N): N => smoothstep(.12, .05, y).mul(smoothstep(-.4, -.15, y)).mul(smoothstep(.55, .85, abs(normalize(cross(dFdx(sceneWorldPosition), dFdy(sceneWorldPosition))).y)));

const IMPACTS = 6, LIFE = 13;
/** The cracks around him while he roars, in seconds since the gesture began (the times of his clip): his voice breaks out, and it is over. How far they reach, metres */
const ROAR = { voice: .73, end: 1.95, gone: 5.5, radius: 4.4 };
export class Impacts {
  readonly mesh: THREE.Mesh; /** The retro look draws its own picture from the first COUNT of the list. One more follows, the cracks of the roar */ readonly data: N; static COUNT = IMPACTS; static LIFE = LIFE; private arr = new Float32Array((IMPACTS + 1) * 8); private attr: THREE.BufferAttribute; private i = 0; private until = -1;
  /** the roar: how far its cracks are open, their heat, the first white, how much of it is still there */ private uRoar: N = uniform(new THREE.Vector4()); private roarAge = -1;
  constructor(private ctx: Ctx, t: SoulsTextures) {
    const data: N = (this.data = attributeArray(this.arr, 'vec4')); this.attr = data.value; this.attr.setUsage(THREE.DynamicDrawUsage); this.clear(); const vA: N = varying(vec4(0), 'vImA'), vB: N = varying(vec4(0), 'vImB');
    const position = Fn(() => { const a = data.element(instanceIndex.mul(2)).toVar(), b = data.element(instanceIndex.mul(2).add(1)).toVar(), q = positionGeometry, on = ctx.time.sub(a.w).lessThan(LIFE).and(ctx.time.greaterThanEqual(a.w)); vA.assign(vec4(a.xy, a.z, ctx.time.sub(a.w))); vB.assign(b); return select(on, vec3(a.x.add(q.x.mul(a.z)), q.y.mul(.7), a.y.add(q.z.mul(a.z))), vec3(0, -900, 0)); })();
    const rgba = Fn(() => {
      const p = sceneWorldPosition.toVar(), R = vA.z.toVar(), age = vA.w.toVar(), power = vB.y.toVar(), roar = power.greaterThan(2.5).toVar(), blow = select(roar, float(0), float(1)).toVar(), l = p.xz.sub(vA.xy).div(R).toVar(), r = length(l).toVar(); Discard(r.greaterThan(1)); const cs = cos(vB.x), sn = sin(vB.x), q = vec2(l.x.mul(cs).sub(l.y.mul(sn)), l.x.mul(sn).add(l.y.mul(cs))).toVar(), st = q.mul(.5).add(.5).toVar();
      const field = (s: N): N => mix(texture(t.cracksA, s).level(0), texture(t.cracksB, s).level(0), vB.z), n = texture(t.noise, p.xz.mul(.42)).toVar(), n2 = texture(t.noise, p.xz.mul(1.7)).toVar();
      // in the instant of the blow the stone around the crater is already open: the hit-stop holds this picture. From there the cracks run outwards
      const top = field(st).toVar(), front = select(roar, this.uRoar.x.mul(1.08), age.div(float(.17).mul(power.mul(.35).add(.65))).add(.34)).toVar(), reached = smoothstep(top.y.sub(.03), top.y.add(.05), front).toVar();
      // it cools from the rim towards the middle, unevenly, like a poured casting
      const hold = mix(6.6, 2.2, smoothstep(.05, .95, r)).mul(n.x.mul(.75).add(.55)).mul(power.mul(.35).add(.65)), heat = select(roar, this.uRoar.y.mul(n.x.mul(.5).add(.62)).mul(smoothstep(1.05, .25, r)), pow(clamp(float(1).sub(age.div(hold)), 0, 1), 1.65).mul(.86).add(exp(age.mul(-3.2)).mul(.24))).toVar(), flash = select(roar, this.uRoar.z, exp(age.mul(-7))).toVar(), breathe = sin(ctx.time.mul(5).add(n.x.mul(9))).mul(.06).add(1);
      // the crack has depth: its floor is seen through the opening, shifted by the view
      const V = normalize(cameraPosition.sub(p)).toVar(), shift = V.xz.div(max(V.y, .25)).mul(-.055).div(R).toVar(), sh = vec2(shift.x.mul(cs).sub(shift.y.mul(sn)), shift.x.mul(sn).add(shift.y.mul(cs))).mul(.5), deep = field(st.add(sh)).toVar();
      const EDGE = .872, open = smoothstep(EDGE - .02, EDGE + .02, top.x).mul(reached).toVar(), bed = smoothstep(EDGE - .07, EDGE + .05, deep.x), near = pow(clamp(top.x.div(EDGE), 0, 1), 5).mul(reached).toVar();
      // What cools gets narrow: the glow draws back from the edges to a thin red thread at the bottom of the crack. It never breaks up into bright patches with an outline
      const cold = smoothstep(.62, .04, heat).toVar(), line = mix(float(EDGE - .02), float(.965), cold), soft = mix(float(.02), float(.075), cold), thread = smoothstep(line.sub(soft), line.add(soft), mix(top.x, deep.x, .4)).toVar();
      const melt = goldHeat(heat.mul(n2.x.mul(.35).add(.8)).mul(mix(float(1), thread, cold)).add(flash.mul(.35))).mul(breathe).mul(bed.mul(.9).add(.1)).mul(open).mul(mix(float(1), thread, cold)).mul(.85), bleed = vec3(1, .42, .07).mul(near.mul(near)).mul(heat.mul(heat)).mul(1.5).add(vec3(1, .62, .2).mul(near).mul(flash).mul(2.4));
      // scorched stone, darkest along the cracks and under the blow
      const fade = select(roar, this.uRoar.w, smoothstep(LIFE, LIFE - 3.5, age)).toVar(), soot = max(near.mul(.72), smoothstep(.62, .0, r.add(n.x.mul(.35)).sub(.1)).mul(.55).mul(blow)).mul(smoothstep(0, .12, age)).toVar(), black = max(open.mul(.93), soot).mul(fade).toVar();
      // a glowing patch where the head struck, with the grain of the stone in it
      const patch = smoothstep(.34, .0, r.add(n.y.mul(.14)).sub(.05)).mul(clamp(float(1).sub(age.div(1.15)), 0, 1)).mul(blow).toVar(), ember = goldHeat(patch.mul(n2.x.mul(.7).add(.45)).mul(.92)).mul(.55);
      // runes light up one after the other, stand for a moment, and crumble
      const rs = q.mul(.5 / .94).add(.5), ru = texture(t.runes, rs).toVar(), inside = step1(rs), order = ru.y.mul(.32), born = smoothstep(order.add(.05), order.add(.11), age), die = smoothstep(n2.y.mul(1.5).add(1.35), n2.y.mul(1.5).add(2.15), age).oneMinus(), wake = exp(max(age.sub(order).sub(.08), 0).mul(-6)), stroke = smoothstep(.80, .85, ru.x), halo = pow(clamp(ru.x.div(.84), 0, 1), 3.2);
      const lit = born.mul(die).mul(inside).mul(vB.w).toVar(), rune = goldHeat(stroke.mul(mix(.47, 1.0, wake)).mul(n2.x.mul(.3).add(.8))).mul(lit).mul(.8).add(vec3(1, .5, .12).mul(halo.mul(halo)).mul(lit).mul(wake.mul(.9).add(.2)));
      const g = onFloor(p.y).mul(smoothstep(1, .93, r)); return vec4(melt.mul(fade).add(bleed.mul(fade)).add(ember).add(rune), black.mul(.9)).mul(g);
    })();
    this.mesh = soulsOnly(fxMesh('impacts', boxes(IMPACTS + 1), fxMaterial('impacts', rgba, position, { side: THREE.BackSide, depthTest: false, react: .25 }), ORDER.decal));
  }
  private set(i: number, x: number, z: number, radius: number, power: number, runes: number) { const o = i * 8, s = this.arr; s[o] = x; s[o + 1] = z; s[o + 2] = radius; s[o + 3] = this.ctx.t; s[o + 4] = rng.f() * 6.283; s[o + 5] = power; s[o + 6] = rng.f() < .5 ? 0 : 1; s[o + 7] = runes; touch(this.attr, o, 8); this.until = this.ctx.t + LIFE; }
  /** x, z, radius of the crack field, strength 0..1, with or without the circle of runes */
  add(x: number, z: number, radius: number, power: number, runes: number) { this.set(this.i, x, z, radius, power, runes); this.i = (this.i + 1) % IMPACTS; }
  /** He draws himself up to roar: gold creeps into the joints under his feet, and his voice tears them open */
  roar(x: number, z: number) { this.set(IMPACTS, x, z, ROAR.radius, 3, 0); this.roarAge = 0; }
  /** `fury`: 0..1, how loud he is */
  update(dt: number, fury: number) {
    this.mesh.visible = this.ctx.t < this.until || this.ctx.world.flow === 'loading'; if (this.roarAge < 0) return; const t = (this.roarAge += dt), v = t - ROAR.voice, after = Math.max(0, t - ROAR.end);
    (this.uRoar.value as THREE.Vector4).set(.42 * smooth(0, ROAR.voice, t) + .58 * smooth(0, .34, v), v < 0 ? .5 * fury : Math.max(.62 * fury, .55 * Math.exp(-after * 1.5)), v < 0 ? 0 : Math.exp(-v * 6), 1 - smooth(ROAR.gone - 2, ROAR.gone, t));
    if (t > ROAR.gone) { this.roarAge = -1; this.arr[IMPACTS * 8 + 3] = -100; touch(this.attr, IMPACTS * 8, 8); }
  }
  clear() { for (let i = 0; i <= IMPACTS; i++) { this.arr[i * 8 + 3] = -100; this.arr[i * 8 + 2] = .01; } touch(this.attr, 0, this.arr.length); this.until = this.roarAge = -1; }
}
const step1 = (s: N): N => select(s.x.greaterThan(0).and(s.x.lessThan(1)).and(s.y.greaterThan(0)).and(s.y.lessThan(1)), float(1), float(0));

const SEGS = 96, SCAR = 5.5, HALF = .3;
/** both ends of a furrow run to a point over this length, m */
const TAPER = .22;
/** the furrow the mace ploughs when he drags it: liquid gold that is dark red after a second and leaves a black groove */
export class Scar {
  readonly mesh: THREE.Mesh; /** x, z, -, time of the start of a piece, then the same for its end. The retro look reads it too */ readonly data: N; static COUNT = SEGS; static LIFE = SCAR; private arr = new Float32Array(SEGS * 8); private attr: THREE.BufferAttribute;
  /** direction of the furrow at both joints of a piece (radians), so that neighbours meet without a gap, and its width there, 0..1 */ private joint = new Float32Array(SEGS * 4); private jointAttr: THREE.BufferAttribute;
  /** 1 = as hot as it is, 0 = gone */ private uHot: N = uniform(1); private dying = false; private i = 0; private until = -1; private last = new THREE.Vector3(); private on = false; private t0 = 0; /** metres since the head touched down, and the heading of the last piece */ private way = 0; private turn = 0;
  constructor(private ctx: Ctx, t: SoulsTextures) {
    const data: N = (this.data = attributeArray(this.arr, 'vec4')), joint: N = attributeArray(this.joint, 'vec4'); this.attr = data.value; this.attr.setUsage(THREE.DynamicDrawUsage); this.jointAttr = joint.value; this.jointAttr.setUsage(THREE.DynamicDrawUsage); this.clear(); const vA: N = varying(vec4(0), 'vScA'), vB: N = varying(vec4(0), 'vScB'), vJ: N = varying(vec4(0), 'vScJ');
    const position = Fn(() => { const a = data.element(instanceIndex.mul(2)).toVar(), b = data.element(instanceIndex.mul(2).add(1)).toVar(), q = positionGeometry, d = b.xy.sub(a.xy).toVar(), L = max(length(d), 1e-3).toVar(), u = d.div(L).toVar(), c = a.xy.add(b.xy).mul(.5), along = q.x.mul(L.mul(.5).add(HALF * .5)), side = q.z.mul(HALF); vA.assign(a); vB.assign(b); vJ.assign(joint.element(instanceIndex)); const xz = c.add(u.mul(along)).add(vec2(u.y.negate(), u.x).mul(side)); return select(ctx.time.sub(b.w).lessThan(SCAR).and(ctx.time.greaterThanEqual(a.w)), vec3(xz.x, q.y.mul(.6), xz.y), vec3(0, -900, 0)); })();
    const rgba = Fn(() => {
      const p = sceneWorldPosition.toVar(), a = vA, b = vB, d = b.xy.sub(a.xy).toVar(), L = max(length(d), 1e-3).toVar(), u = d.div(L).toVar(), e = p.xz.sub(a.xy).toVar(), f = p.xz.sub(b.xy).toVar(), s = clamp(dot(e, u).div(L), 0, 1).toVar();
      Discard(e.x.mul(cos(vJ.x)).add(e.y.mul(sin(vJ.x))).lessThan(0).or(f.x.mul(cos(vJ.y)).add(f.y.mul(sin(vJ.y))).greaterThanEqual(0)));
      const age = ctx.time.sub(mix(a.w, b.w, s)).toVar(), k = mix(vJ.z, vJ.w, s).toVar(), n = texture(t.noise, p.xz.mul(1.1)).toVar(), n2 = texture(t.noise, p.xz.mul(3.7)).toVar(), w = n.x.sub(.5).mul(.05).add(n2.x.sub(.5).mul(.035)), x = abs(e.x.mul(u.y.negate()).add(e.y.mul(u.x)).add(w)).toVar(), wide = n.y.mul(.045).add(.035).mul(k).add(1e-4).toVar();
      // pale gold where the iron is, orange behind it, dark red after a second. The rim cools first, a last thread glows at the bottom
      const across = x.div(wide).toVar(), heat = clamp(exp(age.mul(n.x.mul(.9).add(1.5)).negate()).mul(1.12).sub(.10), 0, 1.02).mul(this.uHot).toVar(), core = smoothstep(1, .45, across.add(age.mul(.35))).toVar(), glow = exp(x.div(k.add(.05)).mul(-15)).mul(k).toVar();
      const hot = goldHeat(heat.mul(n2.z.mul(.32).add(.80)).sub(across.mul(across).mul(.22))).mul(core).mul(.72), bleed = vec3(1, .38, .06).mul(glow).mul(heat.mul(heat)).mul(.75);
      const black = max(smoothstep(1.25, .6, across).mul(.85), smoothstep(.17, .02, x.add(n.x.mul(.06))).mul(.42)).mul(smoothstep(0, .35, k)).mul(smoothstep(SCAR, SCAR - 2, age)); return vec4(hot.add(bleed), black.mul(.9).mul(this.uHot.mul(.4).add(.6))).mul(onFloor(p.y)); })();
    this.mesh = soulsOnly(fxMesh('scar', boxes(SEGS), fxMaterial('scar', rgba, position, { side: THREE.BackSide, depthTest: false, react: .25 }), ORDER.decal));
  }
  /** feed the point of contact every frame; pass false when the mace is in the air */
  update(dt: number, touching: boolean, p: THREE.Vector3) {
    this.mesh.visible = this.ctx.t < this.until || this.ctx.world.flow === 'loading'; if (this.dying) this.uHot.value = Math.max(0, this.uHot.value - dt * 2);
    if (!touching) { if (this.on) this.lift(); this.on = false; return; } const now = this.ctx.t; if (!this.on) { this.on = true; this.last.copy(p); this.t0 = now; this.way = 0; return; }
    const x = p.x - this.last.x, z = p.z - this.last.z, d = hyp(x, z); if (d < .1) return; if (d > 1.5) { this.last.copy(p); this.t0 = now; this.way = 0; return; }
    const i = this.i, o = i * 8, j = i * 4, s = this.arr, J = this.joint; this.i = (i + 1) % SEGS; let turn = Math.atan2(z, x);
    if (this.way > 0) { const was = (i + SEGS - 1) % SEGS * 4; turn = this.turn + Math.atan2(Math.sin(turn - this.turn), Math.cos(turn - this.turn)); J[j] = J[was + 1] = (turn + this.turn) * .5; touch(this.jointAttr, was, 4); } else J[j] = turn;
    J[j + 1] = turn; J[j + 2] = Math.min(1, this.way / TAPER); this.way += d; J[j + 3] = Math.min(1, this.way / TAPER); this.turn = turn; touch(this.jointAttr, j, 4);
    s[o] = this.last.x; s[o + 1] = this.last.z; s[o + 3] = this.t0; s[o + 4] = p.x; s[o + 5] = p.z; s[o + 7] = now; touch(this.attr, o, 8); this.last.copy(p); this.t0 = now; this.until = now + SCAR;
  }
  /** the head leaves the floor: what it ploughed last runs out into a point */
  private lift() {
    let left = 0, i = this.i; const J = this.joint, s = this.arr; for (let way = this.way; way > 1e-3 && left < TAPER;) { i = (i + SEGS - 1) % SEGS; const o = i * 8, j = i * 4, d = hyp(s[o + 4] - s[o], s[o + 5] - s[o + 1]); J[j + 3] = Math.min(J[j + 3], left / TAPER); left += d; way -= d; J[j + 2] = Math.min(J[j + 2], left / TAPER); touch(this.jointAttr, j, 4); }
  }
  /** the fire in it dies with him */
  die() { this.dying = true; }
  clear() { for (let i = 0; i < SEGS; i++) this.arr[i * 8 + 3] = this.arr[i * 8 + 7] = -100; touch(this.attr, 0, this.arr.length); this.on = this.dying = false; this.uHot.value = 1; this.until = -1; }
}

/** the wave: a hard bright front exactly on the damage radius, a band of torn light behind it, and a low curtain of golden fire that stands on the front */
export class Shockwave {
  readonly floor: THREE.Mesh; readonly curtain: THREE.Mesh; /** x, z, radius, height 0..1 */ readonly uC: N = uniform(new THREE.Vector4(0, 0, 0, 0)); /** strength */ readonly uK: N = uniform(0);
  constructor(private ctx: Ctx, t: SoulsTextures, height: number) {
    const fpos = Fn(() => { const q = positionGeometry, R = this.uC.z.add(.9); return select(this.uK.greaterThan(.001), vec3(this.uC.x.add(q.x.mul(R)), q.y.mul(.7), this.uC.y.add(q.z.mul(R))), vec3(0, -900, 0)); })();
    const frgba = Fn(() => {
      const p = sceneWorldPosition.toVar(), e = p.xz.sub(this.uC.xy).toVar(), r = length(e).toVar(), d = r.sub(this.uC.z).toVar(); Discard(d.greaterThan(.8).or(d.lessThan(-3.4))); const a = atan(e.y, e.x).div(6.28318).toVar(), R = this.uC.z.toVar(), back = d.negate().toVar();
      const n1 = texture(t.noise, vec2(a.mul(9), r.mul(.16).sub(ctx.time.mul(.5)))).level(0).toVar(), n2 = texture(t.noise, p.xz.mul(.55)).level(0).toVar(), n3 = texture(t.noise, vec2(a.mul(23), r.mul(.45))).level(0).toVar();
      const w = n1.x.sub(.5).mul(.12), x = d.add(w).toVar(), line = exp(x.mul(x).mul(-190)).toVar(), lip = exp(abs(d).mul(-7)).mul(.55), len = float(2.6).mul(clamp(R.div(3.2), .25, 1)).toVar(), tr = clamp(back.div(len), 0, 1).toVar(), tear = smoothstep(tr.mul(.9), tr.mul(.9).add(.28), n1.z.mul(.6).add(n3.z.mul(.4))).mul(smoothstep(0, .08, back)).mul(float(1).sub(tr)).toVar();
      // hot veins stay in the joints of the stone for a moment
      const vein = smoothstep(.72, .93, n2.z).mul(smoothstep(0, .2, back)).mul(float(1).sub(tr)).mul(1.3);
      const c = goldHeat(line.mul(1.08)).add(vec3(1, .6, .17).mul(lip).mul(1.6)).add(goldHeat(tear.mul(.66)).mul(.42)).add(goldHeat(vein.mul(.6)).mul(.35)); return vec4(c, tear.mul(.3)).mul(this.uK).mul(onFloor(p.y)); })();
    this.floor = soulsOnly(fxMesh('shock_floor', boxes(1), fxMaterial('shock_floor', frgba, fpos, { side: THREE.BackSide, depthTest: false, react: .5 }), ORDER.decal + 1));
    const vU: N = varying(vec4(0), 'vShU'), vP: N = varying(vec3(0), 'vShP');
    const cpos = Fn(() => { const u = positionGeometry.x.toVar(), v = positionGeometry.y.toVar(), a = u.mul(6.283185).toVar(), dir = vec3(cos(a), 0, sin(a)).toVar(), n = texture(t.noise, vec2(u.mul(7), ctx.time.mul(.9))).level(2).x, h = float(height).mul(n.mul(.55).add(.75)).mul(this.uC.w), R = this.uC.z.sub(v.mul(v).mul(.42)).add(sin(v.mul(3.1)).mul(.07)); const p = vec3(this.uC.x, 0, this.uC.y).add(dir.mul(R)).add(vec3(0, v.mul(h).add(.01), 0)).toVar(); vU.assign(vec4(u, v, this.uC.z, n)); vP.assign(dir); return select(this.uK.greaterThan(.001), p, vec3(0, -900, 0)); })();
    const crgba = Fn(() => {
      const u = vU.x, v = vU.y.toVar(), n1 = texture(t.noise, vec2(u.mul(11), v.mul(.34).sub(ctx.time.mul(1.5)))).toVar(), n2 = texture(t.noise, vec2(u.mul(27), v.mul(.62).sub(ctx.time.mul(2.4)))).toVar(), n = n1.x.mul(.45).add(n1.z.mul(.2)).add(n2.x.mul(.35));
      const e = v.mul(.95).add(.02).toVar(), f = smoothstep(e, e.add(.3), n.add(.13)).toVar(), /* while it is still a small ring around the crater its foot would close to a white bowl */ root = exp(v.mul(-9)).mul(mix(.12, 1, smoothstep(.6, 2.6, vU.z))).toVar(), facing = mix(.05, 1, smoothstep(.02, .5, abs(dot(normalize(vP), normalize(cameraPosition.sub(positionWorld).mul(vec3(1, 0, 1))))))); /* where the wall is seen edge on it melts away, the line on the floor closes the ring */ const heat = f.mul(float(1).sub(v.mul(.62))).add(root.mul(.35));
      return vec4(goldHeat(heat.mul(.8)).mul(.42).add(vec3(1, .62, .2).mul(root).mul(1.1)), f.mul(.14).mul(float(1).sub(v))).mul(this.uK).mul(facing).mul(softFade(.22)).mul(smoothstep(1, .82, v)); })();
    this.curtain = soulsOnly(fxMesh('shock_curtain', grid(160, 6), fxMaterial('shock_curtain', crgba, cpos, { react: .5 }), ORDER.glow));
  }
  update() {
    const list = this.ctx.world.combat?.shockwaves; let s = null; if (list) for (const x of list) if (x.alive && (!s || x.age < s.age)) s = x; const on = !!s || this.ctx.world.flow === 'loading'; this.floor.visible = this.curtain.visible = on || this.uK.value > .001; if (!s) { this.uK.value = Math.max(0, this.uK.value - .12); return; }
    const k = s.radius / s.maxRadius, v = this.uC.value as THREE.Vector4; v.set(s.center.x, s.center.z, s.radius, 1 - k * .35); this.uK.value = Math.min(1, s.age * 14) * (1 - Math.pow(k, 5) * .75);
  }
}
