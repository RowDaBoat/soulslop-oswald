"""FORGE: modelling kit for the hero props (sword, shield, flask, mace).

A prop is a list of Parts. A Part is a clean piece of mesh with a *metric* UV layout (1 UV unit = 1 metre) and a material key.
Prop.build() joins them into one Blender object with two UV maps:
    UVMap  metric, for tiling materials          Atlas  0..1, packed, what the baked texture set of the prop uses
Repeated parts (flanges, rivets, studs) can share their atlas space: give them the same `share` key.

Axes are the weapon socket's: +Y from grip to tip, +X cutting edge, +Z the flat. Units are metres.
"""
import bpy, bmesh, math, os, sys
import numpy as np
from mathutils import Vector, Matrix
from mathutils.geometry import tessellate_polygon

HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(os.path.dirname(HERE))
SCRATCH = '/tmp/oswald-weapons'; os.makedirs(SCRATCH, exist_ok=True)
sys.path.insert(0, os.path.join(ROOT, 'art/smith'))
from smith import curve, smooth, bump, unit, ridge, soft_ridge, dome_mesh          # noqa: the shared shaping functions
TAU = 2 * math.pi
A3 = lambda *p: np.array(p, float)

# ------------------------------------------------------------------------------------------------------------- parts
class Part:
    """V (n,3), F list of vertex index tuples, UV list of (k,2) arrays per face (metres), isl island number per face"""
    def __init__(s, V, F, UV, mat='steel', isl=None, name='part', density=1.0, share=None, sharp=34.0, orient='auto'):
        s.V = np.asarray(V, float); s.F = [tuple(int(i) for i in f) for f in F]; s.UV = [np.asarray(u, float) for u in UV]
        s.mat, s.name, s.density, s.share, s.sharp, s.orient = mat, name, density, share, sharp, orient
        s.isl = np.zeros(len(s.F), int) if isl is None else np.asarray(isl, int); s.rev = False                                  # rev: mirrored copy, loops run backwards
    def copy(s, M=None, **k):
        p = Part(s.V.copy(), list(s.F), [u.copy() for u in s.UV], s.mat, s.isl.copy(), s.name, s.density, s.share, s.sharp, s.orient); p.rev = s.rev
        if hasattr(s, 'sheet'): p.sheet = s.sheet
        for a, b in k.items(): setattr(p, a, b)
        return p.xf(M) if M is not None else p
    def xf(s, M):
        M = np.array(M, float)
        if M.shape == (3, 3): s.V = s.V @ M.T
        else: s.V = s.V @ M[:3, :3].T + M[:3, 3]
        if np.linalg.det(M[:3, :3]) < 0: s.F = [f[::-1] for f in s.F]; s.UV = [u[::-1] for u in s.UV]; s.rev = not s.rev
        return s
    def move(s, x=0, y=0, z=0): s.V = s.V + A3(x, y, z); return s
    def tris(s): return sum(len(f) - 2 for f in s.F)
    def warp(s, f): s.V = np.asarray(f(s.V), float); return s

def merge(parts, name=None, **k):
    """one Part out of several (islands stay apart)"""
    V, F, UV, isl, n, m = [], [], [], [], 0, 0
    for p in parts:
        V.append(p.V); F += [tuple(i + n for i in f) for f in p.F]; UV += p.UV; isl.append(p.isl + m); n += len(p.V); m += p.isl.max() + 1
    q = Part(np.concatenate(V), F, UV, parts[0].mat, np.concatenate(isl), name or parts[0].name, parts[0].density, parts[0].share, parts[0].sharp, parts[0].orient)
    for a, b in k.items(): setattr(q, a, b)
    return q

def grid(P, cu=False, cv=False, uv=None, caps='', **k):
    """P (rows, cols, 3) -> quads. cu/cv: closed across columns/rows (do not repeat the seam). caps: 'a' first row, 'b' last row.
    uv: None = averaged arc length, 'xy' 'zy' 'xz' = planar, or an array (rows, cols[+1], 2)"""
    P = np.asarray(P, float); nv, nu = P.shape[:2]; idx = np.arange(nv * nu).reshape(nv, nu)
    Q = np.concatenate([P, P[:, :1]], 1) if cu else P; Q = np.concatenate([Q, Q[:1]], 0) if cv else Q
    I = np.concatenate([idx, idx[:, :1]], 1) if cu else idx; I = np.concatenate([I, I[:1]], 0) if cv else I
    if uv is None:
        u = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(Q, axis=1), axis=2).mean(0))]); v = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(Q, axis=0), axis=2).mean(1))])
        T = np.stack(np.meshgrid(u, v), -1)
    elif isinstance(uv, str): T = Q[..., ['xyz'.index(c) for c in uv]]
    else: T = np.asarray(uv, float)
    F, UV = [], []
    for i in range(I.shape[0] - 1):
        for j in range(I.shape[1] - 1):
            f = [I[i, j], I[i, j + 1], I[i + 1, j + 1], I[i + 1, j]]; t = [T[i, j], T[i, j + 1], T[i + 1, j + 1], T[i + 1, j]]
            keep = [a for a in range(4) if np.linalg.norm(P.reshape(-1, 3)[f[a]] - P.reshape(-1, 3)[f[a - 1]]) > 1e-7]      # collapse degenerate sides
            if len(keep) >= 3: F.append([f[a] for a in keep]); UV.append(np.array([t[a] for a in keep]))
    isl = [0] * len(F); V = P.reshape(-1, 3)
    for c in caps:
        r = 0 if c == 'a' else nv - 1; ring = list(idx[r]); X = P[r]; ctr = X.mean(0); n = unit(np.cross(X - ctr, np.roll(X, -1, 0) - ctr).sum(0)); a = unit(X[0] - ctr); b = np.cross(n, a)
        t = np.stack([(X - ctr) @ a, (X - ctr) @ b], 1)
        if c == 'a': ring, t = ring[::-1], t[::-1]
        F.append(ring); UV.append(t); isl.append(max(isl) + 1)
    return Part(V, F, UV, isl=isl, **k)

def lathe(prof, seg=16, mod=None, twist=None, phase=0.0, **k):
    """turned around the Y axis. prof = [(y, r), ...], mod(theta, y, r) -> radius factor, twist(y) -> radians"""
    prof = np.asarray(prof, float); th = np.arange(seg) * TAU / seg + phase; R = np.empty((len(prof), seg, 3))
    for i, (y, r) in enumerate(prof):
        t = th + (twist(y) if twist else 0); q = r * (mod(th, y, r) if mod else 1.0); R[i] = np.stack([np.sin(t) * q, np.full(seg, y), np.cos(t) * q], 1)
    k.setdefault('caps', ('a' if prof[0, 1] > 1e-6 else '') + ('b' if prof[-1, 1] > 1e-6 else ''))
    circ = TAU * prof[:, 1].max(); L = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(prof, axis=0), axis=1))])
    uv = np.stack(np.meshgrid(np.linspace(0, circ, seg + 1), L), -1)
    # islands shrink towards the poles so that texel density stays even
    w = np.clip(prof[:, 1] / max(prof[:, 1].max(), 1e-9), .12, 1)[:, None]; uv[..., 0] = circ / 2 + (uv[..., 0] - circ / 2) * w
    return grid(R, cu=True, uv=uv, **k)

def frames(C, up, closed=False):
    """tangent T, side S and normal N along a path, N as close to `up` as possible"""
    C = np.asarray(C, float); T = unit(np.roll(C, -1, 0) - np.roll(C, 1, 0)) if closed else unit(np.gradient(C, axis=0)); U = np.broadcast_to(np.asarray(up, float), C.shape)
    N = unit(U - T * np.sum(U * T, 1, keepdims=True)); return T, np.cross(T, N), N

def sweep(C, sec, up=(0, 0, 1), scale=1.0, twist=0.0, closed=False, open_sec=False, frame=None, **k):
    """section (m,2) or (n,m,2) in (side, normal) coordinates along path C. scale/twist: numbers or arrays along the path"""
    C = np.asarray(C, float); n = len(C); T, S, N = frame if frame is not None else frames(C, up, closed); sec = np.asarray(sec, float)
    if sec.ndim == 2: sec = np.broadcast_to(sec, (n, *sec.shape))
    sc = np.broadcast_to(np.asarray(scale, float).reshape(-1, 1), (n, 1)) if np.ndim(scale) < 2 else np.asarray(scale, float); tw = np.broadcast_to(np.asarray(twist, float), (n,))
    x, y = sec[..., 0] * sc[:, :1], sec[..., 1] * sc[:, -1:]; c, s = np.cos(tw)[:, None], np.sin(tw)[:, None]; x, y = x * c - y * s, x * s + y * c
    P = C[:, None] + S[:, None] * x[..., None] + N[:, None] * y[..., None]
    return grid(P, cu=not open_sec, cv=closed, **k)

def ngon(m, r=1.0, phase=.5): t = (np.arange(m) + phase) * TAU / m; return np.stack([np.cos(t), np.sin(t)], 1) * r
def rrect(w, h, b, seg=1):
    """rectangle w x h with cut or rounded corners b"""
    out = []
    for cx, cy, a0 in ((w / 2 - b, h / 2 - b, 0), (-w / 2 + b, h / 2 - b, 90), (-w / 2 + b, -h / 2 + b, 180), (w / 2 - b, -h / 2 + b, 270)):
        for i in range(seg + 1): a = math.radians(a0 + 90 * i / seg); out.append((cx + b * math.cos(a), cy + b * math.sin(a)))
    return np.array(out)

def resample(P, n, closed=False):
    P = np.asarray(P, float); Q = np.concatenate([P, P[:1]]) if closed else P; L = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(Q, axis=0), axis=1))]); x = np.linspace(0, L[-1], n + 1)[:-1] if closed else np.linspace(0, L[-1], n)
    return np.stack([np.interp(x, L, Q[:, i]) for i in range(P.shape[1])], 1)

def spline(P, n=8, closed=False, tension=.5):
    """Catmull-Rom through points, n segments per span. Points may be given as (x, y, 'c') = keep as a corner"""
    pts = [np.array(p[:2] if len(p) == 3 and isinstance(p[2], str) else p, float) for p in P]; corner = [len(p) == 3 and isinstance(p[2], str) for p in P]; m = len(pts); out = []
    for i in range(m if closed else m - 1):
        a, b = pts[i], pts[(i + 1) % m]; L = np.linalg.norm(b - a)
        p0 = pts[i - 1] if (closed or i > 0) else a; p3 = pts[(i + 2) % m] if (closed or i + 2 < m) else b
        ta = (b - a) if corner[i] else tension * (b - p0); tb = (b - a) if corner[(i + 1) % m] else tension * (p3 - a)
        for t in (0, tb) if False else ():
            pass
        ta = ta / max(np.linalg.norm(ta), 1e-9) * L; tb = tb / max(np.linalg.norm(tb), 1e-9) * L
        k = n if not (corner[i] and corner[(i + 1) % m]) else 1
        for q in range(k): t = q / k; out.append((2 * t**3 - 3 * t**2 + 1) * a + (t**3 - 2 * t**2 + t) * ta + (-2 * t**3 + 3 * t**2) * b + (t**3 - t**2) * tb)
    if not closed: out.append(pts[-1])
    return np.array(out)

def area2(P): x, y = P[:, 0], P[:, 1]; return .5 * np.sum(x * np.roll(y, -1) - np.roll(x, -1) * y)
def inset(P, d, limit=2.2):
    """polygon offset inwards (CCW outline) by d (number or per-vertex), mitred"""
    P = np.asarray(P, float); e = unit(np.roll(P, -1, 0) - P); n = np.stack([-e[:, 1], e[:, 0]], 1); n0 = np.roll(n, 1, 0); m = n + n0; k = np.sum(m * m, 1, keepdims=True); m = np.where(k > 1e-6, m / np.maximum(k, 1e-6) * 2, n)
    L = np.linalg.norm(m, axis=1, keepdims=True); m = m / np.maximum(L, 1e-9) * np.minimum(L, limit); return P + m * np.reshape(np.broadcast_to(d, (len(P),)), (-1, 1))

def slab(outline, rings, holes=(), hole_rings=None, wall=True, back=True, plane='xy', wall_cut=40.0, **k):
    """Thick plate from a 2D outline (CCW). rings = [(inset, half thickness), ...] from the rim to the flat middle, e.g.
    [(0, .003), (.006, .010)] = 6 mm rim wall, 6 mm wide chamfer, 20 mm thick. holes = CW or CCW outlines, bevelled the same way (hole_rings).
    Front and back are planar islands, the rim wall is a strip cut at corners sharper than wall_cut."""
    O = np.asarray(outline, float); O = O if area2(O) > 0 else O[::-1]; H = [np.asarray(h, float) for h in holes]; H = [h if area2(h) > 0 else h[::-1] for h in H]; hole_rings = hole_rings or rings
    V, F, UV, isl = [], [], [], []; nv = 0; ax = {'xy': (0, 1, 2), 'zy': (2, 1, 0), 'xz': (0, 2, 1)}[plane]
    def put(P2, z):
        nonlocal nv
        A = np.zeros((len(P2), 3)); A[:, ax[0]], A[:, ax[1]], A[:, ax[2]] = P2[:, 0], P2[:, 1], z(P2) if callable(z) else z; V.append(A); i = np.arange(nv, nv + len(P2)); nv += len(P2); return i
    shift = O[:, 0].max() * 2 + .01; loops = {1: [], -1: []}; walls = []
    for sg in ((1, -1) if back else (1,)):
        tl = []
        for poly, rg, hole in [(O, rings, False)] + [(h, hole_rings, True) for h in H]:
            R = [inset(poly, (-d if hole else d)) if d else poly for d, _ in rg]; I = [put(r, (lambda q, z=z: sg * (z(q) if callable(z) else np.full(len(q), float(z))))) for r, (_, z) in zip(R, rg)]; m = len(poly)
            for a in range(len(R) - 1):
                for j in range(m):
                    j2 = (j + 1) % m; f = [I[a][j], I[a][j2], I[a + 1][j2], I[a + 1][j]]; t = np.array([R[a][j], R[a][j2], R[a + 1][j2], R[a + 1][j]])
                    if hole: f, t = f[::-1], t[::-1]
                    if sg < 0: f, t = f[::-1], np.stack([shift - t[::-1, 0], t[::-1, 1]], 1)
                    F.append(f); UV.append(t); isl.append(0 if sg > 0 else 1)
            tl.append((R[-1], I[-1])); (loops[sg]).append((I[0], poly, hole))
        pts = [[Vector((x, y, 0)) for x, y in r] for r, _ in tl]; flat = np.concatenate([i for _, i in tl]); P2 = np.concatenate([r for r, _ in tl])
        for t in tessellate_polygon(pts):
            t = list(t); a = P2[t]
            if (a[1, 0] - a[0, 0]) * (a[2, 1] - a[0, 1]) - (a[1, 1] - a[0, 1]) * (a[2, 0] - a[0, 0]) < 0: t = t[::-1]; a = a[::-1]
            if abs(area2(a)) < 1e-12: continue
            f = [flat[i] for i in t]
            if sg < 0: f, a = f[::-1], np.stack([shift - a[::-1, 0], a[::-1, 1]], 1)
            F.append(f); UV.append(a); isl.append(0 if sg > 0 else 1)
    if wall and back:
        cur = 2
        for (ia, poly, hole), (ib, _, _) in zip(loops[1], loops[-1]):
            m = len(poly); e = unit(np.roll(poly, -1, 0) - poly); turn = np.degrees(np.arccos(np.clip(np.sum(e * np.roll(e, 1, 0), 1), -1, 1))); s0 = int(np.argmax(turn)); L = 0.0; A = np.concatenate(V)
            for q in range(m):
                j = (s0 + q) % m; j2 = (j + 1) % m
                if q and turn[j] > wall_cut: cur += 1; L = 0.0
                d = np.linalg.norm(poly[j2] - poly[j]); h0 = np.linalg.norm(A[ia[j]] - A[ib[j]]); h1 = np.linalg.norm(A[ia[j2]] - A[ib[j2]])
                f = [ia[j], ib[j], ib[j2], ia[j2]]; t = np.array([[h0 / 2, L], [-h0 / 2, L], [-h1 / 2, L + d], [h1 / 2, L + d]])
                if hole: f, t = f[::-1], t[::-1]
                F.append(f); UV.append(t); isl.append(cur); L += d
            cur += 1
    P = Part(np.concatenate(V), F, UV, isl=isl, orient='keep', **k); P.F = [tuple(int(i) for i in f) for f in P.F]
    if plane == 'xz': P.F = [f[::-1] for f in P.F]; P.UV = [u[::-1] for u in P.UV]                                            # keeps faces outward (left-handed axis order)
    if plane == 'zy': P.F = [f[::-1] for f in P.F]; P.UV = [u[::-1] for u in P.UV]
    return P

def basis(n, up=(0, 1, 0)):
    """rotation whose third column is n and second is close to up"""
    n = unit(n); u = np.asarray(up, float); u = u - n * (u @ n)
    if np.linalg.norm(u) < 1e-4: u = np.cross(n, [1, 0, 0]); u = u if np.linalg.norm(u) > 1e-4 else np.cross(n, [0, 0, 1])
    u = unit(u); return np.stack([np.cross(u, n), u, n], 1)
def place(p, n=None, up=(0, 1, 0), s=1.0, spin=0.0):
    """4x4: local origin -> p, local Z -> n"""
    M = np.eye(4); R = basis(n, up) if n is not None else np.eye(3)
    if spin: c, q = math.cos(spin), math.sin(spin); R = R @ np.array([[c, -q, 0], [q, c, 0], [0, 0, 1]])
    M[:3, :3] = R * s; M[:3, 3] = p; return M
def rotY(a): c, s = math.cos(a), math.sin(a); return np.array([[c, 0, s], [0, 1, 0], [-s, 0, c]])

def rivet(r=.004, h=.6, seg=6, rings=2, skirt=.0008, **k):
    """domed head, base on z = 0"""
    v = [[0, 0, r * h]]; f, uv = [], []
    for i in range(1, rings + 1):
        p = i / rings * math.pi / 2
        for j in range(seg): q = TAU * j / seg; v.append([r * math.sin(p) * math.cos(q), r * math.sin(p) * math.sin(q), r * h * math.cos(p) - (skirt if i == rings else 0)])
    for j in range(seg): f.append((0, 1 + j, 1 + (j + 1) % seg))
    for i in range(rings - 1):
        for j in range(seg): a, b = 1 + i * seg + j, 1 + i * seg + (j + 1) % seg; f.append((a, a + seg, b + seg, b))
    v = np.array(v); return Part(v, f, [v[list(q), :2] * 1.15 for q in f], sharp=80, orient='keep', **k)

def spike(prof, seg=4, phase=None, flute=0.0, **k):
    """pyramid spike along +Z. prof = [(z, r), ...] ending at r = 0. flute > 0 hollows the faces between the ridges"""
    prof = np.asarray(prof, float); m = seg * (2 if flute else 1); th = np.arange(m) * TAU / m + (phase if phase is not None else TAU / seg / 2); R = np.empty((len(prof), m, 3)); ap = math.cos(math.pi / seg)
    for i, (z, r) in enumerate(prof): q = np.full(m, r); q[1::2] *= ap * (1 - flute) if flute else 1; R[i] = np.stack([np.cos(th) * q, np.sin(th) * q, np.full(m, z)], 1)
    circ = TAU * prof[:, 1].max(); L = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(prof, axis=0), axis=1))]); uv = np.stack(np.meshgrid(np.linspace(-circ / 2, circ / 2, m + 1), L), -1); uv[..., 0] *= np.clip(prof[:, 1] / prof[:, 1].max(), .02, 1)[:, None]
    return grid(R, cu=True, uv=uv, **k)

def horn(p, d0, d1, L, r, seg=5, n=4, power=.8, flat=1.0, **k):
    """curved spike from p, leaving along d0 and turning towards d1"""
    d0, d1 = unit(np.asarray(d0, float)), unit(np.asarray(d1, float)); t = np.linspace(0, 1, n + 1)[:, None]; a, b, c = np.asarray(p, float), np.asarray(p, float) + d0 * L * .5, np.asarray(p, float) + d0 * L * .5 + d1 * L * .5; C = (1 - t) ** 2 * a + 2 * t * (1 - t) * b + t * t * c
    side = np.cross(d0, d1); side = unit(side) if np.linalg.norm(side) > 1e-3 else basis(d0)[:, 0]; w = np.maximum(1 - t[:, 0], 0) ** power; k.setdefault('sharp', 24); return sweep(C, ngon(seg, 1, 0), up=np.cross(side, d0 + d1), scale=np.stack([w * r * flat, w * r], 1), orient='auto', **k)

def strap(path, up, width, thick, taper=None, rows=None, round_=.28, **k):
    """flat leather or iron band along a path. width runs across (side), thick along `up` (normal). ends are capped"""
    b = thick * round_; s = rrect(width, thick, b, 1); n = len(path); w = np.ones(n) if taper is None else np.asarray(taper, float); sec = np.repeat(s[None], n, 0).copy(); sec[..., 0] *= w[:, None]
    return sweep(path, sec, up=up, caps='ab', **k)

# ------------------------------------------------------------------------------------------------------- atlas packing
def pack(sizes, size, pad):
    """MaxRects, best short side fit, 90 degree turns allowed. sizes (n,2) px -> [(x, y, turned)] or None"""
    W, H = size; free = [(0, 0, W, H)]; res = [None] * len(sizes)
    for i in sorted(range(len(sizes)), key=lambda i: (-max(sizes[i]), -min(sizes[i]))):
        w0, h0 = math.ceil(sizes[i][0]) + pad, math.ceil(sizes[i][1]) + pad; best = None
        for turned, (w, h) in enumerate(((w0, h0), (h0, w0))):
            for fx, fy, fw, fh in free:
                if w <= fw and h <= fh:
                    sc = (min(fw - w, fh - h), max(fw - w, fh - h))
                    if best is None or sc < best[0]: best = (sc, fx, fy, w, h, turned)
        if best is None: return None
        _, x, y, w, h, t = best; res[i] = (x, y, t); nf = []
        for fx, fy, fw, fh in free:
            if x >= fx + fw or x + w <= fx or y >= fy + fh or y + h <= fy: nf.append((fx, fy, fw, fh)); continue
            if x > fx: nf.append((fx, fy, x - fx, fh))
            if x + w < fx + fw: nf.append((x + w, fy, fx + fw - x - w, fh))
            if y > fy: nf.append((fx, fy, fw, y - fy))
            if y + h < fy + fh: nf.append((fx, y + h, fw, fy + fh - y - h))
        free = [r for a, r in enumerate(nf) if not any(b != a and r[0] >= q[0] and r[1] >= q[1] and r[0] + r[2] <= q[0] + q[2] and r[1] + r[3] <= q[1] + q[3] and (q != r or b < a) for b, q in enumerate(nf))]
    return res

class Prop:
    """collects parts, builds the object"""
    def __init__(s, name, atlas=(2048, 2048), pad=8): s.name, s.parts, s.atlas, s.pad = name, [], atlas, pad
    def add(s, *parts, **k):
        for p in parts:
            for a, b in k.items(): setattr(p, a, b)
            s.parts.append(p)
        return parts[0] if len(parts) == 1 else parts
    def layout(s, own=lambda mat: False):
        """packs every unique island. own(mat): materials with their own 0..1 strip are left out (their Atlas UV is set by the caller)"""
        s.isl = []; seen = {}; s.shared = []
        for pi, p in enumerate(s.parts):
            p.atlas = [None] * len(p.F); first = seen.get(p.share) if p.share else None; s.shared.append(first is not None)
            if first is not None: p.src = first; continue
            if p.share: seen[p.share] = p
            for k in np.unique(p.isl):
                fs = np.where(p.isl == k)[0]; uv = np.concatenate([p.UV[f] for f in fs]); lo, hi = uv.min(0), uv.max(0); s.isl.append([p, k, fs, lo, hi, p.density if np.ndim(p.density) == 0 else p.density.get(int(k), p.density.get('*', 1))])
        lo_, hi_ = 50.0, 60000.0
        for _ in range(26):
            mid = math.sqrt(lo_ * hi_); r = pack([(h - l) * d * mid for _, _, _, l, h, d in s.isl], (s.atlas[0] - s.pad, s.atlas[1] - s.pad), s.pad);
            if r: lo_, best = mid, r
            else: hi_ = mid
        s.scale = lo_; W, H = s.atlas
        for (p, k, fs, l, h, d), (x, y, t) in zip(s.isl, best):
            for f in fs:
                q = (p.UV[f] - l) * d * s.scale
                if t: q = np.stack([(h[1] - l[1]) * d * s.scale - q[:, 1], q[:, 0]], 1)
                p.atlas[f] = (q + [x + s.pad, y + s.pad]) / [W, H]
        for p, sh in zip(s.parts, s.shared):
            if sh: p.atlas = p.src.atlas if p.rev == p.src.rev else [a[::-1] for a in p.src.atlas]
        a = sum(np.prod((h - l) * d * s.scale) for _, _, _, l, h, d in s.isl) / (W * H); print(f'ATLAS {s.name} {W}x{H} islands={len(s.isl)} texels/m={s.scale:.0f} fill={a:.0%}')
    def mesh(s, name=None, parts=None):
        """one Blender mesh. returns mesh, per-face part index"""
        parts = parts if parts is not None else s.parts; bm = bmesh.new(); u2 = bm.loops.layers.uv.new('Atlas'); u1 = bm.loops.layers.uv.new('UVMap'); mats = []; lay = bm.faces.layers.int.new('part')
        for pi, p in enumerate(parts):
            if p.mat not in mats: mats.append(p.mat)
            vs = [bm.verts.new(v) for v in p.V]; fs = []; bad = 0
            for f, uv, at in zip(p.F, p.UV, p.atlas if getattr(p, 'atlas', None) else p.UV):
                try: q = bm.faces.new([vs[i] for i in f])
                except ValueError: bad += 1; continue
                q.material_index = mats.index(p.mat); q.smooth = True; q[lay] = s.parts.index(p) if parts is not s.parts else pi; fs.append(q)
                for l, a, b in zip(q.loops, uv, at if at is not None else uv): l[u1].uv = a; l[u2].uv = b
            if bad: print('  duplicate faces in', p.name, bad)
            for v in [v for v in vs if not v.link_faces]: bm.verts.remove(v)
            if p.orient == 'auto': bmesh.ops.recalc_face_normals(bm, faces=fs)
            bm.normal_update(); lim = math.radians(p.sharp)
            for e in {e for f in fs for e in f.edges}: e.smooth = not (len(e.link_faces) == 2 and e.calc_face_angle(0) > lim)
        me = bpy.data.meshes.new(name or s.name); bm.to_mesh(me); bm.free(); s.mats = mats; return me
    def tris(s): return sum(p.tris() for p in s.parts)
    def report(s):
        by = {}
        for p in s.parts: by[p.name] = by.get(p.name, 0) + p.tris()
        V = np.concatenate([p.V for p in s.parts]); print(f'PROP {s.name} tris={s.tris()} size={np.round(V.max(0) - V.min(0), 3).tolist()} min={np.round(V.min(0), 3).tolist()} max={np.round(V.max(0), 3).tolist()}'); print('   ', dict(sorted(by.items(), key=lambda x: -x[1])))

# ------------------------------------------------------------------------------------------------------ blender scene
def new_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True); sc = bpy.context.scene; sc.unit_settings.system = 'METRIC'; sc.render.fps = 60; return sc
def empty(name, loc, parent, size=.03):
    o = bpy.data.objects.new(name, None); o.empty_display_type = 'PLAIN_AXES'; o.empty_display_size = size; o.location = loc; bpy.context.scene.collection.objects.link(o); o.parent = parent; return o
QUICK = {  # stand-in look per material key until the baked set exists: linear colour, metallic, roughness, emission
    'steel': ((.36, .37, .39), 1, .30), 'dark': ((.085, .088, .098), 1, .40), 'iron': ((.05, .05, .055), .9, .5), 'black': ((.022, .022, .026), .95, .42), 'gold': ((.66, .42, .13), 1, .32), 'brass': ((.48, .32, .12), 1, .35),
    'leather': ((.07, .036, .02), 0, .6), 'leather_black': ((.022, .016, .013), 0, .55), 'wood': ((.11, .06, .03), 0, .75), 'paint': ((.17, .016, .016), .1, .6), 'cloth': ((.10, .085, .065), 0, .95), 'cork': ((.22, .13, .07), 0, .9),
    'glass': ((.5, .32, .16), 0, .06), 'glow_blue': ((.02, .03, .04), 0, .5, (.25, .62, 1.0), 6), 'glow_gold': ((.05, .03, .01), 0, .5, (1.0, .55, .10), 7), 'glow_fire': ((.1, .02, .0), 0, .4, (1.0, .22, .03), 6)}
def quick(key):
    m = bpy.data.materials.get(key)
    if m: return m
    m = bpy.data.materials.new(key); m.use_nodes = True; b = m.node_tree.nodes['Principled BSDF']; q = QUICK.get(key, ((.4, .1, .4), 0, .5)); b.inputs['Base Color'].default_value = (*q[0], 1); b.inputs['Metallic'].default_value = q[1]; b.inputs['Roughness'].default_value = q[2]
    if len(q) > 3: b.inputs['Emission Color'].default_value = (*q[3], 1); b.inputs['Emission Strength'].default_value = q[4]; m['glow'] = key.split('_')[1]
    if key == 'glass': b.inputs['Alpha'].default_value = .28; m.surface_render_method = 'BLENDED'
    m.diffuse_color = (*q[0], 1); return m
def make_object(prop, materials=quick):
    me = prop.mesh(); o = bpy.data.objects.new(prop.name, me); bpy.context.scene.collection.objects.link(o)
    for k in prop.mats: me.materials.append(materials(k))
    return o
