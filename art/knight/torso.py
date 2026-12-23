"""Cuirass, fauld, culet."""
from forge import *

#            z     cy     front  back   width  nf    nb
TORSO = Form([(.90, -.018, .144, .146, .199, 2.1, 2.1), (.96, -.020, .140, .140, .192, 2.1, 2.1), (1.02, -.026, .130, .126, .176, 2.1, 2.1), (1.085, -.034, .118, .110, .161, 2.05, 2.1), (1.13, -.037, .118, .107, .157, 2.05, 2.1), (1.20, -.037, .135, .122, .166, 2.1, 2.15),
              (1.28, -.034, .153, .142, .186, 2.12, 2.25), (1.34, -.032, .153, .150, .199, 2.12, 2.3), (1.40, -.030, .139, .146, .202, 2.1, 2.3), (1.46, -.032, .108, .128, .190, 2.0, 2.2), (1.52, -.036, .080, .098, .150, 2.0, 2.0)])
sink = lambda d, w=.013, h=.0017: -h * smooth(w + .0012, w - .0012, d)

def keel(A, B):
    """relief of the breastplate. The plackart lies on it and follows it"""
    k = .0115 * tent(A, 22, .08) * smooth(1.12, 1.22, B) * (1 - .45 * smooth(1.36, 1.43, B)); sd = np.abs(A) - 47 + 16 * smooth(1.2, 1.40, B); return k, .0040 * ridge(sd, 5) * smooth(1.18, 1.26, B)
def flex(P): w = .80 * smooth(1.085, 1.225, P[:, 2]); return {'spine_02': 1 - w, 'spine_03': w}      # the plackarts slide on the plates they are strapped to: a few degrees, no visible bend
tuck = lambda z0: (lambda A, B, s, t: -.0070 * smooth(z0, z0 - .065, B))                                 # and the covered part of those plates stays out of the way

def breast():
    arm = curve((0, 91), (.28, 92), (.46, 84), (.62, 66), (.78, 50), (.92, 42), (1, 41)); neck = lambda s: 1.430 + .036 * np.abs(2 * s - 1) ** 1.7
    def relief(c):
        k, r = keel(c.A, c.B); return k + r * smooth(.01, .05, c.d)
    def fine(c):                                                              # a fan of flutes that opens from the plackart's tip towards the armpits
        ph = np.degrees(np.arctan2(c.A / 90 * .19, c.B - 1.135)); return .0030 * crest(ph / 8.5) * smooth(18, 26, np.abs(ph)) * smooth(62, 52, np.abs(ph)) * smooth(1.24, 1.30, c.B) * smooth(.016, .045, c.d) + sink(c.d)
    p = sheet('Breast', TORSO, (lambda t: -arm(t), arm), (1.115, neck), 'spine_03', off=tuck(1.200), shape=relief, fine=fine, rim=('roll:.0042', 'roll:.0042', 'cut', 'roll:.0046'), lines=(.013,), imp=1.1, dens=1.1, props=dict(trim=.0126, orn='leaf', etch=.35))
    for sd in 'aA': rivets(p, sd, .0080, .034, .0030, mat='brass', lo=.40)

def plackart():
    x = lambda s: np.abs(2 * s - 1); top = lambda s: 1.178 + .118 * spike(x(s), .19) + .032 * spike(x(s) - .50, .12) + .017 * spike(x(s) - .82, .09)
    def flutes(c): ph = np.degrees(np.arctan2(c.A / 90 * .168, c.B - 1.03)); return .0042 * crest(ph / 10.) * smooth(.03, .10, c.v) * smooth(.004, .022, c.db1) * smooth(88, 74, np.abs(c.A))
    p = sheet('Plackart', TORSO, (-88, 88), (1.082, top), flex, off=.0056, shape=lambda c: np.maximum(.0065 * tent(c.A, 15, .08), sum(keel(c.A, c.B)) + .0004), fine=flutes, rim=('cut', 'cut', 'cut', 'roll:.0030'), marg=.006, imp=1.0, dens=1.1)
    # strap and buckle that hold plackart and breast together at the keel
    P, N = on(TORSO, [(0, 1.262), (0, 1.345)], np.interp(np.linspace(0, 1, 24), [0, .36, .52, 1], [.0192, .0192, .0165, .0132])); strap('KeelStrap', P, N, .017, .0030, 'spine_03'); P, N = on(TORSO, [(0, 1.310), (0, 1.318)], .0186, 3); buckle('KeelBuckle', P[1], P[2] - P[0], N[1], .017, 'spine_03'); P, N = on(TORSO, [(0, 1.269), (0, 1.2695)], .0221, 2); rivet(P[0], N[0], 'spine_03', .0045, .6, 'brass')

def back():
    arm = curve((0, 91), (.30, 92), (.48, 84), (.66, 66), (.84, 48), (1, 40)); top = lambda s: 1.482 - .030 * np.cos((2 * s - 1) * math.pi / 2) ** 1.5
    def relief(c): A = c.A - 180; z = c.B; return .014 * np.exp(-((np.abs(A) - 40) / 24) ** 2 - ((z - 1.375) / .075) ** 2) - .006 * np.exp(-(A / 9) ** 2) * smooth(1.14, 1.22, z) * smooth(1.46, 1.38, z) - .0060 * smooth(1.385, 1.425, z) * smooth(66, 50, np.abs(A))      # its upper part is always hidden: it leaves room for the mantle
    def fine(c): A = c.A - 180; z = c.B; ph = np.degrees(np.arctan2(A / 90 * .19, z - 1.02)); return .0034 * crest(ph / 10.) * smooth(1.19, 1.27, z) * smooth(1.42, 1.35, z + .0011 * np.abs(A)) * smooth(74, 60, np.abs(A)) + sink(c.d)
    sheet('Back', TORSO, (lambda t: 180 - arm(t), lambda t: 180 + arm(t)), (1.115, top), 'spine_03', off=tuck(1.188), shape=relief, fine=fine, rim=('roll:.0042', 'roll:.0042', 'cut', 'roll:.0046'), lines=(.013,), res=.0026, imp=.8, dens=.8, props=dict(trim=.0126, orn='leaf'))
    x = lambda s: np.abs(2 * s - 1); top2 = lambda s: 1.165 + .100 * spike(x(s), .24) + .026 * spike(x(s) - .55, .14)
    fl = lambda c: .0038 * crest(np.degrees(np.arctan2((c.A - 180) / 90 * .19, c.B - 1.02)) / 10.) * smooth(.025, .08, c.v) * smooth(.004, .02, c.db1) * smooth(86, 72, np.abs(c.A - 180))
    sheet('BackPlackart', TORSO, (92, 268), (1.082, top2), flex, off=.0054, shape=lambda c: -.003 * np.exp(-((c.A - 180) / 8) ** 2), fine=fl, rim=('cut', 'cut', 'cut', 'roll:.0030'), marg=.006, res=.0026, imp=.8, dens=.8)
    with side('LR'):                                                          # breast and back are buckled together at the flanks
        for i, z in enumerate((1.160, 1.245)):
            P, N = on(TORSO, [(72, z - .004), (90, z), (108, z + .004)], .0120); P, N = settle(P, N, [p for p in PARTS if p.name in ('Breast', 'Back', 'Plackart', 'BackPlackart')], .018); strap(f'FlankStrap{i}.L', P, N, .018, .0032, 'spine_03'); k = len(P) // 3; buckle(f'FlankBuckle{i}.L', P[k] + N[k] * .0028, P[k + 1] - P[k - 1], N[k], .018, 'spine_03')

def skirt_off(A, B, s, t): return .0080 + .017 * smooth(1.09, .935, B) ** 1.1
def fauld():
    x = lambda s: np.abs(2 * s - 1); bot = lambda s: .944 - .022 * spike(x(s), .15) + .024 * x(s) ** 2 + .008 * spike(x(s) - .5, .10)
    fine = lambda c: .0012 * smooth(.0030, .0020, np.abs(c.db0 - .0085)); L = lames('Fauld', TORSO, (-93, 93), (bot, 1.094), 5, 'pelvis', off=lambda A, B, s, t: skirt_off(A, B, s, t) + .0036, up=False, shape=lambda c: .0036 * tent(c.A, 12, .07) * smooth(1.072, 1.040, c.B), fine=fine, lift=.0014, tilt=.0054, rim_i=lambda i: ('cut', 'cut', 'roll:.0030' if i == 0 else 'cut:.0026', None))
    C = lames('Culet', TORSO, (87, 273), (lambda s: .926 - .032 * spike(x(s), .20) + .034 * x(s) ** 2, 1.094), 5, 'pelvis', off=lambda A, B, s, t: skirt_off(A, B, s, t) + .0070, up=False, shape=lambda c: .0040 * tent(c.A - 180, 11, .07) * smooth(1.072, 1.040, c.B), fine=fine, lift=.0014, tilt=.0052, res=.0026, imp=.8, dens=.8, rim_i=lambda i: ('cut', 'cut', 'roll:.0030' if i == 0 else 'cut:.0026', None))
    for p in L + C:
        for sd in 'aA': rivets(p, sd, .012, 1, .0032, count=1, mat='brass')

def build(B): breast(); plackart(); back(); fauld()
