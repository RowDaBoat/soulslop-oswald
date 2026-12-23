"""REPAINT: the knight's own version of the sword and shield textures. Geometry and atlas stay those of art/weapons (rack.py), the source pictures there are only read.

shield  worn heraldic tower instead of a flat one, the row of equal cuts replaced by four long blows and one patch of fine scratches, primer less like lace
sword   the whole fuller glows softly around the runes, fine grinding marks across the bevels instead of coarse stripes, flats a little rougher so that they do not turn into a black mirror

python3 art/knight/repaint.py OUT_DIR [shield] [sword]   (needs PIL)      or  run(OUT_DIR) inside Blender. All pictures: rows from the top."""
import os, sys, math, json, zlib
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); TEX = os.path.join(HERE, '..', 'weapons', 'tex'); F = np.float32
def load(p):
    try: from PIL import Image; return np.asarray(Image.open(p).convert('RGB'), F) / 255
    except ImportError:
        import bpy; im = bpy.data.images.load(p); im.colorspace_settings.name = 'Non-Color'; w, h = im.size; a = np.empty(w * h * im.channels, F); im.pixels.foreach_get(a); a = a.reshape(h, w, -1)[::-1, :, :3].copy(); bpy.data.images.remove(im); return a
def save(p, a):
    a = np.clip(a, 0, 1)
    try: from PIL import Image; Image.fromarray((a * 255 + .5).astype(np.uint8)).save(p)
    except ImportError: from detail import png; png(p, a.astype(F))
lin = lambda c: np.where(c <= .04045, c / 12.92, ((c + .055) / 1.055) ** 2.4).astype(F); enc = lambda c: np.where(c <= .0031308, c * 12.92, 1.055 * np.maximum(c, 1e-9) ** (1 / 2.4) - .055).astype(F)
def sm(e0, e1, x): t = np.clip((x - e0) / (e1 - e0), 0, 1); return t * t * (3 - 2 * t)
def mix(a, b, t): t = np.asarray(t, F); return a + (np.asarray(b, F) - a) * (t[..., None] if np.ndim(a) == 3 and np.ndim(t) == 2 else t)
def noise(shape, cell, seed=0, oct=4, gain=.55):
    """smooth noise in pixels, about -1..1. cell = (rows, cols) of one bump"""
    cy, cx = cell if np.ndim(cell) else (cell, cell); r, amp, out, tot = np.random.RandomState(seed), 1., np.zeros(shape, F), 0.
    for _ in range(oct):
        ny, nx = int(shape[0] / cy) + 3, int(shape[1] / cx) + 3; g = r.uniform(-1, 1, (ny, nx)).astype(F); y, x = np.arange(shape[0]) / cy + r.rand(), np.arange(shape[1]) / cx + r.rand(); i, j = y.astype(int), x.astype(int); u, v = [(q - np.floor(q)) for q in (y, x)]; u, v = u * u * (3 - 2 * u), v * v * (3 - 2 * v)
        i1, j1 = np.minimum(i + 1, ny - 1), np.minimum(j + 1, nx - 1); i, j = np.minimum(i, ny - 1), np.minimum(j, nx - 1); a = g[i] * (1 - u)[:, None] + g[i1] * u[:, None]; out += amp * (a[:, j] * (1 - v) + a[:, j1] * v); tot += amp * .58; amp *= gain; cy, cx = max(cy / 2, 1), max(cx / 2, 1)
    return out / tot
def blur(a, s, ax=(0, 1)):
    k = np.exp(-.5 * (np.arange(-int(3 * s + 1), int(3 * s + 2)) / s) ** 2).astype(F); k /= k.sum()
    for x in ax:
        n = len(k) // 2; p = np.pad(a, [(n, n) if i == x else (0, 0) for i in range(a.ndim)], mode='edge'); c = np.cumsum(np.concatenate([np.zeros_like(np.take(p, [0], x)), p], x), x) if False else None
        out = np.zeros_like(a)
        for i, w in enumerate(k): out += w * np.take(p, np.arange(i, i + a.shape[x]), x)
        a = out
    return a
def seg(X, Y, p, q):
    """distance to a segment, position along it 0..1, side"""
    d = np.array(q, float) - p; L = math.hypot(*d); d /= L; ex, ey = X - p[0], Y - p[1]; u = (ex * d[0] + ey * d[1]) / L; v = -ex * d[1] + ey * d[0]; return u, v, L
def poly(X, Y, P):
    """signed distance to a polygon, negative inside"""
    P = np.asarray(P, float); d, ins = np.full(X.shape, 9., F), np.zeros(X.shape, bool)
    for a, b in zip(P, np.roll(P, -1, 0)):
        e = b - a; t = np.clip(((X - a[0]) * e[0] + (Y - a[1]) * e[1]) / (e @ e), 0, 1); d = np.minimum(d, np.hypot(X - a[0] - t * e[0], Y - a[1] - t * e[1])); k = (a[1] > Y) != (b[1] > Y); ins ^= k & (X < (b[0] - a[0]) * (Y - a[1]) / (b[1] - a[1] + 1e-12) + a[0])
    return np.where(ins, -d, d)

# ---------------------------------------------------------------------------------------------------------------- shield
TOWER = [(-.068, -.392), (.068, -.392), (.062, -.373), (.050, -.364), (.047, -.250), (.036, -.241), (.030, -.224), (.019, -.229), (.012, -.206), (.003, -.211), (-.003, -.184), (-.011, -.178), (-.013, -.151), (-.018, -.124), (-.031, -.121), (-.032, -.137), (-.042, -.137), (-.043, -.120), (-.058, -.120), (-.059, -.158), (-.049, -.171), (-.050, -.364), (-.062, -.373)]
STONES = [[(.024, -.196), (.036, -.190), (.033, -.178), (.022, -.182)], [(.044, -.176), (.053, -.181), (.057, -.171), (.048, -.166)], [(.050, -.218), (.059, -.214), (.056, -.204), (.047, -.207)]]
DOOR = [(-.0145, -.372), (.0145, -.372), (.0145, -.335), (.0110, -.319), (.0, -.303), (-.0110, -.319), (-.0145, -.335)]
OLD = [(-.205, .205, -.062, .066, .006, .0017), (.060, .226, .198, .084, -.006, .0019), (-.165, -.050, .058, -.188, .009, .0016), (.166, -.012, .100, -.104, .003, .0013), (-.196, -.112, -.112, -.160, .002, .0011), (.026, -.324, .104, -.262, -.003, .0013), (-.232, .114, -.164, .094, .001, .0010), (.084, .254, .132, .234, 0, .0010), (-.098, -.272, -.028, -.338, .003, .0012), (.128, -.176, .186, -.196, 0, .0009), (-.040, .228, .010, .196, .001, .0009)]
#        from the rim (upper right) into a ray of the sun, flat across the head of the tower, steep down from the left rim, chop into the tower's side
# from, to, half width, bend, where on its way the blade struck, depth of the dent there. No two alike: 160, 85, 60 and 45 mm long, 5 to 1.6 mm wide
BLOWS = [((-.226, -.060), (-.076, -.112), .0025, .006, .22, .0020), ((.214, .232), (.160, .166), .0030, -.002, .45, .0024), ((-.252, .150), (-.222, .098), .0014, .002, .30, .0012), ((.120, -.214), (.096, -.253), .0008, -.001, .50, .0008)]
def shield(out):
    B, O, N = lin(load(os.path.join(TEX, 'shield_base.png'))), load(os.path.join(TEX, 'shield_orm.png')), load(os.path.join(TEX, 'shield_normal.png')); K = B.shape[0] / 2048; PX = 1766. * K; y0, y1, x0, x1 = [int(v * K) for v in (575, 2048, 0, 1068)]; b, o, n = B[y0:y1, x0:x1].copy(), O[y0:y1, x0:x1].copy(), N[y0:y1, x0:x1].copy(); sh = b.shape[:2]; yy, xx = np.indices(sh).astype(F); X, Y = (xx + x0 - 542 * K) / PX, (1135 * K - yy - y0) / PX; mm = PX / 1000
    face = (o[..., 1] > .30) & (o[..., 1] < .97) & (o[..., 2] < .2) | (o[..., 2] > .5) & (b.max(-1) > .02); face = blur(face.astype(F), 2 * K) > .35; open_ = sm(.35, .8, o[..., 0])                  # the painted sheet, not the strip under the iron rim
    n1, n2, n3 = noise(sh, 56 * mm, 3, 5), noise(sh, 10.5 * mm, 4, 5, .62), noise(sh, 2.4 * mm, 5, 3); brush = noise(sh, (60 * mm, 2.2 * mm), 6, 3); brush2 = noise(sh, (26 * mm, 1.3 * mm), 7, 2); lum = b @ np.array([.2126, .7152, .0722], F)
    # ---- old cuts out: filled from the ground beside them
    for a, c_, e, f, bend, w in OLD:
        u, v, L = seg(X, Y, (a, c_), (e, f)); v = v - bend * 4 * u * (1 - u); mid = (u > .3) & (u < .7); off = np.arange(-.006, .0061, .0005); v = v - off[int(np.argmax([lum[mid & (np.abs(v - z) < .0004)].mean() for z in off]))]; k = sm(3.6, 2.4, np.abs(v) / w) * (u > -.03) * (u < 1.03); d = np.array([e - a, f - c_]) / L; sx, sy = int(round(-d[1] * w * 6.5 * PX)), int(round(-d[0] * w * 6.5 * PX))
        for q in (b, o, n): q[:] = mix(q, np.roll(q, (sy, sx), (0, 1)), k)
    lum = b @ np.array([.2126, .7152, .0722], F); rb = b[..., 0] / np.maximum(b[..., 2], 1e-4); bare = o[..., 2] > .5; prim = face & ~bare & (rb > 1.25) & (rb < 2.4) & (lum > .055); b = mix(b, np.stack([lum * .62, lum * .50, lum * .36], -1), blur(prim.astype(F), .7) * .85)                    # primer: umber instead of cream lace
    red = face & ~bare & ~prim & (rb > 3); b = mix(b, b * np.stack([1 + .16 * brush, 1 + .22 * brush, 1 + .22 * brush], -1), red * 1.)
    # ---- tower: opaque lead white, brushed on by hand, in part gone
    h1, h2 = noise(sh, 9 * mm, 21, 3) * .0011, noise(sh, 3 * mm, 22, 3) * .0006; tw = np.minimum(poly(X, Y, TOWER), np.min([poly(X, Y, s) for s in STONES], 0)) + h1 + h2; door = poly(X, Y, DOOR) + h2 * 1.2; slit = np.minimum(np.maximum(np.abs(X + .022) - .0024, np.abs(Y + .262) - .0165), np.maximum(np.abs(X + .022) - .0078, np.abs(Y + .259) - .0021)); slit = np.minimum(slit, np.maximum(np.abs(X - .024) - .0022, np.abs(Y + .292) - .0110)) + h2
    zone = sm(.0050, .0036, np.minimum(tw, np.min([poly(X, Y, s) for s in STONES], 0))); grd = np.array([.098, .0125, .0125], F) * (1 + .34 * n1 + .16 * n2 + .20 * brush)[..., None]; iron = np.array([.074, .078, .088], F) * (1 + .42 * noise(sh, 7 * mm, 31, 4) + .26 * n3)[..., None]; iron = mix(iron, np.array([.105, .048, .024], F) * (1 + .3 * n3)[..., None], sm(.12, .75, noise(sh, 12 * mm, 32, 4)) * .55); umber = np.array([.120, .086, .056], F) * (1 + .3 * n2)[..., None]
    lose = 1.00 * noise(sh, 30 * mm, 41, 5, .60) + .50 * noise(sh, 6 * mm, 42, 4, .6) + .16 * n3 + .34 * sm(-.0060, .0, tw) + .22 * sm(-.02, .055, X) * sm(-.23, -.36, Y); inside = tw < 0; cut_ = float(np.quantile(lose[inside], .735)); gone = sm(cut_ - .035, cut_ + .035, lose); edge = sm(cut_ - .16, cut_ - .02, lose) * (1 - gone)
    course = (Y + .40 + .0026 * noise(sh, (14 * mm, 40 * mm), 23, 3)) / .0172; row = np.floor(course); fr = course % 1; jit = (np.sin(row * 12.9898) * 43758.5453) % 1; mv = (X + jit * .031 + .0014 * noise(sh, 12 * mm, 24, 2)) / (.021 + .010 * ((jit * 7.1) % 1)); col = np.floor(mv); mv = mv % 1; mort = np.minimum(np.minimum(fr, 1 - fr) * .0172, np.minimum(mv, 1 - mv) * .024); tone = (np.sin(row * 7.13 + col * 3.71) * 1000) % 1
    bone = np.array([.335, .264, .156], F) * (1 + .15 * n1 + .15 * brush + .13 * brush2 + .10 * n2 + (tone - .5) * .20 - .36 * sm(-.012, .050, X) + .08 * sm(-.02, -.05, X) - .22 * sm(-.27, -.40, Y))[..., None]; stain = sm(.05, .8, noise(sh, (90 * mm, 8 * mm), 25, 4)); bone = mix(bone, bone * np.array([.62, .50, .38], F), stain * .55)
    line = sm(.0007, .0001, mort - .0002 * n2) * sm(-.22, .30, noise(sh, 13 * mm, 26, 3)) * .55; rim_ = sm(.0010, .0004, np.abs(tw + .0004) - .0007 * noise(sh, 16 * mm, 27, 3)) * sm(-.42, -.10, noise(sh, 20 * mm, 28, 3)); ink = np.maximum(np.maximum(line, sm(.0005, -.0005, door) * (.97 - .22 * sm(.2, .8, n2))), np.maximum(sm(.0005, -.0005, slit) * .92, rim_ * .85)); body = sm(.0005, -.0005, tw)
    paint = mix(grd, mix(bone, np.array([.024, .015, .010], F), ink), np.maximum(body, rim_ * .85)); worn = mix(iron, umber, sm(.10, -.02, lose - cut_) * .9); c = mix(paint, worn, gone); c = mix(c, umber * 1.05, edge * .55); b = mix(b, c, zone); met = gone * sm(-.02, .10, lose - cut_)
    o[..., 1] = mix(o[..., 1], np.clip(mix(.60 + .10 * n2 - .05 * brush, .46 + .12 * n3, met), .3, .9), zone); o[..., 2] = mix(o[..., 2], met, zone)
    # ---- heights of what was painted now: edges of the paint film, brush, courses. Old relief of the tower goes away with its hard outline
    hgt = ((1 - gone) * .00022 * np.maximum(body, .55) + body * (1 - gone) * (.00005 * brush + .00005 * brush2) - ink * (1 - gone) * .00010) * zone; n = mix(n, np.array([.5, .5, 1], F), zone * .8)
    # ---- blows
    r = np.random.RandomState(8); dist = noise(sh, 16 * mm, 51, 3)
    for i, (p, q, w, bend, at, deep) in enumerate(BLOWS):
        u, v, L = seg(X, Y, p, q); v = v - bend * 4 * u * (1 - u) + .0010 * noise(sh, 22 * mm, 60 + i, 3) + .00035 * n2; on = (u > 0) & (u < 1); prof = np.clip(np.minimum(u / max(at, .08), (1 - u) / (1.02 - at)), 0, 1) ** .85 * (.86 + .22 * noise(sh, 24 * mm, 70 + i, 2)); shine = sm(-.12, .12, noise(sh, 20 * mm, 110 + i, 3) + .25 * np.exp(-((u - at) / .22) ** 2) - .06); W = np.maximum(w * prof, 1e-5) * on + 1e-6 * ~on; a = np.abs(v) / W
        g = np.clip(1 - a, 0, 1) * on; lip = np.exp(-((v / W - 1.30) / .40) ** 2) * on; tear = sm(.0, .30, (1.9 + 2.6 * noise(sh, 7 * mm, 80 + i, 4) + 1.4 * n3 + 1.6 * (v > 0) - a) * .35) * on * (u > .01); flank = sm(.0, .30, (3.0 + 3.2 * noise(sh, 9 * mm, 90 + i, 4) + 1.6 * (v > 0) - a) * .3) * on
        k = flank * face; b = mix(b, umber * 1.15, k * .9); o[..., 2] = mix(o[..., 2], 0 * k, k); o[..., 1] = mix(o[..., 1], .74 + 0 * k, k); k = tear * face; b = mix(b, iron * 1.05, k); o[..., 2] = mix(o[..., 2], 1 + 0 * k, k); o[..., 1] = mix(o[..., 1], .44 + .10 * n3, k); hgt -= (flank * .00010 + tear * .00012) * face
        steel = np.array([.40, .405, .42], F) * (1 + .22 * noise(sh, (3 * mm, 3 * mm), 95 + i, 3))[..., None]; k = np.clip(sm(.05, .30, g) * .9 * shine + lip * .55 * sm(-.3, .3, dist) * shine * (v > 0), 0, 1) * face; b = mix(b, steel, k); o[..., 2] = mix(o[..., 2], 1 + 0 * k, k); o[..., 1] = mix(o[..., 1], .30 + .08 * n3, k); k = np.maximum(sm(.62, .98, g), sm(.10, .45, g) * (1 - shine) * .9) * face; b = mix(b, np.array([.036, .024, .017], F), k * .86); o[..., 1] = mix(o[..., 1], .7 + 0 * k, k); o[..., 0] *= 1 - .45 * k; hgt += (-g * .00150 + lip * .00055 * (v > 0) + lip * .00012 * (v <= 0) - deep * np.exp(-((u - at) * L / .014) ** 2 - (v / .010) ** 2)) * face
    # ---- one patch of fine scratches near the upper right edge, a few strays
    fine = np.zeros(sh, F); T = [(np.array([.178, .150]) + r.randn(2) * [.030, .042], 62 + r.randn() * 13, .016 + .040 * r.rand(), .00026 + .00026 * r.rand()) for _ in range(34)] + [(np.array([r.uniform(-.2, .2), r.uniform(-.32, .22)]), r.uniform(0, 180), .014 + .030 * r.rand(), .00026 + .0002 * r.rand()) for _ in range(16)]
    for c_, an, l, w in T: d = np.array([math.cos(math.radians(an)), math.sin(math.radians(an))]); u, v, L = seg(X, Y, c_ - d * l / 2, c_ + d * l / 2); fine = np.maximum(fine, sm(1.5, .4, np.abs(v + (u - .5) ** 2 * .003) / w) * np.clip(4 * u * (1 - u), 0, 1) ** .5 * (u > 0) * (u < 1))
    k = fine * face * .75; b = mix(b, mix(umber * 1.7, np.array([.30, .305, .32], F), sm(.0, .5, dist)), k); o[..., 1] = mix(o[..., 1], .42 + 0 * k, k); hgt -= k * .00016
    # ---- shadow of the rim and the boss stays on top; height -> normal, added to what is there
    hgt = blur(hgt, .8 * K); gx, gy = np.gradient(hgt * PX, axis=1), -np.gradient(hgt * PX, axis=0); t = n * 2 - 1; t = t / np.maximum(np.linalg.norm(t, axis=-1, keepdims=True), 1e-4); s = np.maximum(t[..., 2:], .2); t = np.concatenate([t[..., :1] / s - gx[..., None] * 1.15, t[..., 1:2] / s - gy[..., None] * 1.15, np.ones_like(s)], -1); t /= np.linalg.norm(t, axis=-1, keepdims=True); n = mix(n, t * .5 + .5, face * 1.)
    B[y0:y1, x0:x1], O[y0:y1, x0:x1], N[y0:y1, x0:x1] = b, o, n
    # the planks of the back: the player looks at them for the whole fight, mostly in shadow. Weathered oak instead of near black
    h, w = B.shape[:2]; k = np.s_[int(.485 * h):, int(.570 * w):]; wood = (O[k][..., 2] < .3)[..., None]; B[k] = np.where(wood, B[k] * np.array([2.05, 1.94, 1.80], F), B[k]); O[k] = np.concatenate([.25 + .75 * O[k][..., :1], O[k][..., 1:]], -1)
    f = {k: os.path.join(out, f'shield_{k}.png') for k in ('base', 'orm', 'normal')}; save(f['base'], enc(B)); save(f['orm'], O); save(f['normal'], N); return f

# ----------------------------------------------------------------------------------------------------------------- sword
GLOW = (.21, .26, .50)                                                          # strength of the groove between the runes, of the light round a rune, of the rune itself (times the emission of the material, 4)
FULLER = ((0, .004, .024, .037, .041, .048, .062, .09, .15, .227, .31, .5, .85, .996, 1), (0, .001, .024, .0545, .0644, .0823, .1115, .126, .1412, .1508, .1553, .1632, .1733, .1778, .1778), (.3378, .7597))      # sword_runes atlas: u from the tip (0) to the guard (1), half width of the groove there, its two middles (one per flat), all as shares of the picture
def trace(cost, r0, r1, pull=.35):
    """the row of a thin line in every column between the guides r0(x) and r1(x): cheapest path, moving at most two rows per column"""
    n = cost.shape[1]; rows = np.arange(cost.shape[0])[:, None]; C = np.where((rows >= r0) & (rows <= r1), cost, 9.); acc = C.copy(); back = np.zeros(C.shape, np.int8)
    for x in range(1, n):
        o = np.stack([np.roll(acc[:, x - 1], d) + pull * abs(d) for d in (-2, -1, 0, 1, 2)]); k = o.argmin(0); acc[:, x] += o[k, np.arange(len(k))]; back[:, x] = k - 2
    r = np.empty(n, int); r[-1] = acc[:, -1].argmin()
    for x in range(n - 1, 0, -1): r[x - 1] = r[x] - back[r[x], x]
    return r

def sword(out):
    B, O, N = lin(load(os.path.join(TEX, 'sword_base.png'))), load(os.path.join(TEX, 'sword_orm.png')), load(os.path.join(TEX, 'sword_normal.png')); H, W = B.shape[:2]; y0 = int(.668 * H); b, o, n = B[y0:].copy(), O[y0:].copy(), N[y0:].copy(); sh = b.shape[:2]; K = W / 2048; ok = b.max(-1) > .004; Y3 = np.array([.2126, .7152, .0722], F); l = np.log(np.maximum(b @ Y3, 2e-3))
    # the line where the ground edge begins wandered by several millimetres. It is traced and the paint is moved up or down until it lies on a smooth curve. Four of them: two flats, two edges
    thin = np.where(ok, l - blur(np.where(ok, l, l.max()), 5 * K, (0,)), 0); X = np.arange(W); done = np.zeros(sh[0]); rows = np.arange(sh[0])[:, None].astype(F)
    for side, g in ((-1, ((60, 72), (700, 34), (1300, 29), (1850, 20))), (1, ((60, 88), (700, 124), (1300, 130), (1850, 143))), (-1, ((60, 226), (700, 191), (1300, 184), (1850, 172))), (1, ((60, 243), (700, 278), (1300, 287), (1850, 298)))):
        c = np.interp(X / K, *zip(*g)) * K; j = np.arange(int(62 * K), int(1840 * K)); r = trace(np.clip(thin[:, j], -.6, .3), c[j] - 9 * K, c[j] + 9 * K); f = np.polyval(np.polyfit((j - 950 * K) / (900 * K), r, 5), (X - 950 * K) / (900 * K)); d = np.zeros(W, F); d[j] = blur((r - f[j])[None].astype(F), 1.5 * K, (1,))[0]; d *= sm(62 * K, 110 * K, X) * sm(1840 * K, 1780 * K, X)
        w = np.exp(-((rows - f) / (9 * K)) ** 2) * d; src = np.clip(rows + w, 0, sh[0] - 1); i = np.minimum(src.astype(int), sh[0] - 2); t = (src - i)[..., None]; xi = np.broadcast_to(X, sh); good = ok & ok[i, xi] & ok[i + 1, xi]
        for q in (b, o): q[:] = np.where(good[..., None], q[i, xi] * (1 - t) + q[i + 1, xi] * t, q)
        # the step in the normal map lies on the same line and has to move with it, or the light still breaks along the old course. It stops short of the cutting edge: the facets there belong to the mesh
        out_ = (rows - f) * side; w = np.exp(-((rows - f) / (9 * K)) ** 2) * sm(11.5 * K, 6.5 * K, out_) * np.clip(d, -6 * K, 6 * K); src = np.clip(rows + w, 0, sh[0] - 1); i = np.minimum(src.astype(int), sh[0] - 2); t = (src - i)[..., None]; good = ok & ok[i, xi] & ok[i + 1, xi]; n[:] = np.where(good[..., None], n[i, xi] * (1 - t) + n[i + 1, xi] * t, n)
    # stripes = what changes along the blade but not across it. Nearly all of them go, fine grinding marks of one texel (0.42 mm) come in, at right angles to the edge
    l = np.log(np.maximum(b @ Y3, 2e-3)); steel = ok & (o[..., 2] > .7) & (l > math.log(.10)); w = steel.astype(F); avg = lambda a, s, ax: blur(a * w, s, ax) / np.maximum(blur(w, s, ax), 1e-3); low = avg(l, 4 * K, (0,)); band = low - avg(low, 60 * K, (1,)); r = np.random.RandomState(5); g = blur(r.randn(*sh).astype(F), 9 * K, (0,)); g /= g.std(); g2 = blur(r.randn(*sh).astype(F), 16 * K, (0,)); g2 = blur(g2, 1.3 * K, (1,)); g2 /= g2.std(); wide = noise(sh, (60 * K, 260 * K), 6, 2)
    f = np.exp(np.clip(-.86 * band, -.6, .6) + .034 * g + .016 * g2 + .045 * wide); b = mix(b, b * f[..., None], steel * 1.); rb = o[..., 1]; low = avg(rb, 4 * K, (0,)); rg = low - avg(low, 60 * K, (1,)); o[..., 1] = mix(rb, np.clip(np.maximum(rb - .86 * rg, .20) * .72 + .165 + .016 * g + .010 * g2 + .024 * wide, .27, .8), steel * 1.)
    b = mix(b, b * np.array([.79, .97, 1.19], F), steel * .9)                      # pale blue steel: his is the only cold blade in the room
    B[y0:], O[y0:], N[y0:] = b, o, n; f = {k: os.path.join(out, f'sword_{k}.png') for k in ('base', 'orm', 'normal')}; save(f['base'], enc(B)); save(f['orm'], O); save(f['normal'], N)
    # fuller: light lies in the groove. Runes are the source, between them it is a dim glow, pale in the middle, bluer to the sides. It dies away over the last 120 mm towards the tip and 30 mm before the guard
    E, R = lin(load(os.path.join(TEX, 'sword_runes_emit.png'))), lin(load(os.path.join(TEX, 'sword_runes_base.png'))); h, w_ = E.shape[:2]; x = (np.arange(w_) + .5) / w_; v = (np.arange(h) + .5)[:, None] / h; half = np.maximum(np.interp(x, *FULLER[:2]), 1e-4); c = np.clip(1 - np.min([np.abs(v - m) for m in FULLER[2]], 0) / half, 0, 1); on = sm(0, .222, x) ** 1.3 * sm(.996, .938, x); mask = R.max(-1) > .004
    rune = sm(.055, .16, E[..., 2]) * (c > .02); power = np.clip(E[..., 2] / .75, 0, 1); flow = 1 + .22 * noise((h, w_), (h, 110 * K), 11, 3); body = GLOW[0] * sm(0, 1, c) ** 1.15 * flow; halo = GLOW[1] * blur(rune * power, 9 * K) * sm(0, .55, c); src = GLOW[2] * blur(rune * (.55 + .45 * power), .7 * K); core = np.array([.27, .66, 1.0], F); side = np.array([.06, .34, 1.0], F)
    E = (mix(np.broadcast_to(side, (h, w_, 3)), core, sm(.15, .95, c)) * (body + halo)[..., None] + np.array([.50, .83, 1.0], F) * src[..., None]) * (on * mask)[..., None]; f['emit'] = os.path.join(out, 'sword_runes_emit.png'); save(f['emit'], enc(np.clip(E, 0, 1))); return f

def iron_dirt(im, metal, tone=(.97, .98, 1.08)):
    """The renderer takes the hue out of everything of the knight that is metal (retroCharacter in src/render/materials/retro.ts). Dirt in grooves and small chips are not metal to it and kept the blue of the steel ramp, as bright lines round grey plates.
    Such texels become dark iron without a hue here. im = colours as in the file, metal = share of bare metal per texel, 0..1, tone = grey before the material's retroTint"""
    l = (im @ np.array([.3, .59, .11], F))[..., None] * .72; l = np.round(l * 20) / 20; k = sm(.85, .50, metal) * sm(1.05, 1.25, im[..., 2] / np.maximum(im[..., 0], 1e-3)); return mix(im, l * np.array(tone, F), k)

def arcade_shield(src, out):
    """the shield at 128 px from its repainted maps. Every big pixel takes ONE material (iron, gold, paint or wood), lonely chips join what lies around them. Tower: pale stone instead of the yellow of the sun"""
    a, o = load(os.path.join(src, 'shield_base.png'))[..., :3], load(os.path.join(src, 'shield_orm.png')); B = np.where(a <= .04045, a / 12.92, ((a + .055) / 1.055) ** 2.4); n = 128; k = B.shape[0] // n; W = np.array([.3, .59, .11], F); L = B @ W; metal = o[..., 2] > .28; r, b = B[..., 0], B[..., 2]
    tower = np.zeros(L.shape, bool); tower[int(.62 * len(L)):int(.92 * len(L)), int(.16 * len(L)):int(.38 * len(L))] = True
    C = np.where(metal, np.where((r > b * 2.1) & (L > .035), 1, 0), np.where((L > .11) & (r < 2.6 * b) & tower, 3, 2)); box = lambda x: x.reshape(n, k, n, k, -1).sum((1, 3)); cnt = np.concatenate([box((C == i).astype(F)) for i in range(4)], -1); col = np.stack([box(np.where((C == i)[..., None], B, 0)) for i in range(4)], 2) / np.maximum(cnt, 1)[..., None]; c = (cnt * np.array([1, 1.6, 1, 1.1], F)).argmax(-1)
    for _ in range(2):                                                         # a chip needs company
        N = np.stack([np.roll(c, (y, x), (0, 1)) for y in (-1, 0, 1) for x in (-1, 0, 1) if y or x]); like = (N == c).sum(0); best = np.stack([(N == i).sum(0) for i in range(4)]).argmax(0); c = np.where((like < 3) & (c != 1) & (np.take_along_axis(cnt, best[..., None], -1)[..., 0] > 0), best, c)
    v = np.take_along_axis(col, c[..., None, None].repeat(3, -1), 2)[:, :, 0]; l = v @ W; ramp = lambda t, S: np.stack([np.interp(t, [q[0] for q in S], [q[1][i] for q in S]) for i in range(3)], -1)
    iron = ramp(l, [(.015, (.018, .022, .10)), (.055, (.042, .062, .235)), (.14, (.105, .165, .47)), (.34, (.26, .40, .82)), (.62, (.72, .84, 1))]); gold = ramp(l, [(.02, (.12, .03, .03)), (.09, (.48, .19, .025)), (.24, (.90, .54, .075)), (.50, (1, .86, .34))]); stone = ramp(l, [(.08, (.10, .075, .14)), (.20, (.26, .22, .29)), (.34, (.46, .41, .44)), (.55, (.72, .67, .64))])
    dark = (np.clip(1 - l / .10, 0, 1) ** 2 * .5)[..., None]; rest = np.clip(l[..., None] + (v - l[..., None]) * 1.55, 0, None) * 1.75 * (1 - dark) + np.array([.045, .020, .085], F) * dark; x = np.choose(c[..., None], [iron, gold, rest, stone]); x = np.clip(x, 0, 1); x = np.where(x <= .0031308, x * 12.92, 1.055 * x ** (1 / 2.4) - .055); x = iron_dirt(x, o[..., 2].reshape(n, k, n, k).mean((1, 3))); p = os.path.join(out, 'shield.png'); save(p, np.round(x * 31) / 31); return p

def arcade(src, out):
    """128 px textures of the 1997 look for sword and shield: cyan blade with a white core only in the fuller"""
    R = os.path.join(HERE, '..', 'weapons', 'retro'); os.makedirs(out, exist_ok=True); L = lambda c: c @ np.array([.21, .72, .07], F); f = []
    def ramp(t, stops): x = np.linspace(0, 1, len(stops)); S = np.array(stops, F) / 255; return np.stack([np.interp(t, x, S[:, i]) for i in range(3)], -1)
    a = load(os.path.join(R, 'sword.png')); h, w = a.shape[:2]; y = np.arange(h)[:, None] / h; bg = np.abs(a - a[0, -1]).sum(-1) < .02; m = (y > .655) & ~bg; t = np.clip((L(a) - .22) / .68, 0, 1); q = np.round(t * 5) / 5; a = np.where(m[..., None], ramp(q, [(10, 18, 84), (12, 40, 128), (14, 76, 172), (20, 116, 208), (34, 158, 236), (70, 200, 255)]), a); p = os.path.join(out, 'sword.png'); save(p, a); f.append(p)
    a = load(os.path.join(R, 'sword_runes.png')); h, w = a.shape[:2]; bg = L(a) < .16; v = np.arange(h) % (h // 2); c = 1 - np.abs(v - (h // 2 - 1) / 2) / (h / 4); q = np.clip(c[:, None] * .9 + (L(a) - np.median(L(a)[~bg])) * 1.2, 0, 1); a = np.where(bg[..., None], a, ramp(np.round(q * 3) / 3, [(60, 170, 235), (120, 230, 255), (205, 248, 255), (255, 255, 255)])); p = os.path.join(out, 'sword_runes.png'); save(p, a); f.append(p); return f + [arcade_shield(src, out)]

def run(out, log=print):
    """returns what replaces the entries of art/weapons in the manifest"""
    os.makedirs(out, exist_ok=True); src = [os.path.join(TEX, f'{n}.png') for n in ('shield_base', 'shield_orm', 'shield_normal', 'sword_base', 'sword_orm', 'sword_normal', 'sword_runes_base', 'sword_runes_emit')] + [os.path.abspath(__file__)]; key = '%08x' % zlib.crc32(repr([(p, os.path.getsize(p), os.path.getmtime(p)) for p in src]).encode()); mark = os.path.join(out, 'repaint.json')
    if os.path.exists(mark):
        j = json.load(open(mark))
        if j['key'] == key and all(os.path.exists(p) for v in j['files'].values() for p in v.values()) and all(os.path.exists(os.path.join(HERE, 'retro', n)) for n in ('sword.png', 'sword_runes.png', 'shield.png')): return j['files']
    s, w = shield(out), sword(out); arcade(out, os.path.join(HERE, 'retro')); files = dict(shield=s, sword={k: w[k] for k in ('base', 'orm', 'normal')}, sword_runes={'emit': w['emit']}); json.dump(dict(key=key, files=files), open(mark, 'w')); log('sword and shield repainted'); return files

if __name__ == '__main__':
    a = sys.argv[1:]; os.makedirs(a[0], exist_ok=True)
    for n in a[1:] or ('shield', 'sword', 'arcade'): print(dict(shield=shield, sword=sword, arcade=lambda o: arcade(o, os.path.join(HERE, 'retro')))[n](a[0]))
