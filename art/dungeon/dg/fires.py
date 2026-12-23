"""Fire holders: wall cressets, the two standing braziers, candles in their own wax."""
import numpy as np
from .kit import *
from . import layout as L
from .piers import region_of
V = np.asarray
IR, WD = 'env_iron', 'env_wood'

def candle(mb, p, h, r, seed=0, lit=True, mat='env_wax'):
    """burnt down unevenly, with a skirt of wax"""
    rng = np.random.default_rng(seed); p = V(p, float); lean = rng.normal(0, .035, 2) * h; k = 7 if r > .030 else 5; a = np.linspace(0, 2 * np.pi, k + 1); ph = rng.uniform(0, 6.28)
    pr = [(r * rng.uniform(1.9, 2.8), .0), (r * 1.5, min(.014, h * .2)), (r * 1.04, min(.034, h * .5)), (r * 1.02, h * .94), (r * .80, h), (0, h - min(.012, h * .15))]; foot = min(.05, h * .6); tip = min(.012, h * .10)
    G = np.stack([np.c_[p[0] + lean[0] * z / h + q * (1 + .16 * np.sin(2 * a + ph) * (z < foot) + .05 * np.sin(3 * a + ph)) * np.cos(a), p[1] + lean[1] * z / h + q * (1 + .16 * np.sin(2 * a + ph) * (z < foot)) * np.sin(a), np.full(k + 1, p[2] + z) + (tip * np.sin(a + ph) if .5 * h < z else 0)] for q, z in pr])
    ch = mb.chart(h + .05, 6.3 * r * 1.2, 60); mb.grid(mat, G, np.stack(np.broadcast_arrays(a[None] / 6.28 * .2, V([z for _, z in pr])[:, None]), -1), LM=np.stack(np.broadcast_arrays(V([z for _, z in pr])[:, None], a[None] / 6.28 * 6.3 * r * 1.2), -1), chart=ch, flip=True, tint=rng.uniform(.75, 1.1), cav=np.broadcast_to(V([.8, .5, .2, 0, 0, .2])[:, None], (6, k + 1)).copy())
    if lit:
        o = p + (lean[0], lean[1], h - .004); s = rng.uniform(.8, 1.25); lathe(mb, 'env_flame', o, [(.001, 0), (.0075 * s, .010 * s), (.0085 * s, .020 * s), (.004 * s, .040 * s), (.0003, .058 * s)], 4, axis=(rng.normal(0, .04), rng.normal(0, .04), 1), bake=False, dens=1)
    return h
def candles(mb, spots, seed, hmin=.05, hmax=.24, p_lit=.72):
    rng = np.random.default_rng(seed)
    for k, p in enumerate(spots): candle(mb, p, rng.uniform(hmin, hmax), rng.uniform(.017, .030), seed * 100 + k, rng.random() < p_lit)
def cluster(rng, c, rx, ry, n, dmin=.055):
    out = []
    for _ in range(n * 12):
        q = V(c, float) + (rng.normal(0, rx), rng.normal(0, ry), 0)
        if all(np.hypot(*(q - o)[:2]) > dmin for o in out): out.append(q)
        if len(out) == n: break
    return out

def sconce(mb, i, h, seed):
    """iron cresset on a bracket that is strapped around the middle shaft. The flame stands at height h, L.TORCH_N in front of the pier"""
    fr = L.pier_frame(i); rng = np.random.default_rng(seed); n1 = L.TORCH_N; oct_ = i == 10; nf = .40 if oct_ else .535; rs = .245 if not oct_ else .30
    for z in (h - .86, h - .40):      # straps
        a = np.radians(np.linspace(-8, 188, 11)); c = .30 if not oct_ else .10; tube(mb, IR, fr(rs * np.cos(a), np.full(11, z), c + (rs if not oct_ else rs) * np.sin(a)), .024, 4, flat=(.35, 1.1), ref=(0, 0, 1) if False else None, dens=36, uv=.8, seed=seed)
    slab(mb, IR, fr(0, h - .62, nf + .022).reshape(3), (fr.T, fr.Z, fr.N), (.036, .36, .011), rng=rng, uv=.8, dens=44, bevel=.005, wob=.003, seg=(1, 4, 1))
    for z in (h - .90, h - .34): lathe(mb, IR, fr(0, z, nf + .03).reshape(3), [(.018, 0), (.016, .008), (.001, .016)], 6, axis=fr.N, uv=.8, dens=20, bake=False)
    t = np.linspace(0, 1, 12)[:, None]; p0, p1, p2, p3 = (V(x) for x in ((nf + .03, h - .74), (nf + .20, h - .92), (n1, h - .78), (n1, h - .46))); b = (1 - t) ** 3 * p0 + 3 * (1 - t) ** 2 * t * p1 + 3 * (1 - t) * t ** 2 * p2 + t ** 3 * p3; tube(mb, IR, fr(0 * b[:, 0], b[:, 1], b[:, 0]), np.linspace(.019, .015, 12), 6, dens=40, uv=.8, noise=.001, seed=seed)
    a = np.linspace(0, 1.55 * np.pi, 9); sp = np.linspace(.085, .03, 9); tube(mb, IR, fr(0 * a, h - .665 - sp * np.cos(a) * 1.0 + .0, nf + .16 + sp * np.sin(a)), .010, 5, dens=36, uv=.8)      # scroll under the arm
    c = fr(0, 0, n1).reshape(3); ex, ey = fr.T, fr.N
    for r, z, w in ((.055, h - .44, .015), (.088, h - .27, .012), (.122, h - .10, .014)): a = np.linspace(0, 2 * np.pi, 11 if r < .08 else 13); tube(mb, IR, c + np.cos(a)[:, None] * r * ex + np.sin(a)[:, None] * r * ey + (0, 0, z), w, 4, flat=(.7, 1.3), caps=False, ref=(0, 0, 1), dens=40, uv=.8)
    for k in range(8):
        a = k * np.pi / 4 + .2; d = np.cos(a) * ex + np.sin(a) * ey; z = V([-.46, -.27, -.10, .03]); r = V([.045, .088, .124, .168]); tube(mb, IR, c + r[:, None] * d + V([0, 0, 1.0]) * (h + z)[:, None], .0085, 4, dens=40, uv=.8, flat=(1.3, .7), seed=k)
    o = c + (0, 0, h - .60); lathe(mb, WD, o, [(.020, 0), (.028, .02), (.033, .25), (.036, .33), (.058, .36), (.064, .46), (.050, .53), (.02, .56), (0, .565)], 8, dens=40, uv=.7, tint=[.7, .65, .6], noise=.004, seed=seed, cav=[.2, .1, .1, .3, .9, 1, 1, 1, 1])      # club, charred at the top
    lathe(mb, 'env_coal', c + (0, 0, h - .115), [(.075, -.10), (.072, -.03), (.045, .015), (0, .022)], 8, dens=20, uv=.35, noise=.008, seed=seed + 5)

def brazier(mb, p, seed):
    """iron basket on three legs, coals and half-burnt logs. p = flame"""
    c = V([p[0], p[1], 0.0]); H = p[2]; rng = np.random.default_rng(seed); rim, mid, bot = .335, .29, .15; zr, zm, zb = H - .16, H - .33, H - .56; pol = lambda r, a, z: c + np.stack([r * np.cos(a), r * np.sin(a), 0 * a + z], -1)
    a = np.linspace(0, 2 * np.pi, 25)
    for r, z, w, f in ((rim, zr, .022, (.6, 1.5)), (rim * .965, zr - .055, .010, (1, 1)), (mid, zm, .016, (.6, 1.4)), (bot, zb, .018, (.7, 1.3))): tube(mb, IR, pol(r, a, z), w, 4, flat=f, caps=False, ref=(0, 0, 1), dens=40, uv=.8, noise=.002, seed=seed)
    for k in range(14):
        t = k * 2 * np.pi / 14 + .1; z = np.linspace(0, 1, 6); r = bot + (rim - bot) * np.sin(z * np.pi / 2) ** .9; q = pol(r, 0 * z + t, zb + (zr - zb) * z ** 1.25); q = np.concatenate([q, pol(V([rim + .012, rim + .035]), V([t, t]), zr + V([.055, .085]))]); tube(mb, IR, q, .0125, 4, flat=(1.5, .55), ref=(-np.sin(t), np.cos(t), 0), dens=36, uv=.8, noise=.002, seed=seed + k)
        if k % 2 == 0: o = pol(V(rim + .035), V(t), zr + .085); lathe(mb, IR, o, [(.018, -.01), (.026, .008), (.012, .03), (.0008, .10)], 5, axis=(np.cos(t) * .25, np.sin(t) * .25, 1), dens=30, uv=.8)
    for k in range(3):      # legs: riveted to the middle hoop, clear of the bowl, kicked out into a toe
        t = k * 2 * np.pi / 3 + np.pi / 2; q = V([(.318, zm + .035), (.326, zm - .02), (.302, zm - .13), (.255, zb - .03), (.222, zb - .15), (.206, zb * .62), (.214, zb * .38), (.262, zb * .17), (.335, .052), (.382, .032), (.404, .046), (.410, .080)])
        tube(mb, IR, pol(q[:, 0], 0 * q[:, 0] + t, q[:, 1]), np.r_[.015, np.linspace(.023, .018, 9), .015, .010], 6, dens=40, uv=.8, noise=.0015, seed=seed + 40 + k); slab(mb, IR, pol(V(.372), V(t), .014), ((np.cos(t), np.sin(t), 0), (-np.sin(t), np.cos(t), 0), (0, 0, 1)), (.06, .035, .014), uv=.8, dens=40)
        for dz in (-.012, -.075): lathe(mb, IR, pol(V(.343 - (dz < -.05) * .010), V(t), zm + dz), [(.015, -.006), (.012, .006), (.0005, .011)], 6, axis=(np.cos(t), np.sin(t), 0), dens=20, uv=.8)
    tube(mb, IR, pol(.208, a[::2], .36), .011, 5, caps=False, ref=(0, 0, 1), dens=30, uv=.8)
    for k in range(3): t = k * 2 * np.pi / 3 + np.pi / 2; tube(mb, IR, np.stack([pol(V(.208), V(t), .36), pol(V(.155), V(t), .37), c + (0, 0, .36)]), .009, 4, dens=20, uv=.8)
    # bed of embers: bumpy dome
    nr, na = 7, 20; r = np.linspace(0, 1, nr)[:, None]; t = np.linspace(0, 2 * np.pi, na + 1)[None]; W = Waves(rng, 2.2, 9, 2); X, Y = r * np.cos(t), r * np.sin(t); Z = .075 * (1 - r ** 2) + .035 * W(np.c_[X.ravel() * .6, Y.ravel() * .6]).reshape(X.shape) * (1 - r ** 4); R = rim - .03; G = np.stack([c[0] + X * R, c[1] + Y * R, zr - .05 + Z], -1); mb.grid('env_coal', G, np.stack([X, Y], -1) * R / .5, LM=np.stack([X + 1, Y + 1], -1) * R, chart=mb.chart(2 * R, 2 * R, 40), flip=False, cav=.2)
    sh = c + (0, 0, zb - .012); lathe(mb, IR, sh, [(0, 0), (bot, .004), (mid * .97, zm - zb), (rim * .94, zr - zb - .06)], 18, dens=30, uv=.8, tint=.5)      # sheet bowl inside the straps
    for k in range(5):
        t = k * 1.26 + rng.uniform(-.2, .2); d = V([np.cos(t), np.sin(t), rng.uniform(.15, .5)]); o = c + (0, 0, zr + .02) + V([rng.normal(0, .06), rng.normal(0, .06), 0]); tube(mb, WD, np.stack([o - d * .17, o, o + d * .19]), [.034, .038, .027], 6, dens=40, uv=.7, noise=.007, seed=seed + 70 + k, tint=[.16, .14, .13], cav=.8)

def lantern(mb, p, h, seed):
    """square iron lantern around a candle whose flame is at p, h = height of the candle. It hangs from the ring .30 above the flame"""
    p = V(p, float); rng = np.random.default_rng(seed); g = rng.uniform(0, 1.5); x, y = V([np.cos(g), np.sin(g), 0]), V([-np.sin(g), np.cos(g), 0]); z = V([0, 0, 1.0]); s = .078; lo, hi = -h - .012, .085; ax = (x, y, z)
    slab(mb, IR, p + z * lo, ax, (s + .014, s + .014, .008), uv=.8, dens=40, bevel=.004); slab(mb, IR, p + z * hi, ax, (s + .012, s + .012, .007), uv=.8, dens=40, bevel=.004)
    for a in (-1, 1):
        for b in (-1, 1): o = p + a * s * x + b * s * y; tube(mb, IR, np.stack([o + z * lo, o + z * hi]), .0062, 4, dens=30, uv=.8); lathe(mb, IR, o + z * (lo - .022), [(.0, 0), (.009, .006), (.008, .018)], 5, dens=20, uv=.8, bake=False)
    for a, u, w in ((-1, x, y), (1, x, y), (-1, y, x), (1, y, x)):      # crossed bars instead of horn panes
        o = p + a * s * u; tube(mb, IR, np.stack([o + z * lo, o + z * hi]), .0036, 4, dens=20, uv=.8, bake=False); tube(mb, IR, np.stack([o - w * s + z * (lo + hi) / 2, o + w * s + z * (lo + hi) / 2]), .0036, 4, dens=20, uv=.8, bake=False)
    lathe(mb, IR, p + z * hi, [(s * 1.42, 0), (s * .95, .045), (.022, .115), (.018, .135), (.026, .142), (.0, .160)], 4, axis=z, dens=40, uv=.8); a = np.linspace(-np.pi / 2, 1.5 * np.pi, 11); tube(mb, IR, p + z * (hi + .185) + np.outer(np.cos(a) * .028, x) + np.outer(np.sin(a) * .028, z), .0055, 5, caps=False, dens=30, uv=.8)
