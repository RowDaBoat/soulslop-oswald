"""Retro versions of cape, tabard and skirt: the same drawing as cloth.py with unworn thread, painted with the ramps of art/smith/retro.py.

/Applications/Blender.app/Contents/Resources/5.1/python/bin/python3.13 art/oswald/retro_cloth.py      writes art/oswald/retro/oswald_cloth_*.png
art/smith/retro.mjs copies hand-made pictures from that folder instead of painting its own.
"""
import os, sys, tempfile
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path[:0] = [HERE, os.path.join(os.path.dirname(HERE), 'smith')]
import retro, cloth
from detail import png

def paint(out=os.path.join(HERE, 'retro')):
    os.makedirs(out, exist_ok=True)
    with tempfile.TemporaryDirectory() as tmp:
        for name, p in cloth.PIECES.items():
            n = name.lower(); P = dict(p, keep=.45); P['W'], P['H'] = p['W'] // 2, p['H'] // 2; cloth.garment_(name, tmp, **P); z = np.load(os.path.join(tmp, n + '_small.npz')); base, alpha, gold, ao = [z[k].astype(np.float32)[::-1] for k in ('base', 'alpha', 'gold', 'ao')]
            rows = 128; g = gold > .36; cls = np.where(g, retro.cls_id('gold'), retro.cls_id('cloth_black')); orm = np.stack([ao, np.full_like(ao, .9), gold], -1); on = np.maximum((alpha > .3).astype(np.float32), .02)
            img = retro.paint(base * np.where(g, 1, 1.6)[..., None], orm, on, rows, cls=cls, kind='cloth_black', dither=.10); png(os.path.join(out, 'oswald_' + n + '.png'), img[::-1]); print('  retro oswald_' + n, img.shape)
if __name__ == '__main__': paint()
