"""FORGE: the knight's armour kernel, built on top of art/smith/smith.py.

Everything visible is a *Part*: one regular high-resolution grid of points (about 2 mm spacing) with a metric UV chart, analytic
relief, real edges (cut plate with thickness, rolled or roped rims) and per-vertex data for the texture painter (distance to the
border, curvature, ...). The game mesh is a subset of the rows and columns of that same grid (chosen by geometric error, so the
triangle budget lands where the shape needs it), and the normal map is computed exactly from grid to grid. No ray casting.

Units: metres, degrees. Z up, facing -Y, +X = the character's left. Limbs are built for the left side and mirrored.
"""
import sys, os, math
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'smith'))
from smith import Body, Tube, curve, smooth, bump, unit, rad, ROOT
import numpy as np, bpy
from mathutils import Vector, Matrix
from mathutils.bvhtree import BVHTree

RES = 0.0022
PARTS, RIVETS = [], []

# ------------------------------------------------------------------------------------------------------------- functions
def val(f, x): return np.asarray(f(x), float) + 0 * np.asarray(x, float) if callable(f) else np.full_like(np.asarray(x, float), float(f))
def lerp(a, b, t): return a + (b - a) * t
def crest(x, p=1.9, r=.15):
    """flute: crest at every integer x, round hollow in between. 0..1. The crest is worn round (r = share of half a flute): a knife edge would fall between the grid points and turn into saw teeth"""
    f = np.abs(np.asarray(x, float) - np.round(x)) * 2; f = (np.sqrt(f * f + r * r) - r) / (math.sqrt(1 + r * r) - r); return np.clip(1 - f, 0, 1) ** p
def tent(x, w, r=.15):
    """crisp ridge at 0 with slightly rounded top, compact support |x|<w. 0..1"""
    x = np.abs(np.asarray(x, float)) / w; return np.clip(1 - (np.sqrt(x * x + r * r) - r) / (math.sqrt(1 + r * r) - r), 0, 1)
def ridge(x, w): return np.exp(-np.sqrt((np.asarray(x, float) / w) ** 2 + .02) + .1414)
def spike(x, w): return np.exp(-np.abs(np.asarray(x, float)) / w)
def rot(v, ax, deg):
    v, ax, t = np.asarray(v, float), unit(ax), rad(deg); return v * math.cos(t) + np.cross(ax, v) * math.sin(t) + ax * (v @ ax) * (1 - math.cos(t))

_perm = np.random.default_rng(7).permutation(4096).astype(np.int64)
def _h(i, j, k, s): return _perm[(_perm[(_perm[(i + s * 131) & 4095] + j) & 4095] + k) & 4095]
def noise3(p, seed=0):
    """value-gradient noise, about -1..1. p: (...,3)"""
    p = np.asarray(p, np.float32); f = np.floor(p); i = f.astype(np.int64); f = p - f; u = f * f * f * (f * (f * 6 - 15) + 10); r = 0
    for dx in (0, 1):
        wx = u[..., 0] if dx else 1 - u[..., 0]
        for dy in (0, 1):
            wy = u[..., 1] if dy else 1 - u[..., 1]
            for dz in (0, 1):
                wz = u[..., 2] if dz else 1 - u[..., 2]; h = _h(i[..., 0] + dx, i[..., 1] + dy, i[..., 2] + dz, seed)
                g = ((h & 1) * 2 - 1) * (f[..., 0] - dx) + (((h >> 1) & 1) * 2 - 1) * (f[..., 1] - dy) + (((h >> 2) & 1) * 2 - 1) * (f[..., 2] - dz)
                r = r + wx * wy * wz * g
    return r
def fbm(p, oct=4, seed=0, gain=.5, lac=2.03):
    p = np.asarray(p, np.float32); a, r, n = 1.0, 0, 0
    for o in range(oct): r = r + a * noise3(p, seed + o); n += a; a *= gain; p = p * lac
    return r / n

# -------------------------------------------------------------------------------------------------------------- surfaces
class Form:
    """closed body form from horizontal sections. knots: (z, cy, front, back, halfwidth, nf, nb). a = 0 front, 90 = left, b = z"""
    def __init__(self, knots, x0=0.0):
        z = [k[0] for k in knots]; self.f = [curve(*zip(z, [k[i] for k in knots])) for i in range(1, 7)]; self.x0 = x0; self.lo, self.hi = z[0], z[-1]
    def radius(self, a, b):
        t = rad(np.asarray(a, float)); cy, fr, bk, w, nf, nb = [f(b) for f in self.f]; c, s = np.cos(t), np.sin(t)
        d = np.where(c > 0, fr, bk); n = np.where(c > 0, nf, nb); return (np.abs(c / d) ** n + np.abs(s / w) ** n) ** (-1 / n)
    def __call__(self, a, b, off=0):
        a, b = np.broadcast_arrays(np.asarray(a, float), np.asarray(b, float)); t = rad(a); r = self.radius(a, b) + off
        return np.stack([self.x0 + r * np.sin(t), self.f[0](b) - r * np.cos(t), b], -1)

class Head(Form):
    """Form with a domed top: above z0 the sections shrink like a superellipsoid of height h and exponent m"""
    def __init__(self, knots, z0, h, m=2.0, x0=0.0): super().__init__(knots, x0); self.z0, self.h, self.m = z0, h, m
    def radius(self, a, b): q = np.clip((np.asarray(b, float) - self.z0) / self.h, 0, .99999); return super().radius(a, np.minimum(b, self.z0 + self.h)) * (1 - q ** self.m) ** (1 / self.m)

class Rays:
    """re-parametrises a Form by rays from a centre: a = angle in the middle plane (0 = forward, 90 = up, 180 = back), b = degrees towards the left side (90 = straight left)"""
    def __init__(self, form, c): self.f, self.c = form, np.asarray(c, float)
    def __call__(self, a, b, off=0):
        a, b = np.broadcast_arrays(np.asarray(a, float), np.asarray(b, float)); p, l = rad(a), rad(b); d = np.stack([np.sin(l), -np.cos(p) * np.cos(l), np.sin(p) * np.cos(l)], -1); lo = np.zeros(a.shape); hi = np.full(a.shape, .45)
        for _ in range(26):
            m = (lo + hi) / 2; q = self.c + d * m[..., None]; y = q[..., 1] - self.f.f[0](q[..., 2]); h = np.hypot(q[..., 0] - self.f.x0, y); R = self.f.radius(np.degrees(np.arctan2(q[..., 0] - self.f.x0, -y)), q[..., 2]); i = (h < R) & (q[..., 2] < getattr(self.f, 'z0', 9) + getattr(self.f, 'h', 9) * .99999); lo, hi = np.where(i, m, lo), np.where(i, hi, m)
        P = self.c + d * lo[..., None]
        if np.ndim(off) or off: P = P + d * (np.asarray(off) + 0 * a)[..., None]
        return P

class Arch:
    """tube around a free curved axis. a = degrees from 'up' (0) towards 'side' (+90), b = 0..1 along the axis.
    r = (up, down, side+, side-, exponent): numbers or functions of b"""
    def __init__(self, axis, up, r, side=None, ease=2e-3):                        # ease: the cross sections turn with the axis averaged over +-ease, or a wide arch gets a kink wherever the curvature of the axis changes
        self.ease = ease; axis = np.asarray(axis, float); L = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(axis, axis=0), axis=1))]); self.L = L[-1]; u = L / L[-1]
        self.ax = [curve(*zip(u, axis[:, i])) for i in range(3)]; up = np.asarray(up, float); self.up = [curve(*zip(np.linspace(0, 1, len(up)), up[:, i])) for i in range(3)] if up.ndim == 2 else None
        self.up0 = up; self.r = r; self.side = np.array(side, float) if side is not None else None
    def frame(self, b):
        b = np.asarray(b, float); e = 2e-3; P = lambda x: np.stack([f(x) for f in self.ax], -1)
        lin = lambda x: P(np.clip(x, 0, 1)) + (P(np.where(x > 1, 1., 0.) + 0 * x) - P(np.where(x > 1, 1 - e, e) + 0 * x)) / e * np.where(x > 1, x - 1, np.where(x < 0, -x, 0))[..., None] * 1.0
        C = lin(b); T = unit(lin(b + self.ease) - lin(b - self.ease)); U = np.stack([f(np.clip(b, 0, 1)) for f in self.up], -1) if self.up else self.up0; U = unit(U - T * np.sum(T * U, -1, keepdims=True)); W = np.cross(T, U)
        if self.side is not None: W = W * np.sign(np.sum(W * self.side, -1, keepdims=True) + 1e-9)
        return C, T, U, W
    def __call__(self, a, b, off=0):
        a, b = np.broadcast_arrays(np.asarray(a, float), np.asarray(b, float)); C, T, U, W = self.frame(b); t = rad(a); c, s = np.cos(t), np.sin(t)
        ru, rd, rp, rm, n = [val(r, b) for r in self.r]; R = (np.abs(c / np.where(c > 0, ru, rd)) ** n + np.abs(s / np.where(s > 0, rp, rm)) ** n) ** (-1 / n) + off
        return C + (U * c[..., None] + W * s[..., None]) * R[..., None]

class Fan:
    """dished fan around a pivot. a = degrees from e1 towards e2, b = radius in metres. dish(a, r) = height along n"""
    def __init__(self, c, e1, n, dish=0.0): self.c = np.asarray(c, float); self.n = unit(n); self.e1 = unit(np.asarray(e1, float) - self.n * (np.asarray(e1, float) @ self.n)); self.e2 = np.cross(self.n, self.e1); self.dish = dish
    def __call__(self, a, b, off=0):
        a, b = np.broadcast_arrays(np.asarray(a, float), np.asarray(b, float)); t = rad(a); h = (self.dish(a, b) if callable(self.dish) else self.dish) + off
        return self.c + self.e1 * (b * np.cos(t))[..., None] + self.e2 * (b * np.sin(t))[..., None] + self.n * (h + 0 * b)[..., None]

class Drum:
    """surface of revolution round a joint: when the joint turns it slides along itself, so lames on it never open a gap and never cut each other.
    a = degrees across (0 = middle, 90 = the pivot on the side of ax), b = degrees round the joint (0 = along e0, 90 = along e1). r = radius, hw = half widths (ax side, other side), n = how boxy"""
    def __init__(self, c, e0, e1, ax, r, hw, n=3.0): self.c, self.e0, self.e1, self.ax, self.r, self.hw, self.n = np.asarray(c, float), unit(e0), unit(e1), unit(ax), r, hw, n
    def __call__(self, a, b, off=0):
        a, b = np.broadcast_arrays(np.asarray(a, float), np.asarray(b, float)); t, p = rad(a), rad(b); c, s = np.cos(t), np.sin(t); R = (np.abs(c / self.r) ** self.n + np.abs(s / np.where(s > 0, *self.hw)) ** self.n) ** (-1 / self.n) + off
        return self.c + self.ax * (R * s)[..., None] + (self.e0 * np.cos(p)[..., None] + self.e1 * np.sin(p)[..., None]) * (R * c)[..., None]

class Net:
    """free surface through a small net of points (rows x cols x 3), smooth. a, b = 0..1 (a across cols, b along rows). off along the normal"""
    def __init__(self, pts):
        self.p = np.asarray(pts, float); self.n = self.p.shape[:2]
    def _ev(self, a, b):
        nr, nc = self.n; X = self._spl(np.moveaxis(self.p, 1, 0).reshape(nc, -1), a).reshape(a.shape + (nr, 3)); w = self._w(nr, b); return np.sum(X * w[..., None], -2)
    @staticmethod
    def _w(n, x):
        """cubic (Catmull-Rom with free ends) weights of n uniformly spaced knots at x in 0..1 -> (...,n)"""
        x = np.asarray(x, float) * (n - 1); k = np.clip(np.floor(x).astype(int), 0, n - 2); t = x - k; W = np.zeros(x.shape + (n,))
        h = [2 * t**3 - 3 * t**2 + 1, t**3 - 2 * t**2 + t, -2 * t**3 + 3 * t**2, t**3 - t**2]
        def add(i, w): np.put_along_axis(W, i[..., None], np.take_along_axis(W, i[..., None], -1) + w[..., None], -1)
        def tang(i, w):
            lo, hi = np.maximum(i - 1, 0), np.minimum(i + 1, n - 1); s = 1.0 / (hi - lo); add(hi, w * s); add(lo, -w * s)
        add(k, h[0]); add(k + 1, h[2]); tang(k, h[1]); tang(k + 1, h[3]); return W
    def _spl(self, Y, x): return self._w(len(Y), x) @ Y
    def __call__(self, a, b, off=0):
        a, b = np.broadcast_arrays(np.asarray(a, float), np.asarray(b, float)); P = self._ev(a, b); e = 1e-3
        if np.ndim(off) or off: N = unit(np.cross(self._ev(a + e, b) - self._ev(a - e, b), self._ev(a, b + e) - self._ev(a, b - e))); P = P + N * (np.asarray(off) + 0 * a)[..., None]
        return P

# ----------------------------------------------------------------------------------------------------------------- parts
SOFT = float(os.environ.get('SOFT', .020))
class Part: pass
class Ctx: pass

def grid_normals(P, closed=False):
    d1, d2 = P[1:, 1:] - P[:-1, :-1], P[1:, :-1] - P[:-1, 1:]; f = np.cross(d1, d2); N = np.zeros_like(P); N[:-1, :-1] += f; N[1:, :-1] += f; N[:-1, 1:] += f; N[1:, 1:] += f
    if closed: N[:, 0] += N[:, -1]; N[:, -1] = N[:, 0]
    return unit(N)

def rim_profile(kind):
    """(out, up) offsets beyond the border. kind = 'cut' | 'cut:thick' | 'roll:r' | 'in:r' | 'lip:h' | None
    A cut edge ends one millimetre behind the border: a lip that runs further back lies behind the coarser field of the game mesh and shines through its chords as black slivers"""
    if not kind: return np.zeros((0, 2))
    k, *q = kind.split(':'); q = float(q[0]) if q else None
    if k == 'cut': h = q or .0018; return np.array([(.0004, -.0002), (.0007, -.0006), (.0007, -h + .0004), (.0003, -h), (-.0010, -h - .0001)])
    if k in ('roll', 'in'):
        r = (q or .0034) * .86                                                    # roll: a bead that stands proud of the plate, outside facing out. in: turned under, flush with the plate
        if k == 'roll': ph = rad(np.linspace(196, -132, 12)[1:]); return np.stack([r * (np.cos(ph) + math.cos(rad(16))), r * (np.sin(ph) + math.sin(rad(16)))], 1)
        ph = rad(np.linspace(0, 285, 11)[1:]); return np.stack([r * np.sin(ph), -r * (1 - np.cos(ph))], 1)
    if k == 'lip': h = q or .004; return np.array([(.18, .04), (.38, .16), (.55, .38), (.66, .66), (.72, .92), (.80, 1.02), (.90, .98), (.93, .85), (.86, .60), (.74, .32), (.52, .02), (.2, -.2)]) * h
    if k == 'thin': h = q or .001; return np.array([(.0003, -h * .3), (.0003, -h), (-.0010, -h)])
    raise ValueError(kind)

def knots(L, n, res, marg, lines):
    """distances (as 0..1 fractions) of n-ish grid lines for borders at true distances. L: (k,) lengths -> (m, k), or the length at every crossing (m, k)"""
    L = np.maximum(np.asarray(L, float), 1e-5); extra = [x for l in lines for x in (l - .0006, l, l + .0006)]; m = marg
    reg = np.arange(0, m + 1e-9, res); fix = np.array(extra + [m]); reg = reg[(np.abs(reg[:, None] - fix[None]).min(1) > .45 * res) | (reg == 0)]                # two lines a tenth of a millimetre apart fold over each other in a corner
    st = np.unique(np.round(np.concatenate([reg, fix]), 6)) if m else np.array([0.]); st = st[st <= m + 1e-9]; k = len(st); ni = max(n - 2 * k + 2, 4)
    if L.ndim == 1: L = np.repeat(L[None], 2 * k + ni - 2, 0)
    w = (np.minimum(1, .30 * L / max(m, 1e-9)) if m else np.ones_like(L)) ; q = st[:, None]; return np.concatenate([q * w[:k], m * w[k:-k] + (L[k:-k] - 2 * m * w[k:-k]) * np.linspace(0, 1, ni)[1:-1, None], L[-k:] - q[::-1] * w[-k:]]) / L

def calm(v, row, wrap=False, r=.0014):
    """directions along a border, averaged over a fixed length: where a round corner squeezes the rows to a quarter of a millimetre a rolled rim would turn every bump of the plate into a crease"""
    q = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(row, axis=0), axis=1))]); d = np.abs(q[:, None] - q[None]); d = np.minimum(d, q[-1] - d) if wrap else d
    g = np.zeros_like(q); s = np.diff(q); g[:-1] += s; g[1:] += s; return unit((np.exp(-.5 * (d / r) ** 2) * (g + 1e-9)) @ v)

def nearest(P, line):
    """straight distance from every point of a grid to a border. Distances measured along the grid lines (the default in sheet) are too long where a round corner squeezes the grid: props round=True"""
    from mathutils import kdtree; x = np.linspace(0, len(line) - 1, 5 * len(line)); L = np.stack([np.interp(x, np.arange(len(line)), line[:, i]) for i in range(3)], -1); T = kdtree.KDTree(len(L))
    for i, p in enumerate(L): T.insert(p, i)
    T.balance(); return np.array([T.find(p)[2] for p in P.reshape(-1, 3)]).reshape(P.shape[:2])

def sheet(name, S, a, b, bone, res=None, off=0.0, shape=None, closed=False, rim='cut', mat='steel', marg=None, lines=(), imp=1.0, wob=1.0, tone=0.0, dens=1.0, group=None, flip=False, detail=None, add=True, props=None, fine=None, soft=None):
    """One plate. S(a, b, off) = surface. a = (a0, a1): numbers or functions of t. b = (b0, b1): numbers or functions of s.
    off = clearance: number or f(A, B, s, t). shape(c) = relief along the normal, fine(c) = more relief that only the normal map carries (flutes, sunken borders), c has A B s t u v d da0 da1 db0 db1 P (u, v = metres from the centre line / first row).
    soft = radius over which fine() is smoothed before it enters the game mesh.
    rim = profile name or 4 names for (first col, last col, first row, last row), None = this border is tucked under another plate. lines = distances from the border that need a crisp step.
    bone = name or f(P) -> dict of weights. imp = importance for the triangle budget. dens = texture density."""
    res = res or RES; rims = [rim] * 4 if not isinstance(rim, (list, tuple)) else list(rim)
    if closed: rims[0] = rims[1] = None
    AB = lambda s, t: (lerp(val(a[0], t), val(a[1], t), s), lerp(val(b[0], s), val(b[1], s), t))
    ov = lambda A, B, s, t: val(off, A) if not callable(off) else np.asarray(off(A, B, s, t), float) + 0 * A
    ev = lambda s, t: (lambda A, B: (A, B, S(A, B, ov(A, B, s, t))))(*AB(s, t))
    q = np.linspace(0, 1, 81); ss, tt = np.meshgrid(q, q); P = ev(ss, tt)[2]; La = np.linalg.norm(np.diff(P, axis=1), axis=2).sum(1); Lb = np.linalg.norm(np.diff(P, axis=0), axis=2).sum(0)
    ns = int(np.clip(math.ceil(La.max() / res) + 1, 9, 420)); nt = int(np.clip(math.ceil(Lb.max() / res) + 1, 7, 420)); mg = (max(lines) + .003 if len(lines) else res * 1.5) if marg is None else marg
    tk = knots(np.interp(np.linspace(0, 1, ns), q, Lb), nt, min(res, .002), min(mg, Lb.max() * .3), lines); nt = len(tk)
    if closed: sk = np.repeat(np.linspace(0, 1, ns)[None], nt, 0)
    else:
        sk = knots(np.interp(np.linspace(0, 1, nt), q, La), ns, min(res, .002), min(mg, La.max() * .3), lines).T; ns = sk.shape[1]
        if tk.shape[1] != ns: tk = np.stack([np.interp(np.linspace(0, 1, ns), np.linspace(0, 1, tk.shape[1]), r) for r in tk])
        for _ in range(4):                                                    # lines crowd at the borders: take every length where the line really is, or a round corner shears the crowd until it folds over
            tk = knots(np.interp(sk, q, Lb), nt, min(res, .002), min(mg, Lb.max() * .3), lines); sk = knots(np.interp(tk, q, La).T, ns, min(res, .002), min(mg, La.max() * .3), lines).T
    A, B, P = ev(sk, tk); nt, ns = A.shape; e = 1e-3; out = S(A, B, ov(A, B, sk, tk) + e) - P; N = grid_normals(P, closed); sg = 1.0 if np.sum(N * out) > 0 else -1.0
    if flip: sg = -sg
    N = N * sg; ca = np.concatenate([np.zeros((nt, 1)), np.cumsum(np.linalg.norm(np.diff(P, axis=1), axis=2), 1)], 1); cb = np.concatenate([np.zeros((1, ns)), np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=2), 0)], 0)
    c = Ctx(); c.A, c.B, c.s, c.t, c.P, c.N, c.v = A, B, sk, tk, P, N, cb; c.u = ca - ca[:, -1:] / 2; c.da0, c.da1, c.db0, c.db1 = (ca, ca[:, -1:] - ca, cb, cb[-1:] - cb) if not closed else (ca * 0 + 9, ca * 0 + 9, cb, cb[-1:] - cb)
    if props and props.get('round'): c.da0, c.da1, c.db0, c.db1 = [nearest(P, q_) for q_ in (P[:, 0], P[:, -1], P[0], P[-1])]
    d = np.full_like(ca, 9.)
    for dd, rr in zip((c.da0, c.da1, c.db0, c.db1), rims):
        if rr: d = np.minimum(d, dd)
    c.d = d; h = np.zeros_like(d)
    if shape: h = h + shape(c)
    hl = h
    if fine:
        hf = fine(c); h = h + hf; k_ = max(int((SOFT if soft is None else soft) / res), 1); m_ = hf; w_ = 2 * k_ + 1
        for ax_ in (0, 1, 0, 1):
            q_ = np.pad(m_, [(k_, k_) if z == ax_ else (0, 0) for z in (0, 1)], 'edge'); cs_ = np.cumsum(np.concatenate([np.zeros_like(np.take(q_, [0], ax_)), q_], ax_), ax_)
            m_ = (np.take(cs_, range(w_, cs_.shape[ax_]), ax_) - np.take(cs_, range(0, cs_.shape[ax_] - w_), ax_)) / w_
        hl = hl + m_
    if wob: h = h + wob * (.00035 * noise3(P * 17 + 3.1) + .00012 * noise3(P * 47 + 9.7))
    Plow = P + N * hl[..., None]; P = P + N * h[..., None]; N0 = grid_normals(P, closed) * sg
    # ---- rims
    pr = [rim_profile(r) for r in rims]; ka0, ka1, kb0, kb1 = [len(p) for p in pr]; U = c.u.copy(); V = np.repeat(cb.mean(1, keepdims=True), ns, 1) if False else cb.copy(); V = V - V[nt // 2:nt // 2 + 1] + V[nt // 2].mean()
    nT, nS = nt + kb0 + kb1, ns + ka0 + ka1; UV = np.zeros((nT, nS, 2)); D = np.zeros((nT, nS)); M = np.zeros((nT, nS), bool); M[kb0:kb0 + nt, ka0:ka0 + ns] = True
    UV[kb0:kb0 + nt, ka0:ka0 + ns] = np.stack([U, V], -1); D[kb0:kb0 + nt, ka0:ka0 + ns] = np.minimum(d, .5)
    arc = lambda p: np.cumsum(np.linalg.norm(np.diff(np.concatenate([[[0, 0]], p]), axis=0), axis=1)) * (.62 if len(p) > 8 else .8) if len(p) else np.zeros(0); ar = [arc(p) for p in pr]                 # rims get a little less texture
    def outdir(row, prev, nrm, wrap):
        tn = np.gradient(row, axis=0)
        if wrap: tn[0] = tn[-1] = (row[1] - row[-2]) / 2
        tn = unit(tn); o = np.cross(tn, nrm); o = unit(o); s_ = np.sign(np.sum(o * (row - prev), 1).mean() + 1e-12); return calm(o * s_, row, wrap)
    def extend(P, N0, first):
        X = np.zeros((nT, nS, 3)); X[kb0:kb0 + nt, ka0:ka0 + ns] = P
        Oa0, Oa1 = (outdir(P[:, 0], P[:, 1], N0[:, 0], False), outdir(P[:, -1], P[:, -2], N0[:, -1], False)) if not closed else (None, None); Ob0, Ob1 = outdir(P[0], P[1], N0[0], closed), outdir(P[-1], P[-2], N0[-1], closed)
        nb0, nb1 = calm(N0[0], P[0], closed), calm(N0[-1], P[-1], closed); na0, na1 = (calm(N0[:, 0], P[:, 0]), calm(N0[:, -1], P[:, -1])) if not closed else (None, None)
        for i in range(kb0): X[kb0 - 1 - i, ka0:ka0 + ns] = P[0] + Ob0 * pr[2][i, 0] + nb0 * pr[2][i, 1]
        for i in range(kb1): X[kb0 + nt + i, ka0:ka0 + ns] = P[-1] + Ob1 * pr[3][i, 0] + nb1 * pr[3][i, 1]
        for j in range(ka0): X[kb0:kb0 + nt, ka0 - 1 - j] = P[:, 0] + Oa0 * pr[0][j, 0] + na0 * pr[0][j, 1]
        for j in range(ka1): X[kb0:kb0 + nt, ka0 + ns + j] = P[:, -1] + Oa1 * pr[1][j, 0] + na1 * pr[1][j, 1]
        if first:
            for i in range(kb0): UV[kb0 - 1 - i, ka0:ka0 + ns] = np.stack([U[0], V[0] - ar[2][i]], -1); D[kb0 - 1 - i, ka0:ka0 + ns] = -ar[2][i]
            for i in range(kb1): UV[kb0 + nt + i, ka0:ka0 + ns] = np.stack([U[-1], V[-1] + ar[3][i]], -1); D[kb0 + nt + i, ka0:ka0 + ns] = -ar[3][i]
            for j in range(ka0): UV[kb0:kb0 + nt, ka0 - 1 - j] = np.stack([U[:, 0] - ar[0][j], V[:, 0]], -1); D[kb0:kb0 + nt, ka0 - 1 - j] = -ar[0][j]
            for j in range(ka1): UV[kb0:kb0 + nt, ka0 + ns + j] = np.stack([U[:, -1] + ar[1][j], V[:, -1]], -1); D[kb0:kb0 + nt, ka0 + ns + j] = -ar[1][j]
        for (kb, pb, ab, Ob, ri, nb), (ka, pa, aa, Oa, ci, na) in [(x, y) for x in ((kb0, pr[2], ar[2], Ob0, 0, nb0), (kb1, pr[3], ar[3], Ob1, -1, nb1)) for y in ((ka0, pr[0], ar[0], Oa0, 0, na0), (ka1, pr[1], ar[1], Oa1, -1, na1))]:
            for i in range(kb):
                for j in range(ka):
                    fi, fj = (i + 1) / kb, (j + 1) / ka; r_ = max(fi, fj); w = (.5 * fj / fi) if fi >= fj else 1 - .5 * fi / fj; o = unit(Ob[ci] * (1 - w) + Oa[ri] * w)
                    gp = lambda p, f: np.array([np.interp(f * len(p), np.arange(len(p) + 1), np.concatenate([[0], p[:, z]])) for z in (0, 1)]); pf = gp(pb, r_) * (1 - w) + gp(pa, r_) * w
                    R = kb0 - 1 - i if ri == 0 else kb0 + nt + i; Q = ka0 - 1 - j if ci == 0 else ka0 + ns + j; X[R, Q] = P[ri, ci] + o * pf[0] + unit(nb[ci] * (1 - w) + na[ri] * w) * pf[1]
                    if first: D[R, Q] = -max(ab[i], aa[j]); UV[R, Q] = [U[ri, ci] + (-aa[j] if ci == 0 else aa[j]), V[ri, ci] + (-ab[i] if ri == 0 else ab[i])]
        return X
    X = extend(P, N0, True); Nlow = grid_normals(Plow, closed) * sg; XL = extend(Plow, Nlow, False); NL = np.zeros((nT, nS, 3)); NL[kb0:kb0 + nt, ka0:ka0 + ns] = Nlow
    p = Part(); p.name, p.bone, p.mat, p.closed, p.imp, p.tone, p.dens, p.group, p.sg = name, bone, mat, closed, imp, tone, dens, group or name.split('.')[0], sg; p.props = props or {}; p.rule = bone if callable(bone) else None; p.free = tuple(r is not None for r in rims)
    p.P, p.UV, p.main, p.size = X, UV, (kb0, kb0 + nt, ka0, ka0 + ns), (float(La.max()), float(Lb.max())); p.N = grid_normals(X, closed) * sg; p.PL = XL; p.NL = np.where(M[..., None], NL, grid_normals(XL, closed) * sg); p.at = {'edge': D}
    da, db = np.full((nT, nS), 9.), np.full((nT, nS), 9.); m_ = (slice(kb0, kb0 + nt), slice(ka0, ka0 + ns)); da[m_] = np.minimum(np.where(rims[0] is not None, c.da0, 9.), np.where(rims[1] is not None, c.da1, 9.)); db[m_] = np.minimum(np.where(rims[2] is not None, c.db0, 9.), np.where(rims[3] is not None, c.db1, 9.))
    for A_ in (da, db): A_[:kb0] = A_[kb0]; A_[kb0 + nt:] = A_[kb0 + nt - 1]; A_[:, :ka0] = A_[:, ka0:ka0 + 1]; A_[:, ka0 + ns:] = A_[:, ka0 + ns - 1:ka0 + ns]
    da[:, :ka0] = D[:, :ka0]; da[:, ka0 + ns:] = D[:, ka0 + ns:]; db[:kb0] = D[:kb0]; db[kb0 + nt:] = D[kb0 + nt:]; p.at['da'], p.at['db'] = da, db
    if detail is not None:
        for k, v in detail(c).items(): F = np.zeros((nT, nS)); F[kb0:kb0 + nt, ka0:ka0 + ns] = v; F[:kb0] = F[kb0]; F[kb0 + nt:] = F[kb0 + nt - 1]; F[:, :ka0] = F[:, ka0:ka0 + 1]; F[:, ka0 + ns:] = F[:, ka0 + ns - 1:ka0 + ns]; p.at[k] = F
    p.ctx = c; curvature(p); weigh(p)
    if add: PARTS.append(p)
    return p

def weigh(p):
    """bone may be a function of the points: evaluated here, stored as {bone: (rows, cols) weights}"""
    b = p.bone(p.P.reshape(-1, 3)) if callable(p.bone) else p.bone
    if isinstance(b, dict): p.bone = {k: np.array(np.broadcast_to(v, (p.P.shape[0] * p.P.shape[1],)), np.float32).reshape(p.P.shape[:2]) for k, v in b.items()}

def curvature(p):
    P, N = p.P, p.N
    def dirc(P, N): d = P[1:] - P[:-1]; k = np.sum((N[1:] - N[:-1]) * d, -1) / np.maximum(np.sum(d * d, -1), 1e-8); r = np.zeros(P.shape[:2]); r[:-1] += k; r[1:] += k; r[1:-1] /= 2; return r
    kb = dirc(P, N); ka = dirc(np.swapaxes(P, 0, 1), np.swapaxes(N, 0, 1)).T; p.at['cvx'] = np.clip(np.maximum(ka, kb), 0, 900); p.at['ccv'] = np.clip(-np.minimum(ka, kb), 0, 900)

def lames(name, S, a, b, count, bone, off=.006, overlap=.4, lift=.0024, tilt=.0032, up=True, bones=None, dive=.0025, **k):
    """overlapping articulated strips from b0 to b1 (each limit may be a function of s). up=True: each lame's b1 end lies over the next one's b0 end is
    reversed: lower index rides on top. a may be a function of the index.
    dive = how far the end that is hidden under the next lame bends inwards, so that it stays under it when the lames turn against each other"""
    out = []; b0, b1 = b
    for i in range(count):
        f = lambda s, x: val(b0, s) + (val(b1, s) - val(b0, s)) * x; lo = (i - (overlap if i else 0)) / count; hi = (i + 1) / count; lay = (count - 1 - i if up else i) * lift
        cov = (1 / (1 + overlap) if i else 1 - overlap); hid = (lambda t: 1 - smooth(0, overlap / (1 + overlap), t)) if up and i else (lambda t, cov=cov: smooth(cov, 1, t)) if not up and i < count - 1 else (lambda t: 0 * t)
        fl = lambda A, B, s, t, lay=lay, hid=hid, dv=dive(i) if callable(dive) else dive: (off(A, B, s, t) if callable(off) else off) + lay + tilt * (t if up else 1 - t) - dv * hid(t)
        kw = {z: (v(i) if callable(v) and z in ('shape_i', 'rim_i') else v) for z, v in k.items()}; sh = kw.pop('shape_i', kw.pop('shape', None)); rm = kw.pop('rim_i', kw.pop('rim', 'cut'))
        out.append(sheet(f'{name}_{i + 1}', S, a(i) if callable(a) else a, (lambda s, lo=lo: f(s, lo), lambda s, hi=hi: f(s, hi)), (bones or [bone] * count)[i], off=fl, shape=sh, rim=rm, group=name, **kw))
    return out

def _finish(name, X, UV, bone, mat, closed, sg, main=None, D=None, **k):
    p = Part(); p.name, p.bone, p.mat, p.closed, p.sg = name, bone, mat, closed, sg; p.imp = k.get('imp', 1.); p.tone = k.get('tone', 0.); p.dens = k.get('dens', 1.); p.group = k.get('group') or name.split('.')[0]
    p.P, p.UV = X, UV; nT, nS = X.shape[:2]; p.main = main or (0, nT, 0, nS); p.N = grid_normals(X, closed) * sg; p.PL = X; p.NL = p.N; p.at = {'edge': np.full((nT, nS), .02) if D is None else D, 'da': np.full((nT, nS), 9.) if k.get('da') is None else k['da'], 'db': np.full((nT, nS), 9.) if k.get('db') is None else k['db']}; p.props = k.get('props') or {}; p.size = (float(np.ptp(UV[..., 0])), float(np.ptp(UV[..., 1]))); p.ctx = None; curvature(p); weigh(p); PARTS.append(p); return p

def resample(pts, step=None, n=None, closed=False):
    pts = np.asarray(pts, float); pts = np.concatenate([pts, pts[:1]]) if closed else pts; L = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(pts, axis=0), axis=1))]); n = n or max(int(math.ceil(L[-1] / step)) + 1, 4); x = np.linspace(0, L[-1], n)
    return np.stack([np.interp(x, L, pts[:, i]) for i in range(pts.shape[1])], -1), x

def soup(parts, step=2):
    """dense surface of some parts as one ray-cast tree, and the part every face belongs to"""
    V, F, own, n = [], [], [], 0
    for k, p in enumerate(parts):
        r, c = [np.unique(np.r_[np.arange(0, m, step), m - 1]) for m in p.P.shape[:2]]; X = np.asarray(p.P, float)[np.ix_(r, c)]; nr, nc = len(r), len(c); i = np.arange(nr * nc).reshape(nr, nc); f = np.stack([i[:-1, :-1], i[:-1, 1:], i[1:, 1:], i[1:, :-1]], -1).reshape(-1, 4); f = np.concatenate([f[:, [0, 1, 2]], f[:, [0, 2, 3]]]); V.append(X.reshape(-1, 3)); F.append(f + n); own.append(np.full(len(f), k)); n += nr * nc
    return BVHTree.FromPolygons(np.concatenate(V).tolist(), np.concatenate(F).tolist()), np.concatenate(own)

def settle(P, N, parts, w, gap=.0011, reach=.030, hold=2, blur=5, turn=1.0):
    """lays the path of a strap on plates as a taut belt lies there: across its width w it rests on the highest points below it and tilts where one side lies on a step.
    returns the path (underside of the strap) and its normals"""
    P, N = np.array(P, float), unit(np.asarray(N, float)); T = unit(np.gradient(P, axis=0)); W = unit(np.cross(T, N)); t, _ = soup(parts); s = np.linspace(-.5, .5, 9) * w; H = np.full((len(P), 9), np.nan); m = 4
    for i in range(len(P)):
        for j in range(9):
            h = t.ray_cast((P[i] + W[i] * s[j] + N[i] * reach).tolist(), (-N[i]).tolist(), 2 * reach)
            if h[0] is not None: H[i, j] = reach - h[3]
    for j in range(9):
        k = np.isfinite(H[:, j])
        if k.any(): H[:, j] = np.interp(np.arange(len(P)), np.where(k)[0], H[k, j])
    H = np.where(np.isfinite(H), H, np.nanmin(H)); best = H[:, m].copy(); sl = np.zeros(len(P))
    for j in range(m):
        for k in range(m + 1, 9): v = (H[:, j] * s[k] - H[:, k] * s[j]) / (s[k] - s[j]); q = v > best; best[q] = v[q]; sl[q] = ((H[:, k] - H[:, j]) / (s[k] - s[j]))[q]
    ker = np.array([1, 4, 6, 4, 1.]) / 16; pad = lambda a: np.convolve(np.pad(a, 2, mode='edge'), ker, 'valid')
    for _ in range(blur): sl = pad(sl)
    sl = sl * turn; need = np.max(H - sl[:, None] * s[None], 1); c = need.copy()
    for _ in range(hold): c = np.maximum(c, np.maximum(np.r_[c[1:], c[-1]], np.r_[c[0], c[:-1]]))
    for _ in range(blur): c = np.maximum(pad(c), need)
    return P + N * (c + gap)[:, None], unit(N - W * sl[:, None])

def strap(name, path, nrm, w=.018, h=.0032, bone='pelvis', mat='leather', res=.0025, taper=None, ends=True, crown=.25, wave=.0004, **k):
    """leather strap along a path lying on a surface. nrm = surface normal per path point. Open profile: left side, top, right side"""
    C, L = resample(path, res); O = np.stack([np.interp(L, np.linspace(0, L[-1], len(nrm)), np.asarray(nrm, float)[:, i]) for i in range(3)], -1); T = unit(np.gradient(C, axis=0)); O = unit(O - T * np.sum(T * O, -1, keepdims=True)); W = np.cross(T, O)
    x = np.array([-1, -1, -.97, -.90, -.72, -.45, 0, .45, .72, .90, .97, 1, 1]); y = np.array([-.15, .55, .85, .97, .93, 1 + crown * .6, 1 + crown, 1 + crown * .6, .93, .97, .85, .55, -.15]); ww = w / 2 * (val(taper, L / L[-1]) if taper else 1 + 0 * L)
    if ends: e = np.minimum(L, L[-1] - L); ww = ww * (1 - .0 * e)
    wv = wave * noise3(C * 60 + 5) + .5 * wave * noise3(C * 170); X = C[:, None] + W[:, None] * (x[None] * ww[:, None])[..., None] + O[:, None] * (y[None] * h + wv[:, None])[..., None]
    if ends: X[0] = X[0] * 0 + C[0] + W[0] * (x * ww[0])[:, None] - O[0] * .0008; X[-1] = C[-1] + W[-1] * (x * ww[-1])[:, None] - O[-1] * .0008
    arc = np.concatenate([[0], np.cumsum(np.hypot(np.diff(x * w / 2), np.diff(y * h)))]); arc -= arc[-1] / 2; UV = np.stack(np.meshgrid(arc, L), -1); D = np.minimum(np.abs(np.abs(x[None]) * ww[:, None] - ww[:, None]) + 0 * L[:, None], np.minimum(L, L[-1] - L)[:, None])
    N = grid_normals(X); sg = 1. if np.sum(N[:, 6] * O) > 0 else -1.; ac = np.abs(np.abs(x[None]) * ww[:, None] - ww[:, None]) + 0 * L[:, None]; al = np.minimum(L, L[-1] - L)[:, None] + 0 * ac; p = _finish(name, X, UV, bone, mat, False, sg, D=D, da=ac, db=al, **k); return p

def cord(name, path, r, bone, mat='steel', n=10, closed=False, res=.003, twist=0, amp=.0, flat=1.0, up=None, lobes=3, **k):
    """round bar, wire, ring or rope along a path. r = radius (number or f(0..1)). twist = turns per metre, amp = strand relief"""
    C, L = resample(path, res, closed=closed); m = len(C)
    if closed: T = unit(np.roll(C[:-1], -1, 0) - np.roll(C[:-1], 1, 0)); T = np.concatenate([T, T[:1]])
    else: T = unit(np.gradient(C, axis=0))
    u = np.asarray(up if up is not None else ([0, 0, 1] if abs(T[0][2]) < .9 else [1, 0, 0]), float); U = np.zeros_like(C); U[0] = unit(u - T[0] * (u @ T[0]))
    if up is not None: U = unit(u - T * (T @ u)[:, None])
    else:
        for i in range(1, m): U[i] = unit(U[i - 1] - T[i] * (U[i - 1] @ T[i]))
        if closed:                                                           # spread the closing twist
            a = math.atan2(np.cross(U[-1], U[0]) @ T[0], U[-1] @ U[0])
            for i in range(m): U[i] = rot(U[i], T[i], math.degrees(a * i / (m - 1)))
    W = np.cross(T, U); th = np.linspace(0, 2 * math.pi, n + 1); R = val(r, L / L[-1])[:, None] * (1 + amp * np.abs(np.sin(lobes / 2 * (th[None] + twist * L[:, None] * 2 * math.pi)))) ; X = C[:, None] + U[:, None] * (R * np.cos(th) * flat)[..., None] + W[:, None] * (R * np.sin(th))[..., None]; X[:, -1] = X[:, 0]
    rr = float(np.mean(val(r, L / L[-1]))); UV = np.stack(np.meshgrid(th * rr, L), -1); N = grid_normals(X, True); sg = 1. if np.sum(N * (X - C[:, None])) > 0 else -1.; return _finish(name, X, UV, bone, mat, True, sg, **k)

def on(S, ab, off=.004, n=24):
    """points and normals of a path [(a, b), ...] on a surface"""
    ab = np.asarray(ab, float); u = np.linspace(0, 1, len(ab)); x = np.linspace(0, 1, n); a, b = [curve(*zip(u, ab[:, i]))(x) if len(ab) > 2 else np.interp(x, u, ab[:, i]) for i in (0, 1)]
    P = S(a, b, off); N = unit(S(a, b, off + .004) - P); return P, N

def buckle(name, c, t, n, w=.018, bone='pelvis', mat='brass', size=1.0, tongue=True, **k):
    """D-buckle at c, strap direction t, surface normal n"""
    n = unit(n); t = unit(np.asarray(t, float) - n * (np.asarray(t, float) @ n)); s = np.cross(n, t); hw, hl = (w / 2 + .0045) * size, .0105 * size; c = np.asarray(c, float) + n * .0035
    large = w * size > .035; q = np.linspace(0, 2 * math.pi, 80 if large else 40, endpoint=False); e = 3.2; x = np.sign(np.cos(q)) * np.abs(np.cos(q)) ** (2 / e) * hw; y = np.sign(np.sin(q)) * np.abs(np.sin(q)) ** (2 / e) * hl
    pts = c + s * x[:, None] + t * y[:, None] + n * (.0012 * np.cos(q * 2))[:, None]; f = cord(name, pts, .0021 * size, bone, mat, n=8, closed=True, res=.0022, group='Buckle', dens=1.3, imp=1.5, **k); big = w * size > .0165
    f.rows = [int(i) for i in np.linspace(0, len(f.P) - 1, 25 if large else 13).round()]; f.cols = [0, 2, 4, 6, 8] if large else [0, 3, 6, 8]
    if tongue: cord(name + 't', [c - t * hl * .95 + n * .0012, c + n * .0030, c + t * hl * 1.12 + n * .0022], lambda x: .0016 * size * (1 - .45 * x), bone, mat, n=6, res=.003, group='Buckle', dens=1.2, imp=.8, **k)

def disc(p):
    """round charts for round plates (Fan): the grid is polar, so its rows become circles in the texture too"""
    r = p.UV[..., 1]; r = r - r[p.main[0]].mean() + .0012; th = np.linspace(0, 2 * math.pi, p.UV.shape[1])[None]; p.UV = np.stack([r * np.cos(th), r * np.sin(th)], -1); return p

def chart(p, f):
    """texture chart of a plate from a projection f(P) -> (u, v) in metres instead of lengths along the grid lines, which shear where a round corner squeezes the grid. Rims are laid out square to their border"""
    r0, r1, c0, c1 = p.main; O = p.UV; M = np.asarray(f(p.P[r0:r1, c0:c1]), float); i, j = (r1 - r0) // 2, (c1 - c0) // 2; o = O[r0:r1, c0:c1]
    M = np.stack([M[..., 0] * np.sign((M[i, -1, 0] - M[i, 0, 0]) * (o[i, -1, 0] - o[i, 0, 0])), M[..., 1] * np.sign((M[-1, j, 1] - M[0, j, 1]) * (o[-1, j, 1] - o[0, j, 1]))], -1); M = M - M[i, j] + o[i, j]
    def away(e, inn): t = np.gradient(e, axis=0); n = unit(np.stack([t[:, 1], -t[:, 0]], -1) + 1e-12); return n * np.sign(np.sum(n * (e - inn), -1).mean() + 1e-12)
    nb = {-1: away(M[0], M[2]), 1: away(M[-1], M[-3])}; na = {-1: away(M[:, 0], M[:, 2]), 1: away(M[:, -1], M[:, -3])}; UV = np.zeros_like(O); UV[r0:r1, c0:c1] = M; R_, C_ = np.arange(O.shape[0]), np.arange(O.shape[1])
    lb = np.where(R_ < r0, np.abs(O[:, j + c0, 1] - O[r0, j + c0, 1]), np.where(R_ >= r1, np.abs(O[:, j + c0, 1] - O[r1 - 1, j + c0, 1]), 0)); la = np.where(C_ < c0, np.abs(O[i + r0, :, 0] - O[i + r0, c0, 0]), np.where(C_ >= c1, np.abs(O[i + r0, :, 0] - O[i + r0, c1 - 1, 0]), 0))
    for r in R_:
        for c in C_:
            sb, sa = (-1 if r < r0 else 1 if r >= r1 else 0), (-1 if c < c0 else 1 if c >= c1 else 0)
            if not sb and not sa: continue
            y, x = min(max(r, r0), r1 - 1) - r0, min(max(c, c0), c1 - 1) - c0; w = la[c] / (la[c] + lb[r]); d = (nb[sb][x] * (1 - w) if sb else 0) + (na[sa][y] * w if sa else 0); UV[r, c] = M[y, x] + unit(d) * max(la[c], lb[r])
    p.UV = UV; return p

def rivet(c, n, bone, r=.0042, h=.62, mat='steel', kind=None):
    if callable(bone): bone = {k: float(np.asarray(v).ravel()[0]) for k, v in bone(np.asarray(c, float)[None]).items()}
    RIVETS.append((np.asarray(c, float), unit(n), bone, r, h, mat))

def rivets(p, side, inset=.009, every=.03, r=.0036, h=.62, mat='steel', skip=None, lo=0., hi=1., count=None):
    """rivets on a finished plate, parallel to a border. side: a A (first/last column) b B (first/last row)"""
    r0, r1, c0, c1 = p.main; P, N = p.P[r0:r1, c0:c1], p.N[r0:r1, c0:c1]; c = p.ctx; D = {'a': c.da0, 'A': c.da1, 'b': c.db0, 'B': c.db1}[side]
    if side in 'aA': P, N, D = np.swapaxes(P, 0, 1), np.swapaxes(N, 0, 1), D.T
    if side in 'AB': P, N, D = P[::-1], N[::-1], D[::-1]
    j = np.arange(P.shape[1]); i = np.argmax(D >= inset, 0); i = np.maximum(i, 1); f = np.clip((inset - D[i - 1, j]) / np.maximum(D[i, j] - D[i - 1, j], 1e-9), 0, 1)[:, None]; lp, ln = lerp(P[i - 1, j], P[i, j], f), lerp(N[i - 1, j], N[i, j], f)
    L = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(lp, axis=0), axis=1))]); a, b = lo * L[-1], hi * L[-1]; k = count or max(int(round((b - a) / every)), 1); x = a + (np.arange(k) + .5) / k * (b - a)
    for m, q in enumerate(x):
        if skip and skip(m, q / L[-1]): continue
        rivet([np.interp(q, L, lp[:, z]) for z in range(3)], [np.interp(q, L, ln[:, z]) for z in range(3)], p.bone if isinstance(p.bone, str) else p.rule, r, h, mat)

swap = lambda n: n[:-2] + ('_r' if n.endswith('_l') else '_l') if n[-2:] in ('_l', '_r') else n
def mirror(parts, rivs=(), move=False):
    """right-hand copies: x -> -x, _l bones -> _r, '.L' -> '.R'. move = drop the left originals"""
    F = np.array([-1., 1, 1]); res = []; rivs = list(rivs)
    if move:
        ids = set(map(id, parts)); PARTS[:] = [p for p in PARTS if id(p) not in ids]; ids = set(map(id, rivs)); RIVETS[:] = [r for r in RIVETS if id(r) not in ids]
    for p in parts:
        q = Part(); q.__dict__.update(p.__dict__); q.name = p.name.replace('.L', '.R'); q.group = p.group.replace('.L', '.R'); q.bone = swap(p.bone) if isinstance(p.bone, str) else {swap(k): v for k, v in p.bone.items()}; q.P, q.PL, q.N, q.NL = p.P * F, p.PL * F, p.N * F, p.NL * F; q.sg = -p.sg; q.at = dict(p.at); PARTS.append(q); res.append(q)
    for c, n, b, r, h, m in rivs: RIVETS.append((c * F, n * F, swap(b) if isinstance(b, str) else {swap(k): v for k, v in b.items()}, r, h, m))
    return res

class side:
    """with side('R'): everything built inside is moved to the right. with side('LR'): built once, mirrored to both sides"""
    def __init__(self, s): self.s = s
    def __enter__(self): self.p, self.r = len(PARTS), len(RIVETS); return self
    def __exit__(self, *e):
        if not e[0] and 'R' in self.s: mirror(PARTS[self.p:], RIVETS[self.r:], move=self.s == 'R')

# ------------------------------------------------------------------------------------------------------- triangle budget
def _keep(P, tol, forced, lines=28, maxspan=64):
    """greedy longest spans along axis 0 whose chords stay within tol of every fine point"""
    n = len(P); fs = np.array(sorted(set([0, n - 1]) | set(i for i in forced if 0 <= i < n))); keep = [0]; i = 0; t2 = tol * tol
    if P.shape[1] > lines: P = P[:, np.unique(np.linspace(0, P.shape[1] - 1, lines).astype(int))]
    P = P.astype(np.float32)
    def ok(i, j):
        if j - i < 2: return True
        x = P[i + 1:j:1 if j - i < 12 else (j - i) // 8]; d = P[j] - P[i]; r = x - P[i]; k = np.einsum('ijk,jk->ij', r, d) / np.maximum(np.einsum('jk,jk->j', d, d), 1e-12); e = r - d * k[..., None]; return float(np.einsum('ijk,ijk->ij', e, e).max()) <= t2
    st = 4
    while i < n - 1:
        lim = min(int(fs[np.searchsorted(fs, i, 'right')]), i + maxspan); lo, hi = i + 1, min(i + st, lim)            # gallop from the last span, then bisect
        while ok(i, hi):
            lo = hi
            if hi == lim: break
            hi = min(i + (hi - i) * 2, lim)
        while hi - lo > 1: m = (lo + hi) // 2; lo, hi = (m, hi) if ok(i, m) else (lo, m)
        keep.append(lo); st = max(lo - i, 2); i = lo
    return np.array(keep)

def select(p, tol, inner=False, lines=28):
    t = tol / p.imp; r0, r1, c0, c1 = p.main; fr = [r0, r1 - 1] + list(getattr(p, 'rows', [])); fc = [c0, c1 - 1] + list(getattr(p, 'cols', []))
    if inner: fr += [r0 + 2, r1 - 3]; fc += [c0 + 2, c1 - 3]                      # keeps per-vertex edge data tight in previews
    if p.closed: fc = [0, p.P.shape[1] // 3, 2 * p.P.shape[1] // 3, p.P.shape[1] - 1]
    X = p.P if inner else p.PL; return _keep(X, t, fr, lines), _keep(np.swapaxes(X, 0, 1), t, fc, lines)

OUTLINE = .45                                                                  # borders are held to this share of the tolerance: a jagged outline shows long before a flat field does
def refine(p, t):
    """the game mesh of a part: rows as in select(), but every row keeps only the columns it needs itself, and borders are finer than fields. Neighbouring rows are zipped together, so there are no cracks.
    returns rows, cols (all columns any row needs), a map vertex -> vertex on the rows x cols grid that collapses what is not needed, and the number of triangles"""
    X = np.asarray(p.PL, np.float32); nr, nc = X.shape[:2]; r0, r1, c0, c1 = p.main; tt = t / p.imp; to = tt * OUTLINE; rows, _ = select(p, t); fr = [r0, r1 - 1] + list(getattr(p, 'rows', []))
    fa0, fa1, fb0, fb1 = getattr(p, 'free', (True,) * 4)
    if not p.closed:
        for c in ({0, c0} if fa0 else set()) | ({c1 - 1, nc - 1} if fa1 else set()): rows = np.union1d(rows, _keep(X[:, c:c + 1], to, fr))
    fc = [0, nc // 3, 2 * nc // 3, nc - 1] if p.closed else [c0, c1 - 1]; must = sorted(set(fc) | set(getattr(p, 'cols', []))); K = [None] * len(rows)
    for free, group in ((fb0, [i for i, r in enumerate(rows) if r <= r0]), (fb1, [i for i, r in enumerate(rows) if r >= r1 - 1])):      # a border and its rim share their columns, or the inside of the rim cuts through the outside
        k = _keep(np.stack([X[rows[i]] for i in group], 1), to if free else tt * 1.8, must if free or p.closed else fc)
        for i in group: K[i] = k
    for i, r in enumerate(rows):
        if K[i] is None: K[i] = _keep(X[r][:, None], tt, must if p.closed else fc)
    cols = np.unique(np.concatenate(K)); m = np.empty((len(rows), len(cols)), int)
    for i, k in enumerate(K): j = np.searchsorted(cols, k); mid = (cols[j][1:] + cols[j][:-1]) / 2.; m[i] = i * len(cols) + j[np.searchsorted(mid, cols)]
    n = np.array([len(k) - 1 for k in K]); return rows, cols, m.ravel(), int((n[1:] + n[:-1]).sum())

def count(sel): return sum(2 * (len(r) - 1) * (len(c) - 1) for r, c in sel)
def budget(parts, target):
    """tolerance (metres) at which all parts together have about target triangles"""
    lo, hi = .00015, .0016
    for _ in range(6): m = math.sqrt(lo * hi); lo, hi = (lo, m) if count([select(p, m, lines=10) for p in parts]) < target else (m, hi)
    t = math.sqrt(lo * hi)
    for _ in range(4):                                                           # exact count, small corrections
        n = count([select(p, t) for p in parts])
        if target * .97 < n <= target: break
        t *= (n / target) ** 1.15 * 1.004
    return t

# ---------------------------------------------------------------------------------------------------------------- cache
CACHE = os.path.join(os.environ.get('KNIGHT_WORK', '/tmp/oswald-knight'), 'cache')
def section(name, B):
    """builds one module's parts, or loads them if neither the module nor the kernel changed"""
    import hashlib, pickle, importlib; here = os.path.dirname(os.path.abspath(__file__)); src = [name + '.py', 'forge.py'] + (['torso.py'] if name in ('legs', 'cloth', 'gear', 'arms') else []) + (['cloth.py'] if name in ('gear', 'arms') else []) + (['arms.py'] if name == 'hands' else []) + (['legs.py'] if name in ('under', 'gear') else []); k = hashlib.md5(b''.join(open(os.path.join(here, f), 'rb').read() for f in src)).hexdigest()[:12]; f = os.path.join(CACHE, f'{name}_{k}.pkl')
    if os.path.exists(f): P, R = pickle.load(open(f, 'rb')); PARTS.extend(P); RIVETS.extend(R); return
    a, b = len(PARTS), len(RIVETS); importlib.import_module(name).build(B); os.makedirs(CACHE, exist_ok=True)
    for p in PARTS[a:]: p.ctx = p.rule = None; p.P, p.PL, p.N, p.NL, p.UV = [x.astype(np.float32) for x in (p.P, p.PL, p.N, p.NL, p.UV)]; p.at = {k: v.astype(np.float32) for k, v in p.at.items()}
    for x in os.listdir(CACHE):
        if x.startswith(name + '_'): os.remove(os.path.join(CACHE, x))
    pickle.dump((PARTS[a:], RIVETS[b:]), open(f, 'wb'), -1)

# -------------------------------------------------------------------------------------------------------- blender meshes
def mesh_of(p, r, c, low=False):
    """triangulated mesh of the chosen rows/cols. loops carry uv (metric), verts carry normals and data"""
    X = (p.PL if low else p.P)[np.ix_(r, c)]; N = (p.NL if low else p.N)[np.ix_(r, c)]; nt, ns = len(r), len(c); idx = np.arange(nt * ns).reshape(nt, ns); q = np.stack([idx[:-1, :-1], idx[:-1, 1:], idx[1:, 1:], idx[1:, :-1]], -1).reshape(-1, 4)
    v = X.reshape(-1, 3); d1 = np.linalg.norm(v[q[:, 0]] - v[q[:, 2]], axis=1); d2 = np.linalg.norm(v[q[:, 1]] - v[q[:, 3]], axis=1); s = d1 <= d2
    F = np.concatenate([np.where(s[:, None], q[:, [0, 1, 2]], q[:, [0, 1, 3]]), np.where(s[:, None], q[:, [0, 2, 3]], q[:, [1, 2, 3]])])
    if p.sg < 0: F = F[:, ::-1]
    # orientation: compare with normals once
    fn = np.cross(v[F[:, 1]] - v[F[:, 0]], v[F[:, 2]] - v[F[:, 0]]); 
    if np.sum(fn * N.reshape(-1, 3)[F[:, 0]]) < 0: F = F[:, ::-1]
    return v, N.reshape(-1, 3), p.UV[np.ix_(r, c)].reshape(-1, 2), F, np.stack(np.meshgrid(r, c, indexing='ij'), -1).reshape(-1, 2)

def fast_mesh(name, V, F, N=None, uvs=None, attrs=None):
    """triangle mesh straight from arrays"""
    me = bpy.data.meshes.new(name); nv, nf = len(V), len(F); me.vertices.add(nv); me.vertices.foreach_set('co', np.asarray(V, np.float32).ravel()); me.loops.add(nf * 3); me.loops.foreach_set('vertex_index', np.asarray(F, np.int32).ravel()); me.polygons.add(nf); me.polygons.foreach_set('loop_start', np.arange(0, nf * 3, 3, dtype=np.int32))
    for k, u in (uvs or {}).items(): me.uv_layers.new(name=k).data.foreach_set('uv', np.asarray(u, np.float32)[F.ravel()].ravel())
    for k, v in (attrs or {}).items(): v = np.asarray(v, np.float32); me.attributes.new(k, 'FLOAT' if v.ndim == 1 else 'FLOAT_VECTOR', 'POINT').data.foreach_set('value' if v.ndim == 1 else 'vector', v.ravel())
    me.polygons.foreach_set('use_smooth', np.ones(nf, bool)); me.update(calc_edges=True)
    if N is not None: me.normals_split_custom_set_from_vertices(np.asarray(N, np.float32).tolist())
    return me

def weights(o, blocks):
    """blocks: [({bone: weight array or None}, vertex count)] in vertex order"""
    W, k = {}, 0
    for d, m in blocks:
        for bn, w in d.items(): W.setdefault(bn, []).append((k, m, w))
        k += m
    for bn, L in W.items():
        g = o.vertex_groups.get(bn) or o.vertex_groups.new(name=bn)
        for k, m, w in L:
            if w is None: g.add(list(range(k, k + m)), 1.0, 'REPLACE')
            else:
                for q in np.unique(np.round(w[w > .0051], 2)): g.add((k + np.where(np.abs(w - q) <= .00501)[0]).tolist(), float(max(q, .01)), 'REPLACE')
def rigged(o): md = o.modifiers.new('Armature', 'ARMATURE'); md.object = bpy.data.objects['Rig']; o.parent = bpy.data.objects['Rig']; return o

def gather(items, low=False):
    """items: (part, rows, cols) -> dict of joined arrays"""
    G = dict(V=[], N=[], UV=[], F=[], rc=[], pi=[], blocks=[]); base = 0
    for pi, (p, r, c) in enumerate(items):
        v, n, uv, f, rc = mesh_of(p, r, c, low); G['V'].append(v); G['N'].append(n); G['UV'].append(uv); G['F'].append(f + base); base += len(v); G['rc'].append(rc); G['pi'].append(np.full(len(v), pi)); G['blocks'].append(({p.bone: None} if isinstance(p.bone, str) else {k: w[np.ix_(r, c)].ravel() for k, w in p.bone.items()}, len(v)))
    return {k: (v if k == 'blocks' else np.concatenate(v)) for k, v in G.items()}

def join(items, name, mat):
    """preview object from (part, rows, cols) items"""
    G = gather(items); at = {k: np.concatenate([p.at[k][np.ix_(r, c)].ravel() for p, r, c in items]) for k in ('edge', 'cvx', 'ccv')}; me = fast_mesh(name, G['V'], G['F'], G['N'], {'UVMap': G['UV']}, at); o = bpy.data.objects.new(name, me); bpy.context.scene.collection.objects.link(o); weights(o, G['blocks']); rigged(o); me.materials.append(mat); return o, G

GAD = 10                                                                       # number of segments that stands for the studs on the knuckles: not a dome but a low cone with a worn tip and a small step at its foot
def rivet_part(seg=8, rings=3):
    """one unit rivet as a small grid (rings x seg), radius 1, height 1"""
    if seg == GAD: q, th = np.array([.02, .16, .55, .97, 1.]) if rings > 2 else np.array([.02, .30, .97, 1.]), np.linspace(0, 2 * math.pi, seg + 1); z = np.where(q > .98, .0, 1.10 - np.sqrt(q * q + .010)); return np.stack([q[:, None] * np.cos(th), q[:, None] * np.sin(th), z[:, None] + 0 * th], -1)
    ph = np.linspace(.02, 1, rings + 1) * math.pi / 2; th = np.linspace(0, 2 * math.pi, seg + 1); P = np.stack([np.sin(ph)[:, None] * np.cos(th), np.sin(ph)[:, None] * np.sin(th), np.cos(ph)[:, None] + 0 * th], -1); return P
