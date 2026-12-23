"""Lightmap atlas: every chart is a rectangle with a texel density. One density scale for all, found by bisection, skyline packing."""
import numpy as np
PAD = 2      # texels around every chart (filled by dilation after the bake)

def pack(wh, W, H):
    """wh (n,2) integer sizes, tallest first. Returns positions or None when it does not fit"""
    order = np.lexsort((-wh[:, 0], -wh[:, 1])); pos = np.zeros((len(wh), 2), np.int64); sky = [[0, 0, W]]      # x, y, width
    for i in order:
        w, h = int(wh[i, 0]), int(wh[i, 1]); best = None
        for k in range(len(sky)):
            x = sky[k][0]
            if x + w > W: break
            y, r, j = 0, w, k
            while r > 0: y = max(y, sky[j][1]); r -= sky[j][2]; j += 1
            if y + h > H: continue
            if best is None or (y, x) < best[:2]: best = (y, x, k)
        if best is None: return None
        y, x, k = best; pos[i] = (x, y); new = [[x, y + h, w]]; j, r = k, w
        while r > 0:
            if sky[j][2] <= r: r -= sky[j][2]; j += 1
            else: sky[j] = [sky[j][0] + r, sky[j][1], sky[j][2] - r]; r = 0
        sky[k:j] = new; m = [sky[0]]
        for s in sky[1:]:
            if m[-1][1] == s[1]: m[-1][2] += s[2]
            else: m.append(s)
        sky = m
    return pos

def layout(charts, size=4096):
    """charts (n,3) w, h (metres), density. returns scale, pos (n,2), rot (n,), sizes"""
    C = np.asarray(charts, float); rot = C[:, 1] > C[:, 0]; wh = np.where(rot[:, None], C[:, 1::-1], C[:, :2])
    def sizes(s): return np.maximum(np.ceil(wh * C[:, 2:] * s), 2).astype(np.int64) + 2 * PAD
    lo, hi = .2, 3.0; best = None
    for _ in range(9):
        m = (lo + hi) / 2; p = pack(sizes(m), size, size) if (sizes(m)[:, 0] <= size).all() and sizes(m).prod(1).sum() < size * size else None
        if p is None: hi = m
        else: lo, best = m, (m, p)
    s, p = best; sz = sizes(s); print(f'  atlas {len(C)} charts, scale {s:.3f}, fill {sz.prod(1).sum() / size ** 2:.2f}'); return s, p, rot, sz

def uv1(LM, CH, charts, lay, size=4096):
    s, p, rot, sz = lay; C = np.asarray(charts, float); q = LM.astype(float); r = rot[CH]; q = np.where(r[:, None], q[:, ::-1], q); wh = np.where(rot[:, None], C[:, 1::-1], C[:, :2])[CH]
    q = np.clip(q / np.maximum(wh, 1e-6), 0, 1) * (sz[CH] - 2 * PAD - 1) + .5; return (p[CH] + PAD + q) / size
