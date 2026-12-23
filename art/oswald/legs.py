"""Cuisses, spiked poleyns with sun rondels, greaves with a thorned shin, long clawed sabatons."""
from forge import *
from arms import star

class Limb:
    """tube round a bone axis with its own front / outer / back / inner radii. a = degrees, 0 = front, + = outwards, b = 0..1 along the bone. knots = (b, front, out, back, in)"""
    def __init__(self, A, B, K, nf=1.9, nb=2.1): self.A = np.asarray(A, float); d = np.asarray(B, float) - A; self.L = np.linalg.norm(d); self.d = d / self.L; f = np.array([0, -1., 0]); self.f = unit(f - self.d * (f @ self.d)); o = np.cross(self.d, self.f); self.o = o * np.sign(o[0]); z = [k[0] for k in K]; self.r = [curve(*zip(z, [k[i] for k in K])) for i in range(1, 5)]; self.nf, self.nb = nf, nb
    def __call__(self, a, b, off=0.0):
        a, b = np.broadcast_arrays(np.asarray(a, float), np.asarray(b, float)); t = rad(a); fr, ou, ba, in_ = [r(b) for r in self.r]; c, s = np.cos(t), np.sin(t); n = np.where(c > 0, self.nf, self.nb); r = (np.abs(c / np.where(c > 0, fr, ba)) ** n + np.abs(s / np.where(s > 0, ou, in_)) ** n) ** (-1 / n) + off
        return self.A + self.d * (b * self.L)[..., None] + (self.f * c[..., None] + self.o * s[..., None]) * r[..., None]

def calf(B):
    K, F_ = B.head('calf_l'), B.head('foot_l'); return Limb(K, F_, [(-.02, .070, .078, .094, .074), (.08, .070, .078, .102, .072), (.15, .072, .080, .108, .068), (.25, .074, .087, .115, .064), (.35, .071, .092, .116, .061), (.50, .064, .086, .105, .058), (.65, .056, .073, .086, .053), (.80, .055, .063, .074, .051), (.88, .061, .065, .076, .055), (.95, .076, .080, .090, .067), (1.02, .096, .096, .106, .079)])

def make(B, g):
    H, K, F_, BL = [B.head(b) for b in ('thigh_l', 'calf_l', 'foot_l', 'ball_l')]; dt, dc = unit(K - H), unit(F_ - K); side = np.array([1., 0, 0]); po = unit([.10, -1, .06]); dA = lambda a, q: (a - q + 180) % 360 - 180
    TH = Fast(B.limb('thigh_l', 'calf_l', ('thigh', 'calf', 'pelvis'), (0, -1, 0), ext=(-.18, .02)), .18, 1.02, 96, 48)
    CA = calf(B)
    # ---- cuisse with a long flame up the thigh
    ink = lambda a, b, s, t: union(flame(rad(a) * .10, (.845 + .012 - b) * .47 - .012, .200, .0085, .9), *[flame(rad(a - q) * .10, (.835 - b) * .47 - .016, .110, .0065, .8, .008 * np.sign(q), 1.7) for q in (-30, 34)])
    sheet('Cuisse.L', surf(TH, (lambda t: -74 + 30 * smooth(.30, .95, t), 126), (lambda s: .845 - .035 * np.sin(s * math.pi) + .034 * cusp(s, .37, .09, 1.0), .42), lambda a, b, s, t: .022 - .0085 * smooth(.55, 1, t) + .012 * smooth(.42, 0, t) ** 1.3), 'thigh_l', n=(21, 8), shape=lambda a, b, s, t: .013 * keel(a, 24, .04), band=.0135, band_edges='baA', rim=.0038, rim_edges='baA', inner='lining', ks=[(.37, .004)], style=dict(orn='flame'), dens=1.05, fine=lambda a, b, s, t: .0045 * keel(np.abs(a - 2) - 46, 15, .05) * smooth(.05, .3, t) + roof(ink(a, b, s, t), .0014, .005), inlay=ink)
    for i, (b0, b1, o) in enumerate(((.868, .797, .0075), (.922, .840, .0050))): sheet(f'KneeLame{i}.L', surf(TH, (lambda t: -60 + 8 * smooth(.7, 0, t), 92), (lambda s, b0=b0: b0 + .020 * cusp(s, .395, .12, 1.0), b1), o), 'thigh_l', n=(19, 4), shape=lambda a, b, s, t: .006 * keel(a, 24, .05) + .003 * smooth(.6, 0, t), rim=.0030, rim_edges='b', rim_seg=3, ks=[(.395, .003)])
    # ---- poleyn: cop, thorn, sun on the outside, tongue over the greave
    alo = lambda a: np.minimum(np.abs(a), 180 - np.abs(a)); cop = Box(K + [.002, -.018, .005], po, [0, 0, 1], side, (.106, .089, .083), 2.35); lo = lambda a: 100 - (55 - 3 * np.cos(rad(a))) * np.cos(rad(a)) ** 2 + 8 * cusp(alo(a), 0, 19, 1.05) - 19 * np.exp(-((a + 54) / 27) ** 2); RY = [(30 * k, .066 if k % 2 == 0 else .048) for k in range(12)]
    def ink(a, b, s, t): x = lambda q: rad(dA(a, q)) * .080 * np.sin(rad(b)); v = rad(b) * .092; return union(*[flame(x(q), v, min(.036 + L, float(rad(lo(np.array(float(dA(q, 0)))))) * .092 - .013), .0062 if k % 2 == 0 else .0052, .85, 0 if k % 2 == 0 else .0045, 2.2, .034) for k, (q, L) in enumerate(RY)])      # the thorn is the heart of a sun
    sheet('Poleyn.L', surf(cop, (-180, 180), (lambda s: lo(360 * s - 180), 1.0), lambda a, b, s, t: (.007 + .006 * np.cos(rad(a)) ** 2) * smooth(.42, 0, t) ** 1.3), 'poleyn_l', n=(29, 9), closed=True, shape=lambda a, b, s, t: .012 * keel(alo(a), 27, .04) * smooth(6, 30, b) + .006 * np.maximum(keel(alo(a) - 60, 26, .05), keel(alo(a) - 90, 20, .05) * .8) * smooth(14, 36, b), band=.0115, band_edges='b', rim=.0038, rim_edges='b', inner='iron', ks=[(.5, .003)], style=dict(orn='flame'), dens=1.2, fine=lambda a, b, s, t: .0036 * np.max([keel(dA(a, 15 + 30 * k), 10, .05) for k in range(12)], 0) * smooth(26, 44, b) + roof(ink(a, b, s, t), .0014, .004), inlay=ink)
    spike('KneeThorn.L', cop(np.array(0.), np.array(1.), .001), unit(po + [0, 0, .16]), [.02, .10, .58], g['knee'], .0225, 'poleyn_l', flat=.66, edge=.08, rings=8, collar=1.6, rivets=4, seed=401, up=po, dens=1.1)
    star('KneeSun.L', K + side * .0960 + [0, .010, 0], [1, .06, .04], [0, 1, .25], .046, 'poleyn_l', [(0, .060, 17), (60, .024, 13), (-60, .024, 13), (118, .022, 13), (-118, .022, 13), (180, .012, 13)])
    dt_ = lambda s: (2 * s - 1) * 88; ink = lambda a, b, s, t: union(*[flame(rad(a - q) * .085, (e - b) * CA.L - .013, l, .0056, .9) for q, e, l in ((0, .275, .075), (-46, .205, .045), (46, .205, .045))])
    sheet('GreaveLame.L', surf(CA, (-88, 88), (lambda s: .185 + .105 * cusp(s, .5, .12, 1.0) + .038 * np.maximum(cusp(s, .24, .09, 1.05), cusp(s, .76, .09, 1.05)), .075), lambda a, b, s, t: -.001 + .026 * smooth(.130, .245, b)), 'poleyn_l', n=(21, 6), shape=lambda a, b, s, t: .016 * keel(a, 24, .04) * smooth(.70, .22, t) + .004 * smooth(.6, 0, t), band=.0105, band_edges='baA', rim=.0034, rim_edges='baA', inner='iron', ks=[(.5, .003), (.24, 0), (.76, 0)], style=dict(orn='flame'), dens=1.05, fine=lambda a, b, s, t: .0040 * np.maximum(keel(a - 46, 15, .05), keel(a + 46, 15, .05)) + roof(ink(a, b, s, t), .0013, .004), inlay=ink)
    # ---- greave: keel down the shin, flutes, thorns
    PT = [(0, .034, 12), (90, .020, 14), (-90, .016, 14), (180, .018, 14)]; bot = lambda a: .920 + np.max([h * cusp(dA(a, q), 0, w, 1.05) for q, h, w in PT], 0) + .012 * np.cos(rad(2 * a)); top = lambda a: .185 - .030 * (1 - np.cos(rad(a))) * .5 - .030 * cusp(dA(a, 180), 0, 24)
    ink = lambda a, b, s, t: union(*[flame(dA(a, q) * .0174 * .068, (bot(q) - b) * CA.L - .015, l, w, .9, wv, 1.8) for q, l, w, wv in ((90, .150, .0062, 0), (-90, .150, .0062, 0), (180, .13, .0062, 0), (134, .09, .0052, .005), (-134, .09, .0052, -.005))], *[flame(dA(a, q) * .0174 * .085, (b - top(q)) * CA.L - .015, l, .0056, .9) for q, l in ((112, .085), (-112, .085), (152, .07), (-152, .07))])
    sheet('Greave.L', surf(CA, (50, 310), (lambda s: bot(50 + 260 * s), lambda s: top(50 + 260 * s)), 0.0), 'calf_l', n=(23, 11), band=.0125, band_edges='bB', rim=.0040, rim_edges='bB', ks=[(.5, 0), (.154, 0), (.846, 0)], style=dict(orn='flame'), dens=1.1, fine=lambda a, b, s, t: .0048 * np.maximum(keel(np.abs(a - 180) - 90, 17, .04), keel(np.abs(a - 180) - 46, 15, .04)) * smooth(.02, .12, t) * smooth(.98, .85, t) + roof(ink(a, b, s, t), .0014, .004), inlay=ink)
    # the front half is a plate of its own that laps over: gilded all the way round, a blade of a shin
    fa_ = lambda t: 58 + 8 * smooth(.62, 1, t) + 5 * smooth(.25, 0, t); ink = lambda a, b, s, t: union(*[flame(rad(a - q) * .072, (bot(q) - b) * CA.L - .017, l, w, .9, wv, 1.8) for q, l, w, wv in ((0, .085, .0070, 0), (27, .165, .0074, .003), (-27, .165, .0074, -.003))], *[flame(rad(a - q) * .080, (b - .245) * CA.L, l, .0056, .9) for q, l in ((35, .085), (-35, .085))])
    sheet('ShinPlate.L', surf(CA, (lambda t: -fa_(t), fa_), (lambda s: bot(2 * s * 64 - 64) - .004, .176), .0058), 'calf_l', n=(17, 13), shape=lambda a, b, s, t: .019 * keel(a, 25, .035) * smooth(.17, .30, b), band=.0115, band_edges='abA', rim=.0036, rim_edges='abA', ks=[(.5, .005)], style=dict(orn='flame'), dens=1.2, fine=lambda a, b, s, t: .0048 * keel(np.abs(a) - 40, 13, .04) * smooth(.02, .12, t) + roof(ink(a, b, s, t), .0014, .004), inlay=ink)
    for i, (b, L) in enumerate(((.330, .098), (.440, .088), (.550, .074), (.660, .058), (.765, .042))):
        c = CA(np.array(0.), np.array(b), .0228); spike(f'Shin_{i}.L', c, unit(np.array([.03, -1, .32])), [0, .16, .62], L, .0155 - .0014 * i, 'calf_l', flat=.52, edge=.05, rings=6, collar=1.5, collar_h=.4, rivets=2, seed=410 + i, broken=g['brk'].get(i), up=[0, -1, .04])
    # ---- sabaton: arched lames, long toe. s runs from the inner to the outer sole edge
    cx = curve((-.42, .2080), (-.36, .2065), (-.22, .1960), (-.14, .2040), (-.05, .2065), (.06, .2035)); wL = curve((-.400, .004), (-.36, .018), (-.30, .035), (-.24, .049), (-.17, .0585), (-.10, .0560), (-.03, .0520), (.06, .048)); hT = curve((-.400, .010), (-.36, .020), (-.30, .031), (-.24, .041), (-.20, .046), (-.16, .055), (-.14, .065), (-.12, .075), (-.10, .085), (-.08, .096), (-.065, .106), (-.050, .118), (0, .135))
    def FT(y0, y1, off, tp, lift=0.0):
        """arched band from y0 (front edge) to y1"""
        def F(s, t, o=0.0):
            s, t = np.broadcast_arrays(np.asarray(s, float), np.asarray(t, float)); u = 2 * s - 1; y = lerp(y0, y1, t) - tp * cusp(u, 0, .34, 1.05) * smooth(1, .3, t) + .012 * np.abs(u) ** 2 * smooth(1, 0, t); a = u * math.pi / 2; k = off + np.asarray(o, float) + lift * smooth(.7, 0, t); w = wL(y) + k; h = hT(y) + k; c, s_ = np.cos(a), np.sin(a); e = 2.2; q = (np.abs(c) ** e + np.abs(s_) ** e) ** (-1 / e)
            return np.stack([cx(y) + s_ * q * w, y - .10 * (h * c * q - .04) * smooth(-.14, -.02, y), .003 + h * np.maximum(c * q, 0)], -1)
        return F
    lam = [(-.088, -.048, .0134, 1), (-.122, -.070, .0112, 1), (-.145, -.104, .0092, 0), (-.162, -.128, .0076, 1), (-.178, -.146, .0060, 0), (-.194, -.162, .0044, 1), (-.216, -.178, .0026, 0)]      # broad over the instep, narrow where the toes bend; every second one gilded
    # the toes bend up to 71 degrees (kneel, rise), in `death` even further: lames and sole share the bend evenly, so none cuts through another
    def fan(q): w = smooth(-.060, -.205, np.concatenate(q.v)[:, 1]); q.W = {'foot_l': 1 - w, 'ball_l': w}
    for i, (y0, y1, o, gold) in enumerate(lam):
        dent = g['dent'].get(i); hit = (lambda s, t, d=dent: -d[1] * np.exp(-((s - d[0]) / .085) ** 2 - ((t - .25) / .42) ** 2)) if dent else lambda s, t: 0.0
        fan(sheet(f'Sabaton{i}.L', FT(y0, y1, o, .016 if i < 2 else .012, .0035), 'foot_l', n=(17, 5 if i < 2 else 4), shape=lambda a, b, s, t, gold=gold, hit=hit: (.0095 if gold else .0050) * keel(s - .5, .14, .04) + .0022 * np.maximum(keel(np.abs(s - .5) - .25, .09, .05), 0) * (1 - gold) * smooth(1, .6, t) + hit(s, t), band=(.0085 if i == 0 else .0060) if gold else 0, band_edges='b', band_h=.0010, rim=.0028 if gold else .0020, rim_edges='b', rim_seg=3, ks=[(.5, .003)] + ([(dent[0] - .07, 0), (dent[0], 0), (dent[0] + .07, 0)] if dent else []), style=dict(orn='leaf', gild='gold' if gold else ''), dens=1.15))
    # a strap over the instep holds the shoe on, its buckle on the outside
    sx = np.linspace(.03, .97, 15); FI = FT(-.1010, -.0990, .0112, 0.0); P = FI(sx, .5 + 0 * sx, .0062 + .0066 * keel(sx - .5, .14, .2) + .0008 * np.cos(sx * 40)); N = unit(FI(sx, .5 + 0 * sx, .02) - FI(sx, .5 + 0 * sx, 0.)); fan(ribbon('Instep.L', P, N, .0190, .0030, 'foot_l', 'leather', style=dict(orn='strap'))); q0 = len(PARTS); al = unit(np.gradient(P, axis=0)); buckle('Instep_b.L', P[11] + N[11] * .0030, N[11], al[11], .0190, 'foot_l', r=.0022)
    e = Part('Instep_r.L', 'foot_l', 'gold', dict(kind='rivet')); rivet_heads(e, [P[k] + N[k] * .0030 for k in (3, 9)], [N[3], N[9]], .0040, .6, 8, 2)
    for q in PARTS[q0:]: w = float(np.mean(smooth(-.060, -.205, np.concatenate(q.v)[:, 1]))); q.W = {'foot_l': np.full(q.nv, 1 - w), 'ball_l': np.full(q.nv, w)}
    ink = lambda a, b, s, t: union(*[flame((s - q) * .15, (1 - t) * .192 - .013, l, w, .85, wv, 1.8) for q, l, w, wv in ((.5, .085, .0070, 0), (.27, .105, .0056, .0030), (.73, .105, .0056, -.0030))])
    FC = FT(-.392, -.198, .0005, 0.0); tip = np.array([cx(np.array(-.394)), -.394, .0080]); close = lambda t: np.sqrt(np.clip(np.asarray(t, float) / .045, 0, 1))                              # closed at the tip, a duck's bill of steel
    FK = lambda s, t, o=0.0: tip + (FC(s, t, o) - tip) * close(np.broadcast_arrays(np.asarray(s, float), np.asarray(t, float))[1])[..., None]
    sheet('ToeCap.L', FK, 'ball_l', n=(17, 10), shape=lambda a, b, s, t: .0115 * keel(s - .5, .14, .04) * smooth(0, .25, t), band=.0088, band_edges='aA', band_h=.0010, rim=0, ks=[(.5, .003)], style=dict(orn='leaf'), dens=1.2, fine=lambda a, b, s, t: .0046 * keel(np.abs(s - .5) - .24, .10, .05) * smooth(.1, .4, t) + roof(ink(a, b, s, t), .0013, .004), inlay=ink)
    for i, (x, y, z, yaw, L, r) in enumerate(((.000, -.330, .032, 0, .105, .0160), (-.0290, -.292, .030, -15, .082, .0138), (.0300, -.292, .030, 15, .082, .0138))):
        c = np.array([cx(np.array(y)) + x, y, z]); dr = np.array([math.sin(rad(yaw)), -math.cos(rad(yaw)), .14]); spike(f'ToeClaw{i}.L', c, dr, [0, .06, -.40], L, r, 'ball_l', flat=.8, edge=.12, rings=7, collar=1.4, collar_h=.4, rivets=0, seed=420 + i, up=dr)
    # ---- heel and ankle
    HS = Sect([(.000, .204, -.012, .10, .064, .045, .042, 2, 2.1), (.022, .204, -.012, .10, .077, .050, .047, 2, 2.1), (.048, .204, -.012, .10, .078, .051, .048, 2, 2.1), (.085, .203, -.010, .09, .066, .051, .048, 2, 2.1), (.125, .201, -.008, .085, .064, .056, .054, 2, 2)])
    ink = lambda a, b, s, t: union(*[flame(rad(a - 180 - q) * .070, b - .013, l, .0046, .85, wv, 1.8) for q, l, wv in ((-27, .062, -.003), (27, .062, .003), (-52, .045, 0), (52, .045, 0))])
    sheet('Heel.L', surf(HS, (66, 294), (.0055, lambda s: .109 - .003 * cusp(s, .5, .13)), lambda a, z, s, t: .006 - .0035 * smooth(.55, .92, t)), 'foot_l', n=(25, 7), shape=lambda a, b, s, t: .008 * keel(a - 180, 20, .05) + .0035 * np.maximum(keel(a - 140, 17, .05), keel(a - 220, 17, .05)), band=.0092, band_edges='aABb', rim=.0032, rim_edges='aABb', rim_seg=3, ks=[(.5, .004)], style=dict(orn='flame'), dens=1.1, fine=lambda a, b, s, t: roof(ink(a, b, s, t), .0012, .004), inlay=ink)
    for sg in (1, -1): c = HS(np.array(sg * 92.), np.array(.090), .010); collar_ring(f'Ankle{"o" if sg > 0 else "i"}.L', c, [sg, 0, 0], [0, 0, 1], .007, .019, .008, 'foot_l', 1, 14, rivets=0, style=dict(orn='sunboss'))
    spike('Spur.L', HS(np.array(180.), np.array(.070), .011), unit([0, 1, .15]), [0, -.05, .46], g['spur'], .0155, 'foot_l', flat=.6, edge=.05, rings=7, collar=1.6, rivets=3, seed=430, up=[0, 1, 0])
    # the sole: iron shod. A horseshoe under the heel, hobnails and tread bars under the ball, a toe iron; seen when he kneels, lunges and dies
    hw = lambda y: np.minimum(wL(y) + .0015, .0490 * np.maximum(1 - np.clip((y + .014) / .0745, 0, 1) ** 2.3, 0) ** (1 / 2.3) + .0004); y0, y1 = .0600, -.393; zs = lambda y: .0012 + .0105 * smooth(-.034, -.040, y) * smooth(-.112, -.096, y) + .006 * smooth(-.31, -.39, y)
    ys = lambda t: lerp(y0, y1, t - .035 * np.sin(2 * math.pi * t) * (t < .5))
    def FS(s, t, o=0.0): s, t = np.broadcast_arrays(np.asarray(s, float), np.asarray(t, float)); y = ys(t); return np.stack([cx(y) + (2 * s - 1) * hw(y), y, zs(y) - np.asarray(o, float)], -1)
    def tread(a, b, s, t):
        y = ys(t); x = (2 * s - 1) * hw(y); d = np.minimum(hw(y) - np.abs(x), .058 - y); shoe = np.minimum(np.minimum(d - .003, .0165 - d), np.maximum(y + .030, 0)) * (y > -.030); toe = np.minimum(d - .003, -.318 - y); plate_ = .0022 * smooth(0, .0012, np.maximum(shoe, toe))
        ball = (y < -.120) & (y > -.306) & (d > .010); gx, gy = (x / .0170 + .5 * (np.floor((y + .5) / .0170) % 2)) % 1 - .5, ((y + .5) / .0170) % 1 - .5; r = np.hypot(gx, gy) * .0170; nail = .0030 * np.sqrt(np.clip(1 - (r / .0052) ** 2, 0, 1)) * ball
        for px, py in ((.030, .030), (-.030, .030), (.0385, .004), (-.0385, .004), (0, .0475), (.0375, -.020), (-.0375, -.020)): nail = np.maximum(nail, .0016 * smooth(.0042, .0030, np.hypot(x - px, y - py)))
        weld = -.0011 * np.exp(-((d - .0046) / .0011) ** 2) * (1 - smooth(0, .0012, np.maximum(shoe, toe))); bars = -.0013 * smooth(.0016, .0006, np.abs(((y + .5) % .0240) - .012)) * ((y > -.306) & (y < -.110) & (d > .007)); return plate_ + nail + weld + bars * (nail < .0003)
    fan(sheet('Sole.L', FS, 'foot_l', n=(5, 15), rim=.0022, rim_edges='abAB', rim_seg=2, mat='iron', tex='under', dens=.62, style=dict(kind='sole', gild=''), fine=tread))

def build(B):
    make(B, dict(knee=.140, brk={}, spur=.110, dent={})); n0 = len(PARTS); make(B, dict(knee=.125, brk={1: .5, 4: .6}, spur=.110, dent={1: (.30, .0085)}))
    for p in PARTS[n0:]:
        p.xform(np.diag([-1., 1, 1])); p.name = p.name.replace('.L', '.R'); p.bone = swap(p.bone)
        if p.W: p.W = {swap(k): w for k, w in p.W.items()}
