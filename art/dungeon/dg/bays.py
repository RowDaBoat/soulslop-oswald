"""The sixteen bays between the piers. Each one is different: cells, collapse, stair, culvert, shackles, door, tomb, lancets, altar, ossuary."""
import numpy as np
from .mb import MB, Frame, unit, vnormals, grid_faces
from .noise import Waves, smooth, fbm, perlin
from .shapes import *
from .stones import stone, masonry
from .kit import *
from .piers import region_of, leaf
from . import layout as L
V = np.asarray
ST, TR, IR, WD, DI = 'env_stone', 'env_stone_trim', 'env_iron', 'env_wood', 'env_dirt'

def rot_frame(fr, t, z, n, deg):
    """frame hinged at (t,z,n), turned about the vertical"""
    a = np.radians(deg); N = fr.N * np.cos(a) + fr.T * np.sin(a); return Frame(fr(t, z, n).reshape(3), N)

def wall(mb, i, holes=(), seed=0, dens=46, lower=(.30, .43), upper=(.27, .40), tint=1.0, string=True, ragged=None, lun_holes=None, z0=0.0, zcut=4.80, wide=.42, lun_mat=ST):
    """ashlar below the string course, smaller stones in the lunette. holes = [(outline, face width)]"""
    fr = L.bay_frame(i); ln = L.bay_len(i); s = ln / 2 - wide; c = L.wall_curve(i, 15); H = [offset_outline(A, f - .05) for A, f in holes]; tn = L.STONE * tint
    low = V([[-s, z0], [s, z0], [s, zcut], [-s, zcut]]); masonry(mb, ST, fr, low, H, hs=lower, ws=(.42, .98), seed=seed, dens=dens, tint=tn, ragged=ragged, chips=1.2, sides=ragged is not None)
    s0, s = s, ln / 2 - .05; c = c + (0, .10); m = np.abs(c[:, 0]) < s; c = np.concatenate([[[-s, np.interp(-s, c[:, 0], c[:, 1])]], c[m], [[s, np.interp(s, c[:, 0], c[:, 1])]]]); up = np.concatenate([[[-s, zcut + .2], [s, zcut + .2]], c[::-1]])
    masonry(mb, lun_mat, fr, up, H if lun_holes is None else lun_holes, hs=upper, ws=(.40, .92), seed=seed + 500, dens=26, lod=1, tint=tn * .93, ragged=ragged, chips=.6, sides=False, out_sd=.010); s = s0
    e = ln / 2 + .12; cc = L.wall_curve(i, 13) + (0, .16); outer = np.concatenate([[[-e, -.06], [e, -.06]], [[e, cc[0, 1]]], cc[::-1][1:-1], [[-e, cc[0, 1]]]]); hb = [np.concatenate([[[h[0, 0], -.05]], h, [[h[-1, 0], -.05]]]) if h[0, 1] < .1 else h for h in (offset_outline(A, f - .07) for A, f in holes)]
    if ragged is not None: a_ = np.linspace(0, 2 * np.pi, 41)[:-1]; hb.append(V([next((V([.25 + r * np.cos(x) / 1.18, max(-.05, 1.6 + r * np.sin(x))]) for r in np.arange(1.5, 5, .04) if not ragged(V([.25 + r * np.cos(x) / 1.18, 1.6 + r * np.sin(x)]))), V([0, 0])) for x in a_]))
    plate(mb, 'env_masonry', fr, outer, hb, n=-.13, dens=18, tint=.72, cav=.45)      # dark core behind the stones: nothing may shine through the joints
    if string:
        cuts = [(-s, s)]
        for A in H:
            m = (A[:, 1] > zcut - .1)
            if m.any():
                x = np.abs(np.interp(zcut + .1, A[:len(A) // 2, 1], A[:len(A) // 2, 0])); lo, hi = A[:, 0].mean() - x, A[:, 0].mean() + x; cuts = [q for a, b in cuts for q in ((a, min(b, lo)), (max(a, hi), b)) if q[1] - q[0] > .15]
        for k, (a, b) in enumerate(cuts):
            t = np.linspace(a, b, max(3, int((b - a) / .3))); keep = None if ragged is None else (lambda q, n, x, a=a: ragged(V([a + x, zcut + .1]))); sweep(mb, TR, fr(t, zcut - .03, 0), fr.N, prof_string(.25, .15), stone=.72, seed=seed + 20 + k, dens=34, tint=tn, skip=keep)
    w_ = abs(holes[0][0][0, 0]) - .05 if i == L.IDX['drain'] and holes else 0      # the channel of the drain stays open
    for a, b in (((-e, -w_), (w_, e)) if w_ else ((-e, e),)): T_, N_ = np.meshgrid(np.linspace(a, b, 3), [.14, -.56, -.58], indexing='ij'); sheet(mb, DI, fr(T_, np.where(N_ < -.57, .005, -.05), N_), fr(0, 3, 1).reshape(3), dens=8, tint=.5, cav=.7)      # earth under the feet of the arches
    return fr

def edge_distance(A, q):
    """distance of the points q to the closed outline A, positive inside"""
    a, b = V(A, float), np.roll(V(A, float), -1, 0); d = b - a; w = q[:, None] - a[None]; t = np.clip((w * d).sum(2) / np.maximum((d * d).sum(1), 1e-9), 0, 1)
    return np.linalg.norm(w - t[..., None] * d, axis=2).min(1) * np.where(inside(A, q), 1, -1)

def limewash(mb, i, holes, spots, seed, n=.018, step=.40, tint=.95, z0=.25):
    """what is left of the painted plaster: patches (t, z, half width, half height) with a broken edge over the stones of a wall. Coarse inside, fine along the edge"""
    fr = L.bay_frame(i); s = L.bay_len(i) / 2 - .46; c = L.wall_curve(i, 15) + (0, -.10); c = c[np.abs(c[:, 0]) < s]
    hull = np.concatenate([[[-s, z0], [s, z0], [s, c[-1, 1]]], c[::-1], [[-s, c[0, 1]]]]); H = [offset_outline(A, f - .01) for A, f in holes]; H = [np.concatenate([A, [[A[-1, 0], A[-1, 1] - .01]]]) for A in H]
    blob = lambda q: np.max([1 - np.hypot((q[:, 0] - t) / a, (q[:, 1] - z) / b) for t, z, a, b in spots], 0)
    def field(q):
        q3 = np.c_[q, np.full(len(q), seed * .37)]; f = blob(q) + .50 * fbm(q3 * 1.25, seed, 3) + .24 * fbm(q3 * 5.1, seed + 1, 3); f = np.minimum(f, edge_distance(hull, q) * 5 - .1)
        for A in H: f = np.minimum(f, -edge_distance(A, q) * 5 - .1)
        return f
    T, Z = np.meshgrid(np.arange(-s, s + step, step), np.arange(z0, c[:, 1].max() + step, step), indexing='ij'); q = np.c_[T.ravel(), Z.ravel()]; F = grid_faces(*T.shape, flip=True); f = field(q)
    for near in (.08, .03):      # split the triangles that the edge crosses or nearly touches into four
        g = np.abs(f[F]).min(1); m = ((f[F] > 0).any(1) & (f[F] <= 0).any(1)) | (g < near); a = F[m]; e = np.sort(np.concatenate([a[:, [0, 1]], a[:, [1, 2]], a[:, [2, 0]]]), 1); u, inv = np.unique(e, axis=0, return_inverse=True); inv = inv.reshape(3, -1) + len(q); ab, bc, ca = inv
        q = np.concatenate([q, q[u].mean(1)]); f = np.concatenate([f, field(q[len(f):])]); F = np.concatenate([F[~m], np.c_[a[:, 0], ab, ca], np.c_[ab, a[:, 1], bc], np.c_[ca, bc, a[:, 2]], np.c_[ab, bc, ca]])
    q3 = np.c_[q, np.full(len(q), seed * .37)]; h = n + .008 * fbm(q3 * 1.9, seed + 2, 2) - .012 * np.exp(-np.maximum(f, 0) / .10); X, F, rim = clip_mesh(np.c_[q, h], F, f)
    if len(F) == 0: return
    used = np.unique(F); P = fr(X[:, 0], X[:, 1], X[:, 2]); fn = np.cross(P[F[:, 1]] - P[F[:, 0]], P[F[:, 2]] - P[F[:, 0]]).sum(0); F = F[:, ::-1] if fn @ fr.N < 0 else F; ch = mb.chart(np.ptp(X[used, 0]) + .02, np.ptp(X[used, 1]) + .02, 36); lo = X[used, :2].min(0) - .01; o = np.random.default_rng(seed).random(2); tt = L.STONE * tint; at = np.zeros(len(X), int); at[used] = np.arange(len(used))
    mb.add('env_plaster', P[used], at[F], X[used, :2] / 2.4 + o, None, X[used, :2] - lo, ch, tint=tt, cav=0)
    if rim:      # thickness of the coat
        R = V(rim); a, b = R[:, 0], R[:, 1]; dn = V([0, 0, .035]); Q = np.stack([a, b, b - dn, a - dn], 1).reshape(-1, 3); m = len(R); k = np.arange(m)[:, None] * 4; Fr = np.concatenate([k + V([[0, 1, 2]]), k + V([[0, 2, 3]])]); W = fr(Q[:, 0], Q[:, 1], Q[:, 2]); g = np.cross(W[Fr[:, 1]] - W[Fr[:, 0]], W[Fr[:, 2]] - W[Fr[:, 0]]); mid = (a[:, :2] + b[:, :2]) / 2; e = .012
        df = np.stack([field(mid + (e, 0)) - field(mid - (e, 0)), field(mid + (0, e)) - field(mid - (0, e))], 1); bad = (g * np.tile(fr.d(-df[:, 0], -df[:, 1], 0 * df[:, 0]), (2, 1))).sum(1) < 0; Fr[bad] = Fr[bad][:, ::-1]
        mb.add('env_plaster', W, Fr, Q[:, :2] / 2.4 + o + np.c_[Q[:, 2], 0 * Q[:, 2]], None, Q[:, :2] - lo, ch, tint=tt * .8, cav=.3, edge=.4, bake=False)

def opening(mb, fr, A, kind, seed, reveal=.55, face=.34, stone_len=.40, dens=44, tint=1.0, n=0.0, skip=None):
    P = densify(A, .10); return sweep(mb, TR, fr(P[:, 0], P[:, 1], n), fr.N, prof_opening(kind, reveal, face), stone=stone_len, seed=seed, dens=dens, tint=L.STONE * tint, wear=.55, skip=skip, jit=.005)

def step(mb, fr, t0, t1, n0, n1, z, seed, h=.17, parts=3, mat=TR, tint=1.0, over=.0):
    """row of worn step blocks: treads (seen from above) and risers"""
    rng = np.random.default_rng(seed); ft = Frame(fr(0, z, 0).reshape(3), (0, 0, 1), -fr.N); x = np.linspace(t0, t1, parts + 1); x[1:-1] += rng.uniform(-.18, .18, parts - 1) * (t1 - t0) / parts
    # ft: t axis = Z x N -> right-hand side seen from above with "up" = -n
    sg = np.sign(ft.T @ fr.T); ch = mb.chart(abs(t1 - t0), abs(n1 - n0) + h, 46); rngs = rng
    sheet(mb, DI, fr(V([[t0, t1], [t0, t1]]), V([[z - h - .04] * 2, [z - .03] * 2]), n1 - .035), fr(0, z, n1 + 2).reshape(3), dens=4, tint=.5, cav=.6, bake=False); sheet(mb, DI, fr(V([[t0, t1], [t0, t1]]), z - .045, V([[n0] * 2, [n1 - .03] * 2])), fr(0, z + 2, n1).reshape(3), dens=4, tint=.5, cav=.6, bake=False)      # nothing shines through the joints
    for a, b in zip(x[:-1], x[1:]):
        lo, hi = sorted((a * sg, b * sg)); Q = V([[lo, -n1], [hi, -n1], [hi, -n0], [lo, -n0]]); stone(mb, mat, ft, Q, rng, ch, (min(t0 * sg, t1 * sg), -n1), out=rng.normal(0, .004), dish=.008, gap=.010, bevel=.018, chips=2.0, seg=.26, tint=L.STONE * tint, depth=.05, uv=2.4, lod=1.5)
        Q2 = V([[a, z - h - .04], [b, z - h - .04], [b, z - .004], [a, z - .004]]); stone(mb, mat, fr.moved(n=n1), Q2, rng, ch, (t0, z - h - abs(n1 - n0)), out=-.004, gap=.010, bevel=.012, chips=1.2, tint=L.STONE * tint * .95, sides=False, lod=1.5)

def back_light(mb, fr, name, w, h, spring, seed, dens=24):
    """back wall of a cell with a narrow window high up: splayed embrasure, frame of dressed stones, one bar, the night behind it"""
    t, sill, ww, hh, n1 = L.SLIT[name]; s = w / 2 + .04; q = quarter(s, h + .04 - spring, 9); l = np.c_[-s + q[:, 0], spring + q[:, 1]]; hull = np.concatenate([[[-s, -.05], [s, -.05]], l * (-1, 1), l[::-1][1:]])
    a = arch(ww + .50, hh + .12, .30, seg=.1); a = resample(np.concatenate([[[a[0, 0], 0]], a[1:-1], [[a[-1, 0], 0]]]), 22); In = a + (t, sill - .16); b = arch(ww, hh, .13); b = resample(np.concatenate([[[b[0, 0], 0]], b[1:-1], [[b[-1, 0], 0]]]), 22); Out = b + (t, sill + .12)
    plate(mb, 'env_masonry', fr, hull, [In], n=n1, dens=dens, cav=.1, tint=1.0, seg=.8)
    k = len(In); D = L.SLIT_DEEP; m = np.r_[0, .5, 1.0]; ring = lambda f: np.concatenate([In + (Out - In) * f, (In + (Out - In) * f)[:1]]); G = V([fr(ring(f)[:, 0], ring(f)[:, 1], n1 - D * f) for f in m]); pa = arclen(np.concatenate([In, In[:1]])); UV = np.stack(np.broadcast_arrays(pa[None] / 2.4, m[:, None] * D / 2.4), -1)
    for i0, i1 in ((0, k - 1), (k - 1, k)): g = G[:, i0:i1 + 1]; q = g.reshape(-1, 3); fq = grid_faces(*g.shape[:2]); fn = np.cross(q[fq[:, 1]] - q[fq[:, 0]], q[fq[:, 2]] - q[fq[:, 0]]); mb.grid('env_masonry', g, UV[:, i0:i1 + 1], dens=36, flip=bool((fn * (fr(t, sill + .5, n1 - D / 2).reshape(3) - q[fq].mean(1))).sum() < 0), cav=0, tint=1.05)
    P = np.concatenate([densify(In, .12)]); sweep(mb, TR, fr(P[:, 0], P[:, 1], n1), fr.N, prof_opening('plain', .10, .17), stone=.30, seed=seed, dens=30, tint=L.STONE * .95, wear=.6); slab(mb, TR, fr(t, sill - .21, n1 + .02).reshape(3), (fr.T, fr.Z, fr.N), (ww / 2 + .42, .055, .09), rng=np.random.default_rng(seed), bevel=.016, uv=2.2, dens=36, seg=(3, 1, 1), wob=.006, tint=L.STONE)
    for z in (sill + .45, sill + .85): tube(mb, IR, fr(V([t - ww / 2 - .05, t, t + ww / 2 + .05]), np.full(3, z), n1 - D + .06), .017, 4, dens=20, uv=.8)
    tube(mb, IR, fr(np.full(3, t), sill + V([.05, .6, hh + .25]), n1 - D + .06), .017, 4, dens=20, uv=.8); sky_card(mb, fr.moved(t=t), ww + .16, sill - .05, sill + hh + .45, n1 - D - .015)
def cell_front(mb, fr, A, seed, **kw): grille(mb, fr, A, n=-.30, seed=seed, **kw)
def gate_leaf(mb, fr, w, h, seed, sp=.135):
    """hinged cell gate: frame of flat iron, bars, lock box. Local t 0..w"""
    A = V([[0, 0], [0, h], [w, h], [w, 0]], float); grille(mb, fr, A, 0, sp=sp, straps=(.16, h * .5, h - .12), z0=.05, seed=seed, x0=.05, x1=w - .05, top=h - .03)
    for a, b in (((.02, .04), (.02, h)), ((w - .02, .04), (w - .02, h)), ((0, h - .015), (w, h - .015)), ((0, .05), (w, .05))): tube(mb, IR, fr(np.linspace(a[0], b[0], 4), np.linspace(a[1], b[1], 4), 0), .024, 4, flat=(1, 1), dens=30, uv=.8)
    slab(mb, IR, fr(w - .13, h * .5, .02).reshape(3), (fr.T, fr.Z, fr.N), (.10, .12, .035), uv=.8, dens=40)

# ------------------------------------------------------------------ bays
def b_cell_bed(mb, i):
    A = arch(4.7, 2.1, 1.75); wall(mb, i, [(A, .34)], 100); limewash(mb, i, [(A, .34)], [(1.2, 6.2, 2.1, 1.3)], 120); fr = L.bay_frame(i); opening(mb, fr, A, 'roll', 101); step(mb, fr, -2.3, 2.3, -.56, .02, .10, 102, h=.10, parts=4)
    room(mb, fr, 5.9, -.55, -3.7, 4.1, seed=103, spring=2.3, front=A, skipwall=('back',), dens=30); back_light(mb, fr, 'cell_bed', 5.9, 4.1, 2.3, 109); g = .95
    cell_front(mb, fr, A, 104, x0=-2.3, x1=.42, straps=(.45, 1.35, 2.3), bent=[(9, .05), (10, -.06)], skip=(3,)); cell_front(mb, fr, A, 105, x0=.42 + g + .1, x1=2.3, straps=(.45, 1.35, 2.3))
    for t in (.44, .42 + g + .08): tube(mb, IR, fr(np.full(4, t), np.linspace(.08, 2.9, 4), -.30), .028, 4, dens=30, uv=.8)
    tube(mb, IR, fr(np.linspace(-2.32, 2.32, 6), 2.36, -.30), .026, 4, dens=30, uv=.8); gate_leaf(mb, rot_frame(fr, .47, .12, -.33, -68), g, 2.18, 106)
def b_cell_skeleton(mb, i):
    A = arch(4.3, 2.45, .72, 'segment'); wall(mb, i, [(A, .34)], 200, tint=.97); limewash(mb, i, [(A, .34)], [(-1.9, 4.1, 1.5, .62), (.9, 6.4, 2.0, 1.2)], 210); fr = L.bay_frame(i); opening(mb, fr, A, 'chamfer', 201, stone_len=.36); step(mb, fr, -2.1, 2.1, -.56, .02, .08, 202, h=.08, parts=3)
    room(mb, fr, 5.6, -.55, -3.6, 3.5, seed=203, spring=1.9, front=A, skipwall=('back',), dens=30); back_light(mb, fr, 'cell_skeleton', 5.6, 3.5, 1.9, 209)
    cell_front(mb, fr, A, 204, x0=-2.1, x1=2.1, straps=(.40, 1.30, 2.2), bent=[(5, .07), (6, -.09), (7, .04)], skip=(19,))
    for t in (-.5, .5): tube(mb, IR, fr(np.full(4, t), np.linspace(.08, 2.24, 4), -.285), .026, 4, dens=30, uv=.8)
    slab(mb, IR, fr(.40, 1.22, -.26).reshape(3), (fr.T, fr.Z, fr.N), (.11, .14, .04), uv=.8, dens=40)
def breach(q):
    a = np.arctan2(q[1] - 1.6, (q[0] - .25) * 1.25); r = 2.75 + .35 * np.sin(a * 3 + .8) + .22 * np.sin(a * 7 + 2); return np.hypot((q[0] - .25) * 1.18, q[1] - 1.6) < r
def fallen(mb, o, R, ln, prof, seed, tint=1.0, dens=40):
    """a moulded stone that came down: closed profile, capped ends. R columns: along the stone, across, face"""
    pr = np.concatenate([prof, [[prof[-1, 0], prof[:, 1].min()]], prof[:1]]) if prof[-1, 1] > prof[:, 1].min() + .02 else np.concatenate([prof, prof[:1]]); x = np.linspace(-ln / 2, ln / 2, 4)[:, None]; R = V(R); sweep(mb, TR, V(o, float) + x * R[:, 0], R[:, 2], pr, stone=9, seed=seed, dens=dens, tint=L.STONE * tint, wear=.4, ends=True, rough=.006, mids=2)
def beam(mb, a, b, w, h, seed, mat=WD, char=0.0, tint=1.0):
    """squared timber with ragged ends"""
    a, b = V(a, float), V(b, float); d = unit(b - a); sd = unit(np.cross(d, V([.02, .01, 1.0]))); up = np.cross(sd, d); rng = np.random.default_rng(seed); n = 7; s = np.linspace(0, 1, n); W = Waves(rng, .8, 6, 3); cs = V([[-1, -1], [1, -1], [1, 1], [-1, 1]]); pr = []
    for i in range(4): q, r = cs[i], cs[(i + 1) % 4]; pr += [q + (r - q) * .07, q + (r - q) * .93]
    pr = V(pr + [pr[0]]) * (w / 2, h / 2); G = a + s[:, None, None] * (b - a) + pr[None, :, :1] * sd + pr[None, :, 1:] * up; G = G + (W(G.reshape(-1, 3)) * .008).reshape(n, -1, 1) * unit(G - (a + s[:, None, None] * (b - a))); G[:, -1] = G[:, 0]; jag = rng.uniform(-.10, .10, (2, 9)); jag[:, -1] = jag[:, 0]; G[0] -= jag[0][:, None] * d; G[-1] += jag[1][:, None] * d
    pa = arclen(pr); ln = np.linalg.norm(b - a); UV = np.stack(np.broadcast_arrays(s[:, None] * ln / 1.3 + rng.random(), pa[None] / 1.3 + rng.random()), -1); LM = np.stack(np.broadcast_arrays(s[:, None] * ln, pa[None]), -1); ch = mb.chart(ln, pa[-1], 34); mb.grid(mat, G, UV, LM=LM, chart=ch, flip=False, tint=tint, cav=.15 + char, edge=.3)
    for q, fl in ((0, 0), (n - 1, 1)): c = np.concatenate([G[q, :-1], [G[q, :-1].mean(0) + d * (-.05 if q == 0 else .05)]]); F = [[8, (i + 1) % 8, i] if fl else [8, i, (i + 1) % 8] for i in range(8)]; mb.add(mat, c, F, UV=np.c_[pr[:-1, 0], pr[:-1, 1]].tolist() + [[0, 0]], LM=np.tile([s[q] * ln, .1], (9, 1)), chart=ch, tint=tint * .8, cav=.3 + char, bake=False)
def crown(fr, P):
    """> 0 where the vault of the collapsed cell still stands"""
    x, y = (P - fr.O) @ fr.T - .3, (P - fr.O) @ fr.N + 3.0; a = np.arctan2(y, x); return np.hypot(x, y) - 1.62 - .22 * np.sin(a * 3 + 1) - .12 * np.sin(a * 7 + 2) - .16 * fbm(P * 2.3, 306, 3)
def earth(mb, fr):
    """what lies above the broken vault: stones of the web still hanging in the edge, then a hole through the soil with the night at its end"""
    from .rocks import rock
    na, nz = 30, 9; a = np.linspace(0, 2 * np.pi, na + 1); v = np.linspace(0, 1, nz)[:, None]; r = 2.30 - 1.20 * v ** .6; sh = V([V(L.MOON_TILT) @ fr.T, V(L.MOON_TILT) @ fr.N]) / L.MOON_TILT[2]; X = .3 + r * np.cos(a) + sh[0] * 3.3 * v; Y = -3.0 + r * np.sin(a) * .95 + sh[1] * 3.3 * v; vq = quarter(3.0, 2.4, 9); zb = 3.0 + np.interp(3.0 - np.abs(X[:1]), vq[:, 0], vq[:, 1]) + .04; Z = zb + (8.4 - zb) * v; G = fr(X, Z, Y); q = G[:, :-1].reshape(-1, 3); c = fr(.3 + np.repeat(sh[0] * 3.3 * v, na), 0, -3.0 + np.repeat(sh[1] * 3.3 * v, na)); d = unit((c - q) * (1, 1, 0)); f = (.34 * fbm(q * 1.1, 307, 3) + .14 * fbm(q * 3.4, 308, 2)).reshape(nz, na); f = np.c_[f, f[:, :1]]; G = G + f[..., None] * np.concatenate([d.reshape(nz, na, 3), d.reshape(nz, na, 3)[:, :1]], 1)
    mb.grid(DI, G, np.stack(np.broadcast_arrays(a[None] * 1.9 / 1.7, 3.3 * v / 1.7), -1), dens=20, flip=bool(np.cross(G[1, 0] - G[0, 0], G[0, 1] - G[0, 0]) @ (c[0] - G[0, 0]) < 0), tint=L.STONE * .62, cav=np.clip(.35 - f, 0, .8)); g = fr(V([[-1.3, -1.3], [1.9, 1.9]]) + sh[0] * 3.3, np.full((2, 2), 8.36), V([[-4.6, -1.4], [-4.6, -1.4]]) + sh[1] * 3.3); mb.grid('env_sky', g, V([[[0, 0], [0, 1]], [[1, 0], [1, 1]]]), bake=False, flip=bool(np.cross(g[1, 0] - g[0, 0], g[0, 1] - g[0, 0])[2] > 0), dens=1)
    rng = np.random.default_rng(309); q = quarter(3.0, 2.4, 9)
    for t in np.linspace(0, 2 * np.pi, 23)[:-1]:
        for lay in range(2):
            e = t + rng.normal(0, .06); rr = np.arange(1.0, 2.6, .02); x = .3 + rr * np.cos(e); y = -3.0 + rr * np.sin(e); z = np.interp(np.abs(x), 3.0 - q[::-1, 0], 3.0 + q[::-1, 1]) if False else 3.0 + np.interp(3.0 - np.abs(x), q[:, 0], q[:, 1]); k = int(np.argmax(crown(fr, fr(x, z, y)) > 0))
            if rng.random() < .22 + .2 * lay: continue
            o = V([np.cos(e), np.sin(e)]); p = fr(x[k] + o[0] * .10, z[k] + .07 + .15 * lay, y[k] + o[1] * .10).reshape(3); D_ = fr.d(o[0], 0, o[1]).reshape(3); R = np.stack([D_, np.cross((0, 0, 1.0), D_), V([0, 0, 1.0])], 1); rock(mb, ST, p + rng.normal(0, .015, 3), V([.20, .13, .075]) * rng.uniform(.8, 1.2, 3), rng, R @ (np.eye(3) + rng.normal(0, .06, (3, 3))), dens=26, corners=2, planes=0, bevel=.12, tint=L.STONE * .95)
    for k in range(9): e = rng.uniform(0, 6.28); z = rng.uniform(.2, .8); rr = 1.95 - .85 * z ** .8 - .1; rock(mb, ST, fr(.3 + rr * np.cos(e) + sh[0] * 3.3 * z, 5.1 + 3.3 * z, -3.0 + rr * np.sin(e) + sh[1] * 3.3 * z).reshape(3), V([.22, .16, .13]) * rng.uniform(.6, 1.3), rng, None, dens=22, corners=2, planes=1, tint=L.STONE * .7)
def fallen_arch(mb, fr, t, n, r, a0, a1, z, seed, reveal=.30, face=.34, kind='roll'):
    """part of an arch that came down in one piece and lies on its back, joints still closed. (t, n) = centre of its curve"""
    pr = prof_opening(kind, reveal, face); lo = pr[:, 1].min(); pr = np.concatenate([pr, [[pr[-1, 0], lo]], pr[:1]]) if pr[-1, 1] > lo + .02 else np.concatenate([pr, pr[:1]]); a = np.radians(np.linspace(a0, a1, max(5, int(abs(a1 - a0) * r / 57.3 / .12)))); s = np.linspace(-1, 1, len(a)); P = fr(t + r * np.cos(a), z - lo + .035 * s, n + r * np.sin(a)); sweep(mb, TR, P, (.02, .05, 1.0), pr, stone=.44, seed=seed, dens=44, tint=L.STONE * 1.02, wear=.8, ends=True, rough=.006, jit=.012)
def b_collapse(mb, i):
    fr = wall(mb, i, [], 300, ragged=breach); A = arch(4.7, 2.1, 1.75)
    # what is left of the arch: the left jamb and a few voussoirs, the right foot
    opening(mb, fr, A, 'roll', 301, skip=lambda k, n, s: 2.9 < s < 7.6)
    room(mb, fr, 6.0, -.15, -4.6, 5.4, seed=302, spring=3.0, open_top=lambda P: crown(fr, P), noise=.06, floor=None); earth(mb, fr)
    # talus: from the broken back wall down to the arena edge
    rng = np.random.default_rng(303); T, Nn = np.meshgrid(np.linspace(-3.0, 3.0, 34), np.linspace(1.0, -4.6, 33), indexing='ij'); q = np.c_[T.ravel(), Nn.ravel(), 0 * T.ravel()]; f = fbm(q * .9, 31, 4).reshape(T.shape); f2 = fbm(q * 2.6, 32, 3).reshape(T.shape)
    prof = np.interp(-Nn, [-1.0, -.55, 0, .8, 2.0, 3.2, 4.6], [-.10, .02, .30, .78, 1.55, 2.15, 2.6]); side = 1 - .62 * smooth(1.0, 3.0, np.abs(T - .35)) * (1 - smooth(1.5, 4.0, -Nn)); Z = (prof * side + f * .30 * smooth(-.8, .6, -Nn) + f2 * .10 * smooth(-.9, .2, -Nn)); Z = np.where(Nn > .3, np.minimum(Z, prof + .05), Z)
    G = fr(T, Z, Nn); ch = mb.chart(6, 5.6, 34); mb.grid(DI, G, np.stack([T, Nn], -1) / 1.7, LM=np.stack([T + 3, 1 - Nn], -1), chart=ch, flip=False, tint=L.STONE * .80, cav=np.clip(.35 - f * .5, 0, .8))
    zf = lambda t, n: float(Z[np.abs(T[:, 0] - t).argmin(), np.abs(Nn[0] - n).argmin()]); pts, sz = [], []; at = lambda t, n, up=0.0: fr(t, zf(t, n) + up, n).reshape(3)
    big = [(-1.35, -.30, .74), (1.60, -.10, .86), (.42, -.95, 1.02), (-.55, .40, .50), (2.25, .28, .58), (-2.15, -.85, .80), (1.05, -2.2, 1.0), (-1.2, -2.5, .92), (.75, .25, .62), (-.35, -1.75, .85), (2.2, -1.5, .8), (-2.4, .30, .46)]
    rubble(mb, None, [at(t, n, -.10 * s) for t, n, s in big], [s for *_, s in big], 305, ST, tint=L.STONE * 1.02)
    for k in range(132):
        n = 1.15 - 5.4 * rng.random() ** 1.10; t = rng.normal(.25, 1.40); s = np.clip(rng.lognormal(-1.72, .58), .05, .62) * (.55 if n > .55 else 1)
        if abs(t) > 2.95 or any(np.hypot(t - x, n - y) < z * .42 for x, y, z in big) or (abs(t + .75) < .62 and -.25 < n < 1.15 and s > .12): continue      # room for the one who did not get out
        pts.append(at(t, n, -.12 * s)); sz.append(s)
    rubble(mb, None, pts, sz, 304, ST, tint=L.STONE)
    def rot(yaw, pitch, roll): from .bones import rz, ry, rx; return np.stack([fr.T, -fr.N, fr.Z], 1) @ rz(yaw) @ ry(pitch) @ rx(roll)
    for k, (t, n, up, yaw, pit, rol, ln, pr) in enumerate(((-.05, -.35, .14, 24, 16, 30, .62, 0), (1.95, .62, .12, -36, 3, 80, .52, 0), (.95, -1.55, .20, -62, 24, 60, .66, 1), (-.9, -1.3, .18, 12, 28, -40, .56, 0), (2.35, -.6, .16, 100, 12, 110, .5, 1))): fallen(mb, at(t, n, up), rot(yaw, pit, rol), ln, prof_rib_low(.40, .42) if pr else prof_opening('roll', .30, .34) * (1, 1) - (.17, 0), 330 + k)
    fallen_arch(mb, fr, -1.95, -.62, 1.52, 118, 58, .03, 338)
    beam(mb, at(-2.0, -2.6, .55), at(.6, .12, .16), .20, .22, 340, char=.35, tint=.75); beam(mb, at(2.3, -3.0, 1.5), at(1.15, -.5, .25), .16, .20, 341, char=.25, tint=.7); beam(mb, at(-.2, -3.6, 1.9), at(.9, -1.7, .28), .14, .16, 342, tint=.8)
    rg = np.random.default_rng(345)      # roots through the broken crown
    for k in range(15):
        a = rg.uniform(0, 6.28); r = rg.uniform(1.45, 1.75); o = fr(.3 + r * np.cos(a), 5.4 - .10 * r + .3, -3.0 + r * np.sin(a) * .9).reshape(3); ln = rg.uniform(.6, 2.5); s = np.linspace(0, 1, 12); w = np.cumsum(rg.normal(0, .045, (12, 2)), 0) * ln * .5; g = unit(fr(.3, 0, -3.0).reshape(3)[:2] - o[:2]); tube(mb, 'env_root', o + np.c_[np.outer(np.sin(np.minimum(s * 3, 1.57)) * .20, g) + w, -s ** 1.1 * ln], np.linspace(rg.uniform(.014, .032), .002, 12), 5, dens=16, uv=.5, noise=.005, seed=350 + k, tint=[.6, .56, .52], caps=False)
def b_stair(mb, i):
    A = arch(1.55, 2.05, 1.35); wall(mb, i, [(A, .42)], 400); fr = L.bay_frame(i); opening(mb, fr, A, 'double', 401, stone_len=.36); step(mb, fr, -.84, .84, -.56, .04, .12, 402, h=.12, parts=2)
    c = fr(0.35, 0, -2.0).reshape(3); R = 1.45; a = np.linspace(0, 2 * np.pi, 25); ex, ey = fr.T, fr.N       # shaft
    zz = np.linspace(0, 6.4, 14); G = np.stack([c + R * (np.cos(a)[:, None] * ex + np.sin(a)[:, None] * ey) + V([0, 0, z]) for z in zz]); P = G.reshape(-1, 3); q = np.stack([(P - fr.O) @ fr.T, (P - fr.O) @ fr.Z], 1); way = offset_outline(A, .02); way = np.concatenate([way[:1] - (0, .3), way, way[-1:] - (0, .3)])
    X, Fx, _ = clip_mesh(np.c_[P, np.stack(np.broadcast_arrays(a[None] * R, zz[:, None]), -1).reshape(-1, 2), (c - P)[:, :2] / R], grid_faces(14, 25, flip=True), np.maximum(-1.25 - (P - fr.O) @ fr.N, -edge_distance(way, q))); mb.add('env_masonry', X[:, :3], Fx, X[:, 3:5] / 2.4, np.c_[X[:, 5:7], 0 * X[:, 0]], X[:, 3:5], mb.chart(2 * np.pi * R, 6.4, 24))
    w = densify(offset_outline(A, .03), .3); w = np.concatenate([[[w[0, 0], -.10]], w[w[:, 1] > .0], [[w[-1, 0], -.10]]]); nn = np.linspace(-.54, -1.14, 3); mb.grid('env_masonry', V([fr(w[:, 0], w[:, 1], x) for x in nn]), np.stack(np.broadcast_arrays(arclen(w)[None] / 2.4, nn[:, None] / 2.4), -1), dens=30, flip=False)
    T_, N_ = np.meshgrid(np.linspace(-1.15, 1.85, 9), np.r_[-.50, np.linspace(-.52, -3.5, 8)], indexing='ij'); mb.grid(DI, fr(T_, np.where(N_ > -.51, -.12, .05 + .02 * np.sin(T_ * 7 + N_ * 5)), N_), np.stack([T_, N_], -1) / 1.6, dens=30, flip=False, cav=.35)
    lathe(mb, TR, c, [q for k in range(-1, 24) for q in ((.122, .14 + k * .185), (.133 + .003 * np.sin(k * 5), .158 + k * .185), (.133 + .003 * np.sin(k * 5), .307 + k * .185))] + [(.13, 6.4)], 12, dens=44, uv=2.2, tint=L.STONE, cav=[.6, 0, 0] * 25 + [0])      # newel: one drum per step
    for k in range(26):
        t0 = np.pi * .62 - k * .285; z = .14 + k * .185; an = np.linspace(t0, t0 - .33, 4); pol = lambda r, x: c + r * (np.cos(x) * ex + np.sin(x) * ey)
        top = V([pol(.10, an[0]), pol(R - .02, an[0]), pol(R - .02, an[1]), pol(R - .02, an[2]), pol(R - .02, an[3]), pol(.10, an[3])]); up = V([0, 0, 1.0]); P = np.concatenate([top + up * z, top + up * (z - .20)]); F = [[0, j, j + 1] for j in range(1, 5)] + [[6, 6 + j + 1, 6 + j] for j in range(1, 5)] + [[0, 6, 7], [0, 7, 1], [5, 4, 10], [5, 10, 11]] + [f_ for j in (1, 2, 3) for f_ in ([j, j + 1, j + 7], [j, j + 7, j + 6])]; T3 = P[V(F)]; nn = np.cross(T3[:, 1] - T3[:, 0], T3[:, 2] - T3[:, 0]); bad = ((T3.mean(1) - P.mean(0)) * nn).sum(1) < 0; T3[bad] = T3[bad][:, ::-1]; nn[bad] *= -1; P2 = T3.reshape(-1, 3); n = np.repeat(unit(nn), 3, 0)
        q = np.stack([(P2 - c) @ ex, (P2 - c) @ ey], 1); mb.add(TR, P2, np.arange(len(P2)).reshape(-1, 3), q / 2.2 + P2[:, 2:] * .4, n, q + 1.45, mb.chart(2.9, 2.9, 14), tint=L.STONE * (.9 + .1 * np.sin(k * 7)))
    f = L.stair_slit(); s = arch(.16, 1.02, .14); s = densify(np.concatenate([[[s[0, 0], 0]], s[1:-1], [[s[-1, 0], 0]]]) + (0, 1.30), .16)      # arrow slit
    sweep(mb, TR, f(s[:, 0], s[:, 1], .08), f.N, V([[0, -.085], [0, -.014], [.014, .012], [.135, .012], [.15, -.004], [.15, -.11]]), stone=.36, seed=407, dens=40, tint=L.STONE, wear=.6)
    slab(mb, TR, f(0, 1.255, .055).reshape(3), (f.T, f.Z, f.N), (.27, .05, .09), rng=np.random.default_rng(408), bevel=.016, uv=2.2, dens=40, seg=(3, 1, 1), wob=.006, tint=L.STONE); tube(mb, IR, f(V([0, 0]), V([1.28, 2.48]), .03), .011, 4, dens=20, uv=.8); sky_card(mb, f, .20, 1.28, 2.52, .008)
    rng = np.random.default_rng(405); m = 26; t = rng.normal(.1, .5, m); n = -rng.uniform(.5, 1.7, m); s = np.clip(rng.lognormal(-1.75, .5, m), .06, .5); rubble(mb, None, fr(t, s * .25 + .02 + .25 * np.clip(-n - .5, 0, 1), n), s, 406, ST, tint=L.STONE)
def b_guard(mb, i):
    A = arch(2.55, 1.75, .55, 'segment'); B = arch(.62, 3.5, .36); B = B[1:-1]; Bo = np.concatenate([[[-.31, 3.02]], B, [[.31, 3.02]]]); wall(mb, i, [(A, .34), (Bo, .22)], 500, tint=1.03); limewash(mb, i, [(A, .34), (Bo, .22)], [(1.35, 3.5, .95, 1.1), (-.6, 6.2, 1.7, 1.2)], 510); fr = L.bay_frame(i); opening(mb, fr, A, 'chamfer', 501, stone_len=.34); opening(mb, fr, Bo, 'plain', 502, face=.20, stone_len=.3, reveal=.5)
    step(mb, fr, -1.33, 1.33, -.56, .02, .10, 503, h=.10, parts=2); room(mb, fr, 3.6, -.55, -2.9, 2.75, seed=504, spring=1.5, front=A); room(mb, fr.moved(z=3.02), .64, -.5, -1.3, .9, seed=505, spring=.5, floor=None)
    cell_front(mb, fr, A, 506, x0=-1.24, x1=1.24, straps=(.4, 1.25), sp=.135, bent=[(4, .05)]); grille(mb, fr.moved(z=3.02), V([[-.31, 0], [-.31, .5], [0, .84], [.31, .5], [.31, 0]]), n=-.2, sp=.15, straps=(.32,), seed=507)
def b_drain(mb, i):
    A = arch(2.5, .55, 1.25, 'pointed'); wall(mb, i, [(A, .42)], 600, tint=.92); fr = L.bay_frame(i); opening(mb, fr, A, 'double', 601, stone_len=.33)
    room(mb, fr, 2.7, -.55, -4.4, 1.95, seed=602, spring=.6, floor_z=-.28, front=A, dens=20); grille(mb, fr, A, n=-.34, sp=.17, r=.019, straps=(.55, 1.15), seed=603, skip=(4, 5), bent=[(3, -.10), (6, .12)])
    k = 14; T, Nn = np.meshgrid(np.linspace(-1.3, 1.3, k), np.linspace(-.35, -4.3, k), indexing='ij'); mb.grid('env_water', fr(T, -.09, Nn), np.stack([T, Nn], -1) / 2, dens=16, flip=False, bake=False, N=np.tile([0, 0, 1.0], (k * k, 1))); step(mb, fr, -1.33, 1.33, -.34, .0, .03, 604, h=.35, parts=2)
def b_store(mb, i):
    A = arch(2.75, 1.95, 1.35); wall(mb, i, [(A, .34)], 700); limewash(mb, i, [(A, .34)], [(-1.2, 4.0, 1.1, .7), (.9, 6.3, 1.3, 1.3)], 720); fr = L.bay_frame(i); opening(mb, fr, A, 'chamfer', 701, stone_len=.44); room(mb, fr, 3.5, -.55, -2.7, 3.5, seed=702, spring=2.0, front=A, floor_z=.01); step(mb, fr, -1.43, 1.43, -.56, .02, .06, 703, h=.06, parts=2)
def b_shackles(mb, i):
    As = [arch(1.62, 2.25, 1.35) + (x, 0) for x in (-1.98, 0, 1.98)]; wall(mb, i, [(A, .26) for A in As], 800); limewash(mb, i, [(A, .26) for A in As], [(-1.0, 4.35, 2.2, .75), (1.4, 6.6, 2.0, 1.3)], 830); fr = L.bay_frame(i)
    for k, A in enumerate(As):
        opening(mb, fr, A, 'roll', 801 + k, reveal=.26, face=.26, stone_len=.38); c = A[:, 0].mean(); q = A[1:-1]; hull = np.concatenate([[[c - .82, 0], [c + .82, 0]], q[::-1]]); masonry(mb, ST, fr.moved(n=-.26), hull, hs=(.26, .38), ws=(.35, .8), seed=810 + k, dens=44, tint=L.STONE * .93, chips=1.0, sides=False, lod=1.5); plate(mb, DI, fr, offset_outline(np.concatenate([[[c - .81, -.1]], q, [[c + .81, -.1]]]), .12), n=-.31, dens=8, tint=.6, cav=.6)
    step(mb, fr, -2.9, 2.9, -.02, .42, .40, 820, h=.40, parts=5)      # stone bench along the wall
def b_bifora(mb, i):
    As = [arch(2.15, 2.25, 1.5) + (x, 0) for x in (-1.36, 1.36)]; wall(mb, i, [(A, .34) for A in As], 900, tint=.98); limewash(mb, i, [(A, .34) for A in As], [(-.6, 6.3, 2.6, 1.2), (0, 4.1, .7, .7)], 930); fr = L.bay_frame(i)
    for k, A in enumerate(As): opening(mb, fr, A, 'roll', 901 + k, stone_len=.40); step(mb, fr, A[:, 0].min() - .05, A[:, 0].max() + .05, -.56, .02, .09, 903 + k, h=.09, parts=2)
    room(mb, fr, 5.9, -.55, -3.8, 4.3, seed=905, spring=2.4, front=As, skipwall=('back',), dens=30); back_light(mb, fr, 'bifora', 5.9, 4.3, 2.4, 909)
    lathe(mb, TR, fr(0, 0, .16).reshape(3), [(.19, 0), (.19, .12), (.165, .14), (.17, .19), (.14, .23), (.15, .27), (.115, .31), (.11, .6), (.11, 1.4), (.108, 2.0), (.125, 2.02), (.13, 2.05), (.112, 2.07), (.125, 2.16), (.175, 2.26), (.20, 2.30), (.20, 2.36), (.17, 2.38), (.0, 2.385)], 18, dens=44, uv=2.2, noise=.004, cav=[.8, 0, .6, 0, .7, 0, .5, 0, 0, 0, .5, 0, .7, 0, .2, 0, 0, .3, 0])
    for k, A in enumerate(As): cell_front(mb, fr, A, 910 + k, straps=(.42, 1.3, 2.2), sp=.14, bent=[(6, .10), (7, -.05)] if k else [(3, .05)], skip=(8,) if k else ())
def b_door(mb, i):
    """the only way out: a plank door, barred from the other side"""
    A = arch(2.05, 2.25, 1.45); wall(mb, i, [(A, .42)], 1000); limewash(mb, i, [(A, .42)], [(-2.35, 3.2, .95, 1.75), (1.1, 5.9, 2.1, 1.1), (2.6, 4.2, .6, .8)], 1020); fr = L.bay_frame(i); opening(mb, fr, A, 'double', 1001, stone_len=.38); step(mb, fr, -1.35, 1.35, -.60, .10, .14, 1002, h=.14, parts=2); step(mb, fr, -1.6, 1.6, .10, .46, .03, 1003, h=.05, parts=3)
    fd = fr.moved(n=-.46); rng = np.random.default_rng(1005); H = np.concatenate([[[-1.06, .14], [1.06, .14]], (offset_outline(A, .03)[1:-1])[::-1]]); x = -1.06; k = 0; zt = lambda t: float(arch_top(A, np.clip(t, -1.0, 1.0)))
    while x < 1.05:
        w = min(rng.uniform(.19, .27), 1.06 - x); w = 1.06 - x if 1.06 - x - w < .10 else w; bot = .16 + (rng.uniform(.0, .07) if rng.random() < .6 else 0); Q = clip_convex(V([[x, bot], [x + w, bot], [x + w, 4], [x, 4]]), H); m0 = len(mb.items); ch = mb.chart(w, 3.9, 56)
        stone(mb, WD, fd, Q, rng, ch, (x, .1), gap=.012, depth=.05, bevel=.009, seg=.35, lod=2, amp=.003, tilt=.006, out=rng.normal(0, .007), chips=.6, uvrot=False, wob=.0025, rnd=.004, tint=V([.92, .95, 1.0]) * rng.uniform(.72, 1.12), mortar='env_iron', mdepth=.055)
        q = rng.integers(13); off = rng.random()
        for it in mb.items[m0:]:
            if it['mat'] == WD: u = np.clip(((it['P'] - fd.O) @ fd.T - x) / w, 0, 1); it['UV'] = np.c_[((it['P'] - fd.O) @ fd.Z) / 1.5 + off, (q + .07 + .86 * u) / 13]
            else: it['TINT'] *= .15
        x += w; k += 1
    fs = fr.moved(n=-.445)
    for z in (.52, 1.42, 2.36):      # strap hinges with forked ends
        [slab(mb, IR, fs((t0 + t1) / 2, z + dz, .001 + .001 * q_).reshape(3), (fr.T, fr.Z, fr.N), ((t1 - t0) / 2, h_, .006), rng=rng, bevel=.004, uv=.8, dens=44, seg=(2, 1, 1), wob=.002) for q_, (t0, t1, h_, dz) in enumerate(((-1.02, -.55, .046, 0), (-.58, .10, .040, 0), (.07, .64, .033, 0)))]
        for sg in (-1, 1): a = np.linspace(0, 1.35 * np.pi, 9); r = np.linspace(.13, .035, 9); tube(mb, IR, fs(.60 + .20 * a / 4.2 + .05 * np.sin(a), z + sg * (.13 - r * np.cos(a)), 0 * a + .001), np.linspace(.019, .010, 9), 4, flat=(.35, 1.0), ref=fr.N, dens=44, uv=.8)
        for q in range(8): lathe(mb, IR, fs(-.93 + q * .205, z + (.012 if q % 2 else -.012), .008).reshape(3), [(.017, -.002), (.013, .007), (.0005, .013)], 6, axis=fr.N, dens=20, uv=.8, bake=False)
        lathe(mb, IR, fr(-1.02, z - .06, -.42).reshape(3), [(.030, 0), (.030, .12), (.0, .125)], 8, dens=40, uv=.8)
    for z in np.arange(.30, 3.6, .31):
        for t in (-.86, -.43, 0, .43, .86):
            if z < zt(t) - .10 and min(abs(z - q) for q in (.52, 1.42, 2.36)) > .07: lathe(mb, IR, fs(t + rng.normal(0, .004), z + rng.normal(0, .006), -.004).reshape(3), [(.013, 0), (.0005, .010)], 4, axis=fr.N, dens=16, uv=.8, bake=False)
    slab(mb, IR, fs(.70, 1.12, .010).reshape(3), (fr.T, fr.Z, fr.N), (.095, .15, .008), uv=.8, dens=50, bevel=.004); lathe(mb, IR, fs(.70, 1.20, .015).reshape(3), [(.034, 0), (.030, .012), (.018, .028), (0, .034)], 8, axis=fr.N, dens=40, uv=.8)
    a = np.linspace(-np.pi / 2, 1.5 * np.pi, 17); tube(mb, IR, fs(.70 + .085 * np.cos(a), 1.115 + .085 * np.sin(a), .036 - .012 * np.sin(a)), .010, 5, caps=False, dens=50, uv=.8); slab(mb, IR, fs(.70, 1.035, .018).reshape(3), (fr.T, fr.Z, fr.N), (.012, .022, .001), uv=.8, dens=40)
    slab(mb, IR, fs(-.02, 1.90, .008).reshape(3), (fr.T, fr.Z, fr.N), (.20, .24, .010), uv=.8, dens=50, bevel=.004); slab(mb, IR, fs(-.02, 1.90, .013).reshape(3), (fr.T, fr.Z, fr.N), (.135, .175, .007), uv=.8, dens=30, tint=.05)      # peep window
    for q in (-.07, 0, .07): tube(mb, IR, fs(np.full(3, q - .02), V([1.71, 1.9, 2.09]), .026), .010, 5, dens=40, uv=.8)
    for q in (-.09, .0, .09): tube(mb, IR, fs(V([-.17, -.02, .13]), np.full(3, 1.9 + q), .032), .008, 4, dens=40, uv=.8)
    beam(mb, fs(-1.0, .93, .05).reshape(3), fs(1.0, .97, .05).reshape(3), .085, .13, 1010, tint=.8)      # somebody barred it from this side as well
    for t in (-.80, .84): p = V([[t, .82, 0], [t, .82, .085], [t, .90, .105], [t, 1.05, .105]]); tube(mb, IR, fs(p[:, 0], p[:, 1], p[:, 2]), .020, 4, flat=(1.4, .5), ref=fr.T, dens=44, uv=.8)
    plate(mb, 'env_masonry', fr, np.concatenate([[[-1.2, 0], [1.2, 0]], offset_outline(A, .15)[1:-1][::-1]]), n=-.54, dens=6, tint=.2)
def b_tomb(mb, i):
    A = arch(2.75, 1.25, 1.75); wall(mb, i, [(A, .42)], 1100); limewash(mb, i, [(A, .42)], [(-.2, 4.0, 1.9, .85), (.4, 6.1, 1.6, 1.1)], 1120); fr = L.bay_frame(i); opening(mb, fr, A, 'double', 1101, stone_len=.37); room(mb, fr, 2.9, -.55, -1.75, 3.05, seed=1102, spring=1.25, floor_z=.02, front=A, dens=34); step(mb, fr, -1.36, 1.36, -.60, .03, .05, 1103, h=.07, parts=3)
def b_lancet(mb, i, seed):
    A = arch(2.3, 5.1, 1.9); A = np.concatenate([[[-1.15, 1.95]], A[1:-1], [[1.15, 1.95]]]); wall(mb, i, [(A, .42)], seed, tint=1.0); fr = L.bay_frame(i); opening(mb, fr, A, 'double', seed + 1, stone_len=.42, reveal=.60)
    s = V([[-1.42, 0], [1.42, 0]]); step(mb, fr, -1.42, 1.42, -.60, .14, 1.95, seed + 2, h=.20, parts=3)
    tracery(mb, fr, seed); sky_card(mb, fr, 2.9, 1.8, 7.4, -1.35)
    room(mb, fr.moved(z=1.9), 2.4, -.60, -1.33, 5.2, seed=seed + 3, spring=3.3, floor=None, dens=12, skipwall=('back',))
def b_ossuary(mb, i):
    """charnel niche behind a low rail: long bones and skulls stacked to the arch (filled by props.py)"""
    A = arch(2.75, 2.35, 1.30); wall(mb, i, [(A, .34)], 1600, tint=.96); limewash(mb, i, [(A, .34)], [(1.5, 4.2, .9, .8), (-.7, 6.0, 1.6, 1.2)], 1620); fr = L.bay_frame(i); opening(mb, fr, A, 'roll', 1601, stone_len=.40); room(mb, fr, 3.2, -.55, -2.1, 3.75, seed=1602, spring=2.4, front=A, floor_z=.0, dens=26)
    Q = V([[-1.37, -.06], [1.37, -.06], [1.37, .60], [-1.37, .60]]); masonry(mb, ST, fr.moved(n=-.16), Q, hs=(.26, .33), ws=(.4, .8), seed=1603, dens=46, tint=L.STONE * .97, sides=False); step(mb, fr, -1.42, 1.42, -.52, -.10, .70, 1604, h=.10, parts=3)
D0, D1 = -.10, .055      # back and face of the tracery slabs
def edge_loft(mb, fr, segs, n, lost, seed, back=D0, face=D1, w=.036, tint=1.0):
    """reveal and hollow chamfer around a hole. segs = pieces of its closed outline, the points between them stay sharp. Returns the hole in the face"""
    rng = np.random.default_rng(seed); Q = np.concatenate([g[:-1] for g in segs]); at = np.cumsum([0] + [len(g) - 1 for g in segs]); m = len(Q)
    if area2(Q) < 0: Q = Q[::-1]; at = np.sort((m - at[:-1]) % m); at = np.r_[at, at[0] + m]
    R = [(Q, back), (Q, face - .050), (inset(Q, -.010), face - .034), (inset(Q, -.016), face - .012), (inset(Q, -w), face)]
    for a, b in zip(at[:-1], at[1:]):
        k = np.arange(a, b + 1) % m; G = V([fr(q[k, 0], q[k, 1], n + y) for q, y in R]); P = G.reshape(-1, 3); F = grid_faces(len(R), len(k), flip=False); T = np.concatenate([q[k] for q, _ in R]); c = T[F].mean(1)
        if lost is not None: F = F[~inside(lost, c)]
        if len(F) == 0: continue
        s = np.linalg.norm(np.diff(Q[k], axis=0), axis=1); s = np.r_[0, np.cumsum(s)]; v = np.array([0, face - back - .05, face - back - .03, face - back - .005, face - back + .02]); LM = np.stack(np.broadcast_arrays(v[:, None], s[None]), -1).reshape(-1, 2)
        mb.add(TR, P, F, LM / 2.2 + rng.random(2), vnormals(P, grid_faces(len(R), len(k))), LM, mb.chart(v[-1], s[-1], 44), tint=L.STONE * tint * (1 + rng.normal(0, .05)), cav=np.repeat([.1, .1, .5, .3, 0], len(k)), edge=np.repeat([0, .8, 0, 0, .7], len(k)))
    return R[-1][0]
def tracery(mb, fr, seed, n=-.30, w=2.3, z0=1.95, hj=5.1):
    """two cusped lights, a quatrefoil and three daggers cut out of slabs of stone. One window is nearly whole, the other has lost its right half"""
    gone = seed % 2; rng = np.random.default_rng(seed); s = w / 2 + .03; main = arch(w + .06, hj, 1.93); outer = np.concatenate([[[-s, z0]], main[1:-1], [[s, z0]]]); hs = hj - .58; mir = lambda P: (V(P) * (-1, 1))[::-1]; holes = []
    lost = V([[.074, 1.7], [.074, 4.12], [.19, 4.50], [.03, 4.93], [-.12, 5.20], [.10, 5.47], [-.12, 5.82], [.13, 6.06], [-.05, 6.42], [.12, 6.74], [.55, 7.4], [1.7, 7.4], [1.7, 5.45], [1.06, 5.36], [.90, 5.02], [1.01, 4.72], [1.085, 4.2], [1.7, 4.1], [1.7, 3.3], [1.07, 3.22], [1.085, 2.4], [1.7, 2.3], [1.7, 1.7]]) if gone else None
    lobe = arc(-.26, hs + .05, .24, 180, 72, 8); cusp = lobe[-1]; r = np.linalg.norm(cusp - (0, hs + .50)); a0 = np.degrees(np.arctan2(cusp[1] - hs - .50, cusp[0])) % 360; top = np.concatenate([arc(0, hs + .50, r, a0, 104, 9), [[0, hs + .87]]]); top[0] = cusp
    left = np.concatenate([[[-.50, z0 - .01], [-.50, z0 + .8], [-.50, z0 + 1.7]], lobe])
    for x in (-w / 4, w / 4): holes.append([left + (x, 0), top + (x, 0), mir(top) + (x, 0), mir(left) + (x, 0), V([[.50, z0 - .01], [-.50, z0 - .01]]) + (x, 0)])
    d, rr, cy = .205, .195, hj + .80; holes.append([arc(d * np.cos(p), cy + d * np.sin(p), rr, np.degrees(p) - 93, np.degrees(p) + 93, 11) for p in np.arange(4) * np.pi / 2]); q4 = holes[-1]
    for k in range(4): q4[k][-1] = q4[(k + 1) % 4][0]
    dag = V([[-1.03, 5.38], [-.80, 5.42], [-.62, 5.52], [-.515, 5.72], [-.505, 5.96], [-.56, 6.16], [-.68, 6.30], [-.84, 6.06], [-.97, 5.72], [-1.03, 5.38]]); holes += [[dag[:7], dag[6:]], [mir(dag[:7]), mir(dag[6:])][::-1]]; t = V([[-.27, 6.53], [0, 6.43], [.27, 6.53], [.17, 6.70], [0, 6.90], [-.17, 6.70], [-.27, 6.53]]); holes.append([t[:3], t[2:5], t[4:]])
    H = [edge_loft(mb, fr, g, n, lost, seed * 50 + k) for k, g in enumerate(holes)]; Q, F = plate(mb, TR, fr, outer, H, n=n + D1, dens=44, uv=2.2, tint=L.STONE, cav=0, seg=.35, cuts=[lost] if gone else (), drop=(lambda c: inside(lost, c)) if gone else None)
    if gone:      # broken faces: rough and paler, the stone was never meant to be seen there
        e = np.sort(np.concatenate([F[:, [0, 1]], F[:, [1, 2]], F[:, [2, 0]]]), 1); own = np.tile(Q[F].mean(1), (3, 1)); u, first, cnt = np.unique(e, axis=0, return_index=True, return_counts=True); k = (cnt == 1) & (np.abs(edge_distance(lost, Q[u].mean(1))) < 2e-3); E_, o = u[k], own[first[k]]
        for (a, b), c in zip(E_, o):
            a, b = Q[a], Q[b]; g = V([-(b - a)[1], (b - a)[0]]); g = g / max(np.linalg.norm(g), 1e-9); g = -g if g @ (c - (a + b) / 2) > 0 else g; m = np.linspace(0, 1, 4)[:, None]; ln = np.linalg.norm(b - a); X = np.concatenate([np.c_[a + (b - a) * m + g * amt, np.full(4, n + y)] for y, amt in ((D1, 0), (.02, .022 * rng.random()), (-.05, .03 * rng.random()), (D0, .012))]); X[4:12, :2] += rng.normal(0, .007, (8, 2)); W = fr(X[:, 0], X[:, 1], X[:, 2]); Fq = grid_faces(4, 4); nn = np.cross(W[Fq[0, 1]] - W[Fq[0, 0]], W[Fq[0, 2]] - W[Fq[0, 0]]); Fq = Fq[:, ::-1] if nn @ fr.d(g[0], g[1], 0) < 0 else Fq
            mb.add('env_stone', W, Fq, np.c_[np.tile(m[:, 0] * ln, 4), X[:, 2]] / 1.1 + rng.random(2), None, np.c_[np.tile(m[:, 0] * ln, 4), X[:, 2] - n - D0], mb.chart(max(ln, .05), .16, 40), tint=L.STONE * 1.15, cav=.1, edge=.4)
    for z in np.arange(z0 + .42, hj - .3, .56):      # saddle bars
        x1 = 1.18 if not (gone and z > 3.2) else rng.uniform(-.2, .5); tube(mb, IR, fr(np.linspace(-1.18, x1, 5), z + np.linspace(0, -.10 if x1 < 1 else 0, 5) ** 1.0, n - .02), .019, 4, dens=16, uv=.8)
    for x in (-.86, -.58, -.29, .29, .58, .86):
        if gone and x > 0: continue
        tube(mb, IR, fr(np.full(4, x), np.linspace(z0, hj - .1 - .5 * abs(abs(x) - .58), 4), n - .035), .0155, 4, dens=16, uv=.8)
def sky_card(mb, fr, w, z0, z1, n):
    G = fr(V([[-w / 2, -w / 2], [w / 2, w / 2]]), V([[z0, z1], [z0, z1]]), n); mb.grid('env_sky', G, V([[[0, 0], [0, 1]], [[1, 0], [1, 1]]]), bake=False, flip=False, dens=1)

FN = dict(cell_bed=b_cell_bed, collapse=b_collapse, cell_skeleton=b_cell_skeleton, stair=b_stair, guard=b_guard, drain=b_drain, store=b_store, shackles=b_shackles, bifora=b_bifora, door=b_door, tomb=b_tomb, lancet_w=lambda m, i: b_lancet(m, i, 1200), lancet_e=lambda m, i: b_lancet(m, i, 1301), ossuary=b_ossuary)
def one(n):
    i = L.IDX[n]; mb = MB('bays_' + n, 8); mb.region = region_of((L.P[i] + L.P[(i + 1) % L.NB]) / 2); FN[n](mb, i); return mb
def parts(sub=None): return [('bays_' + n, lambda n=n: one(n)) for n in (sub or FN)]
