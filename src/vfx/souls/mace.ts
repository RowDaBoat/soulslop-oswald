/** Oswald's mace: a living golden aura, a molten wake when it swings, sparks and a scar when it drags. */
import * as THREE from 'three/webgpu';
import { mergeVertices } from 'three/addons/utils/BufferGeometryUtils.js';
import { MeshoptSimplifier } from 'three/addons/libs/meshopt_simplifier.module.js';
import { ORDER, sceneWorldPosition, soulsOnly, softFade } from '../../render/api';
import { noiseFrame } from '../../render/view';
import { abs, atan, cameraPosition, clamp, cross, dot, exp, float, Fn, fract, If, instanceIndex, length, log2, max, min, mix, normalGeometry, normalize, positionGeometry, positionWorld, pow, smoothstep, sqrt, texture, uniform, varying, vec2, vec3, vec4, N } from '../core/tsl';
import { beforeKnight, camRight, camUp, fxMaterial } from '../core/blend';
import type { Ctx } from '../core/ctx';
import type { Rig } from '../core/rig';
import { Ribbon } from '../core/ribbon';
import { hyp, fxMesh, quads, randDir, rng } from '../core/util';
import { GOLD, goldHeat } from './gold';
import type { Smoke } from './smoke';
import { K, Sparks } from './sparks';

const SHELLS = 11, FACES = 1500;
/** The wake: seconds a piece of it burns, what every metre between it and the mace takes off that (so it goes out from its far end), the radius of the head across the haft, metres */
const LIFE = .42, WAY = .07, WIDE = .30;
/** a metre downwards counts for so many more: an overhead blow comes straight at the lens, and its fire would stand in the picture as a cord from the vault to the floor */
const FALL = 2;
/** has to be there before the first `bind` */
export const simplifierReady: Promise<void> = MeshoptSimplifier.ready;

/** The mace mesh as it is in the hand: every vertex in the space of the socket, welded, with smooth normals, so that the shells do not tear at the edges.
 *  The rivets and grooves are left out: nobody sees them in a flame, and eleven shells of the full mesh have more triangles than pixels. */
function socketGeometry(root: THREE.Object3D, socket: THREE.Object3D, match: RegExp): THREE.BufferGeometry | null {
  root.updateMatrixWorld(true); const inv = socket.matrixWorld.clone().invert(), v = new THREE.Vector3(), pos: number[] = [];
  const isPart = (o: THREE.Object3D | null): boolean => !!o && (match.test(o.name) || (o !== root && isPart(o.parent)));
  root.traverse(o => { const m = o as THREE.SkinnedMesh; if (!m.isMesh || !isPart(m)) return; const g = m.geometry, n = g.index ? g.index.count : g.attributes.position.count; for (let i = 0; i < n; i++) { m.getVertexPosition(g.index ? g.index.getX(i) : i, v); v.applyMatrix4(m.matrixWorld).applyMatrix4(inv); pos.push(v.x, v.y, v.z); } });
  if (!pos.length) return null; const g0 = new THREE.BufferGeometry(); g0.setAttribute('position', new THREE.BufferAttribute(new Float32Array(pos), 3)); let g = mergeVertices(g0, 1.5e-3);
  if (g.index!.count > FACES * 3) { const few = MeshoptSimplifier.simplify(new Uint32Array(g.index!.array), g.attributes.position.array as Float32Array, 3, FACES * 3, .06, ['Prune'])[0]; g.setIndex(new THREE.BufferAttribute(few, 1)); g = mergeVertices(g.toNonIndexed(), 1.5e-3); }
  g.computeVertexNormals(); return g;
}

const SCRAPE = { speed: 3, angle: .75, life: .75, size: .0055, r: 11, g: 6.4, b: 1.8, spread: .16, bounce: .5, stretch: .02 }, GRIT = { spread: .15, size: .55, grow: 2.2, life: 1.1, up: .35, out: .3, r: .36, g: .33, b: .29, alpha: .4 };

export class MaceFx {
  readonly aura: THREE.Mesh; readonly halo: THREE.Mesh; readonly trail: THREE.Mesh; readonly ribbon = new Ribbon(52, 6, 8); private uM: N = uniform(new THREE.Matrix4()); private uInv: N = uniform(new THREE.Matrix4()); private uVel: N = uniform(new THREE.Vector3()); private uI: N = uniform(0); private uHead: N = uniform(new THREE.Vector3()); /** what the wind-up adds to the light around the head */ private uGather: N = uniform(0); private uWay: N = uniform(new THREE.Vector2()); private shells = new THREE.InstancedBufferGeometry(); private bound: unknown = null;
  private acc = 0; private acc2 = 0; private acc3 = 0; private beat = 0; private swell = 0; /** how fast the fire behind the head still runs and how far it has run on alone, m/s and m */ private rush = 0; private over = 0; private a = new THREE.Vector3(); private b = new THREE.Vector3(); private d = new THREE.Vector3(); private back = new THREE.Vector3(); private wasTele: unknown = null; readonly contact = new THREE.Vector3(); scraping = 0;
  constructor(private ctx: Ctx, private rig: Rig, private sparks: Sparks, private dust: Smoke, noise: THREE.Texture, flow: THREE.Texture) {
    /* What stands behind the fire: 1 = the flanges or the spike, 0 = the core between them, or something that is not the mace. Fire is hardly drawn over the iron, so that stays black in every picture and the flames stand round it and in it.
       Measured in the space of the hand: the head sits at .9 to 1.45 along the haft, the core is .05 thick, the flanges reach out to .19 */
    const iron = Fn(() => { const p = this.uInv.mul(vec4(sceneWorldPosition, 1)).xyz.toVar(), r = length(p.xz).toVar(); return max(smoothstep(.042, .075, r), smoothstep(1.33, 1.40, p.y)).mul(smoothstep(.23, .20, r)).mul(smoothstep(.86, .90, p.y)).mul(smoothstep(1.60, 1.56, p.y)); });
    /* the aura: shells of the real mesh, each a bit further out, eaten away by rising noise. They lag a little behind the movement. Their heights change with every frame and the temporal filter makes one body of them: standing still they are stairs of light */
    const h = float(instanceIndex).add(fract(noiseFrame.mul(.61803399).add(.5))).div(SHELLS).toVar(), vL: N = varying(vec4(0), 'vMaL'), vN: N = varying(vec4(0), 'vMaN'), vLod: N = varying(float(0), 'vMaD');
    const apos = Fn(() => { const hh = h.toVar(), w = this.uM.mul(vec4(positionGeometry, 1)).xyz.toVar(), n = normalize(this.uM.mul(vec4(normalGeometry, 0)).xyz).toVar(), head = smoothstep(.55, 1.0, positionGeometry.y).toVar(), reach = mix(.05, .27, head).mul(this.uI.mul(.35).add(.65)).toVar();
      const q = positionGeometry.xz.mul(2.1).add(positionGeometry.y.mul(1.3)).add(vec2(ctx.time.mul(.35), ctx.time.mul(-.55))), wob = texture(flow, q).level(0).xy.mul(2).sub(1).toVar();
      w.addAssign(n.mul(hh.mul(reach))); w.addAssign(vec3(wob.x, 0, wob.y).mul(hh.mul(reach).mul(.7))); w.y.addAssign(hh.mul(hh).mul(reach).mul(1.15)); w.subAssign(this.uVel.mul(hh.mul(.016)).mul(head.mul(.8).add(.2)));
      vL.assign(vec4(positionGeometry, hh)); vN.assign(vec4(n, head)); vLod.assign(clamp(log2(cameraPosition.sub(w).length().mul(.35)), 0, 4)); return w; })();
    const argb = Fn(() => { const hh = vL.w.toVar(), head = vN.w, q = positionWorld.sub(this.uHead).toVar(), u = dot(q, camRight).toVar(), v = q.y.toVar();
      // the flames rise in the room, however he holds the mace, and all shells cut the same tongues out of the air
      const n1 = texture(noise, vec2(u.mul(.62).add(hh.mul(.05)), v.mul(.36).sub(ctx.time.mul(.52)))).level(vLod), n2 = texture(noise, vec2(u.mul(1.5).add(.3).sub(hh.mul(.09)), v.mul(.82).sub(ctx.time.mul(1.15)))).level(vLod.add(1)), n = n1.x.mul(.34).add(n1.z.mul(.26)).add(n2.z.mul(.28)).add(n2.x.mul(.12)).toVar();
      const e = hh.mul(.62).add(.24).toVar(), dens = smoothstep(e, e.add(.20), n.add(this.uI.mul(.07))).toVar(), out = vec3(0).toVar();
      If(dens.greaterThan(.004), () => {
        const facing = abs(dot(normalize(vN.xyz), normalize(cameraPosition.sub(positionWorld)))).toVar(), veil = mix(float(1), smoothstep(.0, .62, facing), hh.mul(.75).add(.25)), away = mix(1, .3, smoothstep(.10, .62, facing).mul(float(1).sub(hh.mul(.6)))), heat = dens.mul(pow(max(float(1).sub(hh), .001), .6).mul(1.06)).mul(veil).mul(away); // every shell fades at its own outline and the last one is nothing, so they melt into one body and no edge of the mesh shows in the flames
        out.assign(goldHeat(heat.mul(this.uI.mul(.22).add(.66))).mul(this.uI).mul(mix(.16, 1, head)).mul(1.1 / SHELLS).mul(iron().mul(-.97).add(1)).mul(smoothstep(.45, 1.5, cameraPosition.sub(positionWorld).length())).mul(beforeKnight(positionWorld, .08)).mul(softFade(.08)));
      });
      return vec4(out, 0); })();
    this.shells.instanceCount = SHELLS; this.shells.boundingSphere = new THREE.Sphere(new THREE.Vector3(), 1e4); const ph = new THREE.IcosahedronGeometry(.12, 2); ph.translate(0, 1.15, 0); this.useGeometry(ph);
    this.aura = soulsOnly(fxMesh('mace_aura', this.shells, fxMaterial('mace_aura', argb, apos, { side: THREE.FrontSide, react: .1 }), ORDER.glow));
    /* a soft light in the air around the head. It swells while he winds up and stays with the mace, wherever that goes */
    const hq = positionGeometry.xy.mul(2), hpos = this.uHead.add(camRight.mul(hq.x).add(camUp.mul(hq.y)).mul(1.25));
    const hrgb = Fn(() => { const q = varying(positionGeometry.xy.mul(2)), r = length(q).toVar(), a = atan(q.y, q.x).div(6.2832), n = texture(noise, vec2(a.mul(3), r.mul(.35).sub(ctx.time.mul(.28)))).level(0), g = exp(r.mul(r).mul(-7)).mul(.2).add(exp(r.mul(-4.4)).mul(.16).mul(n.z.add(.35))).mul(smoothstep(1, .6, r)); return vec4(vec3(1, .58, .16).mul(g).mul(this.uI.add(this.uGather)).mul(iron().mul(-.95).add(1)).mul(beforeKnight(positionWorld, .2)).mul(softFade(.5)), 0); })();
    this.halo = soulsOnly(fxMesh('mace_halo', quads(1), fxMaterial('mace_halo', hrgb, hpos, { react: .1 }), ORDER.glow));

    /* The wake: fire torn off the head. It is the body the head sweeps out, a hose of flame that always turns its full width to the lens. A flat band behind the haft would be seen from its edge in every overhead blow and hang there as a cord.
       It begins round at the head, both ends of a blow run to a point, and it burns away from its far end back to the mace */
    const vA: N = varying(vec4(0), 'vMtA'), vB: N = varying(vec3(0), 'vMtB');
    const tpos = Fn(() => {
      const c = this.ribbon.curve(), y = positionGeometry.y.sub(.5).mul(2).toVar(), far = max(this.uWay.x.sub(c.way), 0).toVar(), a = ctx.time.sub(c.t).add(far.add(this.uWay.y.sub(c.own)).mul(WAY)).div(LIFE).toVar(), p = c.a.add(c.b).mul(.5).toVar(), half = c.b.sub(c.a).mul(.5), side = normalize(cross(c.run, cameraPosition.sub(p)).add(camRight.mul(1e-4))).toVar();
      const long = dot(half, side), cap = clamp(far.div(WIDE * 1.6), 0, 1).toVar(), wide = sqrt(long.mul(long).add(WIDE * WIDE)).mul(sqrt(cap.mul(cap.oneMinus().add(1)))).mul(smoothstep(0, .55, c.k)).mul(a.mul(.55).add(.95)).mul(smoothstep(1.15, .55, a).mul(.75).add(.25)).toVar();
      p.addAssign(side.mul(y.mul(wide)));
      // the older it is the more it belongs to the air: it rises and curls. Only the broad eddies move it, small ones would break it into a zigzag
      const f1 = texture(flow, p.xz.mul(.33).add(ctx.time.mul(.07))).level(5).xy.mul(2).sub(1), f2 = texture(flow, p.xy.mul(.5).sub(ctx.time.mul(.11))).level(5).xy.mul(2).sub(1), k = pow(clamp(a, 0, 1.4), 1.4).mul(.34); p.addAssign(vec3(f1.x.add(f2.x), f2.y.add(.7), f1.y).mul(k));
      vA.assign(vec4(a, y, c.k, c.way)); vB.assign(vec3(c.t, far, wide)); return p; })();
    const trgb = Fn(() => {
      const a = vA.x.toVar(), y = vA.y.toVar(), k = vA.z, way = vA.w.toVar(), t = vB.x.toVar(), life = clamp(float(1).sub(a), 0, 1).toVar(), y2 = y.mul(y).toVar();
      // strands of molten gold in a body of fire. Both lie along the way of the head, measured in metres, so they are the same fire in a slow drag and in the fastest blow. It holds its light for a while and is then eaten, from its edges and from its far end
      const n1 = texture(noise, vec2(way.mul(.15), y.mul(.30).add(t.mul(.15)))).toVar(), warp = n1.x.sub(.5).mul(.16), n2 = texture(noise, vec2(way.mul(.055).add(.31), y.mul(.52).add(.37).add(warp))).z.toVar(), n3 = texture(noise, vec2(way.mul(.46).sub(ctx.time.mul(.4)), y.mul(.85).sub(ctx.time.mul(.55)))).x;
      const n = n1.x.mul(.34).add(n1.z.mul(.20)).add(n2.mul(.24)).add(n3.mul(.22)).toVar(), eat = pow(a, 1.7).mul(1.02).add(y2.mul(.50)).sub(.10).toVar(), dens = smoothstep(eat, eat.add(.26), n).toVar(), strand = n2.mul(n2).toVar(), lead = exp(vB.y.mul(-1.3)).toVar();
      const heat = dens.mul(life.mul(.16).add(.12).add(strand.mul(life.mul(.35).add(.35))).add(lead.mul(.22))).mul(exp(y2.mul(-.9))).mul(smoothstep(0, .4, life)), body = dens.mul(max(smoothstep(0, .35, a).mul(.42), lead.mul(.5))).mul(life).mul(y2.oneMinus());
      return vec4(goldHeat(heat).mul(.42), body).mul(smoothstep(1, .55, abs(y))).mul(min(k, 1.3)).mul(iron().mul(-.92).add(1)).mul(beforeKnight(positionWorld, .25)).mul(softFade(.25)); })();
    this.trail = soulsOnly(fxMesh('mace_trail', this.ribbon.geometry, fxMaterial('mace_trail', trgb, tpos, { react: .5 }), ORDER.trail));
  }
  private useGeometry(g: THREE.BufferGeometry) { this.shells.setAttribute('position', g.attributes.position); this.shells.setAttribute('normal', g.attributes.normal); this.shells.setIndex(g.index); }
  /** takes the shape of the real mace once the character is there. Called before the shaders are compiled, so the first fight frame has everything */
  bind() { const o = this.ctx.world.boss?.character; if (!o || this.bound === o) return; this.bound = o; const s = o.bones.weapon_r; if (!s) return; const g = socketGeometry(o.root, s, /^mace/i); if (g) this.useGeometry(g); }

  update(dt: number) {
    const { rig, ctx, sparks } = this; if (!rig.ready) return; this.bind(); const m = rig.mace, o = ctx.world.boss.character, socket = o.bones.weapon_r, power = rig.aura(), S = o.scale, loading = ctx.world.flow === 'loading';
    (this.uM.value as THREE.Matrix4).copy(socket.matrixWorld); (this.uInv.value as THREE.Matrix4).copy(socket.matrixWorld).invert(); (this.uVel.value as THREE.Vector3).copy(m.vel).clampLength(0, 13); this.uI.value = power * (1 + .08 * Math.sin(ctx.t * 9.1) + .06 * Math.sin(ctx.t * 14.3)); (this.uHead.value as THREE.Vector3).copy(m.seg.tip);
    const live = power > .01; this.aura.visible = this.halo.visible = live || loading;
    this.a.copy(m.seg.tip).addScaledVector(m.dir, -.21 * S); this.b.copy(m.seg.tip).addScaledVector(m.dir, .2 * S);
    // where the head is stopped dead, by the floor or by a parry, the fire behind it runs on into it: nothing stays hanging in the air
    this.rush = Math.max(m.speed, this.rush * Math.exp(-dt * 12)); this.over += (this.rush - m.speed + Math.max(0, -m.vel.y) * FALL) * dt;
    this.ribbon.push(this.a, this.b, rig.swing.v * (m.trail ? 1 : .35) * Math.min(1, Math.max(0, (m.speed - 2) / 6)) * (m.heavy ? 1.3 : 1) * Math.min(1, power), ctx.t, this.over); this.uWay.value.set(this.ribbon.way, this.over); this.trail.visible = this.ribbon.live || loading;
    if (dt <= 0) return; const R = .17 * S;
    // embers that leave the head: a few when he stands, a shower when it flies
    this.acc += dt * (live ? 16 * power + Math.min(m.speed, 25) * 9 * rig.swing.v : 0);
    while (this.acc > 1) { this.acc -= 1; const d = randDir(this.d), fast = rig.swing.v * .22 * rng.f(), c = rng.f() < .3 ? GOLD.hot : rng.f() < .6 ? GOLD.gold : GOLD.amber, k = .5 + .7 * rng.f(); sparks.ps.emit(m.seg.tip.x + d.x * R, m.seg.tip.y + d.y * R, m.seg.tip.z + d.z * R, m.vel.x * fast + d.x * .25, m.vel.y * fast + .25 + rng.f() * .5, m.vel.z * fast + d.z * .25, .7 + rng.f() * 1.5, c[0] * k, c[1] * k, c[2] * k, .006 + rng.f() * .012, K.ember, .85, 1.2, -.5, rng.f(), 0, 3.4, 0, .3); }
    // wind-up: gold is pulled out of the air into the mace, faster and faster, and stops a moment before it falls. The heavy blow draws breath several times
    const tele = rig.telegraph && rig.telegraph !== 'circlet' ? rig.telegraph : null, big = tele === 'mace_heavy', h = tele ? Math.min(1, rig.teleTime / (big ? 1.6 : 1.0)) : 0;
    if (tele) { if (this.wasTele !== tele) { this.swell = 1; this.beat = 0; } this.beat += dt; if (big && this.beat > .42) { this.beat = 0; this.swell = .55 + .45 * h; }
      this.acc2 += dt * (big ? 260 : 170) * (.35 + h) * (rig.teleTime < (big ? 1.52 : 1.03) ? 1 : 0); while (this.acc2 > 1) { this.acc2 -= 1; const d = randDir(this.d), q = (big ? .75 : .6) + rng.f() * (big ? 1.25 : .9), k = .5 + rng.f() * .8, sw = 3.2 + 2 * h, c = rng.f() < .35 ? GOLD.hot : GOLD.gold; sparks.ps.emit(m.seg.tip.x + d.x * q, Math.max(.05, m.seg.tip.y + d.y * q), m.seg.tip.z + d.z * q, m.vel.x * .75 - d.z * sw - d.x * 1.5, m.vel.y * .75 - d.y * 1.5, m.vel.z * .75 + d.x * sw - d.z * 1.5, .34 + rng.f() * .16, c[0] * k, c[1] * k, c[2] * k, .0028 + .0032 * rng.f(), K.spark, .7, 1.2, 0, rng.f(), .022, 0, 0, .3, 0, 46, 0, 1); } }
    this.wasTele = tele; this.swell *= Math.exp(-dt * 6.5); this.uGather.value = this.swell * 3.2 * Math.min(1, power);
    sparks.ps.attractors[0].set(m.seg.tip.x, m.seg.tip.y, m.seg.tip.z, R * .9);
    // dragging: the lowest point of the head scrapes over the stone
    const low = m.seg.tip.y - .15 * S; this.contact.set(m.seg.tip.x, .02, m.seg.tip.z); const touches = rig.drag && low < .4, hot = rig.bossAlive; this.scraping = touches && hot ? 1 : 0; // the head of a dead man is cold iron: it still strikes sparks, but it leaves no burning groove
    if (touches) { const v = hyp(m.vel.x, m.vel.z); this.back.set(-m.vel.x, 0, -m.vel.z); if (v > .1) this.back.multiplyScalar(1 / v); this.back.y = .55; this.back.normalize(); this.acc3 += dt * (90 + 90 * Math.min(v, 5)) * (hot ? 1 : .35); const n = Math.floor(this.acc3); this.acc3 -= n; SCRAPE.speed = 3 + v * 1.4; sparks.sparks(this.contact, this.back, n, SCRAPE); if (rng.f() < dt * 16) this.dust.puff(this.contact, 1, GRIT); }
  }
  /** strength of the shared golden light, in candela */
  light(): number { const r = this.rig, t = this.ctx.t, p = r.aura(); return p * (10 + 2 * Math.sin(t * 11.3) + 1.5 * Math.sin(t * 17.9) + 1.1 * Math.sin(t * 5.1)) * (1 + this.swell * .5) + this.scraping * (10 + 6 * Math.sin(t * 61)); }
}
