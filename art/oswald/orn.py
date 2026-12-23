"""ORN: two border strips of Oswald's own, bolder than those of art/smith (their finest lines are one texel wide on him). Rows of lib/orn.png:
flames    standing tongues of fire, a tall one and a small one in turn, each with a crest: the crown and the sun once more
dogtooth  a row of four-leaved pyramids, as on the arches of the hall
Same layout as the shared strips: 8 band widths long, lower edge of a row = outer edge of the plate, red = relief (0 = ground), green = polish mask, blue = random per stroke

/Applications/Blender.app/Contents/Resources/5.1/python/bin/python3.13 art/oswald/orn.py      (paint.py calls it when the picture is missing)
"""
import os, sys
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); PATH = os.path.join(HERE, 'lib', 'orn.png'); ROWS = ['flames', 'dogtooth']; W, H, LONG = 2048, 256, 8
def beads(y): return .9 * np.maximum(np.sqrt(np.maximum(1 - ((y - .050) / .040) ** 2, 0)), np.sqrt(np.maximum(1 - ((y - .950) / .040) ** 2, 0)))
def flames(x, y, n=12):
    P = LONG / n; rel, idt = np.zeros_like(x), np.zeros_like(x)
    for k in range(-1, n + 1):
        r = np.random.default_rng(900 + k % n)
        for cx, tall, wide, wave, z in (((k + .5) * P, .80 + r.uniform(-.04, .04), .205, .105, 1.0), ((k + 1.0) * P, .44 + r.uniform(-.03, .03), .125, -.060, .82)):
            q = np.clip((y - .085) / tall, 0, 1); u = x - cx - wave * np.sin(q * 1.55 * np.pi) * q ** .8 - .05 * q; w = wide * (1 - q) ** .72 * (1 + .30 * np.sin(q * np.pi)); a = 1 - np.abs(u) / np.maximum(w, 1e-4); on = (a > 0) & (y > .085) & (q < 1)
            h = z * (.46 + .54 * np.clip(a, 0, 1) ** .85) * (1 - .18 * q); g = on & (h > rel); rel[g] = h[g]; idt[g] = r.random() * .5 + (.5 if z == 1 else 0)
    return rel, idt
def dogtooth(x, y, n=13):
    P = LONG / n; k = np.floor(x / P); a, b = (x / P - k - .5) * P / .27, (y - .5) / .345; d = np.maximum(np.abs(a), np.abs(b)); cut = np.clip(np.abs(np.abs(a) - np.abs(b)) / .20, 0, 1); rel = np.where(d < 1, (.40 + .60 * (1 - d)) * (.62 + .38 * cut), 0)
    dot = 1 - np.hypot((x / P - np.round(x / P)) * P, y - .5) / .050; return np.maximum(rel, np.where(dot > 0, .5 + .5 * np.sqrt(np.clip(dot, 0, 1)), 0)), (k % n) / n
def make():
    sys.path.insert(0, os.path.join(os.path.dirname(HERE), 'smith')); import detail; S = 3; out = []
    for name in ROWS:
        y, x = np.meshgrid(1 - (np.arange(H * S) + .5) / (H * S), (np.arange(W * S) + .5) / (W * S) * LONG, indexing='ij'); rel, idt = globals()[name](x, y); rel = np.maximum(rel, beads(y)); im = np.stack([rel, (rel > .12) * 1., idt], -1); out.append(im.reshape(H, S, W, S, 3).mean((1, 3)))
    os.makedirs(os.path.dirname(PATH), exist_ok=True); detail.png(PATH, np.concatenate(out).astype(np.float32)); return PATH
if __name__ == '__main__': print(make())
