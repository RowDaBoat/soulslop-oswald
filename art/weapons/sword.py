"""The knight's sword: a worn late-15th-century arming sword. blender -b --factory-startup -P art/weapons/sword.py -- [--quick]"""
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from forge import *

Y0, YT = .086, .920                                                             # blade root (inside the guard) and point
W = curve((.080, .0288), (.118, .0288), (.30, .0268), (.50, .0236), (.66, .0200), (.78, .0156), (.86, .0106), (.90, .0055), (YT, .0))
RIDGE = curve((.080, .0150), (.118, .0142), (.50, .0116), (.60, .0090), (.715, .0), (YT, .0))          # flats narrow and meet in one mid-ridge
LIP = curve((.080, .0092), (.50, .0078), (.585, .0062), (.622, .0), (YT, .0))
TH = curve((.080, .0045), (.118, .0043), (.40, .0037), (.62, .0033), (.72, .0034), (.82, .0026), (.90, .0013), (YT, .0003))
DEEP = curve((.080, .0025), (.45, .0021), (.57, .0016), (.622, .0), (YT, .0))
EDGE = curve((.080, .0030), (.108, .0030), (.122, .0022), (.138, .0011), (.156, .0005), (.60, .0004), (YT, .0001))
#        y      half width, depth, side, bend
NICKS = [(.262, .0042, .0031, 1, .0010), (.405, .0032, .0021, 1, 0), (.548, .0058, .0045, 1, -.0012), (.742, .0036, .0023, 1, 0), (.352, .0048, .0035, -1, .0011), (.601, .0030, .0020, -1, -.0006), (.697, .0044, .0030, -1, .0008)]
SMALL = [(.291, 1, .0014), (.318, 1, .0009), (.452, 1, .0011), (.497, 1, .0008), (.641, 1, .0015), (.671, 1, .0009), (.803, 1, .0010), (.205, -1, .0013), (.247, -1, .0008), (.421, -1, .0010), (.468, -1, .0013), (.523, -1, .0009), (.655, -1, .0009), (.770, -1, .0012), (.812, -1, .0010)]     # y, side, depth: painted

def blade():
    ys = [.080, .108, .120, .132, .145, .160, .21, .305, .455, .50, .575, .590, .611, .622, .66, .715, .78, .84, .87, .895, .911, YT]
    for y, a, b, s, c in NICKS: ys += [y - a, y - a * .25, y + a * .3, y + a]
    ys = np.array(sorted(ys)); ys = ys[np.concatenate([[True], np.diff(ys) > .0006])]; n = len(ys); w, r, f, t, d, e = [g(ys) for g in (W, RIDGE, LIP, TH, DEEP, EDGE)]; fi = f * .66
    xr, xl, zb = w.copy(), w.copy(), np.zeros((2, n))
    for y, a, b, s, c in NICKS:
        k = np.interp(ys, [y - a, y - a * .25, y + a * .3, y + a], [0, 1, .8, 0], left=0, right=0)
        if s > 0: xr -= b * k; zb[0] += c * k
        else: xl -= b * k; zb[1] += c * k
    parts = []
    for sg in (1, -1):
        X = np.stack([-xl, -(r + (w - r) * .52), -r, -f, -fi, fi, f, r, r + (w - r) * .52, xr], 1); zm = e + (t - e) * .40
        Z = np.stack([e + sg * zb[1], zm, t, t - .0001, t - d, t - d, t - .0001, t, zm, e + sg * zb[0]], 1)
        P = np.stack([X, np.repeat(ys[:, None], 10, 1), Z * sg], -1); uv = P[..., :2].copy()
        if sg < 0: P, uv = P[:, ::-1], uv[:, ::-1] * [-1, 1] + [.1, 0]
        a = grid(P[:, :5], uv=uv[:, :5], name='blade', mat='steel', sharp=9, orient='keep'); b = grid(P[:, 5:], uv=uv[:, 5:], name='blade', mat='steel', sharp=9, orient='keep')
        m = ys <= .6221; c = grid(P[m][:, 4:6], uv=uv[m][:, 4:6], name='fuller', mat='steel', sharp=30, orient='keep'); c.sheet = 'runes'; parts += [merge([a, b]), c]
    # blunt ricasso and edge strip
    for s, x, z in ((1, xr, zb[0]), (-1, xl, zb[1])):
        P = np.stack([np.stack([s * x, ys, e * q * s + z], 1) for q in (1, -1)], 1); parts.append(grid(P, name='edge', mat='steel', sharp=20, orient='keep'))
    return parts

def guard():
    out = []; G = .079
    b = [rrect(2 * w, 2 * d, .0035) for w, d in ((.0135, .0100), (.0170, .0128), (.0170, .0128), (.0140, .0100))]; ys = [.0660, .0695, .0880, .0925]
    out.append(sweep(np.array([[0, y, 0] for y in ys]), np.array(b)[:, :, ::1], up=(0, 0, 1), caps='ab', name='block', mat='dark'))
    lan = spline([(.0122, .088, 'c'), (.0122, .1000), (.0085, .1080), (.0, .1260, 'c'), (-.0085, .1080), (-.0122, .1000), (-.0122, .088, 'c')], 4, closed=True); out.append(slab(lan, [(0, .0052), (.0022, .0074)], name='langet', mat='dark'))
    sun = lathe([(0, .0080), (.0012, .0080), (.0016, .0068), (.0010, .0056), (.0026, .0040), (.0032, 0)], 12, name='roundel', mat='brass', caps='')
    for sg in (1, -1): out.append(sun.copy(place([0, .0790, .0125 * sg], [0, 0, sg], up=(0, 1, 0)) @ np.array([[1, 0, 0, 0], [0, 0, -1, 0], [0, 1, 0, 0], [0, 0, 0, 1.]]), share='roundel'))
    spine = lambda x: np.stack([x, G + .030 * (np.abs(x) / .115) ** 2.3, 0 * x], -1)
    for s in (1, -1):
        # collar, wreathed arm, collar
        x = s * np.concatenate([np.linspace(.0150, .0285, 6), np.linspace(.0290, .0790, 15), [.0800, .0815, .0850, .0868]]); m = len(x)
        r = np.concatenate([[.0088, .0092, .0098, .0098, .0086, .0072], np.linspace(.0070, .0056, 15), [.0066, .0084, .0084, .0066]]); tw = np.concatenate([[0] * 6, np.linspace(0, TAU * .75, 15), [TAU * .75] * 4]) * s
        sec = ngon(8, 1, .5); sq = np.sign(ngon(4, 1, .5)); sq = np.array([[1, .72], [.72, 1], [-.72, 1], [-1, .72], [-1, -.72], [-.72, -1], [.72, -1], [1, -.72]]) * .92
        S = np.stack([sec * 1.0 if (i < 6 or i > 20) else sq for i in range(m)]) * r[:, None, None]; out.append(sweep(spine(x), S, up=(0, 0, 1), twist=tw, name='quillon', mat='dark', sharp=28))
        # terminal: a cusped leaf curling towards the point
        leaf = np.array(spline([(.000, -.0046, 'c'), (.0060, -.0070), (.0120, -.0118), (.0165, -.0128, 'c'), (.0172, -.0070), (.0215, -.0030), (.0300, .0010, 'c'), (.0225, .0040), (.0180, .0085), (.0200, .0165, 'c'), (.0120, .0135), (.0060, .0078), (.000, .0046, 'c')], 2, closed=True))
        T = unit(spine(np.array(s * .087)) - spine(np.array(s * .083)))[:2]; R = np.array([[T[0], -T[1] * s, 0], [T[1], T[0] * s, 0], [0, 0, 1]]); M = np.eye(4); M[:3, :3] = R; M[:3, 3] = spine(np.array(s * .0862))
        out.append(slab(leaf, [(0, .0020), (.0021, .0056)], name='terminal', mat='dark', wall_cut=35).xf(M))
        out[-1].share = 'terminal'
    return out

def grip():
    out = []; ov = lambda n: ngon(n, 1, 0)
    ry = curve((-.106, .0135), (-.085, .0142), (-.045, .0162), (-.010, .0172), (.030, .0165), (.060, .0158), (.067, .0160)); ys = []; rs = []
    def ring(y, h, w): ys.extend([y - w, y - w * .55, y + w * .55, y + w]); rs.extend([0, h, h, 0])
    for y in np.linspace(-.100, .062, 9): ys.append(y); rs.append(0)
    ring(-.0560, .0011, .0030); ring(.0080, .0012, .0034); ring(-.092, .0010, .0028); ring(.055, .0010, .0028)
    o = np.argsort(ys); ys, rs = np.array(ys)[o], np.array(rs)[o]; r = ry(ys) + rs; C = np.stack([0 * ys, ys, 0 * ys], 1); S = ov(14)[None] * np.stack([r, r * .80], 1)[:, None]
    out.append(sweep(C, S, up=(0, 0, 1), name='grip', mat='leather'))
    for y0, y1, r0 in ((.0610, .0668, .0176), (-.1062, -.1000, .0152)):                                                    # steel ferrules
        yy = np.array([y0, y0 + .0008, (y0 + y1) / 2, y1 - .0008, y1]); q = np.array([.94, 1, 1.05, 1, .94]) * r0; out.append(sweep(np.stack([0 * yy, yy, 0 * yy], 1), ov(14)[None] * np.stack([q, q * .83], 1)[:, None], up=(0, 0, 1), name='ferrule', mat='dark', caps='ab'))
    return out

def pommel():
    f = lambda th, y, r: 1 - .075 * (np.cos(th * 8) < 0) * smooth(-.110, -.118, y) * smooth(-.1565, -.150, y)
    p = lathe([(-.1055, .0128), (-.1085, .0142), (-.1115, .0142), (-.1130, .0118), (-.1200, .0150), (-.1300, .0196), (-.1400, .0226), (-.1480, .0218), (-.1540, .0168), (-.1572, .0120), (-.1580, .0072), (-.1625, .0066), (-.1640, .0040)][::-1], 16, mod=f, name='pommel', mat='dark', sharp=16); p.V[:, 2] *= .88; return [p]

def build():
    P = Prop('Sword', (2048, 1024)); P.sheets = {'main': (2048, 1024), 'runes': (2048, 128)}; P.add(*blade()); P.add(*guard(), density=1.7); P.add(*grip(), density=1.5); P.add(*pommel(), density=1.6); return P

# ------------------------------------------------------------------------------------------------------------- texture
def paint(c, sheet):
    import paint as T, glyphs; F = T.F32; P = c.P; x, y = P[:, 0], P[:, 1]; Yax = (0, 1, 0); Xax = (1, 0, 0)
    bl = c.sel('blade', 'edge', 'fuller'); fu = c.sel('fuller')
    if fu.any(): T.metal(c, fu, (.285, .300, .330), (.60, .615, .64), rough=.38, worn_rough=.24, wear=.0008, chips=.35, mottle=.17, pits=.15, scr=1.2, dirt=.40, rust=.06, along=Yax, seed=1)
    if sheet == 'main':
        # blade: layers of a used blade, everything down to single texels so that it stays crisp in a close-up
        b = c.sel('blade', 'edge'); q = P[b]; ax = np.abs(q[:, 0]); yb = q[:, 1]; rid = RIDGE(yb).astype(F); wid = W(yb).astype(F); lip = LIP(yb).astype(F); start = T.sstep(.112, .158, yb); bev = T.sstep(-.0002, .0006, ax - rid) * start * T.sstep(.915, .880, yb)
        lo, mid = T.fbm(q, 9, 3, seed=1), T.fbm(q, 70, 4, .6, seed=2); sd_ = np.sign(q[:, 0]); qr = np.stack([q[:, 0] * .97 + yb * .24 * sd_, yb * .97 - q[:, 0] * .24 * sd_, q[:, 2]], 1).astype(F)
        satin = .62 * T.fbm(q, 1.0, 2, .8, seed=3, stretch=(1150, 13, 300)) + .50 * T.fbm(q, 1.0, 2, .7, seed=4, stretch=(360, 5, 200)); hone = .52 * T.fbm(qr, 1.0, 2, .8, seed=5, stretch=(85, 1250, 85)) + .13 * T.fbm(qr, 1.0, 2, .7, seed=6, stretch=(60, 420, 60)) + .16 * T.fbm(q, 1.0, 2, .8, seed=7, stretch=(1150, 13, 300)); ln = T.lerp(satin, hone, bev)      # along the flats, across the bevels
        c.put(b, np.array([.300, .315, .345], F) * (1 + .12 * lo + .06 * mid + .19 * ln)[:, None] * (1 + .34 * bev)[:, None], np.clip(.335 - .050 * bev + .05 * lo + .03 * mid + .11 * ln, .16, .8), 1, ln * .000010)
        # old corrosion: a faint halo, then a skin that dissolves into dots at its border, black in the middle
        M = T.fbm(q, 16, 5, .62, seed=12, stretch=(1.6, .55, 1)) + .26 * T.sstep(.36, .10, yb) + .16 * np.exp(-((ax - lip) / .0030) ** 2) * (yb < .62) - .50 * bev * T.sstep(.0, .55, (ax - rid) / np.maximum(wid - rid, 1e-4)) - .13; dots = T.fbm(q, 640, 3, .75, seed=13); t_ = M + .34 * dots
        halo = T.sstep(.00, .34, M); skin = T.sstep(.175, .245, t_); core = T.sstep(.40, .48, t_ + .10 * T.fbm(q, 210, 2, seed=14)); warm = T.sstep(-.25, .35, T.fbm(q, 34, 3, seed=15))
        c.put(b, np.array([.205, .200, .200], F), .42, 1, k=halo * .38); c.put(b, (np.array([.092, .096, .106], F) * (1 - warm)[:, None] + np.array([.128, .098, .074], F) * warm[:, None]) * (1 + .40 * T.fbm(q, 260, 3, seed=16))[:, None], .52 + .08 * dots, 1, -.000012 + .000010 * dots, k=skin * .80); c.put(b, (.034, .030, .028), .66, .75, -.000028, k=core * .72)
        d1, _, idc = T.cells(c.uv[b], 1 / .0021, seed=17); pit = T.sstep(.27, .12, d1 / (.45 + .9 * np.modf(idc * 7.31)[0])) * (idc > .70) * T.sstep(-.10, .22, M + .30 * T.fbm(q, 48, 3, seed=18)); c.put(b, (.028, .024, .022), .70, .6, -.000075, k=pit * .85)
        # marks: strokes of the stone along the blade, hairlines, old cuts gone dark, fresh cuts with a real groove
        flat = c.sel('blade'); f1, f2, f3, f4 = [c.scratches(n_, L_, seed=sd, width=w_, where=flat, along=al, spread=sp)[b] for n_, L_, sd, w_, al, sp in ((130, .040, 71, .0004, Yax, .09), (420, .010, 72, .0004, None, 3.2), (46, .013, 73, .0006, Xax, .8), (30, .015, 74, .0009, Xax, .50))]
        c.put(b, (.58, .59, .62), .23, 1, -.000014, k=f1 * .42); c.put(b, (.60, .61, .64), .24, 1, -.000012, k=f2 * .36); c.put(b, (.055, .050, .048), .60, .9, -.000030, k=f3 * .60); c.h[b] -= f4 * .000085; c.put(b, (.74, .745, .76), .19, 1, k=T.sstep(.25, .8, f4) * .80)
        # rubbed lips of the fuller, nicked edge, grime that creeps out from under the guard
        ll = T.groove(np.abs(ax - lip - .0003), .00042) * (yb < .612) * T.sstep(-.55, .15, T.fbm(q, 42, 4, seed=19) + .35 * dots); c.put(b, (.66, .67, .69), .21, 1, k=ll * .85)
        ne = T.edge_wear(c, b, .0011, seed=31, chips=.6, amin=8) * T.sstep(.004, .0005, wid - ax); c.put(b, (.80, .80, .80), .17, 1, k=ne); k = bev
        cr = (.137 - yb) / .034 + .85 * T.fbm(q, 55, 4, .6, seed=20, stretch=(1, .6, 1)) + .30 * dots; c.put(b, (.110, .100, .092), .50, 1, k=T.sstep(.05, .60, cr) * .45); c.put(b, np.array([.022, .0165, .0125], F) * (1 + .5 * dots)[:, None], .74, .45, .000010, k=T.sstep(.55, .70, cr) * .78)
        # the whetted edge: a second, steeper bevel, never quite straight, bright from the stone
        wv = .0058 + .0013 * T.fbm(q * [0, 1, 0], 14, 3, seed=14) + .0004 * T.fbm(q, 160, 2, seed=15); wv = wv * start; ed = np.maximum(wv - (wid - ax), 0); k2 = T.sstep(.0, .0004, ed) * T.sstep(.905, .880, q[:, 1]); fine = T.fbm(q @ np.array([[.94, .34, 0], [-.34, .94, 0], [0, 0, 1]]), 1.0, 2, .6, seed=16, stretch=(2200, 90, 90)); c.h[b] -= ed * .075 * k2; c.put(b, np.array([.63, .645, .67], F) * (1 + .10 * fine)[:, None], .25 + .04 * fine, 1, k=k2 * (.90 - .35 * T.sstep(.1, .6, T.fbm(q, 40, 4, seed=18)))); c.put(b, (.12, .122, .13), .5, 1, k=T.groove(np.abs(wv - (wid - ax)), .00022) * start * .45)
        wall = (ax < lip - .0002) & (q[:, 1] < .625); c.put(b, T.DIRT * 1.6, .7, .5, k=wall * .35); c.ao[b] = 1 - .45 * wall
        for yn, sd, dp in SMALL: dd = np.hypot((q[:, 1] - yn) * .75, wid - q[:, 0] * sd - .0003); r_ = dp * (1.15 + .5 * T.fbm(q[:, :] , 700, 2, seed=5)); kk = T.sstep(r_, r_ * .45, dd); c.h[b] -= kk * dp * .30; c.put(b, (.62, .62, .64), .28, 1, k=kk * .6)
    if sheet == 'runes':                                                        # floor of the fuller: dark steel, engraved text with a halo
        seq = [1, 6, 3, 11, 8, 2, 14, 4, 9, 13, 5, 0, 15, 7, 10, 12]; f = np.ones(c.n, bool); lines, end = glyphs.line(seq, .0068, .0082, .0268, start=.146); d = np.full(c.n, .03, F); up = P[:, 2] > 0; sg = np.where(up, 1, -1).astype(F); d = c.strokes(f, np.stack([x * sg, y], 1), lines)
        c.put(f, (.105, .110, .125), .42, 1, k=np.full(c.n, .75, F)); g = T.groove(d, .00058); c.put(f, (.03, .035, .045), .5, .6, k=g); c.h -= T.groove(d, .0008, .6) * .00045; rim = T.groove(np.abs(d - .0010), .0004, .8); c.put(f, (.55, .56, .58), .22, 1, k=rim * .55)
        g_ = np.floor((y - .146 + .0093) / .0268); own = np.modf(np.abs(np.sin(g_ * 12.9898 + up * 4.1)) * 43758.5453)[0]; fl = (.30 + .70 * own ** 1.3) * (.80 + .35 * T.fbm(P, 60, 3, seed=3)); fade = T.sstep(.60, .46, y) * T.sstep(.125, .150, y); core = T.groove(d, .00046, .5); halo = np.exp(-(d / .0021) ** 1.2); seep = np.exp(-(np.abs(x) / .0050) ** 3) * (.62 + .55 * T.fbm(P, 22, 3, .6, seed=8, stretch=(2.5, .5, 1))) * fade          # the whole fuller is faintly alight
        c.glow = ((np.array([.23, .58, 1.0], F) * (core * 1.0)[:, None] + np.array([.045, .20, .52], F) * (halo * .30)[:, None]) * (fl * fade)[:, None] + np.array([.042, .125, .222], F) * (np.clip(seep, 0, 1) * .42)[:, None]).astype(F)
        return T.finish(c, 'sword_runes', 'sword_runes', glow='blue', strength=2.0, extras=dict(chrome=.8, detail=0.0))
    # guard, ferrules, pommel: dark steel with rubbed edges
    g = c.sel('dark'); T.metal(c, g, (.085, .088, .100), (.46, .465, .48), rough=.40, worn_rough=.26, wear=.0009, chips=.8, mottle=.45, pits=.8, scr=1.2, dirt=1.1, rust=.35, seed=3)
    r = c.sel('brass'); T.metal(c, r, (.42, .27, .095), (.80, .60, .27), rough=.36, worn_rough=.22, wear=.0011, chips=.4, mottle=.35, pits=.4, scr=.8, dirt=1.5, rust=0, seed=5)
    if r.any(): q = P[r]; an = np.arctan2(q[:, 1] - .079, q[:, 0]); rr = np.hypot(q[:, 1] - .079, q[:, 0]); ray = T.sstep(.1, .5, np.cos(an * 12)) * T.sstep(.0040, .0046, rr) * T.sstep(.0068, .0062, rr); c.h[r] += ray * .00030
    # grip: leather over cord, a twisted pair of wires in the valleys
    m = c.sel('grip'); T.leather(c, m, (.036, .020, .0125), (.120, .072, .043), rough=.50, grain=.0013, seed=7); q = P[m]; an = np.arctan2(q[:, 0], q[:, 2] / .8) / TAU; ph = (q[:, 1] / .0092 + an) % 1.0; e = np.abs(ph - .5) * 2; rib = np.sqrt(np.maximum(1 - np.clip(e / .80, 0, 1) ** 2, 0)); c.h[m] += rib * .00075; c.col[m] *= (.55 + .55 * rib)[:, None]
    wv = np.clip((e - .80) / .20, 0, 1); wire = wv > .02; tw = np.sin(((q[:, 1] / .0092 + an) * 1.0 + an * 38 + q[:, 1] * 260) * TAU) ; k = T.sstep(.02, .25, wv); prof = np.sqrt(np.maximum(1 - (1 - wv) ** 2, 0)); c.put(m, np.array([.34, .33, .32], F) * (.55 + .45 * tw)[:, None], .32 + .1 * tw, 1, k=k); c.h[m] += k * (prof * .00055 + tw * .00016)
    worn = np.exp(-((q[:, 1] - .0) / .045) ** 2); c.put(m, (.030, .016, .010), .36, 0, k=worn * .35 * (1 - k))
    return T.finish(c, 'sword', 'sword', round_=np.where(bl, .0004, .0011).astype(F), extras=dict(chrome=1.0, detail=.15))

if __name__ == '__main__':
    new_scene(); P = build(); P.report(); o = make_object(P); empty('Sword_base', (0, .10, 0), o); empty('Sword_tip', (0, .92, 0), o); bpy.ops.wm.save_as_mainfile(filepath=os.path.join(SCRATCH, 'sword.blend'))
