"""Worn flagstones: a round pavement with a drain under the oculus, coursed slabs around it, sunk and broken ones that hold water."""
import numpy as np
from .mb import MB, Frame, unit, vnormals, grid_faces
from .noise import Waves, smooth, fbm
from .shapes import *
from .stones import stone, courses, masonry
from .kit import tube, rubble, slab, lathe
from . import layout as L
V = np.asarray
MAT = 'env_floor'
# puddle hollows: x, y, radius, depth
HOLLOWS = [(-1.7, -.9, 1.5, .026), (1.5, 1.35, .9, .018), (4.6, 5.4, 1.15, .022), (-6.4, 2.4, 1.3, .022), (7.6, -1.2, 1.2, .022), (-4.4, -7.2, 1.1, .020), (-3.0, 8.9, 1.0, .02), (6.6, -7.7, .9, .018), (-8.9, 8.2, 1.2, .024)]
# grave slabs let into the pavement: x, y, turn, device, broken
LEDGERS = [(-1.28, 5.75, 0, 'cross', 0), (1.22, 5.95, 2, 'sword', 1), (3.35, -5.9, -3, 'shield', 0), (-3.9, -4.15, 4, 'cross', 1)]
LW, LH = 1.06, 2.16
def ledger_rect(x, y, a, grow=0.0):
    c, s = np.cos(np.radians(a)), np.sin(np.radians(a)); w, h = LW / 2 + grow, LH / 2 + grow; return V([[-w, -h], [w, -h], [w, h], [-w, h]]) @ V([[c, s], [-s, c]]) + (x, y)
def outside(Q, H):
    """convex pieces of Q that lie outside the convex outline H"""
    out = []; H = ccw(H)
    for i in range(len(H)):
        a, b = H[i], H[(i + 1) % len(H)]; n = V([-(b - a)[1], (b - a)[0]]); n = n / np.linalg.norm(n); p = clean(clip(Q, a, -n)); out += [p] if len(p) >= 3 and area2(p) > .012 else []; Q = clip(Q, a, n)
        if len(Q) < 3: break
    return out
def ledger(mb, fr, x, y, a, kind, broken, ch, lo, rng):
    """worn grave slab: double fillet around a cross, a sword or a shield, all a few millimetres high"""
    c, s = np.cos(np.radians(a)), np.sin(np.radians(a)); M = V([[c, s], [-s, c]]); T = lambda q: V(q, float) @ M + (x, y); tint = L.STONE * V([.84, .90, .98]) * (1.0 if kind != 'shield' else .86); reg = 'floor_' + ('n' if y > 0 else 's') + ('e' if x > 0 else 'w'); Q = ledger_rect(x, y, a); parts = [Q]
    if broken: m = T([[rng.uniform(-.1, .1), rng.uniform(-.35, .35)]])[0]; d = unit(V([.35, 1.0]) @ M); parts = [clean(clip(Q, m, d)), clean(clip(Q, m, -d))]
    for k, q in enumerate(parts): stone(mb, MAT, fr, q, rng, ch, lo, gap=.012, bevel=.012, seg=.3, lod=2, amp=.003, tilt=.005 * broken, out=.002 - .006 * k, chips=2.4, uv=2.6, tint=tint * .80, sides=False, mortar='env_dirt', mdepth=.026, wob=.004, var=.02, hfn=height, region=reg)
    up = lambda q: fr(q[:, 0], q[:, 1], height(q) + .0035); pr = V([[-.013, -.012], [-.009, .003], [.009, .003], [.013, -.012]])
    for g, w in ((.075, 1.0), (.125, .55)): r = V([[-LW / 2 + g, -LH / 2 + g], [LW / 2 - g, -LH / 2 + g], [LW / 2 - g, LH / 2 - g], [-LW / 2 + g, LH / 2 - g], [-LW / 2 + g, -LH / 2 + g]]); mb.region = reg; [sweep(mb, MAT, up(T(densify(r[i_:i_ + 2], .4))), (0, 0, 1.0), pr * (w, 1.35), stone=1.1, seed=int(1000 * abs(x)) + i_, dens=60, uv=2.6, tint=tint * 1.12, joint=.001, wear=.25, jit=.0, rough=.001) for i_ in range(4)]
    def piece(q): q = ccw(T(q)); l2 = q.min(0); stone(mb, MAT, fr, q, rng, mb.chart(*np.ptp(q, 0), 70), l2, gap=.0, bevel=.007, seg=.2, lod=1.5, amp=.0015, tilt=0, out=.0080, chips=.8, uv=2.6, tint=tint * 1.16, sides=False, wob=.0015, var=.02, rnd=.004, hfn=height, region=reg)
    if kind == 'cross':      # flared arms on three steps
        for z, w in ((-.80, .33), (-.72, .24), (-.64, .15)): piece([[-w, z - .035], [w, z - .035], [w, z + .035], [-w, z + .035]])
        piece([[-.030, -.60], [.030, -.60], [.034, .28], [-.034, .28]]); piece([[-.034, .36], [.034, .36], [.085, .72], [-.085, .72]]); piece([[-.036, .30], [-.036, .355], [-.30, .40], [-.30, .245]]); piece([[.036, .30], [.30, .245], [.30, .40], [.036, .355]])
    elif kind == 'sword':
        piece([[-.040, .44], [-.008, -.74], [.008, -.74], [.040, .44]]); piece([[-.24, .455], [.24, .455], [.25, .505], [-.25, .505]]); piece([[-.020, .515], [.020, .515], [.017, .70], [-.017, .70]]); t = np.linspace(0, 2 * np.pi, 9)[:-1]; piece(np.c_[.048 * np.cos(t), .75 + .048 * np.sin(t)])
    else:      # heater shield, chief and pale
        piece([[-.27, .30], [.27, .30], [.27, .46], [-.27, .46]]); piece([[-.27, .275], [-.27, .02], [-.045, .02], [-.045, .275]]); piece([[.045, .275], [.045, .02], [.27, .02], [.27, .275]]); piece([[-.262, -.005], [-.20, -.20], [-.045, -.35], [-.045, -.005]]); piece([[.262, -.005], [.045, -.005], [.045, -.35], [.20, -.20]])
        for z in (-.62, -.74): piece([[-.30, z - .022], [.30, z - .022], [.30, z + .022], [-.30, z + .022]])
def height(q):
    """gentle settlement of the whole floor, metres"""
    q = V(q, float); h = .006 * fbm(np.c_[q * .33, np.zeros(len(q))], 41, 2)
    for x, y, r, d in HOLLOWS: h = h - d * (1 - smooth(.25, 1.0, np.hypot(q[:, 0] - x, (q[:, 1] - y) * 1.25) / r))
    return h
def build():
    mb = MB('floor', 7); rng = np.random.default_rng(7); fr = Frame((0, 0, 0), (0, 0, 1), (0, 1, 0)); hull = inset(L.P, -.42); lo, hi = hull.min(0), hull.max(0); mb.region = 'floor'
    ch = mb.chart(*(hi - lo), 74); R3 = 2.86; ring = np.stack([np.cos(np.linspace(0, 2 * np.pi, 33)[:-1]), np.sin(np.linspace(0, 2 * np.pi, 33)[:-1])], 1)
    kw = dict(gap=.020, bevel=.013, amp=.0035, tilt=.0035, uv=2.6, lod=2, seg=.50, sides=False, depth=.06, mortar='env_dirt', mdepth=.026, rnd=.018, var=.10, wob=.006, hfn=height); cnt = [0]
    def put(Q, **o):
        """one slab: whole, cracked, sunk or gone"""
        if len(Q) < 3 or area2(Q) < .03: return
        cnt[0] += 1; c = Q.mean(0); k = {**kw, **o}; edge = 13 - np.hypot(*c) ; u = rng.random(); near = np.hypot(*c) < 6; sz = area2(Q)
        reg = 'floor_' + ('n' if c[1] > 0 else 's') + ('e' if c[0] > 0 else 'w'); t = L.STONE * (1 + .05 * np.sin(c[0] * .9 + 2) * np.sin(c[1] * .7)); k.update(region=reg, tint=t)
        if np.hypot(c[0], c[1] * .85) > 4.4: k.update(lod=1.5, seg=.7)
        if u < .030 and sz > .3:     # missing: dirt and pebbles
            n = len(Q); P = np.c_[Q, height(Q) - .030]; mb.add('env_dirt', np.concatenate([P, [[*c, height(c[None])[0] - .034]]]), [[i, (i + 1) % n, n] for i in range(n)], UV=np.concatenate([Q, c[None]]) / 1.6, N=np.tile([0, 0, 1.0], (n + 1, 1)), LM=np.concatenate([Q, c[None]]) - lo, chart=ch, cav=.4, region=reg)
            m = rng.integers(7, 13); w = rng.dirichlet(np.ones(n), m); p = w @ Q; s = rng.uniform(.03, .10, m); rubble(mb, None, np.c_[p, height(p) - .03], s, 9000 + cnt[0], tint=L.STONE * .9, region=reg); return
        if u < .19 and sz > .45:     # cracked in two to four
            parts = [Q]
            for _ in range(rng.integers(1, 4)):
                j = int(np.argmax([area2(p) for p in parts])); q = parts.pop(j); d = unit(rng.normal(0, 1, 2)); m = q.mean(0) + rng.normal(0, .06, 2); parts += [x for x in (clean(clip(q, m, d)), clean(clip(q, m, -d))) if len(x) >= 3]
            for q in parts:
                if area2(q) > .02: stone(mb, MAT, fr, q, np.random.default_rng([cnt[0], 5]) if False else rng, ch, lo, **{**k, 'gap': .008, 'tilt': .009, 'out': rng.normal(-.002, .004), 'chips': 2.2, 'var': .03, 'bevel': .008})
            return
        out = rng.normal(0, .0035)
        if u > .93: out -= rng.uniform(.006, .016)
        elif u > .90: out += rng.uniform(.004, .008)
        stone(mb, MAT, fr, Q, rng, ch, lo, out=out, chips=1.5 if near else 1.1, **k)
    # round pavement
    pol = lambda r, a: V([r * np.cos(a), r * np.sin(a)])
    for r0, r1, n, ph in ((.60, 1.13, 8, .2), (1.13, 1.80, 13, .05), (1.80, 2.56, 18, .13), (2.56, 2.86, 30, 0)):
        a = np.linspace(0, 2 * np.pi, n + 1) + ph; a[1:-1] += rng.uniform(-.12, .12, n - 1) * 2 * np.pi / n
        for i in range(n): am = np.linspace(a[i], a[i + 1], 4); put(V([pol(r0, a[i + 1]), pol(r0, a[i])] + [pol(r1, x) for x in am]), tint=L.STONE)
    # coursed field
    y = lo[1]; yy = [y]
    while y < hi[1]: y += rng.uniform(.62, 1.08); yy.append(y)
    disc = ring * R3
    for a, b in zip(yy[:-1], yy[1:]):
        x = lo[0] - rng.uniform(0, 1.2)
        while x < hi[0]:
            w = rng.uniform(.68, 1.55) * (1 if rng.random() > .15 else .6); cells = [(x, a, x + w, b)]
            if rng.random() < .10 and b - a > .85: m = a + (b - a) * rng.uniform(.4, .6); cells = [(x, a, x + w, m), (x, m, x + w, b)]
            x += w
            for x0, y0, x1, y1 in cells:
                Q = V([[x0, y0], [x1, y0], [x1, y1], [x0, y1]]) + rng.normal(0, .012, (4, 2)); Q = clip_convex(Q, hull)
                if len(Q): Q = subtract_convex(Q, disc)
                if len(Q) < 3: continue
                ps = [Q]
                for x_, y_, a_, *_ in LEDGERS:
                    H = ledger_rect(x_, y_, a_); ps = [w_ for p in ps for w_ in (outside(p, H) if (p.min(0) < H.max(0)).all() and (p.max(0) > H.min(0)).all() else [p])]
                for p in ps: put(p)
    for x_, y_, a_, kind, broken in LEDGERS: ledger(mb, fr, x_, y_, a_, kind, broken, ch, lo, rng)
    mb.region = 'floor'
    from .kit import plate
    a = np.linspace(0, 2 * np.pi, 33)[:-1]; plate(mb, 'env_dirt', fr, inset(L.P, -.6), [np.c_[.55 * np.cos(a), .55 * np.sin(a)]], n=-.062, uv=1.6, tint=.45, cav=.8, chart=ch, lmo=lo, bake=False, seg=3)      # bed under the slabs
    # drain: iron grate in a stone rim
    n = 24; a = np.linspace(0, 2 * np.pi, n + 1); g = [(.60, -.03), (.585, -.012), (.565, -.004), (.49, -.006), (.47, -.02), (.465, -.30)]
    G = np.stack([np.c_[np.cos(a) * r, np.sin(a) * r, np.full(n + 1, z)] for r, z in g]); mb.grid(MAT, G, np.stack(np.broadcast_arrays(a[None] * .5 / 2.6, V([x[0] - x[1] for x in g])[:, None] / 2.6), -1), LM=G[..., :2] - lo, chart=ch, flip=True, region='floor_nw', cav=np.broadcast_to(V([.8, .1, 0, 0, .6, 1.0])[:, None], (6, n + 1)).copy(), edge=.2, tint=.86)
    mb.add('env_dirt', np.c_[ring * .47, np.full(32, -.30)], [[0, i, i + 1] for i in range(1, 31)], UV=ring, LM=ring * .47 - lo, chart=ch, tint=.25, bake=False, region='floor_nw')
    zt = -.010
    for r, w in ((.455, .020), (.30, .013), (.155, .013)):
        p = np.c_[np.cos(a) * r, np.sin(a) * r, np.full(n + 1, zt)]; tube(mb, 'env_iron', p, w, 4, flat=(1, .9), caps=False, ref=(0, 0, 1), dens=50, uv=.8)
    for q in range(8): t = q * np.pi / 4 + .1; d = V([np.cos(t), np.sin(t)]); tube(mb, 'env_iron', np.c_[d[None] * V([[.05], [.46]]), [zt - .002, zt - .002]], .013, 4, flat=(1, 1), dens=50, uv=.8)
    lathe(mb, 'env_iron', (0, 0, zt - .01), [(.07, 0), (.075, .012), (.05, .02), (.0, .022)], 10, dens=50, uv=.8)
    # water: flat sheets just under slab level, the crooked slabs cut the shoreline
    for i, (x, y, r, d) in enumerate(HOLLOWS):
        k = 26; t = np.linspace(0, 2 * np.pi, k, endpoint=False); W = Waves(np.random.default_rng(60 + i), .6, 5, 2); rr = r * (.86 + .10 * W(np.c_[np.cos(t), np.sin(t)])); q = np.c_[x + np.cos(t) * rr, y + np.sin(t) * rr / 1.25]; z = -.0095 - .10 * max(0, d - .024)
        P = np.concatenate([[[x, y, z]], np.c_[q, np.full(k, z)]]); mb.add('env_water', P, [[0, 1 + j, 1 + (j + 1) % k] for j in range(k)], UV=P[:, :2] / 2, N=np.tile([0, 0, 1.0], (k + 1, 1)), LM=P[:, :2] - lo, chart=ch, bake=False, region='floor_water')
    print('  slabs', cnt[0]); return mb
