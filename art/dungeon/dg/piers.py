"""Clustered engaged piers: plinth, water-holding bases, drums, annulets, crocket capitals. Every pier has its own scars."""
import numpy as np
from .mb import MB, Frame, unit, vnormals, grid_faces
from .noise import Waves, smooth, perlin, fbm
from .shapes import arclen
from .kit import sheet
from .stones import stone
from . import layout as L
V = np.asarray
# mouldings as (z, radial offset, shade) with shade 1 = cavity, -1 = edge
BASE = [(.43, .112, .9), (.512, .142, 0), (.55, .152, -1), (.598, .130, 0), (.622, .060, 1), (.660, .054, 1), (.682, .090, 0), (.712, .092, -1), (.738, .030, .6), (.80, .004, 0), (.801, -.090, .9)]
RING = [(-.001, -.090, .9), (0, .0, .5), (.007, .036, 0), (.030, .051, -1), (.072, .050, -1), (.100, .014, .8), (.135, .0, .5)]
CAP = [(4.30, 0, .6), (4.318, .033, -.6), (4.354, .004, .8), (4.55, .030, .2), (4.72, .122, .5), (4.76, .186, -.6), (4.815, .170, .5), (4.885, .222, -1), (4.965, .222, -1), (5.005, .0, 0)]
KINDS = {   # shafts: t, n, radius, arc from, arc to (degrees, 90 = towards the room), samples; listed left (t<0) to right
    'five': [(-.62, -.10, .155, 215, 62, 6), (-.375, .15, .185, 205, 48, 7), (0, .30, .235, 196, -16, 10), (.375, .15, .185, 132, -25, 7), (.62, -.10, .155, 118, -35, 6)],
    'three': [(-.50, .0, .185, 222, 55, 7), (0, .24, .255, 200, -20, 11), (.50, .0, .185, 125, -42, 7)],
    'octagon': [(-.58, -.06, .13, 215, 70, 6), (-.30, .30, .13, 205, 40, 7), (.30, .30, .13, 140, -25, 7), (.58, -.06, .13, 110, -35, 6)],
}
def outline(kind, dr, z, dmg=None, hollow=.05):
    """front of the pier at one height: list of (t, n) and outward normals-ish; dr = moulding offset"""
    S = KINDS[kind]; pts = []; ids = []
    first = S[0]; pts.append((first[0] - first[2] - .035 - dr * .4, -.62)); ids.append(-1); pts.append((first[0] - first[2] - .03 - dr * .5, first[1] - .12)); ids.append(-1)
    for k, (t, n, r, a0, a1, m) in enumerate(S):
        rr = r + dr; c = V([t, n])
        if dmg is not None: rr, c = dmg(k, z, rr, c)
        a = np.radians(np.linspace(a0, a1, m)); q = np.stack([c[0] + rr * np.cos(a), c[1] + rr * np.sin(a)], 1)
        if k > 0:      # hollow with a small fillet between neighbouring shafts
            p = V(pts[-1]); w = (p + q[0]) / 2; ctr = V([0, -.35]); back = unit(ctr - w) * (hollow if kind != 'octagon' else -.02) * max(0.0, 1 - dr / .12); pts += [tuple(p * .6 + q[0] * .4 + back), tuple(p * .4 + q[0] * .6 + back)]; ids += [-1, -1]
        pts += [tuple(x) for x in q]; ids += [k] * m
    l = S[-1]; pts.append((l[0] + l[2] + .03 + dr * .5, l[1] - .12)); ids.append(-1); pts.append((l[0] + l[2] + .035 + dr * .4, -.62)); ids.append(-1)
    return V(pts), V(ids)

def leaf(mb, mat, o, out, side, H, W, chart, lmo, rng, curl=.05, tint=1.0, nu=3, nv=6):
    """stiff-leaf / crocket: stalk, swelling blade, rolled tip"""
    v = np.linspace(0, 1, nv)[None]; u = np.linspace(-1, 1, nu)[:, None]; up = V([0, 0, 1.0])
    h = H * np.where(v < .72, v / .72, 1 - .10 * smooth(.72, 1, v)); d = .012 + .085 * v ** 2.1 + np.where(v > .66, curl * np.sin((v - .66) / .34 * np.pi * .85), 0)
    w = W * (.30 + .70 * np.sin(np.pi * np.clip(v, 0, 1) ** .85)) * (1 + .16 * np.cos(v * 9.4)); w = np.where(v > .9, w * .55, w)
    lift = d - .030 * u ** 2 * (1 + v) + .014 * np.exp(-(u / .22) ** 2) * (v < .85); j = rng.normal(0, .006, 3)
    P = o + j + (u * w)[..., None] * side + (h + 0 * u)[..., None] * up + lift[..., None] * out
    UV = np.stack(np.broadcast_arrays(u * W / 1.2 + rng.random(), h / 1.2 + rng.random()), -1)
    lm = np.stack(np.broadcast_arrays(lmo[0] + u * W, lmo[1] + h), -1)
    mb.grid(mat, P, UV, LM=lm, chart=chart, flip=False, tint=tint, cav=np.broadcast_to(.55 * (1 - v) + .3 * np.abs(u) * (v < .8), P.shape[:2]).copy(), edge=np.broadcast_to(np.where(v > .7, .8, .1), P.shape[:2]).copy(), bake=False)

def pier(mb, fr, kind='five', seed=0, damage=(), foliage=True, mat='env_stone_trim', dens=42, base_h=.50, tint=(1, 1, 1), plinth_w=None):
    """fr: pier frame. damage = list of dicts: shaft, z0, z1, depth"""
    rng = np.random.default_rng(seed + 31); W3 = Waves(rng, .55, 9, 3); W4 = Waves(rng, 1.6, 9, 3); tint = V(tint, float)
    def dmg(k, z, r, c):
        for d in damage:
            if d['shaft'] == k and d['z0'] < z < d['z1']: r = r * (1 - d.get('cut', .55)); c = c + V([0, -d.get('back', .10)])
        return r, c
    def broken(rings, a, b):
        """extra rings where a shaft has broken off: twice above and twice below the fracture, so that its edge stays sharp, and some for the rough core"""
        out = list(rings)
        for d in damage:
            lo, hi = max(a + .02, d['z0']), min(b - .02, d['z1'])
            if lo < hi: out += [(z, 0, .25) for z in np.arange(lo + .10, hi - .06, .19)]
            for e in (d['z0'], d['z1']):
                if a + .05 < e < b - .05: out += [(e - .003, 0, 0), (e - .003, 0, 0), (e + .003, 0, 0), (e + .003, 0, 0)]
        return sorted(out, key=lambda q: q[0])
    O0, ids = outline(kind, 0, 1.5); pa = arclen(O0); ch = mb.chart(pa[-1] + .02, 5.02, dens); k = len(O0)
    def emit(rings, m=mat, jit=.003, rough=.0045, chip=.05, tt=None, cap=False, drum=False):
        """rings: (z, dr, shade). drum: wear only moves things sideways, so that a chipped joint stays closed"""
        R = V(rings, float); off = rng.normal(0, jit, 2); P2 = np.stack([outline(kind, dr, z, dmg)[0] for z, dr, _ in R]) + off; m_ = len(R)
        if cap: P2[-1] = P2[-2] * .02 + V([0, -.3]) * .98
        P = fr(P2[..., 0], P2[..., 1] * 0 + R[:, :1], P2[..., 1]); G = P.reshape(-1, 3)
        nn = unit(vnormals(G, grid_faces(m_, k, flip=True), weld=False)) * (1, 1, 0 if drum else 1); q = G * 1.0
        dz = W3(q) * rough + W4(q) * rough * .5; e = smooth(.75, 1.7, W4(q * .8)) * chip * np.repeat(np.clip(1.0 - .5 * smooth(1.6, 3.2, R[:, 0]), .35, 1), k)
        G = G + nn * (dz - e)[:, None]
        zz = np.repeat(R[:, 0], k); hard = False
        for q_, d in enumerate(damage):      # ragged stone core where a shaft is gone, slanted fractures at both ends
            own = np.tile(ids, m_) == d['shaft']; core = own & (zz > d['z0']) & (zz < d['z1']); t0, n0, r0 = KINDS[kind][d['shaft']][:3]
            if not (own & (zz > d['z0'] - .1) & (zz < d['z1'] + .1)).any(): continue
            hard = True; G = G + nn * ((fbm(G * V([6, 6, 3.4]), seed + q_, 3) * .055 - .03 * np.abs(perlin(G * 9.0, seed + 5))) * core)[:, None]; sl = np.random.default_rng(seed * 7 + q_).normal(0, .30, (2, 2)); x, y = P2[..., 0].ravel() - t0, P2[..., 1].ravel() - n0
            for e, s_ in ((d['z0'], sl[0]), (d['z1'], sl[1])): near = own & (np.abs(zz - e) < .004); G[:, 2] += near * (x * s_[0] + y * s_[1] + .030 * fbm(np.c_[x, y, 0 * x + e] * 14, seed + 9, 3))
        P = G.reshape(m_, k, 3); o = rng.uniform(0, 1, 2); UV = np.stack(np.broadcast_arrays(pa[None] / 2.2 + o[0], R[:, :1] / 2.2 + o[1]), -1); LM = np.stack(np.broadcast_arrays(pa[None], R[:, :1]), -1)
        cav = np.clip(R[:, 2:], 0, 1) * np.ones((1, k)); cav[:, ids < 0] = np.maximum(cav[:, ids < 0], .75); ed = np.clip(-R[:, 2:], 0, 1) * np.ones((1, k)) * .7
        t = tint * (1 + rng.normal(0, .055)) * (1 + rng.normal(0, .018, 3)) if tt is None else tt
        mb.grid(m, P, UV, LM=LM, chart=ch, flip=True, tint=t, cav=cav, edge=ed, N=vnormals(G, grid_faces(m_, k, flip=True), weld=False).reshape(-1, 3) if hard else None)
        for q_, d in enumerate(damage if hard else ()):      # broken faces of the shaft: rough stone with a texture and light of its own, laid over the bare step
            own = np.where(ids == d['shaft'])[0]; rg = np.random.default_rng(seed * 11 + q_); bump = lambda h: V([0, 0, 1.0]) * (.005 + h * np.abs(rg.normal(0, 1, len(own))))[:, None]
            for e, up in ((d['z0'], 1), (d['z1'], -1)):
                r_ = np.where(np.abs(R[:, 0] - e) < .004)[0]
                if len(r_) < 4: continue
                A, C = P[r_[1 if up > 0 else 2], own], P[r_[2 if up > 0 else 1], own]
                sheet(mb, m, np.stack([A + (0, 0, up * .004), A * .70 + C * .30 + up * bump(.013), A * .34 + C * .66 + up * bump(.017), C + (0, 0, up * .012)]), (A + C).mean(0) / 2 + (0, 0, up), uv=1.5, dens=dens, tint=t * 1.12, edge=.15)
    # ---- plinth: one course of big chamfered blocks
    w = (plinth_w or {'five': 1.74, 'three': 1.62, 'octagon': 1.66}[kind]) / 2; front = {'five': .74, 'three': .70, 'octagon': .64}[kind]
    poly = V([[-w, -.62], [-w, front - .46], [-w + .42, front], [w - .42, front], [w, front - .46], [w, -.62]]); pc = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(poly, axis=0), axis=1))]); chp = mb.chart(pc[-1], .75, dens)
    seg = [np.linspace(0, 1, n + 1)[:-1] for n in (2, 3, 4, 3, 2)]; q = np.concatenate([poly[i] + (poly[i + 1] - poly[i]) * s[:, None] for i, s in enumerate(seg)] + [poly[-1:]]); qa = arclen(q)
    for z0, z1, g in ((0, .235, .0), (.235, base_h + .004, .03)):
        rows = [(z0 - .002 if z0 else -.03, g + .010, .9), (z0 + .022, g, .2), (z1 - .028 if z1 < .4 else z1 - .065, g, -.8), (z1 - .003 if z1 > .4 else z1 + .001, g + (.012 if z1 < .4 else .055), -.4 if z1 > .4 else .6), (z1, .60, .5) if z1 > .4 else (z1 + .002, .12, .8)]
        R = V(rows); cn = V([0, -.35]); G = []
        for z, ins, _ in R:
            p = q + unit(cn - q) * ins; G.append(fr(p[:, 0], np.full(len(p), z), p[:, 1]))
        G = V(G); f = G.reshape(-1, 3); nn = vnormals(f, grid_faces(len(R), len(q), flip=True), weld=False); ch2 = smooth(.55, 1.6, W4(f * 1.1)) * .07; ch2 = ch2.reshape(len(R), -1); ch2[0] *= .2; f = f + nn * (1, 1, 0) * (W3(f * 1.4) * .006 - ch2.ravel())[:, None]      # sideways only: the bed joint stays closed
        o = rng.uniform(0, 1, 2); UV = np.stack(np.broadcast_arrays(qa[None] / 2.2 + o[0], (R[:, :1] + R[:, 1:2]) / 2.2 + o[1]), -1); LM = np.stack(np.broadcast_arrays(qa[None], R[:, :1] + np.minimum(R[:, 1:2], .2)), -1)
        mb.grid(mat, f.reshape(G.shape), UV, LM=LM, chart=chp, flip=True, tint=tint * (1 + rng.normal(0, .05)) * .95, cav=np.clip(R[:, 2:], 0, 1) * np.ones((1, len(q))), edge=np.clip(-R[:, 2:], 0, 1) * np.ones((1, len(q))))
    # ---- bases, drums, annulet, capital
    emit(BASE, drum=True)
    ringz = 2.42 + rng.uniform(-.05, .05); zs = [.80]
    while zs[-1] < ringz - .3: zs.append(zs[-1] + rng.uniform(.42, .66))
    zs[-1] = ringz
    zs2 = [ringz + .135]
    while zs2[-1] < 4.30 - .45: zs2.append(zs2[-1] + rng.uniform(.58, .92))
    zs2[-1] = 4.30
    for Z in (zs, zs2):
        for a, b in zip(Z[:-1], Z[1:]):
            g = .004; emit(broken([(a - .010, -.024, .9), (a + g + .012, 0, 0)] + ([(b - g - .012, 0, 0), (b + .010, -.024, .9)] if Z is zs else [(b + g, 0, .3)]), a, b), jit=.0045, drum=True)      # above eye level only the lower edge of a joint shows
    emit([(ringz + z, d, s) for z, d, s in RING], jit=.002, chip=.03, drum=True)
    emit(CAP, jit=0, chip=.035, cap=True, drum=True)
    if foliage:
        for si, (t, n, r, a0, a1, m) in enumerate(KINDS[kind]):
            cnt = max(3, int(round(abs(a0 - a1) / 48)))
            for tier, (h0, H, W) in enumerate(((4.36, .23, .062), (4.42, .31, .074))):
                for q in range(cnt + (1 - tier)):
                    if rng.random() < .10: continue
                    a = np.radians(a0 + (a1 - a0) * (q + (.5 if tier else 0)) / max(1, cnt - (0 if tier else 0)))
                    if np.sin(a) < -.75: continue
                    od = V([np.cos(a), np.sin(a)]); c = V([t, n]) + od * (r + .012 + .010 * tier); out = fr.d(od[0], 0, od[1]); side = np.cross(V([0, 0, 1.0]), out); u = np.interp(np.degrees(a), sorted((a0, a1)), (1, 0)) if a0 > a1 else 0
                    kk = np.where(ids == si)[0]; lu = pa[kk[0]] + (pa[kk[-1]] - pa[kk[0]]) * u
                    leaf(mb, mat, fr(c[0], h0, c[1]).reshape(3), unit(out), unit(side), H * rng.uniform(.9, 1.06), W * (r / .19) ** .5, ch, (lu, h0), rng, tint=tint * .98)
    S = KINDS[kind]; core = V([(S[0][0] * .95, -.60), *((t * .9, n - .14) for t, n, *_ in S), (S[-1][0] * .95, -.60)]); sheet(mb, 'env_masonry', np.stack([fr(core[:, 0], z, core[:, 1]) for z in (.02, 4.85)], 1), fr(0, 2.5, 6).reshape(3), dens=6, tint=.10, cav=.9)      # dark rubble inside: an open joint must not show the void

def build():
    mb = MB('piers', 5)
    kinds = {0: 'three', 3: 'three', 4: 'three', 7: 'three', 8: 'three', 11: 'three', 12: 'three', 15: 'three', 5: 'five', 6: 'five', 13: 'five', 14: 'five', 1: 'five', 2: 'five', 9: 'five', 10: 'octagon'}
    dm = {1: [dict(shaft=4, z0=1.22, z1=2.22, cut=.60, back=.10)], 2: [dict(shaft=0, z0=2.86, z1=3.62, cut=.55, back=.09), dict(shaft=3, z0=.98, z1=1.46, cut=.42, back=.09)], 6: [dict(shaft=1, z0=1.52, z1=2.20, cut=.50, back=.10)], 9: [dict(shaft=1, z0=1.02, z1=1.92, cut=.52, back=.10)], 13: [dict(shaft=4, z0=1.12, z1=2.02, cut=.6)], 8: [dict(shaft=1, z0=2.92, z1=3.66, cut=.46, back=.12)], 0: [dict(shaft=0, z0=1.36, z1=2.16, cut=.55)], 4: [dict(shaft=2, z0=1.08, z1=1.70, cut=.50, back=.09)]}
    for i in range(L.NB):
        mb.region = region_of(L.P[i]); pier(mb, L.pier_frame(i), kinds[i], seed=i * 13, damage=dm.get(i, ()), foliage=i not in (3, 4, 7, 8), tint=L.STONE * (1.02 if i % 3 else .95))
    return mb

def region_of(p):
    """culling regions"""
    x, y = p[0], p[1]
    if y > 11.9: return 'n'
    if y < -11.9: return 's'
    return ('e' if x > 0 else 'w') + ('n' if y > 0 else 's')
