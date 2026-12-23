"""What people left behind: beds, chains, barrels, bones, the furniture of the altar. Scans are CC0 (docs/credits/dungeon.md), the rest is modelled here."""
import numpy as np, os
from .mb import MB, Frame, unit, vnormals, grid_faces
from .noise import Waves, smooth, fbm
from .shapes import *
from .kit import *
from .bays import beam, fallen, arch_top
from .bones import load_glb, put, lay, memo, Skeleton, Skull, POSES, euler, rx, ry, rz, tile_uv, SRC, joint
from .fires import candle, candles, cluster, sconce, brazier, lantern
from .rocks import heap, rock
from .stones import stone, masonry
from .piers import region_of
from . import layout as L
V = np.asarray
IR, WD, TR, ST = 'env_iron', 'env_wood', 'env_stone_trim', 'env_stone'
def basis(fr, yaw=0, pitch=0, roll=0): return np.stack([fr.T, -fr.N, fr.Z], 1) @ rz(yaw) @ rx(pitch) @ ry(roll)

# ------------------------------------------------------------------ scans
def autosmooth(o, deg=40):
    """normals with hard edges, computed across uv seams"""
    P, F = o['P'], o['F']; _, w = np.unique(np.round(P / 1e-5).astype(np.int64), axis=0, return_inverse=True); w = w.ravel(); fn = np.cross(P[F[:, 1]] - P[F[:, 0]], P[F[:, 2]] - P[F[:, 0]]); un = unit(fn); c = np.cos(np.radians(deg)); inc = {}
    for i, f in enumerate(F):
        for k in range(3): inc.setdefault(w[f[k]], []).append(i)
    keys = {}; src = []; N = []; F2 = np.empty_like(F)
    for i, f in enumerate(F):
        for k in range(3):
            a = inc[w[f[k]]]; n = fn[a][un[a] @ un[i] > c].sum(0); n = n / (np.linalg.norm(n) + 1e-12); key = (f[k], *np.round(n * 20).astype(int))
            if key not in keys: keys[key] = len(src); src.append(f[k]); N.append(n)
            F2[i, k] = keys[key]
    return dict(P=P[src], UV=o['UV'][src], N=V(N), F=F2)
def scan(name, tris, tiles, pick=None, key='', deg=40, drop=()):
    """tiles: material name -> box of the atlas"""
    def make():
        parts = [o for o in load_glb(os.path.join(SRC, f'models/{name}/{name}.gltf'), target=tris, pick=pick) if o['mat'] not in drop]; out = []; k = 0
        for o in parts: q = autosmooth(o, deg); q['UV'] = tile_uv(q['UV'], 'props', tiles.get(o['mat'], tiles.get('*'))); q['F'] = q['F'] + k; k += len(q['P']); out.append(q)
        m = {a: np.concatenate([q[a] for q in out]) for a in ('P', 'UV', 'N', 'F')}; print('  scan', name, key, len(m['F'])); return m
    return memo(f'{name}{key}_{tris}', make)
def place(mb, m, fr, t, z, n, yaw=0, pitch=0, roll=0, scale=1.0, tint=(1, 1, 1), mat='env_props', dens=44, rng=None): put(mb, m, basis(fr, yaw, pitch, roll), fr(t, z, n).reshape(3), V([0, 0, 0.0]), scale, rng, tint, mat, dens)
barrel = lambda: scan('wooden_barrels_01', 900, {'*': 'barrel'}, lambda n: n.endswith('barrel01'), '_a')
def staves(k): return scan('wooden_barrels_01', {1: 700, 3: 420, 8: 200}[k], {'*': 'staves'}, lambda n: n.endswith(f'piece{k:02d}'), f'_p{k}')
bucket = lambda: scan('wooden_bucket_01', 900, {'*': 'bucket'})
crate = lambda: scan('wooden_crate_01', 700, {'*': 'crate'})
stool = lambda: scan('wooden_stool_02', 600, {'*': 'stool'})
chest = lambda: scan('treasure_chest', 1700, {'*': 'chest'}, lambda n: 'handle' not in n)
statue = lambda: scan('gothic_statue', 9000, {'*': 'statue'}, deg=80)
lion = lambda: scan('lion_head', 1900, {'*': 'lion'}, deg=80)
shield = lambda: scan('kite_shield', 1500, {'kite_shield_body': 'shield', '*': 'shield_trim'})
estoc = lambda: scan('antique_estoc', 1000, {'*': 'estoc'})
holder = lambda: scan('brass_candleholders', 1900, {'*': 'holder'}, lambda n: n.endswith('_03'), '_3', drop=('brass_candleholders_flame',))
_S = {}
def skel(low=False): return _S['l' if low else 'b'] if ('l' if low else 'b') in _S else _S.setdefault('l' if low else 'b', Skeleton(.27 if low else .36))      # low: behind bars or high up
def skull(): return _S.setdefault('s', Skull(640, 135))

# ------------------------------------------------------------------ small things
def straw(mb, fr, t, n, z, a, b, h, seed, blades=70, yaw=0):
    rng = np.random.default_rng(seed); nr, na = 6, 15; r = np.linspace(0, 1, nr)[:, None]; w = np.linspace(0, 2 * np.pi, na + 1)[None]; p1, p2 = rng.uniform(0, 6.28, 2); wob = 1 + .16 * np.sin(2 * w + p1) + .12 * np.sin(3 * w + p2); X, Y = r * np.cos(w) * a * wob, r * np.sin(w) * b * wob; c, s = np.cos(np.radians(yaw)), np.sin(np.radians(yaw)); X, Y = X * c - Y * s, X * s + Y * c
    f = fbm(np.c_[X.ravel() * 3.1, Y.ravel() * 3.1, 0 * X.ravel() + seed], seed, 3).reshape(X.shape); Z = z - .015 + h * (1 - r ** 1.7) * (1 + .8 * f) + .03 * (1 - r) ; m = max(a, b) * 1.4; ch = mb.chart(2 * m, 2 * m, 30); mb.grid('env_straw', fr(t + X, Z, n + Y), np.stack([X * .8 + Y * .6, Y * .8 - X * .6], -1) / .75, LM=np.stack([X + m, Y + m], -1), chart=ch, flip=True, tint=rng.uniform(.8, 1.05), cav=np.clip(.35 - f * .6 + .4 * (r > .9), 0, .9))
    q = rng.normal(0, .55, (blades, 2)) * (a, b) * 1.15; q = q @ V([[c, s], [-s, c]]); an = rng.uniform(0, 6.28, blades); ln = rng.uniform(.10, .30, blades); up = rng.normal(0, .10, blades); rr = np.clip(np.hypot(q[:, 0] / a, q[:, 1] / b), 0, 1); zz = z + h * (1 - rr ** 1.7) + .012 + rng.uniform(0, .02, blades); d = np.c_[np.cos(an), np.sin(an)]; P = []; wd = .0045
    for k in range(blades):
        e0, e1 = q[k] - d[k] * ln[k] / 2, q[k] + d[k] * ln[k] / 2; s_ = V([-d[k, 1], d[k, 0]]) * wd; P += [(*(e0 - s_), zz[k]), (*(e0 + s_), zz[k]), (*(e1 + s_ * .6), zz[k] + abs(up[k]) * ln[k] * 2), (*(e1 - s_ * .6), zz[k] + abs(up[k]) * ln[k] * 2)]
    P = V(P); F = V([[4 * k + x for x in f] for k in range(blades) for f in ((0, 2, 1), (0, 3, 2))]); mb.add('env_straw', fr(t + P[:, 0], P[:, 2], n + P[:, 1]), F, np.tile(V([[0, 0], [.012, 0], [.012, .3], [0, .3]]), (blades, 1)) + np.repeat(rng.random((blades, 2)), 4, 0), np.tile([0, 0, 1.0], (len(P), 1)), np.clip(P[:, :2] + m, 0, 2 * m), ch, tint=np.repeat(rng.uniform(.8, 1.5, blades), 4)[:, None] * np.ones(3), bake=False)
def ring(mb, fr, t, z, n, r=.065, w=.010, seed=0, plate_=True, tilt=0.0):
    """iron ring in a staple. Returns its lowest point"""
    if plate_: slab(mb, IR, fr(t, z, n + .006).reshape(3), (fr.T, fr.Z, fr.N), (.045, .055, .007), uv=.8, dens=44, bevel=.004)
    a = np.linspace(0, np.pi, 6); tube(mb, IR, fr(0 * a + t, z + .024 * np.cos(a), n + .012 + .034 * np.sin(a)), .008, 5, dens=40, uv=.8); a = np.linspace(np.pi / 2, 2.5 * np.pi, 15); tube(mb, IR, fr(t + r * np.cos(a), z + .022 - r + r * np.sin(a), n + .036 + tilt * (1 - np.sin(a))), w, 5, caps=False, dens=44, uv=.8, seed=seed); return fr(t, z + .022 - 2 * r, n + .036 + 2 * tilt).reshape(3)
def cuff(mb, c, R, r=.042, open_=0.0, seed=0):
    """hinged manacle around the local z axis"""
    R = V(R); a = np.linspace(0, 2 * np.pi - open_, 13); tube(mb, IR, V(c) + np.stack([r * np.cos(a), r * 1.15 * np.sin(a), 0 * a], 1) @ R.T, .021, 4, flat=(.25, 1.0), caps=open_ > 0, ref=R[:, 2] if False else None, dens=50, uv=.8, seed=seed); lathe(mb, IR, V(c) + V([r * 1.12, 0, -.02]) @ R.T, [(.012, 0), (.012, .04), (0, .042)], 6, axis=R[:, 2], dens=40, uv=.8)
def drop(mb, a, length, seed, link=.085, thick=.0075, sway=(0, 0), end='cuff', sides=3, seg=8):
    """chain that hangs from a, with something at its end. Returns the end point"""
    p = hang(a, length, sway); chain(mb, p, link, thick, seed=seed, sides=sides, seg=seg)
    rng = np.random.default_rng(seed)
    if end == 'cuff': cuff(mb, p[-1] - (0, 0, .055), euler(80 + rng.normal(0, 12), rng.normal(0, 15), rng.uniform(0, 180)), open_=.0 if rng.random() < .4 else 1.1, seed=seed)
    if end == 'hook': a_ = np.linspace(-.5 * np.pi, 1.05 * np.pi, 12); g = rng.uniform(0, 3.14); q = np.c_[np.cos(a_) * .075, 0 * a_, np.sin(a_) * .075]; q = np.concatenate([[[0, 0, .20], [0, 0, .11]], (q + (0, 0, 0))[::-1] * (1, 1, 1)]) ; q = np.c_[q[:, 0] * np.cos(g), q[:, 0] * np.sin(g), q[:, 2]]; tube(mb, IR, p[-1] + q - (0, 0, .20), np.linspace(.014, .006, len(q)), 5, dens=30, uv=.8)
    return p[-1]
def loose(mb, sk, bone, p, yaw, scale=1.0, tint=(1, 1, 1), pitch=88, roll=None, rng=None):
    """a single bone lying on the ground at p"""
    rng = rng or np.random.default_rng(int(abs(p[0]) * 997 + abs(p[1]) * 131)); q = sk.parts[bone]; c = (q['P'].min(0) + q['P'].max(0)) / 2; R = rz(yaw) @ rx(pitch + rng.normal(0, 3)) @ rz(rng.uniform(0, 360) if roll is None else roll); W = (q['P'] - c) @ R.T; lay(mb, q, R, V(p, float) + (0, 0, -W[:, 2].min() * scale - .004), c, scale, rng, tint, dens=56, yaw=yaw)
def skeleton(mb, pose, fr, t, z, n, yaw=0, over=None, skip=(), seed=0, tint=(1, 1, 1), tilt=0.0, scale=1.03, low=False):
    q = POSES[pose]; rot = {**q['rot'], **(over or {})}; Bs = basis(fr, yaw) @ rx(tilt); return skel(low).pose(mb, rot, fr(t, z, n).reshape(3) + Bs @ V(q['root'], float), Bs @ euler(*q['R0']), skip=skip, scale=scale, seed=seed, tint=tint)
LONG = ['hip_l', 'hip_r', 'knee_l', 'knee_r', 'shoulder_l', 'elbow_r']
def litter(mb, spots, seed, tint=(1, 1, 1)):
    """bones and skulls thrown about: (x, y, z) world"""
    rng = np.random.default_rng(seed)
    for p in spots: loose(mb, skel(), LONG[rng.integers(len(LONG))] if rng.random() < .8 else 'wrist_l', p, rng.uniform(0, 360), rng=rng, tint=V(tint) * rng.uniform(.75, 1.05))
def banner(mb, fr, t, z, n, w, h, seed, half=0, blow=.05):
    """torn cloth on an iron rod. half 0 = with the emblem"""
    rng = np.random.default_rng(seed); nu, nv = 13, 20; u = np.linspace(0, 1, nu)[:, None]; v = np.linspace(0, 1, nv)[None]; ph = rng.uniform(0, 6.28, 3); d = v ** .8; fold = (np.sin(u * 6.28 * 2.6 + ph[0] + v * .8) * .6 + np.sin(u * 6.28 * 1.3 + ph[1] - v * 1.1) * .5) * .030 * (.35 + d) + blow * np.sin(v * 2.4 + ph[2]) * d * .6; sag = .012 * np.abs(np.sin(u * np.pi * 4)) * (1 - v)
    G = fr(t + (u - .5) * w * (1 - .05 * d) + .012 * np.sin(v * 5 + ph[1]), z - v * h - sag, n + fold); UV = np.stack(np.broadcast_arrays((half + .012 + .976 * u) * .5, 1 - v * .985 - .004), -1); mb.grid('env_cloth', G, UV, dens=40, flip=True, cav=np.broadcast_to(.25 * v, (nu, nv)).copy())
    x = np.linspace(-w / 2 - .11, w / 2 + .11, 6); tube(mb, IR, fr(t + x, 0 * x + z + .012, 0 * x + n - .004), .014, 6, dens=40, uv=.8)
    for sg in (-1, 1): lathe(mb, IR, fr(t + sg * (w / 2 + .11), z + .012, n - .004).reshape(3), [(.014, 0), (.030, .012), (.034, .028), (.022, .046), (.007, .075), (0, .08)], 7, axis=sg * fr.T, dens=40, uv=.8); tube(mb, IR, fr(np.full(4, t + sg * w * .36), z + V([.012, .06, .12, .14]), n + V([-.004, -.01, -.05, -.16])), .011, 5, dens=36, uv=.8)

# ------------------------------------------------------------------ the bays
def p_cell_bed(mb, fr):
    rng = np.random.default_rng(3000); n0, n1, tb = -1.25, -3.15, -2.88
    for k in range(4):      # planks: the chain of the front corner has snapped, the bed hangs askew
        t = tb + .10 + k * .185; dz = .055 * k; beam(mb, fr(t, .50 - dz * 2.4 + rng.normal(0, .006), n0 + rng.uniform(-.05, .05)).reshape(3), fr(t, .50 - dz * .25, n1).reshape(3), .175, .036, 3001 + k, tint=rng.uniform(.8, 1.1))
    for n, a, b in ((n1 + .12, .465, .43), (n0 - .12, .44, .07)): beam(mb, fr(tb - .02, a, n).reshape(3), fr(tb + .80, b, n).reshape(3), .06, .07, 3010 + int(-n * 10))
    p = ring(mb, Frame(fr(-2.93, 0, 0).reshape(3), fr.T), (fr(0, 0, n1 + .12) - fr.O).reshape(3) @ np.cross((0, 0, 1.0), fr.T), 1.38, 0); chain(mb, np.stack([p, fr(tb + .77, .47, n1 + .12).reshape(3)]), .085, .0075, seed=3012, sides=3, seg=8)
    p = ring(mb, Frame(fr(-2.93, 0, 0).reshape(3), fr.T), (fr(0, 0, n0 - .12) - fr.O).reshape(3) @ np.cross((0, 0, 1.0), fr.T), 1.38, 0); chain(mb, hang(p, .52, (.05, .02)), .085, .0075, seed=3013, sides=3, seg=8)
    chain(mb, fr(V([-2.05, -1.95, -1.80, -1.72, -1.60]), V([.13, .035, .02, .02, .02]), V([-1.30, -1.25, -1.32, -1.20, -1.22])), .085, .0075, seed=3014, sides=3, seg=8)
    straw(mb, fr, .55, -2.95, .02, .95, .62, .12, 3015, 90); straw(mb, fr, -2.35, -2.2, .38, .32, .75, .06, 3016, 40, yaw=0); straw(mb, fr, 1.9, -1.6, .01, .6, .45, .05, 3017, 60)
    skeleton(mb, 'slumped', fr, .30, .06, -3.36, yaw=8, seed=3018, over=dict(wrist_l=(30, 20, 0)), low=True)
    f = fr.moved(n=-3.68); p = ring(mb, f, 1.02, 1.62, 0); chain(mb, np.concatenate([hang(p, .95, (0, 0), 6), fr(V([.98, .90, .80]), V([.40, .30, .27]), V([-3.50, -3.35, -3.22]))]), .085, .0075, seed=3019, sides=3, seg=8); cuff(mb, fr(.76, .27, -3.18).reshape(3), basis(fr, 20, 80), open_=1.0)
    place(mb, bucket(), fr, 2.05, .02, -1.15, yaw=35)
def p_collapse(mb, fr):
    skeleton(mb, 'prone', fr, -.74, .30, -.02, yaw=9, tilt=14, seed=3101, skip=('pelvis', 'hip_l', 'hip_r', 'knee_l', 'knee_r', 'ankle_l', 'ankle_r', 'shoulder_r', 'elbow_r', 'wrist_r'), over=dict(neck=(-34, 8, 6), skull=(-64, 12, 16), shoulder_l=(-150, -34, 0), elbow_l=(-30, 0, 0)), tint=(.80, .76, .70))
    heap(mb, [fr(-.72 + x, .20 + z, y).reshape(3) for x, y, z in ((-.16, -.22, .10), (.24, -.12, .02), (.05, -.34, .16), (-.36, .02, -.06), (.36, .20, -.12))], [.40, .34, .46, .22, .20], 3102, ST, tint=L.STONE); rng = np.random.default_rng(3103); litter(mb, [fr(-.1, -.02, 1.18).reshape(3)], 3104, (.8, .76, .7)); void = rng
def p_cell_skeleton(mb, fr):
    straw(mb, fr, 1.1, -2.7, .02, 1.05, .70, .13, 3201, 90, yaw=12); straw(mb, fr, -1.0, -1.5, .01, .8, .5, .05, 3202, 60)
    skeleton(mb, 'prone', fr, -.93, .05, -1.36, yaw=4, seed=3203, over=dict(shoulder_l=(-172, -6, 0), elbow_l=(-4, 0, 0), wrist_l=(8, 0, 0), skull=(-58, 10, 16)), tint=(.95, .92, .86))
    place(mb, bucket(), fr, 1.75, .17, -1.0, yaw=60, pitch=88); place(mb, stool(), fr, 2.2, .02, -2.6, yaw=20, scale=2.2)
    f = fr.moved(n=-3.57); q = ring(mb, f, -1.4, 1.75, 0); drop(mb, q, .62, 3204); q = ring(mb, f, -.75, 1.75, 0); drop(mb, q, .85, 3205)
def p_stair(mb, fr):
    skull().put(mb, fr(-.42, .10, -.95).reshape(3), yaw=yaw_of(fr) + 25, pitch=-12, roll=16, jaw=False, tint=(.85, .8, .74)); litter(mb, [fr(.3, .10, -.75).reshape(3)], 3301, (.8, .76, .7))
def p_guard(mb, fr):
    place(mb, barrel(), fr, -.95, .01, -1.55, yaw=20); place(mb, barrel(), fr, .15, .01, -1.95, yaw=110, tint=(.9, .92, .95)); place(mb, crate(), fr, .95, .02, -1.35, yaw=-24, scale=1.35); place(mb, crate(), fr, .98, .47, -1.40, yaw=12, scale=1.1); candles(mb, [fr(.80, .835, -1.30).reshape(3), fr(1.10, .835, -1.50).reshape(3)], 3401, .04, .10, .5)
    skull().put(mb, fr(0, 3.05, -.12).reshape(3), yaw=yaw_of(fr) + 6, pitch=-6, tint=(1, .97, .9)); candles(mb, [fr(-.20, 3.03, -.06).reshape(3), fr(.21, 3.03, -.10).reshape(3), fr(.14, 3.03, -.02).reshape(3)], 3402, .03, .07, 0)
def yaw_of(fr): return float(np.degrees(np.arctan2(fr.N[1], fr.N[0])) + 90)      # model looks along -Y
def p_entrance(mb, fr):
    rng = np.random.default_rng(3500)
    for sg in (-1, 1):      # chains of the portcullis run down beside the arch to a wall ring
        chain(mb, fr(np.full(3, sg * 1.60), V([7.6, 5.4, 4.5]), V([.12, .16, -.18])), .13, .012, seed=3501 + sg, sides=3, seg=8)
    f = fr.moved(n=.0)
    for k, (t, n, s) in enumerate(((1.75, -1.6, .34), (-1.85, -3.4, .42), (1.95, -4.3, .26), (-1.7, -6.0, .30), (1.7, -6.3, .5))): heap(mb, [fr(t + rng.normal(0, .15), .0, n + rng.normal(0, .2)).reshape(3) for _ in range(5)], s * V([1, .5, .4, .28, .22]), 3510 + k, ST, tint=L.STONE)
    litter(mb, [fr(-1.55, .01, -2.1).reshape(3), fr(1.5, .01, -5.2).reshape(3)], 3520); skull().put(mb, fr(-1.75, .0, -1.75).reshape(3), yaw=yaw_of(fr) - 30, roll=20, jaw=False, tint=(.85, .8, .74))
    # the last one who tried: sits against the pier next to the gate, shield and sword beside him
    pf = L.pier_frame(7); skeleton(mb, 'dying', pf, .10, .02, .98, yaw=-10, seed=3530, tint=(.96, .93, .87)); place(mb, shield(), pf, -.66, .69, .33, yaw=-45, pitch=-20, roll=5, scale=.98, dens=60); place(mb, estoc(), pf, .46, .080, .98, yaw=68, pitch=93.2)
def p_drain(mb, fr):
    skull().put(mb, fr(-.62, .03, -.12).reshape(3), yaw=yaw_of(fr) + 32, pitch=-4, roll=-8, jaw=True, tint=(.70, .72, .60)); litter(mb, [fr(.55, .03, .22).reshape(3), fr(-.25, .03, .38).reshape(3), fr(.86, .03, -.05).reshape(3)], 3601, (.72, .72, .60))
def p_store(mb, fr):
    place(mb, barrel(), fr, -1.12, .01, -1.15, yaw=70); place(mb, barrel(), fr, -.95, .01, -2.05, yaw=200, tint=(.92, .9, .9)); place(mb, barrel(), fr, -.12, .01, -2.20, yaw=10, tint=(1.05, 1.0, .95)); place(mb, barrel(), fr, .62, .37, -1.35, yaw=38, pitch=90, tint=(.9, .88, .86))
    p = V(L.CANDLE[-1][0]); lantern(mb, p, L.CANDLE[-1][1], 3705); chain(mb, np.stack([p + (0, 0, .30), fr(.12, 3.47, -1.45).reshape(3)]), .085, .0075, seed=3706, sides=3, seg=8)      # somebody left a light here
    place(mb, staves(1), fr, .55, .0, -.62, yaw=18); place(mb, staves(3), fr, -.35, .06, -.72, yaw=80); place(mb, staves(8), fr, 1.05, .02, -.35, yaw=40); place(mb, crate(), fr, 1.20, .02, -2.10, yaw=8, scale=1.35); place(mb, chest(), fr, 1.18, .46, -2.12, yaw=8, scale=.72)
    for k, (t, n, y) in enumerate(((.15, .18, 24), (-.62, .10, -50), (.92, .30, 100))): beam(mb, fr(t, .055, n).reshape(3) - .32 * V([np.cos(y), np.sin(y), 0]), fr(t, .052, n).reshape(3) + .32 * V([np.cos(y), np.sin(y), 0]), .075, .018, 3710 + k)
def p_shackles(mb, fr):
    f = fr.moved(n=-.255); sk = POSES['hanging']
    for k, t in enumerate((-2.28, -1.68)): q = ring(mb, f, t, 2.45, 0); drop(mb, q, (.78, .52)[k], 3801 + k)
    X = skeleton(mb, 'hanging', fr, .0, .36, -.02, yaw=3, seed=3803, tint=(.94, .91, .85)); sc = 1.03; W = {s: X['wrist_' + s][1] + X['wrist_' + s][0] @ V([0, 0, .015]) for s in 'lr'}
    for s, t in (('l', .42), ('r', -.42)): q = ring(mb, f, t, 2.98, 0); w = W[s]; chain(mb, np.stack([q, q * .5 + w * .5 + (0, 0, -.01), w + (0, 0, .03)]), .085, .0075, seed=3805, sides=3, seg=8); cuff(mb, w, X['elbow_' + s][0], r=.036)
    q = ring(mb, f, 1.70, 2.45, 0); drop(mb, q, .95, 3807, end='cuff'); q = ring(mb, f, 2.30, 2.45, 0); drop(mb, q, .22, 3808, end=None)
    chain(mb, fr(V([2.38, 2.30, 2.18, 2.10, 1.98]), np.full(5, .425), V([.05, .16, .12, .22, .20])), .085, .0075, seed=3809, sides=3, seg=8); c = fr(1.92, .43, .20).reshape(3); cuff(mb, c, basis(fr, 60, 86)); loose(mb, skel(), 'elbow_l', fr(1.90, .42, .20).reshape(3), yaw_of(fr) + 70)
    skull().put(mb, fr(-2.45, .42, .14).reshape(3), yaw=yaw_of(fr) + 24, pitch=-4, roll=5, tint=(1, .96, .9)); skull().put(mb, fr(-1.42, .42, .20).reshape(3), yaw=yaw_of(fr) - 50, pitch=-60, roll=14, jaw=False, tint=(.85, .8, .72), crack=((.02, -.02, .085), .042, 5)); litter(mb, [fr(-1.95, .42, .18).reshape(3), fr(-.62, .02, .72).reshape(3), fr(.95, .02, .84).reshape(3)], 3810)
def p_bifora(mb, fr):
    straw(mb, fr, 1.5, -2.6, .02, 1.05, .75, .13, 3901, 90, yaw=-14); straw(mb, fr, -1.5, -2.2, .02, .9, .7, .08, 3902, 70)
    skeleton(mb, 'supine', fr, 1.05, .06, -1.75, yaw=118, seed=3903, tint=(.92, .88, .82), low=True); place(mb, bucket(), fr, -2.3, .02, -1.2, yaw=140); f = fr.moved(n=-3.78)
    for k, t in enumerate((-1.7, -1.0)): q = ring(mb, f, t, 1.8, 0); drop(mb, q, (.95, .6)[k], 3904 + k)
    skull().put(mb, fr(-1.05, .06, -1.10).reshape(3), yaw=yaw_of(fr) + 15, roll=-14, jaw=False, tint=(.9, .86, .78)); litter(mb, [fr(-1.45, .05, -1.35).reshape(3), fr(-.8, .05, -1.5).reshape(3)], 3906)
def quatrefoil(cx, cy, r, n=7):
    P = []
    for k in range(4): a0 = np.pi / 2 * k - np.pi / 4 + np.pi / 4; c = V([np.cos(a0), np.sin(a0)]) * r * .52; a = a0 + np.linspace(-1.95, 1.95, n) * .62; P += [c + r * .50 * V([np.cos(x), np.sin(x)]) for x in a]
    P = V(P + P[:1]); return P + (cx, cy)
def p_tomb(mb, fr):
    f = fr.moved(n=-1.10, z=.02); rng = np.random.default_rng(4000); W, H, D = 1.06, .74, .41; ax = (f.T, f.Z, f.N); kw = dict(rng=rng, uv=2.2, dens=56, tint=L.STONE)
    slab(mb, TR, f(0, .08, 0).reshape(3), ax, (W + .10, .08, D + .09), bevel=.024, seg=(6, 1, 2), wob=.006, **kw)
    for o, h in (((0, .45, D - .06), (W, .29, .06)), ((0, .45, -D + .06), (W, .29, .06)), ((-W + .07, .45, 0), (.07, .29, D - .1)), ((W - .07, .45, 0), (.07, .29, D - .1))): slab(mb, TR, f(*o).reshape(3), ax, h, bevel=.010, seg=(5, 2, 1), wob=.004, **kw)
    slab(mb, 'env_dirt', f(0, .20, 0).reshape(3), ax, (W - .1, .04, D - .1), uv=1.6, dens=20, tint=.4)
    for k in range(4):
        x = (k - 1.5) * .50; Q = quatrefoil(x, .45, .205); sweep(mb, TR, f(Q[:, 0], Q[:, 1], D - .002), f.N, V([[-.030, -.012], [-.022, .018], [0, .026], [.022, .018], [.030, -.012]]), stone=9, seed=4001 + k, dens=60, tint=L.STONE, wear=.0, joint=.001, mids=38)
        slab(mb, TR, f(x, .45, D + .004).reshape(3), ax, (.055, .068, .010), bevel=.008, **{**kw, 'dens': 40})
        if k < 3: slab(mb, TR, f(x + .25, .45, D + .006).reshape(3), ax, (.020, .27, .014), bevel=.007, **{**kw, 'dens': 40})
    ft = Frame(f(0, .74, 0).reshape(3), (0, 0, 1), -f.N); ch = mb.chart(2.5, 1.2, 64); Q = V([[-W - .09, -D - .08], [.26, -D - .08], [.10, -.05], [.16, .12], [-.06, D + .08], [-W - .09, D + .08]]); stone(mb, TR, ft, Q if ft.T @ f.T > 0 else (Q * (1, 1)), rng, ch, (-1.3, -.6), gap=.002, depth=.12, bevel=.022, chips=4, seg=.14, out=.12, tilt=.004, tint=L.STONE * 1.03, uv=2.2, var=.03)
    # a sword carved on the lid
    z = .874; tube(mb, TR, f(np.linspace(-.95, -.12, 5), np.full(5, z), 0 * np.ones(5)), .040, 4, flat=(1, .5), ref=(0, 0, 1.0), dens=50, uv=2.2, tint=L.STONE); tube(mb, TR, f(np.full(4, -.84), np.full(4, z), np.linspace(-.17, .17, 4)), .026, 4, flat=(1, .6), ref=(0, 0, 1.0), dens=50, uv=2.2, tint=L.STONE); lathe(mb, TR, f(-1.03, z - .01, 0).reshape(3), [(.052, 0), (.048, .014), (.0, .026)], 9, dens=40, uv=2.2, tint=L.STONE)
    R = basis(f, 12) @ rx(-52); slab(mb, TR, f(.66, .40, D + .34).reshape(3), R.T[[0, 2, 1]] * V([[1], [1], [-1]]), (.47, .058, .45), bevel=.020, seg=(3, 1, 3), wob=.008, **kw)      # the broken half leans against the chest
    heap(mb, [f(x, -.02, n).reshape(3) for x, n in ((.15, D + .30), (.02, D + .42), (1.05, D + .55), (.3, D + .62), (-.1, D + .22))], [.16, .10, .13, .08, .07], 4005, TR, tint=L.STONE)
    skull().put(mb, f(.62, .24, -.02).reshape(3), yaw=yaw_of(fr) + 14, pitch=-24, tint=(.95, .9, .82)); loose(mb, skel(), 'elbow_l', f(.36, .735, D - .05).reshape(3), yaw_of(fr) + 76)
    c = cluster(rng, f(-.78, .862, .14).reshape(3), .10, .07, 7) + cluster(rng, f(-1.02, -.02, D + .30).reshape(3), .14, .10, 9) + cluster(rng, f(.0, -.02, D + .20).reshape(3), .0, .0, 0); candles(mb, c, 4006, .05, .22, .7)
def p_lancet_w(mb, fr):
    f = fr; place(mb, lion(), f, 0, 1.02, .055, scale=1.18, mat='env_statue', tint=L.STONE * 1.0, dens=60)      # spout and basin
    lathe(mb, TR, f(0, 0, .10).reshape(3), [(.30, 0), (.30, .07), (.24, .10), (.15, .16), (.13, .34), (.17, .42), (.20, .45), (.34, .53), (.46, .64), (.50, .72), (.50, .78), (.44, .785), (.40, .70), (.28, .62), (0, .60)], 20, dens=54, uv=2.2, tint=L.STONE, noise=.006, seed=4100, cav=[.8, .2, .6, .5, .2, .3, .6, .3, .1, 0, 0, .1, .4, .7, .9]); q = np.linspace(0, 2 * np.pi, 17)[:-1]; P = np.concatenate([[f(0, .735, .10).reshape(3)], f(.43 * np.cos(q), np.full(16, .735), .10 + .43 * np.sin(q))]); mb.add('env_pool', P, [[0, 1 + (k + 1) % 16, 1 + k] for k in range(16)], P[:, :2] / 2, np.tile([0, 0, 1.0], (17, 1)), P[:, :2] - P[:, :2].min(0), mb.chart(.9, .9, 30), bake=True)
    heap(mb, [f(x, .0, n).reshape(3) for x, n in ((1.35, .35), (1.52, .22), (1.2, .5), (-1.6, .3))], [.24, .16, .10, .20], 4101, ST, tint=L.STONE)
def p_lancet_e(mb, fr):
    pr = V([[-.075, -.09], [-.075, -.02], [-.03, .055], [-.012, .08], [.012, .08], [.03, .055], [.075, -.02], [.075, -.09]]); rng = np.random.default_rng(4200)      # what fell out of the window
    for k, (t, n, z, y, p, r, ln) in enumerate(((.55, .55, .08, 20, 2, 0, .62), (1.25, .45, .09, -48, 5, 90, .44), (.05, .85, .08, 75, 0, 30, .36), (1.05, .95, .07, 130, 3, 150, .30))): R = basis(fr, y, 0, p) @ rx(r); fallen(mb, fr(t, z, n).reshape(3), R, ln, pr, 4201 + k)
    a = np.linspace(.2, 1.5, 9); q = .47 * np.c_[np.cos(a), np.sin(a)]; W = fr(.25 + q[:, 0], .09 + .02 * a, .25 + q[:, 1]); prc = np.concatenate([pr, pr[:1]]) * .85; sweep(mb, TR, W, (0, 0, 1.0), prc, stone=9, seed=4210, dens=40, tint=L.STONE, wear=.6, ends=True, mids=7)      # a piece of the ring
    m = 26; t = rng.normal(.7, .6, m); n = np.abs(rng.normal(.25, .35, m)) + .05; heap(mb, fr(t, 0 * t, n), np.clip(rng.lognormal(-2.2, .5, m), .04, .30), 4211, ST, tint=L.STONE)
    beam(mb, fr(-.9, .02, .5).reshape(3), fr(-.95, 1.55, .02).reshape(3), .012, .012, 4212, mat=IR)
def p_ossuary(mb, fr):
    """bones stacked to the arch: a relief with the picture that ossuary.py painted from hundreds of scans, real skulls in the rows near the candles"""
    from . import charnel as C
    rng = np.random.default_rng(4400); A = arch(2.75, 2.35, 1.30); n0, zs = -.66, .705; H = np.load(os.path.join(os.path.dirname(SRC), 'models/bonewall_height.npy')); m = len(H)
    t = np.linspace(-1.47, 1.47, 54); z = np.linspace(.66, 3.76, 57); T, Z = np.meshgrid(t, z, indexing='ij'); x, y = (T + C.W / 2) / C.W * m - .5, (Z - zs) / C.W * m - .5; i, j = np.floor(x).astype(int), np.floor(y).astype(int); a, b = x - i, y - j; g = lambda p, q: H[q % m, p % m]
    h = (g(i, j) * (1 - a) + g(i + 1, j) * a) * (1 - b) + (g(i, j + 1) * (1 - a) + g(i + 1, j + 1) * a) * b; G = fr(T, Z, n0 + h * .95 + .02 * np.sin(T * 1.7 + Z)); F = grid_faces(54, 57, flip=False); q = np.c_[T.ravel(), Z.ravel()]; hull = np.concatenate([[[-1.46, .60], [1.46, .60]], offset_outline(A, .09)[1:-1][::-1]]); F = F[inside(hull, q[F].mean(1))]; P = G.reshape(-1, 3); fn = np.cross(P[F[:, 1]] - P[F[:, 0]], P[F[:, 2]] - P[F[:, 0]]).sum(0); F = F[:, ::-1] if fn @ fr.N < 0 else F
    mb.add('env_bonewall', P, F, np.c_[(q[:, 0] + C.W / 2) / C.W, (q[:, 1] - zs) / C.W], np.tile(fr.N, (len(P), 1)), q - (-1.5, .6), mb.chart(3.0, 3.2, 52), tint=1.0, cav=np.clip(.25 - h.ravel() * 2.5, 0, .5))
    for x0, z0, yaw, pitch, roll, size, tone in C.rows()[0]:
        for k in (-1, 0, 1):
            tt = x0 - C.W / 2 + k * C.W
            if abs(tt) > 1.32 or z0 > .7 or rng.random() < (.45 if z0 < .3 else .66): continue
            skull().put(mb, fr(tt, zs + z0, n0 - .028).reshape(3), yaw=yaw_of(fr) + yaw, pitch=pitch, roll=roll, jaw=False, front_only=True, scale=size, rng=rng, tint=V([1, .94, .80]) * tone * .82, dens=54)
    for k, (t_, y_, r) in enumerate(((-.92, 20, 6), (-.62, -14, -10), (.88, -32, 12))): skull().put(mb, fr(t_, .705, -.32 + .05 * k).reshape(3), yaw=yaw_of(fr) + y_, pitch=-3, roll=r, jaw=k != 1, tint=(1, .96, .88), rng=rng)
    candles(mb, cluster(rng, fr(.28, .705, -.30).reshape(3), .30, .07, 9) + cluster(rng, fr(-1.0, .0, .28).reshape(3), .12, .08, 5), 4401, .05, .20, .75); litter(mb, [fr(.75, .0, .32).reshape(3), fr(1.1, .0, .5).reshape(3), fr(-.45, .0, .42).reshape(3)], 4402)
def p_altar(mb, fr):
    rng = np.random.default_rng(4500); place(mb, statue(), fr, .02, 1.35, -4.44, scale=1.62, mat='env_statue', tint=L.STONE * 1.38, dens=60)
    for sg in (-1, 1): place(mb, holder(), fr, sg * 1.88, .515, -2.35, yaw=rng.uniform(0, 90), scale=1.62)
    top = 1.515; S = cluster(rng, fr(-.86, top, -2.62).reshape(3), .22, .10, 9) + cluster(rng, fr(.88, top, -2.58).reshape(3), .20, .11, 8) + cluster(rng, fr(-.02, top, -2.70).reshape(3), .13, .03, 3) + cluster(rng, fr(.17, top, -2.84).reshape(3), .03, .03, 1); candles(mb, S, 4501, .06, .30, .85)
    S = cluster(rng, fr(-2.12, .515, -.05).reshape(3), .15, .10, 7) + cluster(rng, fr(2.15, .515, -.02).reshape(3), .14, .10, 6) + cluster(rng, fr(-2.2, .34, .52).reshape(3), .12, .05, 4) + cluster(rng, fr(2.05, .165, .92).reshape(3), .18, .05, 5) + cluster(rng, fr(-1.75, .165, .95).reshape(3), .15, .05, 4); candles(mb, S, 4502, .05, .20, .75)
    S = [fr(x, 1.375, -4.46 + .05 * abs(x)).reshape(3) for x in (-.94, -.84, .82, .93)] + [fr(x, 1.635, -4.47).reshape(3) for x in (-2.12, -1.98, -1.82, 1.86, 2.0)]; candles(mb, S, 4503, .06, .18, .8)
    skull().put(mb, fr(.28, top, -2.36).reshape(3), yaw=yaw_of(fr) - 8, pitch=-3, tint=(1, .96, .88)); skull().put(mb, fr(-.42, top, -2.34).reshape(3), yaw=yaw_of(fr) + 22, roll=8, jaw=False, tint=(.95, .9, .8)); litter(mb, [fr(-.9, .515, -1.75).reshape(3), fr(.6, .515, -1.85).reshape(3), fr(1.2, .515, -1.6).reshape(3)], 4504)
    for i, h in ((13, 0), (14, 0)): pf = L.pier_frame(i); banner(mb, pf, 0, 4.12, .64, .98, 3.1, 4510 + i, h)
    f = fr.moved(n=-4.42)
    for sg in (-1, 1): banner(mb, Frame(fr(sg * 2.66, 0, -2.6).reshape(3), -sg * fr.T), 0, 4.0, .05, .9, 2.7, 4520 + sg, 1)
def ceiling(x, y=3.5):
    """height of the transverse arches"""
    q = quarter(12.0, L.Z_TRANS - L.ZS, 60); return float(L.ZS + np.interp(12 - abs(x), q[:, 0], q[:, 1]))
def p_hang(mb):
    mb.region = 'vault'; rng = np.random.default_rng(4600); big = dict(link=.17, thick=.0155, sides=3, seg=6)
    for k, (x, y, zb, e) in enumerate(((-4.9, 3.5, 7.75, 'hook'), (6.3, 3.5, 7.55, 'hook'), (4.0, -3.5, 8.05, 'cuff'), (-7.1, -3.5, 7.5, 'hook'), (7.6, -3.5, 7.55, None))): drop(mb, (x, y, ceiling(x) - .62), ceiling(x) - .62 - zb, 4601 + k, sway=rng.normal(0, .04, 2), end=e, **big)
    for a, b, sag in (((-4.9, -3.5, ceiling(4.9) - .6), (-7.1, -3.5, ceiling(7.1) - .6), .75), ((6.3, 3.5, ceiling(6.3) - .6), (8.9, 3.5, ceiling(8.9) - .6), .55)): chain(mb, catenary(a, b, sag), seed=4610, **big)
    for sg, C in ((-1, L.C_S), (1, L.C_N)):      # iron wheel for candles under the boss of the choir
        if sg > 0: chain(mb, hang((C[0], C[1], C[2] - .45), 2.6, (.06, .03)), seed=4615, **big); continue
        zc = 8.35; c = V([0, C[1], zc]); tl = euler(3.5, -5, 0); R = 1.18; a = np.linspace(0, 2 * np.pi, 33); P = lambda q: c + q @ tl.T; tube(mb, IR, P(np.c_[R * np.cos(a), R * np.sin(a), 0 * a]), .050, 4, flat=(.22, 1.2), caps=False, ref=(0, 0, 1.0), dens=26, uv=.8); hub = c + (0, 0, 1.35)
        tube(mb, IR, P(np.c_[.46 * np.cos(a[::2]), .46 * np.sin(a[::2]), 0 * a[::2]]), .030, 4, flat=(.3, 1.2), caps=False, ref=(0, 0, 1.0), dens=26, uv=.8)
        for k in range(8): t = k * np.pi / 4; d = V([np.cos(t), np.sin(t), 0]); tube(mb, IR, P(np.stack([d * .46, d * R])), .016, 4, dens=20, uv=.8)
        for k in range(4): t = k * np.pi / 2 + .39; tube(mb, IR, np.stack([P(V([[R * np.cos(t), R * np.sin(t), .03]]))[0], hub]), .009, 4, dens=16, uv=.8)
        for k in range(16):
            t = k * np.pi / 8 + .1; o = P(V([[R * np.cos(t), R * np.sin(t), .05]]))[0]; lathe(mb, IR, o, [(.012, 0), (.045, .018), (.050, .026), (.0, .02)], 5, dens=24, uv=.8)
            if rng.random() < .75: candle(mb, o + (0, 0, .02), rng.uniform(.05, .20), .020, 4620 + k, lit=False)
        chain(mb, np.stack([(C[0], C[1], C[2] - .45), hub]), seed=4640, **big)
def cage(mb, x, y, z0, ztop, seed, full):
    """gibbet: iron straps in the outline of a man"""
    c = V([x, y, 0.0]); rng = np.random.default_rng(seed); prof = V([(0, .20), (.05, .29), (.45, .35), (.95, .33), (1.35, .37), (1.62, .30), (1.80, .20), (2.02, .05)]); zz = z0 + prof[:, 0]; n = 8; tl = euler(rng.normal(0, 2.5), rng.normal(0, 2.5), rng.uniform(0, 90)); piv = V([x, y, z0 + 2.1]); T = lambda p: piv + (p - piv) @ tl.T
    for k in range(n):
        if not full and k in (2, 3): continue
        t = k * 2 * np.pi / n; zs = np.linspace(prof[0, 0], prof[-1, 0], 12); r = np.interp(zs, prof[:, 0], prof[:, 1]); q = c + np.c_[r * np.cos(t), r * np.sin(t), z0 + zs]; tube(mb, IR, T(q), .022, 4, flat=(.24, 1.0), ref=(np.cos(t), np.sin(t), 0), dens=30, uv=.8, seed=seed + k)
    for i in (1, 2, 3, 4, 6): a = np.linspace(0, 2 * np.pi, 21) if full or i in (1, 4, 6) else np.linspace(2.6, 7.0, 15); tube(mb, IR, T(c + np.c_[(prof[i, 1] + .006) * np.cos(a), (prof[i, 1] + .006) * np.sin(a), np.full(len(a), zz[i])]), .022, 4, flat=(.22, 1.1), caps=False, ref=(0, 0, 1.0), dens=30, uv=.8)
    for k in range(4): t = k * np.pi / 4; tube(mb, IR, T(c + np.stack([V([np.cos(t), np.sin(t), 0]) * .29, V([np.cos(t), np.sin(t), 0]) * -.29]) + (0, 0, z0 + .05)), .016, 4, dens=24, uv=.8)
    top = c + (0, 0, z0 + 2.02); a = np.linspace(-np.pi / 2, 1.5 * np.pi, 11); tube(mb, IR, top + np.c_[.055 * np.cos(a), 0 * a, .055 + .055 * np.sin(a)], .013, 5, caps=False, dens=30, uv=.8); chain(mb, np.stack([top + (0, 0, .10), V([x, y, ztop])]), .15, .014, seed=seed, sides=3, seg=8)
    if full: f = Frame(c, unit(V([-x, -y, 0]))); skeleton(mb, 'gibbet', f, 0, z0 + .04, -.02, yaw=14, seed=seed, tint=(.86, .82, .74), scale=1.0, low=True)
def p_cages(mb):
    mb.region = 'ws'; cage(mb, -9.95, -11.35, 5.0, 8.5, 4700, True); mb.region = 'en'; cage(mb, 9.95, 11.30, 5.25, 8.5, 4720, False)
def p_scatter(mb):
    """along the feet of the walls, outside the ground where the fight happens"""
    rng = np.random.default_rng(4800)
    for i in range(L.NB):
        if L.BAY[i] in ('altar', 'entrance', 'collapse'): continue
        fr = L.bay_frame(i); ln = L.bay_len(i); mb.region = region_of((L.P[i] + L.P[(i + 1) % L.NB]) / 2)
        for sg in (-1, 1):
            if rng.random() < .22: continue
            c = sg * (ln / 2 - rng.uniform(.95, 1.35)); m = rng.integers(5, 13); s = np.clip(rng.lognormal(-2.35, .55, m), .035, .30); t = c + rng.normal(0, .26, m); n = .12 + np.abs(rng.normal(0, .26, m)); heap(mb, fr(t, 0 * t - .1 * s, n), s, 4801 + i * 2 + (sg > 0), ST, tint=L.STONE * rng.uniform(.85, 1.05))
        if rng.random() < .55: litter(mb, [fr(rng.uniform(-ln / 2 + 1, ln / 2 - 1), .0, rng.uniform(.35, .9)).reshape(3) for _ in range(rng.integers(1, 3))], 4850 + i, (.88, .84, .77))
    mb.region = 'en'; p = V([10.95, 4.7, 0]); skull().put(mb, p, yaw=-60, roll=12, jaw=False, tint=(.92, .88, .8)); mb.region = 'wn'; skull().put(mb, V([-11.0, 2.0, 0]), yaw=70, pitch=-8, roll=-16, jaw=True, tint=(.95, .9, .82), crack=((-.03, .02, .06), .038, 7)); mb.region = 's'; skull().put(mb, V([4.9, -13.2, 0]), yaw=-160 + 180, roll=8, jaw=False, tint=(.92, .88, .8))
def p_fires(mb):
    for k, (i, h, *_) in enumerate(L.WALL_TORCH): mb.region = region_of(L.P[i]); sconce(mb, i, h, 2100 + k)
    mb.region = 's'
    for k, (p, c, cd, rg, kind, g) in enumerate(L.torch_list()):
        if kind == 'brazier': brazier(mb, p, 2200 + k)
    for k, (p, h, *_) in enumerate(L.CANDLE):      # the wicks that carry a light: vfx draws their flames
        mb.region = region_of(V(p)); candle(mb, V(p) - (0, 0, h), h, .036, 2300 + k, lit=False)

BAYS = ['cell_bed', 'collapse', 'cell_skeleton', 'stair', 'guard', 'entrance', 'drain', 'store', 'shackles', 'bifora', 'tomb', 'lancet_w', 'lancet_e', 'ossuary', 'altar']
ALONE = ['hang', 'cages', 'scatter', 'fires']
def one(n):
    mb = MB('props_' + n, 11)
    if n in ALONE: globals()['p_' + n](mb)
    else: i = L.IDX[n]; mb.region = region_of((L.P[i] + L.P[(i + 1) % L.NB]) / 2); globals()['p_' + n](mb, L.bay_frame(i))
    return mb
def parts(sub=None): return [('props_' + n, lambda n=n: one(n)) for n in (sub or BAYS + ALONE)]
