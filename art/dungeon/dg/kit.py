"""Small shared builders: tubes, chains, turned pieces, planks, iron grilles, rough rooms."""
import numpy as np
from .mb import MB, Frame, unit, vnormals, grid_faces
from .noise import Waves, smooth, fbm, perlin
from .shapes import *
from .vault import block
V = np.asarray
UP = V([0, 0, 1.0])

def frames(path, ref=None):
    """rotation minimising frames along a polyline: tangent, a, b"""
    P = V(path, float); T = unit(np.gradient(P, axis=0)); r = V(ref, float) if ref is not None else (UP if abs(T[0, 2]) < .9 else V([1.0, 0, 0])); a = unit(np.cross(r, T[0])); A = [a]
    for i in range(1, len(P)): a = unit(A[-1] - T[i] * (A[-1] @ T[i])); A.append(a)
    A = V(A); return T, A, np.cross(T, A)

def tube(mb, mat, path, r, sides=6, dens=30, uv=.6, caps=True, tint=1.0, noise=0.0, seed=0, flat=(1, 1), ref=None, cav=0, edge=0, bake=True, lm=None, minpx=None):
    """r scalar or per point. flat squashes the section"""
    P = V(path, float); n = len(P); T, A, B = frames(P, ref); a = np.linspace(0, 2 * np.pi, sides + 1); R = np.broadcast_to(V(r, float), (n,))[:, None]
    G = P[:, None] + (np.cos(a) * R * flat[0])[..., None] * A[:, None] + (np.sin(a) * R * flat[1])[..., None] * B[:, None]
    if noise: w = Waves(np.random.default_rng(seed), 1.5, 7, 3); d = (w(G[:, :-1].reshape(-1, 3)) * noise).reshape(n, sides); d = np.c_[d, d[:, :1]]; G = G + d[..., None] * unit(G - P[:, None])
    s = arclen(P); per = 2 * np.pi * float(np.mean(R)) * (flat[0] + flat[1]) / 2; UV = np.stack(np.broadcast_arrays(a[None] / (2 * np.pi) * per / uv, s[:, None] / uv + (seed * .37) % 1), -1)
    if lm is None: ch = mb.chart(s[-1], max(per, .1), dens); LM = np.stack(np.broadcast_arrays(s[:, None], a[None] / (2 * np.pi) * max(per, .1)), -1)
    else: ch, o, sc = lm; LM = np.stack(np.broadcast_arrays(o[0] + s[:, None] * sc[0], o[1] + a[None] / (2 * np.pi) * sc[1]), -1)
    mb.grid(mat, G, UV, LM=LM, chart=ch, tint=tint, cav=cav, edge=edge, bake=bake, flip=True)
    if caps:
        for q, fl in ((0, 0), (n - 1, 1)):
            c = G[q, :-1]; F = [[0, i, i + 1] if fl else [0, i + 1, i] for i in range(1, sides - 1)]; mb.add(mat, c, F, UV=UV[q, :-1], LM=LM[q, :-1], chart=ch, tint=tint, bake=False)

def lathe(mb, mat, o, prof, sides=16, axis=UP, dens=30, uv=1.0, tint=1.0, noise=0.0, seed=0, cav=None, arcdeg=360, start=0, bake=True):
    """prof: (radius, height) bottom to top"""
    pr = V(prof, float); ax = unit(axis); a0 = unit(np.cross(ax, V([0, 1.0, .01]) if abs(ax[1]) < .9 else V([1.0, 0, 0]))); b0 = np.cross(ax, a0); a = np.radians(np.linspace(start, start + arcdeg, sides + 1)); dirs = np.cos(a)[:, None] * a0 + np.sin(a)[:, None] * b0
    G = V(o, float) + pr[:, None, :1] * dirs[None] + pr[:, None, 1:] * ax
    if noise: w = Waves(np.random.default_rng(seed), 1.2, 7, 3); d = (w(G.reshape(-1, 3)) * noise).reshape(G.shape[:2]); d[:, -1] = d[:, 0]; G = G + d[..., None] * dirs[None]
    s = arclen(pr); per = 2 * np.pi * pr[:, 0].max() * arcdeg / 360; ch = mb.chart(s[-1], per, dens); u = (a - a[0]) / (a[-1] - a[0]) * per
    mb.grid(mat, G, np.stack(np.broadcast_arrays(u[None] / uv, s[:, None] / uv), -1), LM=np.stack(np.broadcast_arrays(s[:, None], u[None]), -1), chart=ch, flip=True, tint=tint, cav=0 if cav is None else np.broadcast_to(V(cav)[:, None], G.shape[:2]).copy(), bake=bake)

def chain(mb, path, link=.115, thick=.013, mat='env_iron', seed=0, dens=40, tint=1.0, sides=5, seg=10, lit=True):
    """interlocking oval links along a polyline"""
    P = V(path, float); s = arclen(P); pitch = link - thick * 2.3; n = max(1, int(s[-1] / pitch)); rng = np.random.default_rng(seed); c = np.stack([np.interp((np.arange(n) + .5) * pitch, s, P[:, k]) for k in range(3)], 1)
    ch = mb.chart(s[-1] + link, .10, dens); T = unit(np.gradient(c, axis=0)) if n > 1 else unit(P[-1:] - P[:1]); ref = unit(np.cross(T[0], V([.3, .8, .1]))); rr = ref
    a = np.linspace(0, 2 * np.pi, seg, endpoint=False); L2, W2 = link / 2 - thick, link * .30; ex = np.sign(np.cos(a)) * np.abs(np.cos(a)) ** .75 * L2; ey = np.sign(np.sin(a)) * np.abs(np.sin(a)) ** .85 * W2
    b = np.linspace(0, 2 * np.pi, sides, endpoint=False); nrm = unit(np.stack([np.cos(a) * W2, np.sin(a) * L2], 1))
    Fs = []
    for i in range(seg):
        for j in range(sides): i2, j2 = (i + 1) % seg, (j + 1) % sides; Fs += [[i * sides + j, i2 * sides + j, i2 * sides + j2], [i * sides + j, i2 * sides + j2, i * sides + j2]]
    Fs = V(Fs)
    for q in range(n):
        t = T[q]; rr = unit(rr - t * (rr @ t)); u = rr if q % 2 == 0 else np.cross(t, rr); w = np.cross(t, u); ang = rng.normal(0, .12); u, w = u * np.cos(ang) + w * np.sin(ang), w * np.cos(ang) - u * np.sin(ang)
        ctr = c[q] + ex[:, None] * t + ey[:, None] * u; out = nrm[:, :1] * t + nrm[:, 1:] * u; G = ctr[:, None] + thick * (np.cos(b)[None, :, None] * out[:, None] + np.sin(b)[None, :, None] * w); N = np.cos(b)[None, :, None] * out[:, None] + np.sin(b)[None, :, None] * w
        x = q * pitch + (ex + L2) * .9; LM = np.stack(np.broadcast_arrays(x[:, None], (np.abs(np.sin(b / 2)) * .09)[None]), -1)
        mb.add(mat, G.reshape(-1, 3), Fs, np.stack(np.broadcast_arrays(a[:, None] / 6.28 * .3, b[None] / 6.28 * .08), -1).reshape(-1, 2) + rng.random(2), N.reshape(-1, 3), LM.reshape(-1, 2), ch, tint=tint * (1 + rng.normal(0, .06)), bake=lit)

def bar(mb, mat, a, b, w, h, n=3, up=(0, 0, 1.0), ch=.3, seed=0, dens=30, uv=.8, tint=1.0, wob=.0025, bake=True):
    """forged flat bar with broken edges from a to b: w x h, h measured along `up`"""
    a, b = V(a, float), V(b, float); d = unit(b - a); u = unit(V(up, float) - d * (V(up, float) @ d)); s = np.cross(d, u); c = min(w, h) * ch; x, y = w / 2, h / 2; pr = V([[-x + c, -y], [x - c, -y], [x, -y + c], [x, y - c], [x - c, y], [-x + c, y], [-x, y - c], [-x, -y + c], [-x + c, -y]]); t = np.linspace(0, 1, n + 1)
    G = a + t[:, None, None] * (b - a) + pr[None, :, :1] * s + pr[None, :, 1:] * u; W = Waves(np.random.default_rng(seed), 1.6, 6, 3); G = G + (W(a + t[:, None] * (b - a)) * wob)[:, None, None] * s; pa = arclen(pr); ln = np.linalg.norm(b - a); o = np.random.default_rng(seed).random(2)
    mb.grid(mat, G, np.stack(np.broadcast_arrays(pa[None] / uv + o[0], t[:, None] * ln / uv + o[1]), -1), LM=np.stack(np.broadcast_arrays(t[:, None] * ln, pa[None]), -1), chart=mb.chart(ln, pa[-1], dens), flip=False, tint=tint, edge=.4, bake=bake)
def hang(p, length, sway=(0, 0), n=8):
    t = np.linspace(0, 1, n)[:, None]; return V(p, float) + t * V([0, 0, -length]) + (t ** 1.5) * V([sway[0], sway[1], 0])
def catenary(a, b, sag, n=14):
    t = np.linspace(0, 1, n)[:, None]; return V(a, float) * (1 - t) + V(b, float) * t - V([0, 0, 1.0]) * sag * 4 * t * (1 - t)

def slab(mb, mat, o, ax, half, rng=None, bevel=.008, dens=30, uv=1.0, tint=1.0, wob=.002, seg=(3, 1, 1), cav=0, edge=.6, bake=True, grain=0):
    """bevelled box: o centre, ax = 3 rows of axes, half sizes. grain = axis the texture v runs along"""
    ax = unit(V(ax, float)); h = V(half, float); rng = rng or np.random.default_rng(0); W = Waves(rng, 1.2, 6, 3); o = V(o, float); chs = {}; Ps = []; off = rng.random(2)
    for a in range(3):
        b, c = (a + 1) % 3, (a + 2) % 3
        for s in (-1, 1):
            nb, nc = seg[b] + 1, seg[c] + 1; ub = np.r_[-1, np.linspace(-1 + bevel / h[b], 1 - bevel / h[b], nb), 1]; uc = np.r_[-1, np.linspace(-1 + bevel / h[c], 1 - bevel / h[c], nc), 1]; B, C = np.meshgrid(ub, uc, indexing='ij'); rim = (np.abs(B) > .9999) | (np.abs(C) > .9999)
            X = np.zeros(B.shape + (3,)); X[..., a] = s * (h[a] - np.where(rim, bevel * .7, 0)); X[..., b] = B * h[b] - np.sign(B) * 0; X[..., c] = C * h[c]
            P = o + X @ ax; P = P + (W(P.reshape(-1, 3)) * wob).reshape(P.shape[:2] + (1,)); uvb, uvc = X[..., b] / uv + off[0], X[..., c] / uv + off[1]; UV = np.stack([uvc, uvb] if grain == b else [uvb, uvc], -1)
            mb.grid(mat, P, UV, dens=dens, flip=s < 0, tint=tint, edge=np.where(rim, edge, 0.0), cav=cav, bake=bake)

def arch_top(A, t):
    """height of an opening outline at t"""
    up = A[1:-1]; o = np.argsort(up[:, 0]); return np.interp(t, up[o, 0], up[o, 1])
def grille(mb, fr, A, n=0.0, sp=.145, r=.0155, straps=(.35, 1.25, 2.1), z0=.02, seed=0, x0=None, x1=None, skip=(), bent=(), mat='env_iron', tint=1.0, spike=False, top=None):
    """vertical round bars through flat straps, following the outline A = (t, z). bent = [(index, amount)]"""
    rng = np.random.default_rng(seed); lo, hi = A[:, 0].min() + .03, A[:, 0].max() - .03; x0 = lo if x0 is None else x0; x1 = hi if x1 is None else x1; m = max(2, int(round((x1 - x0) / sp))); ts = x0 + (np.arange(m) + .5) * (x1 - x0) / m; be = dict(bent)
    for i, t in enumerate(ts):
        if i in skip: continue
        h = min(float(arch_top(A, t)) - .0, top or 99); z = np.linspace(z0, h, 7 if i in be else 4); q = be.get(i, 0) * np.sin(np.clip((z - .3) / 1.7, 0, 1) * np.pi); x = t + rng.normal(0, .003) + q; tube(mb, mat, fr(x, z, n + rng.normal(0, .003) + abs(q) * .3), r * rng.uniform(.94, 1.08), 6, dens=26, seed=seed + i, noise=.0012, tint=tint, caps=spike or top is not None, uv=.8)
        if spike: c = fr(x[-1], h, n).reshape(3); lathe(mb, mat, c, [(r * 1.1, 0), (r * 2.0, .03), (r * 1.2, .07), (0.001, .17)], 6, uv=.8, dens=30, tint=tint)
    for z in straps:
        w = np.linspace(x0 - .02, x1 + .02, 8); w = w[(arch_top(A, np.clip(w, lo, hi)) > z + .02)]
        if len(w) < 2: continue
        for side in (1, -1): p = fr(w, z + rng.normal(0, .003), n + side * (r + .006)); tube(mb, mat, p, .026, 4, dens=26, flat=(.22, 1.35), ref=None if False else fr.N, seed=seed + 50, tint=tint, caps=True, uv=.8)
        for i, t in enumerate(ts):
            if i in skip or arch_top(A, t) < z + .04: continue
            mbx = fr(t, z, n + r + .013).reshape(3); lathe(mb, mat, mbx, [(.013, -.002), (0.0005, .011)], 5, axis=fr.N, dens=20, uv=.8, tint=tint, bake=False)

def room(mb, fr, w, n0, n1, h, mat='env_masonry', seed=0, vault='barrel', spring=None, dens=24, uv=2.4, floor='env_dirt', floor_z=0.0, tint=1.0, holes=(), z0=0.0, open_top=None, noise=.02, front=None, skipwall=(), dn_front=14):
    """rough masonry chamber behind an opening. t in [-w/2, w/2], n from n0 (front) back to n1 (deep), h = crown height"""
    rng = np.random.default_rng(seed); W = Waves(rng, .35, 8, 3); sp = spring if spring is not None else h * .62; s = w / 2; d = abs(n1 - n0)
    def emit(G, flip, sz, m=mat, dn=dens, cavf=None, keep=None, amp=noise):
        G = V(G, float); f = grid_faces(*G.shape[:2], flip=not flip); P = G.reshape(-1, 3); N = -vnormals(P, f); P = P + N * (W(P) * amp)[:, None]; o = rng.uniform(0, 1, 2)
        uvs = np.stack([sz[0] / uv + o[0], sz[1] / uv + o[1]], -1).reshape(-1, 2); lm = np.stack([sz[0] - sz[0].min(), sz[1] - sz[1].min()], -1).reshape(-1, 2); ch = mb.chart(np.ptp(sz[0]), np.ptp(sz[1]), dn)
        k_ = None if keep is None else keep(P); cv = np.zeros(len(P)) if cavf is None else cavf.ravel()
        if k_ is not None and k_.dtype == bool: f = f[k_[f].all(1)]
        elif k_ is not None: X, f, _ = clip_mesh(np.c_[P, uvs, lm, cv], f, k_); P, uvs, lm, cv = X[:, :3], X[:, 3:5], X[:, 5:7], X[:, 7]
        mb.add(m, P, f, uvs, vnormals(P, f), lm, ch, tint=tint, cav=cv)
    ov = .08; ns = np.linspace(n0, n1 - ov, max(3, int(d / .4) + 1)); zl = min(z0, floor_z if floor else z0) - ov; zs = np.linspace(zl, sp, max(3, int((sp - zl) / .4) + 1))      # each shell runs a little past the next one, so no seam opens
    if vault == 'barrel':      # section across t
        q = quarter(s, h - sp, 9); sec = np.concatenate([np.c_[-s + q[:, 0], sp + q[:, 1]], (np.c_[-s + q[:, 0], sp + q[:, 1]] * (-1, 1))[::-1][1:]])
        for sg in (-1, 1):
            if sg in skipwall: continue
            Z, Nn = np.meshgrid(zs, ns, indexing='ij'); emit(fr(sg * s + 0 * Z, Z, Nn), sg > 0, (Nn * -sg, Z), cavf=np.exp(-(Z - z0) / .15) * .6)
        a = arclen(sec); A, Nn = np.meshgrid(np.arange(len(sec)), ns, indexing='ij'); emit(fr(sec[A, 0], sec[A, 1], Nn), False, (Nn, a[A]), keep=open_top)
        ts = np.linspace(-s - ov, s + ov, max(3, int(w / .4) + 1)); T, K = np.meshgrid(ts, np.linspace(0, 1, 9), indexing='ij'); top = np.interp(ts, sec[:, 0], sec[:, 1])[:, None] + ov; Z = zl + K * (top - zl)
        if 'back' not in skipwall: emit(fr(T, Z, n1 + 0 * T), True, (T, Z), cavf=np.exp(-(Z - z0) / .15) * .6)
        if front is not None: plate(mb, mat, fr, np.concatenate([[[-s - ov, zl], [s + ov, zl]], (sec * ((s + ov) / s, 1) + (0, ov))[::-1]]), [front] if isinstance(front, np.ndarray) else front, n=n0, dens=dn_front, flip=True, tint=tint, cav=.1, uv=uv)      # inner face of the front wall with the opening cut out
    if floor:
        T, Nn = np.meshgrid(np.linspace(-s - ov, s + ov, max(3, int(w / .3) + 1)), np.linspace(n0, n1 - ov, max(3, int(d / .3) + 1)), indexing='ij'); Z = floor_z + 0 * T + .03 * W(np.c_[T.ravel(), Nn.ravel(), 0 * T.ravel()] * 2).reshape(T.shape) * smooth(0, .3, np.minimum(s - np.abs(T), np.minimum(n0 - Nn, Nn - n1))); emit(fr(T, Z, Nn), True, (T, Nn), floor, dens, amp=0, cavf=.7 * np.exp(-np.minimum(s - np.abs(T), Nn - n1) / .2))

def sheet(mb, mat, G, see, uv=2.4, **kw):
    """grid whose front is turned towards the point `see`"""
    G = V(G, float); f = grid_faces(*G.shape[:2]); q = G.reshape(-1, 3); n = np.cross(q[f[:, 1]] - q[f[:, 0]], q[f[:, 2]] - q[f[:, 0]]); a = np.r_[0, np.cumsum(np.linalg.norm(np.diff(G, axis=0), axis=2).mean(1))]; b = np.r_[0, np.cumsum(np.linalg.norm(np.diff(G, axis=1), axis=2).mean(0))]
    mb.grid(mat, G, np.stack(np.broadcast_arrays(b[None] / uv, a[:, None] / uv), -1), flip=bool((n * (V(see, float) - q[f].mean(1))).sum() < 0), **kw)

def plate(mb, mat, fr, outer, holes=(), n=0.0, dens=10, uv=2.4, tint=1.0, cav=.8, flip=False, bake=True, chart=None, lmo=None, seg=1.2, cuts=(), drop=None):
    """flat polygon with holes, exact outline, few triangles"""
    from mathutils.geometry import delaunay_2d_cdt
    from mathutils import Vector as Ve
    outer = ccw(outer); lo, hi = outer.min(0), outer.max(0); pts = [Ve(p) for p in outer]; k = len(pts); ed = [(i, (i + 1) % k) for i in range(k)]; hs = [V(h, float) for h in holes]
    for h in hs: b = len(pts); pts += [Ve(p) for p in h]; ed += [(b + i, b + (i + 1) % len(h)) for i in range(len(h))]
    for h in cuts: b = len(pts); pts += [Ve(p) for p in h]; ed += [(b + i, b + (i + 1) % len(h)) for i in range(len(h))]
    g = np.stack(np.meshgrid(np.arange(lo[0] + seg / 2, hi[0], seg), np.arange(lo[1] + seg / 2, hi[1], seg), indexing='ij'), -1).reshape(-1, 2); g = g[inside(outer, g)]; pts += [Ve(p) for p in g]
    vs, _, fs, *_ = delaunay_2d_cdt(pts, ed, [], 0, 1e-5); Q = V([tuple(v) for v in vs]); F = V([t for f in fs for t in [(f[0], f[i], f[i + 1]) for i in range(1, len(f) - 1)]]); c = Q[F].mean(1); keep = inside(outer, c)
    for h in hs: keep &= ~inside(h, c)
    if drop is not None: keep &= ~drop(c)
    F = F[keep]; a = (Q[F[:, 1]] - Q[F[:, 0]]); b = (Q[F[:, 2]] - Q[F[:, 0]]); s = a[:, 0] * b[:, 1] - a[:, 1] * b[:, 0]; F = np.where((s > 0)[:, None], F, F[:, ::-1]); F = F[:, ::-1] if flip else F
    lmo = lo if lmo is None else lmo; mb.add(mat, fr(Q[:, 0], Q[:, 1], n), F, Q * ((-1, 1) if flip else (1, 1)) / uv, np.tile(fr.N * (-1 if flip else 1), (len(Q), 1)), Q - lmo, mb.chart(*(hi - lo), dens) if chart is None else chart, tint=tint, cav=cav, bake=bake); return Q, F

def clip_mesh(A, F, f):
    """the part of a triangle mesh where f > 0, cut exactly along f = 0. A = vertex rows with all attributes. -> A, F, cut edges (inside on the left)"""
    keep = (f[F] > 0).all(1); mix = (f[F] > 0).any(1) & ~keep; Vs, Fs, rim, n = [A], [F[keep]], [], len(A)
    for t in F[mix]:
        p = []; e = []
        for j in range(3):
            a, b = t[j], t[(j + 1) % 3]
            if f[a] > 0: p.append(A[a])
            if (f[a] > 0) != (f[b] > 0): x = A[a] + (A[b] - A[a]) * (f[a] / (f[a] - f[b])); e.append((x, f[a] > 0)); p.append(x)
        Vs.append(V(p)); Fs.append(V([[n, n + j, n + j + 1] for j in range(1, len(p) - 1)])); n += len(p)
        if len(e) == 2: rim.append((e[0][0], e[1][0]) if e[0][1] else (e[1][0], e[0][0]))
    return np.concatenate(Vs), np.concatenate(Fs), rim

def inside(A, q):
    """points q inside the (closed) outline A"""
    x, y = q[:, 0], q[:, 1]; r = np.zeros(len(q), bool)
    for i in range(len(A)):
        (x0, y0), (x1, y1) = A[i], A[(i + 1) % len(A)]; c = ((y0 > y) != (y1 > y)); r ^= c & (x < (x1 - x0) * (y - y0) / ((y1 - y0) if abs(y1 - y0) > 1e-12 else 1e-12) + x0)
    return r

def rubble(mb, fr_or_fn, pts, sizes, seed, mat='env_stone', dens=40, tint=(1, 1, 1), n=5, bake=True, flat=(.6, .95), region=None):
    """broken stones, pts = where they lie"""
    from .rocks import heap
    heap(mb, pts, sizes, seed, mat=mat if mat != 'env_rock' else 'env_stone', tint=tint, dens=dens, region=region)
