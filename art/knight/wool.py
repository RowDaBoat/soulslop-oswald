"""WOOL: painted textures for the simulated cloth (cape, tabard). numpy only, no Blender needed:

/Applications/Blender.app/Contents/Resources/5.1/python/bin/python3.13 art/knight/wool.py OUT_FOLDER [size]

Everything is laid out in metres on the cut cloth (the cape is narrow at the top and wide at the hem), so weave, stitches and rips
keep their size. Channels: base (sRGB, alpha = distance to the cut, 0.5 = the edge), orm, normal (OpenGL). Row 0 = pinned top edge.
"""
import os, sys, math
import numpy as np
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'smith'))
from detail import png, blur
srgb = lambda x: np.where(x <= .0031308, x * 12.92, 1.055 * np.maximum(x, 1e-9) ** (1 / 2.4) - .055)
def sm(a, b, x): t = np.clip((x - a) / (b - a + 1e-12), 0, 1); return t * t * (3 - 2 * t)
def mix(a, b, t): return a + (b - a) * t

def noise(x, y, seed):
    """gradient noise, about -1..1"""
    r = np.random.RandomState(seed); g = r.rand(256, 256).astype(np.float32) * 2 * math.pi; gx, gy = np.cos(g), np.sin(g); xi, yi = np.floor(x).astype(int), np.floor(y).astype(int); fx, fy = (x - xi).astype(np.float32), (y - yi).astype(np.float32)
    u, v = fx ** 3 * (fx * (fx * 6 - 15) + 10), fy ** 3 * (fy * (fy * 6 - 15) + 10)
    def c(i, j): a, b = (yi + j) & 255, (xi + i) & 255; return gx[a, b] * (fx - i) + gy[a, b] * (fy - j)
    return ((c(0, 0) * (1 - u) + c(1, 0) * u) * (1 - v) + (c(0, 1) * (1 - u) + c(1, 1) * u) * v) * 1.5
def fbm(x, y, seed, n=4, gain=.55):
    s, a, t = 0, 1., 0
    for i in range(n): s = s + a * noise(x * 2 ** i, y * 2 ** i, seed + i * 7); t += a; a *= gain
    return s / t

def sun(x, y):
    """the device of his order: a rayed sun, a broken tower dark before its disc. (x, y) in units of the outer ray length, y up. signed distance (>0 inside)"""
    r = np.hypot(x, y); a = np.arctan2(x, y); n = 8; near = lambda q: np.abs((q / (2 * math.pi) * n) - np.round(q / (2 * math.pi) * n)) * 2 * math.pi / n * r
    st = np.minimum(np.clip((1.0 - r) / .50, 0, 1) * .094 - near(a), r - .50); wv = np.minimum(np.clip((.84 - r) / .36, 0, 1) * .050 - near(a + math.pi / n + .11 * np.sin((r - .48) * 19)), r - .50); ring = .021 - np.abs(r - .462); disc = .405 - r
    # the tower: battered walls, a projecting gallery with battlements on the side that still stands, the other side broken away in courses, gate, arrow slit, rubble at its foot
    X, Y = -x / 1.13, (y + .02) / 1.13; box = lambda cx, cy, hw, hh, t=0: (lambda c, s: np.minimum(hw - np.abs((X - cx) * c + (Y - cy) * s), hh - np.abs((Y - cy) * c - (X - cx) * s)))(math.cos(math.radians(t)), math.sin(math.radians(t)))
    wall = np.minimum(np.minimum(.118 + .045 * sm(-.12, -.33, Y) - np.abs(X), Y + .345), .165 - Y); gallery = box(0, .176, .160, .030); teeth = np.maximum(np.maximum(box(-.136, .234, .024, .038), box(-.062, .234, .022, .038)), box(.012, .228, .022, .034))
    broken = np.select([X < .036, X < .054, X < .076, X < .097], [.5 - 0 * Y, .172 - Y, .095 - Y, .050 - Y], -.030 - 1.5 * (X - .097) - Y); body = np.minimum(np.maximum(np.maximum(wall, gallery), teeth), np.minimum(broken, 9)); gate = np.minimum(.043 - np.hypot(X, np.maximum(Y + .225, 0)), Y + .5); slit = box(-.040, .035, .0115, .046)
    ground = np.minimum(.25 + .03 * np.sin(X * 30) - np.abs(X), .030 - np.abs(Y + .325) + .010 * np.sin(X * 43)); rubble = np.maximum(np.maximum(box(.190, -.268, .036, .027, 12), box(.243, -.285, .024, .021, -24)), box(.205, -.222, .023, .018, 38))
    tower = np.maximum(np.maximum(np.minimum(np.minimum(body, -gate), -slit), ground), rubble)
    return np.where(r > 1.02, -.05, np.maximum(np.maximum(st, wv), np.maximum(ring, np.minimum(disc, -tower - .004))))

TOWER97 = """
##.##.##.....
##.##.##.....
########.....
########.....
.#######.....
.##.####.....
.##.#####....
.#########...
.#########...
.#########...
.###..####...
####..#####..
####..######.
""".split()
def sun97(x, y, r, H):
    """the same device for the 1997 cape, where a texel is 6 x 9 mm: straight rays, a plain disc, the tower set by hand, texel by texel. x, y = metres from its middle at every texel (seen from behind the picture is mirrored)"""
    q = np.hypot(x, y) / r; a = np.arctan2(x, y); near = lambda b: np.abs((b / (2 * math.pi) * 8) - np.round(b / (2 * math.pi) * 8)) * 2 * math.pi / 8 * q; m = np.maximum(np.minimum(np.maximum(np.clip((1.02 - q) / .50, 0, 1) * .100 - near(a), np.clip((.80 - q) / .30, 0, 1) * .070 - near(a + math.pi / 8)), q - .53), .455 - q) > 0
    i0, j0 = int(np.argmin(np.abs(y[:, 0]))) - 6, x.shape[1] // 2 + 6; t = np.zeros_like(m)
    for i, row in enumerate(TOWER97):
        for j, c in enumerate(row):
            if c == '#': m[i0 + i, j0 - j] = False; t[i0 + i, j0 - j] = True
    return m, t

def strand(d, x, y, p, hw, n=24, reach=.010):
    """one loose thread: a polyline p = [(x, y)...] in metres, half width hw, united with the distance field d (only in the window round it)"""
    p = np.asarray(p, np.float32); r = np.nonzero((y[:, 0] > p[:, 1].min() - reach) & (y[:, 0] < p[:, 1].max() + reach))[0]
    if not len(r): return
    r0, r1 = r[0], r[-1] + 1; m = int((r0 + r1) / 2); c = np.nonzero((x[r0:r1].max(0) > p[:, 0].min() - reach) & (x[r0:r1].min(0) < p[:, 0].max() + reach))[0]
    if not len(c): return
    w = np.s_[r0:r1, c[0]:c[-1] + 1]; X, Y = x[w], y[w]; best = np.full(X.shape, 9., np.float32)
    for (ax, ay), (bx, by) in zip(p[:-1], p[1:]): ex, ey = bx - ax, by - ay; t = np.clip(((X - ax) * ex + (Y - ay) * ey) / (ex * ex + ey * ey + 1e-12), 0, 1); best = np.minimum(best, np.hypot(X - ax - t * ex, Y - ay - t * ey))
    d[w] = np.maximum(d[w], hw - best)

def held(m):
    """the part of the mask m that hangs together with its top row: threads and shreds without any hold fall off"""
    r = np.zeros_like(m); r[0] = m[0]; H = len(m); lab = np.cumsum(np.diff(m.astype(np.int8), axis=1, prepend=0) == 1, axis=1) * m
    for _ in range(12):
        n = r.sum()
        for rows, step in ((range(1, H), -1), (range(H - 2, -1, -1), 1)):
            for i in rows:
                q = r[i + step]; t = (q | np.roll(q, 1) | np.roll(q, -1) | r[i]) & m[i]
                if t.any(): k = np.zeros(lab[i].max() + 1, bool); k[lab[i][t]] = True; k[0] = False; r[i] = k[lab[i]]
        if r.sum() == n: break
    return r

RAMP = .0085                                                                   # alpha crosses 0.5 exactly at the cut and runs over +-8.5 mm: a distance field, so the edge stays smooth close up and keeps its place in every mip level
def garment(name, out, W, H, width, L, seed=3, tears=(), slits=(), device=None, band=.030, hem=.05, form=None, strips=(), colour=((.0385, .0042, .0049), (.1560, .0092, .0067)), small=2, fine_n=1):
    """width(v) = metres across at v = 0..1 (top..hem), L = length in metres. tears from the hem: (u, height v, width m, slant), slits: (u, v, half length m, half width m, angle)
    base is W x H, orm is `small` times smaller, normal `fine_n` times"""
    u, v = np.meshgrid((np.arange(W, dtype=np.float32) + .5) / W, (np.arange(H, dtype=np.float32) + .5) / H); w = width(v).astype(np.float32); x, y = ((u - .5) * w).astype(np.float32), (v * L).astype(np.float32); du, dv = w / W, L / H; R = np.random.RandomState(seed)
    # ---- relief: big folds (modelled in the grid if there is one, the paint only sharpens their valleys), secondary folds between them, soft bagging, drag folds, felt
    wm = float(np.mean(w)); pipe = lambda q: 1 - 2 * np.abs(np.sin(q * math.pi)) ** 1.7                                     # rounded crest at whole numbers, narrow valley between
    if form is None: q = u * max(5.0 * wm, 1.6) + .50 * noise(u * 2.2 + 3, v * 1.4, seed); f1 = -pipe(q + .5) * mix(.55, 1, sm(-.5, .5, noise(q * .9 + 7, v * 1.2, seed + 1))); g1 = sm(.02, .40, v); hf = .0075 * f1 * g1 * mix(.7, 1, v)
    else: f1, g1, sharp = [a.astype(np.float32) for a in form(u, v)]; hf = (.0024 * sharp + .0022 * f1) * g1      # shallow: on the wall of a modelled fold a steep normal turns away from the viewer, and the wall shines as a pale line
    q = u * max(15 * wm, 4) + .75 * noise(u * 4.4, v * 1.5, seed + 2) + .4 * noise(u * 11, v * 2.4, seed + 41); f2 = pipe(q) * sm(-.45, .5, noise(q * .8 + 3, v * 1.9 + 5, seed + 3)); g2 = mix(1.25, .60, sm(.0, .65, v))
    big = fbm(x * 5 + 9, y * 5, seed + 4, 4); q = x * 7.5 + y * 1.3 * np.tanh(x / .11) + 1.2 * noise(x * 2.6, y * 1.5, seed + 5) + .30 * noise(x * 9, y * 4, seed + 42); crease = pipe(q) * sm(.02, .45, noise(x * 2.3 + 4, y * 1.7, seed + 43)) * (1 - .6 * sm(.5, 1, v))
    mid = fbm(x * 26, y * 26, seed + 6, 4); fine = fbm(x * 160, y * 160, seed + 7, 3); grain = noise(x * 700, y * 420, seed + 8)
    nap = noise(x * 60, y * 40, seed + 45); tw = np.sin((x + .5 * y) * 2 * math.pi / .0042 + 1.1 * nap); twill = np.where(np.sin((x * .5 - y) * 2 * math.pi / .0042 + .9 * nap) > -.55, tw, -.35) * sm(-.55, .15, nap * .6 + mid)                    # thick twill, worn smooth in places
    h = hf + .0042 * f2 * g2 * np.minimum(w / wm, 1) ** 1.3 + .0018 * big + .0017 * crease + .00055 * mid + .00022 * fine + .00010 * grain + .00012 * twill
    # ---- cut: distance to the ragged border, metres inside (>0) or gone (<0)
    side = np.minimum(u, 1 - u) * w; ns = fbm(np.where(u < .5, 3.3, 8.8), y * 14, seed + 9, 4); side_d = side - .004 - .010 * np.clip(ns + .15, 0, 1) - .050 * np.clip(ns - .42, 0, 1) * 2
    teeth = fbm(x * 11, 0 * y + 1.7, seed + 10, 4); steps = np.abs(noise(x * 34, 0 * y + .3, seed + 11)); cut = 0 * x; wander = lambda i, V: .020 * noise(V * 9 + i * 3, 0 * V + i, seed + 20 + i) + .006 * noise(V * 44, 0 * V + i, seed + 30 + i)
    tear_line = lambda i, V: tears[i][0] + tears[i][3] * (1 - np.clip((V - (1 - tears[i][1])) / tears[i][1], 0, 1)) + wander(i, V) / np.maximum(w[:, :1], .1)      # place across of tear i at every height
    if strips:                                                                 # between two tears hangs a strip: each ends at its own height, cut at its own slant
        e = [0] + sorted(tu + .010 * noise(np.float32(9. + i * 3), np.float32(0. + i), seed + 20 + i) / width(1.) for i, (tu, *_) in enumerate(tears)) + [1]
        f = [0 * v[:, :1]] + [tear_line(i, v[:, :1]) for i in range(len(tears))] + [0 * v[:, :1] + 1]; cut = sum(np.where((u >= a) & (u < b), c + k * (u - (p + q) / 2) * w, 0) for a, b, p, q, (c, k) in zip(f[:-1], f[1:], e[:-1], e[1:], strips))      # the strips part along the wandering line of the tear. A straight line would leave pieces with an edge like cut with a ruler
    hem_d = (1 - v) * L - hem * np.clip(.55 + 1.25 * teeth, .06, 2) - .014 * steps - np.maximum(cut, 0); d = np.minimum(side_d, hem_d); V = v[:, :1]; wv = w[:, 0]; ties = []
    for i, (tu, tv, tw_, sl) in enumerate(tears):                              # rips from the hem: thin at the top, gaping below
        t = np.clip((V - (1 - tv)) / tv, 0, 1); c = tear_line(i, V); half = tw_ * (.55 * t ** .5 + .45 * t ** 2) * (1 + .5 * noise(V * 21, 0 * V + 5.5 * i, seed + 40 + i)) - .0035 * (1 - t) ** 6; d = np.where(V > 1 - tv, np.minimum(d, np.abs(u - c) * w - half), d)
        for k in np.sort(R.uniform(.04, .72, max(3, int(tv * L / .055)))): j = int((1 - tv + k * tv) * H); a = float(half[j, 0]); ties.append(((float(c[j, 0]) - .5) * wv[j], j * L / H, a))
    for i, (hu, hv, ln, wd, an) in enumerate(slits):                           # long rips along the warp: a lens that gapes a little, ragged lips
        a = math.radians(an); X, Y = (u - hu) * w, (hv - v) * L; p, r = X * math.cos(a) + Y * math.sin(a), Y * math.cos(a) - X * math.sin(a); r = r + 1.1 * wd * noise(p * 1.1 / ln, 0 * p + i * 2.9, seed + 90 + i) + .0016 * noise(p * 160, 0 * p + i, seed + 60 + i); t = np.clip(1 - (p / ln) ** 2, 0, 1)
        z = np.abs(r) - wd * t ** .85 * (1 + .45 * noise(p * 60 + i * 5, np.sign(r) * 2.3, seed + 50 + i)); d = np.minimum(d, np.where(np.abs(p) < ln, z, np.hypot(np.abs(p) - ln, r)))
        for k in R.uniform(-.85, .85, max(2, int(ln / .028))): ties.append(((hu - .5) * float(width(hv)) + k * ln * math.cos(a), hv * L - k * ln * math.sin(a), wd * (1 - k * k) ** .85))
    def edge(un, d): j = min(int(un * W), W - 1); n0 = np.nonzero(d[:, j] > 0)[0]; return (float(x[n0[-1], j]), (n0[-1] + 1) * L / H) if len(n0) else None      # the lowest cloth of a column: the hem, never the lip of a tear
    for un in R.rand(int(5.5 * width(1.) / .10)):                              # small rips: between them the hem hangs in tatters instead of soft waves
        e = edge(un, d)
        if e is None: continue
        xc, y0 = e; hg = .005 + .030 * R.rand() ** 2.2; wd = R.uniform(.0010, .0034); ln = R.normal(0, .16); r0, r1, c0, c1 = max(int((y0 - hg - .010) * H / L), 0), min(int((y0 + .016) * H / L), H), max(int(un * W - .018 / width(1.) * W), 0), min(int(un * W + .018 / width(1.) * W), W); X, Y = x[r0:r1, c0:c1], y[r0:r1, c0:c1]; t = (Y - (y0 - hg)) / hg; a = np.abs(X - xc - ln * (Y - y0) - .0012 * np.sin(Y * 400 + un * 90)); q = np.where(t > 0, a - wd * np.clip(t, 0, 1.4) ** .75, np.hypot(a, np.minimum(t, 0) * hg)); d[r0:r1, c0:c1] = np.minimum(d[r0:r1, c0:c1], q)
    d = d - .0012 + .0034 * np.abs(noise(x * 260, y * 34, seed + 12)) + .0014 * noise(x * 420, y * 90, seed + 13); solid = d.copy()                          # wool fibres stand out of every cut
    for cx_, cy_, a in ties:                                                # threads that still hold across a rip, sagging, or broken with both ends hanging
        s_ = .15 * a + .0015; X = np.linspace(-1, 1, 7); hw = R.uniform(.00045, .00085)
        if a < .011 or R.rand() < .35: strand(d, x, y, np.stack([cx_ + X * (a + .004), cy_ + s_ * (1 - X ** 2) + R.normal(0, .0007, 7)], 1), hw)
        else:
            for sg in ((-1, 1) if R.rand() < .4 else (1,) if R.rand() < .5 else (-1,)): l = R.uniform(.25, .60) * a; q = np.linspace(0, 1, 5); strand(d, x, y, np.stack([cx_ + sg * (a + .003 - q * l), cy_ + R.uniform(-.2, 1.6) * l * q ** 1.4 + .0012 * np.sin(q * 9 + a * 900)], 1), hw)
    for un in R.rand(int(15 * width(1.) / .10)):                               # warp threads hanging out of the hem: thin, curled, most of them short, some in twos
        e = edge(un, solid)
        if e is None: continue
        for _ in range(2 if R.rand() < .25 else 1): l = min(.0045 + R.exponential(.0075), .034); q = np.linspace(0, 1, 8); cu = R.uniform(.0008, .0030); strand(d, x, y, np.stack([e[0] + R.normal(0, .0006) + R.normal(0, .22) * l * q + cu * np.sin(q * R.uniform(1.5, 5.5) + R.uniform(0, 6)) * q, e[1] - .004 + (l + .004) * q * (1 - .10 * R.rand() * q)], 1), R.uniform(.00038, .00072))
    d = np.where(held(d > 0) | (d <= 0), d, -.0015); alpha = np.clip(.5 + d / (2 * RAMP), 0, 1); lip = np.clip(solid, 0, 1)
    # ---- needlework: hem seam, border band, panel seams, device
    s = np.minimum(side, (1 - v) * L); seam = lambda q, w_: np.exp(-(q / w_) ** 2); st = lambda t, p: ((t / p) % 1 > .22).astype(np.float32); along = np.where(side < (1 - v) * L, y, x)
    stitch = np.zeros_like(h); thread = np.zeros_like(h)
    if band: h += .0011 * sm(band + .002, band - .002, s); stitch += seam(s - band + .004, .0011) * st(along, .0085); h -= .0006 * seam(s - band - .001, .0024)
    for pu in ((.27, .73) if wm > .4 else ()): e = (u - pu) * w + .004 * noise(v * 3, 0 * v + pu * 9, seed + 14); h -= .0007 * seam(e, .0030); h += .0003 * seam(e - .006, .006); stitch += .8 * seam(e - .0065, .0010) * st(y, .0090)      # shallow and wide: a sharp groove shines as a pale line in raking light
    t = along / (band or 1) * .5; lz = np.abs((t % 1) - .5) * 2; ac = np.abs((s - band * .47) / (band * .5 or 1)); loz = np.maximum(sm(.10, .03, np.abs(lz + ac * .92 - .74)), np.maximum(sm(.16, .10, np.hypot(lz, ac) - .02), sm(.12, .07, np.hypot(1 - lz, ac)))); lines = sm(.075, .03, np.abs(ac - .82)); orn = np.maximum(loz, lines) * sm(1.0, .96, ac) * (s > .002) if band else 0 * h
    wear = fbm(x * 13, y * 13, seed + 15, 5, .7); thread = orn * sm(-.10, .16, wear + .10 - .5 * sm(.62, 1.0, v)); dev = 0 * h
    if device:
        cx, cy, r = device; m = sun(x / r + 0 * cx, (cy - y) / r); aa = np.maximum(du, dv) / r; dev = sm(-aa * .8, aa * .8, m); edge = np.exp(-(m / .020) ** 2); wd = fbm(x * 9 + 4, y * 9, seed + 16, 5, .72); keep = sm(-.17, .08, wd + .235 + .05 * edge - .07 * sm(.55, 1, f1) * g1 - .04 * sm(-.5, -1, f1) * g1); h += .0010 * dev * keep; h += .0005 * edge * keep; dev_k = dev * keep
        sat = .5 + .5 * np.sin((x * .7 + y * .7) * 2 * math.pi / .0042); thread = np.maximum(thread, dev_k * mix(.62, 1, sat) * mix(.75, 1, edge)); ghost = dev * (1 - keep)
    else: dev_k = ghost = 0 * h
    h += .0010 * stitch
    # ---- colour. The shade in the folds is left to light and shadow: the paint goes down to 0.7 at most, never to black
    lo, hi = [np.array(c, np.float32) for c in colour]; val = np.clip(.47 + .15 * f1 * g1 + .15 * f2 * g2 + .10 * crease + .30 * big + .26 * mid + .20 * fine + .10 * grain + .13 * twill, 0, 1); col = mix(lo, hi, val[..., None])
    fade = np.clip(sm(.55, .0, v) * .40 + .22 * np.clip(f1, 0, 1) * g1 + .20 * np.clip(f2, 0, 1) * np.minimum(g2, 1) + .6 * big, 0, 1) * .42; col = mix(col, np.array([.140, .026, .0155], np.float32) * (.75 + .5 * val[..., None]), fade[..., None])                       # bleached by sun and rain
    deep = sm(.05, -.95, f1) * g1; pit = np.clip((1 - .24 * deep) * (1 - .20 * sm(.1, -1.0, f2) * np.minimum(g2, 1)) * (1 - .12 * sm(.1, -.9, crease)), .70, 1); col = col * pit[..., None]
    mud = sm(.50, 1.06, v + .30 * fbm(x * 7, y * 3, seed + 17, 5, .6) + .06 * f1); sp = fbm(x * 46, y * 20, seed + 18, 5, .68); splash = sm(.12, .75, sp + .95 * sm(.72, 1.06, v) - .34) * (.45 + .55 * sm(-.3, .5, fbm(x * 170, y * 90, seed + 22, 3))); wet = sm(.80, 1.00, v + .16 * noise(x * 9, y * 3, seed + 19) + .05 * noise(x * 40, y * 11, seed + 44)); stain = sm(.10, .46, fbm(x * 3.4 + 20, y * 3.4, seed + 21, 5, .62))
    col = mix(col, np.array([.040, .0150, .0088], np.float32), (mud * .56)[..., None]); col = mix(col, np.array([.062, .030, .018], np.float32) * (.6 + .6 * val[..., None]), (splash * .55 * (1 - .4 * wet))[..., None]); col = col * (1 - .42 * wet)[..., None]; col = mix(col, np.array([.026, .0072, .0068], np.float32), (stain * .50)[..., None])
    own = dev_k if device else 0 * val; gold = mix(np.array([.400, .232, .067], np.float32) * (.55 + .75 * val[..., None]), np.array([.640, .378, .090], np.float32) * (.64 + .56 * val[..., None]), own[..., None])      # the device was sewn on in gold thread and is kept clean: it has to read at ten paces
    gold = mix(gold, np.array([.044, .027, .016], np.float32), (np.clip(mud * .6 + stain * .5 + .22 * (1 - sat if device else 0 * val), 0, .9) * (1 - .66 * own))[..., None]); col = mix(col, gold * mix(1, pit, .5)[..., None], (np.clip(thread * (.90 + .14 * own), 0, .97))[..., None]); col = mix(col, col * np.array([.66, .80, .9], np.float32), (ghost * .55)[..., None]); col = mix(col, np.array([.028, .013, .011], np.float32), (stitch * .55)[..., None])
    rag = sm(.0105, .0010, lip + .0035 * noise(x * 120, y * 60, seed + 46)); comb = .5 + .5 * noise(x * 330, y * 40, seed + 47); col = mix(col, np.array([.030, .0088, .0070], np.float32) * (.70 + .75 * comb[..., None]), (rag * .72 * (1 - .5 * thread))[..., None])          # frayed band along every cut: felted, dark, single fibres
    h += .0026 * np.exp(-(lip / .0045) ** 2) - .0007 * np.exp(-((lip - .0105) / .0035) ** 2) + rag * .00035 * comb                                    # the cut edge rolls up a little
    col = np.maximum(col, np.array([.0245, .0029, .0034], np.float32)) * mix(1, np.clip(.75 + .5 * grain, 0, 2), .35)[..., None]
    rough = np.clip(.98 + .04 * mid - .12 * wet * (1 - splash) - .26 * thread - .17 * own, .45, 1); ao = np.clip(1 - .42 * deep - .22 * sm(.1, -1.0, f2) * np.minimum(g2, 1) - .10 * rag - .10 * sm(.1, -.9, crease), .55, 1)
    # colour bleeds past the cut edge so that mip maps stay clean
    m = (solid > 0).astype(np.float32); c_, w_ = blur(col * m[..., None], 6, (False, False)), blur(m[..., None], 6, (False, False)); col = np.where(m[..., None] > 0, col, np.where(w_ > .01, c_ / np.maximum(w_, .01), lo)); os.makedirs(out, exist_ok=True); f = {}
    low = lambda a, k: a.reshape(H // k, k, W // k, k).mean((1, 3)); hs = low(h, fine_n); gx = np.gradient(hs, axis=1) / (du[::fine_n, ::fine_n] * fine_n); gy = np.gradient(hs, axis=0) / (dv * fine_n); n = np.stack([-gx, gy, np.ones_like(hs)], -1); n[..., :2] *= 1.2; n /= np.linalg.norm(n, axis=-1, keepdims=True)
    for k, a in (('base', np.concatenate([srgb(np.clip(col, 0, 1)), alpha[..., None]], -1)), ('orm', np.stack([low(ao, small), low(rough, small), 0 * low(ao, small)], -1)), ('normal', n * .5 + .5)): f[k] = os.path.join(out, f'{name}_{k}.png'); png(f[k], a)
    # ---- the 1997 look: 128 px, six reds and six golds, folds as hard stripes, the sun big and clean
    k = max(W // 128, 1); hx = lambda s: np.array([[int(q[i:i + 2], 16) / 255 for i in (0, 2, 4)] for q in s.split()]); red, gold_ = hx('16030f 3e0517 7c0a20 b4122a dc2432 fa5650'), hx('4e1a08 924208 cc7c0e f2b41e ffe25c ffffd0')
    q_ = np.clip(.60 + .30 * f1 * g1 + .26 * f2 * np.minimum(g2, 1) + .10 * big - .34 * sm(.55, 1.05, v), 0, .99); clean = sun(x / (device[2] * 1.12), (device[1] - y) / (device[2] * 1.12)) > .004 if device and L / (H // k) < .004 else 0 * h > 1; trim_ = (np.abs(s - band * .5) < band * .26) & (solid > .004) if band else 0 * h > 1; gm = low((clean | trim_).astype(np.float32), k) > .5; lv = low(q_.astype(np.float32), k)
    if device and L / (H // k) >= .004: m_, t_ = sun97(low(x, k), device[1] - low(y, k), device[2] * 1.12, H); gm |= m_; lv = np.where(t_, .2, lv)
    elif device: lv = np.where((np.hypot(low(x, k), device[1] - low(y, k)) < device[2] * 1.12 * .39) & ~gm, .2, lv)                # the tower stays dark, whatever the folds do
    iR, iG = np.clip((lv * 6).astype(int), 0, 5), np.clip((lv * 4.4 + .9).astype(int), 0, 5); f['retro'] = os.path.join(out, f'{name}_retro.png'); png(f['retro'], np.concatenate([np.where(gm[..., None], gold_[iG], red[iR]), (low((solid > 0).astype(np.float32), k) > .5)[..., None]], -1))
    return f

def shreds(d, x, y, R, spots, up=.0):
    """warp threads hanging out of a cut: spots = [(x, y of the lowest cloth)]. Thin, curled, most of them short, some in twos"""
    for x0, y0 in spots:
        for _ in range(2 if R.rand() < .25 else 1): l = min(.0045 + R.exponential(.0075), .030); q = np.linspace(0, 1, 8); cu = R.uniform(.0008, .0030); strand(d, x, y, np.stack([x0 + R.normal(0, .0006) + R.normal(0, .22) * l * q + cu * np.sin(q * R.uniform(1.5, 5.5) + R.uniform(0, 6)) * q, y0 - .004 + (l + .004) * q * (1 - .10 * R.rand() * q)], 1), R.uniform(.00042, .00080))

def mantle(out, F, W, H, seed=23):
    """cowl and mantle in the same wool as the cape: same dye, same twill at the same thread size. They are a skinned mesh with their own drape, so the picture is laid over it: F holds for every texel (row 0 = top)
    x, y = metres on the flat strip, xm, ym = metres along the worn cloth, cut = metres to the torn edge (from cloth.torn; far inside = large), swag = height of the modelled folds / 12 mm, hollow = 1 in the bottom of a fold, ao = baked light, nx ny nz = the modelled surface seen from the game mesh (tangent space)
    rows = first and last row of the torn cloth (the flap of the tabard lies below it in the picture)"""
    x, y, cut, sw, hollow, ao = [F[k].astype(np.float32) for k in ('x', 'y', 'cut', 'swag', 'hollow', 'ao')]; px = float(F['px']); R = np.random.RandomState(seed); S_ = lambda *k: tuple(k)
    big = fbm(x * 5 + 9, y * 5, seed + 4, 4); mid = fbm(x * 26, y * 26, seed + 6, 4); fine = fbm(x * 160, y * 160, seed + 7, 3); grain = noise(x * 700, y * 420, seed + 8); nap = noise(x * 60, y * 40, seed + 45)
    xm, ym = F.get('xm', x), F.get('ym', y); tw = np.sin((xm + .5 * ym) * 2 * math.pi / .0042 + 1.1 * nap); twill = np.where(np.sin((xm * .5 - ym) * 2 * math.pi / .0042 + .9 * nap) > -.55, tw, -.35) * sm(-.55, .15, nap * .6 + mid)      # xm, ym = metres along the worn cloth: the ring is laid out as a straight strip, so x alone gives threads that are too coarse over the shoulders and too fine at the neck
    w1 = noise(x * 4.3, y * 11, seed + 60); crease = (1 - 2 * np.abs(np.sin((y * 17 + 1.6 * w1 + .5 * noise(x * 13, y * 21, seed + 61)) * math.pi)) ** 1.6) * sm(.0, .4, noise(x * 5, y * 7, seed + 62)); h = .0011 * big + .0011 * crease + .00060 * mid + .00022 * fine + .00010 * grain + .00010 * twill
    # ---- the torn edge: here the old hem still holds, there it is gone, rips run up from it
    r0, r1 = F['rows']; flap = F['flap']; free = ~flap; X, Y, c = [q[r0:r1] for q in (x, y, np.where(flap, -1, cut))]; row = X[:1]; gone = sm(-.05, .22, noise(row * 7.5, 0 * row + 2.3, seed + 70)); teeth = np.clip(.35 + 1.3 * fbm(row * 15, 0 * row + 1.7, seed + 10, 4), 0, 2); saw = np.abs(noise(row * 44, 0 * row + .3, seed + 11)); base = c.copy()
    d = c - gone * (.017 * teeth + .009 * saw); xs = X[0]
    for i, (u0, hg, wd, sl) in enumerate(F['rips']):                          # (place, height above the hem, half width at the hem, slant) in metres
        t = np.clip(1 - c / hg, 0, 1); xc = u0 + sl * (1 - t) * hg + .0045 * noise(c * 30 + i * 3.7, 0 * c + i, seed + 80 + i) + .0016 * noise(c * 130, 0 * c + i, seed + 90 + i); half = wd * (.50 * t ** .6 + .50 * t ** 2) - .0030 * (1 - t) ** 5; d = np.where(c < hg, np.minimum(d, np.abs(X - xc) - half), d)
    d = np.where(c < .2, d - .0010 + .0030 * np.abs(noise(X * 260, Y * 34, seed + 12)) + .0014 * noise(X * 420, Y * 90, seed + 13), d); solid = d.copy()
    live = (F['ok'][r0:r1] > 0) & free[r0:r1]; end = lambda m: (lambda q: int(q[0]) if len(q) else len(m))(np.nonzero(~m[24:])[0]) + 24                        # row where the cloth of a column ends. Below the mesh the fields are only filled up, so they say nothing there
    def lowest(j): q = np.nonzero((solid[:, j] > 0) & live[:, j])[0]; q = q[q < end((c[:, j] > 0) & live[:, j])]; return (xs[j], (q[-1] + 1) / px + Y[0, 0] - .5 / px) if len(q) and c[q[-1], j] < .2 else None
    for i, (u0, hg, wd, sl) in enumerate(F['rips']):                          # threads that still hold across a rip
        j = int(np.clip(np.searchsorted(xs, u0), 0, W - 1)); ye = Y[min(end((c[:, j] > 0) & live[:, j]), len(Y)) - 1, j]
        for k in np.sort(R.uniform(.10, .75, max(3, int(hg / .013)))): t = k; a = wd * (.50 * t ** .6 + .50 * t ** 2); yc = ye - hg * (1 - t); X7 = np.linspace(-1, 1, 7); strand(d, X, Y, np.stack([u0 + sl * (1 - t) * hg + X7 * (a + .004), yc + (.15 * a + .0015) * (1 - X7 ** 2) + R.normal(0, .0007, 7)], 1), R.uniform(.00045, .00085)) if a < .008 or R.rand() < .4 else None
    pts = [lowest(int(k * W)) for k in R.rand(int(1.25 * (xs[-1] - xs[0]) / .010))]; shreds(d, X, Y, R, [p for p in pts if p]); lab = held((d > 0)); d = np.where(lab | (d <= 0), d, -.0015); D_ = np.full(x.shape, .5, np.float32); D_[r0:r1] = d; so = np.full(x.shape, .5, np.float32); so[r0:r1] = solid; D_[flap] = so[flap] = .5; alpha = np.clip(.5 + D_ / (2 * RAMP), 0, 1); lip = np.clip(so, 0, 1)
    hem = np.full(x.shape, .5, np.float32); hem[r0:r1] = base; hem = np.where(free, hem, F['hem']); seam = lambda q, w_: np.exp(-(q / w_) ** 2); st = ((x / .0085) % 1 > .24).astype(np.float32); stitch = seam(hem - .0080, .0011) * st; h += .0012 * sm(.0092, .0074, hem) - .0008 * seam(hem - .0102, .0014) + .0010 * stitch       # turned in 8 mm and sewn down
    wear = fbm(x * 13, y * 13, seed + 15, 5, .7); braid = np.maximum(sm(.0014, .0007, np.abs(hem - .0165)), sm(.0014, .0007, np.abs(hem - .0225))); lz = np.abs(((x / .012) % 1) - .5) * 2; braid = np.maximum(braid, sm(.22, .10, np.abs(lz * .5 + np.abs(hem - .0195) / .0030 * .5 - .5)) * (np.abs(hem - .0195) < .003)); thread = braid * sm(-.12, .16, wear + .06); h += .0006 * thread
    # ---- colour, with the numbers of wool.garment, a sixth lighter: cowl and mantle lie in the shadow of helm and shoulders for the camera behind him, and should still be the same red. Shade in the folds is left to light and shadow: the paint goes down to 0.7 at most, never to black
    lo, hi = np.array((.0450, .0048, .0056), np.float32), np.array((.1840, .0106, .0078), np.float32); fo = np.clip(sw, -.4, 1.1); val = np.clip(.44 + .16 * fo + .08 * crease + .30 * big + .26 * mid + .20 * fine + .10 * grain + .15 * twill, 0, 1); col = mix(lo, hi, val[..., None])
    fade = np.clip(.26 + .34 * np.clip(fo, 0, 1) + .5 * big, 0, 1) * .42; col = mix(col, np.array([.140, .026, .0155], np.float32) * (.75 + .5 * val[..., None]), fade[..., None]); pit = np.clip((1 - .26 * hollow) * (1 - .10 * sm(.1, -.9, crease)), .70, 1); col = col * pit[..., None]
    stain = sm(.08, .46, fbm(x * 3.4 + 20, y * 3.4, seed + 21, 5, .62)); col = mix(col, np.array([.026, .0072, .0068], np.float32), (stain * .42)[..., None]); soot = sm(.12, .5, fbm(x * 9, y * 9 + 4, seed + 22, 4)) * sm(.10, .015, lip); col = mix(col, np.array([.040, .0150, .0088], np.float32), (soot * .5)[..., None])
    gold = np.array([.400, .232, .067], np.float32) * (.55 + .75 * val[..., None]); gold = mix(gold, np.array([.044, .027, .016], np.float32), np.clip(stain * .5 + .15, 0, .9)[..., None]); col = mix(col, gold * mix(1, pit, .5)[..., None], (thread * .80)[..., None]); col = mix(col, np.array([.028, .013, .011], np.float32), (stitch * .55)[..., None])
    rag = sm(.0105, .0010, lip + .0035 * noise(x * 120, y * 60, seed + 46)); comb = .5 + .5 * noise(x * 330, y * 40, seed + 47); col = mix(col, np.array([.030, .0088, .0070], np.float32) * (.70 + .75 * comb[..., None]), (rag * .72)[..., None]); h += .0024 * np.exp(-(lip / .0045) ** 2) - .0007 * np.exp(-((lip - .0105) / .0035) ** 2) + rag * .00035 * comb
    col = np.maximum(col, np.array([.0245, .0029, .0034], np.float32)) * mix(1, np.clip(.75 + .5 * grain, 0, 2), .35)[..., None]; rough = np.clip(.98 + .04 * mid - .24 * thread, .45, 1); occ = np.clip(np.minimum(.60 + .40 * np.clip(ao, 0, 1) ** .70, 1 - .10 * rag - .08 * sm(.1, -.9, crease)), .55, 1)      # a slope, not a floor: with a floor half of the mantle was one dark patch with hard borders
    gx, gy = np.gradient(h, axis=1) * px, np.gradient(h, axis=0) * px; nx, ny, nz = [F[k] for k in ('nx', 'ny', 'nz')]; n = np.stack([nx / nz - 1.2 * gx, ny / nz + 1.2 * gy, np.ones_like(h)], -1); n /= np.linalg.norm(n, axis=-1, keepdims=True)
    m = ((so > 0) & (F['ok'] > 0)).astype(np.float32); c_, w_ = blur(col * m[..., None], 6, (False, False)), blur(m[..., None], 6, (False, False)); col = np.where(m[..., None] > 0, col, np.where(w_ > .01, c_ / np.maximum(w_, .01), lo)); os.makedirs(out, exist_ok=True); f = {}
    for k, a in (('base', np.concatenate([srgb(np.clip(col, 0, 1)), alpha[..., None]], -1)), ('orm', np.stack([occ, rough, 0 * h], -1)), ('normal', n * .5 + .5)): f[k] = os.path.join(out, f'mantle_{k}.png'); png(f[k], a)
    k = max(W // 128, 1); low = lambda a: a.reshape(H // k, k, W // k, k).mean((1, 3)); hx = lambda s: np.array([[int(q[i:i + 2], 16) / 255 for i in (0, 2, 4)] for q in s.split()]); red, gold_ = hx('16030f 3e0517 7c0a20 b4122a dc2432 fa5650'), hx('924208 cc7c0e')      # the 1997 look: folds as hard stripes, one gold line along the hem
    lv = low(np.clip(.30 + .42 * np.clip(sw, 0, 1.1) + .10 * big - .30 * hollow, 0, .99).astype(np.float32)); gm = low(((hem > .012) & (hem < .030)).astype(np.float32)) > .45; ir = np.clip((lv * 6).astype(int), 0, 5); im = np.where(gm[..., None], gold_[np.clip((lv * 2.2).astype(int), 0, 1)], red[ir]); f['retro'] = os.path.join(out, 'mantle_retro.png'); png(f['retro'], np.concatenate([im, (low((so > 0).astype(np.float32)) > .5)[..., None]], -1)); return f

def interp(*p): X, Y = zip(*p); return lambda v: np.interp(v, X, Y)
CAPE_W = interp((0, .43), (.10, .52), (.25, .68), (.50, .89), (.75, 1.07), (1, 1.20)); CAPE_L = 1.14; TAB_W = interp((0, .150), (1, .205)); TAB_L = .60
def hermite(*p):
    """smooth curve through points, the one of art/smith (Catmull-Rom tangents)"""
    X, Y = [np.array(q, float) for q in zip(*p)]; m = np.gradient(Y, X) if len(X) > 2 else np.full(2, (Y[1] - Y[0]) / (X[1] - X[0]))
    def f(x): x = np.clip(np.asarray(x, float), X[0], X[-1]); i = np.clip(np.searchsorted(X, x) - 1, 0, len(X) - 2); h = X[i + 1] - X[i]; t = (x - X[i]) / h; return Y[i] * (1 + 2 * t) * (1 - t) ** 2 + m[i] * h * t * (1 - t) ** 2 + Y[i + 1] * t * t * (3 - 2 * t) + m[i + 1] * h * t * t * (t - 1)
    return f
PLEAT = .0235
def phase(x, v): T = 2 * math.pi; return 5.55 * x + .13 * np.sin(T * 1.3 * x + .5) + .045 * np.sin(T * 2.7 * x + 2.0) + .085 * np.sin(v * 2.7 + 4.2 * x) - .640      # a crest at every whole number
def pleats(x, v):
    """five to six tubes of different width. They come out from under the mantle 16 mm deep already and grow to 40 mm at the hem, two of them run across the sun.
    x = 0..1 across as seen from behind, v = 0..1 down -> relief -1 (valley) .. 1 (crest), strength 0..1 (times PLEAT = half the depth), and what the coarse grid cannot hold: the narrow bottom of the valleys"""
    T = 2 * math.pi; q = phase(x, v); k = np.interp(v, (0, .05, .12, .20, .35, .50, .75, 1), (0, .30, .62, .80, .98, 1, 1, 1)) * mix(1 + .22 * np.sin(T * 2.2 * x + 1.7), 1, sm(.1, .5, v)); m = .82 + .18 * np.sin(T * 1.55 * x + .4)
    return np.cos(T * q) * m, k, -np.exp(-((q % 1 - .5) / .13) ** 2) * m
WD, DEP, WRAP = hermite((0, .185), (.10, .228), (.25, .300), (.50, .395), (.75, .470), (1, .530)), hermite((0, .124), (.07, .150), (.20, .172), (.40, .200), (.70, .210), (1, .236)), hermite((0, 62), (.2, 56), (.5, 52), (1, 50))
def cape_row(x, t):
    """rest shape of the cape at height t (0 = pinned top .. 1 = hem), x = 0..1 across -> metres. Crests are wider than valleys (the flanks lean over), one slow wave on top so that it does not hang like corrugated iron"""
    u = 2 * np.asarray(x, float) - 1; r = np.radians; a = u * WRAP(t); R = WD(t) / np.sin(r(WRAP(t))); f, k, _ = pleats(x, t + 0 * u); fl = np.gradient(f, u) / 17.; wave = np.cos(u * math.pi * 1.25 + .9 + .5 * t)
    return np.stack([R * np.sin(r(a)) - .0125 * fl * k, DEP(t) - R * (1 - np.cos(r(a))) * .66 + f * PLEAT * k + .017 * wave * sm(.15, .9, t), 1.452 - CAPE_L * t * (1 - .02 * np.abs(u) ** 2) + .008 * np.sin(u * 7) * t], 1)
def across(n=257, m=65):
    """cloth is as wide on the flank of a fold as on its crest: for every height the place x (0..1 as seen from behind) of n points at equal distances ALONG the cloth. Columns of the grid and paint both use it, so the sun bends with the folds
    instead of lying on them like a slide thrown from behind"""
    X = np.linspace(0, 1, 1601); s = np.linspace(0, 1, n); T = np.empty((m, n))
    for j, t in enumerate(np.linspace(0, 1, m)): P = cape_row(X, t); L = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(P[:, :2], axis=0), axis=1))]); T[j] = np.interp(s, L / L[-1], X)
    return T
ACROSS = across()
def seen(u, v):
    """texture coordinate across -> x of pleats() and cape_row()"""
    m, n = ACROSS.shape; a, b = np.clip(np.asarray(v, float), 0, 1) * (m - 1), np.clip(np.asarray(u, float), 0, 1) * (n - 1); j, i = np.minimum(a.astype(int), m - 2), np.minimum(b.astype(int), n - 2); a, b = a - j, b - i; return (ACROSS[j, i] * (1 - b) + ACROSS[j, i + 1] * b) * (1 - a) + (ACROSS[j + 1, i] * (1 - b) + ACROSS[j + 1, i + 1] * b) * a
def cape_fold(u, v): return pleats(seen(u, v), v)
def cape_columns(n, t):
    """texture coordinate of n columns at height t: near the even grid (the engine allows .3 of a step), but moved onto the crests and valleys, or a coarse grid cuts every second fold flat"""
    U = np.linspace(0, 1, 2001); at = lambda v: np.interp(np.arange(1, 13) / 2., phase(seen(U, v), v), U) * (n - 1); mid = at(.5); free = {}
    for k, c in enumerate(mid):
        if .9 < c < n - 1.9 and abs(c - round(c)) < .45: free.setdefault(int(round(c)), k)
    c = at(t); K = sorted(free); s = np.interp(np.arange(n), [0] + K + [n - 1], [0] + [float(np.clip(c[free[i]] - i, -.27, .27)) for i in K] + [0]); return (np.arange(n) + s) / (n - 1)
def cape(out, W=2048, H=2048):
    return garment('cape', out, W, H, CAPE_W, CAPE_L, 3, tears=((.10, .22, .010, .02), (.215, .38, .020, .025), (.355, .50, .015, -.018), (.47, .17, .010, 0), (.60, .30, .012, .012), (.70, .43, .023, .028), (.885, .27, .014, -.02)),
        strips=((.105, .5), (.060, -.35), (.150, .60), (.012, .2), (.034, -.5), (.000, .3), (.125, -.55), (.055, .5)), hem=.050, device=(0, .385, .158), form=cape_fold,
        slits=((.285, .565, .078, .0070, 86), (.800, .500, .095, .0085, 93), (.135, .690, .050, .0060, 84), (.560, .690, .060, .0055, 95), (.905, .610, .036, .0050, 88)))
def tabard(out, W=512, H=1280): return garment('tabard', out, W, H, TAB_W, TAB_L, 11, device=(0, .200, .064), tears=((.32, .46, .008, .03), (.71, .30, .010, -.04)), strips=((.045, .5), (.0, -.25), (.085, -.6)), slits=((.62, .53, .034, .0040, 87),), band=.018, hem=.040, small=1)
def doublet(out, W=512, H=512, tile=.12, seed=5):
    """arming hose: heavy linen canvas, dark, quilted in narrow vertical channels with a visible running stitch. Tiles"""
    r = np.random.RandomState(seed); fy, fx = np.meshgrid(np.fft.fftfreq(H) * H, np.fft.rfftfreq(W) * W, indexing='ij')
    def n(kx, ky): f = np.fft.rfft2(r.normal(0, 1, (H, W))) * np.exp(-(fx / kx) ** 2 - (fy / ky) ** 2); q = np.fft.irfft2(f, (H, W)); return (q / q.std()).astype(np.float32)
    u, v = np.meshgrid((np.arange(W) + .5) / W, (np.arange(H) + .5) / H); big, mid, fine = n(3, 3), n(14, 10), n(90, 90); warp, weft = np.sin((u * 64 + .08 * n(5, 9)) * 2 * math.pi), np.sin((v * 64 + .08 * n(9, 5)) * 2 * math.pi); ck = np.where((np.floor(u * 64) + np.floor(v * 64)) % 2 > 0, np.abs(warp), np.abs(weft))
    q = u * 6 + .05 * n(2, 3); c = np.abs(np.sin(q * math.pi)); puff = c ** .6; wr = np.clip(1 - np.abs(n(9, 26)) * 1.4, 0, 1) ** 2 * (1 - c); st = np.exp(-(c / .10) ** 2) * ((v * 24) % 1 > .3); h = .0016 * puff + .00012 * ck + .00022 * mid + .0005 * wr + .00035 * st
    val = np.clip(.42 + .26 * puff + .10 * big + .10 * mid + .10 * fine + .12 * ck - .1, 0, 1)[..., None]; col = mix(np.array([.0130, .0105, .0090]), np.array([.066, .053, .043]), val); col = mix(col, np.array([.022, .013, .008]), .5 * sm(.3, 1.4, big)[..., None]); col = mix(col, np.array([.085, .070, .052]), (st * .6)[..., None]); ao = np.clip(.45 + .6 * puff, 0, 1)
    d = tile / W; gx = (np.roll(h, -1, 1) - np.roll(h, 1, 1)) / (2 * d); gy = (np.roll(h, -1, 0) - np.roll(h, 1, 0)) / (2 * d); nn = np.stack([-gx, gy, np.ones_like(h)], -1); nn /= np.linalg.norm(nn, axis=-1, keepdims=True); os.makedirs(out, exist_ok=True); f = {}
    for k, a in (('base', srgb(np.clip(col, 0, 1))), ('orm', np.stack([ao, np.clip(.88 + .05 * mid, 0, 1), 0 * h], -1)), ('normal', nn * .5 + .5)): f[k] = os.path.join(out, f'doublet_{k}.png'); png(f[k], a)
    return f
def cached(which, out, k=1):
    """paints only when this file or the size changed"""
    import hashlib, json; key = hashlib.md5(open(os.path.abspath(__file__), 'rb').read() + repr((which, k)).encode()).hexdigest()[:10]; f = os.path.join(out, f'{which}_{key}.json')
    if os.path.exists(f): return json.load(open(f))
    r = doublet(os.path.join(out, f'{which}_{key}')) if which == 'doublet' else cape(os.path.join(out, f'{which}_{key}'), 2048 // k, 2048 // k) if which == 'cape' else tabard(os.path.join(out, f'{which}_{key}'), 512 // k, 1280 // k); json.dump(r, open(f, 'w')); return r

if __name__ == '__main__': o = sys.argv[1]; s = int(sys.argv[2]) if len(sys.argv) > 2 else 1024; print(cape(o, s, s)) if 'tabard' not in sys.argv else print(tabard(o, s // 4, s * 5 // 8))
