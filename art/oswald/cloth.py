"""CLOTH: painted textures of Oswald's half cape, tabard and skirt. numpy only, works without Blender:

/Applications/Blender.app/Contents/Resources/5.1/python/bin/python3.13 art/oswald/cloth.py OUT_FOLDER [Cloth_Cape ...]

Black wool of a king's household, singed and torn, hemmed with a row of golden flames, and his device: a crown before a burning sun whose lowest ray is a sword.
Laid out in metres on the cut cloth (width per height below = what soft.py builds), row 0 = pinned top edge. base (sRGB + alpha mask), orm, normal.
The cut is a true distance to the ragged border: only what hangs from the pinned row by at least 6 mm of cloth is left, so nothing floats, and the mask is a soft ramp of that distance, so its edge is a clean line.
"""
import os, sys, math
import numpy as np
sys.path.append(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'smith'))
from detail import png, blur
TAU = 2 * math.pi; srgb = lambda x: np.where(x <= .0031308, x * 12.92, 1.055 * np.maximum(x, 1e-9) ** (1 / 2.4) - .055)
def sm(a, b, x): t = np.clip((x - a) / (b - a + 1e-12), 0, 1); return t * t * (3 - 2 * t)
def mix(a, b, t): return a + (b - a) * t
def cells(a): return float(max(np.abs(np.diff(a[::8, ::8], axis=1)).max(initial=0), np.abs(np.diff(a[::8, ::8], axis=0)).max(initial=0))) / 8
def upscale(A, k, shape):
    """bilinear, samples at every k-th pixel"""
    if k == 1: return A
    H, W = shape; i = np.arange(H, dtype=np.float32) / k; j = i.astype(np.int32); f = (i - j)[:, None]; A = A[j] * (1 - f) + A[j + 1] * f; i = np.arange(W, dtype=np.float32) / k; j = i.astype(np.int32); f = (i - j)[None]; return A[:, j] * (1 - f) + A[:, j + 1] * f
def octave(x, y, f, seed, k):
    H, W = x.shape
    if k > 1: r, c = np.minimum(np.arange(0, H + k, k), H - 1), np.minimum(np.arange(0, W + k, k), W - 1); x, y = x[np.ix_(r, c)], y[np.ix_(r, c)]
    x, y = x * np.float32(f), y * np.float32(f); g = np.random.RandomState(seed).rand(256, 256).astype(np.float32) * TAU; gx, gy = np.cos(g).ravel(), np.sin(g).ravel(); xi, yi = np.floor(x).astype(np.int32), np.floor(y).astype(np.int32); fx, fy = x - xi, y - yi; u, v = fx * fx * (3 - 2 * fx), fy * fy * (3 - 2 * fy); xa, xb, ya, yb = xi & 255, (xi + 1) & 255, (yi & 255) << 8, ((yi + 1) & 255) << 8
    i = ya + xa; p = gx[i] * fx + gy[i] * fy; i = ya + xb; q = gx[i] * (fx - 1) + gy[i] * fy; p += (q - p) * u; i = yb + xa; r_ = gx[i] * fx + gy[i] * (fy - 1); i = yb + xb; q = gx[i] * (fx - 1) + gy[i] * (fy - 1); r_ += (q - r_) * u; return (p + (r_ - p) * v) * np.float32(1.5)
def fbm(x, y, seed, n=4, gain=.55):
    """gradient noise, about -1..1. Slow octaves are computed on a coarser grid"""
    x, y = [np.asarray(q, np.float32) for q in np.broadcast_arrays(x, y)]; step = max(cells(x), cells(y), 1e-9); s, a, t, k0 = None, 1., 0, 0
    for i in range(n):
        k = 1
        while k < 32 and step * 2 ** i * k * 2 < .20: k *= 2
        o = octave(x, y, 2 ** i, seed + i * 7, k) * a
        if s is None: s = o
        elif k == k0: s += o
        else: H, W = x.shape; r = np.minimum(np.arange(0, H + k, k), H - 1) if k > 1 else np.arange(H); c = np.minimum(np.arange(0, W + k, k), W - 1) if k > 1 else np.arange(W); m = k0 // k; q = upscale(s, m, (min((s.shape[0] - 1) * m, len(r)), min((s.shape[1] - 1) * m, len(c)))); q = q if q.shape == o.shape else np.pad(q, ((0, o.shape[0] - q.shape[0]), (0, o.shape[1] - q.shape[1])), 'edge'); s = q + o
        t += a; a *= gain; k0 = k
    return upscale(s, k0, x.shape) / t
def noise(x, y, seed): return fbm(x, y, seed, 1)

def device(x, y):
    """crowned sun, signed distance (> 0 inside) in units of the ray length. y up"""
    r = np.hypot(x, y); a = np.arctan2(x, y); n = 8; near = lambda q: ((q / TAU * n + .5) % 1 - .5) * TAU / n * r; big, small = near(a), near(a + math.pi / n)
    rays = np.minimum(np.minimum(np.clip((1.0 - r) / .52, 0, 1) ** .85 * .085 - np.abs(big), r - .50), (.985 - r) * .5); w = .035 * np.sin((r - .5) * 15) * np.sign(x + 1e-6); fl = np.minimum(np.minimum(np.clip((.86 - r) / .36, 0, 1) ** .7 * .070 - np.abs(small + w), r - .50), (.84 - r) * .5)
    sword = np.minimum(np.minimum(.050 * sm(-2.02, -1.80, y) + .010 * sm(-1.0, -1.5, y) * 0 - np.abs(x), -.50 - y), y + 2.02); fuller = np.minimum(.010 - np.abs(x), np.minimum(-.62 - y, y + 1.65)); guard = np.minimum(np.minimum(.215 - np.abs(x), .030 + .035 * np.abs(x) - np.abs(y + .60 - .30 * x * x)), 9)
    ring = .020 - np.abs(r - .465); disc = .415 - r; cx, cy = np.abs(x), y + .02; tooth = np.maximum(np.maximum(.26 - 3.4 * np.abs(x), .14 - 3.2 * np.abs(cx - .115)), .19 - 3.0 * np.abs(cx - .225) + .3 * (cx - .2)); crown = np.minimum(np.minimum(tooth - cy + .02, cy + .17), .235 + .12 * (cy + .1) - cx) * .5; slot = np.minimum(.013 - np.abs(cy + .085), .22 - cx); gem = .020 - np.hypot((cx - .115) * 1.0, cy + .015)
    return np.maximum.reduce([rays, fl, np.minimum(sword, -fuller), guard, ring, np.minimum(disc, -np.maximum(np.minimum(np.minimum(crown, -slot), -gem), -9))])

def flames(t, s, p, h):
    """border: tongues of fire growing inwards from a cord. t along the hem, s metres from the edge"""
    i = np.floor(t / p); q = (t / p - i - .5) * p; k = i % 3; H = h * np.where(k == 0, 1.0, np.where(k == 1, .66, .80)); z = np.clip((s - .20 * h) / (H - .20 * h), 0, 1); lean = p * (.42 * z ** 2.2 - .13 * np.sin(z * math.pi)); half = p * .37 * (1 - z) ** .75 * (1 - .55 * np.exp(-((z - .10) / .10) ** 2)); f = np.minimum(np.minimum(half - np.abs(q - lean), s - .23 * h), H - s)
    core = np.minimum(half * .34 - np.abs(q - lean), .55 * H - s); cord = .020 * h - np.abs(s - .085 * h); cord2 = .030 * h - np.abs(s - .165 * h); drop = h * .055 - np.hypot(((t / p) % 1 - .5) * p * 1.0 + p * .5 - np.where((t / p) % 1 < .5, 0, p), s - .30 * h); return np.maximum.reduce([np.minimum(f, -core), cord, cord2, drop])

pale_ = lambda d: sm(.0050, .0010, d)
def away(out, du, dv, R):
    """metres from every texel to the nearest one where `out` is true, at most R. du = width of a texel in every row (H, 1), dv = its height"""
    H, W = out.shape; i = np.arange(H, dtype=np.float32)[:, None]; up = np.maximum.accumulate(np.where(out, i, np.float32(-1e6)), 0); dn = np.minimum.accumulate(np.where(out, i, np.float32(1e6))[::-1], 0)[::-1]; g = np.minimum(np.minimum(i - up, dn - i) * np.float32(dv), np.float32(R)) ** 2; best = g.copy()
    for k in range(1, int(R / float(du.min())) + 2): q = (k * du).astype(np.float32) ** 2; np.minimum(best[:, k:], g[:, :-k] + q, out=best[:, k:]); np.minimum(best[:, :-k], g[:, k:] + q, out=best[:, :-k])
    return np.sqrt(best)
def hanging(m):
    """the part of a mask that hangs together with its top row"""
    up = [0]; rows = []; find = lambda i: i if up[i] == i else find(up[i]); ps = pe = pi = np.zeros(0, int)
    for r in range(len(m)):
        e = np.flatnonzero(np.diff(np.concatenate([[False], m[r], [False]]).astype(np.int8))); a, b = e[::2], e[1::2]; ix = []
        for x, y in zip(a, b):
            near = pi[(ps <= y) & (pe >= x)]
            if not r: ix.append(0); continue
            if not len(near): up.append(len(up)); ix.append(len(up) - 1); continue
            z = [find(int(q)) for q in near]; k = min(z); ix.append(k)
            for q in z: up[q] = k
        ps, pe, pi = a, b, np.array(ix, int); rows.append((a, b, pi))
    o = np.zeros_like(m)
    for r, (a, b, ix) in enumerate(rows):
        for x, y, k in zip(a, b, ix):
            if find(int(k)) == 0: o[r, x:y] = True
    return o
def tailor(d, du, dv, neck=.003, R=.012):
    """raw cut (> 0 inside) -> true signed distance to the border of the piece that is really sewn on: no islands, nothing that hangs by less than 2 x neck. Points of strips may be thinner than that for one centimetre"""
    m = d > 0; keep = hanging(away(~m, du, dv, neck * 1.5) > neck); m = hanging(m & (away(keep, du, dv, neck + .010) < neck + .0095)); return away(~m, du, dv, R) - away(m, du, dv, R), m
def threads(m, D, w, du, dv, n, R, long=.034):
    """loose warp threads that hang from the torn hem, curled at the end"""
    H, W = m.shape; edge = np.argwhere(m[:-1] & ~m[1:]); out = np.full_like(D, -9.0)
    for r, c in edge[R.integers(0, len(edge), n)]:
        L = float(np.clip(R.lognormal(math.log(long), .55), .008, .10)); y = np.arange(max(r - int(.010 / dv), 0), min(r + int(L / dv), H - 1)); t = np.clip((y - r) * dv / L, 0, 1); b = R.normal(0, .30); x = c * du[r, 0] + (b * t ** 1.6 + .10 * np.sin(t * R.uniform(3, 9) + R.uniform(0, 6)) * t) * L; half = np.maximum(.00062 * (1 - .5 * t), .85 * du[y, 0]) * np.minimum(1, (1 - t) * 14 + .35)
        x = x / du[r, 0] * du[r, 0] / du[y, 0] + (.5 - .5 * du[r, 0] / du[y, 0]) * W; k = int(half.max() / du.min()) + 3; j = np.round(x).astype(int)[:, None] + np.arange(-k, k + 1); ok = (j >= 0) & (j < W); yy = np.broadcast_to(y[:, None], j.shape); v = half[:, None] - np.abs(j - x[:, None]) * du[y]; np.maximum.at(out, (yy[ok], j[ok]), v[ok].astype(np.float32))
    return out

def garment_(name, out, W, H, width, L, seed, tears, holes, band, hem, dev=None, keep=.0, folds=4.0, tone=1.0, loose_=60):
    u, v = np.meshgrid((np.arange(W, dtype=np.float32) + .5) / W, (np.arange(H, dtype=np.float32) + .5) / H); w = np.interp(v, np.linspace(0, 1, len(width)), width).astype(np.float32); x, y = (u - .5) * w, v * L; du, dv = w / W, L / H; px = np.maximum(du, dv); R = np.random.RandomState(seed)
    # ---- relief: soft folds (the big ones are in the grid), creases, twill
    pipe = lambda q: 1 - 2 * np.abs(np.sin(q * math.pi)) ** 1.6; q = u * folds + .55 * noise(u * 2.4 + 3, v * 1.5, seed); f1 = pipe(q) * mix(.5, 1, sm(-.5, .5, noise(q * .9 + 7, v * 1.3, seed + 1))); q = u * folds * 2.7 + .7 * noise(u * 5, v * 1.7, seed + 2) + .35 * noise(u * 12, v * 2.6, seed + 41); f2 = pipe(q) * sm(-.4, .5, noise(q * .8 + 3, v * 2 + 5, seed + 3))
    g = sm(.0, .30, v); big = fbm(x * 6 + 9, y * 6, seed + 4, 4); crease = np.clip(1 - np.abs(fbm(x * 11 + big * .5, y * 7, seed + 5, 3)) * 3.2, 0, 1) ** 4; crease2 = np.clip(1 - np.abs(fbm(x * 23 + 5, y * 17 + big, seed + 55, 3)) * 3.6, 0, 1) ** 5; mid = fbm(x * 28, y * 28, seed + 6, 4); fine = fbm(x * 170, y * 170, seed + 7, 3)
    tw = .5 + .5 * np.sin((x * .62 + y) * TAU / .0036 + 1.2 * noise(x * 90, y * 90, seed + 8)); slub = noise(x * 60, y * 900, seed + 9) * .5 + noise(x * 900, y * 60, seed + 10) * .5
    h = .0036 * f1 * g + .0026 * f2 * mix(1.2, .7, v) + .0022 * big + .0013 * crease + .0007 * crease2 + .0008 * mid + .00025 * fine + .00016 * tw + .00016 * slub
    # ---- cut. d = metres inside the ragged border
    fine_x = 1 / max(.0038, 4.2 * float(du.max())); side = np.minimum(u, 1 - u) * w; ns = fbm(np.where(u < .5, 3.3, 8.8), y * 13, seed + 11, 4); sd = side - .003 - .010 * np.clip(ns + .12, 0, 1) - .10 * np.clip(ns - .40, 0, 1) * sm(.15, .5, v) - .0008 * noise(0 * x + 4.4, y * 190, seed + 12)
    e = [0.] + [t[0] for t in sorted(tears)] + [1.]; cut = 0 * x
    for i, (a, b) in enumerate(zip(e[:-1], e[1:])):                                                  # every strip between two rips ends in its own point
        mu = (a + b) / 2 + R.uniform(-.28, .28) * (b - a); tip = R.uniform(0, 1) ** 1.5 * hem * 1.7; z = np.abs(u - mu) / (b - a) * 2; cut = np.where((u >= a) & (u < b), tip + hem * 1.25 * np.clip(z, 0, 2) ** R.uniform(.9, 1.8), cut)
    fringe = .0075 * np.abs(noise(x * fine_x, 0 * y + .7, seed + 14)) ** .7 * sm(-.5, .3, noise(x * 21, 0 * y + 3.1, seed + 15)); hd = (1 - v) * L - cut - hem * .42 * np.clip(.4 + 1.5 * fbm(x * 17, 0 * y + 1.7, seed + 12, 3), .0, 2) - fringe - .001; d = np.minimum(sd, hd)
    for i, (tu, tv, tw_, sl) in enumerate(sorted(tears)):                                            # rips follow the warp: nearly straight, a small step aside now and then, open like a wedge
        t = np.clip((v - (1 - tv)) / tv, 0, 1); step = np.round(1.6 * noise(v * 13 + i * 3.3, 0 * v + i, seed + 30 + i)) * .0016; c = tu + sl * (1 - t) + (.010 * noise(v * 5 + i * 3, 0 * v + i, seed + 20 + i) + .0014 * noise(v * L * 170, 0 * v + i, seed + 25 + i) + step) / np.maximum(w, .1); half = tw_ * (.30 * t ** .6 + .70 * t ** 1.8) * (1 + .35 * noise(v * 9, 0 * v + 5.5 * i, seed + 40 + i)) + .0011 * sm(0, .06, t); k = np.abs(u - c) * w - half; d = np.where(v > 1 - tv, np.minimum(d, k), d)
    bridge = np.full_like(d, -9.0)
    for i, (hu, hv, ln, wd, an) in enumerate(holes):                                                 # stabs and burns: a lens that gapes, a warp thread left across
        a = math.radians(an); X, Y = (u - hu) * w, (hv - v) * L; p, r = X * math.cos(a) + Y * math.sin(a), Y * math.cos(a) - X * math.sin(a); r = r + .30 * wd * noise(p / ln * 1.8, 0 * p + i * 2.9, seed + 90 + i); z = np.clip(1 - (p / ln) ** 2, 0, 1); z = np.abs(r) - wd * z ** .75 * (1 + .30 * noise(p * 95 + i * 5, np.sign(r) * 2.3, seed + 50 + i)); d = np.minimum(d, np.where(np.abs(p) < ln, z, np.hypot(np.abs(p) - ln, r)))
        if wd > .006: q = p - ln * .35 * math.sin(i * 2.4 + 1) + .25 * r; bridge = np.maximum(bridge, np.where((np.abs(p) < ln) & (np.abs(r) < wd * 1.6), np.maximum(.0007, .9 * px) - np.abs(q), -9))
    duv = (du * np.ones((H, 1), np.float32))[:, :1] if np.ndim(du) else np.full((H, 1), du, np.float32); d, m = tailor(d, duv, dv); G = np.random.default_rng(seed); loose = np.maximum(threads(m, d, w, duv, dv, int(loose_), G), bridge); hair = sm(0, .0004, loose) * (d < .0003); cloth_ = d; D = np.maximum(d, loose); alpha = blur(np.clip(D / (2.4 * px) + .5, 0, 1)[..., None], .55, (False, False))[..., 0]
    # ---- gold thread
    ed = np.minimum(np.minimum(side, L * 9) if name == 'Cloth_Cape' else side, (1 - v) * L); along = np.where(side < (1 - v) * L, y, x + 7); orn = flames(along, ed - .003, band * .62, band); pa = px * .9; border = sm(-pa, pa, orn); wear = fbm(x * 12, y * 12, seed + 16, 5, .68); left = sm(-.13, .10, wear + .12 + keep - .55 * sm(.55, 1.0, v)) ; thread = border * left; edge = np.exp(-(orn / .0010) ** 2) * left; ghost = border * (1 - left); inside = orn
    if dev:
        cx, cy, r = dev; m = device((x - cx) / r, (cy - y) / r) * r; k = sm(-pa, pa, m); wd = fbm(x * 9 + 4, y * 9, seed + 17, 5, .72); kp = sm(-.12, .10, wd + .02 + keep); thread = np.maximum(thread, k * kp); edge = np.maximum(edge, np.exp(-(m / .0010) ** 2) * kp); ghost = np.maximum(ghost, k * (1 - kp)); inside = np.maximum(inside, m)
    sat = .5 + .5 * np.sin((x * .8 - y * .6) * TAU / .0021 + 1.5 * noise(x * 40, y * 40, seed + 18)); pad = np.clip(inside / .004, 0, 1) ** .5; h = h + thread * (.0008 + .0012 * pad + .00020 * sat) - .0004 * ghost
    h = h + .0005 * pale_(cloth_) * noise(x * 800, y * 200, seed + 36);
    seam = np.exp(-((ed - .0032) / .0012) ** 2); h = h + .0008 * sm(.008, .005, ed) * (ed > 0)
    for pu in ((.36, .70) if name == 'Cloth_Cape' else ()): e_ = (u - pu) * w + .004 * noise(v * 3, 0 * v + pu * 9, seed + 19); h -= .0015 * np.exp(-(e_ / .0018) ** 2); h += .0007 * np.exp(-((e_ - .005) / .004) ** 2)
    # ---- colour: soot-black wool that sun and rain have turned brown and grey, dust on every fold that stands out, ash and mud below, dried blood
    c3 = lambda *q: np.array(q, np.float32); val = np.clip(.44 + .15 * f1 * g + .13 * f2 + .36 * big + .30 * mid + .22 * fine + .14 * (tw - .5) + .12 * slub, 0, 1); col = mix(c3(.0112, .0099, .0087), c3(.0800, .0705, .0620), val[..., None]); bleach = np.clip(sm(.5, .0, v) * .35 + .40 * np.clip(f1, 0, 1) * g + .7 * big + .5 * crease, 0, 1) * .50; col = mix(col, c3(.138, .112, .090) * (.6 + .8 * val[..., None]), bleach[..., None]); blue = sm(.05, .5, fbm(x * 4 + 11, y * 3, seed + 23, 4)); col = col * mix(c3(1, 1, 1), c3(.86, .93, 1.10), (blue * .6)[..., None])
    crest = np.clip(sm(.10, .95, f1) * mix(.35, 1, g) * .75 + sm(.35, 1.0, f2) * .45, 0, 1) * sm(-.45, .30, fbm(x * 9 + 2, y * 6, seed + 51, 4)); col = mix(col, c3(.205, .176, .142) * (.55 + .8 * val[..., None]), (crest * .36)[..., None])      # dust and felted, faded wool
    col = col * tone                                                                                 # folds have to show against a lit hall
    pit = np.clip(1 - .50 * sm(-.05, -1.0, f1) * g - .28 * sm(0, -1.0, f2), .3, 1); col = col * pit[..., None]
    mud = sm(.42, 1.05, v + .24 * fbm(x * 7, y * 3, seed + 24, 5, .6) + .08 * f1); sp = fbm(x * 46, y * 22, seed + 25, 5, .68); splash = sm(.14, .75, sp + .95 * sm(.60, 1.05, v) - .32) * (.45 + .55 * sm(-.3, .5, fbm(x * 170, y * 90, seed + 26, 3))); wet = sm(.72, 1.02, v + .12 * noise(x * 9, y * 3, seed + 27)); stain = sm(.20, .42, fbm(x * 3.6 + 20, y * 3.2, seed + 28, 5)); rim = sm(.05, .0, np.abs(fbm(x * 3.6 + 20, y * 3.2, seed + 28, 5) - .22))
    col = mix(col, c3(.036, .0275, .0205) * (.7 + .6 * val[..., None]), (mud * .66)[..., None]); col = mix(col, c3(.128, .099, .070) * (.55 + .7 * val[..., None]), (splash * .72 * (1 - .4 * wet))[..., None]); col = col * (1 - .32 * wet)[..., None]; col = mix(col, np.array([.030, .0055, .0045], np.float32) * (.6 + .7 * val[..., None]), (stain * .62)[..., None]); col = mix(col, col * .55, (rim * .5)[..., None])
    shine = np.clip(.30 + .55 * sat + .30 * pad - .25 * (1 - pit), 0, 1.2); gold = np.array([.560, .315, .085], np.float32) * shine[..., None]; gold = mix(gold, np.array([.78, .52, .20], np.float32), (np.clip(sat - .55, 0, 1) * pad * .9)[..., None]); dirt = np.clip(.10 + mud * .60 + stain * .45 + .55 * sm(.05, -.45, wd if dev else wear), 0, .88); gold = mix(gold, np.array([.050, .030, .016], np.float32), dirt[..., None]); col = mix(col, gold, (thread * .95)[..., None]); col = col * (1 - .55 * edge * (1 - thread) - .25 * edge * thread)[..., None]; hole = noise(x * 520, y * 520, seed + 29) > .35; col = mix(col, np.array([.060, .038, .020], np.float32) * (.5 + val[..., None]), (ghost * (.30 + .5 * hole) * .55)[..., None])      # needle holes and paler wool where the thread is gone
    burn = sm(.10, .42, fbm(x * 6 + 31, y * 5, seed + 33, 4)); char = sm(.016, .001, cloth_) * .72 * burn; col = col * (1 - char)[..., None]                                                    # singed in places. Everywhere else the border is frayed: bare, pale fibres
    wide = .0008 + .0052 * sm(-.42, .50, noise(x * 38, y * 26, seed + 37) + .5 * noise(x * 150, y * 60, seed + 38)); fib = .5 + .5 * noise(x * 900, y * 160, seed + 35); pale = np.maximum(sm(1.0, .15, (cloth_ + .0010 * noise(x * 700, y * 300, seed + 34)) / wide) * (1 - burn * .9) * (.35 + .65 * fib), hair * .9); col = mix(col, c3(.215, .180, .136) * (.45 + .85 * fib)[..., None], (pale * .60)[..., None])
    rough = np.clip(np.clip(.93 + .04 * mid - .10 * wet * (1 - splash) - .05 * stain, .85, 1) - .50 * thread * (1 - dirt * .8), .36, 1); ao = np.clip(pit - .10 * (1 - sm(.0, .008, cloth_)) + .1 * thread, .2, 1); metal = thread * (1 - dirt) * .8
    gx, gy = np.gradient(h, axis=1) / du, np.gradient(h, axis=0) / dv; n = np.stack([-gx, gy, np.ones_like(h)], -1); n[..., :2] *= 1.15; n /= np.linalg.norm(n, axis=-1, keepdims=True)
    m = (alpha > .5).astype(np.float32); c_, w_ = blur(col * m[..., None], 6, (False, False)), blur(m[..., None], 6, (False, False)); col = np.where(m[..., None] > 0, col, np.where(w_ > .01, c_ / np.maximum(w_, .01), .012)); os.makedirs(out, exist_ok=True); f = {}
    for k, a in (('base', np.concatenate([srgb(np.clip(col, 0, 1)), alpha[..., None]], -1)), ('orm', np.stack([ao, rough, metal], -1)), ('normal', n * .5 + .5)): f[k] = os.path.join(out, f'{name.lower()}_{k}.png'); png(f[k], a)
    sh = lambda a: a.reshape(H // 4, 4, W // 4, 4, -1).mean((1, 3)).astype(np.float16); np.savez(os.path.join(out, name.lower() + '_small.npz'), base=sh(np.clip(col, 0, 1)), alpha=sh(alpha)[..., 0], gold=sh(thread)[..., 0], ao=sh(ao)[..., 0]); return f

PIECES = {                                                                                           # widths from the pinned row to the hem in metres, length
    'Cloth_Cape': dict(tone=1.0, W=1024, H=2048, width=(.379, .434, .501, .578, .659, .737, .806, .859, .903), L=1.127, seed=5, band=.068, hem=.095, keep=.05, folds=8, dev=(.0, .490, .190), loose_=90,
        tears=((.09, .26, .012, .02), (.205, .46, .022, .03), (.335, .33, .014, -.02), (.45, .60, .026, -.03), (.575, .24, .012, .01), (.69, .42, .020, .025), (.80, .18, .010, 0), (.905, .52, .020, -.03)),
        holes=((.300, .520, .034, .0075, 78), (.735, .400, .044, .0105, 82), (.130, .610, .036, .0095, 74), (.560, .690, .046, .0120, 86), (.870, .330, .026, .0050, 96))),
    'Cloth_Tabard': dict(tone=.92, W=1024, H=2048, width=(.144, .186, .19, .194, .199, .204, .208, .213), L=.642, seed=12, band=.036, hem=.060, keep=.08, folds=2.4, dev=(.0, .225, .074), loose_=46,
        tears=((.17, .22, .008, .02), (.415, .36, .011, .02), (.665, .50, .013, -.03), (.86, .19, .008, 0)), holes=((.255, .565, .034, .0058, 84),)),
    'Cloth_Skirt': dict(tone=.98, W=512, H=1024, width=(.100, .135, .163, .241, .335, .417, .433, .434), L=.753, seed=31, band=.026, hem=.095, keep=.04, folds=3, dev=(.0, .455, .078), loose_=50,
        tears=((.15, .34, .009, .02), (.335, .56, .016, .03), (.52, .26, .010, 0), (.70, .63, .018, -.03), (.87, .36, .011, -.02)),
        holes=((.300, .420, .026, .0055, 82), (.450, .640, .030, .0080, 80), (.800, .560, .024, .0055, 96)))}
def garment(name, out): return garment_(name, out, **PIECES[name])
if __name__ == '__main__':
    half = float(os.environ.get('SCALE', 1))
    for n in sys.argv[2:] or PIECES: import time; t = time.time(); P = dict(PIECES[n]); P['W'], P['H'] = int(P['W'] * half), int(P['H'] * half); garment_(n, sys.argv[1], **P); print(n, round(time.time() - t, 1), 's, cpu', round(time.process_time(), 1))
