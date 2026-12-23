"""Pigment of the souls bars: long brushed streaks with a few worn specks. python3 -I src/ui/art/textures.py public/assets/ui"""
import sys, os
import numpy as np
from PIL import Image
from scipy.ndimage import gaussian_filter
out = sys.argv[1]; W, H = 1536, 48
def bar(name, dark, mid, light, seed, streak=1.0):
    r = np.random.default_rng(seed); t = lambda a: (a - a.min()) / (np.ptp(a) + 1e-9)
    long_ = t(gaussian_filter(r.random((H, W)), (1.1, 60), mode='wrap')); mids = t(gaussian_filter(r.random((H, W)), (3, 16), mode='wrap')); fine = t(gaussian_filter(r.random((H, W)), (.7, 3.5), mode='wrap'))
    v = .5 + streak * (.42 * (long_ - .5) + .34 * (mids - .5) + .22 * (fine - .5))
    y = np.linspace(0, 1, H)[:, None]; v = v + .24 * np.exp(-((y - .26) / .2) ** 2) - .3 * np.clip((y - .55) / .45, 0, 1) ** 1.3 - .16 * np.clip((.1 - y) / .1, 0, 1)
    v = np.clip(v, 0, 1)[..., None]; d, m, l = (np.array(c, float) for c in (dark, mid, light))
    img = np.where(v < .5, d + (m - d) * v * 2, m + (l - m) * (v - .5) * 2)
    speck = gaussian_filter((r.random((H, W)) > .9965).astype(float), .8) * 1.6; img = img * (1 - .5 * np.clip(speck, 0, 1))[..., None]
    p = os.path.join(out, name); Image.fromarray(np.clip(img, 0, 255).astype(np.uint8)).save(p, quality=86, method=6); print(name, os.path.getsize(p))
bar('bar-red.webp', (52, 6, 5), (138, 20, 15), (204, 58, 38), 1)
bar('bar-boss.webp', (44, 4, 5), (122, 14, 13), (184, 40, 28), 2, 1.15)
bar('bar-green.webp', (22, 38, 14), (74, 112, 44), (134, 168, 84), 3)
# hammered leaf for large letters: a quiet unevenness, brushed grain and a few pinholes. Multiplied over the colour of the letters
def leaf(name, seed, W=1024, H=256):
    r = np.random.default_rng(seed); t = lambda a: (a - a.min()) / (np.ptp(a) + 1e-9); n = lambda s: t(gaussian_filter(r.random((H, W)), s, mode='wrap'))
    cloud = .6 * n((22, 30)) + .4 * n((7, 10)); fine = n((1.5, 2)); scratch = n((.8, 20)); holes = gaussian_filter((r.random((H, W)) > .9988).astype(float), 1.5) * 13
    v = (.89 + .20 * (cloud - .5) + .10 * (fine - .5) + .10 * (scratch - .5)) * (1 - .38 * np.clip(holes, 0, 1))
    g = np.clip(v, 0, 1)[..., None] * np.array([255, 252, 244]); p = os.path.join(out, name); Image.fromarray(g.astype(np.uint8)).save(p, quality=80, method=6); print(name, os.path.getsize(p), round(float(v.mean()), 3))
leaf('leaf.webp', 5)
