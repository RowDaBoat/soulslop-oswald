"""PACKER: packs UV islands tightly, far faster and tighter than bpy.ops.uv.pack_islands on hundreds of dense plates.

    import packer; packer.pack_mesh(me, 'Atlas', margin_px=6, res=2048, group='oid')     # Blender mesh, in place, relative island sizes are kept
    X = packer.pack(tris (n,3,2), island (n,), margin_px, res)       # pure numpy: new_uv = uv @ X['R'][i].T * X['s'] + X['t'][i]
    H = packer.pack(...)['fill']

Islands are drawn into bitmaps (4 px of a 2048 map per cell), largest first, and go to the lowest free place in the best of four orientations.
Box-like islands are tested with an integral image, irregular ones with a Fourier transform over the whole sheet. Results are cached by content.
"""
import numpy as np, os, zlib, math, time
CACHE = os.path.join(os.environ.get('TMPDIR', '/tmp'), 'smith_packer')

def best_angle(P):
    """rotation that gives the smallest bounding box, long side horizontal"""
    P = P if len(P) < 3000 else P[np.random.default_rng(0).choice(len(P), 3000, False)]
    def size(a): c, s = np.cos(a), np.sin(a); return np.ptp(P @ np.stack([c, -s]), 0), np.ptp(P @ np.stack([s, c]), 0)
    a = np.radians(np.arange(0, 180, 3.0)); w, h = size(a); k = w * h; k[w < h] = 1e18; a = a[np.argmin(k)] + np.radians(np.arange(-3, 3.01, .25)); w, h = size(a); return float(a[np.argmin(w * h)])
def draw(T, n, m, r):
    """conservative bitmap of triangles T (k,3,2) in cells, on an n x m sheet, grown by r cells"""
    B = np.zeros((n, m), bool); L = np.linalg.norm(T - np.roll(T, 1, 1), axis=2).max(1); k = np.clip(np.ceil(L * 1.6).astype(int), 1, 96)
    for q in np.unique(k):
        t = T[k == q]; i, j = np.meshgrid(np.arange(q + 1), np.arange(q + 1), indexing='ij'); ok = i + j <= q; a, b = (i[ok] / q)[None], (j[ok] / q)[None]
        X = t[:, 0, :1] * (1 - a - b) + t[:, 1, :1] * a + t[:, 2, :1] * b; Y = t[:, 0, 1:] * (1 - a - b) + t[:, 1, 1:] * a + t[:, 2, 1:] * b; B[np.clip(Y.astype(int), 0, n - 1), np.clip(X.astype(int), 0, m - 1)] = True
    for _ in range(r): C = B.copy(); C[1:] |= B[:-1]; C[:-1] |= B[1:]; C[:, 1:] |= B[:, :-1]; C[:, :-1] |= B[:, 1:]; B = C
    return B

def pool(m, k):
    """k x k blocks, set when any cell is set"""
    h, w = -(-m.shape[0] // k) * k, -(-m.shape[1] // k) * k; q = np.zeros((h, w), bool); q[:m.shape[0], :m.shape[1]] = m > 0; return q.reshape(h // k, k, w // k, k).any((1, 3))
def attempt(order, tris, size, s, N, r, limit):
    """places everything on an N wide sheet. Returns the placements (or None) and the used height"""
    HH = N + N // 4; sheet = np.zeros((HH, N), bool); place = {}; top = 0; F = {}
    for i in order:
        w, h = np.ceil(size[i] * s).astype(int) + 2 * r + 2; m0 = draw(tris[i] * s + r + 1, h, w, r); boxy = m0.mean() > .86 or w * h < 500; best = None; rows = min(top + max(w, h) + 1, HH); k = 4 if min(w, h) > 90 else 2 if min(w, h) > 24 else 1
        if boxy: S = np.zeros((rows + 1, N + 1), np.float32); np.cumsum(np.cumsum(sheet[:rows], 0, dtype=np.float32), 1, out=S[1:, 1:])
        elif k not in F: P = pool(sheet, k).astype(np.float32); F[k] = (np.fft.rfft2(P), P.shape)
        for q in range(2 if boxy else 4):
            a, b = (h, w) if q % 2 == 0 else (w, h)
            if b > N or a > rows: continue
            if boxy: free = (S[a:, b:] - S[:-a, b:] - S[a:, :-b] + S[:-a, :-b]) < .5; j = int(free.argmax()); ok = free.flat[j]; y, x = divmod(j, free.shape[1])
            else:                                                                                  # correlation with the occupied cells: 0 = fits. Large islands on a coarser grid, that is far cheaper
                m = pool(np.rot90(m0, q), k); A, B = m.shape; X, sh = F[k]
                if A > sh[0] or B > sh[1]: continue
                z = np.zeros(sh, np.float32); z[:A, :B] = m; free = np.fft.irfft2(X * np.conj(np.fft.rfft2(z)), sh)[:max(min(sh[0], -(-rows // k)) - A + 1, 0), :sh[1] - B + 1] < .5
                if not free.size: continue
                j = int(free.argmax()); ok = free.flat[j]; y, x = divmod(j, free.shape[1]); y, x = y * k, x * k
                if x + b > N or y + a > HH: continue
            if not ok: continue
            c = (max(y + a, top), y + a, y, x)
            if best is None or c < best[0]: best = (c, q, x, y, a, b)
        if best is None: return None, HH
        _, q, x, y, a, b = best; sheet[y:y + a, x:x + b] |= True if boxy else np.rot90(m0, q); F = {}; place[i] = (q, x, y, w, h); top = max(top, y + a)
        if top > limit: return None, top
    return place, top

def pack(tris, isl, margin_px=6, res=2048, grid=None, verbose=False):
    tris = np.asarray(tris, float); isl = np.asarray(isl); n = int(isl.max()) + 1; N = grid or (512 if res >= 2048 else 256); r = max(int(math.ceil(margin_px / 2 / (res / N) - .25)), 1); key = zlib.crc32(np.round(tris, 6).tobytes() + isl.astype(np.int32).tobytes() + repr((margin_px, res, N, 8)).encode()); os.makedirs(CACHE, exist_ok=True); fn = os.path.join(CACHE, f'{key:08x}.npz')
    if os.path.exists(fn): z = np.load(fn); return {k: z[k] for k in z.files}
    t0 = time.time(); o = np.argsort(isl, kind='stable'); cut = np.searchsorted(isl[o], np.arange(n + 1)); A, lo, sub, size = np.zeros((n, 2, 2)), np.zeros((n, 2)), [], np.zeros((n, 2))
    for i in range(n): T = tris[o[cut[i]:cut[i + 1]]]; a = best_angle(T.reshape(-1, 2)); c, s = math.cos(a), math.sin(a); A[i] = [[c, -s], [s, c]]; T = T @ A[i].T; lo[i] = T.reshape(-1, 2).min(0); T = T - lo[i]; size[i] = T.reshape(-1, 2).max(0); sub.append(T)
    e1, e2 = tris[:, 1] - tris[:, 0], tris[:, 2] - tris[:, 0]; area = max(np.abs(e1[:, 0] * e2[:, 1] - e1[:, 1] * e2[:, 0]).sum() / 2, 1e-12); order = np.argsort(-(size.max(1) + size.min(1) * .7)); s = min(N * math.sqrt(.66 / area), (N - 2 * r - 3) / size.max()); best = None; hi = 1e18; tries = 0
    for it in range(60):
        p, H = attempt(order, sub, size, s, N, r, N if best else N + N // 5)
        if verbose: print('  pack', it, 'scale', round(s, 2), 'height', H, 'of', N, round(time.time() - t0, 1), 's', flush=True)
        if p and H <= N: best = (p, s, H)
        else: hi = min(hi, s)
        tries += best is not None
        if best and (hi / best[1] < 1.012 or tries > 4 or best[1] * size.max() > N - 2 * r - 6): break
        s = best[1] * min(math.sqrt(N / best[2]) * 1.012, math.sqrt(hi / best[1]) if hi < 1e17 else 9) if best else s * min(math.sqrt(N / H) if H < N + N // 5 else .93, .985)
    if best is None: raise RuntimeError(f'packing failed: {n} islands, longest {size.max():.2f}')
    p, s, H = best; R, t = np.zeros((n, 2, 2)), np.zeros((n, 2)); Q = {0: np.eye(2), 1: np.array([[0, 1], [-1, 0]]), 2: -np.eye(2), 3: np.array([[0, -1], [1, 0]])}
    for i, (q, x, y, w, h) in p.items():                                                                    # rot90 of (row, column) arrays, expressed in uv
        M = Q[q]; o_ = np.array([[0, 0], [0, w], [w, h], [h, 0]][q], float); R[i] = M @ A[i]; t[i] = (M @ (-lo[i] * s + r + 1) + o_ + [x, y]) / N
    out = dict(R=R, t=t, s=np.array(s / N), fill=np.array(area * s * s / N / N)); np.savez(fn, **out); print(f'  packed {n} islands, {float(out["fill"]) * 100:.0f}% filled, {time.time() - t0:.1f}s', flush=True); return out

def islands(key, face):
    """connected components. key: id of the uv vertex per corner, face: face index per corner"""
    k = np.unique(key, return_inverse=True)[1]; nf = face.max() + 1; lab = np.arange(nf)
    while True:
        m = np.full(k.max() + 1, nf); np.minimum.at(m, k, lab[face]); new = lab.copy(); np.minimum.at(new, face, m[k]); new = np.minimum(new, new[new])
        if (new == lab).all(): break
        lab = new
        for _ in range(4): lab = lab[lab]
    return np.unique(lab, return_inverse=True)[1]
def pack_mesh(me, layer='Atlas', margin_px=6, res=2048, group=None, verbose=False):
    """group: integer point attribute, faces of one group that share a uv position belong together (so stacked copies stay stacked)"""
    nl = len(me.loops); u = np.empty(nl * 2, np.float32); me.uv_layers[layer].data.foreach_get('uv', u); u = u.reshape(-1, 2).astype(float); v = np.empty(nl, int); me.loops.foreach_get('vertex_index', v); me.calc_loop_triangles(); T = np.empty(len(me.loop_triangles) * 3, int); me.loop_triangles.foreach_get('loops', T); T = T.reshape(-1, 3); tot = np.empty(len(me.polygons), int); me.polygons.foreach_get('loop_total', tot); face = np.repeat(np.arange(len(tot)), tot)
    if group: g = np.empty(len(me.vertices), np.int32); me.attributes[group].data.foreach_get('value', g); v = g[v]
    q = np.round(u * 1e5).astype(np.int64); key = v.astype(np.int64) * 1000000007 + (q[:, 0] * 1000003 + q[:, 1]); f = islands(key, face); X = pack(u[T], f[face[T[:, 0]]], margin_px, res, verbose=verbose); i = f[face]; w = np.einsum('nij,nj->ni', X['R'][i], u) * float(X['s']) + X['t'][i]; me.uv_layers[layer].data.foreach_set('uv', w.astype(np.float32).ravel()); return X
