"""Vectorised gradient noise. All functions take (N,3) points and return (N,)."""
import numpy as np

def _hash(ix, iy, iz, seed):
    h = (ix.astype(np.uint32) * np.uint32(374761393) + iy.astype(np.uint32) * np.uint32(668265263)
         + iz.astype(np.uint32) * np.uint32(2147483647) + np.uint32(seed & 0xffffffff) * np.uint32(3266489917))
    h = (h ^ (h >> np.uint32(13))) * np.uint32(1274126177)
    h = (h ^ (h >> np.uint32(16))) * np.uint32(2246822519)
    return h ^ (h >> np.uint32(13))

_G = np.array([[1, 1, 0], [-1, 1, 0], [1, -1, 0], [-1, -1, 0], [1, 0, 1], [-1, 0, 1], [1, 0, -1], [-1, 0, -1],
               [0, 1, 1], [0, -1, 1], [0, 1, -1], [0, -1, -1], [1, 1, 0], [-1, 1, 0], [0, -1, 1], [0, -1, -1]], np.float64)

def perlin(P, seed=0):
    """-1..1 roughly"""
    P = np.atleast_2d(np.asarray(P, np.float64)); i = np.floor(P).astype(np.int64); f = P - i
    u = f * f * f * (f * (f * 6 - 15) + 10); r = np.zeros(len(P))
    with np.errstate(over='ignore'):
        for dx in (0, 1):
            for dy in (0, 1):
                for dz in (0, 1):
                    g = _G[_hash(i[:, 0] + dx, i[:, 1] + dy, i[:, 2] + dz, seed) & np.uint32(15)]
                    d = f - (dx, dy, dz)
                    w = (u[:, 0] if dx else 1 - u[:, 0]) * (u[:, 1] if dy else 1 - u[:, 1]) * (u[:, 2] if dz else 1 - u[:, 2])
                    r += w * (g * d).sum(1)
    return r * 1.15

def fbm(P, seed=0, octaves=4, gain=.5, lac=2.03):
    P = np.atleast_2d(np.asarray(P, np.float64)); a, r, n = 1.0, 0.0, 0.0
    for o in range(octaves):
        r = r + a * perlin(P, seed + o * 101); n += a; a *= gain; P = P * lac + 17.13
    return r / n * 1.4

def ridged(P, seed=0, octaves=4, gain=.5):
    P = np.atleast_2d(np.asarray(P, np.float64)); a, r, n = 1.0, 0.0, 0.0
    for o in range(octaves):
        r = r + a * (1 - np.abs(perlin(P, seed + o * 77)) * 2); n += a; a *= gain; P = P * 2.07 + 9.7
    return r / n

def worley(P, seed=0):
    """distance to nearest and second nearest feature point (F1, F2), plus the id of the nearest one"""
    P = np.atleast_2d(np.asarray(P, np.float64)); i = np.floor(P).astype(np.int64); f = P - i
    d1 = np.full(len(P), 9.0); d2 = d1.copy(); cid = np.zeros(len(P), np.uint32)
    with np.errstate(over='ignore'):
        for dx in (-1, 0, 1):
            for dy in (-1, 0, 1):
                for dz in (-1, 0, 1):
                    h = _hash(i[:, 0] + dx, i[:, 1] + dy, i[:, 2] + dz, seed)
                    o = np.stack([(h & np.uint32(1023)) / 1023., ((h >> np.uint32(10)) & np.uint32(1023)) / 1023., ((h >> np.uint32(20)) & np.uint32(1023)) / 1023.], 1)
                    d = np.sqrt(((o + (dx, dy, dz) - f) ** 2).sum(1)); c = d < d1
                    d2 = np.where(c, d1, np.minimum(d2, d)); d1 = np.where(c, d, d1); cid = np.where(c, h, cid)
    return d1, d2, cid

def smooth(a, b, x):
    t = np.clip((np.asarray(x, np.float64) - a) / (b - a), 0, 1); return t * t * (3 - 2 * t)


class Waves:
    """cheap smooth random field for tiny point sets: a handful of random plane waves, about -1..1"""
    def __init__(s, rng, freq, n=5, dim=2):
        k = rng.normal(0, 1, (n, dim)); k /= np.linalg.norm(k, axis=1, keepdims=True) + 1e-9; s.k = (k * (freq * rng.uniform(.6, 1.7, (n, 1)) * 6.283)).T
        s.p = rng.uniform(0, 6.283, n); s.a = 1.35 / np.sqrt(n)
    def __call__(s, q): return np.sin(q @ s.k + s.p).sum(1) * s.a
