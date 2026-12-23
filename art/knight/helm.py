"""Helm: skull with a low comb, brow plate, pointed visor with sights and breaths, bevor, nape lames, pivots; gorget."""
from forge import *
CY = -.062
#              z     cy     front back  width nf   nb
SKULL = Head([(1.50, CY, .114, .100, .089, 2.0, 2.0), (1.58, CY, .118, .108, .091, 2.0, 2.05), (1.64, CY, .127, .121, .0950, 2.0, 2.1), (1.70, CY, .131, .131, .0982, 1.95, 2.12), (1.74, CY + .003, .128, .136, .0982, 1.9, 2.12), (1.86, CY + .022, .116, .134, .094, 1.8, 2.05)], 1.716, .103, 1.93)
VISOR = Form([(1.560, CY, .116, .10, .089, 1.66, 2.), (1.590, CY, .140, .11, .0935, 1.50, 2.), (1.618, CY, .180, .12, .098, 1.34, 2.), (1.640, CY, .212, .12, .1010, 1.24, 2.), (1.654, CY, .207, .12, .1025, 1.26, 2.), (1.672, CY, .177, .12, .1038, 1.44, 2.), (1.686, CY, .157, .12, .1043, 1.62, 2.), (1.702, CY, .147, .13, .1046, 1.80, 2.), (1.745, CY, .137, .13, .1040, 1.95, 2.)])
BEVOR = Form([(1.500, CY + .006, .134, .118, .107, 1.85, 2.0), (1.520, CY + .004, .1245, .112, .1035, 1.75, 2.), (1.545, CY + .002, .119, .108, .0995, 1.70, 2.), (1.565, CY, .121, .106, .0928, 1.66, 2.), (1.590, CY, .131, .103, .0836, 1.60, 2.), (1.620, CY, .145, .101, .0748, 1.54, 2.), (1.645, CY, .150, .102, .0728, 1.52, 2.), (1.670, CY, .155, .108, .0805, 1.52, 2.)])
NAPE = Form([(1.565, CY, .12, .1390, .1090, 2., 1.90), (1.580, CY, .12, .1325, .1030, 2., 1.94), (1.595, CY, .12, .1245, .0955, 2., 1.98), (1.610, CY, .12, .1150, .0875, 2., 2.02), (1.625, CY, .12, .1070, .0805, 2., 2.05), (1.645, CY, .12, .1035, .0765, 2., 2.05), (1.665, CY, .12, .1085, .0800, 2., 2.06), (1.682, CY, .12, .1180, .0880, 2., 2.08), (1.700, CY, .12, .1270, .0965, 2., 2.1)])      # narrowest 48 mm below the band: from behind the head stands on a neck, not on a pipe
NECK = Form([(z, -.048, r, r, r, 2., 2.) for z, r in ((1.470, .0900), (1.505, .0890), (1.530, .0855), (1.555, .0800), (1.580, .0730), (1.600, .0682), (1.632, .0630))])      # round about the joint of the head, so that bevor and tail turn over it without touching. It rises out of the rolled rim of the gorget

def under(a, z):
    """radius of what lies under visor and brow plate at the side: the bevor below, the skull above"""
    return np.maximum(BEVOR.radius(a, np.clip(z, 1.5, 1.67)) - .0015, SKULL.radius(a, z) - .020 * smooth(1.690, 1.670, z))
def lay(a, z, edge, off, gap, w=19.):
    """offset of a visor plate: free over the face, towards its rear edge it bends in until it lies on the plate below with this gap"""
    return lerp(off, under(a, z) - VISOR.radius(a, z) + gap, smooth(edge - w, edge - 1.5, np.abs(a)))

def dots(c, L, k=1.0):
    """round or slotted holes. L: (angle, z, half width m, half height m)"""
    R = np.hypot(c.P[..., 0], c.P[..., 1] - CY); m = np.zeros_like(c.A)
    for a, z, w, h in L: d = (np.hypot((c.A - a) * rad(1) * R / w, (c.B - z) / h) - 1) * min(w, h); m = np.maximum(m, smooth(.0006, -.0006, d) if k else d)
    return m

def skull():
    R = Rays(SKULL, (0, CY + .004, 1.676)); prof = curve((14, .30), (28, .72), (55, 1.0), (100, 1.12), (135, 1.0), (165, .72), (190, .5), (206, .35))
    comb = lambda c: .0125 * prof(c.A) * np.exp(-(c.v / .0056) ** 1.05) * smooth(1.676, 1.690, c.P[..., 2] + .0001) - .0170 * smooth(1.689, 1.672, c.P[..., 2]) * smooth(90, 120, c.A)      # below the band it draws in and disappears behind the nape
    # shell fluting on both sides of the comb, opening towards the back
    fine = lambda c: .0034 * crest((c.B - 9) / (13 + 3.5 * smooth(60, 190, c.A))) * smooth(10, 20, c.B) * smooth(68, 54, c.B) * smooth(48, 66, c.A) * smooth(1.7015, 1.7300, c.P[..., 2]) + .0014 * smooth(.0030, .0018, np.abs(c.v - .0165)) * smooth(24, 40, c.A)
    low = curve((0, 74), (.18, 81), (.45, 89), (.70, 89), (.85, 80), (1, 66))
    dark = lambda c: {'ed': smooth(.0034, .0020, np.abs(c.v)) * smooth(24, 34, c.A) * smooth(1.700, 1.712, c.P[..., 2]), 'hole': smooth(1.7165, 1.7135, c.P[..., 2]) * smooth(98, 93, np.abs(np.degrees(np.arctan2(c.P[..., 0], -(c.P[..., 1] - CY)))))}      # the front edge of the bowl stands right behind the sights: black, or his eyes would be steel
    p = sheet('Skull.L', R, (13, 189), (0, low), 'head', shape=comb, fine=fine, detail=dark, rim=('cut', 'cut', None, 'cut'), marg=.004, imp=1.5, dens=1.25); n = p.P.shape; p.free = (True,) * 4; p.cols = [int(i) for i in np.linspace(3, n[1] - 4, 30).round()]; p.rows = [int(i) for i in np.linspace(3, n[0] - 4, 11).round()]; mirror([p])      # the comb is the outline of the head

def visor():
    x = lambda s: np.abs(2 * s - 1)
    # sights: the gap between brow plate and visor. z of the two borders as functions of the angle
    eye = lambda A: smooth(6, 13, np.abs(A)) * smooth(63, 52, np.abs(A)); ztop = lambda A: lerp(1.7030, 1.6805 + .0135 * smooth(8, 58, np.abs(A)), eye(A)); zlow = lambda A: 1.6915 + .0140 * smooth(8, 50, np.abs(A)) * smooth(74, 58, np.abs(A)) + .0045 * smooth(56, 74, np.abs(A)) - .0060 * spike(np.abs(A), 5)
    amax = curve((0, 58), (.25, 64), (.55, 79), (.8, 95), (1, 98)); A = lambda s: lerp(-98, 98, s); chin = lambda s: 1.594 + .024 * x(s) ** 2 - .012 * spike(x(s), .12)
    H = [(sd * (19 + 6.2 * i + 3.1 * (j % 2)), 1.6640 - .0088 * j - .0011 * i, .0024, .0024) for sd in (-1, 1) for j in range(5) for i in range(5 - (j > 2) - (j > 3))]
    def rel(c): return .0075 * tent(c.A, 7.5, .07) * smooth(1.70, 1.68, c.B) + .0062 * smooth(.012, .0, c.db1) * eye(c.A) * smooth(11, 20, np.abs(c.A))                                   # keel, projecting lip under the sights: it starts where the border has come out from behind the brow plate, or its corner stabs through the rim above
    def fine(c): return -.0032 * dots(c, H) + .0013 * smooth(.0030, .0022, np.abs(c.db0 - .0120)) + .0026 * crest((np.abs(c.A) - 51) / 6.) * smooth(48, 52, np.abs(c.A)) * smooth(75, 68, np.abs(c.A)) * smooth(.012, .03, c.db0) * smooth(.004, .02, c.da0) * smooth(.004, .02, c.da1) * smooth(1.692, 1.676, c.B)
    v = sheet('Visor', VISOR, (lambda t: -amax(t), amax), (chin, lambda s: ztop(A(s))), 'head', off=lambda a, z, s, t: lay(a, z, amax(t), .0035, .0034), shape=rel, fine=fine, detail=lambda c: {'hole': dots(c, H)}, res=.0015, rim=('in:.0026', 'in:.0026', 'roll:.0030', 'roll:.0022'), marg=.006, imp=1.4, dens=1.4)
    top = lambda s: 1.743 + .032 * spike(x(s), .11) + .009 * spike(x(s) - .55, .10)
    sheet('Brow', VISOR, (-99, 99), (lambda s: zlow(A(s)), top), 'head', off=lambda a, z, s, t: lay(a, z, 99., .0082 - .0035 * smooth(1.70, 1.76, z) - .0085 * smooth(1.708, 1.744, z) * smooth(18, 46, np.abs(a)), .0068 - .0016 * smooth(1.708, 1.730, z), 24.), shape=lambda c: .0085 * tent(c.A, 8, .08) + .0035 * smooth(.010, 0, c.db0) * eye(c.A), fine=lambda c: -.0012 * smooth(.0105, .0085, c.db1) * smooth(.0030, .0045, c.db1) - .0010 * smooth(.012, .010, c.db0) * smooth(.0035, .005, c.db0), rim=('in:.0028', 'in:.0028', 'roll:.0022', 'roll:.0022'), marg=.012, imp=1.3, dens=1.3, props=dict(trim=.0100, orn='gothic')); p = PARTS[-1]; p.cols = [int(i) for i in np.linspace(p.main[2], p.main[3] - 1, 43).round()]      # scallops with round arcs: six segments each
    sheet('Void', VISOR, (-116, 116), (1.640, 1.735), 'head', off=lambda a, z, s, t: -.012 - .020 * smooth(52, 80, np.abs(a)) - .03 * bump(z, 1.65, .02) * bump(a, 0, 30), rim=None, mat='black', res=.008, imp=.2, wob=0)

def bevor():
    x = lambda s: np.abs(2 * s - 1)
    def fine(c):                                                              # the cheek behind the visor: flutes that run together at the pivot, a line along the top, a riveted border
        ph = np.degrees(np.arctan2((89 - np.abs(c.A)) * rad(1) * .092, 1.706 - c.B)); return .0026 * crest(ph / 9.5) * smooth(4, 9, ph) * smooth(58, 46, ph) * smooth(1.664, 1.648, c.B) * smooth(1.556, 1.576, c.B) - .0011 * smooth(.0011, .0006, np.abs(np.abs(c.A) - 88.5) * rad(1) * .085) * smooth(1.560, 1.566, c.B)
    p = sheet('Bevor', BEVOR, (-112, 112), (1.552, lambda s: 1.652 + .020 * x(s)), 'head', off=-.0015, shape=lambda c: .0060 * tent(c.A, 13, .08), fine=fine, rim=('cut:.002', 'cut:.002', 'cut', None), res=.0018, imp=1.1, dens=1.15)
    with side('LR'):
        for z in (1.578, 1.602, 1.626): q = BEVOR(np.array(93.), np.array(z), -.0012); n = BEVOR(np.array(93.), np.array(z), .01) - BEVOR(np.array(93.), np.array(z), 0.); rivet(q, unit(n), 'head', .0032, .6, 'brass')
    lames('BevorLame', BEVOR, (-108, 108), (lambda s: 1.507 - .018 * spike(x(s), .16) + .012 * x(s) ** 2, 1.562), 3, 'head', off=-.0062, up=False, shape=lambda c: .0055 * tent(c.A, 12, .08), lift=.0015, tilt=.0046, dive=.0040, imp=1.0, rim_i=lambda i: ('cut', 'cut', 'roll:.0030' if i == 0 else 'cut:.0026', None))

def nape():
    """three lames riveted to the skull: drawn in below the band like a sallet, then flared to a short pointed tail. They turn with the head as one piece. Below them four closed neck rings that share the turn between chest and
    head (up to 73 degrees in the clips, 41 of them tilt) and rise far enough under the tail to keep the neck closed when he bows"""
    x = lambda s: np.abs(2 * s - 1); pt = lambda s, w: 1 - smooth(0, w, np.sqrt(x(s) ** 2 + .0009) - .03); near = lambda A: smooth(119, 101, 180 - np.abs(A - 180)); hug = lambda F, g: (lambda A, B, s, t: lerp(.0004, BEVOR.radius(A, np.clip(B, 1.5, 1.67)) - F.radius(A, B) + g, near(A)))
    L = lames('Nape', NAPE, (99, 261), (lambda s: 1.605 - .025 * pt(s, .46) + .006 * x(s) ** 2, lambda s: 1.699 - .008 * pt(s, .40)), 3, 'head', off=hug(NAPE, .0046), up=False, dive=.0062,
              shape=lambda c: .0058 * tent(c.A - 180, 10, .07) - .0010 * smooth(.0085, .0070, c.db0) * smooth(.0046, .0060, c.db0), lift=.0014, tilt=.0046, overlap=.38, imp=1.15, dens=1.1, rim_i=lambda i: ('cut:.0024', 'cut:.0024', 'roll:.0036' if i == 0 else 'cut:.0030', None))      # every upper lame lies over the lower one, like roof tiles
    for p in L:
        for sd in 'aA': rivets(p, sd, .0085, 1, .0030, count=1, lo=.25, hi=.75, mat='brass')
    rivets(L[0], 'b', .0098, .036, .0030, mat='brass', lo=.10, hi=.90)
    def turn(P):                                                              # one function of the height for all of them: where two overlap they move alike, so no turn of the head opens a gap or lets an end stick out
        z = P[:, 2]; c, h = smooth(1.578, 1.504, z), .38 * smooth(1.584, 1.634, z); return {'spine_03': c, 'neck_01': 1 - c - h, 'head': h}
    lames('NeckLame', NECK, (0, 360), (1.478, 1.632), 4, 'neck_01', bones=[turn] * 4, closed=True, off=lambda A, B, s, t: -.0012 * smooth(1.596, 1.622, B), shape=lambda c: .0022 * tent(c.A - 180, 9, .08), up=False, dive=.0036, lift=.0012, tilt=.0034, overlap=.30, imp=.75, dens=.75, res=.0026, rim_i=lambda i: (None, None, 'cut:.0026', None))

def pivot():
    n = unit(np.array([1., .02, .03])); c = VISOR(np.array(88.5), np.array(1.703), .02); t, _ = soup([p for p in PARTS if p.name in ('Brow', 'Visor')]); c = np.array(t.ray_cast(c.tolist(), (-n).tolist(), .05)[0]) + n * .0004      # bolted through brow plate, visor and skull
    ro = sheet('Pivot.L', Fan(c, [0, 0, 1], n, lambda a, r: .0060 * (1 - (r / .0175) ** 2) + .0016 * np.cos(rad(a * 8)) * smooth(.004, .012, r)), (0, 360), (.0012, lambda s: .0160 + .0020 * np.abs(np.cos(rad(s * 360 * 4)))), 'head', closed=True, rim=(None, None, None, 'cut'), mat='brass', res=.0012, imp=1.3, dens=1.4, wob=0); disc(ro); rivet(c + n * .0056, n, 'head', .0048, .75, 'steel')
    mirror([ro], RIVETS[-1:])
    with side('LR'):                                                          # chin strap closing bevor and nape
        P, N = on(NAPE, [(140, 1.630), (112, 1.634), (84, 1.640)], .0100, 40); P, N = settle(P, N, [p for p in PARTS if p.group in ('Nape', 'Bevor', 'BevorLame', 'Skull')], .013, gap=.0014, turn=.7); strap('HelmStrap.L', P, N, .013, .0026, 'head'); k = 24; buckle('HelmBuckle.L', P[k] + N[k] * .0024, P[k + 1] - P[k - 1], N[k], .013, 'head', size=.8); [rivet(P[q] + N[q] * .0028, N[q], 'head', .0030, .6, 'brass') for q in (3, 36)]

def band():
    """riveted latten band from pivot to pivot round the back of the helm. Covers the seam between skull and nape"""
    mid = lambda s: 1.6965 - .0100 * np.sin(np.clip(s, 0, 1) * math.pi) ** .8 - .0056 * spike(np.abs(2 * s - 1), .16)
    p = sheet('HelmBand', SKULL, (100.5, 259.5), (lambda s: mid(s) - .0080, lambda s: mid(s) + .0080), 'head', off=.0056, shape=lambda c: .0078 * tent(c.A - 180, 10, .55), fine=lambda c: .0009 * smooth(.0034, .0026, np.minimum(c.db0, c.db1)) * smooth(.0010, .0018, np.minimum(c.db0, c.db1)) + .0006 * np.cos(rad(c.A * 76) + (c.v - .008) * 420) * smooth(.0040, .0050, np.minimum(c.db0, c.db1)), rim=('cut:.0022', 'cut:.0022', 'cut:.0022', 'cut:.0022'), marg=.004, mat='brass', res=.0018, imp=2.0, dens=1.25, wob=.6); n = p.P.shape[1] - 1; r = np.r_[np.linspace(0, .44, 13), np.linspace(.44, .56, 9)[1:-1], np.linspace(.56, 1, 13)]; p.cols = [int(round(n * f)) for f in r]      # its silhouette is seen all the time: 32 segments, closer together where it bends round the keel
    rivets(p, 'b', .0080, .030, .0042, mat='steel')

def gorget():
    F = Form([(1.40, -.034, .128, .140, .200, 2., 2.2), (1.44, -.036, .116, .128, .188, 2., 2.2), (1.475, -.038, .110, .108, .150, 2., 2.), (1.50, -.040, .100, .092, .096, 2., 2.), (1.53, -.044, .094, .084, .080, 2., 2.), (1.57, -.052, .092, .082, .078, 2., 2.)])
    x = lambda s: np.abs(((s * 360 - 180) + 180) % 180 - 90) / 90
    sheet('Gorget_3', F, (-180, 180), (lambda s: 1.460 - .030 * x(s) ** 2, 1.505), 'spine_03', closed=True, off=.0050, shape=lambda c: .0045 * tent(c.A, 13, .1), rim=(None, None, 'roll:.0026', 'cut'), imp=.6, res=.003)

def build(B): skull(); visor(); bevor(); nape(); band(); pivot(); gorget()
