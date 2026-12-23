"""CLASH: which plates cut through each other, at rest and in the clips, and how much room his spikes have.

blender -b --factory-startup -P art/oswald/clash.py -- CACHE WORK [--all] [--rest | --look | --clips death,kneel] [--only REGEX]
blender -b --factory-startup -P art/oswald/clash.py -- CACHE WORK --gap [MILLIMETRES] [--clips a,b]
CACHE = folder with the game mesh: WORK/fin/low of make.sh (only what can be seen, that is what counts) or the full one of build.py --cache. WORK = scratch folder
Prints per pair how deep they go into each other, the number of crossing triangles and the size of the place where it happens. Only sheets of metal count, unless --all (thorns, straps, chains and mail, too). --look: standing and walking, with the head turned to the player.
--clips: these clips every tenth of a second, and for every pair from when to when (seconds) it lasts.
Contacts of less than 2.5 mm are left out.
--gap: every tenth of a second of every clip, how near horns, thorns, fins and the points of the crown come to helm, gorget and pauldrons that they do not stand on. Lists what is closer than 10 mm (or MILLIMETRES), 0 = touches or goes through
"""
import sys, os, pickle, re, json
import numpy as np
from mathutils.bvhtree import BVHTree
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from forge import Body
import hidden, finish
A = sys.argv[sys.argv.index('--') + 1:]; B = Body('oswald'); low = [d for d in finish.load(A[0]) if not d['name'].startswith('Cloth_') and d['mat'] not in ('glow',)]; every = '--all' in A or '--gap' in A
low = [d for d in low if every or (d['style'].get('La') and not d['name'].endswith('_in') and d['mat'] != 'mail')]; only = A[A.index('--only') + 1] if '--only' in A else ''; low = [d for d in low if re.search(only, d['name'])]; G = finish.gather(low); spans, k = [], 0
for d in low: spans.append((k, len(d['V']), d['W'] or {d['bone']: 1.0})); k += len(d['V'])
ALL = {k: v.get('duration') or v['length'] for k, v in (lambda j: j.get('clips', j))(json.load(open(os.path.join(hidden.ROOT, 'public/assets/anims/oswald.json')))).items()}; GAP = '--gap' in A; CLIPS = A[A.index('--clips') + 1].split(',') if '--clips' in A else list(ALL) if GAP else []; LONG = {k: v for k, v in ALL.items() if k in CLIPS}
hidden.POSES[:] = [(c, round(t, 1)) for c in CLIPS for t in np.arange(0, LONG[c], .1)] if CLIPS else hidden.LOOKS if '--look' in A else hidden.POSES + [('mace_light', 3.3), ('mace_heavy', .8), ('walk_f', .9), ('strafe_l', .5), ('kneel', 3.5), ('circlet', 1.75), ('turn_l', 1.0), ('rise', .8), ('death', .7)]
if GAP:
    lim = (float(A[A.index('--gap') + 1]) if A.index('--gap') + 1 < len(A) and re.match(r'[\d.]+$', A[A.index('--gap') + 1]) else 10.0) / 1000; SPIKE, WALL = re.compile(r'(Horn_|CopThorn|L1Thorn|L2Thorn|Fin_|Ray_|Point_|CouterSpike|KneeThorn)[^_]*$'), re.compile(r'(Visor|Cheek|Skull|Circlet|Haute|Mantle|Cop|Lame[12]|Gorget|Comb)(\.[LR])?$')
    own = G['P'][G['F'][:, 0]]; bones = [frozenset((k, round(float(w), 2)) for k, w in (d['W'] or {d['bone']: 1.0}).items()) if not d['W'] or all(np.ndim(w) == 0 or np.ptp(w) < .01 for w in d['W'].values()) else None for d in [dict(x, W={k: (np.asarray(w).ravel()[0] if np.ndim(w) and np.ptp(w) < .01 else w) for k, w in x['W'].items()} if x['W'] else None) for x in low]]
    A_, B_ = [i for i, d in enumerate(low) if SPIKE.match(d['name'])], [i for i, d in enumerate(low) if WALL.match(d['name'])]; pts = {}
    for i in A_: k, n, _ = spans[i]; t = low[i]['A'][:, 1]; pts[i] = k + np.nonzero((t > .34) & (low[i]['A'][:, 4] == 0))[0] if (t > .34).any() else np.arange(k, k + n)      # not the foot, that sits in its collar
    F = {j: (G['F'][own == j] - spans[j][0]).tolist() for j in B_}; R = {}; print(len(A_), 'spikes', len(B_), 'plates', len(hidden.POSES), 'poses')
    for (c, t, *look), m in zip(hidden.POSES, hidden.matrices(A[1])):
        P = hidden.pose(G['V'], spans, m); box = {i: (P[pts[i]].min(0), P[pts[i]].max(0)) for i in A_}; trees = {}
        for j in B_:
            k, n, _ = spans[j]; q = P[k:k + n]; lo, hi = q.min(0) - lim, q.max(0) + lim
            for i in A_:
                if (bones[i] is not None and bones[i] == bones[j]) or (box[i][1] < lo).any() or (box[i][0] > hi).any(): continue
                if j not in trees: trees[j] = BVHTree.FromPolygons(q.tolist(), F[j], epsilon=0.0)
                x = P[pts[i]]; x = x[((x > lo) & (x < hi)).all(1)]; d = min((trees[j].find_nearest(v.tolist(), lim)[3] or 9.0 for v in x), default=9.0); e = G['F'][own == i]
                if d < lim and len(trees[j].overlap(BVHTree.FromPolygons(P[spans[i][0]:spans[i][0] + spans[i][1]].tolist(), (e[np.isin(e, pts[i]).all(1)] - spans[i][0]).tolist(), epsilon=0.0))) > 0: d = 0.0
                if d < lim: R.setdefault((low[i]['name'], low[j]['name']), {}).setdefault(c, []).append((t, d * 1000))
    for (a, b), v in sorted(R.items(), key=lambda x: min(d for q in x[1].values() for _, d in q)): print(f'  {a:14s} {b:10s}', '  '.join(f'{c} {min(t for t, _ in q):.1f}-{max(t for t, _ in q):.1f}s {min(d for _, d in q):.0f}mm' for c, q in sorted(v.items(), key=lambda x: min(d for _, d in x[1]))[:7]), f'({sum(len(q) for q in v.values())} poses, {sum(d < .05 for q in v.values() for _, d in q)} of them touch)')
    print('pairs closer than %.0f mm:' % (lim * 1000), len(R)); sys.exit()
def depth(P, f, tree):
    """how far the crossing triangles f reach to the other side of the surface"""
    v = np.unique(f); d = []
    for x in P[v]:
        c, n, _, r = tree.find_nearest(x.tolist())
        if c is not None: d.append(r * np.sign((x - np.array(c)) @ np.array(n)))
    d = np.array(d) if d else np.zeros(1); return min(max(d.max(), 0), max(-d.min(), 0))
PV = [('rest', G['V'])] + [('/'.join([f'{c}@{t}'] + [f'{x:g}' for x in look]), hidden.pose(G['V'], spans, m)) for (c, t, *look), m in ([] if '--rest' in A else zip(hidden.POSES, hidden.matrices(A[1])))]; own = G['P'][G['F'][:, 0]]; faces = [G['F'][own == i] for i in range(len(low))]; stem = lambda n: re.sub(r'(_rv\w+|_col|_in|_b|_r|_\d+)+$', '', n); T = {}
for name, P in PV:
    bv, lo, hi = [], [], []
    for (k, n, _), f in zip(spans, faces): q = P[k:k + n]; bv.append(BVHTree.FromPolygons(q.tolist(), (f - k).tolist(), epsilon=0.0)); lo.append(q.min(0)); hi.append(q.max(0))
    lo, hi = np.array(lo), np.array(hi)
    for i in range(len(low)):
        for j in np.nonzero((lo < hi[i]).all(1) & (hi > lo[i]).all(1))[0]:
            if j <= i or (every and stem(low[i]['name']) == stem(low[j]['name'])): continue
            o = bv[i].overlap(bv[j])
            if len(o) < 6: continue
            t, u = np.unique([a for a, _ in o]), np.unique([b for _, b in o]); c = P[faces[i][t]].mean(1); dp = min(depth(P, faces[i][t], bv[j]), depth(P, faces[j][u], bv[i])) * 1000
            if dp > 2.5: T.setdefault((low[i]['name'], low[j]['name']), {})[name] = (round(dp, 1), len(o), round(float(np.linalg.norm(c.max(0) - c.min(0))) * 100, 1), np.round(c.mean(0), 2).tolist())
rows = sorted(T.items(), key=lambda x: -max(v[0] for v in x[1].values()))
print('AT REST'); [print(f'  {a:16s} {b:16s} {v["rest"][0]:5.1f} mm deep, {v["rest"][1]:4d} crossings, {v["rest"][2]} cm at {v["rest"][3]}') for (a, b), v in rows if 'rest' in v]
print('ONLY IN MOTION'); [print(f'  {a:16s} {b:16s}', '  '.join(f'{k} {m[0]}mm/{m[2]}cm' for k, m in sorted(v.items(), key=lambda x: -x[1][0])[:5]), f'({len(v)} poses)') for (a, b), v in rows if 'rest' not in v][:80]
if CLIPS:
    print('HOW LONG')
    for (a, b), v in rows:
        for c in CLIPS:
            q = [(float(k.split('@')[1]), m[0]) for k, m in v.items() if k.startswith(c + '@')]; runs = []
            for t, x in sorted(q): runs[-1:] = [(runs[-1][0], t, max(runs[-1][2], x))] if runs and t - runs[-1][1] < .15 else runs[-1:] + [(t, t, x)]
            if q and max(x for _, x in q) >= 8: print(f'  {a:14s} {b:14s} {c:11s}', ', '.join(f'{p:.1f} to {q_:.1f} s {x:.0f} mm' for p, q_, x in runs if x >= 5))
if '--table' in A:
    print('TABLE'); pn = [n for n, _ in PV]; print(' ' * 34 + ' '.join(n.replace('mace_', 'm_')[:9].rjust(9) for n in pn)); [print(f'  {a:14s} {b:14s}   ' + ' '.join((f'{v[n][0]:.0f}/{v[n][2]:.0f}' if n in v else '.').rjust(9) for n in pn)) for (a, b), v in rows]
