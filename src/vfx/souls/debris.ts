/** Stone that a blow breaks out of the floor: real pieces with a real little flight. In the souls look they are cut from the stone of this room, with its picture and in its light. In the retro look the same pieces are coarse lumps. */
import * as THREE from 'three/webgpu';
import { ConvexGeometry } from 'three/addons/geometries/ConvexGeometry.js';
import { toCreasedNormals } from 'three/addons/utils/BufferGeometryUtils.js';
import type { World } from '../../core/types';
import { frameNoise, lensGap, retroOnly, soulsOnly } from '../../render/api';
import { measure } from '../../render/materials/measure';
import { castAs, type Own, type Shared } from '../../render/materials/shared';
import { look, lum, mappedNormal, shade, soulsMRT } from '../../render/materials/souls';
import { rig } from '../../render/rig';
import { abs, attribute, dot, float, Fn, fract, max, min, mix, normalWorld, positionGeometry, sin, smoothstep, sqrt, texture, uv, varying, vec2, vec3, vec4, N } from '../core/tsl';
import { clamp, hyp, Rng, smooth } from '../core/util';
import { goldHeat } from './gold';

/** Chips are small and many, rocks can be recognised one by one, throw shadows and come to rest on their flat side. How many of each there are at most */
const CHIPS = 192, ROCKS = 26, G = 12.5;
/** the retro picture has 240 lines: a chip of two centimetres would be no pixel at all */
const COARSE = { chip: 2.3, rock: 1.7 };

interface Piece { p: THREE.Vector3; v: THREE.Vector3; q: THREE.Quaternion; /** axis times rad/s */ w: THREE.Vector3; /** m, longest side, and how the three sides differ from the model */ size: number; s: THREE.Vector3; life: number; /** seconds until it leaves the floor */ wait: number; hot: number; rest: boolean }
export interface Throw {
  chips: number; rocks: number; /** m/s */ speed: number; /** longest side of the largest rock, m */ size: number; /** radius of the place they come from, m */ spread: number;
  /** how steep: 0 = flat over the floor, 1 = straight up */ up: number; /** 0..1 they come out of the fire and glow for a moment */ hot?: number; /** they jump when a wave comes by that starts `from` metres away and runs with so many m/s */ from?: number; wave?: number;
}

/** A piece that was broken off: the hull of a few points in a box of 1 x y x z, every face cut into four and dented. Broken edges stay sharp, what is nearly flat runs smoothly. The picture lies on each side for itself, in units of the longest side */
function shard(r: Rng, points: number, y: number, z: number, cuts: number): THREE.BufferGeometry {
  const box = Array.from({ length: points }, () => { const v = new THREE.Vector3(r.n(), r.n(), r.n()).normalize(), k = Math.pow(v.x ** 4 + v.y ** 4 + v.z ** 4, -.25) * (.78 + .22 * r.f()); return v.multiplyScalar(k).multiply(new THREE.Vector3(.5, .5 * y, .5 * z)); });
  const hull = new ConvexGeometry(box).attributes.position, pos: number[] = [], st: number[] = [], T = [0, 1, 2].map(() => new THREE.Vector3()), n = new THREE.Vector3(), t = new THREE.Vector3(), b = new THREE.Vector3(), e = new THREE.Vector3();
  const dent = (v: THREE.Vector3): number => { const h = Math.sin(Math.round(v.x * 900) * 12.9898 + Math.round(v.y * 900) * 78.233 + Math.round(v.z * 900) * 37.719) * 43758.5453; return 1 - .15 * (h - Math.floor(h)); };
  const put = (v: THREE.Vector3) => { const k = dent(v); pos.push(v.x * k, v.y * k, v.z * k); st.push(v.dot(t), v.dot(b)); };
  const cut = (a: THREE.Vector3, c: THREE.Vector3, d: THREE.Vector3, deep: number) => { if (!deep) { put(a); put(c); put(d); return; } const [x, y1, z1] = [[a, c], [c, d], [d, a]].map(([i, j]) => i.clone().add(j).multiplyScalar(.5)); cut(a, x, z1, deep - 1); cut(x, c, y1, deep - 1); cut(z1, y1, d, deep - 1); cut(x, y1, z1, deep - 1); };
  for (let i = 0; i < hull.count; i += 3) { T.forEach((v, k) => v.fromBufferAttribute(hull, i + k)); n.subVectors(T[1], T[0]).cross(e.subVectors(T[2], T[0])).normalize(); t.set(Math.abs(n.y) < .8 ? 0 : 1, Math.abs(n.y) < .8 ? 1 : 0, 0).cross(n).normalize(); b.crossVectors(n, t); cut(T[0].clone(), T[1].clone(), T[2].clone(), cuts); }
  const g = new THREE.BufferGeometry(); g.setAttribute('position', new THREE.Float32BufferAttribute(pos, 3)); g.setAttribute('uv', new THREE.Float32BufferAttribute(st, 2)); return toCreasedNormals(g, .62);
}

/** The stone of the room, as the shards wear it. Without the room (test page) it is plain grey */
function stoneOf(w: World): { own: Own; perMetre: number } | null {
  let found: THREE.Mesh | null = null; w.arena?.group?.traverse(o => { const m = o as THREE.Mesh; if (!found && m.isMesh && (m.material as Shared)._own && (m.material as THREE.Material).name === 'env_stone') found = m; });
  return found ? { own: ((found as THREE.Mesh).material as Shared)._own, perMetre: measure(found).uvPerMetre } : null;
}
function stoneMaterial(w: World): Shared {
  const src = stoneOf(w), m = new THREE.NodeMaterial() as Shared, chip = varying(attribute('chip', 'vec4'), 'vChip') as N; m.name = 'vfx_stone'; m.lights = m.fog = false;
  // every piece shows another place of the picture, in its real size
  const at = uv().mul(chip.w.mul(src?.perMetre ?? .5)).add(vec2(fract(chip.y.mul(17.3)), fract(chip.y.mul(5.7)))), base: N = src ? texture(src.own.base, at) : vec4(.22, .20, .17, 1);
  if (src) { const lean: N = texture(src.own.normal, at).xy.mul(2).sub(1).toVar(); m.normalNode = mappedNormal({ bump: vec3(lean, sqrt(max(dot(lean, lean).oneMinus(), 0))), bumpScale: float(1) }); } // the packed picture has only x and y
  m.maskNode = lensGap(.6, 1.5, frameNoise(5)).and(chip.x.greaterThan(frameNoise(9)));
  m.outputNode = Fn(() => {
    // fresh from the inside of a slab, dusty, some darker than others. What comes out of the fire still glows in thin cracks, the faces between them are dark at once
    const c = base.rgb.toVar(), l = lum(c).toVar(), albedo = mix(vec3(l), c, look.stone).mul(fract(chip.y.mul(91.7)).mul(.34).add(.36)), q = positionGeometry.mul(7).add(chip.y.mul(40)).toVar(), w = q.add(sin(q.yzx.mul(1.9)).mul(.7)).toVar(), seam = min(abs(sin(w.x).add(sin(w.y))), abs(sin(w.y.mul(1.3)).sub(sin(w.z.mul(1.1))))), glow = smoothstep(.34, .02, seam);
    return shade({ albedo, metal: float(0), rough: float(.88), ao: float(1), normal: normalWorld, emissive: goldHeat(chip.z.mul(glow.mul(.95).add(.05))).mul(.8) });
  })();
  m.mrtNode = soulsMRT; castAs(m, vec4(0, 0, 0, 1)); return m;
}

/** all pieces of one shape */
class Heap {
  readonly list: Piece[]; private next = 0; private meshes: THREE.InstancedMesh[]; private extra: THREE.InstancedBufferAttribute; private m = new THREE.Matrix4(); private s = new THREE.Vector3(); private dq = new THREE.Quaternion(); private y = new THREE.Vector3(); private x = new THREE.Vector3(); live = false;
  /** `flat`: thickness / longest side */
  constructor(private w: World, name: string, count: number, shape: THREE.BufferGeometry, stone: Shared, lump: THREE.BufferGeometry, plain: THREE.Material, private flat: number, shadows: boolean, private r: Rng) {
    this.list = Array.from({ length: count }, () => ({ p: new THREE.Vector3(0, -50, 0), v: new THREE.Vector3(), q: new THREE.Quaternion(), w: new THREE.Vector3(), size: 0, s: new THREE.Vector3(1, 1, 1), life: 0, wait: 0, hot: 0, rest: true }));
    this.extra = new THREE.InstancedBufferAttribute(new Float32Array(count * 4), 4); this.extra.setUsage(THREE.DynamicDrawUsage); shape.setAttribute('chip', this.extra);
    const real = soulsOnly(new THREE.InstancedMesh(shape, stone, count)), coarse = retroOnly(new THREE.InstancedMesh(lump, plain, count)); coarse.instanceMatrix = real.instanceMatrix; real.instanceMatrix.setUsage(THREE.DynamicDrawUsage); this.meshes = [real, coarse];
    for (const o of this.meshes) { o.name = 'vfx_debris_' + name; o.frustumCulled = o.castShadow = o.receiveShadow = false; w.scene.add(o); } w.render?.adopt?.(coarse, 'prop'); if (shadows) rig.addCaster(real, stone._shadow!); for (let i = 0; i < count; i++) this.extra.setY(i, r.f()); this.write();
  }
  add(p: THREE.Vector3, size: number, life: number, hot: number, wait: number): Piece {
    const r = this.r, c = this.list[this.next]; this.next = (this.next + 1) % this.list.length; c.p.copy(p); c.size = size; c.s.set(1, .7 + .6 * r.f(), .7 + .6 * r.f()); c.q.set(r.n(), r.n(), r.n(), r.n() + .01).normalize(); c.life = life; c.hot = hot; c.wait = wait; c.rest = false; this.live = true; return c;
  }
  update(dt: number) {
    if (!this.live) { if (this.meshes[0].visible && this.w.flow !== 'loading') this.meshes[0].visible = this.meshes[1].visible = false; return; } let any = false; const { y, x, dq } = this;
    for (const c of this.list) {
      if (c.life <= 0) continue; any = true; if ((c.wait -= dt) > 0) continue; c.life -= dt; c.hot *= Math.exp(-3.4 * dt); if (c.rest) continue;
      c.v.y -= G * dt; c.p.addScaledVector(c.v, dt); const a = c.w.length() * dt; if (a > 1e-5) { dq.setFromAxisAngle(x.copy(c.w).normalize(), a); c.q.premultiply(dq); }
      y.set(0, 1, 0).applyQuaternion(c.q); const lie = Math.abs(y.y), h = c.size * .5 * (this.flat * c.s.y * lie + .86 * (1 - lie)); if (c.p.y > h || c.v.y > 0) continue;
      // it strikes the floor: it bounces, rolls on over its edge, and when it is slow it falls onto its flat side
      c.p.y = h; const slow = -c.v.y < 1.1; if (!slow) { c.v.y *= -(.24 + .2 * this.r.f()); c.v.x *= .62; c.v.z *= .62; const k = 1.3 / Math.max(c.size, .02); c.w.set(c.v.z * k, c.w.y * .4, -c.v.x * k).clampLength(0, 24); continue; }
      const drag = Math.exp(-7 * dt), up = y.y < 0 ? -1 : 1; c.v.y = 0; c.v.x *= drag; c.v.z *= drag; c.w.multiplyScalar(drag * drag); x.set(-y.z * up, 0, y.x * up); const tilt = x.length(); if (tilt > .02) { dq.setFromAxisAngle(x.multiplyScalar(1 / tilt), Math.min(Math.asin(Math.min(1, tilt)), dt * (2.5 + 9 * tilt))); c.q.premultiply(dq); } else if (hyp(c.v.x, c.v.z) < .05) c.rest = true;
    }
    this.live = any; this.write();
  }
  private write() {
    const { m, s, list } = this, real = this.meshes[0], E = this.extra.array as Float32Array;
    for (let i = 0; i < list.length; i++) { const c = list[i], k = c.life > 0 && c.wait <= 0 ? c.size * smooth(0, .12, c.life) : 1e-5; m.compose(c.p, c.q, s.copy(c.s).multiplyScalar(k)); real.setMatrixAt(i, m); E[i * 4] = clamp(c.life * 2.6); E[i * 4 + 2] = c.hot; E[i * 4 + 3] = c.size; }
    real.instanceMatrix.needsUpdate = this.extra.needsUpdate = true; real.visible = this.meshes[1].visible = this.live || this.w.flow === 'loading';
  }
  clear() { for (const c of this.list) { c.life = 0; c.rest = true; c.p.set(0, -50, 0); } this.live = false; this.write(); }
}

export class Debris {
  private chips: Heap; private rocks: Heap[]; private r = new Rng(77); private at = new THREE.Vector3(); private turn = 0;
  constructor(w: World) {
    const r = new Rng(5), stone = stoneMaterial(w), plain = new THREE.MeshStandardMaterial({ color: 0x6d6860, roughness: .92, metalness: 0, name: 'stone_chip' }), lump = (y: number, z: number, k: number) => shard(r, 9, y, z, 0).scale(k, k, k);
    this.chips = new Heap(w, 'chips', CHIPS, shard(r, 10, .55, .75, 1), stone, lump(.6, .8, COARSE.chip), plain, .55, false, this.r);
    this.rocks = [[.42, .8], [.62, .66]].map(([y, z], i) => new Heap(w, 'rocks_' + i, ROCKS, shard(r, 13, y, z, 2), stone, lump(y, z, COARSE.rock), plain, y, true, this.r));
  }
  /** throws stones up from a place on the floor */
  burst(p: THREE.Vector3, o: Throw) {
    const { r, at } = this, n = o.chips + o.rocks; for (let i = 0; i < n; i++) {
      const big = i < o.rocks, a = r.f() * 6.283, from = o.from ?? 0, q = from + (o.spread - from) * Math.sqrt(r.f()), c = Math.cos(a), z = Math.sin(a), u = clamp(o.up + .3 * r.n(), .08, .96), s = o.speed * (.3 + .7 * r.f()) * (big ? .72 : 1), k = r.f(), size = big ? o.size * (.34 + .66 * k * k) : .010 + .034 * k * k * k;
      at.set(p.x + c * q, .04, p.z + z * q); const e = (big ? this.rocks[this.turn++ & 1] : this.chips).add(at, size, (big ? 2.6 : 1.5) + 1.9 * r.f(), (o.hot ?? 0) * r.f(), o.wave ? q / o.wave : 0), flat = Math.sqrt(1 - u * u);
      e.v.set(c * flat * s, u * s, z * flat * s); e.w.set(r.n(), r.n(), r.n()).multiplyScalar(big ? 13 : 30);
    }
  }
  update(dt: number) { if (dt <= 0) return; this.chips.update(dt); for (const h of this.rocks) h.update(dt); }
  clear() { this.chips.clear(); for (const h of this.rocks) h.clear(); }
}
