"""Clawed gauntlets: metacarpal plates, spiked knuckle bar. Every finger is a little suit of armour: a ridged lame on each phalanx, a pointed cop over each joint, and a talon that grows out of the last one."""
from forge import *
FING = ('index', 'middle', 'ring', 'pinky')

def make(B, g):
    W = B.head('hand_l'); K = np.array([B.head(f'{f}_01_l') for f in FING]); km = K.mean(0); across = unit(K[0] - K[3]); fwd = unit(km - W); fwd = unit(fwd - across * (fwd @ across)); D = np.cross(across, fwd); D = -D if D @ (B.head('thumb_02_l') - km) > 0 else D      # D = back of the hand
    LH = (km - W) @ fwd; cx = (km - W) @ across
    # ---- back of the hand: two wrist lames and the main plate with one point per finger
    def HB(v0, v1, off, tipf, w0=1.0, wrap=.022):
        hw = curve((-.2, .034), (.2, .039), (.6, .047), (1.1, .051)); hh = curve((-.2, .021), (.3, .0235), (.8, .0225), (1.2, .0185)); ax = curve((-.2, 0), (1.1, 1.0))
        def F(s, t, o=0.0):
            s, t = np.broadcast_arrays(np.asarray(s, float), np.asarray(t, float)); u = 2 * s - 1; v = lerp(v0, v1, t) + tipf(u) * smooth(.4, 1, t); hv = hw(v) * w0; x = u * hv * (1 - .10 * np.abs(u) ** 6); h = hh(v) - wrap * np.abs(u) ** 2.6 + .0035 * (1 - u * u) + off + np.asarray(o, float) * (1 - .35 * np.abs(u)); x = x + np.sign(u) * np.abs(u) ** 3 * (off + np.asarray(o, float))
            return W + fwd * (v * LH)[..., None] + across * (x + cx * np.clip(v, 0, 1))[..., None] + D * h[..., None]
        return F
    kn = np.array([((k - W) @ across - cx) / .049 for k in K])
    ink = lambda a, b, s, t: union(*[flame(((2 * s - 1) - c * lerp(1, .25, np.clip((.84 - t) / .8, 0, 1))) * .047, (.84 - t) * .075, .046, .0021, .9) for c in kn])
    sheet('Metacarpal.L', HB(.18, 1.05, .0065, lambda u: .17 * sum(cusp(u, c, .17, 1.1) for c in kn)), 'hand_l', n=(25, 8), shape=lambda a, b, s, t: .0055 * sum(bump(2 * s - 1, c, .15) for c in kn) * smooth(.35, 1, t) + .0040 * keel(s - .5, .3, .05) * smooth(1, .4, t), band=.0065, band_edges='B', rim=.0026, rim_edges='B', rim_seg=3, hem=.0022, hem_edges='aA', style=dict(orn='flame'), dens=1.35, fine=lambda a, b, s, t: .0030 * np.max([keel(((2 * s - 1) - c * lerp(1, .25, np.clip(1 - t, 0, 1))) * .047, .012, .05) for c in kn], 0) + roof(ink(a, b, s, t), .0010, .003), inlay=ink)
    for i, (a, b) in enumerate(((.00, .34), (-.18, .16))): sheet(f'WristLame{i}.L', HB(a, b, .0030 - .003 * i, lambda u: .05 * cusp(u, 0, .3, 1.2), .98 - .04 * i), 'hand_l', n=(17, 5), shape=lambda a, b, s, t: .003 * keel(s - .5, .3, .06), rim=.0020, rim_edges='B', rim_seg=3)
    # ---- fingers
    for f in FING + ('thumb',):
        rr = dict(index=.0136, middle=.0141, ring=.0133, pinky=.0119, thumb=.0150)[f]; N = f.capitalize(); fz = 1.1 if f in ('middle', 'thumb') else 1.0
        for i in (1, 2, 3):
            b = f'{f}_0{i}_l'; h, tl = B.head(b), B.tail(b); d = tl - h; L = np.linalg.norm(d); d = d / L; up = D if f != 'thumb' else unit(D * .75 + across * .75); up = unit(up - d * (up @ d)); side = np.cross(d, up); r = rr * (1.03 - .085 * i); wide = 1.12 if f == 'thumb' and i == 1 else 1.0; r = r * wide
            # the lame: narrow in the middle, flared where it rides over the next one. The last one is a sheath for the talon
            R = Revolve(h, d, up, across, lambda a, bb, r=r, L=L: r * (1 - .07 * np.clip(bb / L, 0, 1)) - .0010 * bump(bb, L * .52, L * .30) + .0016 * smooth(L * .62, L, bb))
            end = L + (.0040 if i < 3 else -.0065); am = 108 if f != 'thumb' or i > 1 else 92; st = -.0040 if i == 1 and f != 'thumb' else .0045 if i == 1 else .0010
            sheet(f'{N}{i}.L', surf(R, (-am, am), (lambda s, end=end, i=i: end + (.0050 if i < 3 else .0030) * cusp(s, .5, .22, 1.1) - .0035 * np.abs(2 * s - 1) ** 1.5, st), 0.0), b, n=(9, 5), shape=lambda a, bb, s, t: .0026 * keel(a, 40, .05) + .0007 * np.maximum(keel(np.abs(a) - 62, 16, .06), 0) * smooth(1, .8, t) * smooth(0, .2, t),
                  band=.0034 if i == 1 else 0, band_edges='b', band_h=.0007, rim=.0015, rim_edges='b', rim_seg=3, ks=[(.5, .0022)], style=dict(kind='finger', gild='gold' if i == 1 else ''), dens=1.25)
            # the cop over the joint: a small helmet that turns with the outer bone, so that no bend opens a gap
            if i > 1:
                sheet(f'{N}{i}c.L', surf(Belt(h - up * .0006, up, d, (r + .0034, r + .0030, r + .0030)), (-98, 98), (lambda s: -33 + 13 * np.abs(2 * s - 1) ** 1.5 - 13 * cusp(s, .5, .17, 1.1), lambda s: 36 - 14 * np.abs(2 * s - 1) ** 1.5), 0.0), b, n=(9, 5), shape=lambda a, bb, s, t: .0036 * keel(a, 34, .05) * smooth(1.0, .45, np.abs(2 * t - .9)) + .0012 * smooth(.35, 0, t), rim=.0012, rim_edges='bB', rim_seg=3, ks=[(.5, .0020)], style=dict(kind='finger', gild=''), dens=1.25)
            if i == 3: spike(f'Claw_{f}.L', h + d * (L - .0135) + up * r * .16, unit(d + up * .20), -up * .60, .0135 + g['claw'] * fz, r * .80, b, flat=.86, edge=.16, seg=8, rings=7, collar=0, sink=.002, fat=.22, power=.86, seed=300 + i, foot=.0, mat='gold' if g.get('gold') else 'steel', style=dict(claw=1), dens=1.2)
            if i == 1 and f != 'thumb' and g['kn']: spike(f'Knuckle_{f}.L', h + up * (r + .010), unit(up + d * .30), d * .45, g['kn'] * (1 if f != 'pinky' else .8), .0085, 'hand_l', flat=.85, edge=.05, seg=8, rings=4, collar=1.5, rivets=0, seed=310 + i)

class Belt:
    """band of a ball round a joint. c = centre, up = direction of a = 0 (b = 0), d = along the limb. a = degrees round the limb, b = degrees towards it (negative) or away from it"""
    def __init__(self, c, up, d, r): self.c, self.d = np.asarray(c, float), unit(d); self.u = unit(up - self.d * (up @ self.d)); self.s = np.cross(self.d, self.u); self.r = r
    def __call__(self, a, b, off=0.0):
        a, b = np.broadcast_arrays(rad(np.asarray(a, float)), rad(np.asarray(b, float))); x, y, z = np.cos(b) * np.cos(a), np.cos(b) * np.sin(a), -np.sin(b); k = 1 / np.sqrt((x / self.r[0]) ** 2 + (y / self.r[1]) ** 2 + (z / self.r[2]) ** 2)
        return self.c + (self.u * x[..., None] + self.s * y[..., None] + self.d * z[..., None]) * (k + off)[..., None]

def build(B):
    make(B, dict(claw=.046, kn=.036)); n0 = len(PARTS); make(B, dict(claw=.034, kn=.036))
    for p in PARTS[n0:]: p.xform(np.diag([-1., 1, 1])); p.name = p.name.replace('.L', '.R'); p.bone = swap(p.bone)
