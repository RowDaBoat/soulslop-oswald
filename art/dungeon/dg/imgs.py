"""Lightmap image helpers: gap filling, dilation, Radiance HDR writer. Arrays are (h, w, c), row 0 = top."""
import numpy as np
def dilate(I, M, n):
    """grow covered texels n steps into the uncovered ones by averaging covered neighbours"""
    I = np.where(M[..., None], I, 0).astype(np.float32); M = M.copy()
    for _ in range(n):
        A = np.zeros_like(I); W = np.zeros(M.shape, np.float32)
        for dy, dx in ((0, 1), (0, -1), (1, 0), (-1, 0), (1, 1), (1, -1), (-1, 1), (-1, -1)):
            ys, yd = (slice(None, -dy or None), slice(dy, None)) if dy >= 0 else (slice(-dy, None), slice(None, dy)); xs, xd = (slice(None, -dx or None), slice(dx, None)) if dx >= 0 else (slice(-dx, None), slice(None, dx)); w = (1.0 if dx == 0 or dy == 0 else .5)
            A[yd, xd] += I[ys, xs] * M[ys, xs, None] * w; W[yd, xd] += M[ys, xs] * w
        g = ~M & (W > 0); I[g] = A[g] / W[g][:, None]; M |= g
    return I, M
def pushpull(I, M):
    """fill whatever is still open from coarser levels"""
    lv = [(I * M[..., None], M.astype(np.float32))]
    while min(lv[-1][0].shape[:2]) > 4: a, w = lv[-1]; f = lambda x: x[::2, ::2] + x[1::2, ::2] + x[::2, 1::2] + x[1::2, 1::2]; A, W = f(a * w[..., None]), f(w); lv.append((A / np.maximum(W, 1e-6)[..., None], np.minimum(W, 1)))
    c = lv[-1][0]
    for a, w in lv[-2::-1]: u = np.repeat(np.repeat(c, 2, 0), 2, 1); c = np.where((w > 0)[..., None], a, u)
    return c.astype(np.float32)
def fill(I, M, n=6): I, M2 = dilate(I, M, n); return pushpull(I, M2)
def write_hdr(path, I):
    """Radiance RGBE with the usual run length encoding"""
    I = np.maximum(np.asarray(I, np.float32), 0); h, w = I.shape[:2]; m = I.max(2); e = np.zeros((h, w), np.int32); ok = m > 1e-9; fr, ex = np.frexp(m); s = np.where(ok, np.ldexp(1.0, 8 - ex), 0); q = np.zeros((h, w, 4), np.uint8); q[..., :3] = np.clip(I * s[..., None], 0, 255).astype(np.uint8); q[..., 3] = np.where(ok, np.clip(ex + 128, 0, 255), 0); out = bytearray(b'#?RADIANCE\nFORMAT=32-bit_rle_rgbe\n\n' + f'-Y {h} +X {w}\n'.encode())
    for y in range(h):
        out += bytes((2, 2, w >> 8, w & 255))
        for c in range(4):
            r = q[y, :, c]; b = np.flatnonzero(np.diff(r)) + 1; st = np.r_[0, b]; ln = np.diff(np.r_[st, w]); i = 0; lit = 0; n = len(st)
            def flush(a, z):
                while a < z: k = min(128, z - a); out.append(k); out.extend(r[a:a + k].tobytes()); a += k
            while i < n:
                if ln[i] >= 4:
                    flush(lit, st[i]); L = int(ln[i]); v = int(r[st[i]])
                    while L > 0:
                        k = min(127, L)
                        if k < 3 and L == k: out.append(k); out.extend(bytes([v]) * k)
                        else: out.append(128 + k); out.append(v)
                        L -= k
                    lit = st[i] + ln[i]
                i += 1
            flush(lit, w)
    open(path, 'wb').write(bytes(out)); return len(out)
