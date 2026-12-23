"""REDUCE: puts the triangles where they count.

The game mesh is built much finer than the budget allows (build.py --finer 1.66, scalloped borders finer still): rings are round, borders are smooth curves. Then the film (hidden.py) tells what a camera ever sees of it, and
simplify.mjs takes vertices away wherever outline and texture coordinates hardly notice: flat plates end up with few large triangles, rims, collars and horns keep their curves.
One tolerance in metres for all of him (times TOLERANCE per piece) is searched so that the visible rest meets the budget.

Works on the packed parts of forge.pack(). A vertex is never moved, so charts, weights and normals stay exactly those of the sculpt.
"""
import os, re, json, shutil, subprocess
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(os.path.dirname(HERE))
# how much more (or less) a piece may deviate than the rest: what one sees from close by or against the light is kept rounder
TOLERANCE = [(r'.*_in$', 2.0), (r'^Sole', 2.2), (r'^(Void|Slits)', 1.6), (r'^(Padding|Leather|ArmStrap|.*Chain)', 1.6), (r'^(BeltSun|Sun|KeyRing)', .32), (r'^(Horn_|Haute).*_col$', .55), (r'^(Visor|Circlet|Cheek|Skull|Comb$|PivotSun|Gorget|Rays)', .62), (r'^(Ray_|Point_|Horn_|Haute)', .72), (r'.*_col$', .72), (r'^(KneeSun|ElbowSun)', .72), (r'^(Mantle|Cop|TassetF)\.', .80), (r'^(Index|Middle|Ring|Pinky|Thumb|Knuckle|Claw|Metacarpal)', .75), (r'^(Tail|NeckLame|Fauld_1|Heel|Loin|TassetB)', 1.4), (r'^Key_?[0-9]', .5)]
FIXED = r'^(Mail$|MailSkirt|Glove|Cloth_|Glow_|Visor$|TrophySlit)'                                 # bends or has a grid of its own
def tolerance(n): return next((k for rx, k in TOLERANCE if re.match(rx, n)), 1.0)
LINE = 2.5                                                                                          # the course of a border counts so many times as much as the thickness of its bead
def sweeps(d, T, vi):
    """beads, cut edges and the collars of thorns are a cross-section that runs along a line. simplify.mjs only takes whole rings out of them, or whole rows, so that they stay equally thick.
    T, vi = triangles and vertex numbers of the wedges. Returns numbers [rows, columns, closed, turned, place of every column..., wedge of row 0 column 0, 0 1, ...] for all of them one after the other, how many there are, and for every wedge on the edge of the plate the place of the bead that lies on it (-1 elsewhere)"""
    A = d['A'][vi]; ring = (d['style'] or {}).get('kind') == 'collar'; on = np.ones(len(A), bool) if ring else A[:, 4] == 1; edge = np.full(len(A), -1)
    if not on.any() or not np.ptp(A[on, 0]): return [], 0, edge
    key = A[:, [13, 0]] if ring else np.concatenate([A[:, 13:], A[:, :2]], 1); _, place = np.unique(np.round(key, 5), axis=0, return_inverse=True); place = place.ravel(); _, row = np.unique(np.round(A[:, 1 if ring else 3], 5), return_inverse=True); row = row.ravel()
    t = T[on[T].all(1)]; own = np.arange(len(A))
    while True:                                                                                      # a bead and a cut edge that meet in a corner are two sweeps
        m = own[t].min(1); q = own.copy(); [np.minimum.at(q, t[:, j], m) for j in range(3)]; q = q[q]
        if (q == own).all(): break
        own = q
    at, next_, out, n = {}, {}, [], 0; faces = {tuple(np.roll(q, -k)) for q in t.tolist() for k in range(3)}
    for w in np.unique(t).tolist():
        q = (int(own[w]), int(place[w])), int(row[w])
        if q in at: return [], 0, edge                                                                # two normals in one place: not a smooth sweep
        at[q] = w
    for a, b in np.concatenate([t[:, [0, 1]], t[:, [1, 2]], t[:, [2, 0]]]).tolist():
        if row[a] == row[b] and place[a] != place[b]: a, b = [(int(own[w]), int(place[w])) for w in (a, b)]; next_.setdefault(a, set()).add(b); next_.setdefault(b, set()).add(a)
    if any(len(q) > 2 for q in next_.values()): return [], 0, edge
    todo = set(next_)
    while todo:
        ends = [q for q in todo if len(next_[q]) == 1]; q = min(ends or todo); L = [q]; todo.discard(q)
        while True:
            q = next((x for x in sorted(next_[L[-1]]) if x in todo), None)
            if q is None: break
            L.append(q); todo.discard(q)
        rows = sorted(r for q, r in at if q == L[0]); g = [[at.get((q, r), -1) for q in L] for r in rows]
        if len(rows) < 2 or len(L) < 3 or min(map(min, g)) < 0: return [], 0, edge
        a, b, c, e = g[0][0], g[0][1], g[1][1], g[1][0]; turned = not any(q in faces for q in ((a, b, c), (a, c, e), (a, b, e), (b, c, e))); out += [len(rows), len(L), int(not ends), int(turned), *[q[1] for q in L], *[x for r in g for x in r]]; n += 1
    if not ring: e = (A[:, 4] == 0) & (A[:, 5] < 1e-6) & np.isin(place, place[on]); edge[e] = place[e]
    return out, n, edge

def triangles(d, best=True):
    """faces -> triangles (n, 3) as corner indices into the flattened (face, corner) arrays, plus face index"""
    f = d['f']; q = f[:, 3] >= 0; i = np.arange(len(f)); A = np.stack([i * 4, i * 4 + 1, i * 4 + 2], 1); B = np.stack([i * 4, i * 4 + 2, i * 4 + 3], 1)
    if best:
        V = d['V'][np.maximum(f, 0)]; alt = q & (np.linalg.norm(V[:, 1] - V[:, 3], axis=1) < np.linalg.norm(V[:, 0] - V[:, 2], axis=1) * .999); A[alt] = np.stack([i * 4, i * 4 + 1, i * 4 + 3], 1)[alt]; B[alt] = np.stack([i * 4 + 1, i * 4 + 2, i * 4 + 3], 1)[alt]
    return np.concatenate([A, B[q]]), np.concatenate([i, i[q]])
def wedges(d):
    """corner triangles (n, 3) as numbers of unique (vertex, normal, copy) and those rows"""
    t, fi = triangles(d); f = d['f'].ravel()[t.ravel()]; n = d['n'].reshape(-1, 3)[t.ravel()]; dup = np.repeat(d['dup'][fi], 3); key = np.concatenate([f[:, None], np.round(n * 100).astype(int), dup[:, None]], 1); _, first, inv = np.unique(key, axis=0, return_index=True, return_inverse=True); inv = inv.ravel()
    return inv.reshape(-1, 3), f[first], n[first], dup[first].astype(bool)
def blocks(d, T, W):
    """a row of rivets or a chain: the same little mesh many times. Number of triangles and wedges of one of them, or None"""
    du = W[2][T[:, 0]]
    if not du.any() or du.all(): return None
    m = int(np.argmax(du)); k = len(T)
    if k % m or not du[m:].all(): return None
    v = [np.unique(T[i:i + m]) for i in range(0, k, m)]
    return m if all(len(x) == len(v[0]) for x in v) else None

def close(T, vi, V, px, seen, rings=2, small=2.5e-5):
    """which triangles must stay: what the film saw, two rows of neighbours around it (a triangle that covers a single pixel is easily missed), every patch of tiny triangles that left a few pixels together, and what is smaller than `small` square metres"""
    P, w = np.unique(np.round(V, 5), axis=0, return_inverse=True); F, n, V, seen = w.ravel()[vi][T], len(P), P, seen.copy()                  # face, rim and back of a plate meet in vertices of their own
    if not seen.any() or seen.all(): return seen
    for _ in range(rings): v = np.zeros(n, bool); v[F[seen].ravel()] = True; seen |= v[F].any(1)
    G = F[~seen]
    if not len(G): return seen
    lab = np.arange(n)
    while True:
        m = lab[G].min(1); new = lab.copy()
        for j in range(3): np.minimum.at(new, G[:, j], m)
        new = new[new]
        if (new == lab).all(): break
        lab = new
    area = np.linalg.norm(np.cross(V[G[:, 1]] - V[G[:, 0]], V[G[:, 2]] - V[G[:, 0]]), axis=1) / 2; own = lab[G[:, 0]]; patch = np.bincount(own, area, n)
    k = np.nonzero(~seen)[0]; hits = np.bincount(own, px[k], n); seen[k[(patch[own] < small) | (hits[own] > 1)]] = True; return seen

def gilt(d, F):
    """which triangles the preview shows in gold (F = vertex numbers in d)"""
    A, st = d['A'], d['style']; g = np.zeros(len(F), bool)
    if not d['gold'].any() or not len(F): return g
    if st.get('band') or st.get('rim'): g = ((A[:, 4] == 1) | ((A[:, 4] == 0) & (A[:, 6:8].min(1) < (st.get('band') or -9) + .0005)))[F].all(1)
    return g | ((A[:, 12] > 0)[F].mean(1) > .5)
def match(T, j, m):
    """wedge order of copy j in terms of the first one"""
    a, b = np.unique(T[:m]), np.unique(T[j:j + m]); r = np.zeros(len(a), int); r[np.searchsorted(a, T[:m].ravel())] = np.searchsorted(b, T[j:j + m].ravel()); return a, b[r]
def reduce(low, px, budget, work, log=print):
    """low = packed parts, px = pixels per triangle (in the order of finish.gather), budget = triangles that may be left. Returns new parts (their faces are triangles) and the tolerance in metres"""
    folder = os.path.join(work, 'reduce'); os.makedirs(folder, exist_ok=True); J, out, info = [], {k: [] for k in ('p.f32', 'n.f32', 'a.f32', 'g.i32', 'i.u32', 's.u8', 'k.i32', 'w.i32')}, []; nv = nt = na = ns = k0 = 0
    for d in low:
        T, vi, n, dup = wedges(d); mine = px[k0:k0 + len(T)]; seen = mine > 1; k0 += len(T); one = blocks(d, T, (vi, n, dup)); always = d['name'].startswith('Cloth_') or d['mat'] == 'glow'; seen = seen | always; seen = seen if one else close(T, vi, d['V'].astype(float), mine, seen); P = np.round(d['V'][vi].astype(float), 5); at, w = [d['A'][vi][:, 10:12]], [.40, .40]          # a texture may slide by two and a half times of what the outline may move
        for b, q in sorted((d['W'] or {}).items()):
            q = np.asarray(q, float)
            if q.ndim and np.ptp(q) > .02: at.append(q[vi][:, None]); w.append(.030)                      # skinning: a tenth of a weight counts like three millimetres
        at = np.concatenate(at, 1); tri, vis = (T, seen) if one is None else (T[:one], np.ones(one, bool)); sw, k, edge = sweeps(d, tri, vi) if one is None else ([], 0, np.full(len(vi), -1)); info.append(dict(T=T, vi=vi, n=n, dup=dup, seen=seen, one=one))
        J.append(dict(name=d['name'], v=[nv, len(vi)], t=[nt, len(tri)], a=at.shape[1], ao=na, w=w, s=[ns, k], lock=bool(re.match(FIXED, d['name'])) or not seen.any())); nv += len(vi); nt += len(tri); na += at.size; ns += len(sw)
        for k, x in zip(out, (P.astype(np.float32), n.astype(np.float32), at.astype(np.float32), ((d['A'][vi][:, 13] * 8 + d['A'][vi][:, 4]) * 2 + dup).astype(np.int32), tri.astype(np.uint32), vis.astype(np.uint8), edge.astype(np.int32), np.array(sw, np.int32))): out[k].append(x.ravel())
    for k, x in out.items(): np.concatenate(x).tofile(os.path.join(folder, k))
    json.dump(J, open(os.path.join(folder, 'pieces.json'), 'w')); r = subprocess.run([shutil.which('node') or '/opt/homebrew/bin/node', os.path.join(HERE, 'simplify.mjs'), folder, ','.join(f'{e:.6f}' for e in np.geomspace(1e-4, 6e-3, 22)), str(LINE)], cwd=ROOT, capture_output=True, text=True); assert r.returncode == 0, r.stderr[-2000:]
    ladder, ix = json.load(open(os.path.join(folder, 'ladder.json'))), np.fromfile(os.path.join(folder, 'ladder.u32'), np.uint32).astype(int); copies = [1 if q['one'] is None else sum(bool(q['seen'][j:j + q['one']].any()) for j in range(0, len(q['T']), q['one'])) for q in info]; tol = np.array([tolerance(d['name']) for d in low])
    # start with the coarsest version of everything, then give triangles to the piece that is furthest off, until there are none left
    step = [len(L) - 1 for L in ladder]; count = lambda i, s: ladder[i][s][1] // 3 * copies[i]; total = sum(count(i, s) for i, s in enumerate(step)); assert total <= budget, ('the budget is too small', total); import heapq; H = [(-ladder[i][s][2] / tol[i], i) for i, s in enumerate(step) if s > 0]; heapq.heapify(H); tau = 0
    while H:
        e, i = heapq.heappop(H); s = step[i]; s2 = s - 1
        while s2 > 0 and ladder[i][s2][2] >= ladder[i][s][2]: s2 -= 1
        more = count(i, s2) - count(i, s)
        if total + more > budget: tau = max(tau, -e); continue
        total += more; step[i] = s2; s2 > 0 and heapq.heappush(H, (-ladder[i][s2][2] / tol[i], i))
    res = []
    for i, (d, q) in enumerate(zip(low, info)):
        a, n, dev = ladder[i][step[i]]; t = ix[a:a + n].reshape(-1, 3); T = q['T']
        if q['one'] is not None:                                                                        # the same choice for every link and every rivet
            m = q['one']; new = []
            for j in range(0, len(T), m):
                if q['seen'][j:j + m].any(): x, y = match(T, j, m); new.append(y[np.searchsorted(x, t)])
            t = np.concatenate(new) if new else np.zeros((0, 3), int)
        vi = q['vi']; used = np.unique(t); old = np.unique(vi[used]) if len(used) else np.zeros(0, int); new = np.full(len(d['V']), -1); new[old] = np.arange(len(old)); f = np.concatenate([new[vi[t]].reshape(-1, 3), np.full((len(t), 1), -1)], 1); n = np.concatenate([q['n'][t].reshape(-1, 3, 3), q['n'][t[:, 2:]].reshape(-1, 1, 3)], 1) if len(t) else np.zeros((0, 4, 3))
        res.append(dict(d, V=d['V'][old], A=d['A'][old], f=f.astype(np.int32), n=n.astype(np.float32), dup=q['dup'][t[:, 0]] if len(t) else np.zeros(0, bool), gold=gilt(d, vi[t]), W={b: (np.asarray(w)[old] if np.ndim(w) else w) for b, w in d['W'].items()} if d['W'] else None, tris=len(t), off=dev))
    log(f'reduced {k0} to {total} triangles ({sum(int(q["seen"].sum()) for q in info)} of them have to stay visible), tolerance {tau * 1000:.2f} mm'); return res, tau
