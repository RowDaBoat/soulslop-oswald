"""DETAIL: tileable detail maps used by materials.py, drawn stroke by stroke with numpy (no downloads, nothing copied).

/Applications/Blender.app/Contents/Resources/5.1/python/bin/python3.13 art/smith/detail.py [name ...]     -> art/smith/lib/*.png
materials.py calls ensure() by itself when a file is missing.

scratch.png   0.5 m tile.  R fine scratches, G gouges (depth), B raised burr beside the gouges
orn.png       ornament strips, one per row of ORN, 8 band widths long. R relief (0 = ground), G polish mask, B random per stroke
panel.png     etched symmetrical foliage for large panels, 0.16 m tile. R relief
mail_*.png    riveted 4-in-1 mail, MAIL_TILE metres. height, ao, id
weave.png     coarse wool twill. R height, G fuzz, B per thread random
"""
import math, os, struct, sys, zlib
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); LIB = os.path.join(HERE, 'lib'); TAU = 2 * math.pi
ORN = ['scroll', 'leaf', 'thorn', 'rune', 'braid', 'rope', 'gothic', 'lozenge']; ORN_LEN = 8         # strip length in band widths
MAIL_TILE = (.0912, .0912); WEAVE_TILE = .064; SCRATCH_TILE = .5; PANEL_TILE = .16

def png(path, a, bits=8):
    a = np.clip(np.asarray(a, np.float32), 0, 1); a = a[..., None] if a.ndim == 2 else a; h, w, c = a.shape
    q = np.round(a * (255 if bits == 8 else 65535)).astype('u1' if bits == 8 else '>u2'); raw = np.concatenate([np.zeros((h, 1), 'u1'), q.reshape(h, -1).view('u1').reshape(h, -1)], 1).tobytes()
    ch = lambda t, d: struct.pack('>I', len(d)) + t + d + struct.pack('>I', zlib.crc32(t + d))
    os.makedirs(os.path.dirname(path), exist_ok=True); tmp = path + '.tmp%d' % os.getpid()
    open(tmp, 'wb').write(b'\x89PNG\r\n\x1a\n' + ch(b'IHDR', struct.pack('>IIBBBBB', w, h, bits, {1: 0, 2: 4, 3: 2, 4: 6}[c], 0, 0, 0)) + ch(b'IDAT', zlib.compress(raw, 2)) + ch(b'IEND', b'')); os.replace(tmp, path)

def blur(a, s, wrap=(True, True)):
    """gaussian, periodic by default"""
    if s <= 0: return a
    r = int(math.ceil(s * 3)); k = np.exp(-(np.arange(-r, r + 1) / s) ** 2 / 2); k /= k.sum(); out = a
    for ax in (0, 1):
        p = [(0, 0)] * a.ndim; p[ax] = (r, r); b = np.pad(out, p, 'wrap' if wrap[ax] else 'edge'); acc = 0
        for i, w in enumerate(k): acc = acc + w * np.take(b, np.arange(i, i + a.shape[ax]), axis=ax)
        out = acc
    return out.astype(np.float32)

class Relief:
    """height canvas. Strokes are swept brushes: the result is the maximum over all brush positions, as if modelled in clay."""
    def __init__(s, w, h, wrap=(True, False), pad=320):
        s.w, s.h, s.px, s.py = w, h, pad if wrap[0] else pad, pad; s.wrap = wrap; s.a = np.zeros((h + 2 * pad, w + 2 * pad), np.float32); s.id = np.zeros_like(s.a)
    def brush(s, P, r, top=1.0, prof='round', low=0.0, rnd=0.0, sub=False):
        """P (n,2) pixels, r radius in pixels (number or n), top height (number or n)"""
        P = np.asarray(P, float); L = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=1))]); r = np.broadcast_to(np.asarray(r, float), (len(P),)); top = np.broadcast_to(np.asarray(top, float), (len(P),))
        n = max(int(L[-1] / max(r.mean() * .22, .5)), 1) + 1; q = np.linspace(0, L[-1], n); X, Y, R, T = [np.interp(q, L, v) for v in (P[:, 0], P[:, 1], r, top)]
        H, W = s.a.shape
        for x, y, rr, t in zip(X + s.px, Y + s.py, R, T):
            if rr < .3: continue
            x0, x1, y0, y1 = int(x - rr), int(x + rr) + 2, int(y - rr), int(y + rr) + 2
            if x0 < 0 or y0 < 0 or x1 > W or y1 > H: continue
            yy, xx = np.ogrid[y0:y1, x0:x1]; d2 = ((xx - x) ** 2 + (yy - y) ** 2) / (rr * rr); m = d2 < 1
            k = np.sqrt(np.maximum(1 - d2, 0)) if prof == 'round' else np.maximum(1 - np.sqrt(d2), 0) if prof == 'cone' else np.minimum(np.maximum(1 - np.sqrt(d2), 0) * 3, 1)
            v = low + (t - low) * k; c = s.a[y0:y1, x0:x1]
            if sub: c -= np.where(m, np.minimum(v, c), 0)
            else: up = m & (v > c); c[up] = v[up]; s.id[y0:y1, x0:x1][up] = rnd
    def done(s, what='a'):
        a = getattr(s, what); w, h, px, py = s.w, s.h, s.px, s.py; b = a.copy()
        if s.wrap[0]: b[:, w:w + px] = np.maximum(b[:, w:w + px], a[:, :px]); b[:, px:2 * px] = np.maximum(b[:, px:2 * px], a[:, w + px:])
        if s.wrap[1]: b[h:h + py] = np.maximum(b[h:h + py], b[:py]); b[py:2 * py] = np.maximum(b[py:2 * py], b[h + py:])
        return b[py:py + h, px:px + w]

def arc(cx, cy, r0, r1, a0, a1, n=60): t = np.linspace(0, 1, n); r = r0 + (r1 - r0) * t; a = np.radians(a0 + (a1 - a0) * t); return np.stack([cx + r * np.cos(a), cy + r * np.sin(a)], 1)
def bez(p0, p1, p2, p3, n=40): t = np.linspace(0, 1, n)[:, None]; p0, p1, p2, p3 = [np.array(p, float) for p in (p0, p1, p2, p3)]; return (1 - t)**3 * p0 + 3 * (1 - t)**2 * t * p1 + 3 * (1 - t) * t * t * p2 + t**3 * p3
def leaf_prof(n, w): t = np.linspace(0, 1, n); return w * np.maximum(np.sin(np.pi * t ** .62) ** .9, .04)

# ------------------------------------------------------------------------------------------------------------ scratches
def scratch():
    n = 2048; rng = np.random.default_rng(7); mm = n / (SCRATCH_TILE * 1000)
    def field(count, length, width, value, pref, curve, prof, seed):
        r = np.random.default_rng(seed); R = Relief(n, n, (True, True), pad=700)
        for i in range(count):
            L = min(float(np.exp(r.normal(math.log(length), .55))), 150) * mm; a = r.normal(0, .22) if r.random() < pref else r.uniform(0, math.pi); k = r.normal(0, curve) / 300
            m = max(int(L / 6), 4); th = a + k * np.linspace(-.5, .5, m) * L + np.cumsum(r.normal(0, .004, m)); st = L / m; P = np.stack([np.cumsum(np.cos(th)), np.cumsum(np.sin(th))], 1) * st + r.uniform(0, n, 2)
            P -= np.floor(P[m // 2] / n) * n; t = np.linspace(0, 1, m); w = r.uniform(*width) * mm / 2; e = np.sin(np.pi * np.clip(t * r.uniform(.8, 1.2), 0, 1)) ** .5
            R.brush(P, np.maximum(w * (.45 + .55 * e), .62), r.uniform(*value) * (.35 + .65 * e), prof, rnd=r.random())
        return R
    fine = field(2300, 26, (.22, .5), (.12, .8), .5, .25, 'cone', 1).done(); fine = np.maximum(fine, field(500, 7, (.3, .7), (.3, .9), .25, 1.2, 'cone', 2).done())
    # swirls: bundles of parallel hairlines left by cleaning with sand and oil
    r = np.random.default_rng(3); S = Relief(n, n, (True, True), pad=700)
    for i in range(46):
        c = r.uniform(0, n, 2); a0 = r.uniform(0, 360); R0 = r.uniform(25, 120) * mm; sp = r.uniform(18, 70)
        for j in range(r.integers(5, 16)): q = arc(c[0], c[1], R0 + r.normal(0, 7) * mm, R0 + r.normal(0, 7) * mm, a0 + r.normal(0, 6), a0 + sp + r.normal(0, 9), 40); S.brush(q, .7, r.uniform(.12, .42), 'cone')
    fine = np.maximum(fine, S.done())
    g = np.maximum(field(34, 42, (.55, 1.5), (.5, 1), .55, .09, 'cone', 4).done(), field(80, 6, (.6, 1.3), (.3, .9), .2, .3, 'cone', 5).done())       # blade cuts are straight and thin, nicks short
    b = blur((g > .04).astype(np.float32), 2.2) - (g > .04) * .9; b = np.clip(b * 2.2, 0, 1)
    png(os.path.join(LIB, 'scratch.png'), np.stack([fine, g, b], -1))

# ------------------------------------------------------------------------------------------------------------ ornament
OW, OH = 2048, 256
def orn_strip(kind):
    R = Relief(OW, OH); r = np.random.default_rng(hash_(kind)); H = OH; mid = H / 2; m = .13 * H; lo, hi = m, H - m          # figure stays between the fillets
    if kind in ('scroll', 'thorn'):
        n = 8 if kind == 'scroll' else 6; P = OW / n; A = (hi - lo) * .36                                                     # half waves of the stem; a volute curls round every crest, on the inner side
        sy = lambda x: mid + A * np.cos(np.asarray(x) / P * math.pi); x = np.linspace(-P, OW + P, 1200); R.brush(np.stack([x, sy(x)], 1), H * (.030 if kind == 'scroll' else .026), .66)
        def leaf(q, i, side, L, w, curl=.5, top=.92, prof='cone', rnd=None):
            """a pointed leaf growing from point i of the curve q, on one side, bending back along it"""
            b = q[i]; t = q[min(i + 2, len(q) - 1)] - q[max(i - 2, 0)]; t = t / (np.linalg.norm(t) + 1e-9); m = np.array([-t[1], t[0]]) * side; e = bez(b, b + (t * .7 + m * .35) * L * .4, b + (t * .75 + m * .8) * L * .75, b + (t * (.75 - curl) + m * (.75 + curl * .3)) * L, 24)
            e[:, 1] = np.clip(e[:, 1], lo * .92, H - lo * .92); R.brush(e, leaf_prof(24, w), top, prof, rnd=r.random() if rnd is None else rnd); return e
        for k in range(-1, n + 2):
            sg = 1 if k % 2 == 0 else -1; C0 = np.array([k * P, mid - sg * A * .20]); bx = k * P + P * .46; B0 = np.array([bx, float(sy(bx))]); d = B0 - C0; r0 = np.linalg.norm(d); a0 = math.degrees(math.atan2(d[1], d[0])); turns = 520 if kind == 'scroll' else 390
            t = np.linspace(0, 1, 170); rr = r0 * ((1 - t) ** .72 * .90 + .10) * (1 - .10 * np.sin(np.pi * np.minimum(t * 2.2, 1))); lim = (hi - lo) * .5; a = np.radians(a0 - sg * turns * t); q = np.stack([C0[0] + rr * np.cos(a), C0[1] + rr * np.sin(a)], 1); q[:, 1] = np.clip(q[:, 1], lo, hi)
            if kind == 'scroll':
                R.brush(q, H * (.027 - .012 * t), .70 + .12 * t, rnd=r.random()); e = q[-1]; R.brush([e], H * .050, 1.0, rnd=.9)
                for j in range(6): aa = math.radians(60 * j + 15); c_, s_ = math.cos(aa), math.sin(aa); R.brush([(e[0] + c_ * H * .050, e[1] + s_ * H * .050), (e[0] + c_ * H * .088, e[1] + s_ * H * .088)], [H * .026, H * .014], .84, rnd=.5)
                for i, L, w in ((12, .22, .040), (30, .24, .044), (50, .22, .042), (70, .19, .036), (90, .15, .030)): leaf(q, i, sg, H * L, H * w); leaf(q, i + 5, sg, H * L * .62, H * w * .75, -.1, .82)
                for i, L, w in ((24, .13, .026), (52, .11, .024)): leaf(q, i, -sg, H * L, H * w, .2, .80)
                st = np.stack([np.linspace(k * P - P * .55, k * P + P * .55, 60), sy(np.linspace(k * P - P * .55, k * P + P * .55, 60))], 1); leaf(st, 40, sg, H * .20, H * .036, .4); leaf(st, 36, sg, H * .12, H * .028, -.1, .8); leaf(st, 18, sg, H * .15, H * .030, .3)
            else:
                R.brush(q, H * (.026 - .018 * t), .72, rnd=r.random())
                for i in range(6, 160, 15):
                    s_ = 1 if (i // 15) % 2 else -1; b = q[i]; tt = q[i + 2] - q[i - 2]; tt = tt / np.linalg.norm(tt); m = np.array([-tt[1], tt[0]]) * s_; L = H * (.115 - .05 * i / 160); R.brush([b - tt * L * .22, b + m * L * .5 + tt * L * .10, b + m * L + tt * L * .55], [H * .026, H * .015, H * .002], [.90, .86, .6], 'cone', rnd=r.random())
                st = np.stack([np.linspace(k * P - P * .5, k * P + P * .5, 80), sy(np.linspace(k * P - P * .5, k * P + P * .5, 80))], 1)
                for i in range(6, 76, 14): s_ = 1 if (i // 14) % 2 else -1; b = st[i]; tt = st[i + 2] - st[i - 2]; tt = tt / np.linalg.norm(tt); m = np.array([-tt[1], tt[0]]) * s_; L = H * .11; R.brush([b - tt * L * .25, b + m * L * .5 + tt * L * .1, b + m * L + tt * L * .5], [H * .030, H * .016, H * .002], [.92, .88, .6], 'cone', rnd=r.random())
                e = q[-1]; 
                for j in range(5): aa = math.radians(72 * j + 10); c_, s_ = math.cos(aa), math.sin(aa); R.brush([e, (e[0] + c_ * H * .10, e[1] + s_ * H * .10)], [H * .034, H * .004], [1.0, .7], 'cone', rnd=.5)
    elif kind == 'leaf':
        n = 22; P = OW / n; R.brush([(-P, mid), (OW + P, mid)], H * .022, .7)
        for k in range(-1, n + 1):
            for up in (1, -1):
                b = np.array([k * P, mid + up * H * .01]); L = P * 1.18; q = bez(b, b + [L * .30, up * H * .10], b + [L * .62, up * H * .30], b + [L * 1.0, up * H * .335], 26); R.brush(q, leaf_prof(26, H * .074), .92, 'cone', rnd=r.random()); R.brush(q[2:22], H * .008, .99)
            R.brush([(k * P + P * .5, mid)], H * .030, 1.0)
    elif kind == 'rune':
        n = 20; P = OW / n; G = 'ansuz raido gebo hagal nauthiz isa jera algiz sowilo tiwaz berkano mannaz ingwaz dagaz othala fehu thurs kenaz laguz perth'.split()
        S = {'ansuz': [(0, 0, 0, 1), (0, 1, 1, .72), (0, .66, 1, .38)], 'raido': [(0, 0, 0, 1), (0, 1, .9, .75), (.9, .75, 0, .5), (0, .5, .9, 0)], 'gebo': [(0, 0, 1, 1), (0, 1, 1, 0)], 'hagal': [(0, 0, 0, 1), (1, 0, 1, 1), (0, .65, 1, .35)], 'nauthiz': [(.5, 0, .5, 1), (.05, .72, .95, .35)],
             'isa': [(.5, 0, .5, 1), (.2, 1, .8, 1), (.2, 0, .8, 0)], 'jera': [(.45, 1, 0, .68), (0, .68, .45, .38), (.55, 0, 1, .32), (1, .32, .55, .62)], 'algiz': [(.5, 0, .5, 1), (.5, .5, 0, 1), (.5, .5, 1, 1)], 'sowilo': [(.9, 1, .1, .66), (.1, .66, .9, .36), (.9, .36, .1, 0)], 'tiwaz': [(.5, 0, .5, 1), (.5, 1, 0, .62), (.5, 1, 1, .62)],
             'berkano': [(0, 0, 0, 1), (0, 1, .9, .76), (.9, .76, 0, .5), (0, .5, .9, .25), (.9, .25, 0, 0)], 'mannaz': [(0, 0, 0, 1), (1, 0, 1, 1), (0, 1, 1, .5), (1, 1, 0, .5)], 'ingwaz': [(.5, 1, 0, .5), (0, .5, .5, 0), (.5, 0, 1, .5), (1, .5, .5, 1)], 'dagaz': [(0, 0, 0, 1), (1, 0, 1, 1), (0, 1, 1, 0), (0, 0, 1, 1)], 'othala': [(.5, 1, 0, .6), (.5, 1, 1, .6), (0, .6, 1, 0), (1, .6, 0, 0)],
             'fehu': [(0, 0, 0, 1), (0, .5, .9, .9), (0, .2, .9, .6)], 'thurs': [(0, 0, 0, 1), (0, .8, .85, .5), (.85, .5, 0, .2)], 'kenaz': [(.8, 1, .1, .5), (.1, .5, .8, 0)], 'laguz': [(.1, 0, .1, 1), (.1, 1, .9, .65)], 'perth': [(0, 0, 0, 1), (0, 1, .5, .7), (.5, .7, 1, 1), (0, 0, .5, .3), (.5, .3, 1, 0)]}
        for k in range(n):
            w = P * .46; x0 = k * P + P * .27; y0, y1 = H * .20, H * .80
            for a, b, c, d in S[G[k % len(G)]]: R.brush([(x0 + a * w, y1 - b * (y1 - y0)), (x0 + c * w, y1 - d * (y1 - y0))], [H * .040, H * .034], .95, 'cone', rnd=k / n);
            for y in (.36, .5, .64): R.brush([((k + 0) * P, H * y)], H * .018, .7)
    elif kind == 'braid':
        n = 12; P = OW / n; A = (hi - lo) * .34
        for s in range(3):                                                                                                   # three strands, over and under from the phase
            x = np.linspace(-P, OW + P, 1800); ph = x / P * TAU / 1.5 + s * TAU / 3; y = mid + A * np.sin(ph); z = .62 + .30 * np.cos(ph * 2 + .5);
            for o, w, h in ((0, .072, 1), (-.036, .016, 1.12), (.036, .016, 1.12)): R.brush(np.stack([x, y + o * H], 1), H * w, z * h * .9, rnd=s / 3 + .1)
    elif kind == 'rope':
        n = 40; P = OW / n
        for k in range(-2, n + 2): q = bez((k * P, H * .06), (k * P + P * .5, H * .22), (k * P + P * 1.3, H * .75), (k * P + P * 2.0, H * .94), 30); t = np.linspace(-1, 1, 30); R.brush(q, P * .60, .25 + .75 * np.sqrt(1 - .93 * t * t), rnd=r.random())
    elif kind == 'gothic':
        n = 16; P = OW / n; yb, yt = H * .84, H * .16
        for k in range(-1, n + 1):
            x = k * P; w = H * .024
            for q in (np.array([(x, yb), (x, mid)]), arc(x + P, mid, P, P, 180, 240, 30), arc(x, mid, P, P, 0, -60, 30)): R.brush(q, w, .85)
            cx = x + P / 2                                                                                                     # trefoil in the arch, quatrefoil between arches
            for a in (90, 210, 330): R.brush(arc(cx + math.cos(math.radians(a)) * P * .13, mid + H * .05 - math.sin(math.radians(a)) * P * .13, P * .12, P * .12, 0, 360, 30), H * .013, .7)
            R.brush([(x, yt + H * .05)], H * .055, .95); R.brush([(cx, yb)], H * .028, .8)
            for a in range(4): t = math.radians(90 * a + 45); R.brush([(x + math.cos(t) * H * .07, yt + H * .05 + math.sin(t) * H * .07)], H * .030, .75)
    elif kind == 'lozenge':
        n = 18; P = OW / n; h = H * .30
        for k in range(-1, n + 1):
            cx = (k + .5) * P
            for sc, w, tp in ((1.0, .018, .75), (.62, .020, .9)): R.brush([(cx - P * .5 * sc, mid), (cx, mid - h * sc), (cx + P * .5 * sc, mid), (cx, mid + h * sc), (cx - P * .5 * sc, mid)], H * w, tp)
            R.brush([(cx, mid)], H * .050, 1.0, 'cone')
            for s in (-1, 1): R.brush([(k * P, mid + s * h * .78)], H * .034, .85); R.brush([(k * P, mid + s * h * .78 - s * H * .06), (k * P, mid + s * h * .2)], [H * .016, H * .003], .7)
    a = R.done(); ident = R.done('id')
    y = (np.arange(OH) + .5) / OH; fil = np.maximum(np.sqrt(np.maximum(1 - ((y - .050) / .040) ** 2, 0)), np.sqrt(np.maximum(1 - ((y - .950) / .040) ** 2, 0)))[:, None] * .9
    if kind == 'rope': fil = fil * 0
    a = np.maximum(a, fil.astype(np.float32)); return a, ident
def hash_(s): return zlib.crc32(s.encode())
def orn():
    A = [orn_strip(k) for k in ORN]; a = np.concatenate([x[0] for x in A]); i = np.concatenate([x[1] for x in A]); s = blur(a, .8, (False, True))
    png(os.path.join(LIB, 'orn.png'), np.stack([s, (a > .12).astype(np.float32), i], -1))

def panel():
    """etched foliage, mirrored about its vertical centre line, for breast bands, shields and tassets"""
    n = 1536; R = Relief(n, n, (True, True), pad=400); r = np.random.default_rng(11); c = n / 2
    def scroll(x, y, rad, a0, turn, w, sgn):
        q = arc(x, y, rad, rad * .13, a0, a0 + turn, 140); t = np.linspace(0, 1, 140)
        for s in (1, -1): R.brush(np.stack([c + s * (q[:, 0] - c), q[:, 1]], 1), w * (1 - .5 * t), .8, rnd=.4)
        for s in (1, -1): R.brush([(c + s * (x - c), y)], w * 1.9, 1.0, rnd=.9)
        for k in range(8):
            aa = math.radians(a0 + turn * (.02 + k * .085)); rr = rad * (1 - .87 * (.02 + k * .085)); b = np.array([x + math.cos(aa) * rr, y + math.sin(aa) * rr]); sg = np.sign(turn); d = np.array([math.cos(aa + sg * .9), math.sin(aa + sg * .9)]); m = np.array([-d[1], d[0]]) * sg; L = rad * (.55 - .035 * k)
            for f, o, wd in ((1, 0, 1), (.7, .16, .75), (.62, -.14, .7)):
                p = b + m * L * o * .6; q = bez(p, p + d * L * .4 * f, p + d * L * .8 * f + m * L * .12, p + d * L * f + m * L * .40 * f, 24)
                for s in (1, -1): R.brush(np.stack([c + s * (q[:, 0] - c), q[:, 1]], 1), leaf_prof(24, rad * .105 * wd), .95 * (.75 + .25 * f), 'cone', rnd=r.random())
    W = n * .010
    for oy in (0, n / 2):
        dx = 0 if oy == 0 else n * .25
        scroll(c + n * .125 + dx * .0, oy + n * .13, n * .105, 200, -500, W, 1); scroll(c + n * .36, oy + n * .27, n * .115, 100, 470, W, 1); scroll(c + n * .20, oy + n * .37, n * .080, 250, 450, W, 1)
        for s in (1, -1): q = bez((c, oy - n * .02), (c + s * n * .12, oy + n * .0), (c + s * n * .30, oy + n * .12), (c + s * n * .25, oy + n * .30), 60); R.brush(q, W * 1.1, .7)
        for k in range(5):
            y = oy + n * (.06 + .085 * k)
            for s in (1, -1): q = bez((c, y + n * .03), (c + s * n * .02, y), (c + s * n * .05, y - n * .01), (c + s * n * .045, y - n * .05), 24); R.brush(q, leaf_prof(24, n * .016), .95, 'cone')
        R.brush([(c, oy), (c, oy + n * .5)], W * .9, .75)
    a = R.done(); png(os.path.join(LIB, 'panel.png'), np.stack([blur(a, .8), (a > .12) * 1., R.done('id')], -1))

# ---------------------------------------------------------------------------------------------------------------- mail
def mail():
    """riveted round-wire mail, European 4 in 1: every ring passes through two in the row above and two in the row below"""
    nx, ny, W = 8, 10, 1024; px = W / nx; py = W / ny; ring = px * .640; wire = px * .108; pad = 260; H = np.full((W + 2 * pad, W + 2 * pad), -1e3, np.float32); I = np.zeros_like(H); K = np.zeros_like(H); r = np.random.default_rng(5); ids = r.random((ny, nx)); jit = r.normal(0, 1, (ny, nx, 5))
    for k in range(-2, ny + 2):
        for i in range(-2, nx + 2):
            j = jit[k % ny, i % nx]; cx = (i + (.5 if k % 2 else 0)) * px + j[0] * .012 * px; cy = k * py + j[1] * .012 * px; tilt = math.radians((33 if k % 2 else -33) + j[2] * 2.5); R0 = ring * (1 + j[3] * .012)
            th = np.arange(0, TAU, .035) ; x = np.cos(th) * R0; y = np.sin(th) * R0 * math.cos(tilt) * 1.12; z = np.sin(th) * R0 * math.sin(tilt); rot = j[4] * .05; x, y = x * math.cos(rot) - y * math.sin(rot), x * math.sin(rot) + y * math.cos(rot)
            z = z + .16 * R0 * np.cos(2 * th)                                                                                   # rings bend a little where they hold each other
            flat = wire * (1 + .55 * np.exp(-((th - math.pi / 2 * (1 if k % 2 else 3)) / .20) ** 2))                               # flattened, riveted overlap at the bottom of each ring
            for a, b, c, w in zip(x + cx + pad, y + cy + pad, z, flat):
                x0, y0 = int(a - w), int(b - w); x1, y1 = int(a + w) + 2, int(b + w) + 2
                if x0 < 0 or y0 < 0 or x1 > H.shape[1] or y1 > H.shape[0]: continue
                yy, xx = np.ogrid[y0:y1, x0:x1]; d2 = (xx - a) ** 2 + (yy - b) ** 2; m = d2 < w * w; v = c + np.sqrt(np.maximum(w * w - d2, 0)) * (wire / w); cc = H[y0:y1, x0:x1]; up = m & (v > cc); cc[up] = v[up]; I[y0:y1, x0:x1][up] = ids[k % ny, i % nx]; K[y0:y1, x0:x1][up] = 1 - d2[up] / (w * w)
            t = math.pi / 2 * (1 if k % 2 else 3); a, b, c, w = np.cos(t) * R0 + cx + pad, np.sin(t) * R0 * math.cos(tilt) * 1.12 + cy + pad, math.sin(t) * R0 * math.sin(tilt) - .16 * R0 + wire * .75, wire * .62
            x0, y0, x1, y1 = int(a - w), int(b - w), int(a + w) + 2, int(b + w) + 2
            if x0 < 0 or y0 < 0 or x1 > H.shape[1] or y1 > H.shape[0]: continue
            yy, xx = np.ogrid[y0:y1, x0:x1]; d2 = (xx - a) ** 2 + (yy - b) ** 2; v = c + np.sqrt(np.maximum(w * w - d2, 0)) * .8; cc = H[y0:y1, x0:x1]; up = (d2 < w * w) & (v > cc); cc[up] = v[up]; K[y0:y1, x0:x1][up] = 1
    H, I, K = [a[pad:pad + W, pad:pad + W] for a in (H, I, K)]; floor = -ring * .62; hole = H < floor; h = np.maximum(H, floor); h = (h - floor) / (h.max() - floor)
    ao = np.ones_like(h);
    for s, w in ((4, .8), (10, 1.1), (24, 1.0)): ao *= np.clip(1 - w * np.maximum(blur(h, s) - h, 0) * 1.6, .02, 1)
    np.savez_compressed(os.path.join(LIB, 'mail.npz'), h=h.astype(np.float16), ao=ao.astype(np.float16), id=I.astype(np.float16), k=K.astype(np.float16), hole=hole, scale=float(H.max() - floor)); png(os.path.join(LIB, 'mail.png'), np.stack([h, ao, I], -1))
def normals(h, scale, strength=1.0):
    """tangent space normals of a periodic height map. scale = height in pixels per 1.0"""
    gx = (np.roll(h, -1, 1) - np.roll(h, 1, 1)) * .5 * scale * strength; gy = (np.roll(h, -1, 0) - np.roll(h, 1, 0)) * .5 * scale * strength; n = np.stack([-gx, gy, np.ones_like(h)], -1); return n / np.linalg.norm(n, axis=-1, keepdims=True)
def shrink(a, k): return a.reshape(a.shape[0] // k, k, a.shape[1] // k, k, -1).mean((1, 3))
def mail_textures(folder, res=512, dark=(.042, .045, .053), light=(.27, .28, .305)):
    """base, orm and normal PNG of the mail tile. Returns the paths"""
    ensure('mail'); z = np.load(os.path.join(LIB, 'mail.npz')); h, ao, i, k, hole = [z[q].astype(np.float32) for q in ('h', 'ao', 'id', 'k', 'hole')]; n = normals(blur(h, .8), float(z['scale'])); m = 1 - hole; top = np.clip(k, 0, 1) ** 1.5 * np.clip(h * 1.5 - .3, 0, 1)
    c = (np.array(dark) + (np.array(light) - dark) * np.clip(.25 + .5 * i + .5 * top - .35 * (1 - ao), 0, 1)[..., None]) * (.25 + .75 * ao[..., None]); c = np.where(hole[..., None] > .5, (.006, .005, .0045), c); q = h.shape[0] // res; nn = shrink(n, q); L = np.linalg.norm(nn, axis=-1); r = np.clip(.50 - .16 * top + .2 * (1 - ao), 0, 1) * m + .95 * hole
    met = m * np.clip(ao * 1.6, .25, 1); s = lambda x: np.where(x <= .0031308, x * 12.92, 1.055 * np.maximum(x, 1e-9) ** (1 / 2.4) - .055); r = shrink(r, q)[..., 0]; r = np.sqrt(np.sqrt(np.minimum(r ** 4 + np.minimum((1 - L) / L, .12), 1))); out = {}
    for k_, a in (('base', s(shrink(c, q))), ('orm', np.stack([shrink(ao, q)[..., 0], r, shrink(met, q)[..., 0]], -1)), ('normal', nn / L[..., None] * .5 + .5)): out[k_] = os.path.join(folder, 'mail_%s.png' % k_); png(out[k_], a)
    return out

# --------------------------------------------------------------------------------------------------------------- weave
def weave():
    """2/2 twill in coarse hand-spun wool"""
    n, W = 32, 1024; p = W / n; r = np.random.default_rng(9); yy, xx = np.mgrid[0:W, 0:W].astype(np.float32)
    def noise1(k, sm, seed): q = np.random.default_rng(seed).normal(0, 1, (n, W)); f = np.fft.rfft(q, axis=1); fr = np.arange(f.shape[1]); f *= np.exp(-(fr / k) ** 2); q = np.fft.irfft(f, W, axis=1); return q / q.std() * sm
    out, idm, tw = [], [], []
    for ax in (0, 1):
        u, v = (xx, yy) if ax == 0 else (yy, xx); wob, th = noise1(26, .055, 20 + ax), noise1(40, .10, 30 + ax); k = np.floor(v / p).astype(int) % n; ui = u.astype(int)
        c = (v / p - np.floor(v / p) - .5 - wob[k, ui]) / (.56 * (1 + th[k, ui])); prof = np.sqrt(np.maximum(1 - c * c * .98, 0)); ph = (u / p + (k if ax == 0 else -k + 1)) / 4; over = np.cos((ph - .125 if ax == 0 else ph - .125 + .5) * TAU);
        out.append(prof * (.60 + .40 * np.tanh(over * 1.6)) * (np.abs(c) < 1.02)); idm.append(np.random.default_rng(40 + ax).random(n)[k]); tw.append(.5 + .5 * np.sin((u / p * 2.6 + c * 1.5) * TAU))
    a = np.maximum(out[0], out[1]); s = out[0] >= out[1]; tws = np.where(s, tw[0], tw[1]); ident = np.where(s, idm[0], idm[1]); h = a * (.90 + .10 * tws); png(os.path.join(LIB, 'weave.png'), np.stack([h / h.max(), tws, ident], -1))

ALL = dict(scratch=scratch, orn=orn, panel=panel, mail=mail, weave=weave)
def ensure(*names):
    for k in names or ALL:
        if not os.path.exists(os.path.join(LIB, k + '.png')): ALL[k]()
    return LIB
if __name__ == '__main__':
    import time
    for k in sys.argv[1:] or ALL: t = time.time(); ALL[k](); print(k, round(time.time() - t, 1), 's')
