"""FORGE: Oswald's extension of art/smith/smith.py.

smith.py supplies the fitted surfaces (Body, Tube, Dome, Loft). This file turns any function F(s, t, off) into a *solid* plate:
outer face, raised border band, bead or hem along the rim, inner shell. Spikes, straps, buckles, chains and rivets use the same Part.

A Part keeps its generating function (Patch), so the painter can evaluate the exact surface again at texel resolution:
crisp ridges, bands and ornament come from the function, not from the mesh.

Conventions: s runs across (0..1), t runs along (0..1). Edges: a = (s=0), A = (s=1), b = (t=0), B = (t=1).
"""
import sys, os, re
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.join(HERE, '..', 'smith'))
from smith import *

PARTS = []
DENSE = 0.0                                                    # 0 = game mesh. Otherwise the sculpt for baking: grid spacing in metres, with all fine relief as real geometry
def dense(spacing): globals()['DENSE'] = spacing
def DENSE_(): return DENSE
FINER = 1.0                                                    # 1 = grids as written. The game mesh is built with about 1.7: round where it is round, far too many triangles. reduce.py takes away what nobody would miss
def finer(k): globals()['FINER'] = k
CURVED = [(r'^(Cop|Mantle)\.', 1.7), (r'^Lame[12]\.', 1.55), (r'^Rays', 2.6), (r'^Tasset[FS]\.', 1.7), (r'^(GreaveLame|Poleyn|Couter|Cuff|Gorget|Plackart_|Fauld_3)', 1.35)]      # scalloped plates: how much finer still the grid of the game mesh is along the lower border
def up4(n): return max(int(math.ceil(n * FINER / 4 - 1e-9)) * 4, n) if FINER > 1 and not DENSE else n              # segments of a ring, a multiple of four
MAIN, RIM, INNER, CAP = 0, 1, 2, 3
def lim(f): return (lambda x: np.asarray(f(np.asarray(x, float)), float) + 0 * np.asarray(x, float)) if callable(f) else (lambda x: np.full_like(np.asarray(x, float), float(f)))
def lerp(a, b, t): return a + (b - a) * t
def cusp(x, c, w, p=1.0): return np.exp(-(np.abs(np.asarray(x, float) - c) / w) ** p)              # p=1: sharp point, p=2: round
def keel(x, w, r=.05): x = np.asarray(x, float) / w; k = np.maximum(0, 1 - np.sqrt(x * x + r * r) + r); return k * k                                  # sharp crest, foot fades out
def crease(x, w, r=.18): x = np.asarray(x, float) / w; return np.maximum(0, 1 - np.sqrt(x * x + r * r) + r)   # straight sided ridge with a small radius
def tent(x, c, w): return np.maximum(0, 1 - np.abs(np.asarray(x, float) - c) / w)
def rot(axis, deg):
    a = unit(np.asarray(axis, float)); c, s = math.cos(rad(deg)), math.sin(rad(deg)); K = np.array([[0, -a[2], a[1]], [a[2], 0, -a[0]], [-a[1], a[0], 0]]); return np.eye(3) * c + s * K + (1 - c) * np.outer(a, a)

def flame(u, v, L, w, p=.85, wave=0.0, n=2.0, v0=0.0):
    """signed distance (metres, positive inside) to a tapering ray that starts at v = v0 with half width w and ends in a point at v = L. u = sideways. wave = amplitude of a licking flame"""
    q = np.clip((v - v0) / (L - v0), 0, 1); u = np.asarray(u, float) - wave * np.sin(q * n * math.pi * 1.0) * (q ** .7); return np.minimum(np.minimum(w * (1 - q) ** p - np.abs(u), v - v0 + .0004), (L - v) * .5)
def roof(d, h, w): return h * np.clip(np.asarray(d, float) / w, -.25, 1)                      # raised ray with a crest: height from the signed distance
def union(*d): return np.max(np.stack(np.broadcast_arrays(*d)), 0)

def bite(pts, edge='b'):
    """nick= for sheet(): a piece broken or hacked out of the lower (b) or upper (B) edge. pts = [(s, depth in t)], straight lines between them. Use the same s in ks=, so that the game mesh has a corner there"""
    xs, ds = zip(*pts)
    def f(S, T): d = np.interp(S, xs, ds, left=0, right=0); return (S, T + d * (1 - T) ** 3) if edge == 'b' else (S, T - d * T ** 3)
    f.ks = [(x, 0) for x in xs]; f.pts = (list(pts), edge); return f

class Net:
    """Smooth free-form surface through a control net P[row t][column s] (cubic B-spline, ends clamped, C2 so highlights flow)."""
    def __init__(self, P, closed=False):
        P = np.asarray(P, float); self.closed = closed
        P = np.concatenate([2 * P[:1] - P[1:2], P, 2 * P[-1:] - P[-2:-1]], 0)
        P = np.concatenate([P[:, -1:], P, P[:, :2]], 1) if closed else np.concatenate([2 * P[:, :1] - P[:, 1:2], P, 2 * P[:, -1:] - P[:, -2:-1]], 1)
        self.Q = P; self.nt = P.shape[0] - 3; self.ns = P.shape[1] - 3
    @staticmethod
    def _w(x, n):
        x = np.asarray(x, float) * n; i = np.clip(np.floor(x).astype(int), 0, n - 1); f = x - i
        return i, np.stack([(1 - f) ** 3, 3 * f**3 - 6 * f**2 + 4, -3 * f**3 + 3 * f**2 + 3 * f + 1, f**3], -1) / 6
    def pos(self, s, t):
        s, t = np.broadcast_arrays(np.asarray(s, float), np.asarray(t, float)); i, wi = self._w(s, self.ns); j, wj = self._w(t, self.nt); R = 0
        for a in range(4):
            for b in range(4): R = R + self.Q[j + a, i + b] * (wj[..., a] * wi[..., b])[..., None]
        return R
    def __call__(self, s, t, off=0.0):
        p = self.pos(s, t)
        if np.all(np.asarray(off) == 0): return p
        h = 1e-3; s, t = np.broadcast_arrays(np.asarray(s, float), np.asarray(t, float))
        n = unit(np.cross(self.pos(np.minimum(s + h, 1), t) - self.pos(np.maximum(s - h, 0), t), self.pos(s, np.minimum(t + h, 1)) - self.pos(s, np.maximum(t - h, 0))))
        return p + n * (np.asarray(off, float) + 0 * s)[..., None]
    def flipped(self): f = lambda s, t, off=0.0: self(s, t, -np.asarray(off, float)); return f

class Sect:
    """stack of horizontal super-ellipses. knots = (z, x0, y0, front, back, left, right, front exponent, back exponent). a = degrees, 0 = front, + = his left, b = z"""
    def __init__(self, K): z = [k[0] for k in K]; o = np.argsort(z); K = [K[i] for i in o]; z = [k[0] for k in K]; self.f = [curve(*zip(z, [k[i] for k in K])) for i in range(1, 9)]; self.lo, self.hi = z[0], z[-1]
    def __call__(self, a, b, off=0.0):
        a, b = np.broadcast_arrays(np.asarray(a, float), np.asarray(b, float)); t = rad(a); x0, y0, fr, bk, le, ri, nf, nb = [f(b) for f in self.f]; c, s = np.cos(t), np.sin(t); n = np.where(c > 0, nf, nb); d = np.where(c > 0, fr, bk); w = np.where(s > 0, le, ri)
        r = (np.abs(c / np.maximum(d, 1e-4)) ** n + np.abs(s / np.maximum(w, 1e-4)) ** n) ** (-1 / n) + off; return np.stack([x0 + r * s, y0 - r * c, b + 0 * r], -1)

class Saddle:
    """collar that rides over the shoulders. knots = (t, half width, front, back, y0, z front, z side, z back). a = degrees, b = t (0 = outer rim, 1 = throat)"""
    def __init__(self, K): z = [k[0] for k in K]; self.f = [curve(*zip(z, [k[i] for k in K])) for i in range(1, 8)]
    def __call__(self, a, b, off=0.0):
        a, b = np.broadcast_arrays(np.asarray(a, float), np.asarray(b, float)); t = rad(a); rx, fr, bk, y0, zf, zs, zb = [f(b) for f in self.f]; c, s = np.cos(t), np.sin(t); q = np.abs(c) ** 2.4; x = s * rx; y = y0 - c * np.where(c > 0, fr, bk); z = zs + (np.where(c > 0, zf, zb) - zs) * q
        w = .30 + .65 * q; D = unit(np.stack([s * w, -c * w, 1.0 - .72 * q], -1)); return np.stack([x, y, z], -1) + D * (np.asarray(off, float) + 0 * z)[..., None]

class Shell:
    """ball shaped armour round a joint. c = centre, pole, up = direction of a = 0, front = direction of a = 90, radii along (pole, up, front). a = degrees round the pole, b = degrees from the pole"""
    def __init__(self, c, pole, up, front, radii): self.c = np.asarray(c, float); self.p = unit(pole); u = np.asarray(up, float); self.u = unit(u - self.p * (u @ self.p)); f = np.cross(self.p, self.u); self.f = f * np.sign(f @ np.asarray(front, float)); self.r = radii
    def __call__(self, a, b, off=0.0):
        a, b = np.broadcast_arrays(rad(np.asarray(a, float)), rad(np.asarray(b, float))); x, y, z = np.cos(b), np.sin(b) * np.cos(a), np.sin(b) * np.sin(a); k = 1 / np.sqrt((x / self.r[0]) ** 2 + (y / self.r[1]) ** 2 + (z / self.r[2]) ** 2)
        return self.c + (self.p * x[..., None] + self.u * y[..., None] + self.f * z[..., None]) * (k + off)[..., None]

class Box(Shell):
    """Shell with a boxier section: its corners point straight up and straight out"""
    n = 2.35
    def __init__(self, c, pole, up, front, radii, n=2.35): Shell.__init__(self, c, pole, up, front, radii); self.n = n
    def __call__(self, a, b, off=0.0):
        a, b = np.broadcast_arrays(rad(np.asarray(a, float)), rad(np.asarray(b, float))); x, y, z = np.cos(b), np.sin(b) * np.cos(a), np.sin(b) * np.sin(a); n = self.n; k = ((np.abs(x) / self.r[0]) ** n + (np.abs(y) / self.r[1]) ** n + (np.abs(z) / self.r[2]) ** n) ** (-1 / n)
        return self.c + (self.p * x[..., None] + self.u * y[..., None] + self.f * z[..., None]) * (k + off)[..., None]

class Revolve:
    """bent shells round a straight limb axis. o = origin, d = axis, up = direction of a = 0, front = direction of a = 90. radius(a, b) -> metres, b = metres along the axis"""
    def __init__(self, o, d, up, front, radius): self.o = np.asarray(o, float); self.d = unit(d); u = np.asarray(up, float); self.u = unit(u - self.d * (u @ self.d)); f = np.cross(self.d, self.u); self.f = f * np.sign(f @ np.asarray(front, float)); self.r = radius
    def __call__(self, a, b, off=0.0):
        a, b = np.broadcast_arrays(np.asarray(a, float), np.asarray(b, float)); t = rad(a); r = self.r(a, b) + off; return self.o + self.d * b[..., None] + (self.u * np.cos(t)[..., None] + self.f * np.sin(t)[..., None]) * r[..., None]

class Fast:
    """C2 spline copy of a star shaped surface S(a, b, off), periodic in a. Twenty times cheaper to evaluate than the original, needed for painting at texel resolution"""
    def __init__(self, S, b0, b1, na=120, nb=72):
        a = np.arange(na) * 360 / na; b = np.linspace(b0, b1, nb); A, Bb = np.meshgrid(a, b); P = np.asarray(S(A, Bb, 0.0)); D = np.asarray(S(A, Bb, 1.0)) - P; self.b0, self.b1, self.na, self.nb = b0, b1, na, nb; C = np.concatenate([P, D], -1)
        k = np.fft.rfftfreq(na) * 2 * math.pi; C = np.fft.irfft(np.fft.rfft(C, axis=1) / ((4 + 2 * np.cos(k)) / 6)[None, :, None], na, axis=1)                     # interpolating B-spline coefficients, periodic direction
        M = np.zeros((nb + 2, nb + 2)); i = np.arange(nb); M[i + 1, i], M[i + 1, i + 1], M[i + 1, i + 2] = 1 / 6, 4 / 6, 1 / 6; M[0, :3] = [1, -2, 1]; M[-1, -3:] = [1, -2, 1]
        self.C = np.linalg.solve(M, np.concatenate([np.zeros((1, na * 6)), C.reshape(nb, -1), np.zeros((1, na * 6))])).reshape(nb + 2, na, 6)
    def __call__(self, a, b, off=0.0):
        a, b = np.broadcast_arrays(np.asarray(a, float), np.asarray(b, float)); sh = a.shape; x = (a.ravel() % 360) * self.na / 360; y = np.clip((b.ravel() - self.b0) / (self.b1 - self.b0) * (self.nb - 1), -.98, self.nb - .02); i = np.floor(x).astype(int); j = np.floor(y).astype(int); u, v = x - i, y - j; R = np.zeros((a.size, 6))
        w = lambda f: ((1 - f) ** 3 / 6, (3 * f**3 - 6 * f**2 + 4) / 6, (-3 * f**3 + 3 * f**2 + 3 * f + 1) / 6, f**3 / 6); wu, wv = w(u), w(v)
        for q in range(4):
            jj = np.clip(j + q, 0, self.nb + 1)
            for p in range(4): R += self.C[jj, (i + p - 1) % self.na] * (wv[q] * wu[p])[:, None]
        return (R[:, :3] + R[:, 3:] * np.broadcast_to(np.asarray(off, float), sh).ravel()[:, None]).reshape(*sh, 3)

def surf(S, a, b, off=0.0):
    """limits on a surface S(a, b, off) -> F(s, t, extra). a limits are functions of t, b limits functions of s"""
    a0, a1, b0, b1 = lim(a[0]), lim(a[1]), lim(b[0]), lim(b[1])
    def AB(s, t): return a0(t) * (1 - s) + a1(t) * s, b0(s) * (1 - t) + b1(s) * t
    def F(s, t, o=0.0):
        s, t = np.broadcast_arrays(np.asarray(s, float), np.asarray(t, float)); A, Bb = AB(s, t); k = off(A, Bb, s, t) if callable(off) else off; return S(A, Bb, k + o + 0 * A)
    F.AB = AB; return F

def path_pts(P, m=64):
    """smooth curve through points -> function of 0..1 (Catmull-Rom, centripetal enough for our uses)"""
    P = np.asarray(P, float); n = len(P); Q = np.concatenate([2 * P[:1] - P[1:2], P, 2 * P[-1:] - P[-2:-1]])
    def f(t):
        x = np.asarray(t, float) * (n - 1); i = np.clip(np.floor(x).astype(int), 0, n - 2); u = (x - i)[..., None]; a, b, c, d = Q[i], Q[i + 1], Q[i + 2], Q[i + 3]
        return .5 * (2 * b + (c - a) * u + (2 * a - 5 * b + 4 * c - d) * u**2 + (3 * b - a - 3 * c + d) * u**3)
    return f

def seg_dist(P, E):
    """distance of points P (..., 3) to the polyline E (k, 3)"""
    a, b = E[:-1], E[1:]; ab = b - a; L2 = np.maximum((ab * ab).sum(1), 1e-18); q = P.reshape(-1, 3); best = np.full(len(q), 1e9)
    for i in range(0, len(q), 4096):
        d = q[i:i + 4096, None] - a[None]; u = np.clip((d * ab[None]).sum(2) / L2, 0, 1); best[i:i + 4096] = np.sqrt((((d - ab[None] * u[..., None]) ** 2).sum(2)).min(1))
    return best.reshape(P.shape[:-1])

class Patch:
    """F plus everything the smith and the painter want to know about it: signed normals, arc lengths, distance to each edge."""
    def __init__(self, F, shape=None, closed=False, m=None):
        self.F, self.shape, self.closed = F, shape, closed; self.AB = getattr(F, 'AB', lambda s, t: (s, t))
        if m is None:                                                                                          # table resolution about 5 mm, never coarser than 33 x 17
            q = F(*np.meshgrid(np.linspace(0, 1, 13), np.linspace(0, 1, 5)), 0.0); odd = lambda x: int(x) // 2 * 2 + 1; m = (odd(np.clip(np.linalg.norm(np.diff(q, axis=1), axis=2).sum(1).max() / .0050, 33, 101)), odd(np.clip(np.linalg.norm(np.diff(q, axis=0), axis=2).sum(0).max() / .0050, 17, 61)))
        self.gs, self.gt = np.linspace(0, 1, m[0]), np.linspace(0, 1, m[1]); S, T = np.meshgrid(self.gs, self.gt); self.sg = 1.0
        N = self.normal0(S, T); g = F(S, T, 1e-3) - F(S, T, 0.0); self.sg = 1.0 if np.sum(N * g) > 0 else -1.0
        P = self.P = self.point(S, T); self.ca = np.concatenate([np.zeros((m[1], 1)), np.cumsum(np.linalg.norm(np.diff(P, axis=1), axis=2), 1)], 1)
        self.cb = np.concatenate([np.zeros((1, m[0])), np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=2), 0)], 0); self.La, self.Lb = float(self.ca[:, -1].max()), float(self.cb[-1].max())
        self._D = None
    def flat(self, start, limit=1.30):
        """a chart without shear: as rigid as possible, from the first guess start(S, T) -> u, v. None if the guess is good enough. The seam of a closed plate stays open"""
        pick = lambda n, k: np.unique(np.round(np.linspace(0, n - 1, min(n, k))).astype(int)); i, j = pick(len(self.gs), 73 if self.closed else 65), pick(len(self.gt), 13); X = self.P[np.ix_(j, i)]; nt, ns = X.shape[:2]; S, T = np.meshgrid(self.gs[i], self.gt[j]); U = np.stack(start(S, T), -1).reshape(-1, 2).astype(float); X = X.reshape(-1, 3); q = np.arange(nt * ns).reshape(nt, ns)
        t = np.concatenate([np.stack([q[:-1, :-1], q[:-1, 1:], q[1:, 1:]], -1).reshape(-1, 3), np.stack([q[:-1, :-1], q[1:, 1:], q[1:, :-1]], -1).reshape(-1, 3)]); e1, e2 = X[t[:, 1]] - X[t[:, 0]], X[t[:, 2]] - X[t[:, 0]]; a = np.maximum(np.linalg.norm(e1, axis=1), 1e-7); y = (e2 * e1).sum(1) / a; h = np.sqrt(np.maximum((e2 * e2).sum(1) - y * y, 1e-14)); L2 = np.zeros((len(t), 3, 2)); L2[:, 1, 0] = a; L2[:, 2, 0], L2[:, 2, 1] = y, h
        def stretch(U): D = np.stack([L2[:, 1], L2[:, 2]], 2); J = np.stack([U[t[:, 1]] - U[t[:, 0]], U[t[:, 2]] - U[t[:, 0]]], 2) @ np.linalg.inv(D); s = np.linalg.svd(J, compute_uv=False); w = a * h; return float((np.clip(s[:, 0] / np.maximum(s[:, 1], 1e-6), 1, 20) * w).sum() / w.sum()), J
        s0, J = stretch(U)
        if s0 < limit: return None
        N = len(X); A = np.zeros((N, N)); cot = []
        for k in range(3): o, b, c = (k + 1) % 3, (k + 2) % 3, k; p, r = L2[:, o] - L2[:, c], L2[:, b] - L2[:, c]; w = np.clip((p * r).sum(1) / np.maximum(np.abs(p[:, 0] * r[:, 1] - p[:, 1] * r[:, 0]), 1e-12), .02, 20); cot.append(w); np.add.at(A, (t[:, o], t[:, b]), -w); np.add.at(A, (t[:, b], t[:, o]), -w)
        A[np.arange(N), np.arange(N)] -= A.sum(1); A += 1e-6 * np.trace(A) / N; Ai = np.linalg.inv(A)
        for _ in range(60):
            c, s = J[:, 0, 0] + J[:, 1, 1], J[:, 1, 0] - J[:, 0, 1]; n = np.maximum(np.hypot(c, s), 1e-9); c, s = c / n, s / n; R = np.stack([np.stack([c, -s], 1), np.stack([s, c], 1)], 1); B = np.zeros((N, 2))
            for k in range(3): o, b = (k + 1) % 3, (k + 2) % 3; d = np.einsum('nij,nj->ni', R, L2[:, o] - L2[:, b]) * cot[k][:, None]; np.add.at(B, t[:, o], d); np.add.at(B, t[:, b], -d)
            U = Ai @ B; J = stretch(U)[1]
        s1 = stretch(U)[0]; flip = float((np.linalg.det(J) < 0).mean())
        if s1 > s0 or flip > .01: return None
        self.relaxed = (round(s0, 2), round(s1, 2)); G = U.reshape(nt, ns, 2); gs, gt = self.gs[i], self.gt[j]
        def at(S, T): x, y = np.interp(S, gs, np.arange(ns)), np.interp(T, gt, np.arange(nt)); c, r = np.minimum(x.astype(int), ns - 2), np.minimum(y.astype(int), nt - 2); fx, fy = (x - c)[..., None], (y - r)[..., None]; q = (G[r, c] * (1 - fx) + G[r, c + 1] * fx) * (1 - fy) + (G[r + 1, c] * (1 - fx) + G[r + 1, c + 1] * fx) * fy; return q[..., 0], q[..., 1]
        return at
    @property
    def D(self):
        """distance to each edge, computed on first use (spikes never ask)"""
        if self._D is None:
            P = self.P; E = {'b': P[0], 'B': P[-1]}
            if not self.closed: E.update(a=P[:, 0], A=P[:, -1])
            self._D = {k: seg_dist(P, e) for k, e in E.items()}
        return self._D
    def _n(self, fn, S, T, h=4e-4):
        T = np.maximum(T, 2e-3); S0, S1 = (S - h, S + h) if self.closed else (np.maximum(S - h, 0), np.minimum(S + h, 1)); T0, T1 = np.maximum(T - h, 0), np.minimum(T + h, 1)
        return unit(np.cross(fn(S1, T) - fn(S0, T), fn(S, T1) - fn(S, T0))) * self.sg
    def normal0(self, S, T): return self._n(self.F, S, T)
    def normal(self, S, T):
        if not self.shape: return self._n(self.F, S, T)
        N, N0 = self._n(self.point, S, T), self.normal0(S, T); q = np.sum(N * N0, -1) < .35                # in a sharp valley the raised surface folds over itself and the difference points backwards: look a little to both sides instead
        if q.any():
            S_, T_ = [np.broadcast_to(np.asarray(x, float), q.shape)[q] for x in (S, T)]; best = N0[q]
            for e in (.006, .012, .024):
                a, b = [self._n(self.point, np.clip(S_ + sg * e, 0, 1) if not self.closed else S_ + sg * e, T_) for sg in (-1, 1)]; m = unit(np.where((np.sum(a * N0[q], -1) > .35)[:, None], a, N0[q]) + np.where((np.sum(b * N0[q], -1) > .35)[:, None], b, N0[q])); good = (np.sum(a * N0[q], -1) > .35) & (np.sum(b * N0[q], -1) > .35); best = np.where(good[:, None], m, best)
                if good.all(): break
            N = N.copy(); N[q] = best
        return N
    def point(self, S, T, extra=0.0):
        S, T = np.broadcast_arrays(np.asarray(S, float), np.asarray(T, float)); P = self.F(S, T, 0.0)
        if self.shape is None and np.all(np.asarray(extra) == 0): return P
        A, B = self.AB(S, T); h = (self.shape(A, B, S, T) if self.shape else 0.0) + extra; return P + self.normal0(S, T) * (h + 0 * S)[..., None]
    def corners(self, S, T, Nv, eps=.05, deg=7.0):
        """normals for the corners of every quad of the grid: the smooth vertex normal, except where the surface has a crease: there each side keeps its own"""
        c = [(slice(None, -1), slice(None, -1)), (slice(None, -1), slice(1, None)), (slice(1, None), slice(1, None)), (slice(1, None), slice(None, -1))]; out = np.stack([Nv[k] for k in c], 2).reshape(-1, 4, 3); m = unit(out.mean(1)); q = np.nonzero((np.sum(out * m[:, None], 2) < math.cos(rad(deg * .9))).any(1))[0]
        if len(q):
            s4, t4 = np.stack([S[k] for k in c], 2).reshape(-1, 4)[q], np.stack([T[k] for k in c], 2).reshape(-1, 4)[q]; n = self.normal(lerp(s4, s4.mean(1, keepdims=True), eps), lerp(t4, t4.mean(1, keepdims=True), eps)); X = self.point(s4, t4); g = np.cross(X[:, 2] - X[:, 0], X[:, 3] - X[:, 1]); g = unit(g * np.where(np.sum(g * out[q].sum(1), -1) < 0, -1.0, 1.0)[:, None])[:, None]; n = np.where((np.sum(n * g, -1) < .80)[..., None], g, n); v = out[q]; ok = np.sum(n * v, -1) > math.cos(rad(deg)); n[ok] = v[ok]; out[q] = n
        return out
    def look(self, tab, S, T):
        x = np.clip(np.asarray(S, float), 0, 1) * (len(self.gs) - 1); y = np.clip(np.asarray(T, float), 0, 1) * (len(self.gt) - 1); i = np.minimum(x.astype(int), len(self.gs) - 2); j = np.minimum(y.astype(int), len(self.gt) - 2); u, v = x - i, y - j
        return (tab[j, i] * (1 - u) + tab[j, i + 1] * u) * (1 - v) + (tab[j + 1, i] * (1 - u) + tab[j + 1, i + 1] * u) * v
    def dist(self, S, T, edges='abAB'):
        d = np.full(np.broadcast(S, T).shape, 9.0)
        for e in edges:
            if e in self.D: d = np.minimum(d, self.look(self.D[e], S, T))
        return d

class Part:
    """One rigid (or weighted) piece. V vertices, faces as quads (n,4) with -1 for triangles, CN normals per corner."""
    def __init__(self, name, bone, mat='steel', style=None, patch=None, tex='plate', dens=1.0):
        self.name, self.bone, self.mat, self.style, self.patch, self.tex, self.dens = name, bone, mat, dict(style or {}), patch, tex, dens
        self.v, self.at, self.f, self.cn, self.fd, self.nv, self.isles, self.W = [], [], [], [], [], 0, 0, None; PARTS.append(self)
    def add(self, P, st=None, uv=None, kind=MAIN, edge=9.0, sides=None, strip=None, atlas=None, inlay=-9.0, isle=None):
        """append vertices, returns their indices. st = patch parameters, uv = metric coordinates for ornament, edge = distance to the border (negative on the bead),
        sides = distance to the left/right and to the top/bottom border, strip = metric coordinates centred on the plate, atlas = metric chart (default: uv)
        isle = number of the chart it belongs to (default: a new one)
        columns of .at: s t u v kind edge da db su sv au av inlay isle"""
        P = np.asarray(P, float); sh = P.shape[:-1]; P = P.reshape(-1, 3); k = len(P); A = np.zeros((k, 14)); A[:, 6:8] = 9; isle = self.isles if isle is None else isle; self.isles = max(self.isles, isle + 1); A[:, 13] = isle
        if st is not None: A[:, 0], A[:, 1] = np.ravel(np.broadcast_to(st[0], sh)), np.ravel(np.broadcast_to(st[1], sh))
        if uv is not None: A[:, 2], A[:, 3] = np.ravel(np.broadcast_to(uv[0], sh)), np.ravel(np.broadcast_to(uv[1], sh))
        A[:, 4] = kind; A[:, 5] = np.ravel(np.broadcast_to(edge, sh)); two = lambda x: np.stack([np.ravel(np.broadcast_to(q, sh)) for q in x], 1); A[:, 8:10] = two(strip) if strip is not None else A[:, 2:4]; A[:, 10:12] = two(atlas) if atlas is not None else A[:, 2:4]
        if sides is not None: A[:, 6:8] = two(sides)
        A[:, 12] = np.ravel(np.broadcast_to(inlay, sh))
        self.v.append(P); self.at.append(A); i = np.arange(self.nv, self.nv + k).reshape(sh); self.nv += k; return i
    def quads(self, idx, N, flip=False, wrap=False, cn=None, dup=False):
        """grid of vertex indices (rows, cols) + normals (rows, cols, 3) -> quads. cn = ready corner normals"""
        N = np.asarray(N, float); a, b, c, d = idx[:-1, :-1], idx[:-1, 1:], idx[1:, 1:], idx[1:, :-1]; q = np.stack([a, b, c, d], -1).reshape(-1, 4)
        if cn is not None: return self.raw(q, cn, flip, dup)
        n = np.stack([N[:-1, :-1], N[:-1, 1:], N[1:, 1:], N[1:, :-1]], -2).reshape(-1, 4, 3); self.raw(q, n, flip, dup)
        if wrap: self.quads(np.stack([idx[:, -1], idx[:, 0]], 1), np.stack([N[:, -1], N[:, 0]], 1), flip, dup=dup)
    def raw(self, q, n, flip=False, dup=False):
        q = np.asarray(q); self.fd.append(np.full(len(q), bool(dup))); n = np.asarray(n, float); self.f.append(q[:, ::-1] if flip else q); self.cn.append(n[:, ::-1] if flip else n)
    def fan(self, c, ring, nc, nr, flip=False, dup=False):
        self.fd.append(np.full(len(ring) - 1, bool(dup)))
        m = len(ring); q = np.stack([np.full(m - 1, c), ring[:-1], ring[1:], np.full(m - 1, -1)], 1); n = np.stack([np.tile(nc, (m - 1, 1)), nr[:-1], nr[1:], nr[1:]], 1)
        if flip: q[:, [1, 2]] = q[:, [2, 1]]; n[:, [1, 2]] = n[:, [2, 1]]
        self.f.append(q); self.cn.append(n)
    def orient(self):
        """turn every face so that its winding agrees with its normals, drop degenerate ones"""
        V = np.concatenate(self.v); f = np.concatenate(self.f); n = np.concatenate(self.cn); tri = f[:, 3] < 0; p = V[np.where(f < 0, f[:, :1], f)]
        g = np.where(tri[:, None], np.cross(p[:, 1] - p[:, 0], p[:, 2] - p[:, 0]), np.cross(p[:, 2] - p[:, 0], p[:, 3] - p[:, 1])); bad = np.sum(g * n[:, :3].mean(1), 1) < 0; q = bad & ~tri; f[q] = f[q][:, ::-1]; n[q] = n[q][:, ::-1]
        q = bad & tri; f[q] = f[q][:, [0, 2, 1, 3]]; n[q] = n[q][:, [0, 2, 1, 3]]; ok = np.linalg.norm(g, axis=1) > 1e-12; self.f, self.cn, self.fd = [f[ok]], [n[ok]], [np.concatenate(self.fd)[ok]]; self.v, self.at = [V], [np.concatenate(self.at)]; return self
    @property
    def tris(self): f = np.concatenate(self.f); return int((2 - (f[:, 3] < 0)).sum())
    def xform(self, M, t=(0, 0, 0)):
        M = np.asarray(M, float); t = np.asarray(t, float); self.v = [v @ M.T + t for v in self.v]; IT = np.linalg.inv(M).T; self.cn = [unit(n @ IT.T) for n in self.cn]
        if np.linalg.det(M) < 0: self.f = [np.where((f[:, 3:] < 0), f[:, [0, 2, 1, 3]], f[:, ::-1]) for f in self.f]; self.cn = [np.where((f[:, 3:, None] < 0), n[:, [0, 2, 1, 3]], n[:, ::-1]) for f, n in zip(self.f, self.cn)]
        p = self.patch
        if p is not None:
            q = object.__new__(Patch); q.__dict__.update(p.__dict__); q.xf = (M @ p.xf[0], M @ p.xf[1] + t) if hasattr(p, 'xf') else (M, t); self.patch = q
        return self
    def copy(self, name=None, bone=None):
        q = object.__new__(Part); q.__dict__.update(self.__dict__); q.style = dict(self.style); q.v, q.at, q.f, q.cn, q.fd = list(self.v), list(self.at), list(self.f), list(self.cn), list(self.fd); q.name = name or self.name; q.bone = bone or self.bone
        if self.W is not None: q.W = {k: w.copy() for k, w in self.W.items()}
        PARTS.append(q); return q

swap = lambda n: n[:-2] + ('_r' if n.endswith('_l') else '_l') if n[-2:] in ('_l', '_r') else n
def mirrored(parts, **style):
    out = []
    for p in list(parts):
        q = p.copy(p.name.replace('.L', '.R'), swap(p.bone)); q.xform(np.diag([-1., 1, 1])); q.style.update(style); q.style['mirror'] = not q.style.get('mirror', False)
        if q.W is not None: q.W = {swap(k): w for k, w in q.W.items()}
        out.append(q)
    return out

# ---------------------------------------------------------------------------------------------------------------- plates
def bead_ring(X, N, O, r, sink, seg, a0=160.0, a1=-95.0):
    th = rad(np.linspace(a0, a1, seg + 1)); dirs = np.cos(th)[:, None, None] * O[None] + np.sin(th)[:, None, None] * N[None]; return X[None] + dirs * np.reshape(r, (1, -1, 1)) - N[None] * np.reshape(sink, (1, -1, 1)), dirs, th

def sheet(name, F, bone, n=(33, 17), shape=None, band=0.0, band_h=.0014, band_edges='abAB', rim=.003, rim_seg=4, rim_edges='abAB', hem=0.0, hem_edges='', closed=False, inner=None, th=.0042, mat='steel', style=None,
          ks=(), kt=(), nick=None, tex='plate', dens=1.0, step=.0009, taper=None, fine=None, inlay=None):
    """A solid plate from F(s, t, off). band = raised border width, rim = bead radius along rim_edges, hem = plain cut edge of that thickness along hem_edges,
    inner = coarse inner shell ('lining' | 'iron'), ks/kt = extra grid lines as (position, half width in metres), nick = function (S, T) -> (S, T) that eats into the edges.
    fine = extra relief (a, b, s, t) that only the sculpt gets, inlay = (a, b, s, t) -> signed distance in metres to the gilded drawing (positive inside)."""
    if nick is not None:
        F0 = F; AB0 = getattr(F, 'AB', lambda s, t: (s, t))
        def F(s, t, o=0.0): s, t = nick(*np.broadcast_arrays(np.asarray(s, float), np.asarray(t, float))); return F0(s, t, o)
        F.AB = lambda s, t: AB0(*nick(*np.broadcast_arrays(np.asarray(s, float), np.asarray(t, float))))
    band = band * (1.22 if band > .008 else 1.1)                                                        # gilded borders have to carry across the arena
    p = Patch(F, shape, closed); q = Part(name, bone, mat, style, p, tex, dens); q.style.update(bite=getattr(nick, 'pts', None), band=band, band_edges=band_edges, band_h=band_h, rim=rim, rim_edges=rim_edges, La=p.La, Lb=p.Lb)
    # ---- how the plate is laid flat: narrow fans are cut into strips, compact ones are unrolled like a cone, so that nothing on them is sheared
    rowL, rowV = p.ca[:, -1], p.cb[:, p.cb.shape[1] // 2]; slope, foot = np.polyfit(rowV, rowL, 1); shear = abs(slope) / 2; cone = shear > .30 and p.La / p.Lb < 6.5; inner_ks = list(ks)
    cuts = [round(i / m, 4) for m in [int(min(math.ceil(shear / .42), 8))] for i in range(1, m)] if closed and shear > .42 and not cone else []; ks = list(ks) + [(c, 0) for c in cuts]
    def flat(S, T, U, Vv):
        if not cone: return U, Vv
        th_ = min(abs(slope), 6.0); L = np.maximum(np.interp(T, p.gt, rowL), 1e-6); f = U / L * th_; ro = np.maximum((foot + slope * Vv) / abs(slope), 0); return ro * np.sin(f), -np.sign(slope) * -1 * ro * np.cos(f)
    if not cuts:
        better = p.flat(lambda S, T: flat(S, T, p.look(p.ca, S, T) - p.look(p.ca, .5 + 0 * S, T), p.look(p.cb, S, T)))
        if better: flat = lambda S, T, U, Vv: better(S, T); print(f'  chart of {name} relaxed, anisotropy {p.relaxed[0]} -> {p.relaxed[1]}')
    side_ = [bool(band) and e in band_edges and not closed for e in 'aA']; middle = (n[0] - 2 - 2 * side_[0] - 3 * side_[1]) % 2 == 1                          # the grid as written has a line in the middle, where most plates have their ridge
    if FINER > 1 and not DENSE and middle and all(abs(c - .5) > .004 for c, _ in ks): ks = list(ks) + [(.5, 0)]
    if DENSE: n = (int(np.clip(p.La / DENSE, n[0], 700)), int(np.clip(p.Lb / DENSE, n[1], 700))); rim_seg = max(rim_seg * 2, 9)
    elif FINER > 1: c_ = next((k for rx, k in CURVED if re.match(rx, name)), 1); n = tuple(int(round((x - 1) * FINER * c)) + 1 for x, c in zip(n, (c_, 1))); rim_seg = max(rim_seg, 4 if rim > .0025 else 3)      # a bead is seven millimetres thick: triangles go along it, not around it
    # ---- nominal grid: border knots in metres, the rest in fractions
    def knots(cnt, lo, hi, extra, L):
        k = [('lo', 0.0)] + ([('lo', band - step), ('lo', band + step)] if lo else []); e = [('hi', band + step), ('hi', band - step)] if hi else []; m = max(cnt - len(k) - len(e) - 1, 1); mid = list((np.arange(m) + 1) / (m + 1)); w0 = 1 / (m + 1)
        own = []
        for c, hw in extra:
            for x in ([c - hw / L, c, c + hw / L] if hw else [c]): own += [x] if all(abs(x - y) > .0028 for y in own) else []
        mid = [x for x in mid if all(abs(x - y) > .55 * w0 for y in own)] + own; return k + [('mid', x) for x in sorted(mid)] + e + [('hi', 0.0)]
    bs = {e: bool(band) and e in band_edges for e in 'abAB'}
    if closed: bs['a'] = bs['A'] = False
    Ks, Kt = knots(n[0], bs['a'], bs['A'], ks, p.La), knots(n[1], bs['b'], bs['B'], kt, p.Lb)
    def place(K, D0, D1, g, other, axis):
        """actual parameter of each knot along one axis, given the parameter on the other axis (array)"""
        full = other
        if DENSE and len(other) > 65: other = np.linspace(0, 1, 65)
        m = len(other); out = np.zeros((len(K), m)); lo = np.zeros(m); hi = np.ones(m); half = len(g) // 2 + 1
        G, O = np.meshgrid(g, other); row = lambda D: p.look(D, G, O) if axis == 0 else p.look(D, O, G); tab = [np.maximum.accumulate(row(D)[:, ::sg][:, :half], 1) if D is not None else None for D, sg in ((D0, 1), (D1, -1))]
        def at(end, w): r = np.array([min(np.interp(w, d, g[:half]), .44) for d in tab[end]]); return 1 - r if end else r
        if any(k[0] == 'lo' and k[1] > 0 for k in K): lo = at(0, band + step)
        if any(k[0] == 'hi' and k[1] > 0 for k in K): hi = at(1, band + step)
        for i, (kind, x) in enumerate(K): out[i] = lo + (hi - lo) * x if kind == 'mid' else (0 if x == 0 else at(0, x)) if kind == 'lo' else (1 if x == 0 else at(1, x))
        if len(full) != m: q = full * (m - 1); i = np.minimum(q.astype(int), m - 2); f = q - i; out = out[:, i] * (1 - f) + out[:, i + 1] * f
        return out
    nom_t = np.array([x if k == 'mid' else (0.0 if x == 0 else min((x) / p.Lb, .4)) if k == 'lo' else (1.0 if x == 0 else 1 - min(x / p.Lb, .4)) for k, x in Kt])
    S = place(Ks, p.D.get('a'), p.D.get('A'), p.gs, nom_t, 0).T if not closed else np.tile(np.array([0.0] + [x for k, x in Ks if k == 'mid'] + [1.0]), (len(Kt), 1))
    T = place(Kt, p.D['b'], p.D['B'], p.gt, S[len(Kt) // 2], 1) if (bs['b'] or bs['B']) else np.tile(nom_t[:, None], (1, S.shape[1]))
    d = p.dist(S, T, band_edges); hb = band_h * (1 - smooth(band - step, band + step, d)) if band else 0 * S
    if DENSE:
        def gn(X):
            du = np.concatenate([X[:, 1:2] - X[:, -2:-1], X[:, 2:] - X[:, :-2], X[:, 1:2] - X[:, -2:-1]], 1) if closed else np.gradient(X, axis=1)
            return unit(np.cross(du, np.gradient(X, axis=0))) * p.sg
        A_, B_ = p.AB(S, T); P = p.F(S, T, 0.0); h_ = (shape(A_, B_, S, T) if shape else 0.0) + (fine(A_, B_, S, T) if fine else 0.0) + hb; P = P + gn(P) * (h_ + 0 * S)[..., None]; N = gn(P)
    else: P = p.point(S, T, hb); N = p.normal(S, T)
    U = p.look(p.ca, S, T) - p.look(p.ca, .5 + 0 * S, T); Vv = p.look(p.cb, S, T)
    be = ''.join(e for e in 'abAB' if (band and e in band_edges) or (rim > 0 and e in rim_edges)) or 'abAB'; ED = p.dist(S, T, be); bd = band_edges if band else be; DA, DB = [p.dist(S, T, ''.join(e for e in q if e in bd)) for q in ('aA', 'bB')]; SV = Vv - p.Lb / 2                                     # ornament follows the borders that have a band
    nt, ns = S.shape; UV2 = np.stack(flat(S, T, U, Vv), -1); INK = np.broadcast_to(np.asarray(inlay(*p.AB(S, T), S, T) if inlay else -9.0, float), S.shape); cols = [0] + [int(np.argmin(np.abs(S[0] - c))) for c in cuts] + [ns - 1]; strips = []
    for k_, (c0, c1) in enumerate(zip(cols[:-1], cols[1:])):
        g = (slice(None), slice(c0, c1 + 1)); u_, v_ = UV2[g][..., 0], UV2[g][..., 1]
        if cuts: m_ = np.full((nt, 1), (S[0, c0] + S[0, c1]) / 2); u_ = u_ - (p.look(p.ca, m_, T[:, :1]) - p.look(p.ca, .5 + 0 * m_, T[:, :1]))
        strips.append((c0, c1, u_ - UV2[g][..., 0])); q.quads(q.add(P[g], (S[g], T[g]), (U[g], Vv[g]), MAIN, ED[g], (DA[g], DB[g]), (U[g], SV[g]), (u_, v_), INK[g], isle=k_), N[g], cn=None if DENSE else p.corners(S[g], T[g], N[g]))
    gu = np.zeros((nt, ns, 2)); gu[0] += unit(UV2[0] - UV2[1]); gu[-1] += unit(UV2[-1] - UV2[-2]); gu[:, 0] += unit(UV2[:, 0] - UV2[:, 1]) * (0 if closed else 1); gu[:, -1] += unit(UV2[:, -1] - UV2[:, -2]) * (0 if closed else 1); gu = unit(gu)
    # ---- rim
    loops = {'b': [(0, i) for i in range(ns)], 'A': [(j, ns - 1) for j in range(nt)], 'B': [(nt - 1, i) for i in range(ns - 1, -1, -1)], 'a': [(j, 0) for j in range(nt - 1, -1, -1)]}
    gr = np.zeros((nt, ns, 3)); gr[0] += unit(P[0] - P[1]); gr[-1] += unit(P[-1] - P[-2]); gr[:, 0] += unit(P[:, 0] - P[:, 1]) * (0 if closed else 1); gr[:, -1] += unit(P[:, -1] - P[:, -2]) * (0 if closed else 1)
    def runs(edges):
        order = [e for e in 'bABa' if e in edges and not (closed and e in 'aA')]
        if closed: return [(loops[e], False) for e in order]
        if len(order) == 4: return [(loops['b'] + loops['A'][1:] + loops['B'][1:] + loops['a'][1:-1], True)]
        rs = []; ring = 'bABa'; used = set()
        for e in order:
            if e in used or ring[ring.index(e) - 1] in order: continue
            L = []; k = ring.index(e)
            while ring[k % 4] in order and ring[k % 4] not in used: L += loops[ring[k % 4]][(1 if L else 0):]; used.add(ring[k % 4]); k += 1
            rs.append((L, False))
        return rs
    def border(L, cyc):
        j, i = np.array(L).T; X, NN, G = P[j, i], N[j, i], gr[j, i]; e = unit(np.roll(X, -1, 0) - np.roll(X, 1, 0)) if cyc else unit(np.gradient(X, axis=0))
        if closed: e[0] = e[-1] = unit(X[1] - X[-2])
        O = np.cross(e, NN); O = unit(O * np.sign(np.sum(O * G, 1, keepdims=True) + 1e-12)); l = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(X, axis=0), axis=1))]); return j, i, X, NN, O, l
    if rim > 0 and rim_edges:
        for L, cyc in runs(rim_edges):
            j, i, X, NN, O, l = border(L, cyc); r = np.full(len(X), rim) * (taper(S[j, i], T[j, i]) if taper else 1.0); R, dirs, tha = bead_ring(X, NN, O, r, r * .34, rim_seg)
            arc = (tha[0] - tha)[:, None] * rim
            for k_, (c0, c1, du) in enumerate(strips):                                               # the bead belongs to the strip it runs along
                h = np.nonzero((i >= c0) & (i <= c1))[0]; ju, iu = j[h], i[h]; k = q.add(R[:, h], (S[ju, iu][None], T[ju, iu][None]), (l[h][None], arc), RIM, -arc, (DA[ju, iu][None], DB[ju, iu][None]), (U[ju, iu][None], SV[ju, iu][None]), [UV2[ju, iu, 0][None] + du[ju, iu - c0][None] + gu[ju, iu, 0][None] * arc * .8, UV2[ju, iu, 1][None] + gu[ju, iu, 1][None] * arc * .8], isle=k_); q.quads(k, dirs[:, h], wrap=cyc)
    if hem > 0 and hem_edges:
        for L, cyc in runs(hem_edges):
            j, i, X, NN, O, l = border(L, cyc); c = hem * .28; R = np.stack([X, X + O * c - NN * c, X + O * c - NN * (hem - c), X - NN * hem]); nn = np.stack([unit(NN + O * .5), unit(O + NN * .5), unit(O - NN * .5), unit(O - NN)])
            arc = np.array([0, c * 1.4, hem - c * .6, hem])[:, None]; k = q.add(R, (S[j, i][None], T[j, i][None]), (l[None], arc), RIM, -arc, (DA[j, i][None], DB[j, i][None]), (U[j, i][None], SV[j, i][None]), [UV2[j, i, c_][None] + gu[j, i, c_][None] * arc * .8 for c_ in (0, 1)], isle=0); q.quads(k, nn, wrap=cyc)
    # ---- inner shell
    if inner:
        ms, mt = (max(n[0] // 5, 9), max(n[1] // 5, 5)) if DENSE else (max((n[0] + 1) // 2, 5), max((n[1] + 1) // 2, 3)); s1, t1 = np.linspace(0, 1, ms), np.linspace(0, 1, mt)
        if not DENSE: rid = [c for c, _ in inner_ks]; s1 = np.array(sorted([x for x in s1 if x in (0, 1) or min([abs(x - c) for c in rid] + [9]) > .45 / (ms - 1)] + rid))
        S1, T1 = np.meshgrid(s1, t1); lift = np.ones_like(S1); lift[0] = lift[-1] = .12
        if not closed: lift[:, 0] = lift[:, -1] = .12
        q2 = Part(name + '_in', bone, 'iron' if inner == 'iron' else 'lining', dict(kind=inner), None, 'under', .5); N1 = p.normal0(S1, T1); P1 = p.F(S1, T1, 0.0) - N1 * (th * lift)[..., None]
        U1, V1 = p.look(p.ca, S1, T1) - p.look(p.ca, .5 + 0 * S1, T1), p.look(p.cb, S1, T1); k = q2.add(P1, (S1, T1), (U1, V1), INNER, atlas=flat(S1, T1, U1, V1)); q2.quads(k, -N1)
    return q

def lame_set(name, S, a, bs, bones, off=.008, lift=.0035, flare=.004, over=.35, **k):
    """articulated strips. bs = list of (b0, b1) from the topmost (outermost layer) down. Each lies `lift` under the one before."""
    out = []; m = len(bs); bones = bones if isinstance(bones, (list, tuple)) else [bones] * m
    for i, (b0, b1) in enumerate(bs):
        o = lambda A, B, s, t, i=i: (off(A, B, s, t) if callable(off) else off) + (m - 1 - i) * lift + flare * smooth(.35, 1.0, t)
        kk = {x: (y(i) if callable(y) and x in ('shape_i', 'style_i', 'n_i', 'mat_i') else y) for x, y in k.items()}; kk = {x.replace('_i', ''): y for x, y in kk.items()}
        out.append(sheet(f'{name}_{i + 1}', surf(S, a(i) if callable(a) else a, (b0, b1), o), bones[i], **kk))
    return out

# ---------------------------------------------------------------------------------------------------------------- spikes
def collar_only(style): return bool((style or {}).get('plain'))
def spike(name, base, dirn, bend, L, r, bone, flat=.72, edge=.30, seg=8, rings=7, collar=1.6, sink=.004, up=None, twist=0.0, broken=None, seed=0, mat='steel', style=None, fat=.0, tipr=.0009, tex='plate', dens=1.0, rivets=3, collar_h=.5, power=1.2, root=None, foot=.30, seat=None, kink=None):
    """Forged thorn: curved, tapered, lens to diamond section with four edges, trumpet foot in a riveted collar.
    dirn = start direction, bend = vector added at the tip (in units of L), flat = width across / width along the bend, edge = 0 sharp diamond .. 1 round, broken = 0..1 snapped off there, root = (vector, length): the foot dives into the plate it is forged from, foot = how much it flares there,
    seat = seat_on(...) of the plate it stands on: neither foot nor collar reach through to the inside of that plate, kink = (t, vector): a blow has bent it there."""
    base, d = np.asarray(base, float), unit(np.asarray(dirn, float)); bend = np.asarray(bend, float); rng = np.random.default_rng(seed + 17)
    p0 = base - d * sink; side = np.cross(d, bend); side = np.cross(d, [0, 0, 1]) if np.linalg.norm(side) < 1e-6 else side; side = unit(side); te = broken or 1.0
    jag = rng.uniform(-1, 1, 5); wob = rng.uniform(-1, 1, 6)
    kt, kv = (kink[0], np.asarray(kink[1], float)) if kink else (0., np.zeros(3)); knee = lambda t: .030 * np.logaddexp(0, (t - kt) / .030); lean_ = lambda t: 1 / (1 + np.exp(-(t - kt) / .030))
    def axis(t): t = np.asarray(t, float)[..., None]; return p0 + d * (L * t) + bend * (L * t * t) + kv * (L * knee(t))
    def F(s, t, o=0.0):
        s, t = np.broadcast_arrays(np.asarray(s, float), np.asarray(t, float)); a = 2 * math.pi * s; tt = t * te
        if broken: tt = tt + (.035 * (np.sin(a * 2 + jag[0] * 3) * jag[1] + np.sin(a * 3 + jag[2] * 3) * jag[3]) + .02 * np.sin(a * 5)) * smooth(.75, 1, t)
        T = unit(d + bend * (2 * tt)[..., None] + kv * lean_(tt)[..., None]); X = unit(np.cross(T, side)); Y = np.cross(T, X); tw = rad(twist) * tt; X, Y = X * np.cos(tw)[..., None] + Y * np.sin(tw)[..., None], Y * np.cos(tw)[..., None] - X * np.sin(tw)[..., None]
        R = r * ((1 - np.clip(tt, 0, 1)) ** power * (1 + fat * np.sin(np.clip(tt, 0, 1) * math.pi)) * (1 + .035 * np.sin(tt * 19 + wob[0] * 3) * wob[1]) + foot * np.exp(-tt * L / (r * .55))) + tipr
        c, q = np.cos(a), np.sin(a); rd = np.clip(edge + (1 - edge) * np.exp(-tt * L / (r * .8)), 0, 1); k = (1 - rd) / (np.abs(c) + np.abs(q / flat)) + rd / np.sqrt(c * c + (q / flat) ** 2); return axis(tt) + (X * c[..., None] + Y * q[..., None]) * (R * k + o)[..., None] + (0 if root is None else np.asarray(root[0], float) * (1 - smooth(0, root[1], tt * L))[..., None])
    slim = seg == 8 and edge <= .13 and not broken; seg = (12 if slim else 10) if r > .0190 and seg == 8 else seg; cs = int(np.clip(round(2 * math.pi * r * collar / .0105), 8, 16))                    # big thorns and their feet stay round in close-ups
    if DENSE: seg, rings = int(np.clip(2 * math.pi * r / DENSE, seg * 3, 64)), int(np.clip(L / DENSE, rings * 3, 160))
    elif FINER > 1: seg, rings, cs = up4(seg), int(round(rings * FINER)), int(np.clip(round(2 * math.pi * r * collar / .0052), 12, 28))
    p = Patch(F, None, True, (49, 33)); q = Part(name, bone, mat, {**dict(kind='spike', L=L, r=r), **(style or {})}, p, tex, dens); s = np.linspace(0, 1, seg + 1); t = np.linspace(0, 1, rings + 1) ** 1.25; S, T = np.meshgrid(s, t)
    P = F(S, T); N = p.normal(S, T); N[:, -1] = N[:, 0]
    if seat is not None: P = seat(P, .0030)
    if DENSE and not collar_only(style):                                                             # chasing: a sunken flame with a rib in every gilded ray, a fuller down the flanks of a thorn
        tt = T * te; w = r * flat * ((1 - np.clip(tt, 0, 1)) ** power + .06); a_ = 2 * math.pi * S; c_, q_ = np.abs(np.cos(a_)), np.abs(np.sin(a_)); wide, thin = (q_, c_) if flat > 1 else (c_, q_); f_ = flat if flat > 1 else 1 / flat; v_ = wide / np.maximum(thin * f_ + wide, 1e-6); w = w if flat > 1 else w / flat
        if (style or {}).get('kind') == 'ray': u_ = np.clip((tt - .10) / .74, 0, 1); d_ = np.minimum((.66 * (1 - u_) ** .55 * smooth(-.02, .06, u_ + .0 * tt) - v_) * w, (tt - .09) * L); rel = -.0011 * smooth(0, .0011, d_) + .0013 * keel(v_, .26, .10) * smooth(.0005, .0030, d_) + .00009 * np.sin(tt * L / .0060 * 2 * math.pi) * smooth(-.0002, -.0012, d_) * smooth(.95, .80, tt)
        else: rel = -.0010 * np.minimum(w / .012, 1.2) * smooth(.30, .0, np.abs(v_ - .42)) * smooth(.03, .14, tt) * smooth(.78, .50, tt)
        P = P + N * rel[..., None]; du = np.concatenate([P[:, 1:2] - P[:, -2:-1], P[:, 2:] - P[:, :-2], P[:, 1:2] - P[:, -2:-1]], 1); N2 = unit(np.cross(du, np.gradient(P, axis=0))); N = N2 * np.sign(np.sum(N2 * N, -1, keepdims=True) + 1e-9)
    per = np.percentile(np.linalg.norm(np.diff(F(*np.meshgrid(np.linspace(0, 1, 41), np.linspace(0, 1, 12) ** 1.25)), axis=1), axis=2).sum(1), 62); k = q.add(P, (S, T), (S * 2 * math.pi * r, T * L), MAIN, atlas=((S - .5) * per, T * L * te)); tipn = unit(d + bend * 2 * te + kv * lean_(te))
    if DENSE or not slim: q.quads(k, N, cn=None if DENSE else p.corners(S, T, N, .08, 9)); top = slice(None)
    else:                                                                                            # above the round foot the section is a diamond: its four edges are enough
        h = seg // 4; top = slice(None, None, h); round_ = edge + (1 - edge) * np.exp(-t * L / (r * .8)); j = int(np.clip(np.argmax(round_ < .27), 1, rings - 1)); C4 = p.corners(S, T, N, .08, 9).reshape(rings, seg, 4, 3); q.quads(k[:j], N[:j], cn=C4[:j - 1].reshape(-1, 4, 3)) if j > 1 else None
        for i in range(0, seg, h):
            a, b, m = k[j - 1, i:i + h + 1], k[j, i], h // 2; e = k[j, i + h]; ca = np.concatenate([C4[j - 1, i:i + h, 0], C4[j - 1, i + h - 1:i + h, 1]]); nb, ne = C4[j - 1, i, 3], C4[j - 1, i + h - 1, 2]
            f3 = [(a[g], a[g + 1], b, -1) for g in range(m)] + [(a[m], e, b, -1)] + [(a[g], a[g + 1], e, -1) for g in range(m, h)]; n3 = [(ca[g], ca[g + 1], nb, nb) for g in range(m)] + [(ca[m], ne, nb, nb)] + [(ca[g], ca[g + 1], ne, ne) for g in range(m, h)]; q.raw(np.array(f3), np.array(n3))
        q.quads(k[j:, top], N[j:, top], cn=p.corners(S[j:, top], T[j:, top], N[j:, top], .08, 9)) if j < rings else None
    c = q.add((P[-1, :-1].mean(0) + tipn * (0 if broken else tipr * 1.5) - tipn * (r * .12 if broken else 0))[None], ([.5], [1.0]), ([0], [L]), CAP if broken else MAIN, atlas=([0], [L * te + (0 if broken else r * .1)]), isle=1 if broken else 0)[0]
    if broken: rb = np.linalg.norm(P[-1] - P[-1, :-1].mean(0), axis=1); aa = S[-1] * 2 * math.pi; q.at[-1][:, 10:12] = 0; ring = q.add(P[-1], (S[-1], T[-1]), (S[-1] * 6.28 * r, L + 0 * S[-1]), CAP, atlas=(np.cos(aa) * rb, np.sin(aa) * rb), isle=1); q.fan(c, ring, tipn, np.tile(tipn, (seg + 1, 1)))
    else: q.fan(c, k[-1, top], tipn, N[-1, top])
    out = [q]
    if collar: out.append(collar_ring(name + '_col', base, d if up is None else unit(np.asarray(up, float)), unit(np.cross(d, side)), r * 1.18, r * collar, r * collar_h, bone, flat, cs, tex=tex, rivets=rivets, seed=seed, style=style, seat=seat, exact=True))
    return out

def seat_on(patch, c, n):
    """lifts points that lie too deep in a plate, measured along n from c: function (P, depth) -> P"""
    c, n = np.asarray(c, float), unit(np.asarray(n, float)); G = patch.P.reshape(-1, 3) - c; hg = G @ n; G = G - hg[:, None] * n; k = (G * G).sum(1) < .09 ** 2; G, hg = G[k], hg[k]
    def height(P):
        q = (P - c).reshape(-1, 3); q = q - (q @ n)[:, None] * n; out, near = np.empty(len(q)), np.empty(len(q))
        for i in range(0, len(q), 2000): D = ((q[i:i + 2000, None] - G[None]) ** 2).sum(-1); j = np.argpartition(D, 5, 1)[:, :6]; w = 1 / (np.take_along_axis(D, j, 1) + 4e-7); out[i:i + 2000] = (hg[j] * w).sum(1) / w.sum(1); near[i:i + 2000] = np.sqrt(D.min(1))
        return out.reshape(P.shape[:-1]), near.reshape(P.shape[:-1])
    def lift(P, depth): return P + n * np.maximum(height(P)[0] - depth - (P - c) @ n, 0)[..., None]
    lift.height = height; return lift

def collar_ring(name, c, n, x, r0, r1, h, bone, flat=1.0, seg=10, mat='gold', tex='plate', rivets=3, seed=0, style=None, seat=None, exact=False):
    """forged foot plate of a spike: stepped ring that sits on the plate. No two are alike: a smith made them, not a lathe"""
    seg = seg if exact else up4(seg); wild = np.random.default_rng(int(seed) * 7 + 5); f2, f3, f5 = wild.uniform(0, 2 * math.pi, 3); odd = 1.0 if rivets else .35
    wob = lambda a: 1 + odd * (.030 * np.sin(2 * a + f2) + .020 * np.sin(3 * a + f3) + .010 * np.sin(5 * a + f5)); tilt = lambda a: 1 + odd * (.09 * np.sin(a + f3) + .05 * np.sin(3 * a + f2))
    c, n = np.asarray(c, float), unit(np.asarray(n, float)); x = unit(np.asarray(x, float) - n * np.dot(x, n)); y = np.cross(n, x); fl = 1 - (1 - flat) * .55
    prof = [(r1 * 1.02, -h * .9), (r1, h * .20), (r1 * .93, h * .36), (lerp(r1, r0, .55), h * .50), (lerp(r1, r0, .75), h * .95), (r0 * .92, h * 1.02)] + ([(r0 * .56, h * .42)] if exact else []); prof = np.array(prof)                    # the last step dives down to the thorn: no hollow where it leans away from its collar
    def F(s, t, o=0.0):
        s, t = np.broadcast_arrays(np.asarray(s, float), np.asarray(t, float)); a = 2 * math.pi * s; u = t * (len(prof) - 1); i = np.minimum(u.astype(int), len(prof) - 2); f = (u - i)[..., None]; rh = prof[i] * (1 - f) + prof[i + 1] * f; rh = np.stack([rh[..., 0] * lerp(1, wob(a), np.clip((rh[..., 0] - r0) / max(r1 - r0, 1e-6), 0, 1)), rh[..., 1] * np.where(rh[..., 1] > 0, tilt(a), 1)], -1)
        if seat is not None:                                                                                 # follows the plate all round, except where it stands out over its edge
            hp, near = seat.height(c + (x * np.cos(a)[..., None] + y * (np.sin(a) * fl)[..., None]) * (prof[0, 0] * wob(a))[..., None]); rh[..., 1] += np.where(i == 0, 1 - f[..., 0], 0) * (np.clip(hp - .0030, -h * lerp(1.7, .30, smooth(.0025, .0050, near)), .12 * h) - prof[0, 1])
        return c + (x * np.cos(a)[..., None] + y * (np.sin(a) * fl)[..., None]) * (rh[..., :1] + np.asarray(o)[..., None]) + n * (rh[..., 1:] + .7 * np.asarray(o)[..., None])
    q = Part(name, bone, mat, {**dict(kind='collar', r=r1), **(style or {})}, None, tex); s, t = np.linspace(0, 1, seg + 1), np.linspace(0, 1, len(prof))
    if DENSE: s, t = np.linspace(0, 1, int(np.clip(2 * math.pi * r1 / .0016, seg * 4, 110)) // seg * seg + 1), np.unique(np.concatenate([np.linspace(0, 1, 31), t]))
    S, T = np.meshgrid(s, t); P = F(S, T); dr = np.gradient(prof, axis=0); nn = unit(np.stack([-dr[:, 1], dr[:, 0]], 1)) * -1
    if DENSE and rivets:
        for g in (np.arange(rivets) + .5) / rivets * 2 * math.pi + seed:
            rr, rb = lerp(r1, r0, .34), max(r1 * .17, .0028); m = c + (x * math.cos(g) + y * math.sin(g) * fl) * rr + n * h * .40; e = P - m; e = np.linalg.norm(e - n * (e @ n)[..., None], axis=-1) / rb; P = P + n * (rb * .75 * np.sqrt(np.clip(1 - e * e, 0, 1)) - .0007 * np.exp(-((e - 1.12) / .10) ** 2))[..., None]
    if DENSE: du = np.concatenate([P[:, 1:2] - P[:, -2:-1], P[:, 2:] - P[:, :-2], P[:, 1:2] - P[:, -2:-1]], 1); N = unit(np.cross(du, np.gradient(P, axis=0))); N = N * np.sign(np.sum(N[len(t) // 2, 0] * n) + 1e-9)
    else: N = unit((x * np.cos(S * 2 * math.pi)[..., None] + y * np.sin(S * 2 * math.pi)[..., None]) * nn[:, None, :1] + n * nn[:, None, 1:])
    k = q.add(P, (S, T), (S * 2 * math.pi * r1, T * (r1 - r0 + h)), MAIN); q.quads(k, N); return q

# ------------------------------------------------------------------------------------------------------- small hardware
def crown_ink(x, y, a):
    """the device of his king: a crown of seven points. a = metres per unit (the crown is half a unit wide)"""
    x, y = np.asarray(x, float) / a, np.asarray(y, float) / a; c = np.abs(x); tooth = np.maximum(np.maximum(.27 - 3.4 * c, .15 - 3.2 * np.abs(c - .115)), .20 - 3.0 * np.abs(c - .225) + .3 * (c - .2)); d = np.minimum(np.minimum(tooth - y + .02, y + .19), .235 + .12 * (y + .1) - c) * .5
    return np.minimum(np.minimum(d, np.abs(y + .100) - .014), np.maximum(np.hypot(c - .115, y + .030), np.hypot(c, y + .02) * 0) - .020) * a

def boss(name, c, n, up, r, h, bone, ink=None, seg=20, rings=4, mat='steel', tex='plate', dens=1.3, style=None):
    """domed disc with a gilded drawing. ink(x, y) = signed distance in metres, x to his left, y up"""
    c, n = np.asarray(c, float), unit(np.asarray(n, float)); Y = np.asarray(up, float); Y = unit(Y - n * (Y @ n)); X = np.cross(Y, n)
    if DENSE: seg, rings = max(int(2 * math.pi * r / .0011), seg), max(int(r / .0008), rings)
    elif FINER > 1: seg, rings = up4(seg), rings + 1
    a, k = np.linspace(0, 2 * math.pi, seg + 1), np.sin(np.linspace(0, math.pi / 2, rings + 1)); k = np.linspace(0, 1, rings + 1) if DENSE else k; A, K = np.meshgrid(a, k); x, y = K * np.cos(A) * r, K * np.sin(A) * r; d = ink(x, y) if ink else -9 + 0 * x; z = h * np.sqrt(np.maximum(1 - (K * .97) ** 2, 0)) - .24 * h * (K > .999) + (roof(d, .0011, .0022) + .0009 * smooth(.0010, .0003, np.abs(K * r - .86 * r)) if DENSE and ink else 0)
    P = c + X * x[..., None] + Y * y[..., None] + n * z[..., None]; N = np.cross(np.gradient(P, axis=1), np.gradient(P, axis=0)); N = unit(N) * np.sign(np.sum(N * n, -1, keepdims=True) + 1e-9); N[0] = n; N[:, 0] = N[:, -1] = unit(N[:, 0] + N[:, -1])
    if not DENSE: N = unit(X * (x / r)[..., None] * .55 + Y * (y / r)[..., None] * .55 + n * np.sqrt(np.maximum(1.05 - K ** 2, .05))[..., None])
    q = Part(name, bone, mat, {**dict(kind='boss'), **(style or {})}, None, tex, dens); q.quads(q.add(P, (a[None] / 2 / math.pi, K), (x, y), MAIN, (1 - K) * r, None, None, (x, y), d), N); return q

def rivet_heads(q, pts, nrm, r=.0042, h=.62, seg=8, rings=2, sink=.0006):
    """dome heads appended to part q. pts, nrm: arrays (k, 3)"""
    if DENSE: seg, rings = max(seg * 2, 16), max(rings * 2, 6)
    a = np.linspace(0, 2 * math.pi, seg + 1); ph = np.linspace(0, math.pi / 2, rings + 1)[1:]; isle = q.isles; disc = [f(a)[None] * (r * 1.15 * np.sin(ph * .92) / math.sin(math.pi * .46))[:, None] for f in (np.cos, np.sin)]
    for i_, (p, n) in enumerate(zip(np.asarray(pts, float), np.asarray(nrm, float))):
        n = unit(n); t = unit(np.cross(n, [.31, .83, .47])); b = np.cross(n, t); D = np.cos(a)[None, :, None] * t + np.sin(a)[None, :, None] * b; R = p + D * (r * np.sin(ph))[:, None, None] + n * (r * h * np.cos(ph) - np.where(ph > 1.5, sink, 0))[:, None, None]
        N = unit(D * np.sin(ph)[:, None, None] * h + n * np.cos(ph)[:, None, None]); k = q.add(R, None, disc, CAP, isle=isle); q.quads(k, N, dup=i_ > 0); c = q.add((p + n * r * h)[None], None, ([0.], [0.]), CAP, isle=isle)[0]; q.fan(c, k[0], n, N[0], dup=i_ > 0)
    return q

def rivets(name, pts, nrm, bone, r=.0042, h=.62, seg=8, rings=2, mat='steel', tex='plate', style=None):
    q = Part(name, bone, mat, {**dict(kind='rivet'), **(style or {})}, None, tex); rivet_heads(q, pts, nrm, r, h, seg, rings); return q

def rivet_row(part, edge, inset=.012, every=.035, r=.0042, lo=0.0, hi=1.0, mat='steel', shift=.5, **k):
    """rivets parallel to one edge of a sheet, exactly on its surface"""
    p = part.patch; other = np.linspace(lo, hi, 200); g = p.gs if edge in 'aA' else p.gt; half = len(g) // 2 + 1; x = np.empty(200)
    for i, o in enumerate(other):
        d = p.look(p.D[edge], g, np.full_like(g, o)) if edge in 'aA' else p.look(p.D[edge], np.full_like(g, o), g); d = d[:half] if edge in 'ab' else d[::-1][:half]; x[i] = np.interp(inset, np.maximum.accumulate(d), g[:half])
    if edge in 'AB': x = 1 - x
    S, T = (x, other) if edge in 'aA' else (other, x); P = p.point(S, T, part.style['band_h'] if part.style['band'] and inset < part.style['band'] and edge in part.style['band_edges'] else 0.0); L = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=1))]); m = max(int(round(L[-1] / every)), 1); q = np.interp((np.arange(m) + shift) / m * L[-1], L, np.arange(200))
    s, t = np.interp(q, np.arange(200), S), np.interp(q, np.arange(200), T); P = p.point(s, t, part.style['band_h'] if part.style['band'] and inset < part.style['band'] and edge in part.style['band_edges'] else 0.0); return rivets(part.name + '_rv' + edge, P, p.normal(s, t), part.bone, r, mat=mat, **k)

def tube(name, pts, r, bone, seg=8, m=None, mat='steel', tex='plate', style=None, flat=1.0, cap=True, up=(0, 0, 1), cyc=False, power=2.0):
    """round, oval or square bar along a smooth path. r number or function of 0..1"""
    f = path_pts(pts) if len(pts) > 2 else (lambda t: np.asarray(pts[0]) + (np.asarray(pts[1]) - np.asarray(pts[0])) * np.asarray(t, float)[..., None]); m = m or max(len(pts) * 2, 3); seg = up4(seg); m = int(round((m - 1) * FINER)) + 1 if m > 2 and FINER > 1 and not DENSE else m; t = np.linspace(0, 1, m); C = f(t); T = unit(np.gradient(C, axis=0)); U = unit(np.cross(T, np.asarray(up, float))); W = np.cross(T, U)
    R = np.asarray(lim(r)(t)); a = np.linspace(0, 2 * math.pi, seg + 1); k = (np.abs(np.cos(a)) ** power + np.abs(np.sin(a)) ** power) ** (-1 / power); D = U[:, None] * (np.cos(a) * k)[None, :, None] + W[:, None] * (np.sin(a) * k * flat)[None, :, None]
    q = Part(name, bone, mat, {**dict(kind='bar'), **(style or {})}, None, tex); L = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(C, axis=0), axis=1))]); i = q.add(C[:, None] + D * R[:, None, None], (a[None] / 6.2832, t[:, None]), (a[None] * R.mean(), L[:, None]), MAIN, isle=0); N = unit(D); q.quads(i, N)
    if cap and not cyc:
        for e, sg in ((0, -1), (-1, 1)): c = q.add(C[e][None] + sg * T[e] * R[e] * .25, None, ([math.pi * R.mean()], [L[e] + sg * R[e]]), CAP, isle=0)[0]; q.fan(c, i[e], sg * T[e], unit(N[e] + sg * T[e] * .8))
    return q

def ribbon(name, P, N, w, th, bone, mat='leather', tex='under', style=None, W=None, round_=.25):
    """strap: closed flat section swept along points P with normals N. w number or function of 0..1"""
    P, N = np.asarray(P, float), unit(np.asarray(N, float)); t = np.linspace(0, 1, len(P)); xs = [-.90, .90]
    if DENSE: t = np.linspace(0, 1, (len(P) - 1) * 8 + 1); P, N = path_pts(P)(t), unit(path_pts(N)(t)); xs = list(np.linspace(-.90, .90, 11))
    m = len(P); T = unit(np.gradient(P, axis=0)); N = unit(N - T * np.sum(N * T, 1, keepdims=True)); X = np.cross(T, N); ww = lim(w)(t) / 2; L = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=1))]); n = len(xs)
    px, ph, uu, ed = np.array([-1., -1] + xs + [1., 1]), np.array([0, .6] + [1.] * n + [.6, 0]), np.array([-1.22, -1.10] + xs + [1.10, 1.22]), np.array([0, .0005] + [.0015] * n + [.0005, 0]); nx, nz = np.array([-1, -1] + [-.25] + [0.] * (n - 2) + [.25] + [1, 1]), np.array([-.2, .3] + [1.] * n + [.3, -.2])
    R = P[:, None] + X[:, None] * (px[None] * ww[:, None])[..., None] + N[:, None] * (ph[None] * th + 0 * ww[:, None])[..., None]; NN = unit(X[:, None] * nx[None, :, None] + N[:, None] * nz[None, :, None]); q = Part(name, bone, mat, {**dict(kind='strap', w=float(ww.max() * 2), L=float(L[-1])), **(style or {})}, None, tex)
    i = q.add(R, ((px * .5 + .5)[None], t[:, None]), (px[None] * ww[:, None], L[:, None]), MAIN, ed[None], (ww[:, None] * (1 - np.abs(px[None])), np.minimum(L, L[-1] - L)[:, None]), (px[None] * ww[:, None], L[:, None] - L[-1] / 2), (uu[None] * ww[:, None], L[:, None])); q.quads(i, NN); q.quads(np.stack([i[:, -1], i[:, 0]], 1), np.stack([-N, -N], 1), dup=True)
    for e, sg in ((0, -1), (-1, 1)): c = q.add(P[e][None] + N[e] * th * .4, None, ([0.], [L[e] + sg * .003]), CAP, isle=0)[0]; q.fan(c, i[e], sg * T[e], np.tile(sg * T[e], (len(px), 1)))
    return q

def buckle(name, c, n, along, w, bone, r=.0021, L=None, mat='gold', tex='plate', prong=True):
    """rectangular frame with rounded corners and a tongue. along = strap direction"""
    n = unit(np.asarray(n, float)); y = unit(np.asarray(along, float) - n * np.dot(along, n)); x = np.cross(y, n); L = L or w * .85; m = 20 if FINER > 1 else 12; a = np.linspace(0, 2 * math.pi, m + 1)[:-1] + math.pi / m; k = (np.abs(np.cos(a)) ** 5 + np.abs(np.sin(a)) ** 5) ** (-1 / 5)
    C = np.asarray(c, float) + x * (np.cos(a) * k * (w / 2 + r * 1.6))[:, None] + y * (np.sin(a) * k * L / 2)[:, None] + n * r * 1.2; seg = 8 if DENSE else 6 if FINER > 1 else 4; b = np.linspace(0, 2 * math.pi, seg + 1); T = unit(np.roll(C, -1, 0) - np.roll(C, 1, 0)); O = np.cross(T, n); D = O[:, None] * np.cos(b)[None, :, None] + n * np.sin(b)[None, :, None]
    q = Part(name, bone, mat, dict(kind='buckle'), None, tex); D = np.concatenate([D, D[:1]]); C2 = np.concatenate([C, C[:1]]); l = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(C2, axis=0), axis=1))]); i = q.add(C2[:, None] + D * r, None, (b[None] * r, l[:, None]), MAIN); q.quads(i, D)
    if prong: c = np.asarray(c, float); tongue = tube(name + '_t', [c - y * L * .5 + n * r * 1.2, c + n * r * 2.6, c + y * L * .56 + n * r * 1.6], r * .8, bone, seg=4, m=3, mat=mat, tex=tex, cap=False)
    return q

def link_mesh(q, c, t, n, L, w, r, seg=5, m=10, isle=None):
    """one chain link appended to q: stadium loop, long axis t, lying in the plane (t, n x t)"""
    m, seg = (max(int(round(m * FINER / 2)) * 2, 12), seg + 2) if FINER > 1 and not DENSE else (m, seg)
    t = unit(np.asarray(t, float)); n = unit(np.asarray(n, float) - t * np.dot(n, t)); b = np.cross(n, t); a = np.linspace(0, 2 * math.pi, m + 1) + math.pi / m; ca, sa = np.cos(a), np.sin(a); h = (L - w) / 2; C = np.asarray(c, float) + t * (ca * (w / 2 - r) + np.sign(np.round(ca, 6)) * h)[:, None] + b * (sa * (w / 2 - r))[:, None]
    O = unit(t * ca[:, None] + b * sa[:, None]); f = np.linspace(0, 2 * math.pi, seg + 1); D = O[:, None] * np.cos(f)[None, :, None] + n * np.sin(f)[None, :, None]; i = q.add(C[:, None] + D * r, None, (a[:, None] * w / 2, f[None] * r), MAIN, isle=isle); q.quads(i, D, dup=isle is not None)

def chain(name, pts, bone, L=.026, w=.017, r=.0028, mat='steel', tex='plate', up=(0, 0, 1), W=None, seg=5, m=10, roll=0.0):
    """interlocked links along a path"""
    f = path_pts(pts) if len(pts) > 2 else (lambda t: np.asarray(pts[0]) + (np.asarray(pts[1]) - np.asarray(pts[0])) * np.asarray(t, float)[..., None]); x = np.linspace(0, 1, 400); C = f(x); l = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(C, axis=0), axis=1))]); pitch = L - 2.15 * r; k = max(int(round(l[-1] / pitch)), 1); q = Part(name, bone, mat, dict(kind='chain'), None, tex)
    for i in range(k):
        u = np.interp((i + .5) / k * l[-1], l, x); c = f(np.array(u)); t = unit(f(np.array(min(u + .01, 1))) - f(np.array(max(u - .01, 0)))); a = np.cross(t, np.asarray(up, float)); a = a if np.linalg.norm(a) > .1 else np.cross(t, [1., .2, 0]); a = rot(t, 45 + 90 * (i % 2) + roll) @ unit(a); link_mesh(q, c, t, a, L, w, r, seg, m, isle=0 if i else None)
    return q

def poly_plate(name, outline, th, frame, bone, bevel=.15, mat='steel', tex='plate', style=None, holes=()):
    """flat forged piece (keys, ornaments): outline (k, 2) in metres, extruded, bevelled. frame = (origin, x, y, z)"""
    o, x, y, z = [np.asarray(v, float) for v in frame]; Q = np.asarray(outline, float); m = len(Q); c = Q.mean(0); e = np.roll(Q, -1, 0) - np.roll(Q, 1, 0); nrm = unit(np.stack([e[:, 1], -e[:, 0]], 1)); area = np.sum(Q[:, 0] * np.roll(Q[:, 1], -1) - np.roll(Q[:, 0], -1) * Q[:, 1]); nrm = nrm if area > 0 else -nrm
    q = Part(name, bone, mat, {**dict(kind='flat'), **(style or {})}, None, tex); b = th * bevel; X = lambda p, h: o + x * p[:, :1] + y * p[:, 1:] + z * h; N3 = x * nrm[:, :1] + y * nrm[:, 1:]
    import mathutils.geometry as G
    tri = G.tessellate_polygon([[Vector((*p, 0)) for p in Q]])
    i = np.arange(m + 1) % m; Qi, Qo = Q - nrm * b, Q + nrm * b * .4; walls = []
    for sg in (1, -1):
        k = q.add(X(Qi, sg * th / 2), None, (Qi[:, 0], Qi[:, 1]), MAIN, isle=0); q.raw(np.array([(*[k[j] for j in t], -1) for t in tri]), np.tile(sg * z, (len(tri), 4, 1)), dup=sg < 0)
        k2 = q.add(X(Q, sg * (th / 2 - b)), None, (Qo[:, 0], Qo[:, 1]), RIM, isle=0); q.quads(np.stack([k[i], k2[i]]), np.stack([unit(N3 + sg * z * 1.2)[i], unit(N3 * 1.2 + sg * z)[i]]), dup=sg < 0); walls.append(X(Q, sg * (th / 2 - b))[i])
    l = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(Q[i], axis=0), axis=1))]); w = q.add(np.stack(walls), None, (l[None], np.array([[th], [0]])), RIM); q.quads(w, np.stack([N3[i], N3[i]])); return q

# --------------------------------------------------------------------------------------------------------- blender output
COL = {'steel': ((.040, .042, .050), 1, .36), 'gold': ((.66, .43, .15), 1, .30), 'iron': ((.022, .021, .021), 1, .62), 'lining': ((.020, .014, .010), 0, .85), 'leather': ((.055, .030, .018), 0, .62), 'mail': ((.10, .10, .11), 1, .48), 'cloth': ((.014, .013, .015), 0, .95), 'black': ((.0, .0, .0), 0, 1), 'glow': ((1, .05, .02), 0, .5), 'bone': ((.42, .36, .26), 0, .7)}
def fmat(n):
    m = bpy.data.materials.get('F_' + n)
    if m: return m
    m = bpy.data.materials.new('F_' + n); m.use_nodes = True; b = m.node_tree.nodes['Principled BSDF']; c, me, ro = COL.get(n, ((.3, 0, .3), 0, .5)); b.inputs['Base Color'].default_value = (*c, 1); b.inputs['Metallic'].default_value = me; b.inputs['Roughness'].default_value = ro; m.diffuse_color = (*[x ** .45 for x in c], 1)
    if n == 'glow': b.inputs['Emission Color'].default_value = (1, .04, .02, 1); b.inputs['Emission Strength'].default_value = 25
    return m

def pack(p):
    """Part -> plain dictionary of arrays (what the preview needs), can be pickled"""
    p.orient(); V, A, f, n = p.v[0], p.at[0], p.f[0], p.cn[0]; st = p.style; g = st.get('gild', 'gold'); gold = np.zeros(len(f), bool)
    if p.patch is not None and st.get('kind') not in ('spike', 'ray') and (st.get('band') or st.get('rim')) and g:
        d = p.patch.dist(A[:, 0], A[:, 1], st.get('band_edges', 'abAB')) if st.get('band') else np.full(len(V), 9.0); isg = (A[:, 4] == RIM) | ((A[:, 4] == MAIN) & (d < st['band'] + .0005) if st.get('band') else False); gold = isg[np.where(f < 0, f[:, :1], f)].all(1)
    if (A[:, 12] > 0).any(): gold |= (A[:, 12] > 0)[np.where(f < 0, f[:, :1], f)].mean(1) > .5
    return dict(name=p.name, dup=p.fd[0], V=V.astype(np.float32), A=A.astype(np.float32), f=f.astype(np.int32), n=n.astype(np.float32), gold=gold, gild=g, mat=p.mat, bone=p.bone, W=p.W, tex=p.tex, tris=p.tris, dens=p.dens, style={k: v for k, v in st.items() if isinstance(v, (int, float, str, bool, tuple, list))})

def to_object(p, coll=None):
    """packed Part -> Blender object with attributes st, um, kind and custom normals. Bands and rims show up in gold in the preview."""
    d = p if isinstance(p, dict) else pack(p); V, A, f, n = d['V'], d['A'], d['f'], d['n']; me = bpy.data.meshes.new(d['name']); me.from_pydata(V.tolist(), [], [tuple(x[:3]) if x[3] < 0 else tuple(x) for x in f.tolist()]); ln = n[f >= 0]
    for nm, cols in (('st', (0, 1)), ('um', (2, 3))): at = me.attributes.new(nm, 'FLOAT2', 'POINT'); at.data.foreach_set('vector', A[:, cols].astype(np.float32).ravel())
    at = me.attributes.new('kind', 'INT', 'POINT'); at.data.foreach_set('value', A[:, 4].astype(np.int32)); me.uv_layers.new(name='UVMap'); lv = np.empty(len(me.loops), np.int32); me.loops.foreach_get('vertex_index', lv); me.uv_layers[0].data.foreach_set('uv', A[lv][:, 2:4].astype(np.float32).ravel())
    me.attributes.new('edge', 'FLOAT', 'POINT').data.foreach_set('value', A[:, 5].astype(np.float32)); me.uv_layers.new(name='UVAtlas').data.foreach_set('uv', (A[lv][:, 10:12] * d['dens']).astype(np.float32).ravel())
    for nm, c in (('sides', 6), ('strip', 8)): me.attributes.new(nm, 'FLOAT_VECTOR', 'POINT').data.foreach_set('vector', np.concatenate([A[:, c:c + 2], 0 * A[:, :1]], 1).astype(np.float32).ravel())
    me.shade_smooth(); me.normals_split_custom_set(ln.tolist()); o = bpy.data.objects.new(d['name'], me); (coll or bpy.data.collections['Armour']).objects.link(o)
    if d['W'] is None: g = o.vertex_groups.new(name=d['bone']); g.add(range(len(V)), 1.0, 'REPLACE')
    else:
        for b, w in d['W'].items():
            g = o.vertex_groups.new(name=b); w = np.broadcast_to(np.asarray(w, float), (len(V),))
            if np.ptp(w) < 1e-6: g.add(range(len(V)), float(w[0]), 'REPLACE'); continue
            for i in np.nonzero(w > 1e-3)[0]: g.add([int(i)], float(w[i]), 'REPLACE')
    m = o.modifiers.new('Armature', 'ARMATURE'); m.object = bpy.data.objects['Rig']; o.parent = bpy.data.objects['Rig']; o['tex'] = d['tex']; o['bone'] = d['bone']; me.materials.append(fmat(d['mat']))
    if d['gold'].any(): me.materials.append(fmat(d['gild'])); me.polygons.foreach_set('material_index', d['gold'].astype(np.int32))
    return o

def report():
    import collections; c = collections.Counter()
    for p in PARTS: c[p.name.split('.')[0].split('_')[0]] += p.tris
    print('PARTS', len(PARTS), 'TRIS', sum(c.values()), dict(c.most_common(60)))
