"""2D outlines, arch curves, moulding profiles and the sweep that turns them into voussoirs."""
import numpy as np
from .mb import unit, vnormals, grid_faces
from .noise import Waves, smooth
V = np.asarray

# ---------------------------------------------------------------- curves
def arclen(P):
    return np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=1))])

def resample(P, n=None, seg=None):
    P = V(P, float); s = arclen(P); n = n or max(2, int(np.ceil(s[-1] / seg)) + 1); t = np.linspace(0, s[-1], n)
    return np.stack([np.interp(t, s, P[:, k]) for k in range(P.shape[1])], 1)

def quarter(s, r, n=24, th=None):
    """half an arch: from the springing (0,0) with a vertical tangent to the crown (s, r)"""
    if th is None: th = 2 * np.arctan(s / r) if r >= s else np.radians(74)
    a = np.linspace(0, th, n); return np.stack([s * (1 - np.cos(a)) / (1 - np.cos(th)), r * np.sin(a) / np.sin(th)], 1)

def arch(w, hj, rise, kind='pointed', base=0.0, seg=.1):
    """outline of an opening from the left foot over the top to the right foot, (t, z)"""
    s = w / 2
    if kind == 'flat': P = V([[-s, base], [-s, hj + rise], [s, hj + rise], [s, base]], float)
    elif kind == 'segment':
        R = (s * s + rise * rise) / (2 * rise); a = np.arcsin(s / R); th = np.linspace(-a, a, 25)
        P = np.concatenate([[[-s, base]], np.stack([R * np.sin(th), hj + rise - R + R * np.cos(th)], 1), [[s, base]]])
    elif kind == 'shoulder':
        c = .28; P = V([[-s, base], [-s, hj], [-s + c * .35, hj + .05], [-s + c * .8, hj + rise * .55], [-s + c, hj + rise * .6], [-s + c, hj + rise], [s - c, hj + rise], [s - c, hj + rise * .6], [s - c * .8, hj + rise * .55], [s - c * .35, hj + .05], [s, hj], [s, base]], float)
    else:
        q = quarter(s, rise, 24, None if rise >= s else np.radians(74)); L = np.stack([-s + q[:, 0], hj + q[:, 1]], 1); Rr = L[::-1] * (-1, 1)
        P = np.concatenate([[[-s, base]], L, Rr[1:], [[s, base]]])
    return P

def densify(P, seg):
    out = [P[:1]]
    for a, b in zip(P[:-1], P[1:]):
        n = max(1, int(np.ceil(np.linalg.norm(b - a) / seg))); out.append(a + (b - a) * np.linspace(0, 1, n + 1)[1:, None])
    return np.concatenate(out)

def offset_outline(P, d):
    """open polyline offset to its left (outside of an opening that is walked left foot -> right foot)"""
    P = V(P, float); D = unit(np.diff(P, axis=0)); n = np.stack([-D[:, 1], D[:, 0]], 1)
    m = np.concatenate([n[:1], unit(n[:-1] + n[1:]), n[-1:]]); c = np.concatenate([[1], np.maximum((n[:-1] * m[1:-1]).sum(1), .35), [1]])
    return P + m * (d / c)[:, None]

# ---------------------------------------------------------------- convex polygons (CCW)
def area2(Q): x, y = Q[:, 0], Q[:, 1]; return .5 * float((x * np.roll(y, -1) - np.roll(x, -1) * y).sum())

def ccw(H): H = V(H, float); return H if area2(H) > 0 else H[::-1]

def clip(Q, p, n):
    """keep the side the normal n points to"""
    if len(Q) == 0: return Q
    d = (Q - p) @ n; out = []
    for i in range(len(Q)):
        j = (i + 1) % len(Q)
        if d[i] >= 0: out.append(Q[i])
        if (d[i] >= 0) != (d[j] >= 0): out.append(Q[i] + (Q[j] - Q[i]) * (d[i] / (d[i] - d[j])))
    return V(out, float).reshape(-1, 2)

def clean(Q, tol=.004):
    if len(Q) < 3: return Q[:0]
    k = np.linalg.norm(Q - np.roll(Q, 1, 0), axis=1) > tol; Q = Q[k]
    return Q if len(Q) >= 3 else Q[:0]

def clip_convex(Q, H):
    """intersection with convex polygon H"""
    H = ccw(H)
    for i in range(len(H)):
        a, b = H[i], H[(i + 1) % len(H)]; e = b - a; n = V([-e[1], e[0]]); n = n / (np.linalg.norm(n) + 1e-12)
        if ((Q - a) @ n).min() < 0: Q = clip(Q, a, n)
        if len(Q) == 0: break
    return clean(Q)

def subtract_convex(Q, H, keep=.12):
    """part of Q outside convex H: one half plane of H that keeps the most"""
    H = ccw(H)
    A = area2(Q); lo, hi = Q.min(0), Q.max(0); hl, hh = H.min(0), H.max(0)
    if (lo >= hh).any() or (hi <= hl).any(): return Q
    best, ba = Q[:0], 0
    for i in range(len(H)):
        a, b = H[i], H[(i + 1) % len(H)]; e = b - a; n = V([e[1], -e[0]]); n = n / (np.linalg.norm(n) + 1e-12)
        c = clip(Q, a, n)
        if len(c) >= 3:
            s = area2(c)
            if s > ba: best, ba = c, s
    return clean(best) if ba > keep * A else Q[:0]

def difference(Q, H, least=.0008):
    """Q minus convex H as convex pieces, the largest first. Curved outlines leave slivers behind: those below `least` are dropped"""
    H = ccw(H); lo, hi = Q.min(0), Q.max(0); hl, hh = H.min(0), H.max(0)
    if (lo >= hh).any() or (hi <= hl).any(): return [Q]
    out = []; rest = Q
    while len(rest) >= 3 and len(out) < 5:
        best, ba, cut = None, least, None
        for i in range(len(H)):
            a, b = H[i], H[(i + 1) % len(H)]; e = b - a; n = V([e[1], -e[0]]); n = n / (np.linalg.norm(n) + 1e-12); c = clip(rest, a, n)
            if len(c) >= 3 and area2(c) > ba: best, ba, cut = c, area2(c), (a, n)
        if best is None: break
        out.append(clean(best)); rest = clip(rest, cut[0], -cut[1])
    return [q for q in out if len(q) >= 3]

def inset(Q, d):
    d = np.broadcast_to(V(d, float), (len(Q),)); e = np.roll(Q, -1, 0) - Q; n = unit(np.stack([-e[:, 1], e[:, 0]], 1)); c = (Q * n).sum(1) + d
    out = []
    for i in range(len(Q)):
        a, b = n[i - 1], n[i]; det = a[0] * b[1] - a[1] * b[0]
        if abs(det) < .05: out.append(Q[i] + b * d[i]); continue
        out.append([(c[i - 1] * b[1] - c[i] * a[1]) / det, (a[0] * c[i] - b[0] * c[i - 1]) / det])
    return V(out, float)

# ---------------------------------------------------------------- mouldings. x = across, y = towards the viewer. Listed from -x to +x
def arc(cx, cy, r, a0, a1, n):
    a = np.radians(np.linspace(a0, a1, n)); return np.stack([cx + r * np.cos(a), cy + r * np.sin(a)], 1)

def mirror(H):
    """H: right half from the centre line outwards. Returns the full profile from left to right"""
    H = V(H, float); L = (H * (-1, 1))[::-1]
    return np.concatenate([L[:-1] if abs(H[0, 0]) < 1e-6 else L, H])

def prof_rib(w=.42, d=.46):
    """roll with fillet between hollow chamfers, right half from the nose outwards"""
    h = np.concatenate([[[0.0, 1.0], [.10, 1.0], [.115, .965]], arc(.0, .80, .235, 48, -28, 4) * (1, 1), [[.20, .665]], arc(.62, .74, .37, 200, 262, 4), [[.80, .36], [1.0, .27], [1.0, -.05]]])
    return mirror(h * (w / 2, d))

def prof_rib_low(w=.42, d=.46):
    h = V([[0, 1.0], [.13, .98], [.26, .84], [.22, .66], [.40, .47], [.80, .36], [1.0, .27], [1.0, -.05]]); return mirror(h * (w / 2, d))

def prof_transverse(w=.74, d=.66):
    """heavy arch of two orders: fat roll with fillet, hollows, side rolls"""
    h = np.concatenate([[[0, 1.0], [.075, .99]], arc(0, .82, .20, 50, -30, 3), arc(.36, .72, .16, 195, 262, 2), arc(.50, .55, .13, 95, -20, 3), arc(.80, .47, .15, 195, 255, 2), [[1.0, .26], [1.0, -.05]]])
    return mirror(h * (w / 2, d))

def prof_formeret(w=.40, d=.30):
    h = np.concatenate([[[0, 1.0], [.16, .96]], arc(.05, .72, .33, 25, -30, 2), [[.48, .42], [1.0, .30], [1.0, -.60]]]); return mirror(h * (w / 2, d))

def prof_opening(kind, reveal=.55, face=.34):
    """surround of an opening. x = away from the hole, y = towards the room. Starts deep in the reveal"""
    r, f = reveal, face
    if kind == 'chamfer': P = [[0, -r], [0, -.12], [.02, -.10], [.10, .02], [.12, .035], [f - .02, .035], [f, .02], [f, -.05]]
    elif kind == 'roll':
        P = np.concatenate([[[0, -max(r, .275)], [0, -.26], [.015, -.245]], arc(.075, -.20, .062, 215, 40, 6), [[.115, -.165], [.13, -.12]], arc(.22, -.10, .085, 190, 95, 4), [[.225, .0], [.24, .03], [.31, .04], [.34, .02], [.34, -.05]]]); k = f / .34; P[:, 0] *= k; P[1:, 1] *= min(1, k); P[0, 1] = -max(r, .275 * min(1, k))
    elif kind == 'double':
        P = np.concatenate([[[0, -r], [0, -.34]], arc(.05, -.31, .05, 210, 60, 5), [[.09, -.24]], arc(.17, -.24, .07, 185, 95, 3), [[.17, -.14]], arc(.23, -.11, .055, 215, 40, 5), [[.285, -.05]], arc(.35, -.03, .06, 190, 95, 3), [[.36, .05], [f + .05, .065], [f + .08, .04], [f + .08, -.05]]])
    else: P = [[0, -r], [0, -.012], [.012, .012], [f - .012, .012], [f, 0], [f, -.05]]
    return V(P, float)

def prof_string(h=.26, d=.17):
    """string course / drip moulding. x = up, y = out. from the bottom up"""
    P = np.concatenate([[[0, -.03], [.0, .02], [.05, .03]], arc(.12, .035, .055, 200, 90, 4)[:, :] * (1, 1), [[.17, .115], [.19, .17], [.235, .17], [.26, .12], [.31, -.03]]])
    return V(P, float) * (h / .31, d / .17)

def prof_arclen(prof): return arclen(prof)

def prof_normals(prof):
    """outward normal of a profile drawn left to right with the open side up (+y)"""
    D = unit(np.diff(prof, axis=0)); n = np.stack([-D[:, 1], D[:, 0]], 1)
    return unit(np.concatenate([n[:1], n[:-1] + n[1:], n[-1:]]))

# ---------------------------------------------------------------- sweep
def sweep(mb, mat, path, E, prof, stone=.55, joint=.010, jit=.004, uv=2.2, dens=24, mids=0, tint=None, wear=.35, closed=False, ends=False, seed=0, skip=None, bake=True, rough=.004, edgew=.6, high=2.5):
    """Moulded stones laid along a path. E = profile y axis per path point. S = E x D.
    Every stone is a separate piece with a recessed joint, its own tint, texture offset and a tiny misplacement."""
    rng = np.random.default_rng(seed + 7919); path = V(path, float); s = arclen(path); L = s[-1]; E = np.broadcast_to(V(E, float), path.shape)
    D = unit(np.gradient(path, s, axis=0)); E = unit(E - (E * D).sum(1, keepdims=True) * D); k = len(prof); pa = arclen(prof); pn = prof_normals(prof)
    e_ = unit(np.diff(path, axis=0)); turn = np.r_[0, np.arccos(np.clip((e_[:-1] * e_[1:]).sum(1), -1, 1)), 0]      # corners of the path, the point of an arch above all
    n = max(1, int(round(L / stone))); cut = np.linspace(0, L, n + 1); cut[1:-1] += rng.uniform(-.22, .22, n - 1) * L / n
    w1, w2 = Waves(rng, .5, 8, 3), Waves(rng, .75, 8, 3); ch = mb.chart(L, pa[-1], dens); at = lambda x, A: np.stack([np.interp(x, s, A[:, c]) for c in range(3)], -1)
    gone = [skip is not None and bool(skip(i, n, (cut[i] + cut[i + 1]) / 2)) for i in range(n)]
    for i in range(n):
        if gone[i]: continue
        a, b = cut[i], cut[i + 1]; l = b - a; g = joint * .5; bv = min(.022, l * .2)
        far = at((a + b) / 2, path)[2] > high and not ends; ov = .007 if far else .012; ss = [a - ov, a + bv] if far else [a - ov, a + g + bv]      # both ends dive under the neighbour: the joint is a groove, not a slit, also when the two stones sit a little apart
        ss += [a + l * (q + 1) / (mids + 1) for q in range(mids)] + ([b + ov] if far else [b - g - bv, b + ov])
        # keep curved stones round: one extra ring where the path bends
        if mids == 0:
            d0, d1 = at(a, D), at(b, D); q = np.where((s > a + g + bv) & (s < b - g - bv), turn, 0); q = int(q.argmax()) if q.max() > .2 else -1
            if q >= 0: ss.insert(2, s[q])      # the ring sits right in the corner, so the arch stays pointed
            elif np.dot(d0, d1) < .984: ss.insert(2, (a + b) / 2)
        ss = V(ss); m = len(ss); shr = np.zeros(m); shr[0] = -min(.018 if far else .024, joint * 2.4); shr[-1] = -min(.012, joint * 1.2) if far else shr[0]
        C, Dd, Ee = at(ss, path), unit(at(ss, D)), unit(at(ss, E)); Ss = np.cross(Ee, Dd)
        pr = prof[None] + pn[None] * shr[:, None, None]
        if mids == 0 and q >= 0: pr[2] = pr[2] * (1 / np.cos(turn[q] / 2), 1)      # mitre
        j = rng.normal(0, jit, 2); tw = rng.normal(0, jit * 2)
        x = pr[..., 0] + j[0] + tw * pr[..., 1]; y = pr[..., 1] + j[1] - tw * pr[..., 0]
        P = C[:, None] + x[..., None] * Ss[:, None] + y[..., None] * Ee[:, None]
        if rough: P = P + (w1(P.reshape(-1, 3)) * rough).reshape(m, k, 1) * (pn[None, :, :1] * Ss[:, None] + pn[None, :, 1:] * Ee[:, None])
        if wear:   # knocked arrises: pull the outermost vertices in where the noise says so
            w = smooth(.62, 1.3, w2(P.reshape(-1, 3))).reshape(m, k) * wear; w[:, 0] = w[:, -1] = 0
            P = P - w[..., None] * .05 * (pn[None, :, :1] * Ss[:, None] + pn[None, :, 1:] * Ee[:, None])
        off = rng.uniform(0, 1, 2); UV = np.stack(np.broadcast_arrays(pa[None] / uv + off[0], ss[:, None] / uv + off[1]), -1)
        LM = np.stack(np.broadcast_arrays(ss[:, None], pa[None]), -1)
        t = (tint if tint is not None else np.ones(3)) * (1 + rng.normal(0, .07)) * (1 + rng.normal(0, .02, 3))
        cav = np.zeros((m, k)); cav[0] = .9; cav[-1] = .35 if far else .9; ed = np.zeros((m, k)); cv = np.concatenate([[0], (np.diff(prof, axis=0)[:-1, 0] * np.diff(prof, axis=0)[1:, 1] - np.diff(prof, axis=0)[:-1, 1] * np.diff(prof, axis=0)[1:, 0]), [0]])
        ed[:, cv < -1e-5] = edgew; cav[:, cv > 1e-5] = np.maximum(cav[:, cv > 1e-5], .45)
        mb.grid(mat, P, UV, LM=LM, chart=ch, tint=t, cav=cav, edge=ed, bake=bake)
        for q in ([1] if (ends and i == 0) or (i and gone[i - 1]) else []) + ([m - 2] if (ends and i == n - 1) or (i < n - 1 and gone[i + 1]) else []):
            R = P[q]; c = R.mean(0); F = [[k, e, e + 1] if q == 1 else [k, e + 1, e] for e in range(k - 1)]
            mb.add(mat, np.concatenate([R, c[None]]), F, UV=np.concatenate([prof, prof.mean(0)[None]]) / uv, LM=np.tile(LM[q, 0], (k + 1, 1)), chart=ch, tint=t, bake=False)
    return ch
