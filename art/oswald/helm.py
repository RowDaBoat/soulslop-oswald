"""Oswald's helm: tall great-helm / sallet hybrid. Prow shaped visor with eight lancet slits, void behind it, crown of broken gilded flames, shark-fin comb, sun rondels, flared tail."""
from forge import *
from arms import star

class HelmS:
    """star shaped round a vertical axis. knots = (z, y0, front, back, half width, front exponent, back exponent). a = degrees, 0 = front, + = his left, b = z"""
    def __init__(self, K): z = [k[0] for k in K]; self.f = [curve(*zip(z, [k[i] for k in K])) for i in range(1, 7)]; self.lo, self.hi = z[0], z[-1]
    def __call__(self, a, b, off=0.0):
        a, b = np.broadcast_arrays(np.asarray(a, float), np.asarray(b, float)); t = rad(a); y0, fr, bk, w, nf, nb = [f(b) for f in self.f]; c, s = np.cos(t), np.sin(t); n = np.where(c > 0, nf, nb); d = np.where(c > 0, fr, bk)
        r = (np.abs(c / np.maximum(d, 1e-4)) ** n + np.abs(s / np.maximum(w, 1e-4)) ** n) ** (-1 / n) + off; return np.stack([r * s, y0 - r * c, b + 0 * r], -1)

#            z      y0     front  back   half   nf    nb
KN = [(1.500, -.052, .122, .160, .092, 1.45, 2.0),
      (1.550, -.054, .150, .140, .076, 1.26, 2.0),
      (1.600, -.056, .149, .120, .078, 1.20, 2.05),
      (1.650, -.057, .142, .109, .086, 1.18, 2.1),
      (1.700, -.057, .135, .107, .093, 1.20, 2.1),
      (1.755, -.056, .129, .110, .096, 1.28, 2.1),
      (1.800, -.053, .121, .112, .094, 1.42, 2.05),
      (1.840, -.045, .104, .108, .085, 1.55, 2.0),
      (1.878, -.034, .080, .096, .069, 1.66, 2.0),
      (1.908, -.021, .052, .074, .048, 1.76, 2.0),
      (1.928, -.010, .025, .042, .025, 1.85, 2.0),
      (1.936, -.004, .003, .006, .003, 2.0, 2.0)]
EYE = (.0670, 1.7240, .0168)                                    # the coal behind the bars: how far from the nose along the visor, height, depth behind its face. The empties in eyes.json are written from it

def build(B):
    H = HelmS(KN); out0 = len(PARTS)
    brow = lambda a: 1.778 + .032 * smooth(0, 72, np.abs(a)) - .014 * smooth(80, 180, np.abs(a))                       # the scowl: low over the nose, rising to the temples
    # ---------------------------------------------------------------- visor with cut slits
    al = 72.0; A_of = lambda s: -al + 2 * al * s
    zb = lambda s: 1.543 + .080 * np.abs(2 * s - 1) ** 1.15; zt = lambda s: brow(A_of(s)) - .001
    F = surf(H, (-al, al), (zb, zt), lambda A, z, s, t: .0085 + .007 * smooth(.86, 1.0, t) * cusp(A, 0, 60, 2) + .004 * bump(t, .02, .10))
    probe = Patch(F, m=(161, 81)); row = lambda t: probe.look(probe.ca, probe.gs, np.full_like(probe.gs, t)); c_ = row(.55); s_of = lambda x: np.interp(np.asarray(x) + np.interp(.5, probe.gs, c_), c_, probe.gs); x_of = lambda s: np.interp(s, probe.gs, c_) - np.interp(.5, probe.gs, c_)
    cen = np.array([.0165, .0365, .0560, .0745]); wid = np.array([.0056, .0053, .0048, .0042]); cen_all = np.concatenate([-cen[::-1], cen]); wid_all = np.concatenate([wid[::-1], wid])
    t_b = lambda x: .165 + .20 * smooth(.012, .080, np.abs(x)) ** 1.1; t_t = lambda x: .930 - .035 * smooth(.0, .02, .02 - np.abs(x)) - .10 * smooth(.050, .080, np.abs(x))
    zone = lambda x, t: smooth(t_b(x) - .02, t_b(x) + .13, t) * (1 - smooth(t_t(x) - .10, t_t(x) + .004, t))
    def relief(A, z, s, t):
        x = x_of(s); ax = np.abs(x); inz = zone(x, t); bars = np.zeros_like(x)
        for c0, h0 in ((.02675, .0046), (.04650, .0046), (.06560, .0045)): bars = np.maximum(bars, crease(ax - c0, h0 * 1.35, .10) * .0052)                  # each bar is a blade
        return bars * inz + .0100 * keel(x, .020, .03) * (1 - .55 * smooth(.9, 1, t)) + .0034 * crease(x, .009, .1) * inz
    def frames(s, t):
        """a thin gilded line round every slit, finer towards the chin, so that the face reads by torch light"""
        x = x_of(s); lo_, hi_ = t_b(x), t_t(x); v = (t - lo_) / (hi_ - lo_); vv = np.clip(v, 0, 1); d = np.min([np.abs(x - c) - w * np.minimum(1, np.minimum(vv / .13, (1 - vv) / .16) + 1e-9) ** .62 for c, w in zip(cen_all, wid_all)], 0); d = np.hypot(np.maximum(d, 0), np.maximum(np.maximum(-v, v - 1), 0) * (hi_ - lo_) * .235)
        return lerp(.00055, .00120, smooth(0, .75, vv)) - np.abs(d - .0014)
    def gills(s, t):
        """breaths: four louvres pressed into each cheek, hooded, so that they open downwards. Returns the height and the distance to their gilded lips"""
        x, z = np.abs(x_of(s)), lerp(zb(s), zt(s), t); high, line = np.zeros(np.shape(x)), np.full(np.shape(x), -9.0)
        for i in range(4):
            cx_, cz_, l = .1085 + .0004 * i, 1.6320 + .0205 * i, (.0150, .0182, .0205, .0205)[i]; u, v = (x - cx_) * .88 + (z - cz_) * .47, (z - cz_) * .88 - (x - cx_) * .47; k = np.clip(1 - (u / l) ** 2, 0, 1) ** .5; w = .0027 * k ** 1.3
            high = high + np.where(v > w, .0034 * k * smooth(w + .0090, w, v), np.where(v > -w, -.0060 * k, 0)); line = np.maximum(line, np.minimum(.00095 - np.abs(v - w - .0013), (l * .97 - np.abs(u)) * .6))
        return high, line
    ink = lambda A, z, s, t: union(frames(s, t), gills(s, t)[1], flame(x_of(s), t * .235 - .018, .150, .0040, .7), *[flame(x_of(s) - q * (.030 + .012 * np.sin(t * 6)), t * .235 - .024, l, .0036, .8) for q, l in ((1, .030), (-1, .030))])
    p = Patch(F, relief, m=(161, 81)); q = Part('Visor', 'head', 'steel', dict(band=.0110, band_edges='abAB', band_h=.0014, rim=.0034, rim_edges='abAB', visor=1, orn='flame'), p, 'plate', 1.6)
    bw = .0110; e = .0009
    V = [('b', 0), ('b', bw - e), ('b', bw + e)] + [('lo', .55)] + [('v', v) for v in (0, .035, .10, .24, .40, .56, .72, .86, .955, 1.0)] + [('B', bw + e), ('B', bw - e), ('B', 0)]
    wv = lambda v: np.minimum(1, (np.minimum(v / .13, (1 - v) / .16) + 1e-9)) ** .62
    C = [('a', 0), ('a', bw - e), ('a', bw + e), ('s', float(s_of(-.097)))]
    for i in range(8):
        C += [('L', i), ('R', i)]
        if i < 7: m = (cen_all[i] + wid_all[i] + cen_all[i + 1] - wid_all[i + 1]) / 2; C += [('s', float(s_of(-.0052))), ('s', .5), ('s', float(s_of(.0052)))] if i == 3 else [('s', float(s_of(m)))]
    C += [('s', float(s_of(.097))), ('A', bw + e), ('A', bw - e), ('A', 0)]
    nr, nc = len(V), len(C); S, T = np.zeros((nr, nc)), np.zeros((nr, nc))
    def edge_s(t, w, end): d = p.look(p.D['a' if end == 0 else 'A'], p.gs, np.full_like(p.gs, t)); d = d if end == 0 else d[::-1]; x = np.interp(w, np.maximum.accumulate(d[:70]), p.gs[:70]); return x if end == 0 else 1 - x
    for j, (k, v) in enumerate(V):
        tn = 0.0 if k == 'b' else 1.0 if k == 'B' else .1 if k == 'lo' else .15 + .75 * v; w = 0.0 if k == 'v' and v in (0, 1) else float(wv(v)) if k == 'v' else .55
        for i, (ck, c) in enumerate(C): S[j, i] = 0 if (ck, c) == ('a', 0) else 1 if (ck, c) == ('A', 0) else edge_s(tn, c, 0) if ck == 'a' else edge_s(tn, c, 1) if ck == 'A' else c if ck == 's' else float(s_of(cen_all[c] + (-1 if ck == 'L' else 1) * wid_all[c] * w))
    for i in range(nc):
        for j, (k, v) in enumerate(V):
            x = float(x_of(S[j, i])); db = p.look(p.D['b'], np.full_like(p.gt, S[j, i]), p.gt); dB = p.look(p.D['B'], np.full_like(p.gt, S[j, i]), p.gt)[::-1]; tb = lambda w: np.interp(w, np.maximum.accumulate(db[:40]), p.gt[:40]); tB = lambda w: 1 - np.interp(w, np.maximum.accumulate(dB[:40]), p.gt[:40])
            T[j, i] = tb(v) if k == 'b' else tB(v) if k == 'B' else lerp(tb(bw + e), max(t_b(x), tb(bw + e) + .02), v) if k == 'lo' else lerp(max(t_b(x), tb(bw + e) + .02), min(t_t(x), tB(bw + e) - .012), v)
    r0, r1 = [j for j, (k, v) in enumerate(V) if k == 'v'][0], [j for j, (k, v) in enumerate(V) if k == 'v'][-1]; keep = np.ones((nr - 1, nc - 1), bool)
    for i, (ck, c) in enumerate(C):
        if ck == 'L': keep[r0:r1, i] = False
    S0, T0 = S, T; k_ = 1
    if DENSE_():                                                                                    # the sculpt: every cell of the same grid split, slits stay where they are
        k_ = 20; fi = lambda X, ax: np.concatenate([np.take(X, [0], ax)] + [np.take(X, np.arange(X.shape[ax] - 1), ax) * (1 - w) + np.take(X, np.arange(1, X.shape[ax]), ax) * w for w in (np.arange(1, k_ + 1) / k_)], ax)
        def split(X):
            for ax in (0, 1):
                n = X.shape[ax]; idx = np.arange((n - 1) * k_ + 1) / k_; i = np.minimum(idx.astype(int), n - 2); f_ = idx - i; f_ = f_[:, None] if ax == 0 else f_[None]; X = np.take(X, i, ax) * (1 - f_) + np.take(X, i + 1, ax) * f_
            return X
        S, T = split(S), split(T); keep = np.repeat(np.repeat(keep, k_, 0), k_, 1)
    d = p.dist(S, T); hb = .0014 * (1 - smooth(bw - e, bw + e, d)); extra = roof(ink(0, 0, S, T), .0012, .004) + gills(S, T)[0] if DENSE_() else 0.0; P = p.point(S, T, hb + extra); N = p.normal(S, T); U, Vv = p.look(p.ca, S, T) - p.look(p.ca, .5 + 0 * S, T), p.look(p.cb, S, T)
    if DENSE_(): N = unit(np.cross(np.gradient(P, axis=1), np.gradient(P, axis=0))) * p.sg
    idx = q.add(P, (S, T), (U, Vv), MAIN, d, (p.dist(S, T, 'aA'), p.dist(S, T, 'bB')), (U, Vv - p.Lb / 2), inlay=ink(0, 0, S, T)); cn = np.stack([N[:-1, :-1], N[:-1, 1:], N[1:, 1:], N[1:, :-1]], 2) if DENSE_() else p.corners(S, T, N).reshape(nr - 1, nc - 1, 4, 3)
    f = np.stack([idx[:-1, :-1], idx[:-1, 1:], idx[1:, 1:], idx[1:, :-1]], -1); q.raw(f[keep], cn[keep])
    # slit walls, black iron
    w_ = Part('Slits', 'head', 'iron', dict(kind='slit'), None, 'plate', 1.2); dep = .0068
    for i, (ck, c) in enumerate(C):
        if ck != 'L': continue
        for col, sg in ((i, 1), (i + 1, -1)):
            X, NN = P[r0 * k_:r1 * k_ + 1:k_, col * k_], N[r0 * k_:r1 * k_ + 1:k_, col * k_]; side = unit(P[(r0 + 4) * k_, (i + 1) * k_] - P[(r0 + 4) * k_, i * k_]) * sg; bk = X - NN * dep - side * .0012; k = w_.add(np.stack([X, bk]), None, (np.linspace(0, .15, len(X))[None], np.array([[0], [dep]])), MAIN, isle=0); w_.quads(k, np.tile(unit(side + NN * .25), (2, 1, 1)), dup=w_.nv > 2 * len(X))
    # bead round the visor
    nr, nc = P.shape[:2]; L = [(0, i) for i in range(nc)] + [(j, nc - 1) for j in range(1, nr)] + [(nr - 1, i) for i in range(nc - 2, -1, -1)] + [(j, 0) for j in range(nr - 2, 0, -1)]; j, i = np.array(L).T; X, NN = P[j, i], N[j, i]; ev = unit(np.roll(X, -1, 0) - np.roll(X, 1, 0)); O = np.cross(ev, NN); G = X - P[(r0 + 4) * k_].mean(0); O = unit(O * np.sign(np.sum(O * G, 1, keepdims=True))); l = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(X, axis=0), axis=1))])
    R, dirs, th = bead_ring(X, NN, O, .0034, .0011, 9 if DENSE_() else 4); arc = (th[0] - th)[:, None] * .0034; uvb = np.stack([U[j, i], Vv[j, i]], 1); gu = unit(uvb - np.array([0, .12])); k = q.add(R, (S[j, i][None], T[j, i][None]), (l[None], arc), RIM, -arc, (0 * arc, 0 * arc), (U[j, i][None], Vv[j, i][None] - p.Lb / 2), [uvb[:, c][None] + gu[:, c][None] * arc * .8 for c in (0, 1)], isle=0); q.quads(k, dirs, wrap=True)
    for ed in 'aA': rivet_row(q, ed, .0060, .032, .0028, .08, .92, mat='steel', seg=6)
    # ---------------------------------------------------------------- what is inside
    sheet('Void', surf(H, (-180, 180), (1.548, 1.885), lambda A, z, s, t: -.013 - .050 * bump(A, 0, 62) - .034 * smooth(1.640, 1.555, z) * (1 - .6 * bump(A, 0, 62))), 'head', n=(25, 7), rim=0, closed=True, mat='black', style=dict(kind='void'), dens=.2)
    # two coals close behind the bars, wide enough to be seen through two slits at once, and what they light up: the hollow behind them and the inner sides of the bars. From the side the far eye itself is hidden by the bars, then these sides are what one sees of it.
    # texture coordinates: finish.py scales .05 to the whole eye texture. Its left half is the coal, its right half a ramp for the light around it
    def inside(x, z, dep):
        """point behind the face of the visor. x = along it from the nose (+ = his left), dep = depth"""
        x, z = np.broadcast_arrays(np.asarray(x, float), np.asarray(z, float)); A = A_of(s_of(x)); P = H(A, z, .0085); h = 1.0; n = unit(np.cross(H(A + h, z, .0085) - H(A - h, z, .0085), H(A, z + .002, .0085) - H(A, z - .002, .0085))); n = n * np.sign(np.sum(n * (P - np.array([0, -.03, 0])), -1, keepdims=True)); return P - n * np.asarray(dep, float)[..., None], n
    lamp = lambda I, y: (.0270 + .0108 * np.clip(I, 0, 1), .0040 + .042 * (np.asarray(y, float) - 1.66) / .13)                              # brightness and height -> place on the ramp
    where_ = {}
    for sd, sg in (('l', 1), ('r', -1)):
        c, n = inside(sg * EYE[0], EYE[1], EYE[2]); y = unit(n * .72 + np.array([0, -.28, -.03])); x = unit(np.cross([0, 0, 1], y)); x = x * np.sign(x[0]) * sg; z = np.cross(x, y); z = z * np.sign(z[2]); x = unit(x + z * .30); z = unit(np.cross(y, x)); z = z * np.sign(z[2]); where_[sd] = c      # almond, slanting down to the nose
        g = Part('Glow_Eyes_' + sd, 'head', 'glow', dict(kind='eye'), None, 'glow'); th, ph = np.meshgrid(np.linspace(0, 2 * math.pi, 17), np.linspace(0, math.pi / 2, 5)); u, v = np.sin(ph) * np.cos(th), np.sin(ph) * np.sin(th); w = v * (1 - .50 * np.abs(u) ** 1.7)
        k = g.add(c + x * (u * .0205)[..., None] + z * (w * .0098)[..., None] + y * (np.cos(ph) * .0050 - .0040 * u * u)[..., None], None, (.0125 + .0118 * u, .025 + .0235 * v)); g.quads(k, unit(x * u[..., None] + z * w[..., None] + y * np.cos(ph)[..., None]))
        xx, zz = np.meshgrid(sg * (EYE[0] + np.array([-.052, -.034, -.017, .0, .012, .021, .029])), EYE[1] + np.array([-.050, -.028, -.010, .008, .024, .041])); B_, bn = inside(xx, zz, EYE[2] + .0170 + .10 * np.abs(np.abs(xx) - EYE[0])); d = np.linalg.norm((B_ - c - y * ((B_ - c) @ y)[..., None]) * [1, 1, 1.15], axis=-1); edge = np.ones(xx.shape); edge[[0, -1]] = 0; edge[:, [0, -1]] = 0
        g.quads(g.add(B_, None, lamp(.77 * np.exp(-(d / .0245) ** 2) * edge, zz)), bn)
        for i, (ck, q_) in enumerate(C):
            if ck != 'L' or (q_ > 3) != (sg > 0): continue
            for col, s2 in ((i, 1), (i + 1, -1)):
                r_ = np.arange(r0 + 4, r1 + 1) * k_; X, NN = P[r_, col * k_], N[r_, col * k_]; side = unit(P[(r0 + 4) * k_, (i + 1) * k_] - P[(r0 + 4) * k_, i * k_]) * s2; W2 = np.stack([X + side * .0005 - NN * .0009, X - NN * .0068 - side * .0005]); to = c - W2; l = np.linalg.norm(to, axis=-1); I = (.55 + .45 * np.maximum(np.sum(to / l[..., None] * unit(side * 1.0 - NN * .35), -1), 0) ** .7) / (1 + (to[..., 2] / .0135) ** 2 + (np.maximum(l - .020, 0) / .030) ** 2) * np.array([[1.0], [1.3]]) * np.array([0, .8, 1, 1, .8, .0])[None]
                g.quads(g.add(W2, None, lamp(I, W2[..., 2])), np.tile(unit(side + NN * .25), (2, 1, 1)))
    json_ = {'Eye_' + k: [round(float(c[0]), 4), round(float(c[2]), 4), round(float(-c[1]), 4)] for k, c in where_.items()}
    if not DENSE_(): import json; json.dump(json_, open(os.path.join(HERE, 'eyes.json'), 'w'))
    # ---------------------------------------------------------------- skull, sides, tail
    ink = lambda A, z, s, t: union(*[flame(rad((np.abs(A) - q)) * .085 * smooth(1.94, 1.86, z), z - 1.800 - .032 * smooth(0, 72, q) - .016 + .014 * smooth(80, 180, q), l, .0056, .85, wv, 1.8) for q, l, wv in ((34, .085, .004), (62, .060, 0), (92, .085, .004), (122, .060, 0), (150, .080, .004))])
    sheet('Skull', surf(H, (-180, 180), (lambda s: brow(-180 + 360 * s) - .006, 1.9355), .0015), 'head', n=(41, 12), shape=None, rim=0, closed=True, dens=1.2, fine=lambda A, z, s, t: .0040 * np.max([keel(np.abs(A) - q, 13, .05) for q in (34, 62, 92, 122, 150)], 0) * smooth(1.80, 1.83, z) * (1 - smooth(1.88, 1.925, z)) + roof(ink(A, z, s, t), .0012, .004), inlay=ink)
    zc = lambda s: 1.588 + .012 * np.cos((2 * s - 1) * math.pi) - .012 * cusp(s, .5, .2, 1.6); ink = lambda A, z, s, t: union(*[flame(rad(np.abs(A - 180) - q) * .098, z - 1.588 - .012, l, .0052, .9, wv, 2) for q, l, wv in ((0, .150, 0), (30, .095, .005), (62, .130, 0), (92, .085, .004))])
    sheet('Cheek', surf(H, (65, 295), (zc, lambda s: brow(180 - np.abs(115 * (2 * s - 1))) + .004), .0022), 'head', n=(33, 9), shape=lambda A, z, s, t: .0030 * keel(A - 180, 14, .1), rim=.0028, rim_edges='b', rim_seg=3, dens=1.1, fine=lambda A, z, s, t: .0042 * np.max([keel(np.abs(A - 180) - q, 14, .05) for q in (30, 62, 92)], 0) * smooth(.02, .15, t) * smooth(1, .85, t) + roof(ink(A, z, s, t), .0012, .004), inlay=ink)
    for i, (z0, z1, a0, o0, o1) in enumerate(((1.578, 1.624, 79, .0075, .0105), (1.566, 1.602, 90, .0060, .0070))):                # pointed neck guard in two lames, short enough to stay inside the collar
        sheet(f'Tail_{i + 1}', surf(H, (a0, 360 - a0), (lambda s, z0=z0: z0 - .016 * cusp(s, .5, .13, 1.0) - .009 * np.maximum(cusp(s, .22, .09), cusp(s, .78, .09)) + .010 * np.abs(2 * s - 1) ** 2, z1), lambda A, z, s, t, o0=o0, o1=o1: o0 + (o1 - o0) * (1 - t) ** 1.7), 'head', n=(27, 6), shape=lambda A, z, s, t: .0055 * np.maximum(keel(s - .5, .12, .05), np.maximum(keel(s - .22, .09, .05), keel(s - .78, .09, .05))) * smooth(1, .3, t), band=.0085, band_edges='b', rim=.0030, rim_edges='b', rim_seg=4, inner='iron', ks=[(.5, .005), (.22, 0), (.78, 0)])
    for p in PARTS:                                                                                                           # it is articulated: the lower a lame, the less it follows the head, the runtime lets him nod by up to 40 degrees
        if p.name.startswith('Tail_'): p.W = {b: np.full(p.nv, w) for b, w in (dict(head=.5, neck_01=.5) if p.name.startswith('Tail_1') else dict(head=.15, neck_01=.5, spine_03=.35)).items()}
    # ---------------------------------------------------------------- crown: gilded circlet and flames
    co = lambda A: .0105 + .0045 * smooth(98, 78, np.abs(A)) + .007 * cusp(A, 0, 60, 2)                                       # it lies on the rim of the visor and hides the joint
    crown = sheet('Circlet', surf(H, (-180, 180), (lambda s: brow(-180 + 360 * s) - .0125 - .011 * cusp(s, .5, .035, 1), lambda s: brow(-180 + 360 * s) + .019 + .004 * cusp(s, .5, .05, 1)), lambda A, z, s, t: co(A)), 'head', n=(57, 5), closed=True, mat='gold', shape=lambda A, z, s, t: .0045 * keel(A, 9, .06) + .0018 * keel(t - .5, .5, .2), rim=.0030, rim_seg=4, ks=[(.5, .0050)], style=dict(orn='crown'), dens=1.5)
    #        angle  length  lean  back  half width  broken, or (where, outwards, backwards, upwards): the blow that snapped its neighbours has bent this one
    rays = [(0, .188, 9, .36, .0165, None), (19, .098, 19, .30, .0125, None), (-19, .098, 19, .30, .0125, .50), (39, .168, 21, .40, .0150, None), (-39, .168, 21, .40, .0150, (.46, .92, .28, -.50)), (61, .092, 28, .30, .0120, None), (-61, .092, 28, .30, .0120, None),
            (84, .152, 30, .46, .0150, None), (-84, .152, 30, .46, .0150, .44), (109, .082, 34, .34, .0115, .6), (-109, .082, 34, .34, .0115, None), (134, .118, 38, .32, .0130, None), (-134, .118, 38, .32, .0130, None), (159, .070, 40, .2, .0105, None), (-159, .070, 40, .2, .0105, .5)]
    for k, (a, L, lean, back, w, brk) in enumerate(rays):
        brk, hit = (None, brk) if isinstance(brk, tuple) else (brk, None)
        c = H(np.array(float(a)), np.array(float(brow(a) + .006)), float(co(a)) - .001); o = H(np.array(float(a)), np.array(float(brow(a))), 1.0) - H(np.array(float(a)), np.array(float(brow(a))), 0.0); o[2] = 0; o = unit(o); up = np.array([0, 0, 1.0]); dr = up * math.cos(rad(lean)) + o * math.sin(rad(lean)); bend = np.array([0, back * .9, .10]) - o * .18
        hit = hit and (hit[0], o * hit[1] + np.array([0, hit[2], hit[3]]))
        spike(f'Ray_{k:02d}', c, dr, bend, L, .0058, 'head', flat=w / .0058, edge=.06, seg=8, rings=7, collar=0, sink=.012, root=(-o * .0092, .0150), fat=.30, power=.95, broken=brk, seed=k, foot=.05, mat='gold', style=dict(kind='ray'), dens=1.3, twist=(-1) ** k * 8, kink=hit)
    # ---------------------------------------------------------------- comb: a shark fin that starts at the brow and leaves the skull as a hook
    prof = [H(np.array(0.0), np.array(z), 0.0) for z in (1.812, 1.845, 1.878, 1.905, 1.925)] + [np.array([0, -.004, 1.935])] + [H(np.array(180.0), np.array(z), 0.0) for z in (1.922, 1.895, 1.855, 1.805, 1.750, 1.690)]; pf = path_pts(np.array(prof))
    hgt = lambda t: .0035 + .0125 * smooth(0, .12, t) * smooth(1, .85, t); wd = curve((0, .0035), (.3, .0085), (.7, .0085), (1, .0035)); ctr = np.array([0, -.03, 1.72])
    tang = lambda t: unit(pf(np.minimum(t + .02, 1)) - pf(np.maximum(t - .02, 0)))
    def FC(s, t, o=0.0):
        s, t = np.broadcast_arrays(np.asarray(s, float), np.asarray(t, float)); c = pf(t); tg = tang(t); up = np.cross(np.array([1., 0, 0]) + 0 * tg, tg); up = up * np.sign(np.sum(up * (c - ctr), -1, keepdims=True)); x = 2 * s - 1; h = hgt(t); w = wd(t) + np.asarray(o)
        return c + np.array([1., 0, 0]) * (np.sign(x) * np.abs(x) ** .8 * w)[..., None] + up * ((h + o) * (1 - np.abs(x)) ** 1.25 - .003)[..., None]
    sheet('Comb', FC, 'head', n=(5, 19), rim=0, style=dict(kind='comb', orn='comb'), dens=1.2, inlay=lambda A, z, s, t: .0036 - np.abs(2 * s - 1) * np.hypot(hgt(t), wd(t)))
    for i, (t, L, r) in enumerate(((.235, .046, .0130), (.355, .066, .0160), (.480, .088, .0190), (.610, .080, .0175), (.735, .056, .0145))):              # saw of hooked blades, forged into the ridge
        c, tg = pf(np.array(t)), tang(np.array(t)); up = np.cross([1., 0, 0], tg); up = up * np.sign(up @ (c - ctr)); spike(f'CombBlade_{i}', c + up * hgt(t) * .62, up + tg * .04, tg * .95 - up * .22, L * 1.08, r * 1.08, 'head', flat=.34, edge=0, seg=8, rings=7, collar=0, sink=.0150, fat=.10, foot=.48, power=1.0, seed=70 + i, style=dict(kind='blade'), dens=1.2)
    # ---------------------------------------------------------------- sun rondels on the pivots, one long ray sweeping back like a wing
    for sg in (1, -1):
        n = unit(H(np.array(sg * 76.0), np.array(1.742), 1.) - H(np.array(sg * 76.0), np.array(1.742), 0.)); c = H(np.array(sg * 76.0), np.array(1.742), .0132); q = star('PivotSun.L' if sg > 0 else 'PivotSunR.L', c, unit(n + [0, .05, 0]), [0, .90, .42], .0225, 'head', [(0, .068, 23), (58, .018, 17), (-58, .026, 17), (118, .013, 17), (-118, .013, 17), (180, .009, 16)], h=.009, r0=.007, band=.0050, seg=25, dens=1.4, curl=.0010)
