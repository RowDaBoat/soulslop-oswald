"""Entrance corridor with the raised portcullis, and the altar recess with its steps, niche and altar."""
import numpy as np
from .bays import *
from . import layout as L
V = np.asarray

def slabs(mb, fr0, z, t0, t1, n0, n1, seed, hs=(.5, .9), ws=(.6, 1.3), dens=46, tint=1.0, **kw):
    """paved floor in a bay frame. (t, n) rectangle at height z"""
    ft = Frame(fr0(0, z, 0).reshape(3), (0, 0, 1), -fr0.N); sg = np.sign(ft.T @ fr0.T); a, b = sorted((t0 * sg, t1 * sg)); lo, hi = sorted((-n0, -n1))
    return masonry(mb, 'env_floor', ft, V([[a, lo], [b, lo], [b, hi], [a, hi]]), hs=hs, ws=ws, seed=seed, dens=dens, tint=L.STONE * tint, gap=.018, bevel=.013, uv=2.6, chips=1.5, miss=.0, prob_out=.0, out_sd=.004, wob=.006, thin=.05, sides=False, lod=2 if dens > 50 else 1.5, seg=.45, **kw)

def corridor(mb, i):
    A = arch(4.2, 2.45, 2.15); fr = wall(mb, i, [(A, .42)], 1400, tint=1.0); opening(mb, fr, A, 'double', 1401, stone_len=.46, reveal=.42, face=.40); C = L.CORR; n1 = -(C['y1'] - 14.3)
    room(mb, fr, 4.55, -.72, n1, C['h'], seed=1402, spring=2.65, floor=None, front=A, noise=.035, dens=26, open_top=lambda P: P[:, 1] < 14.3 + 7.6)
    opening(mb, fr, A, 'plain', 1403, n=-.60, reveal=.14, face=.17, stone_len=.46)      # slot for the portcullis lies between the two rings
    B = offset_outline(A, .16); at = lambda P, n: fr(P[:, 0], P[:, 1], n); c = fr(0, 1.5, 0).reshape(3); sheet(mb, 'env_masonry', np.stack([at(B, -.40), at(B, -.62)]), fr(0, 1.5, -.5).reshape(3), dens=16, tint=.6, cav=.6); sheet(mb, 'env_masonry', np.stack([at(A, -.425), at(B, -.425)]), c - fr.N * 9, dens=16, tint=.7, cav=.5)      # lining of the slot
    slabs(mb, fr, 0, -2.3, 2.3, 0.0, n1 + 2.7, 1404); sheet(mb, 'env_dirt', fr(V([[-2.4, 2.4], [-2.4, 2.4]]), -.045, V([[.1] * 2, [n1 + 2.6] * 2])), fr(0, 5, -4).reshape(3), dens=4, tint=.5, cav=.7, bake=False)
    for k, n in enumerate((-2.6, -4.9, -7.2)):      # wall ribs of the corridor vault
        q = quarter(2.27, C['h'] - 2.65 - .02, 14); l = np.c_[-2.27 + q[:, 0], 2.65 + q[:, 1]]; p = np.concatenate([[[-2.27, 0]], l, (l * (-1, 1))[::-1][1:], [[2.27, 0]]]); p = densify(p, .14)
        sweep(mb, TR, fr(p[:, 0], p[:, 1], n), -unit(np.cross(fr.N, np.gradient(fr(p[:, 0], p[:, 1], n), axis=0))), prof_formeret(.40, .24), stone=.60, seed=1410 + k, dens=30, tint=L.STONE)
        for sg in (-1, 1): slab(mb, TR, fr(sg * 2.16, .14, n).reshape(3), (fr.T, fr.Z, fr.N), (.20, .14, .27), uv=2.2, bevel=.02, tint=L.STONE * .95)
    for k in range(9): step(mb, fr, -2.2, 2.2, n1 + 2.7 - k * .36 - .40, n1 + 2.7 - k * .36, .18 * (k + 1), 1420 + k, h=.18, parts=2)
    # back wall high above the stair, and the shaft that lets some night in
    T, Z = np.meshgrid(np.linspace(-2.3, 2.3, 8), np.linspace(1.2, 7.5, 10), indexing='ij'); sheet(mb, 'env_masonry', fr(T, Z, n1 - .5), c, dens=14)
    for sg in (-1, 1): N_, Z = np.meshgrid(np.linspace(n1 - .5, n1 + 1.8, 6), np.linspace(2.4, 7.5, 9), indexing='ij'); mb.grid('env_masonry', fr(sg * 2.3 + 0 * Z, Z, N_), np.stack([N_, Z], -1) / 2.4, dens=14, flip=sg < 0)

def portcullis(mb, i):
    """drawn in its closed position. The node `Gate` moves up by about 3.1 m to open"""
    fr = L.bay_frame(i); n = -.51; W, H = 2.02, 4.36; b0 = .31; rng = np.random.default_rng(15); mb.region = 'gate'
    for k, t in enumerate(np.linspace(-W + .06, W - .06, 13)):
        bar(mb, IR, fr(t, b0, n - .028).reshape(3), fr(t, b0 + H, n - .028).reshape(3), .068, .028, 4, up=fr.N, seed=150 + k, wob=.004)
        c = fr(t, b0 + .02, n - .028).reshape(3); lathe(mb, IR, c, [(.040, 0.0), (.052, -.04), (.036, -.12), (.001, -.30)][::-1], 4, uv=.8, dens=40)
    for k, z in enumerate(np.linspace(b0 + .26, H, 9)):
        bar(mb, IR, fr(-W, z, n + .004).reshape(3), fr(W, z, n + .004).reshape(3), .064, .028, 5, up=fr.N, seed=170 + k, wob=.004)
        for t in np.linspace(-W + .06, W - .06, 13): lathe(mb, IR, fr(t, z, n + .018).reshape(3), [(.017, -.002), (.0005, .013)], 5, axis=fr.N, dens=20, uv=.8, bake=False)

def altar(mb, i):
    A = arch(4.8, 3.25, 2.95); fr = wall(mb, i, [(A, .46)], 1500, tint=1.02); opening(mb, fr, A, 'double', 1501, stone_len=.50, reveal=.60, face=.42, dens=48); fz = .51; D = 4.5; w = 5.5; sp = 4.4; top = 7.3
    step(mb, fr, -4.95, 4.95, .74, 1.14, .16, 1510, h=.16, parts=8); step(mb, fr, -2.97, 2.97, .28, .76, .335, 1511, h=.175, parts=4); step(mb, fr, -2.56, 2.56, -.26, .30, fz, 1512, h=.175, parts=4)
    slabs(mb, fr, fz, -2.75, 2.75, -.24, -D, 1513, dens=52); bed = lambda t, z, n0, n1: sheet(mb, 'env_dirt', fr(V([[-t, t], [-t, t]]), z, V([[n0] * 2, [n1] * 2])), fr(0, 5, n0).reshape(3), dens=4, tint=.5, cav=.7, bake=False); bed(2.95, fz - .045, -.2, -D - .15)
    ch = None
    for sg in (-1, 1):      # side walls: ashlar
        f = Frame(fr(sg * w / 2, 0, 0).reshape(3), -sg * fr.T); a, b = sorted(((fr(0, 0, -.55).reshape(3) - f.O) @ f.T, (fr(0, 0, -D).reshape(3) - f.O) @ f.T)); masonry(mb, ST, f, V([[a, fz], [b, fz], [b, sp], [a, sp]]), hs=(.28, .40), ws=(.4, .9), seed=1520 + sg, dens=40, tint=L.STONE * .97, sides=False, lod=1); plate(mb, 'env_masonry', f, V([[a - .16, fz - .1], [b + .16, fz - .1], [b + .16, sp + .3], [a - .16, sp + .3]]), n=-.12, dens=16, tint=.7, cav=.45)
    Nk = arch(2.3, 3.55, 1.9) ; Nk = np.concatenate([[[-1.15, 1.35]], Nk[1:-1], [[1.15, 1.35]]]); Bl = [np.concatenate([[[x - .46, 1.6]], (arch(.92, 3.3, .95) + (x, 0))[1:-1], [[x + .46, 1.6]]]) for x in (-1.98, 1.98)]
    fb = fr.moved(n=-D); q = quarter(w / 2, top - sp, 9); l = np.c_[-w / 2 + q[:, 0], sp + q[:, 1]]; hull = np.concatenate([[[-w / 2, fz], [w / 2, fz]], (l * (-1, 1)), l[::-1][1:]]); masonry(mb, ST, fb, hull, [offset_outline(Nk, .34)] + [offset_outline(b, .14) for b in Bl], hs=(.26, .38), ws=(.36, .85), seed=1525, dens=42, tint=L.STONE, sides=False, lod=1)
    plate(mb, 'env_masonry', fb, np.concatenate([[[-w / 2 - .17, fz - .1], [w / 2 + .17, fz - .1]], (l * (-1.062, 1.02)), l[::-1][1:] * (1.062, 1.02)]), [offset_outline(Nk, .33)] + [offset_outline(b, .13) for b in Bl], n=-.12, dens=18, tint=.7, cav=.45)
    opening(mb, fb, Nk, 'double', 1526, reveal=.78, face=.34, stone_len=.48); step(mb, fb, -1.2, 1.2, -.80, .06, 1.36, 1527, h=.18, parts=2)
    for k, b in enumerate(Bl):
        opening(mb, fb, b, 'roll', 1530 + k, reveal=.20, face=.20, stone_len=.46); c = b[:, 0].mean(); hb = np.concatenate([[[c - .47, 1.6], [c + .47, 1.6]], b[1:-1][::-1]]); masonry(mb, ST, fb.moved(n=-.20), hb, hs=(.24, .34), ws=(.3, .6), seed=1535 + k, dens=36, tint=L.STONE * .9, sides=False, lod=1); plate(mb, 'env_dirt', fb, offset_outline(b, .12), n=-.25, dens=8, tint=.6, cav=.6); step(mb, fb, c - .5, c + .5, -.22, .06, 1.6, 1538 + k, h=.12, parts=1)
    # niche: curved back, from the rear edge of the surround
    a = np.linspace(np.pi, 2 * np.pi, 15); zz = np.linspace(1.35, 5.5, 14); hz = np.interp(np.cos(a) * 1.15, *arch_xy(Nk)); G = np.stack([fb(np.cos(a) * 1.17, np.minimum(z, hz + .02), np.sin(a) * .38 - .36) for z in zz]); mb.grid(ST, G, np.stack(np.broadcast_arrays(a[None] * 1.0 / 2.2, zz[:, None] / 2.2), -1), dens=36, flip=True, tint=L.STONE * .55, cav=.25)
    # vault of the recess: masonry barrel with two ribs
    for k, n in enumerate((-.62, -2.55, -D + .05)): p = np.concatenate([l, (l * (-1, 1))[::-1][1:]]); p = resample(p, 34); W = fr(p[:, 0], p[:, 1], n); sweep(mb, TR, W, -unit(np.cross(fr.N, np.gradient(W, axis=0))), prof_rib_low(.34, .34), stone=.50, seed=1540 + k, dens=28, tint=L.STONE)
    for k, n in enumerate((-.62, -2.55, -D + .05)):
        for sg in (-1, 1):
            if k == 0: continue
            o = fr(sg * (w / 2 - .02), sp, n).reshape(3); slab(mb, TR, o - fr.d(sg * .15, 0, 0) - (0, 0, .045), (fr.T, fr.Z, fr.N), (.19, .05, .20), rng=np.random.default_rng(k + 3), bevel=.016, uv=2.2, dens=40, wob=.004, tint=L.STONE)
            lathe(mb, TR, o - (0, 0, .50), [(.0, 0), (.045, .02), (.05, .05), (.035, .08), (.06, .12), (.12, .24), (.20, .33), (.215, .36), (.20, .39), (.235, .41)], 14, dens=40, uv=2.2, noise=.006, seed=1545 + k, tint=L.STONE)
    room(mb, fr, w, -.55, -D, top, seed=1550, spring=sp, floor=None, skipwall=(-1, 1, 'back'), dens=20, noise=.02)
    plate(mb, 'env_masonry', fr, np.concatenate([[[-w / 2, 0], [w / 2, 0]], (l * (-1, 1)), l[::-1][1:]]), [np.concatenate([[[A[0, 0], .001]], A[1:-1], [[A[-1, 0], .001]]])], n=-.58, dens=14, flip=True, cav=.1)
    altar_table(mb, fr.moved(z=fz, n=-2.55))
def arch_xy(A): u = A[1:-1]; o = np.argsort(u[:, 0]); return u[o, 0], u[o, 1]

def altar_table(mb, f):
    """stone chest with a blind arcade and a cracked slab"""
    rng = np.random.default_rng(1560); W, H, D = 1.28, .92, .44; ax = (f.T, f.Z, f.N)
    slab(mb, TR, f(0, .09, 0).reshape(3), ax, (W + .10, .09, D + .10), rng=rng, bevel=.022, uv=2.2, dens=60, seg=(5, 1, 2), wob=.006, tint=L.STONE); slab(mb, TR, f(0, .5, -.06).reshape(3), ax, (W - .06, .36, D - .12), rng=rng, uv=2.2, dens=50, tint=L.STONE * .88)
    n = 6; pw = 2 * (W - .02) / n
    for k in range(n):
        x = -W + .02 + pw * (k + .5); a = arch(pw * .74, .36, .20, seg=.05) + (x, .20); P = densify(a, .05); sweep(mb, TR, f(P[:, 0], P[:, 1], D - .02), f.N, V([[0, -.16], [0, -.03], [.012, -.012], [.030, .004], [.045, -.004], [.052, -.02]]), stone=9, mids=13, seed=1561 + k, dens=60, tint=L.STONE, joint=.0, wear=.35)
        hull = V([[x - pw / 2, .18], [x + pw / 2, .18], [x + pw / 2, .86], [x - pw / 2, .86]])
        # spandrels: plate with the arch cut out
        plate(mb, TR, f, hull, [offset_outline(a, .028)], n=D - .015, dens=50, uv=2.2, tint=L.STONE, cav=0, seg=2)
        lathe(mb, TR, f(x - pw / 2, .18, D + .008).reshape(3), [(.034, 0), (.034, .03), (.022, .045), (.021, .34), (.03, .355), (.036, .385), (.0, .386)], 9, dens=50, uv=2.2, tint=L.STONE)
    lathe(mb, TR, f(W - .02, .18, D + .008).reshape(3), [(.034, 0), (.034, .03), (.022, .045), (.021, .34), (.03, .355), (.036, .385), (.0, .386)], 9, dens=50, uv=2.2, tint=L.STONE)
    ft = Frame(f(0, .99, 0).reshape(3), (0, 0, 1), -f.N); sg = np.sign(ft.T @ f.T); ch = mb.chart(2.9, 1.3, 70); cut = [V([[-W - .13, -D - .11], [.32, -D - .11], [.18, D + .13], [-W - .13, D + .13]]), V([[.34, -D - .11], [W + .13, -D - .11], [W + .13, D + .13], [.20, D + .13]])]
    for k, Q in enumerate(cut): stone(mb, TR, ft, Q, rng, ch, (-1.45, -.65), gap=.006, depth=.13, bevel=.022, chips=4, seg=.16, out=-.012 * k, tilt=.008 + .01 * k, tint=L.STONE * 1.03, uv=2.2, var=.03)
    for (a, b, n_, hw) in ((-W - .13, W + .13, D + .11, 1),):
        for k, (x0, x1) in enumerate(((-W - .13, .22), (.24, W + .13))): slab(mb, TR, f((x0 + x1) / 2, .925, 0).reshape(3), ax, ((x1 - x0) / 2, .055, D + .095), rng=rng, bevel=.012, uv=2.2, dens=60, seg=(4, 1, 2), wob=.004, tint=L.STONE)

def one(n):
    mb = MB('ends_' + n, 9); mb.region = 's' if n == 'altar' else 'n'
    if n == 'altar': altar(mb, L.IDX['altar'])
    else: corridor(mb, L.IDX['entrance']); portcullis(mb, L.IDX['entrance'])
    return mb
def parts(sub=None): return [('ends_' + n, lambda n=n: one(n)) for n in (sub or ('altar', 'corridor'))]
