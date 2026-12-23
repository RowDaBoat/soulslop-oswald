/**
 * Quaternion and vector arithmetic on flat arrays: `(target, offset, a, offset, b, offset)`. Quaternions are x, y, z, w.
 * The whole pose of a body lives in a few Float64Arrays, so posing it creates no garbage and never touches the scene graph.
 */
export type Arr = Float64Array;

/** o = a * b */
export function qMul(o: Arr, i: number, a: Arr, j: number, b: Arr, k: number): void {
  const ax = a[j], ay = a[j + 1], az = a[j + 2], aw = a[j + 3], bx = b[k], by = b[k + 1], bz = b[k + 2], bw = b[k + 3];
  o[i] = aw * bx + ax * bw + ay * bz - az * by;
  o[i + 1] = aw * by - ax * bz + ay * bw + az * bx;
  o[i + 2] = aw * bz + ax * by - ay * bx + az * bw;
  o[i + 3] = aw * bw - ax * bx - ay * by - az * bz;
}
/** o = inverse(a) * b */
export function qInvMul(o: Arr, i: number, a: Arr, j: number, b: Arr, k: number): void {
  const ax = -a[j], ay = -a[j + 1], az = -a[j + 2], aw = a[j + 3], bx = b[k], by = b[k + 1], bz = b[k + 2], bw = b[k + 3];
  o[i] = aw * bx + ax * bw + ay * bz - az * by;
  o[i + 1] = aw * by - ax * bz + ay * bw + az * bx;
  o[i + 2] = aw * bz + ax * by - ay * bx + az * bw;
  o[i + 3] = aw * bw - ax * bx - ay * by - az * bz;
}
/** o = a * inverse(b) */
export function qMulInv(o: Arr, i: number, a: Arr, j: number, b: Arr, k: number): void {
  const ax = a[j], ay = a[j + 1], az = a[j + 2], aw = a[j + 3], bx = -b[k], by = -b[k + 1], bz = -b[k + 2], bw = b[k + 3];
  o[i] = aw * bx + ax * bw + ay * bz - az * by;
  o[i + 1] = aw * by - ax * bz + ay * bw + az * bx;
  o[i + 2] = aw * bz + ax * by - ay * bx + az * bw;
  o[i + 3] = aw * bw - ax * bx - ay * by - az * bz;
}
export function qCopy(o: Arr, i: number, a: Arr, j: number): void { o[i] = a[j]; o[i + 1] = a[j + 1]; o[i + 2] = a[j + 2]; o[i + 3] = a[j + 3]; }
export function vCopy(o: Arr, i: number, a: Arr, j: number): void { o[i] = a[j]; o[i + 1] = a[j + 1]; o[i + 2] = a[j + 2]; }
export function qSet(o: Arr, i: number, x: number, y: number, z: number, w: number): void { o[i] = x; o[i + 1] = y; o[i + 2] = z; o[i + 3] = w; }

export function qNormalize(o: Arr, i: number): void {
  const l = o[i] * o[i] + o[i + 1] * o[i + 1] + o[i + 2] * o[i + 2] + o[i + 3] * o[i + 3];
  if (l < 1e-20) { qSet(o, i, 0, 0, 0, 1); return; }
  const s = 1 / Math.sqrt(l); o[i] *= s; o[i + 1] *= s; o[i + 2] *= s; o[i + 3] *= s;
}

/** o = the shortest way from a to b, share t */
export function qSlerp(o: Arr, i: number, a: Arr, j: number, b: Arr, k: number, t: number): void {
  const ax = a[j], ay = a[j + 1], az = a[j + 2], aw = a[j + 3]; let bx = b[k], by = b[k + 1], bz = b[k + 2], bw = b[k + 3];
  let d = ax * bx + ay * by + az * bz + aw * bw;
  if (d < 0) { d = -d; bx = -bx; by = -by; bz = -bz; bw = -bw; }
  let s = 1 - t;
  if (d < 0.9995) { const th = Math.acos(d), n = 1 / Math.sin(th); s = Math.sin(s * th) * n; t = Math.sin(t * th) * n; }
  let x = ax * s + bx * t, y = ay * s + by * t, z = az * s + bz * t, w = aw * s + bw * t;
  const n = 1 / Math.sqrt(x * x + y * y + z * z + w * w); x *= n; y *= n; z *= n; w *= n;
  o[i] = x; o[i + 1] = y; o[i + 2] = z; o[i + 3] = w;
}

/** o = a power k: the same rotation, k times as far (short way) */
export function qPow(o: Arr, i: number, a: Arr, j: number, k: number): void {
  let x = a[j], y = a[j + 1], z = a[j + 2], w = a[j + 3]; if (w < 0) { x = -x; y = -y; z = -z; w = -w; }
  const s = Math.sqrt(x * x + y * y + z * z);
  if (s < 1e-9) { qSet(o, i, 0, 0, 0, 1); return; }
  const h = Math.atan2(s, w) * k, f = Math.sin(h) / s; o[i] = x * f; o[i + 1] = y * f; o[i + 2] = z * f; o[i + 3] = Math.cos(h);
}

/** o = rotation by the vector (x, y, z): direction = axis, length = angle */
export function qFromVec(o: Arr, i: number, x: number, y: number, z: number): void {
  const a = Math.sqrt(x * x + y * y + z * z);
  if (a < 1e-9) { qSet(o, i, x * .5, y * .5, z * .5, 1); return; }
  const s = Math.sin(a * .5) / a; o[i] = x * s; o[i + 1] = y * s; o[i + 2] = z * s; o[i + 3] = Math.cos(a * .5);
}
/** rotation angle between two orientations in radians */
export function qAngle(a: Arr, j: number, b: Arr, k: number): number {
  // atan2 stays exact for tiny angles, acos does not
  const ax = -a[j], ay = -a[j + 1], az = -a[j + 2], aw = a[j + 3], bx = b[k], by = b[k + 1], bz = b[k + 2], bw = b[k + 3];
  const x = aw * bx + ax * bw + ay * bz - az * by, y = aw * by - ax * bz + ay * bw + az * bx, z = aw * bz + ax * by - ay * bx + az * bw;
  return 2 * Math.atan2(Math.sqrt(x * x + y * y + z * z), Math.abs(aw * bw - ax * bx - ay * by - az * bz));
}

/** o = q applied to v */
export function vRot(o: Arr, i: number, q: Arr, j: number, v: Arr, k: number): void {
  const qx = q[j], qy = q[j + 1], qz = q[j + 2], qw = q[j + 3], x = v[k], y = v[k + 1], z = v[k + 2];
  const tx = 2 * (qy * z - qz * y), ty = 2 * (qz * x - qx * z), tz = 2 * (qx * y - qy * x);
  o[i] = x + qw * tx + qy * tz - qz * ty; o[i + 1] = y + qw * ty + qz * tx - qx * tz; o[i + 2] = z + qw * tz + qx * ty - qy * tx;
}
/** o = inverse(q) applied to v */
export function vRotInv(o: Arr, i: number, q: Arr, j: number, v: Arr, k: number): void {
  const qx = -q[j], qy = -q[j + 1], qz = -q[j + 2], qw = q[j + 3], x = v[k], y = v[k + 1], z = v[k + 2];
  const tx = 2 * (qy * z - qz * y), ty = 2 * (qz * x - qx * z), tz = 2 * (qx * y - qy * x);
  o[i] = x + qw * tx + qy * tz - qz * ty; o[i + 1] = y + qw * ty + qz * tx - qx * tz; o[i + 2] = z + qw * tz + qx * ty - qy * tx;
}

/** o = shortest rotation that turns the direction a into the direction b (both need not be unit length) */
export function qFromTo(o: Arr, i: number, a: Arr, j: number, b: Arr, k: number): void {
  const ax = a[j], ay = a[j + 1], az = a[j + 2], bx = b[k], by = b[k + 1], bz = b[k + 2], la = Math.sqrt(ax * ax + ay * ay + az * az), lb = Math.sqrt(bx * bx + by * by + bz * bz);
  if (la < 1e-9 || lb < 1e-9) { qSet(o, i, 0, 0, 0, 1); return; }
  const n = 1 / (la * lb); let x = (ay * bz - az * by) * n, y = (az * bx - ax * bz) * n, z = (ax * by - ay * bx) * n, w = 1 + (ax * bx + ay * by + az * bz) * n;
  if (w < 1e-7) { // opposite: any perpendicular axis
    if (Math.abs(ax) > Math.abs(az)) { x = -ay; y = ax; z = 0; } else { x = 0; y = -az; z = ay; } w = 0;
  }
  o[i] = x; o[i + 1] = y; o[i + 2] = z; o[i + 3] = w; qNormalize(o, i);
}

/** splits q = swing * twist, twist about the local +Y axis (the long axis of every bone here) */
export function swingTwistY(sw: Arr, i: number, tw: Arr, j: number, q: Arr, k: number): void {
  let y = q[k + 1], w = q[k + 3]; const l = Math.sqrt(y * y + w * w);
  if (l < 1e-9) { y = 0; w = 1; } else { y /= l; w /= l; if (w < 0) { y = -y; w = -w; } }
  const qx = q[k], qy = q[k + 1], qz = q[k + 2], qw = q[k + 3];
  tw[j] = 0; tw[j + 1] = y; tw[j + 2] = 0; tw[j + 3] = w;
  // swing = q * inverse(twist)
  sw[i] = qx * w + qz * y; sw[i + 1] = qy * w - qw * y; sw[i + 2] = qz * w - qx * y; sw[i + 3] = qw * w + qy * y;
}

export const clamp = (x: number, a: number, b: number) => x < a ? a : x > b ? b : x;
export const smooth01 = (t: number) => t <= 0 ? 0 : t >= 1 ? 1 : t * t * (3 - 2 * t);
/** 0 below a, 1 above b, eased. a may be greater than b */
export const smoothRamp = (x: number, a: number, b: number) => smooth01((x - a) / (b - a));
/** lengths. Math.hypot is slow and makes a number object for every argument */
export const len2 = (x: number, y: number) => Math.sqrt(x * x + y * y);
export const len3 = (x: number, y: number, z: number) => Math.sqrt(x * x + y * y + z * z);
export const wrapPi = (a: number) => { a = (a + Math.PI) % (Math.PI * 2); return a < 0 ? a + Math.PI : a - Math.PI; };

/**
 * Critically damped follower in closed form: exact for any time step and the same result however the time is sliced.
 * State = [value, velocity] at s[i], s[i + 1].
 */
export function follow(s: Arr, i: number, target: number, omega: number, dt: number): void {
  const d = s[i] - target, c = s[i + 1] + omega * d, e = Math.exp(-omega * dt);
  s[i] = target + (d + c * dt) * e; s[i + 1] = (s[i + 1] - omega * c * dt) * e;
}

/** Deterministic smooth noise in -1..1, for gusts and breathing irregularities. */
export function noise(x: number, seed: number): number {
  const i = Math.floor(x), f = x - i, p = Math.sin((i + seed * 57.31) * 127.1) * 43758.5453, q = Math.sin((i + 1 + seed * 57.31) * 127.1) * 43758.5453;
  const a = (p - Math.floor(p)) * 2 - 1, b = (q - Math.floor(q)) * 2 - 1; return a + (b - a) * f * f * (3 - 2 * f);
}
