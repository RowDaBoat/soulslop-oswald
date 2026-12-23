"""Tassets, cuisses, poleyns, greaves, sabatons. Built for the left side."""
from forge import *
sink = lambda d, w=.0115, h=.0016: -h * smooth(w + .0012, w - .0012, d)

def setup(B):
    global Hip, Kn, An, dt, dc, TH, CA
    Hip, Kn, An = B.head('thigh_l'), B.head('calf_l'), B.head('foot_l'); dt, dc = unit(Kn - Hip), unit(An - Kn)
    TH = Tube(B.bvh('thigh', 'calf'), np.array([Hip + (Kn - Hip) * t for t in np.linspace(.10, 1.02, 11)]), (0, -1, 0), harmonics=2, prange=(.10, 1.02)); CA = Tube(B.bvh('calf', 'foot', 'thigh'), np.array([Kn + (An - Kn) * t for t in np.linspace(0, 1.0, 13)]), (0, -1, 0), harmonics=3, prange=(0, 1.0))

def cuisse():
    x = lambda s: 2 * s - 1
    def fine(c):                                                              # flutes that run together at the knee, longer towards the keel. angles in real distances
        o = c.A - 12; fan = np.degrees(np.arctan2(o * .00150, (1.045 - c.B) * .43)); a = np.abs(fan); top = .40 + .0052 * a
        return .0060 * crest(fan / 9.5, 1.8) * smooth(top - .07, top + .10, c.B) * smooth(.004, .022, c.db1) * smooth(3.5, 8, a) * smooth(50, 40, a) * smooth(.010, .030, np.minimum(c.da0, c.da1)) + sink(np.minimum(np.minimum(c.da0, c.da1), c.db0))
    m = sheet('Cuisse.L', TH, (curve((0, -62), (.3, -88), (1, -98)), curve((0, 122), (.4, 134), (1, 124))), (lambda s: .235 - .045 * np.cos(x(s) * math.pi / 2) + .03 * spike(x(s), .2) + .060 * smooth(-.22, -.72, x(s)), .868), 'thigh_l', off=lambda a, b, s, t: .0140 + .007 * bump(b, .45, .3), shape=lambda c: .0075 * tent(c.A - 12, 13, .08), fine=fine, rim=('roll:.0030', 'roll:.0030', 'roll:.0036', 'cut'), lines=(.0115,), imp=.9, res=.0022, props=dict(trim=.0112, orn='scroll')); rivets(m, 'b', .0070, .045, .0032, mat='brass')
    for i, b in enumerate((.42, .68)):
        P, N = on(TH, [(118, b), (150, b), (185, b), (225, b), (262, b)], .0155); strap(f'CuisseStrap{i}.L', P, N, .022, .0034, 'thigh_l'); P, N = on(TH, [(146, b), (152, b)], .0184, 3); buckle(f'CuisseBuckle{i}.L', P[1], P[2] - P[0], N[1], .022, 'thigh_l')

KNEE = unit([.995, .025, .098])                                                # the axis the knee turns round in every clip (left leg)
def knee():
    """poleyn with its lames. The outer lames belong to thigh and calf and reach under the cop; below them a drum round the joint's axis turns with the cop. 45 to 140 degrees of flexion only uncover more of the drum, never the leg"""
    ax = KNEE; u = unit(-dt + ax * (dt @ ax)); f = np.cross(ax, u); v = unit(dc - ax * (dc @ ax)); fc = np.cross(ax, -v); x = lambda s: 2 * s - 1; lat = lambda c: (c.P - Kn) @ ax; Lt, Lc = np.linalg.norm(Kn - Hip), np.linalg.norm(An - Kn)
    oval = lambda a, r, ro, ri, n=2.7: (np.abs(np.cos(rad(a)) / r) ** n + np.abs(np.sin(rad(a)) / np.where(a > 0, ro, ri)) ** n) ** (-1 / n)
    # the drum: narrow lames round the joint's axis, rigid with the cop, so the gap below the rim of the cop is 3 to 6 mm at every angle. (Lames that share the turn with a leg bone shrink by a seventh at full flexion: linear skinning)
    # Beyond the rim of the cop it lies 3 mm lower on both flanks: the straight edges of the lames over it dipped into it there by 2 mm
    saw = lambda c: .0019 * (lambda q: (q % 1) * smooth(1.0, .93, q % 1))(np.abs(c.B) / 16.5)
    sheet('KneeDrum.L', Drum(Kn, f, u, ax, .0806, (.0600, .0680)), (-85, 85), (-99, 99), 'poleyn_l', shape=lambda c: .0040 * tent(lat(c), .013, .08) - .0030 * smooth(30, 42, np.abs(c.B)) * (.35 + .65 * smooth(6, 20, np.abs(c.A))) * smooth(74, 58, np.abs(c.A)), fine=saw, rim=('cut', 'cut', None, None), imp=.75, dens=.9, props=dict(grime=1.1, wear=.7), detail=lambda c: dict(hid=smooth(74, 52, np.abs(c.B))))
    # lame of the thigh: comes from under the cuisse and closes in on the drum
    def Su(a, h, off=0):
        a, h = np.broadcast_arrays(np.asarray(a, float), np.asarray(h, float)); C = Kn - dt * h[..., None]; q = TH(a, 1 - h / Lt, .0085) - C; w = smooth(.060, .018, h); R = lerp(np.hypot(q @ f, q @ ax), oval(a, .0752, .0662, .0737), w) + off; return C + (f * np.cos(rad(a))[..., None] + ax * np.sin(rad(a))[..., None]) * R[..., None]
    sheet('PoleynU.L', Su, (-95, 95), (.088, lambda s: .0430 - .0280 * np.abs(x(s)) ** 2), 'thigh_l', shape=lambda c: .0050 * tent(lat(c) - .012 * smooth(.015, .060, c.B), .013, .08), fine=lambda c: .0010 * smooth(.0030, .0020, np.abs(c.db1 - .0075)), rim=('cut', 'cut', None, 'cut:.0022'), imp=1.0)
    # lame of the calf: from under the cop down over the edge of the greave
    rf, rs = curve((.0, .0752), (.025, .0750), (.05, .0735), (.0825, .0660), (.115, .0590), (.14, .0560)), curve((0, .0662), (.05, .0672), (.0825, .0660), (.115, .0645), (.14, .064)); ri = curve((0, .0737), (.05, .0705), (.0825, .0665), (.115, .0645), (.14, .064))
    def Sd(a, h, off=0): a, h = np.broadcast_arrays(np.asarray(a, float), np.asarray(h, float)); R = oval(a, rf(h), rs(h), ri(h), 2.3) + off; return Kn + dc * h[..., None] + (fc * np.cos(rad(a))[..., None] + ax * np.sin(rad(a))[..., None]) * R[..., None]
    sheet('PoleynD.L', Sd, (-93, 93), (lambda s: .0400 - .0250 * np.abs(x(s)) ** 2, lambda s: .092 + .024 * spike(x(s), .24) - .011 * np.abs(x(s)) ** 2 + .004 * spike(np.abs(x(s)) - .5, .1)), 'calf_l', shape=lambda c: .0050 * tent(lat(c) - .004 * smooth(.03, .10, c.B), .013, .08), fine=lambda c: sink(c.db1, .0085, .0012) + .0010 * smooth(.0030, .0020, np.abs(c.db0 - .0075)), rim=('cut', 'cut', 'cut:.0022', 'roll:.0026'), lines=(.0085,), imp=1.0, props=dict(trim=.0082, orn='braid'))
    # the cop
    cax = [Kn - dt * .105 + f * .004, Kn - dt * .05 + f * .006, Kn + f * .010, Kn + dc * .05 + f * .006, Kn + dc * .115 + f * .0]
    P = Arch(cax, f, (curve((0, .072), (.3, .073), (.5, .076), (.7, .067), (1, .058)), .06, curve((0, .076), (.5, .070), (1, .064)), curve((0, .0795), (.5, .0742), (1, .0700)), 2.12), side=ax)                 # 4 to 6 mm wider on the inner side, where the corners of both lames slide under it
    # the rim turns in towards the lame, but not at its lower point: with the leg nearly straight (run_f) the keel of the lame below came through it there by 3 mm
    def rel(c): r = np.hypot(c.A / 36., (c.B - .47) / .20); e = np.minimum(c.db0, c.db1); return .0150 * np.exp(-r / .55) + .0062 * tent(c.A, 9, .08) * smooth(.002, .02, e) - .0028 * smooth(.016, 0, c.db1) ** 1.5 * smooth(2, 15, np.abs(c.A)) + .0006 * np.exp(-(c.A / 10.) ** 2) * smooth(.02, 0, c.db1) - .0062 * smooth(.024, 0, c.db0) ** 1.35 * (.45 + .55 * smooth(-60, 10, c.A))
    fine = lambda c: .0028 * crest(c.A / 13.) * smooth(24, 34, np.abs(c.A)) * smooth(80, 64, np.abs(c.A)) * smooth(.012, .026, np.minimum(c.db0, c.db1)) + sink(np.minimum(c.db0, c.db1), .0098, .0013)
    m = sheet('Poleyn.L', P, (-98, 98), (lambda s: .30 - .055 * spike(x(s), .18) + .05 * np.abs(x(s)) ** 2, lambda s: .66 + .065 * spike(x(s), .18) - .04 * np.abs(x(s)) ** 2), 'poleyn_l', off=.004, shape=rel, fine=fine, rim=('cut', 'cut', 'roll:.0028', 'roll:.0028'), lines=(.0098,), imp=1.2, dens=1.1, props=dict(trim=.0095, orn='braid')); rivets(m, 'b', .0065, .03, .0027, mat='brass'); rivets(m, 'B', .0065, .03, .0027, mat='brass')
    # fluted wing over the pivot, clear of everything that moves below it
    c0 = Kn + ax * .0785; R = lambda a: .066 + .014 * np.cos(rad(a * 2)) - .020 * spike(a, 14) + .004 * np.abs(np.cos(rad(a * 4.5)))
    F = Fan(c0, -f, ax, lambda a, r: .0040 * np.exp(-(r / .016) ** 2) - .0062 * (r / .07) ** 2 * smooth(95, 30, np.abs(a)))
    sheet('PoleynWing.L', F, (-125, 125), (.010, lambda s: R(lerp(-125, 125, s))), 'poleyn_l', fine=lambda c: .0042 * crest(c.A / 20.) * smooth(.004, .03, c.v) * smooth(.003, .014, c.db1), rim=('cut', 'cut', None, 'roll:.0028'), imp=.9, dens=1.1); rivet(c0 + ax * .0030, ax, 'poleyn_l', .0115, .42, 'brass')
    P_, N = on(CA, [(110, .015), (150, -.0), (185, -.0), (225, .0), (262, .015), (276, .018)], .0105); strap('PoleynStrap.L', P_, N, .018, .0032, 'poleyn_l'); q, N = on(CA, [(150, .0), (157, .0)], .0132, 3); buckle('PoleynBuckle.L', q[1], q[2] - q[0], N[1], .018, 'poleyn_l')

def greave():
    x = lambda s: 2 * s - 1; bulk = lambda a, b, s, t: .0105 + .004 * bump(b, .30, .2) + .0095 * smooth(.850, .945, b)
    fr = sheet('GreaveF.L', CA, (-93, 93), (lambda s: .115 + .045 * spike(x(s), .3) + .03 * np.abs(x(s)) ** 2 + .036 * smooth(.45, .95, x(s)), lambda s: .945 - .066 * np.cos(x(s) * math.pi / 2) ** 2), 'calf_l', off=lambda a, b, s, t: bulk(a, b, s, t) + .0018, shape=lambda c: .0085 * tent(c.A - 4, 14, .07) * smooth(.98, .9, c.B), fine=lambda c: sink(np.minimum(c.db0, c.db1), .010) + .0020 * smooth(.0035, .0022, np.abs(np.abs(c.A - 4) - 46) * .001) * smooth(.02, .05, c.d) * smooth(.75, .6, c.B), rim=('cut', 'cut', 'roll:.0028', 'roll:.0030'), lines=(.010,), res=.0028, imp=.9, props=dict(trim=.0098, orn='scroll'))
    bk = sheet('GreaveB.L', CA, (86, 274), (lambda s: .145 + .022 * np.cos(x(s) * math.pi) + .012 * spike(x(s), .2) + .055 * smooth(-.42, -.88, x(s)), lambda s: .945 - .010 * np.cos(x(s) * math.pi / 2)), 'calf_l', off=bulk, shape=lambda c: .0060 * tent(c.A - 180, 11, .07) * smooth(.40, .62, c.B), fine=lambda c: .0032 * crest((c.A - 180) / 15.) * smooth(9, 17, np.abs(c.A - 180)) * smooth(75, 60, np.abs(c.A - 180)) * smooth(.58, .72, c.B) * smooth(.93, .87, c.B) + sink(np.minimum(c.db0, c.db1), .010), rim=('cut', 'cut', 'roll:.0028', 'roll:.0030'), lines=(.010,), res=.0028, imp=1.0)
    for i, b in enumerate((.30, .66)):                                         # hinges outside, straps inside
        P, N = on(CA, [(-70, b), (-93, b), (-112, b)], .0165 if i == 0 else .0140); strap(f'GreaveStrap{i}.L', P, N, .017, .0030, 'calf_l'); q, N = on(CA, [(-80, b), (-85, b)], .0190 if i == 0 else .0165, 3); buckle(f'GreaveBuckle{i}.L', q[1], q[2] - q[0], N[1], .017, 'calf_l', size=.9)
        P, N = on(CA, [(80, b), (90, b), (100, b)], .0150, 9); P, N = settle(P, N, [fr, bk], .026, gap=.0016); P, N = P[::2], N[::2]; strap(f'GreaveHinge{i}.L', P, N, .026, .0016, 'calf_l', mat='steel', crown=0, wave=0); [rivet(P[j] + np.array([0, 0, z]) + N[j] * .0012, N[j], 'calf_l', .0026, .6, 'brass') for j in (1, 3) for z in (-.007, .007)]

def sabaton(B):
    cx = curve((-.32, .214), (-.22, .2100), (-.15, .2075), (-.05, .2085), (.05, .2030)); y0, y1 = .050, -.300; yy = np.linspace(y0, y1, 12); zb = curve((-.300, .0088), (-.272, .0044), (-.235, .0022), (-.16, .0022), (-.12, .0046), (-.07, .0085), (-.02, .0105), (.06, .0105)); high = lambda y: np.maximum(zb(y) + .0085, .0107); ax = np.stack([cx(yy), yy, high(yy)], 1); b_ = lambda y: (y0 - y) / (y0 - y1)
    # the steel ends on a leather sole of 7 mm: its edge shows below the lames
    top = curve((-.300, .0006), (-.2978, .0048), (-.291, .0100), (-.270, .0165), (-.225, .0270), (-.18, .0385), (-.14, .0485), (-.11, .0665), (-.085, .0865), (-.06, .1005), (-.03, .1105), (.05, .1105)); wo = curve((-.300, .0016), (-.2978, .0072), (-.291, .0138), (-.270, .0245), (-.225, .0405), (-.18, .0505), (-.14, .0530), (-.09, .047), (-.04, .042), (.05, .034)); wi = curve((-.300, .0014), (-.2978, .0066), (-.291, .0128), (-.270, .0230), (-.225, .0395), (-.18, .0505), (-.14, .0500), (-.09, .040), (-.04, .037), (.05, .030))
    g = lambda f: (lambda b: f(y0 + (y1 - y0) * np.asarray(b, float))); S = Arch(ax, (0, 0, 1), (g(lambda y: top(y) - (high(y) - .0100) * smooth(-.24, -.19, y)), .02, g(wo), g(wi), 2.1), side=(1, 0, 0)); x = lambda s: 2 * s - 1; r = lambda c: .0064 * tent(c.A, 13, .08)
    # toe cap: short, with a high ridge that runs down to a blunt tip, a rolled border along the sole and round the tip. The lames after it: narrow over the toes, wide on the instep
    sheet('SabToe.L', S, (-90, 90), (lambda s: b_(-.194) - .012 * np.cos(x(s) * math.pi), b_(-.29992)), 'ball_l', off=lambda A, B, s, t: .0015 - .0029 * smooth(b_(-.2945), b_(-.2998), B), shape=lambda c: .0078 * tent(c.A, 15, .08) * smooth(-.002, .020, c.db1), fine=lambda c: .0024 * crest(c.A / 17.) * smooth(14, 22, np.abs(c.A)) * smooth(75, 60, np.abs(c.A)) * smooth(.008, .02, c.db0) * smooth(.022, .050, c.db1) - .0010 * smooth(.0016, .0009, np.abs(np.minimum(c.db1, np.minimum(c.da0, c.da1)) - .0050)), rim=('roll:.0022', 'roll:.0022', None, 'cut:.0010'), imp=1.25, props=dict(wear=1.5)); q = PARTS[-1]; r0, r1 = q.main[:2]; yq = q.P[r0:r1, q.main[2] + 1, 1]; q.rows = [r0 + int(np.abs(yq - y).argmin()) for y in (-.210, -.236, -.258, -.276, -.289)]      # the same rows as the sole below it
    ys = [-.2080, -.1950, -.1800, -.1630, -.1440, -.1230, -.1000, -.0750, -.0500]; part_ = lambda k: (lambda P: {'ball_l': np.full(len(P), k), 'foot_l': np.full(len(P), 1 - k)}); bn = [part_(.95), part_(.80), part_(.58), part_(.34), part_(.12), 'foot_l', 'foot_l', 'foot_l']      # the lames over the joint share the bend, as on a real sabaton
    for i in range(8):
        a_, c_ = ys[i], ys[i + 1]; lay = .0014 + .0017 * (i + 1); lo = lambda s, c_=c_: b_(c_ + .010) + .010 * np.abs(x(s)) ** 2; hi = lambda s, a_=a_: b_(a_ - .003) + .020 * spike(x(s), .36) + .012 * np.abs(x(s)) ** 2
        q = sheet(f'Sab_{i + 1}.L', S, (-90, 90), (lo, hi), bn[i], off=lambda A, Bb, s, t, lay=lay: lay + .0030 * t - .0014 * smooth(.42, .10, t), shape=r, fine=lambda c: .0010 * smooth(.0028, .0018, np.abs(c.db1 - .0065)), rim=('cut', 'cut', None if i < 7 else 'cut', 'cut:.0022'), group='Sabaton.L', res=.002, imp=1.1); [rivets(q, sd, .009, 1, .0024, count=1) for sd in 'aA']
    # heel: cup, and one lame on a drum round the ankle that slides under the greave when the foot turns
    hs = (curve((0, .038), (.3, .0415), (.6, .0425), (1, .046)), curve((0, .034), (.3, .0375), (.6, .040), (1, .044))); hx = [(.2035, .000, .000), (.2032, .000, .03), (.2030, -.002, .065), (.2027, -.008, .118)]
    H = Arch(hx, (0, 1, 0), (curve((0, .047), (.22, .055), (.5, .052), (.75, .046), (1, .050)), .055, *hs, 2.15), side=(1, 0, 0)); Hc = Arch(hx, (0, 1, 0), (curve((0, .047), (.22, .0545), (.45, .0510), (.62, .0478), (1, .0460)), .090, *hs, 2.3), side=(1, 0, 0))
    cup = lambda a: .0042 * tent(a, 11, .08) + .0075 * smooth(66, 128, np.abs(a))                                                      # wide in front, it reaches under the last lame of the sabaton
    sheet('SabHeel.L', Hc, (-139, 139), (.128, lambda s: .610 + .050 * np.abs(x(s)) ** 2), 'foot_l', off=.0020, shape=lambda c: cup(c.A), fine=lambda c: sink(c.db1, .0080, .0012), rim=('cut', 'cut', 'cut', 'roll:.0024'), lines=(.0080,), imp=1.35, props=dict(trim=.0076, orn='braid'))
    sheet('HeelLame.L', Drum(An, (0, 1, 0), (0, 0, 1), (1, 0, 0), .0655, (.0392, .0352), 2.2), (-87, 87), (-15, 66), 'foot_l', shape=lambda c: .0036 * tent(c.A, 12, .08), fine=lambda c: .0012 * smooth(.0040, .0026, np.abs(c.B - 13) * rad(1) * .067), rim=('cut', 'cut', None, None), imp=.8, dens=.9)
    # leather shoe: fills what the steel leaves open. It lies close below the lames of the instep, or one looks between them right through the foot. It ends before the toe joint: from there on lames and sole close the foot, and a bent upper would come out beside the sole
    sheet('ShoeHeel.L', H, (-180, 180), (.125, lambda s: .66 + .36 * smooth(70, 112, np.abs(360 * s - 180))), lambda P: (lambda w: {'foot_l': 1 - w, 'calf_l': w})(.45 * smooth(.085, .120, P[:, 2])), closed=True, off=lambda a, b, s, t: -.0044 - .0018 * smooth(.35, .60, b) - .0085 * smooth(122, 100, np.abs(a)) * smooth(.30, .48, b), shape=lambda c: .0010 * noise3(c.P * 60, 5), rim=None, mat='leather', res=.0035, imp=.55, dens=.6, wob=0)
    sheet('Shoe.L', S, (-91, 91), (b_(.022), b_(-.140)), 'foot_l', off=lambda A, B, s, t: (lambda y: np.interp(y, (-.140, -.060), (.0022, .0072)) - .0082 * smooth(-.058, -.036, y) - .0065 * smooth(-.035, .010, y))(y0 + (y1 - y0) * B), rim=None, mat='leather', res=.004, imp=.45, dens=.5, wob=0)
    # leather sole, 6 mm thick, a little arched under the instep, with a stacked heel and nails. detail gs = nails, gm = way to the border, both read by paint.kn_sole
    wid = lambda y, t: np.where(t < 0, wi(y), wo(y)) * np.sqrt(np.clip(1 - np.clip((y - .018) / .0355, 0, .985) ** 2, .02, 1)) + .0024; YH = -.0130
    def flat(y_a, y_b, z): return lambda a, b, off=0: (lambda y, t: np.stack([cx(y) + t * wid(y, t), y, val(z, y) - off], -1))(lerp(y_a, y_b, np.asarray(b, float)), np.asarray(a, float))
    row = lambda ys, k: [(float(cx(y) + t * (wid(y, t) - k)), y) for y in ys for t in (-1, 1)]; NAILS = np.array(row(np.arange(-.272, -.10, .0120), .0070) + [(float(cx(-.022) + .0315 * math.sin(q) * .98), .0185 + .0265 * math.cos(q)) for q in np.linspace(-1.75, 1.75, 11)] + [(float(cx(y)) + x_, y) for y in (-.240, -.215, -.190, -.165) for x_ in (-.012, .012)])
    def tread(c): X = c.P[..., :2]; d = np.sqrt(((X[..., None, :] - NAILS) ** 2).sum(-1)).min(-1); return dict(gs=np.exp(-(d / .0025) ** 4), gm=np.exp(-c.d / .006))
    nail = lambda c: .0009 * tread(c)['gs'] + .0004 * noise3(c.P * 90, 3)
    # one piece of leather from the heel to the toes. It bends softly over the ball of the foot (joint at y = -.151), so no gap opens in it when the heel comes up
    ya, yb = -.004, y1 + .008; bend = lambda P: (lambda w: {'ball_l': w, 'foot_l': 1 - w})(smooth(-.122, -.180, P[:, 1]))
    q = sheet('Sole.L', flat(ya, yb, zb), (-1, 1), (0, 1), bend, fine=nail, rim='cut:.0062', mat='sole', res=.0030, imp=1.5, dens=1.0, detail=tread); r0, r1 = q.main[:2]; q.rows = [int(round(r0 + (ya - y) / (ya - yb) * (r1 - 1 - r0))) for y in (-.060, -.090, -.118, -.131, -.143, -.155, -.168, -.184, -.210, -.236, -.258, -.276)]
    yy = np.linspace(YH, .0532, 60); ring = np.concatenate([np.stack([cx(yy) - wid(yy, -1), yy], 1), np.stack([cx(yy) + wid(yy, 1), yy], 1)[::-1]]); ring, _ = resample(ring, .0010, closed=True); mid_ = ring.mean(0)
    def stack(a, b, off=0): a, b = np.broadcast_arrays(np.asarray(a, float), np.asarray(b, float)); q = np.stack([np.interp(a, np.linspace(0, 1, len(ring)), ring[:, i]) for i in (0, 1)], -1); n = unit(q - mid_); return np.concatenate([q + n * (off - .0044 + .0026 * b)[..., None], (.0172 - .0159 * b)[..., None]], -1)
    sheet('SoleHeel.L', stack, (0, 1), (0, 1), 'foot_l', closed=True, fine=lambda c: -.0008 * np.exp(-((c.v / .0040 % 1 - .5) * .0040 / .0005) ** 2) + .0004 * noise3(c.P * 70, 6), rim=(None, None, None, 'cut:.0008'), mat='sole', res=.0022, imp=.8, dens=1.0); q = PARTS[-1]; n = q.P.shape[1] - 1; q.cols = sorted({0, n} | {int(round(n * f)) for f in np.r_[np.linspace(.0, .43, 7)[1:], np.linspace(.43, .57, 7)[1:-1], np.linspace(.57, 1., 7)[:-1]]})
    tap = flat(YH, .0532, .0013); tap_ = lambda a, b, off=0: (lambda p: np.concatenate([(p[..., :2] - mid_) * .965 + mid_, p[..., 2:]], -1))(tap(a, b, off)); sheet('SoleTap.L', tap_, (-1, 1), (0, 1), 'foot_l', fine=nail, rim='thin:.0008', mat='sole', res=.0024, imp=.55, dens=.75, detail=tread)
    # spur: its arms lie on the heel cup and end in studs. From these a strap runs over the instep
    a = np.linspace(-121, 121, 31); q = Hc(a, .530 - .085 * (np.abs(a) / 121) ** 1.6, .0020 + cup(a) + .0024); pth = q; cord('SpurBand.L', pth, lambda t: .0024 + .0012 * np.sin(t * math.pi) ** .7, 'foot_l', 'brass', n=8, flat=1.75, up=(0, 0, 1), imp=.9, res=.004); PARTS[-1].rows = [int(round(f * (len(PARTS[-1].P) - 1))) for f in np.linspace(0, 1, 21)]
    c0 = pth[15] + [0, .002, 0]; cord('SpurNeck.L', [c0, c0 + np.array([0, .020, .004]), c0 + np.array([0, .040, .002])], lambda t: .0036 - .0010 * t, 'foot_l', 'brass', n=8, imp=.8); rc = c0 + np.array([0, .047, .001]); [sheet(f'SpurRowel{k}.L', Fan(rc, (0, 1, 0), (sg, 0, 0), .0012), (0, 360), (.0010, lambda s: .0070 + .0085 * np.abs(np.cos(rad(s * 360 * 4))) ** 2.5), 'foot_l', closed=True, rim=(None, None, None, 'thin:.0012'), mat='brass', res=.0012, imp=.9, dens=.9, wob=0) for k, sg in enumerate((1, -1))]
    e0, e1 = pth[0], pth[-1]; aa = np.linspace(50, -50, 21); yy = -.0560 + .010 * (np.abs(aa) / 50) ** 2.5; bb = b_(yy); O = .0196 + .0062 * tent(aa, 30, .15); Pq, Nq = S(aa, bb, O), unit(S(aa, bb, O + .004) - S(aa, bb, O)); path = np.concatenate([[e1 + [.0024, 0, 0]], Pq, [e0 - [.0024, 0, 0]]]); nrm = np.concatenate([[[1, 0, 0]], Nq, [[-1, 0, 0]]]); strap('SpurStrap.L', path, nrm, .0150, .0028, 'foot_l', props=dict(wear=.9)); k = 5; buckle('SpurBuckle.L', path[k] + nrm[k] * .0022, path[k + 1] - path[k - 1], nrm[k], .0150, 'foot_l', size=.85)
    for e_, sg in ((e1, 1), (e0, -1)): rivet(e_ + np.array([sg * .0042, 0, 0]), (sg, 0, .05), 'foot_l', .0072, .45, 'brass')

# How much of the thigh's turn the front tassets take. Two narrow lames hang on the fauld and slide over each other, the large plate lies on the thigh and turns with it: so the straps stay short, no gap opens above the plate when the leg goes back, and the thigh never comes through it (at .93 it did, in every third frame).
# All bones here turn round the hip joint: pelvis not at all, tasset_f by 60 percent, thigh by all of it. A share between them is a mix of two
TAS = (.34, .67, 1.)
def share(k, l='l'):
    def f(P): q = np.asarray(k(P[:, 2]) if callable(k) else np.full(len(P), float(k))); t, p = np.clip((q - .6) / .4, 0, 1), np.clip((.6 - q) / .6, 0, 1); return {'pelvis': p, f'tasset_f_{l}': 1 - p - t, f'thigh_{l}': t}
    return f
def mail_share(z): return TAS[0] + (TAS[1] - TAS[0]) * smooth(.936, .912, z) + (TAS[2] - TAS[1]) * smooth(.906, .876, z)      # the mail below them (under.py)
def hug(S, parts, a, b, gap):
    """clearance with which a plate on the surface S just lies on these parts: for every angle the highest point between b[0] and b[1]"""
    t, _ = soup(parts); A, V = np.linspace(*a, 48), np.linspace(*b, 9); P = S(A[None], V[:, None], 0.); N = unit(S(A[None], V[:, None], .01) - P); H = np.full(P.shape[:2], np.nan)
    for i in range(len(V)):
        for j in range(len(A)):
            h = t.ray_cast((P[i, j] + N[i, j] * .06).tolist(), (-N[i, j]).tolist(), .10)
            if h[0] is not None: H[i, j] = .06 - h[3]
    k = np.isfinite(H).any(0); h = np.interp(A, A[k], np.nanmax(H[:, k], 0)); h = np.convolve(np.pad(np.maximum.reduce([h, np.r_[h[1:], h[-1]], np.r_[h[0], h[:-1]]]), 3, mode='edge'), np.ones(7) / 7, 'valid'); return lambda x: np.interp(x, A, h) + gap

def tassets(lames):
    x = lambda s: 2 * s - 1; rel = lambda c: .0075 * tent(c.u, .021, .08); groove = lambda c: .0011 * smooth(.0030, .0018, np.abs(c.db0 - .0088))
    def fine(c): ph = np.degrees(np.arctan2(c.u, c.v + .035)); return .0040 * crest(ph / 11.5) * smooth(.02, .06, c.v) * smooth(.008, .03, c.d) * smooth(7, 14, np.abs(ph)) + sink(c.d)
    ax = [(.128, -.012, .950), (.135, -.014, .85), (.142, -.018, .73)]; S = Arch(ax, (.30, -1, .0), (curve((0, .136), (.5, .137), (1, .130)), .1, .126, .126, 2.1), side=(1, .3, 0)); S_ = Arch(ax, (1, .22, .0), (curve((0, .124), (.5, .126), (1, .121)), .1, .134, .134, 2.1), side=(0, 1, 0))
    # ---- in front: two lames and a large fluted plate, each one lies on the one above it. When the leg comes up they slide together over the fauld
    round_ = lambda t: 1 - np.sqrt(np.clip(1 - np.clip(1 - t / .4, 0, 1) ** 2, 0, 1)); in_, out_ = (lambda b: -44 + 5 * np.cos(b / .86 * math.pi) + 22 * smooth(.52, .86, b)), (lambda b: 48 - 23 * smooth(.52, .86, b)); limits = lambda b0, b1, r, n=0.: (lambda t: in_(lerp(b0, b1, t)) + r * round_(t) + n, lambda t: out_(lerp(b0, b1, t)) - r * round_(t) - n)
    flare = lambda c: .0095 * smooth(.042, 0, c.da0); H = hug(S, lames, (-46, 50), (-.03, .09), .0026); lay = lambda k: (lambda A, B, s, t: lerp(H(A), .0024, smooth(.0, .20, B)) + k); top = lambda b: (lambda s: b + .022 * np.abs(x(s)) ** 2 - .016 * spike(x(s), .30)); keel = lambda c: rel(c) * smooth(.04, .50, c.B) + flare(c) * smooth(-.02, .16, c.B)
    dive = lambda b0: (lambda c: keel(c) * (1 - smooth(b0 + .012, b0 + .050, c.B)) - .0085 * smooth(b0 + .014, b0 + .075, c.B))      # what lies under the next plate bends inwards: the plates turn against each other when the leg turns
    l1 = sheet('TassetF1.L', S, limits(.0, .235, 6., 7.), (top(.006), .235), share(TAS[0]), off=lay(0), shape=dive(.140), fine=groove, rim=('roll:.0024', 'roll:.0024', 'cut:.0022', None), imp=1.1)
    l2 = sheet('TassetF2.L', S, limits(.140, .375, 5., 3.5), (top(.140), .375), share(TAS[1]), off=lay(.0036), shape=dive(.275), fine=groove, rim=('roll:.0024', 'roll:.0024', 'cut:.0024', None), imp=1.1); rivets(l2, 'a', .0062, .030, .0026, mat='brass', lo=.05, hi=.42)
    f = sheet('TassetF.L', S, limits(.275, .86, 3.), (top(.275), lambda s: .86 + .11 * spike(x(s), .33) - .05 * np.abs(x(s)) ** 2), share(TAS[2]), off=lay(.0076), shape=keel, fine=fine, rim=('roll:.0030', 'roll:.0030', 'cut:.0024', 'roll:.0036'), lines=(.0115,), imp=1.0, dens=1.1, props=dict(trim=.0112, orn='leaf'))
    Hb = hug(S_, lames, (-42, 56), (-.03, .10), .0026)
    b = sheet('TassetB.L', S_, (lambda t: -40 + 20 * smooth(.6, 1, t), lambda t: 54 - 23 * smooth(.6, 1, t)), (lambda s: .0 + .02 * np.abs(x(s)) ** 2, lambda s: .70 + .10 * spike(x(s), .33) - .05 * np.abs(x(s)) ** 2), lambda P: (lambda w: {'thigh_l': w, 'tasset_b_l': 1 - w})(.55 * smooth(.915, .76, P[:, 2])), off=lambda A, B, s, t: lerp(np.minimum(Hb(A), .006), .003, smooth(.02, .35, t)), shape=rel, fine=fine, rim=('roll:.0030', 'roll:.0030', 'cut', 'roll:.0036'), lines=(.0115,), imp=1.0, props=dict(trim=.0112, orn='leaf'))
    w1 = {k: float(v[0]) for k, v in share(TAS[0])(np.zeros((1, 3))).items()}; back = lambda P: {'tasset_b_l': np.ones(len(P))}
    for i, (sf, plate, hold, one, aa, z0) in enumerate(((S, l1, share(TAS[0]), w1, -21.5, .0), (S, l1, share(TAS[0]), w1, 26, .0), (S_, b, back, 'tasset_b_l', -14, .0), (S_, b, back, 'tasset_b_l', 28, .0))):
        # riveted to the tasset, up over its edge, through a buckle on the fauld. Between edge and buckle the leather goes over from one to the other: it only shortens when the tasset slides up below the buckle
        P, N = on(sf, [(aa, -.330), (aa, -.19), (aa, .02), (aa, .088)], .010, 60); P, N = settle(P, N, lames + [plate], .019, gap=.0007, blur=4, turn=.8); edge_ = sf(np.array([aa]), np.array([.010]), .01)[0][2]; hb = edge_ + .041; j = int(np.abs(P[:, 2] - hb).argmin())
        def soft(P, hold=hold, hb=hb, edge_=edge_): k = smooth(hb - .009, edge_ + .001, P[:, 2]); W = {z: v * k for z, v in hold(P).items()}; W['pelvis'] = W.get('pelvis', 0) + 1 - k; return W
        strap(f'TassetStrap{i}.L', P, N, .019, .0026, soft, taper=lambda t: np.minimum(1, .42 + .58 * np.sqrt(np.clip(t / .09, 0, 1)))); buckle(f'TassetBuckle{i}.L', P[j] + N[j] * .0024, P[j + 1] - P[j - 1], N[j], .019, 'pelvis'); k = int(np.abs(P[:, 2] - (edge_ - .0105)).argmin()); rivet(P[k] + N[k] * .0028, N[k], one, .0036, .6, 'brass')

def build(B):
    setup(B); import torso; n, m = len(PARTS), len(RIVETS); torso.fauld(); lames_ = [p for p in PARTS[n:] if p.group in ('Fauld', 'Culet')]; del PARTS[n:], RIVETS[m:]
    with side('LR'): cuisse(); knee(); greave(); sabaton(B); tassets(lames_)
