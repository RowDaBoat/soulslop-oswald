"""Pauldrons. Nested shells round the shoulder joint, so they slide like a fan: mantle (clavicle) > cop, lame 1 (pauldron helper) > lame 2 > arm lames (upperarm).
Every shell is drawn from its *points*: a ridge runs from the neck to each point, the edge is scooped out between them and the points kick outwards.
Left: colossal, standing guard for the neck, five horns. Right (mace arm): lower and swept back, three horns, one of them snapped."""
from forge import *

def make(B, g):
    J, E = B.head('upperarm_l'), B.head('lowerarm_l'); d = unit(E - J); up = np.array([.744, 0, .668]); fr = np.array([0, -1., 0]); C = J + np.array([.006, .004, .004]); R0 = g['R']
    sh = lambda k: Box(C, -d, up, fr, (R0 * k * .97, R0 * k, R0 * k * .885))
    def shell(name, k, b0, b1, am, pk, bone, n, flare=.012, kick=.010, ridge=.011, scoop=5.0, band=.0135, rim=.0038, inner='lining', edges='abA', back=0.0, dens=1.1, orn='leaf', nick=None, top='', crush=None, **kw):
        """pk = [(a, height in degrees, half width in degrees)], b1 = lower edge between the points, back = how far the edge drops towards the back, crush = dict(a, at, n, fold): the point at angle a is bent (fold > 0 outwards, < 0 inwards, there is only a centimetre of room), the crease runs through at = (metres sideways, metres above the point) at right angles to n"""
        S = sh(k); at = lambda s: lerp(-am, am, s); dip = lambda a: np.clip(sum(h * cusp(a, c, w, 1.12) for c, h, w in pk), 0, max(h for _, h, _ in pk)); lo = lambda s: b1 + dip(at(s)) - scoop * (np.abs(at(s)) / am) ** 6 + back * smooth(20, -100, at(s))
        off = lambda a, b, s, t: flare * smooth(.55, 0, t) ** 1.5 + kick * np.clip(sum(h / pk[0][1] * cusp(at(s), c, w * .9, 1.3) for c, h, w in pk), 0, 1) * smooth(.42, 0, t) ** 1.2
        shape = lambda a, b, s, t: ridge * np.max([keel(at(s) - c, w * 1.05, .035) * (.55 + .45 * h / pk[0][1]) for c, h, w in pk], 0) * smooth(1.02, .62, t)
        if crush:
            whole, tip_, m_ = shape, float(lo(np.array((crush['a'] + am) / (2 * am)))), unit(np.array(crush['n']))
            def shape(a, b, s, t):
                x, y = rad(at(s) - crush['a']) * R0 * k * np.sin(rad(b)), rad(tip_ - b) * R0 * k; u = (x - crush['at'][0]) * m_[0] + (y - crush['at'][1]) * m_[1]; v = (x - crush['at'][0]) * m_[1] - (y - crush['at'][1]) * m_[0]; g_ = smooth(.075, .045, np.abs(x)); f = .0035 * np.logaddexp(0, u / .0035)
                return whole(a, b, s, t) + g_ * np.sign(crush['fold']) * (abs(crush['fold']) * f * (1 + .20 * np.sin(v * 150 + .6)) - .0034 * np.exp(-((u + .0045) / .0060) ** 2) + .0018 * np.sin(v * 210 + 1.9) * smooth(-.016, .004, u))      # the steel folds along the crease, gives way in front of it and buckles
        RK, ord_, he = R0 * k, sorted(pk), rad(b1 - b0) * R0 * k; mids = [((p[0] + q_[0]) / 2, min(p[1], q_[1])) for p, q_ in zip(ord_[:-1], ord_[1:])]                      # gilded flames: a long one up every ridge, a licking one between
        ink = lambda a, b, s, t: union(*[flame(rad(at(s) - c) * RK * np.sin(rad(b)), rad(float(lo(np.array((c + am) / (2 * am)))) - b) * RK - band - .004, he * (.62 + .50 * h / pk[0][1]), .0050 + .10 * band, .85) for c, h, w in pk], *[flame(rad(at(s) - c) * RK * np.sin(rad(b)), rad(float(lo(np.array((c + am) / (2 * am)))) - b) * RK - band - .003, he * .55, .0040 + .06 * band, .8, .0045 * (-1) ** i, 2) for i, (c, h) in enumerate(mids)])
        fine = lambda a, b, s, t: roof(ink(a, b, s, t), .0015, .004) + .0036 * np.max([keel(at(s) - c, 9.0, .05) for c, h in mids], 0) * smooth(.98, .7, t) * smooth(.02, .2, t)
        q = sheet(name + '.L', surf(S, tuple((lambda t, k=k: k * am * (1 - (.17 if top else 0) * smooth(.45, 1, t))) for k in (-1, 1)), (lo, b0), off), bone, n=n, fine=fine, inlay=ink, shape=shape, band=band, band_edges=edges, rim=rim, rim_edges=edges + top, inner=inner, ks=[((c + am) / (2 * am), .0045) for c, h, w in pk] + (nick.ks if nick else []), nick=nick, style=dict(orn=orn, peaks=str([c for c, _, _ in pk])), dens=dens, **kw); q.S = S; q.lo = lambda a: lo((a + am) / (2 * am)); return q
    M = shell('Mantle', 1.0, g.get('hole', 21), 58, 114, g['mantle'], 'clavicle_l', (37, 12), flare=.016, kick=.016, ridge=.014, band=.0170, rim=.0046, dens=1.3, orn='flame', back=6, nick=g.get('nickM'), top='' if g.get('haute') else 'B')                                    # a rolled edge round the neck where no haute-piece covers it
    if g.get('haute'):                                                                              # standing guard for the neck, cut into flames, higher towards the back
        S = sh(1.0); hp, aa = g['haute'], (lambda s: lerp(-112, 84, s)); base = lambda s: S(aa(s), 25.0, .006); pks = [(.16, .30, .065), (.34, .62, .075), (.54, 1.0, .085), (.72, .66, .070), (.88, .34, .060)]
        hh = lambda s: hp * (.42 * np.clip(np.sin(np.clip(s, 0, 1) * math.pi), 0, 1) ** .6 + sum(h * .62 * cusp(s, c, w, 1.1) for c, h, w in pks)) + .004; oz = np.array([0, 0, 1.0]); prof = curve((0, .002), (.25, -.012), (.6, -.006), (1, .020))
        outw = lambda s: unit(np.stack([np.cos(rad(aa(s) * .92)), -np.sin(rad(aa(s) * .92)), 0 * s], -1))
        def FH(s, t, o=0.0): s, t = np.broadcast_arrays(np.asarray(s, float), np.asarray(t, float)); w = outw(s); return base(s) - oz * .012 + oz * (hh(s) * t)[..., None] + w * (prof(t) - .006 + np.asarray(o, float))[..., None]
        hk = lambda a, b, s, t: union(*[flame((s - c) * .30, t * hh(np.array(c)) - .012, hp * (.36 + .42 * h), .0058, .9) for c, h, w in pks], *[flame((s - c) * .30, t * hh(np.array(c)) - .012, hp * .40, .0046, .8, .004, 2) for c in (.25, .44, .63, .80)])
        sheet('Haute.L', FH, 'clavicle_l', n=(37, 9), inlay=hk, fine=lambda a, b, s, t: roof(hk(a, b, s, t), .0014, .004), shape=lambda a, b, s, t: .0060 * np.max([keel((s - c) / w, 1.25, .05) for c, h, w in pks], 0) * smooth(0, .3, t), band=.0135, band_edges='aAB', rim=.0036, rim_edges='aAB', inner='iron', ks=[(c, .003) for c, h, w in pks] + g['nickH'].ks, nick=g['nickH'], style=dict(orn='flame'), dens=1.15)
    cop = shell('Cop', .935, 40, 92, 112, g['cop'], 'pauldron_l', (33, 9), flare=.014, kick=.013, nick=g.get('nickC'), crush=g.get('crush'))
    l1 = shell('Lame1', .880, 80, 114, 108, g['l1'], 'pauldron_l', (29, 7), flare=.012, kick=.010, ridge=.009)
    l2 = shell('Lame2', .825, 102, 136, 102, g['l2'], 'pauldron_l', (27, 6), flare=.010, kick=.008, ridge=.008, dens=1.0)
    for p in PARTS[-2:]: p.W = {'pauldron_l': np.full(p.nv, .5), 'upperarm_l': np.full(p.nv, .5)}
    # ---- horns and thorns grow out of the ridges, just above the points
    def thorn(q, a, up_, L, r, lean, bend, nm, brk=None, seed=0, **kw):
        b = float(q.lo(np.array(float(a)))) - up_; A, Bb = np.array(float(a)), np.array(b); nrm = unit(q.S(A, Bb, 1.) - q.S(A, Bb, 0.)); t = float((Bb - 0) * 0); s = (a + 0) / 1
        h = q.S(A, Bb, .0); st = q.style; down = unit(q.S(A, Bb + 1., 0.) - h); c = h + nrm * (g_off(q, a, b)); dirn = unit(nrm * lean[0] + down * lean[1] + np.array(lean[2]))
        return spike(nm + '.L', c, dirn, np.asarray(bend, float), L, r, q.bone, seed=seed, broken=brk, up=nrm, seat=seat_on(q.patch, c, nrm), **kw)
    def g_off(q, a, b):
        """height of the finished surface above the bare shell at (a, b)"""
        p = q.patch; A, Bb = p.AB(*np.meshgrid(p.gs, p.gt)); i = np.argmin((A - a) ** 2 + (Bb - b) ** 2); P = p.P.reshape(-1, 3)[i]; return float(np.linalg.norm(P - q.S.c) - np.linalg.norm(q.S(np.array(float(A.flat[i])), np.array(float(Bb.flat[i])), 0.) - q.S.c)) - .0010
    for i, (a, u_, L, r, brk, *own) in enumerate(g['horns']):                                             # (lean, bend): how they leave the plate and where they curve to. The front ones keep clear of the visor
        lean, bend = own or ((1.0, .05, (.62, .10, -.10)), (-.52, .24, .62)); thorn(M, a, u_, L * 1.10, r * 1.12, lean, bend, f'Horn_{i}', brk, 100 + i, flat=.60, edge=.10, seg=8, rings=9, collar=1.6, rivets=4, dens=1.25, power=1.15)
    bare = g.get('bare', ())                                                                             # thorns that would come through the cape
    for i, (c, h, w) in enumerate(g['cop']):
        if ('cop', i) in bare: continue
        thorn(cop, c, 6.5, g['copL'] * (h / g['cop'][0][1]) ** .8, .0135, (1.0, .35, (0, 0, .10)), [0, .10, .62], f'CopThorn_{i}', None, 120 + i, flat=.62, edge=.10, rings=7, rivets=3, dens=1.1)
    for i, (c, h, w) in enumerate(g['l1']): thorn(l1, c, 6.0, g['copL'] * .80 * (h / g['l1'][0][1]) ** .8, .0115, (1.0, .45, (0, 0, .05)), [0, .08, .60], f'L1Thorn_{i}', None, 130 + i, flat=.62, edge=.10, rings=6, rivets=3)
    for i, (c, h, w) in enumerate(g['l2'][:g.get('l2n', 9)]):
        if ('l2', i) in bare: continue
        for p in thorn(l2, c, 6.0, g['copL'] * .60 * (h / g['l2'][0][1]) ** .8, .0100, (1.0, .5, (0, 0, .0)), [0, .06, .55], f'L2Thorn_{i}', None, 140 + i, flat=.62, edge=.10, rings=5, rivets=0): p.W = {'pauldron_l': np.full(p.nv, .5), 'upperarm_l': np.full(p.nv, .5)}
    under([M, cop, l1, l2], C, d, up, fr, R0)
    # ---- lames on the arm itself
    Rv = Revolve(J + [0, .0060, 0], d, up, fr, lambda a, b: .0820 - .05 * (b - .10) + .004 * np.cos(rad(a)))
    lame_set('ArmLame.L', Rv, (-150, 150), [((lambda s: .172 + .016 * cusp(s, .5, .12)), .115), ((lambda s: .205 + .016 * cusp(s, .5, .12)), .155), ((lambda s: .236 + .016 * cusp(s, .5, .12)), .190)], 'upperarm_l', off=.001, lift=.0045, flare=.0, n=(19, 5), band=.0070, band_edges='b', rim=.0028, rim_edges='b', shape=lambda a, b, s, t: .006 * keel(a, 22, .05) + .006 * smooth(.6, 0, t), ks=[(.5, .005)], dens=.9)
    rivet_row(M, 'b', .027, .062, .0048, .08, .92, mat='gold', seg=8)

def under(shells, C, d, up, fr, R0):
    """What one sees when he lifts his arms: the rivets come through and are clenched over washers, two leathers carry the lames, a quilted cap sits on the shoulder and a strap holds the lowest lame to the arm"""
    half = {'pauldron_l': .5, 'upperarm_l': .5}; S0 = Shell(C, -d, up, fr, (1., 1., 1.)); at = lambda a, b, r: C + (S0(np.asarray(a, float), np.asarray(b, float), 0.) - C) * np.asarray(r, float)[..., None]
    for q in shells:
        p = q.patch; s = np.linspace(.04, .96, 240); g = p.gt; h = len(g) // 2 + 1; t = np.array([np.interp(.0215, np.maximum.accumulate(p.look(p.D['b'], np.full_like(g, x), g)[:h]), g[:h]) for x in s]); P = p.F(s, t, 0.0) - (n := p.normal0(s, t)) * .0040; L = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=1))]); m = int(L[-1] / .042); i = np.searchsorted(L, (np.arange(m) + .5) / m * L[-1])
        w = rivets(q.name + '_bk', P[i], -n[i], q.bone, .0056, .52, 6, 1, mat='iron', tex='under'); w.W = {b: np.full(w.nv, .5) for b in half} if q.W else None
    cop, l1, l2 = shells[1:]
    for i, a in enumerate((40, -34)):                                                                 # the leathers. They are riveted to every lame and hang a little loose between
        b = np.array([48, 58, 68, 77, 86, 95, 103, 111, 120, 129.]); r = np.interp(b, [48, 72, 84, 97, 107, 129], np.array([.935, .935, .880, .880, .825, .825]) * R0) - .0080 - .0050 * np.array([0, .8, .6, 1, .2, .9, .6, .2, .9, .3]); aa = a + 1.5 * np.sin(b * .09); P = at(aa, b, r * .985); N = unit(C + d * .02 - P)
        q = ribbon(f'Leather{i}.L', P, N, .027, .0032, 'pauldron_l', 'leather', style=dict(orn='strap')); V = np.concatenate(q.v); k = np.degrees(np.arccos(np.clip(unit(V - C) @ -d, -1, 1))); w = .5 * smooth(98, 110, k); q.W = {'pauldron_l': 1 - w, 'upperarm_l': w}
        for j, (bb, two) in enumerate(((54, 0), (86, 0), (122, 1))): k = np.argmin(np.abs(b - bb)); e = rivets(f'Leather{i}_r{j}.L', P[k:k + 1] + N[k:k + 1] * .0030, N[k:k + 1], 'pauldron_l', .0062, .5, 8, 2, mat='gold', tex='under'); e.W = {x: np.full(e.nv, .5) for x in half} if two else None
    pad = Box(C, -d, up, fr, (R0 * .76, R0 * .775, R0 * .69)); K = 17.0                                   # the quilted cap: sixteen rolls of tow between the seams, tied off at the edge
    puff = lambda a, b, s, t: .0075 * np.abs(np.cos(rad(a) * 180 / K)) ** .55 * smooth(0, .10, t) * smooth(1, .8, t) - .0045 * np.exp(-((b - 84) / 3.2) ** 2)
    q = sheet('Padding.L', surf(pad, (-K * 7.5, K * 7.5), (lambda s: 119 - 8 * np.abs(2 * s - 1) ** 3, 34), lambda a, b, s, t: -.021 * smooth(78, 120, b) ** 1.2), 'pauldron_l', n=(31, 6), shape=puff, rim=.0068, rim_seg=3, rim_edges='b', mat='lining', style=dict(kind='pad', gild=''), tex='under', dens=.8, ks=[((k - 7) * K / (K * 15) + .5 - .5 / 15, 0) for k in range(0, 16)][1:-1])
    w = .5 * smooth(70, 118, np.degrees(np.arccos(np.clip(unit(np.concatenate(q.v) - C) @ -d, -1, 1)))); q.W = {'pauldron_l': 1 - w, 'upperarm_l': w}
    a = np.linspace(98, 262, 13); u = np.linspace(-1, 1, 13); x = lerp(.122, .100, u * u); r = lerp(.1000, l2.S.r[1] * .80 - .004, np.abs(u) ** 2.2); uu, ff = unit(up - d * (up @ d)), np.cross(-d, unit(up - d * (up @ d))); ff = ff * np.sign(ff @ fr); P = C + d * x[:, None] + (uu * np.cos(rad(a))[:, None] + ff * np.sin(rad(a))[:, None]) * r[:, None]; N = unit(P - C - d * x[:, None])
    q = ribbon('ArmStrap.L', P, N, .024, .0032, 'pauldron_l', 'leather', style=dict(orn='strap')); q.W = {b: np.full(q.nv, .5) for b in half}; al = unit(np.gradient(P, axis=0)); e = buckle('ArmStrap_b.L', P[3] + N[3] * .0032, N[3], al[3], .024, 'pauldron_l', r=.0024); e.W = {b: np.full(e.nv, .5) for b in half}; PARTS[-1].W = {b: np.full(PARTS[-1].nv, .5) for b in half}

# damage: one flame of the standing guard snapped, axe strokes in the edges, on the right a blow from below has bent up the front point of the cop, its thorn is gone
LEFT = dict(bare=(('cop', 4), ('l2', 2)), nickH=bite([(.655, 0), (.690, .10), (.716, .40), (.742, .24), (.768, .04), (.790, 0)], 'B'), nickC=bite([(.752, 0), (.776, .17), (.792, .03), (.812, 0)]), R=.196, haute=.098, mantle=[(2, 13, 17), (44, 10, 14), (-42, 11, 15), (84, 6, 11), (-86, 7, 12)], cop=[(0, 11, 16), (42, 9, 13), (-42, 9, 13), (84, 6, 11), (-84, 6, 11)], l1=[(22, 10, 14), (-22, 10, 14), (64, 7, 12), (-64, 7, 12)], l2=[(0, 10, 15), (42, 7, 12), (-42, 7, 12)],
            horns=[(2, 25, .250, .0250, None, (1.0, .05, (.74, .10, -.10)), (-.42, .24, .64)), (44, 12, .118, .0200, None, (1.0, .22, (.60, .0, .0)), (.06, .02, .62)), (-42, 23, .215, .0230, None), (-86, 14, .140, .0180, None), (84, 9, .068, .0150, None, (1.0, .30, (.72, .0, .0)), (.24, .0, .48))], copL=.098)
RIGHT = dict(bare=(('cop', 1),), crush=dict(a=46, at=(.004, .034), n=(.42, -.91), fold=1.0), hole=15, nickM=bite([(.732, 0), (.753, .20), (.768, .05), (.788, 0)]), R=.180, mantle=[(-6, 13, 17), (38, 10, 14), (-50, 11, 15), (-92, 7, 12), (78, 6, 11)], cop=[(0, 12, 17), (46, 8, 14), (-46, 8, 14)], l1=[(0, 11, 16), (44, 7, 12), (-44, 7, 12)], l2=[(22, 9, 14), (-22, 9, 14)],
             horns=[(-6, 26, .215, .0240, .50), (38, 12, .108, .0190, None, (1.0, .22, (.60, .0, .0)), (.06, .02, .62)), (-50, 23, .205, .0220, None), (-92, 13, .105, .0160, None)], copL=.090, l2n=2)

def build(B):
    make(B, LEFT); n0 = len(PARTS); make(B, RIGHT)
    for p in PARTS[n0:]:
        p.xform(np.diag([-1., 1, 1])); p.name = p.name.replace('.L', '.R'); p.bone = swap(p.bone)
        if p.W: p.W = {swap(k): w for k, w in p.W.items()}
