"""The knight's flask: a round glass phial in a brass cage. The fist closes round the leather-bound neck (origin), the bulb hangs below it
(-Y, little finger side), the mouth is at +Y (thumb side), so tipping the hand towards the visor pours it. blender -b --factory-startup -P art/weapons/flask.py"""
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from forge import *

BULB = [(-.1500, .0060), (-.1480, .0160), (-.1410, .0290), (-.1290, .0392), (-.1130, .0445), (-.0970, .0440), (-.0830, .0375), (-.0720, .0268), (-.0640, .0180), (-.0560, .0142), (-.0500, .0136)]
def flat(p, k=.86): p.V[:, 2] *= k; return p
def build():
    P = Prop('Flask', (1024, 1024)); P.sheets = {'main': (1024, 512), 'glass': (256, 256), 'liquid': (256, 256)}; out = []
    out.append(lathe(BULB[1:], 20, name='bulb', mat='glass', caps='', sharp=60)); out[-1].sheet = 'glass'
    liq = [(-.1465, .0100), (-.1395, .0262), (-.1270, .0364), (-.1120, .0416), (-.1010, .0413), (-.0930, .0389), (-.0922, .0368)]; out.append(lathe(liq, 16, name='liquid', mat='glow_fire', caps='b', sharp=60)); out[-1].sheet = 'liquid'        # two thirds full: glass shows above it
    # brass: foot, shoulder collar, lip
    out.append(lathe([(-.1640, 0), (-.1630, .0050), (-.1595, .0062), (-.1575, .0050), (-.1560, .0100), (-.1530, .0200), (-.1500, .0215), (-.1465, .0200), (-.1492, .0080)], 14, name='foot', mat='brass', caps='', sharp=34))
    out.append(lathe([(-.0655, .0150), (-.0665, .0235), (-.0640, .0245), (-.0610, .0215), (-.0580, .0170), (-.0560, .0180), (-.0535, .0180), (-.0495, .0146)], 14, name='collar', mat='brass', caps='', sharp=34))
    out.append(lathe([(.0480, .0142), (.0500, .0164), (.0530, .0164), (.0550, .0138), (.0650, .0126), (.0725, .0140), (.0770, .0176), (.0800, .0178), (.0815, .0166), (.0808, .0120), (.0690, .0100)], 14, name='lip', mat='brass', caps='', sharp=34))
    ys = np.array([-.0500, -.0480, -.0250, .0050, .0300, .0480, .0500]); r = np.array([.0125, .0148, .0158, .0153, .0143, .0142, .0120]); out.append(sweep(np.stack([0 * ys, ys, 0 * ys], 1), ngon(12)[None] * r[:, None, None], up=(0, 0, 1), name='wrap', mat='leather'))
    prof = curve(*BULB); yy = np.array([-.1479, -.1446, -.1396, -.1310, -.1170, -.1010, -.0860, -.0735, -.0620])
    for i in range(4):
        a = (i + .5) * TAU / 4; d = A3(math.sin(a), 0, math.cos(a)); C = d * (prof(yy) + .0006)[:, None] + np.stack([0 * yy, yy, 0 * yy], 1); T = unit(np.gradient(C, axis=0)); n = np.cross(T, np.cross(d, [0, 1, 0])); n *= np.sign(np.sum(n * d, 1).sum())
        s = np.array([[.0032, -.0012], [.0024, .0015], [-.0024, .0015], [-.0032, -.0012]]); g = sweep(C, s, frame=(T, np.cross(T, n), n), name='rib', mat='brass', sharp=50, share='rib'); out.append(g)
    e = lathe([(-.1158, .0438), (-.1150, .0468), (-.1083, .0477), (-.1017, .0462), (-.1009, .0436)], 20, name='band', mat='brass', caps='', sharp=40); out.append(e)
    for i in range(4):
        a = (i + .5) * TAU / 4; d = A3(math.sin(a), 0, math.cos(a)); st = lathe([(-.0010, .0084), (.0016, .0080), (.0024, .0056), (.0044, 0)], 8, name='boss', mat='brass', caps='', share='boss'); out.append(st.xf(place(d * .0466 + A3(0, -.1083, 0), d) @ np.array([[1, 0, 0, 0], [0, 0, -1, 0], [0, 1, 0, 0], [0, 0, 0, 1.]])))
    P.add(*[flat(p) if p.name not in ('wrap', 'lip') else p for p in out]); return P

# ------------------------------------------------------------------------------------------------------------- texture
def paint(c, sheet):
    import paint as T; F = T.F32; P = c.P; x, y, z = P.T; th = np.arctan2(x, z); allm = np.ones(c.n, bool)
    if sheet == 'glass':                                                        # old green-brown glass, thick at both ends, smeared, with soft window streaks
        n = T.fbm(P, 60, 4, seed=1); sm = T.sstep(.05, .6, T.fbm(P, 28, 4, .6, seed=2)); sc = c.scratches(50, .02, seed=3, width=.0005); thick = np.clip(T.sstep(-.132, -.150, y) + T.sstep(-.076, -.060, y), 0, 1); full = T.sstep(-.0900, -.0935, y)
        # a mirror-like film with little opacity: that is what carries highlights through alpha blending. Dust and thick glass catch the light of the liquid
        up = np.exp(-np.maximum(y + .0925, 0) / .0180) * (1 - full); c.col[:] = T.mix(np.tile(np.array([.34, .29, .19], F), (c.n, 1)), (.30, .27, .22), sm * .5 + sc * .2); c.rough[:] = .10 + .20 * sm + .25 * sc; c.metal[:] = .9 - .5 * sm
        c.glow = (np.array([.90, .21, .022], F) * (up * (.30 + .55 * sm + .3 * sc) + .16 * thick * (1 - full) + .30 * thick * full)[:, None]).astype(F)
        c.alpha[:] = np.clip(.15 + .20 * (1 - full) + .12 * sm + .05 * sc + .28 * thick * (1 - .5 * full) + .04 * n, 0, .85); c.ao[:] = 1; c.h[:] = T.fbm(P, 45, 2, seed=4) * .0006
        return T.finish(c, 'flask_glass', 'flask_glass', glow='fire', strength=1.2, alpha=True, extras=dict(chrome=.35, detail=0.0))
    if sheet == 'liquid':                                                       # embers under amber: darker threads turn in it
        w_ = T.fbm(P, 22, 2, seed=9); q = P + np.stack([w_, 0 * w_, -w_], 1) * .02; v = np.abs(T.fbm(q, 26, 3, .5, seed=6, stretch=(1, .6, 1))); n = T.fbm(q, 18, 3, seed=7); hot = T.sstep(.26, .0, v); top_ = c.N[:, 1] > .8; g = T.sstep(-.150, -.090, y); rr = np.hypot(x, z) / .0389; c.col[:] = (.12, .015, .003); c.rough[:] = .35; e = T.lerp(np.array([.34, .012, .0015], F), np.array([.95, .150, .010], F), np.clip(g * .60 + .30 * n + .30, 0, 1)[:, None]); c.glow = (e * (.62 + .30 * n)[:, None] + np.array([.55, .20, .022], F) * (hot * (.25 + .35 * g))[:, None]).astype(F); c.glow[top_] = (np.array([1.0, .24, .022], F) * (.55 + .75 * T.sstep(.55, 1.0, rr) + .3 * n)[:, None]).astype(F)[top_]
        return T.finish(c, 'flask_liquid', 'flask_liquid', glow='fire', strength=1.7, extras=dict(chrome=0.0, detail=0.0))
    b = c.sel('brass'); T.metal(c, b, (.34, .205, .070), (.88, .67, .32), rough=.36, worn_rough=.20, wear=.0008, chips=.35, mottle=.42, pits=.4, scr=1.3, dirt=1.35, rust=0, seed=3)
    q = P[b]; green = T.sstep(.25, .6, T.fbm(q, 90, 4, .6, seed=8) + (1 - c.aon[b]) * .5); c.put(b, (.055, .105, .080), .8, .1, k=green * .45)                                          # a breath of verdigris
    m = c.sel('band'); t = (y[m] + .1083) / .0060; rel = T.ornament('thorn', th[m] * .046, t * .5 + .5, .012) * T.sstep(1.0, .92, np.abs(t)); c.h[m] += (rel - .4) * .0007 * T.sstep(1.0, .92, np.abs(t)); c.put(m, T.DIRT, .8, .3, k=T.sstep(.35, .08, rel) * T.sstep(1.0, .92, np.abs(t)) * .85)
    m = c.sel('boss'); c.put(m, (.30, .035, .020), .25, .2, k=(np.hypot(c.uv[m][:, 0], 0) * 0 + (c.dccv[m] > .0012) * 0))
    m = c.sel('wrap'); T.leather(c, m, (.045, .023, .013), (.18, .105, .058), rough=.55, grain=.0012, seed=5); t = (y[m] / .0125 + th[m] / TAU) % 1.0; c.h[m] += T.sstep(0, .07, t) * (1 - t) ** .5 * .0014; c.col[m] *= (.25 + .75 * T.sstep(0, .14, t) * T.sstep(1.0, .84, t))[:, None]; c.put(m, (.23, .145, .085), .6, 0, k=np.exp(-((t - .13) / .05) ** 2) * .55)
    lit = c.glowlight('liquid', scale=2); c.glow = (np.array([.80, .15, .014], F) * (lit * .75)[:, None] * np.clip(c.col / .22, .2, 1.8)).astype(F); return T.finish(c, 'flask', 'flask', glow='fire', strength=2.0, extras=dict(chrome=1.0, detail=.2))

if __name__ == '__main__':
    new_scene(); P = build(); P.report(); o = make_object(P); empty('Flask_base', (0, -.108, 0), o); empty('Flask_tip', (0, .081, 0), o); bpy.ops.wm.save_as_mainfile(filepath=os.path.join(SCRATCH, 'flask.blend'))
