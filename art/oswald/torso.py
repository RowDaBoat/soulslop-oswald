"""Cuirass, gorget, dorsal ridge, fauld, tassets. The motif is an eclipsed sun: dark disc on the breast, rays over the chest, a halo of points behind the helm."""
from forge import *

#            z     x0  y0     front back  left  right  n front n back        the breastplate is a prow: deepest low down, flat flanks, never round
CHEST = Sect([(1.08, 0, -.040, .150, .118, .170, .170, 1.75, 2.1), (1.12, 0, -.040, .156, .114, .1625, .1625, 1.70, 2.1), (1.17, 0, -.040, .172, .116, .1605, .1605, 1.60, 2.1), (1.22, 0, -.040, .190, .122, .167, .167, 1.54, 2.1), (1.28, 0, -.040, .204, .134, .187, .187, 1.52, 2.1),
              (1.34, 0, -.040, .200, .142, .212, .212, 1.56, 2.1), (1.40, 0, -.040, .176, .144, .228, .228, 1.66, 2.1), (1.46, 0, -.036, .140, .144, .216, .216, 1.85, 2.1), (1.53, 0, -.030, .104, .134, .190, .190, 2.0, 2.1)])
SUN = 1.338
TF = Sect([(1.04, .096, -.020, .118, .10, .092, .082, 1.9, 2), (.975, .102, -.022, .136, .10, .104, .088, 1.9, 2), (.90, .112, -.023, .164, .10, .122, .094, 1.9, 2), (.80, .122, -.024, .186, .10, .136, .098, 1.9, 2), (.60, .138, -.026, .200, .10, .146, .102, 1.9, 2)])                       # surfaces of the tassets, his left side
TB = Sect([(1.04, .085, -.010, .10, .108, .106, .08, 2.0, 2.0), (.975, .092, -.006, .11, .128, .128, .08, 2.0, 2.0), (.90, .098, -.003, .12, .156, .160, .08, 2.0, 2.0), (.80, .104, 0, .12, .174, .188, .08, 2.0, 2.0), (.60, .114, 0, .12, .186, .208, .08, 2.0, 2.0)])
fauld_off = lambda z: .0095 + .0685 * smooth(1.110, .960, z) ** 1.10 + .0100 * smooth(1.004, .960, z) ** 1.3                               # room between body and fauld
def polar(S, A, z): x = S(A, z)[..., 0]; dz = z - SUN; return np.degrees(np.arctan2(x, dz)), np.hypot(x, dz)
def fan(ph, rh, ks, h, r0=.050, r1=.085, w0=.010, w1=.085):
    """ridges that fan out from the sun boss. ks = degrees from straight up"""
    w = w0 + w1 * rh; return h * np.max([keel(rad(ph - k) * rh, w, .05) for k in ks], 0) * smooth(r0, r1, rh)
def sunburst(ph, rh):
    """gilded rays round the boss: long straight ones between licking flames"""
    N = 14; d = []
    for i in range(2 * N):
        k = (i + .0) * 180 / N; u = rad((ph - k + 180) % 360 - 180) * rh; side = abs(((k + 180) % 360) - 180)
        d.append(flame(u, rh, lerp(.236, .135, smooth(60, 170, side)), .0088, .85, 0, 2, .053) if i % 2 == 0 else flame(u, rh, lerp(.155, .104, smooth(60, 170, side)), .0076, .72, .0090, 2.3, .053))
    return union(*d)

LEAN = lambda t: smooth(.40, 1.0, t)                                                                 # the first lame of a tasset rolls inwards under the fauld
UNDER = dict(F=(.012, .027), S=(.012, .012), B=(.008, .008)); FIRST = dict(F=(-45, 46, .994, .905), S=(57, 129, 1.000, .895), B=(137, 191, .990, .890)); HANG = .48
SWING = dict(F=((.65, .875), (.69, .875), (.81, .87), (.905, .76), (.99, .24), (1.03, 0)), S=((.65, .62), (.69, .62), (.81, .52), (.905, .35), (.99, .12), (1.03, 0)))
def swing(kind, z, side='l'):
    """Weights of what hangs in front of (F) or beside (S) a thigh: at height z it takes part in this share of the turn of the thigh. Everything at the same height moves alike, so the lames slide together
    like a telescope and ride on the thigh, and neither cut through each other nor through straps, chains and keys. Within one lame that is a bend of a few degrees"""
    z = np.asarray(z, float); e = np.mean([np.interp(z + d, *np.array(SWING[kind]).T) for d in np.linspace(-.015, .015, 7)], 0); own, bone = dict(F=(.6, 'tasset_f_'), S=(.35, 'tasset_b_'))[kind]
    lo, hi = np.minimum(e / own, 1), np.clip((e - own) / (1 - own), 0, 1); return {'pelvis': 1 - lo, bone + side: lo * (1 - hi), 'thigh_' + side: lo * hi}
def hangs(kind, parts, side='l', of=None):
    for p in parts: z = np.concatenate(p.v)[:, 2]; p.W = swing(kind, z if of is None else of(p, z), side)
def lean(kind, a, z):
    """how far the first lame leans in at angle a and height z (for what lies on it)"""
    a0, a1, z1, z0 = FIRST[kind]; return lerp(*UNDER[kind], np.clip((a - a0) / (a1 - a0), 0, 1)) * LEAN(np.clip((z - z0) / (z1 - z0), 0, 1))

UPPER, LOWER, LOIN, FIRST_LAME = dict(spine_03=.67, spine_02=.33), dict(spine_02=.88, spine_01=.12), dict(spine_02=.6, spine_03=.4), dict(spine_01=.8, pelvis=.2)      # the plates of the waist share the bend of the spine, so that each has to slide only a little on the next
def share(w, *names):
    for p in PARTS:
        if p.name.startswith(names): p.W = {b: np.full(p.nv, k) for b, k in w.items()}

def build(B):
    T = Fast(B.torso(), .87, 1.60); sym = lambda f: (lambda t: -f(t), f); CH = Fast(CHEST, 1.08, 1.53, 180, 60)
    # ------------------------------------------------------------------------------------------------ breastplate
    ridge_ = lambda A, z, s, t: .013 * keel(A, 13, .03) * smooth(1.240, 1.302, z)
    def fine(A, z, s, t): ph, rh = polar(CH, A, z); d = sunburst(ph, rh); return fan(ph, rh, (-32, 32, -64, 64, -96, 96), .0060) + roof(d, .0016, .004) + .0012 * (smooth(.0016, .0004, np.abs(rh - .0505)) - 1.2 * smooth(.0012, .0003, np.abs(rh - .0475)))
    drawing = lambda A, z, s, t: sunburst(*polar(CH, A, z))
    arm_ = curve((0, 90), (.22, 91), (.42, 84), (.62, 66), (.80, 54), (1, 50)); arm = lambda t: arm_(.0787 + .9213 * np.asarray(t, float)); neck = lambda s: 1.446 + .070 * np.abs(2 * s - 1) ** 1.7
    sheet('Breast', surf(CH, sym(arm), (1.165, neck), 0.0), 'spine_03', n=(35, 22), shape=ridge_, band=.017, band_edges='aAB', rim_edges='aAB', rim=.0044, rim_seg=4, ks=[(.5, .005)], style=dict(orn='sunburst'), dens=1.35, fine=fine, inlay=drawing)
    # two belly plates over it, each rising to a cusp like a flame
    # they share the bend of the spine, and the lower edge of the first one runs into the second like a cone, so that they slide instead of cutting each other when he turns
    # the lower edge of the second one arches over the buckle: when he leans forward in his walk it comes down seven centimetres
    arch = lambda s: .72 * (1 - smooth(.16, .60, np.abs(2 * np.asarray(s, float) - 1))) + .34 * cusp(s, .5, .15); front = lambda A: 1 - smooth(48, 80, np.abs(A))
    for i, (z0, base, h, w, zz, off, wt, n) in enumerate(((1.128, 1.196, .092, .15, .012, .0100, UPPER, (41, 12)), (lambda s: 1.100 + .024 * arch(s), 1.150, .066, .14, .010, .0200, LOWER, (41, 9)))):
        pk = lambda s, base=base, h=h, w=w, zz=zz: base + h * cusp(s, .5, w, .95) + zz * (cusp(s, .17, .055, 1.1) + cusp(s, .83, .055, 1.1)); fl = lambda A, z, s, t, i=i: (.013, .015)[i] * keel(A, (17, 23)[i], .03) * (1 if i else smooth(1.208, 1.252, z)); ff = lambda A, z, s, t: .0050 * np.maximum(keel(np.abs(A) - 60 + 26 * t, 16, .05), keel(np.abs(A) - 34 + 16 * t, 11, .05)) * smooth(1, .8, t)
        sheet(f'Plackart_{i + 1}', surf(CH, (-90, 90), (z0, pk), lambda A, z, s, t, off=off, i=i: off + (.004 * smooth(.35, 0, t) + .007 * smooth(.60, 0, t) * front(A) if i else -.0090 * smooth(1.192, 1.140, z))), 'spine_02', n=n, shape=fl, band=.0105, band_edges='aAB', rim=.0036, rim_edges='aAB', ks=[(.5, .005), (.17, 0), (.83, 0)], style=dict(orn='flame'), dens=1.15, fine=ff, hem=.0034 if i else 0.0, hem_edges='b' if i else ''); share(wt, f'Plackart_{i + 1}')
    # ------------------------------------------------------------------------------------------------ back: shoulder blades, spine groove
    armb = curve((0, 91), (.3, 91), (.55, 80), (.75, 62), (1, 50)); bk = lambda A, z, s, t: .015 - .0085 * smooth(1.33, 1.22, z) * np.abs(np.sin(rad(A))) ** 2 + .022 * bump(np.abs(A - 180), 42, 24) * bump(z, 1.40, .09) + .006 * bump(z, 1.3, .15)
    def bp(A, z): x = T(A, z)[..., 0]; dz = 1.545 - z; return np.degrees(np.arctan2(x, dz)), np.hypot(x, dz)                      # wings of flame over the shoulder blades
    def back_ink(A, z, s, t): ph, rh = bp(A, z); ph = np.abs(ph); return union(*[flame(rad(ph - q) * rh, rh, L, .0092, .85, 0, 2, .090) for q, L in ((18, .345), (36, .315), (54, .265), (72, .215))], *[flame(rad(ph - q) * rh, rh, L, .0074, .75, .0085, 2.2, .090) for q, L in ((27, .235), (45, .220), (63, .195))])
    sheet('Back', surf(T, (lambda t: 180 - armb(t), lambda t: 180 + armb(t)), (1.150, lambda s: 1.515 - .030 * np.cos((2 * s - 1) * math.pi / 2)), lambda A, z, s, t: bk(A, z, s, t) - .0045 * smooth(1.200, 1.158, z)), 'spine_03', n=(29, 17), band_edges='aAB', rim_edges='aAB', shape=lambda A, z, s, t: -.012 * bump(A, 180, 9) * smooth(1.48, 1.40, z) + .009 * keel(np.abs(A - 180) - 26 - 14 * smooth(1.2, 1.45, z), 11, .06) * smooth(.05, .3, t) * smooth(1, .8, t), band=.015, rim=.0038, dens=1.0, fine=lambda A, z, s, t: roof(back_ink(A, z, s, t), .0015, .004) + .0050 * np.max([keel(rad(np.abs(bp(A, z)[0]) - q) * bp(A, z)[1], .012 + .05 * bp(A, z)[1], .05) for q in (27, 45, 63)], 0) * smooth(.09, .14, bp(A, z)[1]), inlay=back_ink)
    # two lames over the small of the back, the counterpart of the belly plates
    for i, (z0, z1, h, off, wt) in enumerate(((1.126, 1.194, .036, .0085, LOIN), (1.092, 1.147, .024, .0170, LOWER))):
        lo_ = (lambda s: 1.092 + .016 * smooth(.30, .5, np.abs(s - .5)) ** 1.5) if i else z0
        of = (lambda A, z, s, t: bk(A, z, s, t) + .0170 + .0090 * smooth(.62, .05, t)) if i else (lambda A, z, s, t: bk(A, z, s, t) + .0085 + .0030 * bump(z, 1.172, .030) - .0085 * smooth(1.166, 1.132, z))
        sheet(f'Loin_{i + 1}', surf(T, (94, 266), (lo_, lambda s, z1=z1, h=h: z1 + h * cusp(s, .5, .14)), of), 'spine_02', n=(25, 6), shape=lambda A, z, s, t, i=i: .006 * keel(A - 180, 14, .08) * (1 if i else smooth(1.150, 1.175, z)), band=.0105, band_edges='aAB', rim=.0034, rim_edges='aAB' + ('b' if i else ''), dens=.9)
        share(wt, f'Loin_{i + 1}')
    # dorsal ridge: broad overlapping vertebrae, each with a thick thorn that leans down the back
    for i, (z, L, bn) in enumerate(((1.444, .084, 'spine_03'), (1.378, .100, 'spine_03'), (1.308, .096, 'spine_03'), (1.236, .078, 'spine_03'), (1.168, .056, 'spine_02'))):
        c = T(np.array(180.0), np.array(z), .016); w = .046 - .003 * i; K = np.array([[[x * w * k, c[1] + d, z + h] for x in (-1, -.5, 0, .5, 1)] for k, d, h in ((.60, .002, .052), (1.0, .010, .024), (1.0, .015, -.014), (.22, .017, -.056))]); K[:, 2, 1] += np.array([.010, .017, .020, .014]); K[:, [0, 4], 1] -= .006
        if i == 4: K[..., 1] += np.array([.0060, .0145, .0155, .0205])[:, None]; K[3, 2, 1] -= .008       # rides on the loin lames
        N_ = Net(K); F = lambda s, t, o=0.0, N_=N_: N_(s, t, o); sheet(f'Vert_{i}', F, bn, n=(11, 8), band=.0075, band_h=.0012, rim=.0028, rim_seg=3, ks=[(.5, .003)], dens=1.0)
        spike(f'Fin_{i}', c + [0, .025 + .0115 * (i == 4), .004], [0, .86, .34 - .10 * i], [0, .05, -.50], L, .0125, bn, flat=.60, edge=.05, seg=8, rings=7, collar=1.55, seed=30 + i)
    share(LOIN, 'Vert_4', 'Fin_4')
    # ------------------------------------------------------------------------------------------------ gorget: a collar of rays that lies on breast and shoulders
    dA = lambda s, a: (360 * s - 180 - a + 180) % 360 - 180; RP = [(.5, .058, .050), (.385, .046, .036), (.615, .046, .036), (.28, .066, .044), (.72, .066, .044), (.17, .030, .036), (.83, .030, .036), (.07, .040, .040), (.93, .040, .040)]
    rl = lambda s: 1.436 + .058 * np.abs(2 * s - 1) ** 2.2 - np.max([h * cusp(s, c, w, 1.0) for c, h, w in RP], 0); aw = curve((0, 86), (1, 86)); XW = lambda A, z: np.abs(CH(A, z)[..., 0])
    ray_fine = lambda A, z, s, t: roof(ray_ink(A, z, s, t), .0014, .004); ray_ink = lambda A, z, s, t: union(*[flame((s - c) * .40, (z - (1.436 + .058 * np.abs(2 * c - 1) ** 2.2 - h)) - .020, .75 * h + .012, .0042 + .02 * h, .9) for c, h, w in RP])
    sheet('Rays', surf(CH, (-74, 74), (rl, lambda s: 1.476 + .034 * np.abs(2 * s - 1) ** 2), lambda A, z, s, t: .0145 + .0045 * smooth(.35, 0, t) + .004 * keel(A, 13, .03)), 'spine_03', n=(17, 7), shape=lambda A, z, s, t: .0060 * np.max([keel((s - c) / w, 1.2, .05) * (h / .098) ** .5 for c, h, w in RP], 0) * smooth(.95, .5, t), band=.0085, band_edges='b', rim=.0036, rim_edges='aAb', ks=[(c, 0) for c, h, w in RP] + [(c + e * w * .75, 0) for c, h, w in RP[:5] for e in (-1, 1)], style=dict(orn='flame'), dens=1.35, fine=ray_fine, inlay=ray_ink)
    #              t     rx    front  back    y0    z front  z side  z back
    SD = Saddle([(-.30, .236, .216, .148, -.012, 1.424, 1.538, 1.440), (0.00, .206, .196, .134, -.012, 1.452, 1.566, 1.500), (.30, .168, .156, .120, -.014, 1.500, 1.590, 1.556), (.62, .124, .116, .104, -.018, 1.542, 1.616, 1.594), (.85, .1055, .098, .1020, -.022, 1.566, 1.630, 1.618), (1.0, .1020, .094, .1005, -.024, 1.584, 1.640, 1.634)])
    lo = lambda s: .02 - .06 * cusp(dA(s, 0), 0, 12, 1.0) - .30 * cusp(dA(s, 180), 0, 13, 1.0) - .10 * np.maximum(cusp(dA(s, 145), 0, 9), cusp(dA(s, -145), 0, 9))
    sheet('Gorget', surf(SD, (-180, 180), (lo, .70), lambda A, z, s, t: .005 + .004 * smooth(.3, 0, t)), 'spine_03', n=(37, 9), closed=True, shape=lambda A, z, s, t: .010 * keel(A, 15, .05) * (1 - .4 * t), band=.0135, rim=.0038, ks=[(.5, .004)], style=dict(orn='script'), dens=1.35)
    lame_set('NeckLame', SD, (-180, 180), [(.80, .985), (.64, .86)], ['neck_01', 'neck_01'], off=-.001, lift=-.0035, flare=-.002, n=(29, 5), closed=True, rim=.0024, rim_seg=3, rim_edges='B', shape=lambda A, z, s, t: .006 * keel(A, 20, .06), dens=.7)
    K = 9
    for i in range(K):                                                                                                      # the halo: points fan out behind the helm, tall at the back. It ends short of the shoulders: there the pauldrons come up to it when he lifts his arms, and the helm when he turns his head (clash.py --gap)
        a = lerp(157, 205, i / (K - 1)); u = abs(a - 180) / 25; e = smooth(.30, 1, u); L = lerp(.190, .118, u ** 1.3) * (.90 if i == K - 1 else 1.0 if i % 2 == 0 else .60); c = SD(np.array(a), np.array(.42 + .09 * e), .006); o = np.array([math.sin(rad(a)), -math.cos(rad(a)), 0]); brk = {6: .55, 1: .70}.get(i)
        spike(f'Point_{i:02d}', c, np.array([0, 0, 1.0]) * .74 + o * lerp(.70, .56, e) - np.array([np.sign(o[0]) * .18 * e, 0, 0]), np.array([0, 0, .30]) - o * .08, L, .0062, 'spine_03', flat=2.2 if i % 2 == 0 else 1.7, edge=.08, seg=8, rings=6, collar=0, sink=.012, fat=.55, power=1.05, broken=brk, seed=60 + i, mat='gold', style=dict(kind='ray'), dens=1.1)
    # sun boss on the breast
    n = unit(CH(np.array(0.0), np.array(SUN), 1.) - CH(np.array(0.0), np.array(SUN), 0.) + np.array([0, 0, .10])); c = CH(np.array(0.0), np.array(SUN), .0115); collar_ring('SunBoss', c - n * .004, n, [0, 0, 1], .024, .044, .015, 'spine_03', 1.0, 24, rivets=0, style=dict(orn='sunboss')); boss('SunCore', c + n * .0066, n, [0, 0, 1], .0290, .0115, 'spine_03', lambda x, y: crown_ink(x, y - .0010, .076), 24, 4, dens=1.8)
    # ------------------------------------------------------------------------------------------------ fauld: three pointed lames flaring over the hips
    fa = lambda A, z, s, t: fauld_off(z); fp = [(0, .030, 13), (180, .026, 14), (72, .020, 12), (-72, .020, 12), (120, .012, 10), (-120, .012, 10), (36, .012, 10), (-36, .012, 10)]
    tip = lambda s: np.max([h * cusp(dA(s, a), 0, w, 1.0) for a, h, w in fp], 0)
    for i, (z0, z1, bn) in enumerate(((1.080, lambda s: 1.124 + .028 * smooth(112, 74, np.abs(dA(s, 0))), 'spine_01'), (1.036, lambda s: 1.069 + .014 * smooth(100, 170, np.abs(dA(s, 0))), 'pelvis'), (.990, 1.051, 'pelvis'))):
        o = lambda A, z, s, t, i=i: fa(A, z, s, t) + (2 - i) * .0042 + (.007 if i else -.0008) * smooth(.6, 0, t) ** 1.3 - .0045 * (i == 1) * smooth(.45, 1, t)                 # the second one ends behind the belt and leans in there: when he bends, nothing of it comes through the first one. The first one has no border: its edge lies flat behind the belt. In front it reaches high up behind the plackart, so that nobody looks into him from below
        sheet(f'Fauld_{i + 1}', surf(T, (-180, 180), (lambda s, z0=z0, i=i: z0 - (tip(s) if i else .034 - .014 * smooth(95, 150, np.abs(dA(s, 0)))) + .008 * (i == 1) * cusp(dA(s, 0), 0, 13, 1.0), z1), o), bn, n=(41, 6), closed=True, band=.0100 if i else 0.0, band_edges='b', rim=.0036 if i else 0.0, rim_edges='b', shape=lambda A, z, s, t, i=i: (.008 if i else .0025) * np.max([keel(dA(s, a), w * 1.1, .05) * (h / .03) ** .5 for a, h, w in fp], 0) * smooth(1, .5, t), inner='iron' if i == 2 else None, ks=[((a + 180) / 360, 0) for a, h, w in fp if a < 180])
    share(FIRST_LAME, 'Fauld_1')
    # ------------------------------------------------------------------------------------------------ tassets: long blades of three lames, side edges plain, points kicked out
    def lappet(name, S, a, zs, bone, off, tipd, n=(13, 6), kick=.012, nicks={}, crest=(.84, .56), under=UNDER['F'], lower=((.0085, .0200), (.0080, .0200)), hang=(HANG, .74, 1.0), wide=.0035, kind=None, **k):
        """three lames on one hinge. crest = where the ridge of the first one begins, under = how far its hidden upper end leans in (inner side, outer side): it travels up into the fauld when the thigh is raised, kind = F or S: see swing(), otherwise hang = how much of the swing of the hinge each lame takes part in, the rest stays with the pelvis"""
        for i, (z1, z0) in enumerate(zs):
            last = i == len(zs) - 1; m = len(zs); q0 = len(PARTS)
            o = lambda A, z, s, t, i=i: off + wide * smooth(1.0, .2, t) * (i > 0) + (m - 1 - i) * .0062 - (lerp(*under, s) * LEAN(t) if i == 0 else lerp(*lower[i - 1], s) * smooth(.62, 1.0, t)) + kick * smooth(.6, 0, t) ** 1.4 * (.4 + .6 * cusp(s, .5, .30, 1.4))
            tp = tipd * (1.9 if last else 1.0); w = .22 if last else .17; sheet(f'{name}_{i + 1}', surf(S, a(i) if callable(a) else a, (lambda s, z0=z0, tp=tp, w=w: z0 + tp * .45 - tp * (.62 * cusp(s, .5, w, 1.0) + .38 * (1 - np.abs(2 * s - 1) ** 1.5)), z1), o), bone, n=n, band=.0125 if last else .0095, band_edges='abA' if last else 'b', rim=.0034, rim_edges='abA', inner='lining', th=.0068 if i == 0 else .0042, shape=lambda A, z, s, t, i=i: .011 * keel(s - .5, .34, .035) * (smooth(*crest, t) if i == 0 else 1), ks=[(.5, .004)] + (nicks[i].ks if nicks.get(i) else []), nick=nicks.get(i), style=dict(orn='flame' if last else 'leaf'), **k)
            if kind: hangs(kind, PARTS[q0:])
            for p in [] if kind else PARTS[q0:]:
                if hang[i] < 1: p.W = {'pelvis': np.full(p.nv, 1 - hang[i]), bone: np.full(p.nv, hang[i])}
    front, side = (TF, lambda i: (-45 + 2 * i, 46 - 2 * i), [(.994, .905), (.930, .810), (.835, .690)], 'tasset_f_l', .004, .036), (TB, lambda i: (57 + 1 * i, 129 - 2 * i), [(1.000, .895), (.920, .790), (.815, .665)], 'tasset_b_l', .008, .036)
    n0 = len(PARTS); lappet('TassetF.L', *front, kind='F'); lappet('TassetS.L', *side, kind='S', nicks={1: bite([(.615, 0), (.668, .22), (.700, .05), (.735, 0)])}, under=UNDER['S'], lower=((.0100, .0100), (.0080, .0080)), wide=.0085)
    lappet('TassetB.L', TB, lambda i: (137, 191), [(.990, .890), (.915, .795), (.820, .700)], 'tasset_b_l', .004, .030, n=(11, 6), crest=(.42, .16), under=UNDER['B'], lower=((.0085, .0085), (.0050, .0050)))
    mirrored(PARTS[n0:])
    def right(name, nicks, *w, **k):
        """the lames of nicks= once more for the right side alone (None = undamaged)"""
        n1 = len(PARTS); lappet(name + '.L', *w, nicks=nicks, **k); new = PARTS[n1:]; del PARTS[n1:]
        for p in new:
            if int(p.name.split('_')[1]) - 1 in nicks: p.xform(np.diag([-1., 1, 1])); p.name, p.bone = p.name.replace('.L', '.R'), swap(p.bone); p.W = {swap(b): w for b, w in p.W.items()} if p.W else None; p.style['mirror'] = True; PARTS[next(i for i, q in enumerate(PARTS) if q.name == p.name)] = p
    right('TassetF', {2: bite([(.33, 0), (.395, .055), (.455, .035), (.505, .27), (.550, .18), (.605, .055), (.67, 0)])}, *front, kind='F'); right('TassetS', {1: None}, *side, kind='S', under=UNDER['S'], lower=((.0100, .0100), (.0080, .0080)), wide=.0085)                       # a point snapped off, an axe stroke in the hip
