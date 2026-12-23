"""RETRO: hand-painted looking low-res albedo atlases for the 1997 look, made from the baked maps of the realistic one.

bake.py calls make() after every bake (it knows the exact material and border distance of every texel). For any finished GLB, also one that was baked elsewhere:
    node art/smith/retro.mjs public/assets/characters/knight.glb        -> public/assets/retro/<material>.png for every material in it

Every texel belongs to a material class and every class owns a ramp of six bright colours. A light value (form light from above, worn edges, dirt, occlusion)
picks the step of the ramp, borders get a bright line with a dark line behind it. So the palette is small, saturated and free of mud.
"""
import os, sys, math
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(os.path.dirname(HERE)); sys.path.insert(0, HERE); OUT = os.path.join(ROOT, 'public/assets/retro')
from detail import png, blur
hexes = lambda s: np.array([[int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)] for h in s.split()], np.float32)
RAMP = dict(                                                                                    # dark -> bright, sRGB. Steel and black iron have no hue: blue is the knight's blade, gold is Oswald, violet and teal are the room. Torch light in the retro shader pays with brightness, so what must stay red or brown stays dark
    steel=hexes('1a1424 3a3548 6b6b78 a2a5b0 d6d8de ffffff'), dark=hexes('050408 0d0a13 191521 2b2532 4b4350 948a90'), iron=hexes('1c1430 3a2f56 5d527e 8980ac b8b4d6 f0ecff'), gold=hexes('451606 83390a b8700f e09c1c f8cc48 fff2b0'),
    brass=hexes('3c1c0c 764010 a8701a d2a434 f0d06c fff4c0'), leather=hexes('14080c 2c1115 48201a 66321c 87502a ad7844'), leather_black=hexes('0e0a1c 211937 372d4e 554872 7c6c9a ac9ec4'), cloth_red=hexes('16030f 3e0517 7c0a20 b4122a dc2432 fa5650'),
    cloth_black=hexes('05040e 0c0920 161132 221a48 32275e 4a3e7a'), mail=hexes('15122e 2b2a56 484f86 6f7cb4 9caede dcE8ff'), wood=hexes('1c0c16 401e24 6c3820 96582c bf8648 e8c080'), bone=hexes('3a2030 705040 a58058 d2b27c f0daa8 fff8e0'), black=hexes('05040e 0a0818 100d24 17132f 1e193c 282048'),
    glass=hexes('3a0a10 7a1a12 c03c14 f27a1c ffc04a fff0b0'), glow=hexes('808080 a0a0a0 c0c0c0 e0e0e0 ffffff ffffff'))
CLASSES = list(RAMP); BAYER = (np.array([[0, 8, 2, 10], [12, 4, 14, 6], [3, 11, 1, 9], [15, 7, 13, 5]]) + .5) / 16 - .5
lum = lambda c: c @ np.array([.2126, .7152, .0722], np.float32)
def cls_id(kind): return CLASSES.index('glow' if kind.startswith('glow') else 'black' if kind == 'void' else kind if kind in RAMP else 'steel')

def shrink(a, k, w=None):
    """box filter by k, weighted"""
    h, n = a.shape[0] // k, a.shape[1] // k; a = a.reshape(a.shape[0], a.shape[1], -1); w = np.ones(a.shape[:2], np.float32) if w is None else w; s = (a * w[..., None]).reshape(h, k, n, k, -1).sum((1, 3)); c = w.reshape(h, k, n, k).sum((1, 3)); return (s / np.maximum(c, 1e-6)[..., None]), c / (k * k)
def vote(ids, k, w, n, bias=None):
    """most frequent class of every block. bias {class: factor}: gilded lines thinner than a texel win against the plate they run over, so they stay lines instead of dashes"""
    h, m = ids.shape[0] // k, ids.shape[1] // k; best, val = np.zeros((h, m), int), np.full((h, m), -1.0)
    for i in range(n):
        c = ((ids == i) * w).reshape(h, k, m, k).sum((1, 3)) * (bias or {}).get(i, 1.0); g = c > val + 1e-6; best[g] = i; val[g] = c[g]
    return best
def grow(a, m, n=3):
    a, m = a.copy(), m.copy()
    for _ in range(n):
        s, c = np.zeros_like(a), np.zeros(m.shape, np.float32)
        for d in ((0, 1), (0, -1), (1, 0), (-1, 0)): r = np.roll(m, d, (0, 1)); s += np.roll(a, d, (0, 1)) * r[..., None]; c += r
        g = (~m.astype(bool)) & (c > 0); a[g] = np.roll(a, 0, 0)[g] * 0 + (s[g] / c[g][:, None]); m = np.where(g, 1, m)
    return a, m

SOFT = [CLASSES.index(k) for k in ('cloth_red', 'cloth_black')]; YELLOW = [CLASSES.index(k) for k in ('gold', 'brass')]; CALM = [CLASSES.index(k) for k in ('leather', 'leather_black', 'wood', 'mail', 'cloth_red', 'cloth_black')]
def tidy(q, on, same):
    """no lonely pixels: a texel that has fewer than two like neighbours of its own class takes the most common value around it"""
    for _ in range(2):
        N = [(np.roll(q, d, (0, 1)), np.roll(on, d, (0, 1)) & (np.roll(same, d, (0, 1)) == same)) for d in ((0, 1), (0, -1), (1, 0), (-1, 0), (1, 1), (1, -1), (-1, 1), (-1, -1))]; like = sum((n == q) & ok for n, ok in N); best, cnt = q.copy(), np.zeros(q.shape, int)
        for v in range(6):
            c = sum((n == v) & ok for n, ok in N); g = c > cnt; best[g] = v; cnt[g] = c[g]
        q = np.where(on & (like < 2) & (cnt > 2), best, q)
    return specks(q, on)
def specks(q, on, small=6):
    """one texel is eight console pixels wide at arm's length: bright spots (two tones above their surroundings) of fewer than `small` texels take the surrounding tone. Lines and rims are longer and stay"""
    r = range(-2, 3); N = np.stack([np.where(np.roll(on, (y, x), (0, 1)), np.roll(q, (y, x), (0, 1)), q) for y in r for x in r]); med = np.sort(N, 0)[12]; hot = on & (q >= med + 2); lab = np.where(hot, np.arange(q.size).reshape(q.shape) + 1, 0)
    while True:
        new = lab
        for d in ((0, 1), (0, -1), (1, 0), (-1, 0), (1, 1), (1, -1), (-1, 1), (-1, -1)): new = np.where(hot, np.maximum(new, np.roll(lab, d, (0, 1))), 0)
        new = np.where(hot, np.maximum(new, new.ravel()[np.maximum(new - 1, 0)]), 0)                # a label is the number of a texel in the same spot: jump, instead of walking along the lines
        if (new == lab).all(): break
        lab = new
    return np.where(hot & (np.bincount(lab.ravel(), minlength=q.size + 1)[lab] < small), med, q)
def form_light(n):
    """painted light for bare shapes: from above and the viewer's left, for the front and for the back. n: normals, z up, facing -y"""
    n = n / np.maximum(np.linalg.norm(n, axis=-1, keepdims=True), 1e-6); a = [np.maximum(n @ (np.array(v, np.float32) / np.linalg.norm(v)), 0) for v in ((-.45, -.62, .64), (.45, .62, .64))]; return np.clip(.12 + 1.02 * np.maximum(*a) ** 1.4, 0, 1)
def spread(uv, val, n):
    """rasterises per-corner values of uv triangles (k, 3, 2) into an n x n image. Returns image and coverage"""
    T = uv * n; img, on = np.zeros((n * n, val.shape[-1]), np.float32), np.zeros(n * n, bool); L = np.clip(np.ceil(np.linalg.norm(T - np.roll(T, 1, 1), axis=2).max(1) * 1.7).astype(int), 1, 400)
    for q in np.unique(L):
        i, j = np.meshgrid(np.arange(q + 1), np.arange(q + 1), indexing='ij'); ok = i + j <= q; b, c = (i[ok] / q)[None, :, None].astype(np.float32), (j[ok] / q)[None, :, None].astype(np.float32); k = np.where(L == q)[0]; f = lambda X: X[k, 0, None] * (1 - b - c) + X[k, 1, None] * b + X[k, 2, None] * c
        X = np.clip(f(T), 0, n - 1).astype(int); at = (X[..., 1] * n + X[..., 0]).ravel(); img[at] = f(val).reshape(-1, val.shape[-1]); on[at] = True
    return img.reshape(n, n, -1), on.reshape(n, n)

def paint(base, orm, mask, size, cls=None, light=None, edge=None, normal=None, kind='steel', tile=False, dither=.16):
    """base linear rgb, orm, mask: (n, n, ..) arrays, row 0 at the bottom. cls (n, n) class numbers, light 0..1 painted form light, edge metres to the border, normal tangent space. Returns sRGB (size, size, 3)"""
    k = max(base.shape[0] // size, 1); w = mask.astype(np.float32); L = lum(base[..., :3]); C = np.full(L.shape, cls_id(kind)) if cls is None else cls.astype(int); wrap = (tile, tile)
    if cls is None and kind in ('steel', 'dark', 'iron', 'auto'):                                # guess: warm metal is gold, brown non-metal is leather, saturated red is cloth
        r, g, b = [blur(base[..., i], 2.0, wrap) for i in range(3)]; warm = (r - b) / np.maximum(r + b, 1e-4); metal = blur(orm[..., 2], 2.0, wrap) > .5; sheet = metal & (warm < .3); C = np.where(metal, cls_id('dark' if kind == 'auto' and sheet.any() and np.median(L[sheet & (mask > 0)]) < .11 else 'steel'), cls_id('cloth_black'))
        C = np.where(metal & (warm > .36) & (r > .12), cls_id('gold'), C); C = np.where(~metal & (warm > .30) & (r > .015) & (orm[..., 0] > .3), cls_id('leather'), C); C = np.where(~metal & (r > .06) & (r > 4 * g), cls_id('cloth_red'), C)
    if not w.any(): return np.zeros((base.shape[0] // k,) * 2 + (3,), np.float32)
    guess = cls is None and not tile; ident = vote(C, k, w, len(CLASSES), {cls_id('gold'): 1.1} if guess else None); lo, cov = shrink(np.log(np.maximum(L, 2e-3)), k, w); lo = lo[..., 0]; occ = shrink(orm[..., :1], k, w)[0][..., 0]; on = cov > .02; v = np.full(lo.shape, .5, np.float32); lo = np.where(on, lo, np.median(lo[on]) if on.any() else 0)
    soft, gold, calm = [np.isin(ident, q) for q in (SOFT, YELLOW, CALM)]; near, wide = blur(lo, .9, wrap), blur(lo, 3.2, wrap); line = lo - wide; tone = np.where(soft, blur(lo, 1.3, wrap), near * .4 + wide * .6 if guess else near)
    for i in np.unique(ident[on]):                                                              # every class uses its whole ramp
        m = on & (ident == i)
        if m.sum() < 6: continue
        a, md, b = np.percentile(tone[m], [8, 50, 92]); x = tone[m]; v[m] = .5 + .5 * np.clip(np.where(x < md, (x - md) / max(md - a, .25), (x - md) / max(b - md, .25)), -1, 1)
    plate = ~soft & ~calm; form = .5 if light is None else shrink(light, k, w)[0][..., 0]; v = np.where(plate, .05 + (.27 * v + .38 * form if guess else .36 * v + .32 * form), np.where(soft, .04 + np.where(ident == cls_id('cloth_black'), .50, .74) * v + .16 * form, .16 + .44 * v + .22 * form)); v = np.where(gold, v * .52 + .40, v)
    if guess: part = shrink((C == cls_id('gold')).astype(np.float32)[..., None], k, w)[0][..., 0]; v = np.where(gold, v * np.clip((part - .25) / .60, .25, 1), v)                        # a gilded line that covers half a texel is painted in dark gold, as a pixel artist would       # plates: clean shapes, little pattern
    if normal is not None: n = shrink(normal, k, w)[0]; v = v + np.clip((n[..., 1] - n[..., 0]) * .55, -.16, .20) * np.where(soft, .9, 1)                                         # dents, rivets and folds: light from the upper left
    v = v - np.where(gold, .22, .50) * np.clip(.62 - occ, 0, 1); v = np.where(plate & (line > .38), np.maximum(v, .84), v); v = np.where(plate & (line < -.45), v * .50, v)                              # bright worn edges, dark gaps
    if edge is not None:                                                                         # bright line on the border, dark one behind it
        e = shrink(np.clip(edge, -.01, .05), k, w)[0][..., 0]; d = np.abs(np.diff(e, axis=1)); close = on[:, 1:] & on[:, :-1] & (e[:, 1:] < .03) & (e[:, :-1] < .03); t = float(np.clip(np.median(d[close]) * 1.4, .003, .012)) if close.any() else .006; v = np.where(on & (e < t * .7), np.maximum(v, .82), v); v = np.where(on & ~gold & (e >= t * .7) & (e < t * 1.7), v * .60, v)
    yy, xx = np.indices(v.shape); q = np.clip(np.round(np.clip(v, 0, 1) * 5 + BAYER[yy % 4, xx % 4] * dither), 0, 5).astype(int); q = tidy(q, on, ident); R = np.stack([RAMP[c] for c in CLASSES]); img = R[ident, q]
    if not tile: img, m = grow(img, on.astype(np.float32), 4); img[m == 0] = R[cls_id(kind)][1]
    return img

def save(name, img): p = os.path.join(OUT, name + '.png'); png(p, img[::-1]); return p
def make(id, done, man, final, log):
    """called by bake.py. done: set name -> result of bake_set (with arrays in 'np')"""
    n = []
    for mat, d in man['materials'].items():
        s = next((k for k in sorted(done, key=len, reverse=True) if mat == f'{id}_{k}' or mat.startswith(f'{id}_{k}_')), None); r = done.get(s, {})
        if d.get('tile') == 'mail': save(mat, mail_tile()); n.append(mat); continue
        if 'np' not in r: continue
        a = r['np']; size = min(256 if s == 'plate' else 128, r['res']); fit = lambda x: x if x.shape[0] == r['res'] else np.repeat(np.repeat(x, r['res'] // x.shape[0], 0), r['res'] // x.shape[0], 1); img = paint(a['base'], a['orm'], a['mask'], size, *[fit(a[q]) if q in a else None for q in ('cls', 'light', 'edge')], a['normal'])
        if r.get('alpha'): al, _ = shrink(a['base'][..., 3:], a['base'].shape[0] // size); img = np.concatenate([img, (al > .5).astype(np.float32)], -1)
        save(mat, img); n.append(mat)
    log('retro textures:', ', '.join(n))
def mail_tile(size=32):
    """rings big enough to read as mail at 240 lines: one tile of 4 x 4 links"""
    y, x = np.mgrid[0:size, 0:size].astype(np.float32); p = size / 4; v = np.full((size, size), .16, np.float32)
    for r in range(-1, 6):
        for c in range(-1, 6):
            cx, cy = (c + .5 * (r % 2)) * p, r * p; d = np.hypot((x - cx + .01), (y - cy + .01) * (1.15)) / (p * .56); a = np.arctan2(y - cy, x - cx); m = (d > .55) & (d < 1.12); v[m] = np.clip(.52 - .26 * np.sin(a[m] + .5), .22, .84)
    q = np.clip((v * 5).round(), 0, 5).astype(int); return RAMP['mail'][q]

if __name__ == '__main__':                                                                      # called by retro.mjs: jobs.json = [{name, kind, tile, alpha, size, w, h, base, orm, normal}], raw 8 bit RGBA files
    import json; lin = lambda c: np.where(c <= .04045, c / 12.92, ((c + .055) / 1.055) ** 2.4)
    for j in json.load(open(sys.argv[1])):
        load = lambda k: np.fromfile(j[k], np.uint8).reshape(j['h'], j['w'], 4)[::-1].astype(np.float32) / 255 if j.get(k) else None
        b, o, n = load('base'), load('orm'), load('normal'); o = np.ones_like(b) * (1, .8, 0, 1) if o is None else o; n = None if n is None else n[..., :3] * 2 - 1; k = max(j['w'], j['h']) // j['size']
        if j['w'] != j['h']: side = max(j['w'], j['h']); pad = lambda a: None if a is None else np.pad(a, ((0, side - j['h']), (0, side - j['w']), (0, 0)), 'edge'); b, o, n = pad(b), pad(o), pad(n)
        m = np.ones(b.shape[:2]) if not j['alpha'] else (b[..., 3] > .5) * 1.0; light = None
        if j.get('uv') and j['w'] == j['h']:                                                      # glTF is y up, facing +z, v down
            t = np.fromfile(j['uv'], np.float32).reshape(-1, 3, 2) * (1, -1) + (0, 1); nr = np.fromfile(j['nrm'], np.float32).reshape(-1, 3, 3)[..., [0, 2, 1]] * (1, -1, 1); r_ = min(b.shape[0], 1024); g, on = spread(t.astype(np.float32), nr.astype(np.float32), r_); light = np.where(on, form_light(g), .5); f = b.shape[0] // r_; light = np.repeat(np.repeat(light, f, 0), f, 1); on = np.repeat(np.repeat(on, f, 0), f, 1); m = m * on if on.mean() > .05 else m
        img = paint(lin(b[..., :3]), o, m, b.shape[0] // max(k, 1), light=light, normal=n, kind=j['kind'], tile=j['tile'])
        if j['kind'] == 'mail': img = mail_tile()
        elif j['w'] != j['h']: img = img[:j['h'] // k, :j['w'] // k]
        if j['alpha']: al, _ = shrink(b[..., 3:], k); al = (al[:img.shape[0], :img.shape[1]] > .5).astype(np.float32); img = np.concatenate([img, al], -1)
        print('  retro', save(j['name'], img).split('/')[-1], 'x'.join(map(str, img.shape[1::-1])), 'from', j['kind'])
