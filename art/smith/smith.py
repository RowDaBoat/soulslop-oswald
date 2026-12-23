"""SMITH: an armourer's toolkit for Blender.

Every plate is a clean quad grid on a smooth *surface* fitted to the real body, shaped by functions (keel, flutes, bulge, flare,
cusped borders) and finished like real plate: raised border band, rolled rim, rivets. Plates are rigid: one plate, one bone.

    from smith import *
    B = Body('knight')
    torso = B.torso()                                   # anatomical tube, angle 0 = front, +90 = left side, 180 = back
    plate('Breast', torso, a=(-88, 88), b=(z0, z1), ...)

Units are metres and degrees. Z up, facing -Y, +X is the character's left.
"""
import bpy, bmesh, math, os
import numpy as np
from mathutils import Vector, Matrix
from mathutils.bvhtree import BVHTree

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
rad = np.radians
def unit(v): v = np.asarray(v, float); return v / np.maximum(np.linalg.norm(v, axis=-1, keepdims=True), 1e-12)
def smooth(e0, e1, x): t = np.clip((np.asarray(x, float) - e0) / (e1 - e0 + 1e-12), 0, 1); return t * t * (3 - 2 * t)
def bump(x, c, w): return np.exp(-((np.asarray(x, float) - c) / w) ** 2)
def ridge(x, w): return np.exp(-np.abs(np.asarray(x, float)) / w)          # crisp keel, use a small w
def soft_ridge(x, w, r=.25): x = np.asarray(x, float) / w; return np.exp(-(np.sqrt(x * x + r * r) - r))
def curve(*pts):
    """smooth monotone-ish curve through (x, y) points -> function"""
    X = np.array([p[0] for p in pts], float); Y = np.array([p[1] for p in pts], float); n = len(X)
    if n == 1: return lambda x: np.full_like(np.asarray(x, float), Y[0])
    d = np.diff(Y) / np.diff(X); m = np.empty(n); m[0], m[-1] = d[0], d[-1]
    for i in range(1, n - 1): m[i] = 0 if d[i - 1] * d[i] <= 0 else 2 * d[i - 1] * d[i] / (d[i - 1] + d[i])
    def f(x):
        x = np.clip(np.asarray(x, float), X[0], X[-1]); k = np.clip(np.searchsorted(X, x) - 1, 0, n - 2); h = X[k + 1] - X[k]; t = (x - X[k]) / h
        return (2 * t**3 - 3 * t**2 + 1) * Y[k] + (t**3 - 2 * t**2 + t) * h * m[k] + (-2 * t**3 + 3 * t**2) * Y[k + 1] + (t**3 - t**2) * h * m[k + 1]
    return f

# ---------------------------------------------------------------------------------------------------------------- body
class Body:
    def __init__(self, who):
        bpy.ops.wm.open_mainfile(filepath=os.path.join(ROOT, f'art/base/{who}_base.blend'), load_ui=False)
        self.who, self.rig, self.obj = who, bpy.data.objects['Rig'], bpy.data.objects['Body']; me = self.obj.data
        self.V = np.array([v.co for v in me.vertices]); self.F = [tuple(p.vertices) for p in me.polygons]
        names = [g.name for g in self.obj.vertex_groups]; self.dom = []
        for v in me.vertices:
            g = max(v.groups, key=lambda g: g.weight, default=None); self.dom.append(names[g.group] if g else '')
        self.col = bpy.data.collections.new('Armour'); bpy.context.scene.collection.children.link(self.col)
    def head(self, b): return np.array(self.rig.data.bones[b].head_local)
    def tail(self, b): return np.array(self.rig.data.bones[b].tail_local)
    def bvh(self, *prefix):
        ok = [any(d.startswith(p) for p in prefix) for d in self.dom]
        return BVHTree.FromPolygons([Vector(v) for v in self.V], [f for f in self.F if all(ok[i] for i in f)])
    def torso(self, harmonics=5, **k):
        t = self.bvh('spine', 'pelvis', 'clavicle', 'neck', 'thigh'); zs = np.linspace(.86, 1.56, 15) * self.V[:, 2].max() / 1.8; P = []
        for z in zs:
            f, b = t.ray_cast(Vector((0.012, -1, z)), Vector((0, 1, 0))), t.ray_cast(Vector((0.012, 1, z)), Vector((0, -1, 0)))
            P.append([0, (f[0].y + b[0].y) / 2 if f[0] and b[0] else (P[-1][1] if P else 0), z])
        P = np.array(P); P[:, 1] = np.polyval(np.polyfit(P[:, 2], P[:, 1], 3), P[:, 2])
        return Tube(t, P, (0, -1, 0), harmonics=harmonics, sym=True, zparam=True, **k)
    def limb(self, a, b, bones, front, ext=(0, 0), harmonics=3, **k):
        """tube from joint a to joint b (names or points). b-parameter runs 0..1 between them, ext extends beyond the ends"""
        A = self.head(a) if isinstance(a, str) else np.array(a, float); C = self.head(b) if isinstance(b, str) else np.array(b, float)
        return Tube(self.bvh(*bones), np.array([A + (C - A) * t for t in np.linspace(-ext[0], 1 + ext[1], 9)]), front, harmonics=harmonics, prange=(-ext[0], 1 + ext[1]), **k)

class Tube:
    """Smooth star-shaped tube around an axis, fitted to the body by ray casting and low-passed so it has no muscle noise.
    S(a, b, off): a = degrees around the axis (0 = front), b = position along it, off = clearance in metres."""
    def __init__(self, bvh, axis, front, harmonics=4, nb=40, na=72, sym=False, zparam=False, prange=(0, 1), maxr=.32, sigma=1.6):
        axis = np.asarray(axis, float); n = len(axis); u = np.linspace(prange[0], prange[1], n)
        self.p = axis[:, 2] if zparam else u; self.lo, self.hi = self.p[0], self.p[-1]
        self.ax = [curve(*zip(self.p, axis[:, i])) for i in range(3)]; self.front = np.array(front, float)
        bs = np.linspace(self.lo, self.hi, nb); th = np.arange(na) * 360 / na; R = np.full((nb, na), np.nan)
        for i, b in enumerate(bs):
            C, F, S, _ = self.frame(np.array([b]))
            for j, t in enumerate(th):
                d = F[0] * math.cos(rad(t)) + S[0] * math.sin(rad(t)); h = bvh.ray_cast(Vector(C[0]), Vector(d), maxr)
                if h[0] is not None: R[i, j] = h[3]
        for i in range(nb):                                                     # fill gaps round the ring, then along the axis
            ok = ~np.isnan(R[i])
            if ok.sum() >= na * .3: R[i] = np.interp(np.arange(na), np.concatenate([np.where(ok)[0] - na, np.where(ok)[0], np.where(ok)[0] + na]), np.tile(R[i][ok], 3))
            else: R[i] = np.nan
        good = np.where(~np.isnan(R[:, 0]))[0]
        for j in range(na): R[:, j] = np.interp(np.arange(nb), good, R[good, j])
        if sym: R = (R + np.roll(R[:, ::-1], 1, axis=1)) / 2
        c = np.fft.rfft(R, axis=1) / na; k = np.arange(c.shape[1]); c *= np.exp(-(k / (harmonics + .5)) ** 4)
        g = np.exp(-(np.arange(-6, 7) / sigma) ** 2 / 2); g /= g.sum(); c = np.stack([np.convolve(np.pad(c[:, q], 6, 'edge'), g, 'valid') for q in range(harmonics + 3)], 1)
        self.co = [(curve(*zip(bs, c[:, q].real)), curve(*zip(bs, c[:, q].imag))) for q in range(c.shape[1])]
    def frame(self, b):
        b = np.asarray(b, float); e = (self.hi - self.lo) * 1e-3; P = lambda x: np.stack([f(x) for f in self.ax], -1)
        T = unit(P(np.minimum(b + e, self.hi)) - P(np.maximum(b - e, self.lo))); F = unit(self.front - T * (T @ self.front)[..., None]); return P(b), F, np.cross(F, T) * self.hand(F, T), T
    def hand(self, F, T): return 1.0
    def radius(self, a, b):
        t = rad(np.asarray(a, float)); r = self.co[0][0](b)
        for q in range(1, len(self.co)): r = r + 2 * (self.co[q][0](b) * np.cos(q * t) - self.co[q][1](b) * np.sin(q * t))
        return r
    def __call__(self, a, b, off=0):
        b = np.clip(b, self.lo, self.hi) if False else np.asarray(b, float); C, F, S, T = self.frame(b); t = rad(np.asarray(a, float))[..., None]
        return C + (F * np.cos(t) + S * np.sin(t)) * (self.radius(a, b) + off)[..., None]

class Dome:
    """Star-shaped cap around a centre. a = degrees around 'pole->...' see below, b = degrees from the pole.
    pole points through the middle of the cap, up is the zero direction of a. radii = (pole, up, side)."""
    def __init__(self, c, pole, up, radii, power=2.0):
        self.c = np.array(c, float); self.p = unit(pole); u = np.array(up, float); self.u = unit(u - self.p * (u @ self.p)); self.s = np.cross(self.p, self.u); self.r = radii; self.e = power
    def __call__(self, a, b, off=0):
        a, b = rad(np.asarray(a, float)), rad(np.asarray(b, float)); x, y, z = np.cos(b), np.sin(b) * np.cos(a), np.sin(b) * np.sin(a)
        k = (np.abs(x / self.r[0]) ** self.e + np.abs(y / self.r[1]) ** self.e + np.abs(z / self.r[2]) ** self.e) ** (-1 / self.e)
        return self.c + (self.p * x[..., None] + self.u * y[..., None] + self.s * z[..., None]) * (k + off)[..., None]

class Loft:
    """Closed form from horizontal sections, for helms: knots = [(z, front, back, half width, keel, squareness)], y0 = centre line.
    a = degrees (0 = front), b = z. keel > 0 pulls the front into a ridge, squareness 2 = ellipse, more = boxier."""
    def __init__(self, knots, y0=0.0, x0=0.0):
        z = [k[0] for k in knots]; self.f = [curve(*zip(z, [k[i] for k in knots])) for i in range(1, 6)]; self.y0, self.x0, self.lo, self.hi = y0, x0, z[0], z[-1]
    def __call__(self, a, b, off=0):
        t = rad(np.asarray(a, float)); b = np.asarray(b, float); fr, bk, w, keel, sq = [f(b) for f in self.f]
        c, s = np.cos(t), np.sin(t); d = np.where(c > 0, fr, bk); n = np.maximum(sq, 1.2)
        r = (np.abs(c / np.maximum(d, 1e-4)) ** n + np.abs(s / np.maximum(w, 1e-4)) ** n) ** (-1 / n)
        aa = (np.asarray(a, float) + 180) % 360 - 180; r = r + keel * np.exp(-np.abs(aa) / 11.0) + off
        return np.stack([self.x0 + r * s, self.y0 - r * c, b], -1)

# --------------------------------------------------------------------------------------------------------------- plates
PLATES = []
def _val(f, x): return f(x) if callable(f) else np.full_like(np.asarray(x, float), float(f))
def _knots(L, n, band, both):
    """grid positions 0..1 with tight loops at the border band so its step stays crisp"""
    if not band: return np.linspace(0, 1, n)
    w = min(band / max(L, 1e-6), .2); e = w * .22; edge = [0, w - e, w + e]
    mid = np.linspace(w + e, 1 - (w + e if both else 0), max(n - (4 if both else 2), 3))
    return np.array(edge[:2] + list(mid) + ([1 - w + e, 1] if both else []))

def plate(name, S, a, b, bone, n=(33, 17), off=.006, shape=None, band=0.0, band_h=.0012, roll=.0028, roll_seg=5, closed=False, mat='steel', bone_mix=None, rivets=None, flip=False, edges='all', props=None):
    """One plate. S = surface, a = (a0, a1), b = (b0, b1): numbers or functions. a-limits are functions of t (0..1 along b), b-limits functions of s (0..1 across a).
    off = clearance (number or f(A, B, s, t)), shape(A, B, s, t, d) = extra height along the normal, d = distance to the border in metres.
    band/band_h = raised border, roll = radius of the rolled rim. props = custom properties for the final materials, e.g. dict(trim=.012, orn='scroll') (see README).
    Returns the object."""
    s = np.linspace(0, 1, n[0]); t = np.linspace(0, 1, n[1])
    def grid(s, t):
        s_, t_ = np.meshgrid(s, t); A = _val(a[0], t_) * (1 - s_) + _val(a[1], t_) * s_; Bb = _val(b[0], s_) * (1 - t_) + _val(b[1], s_) * t_; return s_, t_, A, Bb
    def surf(s, t):
        s_, t_, A, Bb = grid(s, t); o = off(A, Bb, s_, t_) if callable(off) else off; return s_, t_, A, Bb, S(A, Bb, o + 0 * A)
    P = surf(s, t)[4]; La = np.linalg.norm(np.diff(P, axis=1), axis=2).sum(1).max(); Lb = np.linalg.norm(np.diff(P, axis=0), axis=2).sum(0).max()
    if band: s = np.linspace(0, 1, n[0]) if closed else _knots(La, n[0], band, True); t = _knots(Lb, n[1], band, True)
    s_, t_, A, Bb, P = surf(s, t); nt, ns = A.shape
    def normals(P):
        da = np.gradient(P, axis=1); db = np.gradient(P, axis=0)
        if closed: da[:, 0] = da[:, -1] = (P[:, 1] - P[:, -2]) / 2
        return unit(np.cross(da, db))
    N = normals(P); C = P.mean((0, 1)); ctr = S(A.mean() + 0 * A[:1, :1], Bb.mean() + 0 * A[:1, :1], -.05 + 0 * A[:1, :1])[0, 0]
    sg = 1.0 if np.sum(N[nt // 2, ns // 2] * (P[nt // 2, ns // 2] - ctr)) > 0 else -1.0
    if flip: sg = -sg
    N = N * sg
    ca = np.concatenate([np.zeros((nt, 1)), np.cumsum(np.linalg.norm(np.diff(P, axis=1), axis=2), 1)], 1); cb = np.concatenate([np.zeros((1, ns)), np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=2), 0)], 0)
    da = np.full_like(ca, 9.) if closed else np.minimum(ca, ca[:, -1:] - ca); db = np.minimum(cb, cb[-1:] - cb); d = np.minimum(da, db)
    h = np.zeros_like(d)
    if shape: h = h + shape(A, Bb, s_, t_, d)
    if band: h = h + band_h * (1 - smooth(band * .8, band * 1.2, d))
    P = P + N * h[..., None]; N = normals(P) * sg
    verts = [P.reshape(-1, 3)]; uv = [np.stack([ca, cb], -1).reshape(-1, 2)]; idx = np.arange(nt * ns).reshape(nt, ns); faces = []
    ua = [uv[0]]; side = [np.stack([da, db, 0 * da], -1).reshape(-1, 3)]; strip = [np.stack([ca - ca[:, -1:] / 2, cb - cb[-1:] / 2, 0 * ca], -1).reshape(-1, 3)]     # for materials.py
    q = np.stack([idx[:-1, :-1], idx[:-1, 1:], idx[1:, 1:], idx[1:, :-1]], -1).reshape(-1, 4); faces.append(q if sg > 0 else q[:, ::-1])
    edge_d = [d.reshape(-1)]; base = nt * ns
    def rim(loop, L, closed_loop):
        """sweeps the rolled edge along a border. L: vertex indices, loop: (n,3) points"""
        nonlocal base
        X, NN = P.reshape(-1, 3)[L], N.reshape(-1, 3)[L]; m = len(L)
        e = np.roll(X, -1, 0) - np.roll(X, 1, 0) if closed_loop else np.gradient(X, axis=0); e = unit(e); O = unit(np.cross(e, NN)); O *= np.where(np.sum(O * (X - X.mean(0)), 1, keepdims=True).mean() < 0, -1, 1) if closed_loop and not closed else 1
        if loop is not None: O *= np.sign(np.sum(O * loop, 1, keepdims=True) + 1e-9)
        prev = L; UV0 = uv[0][L]; ctr2 = uv[0].mean(0); ou = unit(UV0 - ctr2)
        for k in range(1, roll_seg + 1):
            ph = k / roll_seg * rad(265); r = roll; Y = X + O * (r * math.sin(ph)) + NN * (r * (1 - math.cos(ph)))
            verts.append(Y); uv.append(UV0 + ou * (roll * ph)); ua.append(UV0 + ou * (roll * ph * .5)); side.append(side[0][L]); strip.append(strip[0][L]); edge_d.append(np.full(m, -roll * ph)); cur = np.arange(base, base + m); base += m
            j = np.arange(m if closed_loop else m - 1); j2 = (j + 1) % m; f = np.stack([prev[j], cur[j], cur[j2], prev[j2]], -1); faces.append(('rim', f)); prev = cur
    if roll > 0:
        if closed:
            for row, sgn in ((0, -1), (nt - 1, 1)):
                g = (P[1] - P[0]) * -1 if row == 0 else P[-1] - P[-2]; rim(g, idx[row], False)
        else:
            L = np.concatenate([idx[0, :-1], idx[:-1, -1], idx[-1, :0:-1], idx[:0:-1, 0]]); gr = np.zeros((nt, ns, 3))
            gr[0] += P[0] - P[1]; gr[-1] += P[-1] - P[-2]; gr[:, 0] += unit(P[:, 0] - P[:, 1]) * .01; gr[:, -1] += unit(P[:, -1] - P[:, -2]) * .01; rim(unit(gr.reshape(-1, 3)[L]), L, True)
    V = np.concatenate(verts); me = bpy.data.meshes.new(name); fl = []
    allV = V
    for f in faces:
        if isinstance(f, tuple):
            f = f[1]; c = allV[f]; nn = np.cross(c[:, 1] - c[:, 0], c[:, 3] - c[:, 0]); f = f if True else f
            fl.append(('rim', f))
        else: fl.append(('main', f))
    # orient rim quads consistently with the plate: compare with the neighbouring plate normal at the first ring
    out = []
    first = True; flipr = False
    for k, f in fl:
        if k == 'rim':
            if first:
                c = allV[f]; nn = np.cross(c[:, 1] - c[:, 0], c[:, 3] - c[:, 0]); ref = N.reshape(-1, 3)[f[:, 0] % (nt * ns)]; flipr = np.sum(nn * ref) < 0; first = False
            f = f[:, ::-1] if flipr else f
        out.append(f)
    F = np.concatenate(out); me.from_pydata(V.tolist(), [], F.tolist()); me.update()
    UV = np.concatenate(uv); ul = me.uv_layers.new(name='UVMap'); li = np.empty(len(me.loops), int); me.loops.foreach_get('vertex_index', li); ul.data.foreach_set('uv', UV[li].ravel())
    at = me.attributes.new('edge', 'FLOAT', 'POINT'); at.data.foreach_set('value', np.concatenate(edge_d))
    me.uv_layers.new(name='UVAtlas').data.foreach_set('uv', np.concatenate(ua)[li].ravel())
    for nm, val in (('sides', side), ('strip', strip)): me.attributes.new(nm, 'FLOAT_VECTOR', 'POINT').data.foreach_set('vector', np.concatenate(val).ravel())
    me.uv_layers.active_index = 0; me.shade_smooth()
    try: me.set_sharp_from_angle(angle=rad(38))
    except Exception: pass
    o = link(name, me, bone, mat)
    if rivets: rivet_line(o, P, N, ca, cb, d, bone, **rivets)
    o['size'] = (float(La), float(Lb))
    for k_, v_ in (props or {}).items(): o[k_] = v_
    return o

def link(name, me, bone, mat):
    o = bpy.data.objects.new(name, me); bpy.data.collections['Armour'].objects.link(o); vg = o.vertex_groups.new(name=bone); vg.add(range(len(me.vertices)), 1.0, 'REPLACE')
    m = o.modifiers.new('Armature', 'ARMATURE'); m.object = bpy.data.objects['Rig']; o.parent = bpy.data.objects['Rig']; me.materials.append(material(mat)); o['bone'] = bone; PLATES.append(o); return o

def dome_mesh(r=.004, h=.6, seg=8, rings=3):
    v = [[0, 0, r * h]]; f = []
    for i in range(1, rings + 1):
        p = i / rings * math.pi / 2
        for j in range(seg): q = 2 * math.pi * j / seg; v.append([r * math.sin(p) * math.cos(q), r * math.sin(p) * math.sin(q), r * h * math.cos(p) - (.0006 if i == rings else 0)])
    for j in range(seg): f.append((0, 1 + j, 1 + (j + 1) % seg))
    for i in range(rings - 1):
        for j in range(seg): a, b = 1 + i * seg + j, 1 + i * seg + (j + 1) % seg; f.append((a, a + seg, b + seg, b))
    return np.array(v), f

def rivets_at(name, pts, nrm, bone, r=.0042, h=.6, mat='steel'):
    v, f = dome_mesh(r, h); V, F = [], []
    for p, n in zip(pts, nrm):
        n = unit(n); t = unit(np.cross(n, [0.3, .8, .5])); b = np.cross(n, t); k = sum(len(x) for x in V); V.append(p + v[:, :1] * t + v[:, 1:2] * b + v[:, 2:] * n); F += [tuple(k + i for i in q) for q in f]
    me = bpy.data.meshes.new(name); me.from_pydata(np.concatenate(V).tolist(), [], F); me.update(); me.shade_smooth(); ul = me.uv_layers.new(name='UVMap')
    j = np.empty(len(me.loops), int); me.loops.foreach_get('vertex_index', j); d_ = v[:, :2] * (1 + .35 * (1 - v[:, 2:] / max(v[:, 2].max(), 1e-9))) + np.stack([np.zeros(len(v)), np.zeros(len(v))], 1); uv = np.concatenate([d_ + [(i % 6) * r * 3.2, 0] for i in range(len(V))]); ul.data.foreach_set('uv', uv[j].ravel())     # six different rivets, the rest repeat them
    return link(name, me, bone, mat)

def rivet_line(o, P, N, ca, cb, d, bone, inset=.012, every=.035, r=.0042, sides='abAB', mat='steel'):
    """rivets parallel to the borders. sides: a/A = first/last column, b/B = first/last row"""
    pts, nr = [], []; nt, ns = d.shape
    def along(line_p, line_n):
        L = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(line_p, axis=0), axis=1))]); k = max(int(L[-1] / every), 1); x = (np.arange(k) + .5) / k * L[-1]
        for q in x: pts.append([np.interp(q, L, line_p[:, i]) for i in range(3)]); nr.append([np.interp(q, L, line_n[:, i]) for i in range(3)])
    def inset_col(rev):
        lp, ln = [], []
        for i in range(nt):
            x = ca[i, -1] - ca[i] if rev else ca[i]; o_ = np.argsort(x); lp.append([np.interp(inset, x[o_], P[i, o_, k]) for k in range(3)]); ln.append([np.interp(inset, x[o_], N[i, o_, k]) for k in range(3)])
        return np.array(lp), np.array(ln)
    def inset_row(rev):
        lp, ln = [], []
        for j in range(ns):
            x = cb[-1, j] - cb[:, j] if rev else cb[:, j]; o_ = np.argsort(x); lp.append([np.interp(inset, x[o_], P[o_, j, k]) for k in range(3)]); ln.append([np.interp(inset, x[o_], N[o_, j, k]) for k in range(3)])
        return np.array(lp), np.array(ln)
    for c in sides: along(*(inset_col(c == 'A') if c in 'aA' else inset_row(c == 'B')))
    return rivets_at(o.name + '_rivets', np.array(pts), np.array(nr), bone, r, mat=mat)

def lames(name, S, a, b, count, bone, overlap=.35, lift=.0022, reverse=False, **k):
    """overlapping articulated strips from b0 to b1. Each is a plate, upper ones ride over lower ones (reverse swaps)."""
    b0, b1 = b; out = []; step = (b1 - b0) / count; off = k.pop('off', .006); bones = bone if isinstance(bone, (list, tuple)) else [bone] * count
    for i in range(count):
        lo, hi = b0 + step * i - step * overlap * (0 if i == 0 else 1), b0 + step * (i + 1); lay = (count - 1 - i if reverse else i) * lift
        fl = lambda A, Bb, s, t, lay=lay: (off(A, Bb, s, t) if callable(off) else off) + lay + lift * 1.6 * (1 - t if not reverse else t)
        aa = a(i) if callable(a) else a; out.append(plate(f'{name}_{i + 1}', S, aa, (lo, hi), bones[i], off=fl, **k))
    return out

def mirror(objs, axis=0):
    """mirrored copies for the other side: _l <-> _r in names and bones"""
    res = []
    swap = lambda n: n[:-2] + ('_r' if n.endswith('_l') else '_l') if n[-2:] in ('_l', '_r') else n
    for o in objs:
        me = o.data.copy(); me.transform(Matrix.Scale(-1, 4, Vector((1, 0, 0)))); me.flip_normals(); n = o.name.replace('.L', '.R') if '.L' in o.name else o.name + '.R'
        p = bpy.data.objects.new(n, me); bpy.data.collections['Armour'].objects.link(p); bone = swap(o['bone']); vg = p.vertex_groups.new(name=bone); vg.add(range(len(me.vertices)), 1.0, 'REPLACE')
        m = p.modifiers.new('Armature', 'ARMATURE'); m.object = bpy.data.objects['Rig']; p.parent = bpy.data.objects['Rig']; p['bone'] = bone; PLATES.append(p); res.append(p)
    return res

# ------------------------------------------------------------------------------------------------- quick look materials
def material(n):
    m = bpy.data.materials.get(n)
    if m: return m
    m = bpy.data.materials.new(n); m.use_nodes = True; m.use_backface_culling = False; b = m.node_tree.nodes['Principled BSDF']
    col, met, ro = {'steel': ((.20, .205, .22), 1, .34), 'dark': ((.045, .047, .055), 1, .38), 'gold': ((.62, .40, .13), 1, .30), 'leather': ((.075, .042, .024), 0, .6), 'mail': ((.16, .165, .175), 1, .5), 'cloth': ((.22, .012, .012), 0, .9), 'black': ((.004, .004, .005), 0, .9)}.get(n, ((.3, .3, .3), 0, .5))
    b.inputs['Base Color'].default_value = (*col, 1); b.inputs['Metallic'].default_value = met; b.inputs['Roughness'].default_value = ro; m.diffuse_color = (*col, 1); return m
