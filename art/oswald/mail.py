"""Oswald's mail: heavy flattened rings, riveted, four in one, close enough that hardly any padding shows between them. One tile = TILE metres.

/Applications/Blender.app/Contents/Resources/5.1/python/bin/python3.13 art/oswald/mail.py OUTDIR
"""
import os, sys, math
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.join(os.path.dirname(HERE), 'smith'))
from detail import png, blur, normals, shrink
TILE = .0680; NX, NY = 8, 10; TAU = 2 * math.pi

def relief(W=1024):
    """height (pixels), ring number, distance to the middle of the wire, rivets, padding"""
    px, py = W / NX, W / NY; R, wide, thick, pad = px * .610, px * .142, px * .112, 280; S = W + 2 * pad; H = np.full((S, S), -1e3, np.float32); I, K, V = np.zeros_like(H), np.zeros_like(H), np.zeros_like(H); r = np.random.default_rng(11); ids = r.random((NY, NX)); jit = r.normal(0, 1, (NY, NX, 5))
    def stamp(a, b, c, w, t, i, rivet=0.0):
        x0, y0, x1, y1 = int(a - w), int(b - w), int(a + w) + 2, int(b + w) + 2
        if x0 < 0 or y0 < 0 or x1 > S or y1 > S: return
        yy, xx = np.ogrid[y0:y1, x0:x1]; d = np.sqrt((xx - a) ** 2 + (yy - b) ** 2) / w; v = c + np.maximum(1 - d ** 3.2, 0) ** .5 * t; q = (slice(y0, y1), slice(x0, x1)); up = (d < 1) & (v > H[q]); H[q][up] = v[up]; I[q][up] = i; K[q][up] = 1 - d[up]; V[q][up] = rivet
    for k in range(-2, NY + 2):
        for i in range(-2, NX + 2):
            j = jit[k % NY, i % NX]; odd = k % 2; cx, cy = (i + .5 * odd) * px + j[0] * .014 * px, k * py + j[1] * .014 * px; tilt = math.radians((25 if odd else -25) + j[2] * 2.2); R0 = R * (1 + j[3] * .012); th = np.arange(0, TAU, .03)
            x, y, z = np.cos(th) * R0, np.sin(th) * R0 * math.cos(tilt) * 1.06, np.sin(th) * R0 * math.sin(tilt) + .13 * R0 * np.cos(2 * th); rot = j[4] * .05; x, y = x * math.cos(rot) - y * math.sin(rot), x * math.sin(rot) + y * math.cos(rot); at = math.pi / 2 * (1 if odd else 3); fl = 1 + .32 * np.exp(-((th - at) / .24) ** 2)
            for a, b, c, f in zip(x + cx + pad, y + cy + pad, z, fl): stamp(a, b, c, wide * f, thick, ids[k % NY, i % NX])
            n = int(np.argmin(np.abs(th - at))); stamp(x[n] + cx + pad, y[n] + cy + pad, z[n] + thick * .55, wide * .50, thick * .75, ids[k % NY, i % NX], 1.0)
    c = (slice(pad, pad + W),) * 2; H, I, K, V = H[c], I[c], K[c], V[c]; floor = -R * .52; hole = H < floor; return np.maximum(H, floor), I, K, V, hole

def textures(folder, res=1024):
    """base, orm and normal PNG of the tile. Returns the paths"""
    h, i, k, v, hole = relief(); W = h.shape[0]; yy, xx = np.mgrid[0:W, 0:W] / W; w = lambda fx, fy, p: np.sin(TAU * (fx * xx + fy * yy) + p); quilt = .5 + .25 * w(64, 64, 0) + .25 * w(-64, 64, 1.3); h = h + hole * quilt * 1.6; lo, hi = h.min(), h.max(); u = (h - lo) / (hi - lo)
    ao = np.ones_like(h)
    for s, g in ((4, .7), (10, .9), (26, .8)): ao *= np.clip(1 - g * np.maximum(blur(u, s) - u, 0) * 1.6, .03, 1)
    crev = np.clip(np.maximum((blur(h, 2.6) - h) / 2.4, (blur(h, 7.0) - h) / 6.5), 0, 1) ** .8; ao *= 1 - .70 * crev                     # the shadow line where one ring dives under the next
    m = 1 - hole; top = np.clip(k * 1.7, 0, 1) ** .8 * np.clip(u * 1.5 - .35, 0, 1); rng = np.random.default_rng(3); grain = blur(rng.normal(0, 1, h.shape).astype(np.float32), 1.6); grain /= grain.std(); blotch = blur(rng.normal(0, 1, h.shape).astype(np.float32), 46); blotch /= blotch.std(); old = np.clip((i - .72) * 3.0 + blotch * .25 + grain * .04, 0, 1)
    col = np.array([.026, .027, .031]) + np.array([.150, .153, .168]) * np.clip(.02 + .34 * i + .80 * top + .018 * grain - .45 * crev, 0, 1)[..., None]; col = col + (np.array([.085, .046, .024]) - col) * (old * .55)[..., None]; col = col * (1 + .55 * v * top)[..., None]; col = np.where(hole[..., None], np.array([.0125, .0105, .0095]) * (.5 + quilt)[..., None], col) * (.16 + .84 * ao[..., None])
    q = W // res; n = shrink(normals(blur(h, 1.1), 1.0), q); L = np.linalg.norm(n, axis=-1); rough = np.where(hole, .95, np.clip(.50 - .20 * top + .16 * old + .20 * (1 - ao) + .03 * grain, .2, 1)); rough = shrink(rough, q)[..., 0]; rough = np.sqrt(np.sqrt(np.minimum(rough ** 4 + np.minimum((1 - L) / L, .12), 1))); metal = m * np.clip(ao * 1.6, .3, 1) * (1 - .45 * old)
    srgb = lambda x: np.where(x <= .0031308, x * 12.92, 1.055 * np.maximum(x, 1e-9) ** (1 / 2.4) - .055); out = {}
    for name, a in (('base', srgb(np.clip(shrink(col, q), 0, 1))), ('orm', np.stack([shrink(ao, q)[..., 0], rough, shrink(metal, q)[..., 0]], -1)), ('normal', n / L[..., None] * .5 + .5)): out[name] = os.path.join(folder, f'mail_{name}.png'); png(out[name], a)
    return out
if __name__ == '__main__': os.makedirs(sys.argv[1], exist_ok=True); print(textures(sys.argv[1]))
