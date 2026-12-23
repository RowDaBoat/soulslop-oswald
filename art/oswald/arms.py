"""Elbow and forearm: couter with a thorn and a sun rondel, vambrace with three blades, bell cuff cut into points."""
from forge import *

def star(name, c, n, up, R, bone, pts, h=.016, r0=.013, band=.0085, seg=None, dens=1.15, orn='flame', boss=.30, curl=.010, **kw):
    """sun rondel: dished disc whose rim is drawn out into points. c = centre, n = outwards, up = direction of angle 0, pts = [(angle, length, half width in degrees)], h = depth of the dish, curl = how fast the points bend back"""
    n = unit(n); x = unit(np.asarray(up, float) - n * (np.asarray(up, float) @ n)); y = np.cross(n, x); d = lambda a, q: (a - q + 180) % 360 - 180; K = sorted(p[0] % 360 for p in pts)
    rim = lambda a: R + np.max([L * cusp(d(a, q), 0, w, 1.05) for q, L, w in pts], 0)
    def F(s, t, o=0.0):
        s, t = np.broadcast_arrays(np.asarray(s, float), np.asarray(t, float)); a = 360 * s; r = lerp(rim(a), r0, t); q = r / R; e = rad(a); hh = h * (1 - np.minimum(q, 1.0) ** 2.2) - curl * np.maximum(q - 1, 0) + np.asarray(o, float); return np.asarray(c, float) + (x * np.cos(e)[..., None] + y * np.sin(e)[..., None]) * r[..., None] + n * hh[..., None]
    ang = lambda s: 360 * s; near = lambda s: np.min([np.abs(d(ang(s), q)) for q, _, _ in pts], 0); rr = lambda s, t: lerp(rim(ang(s)), r0, t)
    ink = lambda a, b, s, t: union(*[flame(rad(d(ang(s), q)) * rr(s, t), R + L - .012 - rr(s, t), (R + L) * .55, .0052, .9) for q, L, w in pts]); fine = lambda a, b, s, t: .0045 * np.max([keel(d(ang(s), q), w * 1.6, .05) for q, L, w in pts], 0) * smooth(1, .7, t) + roof(ink(a, b, s, t), .0013, .004)
    q = sheet(name, F, bone, n=(seg or len(pts) * 4 + 1, 5), closed=True, band=band, band_edges='b', rim=.0030, rim_edges='b', inner='iron', ks=[(k / 360, 0) for k in K if 0 < k < 360], style=dict(orn=orn), dens=dens, fine=fine, inlay=ink, **kw)
    if boss: b = np.asarray(c, float) + n * h * .96; collar_ring(name.replace('.L', 'Ring.L'), b - n * .002, n, x, R * boss * .52, R * boss, h * .5, bone, 1.0, 14, rivets=0, style=dict(orn='sunboss')); g = Part(name.replace('.L', 'Core.L'), bone, 'steel', dict(kind='boss')); rivet_heads(g, [b + n * h * .22], [n], R * boss * .62, .5, 12, 3)
    return q

def make(B, g):
    E, W, J = B.head('lowerarm_l'), B.head('hand_l'), B.head('upperarm_l'); d1, d2 = unit(E - J), unit(W - E); e = unit(d1 - d2); w = -unit(np.cross(d1, d2)); w = w * np.sign(w[0]); m = unit(d1 + d2); LL = np.linalg.norm(W - E)
    # ---- couter: cup over the point of the elbow, a ridge along the arm, a thorn, a sun on the outside
    cup = Shell(E - e * .004, e, w, -m, (.078, .073, .084)); half = lambda a: np.minimum(np.abs(a), 180 - np.abs(a)); alo = lambda a: np.abs(np.abs(a) - 90)
    ink = lambda a, b, s, t: flame(rad(half(a)) * .075 * np.sin(rad(b)), rad(100 - b) * .078 - .014, .075, .0058, .9)
    sheet('Couter.L', surf(cup, (-180, 180), (lambda s: 92 + 12 * np.maximum(cusp(alo(360 * s - 180), 0, 17), cusp(half(360 * s - 180), 0, 13) * .6) - 26 * np.clip(np.maximum(-np.sin(rad(360 * s - 180)), -np.sin(rad(360 * s - 150))), 0, 1) ** 1.5 - 24 * np.clip(np.sin(rad(360 * s - 180)), 0, 1) ** 1.5, 1.0), lambda a, b, s, t: (.009 - .016 * np.clip(np.maximum(-np.sin(rad(a)), -np.sin(rad(a + 30))), 0, 1)) * smooth(.35, 0, t) ** 1.3), 'couter_l', n=(25, 8), closed=True, shape=lambda a, b, s, t: .011 * keel(alo(a), 30, .04) * smooth(8, 34, b) * (1 - smooth(20, 47, b) * (a < 0)), band=.0105, band_edges='b', rim=.0034, rim_edges='b', inner='iron', ks=[(.25, .003), (.5, 0), (.75, .003)], style=dict(orn='flame'), dens=1.05, fine=lambda a, b, s, t: roof(ink(a, b, s, t), .0013, .004), inlay=ink)
    spike('CouterSpike.L', cup(np.array(0.), np.array(1.), .001), unit(e + [.05, 0, .1]), [.02, .02, .42], g['spike'], .0200, 'couter_l', flat=.66, edge=.08, rings=8, collar=1.6, rivets=4, seed=201, up=e, dens=1.1)
    star('ElbowSun.L', E + w * .0900 + e * .002, unit(w * 1.0 + e * .12), e, .041, 'couter_l', [(0, .054, 17), (62, .018, 13), (-62, .018, 13), (120, .020, 14), (-120, .020, 14), (180, .008, 13)])
    # one lame above, sliding under the couter
    R1 = Revolve(J, d1, w, -e, lambda a, b: .0630 + .003 * np.cos(rad(a))); R2 = Revolve(E, d2, w, -e, lambda a, b: g['va'](b) + .0025 * np.cos(rad(2 * a)))
    sheet('ElbowUp.L', surf(R1, (-150, 150), (lambda s: .262 + .012 * cusp(s, .5, .10), .222), .0), 'upperarm_l', n=(21, 4), rim=.0028, rim_edges='b', rim_seg=3, shape=lambda a, b, s, t: .0015 * smooth(.6, 0, t) + .005 * keel(a, 24, .05), style=dict(band=0), ks=[(.5, 0)])
    # ---- vambrace: keel on the outside, flutes beside it
    ink = lambda a, b, s, t: union(flame(rad(a) * .060, b - .040, .165, .0062, .9), *[flame(rad(a - q) * .060, b - .040, .105, .0046, .8, .006 * np.sign(q), 1.6) for q in (-34, 34)])
    sheet('Vambrace.L', surf(R2, (-180, 180), (.262, lambda s: .024 - .014 * cusp(s, .5, .09) + .016 * np.cos((2 * s - 1) * math.pi)), .003), 'lowerarm_l', n=(25, 9), closed=True, shape=lambda a, b, s, t: .012 * keel(a, 28, .04) * smooth(-.02, .34, t) + .0115 * smooth(.76, 1, t), band=.0125, band_edges='B', rim=.0036, rim_edges='B', ks=[(.5, .004)], style=dict(orn='flame'), dens=1.15, fine=lambda a, b, s, t: .0036 * np.maximum(keel(np.abs(a) - 34, 16, .05), keel(np.abs(a) - 74, 18, .05)) * smooth(1, .85, t) + roof(ink(a, b, s, t), .0013, .004), inlay=ink)
    for i, (b, L, r) in enumerate(((.076, .060, .0185), (.106, .078, .0215), (.137, .064, .0190))):                        # short and stout, and hardly swept back: with the arms overhead they would lie across the pauldrons otherwise
        c = R2(np.array(0.), np.array(b), .003 + .0115); spike(f'Fin_{i}.L', c, unit(w * .96 - d2 * .20 + e * .16), -d2 * .40 + w * .02, L * g['fin'], r, 'lowerarm_l', flat=.46, edge=.0, rings=7, collar=1.40, collar_h=.34, rivets=2, seed=210 + i, broken=g['brk'].get(i), up=w, dens=1.1)
    # ---- bell cuff of the gauntlet, open towards the elbow, five points
    PT = [(0, .042, 15), (62, .026, 13), (-62, .026, 13), (124, .022, 13), (-124, .022, 13)]; dA = lambda a, q: (a - q + 180) % 360 - 180; ed = lambda a: .184 - np.max([h * cusp(dA(a, q), 0, ww, 1.05) for q, h, ww in PT], 0)
    cuff = Revolve(E, d2, w, -e, lambda a, b: .0490 + .044 * smooth(.268, .150, b) ** 1.25); ink = lambda a, b, s, t: union(*[flame(rad(dA(a, q)) * .080, b - (.184 - h) - .013, .030 + h, .0050 + .02 * h, .9) for q, h, ww in PT])
    sheet('Cuff.L', surf(cuff, (-180, 180), (.278, lambda s: ed(360 * s - 180)), .0065), 'lowerarm_l', n=(27, 8), closed=True, shape=lambda a, b, s, t: .011 * np.max([keel(dA(a, q), ww * 1.5, .04) * (h / .042) ** .5 for q, h, ww in PT], 0) * smooth(0, .5, t), band=.0115, band_edges='B', rim=.0038, rim_edges='bB', inner='lining', ks=[((q + 180) / 360, .003 if q == 0 else 0) for q, _, _ in PT], style=dict(orn='flame'), dens=1.2, fine=lambda a, b, s, t: roof(ink(a, b, s, t), .0013, .004), inlay=ink)

def build(B):
    va = curve((0, .0640), (.05, .0635), (.10, .0600), (.15, .0545), (.20, .0490), (.265, .0460))
    make(B, dict(spike=.135, fin=1.0, brk={}, va=va)); n0 = len(PARTS); make(B, dict(spike=.115, fin=.92, brk={2: .5}, va=va))
    for p in PARTS[n0:]: p.xform(np.diag([-1., 1, 1])); p.name = p.name.replace('.L', '.R'); p.bone = swap(p.bone)
