"""Packs the flask renders for the hud: python3 -I src/ui/art/pack-flask.py <render dir> public/assets/ui src/ui/souls/flask.json"""
import sys, os, shutil
import numpy as np
from PIL import Image
src, out, meta = sys.argv[1:4]
def load(n):
    """straight alpha in, premultiplied box-filtered half size out"""
    a = np.asarray(Image.open(os.path.join(src, n)).convert('RGBA'), float) / 255; a[..., :3] *= a[..., 3:]; h, w = a.shape[:2]
    return a.reshape(h // 2, 2, w // 2, 2, 4).mean((1, 3)) if h > 512 else a
def save(a, n):
    al = a[..., 3:]; rgb = np.where(al > 1e-4, a[..., :3] / np.maximum(al, 1e-4), 0); p = os.path.join(out, n)
    Image.fromarray((np.clip(np.concatenate([rgb, al], -1), 0, 1) * 255 + .5).astype(np.uint8)).save(p, quality=90, method=6, exact=False); print(n, os.path.getsize(p))
f, e, s = load('flask-full.png'), load('flask-empty.png'), load('flask-spec.png')
save(f, 'flask-full.webp'); save(e, 'flask-empty.webp')
# the highlights are light on black: turn black into transparency, so that adding them never darkens or covers
c = s[..., :3]; al = np.clip(c.max(-1, keepdims=True), 0, 1); save(np.concatenate([c, al], -1), 'flask-spec.webp')
shutil.copy(os.path.join(src, 'flask.json'), meta)
