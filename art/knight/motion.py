"""MOTION: poses the parts with every frame of every clip and lists what comes through the cloth, mail or plate that covers it in the rest pose.
  node art/knight/motion.mjs $KNIGHT_WORK/poses.json
  blender -b --factory-startup --disable-autoexec -P art/knight/motion.py -- $KNIGHT_WORK/poses.json [outer=Cowl,Tasset,...] [inner=Nape,Back,...] [clip=hit_heavy,...] [step=2] [mm=1]
  ... cut=Haute,Pauldron:Skull,Visor;Couter:Breast   lists plates of the first group that cut into plates of the second one (and did not already in the rest pose), with the size of the cut
  ... gap=PauldronB.L:Cowl;Pauldron.L:Cowl at=idle@.5,block@1   signed distance in mm between two parts in single poses (also 'rest+calf_l:x:90', see posing.py)
Uses the clip poses plus the helper bones of the contract, without the runtime's small corrections (feet, breathing, lean). Cape and tabard are simulated in the game and not part of this."""
import bpy, sys, os, json, math, numpy as np
sys.dont_write_bytecode = True; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from mathutils.bvhtree import BVHTree
from forge import *
from posing import Clips
import posing
a = sys.argv[sys.argv.index('--') + 1:]; opt = dict(x.split('=', 1) for x in a[1:]); K = Clips(a[0]); J = dict(clips=K.clips); ix, names, pose = K.ix, K.names, K.pose; STEP, MM = int(opt.get('step', 2)), float(opt.get('mm', 1)) / 1000
B = Body('knight')
for m in ('helm', 'torso', 'arms', 'hands', 'legs', 'under', 'cloth', 'gear'): section(m, B)
class Lite:
    """a part thinned out to a grid of at most n x n points"""
    def __init__(s, p, n):
        r0, r1, c0, c1 = p.main; pick = lambda a, b: np.unique(np.round(np.linspace(a, b - 1, min(n, b - a))).astype(int)); r, c = pick(r0, r1), pick(c0, c1); g = np.ix_(r, c); s.name = p.name; X = np.asarray(p.P, float)[g]; s.shape = X.shape[:2]; N = np.asarray(p.N, float)[g]; s.X = X.reshape(-1, 3); G = lambda a: np.stack([a[..., 0], a[..., 2], -a[..., 1]], -1).reshape(-1, 3)
        s.H = np.c_[G(X), np.ones(len(s.X))]; s.N = G(N); s.W = {p.bone: np.ones(len(s.X))} if isinstance(p.bone, str) else {k: np.asarray(v, float)[g].ravel() for k, v in p.bone.items()}
        step = max(np.linalg.norm(np.diff(X, axis=0), axis=-1).max(), np.linalg.norm(np.diff(X, axis=1), axis=-1).max()); s.side = step * .75                                              # a point counts as over a grid point within this distance along the surface
        e = np.zeros(X.shape[:2], bool); e[0] = e[-1] = True; shut = np.linalg.norm(X[:, 0] - X[:, -1], axis=1).max() < .004
        if not shut: e[:, 0] = e[:, -1] = True
        s.edge = e.ravel()
    def at(s, M):
        """posed points and normals, frames x points x 3"""
        o = sum(w[None, :, None] * np.einsum('fij,pj->fpi', M[:, ix[b], :3], s.H) for b, w in s.W.items()); n = sum(w[None, :, None] * np.einsum('fij,pj->fpi', M[:, ix[b], :3, :3], s.N) for b, w in s.W.items()); return o, n
def height(V, N, edge, side, Q):
    """how far each point Q lies outside the sheet V, N (negative: under it). nan if it is not over or under it, or only slipped out round its border"""
    d = np.sum(V * V, 1)[None] + np.sum(Q * Q, 1)[:, None] - 2 * Q @ V.T; j = d.argmin(1); q = Q - V[j]; h = np.sum(q * N[j], 1); return np.where((np.abs(h) < .045) & (d.min(1) - h * h < side * side) & ~edge[j], h, np.nan)
def cuts(spec):
    """plates that cut into each other"""
    hit = lambda n, L: any(n.startswith(x) for x in L); clips = {k: v for k, v in J['clips'].items() if hit(k, opt.get('clip', '').split(','))}; Ms = {k: pose(v[::STEP]) for k, v in clips.items()}; one = np.tile(np.eye(4), (1, len(names), 1, 1)); memo = {}
    def lite(p):
        if id(p) not in memo:
            q = Lite(p, 26); r, c = q.shape; i = np.arange(r * c).reshape(r, c); q.F = np.stack([i[:-1, :-1], i[1:, :-1], i[1:, 1:], i[:-1, 1:]], -1).reshape(-1, 4); q.f = q.F.tolist(); q.V = {k: q.at(m)[0] for k, m in Ms.items()}; q.V['rest'] = q.at(one)[0]; q.box = {k: (v.min(1), v.max(1)) for k, v in q.V.items()}; memo[id(p)] = q
        return memo[id(p)]
    for pair in spec.split(';'):
        A, B_ = [[lite(p) for p in PARTS if hit(p.name, g.split(','))] for g in pair.split(':')]; res = {}
        for k in ['rest'] + list(Ms):
            for f in range(len(A[0].V[k])):
                T = {}; tree = lambda q: T.setdefault(id(q), None) or T.__setitem__(id(q), BVHTree.FromPolygons(q.V[k][f].tolist(), q.f)) or T[id(q)]
                for x in A:
                    for y in B_:
                        if x is y or np.any(x.box[k][0][f] > y.box[k][1][f]) or np.any(x.box[k][1][f] < y.box[k][0][f]): continue
                        o = tree(x).overlap(tree(y))
                        if o: P = x.V[k][f][x.F[[i for i, _ in o]]].mean(1); res.setdefault((x.name, y.name), {}).setdefault(k, []).append((float(np.linalg.norm(np.ptp(P, 0))) * 1000, f * STEP / 30, len(o), P.mean(0).round(2).tolist()))
        print('==', pair)
        for (x, y), d in sorted(res.items(), key=lambda t: -max([q[0] for k, L in t[1].items() if k != 'rest' for q in L] or [0])):
            r = max([q[0] for q in d.get('rest', [])] or [0]); L = [(k, q) for k, q in d.items() if k != 'rest' and max(q)[0] > r + 12]
            if L: print(f'   {x:14s} in {y:14s} rest {r:3.0f} mm | ' + ' | '.join('%s %.2f-%.2f s: %.0f mm at %s (%.2f s)' % (k, min(z[1] for z in q), max(z[1] for z in q), max(q)[0], max(q)[3], max(q)[1]) for k, q in sorted(L, key=lambda t: -max(t[1])[0])[:6]))
def gaps(spec):
    for w in opt.get('at', 'rest,idle@.5').split(','):
        P_, _ = posing.posed(PARTS, [], K.at(w))
        for pair in spec.split(';'):
            A, B_ = [[p for p in P_ if any(p.name.startswith(x) for x in g.split(','))] for g in pair.split(':')]
            for x in A:
                for y in B_:
                    h, Q = posing.gap(x, y); ok = ~np.isnan(h)
                    if ok.sum() > 3: h, Q = h[ok] * 1000, Q[ok]; i, j = int(h.argmin()), int(h.argmax()); print(f'{w:22s} {x.name:14s} over {y.name:12s} {ok.sum():4d} points: min {h[i]:6.1f} at {Q[i].round(3).tolist()}  median {np.median(h):6.1f}  max {h[j]:6.1f} at {Q[j].round(3).tolist()}  under {int((h < 0).sum())}')
if 'gap' in opt: gaps(opt['gap']); sys.stdout.flush(); os._exit(0)
if 'cut' in opt: cuts(opt['cut']); sys.stdout.flush(); os._exit(0)
OUT = opt.get('outer', 'Cowl').split(','); INN = opt.get('inner', '').split(','); hit = lambda n, L: any(n.startswith(x) for x in L); outer = [Lite(p, 34) for p in PARTS if hit(p.name, OUT)]; inner = [Lite(p, 22) for p in PARTS if hit(p.name, INN)]
clips = {k: v for k, v in J['clips'].items() if hit(k, opt.get('clip', '').split(','))}; M = {k: pose(v[::STEP]) for k, v in clips.items()}; print('outer', len(outer), 'inner', len(inner), 'frames', sum(len(m) for m in M.values())); one = np.tile(np.eye(4), (1, len(names), 1, 1))
PI = {id(p): {k: p.at(m)[0] for k, m in M.items()} for p in inner}
for o in outer:
    V0, N0 = (x[0] for x in o.at(one)); pairs = []
    for p in inner:
        if p.name == o.name or np.any(p.X.min(0) > o.X.max(0) + .01) or np.any(p.X.max(0) < o.X.min(0) - .01): continue
        h = height(V0, N0, o.edge, o.side, p.at(one)[0][0]); u = np.flatnonzero(h < -.0002)
        if len(u): pairs.append((p, u, float(-h[u].max()), []))
    for k, m in M.items():
        V, N = o.at(m)
        for p, u, _, L in pairs:
            Q = PI[id(p)][k][:, u]
            for f in range(len(m)):
                h = height(V[f], N[f], o.edge, o.side, Q[f]); w = np.nan_to_num(h, nan=-1.)
                if w.max() > MM: L.append((float(w.max()), k, f * STEP / 30, int((w > MM).sum()), p.X[u[int(w.argmax())]].round(3).tolist()))
    print(f'== {o.name}: covers {len(pairs)} parts at rest')
    for p, u, c, L in sorted(pairs, key=lambda x: -max([l[0] for l in x[3]] or [-1])):
        if not L: continue
        by = {}
        for l in L: by.setdefault(l[1], []).append(l)
        print(f'   {p.name:16s} rest gap {c * 1000:4.1f} mm | ' + ' | '.join('%s %.2f-%.2f s: %.1f mm, %d of %d points, at rest %s' % (k, min(x[2] for x in q), max(x[2] for x in q), max(q)[0] * 1000, max(q)[3], len(u), max(q)[4]) for k, q in sorted(by.items(), key=lambda y: -max(y[1])[0])[:6]))
