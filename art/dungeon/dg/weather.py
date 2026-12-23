"""Vertex colours: COLOR_0 = albedo multiplier (stone tint x dirt x soot x damp x moss), _MASK = (wet, moss, dirt, soot)."""
import numpy as np
from .noise import fbm, perlin, smooth
from . import layout as L
V = np.asarray
STONEY = {'env_stone', 'env_stone_trim', 'env_floor', 'env_masonry', 'env_vault', 'env_dirt', 'env_rock', 'env_statue', 'env_plaster'}
WET = [(-.6, 0, 5.6, 1.0), (-5.95, 14.0, 3.4, 1.0), (12.3, .5, 3.0, .36), (5.95, -14, 2.6, .45), (-5.95, -14, 2.6, .5)]      # x, y, radius, strength
MOIST = WET + [(12.8, .4, 5.0, 1.0), (10.8, 12.8, 3.2, 1.0), (-10.8, 12.8, 3.0, .8), (0, 18.5, 5.0, .9), (.6, 0, 7.0, .85)]      # where moss lives
def weather(mat, P, N, tint, cav, edge):
    P = P.astype(float); n = len(P); z = P[:, 2]; c = tint.astype(float).copy(); st = mat in STONEY; big = fbm(P * .35, 3, 3); mid = fbm(P * 1.3, 4, 3); fine = fbm(P * V([4.2, 4.2, 4.2]), 5, 2)
    hq = np.c_[P[:, 0] * 2.1 + P[:, 1] * 1.3, P[:, 1] * 2.1 - P[:, 0] * 1.3, z * .22]; streak = smooth(.10, .62, fbm(hq, 6, 3) + .18 * big)
    soot = np.zeros(n)
    for i, h, *_ in L.WALL_TORCH:
        q = L.pier_frame(i)(0, h, L.TORCH_N * .55).reshape(3); dh = z - h; d = np.hypot(P[:, 0] - q[0], P[:, 1] - q[1]); soot = np.maximum(soot, np.exp(-(d / (.38 + .34 * np.clip(dh, 0, 3))) ** 2) * smooth(-.05, .45, dh) * np.exp(-np.clip(dh, 0, 9) / 1.5) * (1.0 + .5 * mid))
    wet = np.zeros(n)
    for x, y, r, s in WET: wet = np.maximum(wet, s * (1 - smooth(.35, 1.0, np.hypot(P[:, 0] - x, P[:, 1] - y) / r + .22 * mid)))
    if mat == 'env_floor' or mat == 'env_dirt':
        from .floor import HOLLOWS
        for x, y, r, d in HOLLOWS: wet = np.maximum(wet, 1 - smooth(.62, 1.18, np.hypot(P[:, 0] - x, (P[:, 1] - y) * 1.2) / r + .16 * mid))
        wet = np.maximum(wet, .55 * smooth(.25, .8, big))
    up = np.clip(N[:, 2], 0, 1); wallish = 1 - np.abs(N[:, 2]); low = np.exp(-np.clip(z, 0, 9) / .42) * (1 - up * .75)
    damp = np.clip(np.maximum(wet, streak * wallish * .55 + low * smooth(-.35, .5, mid) * .5) if st else wet * .4, 0, 1)
    dirt = np.clip(cav * .85 + low * .55 * (1 + mid) + smooth(.15, .75, big + .5 * fine) * .28 + up * smooth(.05, .7, mid) * (z > .3) * .5, 0, 1)
    moist = np.zeros(n)
    for x, y, r, s in MOIST: moist = np.maximum(moist, s * (1 - smooth(.35, 1.0, np.hypot(P[:, 0] - x, P[:, 1] - y) / r + .22 * mid)))
    moss = np.clip(smooth(.30, .85, moist * .8 + .35 * mid + .25 * fine) * (.30 + .70 * np.maximum(cav, .45 * up)) * smooth(.10, .5, moist) * np.exp(-np.clip(z - .5, 0, 9) / 1.6), 0, 1) if st and mat != 'env_vault' else np.zeros(n)
    if st:
        c *= (1 + .10 * big + .08 * mid)[:, None]; c *= (1 + .16 * np.clip(edge, 0, 1) * (1 - dirt))[:, None]
        c *= 1 - dirt[:, None] * (1 - V([.40, .36, .31])) * .92; c *= 1 - damp[:, None] * (1 - V([.52, .56, .58])); c = c * (1 - moss[:, None] * .8) + V([.34, .50, .12]) * moss[:, None] * .8 * np.clip(1.2 - .5 * cav, .5, 1)[:, None]
        c *= 1 - np.clip(soot, 0, 1)[:, None] * .86
    else: c *= (1 - .45 * cav - .35 * np.clip(soot, 0, 1) * .5)[:, None] * (1 + .12 * mid)[:, None]
    return np.clip(c * .80, 0, 1), np.clip(np.stack([(damp * np.where(P[:, 1] > 14.4, .45, 1) if mat == 'env_masonry' else damp) if st else wet, moss, dirt, np.clip(soot, 0, 1)], 1), 0, 1)      # rough rubble in the corridor would glitter
