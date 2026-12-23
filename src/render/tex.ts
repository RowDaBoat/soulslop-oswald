/** Textures the shaders share. Made on the CPU at load, a few tens of milliseconds in total. */
import * as THREE from 'three/webgpu';
import { texture, texture3D } from './tsl';

/** repeatable random numbers in 0..1 */
const random = (seed: number) => (): number => {
  seed |= 0;
  seed = seed + 0x6D2B79F5 | 0;
  let t = Math.imul(seed ^ seed >>> 15, 1 | seed);
  t = t + Math.imul(t ^ t >>> 7, 61 | t) ^ t;
  return ((t ^ t >>> 14) >>> 0) / 4294967296;
};

/** tiling 3D noise, R = soft clouds, G = finer and more broken. Both spread over 0..1 with mean 0.5. */
function makeNoise3D(n = 48): THREE.Data3DTexture {
  /** adds one octave with `p` cells per side */
  const octave = (out: Float32Array, p: number, amp: number, seed: number, ridge = false): void => {
    const rnd = random(seed), L = Float32Array.from({ length: p * p * p }, rnd), lo = new Int32Array(n), hi = new Int32Array(n), f = new Float32Array(n);
    for (let i = 0; i < n; i++) {
      const x = i * p / n, b = Math.floor(x), t = x - b;
      lo[i] = b % p;
      hi[i] = (b + 1) % p;
      f[i] = t * t * t * (t * (t * 6 - 15) + 10);
    }
    let o = 0;
    for (let z = 0; z < n; z++) for (let y = 0; y < n; y++) {
      const z0 = lo[z] * p * p, z1 = hi[z] * p * p, y0 = lo[y] * p, y1 = hi[y] * p;
      for (let x = 0; x < n; x++) {
        const row = (q: number): number => L[q + lo[x]] + (L[q + hi[x]] - L[q + lo[x]]) * f[x];
        const u = row(z0 + y0), v = row(z1 + y0), a = u + (row(z0 + y1) - u) * f[y], b = v + (row(z1 + y1) - v) * f[y], s = a + (b - a) * f[z];
        out[o++] += amp * (ridge ? 1 - Math.abs(s * 2 - 1) : s);
      }
    }
  };
  const normalise = (a: Float32Array): void => {
    const mean = a.reduce((s, x) => s + x, 0) / a.length, dev = Math.sqrt(a.reduce((s, x) => s + (x - mean) ** 2, 0) / a.length);
    for (let i = 0; i < a.length; i++) a[i] = Math.min(1, Math.max(0, .5 + (a[i] - mean) / dev * .21));
  };
  const A = new Float32Array(n * n * n), B = new Float32Array(n * n * n), d = new Uint8Array(n * n * n * 2);
  octave(A, 4, .55, 1); octave(A, 8, .28, 2); octave(A, 16, .17, 3);
  octave(B, 6, .4, 4, true); octave(B, 12, .35, 5); octave(B, 24, .25, 6);
  normalise(A);
  normalise(B);
  for (let i = 0; i < A.length; i++) { d[i * 2] = A[i] * 255; d[i * 2 + 1] = B[i] * 255; }

  const t = new THREE.Data3DTexture(d, n, n, n);
  t.name = 'noise3D';
  t.format = THREE.RGFormat;
  t.type = THREE.UnsignedByteType;
  t.wrapS = t.wrapT = t.wrapR = THREE.RepeatWrapping;
  t.minFilter = t.magFilter = THREE.LinearFilter;
  t.unpackAlignment = 1;
  t.needsUpdate = true;
  return t;
}

/** Surface detail for worn metal: RG = normal, B = roughness (0.5 = unchanged), A = scratch / dent mask. Tiles. */
function makeMetalDetail(n = 512): THREE.DataTexture {
  const height = new Float32Array(n * n), scratch = new Float32Array(n * n), grime = new Float32Array(n * n), rnd = random(77);
  const at = (x: number, y: number): number => ((y % n + n) % n) * n + ((x % n + n) % n);

  // hammer blows: many shallow overlapping dishes
  for (let k = 0; k < 520; k++) {
    const cx = Math.round(rnd() * n), cy = Math.round(rnd() * n), R = 14 + rnd() * 22, deep = .5 + rnd() * .9, m = Math.ceil(R);
    for (let y = -m; y <= m; y++) for (let x = -m; x <= m; x++) {
      const q = (x * x + y * y) / (R * R);
      if (q < 1) height[at(cx + x, cy + y)] -= deep * (1 - q) * (1 - q);
    }
  }
  // scratches: long thin arcs, mostly in families that share a direction
  for (let fam = 0; fam < 34; fam++) {
    const dir = rnd() * Math.PI, ox = rnd() * n, oy = rnd() * n, count = 6 + rnd() * 26;
    for (let k = 0; k < count; k++) {
      let x = ox + (rnd() - .5) * 190, y = oy + (rnd() - .5) * 190, a = dir + (rnd() - .5) * .35;
      const len = 20 + rnd() * rnd() * 190, deep = .25 + rnd() * rnd() * 1.5, bend = (rnd() - .5) * .006;
      for (let i = 0; i < len; i++) {
        const e = deep * Math.sin(Math.PI * i / len), p = at(Math.round(x), Math.round(y));
        height[p] -= e;
        scratch[p] += e;
        a += bend;
        x += Math.cos(a);
        y += Math.sin(a);
      }
    }
  }
  // nicks and pits
  for (let k = 0; k < 900; k++) {
    const x = rnd() * n | 0, y = rnd() * n | 0, deep = .4 + rnd() * 1.4;
    height[at(x, y)] -= deep;
    height[at(x + 1, y)] -= deep * .6;
    height[at(x, y + 1)] -= deep * .5;
    scratch[at(x, y)] += deep;
  }
  // grime for the roughness
  for (const [p, amp, seed] of [[6, .5, 11], [13, .3, 12], [29, .2, 13], [64, .16, 14]] as const) {
    const L = Float32Array.from({ length: p * p }, random(seed)), ease = (t: number): number => t * t * (3 - 2 * t);
    for (let y = 0; y < n; y++) for (let x = 0; x < n; x++) {
      const u = x * p / n, v = y * p / n, i = u | 0, j = v | 0, a = ease(u - i), b = ease(v - j), i1 = (i + 1) % p, j1 = (j + 1) % p;
      grime[y * n + x] += amp * ((L[j * p + i] * (1 - a) + L[j * p + i1] * a) * (1 - b) + (L[j1 * p + i] * (1 - a) + L[j1 * p + i1] * a) * b);
    }
  }

  const d = new Uint8Array(n * n * 4), H = (x: number, y: number): number => height[at(x, y)], S = (x: number, y: number): number => scratch[at(x, y)];
  for (let y = 0; y < n; y++) for (let x = 0; x < n; x++) {
    const i = (y * n + x) * 4, dx = (H(x + 1, y) - H(x - 1, y)) * .34, dy = (H(x, y + 1) - H(x, y - 1)) * .34, l = .5 / Math.hypot(dx, dy, 1);
    const mark = Math.min(1, (S(x, y) * 2 + S(x + 1, y) + S(x - 1, y) + S(x, y + 1) + S(x, y - 1)) / 4.2);
    d[i] = (.5 - dx * l) * 255;
    d[i + 1] = (.5 - dy * l) * 255;
    d[i + 2] = Math.min(255, Math.max(0, (.5 + (grime[y * n + x] - .58) * .95 - mark * .16) * 255));
    d[i + 3] = mark * 255;
  }
  const t = new THREE.DataTexture(d, n, n, THREE.RGBAFormat);
  t.name = 'metal detail';
  t.wrapS = t.wrapT = THREE.RepeatWrapping;
  t.magFilter = THREE.LinearFilter;
  t.minFilter = THREE.LinearMipmapLinearFilter;
  t.generateMipmaps = true;
  t.anisotropy = 8;
  t.needsUpdate = true;
  return t;
}

let noise: THREE.Data3DTexture | null = null, metal: THREE.DataTexture | null = null;
/** 3D noise lookup, tiles every 1 unit of p */
export const noise3 = (p: any): any => texture3D(noise ??= makeNoise3D(), p).level(0).rg;
/** worn metal, see `makeMetalDetail` for the channels */
export const detail = (uv: any): any => texture(metal ??= makeMetalDetail(), uv);
