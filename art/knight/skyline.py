"""SKYLINE: packs the plates' UV charts in about a second of CPU time.

Every chart is a grid, so its outline is known. Charts are turned to their smallest box, then dropped (largest first, four orientations,
real lower and upper outline instead of the box) onto a skyline. The scale is raised until the sheet is full.
"""
import numpy as np, math
from packer import best_angle

def outline(P):
    """closed boundary of a (rows, cols, 2) grid, sampled densely later"""
    return np.concatenate([P[0], P[1:, -1], P[-1, ::-1][1:], P[::-1, 0][1:]])

def profiles(B, s, r):
    """lower and upper edge per column of cells, grown by r cells"""
    q = B * s; L = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(q, axis=0), axis=1))]); n = max(int(L[-1] / .4), 8); t = np.linspace(0, L[-1], n); x, y = np.interp(t, L, q[:, 0]), np.interp(t, L, q[:, 1]); w = int(math.ceil(x.max())) + 1; c = np.clip(x.astype(int), 0, w - 1)
    lo, hi = np.full(w, 1e9), np.full(w, -1e9); np.minimum.at(lo, c, y); np.maximum.at(hi, c, y); lo[lo > 1e8] = 0; hi[hi < -1e8] = y.max()
    a, b = np.full(w + 2 * r, 1e9), np.full(w + 2 * r, -1e9)
    for d in range(2 * r + 1): a[d:d + w] = np.minimum(a[d:d + w], lo); b[d:d + w] = np.maximum(b[d:d + w], hi)
    return np.floor(a), np.ceil(b) + 2 * r

def attempt(shapes, order, N, waste, holes=False):
    sky = np.zeros(N); out = {}; W = np.lib.stride_tricks.sliding_window_view; HH = N + N // 3; occ = np.zeros((HH, N), bool); S = np.zeros((HH + 1, N + 1), np.int32); fresh = False
    for i in order:
        best = None
        for q in range(2 if holes else 0):                                     # a hole big enough for the box (slow, gains 3%)
            lo, hi = shapes[i][q]; w, y0 = len(lo), int(lo.min()); h = int(hi.max()) - y0; top = int(sky.max())
            if w > N or h > top: continue
            if not fresh: np.cumsum(np.cumsum(occ, 0, dtype=np.int32), 1, out=S[1:, 1:]); fresh = True
            T = S[:top + 1]; free = (T[h:, w:] - T[:-h, w:] - T[h:, :-w] + T[:-h, :-w]) == 0; j = int(free.argmax())
            if free.flat[j]: y, x = divmod(j, free.shape[1]); c = y + h
            else: continue
            if best is None or c < best[0]: best = (c, q, x, y - y0)
        for q, (lo, hi) in enumerate(shapes[i]):
            w = len(lo)
            if w > N: continue
            D = W(sky, w) - lo; y = np.maximum(D.max(1), -lo.min()); sc = y + hi.max() + waste * (y[:, None] - D).mean(1); x = int(np.argmin(sc))
            if best is None or sc[x] < best[0]: best = (sc[x], q, x, y[x])
        if best is None: return None, 1e9
        _, q, x, y = best; lo, hi = shapes[i][q]; y = int(y); sky[x:x + len(lo)] = np.maximum(sky[x:x + len(lo)], y + hi); out[i] = (q, x, y); fresh = False
        if sky.max() > N * 1.12: return None, 1e9
        for c, (l, u) in enumerate(zip(lo.astype(int), hi.astype(int)) if holes else ()): occ[y + l:y + u, x + c] = True
    return out, float(sky.max())

def pack(grids, margin_px=6, res=2048, N=512, log=None):
    """grids: list of (rows, cols, 2) uv grids in relative scale. returns a list of (2x2 matrix, offset) with new_uv = uv @ M.T + t, and the fill"""
    r = max(int(math.ceil(margin_px / 2 * N / res)), 1); O, A, area = [], [], 0.
    for P in grids:
        B = outline(P); a = best_angle(B); c, s = math.cos(a), math.sin(a); R = np.array([[c, -s], [s, c]]); q = B @ R.T; O.append(q - q.min(0)); A.append((R, q.min(0), np.ptp(q, 0))); area += abs(np.sum(B[:-1, 0] * B[1:, 1] - B[1:, 0] * B[:-1, 1])) / 2
    Q = [np.eye(2), np.array([[0., -1], [1, 0]]), -np.eye(2), np.array([[0., 1], [-1, 0]])]; turned = [[(lambda p: p - p.min(0))(b @ m.T) for m in Q] for b in O]; size = np.array([a[2] for a in A]); orders = [np.argsort(-size.max(1)), np.argsort(-size.min(1)), np.argsort(-(size.max(1) + size.min(1)))]
    s = N * math.sqrt(.60 / area); best = None; hi = None; k = 0; tries = [(o, w) for w in (.4, 1.) for o in orders]
    for it in range(8):
        shapes = [[profiles(b, s, r) for b in t] for t in turned]; ok = None
        for j in range(len(tries) if best else 2):                             # the recipe that worked last time goes first
            q = (k + j) % len(tries); p, H = attempt(shapes, tries[q][0], N, tries[q][1])
            if p and H <= N: ok = (p, H); k = q; break
        if ok: best = (ok[0], s); s_new = s * min(math.sqrt(N / ok[1]) * 1.010, 1.08) if hi is None else math.sqrt(s * hi)
        else: hi = s; s_new = math.sqrt(best[1] * s) if best else s * .94
        if best and hi and hi / best[1] < 1.015: break
        s = s_new
    p, s = best; out = []
    for i, (R, lo, _) in enumerate(A): q, x, y = p[i]; m = Q[q]; b = O[i] @ m.T; M = m @ R; out.append((M * s / N, ((-(lo @ m.T) - b.min(0)) * s + [x + r, y + r]) / N))
    fill = area * s * s / N / N
    if log: log('skyline', len(grids), 'charts, fill', round(fill, 3))
    return out, fill

if __name__ == '__main__':                                                    # self test: no overlap, everything inside
    import sys, time; g = np.random.RandomState(2); L = []
    for i in range(280): a, b = g.uniform(.01, .3), g.uniform(.01, .12); u, v = np.meshgrid(np.linspace(-.5, .5, 7), np.linspace(-.5, .5, 5)); k = g.uniform(-.4, .4); L.append(np.stack([u * a * (1 + k * v), v * b + .2 * b * np.cos(u * 4)], -1) @ (lambda t: np.array([[math.cos(t), -math.sin(t)], [math.sin(t), math.cos(t)]]))(g.uniform(0, 6)))
    t0 = time.process_time(); X, f = pack(L, 6, 2048, log=print); print('cpu', round(time.process_time() - t0, 2)); m = np.zeros((2048, 2048), int); bad = 0
    for P, (M, t) in zip(L, X):
        q = P @ M.T + t; bad += int((q < 0).any() or (q > 1).any()); uu, vv = np.meshgrid(np.linspace(0, 6, 200), np.linspace(0, 4, 160)); i, j = np.minimum(uu.astype(int), 5), np.minimum(vv.astype(int), 3); fu, fv = (uu - i)[..., None], (vv - j)[..., None]; z = (q[j, i] * (1 - fu) + q[j, i + 1] * fu) * (1 - fv) + (q[j + 1, i] * (1 - fu) + q[j + 1, i + 1] * fu) * fv; k = np.unique((z * 2048).astype(int).reshape(-1, 2), axis=0); m[k[:, 1], k[:, 0]] += 1
    print('outside', bad, 'overlapping texels', int((m > 1).sum()))
