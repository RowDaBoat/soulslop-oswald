"""Oswald's mace: a ruined cathedral spire on a pole. Eight buttress flanges round a gilded cage with a burning heart.
blender -b --factory-startup -P art/weapons/mace.py"""
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from forge import *

YC = 1.15
def flange_outline(kind=0):
    """(r, y) contour, CCW, inner side buried in the core. Concave scallops between thorns, one long heavy striking edge"""
    P = [(.046, .962, 'c'), (.066, .958, 'c'), (.082, .974), (.1015, .984), (.1270, .972, 'c'),                    # lower barb, points out and down
         (.1215, .996), (.1130, 1.018), (.1180, 1.040), (.1330, 1.056, 'c'),                                         # bite
         (.1450, 1.090), (.1535, 1.130, 'c'), (.1600, 1.150), (.1850, 1.176, 'c'),                                  # heavy edge up to the main thorn
         (.1660, 1.192), (.1465, 1.212), (.1400, 1.234), (.1440, 1.262), (.1590, 1.306, 'c'),                       # bite, then the crown thorn that points up
         (.1330, 1.296), (.1080, 1.298), (.0860, 1.318), (.0700, 1.352, 'c'), (.046, 1.352, 'c')]
    if kind == 1:                                                                                                  # chewed edge
        P[8:9] = [(.1330, 1.056, 'c'), (.1392, 1.072, 'c'), (.1350, 1.0765, 'c'), (.1425, 1.083, 'c')]
    if kind == 2:                                                                                                  # the main thorn is broken off
        i = [k for k, p in enumerate(P) if p[0] == .1850][0]; P[i:i + 1] = [(.1700, 1.1625, 'c'), (.1665, 1.1705, 'c'), (.1712, 1.1760, 'c'), (.1672, 1.1850, 'c')]
    return spline(P, 3, closed=True)

HOLE = [(.0860 + .0125 * math.cos(t) * (1 - .32 * math.sin(t)), 1.118 + .034 * math.sin(t)) for t in np.arange(12) * TAU / 12]
def head():
    out = []; hole = HOLE
    hole = np.array(hole); fl = {k: slab(flange_outline(k), [(0, .0042), (.0095, .0122)], holes=[hole], hole_rings=[(0, .0070), (.0040, .0122)], name='flange', mat='iron', share=f'flange{k}', wall_cut=38) for k in (0, 1, 2)}
    for i, k in enumerate((0, 1, 0, 2, 0, 1, 0, 1)):
        out.append(fl[k].copy(rotY(-i * TAU / 8), kind=k, ang=i))                                                                   # outline x = radius
    # cage: eight gilded panels with lancet lights between the flanges
    R = .0640; w = R * math.tan(TAU / 16); lan = spline([(.0098, 1.040, 'c'), (.0098, 1.150), (.0098, 1.212), (.0070, 1.236), (.0, 1.258, 'c'), (-.0070, 1.236), (-.0098, 1.212), (-.0098, 1.150), (-.0098, 1.040, 'c'), (0, 1.024, 'c')], 2, closed=True)
    pan = slab([(-w, 1.000), (w, 1.000), (w, 1.300), (-w, 1.300)], [(0, 0)], holes=[lan], hole_rings=[(0, -.0120), (.0042, .0)], wall=False, back=False, name='cage', mat='gold', share='cage')
    for i in range(8): out.append(pan.copy().move(z=R).xf(rotY((i + .5) * TAU / 8)))
    heart = lathe([(.985, .030), (1.010, .046), (1.060, .0520), (1.150, .0530), (1.240, .0520), (1.290, .046), (1.315, .030)], 16, name='heart', mat='glow_gold', caps='', density=.35); out.append(heart)
    # base collar and crown collar
    b = [(.866, .0290), (.872, .0335), (.880, .0335), (.884, .0300), (.900, .0330), (.918, .0420), (.930, .0520), (.934, .0590), (.946, .0615), (.956, .0600), (.960, .0560), (.972, .0640), (.984, .0700), (.996, .0700), (1.004, .0665)]
    out.append(lathe(b, 24, name='collar', mat='gold', sharp=30, caps=''))
    c = [(1.2960, .0665), (1.304, .0700), (1.316, .0700), (1.328, .0640), (1.344, .0560), (1.350, .0600), (1.362, .0600), (1.368, .0540), (1.376, .0400), (1.386, .0360), (1.392, .0390), (1.400, .0390), (1.406, .0330)]
    out.append(lathe(c, 24, name='collar', mat='gold', sharp=30, caps=''))
    # pinnacle: fluted spire with crockets on four ridges, gablets round its foot, a finial that is still a weapon
    out.append(spike([(1.398, .0310), (1.410, .0345), (1.422, .0335), (1.430, .0275), (1.500, .0130), (1.519, .0088), (1.525, .0140), (1.533, .0140), (1.539, .0090), (1.580, 0)], 8, flute=.10, name='spire', mat='iron', sharp=18).xf(basis([0, 1, 0], [0, 0, -1])))
    gab = slab([(-.0145, 1.386), (.0145, 1.386), (.0145, 1.402), (.0035, 1.436), (0, 1.446), (-.0035, 1.436), (-.0145, 1.402)], [(0, .0012), (.0022, .0036)], name='gable', mat='gold', share='gable', wall_cut=60)
    for i in range(4):
        a = i * TAU / 4; d = A3(math.sin(a), 0, math.cos(a)); out.append(gab.copy().move(z=.0315).xf(rotY(a))); a += TAU / 8; d = A3(math.sin(a), 0, math.cos(a))
        for y, r, L, q in ((1.436, .0245, .030, .0058), (1.462, .0190, .025, .0050), (1.487, .0140, .020, .0042)): out.append(horn(d * r + A3(0, y, 0), d + A3(0, .15, 0), d * .25 + A3(0, 1, 0), L, q, 4, 3, name='crocket', mat='iron', share=f'crocket{y}'))
    for i in range(8):                                                                                              # crown of thorns between the flanges, claws that close round the spire
        a = (i + .5) * TAU / 8; d = A3(math.sin(a), 0, math.cos(a)); out.append(horn(d * .0545 + A3(0, 1.345, 0), d + A3(0, .25, 0), d * .10 + A3(0, 1, 0), .074 if i != 5 else .040, .0108, 5, 4, name='thorn', mat='iron', share='thorn' if i != 5 else 'thorn_'))
    return out

HAFT = curve((-.250, .0215), (-.090, .0215), (.095, .0215), (.200, .0225), (.385, .0240), (.450, .0275), (.60, .0300), (.87, .0345))
def ring(y, r, w, mat='gold', seg=16, name='ring'):
    return lathe([(y - w, r * .90), (y - w * .80, r), (y - w * .30, r), (y - w * .15, r * 1.10), (y + w * .15, r * 1.10), (y + w * .30, r), (y + w * .80, r), (y + w, r * .90)], seg, name=name, mat=mat, sharp=32, share=f'{name}{seg}_{r:.3f}_{w:.3f}', caps='')
def haft():
    out = []
    for y0, y1, n in ((.098, .212, 3), (.392, .553, 4), (.603, .872, 5)):                                                           # octagonal iron with rune panels
        ys = np.linspace(y0, y1, n); r = HAFT(ys)
        for j in range(8):
            a0, a1 = (j - .5) * TAU / 8, (j + .5) * TAU / 8; P = np.stack([np.stack([np.sin(a) * r, ys, np.cos(a) * r], 1) for a in (a0, a1)], 1); g = grid(P, name='haft' if j % 2 else 'panel', mat='iron', sharp=20, orient='keep', share=f'haft{n}_{j % 4 if j % 2 == 0 else 1}'); g.ang = a0 + TAU / 16; g.sheet = 'main' if j % 2 else 'runes'; out.append(g)
    for y0, y1, k in ((-.236, -.100, 'a'), (-.084, .090, 'b'), (.222, .384, 'c')):                                  # wrapped grips
        ys = np.concatenate([[y0], np.linspace(y0 + .004, y1 - .004, 8), [y1]]); r = np.interp(ys, [y0, y0 + .02, (y0 + y1) / 2, y1 - .02, y1], [.0205, .0222, .0232, .0222, .0205]); C = np.stack([0 * ys, ys, 0 * ys], 1)
        out.append(sweep(C, ngon(12)[None] * r[:, None, None], up=(0, 0, 1), name='wrap', mat='leather_black'))
    for y, r, w in ((-.092, .0262, .0100), (.0940, .0262, .0080), (.2170, .0262, .0080), (.3880, .0282, .0080)): out.append(ring(y, r, w))
    # knop: a chalice node half way up, four thorns on it
    out.append(lathe([(.544, .0300), (.548, .0345), (.555, .0345), (.558, .0315), (.565, .0420), (.573, .0480), (.583, .0480), (.591, .0420), (.598, .0315), (.601, .0345), (.608, .0345), (.612, .0300)], 16, name='knop', mat='gold', sharp=30, caps=''))
    for i in range(4): a = (i + .5) * TAU / 4; d = A3(math.sin(a), 0, math.cos(a)); out.append(horn(d * .0450 + A3(0, .578, 0), d, d + A3(0, .9, 0), .036, .0100, 5, 3, name='thorn', mat='iron', share='thorn3'))
    # langets: four iron tongues that bind the head to the haft
    for i in range(4):
        a = (i + .5) * TAU / 4 + TAU / 8 * 0; o = spline([(.0082, .880, 'c'), (-.0082, .880, 'c'), (-.0082, .720), (-.0115, .702), (-.0060, .680), (0, .640, 'c'), (.0060, .680), (.0115, .702), (.0082, .720)], 2, closed=True)
        p = slab(o, [(0, .0004), (.0018, .0030)], name='langet', mat='iron', share='langet', wall=False); p.warp(lambda V: np.stack([V[:, 0], V[:, 1], np.where(V[:, 2] > 0, V[:, 2], -.004) + HAFT(V[:, 1]) * math.cos(TAU / 16)], 1)); out.append(p.xf(rotY(a)))
        for y in (.850, .780, .710): out.append(rivet(.0042, .7, 6, 2, name='rivet', mat='gold', share='rivet').xf(place([0, y, HAFT(np.array(y)) * math.cos(TAU / 16) + .0030], [0, 0, 1])).xf(rotY(a)))
    return out

def butt():
    """a clawed iron fist behind the second hand (it grips at y -.18): starts at -.230, ends at -.305, never wider than .059, so it clears Oswald's hip in the two-handed lifts"""
    out = [lathe([(-.2300, .0195), (-.2308, .0275), (-.2330, .0300), (-.2385, .0300), (-.2410, .0268), (-.2450, .0345), (-.2530, .0425), (-.2640, .0452), (-.2750, .0418), (-.2820, .0335), (-.2840, .0350), (-.2885, .0350), (-.2905, .0310), (-.2898, .0150)][::-1], 16, name='butt', mat='iron', sharp=30, caps='')]
    out.append(spike([(.2880, .0318), (.2912, .0318), (.2972, .0180), (.3050, 0)], 8, flute=.10, name='butt', mat='iron', sharp=18).xf(basis([0, -1, 0], [0, 0, 1])))
    for i in range(8):                                                                                              # claws that hook over the knob, one is snapped off, studs between them
        a = (i + .5) * TAU / 8; d = A3(math.sin(a), 0, math.cos(a)); out.append(horn(d * .0300 + A3(0, -.2600, 0), d + A3(0, -.10, 0), d * .20 + A3(0, -1, 0), .0465 if i != 2 else .0330, .0122, 5, 4, name='thorn', mat='gold', share='thorn2' if i != 2 else 'thorn2_'))
        out.append(rivet(.0040, .7, 6, 2, name='rivet', mat='gold', share='rivet').xf(place([0, -.2490, .0382], [0, 1, 1])).xf(rotY(i * TAU / 8)))
    return out

def build():
    P = Prop('Mace', (2048, 2048)); P.sheets = {'main': (2048, 2048), 'runes': (2048, 256)}; P.add(*head(), *haft(), *butt()); return P

# ------------------------------------------------------------------------------------------------------------- texture
INK = ((.018, .019, .024), (.36, .37, .40)); GILT = ((.56, .335, .095), (1.0, .76, .36))
RIBS = [[(.052, 1.022), (.080, 1.004), (.104, .990), (.121, .977)], [(.052, 1.085), (.090, 1.098), (.130, 1.130), (.158, 1.156), (.176, 1.172)], [(.052, 1.210), (.082, 1.222), (.112, 1.250), (.138, 1.281), (.153, 1.300)]]
def molten(q):
    """slow metal in a furnace: temperature from a warped flow, slag floating on it, bright threads where it tears. returns emission (0..1), relief"""
    import paint as T; F = T.F32; st = (1, .62, 1); mid = np.exp(-((q[:, 1] - 1.13) / .095) ** 2); q = q * F(1.8); w = np.stack([T.fbm(q, 17, 3, seed=15), T.fbm(q, 13, 3, seed=25), T.fbm(q, 17, 3, seed=35)], 1); q2 = (q + w * .016).astype(F)
    n = T.fbm(q2, 30, 5, .58, seed=14, stretch=st); slag = T.sstep(.02, .30, T.fbm(q2 + 3, 36, 5, .60, seed=19, stretch=st) - .10 * mid); wd = .035 + .055 * T.sstep(-.3, .4, T.fbm(q, 55, 2, seed=20)); thr = T.sstep(wd, .0, np.abs(T.fbm(q2 + 7, 27, 4, .55, seed=16, stretch=st))); fine = T.sstep(.07, .0, np.abs(T.fbm(q2 + 9, 75, 3, .55, seed=18, stretch=st))); t = .25 + .60 * n + .27 * mid; t = t * (1 - .88 * slag) + thr * (.42 + .30 * mid) * (1 - .35 * slag) + fine * .16 * slag; t = np.clip(t, 0, 1.12)
    ramp = np.array([(.010, .0010, .0000), (.120, .0100, .0004), (.420, .0700, .0040), (.760, .2450, .0220), (1.0, .5200, .1000), (1.0, .7400, .3000)], F); x = np.array([0, .20, .45, .72, .95, 1.12], F); return np.stack([np.interp(t, x, ramp[:, k]) for k in range(3)], 1).astype(F), slag * .0014 + n * .0004 - thr * .0005

def paint(c, sheet):
    import paint as T, glyphs; F = T.F32; P = c.P; x, y, z = P.T; r = np.hypot(x, z); th = np.arctan2(x, z); parts = c.prop.parts; ang = np.array([getattr(p, 'ang', 0.0) for p in parts])[c.part]; allm = np.ones(c.n, bool)
    if sheet == 'runes':                                                        # engraved, burning text on four faces of the haft
        T.metal(c, allm, *INK, rough=.42, worn_rough=.28, wear=.0010, mottle=.5, pits=.8, rust=.1, seed=2); u = x * np.cos(ang) - z * np.sin(ang); d = np.full(c.n, .03, F); h, w, pitch = .0135, .0140, .0345
        for k, seq in ((0, [11, 3, 7, 14, 1, 5, 9, 2, 12, 6, 0, 4, 13, 10]), (2, [6, 12, 0, 9, 4, 1, 15, 3, 10, 7, 13, 5, 2, 8])):
            m = np.abs(np.round(ang / (TAU / 8)).astype(int) % 4 - k) < .5; ls = []
            for y0, n in ((.1100, 3), (.4040, 4), (.6180, 7)): ls += glyphs.line(seq[:n], h, w, pitch, start=y0)[0]; seq = seq[n:]
            d[m] = c.strokes(m, np.stack([u[m], y[m]], 1), ls)
        e = np.abs(u) - (HAFT(y) * math.sin(TAU / 16) - .0016); fr = np.abs(np.abs(u) - (HAFT(y) * math.sin(TAU / 16) - .0020)); c.put(allm, GILT[0], .38, 1, k=T.groove(fr, .00045) * T.sstep(-.3, .3, T.fbm(P, 90, 3, seed=8) + .25)); c.h -= T.groove(fr, .0006, .6) * .0003
        c.put(allm, (.02, .012, .004), .6, .4, k=T.groove(d, .0011)); c.h -= T.groove(d, .0011, .6) * .0007; rim = T.groove(np.abs(d - .0014), .0004, .8); c.put(allm, GILT[1], .3, 1, k=rim * .6); n = T.fbm(P, 45, 3, seed=6); core = T.groove(d, .00078, .45); halo = np.exp(-(d / .0030) ** 1.15)
        side_ = np.round(ang / (TAU / 8)).astype(int) % 8; own = np.zeros(c.n, F)
        for y0, y1 in ((.1100, .25), (.4040, .58), (.6180, .90)): s_ = (y > y0 - .012) & (y < y1); g_ = np.floor((y[s_] - y0 + (pitch - w) / 2) / pitch); own[s_] = np.modf(np.abs(np.sin(g_ * 12.9898 + side_[s_] * 78.233 + y0 * 311)) * 43758.5453)[0]
        fl = (.20 + .80 * own ** 1.4) * (.34 + .66 * T.sstep(.10, .86, y)) * np.clip(1 + .45 * n, .5, 1.4); c.glow = ((np.array([1.0, .44, .085], F) * core[:, None] + np.array([.80, .24, .022], F) * (halo * .20)[:, None]) * fl[:, None]).astype(F); return T.finish(c, 'mace_runes', 'mace_runes', glow='gold', strength=3.8, extras=dict(chrome=.8, detail=.15))
    # ---- black iron, forged thick, edges beaten bright
    iron = c.sel('iron'); T.metal(c, iron, *INK, rough=.44, worn_rough=.27, wear=.0015, chips=.8, mottle=.55, pits=1.0, scr=1.3, dirt=.9, rust=.22, seed=1, hammer=.011)
    for k in (0, 1, 2):
        m = np.array([p.name == 'flange' and getattr(p, 'kind', -1) == k for p in parts])[c.part]; q = np.stack([r[m], y[m]], 1).astype(F); O = flange_outline(k); d = c.strokes(m, q, [np.concatenate([O, O[:1]])], cap=.034); H = np.array(HOLE); dh = c.strokes(m, q, [np.concatenate([H, H[:1]])], cap=.02); side = np.abs(c.N[m] @ np.array([0, 1, 0])) ; n = T.fbm(P[m], 80, 4, seed=5); flat = T.sstep(.0092, .0098, d) * T.sstep(.0040, .0046, dh)
        ch = (d < .0095) * 1.0; c.put(m, np.array([.075, .078, .086], F) * (1 + .5 * n)[:, None], .33, 1, k=ch * .55)                                                             # ground bevels
        rib = np.min([c.strokes(m, q, [spline(R_, 6)], cap=.02) for R_ in RIBS], 0); taper = T.sstep(.0165, .0215, d) * T.sstep(.0075, .0105, dh); prof = np.sqrt(np.maximum(1 - (rib / .0036) ** 2, 0)) * taper; c.h[m] += prof * .0018
        rel = T.sample(T.lib('panel')[0], q[:, 0] / .085 + .28, q[:, 1] / .085); field = T.sstep(.0190, .0205, d) * T.sstep(.0085, .0098, dh) * T.sstep(.0050, .0060, rib) * T.sstep(.058, .066, q[:, 0]); R1 = T.sstep(.10, .55, rel) * field; c.h[m] += R1 * .00055 - field * .00030; c.put(m, (.006, .0055, .006), .70, .55, k=field * (1 - R1) * .85); c.put(m, (.085, .088, .098), .34, 1, k=R1 * .55)
        leaf_ = T.sstep(-.05, .30, n + T.fbm(P[m], 420, 2, seed=15) * .35 + .20 - T.sstep(.10, .16, q[:, 0]) * .28)                                                                # gilding, lost towards the edges
        for lo, hi, dep in ((.0122, .0150, .00045), (.0170, .0178, .00030)): b = T.sstep(lo - .0003, lo + .0002, d) * T.sstep(hi + .0003, hi - .0002, d) * T.sstep(.0052, .0060, dh); c.h[m] -= b * dep; c.put(m, (.012, .009, .006), .6, .6, k=b * .8); c.put(m, np.array(GILT[0], F) * (1 + .3 * n)[:, None], .33, 1, k=b * leaf_)
        c.put(m, np.array(GILT[0], F) * (1 + .3 * n)[:, None], .30, 1, k=np.clip(T.sstep(.0008, .0, np.abs(rib - .0046)) * taper + R1 * T.sstep(.55, .85, rel) * .6, 0, 1) * leaf_); bh = T.sstep(.0062, .0056, dh) * (dh < .02); c.put(m, np.array(GILT[0], F), .32, 1, k=bh * leaf_ * .9)
    bev = c.sel('flange') & (c.dcvx < .008); cut = c.scratches(520, .014, seed=21, width=.0022, where=bev)[iron]; c.h[iron] -= cut * .00075; c.put(iron, (.34, .345, .36), .26, 1, k=cut * .55)
    # ---- langets, haft, spire: gold lines let into the iron
    m = c.sel('langet'); o = np.array([(.0082, .880), (-.0082, .880), (-.0082, .720), (-.0115, .702), (-.0060, .680), (0, .640), (.0060, .680), (.0115, .702), (.0082, .720), (.0082, .880)]); q = c.uv[m]; d = c.strokes(m, q, [o], cap=.02); n = T.fbm(P[m], 90, 3, seed=9); b = T.groove(np.abs(d - .0032), .0006); c.h[m] -= b * .0004; c.put(m, GILT[0], .34, 1, k=b * T.sstep(-.3, .2, n))
    m = c.sel('haft'); u = np.abs(x[m] * np.cos(ang[m]) - z[m] * np.sin(ang[m])); e = np.abs(u - (HAFT(y[m]) * math.sin(TAU / 16) - .0030)); b = T.groove(e, .0005); c.h[m] -= b * .0004; c.put(m, GILT[0], .36, 1, k=b * T.sstep(-.25, .3, T.fbm(P[m], 90, 3, seed=10)))
    # ---- gilding over iron: warm, dirty, rubbed through on the high edges
    g = c.sel('gold'); T.metal(c, g, GILT[0], GILT[1], rough=.36, worn_rough=.22, wear=.0011, chips=.3, mottle=.38, pits=.5, scr=1.0, dirt=1.6, rust=0, seed=4); q = P[g]; bare = T.sstep(.30, .55, T.fbm(q, 55, 5, .6, seed=11) + .30 * T.edge_wear(c, g, .0022, seed=12)) * .85; c.put(g, np.array([.055, .052, .055], F) * (1 + .5 * T.fbm(q, 300, 3, seed=13))[:, None], .48, 1, k=bare)
    m = c.sel('collar'); a, yy = th[m], y[m]; band = lambda lo, hi, w=.0006: T.sstep(lo - w, lo + w, yy) * T.sstep(hi + w, hi - w, yy)
    gd = np.abs(np.cos(a * 10)); c.h[m] += gd ** .55 * band(.886, .929, .002) * .0030; c.put(m, T.DIRT, .8, .3, k=T.sstep(.42, .10, gd) * band(.888, .928) * .85); c.put(m, GILT[1], .22, 1, k=T.sstep(.93, .995, gd) * band(.890, .926) * .45)                                      # gadroons on the bell
    c.h[m] += np.sqrt(np.maximum(1 - (((a / TAU * 56) % 1 - .5) * 2.3) ** 2 - ((yy - .945) / .0085) ** 2 * .9, 0)) * .0016 * band(.936, .954)                                      # pearls
    for lo, hi in ((.9845, .9955), (1.3045, 1.3155)): t = (yy - lo) / (hi - lo); rel = T.ornament('gothic', a * .0700, t, hi - lo); c.h[m] += (rel - .5) * .0008 * band(lo, hi, .0002); c.put(m, T.DIRT, .8, .3, k=T.sstep(.35, .1, rel) * band(lo, hi, .0002) * .9)
    c.h[m] += np.abs(np.cos(a * 8)) ** .6 * band(1.330, 1.346, .001) * .0010
    rr = r[m]; up_ = (yy > 1.3625) & (yy < 1.3865); t = np.clip((rr - .0400) / .0190, 0, 1); pp = np.abs((a / TAU * 16) % 1 - .5) * 2; pd = ((1 - t ** 2.6) - pp) * .0100; pet = T.sstep(-.0002, .0009, pd) * up_; c.h[m] += pet * (.0016 + .0016 * np.sqrt(np.maximum(1 - (pp / np.maximum(1 - t ** 2.6, .05)) ** 2, 0))) - (np.abs(pp) < .10) * pet * .0008
    c.put(m, T.DIRT, .8, .3, k=np.clip(1 - T.sstep(-.0003, .0012, pd), 0, 1) * up_ * .88); c.put(m, GILT[1], .24, 1, k=np.exp(-((pd - .0016) / .0007) ** 2) * up_ * .5)
    cb = np.abs(np.sin(a * 26 + (yy - 1.356) * 330)); kb = band(1.3508, 1.3612, .0004); c.h[m] += cb ** .6 * kb * .0022; c.put(m, T.DIRT, .8, .3, k=T.sstep(.45, .12, cb) * kb * .85); c.put(m, GILT[1], .24, 1, k=T.sstep(.92, 1.0, cb) * kb * .5)
    m = c.sel('gable'); q = c.uv[m]; go = [(-.0145, 1.386), (.0145, 1.386), (.0145, 1.402), (.0035, 1.436), (0, 1.446), (-.0035, 1.436), (-.0145, 1.402)]; d = -T.shape(c, m, q, go); fr = T.sstep(.0030, .0036, d); tre = np.min([np.hypot(q[:, 0] - a_, q[:, 1] - b_) - .0030 for a_, b_ in ((0, 1.4185), (.0036, 1.4125), (-.0036, 1.4125))] + [np.maximum(np.abs(q[:, 0]) - .0011, np.abs(q[:, 1] - 1.404) - .0085)], 0); on_ = T.sstep(.0004, -.0004, tre)
    c.h[m] += -fr * .0014 + fr * on_ * .0014; c.put(m, (.007, .005, .0035), .85, 0, k=fr * (1 - on_) * .94); c.put(m, GILT[1], .24, 1, k=np.exp(-((d - .0022) / .0007) ** 2) * .55)
    m = c.sel('knop'); a, yy = th[m], y[m]; gd = np.abs(np.cos(a * 8 + (yy - .578) * 60)); bk = T.sstep(.561, .567, yy) * T.sstep(.595, .589, yy); c.h[m] += gd ** .55 * bk * .0030; c.put(m, T.DIRT, .8, .3, k=T.sstep(.42, .10, gd) * bk * .85); c.put(m, GILT[1], .22, 1, k=T.sstep(.93, .995, gd) * bk * .45)
    m = c.sel('ring'); rmax = r[m]; rope = np.sin(th[m] * 22 + (y[m] * 1200)); c.h[m] += rope * .0004 * T.sstep(.0268, .0276, rmax)
    m = c.sel('cage'); q = c.uv[m]; hl = np.array(spline([(.0098, 1.040, 'c'), (.0098, 1.150), (.0098, 1.212), (.0070, 1.236), (.0, 1.258, 'c'), (-.0070, 1.236), (-.0098, 1.212), (-.0098, 1.150), (-.0098, 1.040, 'c'), (0, 1.024, 'c')], 2, closed=True)); d = c.strokes(m, q, [np.concatenate([hl, hl[:1]]), T.np.array([[-.02, 1.282], [.02, 1.282]])], cap=.02); b = T.groove(np.abs(d - .0062), .0006); c.h[m] -= b * .0005; c.put(m, T.DIRT, .8, .3, k=b * .8)
    # ---- wrapped grips: broad leather strip wound over itself, thin cord across it
    m = c.sel('wrap'); T.leather(c, m, (.014, .010, .008), (.085, .060, .042), rough=.52, grain=.0015, seed=6); t = (y[m] / .0230 + th[m] / TAU) % 1.0; step = T.sstep(0, .05, t) * (1 - t) ** .6; c.h[m] += step * .0026; c.col[m] *= (.18 + .82 * T.sstep(.0, .10, t) * T.sstep(1.0, .80, t))[:, None]; c.put(m, (.150, .112, .080), .5, 0, k=np.exp(-((t - .105) / .038) ** 2) * (.55 + .35 * T.fbm(P[m], 120, 3, seed=9))); s2 = np.abs((y[m] / .0460 - th[m] / TAU) % 1.0 - .5) * .0460; cord = np.sqrt(np.maximum(1 - (s2 / .0016) ** 2, 0)); tw = np.sin((th[m] * 30 + y[m] * 900)); k = (s2 < .0016) * 1.0; c.put(m, np.array([.10, .082, .058], F) * (.75 + .25 * tw)[:, None], .8, 0, k=k); c.h[m] += cord * .0020 + k * tw * .00022
    # ---- the heart, and its light on everything around it
    lit = c.glowlight('heart'); m = c.sel('heart'); em, hh = molten(P[m]); c.put(m, (.030, .014, .007), .55, .1); c.h[m] += hh
    c.glow = (np.array([.62, .22, .028], F) * (lit * .42)[:, None] * np.clip(c.col / .25, .25, 1.6)).astype(F); c.glow[m] = em; return T.finish(c, 'mace', 'mace', glow='gold', strength=3.8, round_=np.where(c.sel('flange', 'spire', 'butt'), .0016, .0010).astype(F), extras=dict(chrome=1.0, detail=.15))

if __name__ == '__main__':
    new_scene(); P = build(); P.report(); o = make_object(P); empty('Mace_base', (0, .10, 0), o); empty('Mace_tip', (0, YC, 0), o); bpy.ops.wm.save_as_mainfile(filepath=os.path.join(SCRATCH, 'mace.blend'))
