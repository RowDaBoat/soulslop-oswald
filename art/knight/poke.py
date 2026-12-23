"""POKE: where does the game mesh show a layer that the dense model covers?  (belts on lames, lames on lames: chords of a coarse mesh cut through a gap of a millimetre)
blender -b --factory-startup --disable-autoexec -P art/knight/poke.py -- [list length] [raw] [at=rest,idle@.5,block@1]      after a bake: it uses the tolerance of the last one
raw = without finish.tuck_under. at = poses (posing.py). Prints pairs "lower through upper" with the visible area in mm2, the depth in mm and one place in the rest pose."""
import sys, os, time, collections
sys.dont_write_bytecode = True; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import finish; from finish import *
import posing
from mathutils.bvhtree import BVHTree
a = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []; at = next((x[3:].split(',') for x in a if x.startswith('at=')), ['rest']); size = int(next((x for x in a if x.isdigit()), 40)); B = Body('knight')
for m in ('helm', 'torso', 'arms', 'hands', 'legs', 'under', 'cloth', 'gear'): section(m, B)
remember(True); t = float(open(os.path.join(WORK, 'tolerance.txt')).read()); P = [p for p in PARTS if p.mat not in TILED]; T0 = time.time()
TD, OD = soup(P); L = [(lambda q: (q, mesh_of(p, q[0], q[1], True)))(lean(p, t)) for p in P]; own = np.concatenate([np.full(len(m[0]), k) for k, (_, m) in enumerate(L)]); V0 = np.concatenate([m[0] for _, m in L]); V, hid = (V0, 0) if 'raw' in a else tuck_under(V0, np.concatenate([m[1] for _, m in L]), own, TD, OD); base = np.r_[0, np.cumsum([len(m[0]) for _, m in L])]
def test(M):
    rng = np.random.RandomState(1); S, Fs, X_ = [], [], []; Q = P if M is None else posing.posed(P, [], M)[0]
    for k, (p, p0, (q, m)) in enumerate(zip(Q, P, L)):
        v0 = v = V[base[k]:base[k + 1]]; rc, f = m[4], q[2][m[3]]
        if M is not None: g = np.ix_(q[0], q[1]); v = posing.move(M, p.bone if isinstance(p.bone, str) else {b: np.asarray(w, float)[g].ravel() for b, w in p.bone.items()}, v)
        X_.append(v); f = f[(f[:, 0] != f[:, 1]) & (f[:, 1] != f[:, 2]) & (f[:, 0] != f[:, 2])]; ar = np.linalg.norm(np.cross(v[f[:, 1]] - v[f[:, 0]], v[f[:, 2]] - v[f[:, 0]]), axis=1) / 2; f, ar = f[ar > 1e-8], ar[ar > 1e-8]; Fs.append(f + base[k])
        n = np.clip((ar / 9e-6).astype(int), 1, 60); i = np.repeat(np.arange(len(f)), n); w = -np.log(rng.rand(len(i), 3)); w /= w.sum(1, keepdims=True); mixv = lambda A: np.einsum('ij,ijk->ik', w, A[f[i]]); g = mixv(rc.astype(float)); gi, gj = np.minimum(g[:, 0].astype(int), p.P.shape[0] - 2), np.minimum(g[:, 1].astype(int), p.P.shape[1] - 2); u, s = (g[:, 0] - gi)[:, None], (g[:, 1] - gj)[:, None]
        bil = lambda A: (A[gi, gj] * (1 - s) + A[gi, gj + 1] * s) * (1 - u) + (A[gi + 1, gj] * (1 - s) + A[gi + 1, gj + 1] * s) * u; S.append((np.full(len(i), k), mixv(v), bil(np.asarray(p.P, float)), unit(bil(np.asarray(p.N, float))), (ar[i] / n[i]) * 1e6, mixv(v0)))
    K, X, Y, N, A, R0 = [np.concatenate(q) for q in zip(*S)]; F = np.concatenate(Fs); TL = BVHTree.FromPolygons(np.concatenate(X_).tolist(), F.tolist()); OL = own[F[:, 0]]; R = collections.defaultdict(lambda: [0, 0., None]); D = .014; td, od = (TD, OD) if M is None else soup(Q)
    for k, x, y, n, ar, r0 in zip(K, X, Y, N, A, R0):
        h = td.ray_cast((y + n * 2e-4).tolist(), n.tolist(), D)
        if h[0] is None or od[h[2]] == k: continue
        b = od[h[2]]; q = x + n * 1e-5; left = D + .004; found = False
        while left > 0:
            l = TL.ray_cast(q.tolist(), n.tolist(), left)
            if l[0] is None: break
            if OL[l[2]] != k: found = True; break
            left -= l[3] + 1e-5; q = np.array(l[0]) + n * 1e-5
        if found: continue
        l = TL.ray_cast((x - n * 1e-5).tolist(), (-n).tolist(), .02)
        if l[0] is None or OL[l[2]] != b: continue                               # beside it (outline moved), not through it
        e = R[(P[k].name, P[b].name)]; e[0] += ar
        if l[3] > e[1]: e[1], e[2] = l[3], r0
    return R
K_ = posing.Clips() if at != ['rest'] else None; tot = collections.defaultdict(lambda: [0, 0., None, ''])
for spec in at:
    R = test(None if spec == 'rest' else K_.at(spec)); print(f'POKE {spec:14s} {len(R)} pairs, {sum(e[0] for e in R.values()):.0f} mm2')
    for k, e in R.items():
        if e[0] > tot[k][0]: tot[k] = [*e, spec]
print(f'POKE {hid} of {len(V)} vertices tucked under, {time.time() - T0:.0f} s, tolerance {t * 1000:.2f} mm, the worst of every pair:')
for (x, y), e in sorted(tot.items(), key=lambda q: -q[1][0])[:size]: print(f'POKE {x:16s} through {y:16s} {e[0]:6.0f} mm2, up to {e[1] * 1000:4.1f} mm at {np.round(e[2], 3).tolist()} {e[3]}')
