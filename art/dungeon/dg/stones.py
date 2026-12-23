"""Individually worn stones: ashlar, rubble, floor slabs. One convex polygon in, one bevelled, chipped, slightly crooked stone out."""
import numpy as np
from .mb import unit, vnormals, Frame
from .noise import Waves, smooth
from .shapes import inset, clean, area2, clip, clip_convex, difference
V = np.asarray

def _outline(Q, gap, seg, rng, rnd):
    Q = inset(Q, gap / 2)
    if area2(Q) < .004: return None
    e = np.roll(Q, -1, 0) - Q
    if np.linalg.norm(e, axis=1).min() < .006: Q = clean(Q, .008)
    if len(Q) < 3 or area2(Q) < .004: return None
    m = len(Q); O = []; e = np.roll(Q, -1, 0) - Q; L = np.linalg.norm(e, axis=1)
    for i in range(m):
        r0 = min(rnd * rng.uniform(.5, 1.7), L[i - 1] * .3); r1 = min(rnd * rng.uniform(.5, 1.7), L[i] * .3)
        O += [Q[i] - e[i - 1] / L[i - 1] * r0, Q[i] + e[i] / L[i] * r1] if rnd else [Q[i]]      # rounded corners, plain ones for stones far away
        k = int((L[i] - r1 - rnd) / seg)
        for q in range(1, k + 1): O.append(Q[i] + e[i] * (r1 / L[i] + (1 - (r1 + rnd) / L[i]) * q / (k + 1)))
    O = V(O); d = unit(np.roll(O, -1, 0) - np.roll(O, 1, 0)); return O, np.stack([-d[:, 1], d[:, 0]], 1)

def stone(mb, mat, fr, Q, rng, chart, lmo=(0, 0), gap=.012, depth=.05, bevel=.015, seg=.30, lod=2, amp=.007, tilt=.008, out=0.0, chips=1.0, uv=2.2, tint=(1, 1, 1), sides=True,
          mortar=None, mdepth=.028, rnd=.018, seed=0, var=.15, dish=0.0, wob=.0055, region=None, uvrot=True, bake=True, hfn=None):
    """lod 1: bevel + fan. lod 1.5: the same with an irregular outline. lod 2: rounded bevel. lod 3: rounded bevel + inner ring. sides: full side walls. Q is (t, z) in the frame, CCW seen from the room."""
    r = _outline(Q, gap, seg if lod > 1 else 9, rng, rnd)
    if mortar is not None:
        n = len(Q); P = fr(Q[:, 0], Q[:, 1], -mdepth + (hfn(Q) if hfn is not None else 0)); F = [[0, i, i + 1] for i in range(1, n - 1)]
        mb.add(mortar, P, F, UV=Q / 1.6, N=np.tile(fr.N, (n, 1)), LM=Q - lmo, chart=chart, bake=False, cav=.55, region=region)
    if r is None: return
    O, Nn = r; k = len(O); O = O + Nn * (np.clip(Waves(rng, 3.2)(O), -1, 1) * wob + wob)[:, None]; c = O.mean(0); size = np.sqrt(max(area2(O), 0))
    if size < .05: return
    # insets run towards the centre, so rings stay star shaped and never fold over
    I = unit(c - O); I = I / np.maximum((I * Nn).sum(1), .42)[:, None]; lim = np.linalg.norm(c - O, axis=1) / np.linalg.norm(I, axis=1) * .72
    wb, wh = Waves(rng, 5.0), Waves(rng, 1.9); b = bevel * np.clip(1 + .65 * wb(O), .35, 2.5); dep = b * rng.uniform(.8, 1.2)
    for _ in range(rng.poisson(chips * min(1.6, size * 2))):
        p = O[rng.integers(k)] + rng.normal(0, .02, 2); rad = rng.uniform(.05, .16) * min(1.3, size * 1.6); a = rng.uniform(.015, .05) * min(1.2, size * 1.8)
        w = smooth(0, 1, 1 - np.linalg.norm(O - p, axis=1) / rad); b = b + a * w; dep = dep + a * w * rng.uniform(.5, 1.1)
    b = np.minimum(b, np.minimum(size * .3, lim)); tl = rng.normal(0, tilt, 2)
    h = lambda q, s: out + ((q - c) @ tl) / max(size, .2) + amp * wh(q) * s - dish * s
    ang = (rng.integers(4) * 90 if uvrot else rng.integers(2) * 180) + rng.uniform(-6, 6); ca, sa = np.cos(np.radians(ang)), np.sin(np.radians(ang)); R = V([[ca, -sa], [sa, ca]]); uo = rng.uniform(0, 1, 2)
    rings = []   # (points2d, height, uv2d, cavity, edge)
    if sides: rings.append((O, np.full(k, -depth), O - I * (depth - dep)[:, None], 1.0, 0))
    R1 = O; h1 = h(R1, .4) - (dep if sides else np.maximum(dep + .006, min(mdepth, .024))); rings.append((R1, h1, O - I * .3 * dep[:, None], .75, .1))
    if lod >= 2: q = O + I * (b * .32)[:, None]; rings.append((q, h(q, .6) - dep * .26, q, .25, 1.0))
    q = O + I * b[:, None]; rings.append((q, h(q, .8), q, .05, .55))
    if lod > 2:
        q = c + (O + I * b[:, None] - c) * .55; rings.append((q, h(q, 1), q, 0, .0))
    P2 = np.concatenate([x[0] for x in rings] + [c[None]]); H = np.concatenate([x[1] for x in rings] + [h(c[None], 1.2)]); U = np.concatenate([x[2] for x in rings] + [c[None]])
    cav = np.concatenate([np.full(k, x[3]) for x in rings] + [[0]]); ed = np.concatenate([np.full(k, x[4]) for x in rings] + [[0]]); F = []; bk = []; j = np.arange(k); j2 = (j + 1) % k
    for q in range(len(rings) - 1):
        a, d = q * k, (q + 1) * k; F += [np.stack([a + j, a + j2, d + j2], 1), np.stack([a + j, d + j2, d + j], 1)]; bk += [np.full(2 * k, not (sides and q == 0))]
    a = (len(rings) - 1) * k; F.append(np.stack([a + j, a + j2, np.full(k, len(P2) - 1)], 1)); bk.append(np.full(k, True)); F = np.concatenate(F)
    if hfn is not None: H = H + hfn(P2)
    P = fr(P2[:, 0], P2[:, 1], H); N = vnormals(P, F, weld=False)
    m2 = (len(rings) - (2 if lod > 2 else 1)) * k; f2 = F[(F >= m2).all(1)]; Nf = vnormals(P, f2, weld=False); N[m2:] = unit(Nf[m2:] * .8 + N[m2:] * .2)   # flat faces stay flat, only the arris is soft
    tt = V(tint, float) * (1 + rng.normal(0, var)) * (1 + rng.normal(0, .025, 3))
    mb.add(mat, P, F, UV=(U @ R) / uv + uo, N=N, LM=P2 - lmo, chart=chart, tint=tt, cav=cav, edge=ed, bake=np.concatenate(bk) & bake, region=region)

def courses(rng, z0, z1, hs=(.28, .44), first=None):
    z = [z0]
    if first: z.append(z0 + first)
    while z[-1] < z1 - hs[0] * .5: z.append(z[-1] + rng.uniform(*hs))
    z[-1] = z1; return z

def masonry(mb, mat, fr, hull, holes=(), hs=(.28, .44), ws=(.42, .95), seed=0, chart=None, dens=40, mortar='env_dirt', tint=(1, 1, 1), lod=1.5, out_sd=.011, miss=.014, thin=.13, z0=None, first=None, prob_out=.05, lmo=None, tintfn=None, lodfn=None, ragged=None, **kw):
    """coursed ashlar inside the convex polygon hull (t,z CCW) minus convex holes"""
    rng = np.random.default_rng(seed); hull = V(hull, float); lo, hi = hull.min(0), hull.max(0); lmo = lo if lmo is None else lmo
    if chart is None: chart = mb.chart(*(hi - lo), dens)
    zs = courses(rng, lo[1] if z0 is None else z0, hi[1], hs, first); cnt = 0
    for a, b in zip(zs[:-1], zs[1:]):
        t = lo[0] - rng.uniform(0, ws[1]); hc = b - a
        while t < hi[0]:
            w = rng.uniform(*ws) * (1.0 if rng.random() > .12 else .55); cells = [(t, a, t + w, b)]
            if rng.random() < thin: m = a + hc * rng.uniform(.4, .6); cells = [(t, a, t + w, m), (t, m, t + w, b)]
            elif rng.random() < thin * .6 and w > .6: m = t + w * rng.uniform(.35, .65); cells = [(t, a, m, b), (m, a, t + w, b)]
            t += w
            for x0, y0, x1, y1 in cells:
                Q = V([[x0, y0], [x1, y0], [x1, y1], [x0, y1]])
                Q = Q + rng.normal(0, .004, Q.shape)
                Q = clip_convex(Q, hull); ps = [Q] if len(Q) >= 3 else []
                for H in holes: ps = [p for q in ps for p in difference(q, H)]
                if not ps: continue
                Q = max(ps, key=area2)
                for p in ps:      # what the arch cuts off on its other side: a small stone of its own, or mortar
                    if (p is Q and area2(p) >= .012) or area2(p) < .0008 or (ragged is not None and ragged(p.mean(0))): continue
                    if area2(p) >= .016: stone(mb, mat, fr, p, np.random.default_rng(seed * 1000 + 777 + cnt), chart, lmo, out=0, tint=V(tint, float) * .93, mortar=mortar, lod=1, gap=.008, bevel=.009, chips=.3, depth=.05, sides=False, region=kw.get('region'))
                    else: mb.add(mat, fr(p[:, 0], p[:, 1], -.012), [[0, i, i + 1] for i in range(1, len(p) - 1)], UV=p / 2.2, N=np.tile(fr.N, (len(p), 1)), LM=p - lmo, chart=chart, tint=V(tint, float) * .78, cav=.45, region=kw.get('region'))
                if area2(Q) < .012: continue
                if ragged is not None and ragged(Q.mean(0)): continue
                o = rng.normal(0, out_sd); u = rng.random()
                if u < miss: o = -rng.uniform(.06, .10)
                elif u < miss + prob_out: o += rng.uniform(.012, .03)
                c = Q.mean(0); tt = V(tint, float) * (tintfn(c) if tintfn else 1)
                k2 = kw if ragged is None else {**kw, 'sides': any(ragged(c + .5 * V([np.cos(x), np.sin(x)])) for x in np.arange(0, 6.28, .7))}      # full depth only where the wall is torn open
                if 'seg' not in kw: k2 = {**k2, 'seg': .34 if c[1] < 2.6 else .55 if c[1] < 5.6 else .85}      # finer outlines at eye level
                if c[1] > 6.0: k2 = {**k2, 'rnd': 0}      # nobody sees round corners up there
                stone(mb, mat, fr, Q, rng, chart, lmo, out=o, seed=seed * 1000 + cnt, tint=tt, mortar=mortar, lod=lodfn(c) if lodfn else lod, depth=(.05 if ragged is None else .14) + max(0, -o), mdepth=.028 + max(0, -o + .0), **k2); cnt += 1
    return chart
