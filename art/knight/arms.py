"""Pauldrons, rerebraces, couters, vambraces (the gauntlets are in hands.py). Built for the left side."""
from forge import *

def setup(B):
    global Sh, El, Hd, du, df, UA, tip, lat, dors, UT, FT
    Sh, El, Hd = B.head('upperarm_l'), B.head('lowerarm_l'), B.head('hand_l'); du, df = unit(El - Sh), unit(Hd - El); UA = unit(np.array([.749, 0, .662])); tip = unit(du - df); lat = unit(np.cross(df, du)); lat = lat if lat[0] > 0 else -lat
    dors = np.array([.73, .05, .68]); dors = unit(dors - df * (dors @ df))
    UT = Tube(B.bvh('upperarm', 'lowerarm'), np.array([Sh + (El - Sh) * t for t in np.linspace(.12, 1.05, 9)]), UA, harmonics=2, prange=(.12, 1.05)); FT = Tube(B.bvh('lowerarm', 'hand'), np.array([El + (Hd - El) * t for t in np.linspace(0, 1.02, 9)]), dors, harmonics=2, prange=(0, 1.02))
sink = lambda d, w=.0115, h=.0016: -h * smooth(w + .0012, w - .0012, d)

def shoulder(k):
    """surface of a pauldron: an arch from the neck over the shoulder down the arm. +a = towards the back, b = 0 neck .. 1 arm"""
    ax = [(.100, -.024, 1.462), (.165, -.025, 1.464), (.224, -.025, 1.441), (.275, -.024, 1.385), (.330, -.022, 1.322)]
    return Arch(ax, [(0, 0, 1), (.12, 0, 1), (.42, 0, .9), (.70, 0, .7), (.75, 0, .66)], (curve((0, .080), (.3, .091 * k), (.52, .101 * k), (.75, .089 * k), (1, .073)), .08, curve((-.3, .160), (0, .152), (.3, .140), (.55, .119 * k), (.8, .093 * k), (1, .078)), curve((-.3, .138), (0, .131), (.3, .122), (.55, .112 * k), (.8, .090 * k), (1, .077)), 2.15), side=(0, 1, 0), ease=.07)

def rear(az0, step, zt, zb, turn=.12, far=70., zc=1.460, cusp=.10):
    """rear part of a pauldron: two more plates that run on from the main plate towards the spine, as high as its rear border, like the tiles of a lobster's tail. The last one (Scapular) lies on the mantle and is carried by the
    collar bone. The one between (RearLame) rests on it with its free end and stays under the border of the main plate with the other. turn = how much of the turn of the main plate it takes at that end. On the sword side hardly any: with
    the arm raised it would twist and show a narrow neck. On the shield side half of it: the arm goes forward and it has to follow, or one looks in behind it. cloth.pressed makes room for them in the mantle.
    far = azimuth where that plate ends, well inside the shoulder plate: the arms swing forward by more than a hand's breadth.
    az0 = azimuth of the free end, step = azimuth between the free end and the border of the first plate, zt, zb = upper and lower edge at the free end. a = 0 top .. 1 bottom, b = 0 free end .. 1 far under the next plate"""
    from cloth import MANTLE_R
    A_ = lambda X: np.degrees(np.arctan2(X[..., 1] + .024, X[..., 2] - 1.4635))                                              # the angle round the arm that the main plate is built with: its flutes run on
    def plate(name, az_, az1, dr, bone, top, bot, layer, inset, dive, end, low=1.404, **k):
        """dr = how far its field lies outside the mantle, layer = depth below that where the next plate covers it, dive = further down at the hidden end, end = height of its upper corner there: low enough to stay under the border of the next plate"""
        zz = lambda a, az: lerp(lerp(zt + top, end, smooth(az_ + 5, az1, az)), lerp(zb, low, smooth(az0, 50, az)) + bot, a); crown = lambda z: .0062 * (1 - ((z - zc) / .054) ** 2)
        def S(a, b, off=0):
            a, b = np.broadcast_arrays(np.asarray(a, float), np.asarray(b, float)); az = lerp(az_, az1, b); z = zz(a, az); r = MANTLE_R(z) + dr - layer * smooth(inset - 6, inset + 5, az) - dive * smooth(inset + 2, az1, az) + np.maximum(crown(z), -.006) + off; return np.stack([r * np.sin(rad(az)), -.036 + r * np.cos(rad(az)), z], -1)
        w = az1 - az_; Hh = zt - zb; rc = .030; x = lambda s: np.minimum(s, 1 - s) * Hh; mid = (zt - zc) / Hh
        free = lambda s: (rc * (1 - np.sqrt(1 - np.clip(1 - x(s) / rc, 0, .999) ** 2)) / .213 / rad(1) - cusp * 40 * (spike(s - mid, .16) - .10) * smooth(0, .5, x(s) / rc)) / w      # round corners, a point in the middle like the lames of the arm
        fl = lambda c: (A_(c.P) + 6.) / 8.65; fade = lambda c: smooth(.006, .020, np.minimum(c.da0, c.da1)) * smooth(.012, .034, c.db0) * smooth(az1, az1 - 8, lerp(az_, az1, c.B))
        m = sheet(name, S, (0, 1), (free, 1.0), bone, shape=lambda c: .0022 * tent(c.P[..., 2] - zc, .020, .10) * smooth(.05, .0, c.db0) * smooth(0, .006, c.db0), fine=lambda c: .0030 * crest(fl(c)) * fade(c) + sink(np.minimum(c.db0, np.minimum(c.da0, c.da1)), .0082, .0010), rim=('in:.0030', 'in:.0030', 'in:.0032', None), lines=(.0082,), res=.0015, props=dict(trim=.0080, orn='scroll', round=True, **k))
        chart(m, lambda X: np.stack([X[..., 2], .212 * np.arctan2(X[..., 0], X[..., 1] + .036)], -1)); return m
    body = lambda w: {'pauldron_l': w, 'clavicle_l': .58 * (1 - w), 'spine_03': .42 * (1 - w)}; azP = lambda P: np.degrees(np.arctan2(P[:, 0], P[:, 1] + .036)); a1 = az0 + step
    sc = plate('Scapular.L', az0, a1 + 15, .0072, lambda P: body(np.full(len(P), .09)), 0, 0, .0050, a1, .0120, 1.500); rivets(sc, 'b', .0050, .034, .0028, mat='brass', lo=.14, hi=.86)
    la = plate('RearLame.L', a1, far, .0118, lambda P: body(lerp(.09, turn, smooth(a1 + 1, 58, azP(P)))), .0015, -.0015, .0092, 37., .0110, 1.516, 1.388); rivets(la, 'b', .0050, .034, .0028, mat='brass', lo=.14, hi=.86); return sc

TURN = (.24, .70)                                                             # along the upper arm: above the first number everything turns with the pauldron, below the second with the arm
def turn(P, own=None, k=.85):
    """how the turn between pauldron and arm is spread. It fades out along the arm, and lames, tube and mail (under.py) follow the same course: with one share per lame, the turn about the shoulder joint
    pushed the tube 15 mm through the two lower lames in every wide swing. own = the share a lame would have as one stiff piece; a little of it stays, so that the lames still slide over each other"""
    b = (np.asarray(P) - Sh) @ du / np.linalg.norm(El - Sh); w = 1 - np.clip((b - TURN[0]) / (TURN[1] - TURN[0]), 0, 1); w = w if own is None else k * w + (1 - k) * own; return {'pauldron_l': w, 'upperarm_l': 1 - w}

def pauldron(big=1.0, haute=.085, wing=1.0, cusp=1.0, back=()):
    P = shoulder(big); x = lambda s: 2 * s - 1; X = lambda s: x(s) + .06; K0 = -6.                      # K0: the keel that runs from the neck down the arm
    # main plate. its inner border sweeps to the chest in front, behind it stays off the back: there the scapular plate takes over. Both lower corners are round
    inner = lambda s: .19 - .02 * np.cos(x(s) * math.pi / 2) - .060 * wing * smooth(.12, .62, x(s)) + .120 * (1 - np.sqrt(1 - (.955 * np.clip((x(s) - .78) / .22, 0, 1)) ** 2)) - .20 * smooth(.35, 1, -x(s)); outer = lambda s: .60 + .060 * spike(X(s), .15) - .055 * np.abs(x(s)) ** 2 + .020 * spike(np.abs(X(s)) - .46, .09)
    keel = lambda A: .0062 * tent(A - K0, 7, .08); out = lambda a: smooth(2, -62, a); line = lambda a: .300 - .062 * smooth(15, 84, a) + .085 * out(a); seat = lambda c: np.exp(-(np.maximum(np.abs(c.B - line(c.A) - .020) - .028, 0) / .014) ** 2) * smooth(100, 86, c.A) * smooth(-92, -80, c.A)
    lb = float(np.linalg.norm(P(85., .25) - P(85., .15))) / .1; D = unit(P(96., .24, .01) - P(96., .24, 0))                     # behind, the border flares: the scapular plate runs in under it with a gap
    def PF(a, b, off=0): a, b = np.broadcast_arrays(np.asarray(a, float), np.asarray(b, float)); f = .0152 * smooth(60, 80, a) * smooth(.050, .005, np.minimum((b - inner(np.clip((a + 101) / 215., 0, 1))) * lb, (114 - a) * .0018)) * smooth(.54, .36, b); return P(a, b, off) + f[..., None] * D
    def rel(c): return keel(c.A) * smooth(.01, .03, c.db1)
    def fine(c):
        fan = (c.A - K0) / (11.5 + 7 * smooth(.45, .0, c.B)); return .0042 * crest(fan) * smooth(.012, .045, c.db1) * smooth(.012, .045, c.db0) * smooth(12, 24, np.abs(c.A - K0)) * smooth(.012, .035, c.da0) * smooth(.012, .035, c.da1) * (1 - .92 * seat(c)) + sink(np.minimum(np.minimum(c.db0, c.db1), np.minimum(c.da0, c.da1)))
    m = sheet('Pauldron.L', PF, (-101, 114), (inner, outer), 'pauldron_l', shape=rel, fine=fine, detail=lambda c: dict(ed=smooth(2.0, 1.1, np.abs(c.A - K0)) * smooth(.008, .020, np.minimum(c.db0, c.db1))), rim=('roll:.0036', 'roll:.0038', 'roll:.0038', 'roll:.0034'), lines=(.0115,), res=.0015, imp=1.2, dens=1.15, props=dict(trim=.0112, orn='scroll', etch=.3, round=True)); rivets(m, 'b', .0070, .034, .0032, mat='brass')
    rear(*back)
    bn = [(lambda P, w=w: turn(P, w)) for w in (.08, .30, .60, 1.)]
    top = lambda s: .60 - .05 * np.abs(x(s)) ** 2
    L = lames('Spaudler.L', P, lambda i: (-104 - 1.5 * i, 110 + 1.5 * i), (lambda s: 1.02 + .055 * spike(X(s), .15) - .05 * np.abs(x(s)) ** 2, lambda s: top(s) - .06), 4, 'pauldron_l', bones=bn, off=-.0106, up=False, lift=.0007, tilt=.0050, dive=lambda i: (.0100, .0078, .0055, 0)[i], shape=lambda c: .0050 * tent(c.A - K0, 7, .08), fine=lambda c: .0012 * smooth(.0030, .0020, np.abs(c.db0 - .0075)), rim_i=lambda i: ('cut', 'cut', 'roll:.0032' if i == 0 else 'cut:.0028', None), dens=1.05)
    for q in L:
        for sd in 'aA': rivets(q, sd, .013, 1, .0034, count=1, mat='brass')
    if haute: haute_piece(PF, haute, line, keel, out, K0)
    return m

def haute_piece(P, h0, line, keel, out, K0):
    """guard for the neck: a flange that lies riveted on the pauldron, bends up in a 11 mm radius and rises to a rolled rim. Both ends die into the plate.
    Its front is led outwards over the shoulder, leans away and is lower: with the shield arm raised it would stand in the visor otherwise (motion.py)"""
    a0, a1, F, R = -72., 86., .0135, .011; cs = lambda a: np.clip(np.cos(rad(np.clip((a - K0) * 1.14, -90, 90))), 0, 1)
    # a collar of even height that rounds down to the chest within 45 mm and runs out over the back of the shoulder in one long slope
    hf = lambda a: h0 * (1 - .16 * out(a)) * (.88 + .12 * cs(a)) * (1 + .020 * spike(a - K0, 7)) * np.sin(np.clip((a1 - 3 - a) / 70, 0, 1) * math.pi / 2) ** 1.05 * np.sqrt(np.clip(1 - (1 - np.clip((a - a0 - 1) / 30, 0, 1)) ** 2, 0, 1))
    e = .012; Lb = lambda a: np.linalg.norm(P(a, line(a) + e) - P(a, line(a) - e), axis=-1) / (2 * e)                                                  # metres per unit of b
    def H(a, b, off=0):
        a, b = np.broadcast_arrays(np.asarray(a, float), np.asarray(b, float)); off = np.asarray(off) + 0 * a; l = line(a); up = .0026 + keel(a) - .0130 * smooth(a1 - 8, a1 - .5, a) ** 1.5 - .0125 * smooth(a0 + 8, a0 + .5, a); round_ = lambda x: .04 + .96 * np.sqrt(np.clip(1 - np.clip(x, 0, 1) ** 2, 0, 1)); ends = round_((a - 46) / (a1 - 6 - 46)) * round_((a0 + 24 - a) / 19); wd = F * ends; r = R * (.16 + .84 * ends); t = unit(P(a, l - e, up) - P(a, l + e, up)); n = unit(P(a, l, up + .01) - P(a, l, up)); n = unit(n - t * np.sum(n * t, -1, keepdims=True)); h = hf(a)
        w = smooth(8, 58, a)[..., None]; d = unit(np.stack([.66 + .26 * out(a), .16 * np.sin(rad(a)), 1 + 0 * a], -1)) * (1 - w) + unit(n - t * .42) * w; d = unit(d); full = np.arccos(np.clip(np.sum(t * d, -1), -1, 1)); th = full * smooth(-.001, .016, h); sF = np.sin(full); mixd = lambda ph: (t * np.sin(full - ph)[..., None] + d * np.sin(ph)[..., None]) / sF[..., None]
        s = np.clip(b, 0, 1.2) * (wd + r * th + h); ph = np.clip((s - wd) / r, 0, th); flat = P(a, l + np.maximum(wd - s, 0) / Lb(a), up + off)
        arc = (t * (np.cos(full - ph) - np.cos(full))[..., None] + d * (1 - np.cos(ph))[..., None]) * (r / sF)[..., None]; dr = mixd(ph); nn = unit(n * np.sum(dr * t, -1)[..., None] - t * np.sum(dr * n, -1)[..., None]); q = np.maximum(s - wd - r * th, 0); u = q / np.maximum(h, 1e-4)
        X = P(a, l, up) + arc + dr * q[..., None] + nn * (off + (.0085 * np.sin(np.clip(u, 0, 1) * math.pi) - .026 * np.clip(u, 0, 1.2) ** 2.2) * h / .09 * -1 * (1 - .3 * w[..., 0]))[..., None]; k = (s < wd)[..., None]; return np.where(k, flat, X)
    q = sheet('Haute.L', H, (a0, a1), (0, 1), 'pauldron_l', fine=lambda c: .0034 * crest((c.A - K0) / 12.) * smooth(.034, .050, c.v) * smooth(.008, .022, c.db1) * smooth(8, 20, c.A - a0) * smooth(a1 - 22, a1 - 40, c.A), rim=('cut:.0022', 'cut:.0022', 'cut:.0022', 'roll:.0036'), imp=1.5, dens=1.15, res=.0020, props=dict(open=.5))
    n = q.P.shape[1]; q.cols = [int(round(f * (n - 1))) for f in np.r_[np.linspace(.02, .89, 21), .915, .936, .953, .967, .980, .991]]; rivets(q, 'b', .0066, 1, .0030, count=6, mat='brass', lo=.10, hi=.88)
    return q

def besagew():
    """disc that hangs in front of the right armpit"""
    c0 = np.array([.148, -.158, 1.352]); n = unit([.34, -1, .10]); R = .047
    F = Fan(c0, [0, 0, 1], n, lambda a, r: .0085 * np.cos(np.clip(r / R, 0, 1) * math.pi / 2) ** .8 + .006 * np.exp(-(r / .009) ** 2)); sheet('Besagew.L', F, (0, 360), (.0015, lambda s: R + .0030 * np.abs(np.cos(rad(s * 360 * 4)))), 'clavicle_l', closed=True, fine=lambda c: .0026 * crest(c.A / 22.5) * smooth(.012, .018, c.B) * smooth(.003, .010, c.db1), rim=(None, None, None, 'roll:.0026'), imp=1.2, dens=1.2, res=.0018); disc(PARTS[-1])
    rivet(c0 + n * .0145, n, 'clavicle_l', .0052, .8, 'brass'); strap('BesagewStrap.L', [c0 + n * .003 + np.array([0, 0, .034]), c0 + np.array([.004, .010, .070]), c0 + np.array([.010, .030, .110])], [n, n, n], .014, .0028, 'clavicle_l')

DR, DW = .0520, .0500                                                         # elbow drum: radius, half width
def couter():
    # like the knee: the outer lames belong to the two cannons and reach under the cop, below them a drum round the joint's axis turns with the cop. Bending the arm uncovers more of the drum, never the sleeve
    hx = lat; u = unit(-du + hx * (du @ hx)); f = np.cross(hx, u); f = f if f @ tip > 0 else -f; v = unit(df - hx * (df @ hx)); fc = unit(tip - v * (tip @ v) - hx * (tip @ hx)); x = lambda s: 2 * s - 1; la = lambda c: (c.P - El) @ hx; Lu, Lf = np.linalg.norm(El - Sh), np.linalg.norm(Hd - El)
    oval = lambda a, r, hw, n=2.5: (np.abs(np.cos(rad(a)) / r) ** n + np.abs(np.sin(rad(a)) / hw) ** n) ** (-1 / n)
    sheet('CouterDrum.L', Drum(El, f, u, hx, DR, (DW, DW), 2.5), (-84, 84), (-88, 88), 'couter_l', shape=lambda c: .0036 * tent(la(c), .011, .08), fine=lambda c: .0019 * (lambda q: (q % 1) * smooth(1.0, .93, q % 1))(np.abs(c.B) / 17.5), rim=('cut', 'cut', None, None), imp=.7, dens=.9)
    def lame(d, fr, T, L, up, add):                                                # h = distance from the joint along the bone d
        def S(a, h, off=0):
            a, h = np.broadcast_arrays(np.asarray(a, float), np.asarray(h, float)); C = El + d * h[..., None]; D_ = fr * np.cos(rad(a))[..., None] + hx * np.sin(rad(a))[..., None]; w = smooth(.052, .018, h); th = np.linspace(-180, 180, 73); hh = np.linspace(0, .10, 21); Rt = np.zeros((21, 73))
            for i, q in enumerate(hh): X = T(th, (1 - q / L) if up else q / L, .0085 + (0 if up else .005 * bump(q / L, .28, .18))) - (El + d * q); X = X - d * (X @ d)[:, None]; an = np.degrees(np.arctan2(X @ hx, X @ fr)); o = np.argsort(an); Rt[i] = np.interp(th, an[o], np.linalg.norm(X, axis=1)[o], period=360)
            fi, fj = np.clip(h / .005, 0, 19.999), np.clip((a + 180) / 5, 0, 71.999); i0, j0 = fi.astype(int), fj.astype(int); p, q = fi - i0, fj - j0; R = (Rt[i0, j0] * (1 - q) + Rt[i0, j0 + 1] * q) * (1 - p) + (Rt[i0 + 1, j0] * (1 - q) + Rt[i0 + 1, j0 + 1] * q) * p
            return C + D_ * (lerp(np.maximum(R + add, 0), oval(a, DR + .0040, DW + .0040), w) + off)[..., None]
        return S
    rel_ = lambda c: .0040 * tent(la(c), .011, .08); lip = lambda c: .0010 * smooth(.0030, .0020, np.abs(c.db1 - .0070))
    sheet('CouterU.L', lame(-du, f, UT, Lu, True, .0034), (-98, 98), (lambda s: .076 + .014 * spike(x(s), .20) - .016 * np.abs(x(s)) ** 2, lambda s: .0080 * (1 - np.abs(x(s)) ** 4)), 'upperarm_l', shape=rel_, fine=lambda c: .0010 * smooth(.0030, .0020, np.abs(c.db0 - .0070)), rim=('cut', 'cut', 'cut:.0022', 'cut'), imp=.95)
    sheet('CouterD.L', lame(df, fc, FT, Lf, False, .0050), (-98, 98), (lambda s: .0080 * (1 - np.abs(x(s)) ** 4), lambda s: .073 + .014 * spike(x(s), .20) - .014 * np.abs(x(s)) ** 2), 'lowerarm_l', shape=rel_, fine=lip, rim=('cut', 'cut', 'cut', 'cut:.0022'), imp=.95)
    # the cop
    ax = [El - du * .070, El - du * .035, El + tip * .004, El + df * .035, El + df * .070]
    C = Arch(ax, tip, (curve((0, .054), (.3, .057), (.5, .060), (.7, .056), (1, .051)), .05, curve((0, .055), (.5, .058), (1, .053)), curve((0, .055), (.5, .058), (1, .053)), 2.05), side=lat)
    def rel(c): r = np.hypot(c.A / 34., (c.B - .5) / .27); e = np.minimum(c.db0, c.db1); return .0170 * np.exp(-r / .42) + .0050 * tent(c.A, 9, .08) * smooth(.004, .02, e) - .0050 * smooth(.020, 0, e) ** 1.4
    fine = lambda c: .0030 * crest(c.A / 13.) * smooth(18, 28, np.abs(c.A)) * smooth(84, 66, np.abs(c.A)) * smooth(.012, .026, np.minimum(c.db0, c.db1)) + sink(np.minimum(c.db0, c.db1), .0090, .0013)
    m = sheet('Couter.L', C, (-112, 112), (lambda s: .15 - .070 * spike(x(s), .16) + .11 * np.abs(x(s)) ** 2, lambda s: .85 + .070 * spike(x(s), .16) - .11 * np.abs(x(s)) ** 2), 'couter_l', off=.004, shape=rel, fine=fine, rim=('cut', 'cut', 'roll:.0026', 'roll:.0026'), lines=(.0090,), imp=1.2, dens=1.1, props=dict(trim=.0088, orn='braid'))
    for sd in 'bB': rivets(m, sd, .006, .03, .0026, mat='brass')

def wing(shield):
    """fluted wing on the outer side of the elbow, closing the bend. The shield is strapped to the left forearm and lies only 2 to 6 cm over the elbow there (the least of all clips), so the left wing lies flat on the cop, fans out towards
    the upper arm and the bend only, and is cut back to a small collar under the planks. The full fan came through the painted front in every guard"""
    n = lat; full = lambda a: .078 + .012 * np.cos(rad(a * 2.0)) - .019 * spike(a, 13) + .0045 * np.abs(np.cos(rad(a * 4.5))); fine = lambda c: .0046 * crest(c.A / 20.) * smooth(.004, .03, c.v) * smooth(.003, .014, c.db1)
    if shield:
        c0 = El + lat * .0628 - tip * .004; R = lambda a: lerp(full(a), .0335 + .0015 * np.abs(np.cos(rad(a * 4.5))), smooth(20, 56, a))
        dish = lambda a, r: .0012 * np.exp(-(r / .012) ** 2) - .0062 * (r / .072) ** 1.5 - .0060 * (r / .072) ** 2 * smooth(-82, -120, a) - .0026 * np.minimum(r / .034, 1.2) ** 4 * smooth(34, 66, a)
    else: c0 = El + lat * .0660 - tip * .004; R = full; dish = lambda a, r: .0040 * np.exp(-(r / .016) ** 2) - .0085 * (r / .08) ** 2 * smooth(100, 30, np.abs(a))
    sheet('CouterWing.L', Fan(c0, -tip, n, dish), (-128, 128), (.010, lambda s: R(lerp(-128, 128, s))), 'couter_l', fine=fine, rim=('cut', 'cut', None, 'roll:.0026' if shield else 'roll:.0030'), imp=1.0, dens=1.1); rivet(c0 + n * (.0010 if shield else .0030), n, 'couter_l', .0078 if shield else .0105, .32 if shield else .42, 'brass')

def cannons():
    sheet('Rerebrace.L', UT, (-180, 180), (.42, .90), turn, closed=True, off=lambda a, b, s, t: .0085 - .0040 * smooth(.84, .72, b), shape=lambda c: .0042 * tent(c.A, 9, .08), rim=(None, None, 'roll:.0024', 'cut'), imp=.8, res=.003, props=dict(grime=.55, rust=.5))
    sheet('Vambrace.L', FT, (-180, 180), (.11, .84), 'lowerarm_l', closed=True, off=lambda a, b, s, t: .0085 + .005 * bump(b, .28, .18), shape=lambda c: .0055 * tent(c.A, 9, .08), fine=lambda c: .0030 * crest(c.A / 15.) * smooth(12, 24, np.abs(c.A)) * smooth(100, 80, np.abs(c.A)) * smooth(.01, .05, c.db0) * smooth(.66, .54, c.B) + sink(c.db0, .009), rim=(None, None, 'roll:.0026', 'cut'), imp=.9)
    for i, b in enumerate((.215, .44)): P, N = on(FT, [(150, b), (180, b), (212, b)], .0145); strap(f'VambStrap{i}.L', P, N, .014, .0028, 'lowerarm_l'); P, N = on(FT, [(172, b), (178, b)], .0168, 3); buckle(f'VambBuckle{i}.L', P[1], P[2] - P[0], N[1], .014, 'lowerarm_l', size=.85)

def build(B):
    setup(B); mixed = lambda **w: (lambda P: {k: np.full(len(P), v) for k, v in w.items()})
    with side('LR'): couter(); cannons()
    with side('L'): wing(True)
    with side('R'): wing(False)
    with side('L'): pauldron(1.06, .056, 1.10, back=(18.5, 13.5, 1.508, 1.392, .92, 84.))
    with side('R'): pauldron(1.0, .042, .92, .8, back=(24., 10.5, 1.504, 1.396, .22, 72.)); besagew()
