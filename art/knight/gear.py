"""Belts, clasps and cord, pouch, dagger."""
from forge import *
from torso import TORSO, skirt_off
from cloth import cowl_w, STRAP, STRAP_N, STRAP_W, DIVE, BUCKLE

def under_strap():
    """points and normals of what lies on the shoulders: mantle, breast and back plate"""
    import torso, cloth; n, m = len(PARTS), len(RIVETS); torso.breast(); torso.back(); cloth.cowl(); q = [p for p in PARTS[n:] if p.name in ('Breast', 'Back', 'Cowl')]; C = [p for p in q if p.name == 'Cowl'][0]; del PARTS[n:], RIVETS[m:]
    return np.concatenate([p.PL.reshape(-1, 3) for p in q]), np.concatenate([p.NL.reshape(-1, 3) for p in q]), C.PL.reshape(-1, 3), C.NL.reshape(-1, 3)

def hull(p):
    """convex hull, counter-clockwise"""
    p = p[np.lexsort((p[:, 1], p[:, 0]))]
    def half(q):
        h = []
        for x in q:
            while len(h) > 1 and (h[-1][0] - h[-2][0]) * (x[1] - h[-2][1]) - (h[-1][1] - h[-2][1]) * (x[0] - h[-2][0]) <= 0: h.pop()
            h.append(x)
        return h[:-1]
    return np.array(half(p) + half(p[::-1]))

def clasps(CP, CN, SP, SN):
    """two sun discs on the outer roll of the mantle, a double cord between them"""
    ends = []
    for sd in (-1, 1):
        a = rad(41.) * sd; out = np.array([math.sin(a), -math.cos(a), .10]); az = np.arctan2(CP[:, 0], -(CP[:, 1] + .036)); ok = (np.abs(az - a) < .05) & (CP[:, 1] < .0); i = np.where(ok)[0][int(np.argmax(CP[ok] @ out))]; near = np.linalg.norm(CP - CP[i], axis=1) < .024; n = unit(unit(CN[near].mean(0)) + .8 * unit(out)); c = CP[i] - n * .0035; R = .0290
        if sd < 0: k = np.where(SP[:, 1] < -.03)[0]; k = k[int(np.argmin(np.linalg.norm(SP[k] - CP[i], axis=1)))]; n = unit(SN[max(k - 4, 0):k + 5].mean(0)); c = SP[k] + n * .0036                 # this one is pinned through the shield strap
        F = Fan(c, [0, 0, 1], n, lambda a_, r: .0062 * (1 - (r / R) ** 2) + .0034 * np.exp(-((r - .0215) / .0022) ** 2) + .0040 * np.exp(-(r / .0065) ** 2)); s = '.L' if sd > 0 else '.R'
        sheet('Clasp' + s, F, (0, 360), (.0012, R), cowl_w, closed=True, fine=lambda c_: .0024 * np.maximum(np.cos(rad(c_.A * 6)), 0) * smooth(.0065, .0095, c_.B) * smooth(.0200, .0172, c_.B) + .0008 * np.cos(rad(c_.A * 30)) * smooth(.0230, .0240, c_.B), rim=(None, None, None, 'cut:.0050'), mat='brass', res=.0011, imp=1.4, dens=1.5, wob=0); disc(PARTS[-1]); rivet(c + n * .0092, n, cowl_w, .0046, .8, 'steel'); ends.append(c + n * .003 - np.array([0, 0, .022]))
    a, b = ends; t = np.linspace(0, 1, 26)
    for k, sag in enumerate((.036, .060)):                                     # hangs from the discs, rests on the keel
        pts = a + (b - a) * t[:, None]; bow = 4 * t * (1 - t); pts[:, 2] -= bow * sag; pts[:, 1] += bow * (float(TORSO(0., pts[13, 2], .0205 + .003 * k)[1]) - pts[13, 1]); cord(f'CloakCord{k}', pts, .0033, cowl_w, 'leather', n=8, twist=55, amp=.28, lobes=3, res=.0022, imp=.85, dens=.8)

def guige(HP, HN, CP, CN):
    """shoulder strap of the shield: a taut loop from the right shoulder over breast and mantle to the left flank. Its path is the convex hull of all that lies below it.
    On the back it comes out from under the right shoulder plate, crosses the mantle, runs under the left one and dives below the cloth there: the simulated cape hangs over the rest"""
    a, b, c = STRAP; w = STRAP_N; e1 = unit((b + c) / 2 - a); e2 = np.cross(w, e1); n0 = len(HP) - len(CP); th = np.linspace(0, 2 * math.pi, 1600, endpoint=False)
    def loop(q):                                                              # hull in the plane, as distance from one common centre
        s = np.abs((q - a) @ w) < .012; H = hull(np.stack([(q[s] - a) @ e1, (q[s] - a) @ e2], 1)); return H
    O_, I_ = loop(HP), loop(HP[:n0]); mid = I_.mean(0); polar = lambda H: (lambda d, k: np.interp(th, np.r_[k[-1] - 2 * math.pi, k, k[0] + 2 * math.pi], np.r_[d[-1], d, d[0]]))(*(lambda D: (lambda A: (np.hypot(*D.T)[np.argsort(A)], np.sort(A)))(np.arctan2(D[:, 1], D[:, 0]) % (2 * math.pi)))(resample(H, .001, closed=True)[0][:-1] - mid))
    ro, ri = polar(O_), polar(I_); at = lambda r: a + (mid[0] + r * np.cos(th))[:, None] * e1 + (mid[1] + r * np.sin(th))[:, None] * e2; X = at(ro); w_ = smooth(*DIVE, X[:, 0]) * smooth(-.03, .03, X[:, 1]); H = at(lerp(ro, ri, w_)); H = np.roll(H, -int(np.argmax(H[:, 0])), 0)
    P, L = resample(H, .004, closed=True); T = unit(np.roll(P[:-1], -1, 0) - np.roll(P[:-1], 1, 0)); T = np.concatenate([T, T[:1]]); O = np.cross(T, w); O *= np.sign(np.sum(O * (P - P.mean(0))))
    below = P[:, 0] > .5 * sum(DIVE); tilt = np.array([(lambda m: float(np.clip(HN[m].mean(0) @ w, -.75, .75)) if m.any() else 0.)(np.linalg.norm(HP - p, axis=1) < .030) for p in P]) * np.where(below & (P[:, 1] > .03), .3, 1)
    for _ in range(12): tilt = (np.roll(tilt, 1) + tilt * 2 + np.roll(tilt, -1)) / 4; O = unit(np.roll(O, 1, 0) + O * 2 + np.roll(O, -1, 0))
    N = unit(O + w * tilt[:, None]); P = P + N * (.0022 - .0065 * smooth(DIVE[1] - .010, DIVE[1] + .004, P[:, 0]) * smooth(.176, .150, P[:, 0]) * smooth(.02, .05, P[:, 1]))[:, None];      # under the cloth it sinks into the padding, or it comes out again below the plate
    W_ = STRAP_W; strap('Guige', P, N, W_, .0040, cowl_w, res=.004, props=dict(wear=.8, grime=1.3), dens=1.1, crown=.15)
    # buckle on the back, where the camera sees it. Its loose end is slung over the strap once and hangs down on the mantle, as men-at-arms wore it
    def cloth_(p, n, r=.007, q=80): d = CP - p; h = d @ n; m = (np.linalg.norm(d - h[:, None] * n, axis=1) < r) & (np.abs(h) < .05); return float(np.percentile(h[m], q)) if m.any() else 0.      # height of the mantle over p along n
    i = int(np.argmin(np.linalg.norm(P - BUCKLE, axis=1))); up = 1 if P[min(i + 8, len(P) - 1), 2] > P[i, 2] else -1; j = lambda d: int(np.clip(i - up * round(d / .004), 0, len(P) - 1)); t = unit(P[j(.008)] - P[j(-.008)])
    sb = np.cross(N[i], t); need = max(cloth_(P[i] + sb * (a_ * (W_ / 2 + .0045) * 1.2) + t * b_ * .0126, N[i], .005, 90) for a_ in (-1, 0, 1) for b_ in (-1, 1)); buckle('GuigeBuckle', P[i] + N[i] * max(.0066, need), t, N[i], W_, cowl_w, size=1.2); seg = [j(d) for d in np.arange(-.010, .060, .004)]; strap('GuigeEnd', P[seg] + N[seg] * .0046, N[seg], W_ * .92, .0032, cowl_w, props=dict(wear=.9, grime=1.2), dens=1.1)
    k = j(.0215); sk = unit(np.cross(N[k], t)); strap('GuigeKeeper', [P[k] + sk * a_ * W_ / 2 + N[k] * b_ for a_, b_ in ((-1.05, -.0005), (-1.07, .0050), (-.90, .0090), (0, .0098), (.90, .0090), (1.07, .0050), (1.05, -.0005))], [unit(sk * a_ + N[k] * b_) for a_, b_ in ((-1, .1), (-1, .5), (-.35, 1), (0, 1), (.35, 1), (1, .5), (1, .1))], .0120, .0022, cowl_w, props=dict(wear=1., grime=1.3), dens=1.1)
    TL = .049; k = j(.046); c, n, sd = P[k], N[k], unit(np.cross(N[k], t)); sd = sd * np.sign(sd[2]); dn = unit(np.array([.10, 0, -1.])); dn = unit(dn - n * (dn @ n)); sl = W_ / 2 / abs(dn @ sd); s_ = np.r_[-sl - .010, -sl - .004, -sl + .001, -sl + .006, np.linspace(-sl * .4, sl * .4, 4), sl - .006, sl - .001, sl + .004, np.linspace(sl + .010, sl + TL, 24)]
    top = np.interp(s_, [-sl - .010, -sl - .004, -sl + .001, -sl + .006, sl - .006, sl - .001, sl + .004, sl + .014, 1], [-.004, .0030, .0068, .0098, .0098, .0070, .0042, .0026, .0026]); R_, RN = [], []
    for q, h in zip(s_, top):
        e_ = max(q - sl, 0) / (TL - .0); x_, z_ = (c + dn * q)[[0, 2]] + [.0030 * math.sin(e_ * 4.2) - .0040 * e_ ** 2, 0]
        if q < sl + .003: R_.append(c + dn * q + n * h); RN.append(n); continue
        m = np.hypot(CP[:, 0] - x_, CP[:, 2] - z_) + (CP[:, 1] < 0) < .012; R_.append([x_, float(np.percentile(CP[m, 1], 85)) + h, z_]); RN.append(unit(CN[m].mean(0)))
    R_, RN = np.array(R_), np.array(RN)
    for _ in range(6): R_[9:-1, 1] = np.maximum((R_[8:-2, 1] + R_[9:-1, 1] * 2 + R_[10:, 1]) / 4, R_[9:-1, 1] - .0004); RN[1:-1] = unit(RN[:-2] + RN[1:-1] * 2 + RN[2:])
    e_ = np.clip((s_ - sl) / TL, 0, 1); T_ = unit(np.gradient(R_, axis=0)); tw = rad(-5. * np.sin(e_ * 3.0)); RN = unit(RN - T_ * np.sum(RN * T_, 1)[:, None]); R_ = R_ + RN * (W_ * .40 * np.abs(np.sin(tw)) )[:, None]; RN = RN * np.cos(tw)[:, None] + np.cross(T_, RN) * np.sin(tw)[:, None]
    on_cloth = lambda Q: cowl_w(CP[np.concatenate([np.linalg.norm(q[:, None] - CP[None], axis=-1).argmin(1) for q in np.array_split(Q, 40)])])      # it moves exactly like the cloth below it
    strap('GuigeTail', R_, RN, W_ * .84, .0030, on_cloth, taper=lambda x: 1 - .94 * smooth(.84, 1, x) ** 1.4, props=dict(wear=.9, grime=1.2), dens=1.1); q = PARTS[-1]; q.rows = [int(len(q.P) * f) for f in (.18, .38, .52, .66, .80, .90)]
    for d in np.arange(-.42, .60, .052):
        r = j(d)
        if -.03 < d < .075 or r <= 2 or r >= len(P) - 3: continue
        if P[r, 1] < -.05 and P[r, 2] > 1.40: continue                                      # the clasp sits here
        rivet(P[r] + N[r] * .0046, N[r], cowl_w, .0050, .5, 'brass')
    return P, N

def belts():
    # waist belt over the joint of plackart and fauld. Both belts are laid on the finished lames (forge.settle), so they rest on every step instead of cutting through it
    import torso, legs; n, m = len(PARTS), len(RIVETS); torso.plackart(); torso.back(); torso.fauld(); below = [p for p in PARTS[n:] if p.group in ('Fauld', 'Culet', 'Plackart', 'BackPlackart')]
    with side('LR'): legs.tassets([p for p in below if p.group in ('Fauld', 'Culet')])
    below += [p for p in PARTS[n:] if p.name.startswith('TassetStrap')]; del PARTS[n:], RIVETS[m:]                        # the belts run over the ends of the straps that hold the tassets
    a = np.linspace(-65, -65 + 368, 60); P, N = on(TORSO, [(q, 1.088 - .003 * math.cos(rad(q))) for q in a], .0120, 180); P, N = settle(P, N, below, .034, turn=.5); P += N * (.0040 * smooth(168, 178, np.arange(180.)))[:, None]; strap('WaistBelt', P, N, .034, .0036, 'pelvis', props=dict(wear=1.2)); belt = PARTS[-1]
    k = 175; buckle('WaistBuckle', P[k] + N[k] * .0042, P[k + 1] - P[k - 1], N[k], .034, 'pelvis', size=1.15)
    # hip belt, slung low to the right, carries pouch and dagger
    P, N = on(TORSO, [(q, 1.045 + .034 * math.cos(rad(q - 60))) for q in np.linspace(-150, 210, 90)], .0200, 180); P, N = settle(P, N, below + [belt], .024, turn=.6); strap('HipBelt', P, N, .024, .0034, 'pelvis', props=dict(wear=1.1)); hip = PARTS[-1]; i = 58; buckle('HipBuckle', P[i] + N[i] * .0030, P[i + 1] - P[i - 1], N[i], .024, 'pelvis'); [rivet(P[j] + N[j] * .0040, N[j], 'pelvis', .0040, .55, 'brass') for j in range(8, 176, 12) if abs(j - i) > 6]
    # loose end of the waist belt, folded over it and hanging down over the hip belt
    Pt, Nt = on(TORSO, [(51, 1.092), (51, 1.062), (50, 1.030), (49, 1.000), (48, .980)], .0220, 40); Pt[:, 2] = np.linspace(1.108, .980, 40); Pt, Nt = settle(Pt, Nt, below + [belt, hip], .030, gap=.0014, blur=9, turn=.3); strap('BeltTail', Pt, Nt, .030, .0032, 'pelvis', taper=lambda x: 1 - .75 * smooth(.90, 1, x))
    return P, N

def pouch(P, N):
    j = int(np.argmin(np.abs(np.degrees(np.arctan2(P[:, 0], -(P[:, 1] + .02))) + 133))); c, n = P[j], unit(N[j] * [1, 1, 0]); up = np.array([0, 0, 1.]); sd = np.cross(up, n); c = c + n * .031
    hz = curve((0, .036), (.25, .0375), (.6, .046), (.85, .047), (1, .040)); S = Arch([c + up * .012, c - up * .05, c - up * .128], n, (curve((0, .020), (.5, .030), (.85, .031), (1, .018)), curve((0, .018), (1, .016)), hz, hz, 2.9), side=sd)
    dome = lambda b: np.sqrt(np.clip(1 - np.clip((b - .84) / .16, 0, 1) ** 2, .0004, 1))
    def B_(a, b, off=0): C, T, U, W = S.frame(np.asarray(b, float)); p = S(a, b, off); return C + (p - C) * dome(np.asarray(b, float))[..., None]
    sheet('Pouch', B_, (-180, 180), (.02, .999), 'pelvis', closed=True, shape=lambda c_: .0030 * noise3(c_.P * 38, 4) + .0016 * np.sin(c_.B * 40 + 3 * np.sin(rad(c_.A))) * smooth(.5, .8, c_.B), rim=None, mat='leather', res=.003, imp=.6, dens=.9)
    F = Arch([c + up * .016, c - up * .02, c - up * .078], n, (curve((0, .0225), (.5, .0300), (1, .0335)), .02, curve((0, .038), (1, .049)), curve((0, .038), (1, .049)), 2.9), side=sd); x = lambda s: 2 * s - 1
    sheet('PouchFlap', F, (-82, 82), (.0, lambda s: 1 - .42 * np.abs(x(s)) ** 2.4), 'pelvis', off=.0018, shape=lambda c_: .0016 * noise3(c_.P * 45, 9), rim='cut:.0026', mat='leather', res=.0025, imp=.7); q, Nq = on(F, [(0, .55), (0, .92), (0, 1.22)], .0042, 12); strap('PouchStrap', q, Nq, .013, .0026, 'pelvis', taper=lambda t: 1 - .7 * smooth(.88, 1, t)); buckle('PouchBuckle', q[6] + Nq[6] * .002, q[7] - q[5], Nq[6], .013, 'pelvis', size=.85)
    for z in (-1, 1): k = c + sd * .024 * z - n * .012; o = P[j] + sd * .024 * z; strap(f'PouchLoop{z}', [o + n * a_ + up * b_ for a_, b_ in ((.044, -.004), (.044, .010), (.036, .0205), (.020, .0215), (.0075, .0175), (.0045, .008))], [unit(n * a_ + up * b_) for a_, b_ in ((1, .1), (1, .5), (.4, 1), (.1, 1), (.2, 1), (1, .5))], .014, .0026, 'pelvis')

def dagger():
    """rondel dagger in a leather scabbard at the right hip"""
    top = np.array([-.2520, -.0645, 1.030]); d = unit([-.135, .19, -1]); n = unit(np.array([-1, -.25, 0.])); n = unit(n - d * (n @ d)); sd = np.cross(d, n); bone = 'tasset_b_r'; L = .235
    S = Arch([top, top + d * L * .5, top + d * L], n, (curve((0, .0110), (.8, .0085), (1, .0045)), curve((0, .0110), (.8, .0085), (1, .0045)), curve((0, .0175), (.75, .0125), (1, .0050)), curve((0, .0175), (.75, .0125), (1, .0050)), 1.75), side=sd)
    sheet('DagScab', S, (-180, 180), (.0, .84), bone, closed=True, shape=lambda c: .0006 * noise3(c.P * 60, 3), rim=(None, None, 'cut', None), mat='leather', res=.0025, imp=.7); sheet('DagChape', S, (-180, 180), (.80, .999), bone, closed=True, off=.0014, rim=(None, None, 'cut:.0012', None), mat='brass', res=.002, imp=.8); sheet('DagLocket', S, (-180, 180), (-.005, .13), bone, closed=True, off=.0016, fine=lambda c: .0009 * crest(c.A / 30.), rim='cut:.0014', mat='brass', res=.002, imp=.8)
    for nm, h, R, t in (('Guard', -.006, .0255, .0050), ('Pommel', -.118, .0235, .0060)):
        c = top + d * h
        for k, sg in enumerate((1, -1)): F = Fan(c - d * (t / 2) * sg, n, -d * sg, lambda a, r, R=R: .0042 * (1 - (r / R) ** 2) + .0014 * np.exp(-((r / R - .72) / .07) ** 2)); sheet(f'Dag{nm}{k}', F, (0, 360), (.001, R), bone, closed=True, rim=(None, None, None, f'cut:{t * .55:.4f}'), mat='brass', res=.0016, imp=.9, wob=0, props=dict(wear=.6, grime=1.3)); disc(PARTS[-1]); PARTS[-1].cols = [int(i) for i in np.linspace(0, PARTS[-1].P.shape[1] - 1, 17).round()]
    rivet(top + d * -.1245, -d, bone, .006, .8, 'steel'); G = [top + d * h for h in np.linspace(-.115, -.010, 12)]; cord('DagGrip', G, lambda x: .0098 + .0026 * np.sin(x * math.pi) ** .7, bone, 'leather', n=12, twist=95, amp=.12, lobes=2, res=.0020, flat=.86, imp=.7)
    for z in (.035, .085): k = top + d * z; ring = [k + (n * math.cos(q) * .0155 + sd * math.sin(q) * .0215) for q in np.linspace(0, 2 * math.pi, 24, endpoint=False)]; cord(f'DagRing{z}', ring, .0028, bone, 'leather', n=6, closed=True, flat=1., res=.004, imp=.6)
    strap('DagFrog', [top + d * .035 - n * .015, top + d * -.004 - n * .022, np.array([-.2180, -.0535, 1.080])], [n, n, unit(n + np.array([0, 0, .4]))], .020, .003, bone)

def build(B): HP, HN, CP, CN = under_strap(); clasps(CP, CN, *guige(HP, HN, CP, CN)); P, N = belts(); pouch(P, N); dagger()
