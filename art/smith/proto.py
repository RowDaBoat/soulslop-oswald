import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from smith import *
B = Body('knight'); T = B.torso()
print('torso', T.lo, T.hi, [(round(z, 2), [round(float(T.radius(a, np.array(z))), 3) for a in (0, 45, 90, 135, 180)]) for z in (.95, 1.05, 1.12, 1.2, 1.3, 1.4, 1.48)])
D = []
# ---- cuirass: globose breast with a keel, narrow waist, cusped plackart over it
bo = lambda A, z, s, t: .013 + .020 * bump(z, 1.30, .11) * np.cos(rad(A * .8)) ** 2 - .006 * bump(z, 1.115, .05) + .010 * bump(np.abs(A), 42, 24) * bump(z, 1.33, .09)
keel = lambda A, z, s, t, d: .010 * soft_ridge(A, 7) * smooth(1.10, 1.2, z) * (1 - .3 * smooth(1.34, 1.42, z))
arm_f = curve((0, 92), (.35, 93), (.55, 80), (.75, 56), (.9, 48), (1, 50))
neck_f = lambda s: 1.405 + .075 * np.abs(2 * s - 1) ** 1.6
plate('Breast', T, (lambda t: -arm_f(t), arm_f), (1.10, neck_f), 'spine_03', n=(61, 41), off=bo, shape=keel, band=.013, roll=.0042, rivets=dict(sides='aA', every=.05))
pk_top = lambda s: 1.185 + .085 * np.exp(-np.abs(2 * s - 1) / .22) + .018 * np.cos((2 * s - 1) * math.pi * 3) * (1 - np.abs(2 * s - 1))
flute = lambda A, z, s, t, d: .0022 * np.cos(rad(A * 9)) * smooth(.0, .5, t) * smooth(.012, .03, d) + .008 * soft_ridge(A, 7)
plate('Plackart', T, (-86, 86), (1.085, pk_top), 'spine_02', n=(73, 21), off=lambda A, z, s, t: bo(A, z, s, t) + .0035, shape=flute, band=.010, roll=.0035, rivets=dict(sides='B', every=.055, inset=.006, r=.003))
arm_b = curve((0, 92), (.4, 92), (.6, 82), (.8, 60), (1, 46))
plate('Back', T, (lambda t: 180 - arm_b(t), lambda t: 180 + arm_b(t)), (1.09, lambda s: 1.47 - .03 * np.cos((2 * s - 1) * math.pi / 2)), 'spine_03', n=(61, 35), off=lambda A, z, s, t: .012 + .012 * bump(z, 1.36, .1), shape=lambda A, z, s, t, d: -.006 * soft_ridge(A - 180, 10) + .004 * soft_ridge(np.abs(A - 180) - 26, 6) * smooth(1.2, 1.3, z), band=.012, roll=.004)
# ---- fauld: lames flaring over the hips
fl = lambda A, z, s, t: .014 + .06 * smooth(1.10, .93, z) ** 1.3
lames('Fauld', T, (-94, 94), (1.10, .955), 4, 'pelvis', off=fl, n=(57, 7), roll=.0030, band=.0, reverse=True, rivets=None)
lames('Culet', T, (86, 274), (1.10, .955), 4, 'pelvis', off=fl, n=(57, 7), roll=.0030, reverse=True)
# ---- gorget
N = B.limb([0, .012, 1.44], [0, -.035, 1.62], ('neck', 'spine', 'clavicle', 'head'), (0, -1, 0), harmonics=2)
plate('Gorget', T, (-180, 180), (1.435, 1.50), 'spine_03', n=(65, 9), off=lambda A, z, s, t: .02 - .04 * smooth(1.44, 1.5, z), closed=True, roll=.003)
# ---- pauldron: domed lames over the shoulder, haute-piece
sh = B.head('upperarm_l'); el = B.head('lowerarm_l'); d = unit(el - sh)
C = sh + d * .035 + np.array([0, .002, -.012]); cap = Dome(C, unit(d * .75 + np.array([.25, 0, .75])), (0, -1, 0), (.092, .098, .088), 2.2)
A_ = Tube(B.bvh('upperarm', 'lowerarm'), np.array([sh + (el - sh) * t for t in np.linspace(.1, 1.05, 9)]), unit(np.cross(d, [0, -1, 0]) * -1), harmonics=2, prange=(.1, 1.05))
P1 = [plate('Pauldron.L', cap, (0, 360), (0.5, 74), 'pauldron_l', n=(65, 21), off=lambda a, b, s, t: .004 + .008 * smooth(45, 74, b), shape=lambda a, b, s, t, dd: .004 * soft_ridge((a + 90) % 180 - 90, 9) * smooth(5, 25, b), closed=True, band=.011, roll=.0042, rivets=dict(sides='B', every=.045))]
P1 += lames('Spaudler.L', A_, (-150, 150), (.26, .66), 5, 'pauldron_l', off=lambda a, b, s, t: .017 - .006 * smooth(.3, .7, b), n=(37, 6), roll=.0028)
# couter with a wing, vambrace, cuff
eb = Dome(el + np.array([0, .012, 0]), unit(np.array([0, 1, .15])), unit(d), (.062, .075, .060), 2.1)
P1.append(plate('Couter.L', eb, (0, 360), (.5, 88), 'couter_l', n=(49, 15), off=lambda a, b, s, t: .003 + .010 * smooth(60, 88, b), shape=lambda a, b, s, t, dd: .009 * soft_ridge(np.abs((a % 180) - 0) if False else ((a + 90) % 180 - 90), 8) * smooth(8, 30, b), closed=True, band=.008, roll=.0032))
W = Tube(B.bvh('lowerarm', 'hand'), np.array([el + (B.head('hand_l') - el) * t for t in np.linspace(0, 1.02, 9)]), unit(np.cross(unit(B.head('hand_l') - el), [0, -1, 0]) * -1), harmonics=2, prange=(0, 1.02))
P1.append(plate('Vambrace.L', W, (-180, 180), (.16, .80), 'lowerarm_l', n=(41, 19), off=.007, shape=lambda a, b, s, t, dd: .005 * soft_ridge(a, 9), closed=True, band=.009, roll=.003))
P1.append(plate('Cuff.L', W, (-180, 180), (.62, 1.0), 'lowerarm_l', n=(41, 15), off=lambda a, b, s, t: .012 + .030 * smooth(.92, .60, b) ** 1.4, shape=lambda a, b, s, t, dd: .005 * soft_ridge(a, 9), closed=True, band=.009, roll=.0035, rivets=dict(sides='a' if False else 'B', every=.03, r=.003)))
mirror(P1)
# ---- helm: skull, visor, bevor
hc = B.head('head'); zt = B.V[:, 2].max(); y0 = hc[1] + .0
H = Loft([(1.545, .098, .078, .078, .006, 2.0), (1.60, .118, .100, .088, .012, 2.05), (1.66, .128, .118, .096, .014, 2.1), (1.71, .120, .126, .100, .010, 2.1), (1.76, .100, .122, .094, .008, 2.05), (1.80, .070, .098, .074, .008, 2.0), (1.828, .030, .052, .036, .006, 2.0), (1.835, .004, .006, .005, .0, 2.0)], y0=y0)
comb = lambda a, z, s, t, d: .007 * (soft_ridge(a, 5) + soft_ridge(np.abs(a) - 180, 5)) * smooth(1.70, 1.76, z)
plate('Skull', H, (-180, 180), (1.60, 1.8345), 'head', n=(97, 33), off=.004, shape=comb, closed=True, roll=.0, band=0)
plate('Visor', H, (-82, 82), (lambda s: 1.575 + .03 * np.abs(2 * s - 1), lambda s: 1.700 + .010 * np.cos((2 * s - 1) * math.pi)), 'head', n=(65, 25), off=lambda a, z, s, t: .010 + .016 * bump(z, 1.645, .035) * bump(a, 0, 34), shape=lambda a, z, s, t, d: .006 * soft_ridge(a, 4), band=.009, roll=.003, rivets=dict(sides='b', every=.03, r=.0028))
plate('Brow', H, (-86, 86), (lambda s: 1.716 + .012 * np.cos((2 * s - 1) * math.pi), 1.752), 'head', n=(65, 9), off=.0095, shape=lambda a, z, s, t, d: .005 * soft_ridge(a, 4), band=.0, roll=.003)
plate('Void', H, (-180, 180), (1.56, 1.8), 'head', n=(41, 9), off=-.012, closed=True, roll=0, mat='black')
# underlayer
B.obj.data.materials.clear(); B.obj.data.materials.append(material('mail'))
tri = sum(sum(len(p.vertices) - 2 for p in o.data.polygons) for o in PLATES); print('PLATES', len(PLATES), 'tris', tri)
bpy.ops.wm.save_as_mainfile(filepath=sys.argv[-1])
