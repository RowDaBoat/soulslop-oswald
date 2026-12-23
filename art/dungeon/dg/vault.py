"""Ribbed vault: a quadripartite middle bay with the broken oculus, two radiating (chapter-house) ends, wall arches, bosses."""
import numpy as np
from .mb import MB, Frame, unit, vnormals, grid_faces
from .noise import Waves, smooth, perlin, fbm
from .shapes import *
from .stones import stone
from . import layout as L
V = np.asarray
WEB = 'env_vault'; TRIM = 'env_stone_trim'
def rib_line(A, C, n=36):
    """from the springing A (x,y) to the crown C (x,y,z)"""
    d = C[:2] - A; s = np.linalg.norm(d); q = quarter(s, C[2] - L.ZS, n); return np.c_[A + d / s * q[:, :1], L.ZS + q[:, 1]]
def rib_E(P, A, C):
    """moulding side of a rib: perpendicular to the path, in its vertical plane, away from the web"""
    D = unit(np.gradient(P, axis=0)); h = np.r_[unit(C[:2] - A), 0]; S = np.cross(V([0, 0, 1.0]), h); E = np.cross(S, D); return E * np.sign((E @ h)[0] + 1e-9) if (E[0] @ h) < 0 else E
def hole(P):
    """<0 inside the opening to the sky"""
    a = np.arctan2(P[:, 1] - L.BREACH[1], P[:, 0] - L.BREACH[0]); r = L.BREACH[2] * (1 + .16 * np.sin(a * 3 + 1.1) + .10 * np.sin(a * 7 + .4) + .06 * np.sin(a * 13))
    return np.minimum(np.hypot(P[:, 0], P[:, 1]) - L.OCULUS_R, np.hypot(P[:, 0] - L.BREACH[0], P[:, 1] - L.BREACH[1]) - r)

def severy(mb, A, B, C, arch_pts, seed, nt=19, ns=7, dome=.16, holed=False, back=None, tint=1.0):
    """web between the ribs A-C and B-C; arch_pts = the curve A..M..B it leans on"""
    rng = np.random.default_rng(seed); W = Waves(rng, .16, 7, 3); n = nt; h = len(arch_pts) // 2
    for side, (S, half) in enumerate(((A, arch_pts[:h + 1]), (B, arch_pts[h:][::-1]))):
        R = resample(rib_line(S, C), n); Q = resample(half, n); s = np.linspace(0, 1, ns)[None, :, None]; G = R[:, None] * (1 - s) + Q[:, None] * s
        nrm = vnormals(G.reshape(-1, 3), grid_faces(n, ns)).reshape(n, ns, 3); nrm *= np.sign(-nrm[n // 2, ns // 2, 2]) or 1        # towards the room
        t = np.linspace(0, 1, n)[:, None]; ss = s[..., 0]; bul = np.sin(np.pi * np.clip(ss, 0, 1) * .5 + 0) * np.sin(np.pi * t) * dome
        G = G - nrm * (np.sin(np.pi * ss) * np.sin(np.pi * np.clip(t, 0, 1)) * dome)[..., None] + nrm * (W(G.reshape(-1, 3)).reshape(n, ns) * .022 * np.sin(np.pi * ss))[..., None]
        ua = arclen(R); du = np.linalg.norm(np.diff(G, axis=1), axis=2); us = np.concatenate([np.zeros((n, 1)), np.cumsum(du, 1)], 1); o = rng.uniform(0, 1, 2)
        UV = np.stack([(us - us[:, -1:]) / 3.3 + o[0], np.broadcast_to(ua[:, None], us.shape) / 3.3 + o[1]], -1)
        wm = us[:, -1].max(); LM = np.stack([us + (wm - us[:, -1:]) * 0, np.broadcast_to(ua[:, None], us.shape)], -1); ch = mb.chart(wm, ua[-1], 17)
        fl = np.cross(G[1, 1] - G[0, 1], G[0, 2] - G[0, 1]) @ nrm[1, 1] < 0
        P = G.reshape(-1, 3); F = grid_faces(n, ns, flip=bool(np.cross(G[n // 2 + 1, 2] - G[n // 2, 2], G[n // 2, 3] - G[n // 2, 2]) @ nrm[n // 2, 2] < 0))
        # joint shading near the ribs
        cav = np.broadcast_to(.5 * np.exp(-ss / .05), (n, ns)).ravel().copy()
        if holed: cut_web(mb, P, F, UV.reshape(-1, 2), nrm.reshape(-1, 3), LM.reshape(-1, 2), ch, cav, tint * (1 + rng.normal(0, .04)), seed + side); continue
        mb.add(WEB, P, F, UV.reshape(-1, 2), nrm.reshape(-1, 3), LM.reshape(-1, 2), ch, tint=V([1, 1, 1.0]) * tint * (1 + rng.normal(0, .04)), cav=cav)

def cut_web(mb, P, F, UV, N, LM, ch, cav, tint, seed):
    """triangles are clipped exactly at the edge of the breach, the edge gets the thickness of the masonry"""
    h = hole(P) - .02; A = np.c_[P, UV, N, LM, cav]; keep = (h[F] > 0).all(1); mix = (h[F] > 0).any(1) & ~keep; V2 = [A]; F2 = [F[keep]]; n = len(A); rim = []
    for f in F[mix]:
        q = []; e = []
        for i in range(3):
            a, b = f[i], f[(i + 1) % 3]
            if h[a] > 0: q.append(A[a])
            if (h[a] > 0) != (h[b] > 0): x = A[a] + (A[b] - A[a]) * (h[a] / (h[a] - h[b])); e.append((x, h[a] > 0)); q.append(x)
        V2.append(V(q)); F2.append(V([[n, n + i, n + i + 1] for i in range(1, len(q) - 1)])); n += len(q)
        if len(e) == 2: rim.append((e[0][0], e[1][0]) if e[0][1] else (e[1][0], e[0][0]))
    X = np.concatenate(V2); mb.add(WEB, X[:, :3], np.concatenate(F2), X[:, 3:5], X[:, 5:8], X[:, 8:10], ch, tint=V([1, 1, 1.0]) * tint, cav=X[:, 10])
    if not rim: return
    R = V([[a[:3], b[:3]] for a, b in rim]); q = R.reshape(-1, 3); e = 1e-3; h0 = hole(q); g = unit(np.stack([hole(q + (e, 0, 0)) - h0, hole(q + (0, e, 0)) - h0, 0 * h0], 1)); k = fbm(q * 5.3, seed, 2); P2 = [q, q + g * (.05 + .07 * k)[:, None] + V([0, 0, .15]) * (1 + .5 * k)[:, None], q + g * (.16 + .10 * k)[:, None] + V([0, 0, .33])]; m = len(q); Pq = np.concatenate(P2); fs = []
    for i in range(0, m, 2):
        for j in range(2): a, b, c, d = i + j * m, i + 1 + j * m, i + 1 + (j + 1) * m, i + (j + 1) * m; fs += [[a, b, c], [a, c, d]]
    fs = V(fs); fn = np.cross(Pq[fs[:, 1]] - Pq[fs[:, 0]], Pq[fs[:, 2]] - Pq[fs[:, 0]]); fl = (fn * np.tile(g, (3, 1))[fs[:, 0]]).sum(1) > 0; fs[fl] = fs[fl][:, ::-1]
    ang = np.arctan2(Pq[:, 1] - L.BREACH[1], Pq[:, 0] - L.BREACH[0]); mb.add('env_stone', Pq, fs, np.c_[ang * .8, Pq[:, 2] / 2.2], None, np.c_[(ang + np.pi) * .9, (Pq[:, 2] - 10.8)], mb.chart(5.8, 1.6, 20), tint=.8, cav=.45, edge=.4)

def boss(mb, C, r, seed, mat=TRIM, down=.34):
    """carved keystone: a drum with two rings of curled leaves"""
    rng = np.random.default_rng(seed); ch = mb.chart(1.4, .9, 40); a = np.linspace(0, 2 * np.pi, 25); W = Waves(rng, 1.4, 7, 3)
    prof = V([[1.0, .12], [1.02, .0], [1.06, -.06], [1.0, -.12], [.86, -.15], [.84, -.20], [.70, -.27], [.42, -.33], [.18, -.36], [0, -.37]]) * (r, down / .37)
    G = np.stack([np.c_[C[0] + p[0] * np.cos(a), C[1] + p[0] * np.sin(a), np.full(25, C[2] + p[1])] for p in prof]); nn = vnormals(G.reshape(-1, 3), grid_faces(len(prof), 25, flip=False)); G = (G.reshape(-1, 3) + nn * (W(G.reshape(-1, 3)) * .012)[:, None]).reshape(G.shape)
    lm = np.stack([.45 + G[..., 0] - C[0], .45 + G[..., 1] - C[1]], -1); mb.grid(mat, G, np.stack(np.broadcast_arrays(a[None] * r / 2.2, prof[:, 1:] / 2.2), -1), LM=lm, chart=ch, flip=False, cav=.25)
    from .piers import leaf
    for tier, (cnt, rr, z0, ang) in enumerate(((10, .95, -.10, 0), (7, .62, -.22, .3), (5, .30, -.32, .1))):
        for q in range(cnt):
            t = q / cnt * 2 * np.pi + ang; o = V([C[0] + np.cos(t) * r * rr * .55, C[1] + np.sin(t) * r * rr * .55, C[2] + z0 * down / .37 - .02]); od = V([np.cos(t), np.sin(t), 0])
            # leaves lie on the underside: "up" of the leaf = outwards, "out" = down
            v = np.linspace(0, 1, 6)[None]; u = np.linspace(-1, 1, 3)[:, None]; ln = r * .52; w = r * .23 * (.35 + .65 * np.sin(np.pi * v ** .8)); lift = .02 + .05 * np.sin(np.pi * v * .9) - .03 * u ** 2 + np.where(v > .7, .045 * np.sin((v - .7) / .3 * np.pi * .8), 0)
            sd = np.cross(V([0, 0, 1.0]), od); P = o + (v * ln)[..., None] * od + (u * w)[..., None] * sd - (lift + tier * .012)[..., None] * V([0, 0, 1.0])
            mb.grid(mat, P, np.stack(np.broadcast_arrays(u * .1, v * .2), -1), LM=np.stack([.45 + P[..., 0] - C[0], .45 + P[..., 1] - C[1]], -1), chart=ch, flip=False, bake=False, edge=np.broadcast_to(np.where(v > .7, .8, .1), P.shape[:2]).copy(), cav=np.broadcast_to(.4 * (1 - v), P.shape[:2]).copy())

def build():
    mb = MB('vault', 6); Pn = L.P; rib2 = prof_rib_low(.42, .48); mb.region = 'vault'
    # wall arches (formerets) and the curves the webs lean on
    WA = {}
    for i in range(L.NB):
        a, b = Pn[i], Pn[(i + 1) % L.NB]; ln = L.bay_len(i); c = L.wall_curve(i, 26); f = (c[:, :1] + ln / 2) / ln; WA[i] = np.c_[b + (a - b) * f, c[:, 1]][::-1]   # t runs from b to a; stored a -> b
        n = L.bay_n(i); w = WA[i]; D = unit(np.gradient(w, axis=0)); E = np.cross(D, n); E = E if E[0] @ np.r_[b - a, 0] > 0 else -E
        mb.region = 'vault'; sweep(mb, TRIM, w - n * .06, E, prof_formeret(.50, .30), stone=1.35, seed=300 + i, dens=20, uv=2.2)
        s = np.stack([w - n * .36, w + n * .02]); mb.grid(WEB, s, np.stack(np.broadcast_arrays(V([[0], [.16]]), arclen(w)[None] / 2.4), -1), dens=8, flip=bool((np.cross(s[1, 5] - s[0, 5], s[0, 6] - s[0, 5]) @ E[5]) < 0), bake=False)
    TR = {}
    for y in (3.5, -3.5):
        q = quarter(12.0, L.Z_TRANS - L.ZS, 48); l = np.c_[12 - q[:, 0], np.full(48, y), L.ZS + q[:, 1]]; r = (l * (-1, 1, 1))[::-1]; T = np.concatenate([l, r[1:]]); TR[y] = T
        D = unit(np.gradient(T, axis=0)); E = np.cross(D, V([0, 1.0, 0])); E = E if E[0, 0] < 0 else -E; sweep(mb, TRIM, T, E, prof_transverse(.78, .70), stone=1.08, seed=340 + int(y), dens=26, uv=2.2, wear=.5)
    # middle bay
    e2, e3, w2, w3 = V([12, 3.5]), V([12, -3.5]), V([-12, 3.5]), V([-12, -3.5]); C = L.C_MID; k = 0
    severy(mb, e3, e2, C, WA[1], 401, holed=True, nt=32, ns=12); severy(mb, w2, w3, C, WA[9], 402, holed=True, nt=28, ns=11)
    severy(mb, e2, w2, C, TR[3.5], 403, holed=True, nt=28, ns=11, dome=.10); severy(mb, w3, e3, C, TR[-3.5][::-1], 404, holed=True, nt=28, ns=11, dome=.10)
    def do_rib(A, C, seed, stop=0.0, pr=rib2, broken=None, st=1.52):
        R = rib_line(A, C, 44)
        if stop: s = arclen(R); m = np.linalg.norm(R[:, :2] - C[:2], axis=1) > stop; R = np.concatenate([R[m], [V([np.interp(stop, np.linalg.norm(R[:, :2] - C[:2], axis=1)[::-1], R[::-1, c]) for c in range(3)])]])
        sweep(mb, TRIM, R, rib_E(R, A, C), pr, stone=st, seed=seed, dens=22, uv=2.2, wear=.4, ends=stop > .5)
    do_rib(e2, C, 411, stop=3.35); do_rib(e3, C, 412, stop=L.OCULUS_R + .1); do_rib(w2, C, 413, stop=L.OCULUS_R + .1); do_rib(w3, C, 414, stop=L.OCULUS_R + .1)
    # ends
    for sgn, C, first in ((1, L.C_N, 2), (-1, L.C_S, 10)):
        ns = [(first + j) % L.NB for j in range(8)]
        for j, i in enumerate(ns): do_rib(Pn[i], C, 430 + sgn * 20 + j, stop=.34)
        for j in range(7): severy(mb, Pn[ns[j]], Pn[ns[j + 1]], C, WA[ns[j]], 470 + sgn * 20 + j)
        y = 3.5 * sgn; T = TR[y]; T = T if np.allclose(T[0, :2], Pn[ns[7]], atol=.1) else T[::-1]; severy(mb, Pn[ns[7]], Pn[ns[0]], C, T, 499 + sgn, dome=.10, nt=24)
        boss(mb, C - (0, 0, .10), .50, 510 + sgn)
    # ---- oculus ring: moulded stones, a third of it has come down
    a = np.linspace(0, 2 * np.pi, 73); R = np.c_[np.cos(a) * (L.OCULUS_R + .08), np.sin(a) * (L.OCULUS_R + .08), np.full(73, L.C_MID[2] - .12)]; E = np.tile(V([0, 0, -1.0]), (73, 1)); pr = prof_transverse(.62, .42)
    gone = lambda i, n, s: hole_ring(s / (L.OCULUS_R + .08))
    sweep(mb, TRIM, R, E, pr, stone=.52, seed=520, dens=40, skip=gone, ends=False, wear=.6, jit=.012)
    ragged(mb)
    return mb
def hole_ring(a):
    a = np.degrees(a) % 360; return a < 62 or a > 330
def ragged(mb):
    """loose web stones around the breach, a backing behind the ring, roots that have found the hole"""
    from .rocks import rock
    from .kit import tube
    rng = np.random.default_rng(77); x = np.linspace(-1.9, 3.7, 150); X, Y = np.meshgrid(x, x, indexing='ij'); q = np.c_[X.ravel(), Y.ravel(), 0 * X.ravel()]; h = hole(q); c = q[(h > .0) & (h < .09)]; rng.shuffle(c); done = []; ed = []
    for p in c:
        if done and np.min(np.linalg.norm(V(done)[:, :2] - p[:2], axis=1)) < .23: continue
        ring = np.hypot(p[0], p[1]) < L.OCULUS_R + .30 and hole(p[None])[0] > np.hypot(p[0], p[1]) - L.OCULUS_R - .01
        if ring and not hole_ring(np.arctan2(p[1], p[0])): continue
        done.append(p); z = L.C_MID[2] - .045 * np.hypot(p[0], p[1]) - .02; g = unit(p[:2] - V(L.BREACH[:2])); ed.append(np.r_[p[:2], z]); t = V([-g[1], g[0]])
        for lay in range(3):
            if rng.random() < (.12, .35, .45)[lay]: continue
            a = rng.normal(0, .22); d = g * np.cos(a) + t * np.sin(a); tl = rng.normal(0, .12); R = np.stack([np.r_[d * np.cos(tl), np.sin(tl)], np.r_[-d[1], d[0], 0], np.r_[-d * np.sin(tl), np.cos(tl)]], 1); out = rng.uniform(-.12, .06) if lay < 2 else .06
            rock(mb, 'env_stone', V([p[0] + d[0] * (.10 + out), p[1] + d[1] * (.10 + out), z + .03 + lay * .13]) + rng.normal(0, .015, 3), V([.21, .13, .070]) * rng.uniform(.75, 1.2, 3), rng, R, dens=24, corners=int(rng.integers(1, 3)), planes=0, bevel=.12, tint=.92)
    a = np.linspace(np.radians(58), np.radians(334), 40); r = [(L.OCULUS_R + .05, .34), (L.OCULUS_R + .05, -.26), (L.OCULUS_R + .42, -.02)]; G = np.stack([np.c_[np.cos(a) * x, np.sin(a) * x, np.full(40, L.C_MID[2] + z)] for x, z in r]); mb.grid('env_stone', G, np.stack(np.broadcast_arrays(a[None] * 1.5 / 2.2, V([0, .6, 1.0])[:, None] / 2.2), -1), dens=12, flip=False, tint=.6, cav=.7)      # nothing may shine through the joints of the ring
    ed = V(ed)
    for k in range(17):
        o = ed[rng.integers(len(ed))] + np.r_[rng.normal(0, .05, 2), .10]; n = 11; ln = rng.uniform(.45, 1.9); s = np.linspace(0, 1, n); g = unit(V(L.BREACH[:2]) - o[:2]); w = np.cumsum(rng.normal(0, .05, (n, 2)), 0) * ln * .55; p = o + np.c_[np.outer(np.sin(np.minimum(s * 3, 1.57)) * .14, g) + w, -s ** 1.15 * ln]; tube(mb, 'env_root', p, np.linspace(rng.uniform(.012, .024), .002, n), 5, dens=16, uv=.5, noise=.004, seed=700 + k, tint=[.62, .58, .55], caps=False)
        for _ in range(2): i = rng.integers(3, n - 2); m = 5; u = np.linspace(0, 1, m); d = unit(rng.normal(0, 1, 2)); tube(mb, 'env_root', p[i] + np.c_[np.outer(u ** .7 * .16, d), -u * ln * .28], np.linspace(.006, .0012, m), 4, dens=12, uv=.5, tint=[.62, .58, .55], caps=False, bake=False)
def block(mb, mat, o, half, rng, ch, lmo, rot=None, tint=(1, 1, 1), n=4, sharp=.16, dens=None, bake=False, uv=2.2):
    """rough broken stone: a noisy superellipsoid box"""
    from mathutils import Euler
    g = np.linspace(-1, 1, n); A, B = np.meshgrid(g, g, indexing='ij'); fs = []; Ps = []; UVs = []
    for ax in range(3):
        for s in (-1, 1):
            p = np.zeros((n, n, 3)); p[..., ax] = s; p[..., (ax + 1) % 3] = A * s; p[..., (ax + 2) % 3] = B; Ps.append(p.reshape(-1, 3)); fs.append(grid_faces(n, n) + (len(Ps) - 1) * n * n); UVs.append(np.c_[A.ravel() * half[(ax + 1) % 3] * s, B.ravel() * half[(ax + 2) % 3]] / uv + rng.random(2))
    P = np.concatenate(Ps); F = np.concatenate(fs); r = np.abs(P).max(1, keepdims=True); l4 = (np.abs(P) ** (1 / sharp)).sum(1, keepdims=True) ** sharp; P = P / l4 * r; w = Waves(rng, .35, 7, 3); w2 = Waves(rng, .8, 7, 3); P = P * (1 + .10 * w(P) + .05 * w2(P))[:, None]
    for _ in range(3):      # fracture planes
        d = unit(rng.normal(0, 1, 3)); m = (P @ d) - rng.uniform(.55, .95); P = P - np.maximum(m, 0)[:, None] * d
    R = np.array(Euler(rng.uniform(-3.14, 3.14, 3) if rot is None else rot).to_matrix()); W = P * half @ R.T + o
    mb.add(mat, W, F, np.concatenate(UVs), vnormals(W, F), np.tile(V(lmo, float), (len(W), 1)) + (P[:, :2] * half[:2]), ch, tint=V(tint) * (1 + rng.normal(0, .08)), bake=bake, cav=.15)
