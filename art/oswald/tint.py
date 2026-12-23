"""TINT: how bright, how rough and how golden every piece of a finished bake is. Finds the ones that fall out of the family.

/Applications/Blender.app/Contents/Resources/5.1/python/bin/python3.13 art/oswald/tint.py WORK [REGEX]       WORK = folder of finish.py (needs atlas_*.npz and *_small.npz)
columns: median and 90 % brightness of the bare steel (linear), median roughness, share of gold, share of texels that are nearly white
"""
import sys, os, re
import numpy as np
work, rx = sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else '.'; rows = []
for s in ('plate', 'under'):
    a, z = np.load(os.path.join(work, f'atlas_{s}.npz')), np.load(os.path.join(work, f'{s}_small.npz')); base, orm = z['base'].astype(float), z['orm'].astype(float); n = len(base); uv = a['uv'].astype(float); e1, e2 = uv[:, 1] - uv[:, 0], uv[:, 2] - uv[:, 0]; area = np.abs(e1[:, 0] * e2[:, 1] - e1[:, 1] * e2[:, 0])
    r = np.random.default_rng(1); t = r.choice(len(uv), 600000, p=area / area.sum()); k = r.random((len(t), 2)); k = np.where(k.sum(1, keepdims=True) > 1, 1 - k, k); c = uv[t, 0] + e1[t] * k[:, :1] + e2[t] * k[:, 1:]; own = a['part'][t]; x = np.clip((c * n).astype(int), 0, n - 1); B, O = base[x[:, 1], x[:, 0]], orm[x[:, 1], x[:, 0]]; lum = B @ np.array([.3, .59, .11]); gold = (B[:, 0] - B[:, 2]) / np.maximum(B[:, 0] + B[:, 2], 1e-4) > .40; tris = np.bincount(a['part'], minlength=len(a['name']))
    for i, name in enumerate(a['name']):
        g = own == i
        if not g.any() or not re.search(rx, str(name)): continue
        q = g & ~gold & (O[:, 2] > .4); rows.append((float(np.median(lum[q])) if q.any() else 0, float(np.percentile(lum[q], 90)) if q.any() else 0, float(np.median(O[g, 1])), float((gold & (O[:, 2] > .4))[g].mean()), float((lum[g] > .33).mean()), int(tris[i]), str(name)))
for r in sorted(rows, reverse=True): print('%.3f %.3f  rough %.2f  gold %3.0f %%  white %3.0f %%  %5d tris  %s' % (r[0], r[1], r[2], r[3] * 100, r[4] * 100, r[5], r[6]))
