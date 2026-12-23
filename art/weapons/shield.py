"""The knight's shield: a battered late heater. Oak core, painted dark iron facing, a rayed sun boss over a broken tower.
Socket shield_l: +Y up, +Z face normal, origin on the back of the forearm. Forearm axis: y = 0, z = -.06, elbow at x = +.149, wrist x = -.122, fist x = -.21.
blender -b --factory-startup -P art/weapons/shield.py"""
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from forge import *

RC, ZF, TK = .66, .0420, .0130                                                    # bend radius, front face at the centre, thickness of oak + iron
TOP, BOT = .300, -.520
WID = curve((BOT, .0), (-.505, .0225), (-.470, .0600), (-.400, .1180), (-.300, .1790), (-.180, .2300), (-.050, .2690), (.080, .2910), (.180, .2985), (.260, .2990), (TOP, .3000))
DENTS = [(-.135, .165, .050, .0060), (.120, -.110, .040, .0050), (.205, .080, .035, .0045), (-.060, -.300, .030, .0035), (-.225, .040, .026, .0030)]     # s, y, radius, depth
BITE = (.158, .024, .040)                                                       # y, half width, depth of the axe cut in the right edge
SUN = (0.0, .050)

def S(s, y, off=0.0, dent=True):
    """s = metres along the bend, y up, off = height over the front face"""
    s, y = np.asarray(s, float), np.asarray(y, float); a = s / RC; k = -.050 * (y - .02) ** 2; z = RC * np.cos(a) - RC + ZF + k; h = off + 0 * s
    if dent:
        for ds, dy, r, d in DENTS: h = h - d * np.exp(-(((s - ds) ** 2 + (y - dy) ** 2) / r**2) ** 1.4)
    return np.stack([RC * np.sin(a) + np.sin(a) * h, y + 0 * s, z + np.cos(a) * h], -1)
def nrm(s): a = np.asarray(s, float) / RC; return np.stack([np.sin(a), 0 * a, np.cos(a)], -1)
def top(u): return .016 * np.abs(u) ** 1.0 * 0 + .0150 * np.cos(np.clip(np.abs(u), 0, 1) * TAU) * 1.0 - .0150 + .0140 * np.abs(u) ** 6              # engrailed top edge with a small peak in the middle
def bite(y): return BITE[2] * np.clip(1 - np.abs(np.asarray(y, float) - BITE[0]) / BITE[1], 0, 1) ** .8

def sheet(nu, ys, off, cut=True, **k):
    """grid over the whole face. columns follow the outline"""
    u = np.linspace(-1, 1, nu); ys = np.array(ys, float); w = WID(ys); s = u[None] * w[:, None]; y = np.repeat(ys[:, None], nu, 1) + top(u)[None] * smooth(.05, TOP, ys)[:, None]
    if cut: s = np.where(u > 0, s - (u[None] ** 3) * bite(ys)[:, None], s)
    return s, y
def outline(n=64):
    """CCW polygon in (s, y), corners exact. returns points and the index range of the bite"""
    ys = np.concatenate([np.linspace(BOT + .004, -.30, 9), np.linspace(-.24, .10, 7), [.134]]); b = [(WID(y), y) for y in ys]; b += [(WID(.150) - .034, .150), (WID(.158) - .040, .158), (WID(.166) - .031, .166)]
    yr = np.array([.182, .22, .262, TOP + top(1.0)]); r = b + [(WID(min(y, TOP)), y) for y in yr]; tp = [(u * .300, TOP + top(u)) for u in np.linspace(1, -1, 17)[1:-1]]
    yl = np.concatenate([[TOP + top(-1.0), .262, .22, .18], np.linspace(.10, -.24, 7), np.linspace(-.30, BOT + .004, 9)]); l = [(-WID(min(y, TOP)), y) for y in yl]
    P = np.array(r + tp + l); return np.concatenate([[[0, BOT - .004]], P]), (len(ys) + 1, len(ys) + 4)

def build():
    P = Prop('Shield', (2048, 2048)); P.sheets = {'main': (2048, 2048)}; rows = [BOT + .010, -.490, -.455, -.41, -.36, -.30, -.24, -.18, -.12, -.06, 0, .06, .10, .134, .150, .158, .166, .182, .22, .26, TOP]
    s, y = sheet(17, rows, 0); X = S(s, y); P.add(grid(X, uv=np.stack([s, y], -1), name='face', mat='paint', sharp=50, orient='keep'))
    s2, y2 = sheet(11, rows, 0); Xb = S(s2, y2, -TK, dent=False)[:, ::-1]; P.add(grid(Xb, uv=np.stack([-s2[:, ::-1] + .7, y2[:, ::-1]], -1), name='back', mat='wood', sharp=50, orient='keep'))
    O, (b0, b1) = outline(); prof = [(-.0235, .0002), (-.0225, .0030), (-.0190, .0040), (-.0060, .0046), (.0022, .0030), (.0045, -.0030), (.0040, -.0110), (.0010, -.0160), (-.0060, -.0178), (-.0160, -.0170), (-.0175, -.0128)]
    order = list(range(b1 - 1, len(O))) + list(range(0, b0 + 1)); R = []                                                                      # open ring, broken at the bite
    for o_, n_ in prof: Q = inset(O, -o_)[order]; R.append(S(Q[:, 0], Q[:, 1], n_, dent=False))
    R = np.stack(R, 1); R[0] += nrm(O[order[0], 0]) * .006 + [0, .002, 0]; R[-1] += nrm(O[order[-1], 0]) * -.004; rim = grid(R, name='rim', mat='dark', sharp=40, orient='auto'); rim.isl = np.arange(len(rim.F)) // (len(prof) - 1) * 6 // (len(R) - 1); P.add(rim)      # six strips in the atlas
    # splintered oak inside the bite
    bi = list(range(b0 - 1, b1 + 1)); W = np.stack([S(O[bi, 0], O[bi, 1], h, dent=False) for h in (.001, -.005, -TK - .001)], 1); W[1:-1, 1, 0] += .004; P.add(grid(W, name='splinter', mat='wood', sharp=30, orient='keep'))
    # rivets on the rim
    L = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(inset(O, .0125)[order], axis=0), axis=1))]); Q = inset(O, .0125)[order]
    for d in np.linspace(.022, L[-1] - .022, 38):
        q = [np.interp(d, L, Q[:, i]) for i in (0, 1)]; P.add(rivet(.0050, .62, 6, 2, name='rivet', mat='dark', share='rivet').xf(place(S(q[0], q[1], .0040, dent=False), nrm(q[0]))))
    # boss: collar, fluted dome, finial
    c = S(*SUN, 0, dent=False); fl = lambda th, y_, r: 1 - .062 * (np.cos(th * 16) < 0) * smooth(.0110, .0250, y_) * smooth(.0470, .0390, y_)
    b = lathe([(-.0060, .0900), (.0030, .0900), (.0052, .0880), (.0052, .0700), (.0075, .0665), (.0105, .0655), (.0105, .0600), (.0165, .0582), (.0245, .0538), (.0330, .0460), (.0400, .0355), (.0440, .0262), (.0465, .0200)], 48, mod=fl, name='boss', mat='dark', sharp=26, caps='')
    f_ = lathe([(.0455, .0190), (.0465, .0200), (.0500, .0200), (.0520, .0160), (.0600, .0120), (.0720, .0040), (.0745, 0)], 20, name='boss', mat='dark', sharp=26, caps=''); up_ = place(c, [0, 0, 1]) @ np.array([[1, 0, 0, 0], [0, 0, -1, 0], [0, 1, 0, 0], [0, 0, 0, 1.]])
    P.add(b.xf(up_)); P.add(f_.xf(up_))
    for i in range(8): a = (i + .5) * TAU / 8; q = (SUN[0] + .0790 * math.cos(a), SUN[1] + .0790 * math.sin(a)); P.add(rivet(.0046, .65, 6, 2, name='rivet', mat='brass', share='rivet2').xf(place(S(q[0], q[1], .0058, dent=False), nrm(q[0]))))
    # rays: raised iron, straight and flaming in turn
    for i in range(16):
        a = (i + .5) * TAU / 16 + TAU / 4 * 0; d = np.array([math.cos(a), math.sin(a)]); q = np.array([-d[1], d[0]]); st = i % 2 == 0; t = np.linspace(0, 1, 2 if st else 6); L_ = .098 if st else .080; wd = (1 - t) * (.0150 if st else .0120) + .0002; wob = 0 * t if st else .0065 * np.sin(t * TAU * 1.1) * (1 - t * .5)
        C2 = np.array(SUN) + d * (.0860 + L_ * t)[:, None] + q * wob[:, None]; rows_ = []
        for e, h in ((-1, -.002), (-.92, .0020), (0, .0050), (.92, .0020), (1, -.002)): U = C2 + q * (wd * e)[:, None]; rows_.append(S(U[:, 0], U[:, 1], h * np.where(t > .99, .5, 1), dent=True))
        P.add(grid(np.stack(rows_, 1), name='ray', mat='paint', sharp=20, orient='keep'))
        P.parts[-1].F = [f[::-1] for f in P.parts[-1].F]; P.parts[-1].UV = [v[::-1] for v in P.parts[-1].UV]
    back(P)
    for p in P.parts: p.density = {'back': .72, 'boss': 1.15, 'ray': 1.1, 'buckle': 1.7, 'prong': 1.5, 'keeper': 1.2, 'rivet': 1.3, 'splinter': 1.2, 'rim': .95, 'bar': .8, 'pad': .95, 'enarme': .95}.get(p.name, 1.0)
    return P

def back(P):
    zb = lambda s, y, h=0.0: S(s, y, -TK - h, dent=False)
    # arm pad
    u, v = np.meshgrid(np.linspace(-1, 1, 11), np.linspace(-1, 1, 7)); ed = np.minimum(1 - np.abs(u), 1 - np.abs(v)); h = .0135 * smooth(-.05, .42, ed) + .0005; q = zb(-(.030 + u * .135), v * .074, h); q = zb(.030 - u * .135, v * .074, h)
    P.add(grid(q, uv=np.stack([u * .135 + 2, v * .074], -1), name='pad', mat='leather', sharp=60, orient='keep'))
    # iron cross straps with roves
    for y in (.150, -.150):
        xs = np.linspace(-.93, .93, 13) * float(WID(np.array(y))); C = zb(xs, 0 * xs + y, .0016); n = -nrm(xs); s = strap(C, n, .030, .0036, name='bar', mat='iron', orient='auto'); P.add(s)
        for x in (-.8, -.42, .42, .8): xx = x * float(WID(np.array(y))); P.add(rivet(.0060, .5, 6, 2, name='rivet', mat='iron', share='rivet3').xf(place(zb(xx, y, .0032), -nrm(xx))))
    # enarmes: forearm strap with buckle, hand strap
    def enarme(path, width, name, mat='leather', sk=(1, 0, 0), t=.0042):
        p = spline(path, 3); T = unit(np.gradient(p, axis=0)); up = np.cross(np.broadcast_to(np.array(sk, float), p.shape), T); return strap(p, up, width, t, name=name, mat=mat, orient='auto')
    zi = float(zb(.055, 0)[2]); P.add(enarme([(.055, .118, zi - .0050), (.055, .092, zi - .0065), (.055, .080, zi - .022), (.055, .070, -.062), (.055, .044, -.108), (.055, .0, -.1245), (.055, -.044, -.108), (.055, -.070, -.062), (.055, -.080, zi - .022), (.055, -.092, zi - .0065), (.055, -.118, zi - .0050)], .036, 'enarme'))
    hx = lambda y: -.2103 - .168 * y; zh = float(zb(-.215, 0)[2]); P.add(enarme([(hx(.105) + .004, .118, zh - .0050), (hx(.09), .096, zh - .0065), (hx(.08), .080, zh - .020), (hx(.066), .064, -.070), (hx(.045), .044, -.096), (hx(0), 0, -.1005), (hx(-.045), -.044, -.096), (hx(-.066), -.064, -.070), (hx(-.08), -.080, zh - .020), (hx(-.09), -.096, zh - .0065), (hx(-.105) - .004, -.118, zh - .0050)], .028, 'enarme', sk=(.986, .168, 0)))
    for x, y in ((.055, .106), (.055, -.106), (hx(.107) + .003, .107), (hx(-.107) - .003, -.107)):
        P.add(rivet(.0066, .5, 8, 2, name='rivet', mat='brass', share='rivet4').xf(place(zb(x, y, .0072), -nrm(x))))
    # buckle on the forearm strap, on the outside of the arm where it shows
    o = spline([(-.0265, -.0150, 'c'), (.0265, -.0150, 'c'), (.0265, .0050), (.0180, .0165), (-.0180, .0165), (-.0265, .0050)], 2, closed=True); hole = [(-.0205, -.0095), (.0205, -.0095), (.0205, .0040), (.0145, .0110), (-.0145, .0110), (-.0205, .0040)]
    p0, p1 = A3(.055, .070, -.062), A3(.055, .044, -.108); T = unit(p1 - p0); n = unit(np.cross([1, 0, 0], T)); n = n if n[1] > 0 else -n; M = np.eye(4); M[:3, :3] = np.stack([np.cross(T, n), T, n], 1); M[:3, 3] = (p0 + p1) / 2 + n * .0042
    P.add(slab(o, [(0, .0012), (.0016, .0026)], holes=[hole], name='buckle', mat='brass', wall_cut=60).xf(M)); pr = strap(np.array([[0, -.0135, .0022], [0, -.006, .0040], [0, .006, .0044], [0, .0160, .0034]]), (0, 0, 1), .0046, .0030, name='prong', mat='brass'); P.add(pr.xf(M))
    k = np.array([[-.0205, 0, -.006], [-.0205, 0, .0024], [.0205, 0, .0024], [.0205, 0, -.006]]); P.add(strap(k + [0, .0260, 0], (0, 0, 1), .0085, .0018, name='keeper', mat='leather', frame=(None, np.tile([[0, 1., 0]], (4, 1)), unit(np.array([[-1, 0, .3], [-1, 0, 1], [1, 0, 1], [1, 0, .3]])))).xf(M))
    tail = np.array([[0, .012, .0046], [0, .024, .0038], [0, .044, .0030], [0, .060, .0062], [0, .070, .0105]]); P.add(strap(tail, (0, 0, 1), .0300, .0034, taper=[1, 1, 1, .92, .45], name='tail', mat='leather').xf(M))

# ------------------------------------------------------------------------------------------------------------- texture
CRIMSON, BONE, BLACK, PRIMER = (.112, .0145, .0145), (.400, .335, .235), (.012, .011, .012), (.270, .225, .165)
TOWER = [(-.068, -.392), (.068, -.392), (.062, -.373), (.050, -.364), (.047, -.250), (.036, -.241), (.030, -.224), (.019, -.229), (.012, -.206), (.003, -.211), (-.003, -.184), (-.011, -.178), (-.013, -.151), (-.018, -.124), (-.031, -.121), (-.032, -.137), (-.042, -.137), (-.043, -.120), (-.058, -.120), (-.059, -.158), (-.049, -.171), (-.050, -.364), (-.062, -.373)]
STONES = [[(.024, -.196), (.036, -.190), (.033, -.178), (.022, -.182)], [(.044, -.176), (.053, -.181), (.057, -.171), (.048, -.166)], [(.050, -.218), (.059, -.214), (.056, -.204), (.047, -.207)]]
DOOR = [(-.0145, -.372), (.0145, -.372), (.0145, -.335), (.0110, -.319), (.0, -.303), (-.0110, -.319), (-.0145, -.335)]
CUTS = [(-.205, .205, -.062, .066, .006, .0017), (.060, .226, .198, .084, -.006, .0019), (-.165, -.050, .058, -.188, .009, .0016), (.166, -.012, .100, -.104, .003, .0013), (-.196, -.112, -.112, -.160, .002, .0011), (.026, -.324, .104, -.262, -.003, .0013), (-.232, .114, -.164, .094, .001, .0010), (.084, .254, .132, .234, 0, .0010), (-.098, -.272, -.028, -.338, .003, .0012), (.128, -.176, .186, -.196, 0, .0009), (-.040, .228, .010, .196, .001, .0009)]      # s0, y0, s1, y1, bend, half width
def paint(c, sheet):
    import paint as T; F = T.F32; P = c.P; parts = c.prop.parts
    iron = c.sel('dark', 'iron', 'paint'); T.metal(c, iron, (.082, .086, .096), (.46, .465, .48), rough=.40, worn_rough=.26, wear=.0013, chips=.8, mottle=.48, pits=1.0, scr=1.0, dirt=1.0, rust=.45, seed=2, hammer=.016)
    # ---- the face
    m = c.sel('face'); q = c.uv[m]; s, y = q.T; n1, n2, n3 = T.fbm(P[m], 18, 5, .58, seed=3), T.fbm(P[m], 95, 5, .62, seed=4), T.fbm(P[m], 420, 3, seed=5); O = outline()[0]; edge = c.strokes(m, q, [np.concatenate([O, O[:1]])], cap=.08); rr = np.hypot(s - SUN[0], y - SUN[1]); an = np.arctan2(y - SUN[1], s - SUN[0]); hand = n2 * .0006
    aa = .0005; on = lambda d: T.sstep(aa, -aa, d + hand)
    seam = np.abs(y + .150 + .0 * s); step = T.sstep(-.0006, .0006, y + .150); c.h[m] += step * .0007
    tw = T.shape(c, m, q, TOWER); st = np.min([T.shape(c, m, q, k) for k in STONES], 0); dv = np.minimum(tw, st); door = T.shape(c, m, q, DOOR); slit = np.minimum(np.maximum(np.abs(s + .022) - .0022, np.abs(y + .262) - .0165), np.maximum(np.abs(s + .022) - .0085, np.abs(y + .262) - .0022)); slit = np.minimum(slit, np.maximum(np.abs(s - .024) - .0022, np.abs(y + .292) - .0110))
    yy = (y + .40 + .0016 * T.fbm(np.stack([s, y * .2, 0 * y], 1), 40, 2, seed=17) + .0022 * np.sin((y + .4) * 260)) / .0165; row = np.floor(yy); fr = yy % 1; mort = np.minimum(fr, 1 - fr) * .0165; jit = (np.sin(row * 12.9898) * 43758.5453) % 1; mv = (s + jit * .031) / (.022 + .008 * ((jit * 7.1) % 1)); col_ = np.floor(mv); mv = mv % 1; mort = np.minimum(mort, np.minimum(mv, 1 - mv) * .024); tone = (np.sin(row * 7.13 + col_ * 3.71) * 1000) % 1
    crack = c.strokes(m, q, [[(.012, -.206), (.018, -.232), (.009, -.250), (.020, -.272), (.014, -.296)], [(-.049, -.200), (-.036, -.214), (-.039, -.236)]], cap=.02); bone = on(dv); ring = on(np.abs(edge - .0395) - .0024) ; dots = np.min([np.hypot(s - SUN[0] - .196 * math.cos(a), y - SUN[1] - .196 * math.sin(a)) - .0042 for a in np.arange(16) * TAU / 16], 0); ink = np.maximum.reduce([on(np.abs(dv) - .0010 - .0006 * n2), on(door) * bone, on(slit) * bone, on(mort - .00055 - .0004 * n2) * bone * .70, on(crack - .0010) * bone]); bone = np.maximum.reduce([bone, ring, on(dots)])
    halo = T.sstep(.215, .085, rr)[:, None]; field = np.array(CRIMSON, F) * (1 + .38 * n1 + .16 * n2)[:, None]; field = field * (1 - .30 * halo) ; body = (dv < .001) * 1.0; col = T.mix(field, np.array(BONE, F) * ((1 + .22 * n1 + .16 * n2) * (1 + body * ((tone - .5) * .30 - .42 * T.sstep(-.012, .050, s) + .10 * T.sstep(-.02, -.05, s))))[:, None], bone); col = T.mix(col, BLACK, ink); fade = T.sstep(-.2, .7, n1 + .3 * (y - .0)); col = T.mix(col, T.lum(col)[:, None] * np.array([1.1, .95, .8], F), fade * .40); sun = T.sstep(-.25, .55, T.fbm(P[m], 6.5, 3, seed=16) + .9 * (y + .05)); col = T.mix(col, col * np.array([1.05, 1.35, 1.25], F) + .010, sun * .55); col = col * (1 - .34 * T.sstep(-.10, -.52, y + .05 * n1))[:, None]
    # what tore the paint off: edges, dents, cuts, age
    cut, lip, near = T.slash(q, CUTS, n2); dent = sum(np.exp(-((s - a) ** 2 + (y - b) ** 2) / (r_ * .75) ** 2) for a, b, r_, _ in DENTS); lose = .92 * n1 + .62 * n2 + .22 * n3 + .85 * np.exp(-np.maximum(edge - .022, 0) / .014) + .55 * dent + .80 * near * (1 + n3) + 1.2 * (cut > .02) + .55 * np.exp(-np.maximum(rr - .090, 0) / .010) + .16 * T.sstep(-.35, -.50, y) - .46
    keep = T.sstep(.040, -.040, lose); pw = .030 + .20 * T.sstep(-.15, .55, T.fbm(P[m], 33, 3, seed=15)); prim = T.sstep(pw + .045, pw - .045, lose); c.put(m, np.array(PRIMER, F) * (1 + .25 * n2)[:, None], .82, 0, k=prim); c.h[m] += prim * .00012 + keep * .00016 + bone * keep * .00008 - ink * keep * .00006; c.put(m, col, .58 + .12 * n2 - .10 * fade, 0, k=keep)
    craq = T.cells(q, 260, seed=9); cr = T.sstep(.05, .0, craq[1] - craq[0]) * T.sstep(.0, .5, n1 + .2) * keep; c.h[m] -= cr * .00010; c.col[m] *= (1 - .45 * cr)[:, None]
    emb = T.sstep(.0012, -.0025, dv); c.h[m] += emb * .0007; c.h[m] += -cut * .0011 + lip * .00035; c.put(m, (.52, .525, .54), .26, 1, k=np.clip(T.sstep(.0, .22, cut) * .92 + lip * .55, 0, 1)); c.put(m, (.05, .045, .042), .6, .8, k=T.sstep(.72, 1.0, cut) * .75)
    run = T.sstep(.05, .65, T.fbm(P[m], 1, 4, .55, seed=12, stretch=(130, 7, 130)) + .55 * np.exp(-np.maximum(edge - .02, 0) / .05) * 0 + .5 * T.sstep(.10, .0, np.abs(s)) * (y < SUN[1] - .08) * T.sstep(-.35, -.03, y)); c.put(m, (.030, .017, .010), .72, .1, k=run * .42); T_g = np.clip(T.grime(c, m, 1.2, seed=14) + .45 * np.exp(-np.maximum(edge - .021, 0) / .006), 0, 1); c.put(m, T.DIRT, .85, .1, k=T_g * .9)
    # ---- rays: bone paint over iron, ridges rubbed
    m = c.sel('ray'); n = T.fbm(P[m], 110, 4, seed=21); lose = n + .30 * T.fbm(P[m], 30, 3, seed=22) - .10 + 1.1 * np.exp(-(c.dcvx[m] / .0011) ** 2); keep = T.sstep(.10, -.02, lose); c.put(m, np.array([.50, .39, .225], F) * (1 + .3 * n)[:, None], .55, 0, .00018, k=keep); c.put(m, T.DIRT, .85, .1, k=T.grime(c, m, 1.3, seed=23))
    # ---- boss: old gilding left in the flutes
    m = c.sel('boss'); q3 = P[m]; rb = np.hypot(q3[:, 0], q3[:, 1] - SUN[1]); n = T.fbm(q3, 70, 5, .6, seed=25); gilt = T.sstep(-.02, .22, n + .35 * (1 - c.aon[m]) - .25 * T.edge_wear(c, m, .003, seed=26) + .05) * T.sstep(.0665, .0655, rb); c.put(m, np.array([.50, .30, .085], F) * (1 + .4 * n)[:, None], .36, 1, k=gilt * .9); c.put(m, T.DIRT, .82, .2, k=T.grime(c, m, 1.25, seed=27)); a = np.arctan2(q3[:, 1] - SUN[1], q3[:, 0]); bead = np.sqrt(np.maximum(1 - (((a / TAU * 72) % 1 - .5) * 2.4) ** 2 - ((rb - .0862) / .0026) ** 2, 0)); c.h[m] += bead * .0009
    r = c.sel('brass'); T.metal(c, r, (.36, .225, .080), (.86, .66, .32), rough=.38, worn_rough=.24, wear=.0010, chips=.3, mottle=.4, pits=.4, scr=.8, dirt=1.4, rust=0, seed=5)
    # ---- back: oak boards, grain along Y
    m = c.sel('back', 'splinter'); q = c.uv[m]; bk = c.sel('back')[m]; u = np.where(bk, .7 - q[:, 0], P[m][:, 0]); v = np.where(bk, q[:, 1], P[m][:, 1]); bw = .112; k_ = np.floor((u + .28) / bw); g_ = np.abs((u + .28) / bw % 1 - .5) * bw; gap = bw / 2 - g_; sh = np.stack([u + k_ * 3.1, v + k_ * 1.7, k_ * .37], 1).astype(F); wv = T.fbm(sh, 9, 3, seed=31); gr = T.fbm(np.stack([sh[:, 0] * 210 + wv * 2.3, sh[:, 1] * 4.2, sh[:, 2]], 1), 1, 5, .68, seed=32, stretch=(1, 1, 1)); fine = T.fbm(np.stack([sh[:, 0] * 1100, sh[:, 1] * 24, sh[:, 2]], 1), 1, 2, seed=33, stretch=(1, 1, 1)); big = T.fbm(sh, 14, 4, seed=34)
    pore = T.sstep(.30, .62, T.fbm(np.stack([sh[:, 0] * 1500, sh[:, 1] * 70, sh[:, 2]], 1), 1, 2, seed=39, stretch=(1, 1, 1)) + .25 * gr); stain = T.sstep(.05, .5, T.fbm(sh, 7, 4, .6, seed=40)); t = np.clip(.5 + .42 * gr + .38 * fine - .30 * pore, 0, 1); wc = T.lerp(np.array([.040, .0265, .0170], F), np.array([.200, .139, .090], F), t[:, None]) * (1 + .40 * big + .30 * np.sin(k_ * 7.3 + 1))[:, None]; wc = T.mix(wc, T.lum(wc)[:, None] * np.array([1.06, .99, .92], F), .30 + .25 * T.sstep(-.2, .5, big)); split = T.sstep(.86, .97, T.ridged(np.stack([sh[:, 0] * 60, sh[:, 1] * 4, sh[:, 2]], 1), 1, 2, seed=35, stretch=(1, 1, 1))); c.put(m, wc, .74 + .10 * gr, 0, gr * .00016 + fine * .00005 - split * .0006); c.col[m] *= ((1 - .6 * split) * (1 - .38 * stain))[:, None]; c.h[m] -= pore * .00012
    gg = T.sstep(.0021, .0011, gap + .0006 * wv) * bk; c.h[m] -= gg * .0022 + np.exp(-gap / .0026) * .0010 * bk; c.h[m] += ((u + .28) / bw % 1 - .5) * np.sin(k_ * 5.1 + .7) * .0011 * bk; c.put(m, np.array([.235, .170, .115], F) * (1 + .4 * gr)[:, None], .70, 0, k=np.exp(-((gap - .0042) / .0014) ** 2) * bk * T.sstep(-.3, .4, big + gr * .4) * .75); c.put(m, (.006, .0045, .0035), .9, 0, k=gg); c.put(m, T.DIRT, .85, 0, k=np.clip(T.grime(c, m, 1.35, seed=36) + .3 * T.sstep(.2, .7, big), 0, 1) * .85); m = c.sel('splinter'); c.put(m, np.array([.27, .185, .105], F) * (1 + .5 * T.fbm(P[m], 1, 3, seed=37, stretch=(900, 30, 900)))[:, None], .8, 0, T.fbm(P[m], 1, 3, seed=38, stretch=(700, 25, 700)) * .0006, k=np.full(m.sum(), .85, F))
    # ---- leather: quilted pad with brass tacks, stitched straps
    m = c.sel('leather'); T.leather(c, m, (.062, .033, .019), (.250, .158, .092), rough=.50, grain=.0014, seed=41)
    m = c.sel('enarme', 'tail', 'keeper'); e = np.abs(c.dcvx[m] - .0038); ph = (c.uv[m][:, 1] / .0060) % 1; stc = T.sstep(.0007, .0003, e) * T.sstep(.10, .20, ph) * T.sstep(.86, .76, ph); c.h[m] -= T.groove(e, .0009, .5) * .00035; c.put(m, (.21, .17, .115), .8, 0, .00045, k=stc)
    m = c.sel('pad'); q = c.uv[m] - [2, 0]; a, b = (q[:, 0] + q[:, 1]) / .034, (q[:, 0] - q[:, 1]) / .034; ea, eb = np.abs((a % 1) - .5), np.abs((b % 1) - .5); ln = np.maximum(ea, eb); inn = T.sstep(.0125, .0150, np.minimum(.135 - np.abs(q[:, 0]), .074 - np.abs(q[:, 1]))); pu = (1 - (2 * ea) ** 4) * (1 - (2 * eb) ** 4); c.h[m] += pu * .0022 * inn; c.col[m] *= (1 - .55 * T.sstep(.43, .5, ln) * inn)[:, None]
    ex, ey = .135 - np.abs(q[:, 0]), .074 - np.abs(q[:, 1]); near = np.minimum(ex, ey); al = np.where(ex < ey, q[:, 1], q[:, 0]); d = np.hypot(near - .0068, (np.abs((al / .0205) % 1 - .5)) * .0205); dm = np.sqrt(np.maximum(1 - (d / .0034) ** 2, 0)); k = T.sstep(.0036, .0031, d); c.h[m] += dm * .0014; c.put(m, np.array([.36, .225, .08], F) * (1 + .3 * T.fbm(P[m], 200, 2, seed=44))[:, None], .34, 1, k=k); c.put(m, T.DIRT, .85, 0, k=np.exp(-((d - .0038) / .0008) ** 2) * .8)
    return T.finish(c, 'shield', 'shield', round_=np.where(c.sel('back', 'pad'), .0004, .0012).astype(F), extras=dict(chrome=.35, detail=.15))

if __name__ == '__main__':
    new_scene(); P = build(); P.report(); o = make_object(P); empty('Shield_base', (0, 0, 0), o); bpy.ops.wm.save_as_mainfile(filepath=os.path.join(SCRATCH, 'shield.blend'))
