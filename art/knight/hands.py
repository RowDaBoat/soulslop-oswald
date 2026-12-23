"""Gauntlets. Built for the left hand, the right one is its mirror image.

From the cuff to the tips: three narrow lames at the wrist, one large fluted plate over the back of the hand, a knuckle plate with four domed studs and a scalloped border, three plates on every finger, four on the thumb.
The large plate lies on top of its neighbours, so both slide under it when the wrist or the fist bends. Below the steel a leather glove whose thumb grows out of the palm.
"""
from forge import *
import arms

FINGERS = dict(index=.0096, middle=.0100, ring=.0096, pinky=.0084, thumb=.0104)      # radius of the gloved finger
mm = lambda *p: np.array(p, float) / 1000

class Hand:
    """frame of the left hand: fw forward to the knuckles, la across towards the thumb, up out of its back. All of it measured from the wrist.
    The skin of the body lies 19 mm above the line of the bones at the wrist and 9 mm at the knuckles; the fingers hang 5 mm below their bones"""
    def __init__(s, B):
        s.o = arms.Hd; s.kn = [B.head(f'{q}_01_l') for q in ('index', 'middle', 'ring', 'pinky')]; s.mid = np.mean(s.kn, 0); s.fw = unit(s.mid - s.o); ac = s.kn[0] - s.kn[3]; s.la = unit(ac - s.fw * (ac @ s.fw)); s.up = np.cross(s.la, s.fw); s.up = s.up if s.up @ arms.dors > 0 else -s.up
        s.L = float((s.mid - s.o) @ s.fw); s.kx, s.ky = np.array([(k - s.o) @ s.la for k in s.kn]), np.array([(k - s.o) @ s.fw for k in s.kn]); s.near = lambda x: np.interp(x, s.kx[::-1], [3., 2, 1, 0])      # 0 index .. 3 little finger
    def at(s, x, y, z): return s.o + s.la * x + s.fw * y + s.up * z
    def xy(s, P): Q = P - s.o; return Q @ s.la, Q @ s.fw
    def line(s, dy=0.): return curve(*[(x, y + dy) for x, y in [(s.kx[3] - .018, s.ky[3] - .012), *list(zip(s.kx, s.ky))[::-1], (s.kx[0] + .018, s.ky[0] - .006)]])      # the row of the knuckles as a curve over the width
    def arch(s, r):
        """arch along the hand. b = 0 a finger's breadth behind the wrist .. 1 a finger's breadth before the knuckles. a = 0 on the back, 90 on the side of the thumb"""
        return Arch([s.at(0, -.014, -.003), s.at(0, .02, 0), s.at(0, .55 * s.L, 0), s.at(0, s.L - .010, 0), s.at(0, s.L + .014, -.004)], s.up, r, side=s.la)
    b = lambda s, y: (np.asarray(y, float) + .014) / (s.L + .028)
    def back(s): return s.arch((curve((0, .0242), (.3, .0256), (.55, .0246), (.76, .0216), (.9, .0192), (1, .0176)), curve((0, .0240), (.3, .0262), (.6, .0262), (.85, .0232), (1, .0180)), curve((0, .0262), (.2, .0312), (.45, .0398), (.7, .0462), (.85, .0478), (1, .0470)), curve((0, .0262), (.2, .0306), (.45, .0374), (.7, .0428), (.85, .0438), (1, .0428)), 2.22))
    def skin(s): k = .0022; z = lambda *p: curve(*[(x, y - k) for x, y in p]); return s.arch((z((0, .0218), (.35, .0216), (.65, .0184), (.85, .0146), (1, .0118)), z((0, .0222), (.3, .0250), (.6, .0250), (.85, .0222), (1, .0170)), z((0, .0226), (.18, .0276), (.45, .0375), (.8, .0478), (1, .0472)), z((0, .0222), (.18, .0258), (.45, .0330), (.8, .0432), (1, .0425)), 2.15))

def digit(h, d, z, L, rx, rz, sh, cap, n=2.1):
    """half pipe over one finger bone. b = 0 at its joint .. 1 at the next one. Below 0 its end runs on round the joint like a cap (cap degrees at b = -1), so that it stays under the plate before it however far the finger bends"""
    sd = np.cross(d, z)
    def S(a, b, off=0):
        a, b = np.broadcast_arrays(np.asarray(a, float), np.asarray(b, float)); t = rad(a); c, s_ = np.cos(t), np.sin(t); q = np.clip(b, 0, 1.4); R = ((np.abs(c) / val(rz, q)) ** n + (np.abs(s_) / val(rx, q)) ** n) ** (-1 / n) + off; w = rad(cap) * np.minimum(b, 0)
        return h + d * (L * np.maximum(b, 0))[..., None] + sd * (R * s_)[..., None] + (z * np.cos(w)[..., None] + d * np.sin(w)[..., None]) * (R * c - sh)[..., None]
    return S
def bone_frame(B, b): h, t = B.head(b), B.tail(b); return h, t, unit(t - h), -np.array(B.rig.data.bones[b].matrix_local.col[2][:3]), float(np.linalg.norm(t - h))

def gauntlet(B, H):
    f = lambda s: np.cos(rad(s * 360 - 180)); top = lambda s: .575 - .085 * spike(np.abs(s - .5) * 2, .10) + .05 * (1 - f(s)) / 2 + .016 * spike(np.abs(s - .5) * 2 - .36, .06)
    c = sheet('Cuff.L', arms.FT, (-180, 180), (top, .985), 'lowerarm_l', closed=True, off=lambda a, b, s, t: .0085 + .023 * smooth(.93, .56, b) ** 1.35 + .004 * smooth(.92, .985, b), shape=lambda c: .0055 * tent(c.A, 9, .08), fine=lambda c: .0036 * crest(c.A / 14.) * smooth(10, 22, np.abs(c.A)) * smooth(136, 120, np.abs(c.A)) * smooth(.006, .02, c.db0) * smooth(.90, .74, c.B), rim=(None, None, 'roll:.0034', 'roll:.0022'), imp=1.1, dens=1.15, props=dict(trim=.0080, orn='braid')); rivets(c, 'b', .0085, .03, .0027, mat='brass', lo=.18, hi=.82)
    S, W = H.back(), .0014; lat = lambda c: H.xy(c.P)[0]; fwd = lambda c: H.xy(c.P)[1]; ridges = np.array([H.kx[0], H.kx[1], H.kx[2], H.kx[3]])
    # ---- wrist: narrow lames that share the bend between forearm and hand, each a little further out than the one before
    share = lambda w: (lambda P: {'hand_l': np.full(len(P), w), 'lowerarm_l': np.full(len(P), 1 - w)}); x = lambda s: 2 * s - 1; y0, y1 = -.016, .036
    rnd = lambda t, k=.30: 1 - np.sqrt(np.clip(1 - np.clip(1 - np.minimum(t, 1 - t) / k, 0, 1) ** 2, 0, 1))
    lames('Wrist.L', S, lambda i: (lambda t: -142 + 5 * t + 9 * rnd(t), lambda t, q=(106, 104, 90)[i]: q - 10 * rnd(t)), (H.b(y0), lambda s: H.b(y1) + .012 * np.abs(x(s)) ** 2.5), 3, 'hand_l', bones=[share(w) for w in (.36, .66, .90)], off=lambda A, B, s, t: W, up=False, lift=.0006, tilt=.0021, dive=.0014, overlap=.55, shape=lambda c: .0024 * tent(c.A, 16, .10), fine=lambda c: .0008 * smooth(.0020, .0012, np.abs(c.db0 - .0042)), rim_i=lambda i: ('cut:.0016', 'cut:.0016', None if i == 0 else 'cut:.0016', None), imp=1.45, dens=1.15, res=.0014)
    # ---- the back of the hand: one large plate, a ridge to every knuckle, wrapped round the edge of the little finger, cut out for the thumb. Its front follows the row of the knuckles, a small point on every ridge
    edge = H.line(-.0165); a0, a1 = (lambda t: -146 + 10 * smooth(.2, 1, t)), (lambda t: 96 - 22 * bump(t, .30, .30) - 6 * smooth(.55, 1, t)); aa = np.linspace(-150, 110, 261); xe = H.xy(S(aa, H.b(edge(0.))))[0]
    side_x = lambda s: np.interp(lerp(a0(1.), a1(1.), s), aa, xe)
    front = lambda s: H.b(edge(side_x(s)) + .0030 * np.cos(np.clip(H.near(side_x(s)), 0, 3) * 2 * math.pi) - .010 * smooth(.16, .0, s) - .006 * smooth(.88, 1., s)); rear = lambda s: H.b(.0295) - .040 * spike(x(s) - .10, .16) + .040 * np.abs(x(s) - .1) ** 2.2
    def fan(c):
        u, q = lat(c), np.clip(fwd(c) / H.L, 0, 1); d = u[..., None] - ridges * (.30 + .70 * q)[..., None]; i = np.abs(d).argmin(-1); d = np.take_along_axis(np.abs(d), i[..., None], -1)[..., 0]; return .0034 * tent(d, .0056 + .0042 * q, .16) * smooth(.0, .012, c.db0)
    top_ = lambda A, B, s, t: W + .0044 + .0008 * smooth(.25, 0, t)
    m = sheet('Metacarpal.L', S, (a0, a1), (rear, front), 'hand_l', off=top_, shape=lambda c: fan(c) * smooth(.001, .007, np.minimum(c.da0, c.da1)), fine=lambda c: sink(np.minimum(c.db1, np.minimum(c.da0, c.da1)), .0062, .0009) - .0010 * smooth(.0016, .0009, np.abs(c.db0 - .0050)), rim=('roll:.0019', 'roll:.0019', 'cut:.0018', 'roll:.0019'), imp=1.7, dens=1.25, res=.0014)
    # ---- the knuckles: comes out from under the large plate, bends down round the joints and ends in an arch over every finger
    knee = H.line(.0015); BEND, r = 62., .0150; rk = .062
    def K(a, b, off=0):
        a, b = np.broadcast_arrays(np.asarray(a, float), np.asarray(b, float)); q, w = np.clip(b, 0, 1), rad(BEND) * np.maximum(b - 1, 0); P0 = S(a, H.b(.100)); u = H.xy(P0)[0]; y = lerp(rk + 0 * u, knee(u), q); P = S(a, H.b(y), off + W + .0016 - .0012 * smooth(.55, .1, q)); R = r + off
        return P + H.fw * (R * np.sin(w))[..., None] + H.up * (R * np.cos(w) - R)[..., None] - H.la * (u * .035 * np.maximum(b - 1, 0))[..., None]
    xk = H.xy(S(aa, H.b(.105)))[0]; wave = lambda x_: np.cos(np.clip(H.near(x_), 0, 3) * 2 * math.pi); k0, k1 = (lambda t: lerp(-128, -92, smooth(.35, .95, t))), (lambda t: lerp(88, 80, smooth(.35, .95, t)))
    m2 = sheet('Knuckles.L', K, (k0, k1), (.0, lambda s: 1.60 + .17 * wave(np.interp(lerp(k0(1.), k1(1.), s), aa, xk)) - .25 * smooth(.10, 0, np.minimum(s, 1 - s))), 'hand_l', shape=lambda c: .0017 * wave(lat(c)) * smooth(.75, 1.25, c.B), fine=lambda c: .0008 * smooth(.0018, .0011, np.abs(c.db1 - .0046)) + sink(np.abs(np.hypot(*[np.stack([lat(c) - x_, (c.B - 1.05) * r * rad(BEND) + 0 * c.B]) for x_ in (0,)][0])) + 9, .001), rim=('cut:.0016', 'cut:.0016', None, 'cut:.0018'), imp=1.5, dens=1.25, res=.0014)
    for q in range(4):
        up_ = np.abs(aa) < 84; a = float(np.interp(H.kx[q], xk[up_], aa[up_])); p, n = K(np.array([a]), np.array([1.10]), .0008)[0], unit(np.cross(K(np.array([a + 1.]), np.array([1.10]))[0] - K(np.array([a - 1.]), np.array([1.10]))[0], K(np.array([a]), np.array([1.14]))[0] - K(np.array([a]), np.array([1.06]))[0])); n = n if n @ (H.up + H.fw) > 0 else -n; rivet(p, n, 'hand_l', (.0082, .0086, .0084, .0078)[q], .66)                       # gadlings: finish.GAD gives them their own shape
    # ---- fingers: three half pipes each. The thumb gets four, they wrap it further round and grow narrower towards the tip
    for q in ('index', 'middle', 'ring', 'pinky'):
        rr = FINGERS[q]
        for i in (1, 2, 3):
            b = f'{q}_0{i}_l'; h, t, d, z, L = bone_frame(B, b); g1 = (1., 1., .88)[i - 1]; dz, dx = .001 * (3.9, 2.8, 1.6)[i - 1], .001 * (2.0, 1.4, .8)[i - 1]
            G = digit(h, d, z, L, curve((0, rr + dx), (1, rr * g1 + dx)), curve((0, rr + dz), (1, rr * g1 + dz)), .0050, 72); b0 = -1.; e1 = 1 + .0008 / L if i < 3 else .93; tz = max((0 - b0) / (e1 - b0), .02); half = lambda t, tz=tz: 88 - 34 * smooth(tz, 0, t)
            sheet(f'Finger_{q}{i}.L', G, (lambda t, h_=half: -h_(t), half), (b0, lambda s, e1=e1, L=L, i=i: e1 - .0036 / L * np.abs(2 * s - 1) ** 1.6 + (.0032 / L * spike(2 * s - 1, .3) if i < 3 else 0)), b, shape=lambda c: .0017 * tent(c.A, 20, .10) * smooth(-.6, .1, c.B), fine=lambda c: .0009 * smooth(.0042, .0028, c.db1), rim=('thin:.0012', 'thin:.0012', None, 'thin:.0012'), res=.0014, imp=1.15, dens=1.0, wob=0, group='Fingers.L')
    thumb = (('thumb_01_l', -.62, 1.10, (15.2, 13.4), (15.4, 13.6), .0010, 74, 104), ('thumb_02_l', -.95, .60, (12.8, 12.0), (13.2, 12.4), .0032, 72, 98), ('thumb_02_l', .42, 1.09, (12.8, 11.4), (13.2, 11.8), .0036, 0, 98), ('thumb_03_l', -.95, .98, (11.2, 8.8), (11.6, 8.6), .0046, 72, 96))
    for i, (b, b0, e1, rx, rz, sh, cap, wrap) in enumerate(thumb):
        h, t, d, z, L = bone_frame(B, b); belly = lambda x_: .0007 * np.sin(np.clip(x_, 0, 1) * math.pi); G = digit(h, d, z, L, (lambda x_, q=rx: lerp(q[0], q[1], x_) / 1000 + belly(x_)), (lambda x_, q=rz: lerp(q[0], q[1], x_) / 1000 + belly(x_)), sh, cap, 2.15); tz = max((0 - b0) / (e1 - b0), .10); half = lambda t, tz=tz, w=wrap: w - 40 * smooth(tz, 0, t) ** 1.5 - 10 * smooth(.80, 1, t)
        tip = i == 3; sheet(f'Thumb_{i + 1}.L', G, (lambda t, h_=half: -h_(t), half), (b0, lambda s, e1=e1, L=L, tip=tip: e1 - (.0075 if tip else .0030) / L * np.abs(2 * s - 1) ** 2 + (0 if tip else .0035 / L * spike(2 * s - 1, .3))), b, off=(lambda A, B, s, t: .0012 * smooth(.5, 0, t)) if i == 2 else 0., shape=lambda c: .0016 * tent(c.A, 24, .12) * smooth(-.5, .1, c.B), fine=lambda c: .0009 * smooth(.0040, .0026, c.db1), rim=('cut:.0014', 'cut:.0014', None if cap else 'cut:.0014', 'cut:.0014'), res=.0014, imp=1.25, dens=1.1, wob=0, group='Thumb.L')
    return m

def glove(B, H):
    """leather glove: a palm with the pads of a hand and five fingers with rounded tips, bending with the hand. detail gs = creases, gm = seams, read by paint.kn_glove"""
    dome = lambda b, e: np.sqrt(np.clip(1 - np.clip((b - 1 + e) / e, 0, 1) ** 2, .0004, 1))
    def closed(S, e):
        def f(a, b, off=0): b = np.asarray(b, float); C = S.frame(b)[0]; p = S(a, b, off); return C + (p - C) * dome(b, e)[..., None]
        return f
    S = H.skin(); S.ax = [curve(*zip(np.linspace(0, 1, 9), [float(np.interp(v, [0, .12, 1], [q0, q1, q2])) for v in np.linspace(0, 1, 9)])) for q0, q1, q2 in zip(H.o - arms.df * .035, H.at(0, -.002, 0), H.at(0, H.L + .010, -.004))]
    def wp(P): t = H.xy(P)[1]; w = smooth(-.018, .012, t); return {'hand_l': w, 'lowerarm_l': 1 - w}
    ln = lambda q, w: np.exp(-(q / w) ** 2); dome2 = lambda u, y, u0, y0, ru, ry: np.exp(-(((u - u0) / ru) ** 2 + ((y - y0) / ry) ** 2)); ac = unit(H.kn[0] - H.kn[3]); uy = lambda P: ((P - H.o) @ ac, (P - H.o) @ H.fw)
    LINES = [mm((44, 88), (26, 76), (10, 58), (4, 36), (8, 14)), mm((40, 86), (14, 74), (-12, 58), (-30, 44)), mm((24, 101), (4, 92), (-18, 86), (-42, 86)), mm((-22, 12), (0, 8), (24, 12)), mm((-26, 24), (-14, 34), (-10, 52))]      # life, head and heart line, the wrist, the fold of the outer pad: (across, forward)
    def dist(u, y, L_): p, q = L_[:-1], L_[1:]; X = np.stack([u, y], -1)[..., None, :]; e = q - p; t = np.clip(np.sum((X - p) * e, -1) / np.sum(e * e, -1), 0, 1); return np.linalg.norm(X - p - e * t[..., None], axis=-1).min(-1)
    inside = lambda c: smooth(98, 118, np.abs(c.A)); wob_ = lambda c: .0016 * noise3(c.P * 60, 5)
    def crease(c): u, y = uy(c.P); u, y = u + wob_(c), y + wob_(c); return np.clip(sum(w * ln(dist(u, y, L_), .0017) for L_, w in zip(LINES, (1, .9, .9, .8, .5))), 0, 1) * inside(c) + .8 * sum(ln(y - y0 - k_ * u - .0022 * noise3(c.P * 85, 7), .0013) for y0, k_ in ((.0165, .10), (.0390, -.12), (.0555, -.05), (.0740, .08))) * smooth(84, 94, np.abs(c.A)) * smooth(136, 112, np.abs(c.A))      # and short folds round both edges of the hand
    def seam(c): e = np.minimum(np.abs(c.A + 100) * rad(1) * .038, 9); u, y = uy(c.P); ring = np.abs(np.hypot((u - .027) / .021, (y - .040) / .031) - 1) * .024; return np.maximum(ln(e, .0013), ln(ring, .0013) * inside(c)) * smooth(.004, .012, y)
    def pads(c): u, y = uy(c.P); return (.0058 * dome2(u, y, .025, .038, .017, .026) + .0036 * dome2(u, y, -.024, .040, .013, .030) + .0028 * ln(y - .097, .010) * smooth(.052, .044, np.abs(u)) - .0030 * dome2(u, y, .0, .062, .016, .018)) * smooth(92, 130, np.abs(c.A)) + .0010 * noise3(c.P * 55, 8)
    p = sheet('Palm.L', closed(S, .14), (-180, 180), (0, .999), wp, closed=True, shape=pads, fine=lambda c: -.0014 * crease(c) + .0011 * seam(c), rim=None, mat='glove', res=.0015, imp=.7, dens=1.05, wob=0, detail=lambda c: dict(gs=crease(c), gm=seam(c))); p.rows = [int(len(p.P) * f) for f in (.2, .35)]
    for q, r in FINGERS.items():
        F_ = [bone_frame(B, f'{q}_0{i}_l') for i in (1, 2, 3)]; J = [F_[0][0], F_[1][0], F_[2][0], F_[2][1]]; Z = [F_[0][3], F_[1][3], F_[2][3], F_[2][3]]; th = q == 'thumb'; sh = (.0010, .0032, .0046, .0050) if th else (.0050,) * 4; J_ = [j - z * h for j, z, h in zip(J, Z, sh)]; d0, d3 = F_[0][2], F_[2][2]
        ax = ([H.at(.0100, .0060, -.0050), H.at(.0190, .0220, -.0050)] if th else [J_[0] - d0 * .010]) + [J_[0], J_[1], J_[2], J_[3] + d3 * .0030]; L = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(ax, axis=0), axis=1))]); u = L / L[-1]; k = len(u) - 4      # u[k] = the first joint
        ring_ = [curve((0, r * 1.45), (u[1], r * 1.66), (u[2], r * 1.40), (lerp(u[2], u[3], .5), r * 1.10), (u[3], r * 1.03), (u[4], r * .98), (1, r * .84))] * 4 if th else [curve((0, r), (u[2], r * 1.02), (u[3], r * .98), (1, r * .86))] * 4; S_ = Arch(ax, F_[1][3], tuple(ring_) + (2.15,), ease=.03 if th else 2e-3)
        def wf(P, J=J, q=q, th=th):
            w = np.ones(len(P)); out = {}
            for i in (3, 2): n = unit(unit(J[i - 1] - J[i - 2]) + unit(J[i] - J[i - 1])); k_ = smooth(-.005, .005, (P - J[i - 1]) @ n); out[f'{q}_0{i}_l'] = w * k_; w = w * (1 - k_)
            if th: k_ = smooth(-.010, .012, (P - J[0]) @ unit(J[1] - J[0])); out['hand_l'] = w * (1 - k_); w = w * k_                 # the root of the thumb belongs to the palm: the leather stretches between the two like the web of a hand
            out[f'{q}_01_l'] = w; return out
        fold = lambda c, u=u, k=k: np.clip(sum(kk * ln(c.v - (v * L_ + d), .0011) for v, L_ in ((u[k + 1], c.v.max()), (u[k + 2], c.v.max())) for d, kk in ((-.0046, .8), (0, 1.), (.0044, .8))), 0, 1) * smooth(88, 118, np.abs(c.A)); side_ = lambda c, r=r: ln(np.abs(np.abs(c.A) - 96) * rad(1) * r, .0011)
        p = sheet(f'Glove_{q}.L', closed(S_, .14), (-180, 180), (0, .999), wf, closed=True, shape=lambda c: .0006 * noise3(c.P * 110, 6), fine=lambda c, f1=fold, f2=side_: -.0011 * f1(c) + .0009 * f2(c), rim=None, mat='glove', res=.0014, imp=.85, dens=1.0, wob=0, group='Glove.L', detail=lambda c, f1=fold, f2=side_: dict(gs=f1(c), gm=f2(c))); n = len(p.P); p.rows = sorted({int(np.clip(round((v + e) * n), 1, n - 2)) for v in (u[k + 1], u[k + 2]) for e in (-.055, 0, .055)} | {int(n * e) for e in (.90, .96)} | ({int(u[2] * n)} if th else set()))
    # ---- a strap through the palm holds the large plate: riveted to it on both sides, buckled at the ball of the thumb
    Q = H.back(); P_, N_ = on(Q, [(80, .205), (104, .212), (150, .222), (195, .222), (232, .212)], .0052, 30); P_ = P_ - N_ * (.0030 * smooth(.12, .30, np.linspace(0, 1, 30)) * smooth(.94, .78, np.linspace(0, 1, 30)))[:, None]; strap('PalmStrap.L', P_, N_, .0125, .0024, 'hand_l', props=dict(wear=1.2))
    for j in (2, 27): rivet(P_[j] + N_[j] * .0028, N_[j], 'hand_l', .0028, .62, 'brass')
    i = 17; buckle('PalmBuckle.L', P_[i] + N_[i] * .0024, P_[i + 1] - P_[i - 1], N_[i], .0125, 'hand_l', size=.85)

sink = arms.sink
def build(B):
    arms.setup(B); H = Hand(B)
    with side('LR'): gauntlet(B, H); glove(B, H)
