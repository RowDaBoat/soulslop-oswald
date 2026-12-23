/** Small tools shared by both looks. Nothing here allocates per call. */
import * as THREE from 'three/webgpu';

/** deterministic random numbers, so that a screenshot of an effect can be repeated */
export class Rng {
  private s: number;
  constructor(seed = 1) { this.s = seed | 0; }
  seed(s: number) { this.s = s | 0; }
  /** 0..1 */
  f(): number { this.s = (this.s + 0x6D2B79F5) | 0; let t = Math.imul(this.s ^ (this.s >>> 15), 1 | this.s); t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t; return ((t ^ (t >>> 14)) >>> 0) / 4294967296; }
  /** a..b */
  r(a: number, b: number): number { return a + (b - a) * this.f(); }
  /** -1..1, mostly near 0 */
  n(): number { return (this.f() + this.f() + this.f() - 1.5) * 0.667; }
  sign(): number { return this.f() < 0.5 ? -1 : 1; }
  int(n: number): number { return Math.floor(this.f() * n); }
}
/** The same numbers out of a table, for everything that rolls dice during a fight. A number that a function returns becomes garbage unless V8 puts the function into its caller, and it always does that with one as short as this.
 *  They repeat after 65536 rolls, some thirty big blows later. */
const ROLLS = new Float64Array(65536);
class Rolls extends Rng {
  private i = -1;
  constructor(seed: number) { super(seed); this.fill(); }
  private fill() { for (let k = 0; k < ROLLS.length; k++) ROLLS[k] = super.f(); this.i = -1; }
  override seed(s: number) { super.seed(s); this.fill(); }
  override f(): number { return ROLLS[(this.i = (this.i + 1) & 65535)]; }
}
export const rng: Rng = new Rolls(20261222);

export const clamp = (x: number, a = 0, b = 1) => (x < a ? a : x > b ? b : x);
export const lerp = (a: number, b: number, t: number) => a + (b - a) * t;
export const smooth = (a: number, b: number, x: number) => { const t = clamp((x - a) / (b - a)); return t * t * (3 - 2 * t); };
/** frame-rate independent approach */
export const damp = (a: number, b: number, k: number, dt: number) => b + (a - b) * Math.exp(-k * dt);

/** random unit vector */
export function randDir(out: THREE.Vector3, r: Rng = rng): THREE.Vector3 { const z = r.r(-1, 1), a = r.f() * Math.PI * 2, s = Math.sqrt(1 - z * z); return out.set(Math.cos(a) * s, z, Math.sin(a) * s); }

const _t = new THREE.Vector3(), _b = new THREE.Vector3();
/** random direction within `angle` radians of `axis` (unit), denser towards the middle */
export function randCone(out: THREE.Vector3, axis: THREE.Vector3, angle: number, r: Rng = rng): THREE.Vector3 {
  _t.set(Math.abs(axis.y) < 0.9 ? 0 : 1, Math.abs(axis.y) < 0.9 ? 1 : 0, 0).cross(axis).normalize(); _b.crossVectors(axis, _t);
  const a = r.f() * Math.PI * 2, th = angle * Math.sqrt(r.f()) * (0.35 + 0.65 * r.f()), s = Math.sin(th);
  return out.copy(axis).multiplyScalar(Math.cos(th)).addScaledVector(_t, Math.cos(a) * s).addScaledVector(_b, Math.sin(a) * s);
}

/** glides towards a value, one speed up and another down */
export class Glide {
  v = 0; target = 0;
  constructor(public up = 12, public down = 5) {}
  update(dt: number) { this.v = damp(this.v, this.target, this.target > this.v ? this.up : this.down, dt); return this.v; }
}

/** a value that jumps up and dies away: light flashes, flares */
export class Pulse {
  v = 0; private k = 8;
  hit(v: number, halfLife = 0.08) { if (v > this.v) { this.v = v; this.k = Math.LN2 / halfLife; } }
  update(dt: number) { this.v *= Math.exp(-this.k * dt); if (this.v < 1e-3) this.v = 0; return this.v; }
}

/** Marks a part of a buffer for upload. Several marks may pile up before the next draw (the renderer clears them when it uploads); a hidden object falls back to one full upload. */
export function touch(a: THREE.BufferAttribute & { spare?: { start: number; count: number }[] }, start: number, count: number) {
  const list = a.updateRanges, spare = (a.spare ??= []); if (list.length > 24) { list.length = 0; start = 0; count = a.array.length; }
  const n = list.length, r = (spare[n] ??= { start: 0, count: 0 }); r.start = start; r.count = count; list.push(r); a.needsUpdate = true; // the range objects are kept and used again
}
/** length of a vector. Math.hypot is a slow call that allocates its result */
export const hyp = (x: number, y: number, z = 0): number => Math.sqrt(x * x + y * y + z * z);

/** invisible to culling, drawn after the opaque scene, never writes depth */
export function fxMesh<G extends THREE.BufferGeometry, M extends THREE.Material>(name: string, g: G, m: M, order: number): THREE.Mesh<G, M> {
  const o = new THREE.Mesh(g, m); o.name = 'vfx_' + name; o.frustumCulled = false; o.matrixAutoUpdate = false; o.renderOrder = order; o.castShadow = o.receiveShadow = false; return o;
}

/** a quad of -0.5..0.5 that is drawn `count` times. The shader finds its data through instanceIndex */
export function quads(count: number): THREE.InstancedBufferGeometry {
  const g = new THREE.InstancedBufferGeometry(); g.setAttribute('position', new THREE.BufferAttribute(new Float32Array([-.5, -.5, 0, .5, -.5, 0, .5, .5, 0, -.5, .5, 0]), 3));
  g.setAttribute('uv', new THREE.BufferAttribute(new Float32Array([0, 0, 1, 0, 1, 1, 0, 1]), 2)); g.setIndex([0, 1, 2, 0, 2, 3]); g.instanceCount = count; g.boundingSphere = new THREE.Sphere(new THREE.Vector3(), 1e4); return g;
}

/** a grid of cols x rows quads. uv.x runs along the columns, uv.y along the rows */
export function grid(cols: number, rows: number, count = 0): THREE.BufferGeometry {
  const g = count ? new THREE.InstancedBufferGeometry() : new THREE.BufferGeometry(), n = (cols + 1) * (rows + 1), p = new Float32Array(n * 3), u = new Float32Array(n * 2), ix: number[] = []; let k = 0;
  for (let j = 0; j <= rows; j++) for (let i = 0; i <= cols; i++, k++) { p[k * 3] = i / cols; p[k * 3 + 1] = j / rows; u[k * 2] = i / cols; u[k * 2 + 1] = j / rows; if (i < cols && j < rows) { const a = k, b = k + 1, c = k + cols + 1, d = c + 1; ix.push(a, b, d, a, d, c); } }
  g.setAttribute('position', new THREE.BufferAttribute(p, 3)); g.setAttribute('uv', new THREE.BufferAttribute(u, 2)); g.setIndex(ix); if (count) (g as THREE.InstancedBufferGeometry).instanceCount = count; g.boundingSphere = new THREE.Sphere(new THREE.Vector3(), 1e4); return g;
}
