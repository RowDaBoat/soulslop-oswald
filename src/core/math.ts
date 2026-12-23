/** Small numeric helpers shared by gameplay and presentation. No allocations. */
import type { Vector3 } from 'three/webgpu';

export const TAU = Math.PI * 2;
export const clamp = (x: number, a: number, b: number) => x < a ? a : x > b ? b : x;
export const saturate = (x: number) => x < 0 ? 0 : x > 1 ? 1 : x;
export const lerp = (a: number, b: number, t: number) => a + (b - a) * t;
/** where x lies between a and b, clamped to 0..1. a may be greater than b */
export const ramp = (x: number, a: number, b: number) => a === b ? (x >= b ? 1 : 0) : saturate((x - a) / (b - a));
export const smooth = (t: number) => t * t * (3 - 2 * t);
export const smoother = (t: number) => t * t * t * (t * (t * 6 - 15) + 10);

/** to (-PI, PI] */
export function wrapAngle(a: number): number {
  a = (a + Math.PI) % TAU;
  return a <= 0 ? a + Math.PI : a - Math.PI;
}
/** shortest signed way from a to b */
export const angleTo = (a: number, b: number) => wrapAngle(b - a);
/** frame-rate independent exponential approach. rate = 1/seconds to cover 63 % */
export const damp = (a: number, b: number, rate: number, dt: number) => b + (a - b) * Math.exp(-rate * dt);
export const dampAngle = (a: number, b: number, rate: number, dt: number) => wrapAngle(b - angleTo(a, b) * Math.exp(-rate * dt));
/** constant-speed approach */
export const approach = (a: number, b: number, step: number) => a < b ? Math.min(b, a + step) : Math.max(b, a - step);
export function approachAngle(a: number, b: number, step: number): number {
  const d = angleTo(a, b);
  return Math.abs(d) <= step ? wrapAngle(b) : wrapAngle(a + Math.sign(d) * step);
}
/** yaw of a horizontal direction. Characters face +Z at yaw 0 */
export const yawOf = (x: number, z: number) => Math.atan2(x, z);
export const flatDistance = (a: Vector3, b: Vector3) => Math.hypot(a.x - b.x, a.z - b.z);

/**
 * A value that decays to zero like a critically damped spring and keeps its speed when it is disturbed.
 * Add a jump of the thing you follow to x and the sum stays continuous in place and speed ("inertialisation"),
 * while the followed value itself is tracked exactly once x has died away.
 */
export class Residual {
  x = 0; v = 0;
  /** time = seconds until about 5 % is left */
  update(time: number, dt: number): number {
    if (dt <= 0) return this.x;
    const w = 4.75 / Math.max(time, 1e-3), e = Math.exp(-w * dt), j = this.v + w * this.x;
    this.x = (this.x + j * dt) * e;
    this.v = (this.v - w * j * dt) * e;
    if (Math.abs(this.x) < 1e-6 && Math.abs(this.v) < 1e-6) this.x = this.v = 0;
    return this.x;
  }
  reset() { this.x = this.v = 0; }
}

/** damped oscillator around zero for kicks and recoil */
export class Bounce {
  x = 0; v = 0;
  constructor(public freq = 5, public damping = 0.55) {}
  update(dt: number): number {
    // semi-implicit, sub-stepped so that a slow frame cannot blow it up
    const w = this.freq * TAU, n = Math.max(1, Math.ceil(dt * w * 4)), h = dt / n;
    for (let i = 0; i < n; i++) { this.v += (-w * w * this.x - 2 * this.damping * w * this.v) * h; this.x += this.v * h; }
    return this.x;
  }
  reset() { this.x = this.v = 0; }
}

/** seedable random numbers (mulberry32), so that a fight can be replayed exactly */
export class Random {
  private s: number;
  constructor(seed = 1) { this.s = seed >>> 0; }
  seed(n: number) { this.s = n >>> 0; }
  next(): number {
    let t = this.s = (this.s + 0x6D2B79F5) >>> 0;
    t = Math.imul(t ^ (t >>> 15), t | 1); t ^= t + Math.imul(t ^ (t >>> 7), t | 61);
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  }
  range(a: number, b: number) { return a + (b - a) * this.next(); }
  sign() { return this.next() < .5 ? -1 : 1; }
  chance(p: number) { return this.next() < p; }
}

/** smooth 1D value noise in -1..1 for camera shake */
export function noise1(x: number, seed: number): number {
  const i = Math.floor(x), f = x - i, h = (n: number) => { const s = Math.sin((n + seed * 57.31) * 127.1) * 43758.5453; return (s - Math.floor(s)) * 2 - 1; };
  return lerp(h(i), h(i + 1), smooth(f));
}

/**
 * Closest points of the segments p1q1 and p2q2 (Ericson, Real-Time Collision Detection 5.1.9).
 * Writes them to c1 and c2 and returns the squared distance.
 */
export function closestSegments(p1: Vector3, q1: Vector3, p2: Vector3, q2: Vector3, c1: Vector3, c2: Vector3): number {
  const d1x = q1.x - p1.x, d1y = q1.y - p1.y, d1z = q1.z - p1.z, d2x = q2.x - p2.x, d2y = q2.y - p2.y, d2z = q2.z - p2.z;
  const rx = p1.x - p2.x, ry = p1.y - p2.y, rz = p1.z - p2.z;
  const a = d1x * d1x + d1y * d1y + d1z * d1z, e = d2x * d2x + d2y * d2y + d2z * d2z, f = d2x * rx + d2y * ry + d2z * rz;
  let s = 0, t = 0; const E = 1e-9;
  if (a <= E && e <= E) { s = t = 0; }
  else if (a <= E) { t = saturate(f / e); }
  else {
    const c = d1x * rx + d1y * ry + d1z * rz;
    if (e <= E) { s = saturate(-c / a); }
    else {
      const b = d1x * d2x + d1y * d2y + d1z * d2z, den = a * e - b * b;
      s = den > E ? saturate((b * f - c * e) / den) : 0;
      t = (b * s + f) / e;
      if (t < 0) { t = 0; s = saturate(-c / a); } else if (t > 1) { t = 1; s = saturate((b - c) / a); }
    }
  }
  c1.set(p1.x + d1x * s, p1.y + d1y * s, p1.z + d1z * s);
  c2.set(p2.x + d2x * t, p2.y + d2y * t, p2.z + d2z * t);
  return c1.distanceToSquared(c2);
}
