"""Software renderer for contact sheets, strobe pictures and charts. Pure numpy, about 30 ms per picture of the body.

Left limbs are drawn blue, right limbs orange, so a 200 px figure stays readable. Stand-in weapons have the agreed sizes.
"""
import struct, zlib, os, re
import numpy as np
import rig as R
from rig import unit, dot, cross, ap, T

def _letters():
    """{size: (95, height, width)} letters 32 to 126, drawn once per machine by font.mjs. Without node there are no labels, the pictures still come"""
    import subprocess; f = os.path.join(R.ROOT, 'art/anim/cache/font.raw'); sizes = {'s': (8, 16), 'm': (11, 22)}; n = sum(95 * 2 * w * h for w, h in sizes.values())
    if not os.path.exists(f) or os.path.getsize(f) != n:
        os.makedirs(os.path.dirname(f), exist_ok=True); t = f'{f}.{os.getpid()}'
        try: subprocess.run(['node', os.path.join(R.HERE, 'font.mjs'), t], cwd=R.ROOT, check=True, capture_output=True); os.replace(t, f)
        except (OSError, subprocess.CalledProcessError): return {k: np.zeros((95, h, w), np.float32) for k, (w, h) in sizes.items()}
    d = np.fromfile(f, np.uint8); o = {}
    for k, (w, h) in sizes.items(): q, d = d[:95 * 2 * w * h].reshape(h, 95, 2 * w), d[95 * 2 * w * h:]; o[k] = q[:, :, w // 2:w // 2 + w].transpose(1, 0, 2).astype(np.float32) / 255
    return o
FONT = _letters()
BG = np.array([.105, .112, .125]); INK = np.array([.86, .88, .9]); DIM = np.array([.5, .53, .57])
BLUE, ORANGE, GREY, STEEL, GOLD, RED = (np.array(c) for c in ([.33, .55, .82], [.88, .52, .26], [.62, .63, .65], [.80, .90, 1.0], [.92, .74, .30], [.9, .28, .24]))

def save_png(path, img):
    a = (np.clip(img, 0, 1) * 255 + .5).astype(np.uint8) if img.dtype != np.uint8 else img; h, w = a.shape[:2]
    raw = np.concatenate([np.zeros((h, 1), np.uint8), a.reshape(h, -1)], 1).tobytes(); ck = lambda t, d: struct.pack('>I', len(d)) + t + d + struct.pack('>I', zlib.crc32(t + d))
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    with open(path, 'wb') as f: f.write(b'\x89PNG\r\n\x1a\n' + ck(b'IHDR', struct.pack('>IIBBBBB', w, h, 8, 2, 0, 0, 0)) + ck(b'IDAT', zlib.compress(raw, 4)) + ck(b'IEND', b''))

# ------------------------------------------------------------------------------------------------------ 2D primitives
def text(img, x, y, s, col=INK, font='s', align='l', bg=None):
    g = FONT[font]; ch, cw = g.shape[1:]; s = str(s); w = cw * len(s); x = int(x - (w if align == 'r' else w / 2 if align == 'c' else 0)); y = int(y); H, W = img.shape[:2]
    if bg is not None: img[max(0, y - 1):max(0, y + ch), max(0, x - 2):max(0, x + w + 2)] *= (1 - bg)
    for i, c in enumerate(s):
        k = ord(c) - 32; a = g[k if 0 <= k < 95 else 31]; X = x + i * cw; x0, x1, y0, y1 = max(X, 0), min(X + cw, W), max(y, 0), min(y + ch, H)
        if x1 > x0 and y1 > y0: m = a[y0 - y:y1 - y, x0 - X:x1 - X, None]; img[y0:y1, x0:x1] = img[y0:y1, x0:x1] * (1 - m) + np.asarray(col) * m
    return w
def polyline(img, xy, col, width=1.4, alpha=1.0):
    """anti-aliased polyline. col: one colour or one per point. alpha: number or one per point"""
    xy = np.asarray(xy, float); n = len(xy)
    if n < 2: return
    H, W = img.shape[:2]; col = np.broadcast_to(np.asarray(col, float), (n, 3)); al = np.broadcast_to(np.asarray(alpha, float), (n,)); L = np.linalg.norm(np.diff(xy, axis=0), axis=1); k = np.minimum(np.maximum(1, np.ceil(L / .6)), 4000); k = np.where(np.isfinite(k), k, 1).astype(int)
    seg = np.repeat(np.arange(n - 1), k); u = (np.arange(len(seg)) - np.repeat(np.cumsum(k) - k, k)) / np.repeat(k, k); P = xy[seg] * (1 - u[:, None]) + xy[seg + 1] * u[:, None]; A = al[seg] * (1 - u) + al[seg + 1] * u; r = width / 2; m = int(np.ceil(r + .5))
    ok = np.isfinite(P).all(1) & (P[:, 0] > -m) & (P[:, 0] < W + m) & (P[:, 1] > -m) & (P[:, 1] < H + m); P, A, seg, u = P[ok], A[ok], seg[ok], u[ok]
    if not len(P): return
    base = np.floor(P).astype(int); x0, y0 = np.maximum(base.min(0) - m, 0); x1, y1 = np.minimum(base.max(0) + m + 1, [W, H]); w, h = x1 - x0, y1 - y0
    if w <= 0 or h <= 0: return
    o = np.arange(-m, m + 1); q = (base[:, None, None] + np.stack(np.meshgrid(o, o), -1)).reshape(-1, 2); i = np.repeat(np.arange(len(P)), len(o) ** 2); d = np.hypot(q[:, 0] + .5 - P[i, 0], q[:, 1] + .5 - P[i, 1]); a = np.clip(r + .5 - d, 0, 1) * A[i]
    s = (a > .01) & (q[:, 0] >= x0) & (q[:, 0] < x1) & (q[:, 1] >= y0) & (q[:, 1] < y1); q, i, a = q[s], i[s], a[s]; f = (q[:, 1] - y0) * w + q[:, 0] - x0; cov = np.zeros(w * h); np.maximum.at(cov, f, a); s = a >= cov[f]; f, i = f[s], i[s]; c = np.zeros((w * h, 3)); c[f] = col[seg[i]] * (1 - u[i, None]) + col[seg[i] + 1] * u[i, None]
    cov = cov.reshape(h, w, 1); t = img[y0:y1, x0:x1]; img[y0:y1, x0:x1] = t * (1 - cov) + c.reshape(h, w, 3) * cov
def disc(img, x, y, r, col, alpha=1.0):
    H, W = img.shape[:2]
    if not (np.isfinite(x) and np.isfinite(y)): return
    x0, x1, y0, y1 = int(max(0, x - r - 1)), int(min(W, x + r + 2)), int(max(0, y - r - 1)), int(min(H, y + r + 2))
    if x1 <= x0 or y1 <= y0: return
    Y, X = np.mgrid[y0:y1, x0:x1]; a = np.clip(r + .5 - np.hypot(X + .5 - x, Y + .5 - y), 0, 1)[..., None] * alpha; img[y0:y1, x0:x1] = img[y0:y1, x0:x1] * (1 - a) + np.asarray(col) * a
def rect(img, x0, y0, x1, y1, col, alpha=1.0):
    s = img[max(0, int(y0)):max(0, int(y1)), max(0, int(x0)):max(0, int(x1))]; s *= 1 - alpha; s += np.asarray(col) * alpha
def heat(u):
    """speed colour: dark blue -> cyan -> yellow -> red -> white"""
    u = np.clip(np.asarray(u, float), 0, 1)[..., None] * 5; K = np.array([[.18, .25, .55], [.12, .6, .85], [.35, .85, .45], [1, .85, .2], [1, .35, .15], [1, .95, .95]]); i = np.minimum(u.astype(int), 4); f = u - i; return K[i[..., 0]] * (1 - f) + K[i[..., 0] + 1] * f

# ---------------------------------------------------------------------------------------------------------- stand-ins
def _tube(prof, seg=10, flat=(1, 1)):
    """lathe around +Y. prof = [(y, radius)]"""
    a = np.linspace(0, 2 * np.pi, seg, endpoint=False); V = [[r * np.cos(t) * flat[0], y, r * np.sin(t) * flat[1]] for y, r in prof for t in a]; F = []
    for i in range(len(prof) - 1):
        for k in range(seg): p, q = i * seg + k, i * seg + (k + 1) % seg; F += [[p, p + seg, q], [q, p + seg, q + seg]]
    return np.array(V, float), np.array(F)
def _join(*parts):
    V, F, C, o = [], [], [], 0
    for (v, f), c in parts: V.append(v); F.append(f + o); C.append(np.broadcast_to(np.asarray(c, float), (len(v), 3))); o += len(v)
    return np.concatenate(V), np.concatenate(F), np.concatenate(C)
def _blade():
    ys = np.concatenate([np.linspace(.09, .82, 12), [.86, .895, .92]]); w = np.concatenate([np.linspace(.026, .019, 12), [.0165, .0105, .001]]); V = [p for y, q in zip(ys, w) for p in ([q, y, 0], [0, y, .005], [-q, y, 0], [0, y, -.005])]; F = []
    for i in range(len(ys) - 1):
        for k in range(4): p, q = i * 4 + k, i * 4 + (k + 1) % 4; F += [[p, p + 4, q], [q, p + 4, q + 4]]
    return np.array(V), np.array(F)
SHIELD = np.array([(-.53, .012), (-.47, .074), (-.42, .115), (-.32, .180), (-.22, .216), (-.12, .245), (-.02, .272), (.08, .287), (.18, .292), (.32, .293)])   # height, half width (measured from the real one)
HEAD = np.array([(.02, .185), (.15, .159), (.21, .090), (.28, .042), (.43, .004)])            # outline of the mace head: distance from its centre towards the spike, radius
def _shield():
    nx = 11; V, F = [], []
    for y, h in SHIELD: V += [[x, y, .04 - .95 * x * x] for x in np.linspace(-h, h, nx)]
    for j in range(len(SHIELD) - 1):
        for i in range(nx - 1): a = j * nx + i; F += [[a, a + 1, a + nx], [a + 1, a + nx + 1, a + nx]]
    return np.array(V), np.array(F)
def _flange():
    P = np.array([[.04, .95], [.12, .985], [.14, 1.06], [.163, 1.13], [.185, 1.17], [.15, 1.23], [.159, 1.30], [.09, 1.36], [.03, 1.43]]); V, F = [], []
    for k in range(8):
        a = k * np.pi / 4; c, s = np.cos(a), np.sin(a); o = len(V)
        for th in (-.009, .009): V += [[r * c - th * s, y, r * s + th * c] for r, y in P]
        n = len(P); F += [[o, o + i, o + i + 1] for i in range(1, n - 1)] + [[o + n, o + n + i + 1, o + n + i] for i in range(1, n - 1)] + [q for i in range(n - 1) for q in ([o + i, o + n + i, o + i + 1], [o + i + 1, o + n + i, o + n + i + 1])]
    return np.array(V), np.array(F)
_guard = lambda: (lambda V, F: (V[:, [1, 0, 2]] + [0, .085, 0], F))(*_tube([(-.115, .006), (-.11, .012), (0, .014), (.11, .012), (.115, .006)], 8))
STANDIN = {
    'sword': ('weapon_r', _join((_blade(), STEEL), (_guard(), [.45, .42, .4]), (_tube([(-.105, .014), (0, .017), (.085, .014)], 8), [.3, .2, .15]), (_tube([(-.164, .004), (-.158, .018), (-.135, .024), (-.11, .016)], 8), [.45, .42, .4]))),
    'shield': ('shield_l', _join((_shield(), [.42, .50, .62]))),
    'mace': ('weapon_r', _join((_tube([(-.305, .002), (-.30, .054), (-.27, .058), (-.245, .030), (-.23, .0225), (.95, .0225)], 10), [.34, .32, .33]), (_tube([(.93, .03), (.98, .07), (1.06, .10), (1.26, .10), (1.35, .055), (1.44, .036), (1.51, .020), (1.58, .002)], 10), GOLD * .7), (_flange(), GOLD))),
    'flask': ('weapon_r', _join((_tube([(-.164, .004), (-.150, .028), (-.125, .041), (-.110, .047), (-.090, .043), (-.065, .028), (-.050, .016), (.060, .015), (.080, .017), (.082, .003)], 10), [.95, .45, .15]))),
}
def weapon_gap(who, path=None):
    """compares the weapons in the published character file with the sizes the tool works with -> '' or what is wrong. Clips rest them on the floor to the centimetre"""
    j = R.header(who, path); o = []
    for w in WEAPONS[who] + (('flask',) if who == 'knight' else ()) if j else ():
        c = [(R.matrix(x)[:3, :3] @ np.array([[(a['min'][0], a['max'][0])[i & 1], (a['min'][1], a['max'][1])[i >> 1 & 1], (a['min'][2], a['max'][2])[i >> 2]] for i in range(8)]).T).T + R.matrix(x)[:3, 3] for x in j['nodes'] if 'mesh' in x and re.split(r'[._]', x.get('name', ''))[0].lower() == w for p in j['meshes'][x['mesh']]['primitives'] for a in [j['accessors'][p['attributes']['POSITION']]]]
        if not c: continue
        c = np.concatenate(c); v = STANDIN[w][1][0]; is_, my = [(u[:, 1].min(), u[:, 1].max(), np.abs(u[:, 0]).max()) for u in (c, v)]
        if max(abs(a - b) for a, b in zip(is_, my)) > .01: o.append(f'the {w} reaches from {is_[0]:.3f} to {is_[1]:.3f} and {is_[2]:.3f} to the side, the tool thinks {my[0]:.3f} to {my[1]:.3f} and {my[2]:.3f}')
    return ', '.join(o)

WEAPONS = {'knight': ('sword', 'shield'), 'oswald': ('mace',)}

# --------------------------------------------------------------------------------------------------------- rasteriser
class Raster:
    def __init__(self, W, H): self.W, self.H = W, H; self.z = np.full(W * H, np.inf, np.float32); self.rgb = np.zeros((W * H, 3), np.float32); self.id = np.zeros(W * H, np.uint8)
    def mesh(self, xy, z, F, col, tag=1, two_sided=True):
        """xy (n,2) pixels, z (n) depth, col (n,3) vertex colours"""
        W, H = self.W, self.H; a, b, c = xy[F[:, 0]], xy[F[:, 1]], xy[F[:, 2]]; ar = (b[:, 0] - a[:, 0]) * (c[:, 1] - a[:, 1]) - (b[:, 1] - a[:, 1]) * (c[:, 0] - a[:, 0])
        lo = np.minimum(np.minimum(a, b), c); hi = np.maximum(np.maximum(a, b), c); ok = (np.abs(ar) > 1e-6) & (hi[:, 0] > 0) & (lo[:, 0] < W) & (hi[:, 1] > 0) & (lo[:, 1] < H) & np.isfinite(ar)
        if not two_sided: ok &= ar < 0
        x0 = np.floor(lo); s = (hi - x0).max(1) + 1; done = 0; pix, dep, tri, bar = [], [], [], []
        for S in (3, 5, 8, 14, 28, 64, 160, 400, 1000):
            k = np.nonzero(ok & (s <= S) & (s > done))[0]; done = S
            if not len(k): continue
            gy, gx = np.mgrid[0:S, 0:S].astype(np.float32) + np.float32(.5); gx, gy = gx.ravel(), gy.ravel()
            for kk in np.array_split(k, max(1, len(k) * S * S // 1500000)):
                px, py = x0[kk, 0, None] + gx, x0[kk, 1, None] + gy; A, B, C = a[kk], b[kk], c[kk]; inv = 1 / ar[kk, None]
                u = ((B[:, 0, None] - px) * (C[:, 1, None] - py) - (B[:, 1, None] - py) * (C[:, 0, None] - px)) * inv; v = ((C[:, 0, None] - px) * (A[:, 1, None] - py) - (C[:, 1, None] - py) * (A[:, 0, None] - px)) * inv; w = 1 - u - v
                i, j = np.nonzero((u >= -1e-4) & (v >= -1e-4) & (w >= -1e-4) & (px >= 0) & (px < W) & (py >= 0) & (py < H))
                if not len(i): continue
                t = F[kk[i]]; uu, vv, ww = u[i, j], v[i, j], w[i, j]; pix.append((py[i, j].astype(np.int64)) * W + px[i, j].astype(np.int64)); dep.append(uu * z[t[:, 0]] + vv * z[t[:, 1]] + ww * z[t[:, 2]]); tri.append(t); bar.append(np.stack([uu, vv, ww], 1))
        if not pix: return
        pix, dep, tri, bar = np.concatenate(pix), np.concatenate(dep).astype(np.float32), np.concatenate(tri), np.concatenate(bar).astype(np.float32)
        zb = np.full(W * H, np.inf, np.float32); np.minimum.at(zb, pix, dep); s = (dep <= zb[pix]) & (dep < self.z[pix]); p, t, q = pix[s], tri[s], bar[s]
        self.z[p] = dep[s]; self.rgb[p] = (col[t] * q[..., None]).sum(1); self.id[p] = tag

class Cam:
    """orthographic (span = visible height in metres) or perspective (eye, fov) camera, pixels from the top left"""
    DIR = {'front': (0, .06, 1), 'q': (-.72, .28, 1), 'ql': (.72, .28, 1), 'side': (-1, .05, 0), 'sidel': (1, .05, 0), 'back': (0, .12, -1), 'bq': (.72, .3, -1), 'bqr': (-.72, .3, -1), 'top': (0, 1, .001), 'low': (-.5, -.2, 1)}
    def __init__(self, view, center, span, W, H, eye=None, fov=40):
        self.W, self.H = W, H; self.c = np.asarray(center, float); self.persp = eye is not None
        d = unit(np.asarray(eye, float) - self.c) if self.persp else unit(self.DIR[view]); self.f = -d; up = np.array([0, 0, 1.]) if view == 'top' else np.array([0, 1., 0]); self.r = unit(cross(self.f, up)); self.u = cross(self.r, self.f)
        self.e = np.asarray(eye, float) if self.persp else None; self.s = H / span if not self.persp else H / 2 / np.tan(np.radians(fov) / 2)
    def project(self, P):
        q = np.asarray(P, float) - (self.e if self.persp else self.c); x, y, z = q @ self.r, q @ self.u, q @ self.f; k = self.s / np.maximum(z, .05) if self.persp else self.s
        return np.stack([self.W / 2 + x * k, self.H / 2 - y * k], -1), z
    def ground(self, W, H):
        """for every pixel of a W x H grid: ground hit x, z (nan when the ray misses the floor)"""
        y, x = np.mgrid[0:H, 0:W]; X = ((x + .5) * self.W / W - self.W / 2) / self.s; Y = (self.H / 2 - (y + .5) * self.H / H) / self.s
        if self.persp: d = self.f + X[..., None] * self.r + Y[..., None] * self.u; o = self.e
        else: d = np.broadcast_to(self.f, X.shape + (3,)); o = self.c + X[..., None] * self.r + Y[..., None] * self.u
        t = np.where(d[..., 1] < -1e-3, -o[..., 1] / np.minimum(d[..., 1], -1e-3), np.nan); t = np.where(self.persp & (t < 0), np.nan, t); return o[..., 0] + t * d[..., 0], o[..., 2] + t * d[..., 2]

LIGHT = unit([-.45, .85, .62])
class Body:
    """skins and draws the character with its stand-in weapons"""
    def __init__(self, who, weapons=None, bulk=0.0, fine=False):
        self.rig = r = R.Rig(who) if fine else R.Rig(who + '_lo'); self.weapons = list(WEAPONS[who.split('_')[0]] if weapons is None else weapons); n = cross(r.V[r.F[:, 1]] - r.V[r.F[:, 0]], r.V[r.F[:, 2]] - r.V[r.F[:, 0]]); N = np.zeros_like(r.V, float)
        for k in range(3): np.add.at(N, r.F[:, k], n)
        self.N = unit(N).astype(np.float32); self.V = (r.V + self.N * bulk).astype(np.float32); self.Wd = np.zeros((len(r.V), len(r.names)), np.float32); [np.add.at(self.Wd, (np.arange(len(r.V)), r.J[:, k]), r.W[:, k]) for k in range(r.J.shape[1])]; side = np.zeros(len(r.V)); arm = np.zeros(len(r.V))
        for i, b in enumerate(r.names):
            w = (r.W * (r.J == i)).sum(1)
            if b[-2:] in ('_l', '_r') and not b.startswith('clavicle'): side += w * (1 if b.endswith('_l') else -1)
        self.col = GREY + np.clip(side, 0, 1)[:, None] * (BLUE - GREY) + np.clip(-side, 0, 1)[:, None] * (ORANGE - GREY); hd = (r.W * (r.J == r.ix['head'])).sum(1); self.col = self.col * (1 - .25 * hd[:, None])
        face = hd * np.clip(self.N[:, 2], 0, 1) ** 2 * (r.V[:, 2] > r.p('head')[2] + .07); self.col = (self.col + face[:, None] * np.array([.35, .3, .1])).astype(np.float32)
    def skin(self, D, P):
        r = self.rig; t = P - np.einsum('mij,mj->mi', D, r.Pr); A = self.Wd @ np.concatenate([D.reshape(-1, 9), t], 1).astype(np.float32); V, N = self.V, self.N; m = lambda x, i: A[:, 3 * i] * x[:, 0] + A[:, 3 * i + 1] * x[:, 1] + A[:, 3 * i + 2] * x[:, 2]
        return np.stack([m(V, i) + A[:, 9 + i] for i in range(3)], 1), np.stack([m(N, i) for i in range(3)], 1)
    def parts(self, D, P, weapons=None):
        """[(V, N or None, F, colour, tag)] in character space for one frame. D (m,3,3), P (m,3)"""
        r = self.rig; V, N = self.skin(D, P); out = [(V, N, r.F, self.col, 1)]
        for i, w in enumerate(self.weapons if weapons is None else weapons):
            s, (v, f, c) = STANDIN[w]; k = r.ix[s]; Rw = D[k] @ r.Rr[k]; out.append((v @ Rw.T + P[k], None, f, c, 2 + i))
        return out

def shade(V, N, F, col, cam):
    if N is None:                                                  # flat-shaded stand-ins: split the vertices
        V = V[F].reshape(-1, 3); col = np.asarray(col)[F].reshape(-1, 3); t = V.reshape(-1, 3, 3); N = np.repeat(unit(cross(t[:, 1] - t[:, 0], t[:, 2] - t[:, 0])), 3, 0); F = np.arange(len(V)).reshape(-1, 3)
        N = N * np.where((N @ -cam.f) < 0, -1, 1)[:, None]; spec = .45
    else: spec = .10
    v = -cam.f if not cam.persp else unit(cam.e - V); nv = np.clip((N * v).sum(-1), 0, 1); d = np.clip(N @ LIGHT, 0, 1); h = unit(LIGHT + v); s = np.clip((N * h).sum(-1), 0, 1) ** 24
    k = .34 + .14 * N[:, 1] + .62 * d + .22 * nv; k = k * (.45 + .55 * np.clip(nv * 2.2, 0, 1)); return V, F, col * k[:, None] + (s * spec)[:, None]

def floor(cam, W, H, shadow=None, step=.5):
    """background + grid (fixed to the world) + soft shadow"""
    f32 = np.float32
    if cam.persp:
        x, z = cam.ground(W, H); ok = np.isfinite(x); gx = [np.abs(np.gradient(a, axis=1)) + np.abs(np.gradient(a, axis=0)) for a in (x, z)]
    else:
        X = ((np.arange(W, dtype=f32) + .5) - W / 2) / cam.s; Y = (H / 2 - (np.arange(H, dtype=f32) + .5)) / cam.s; fy = cam.f[1]
        if fy > -1e-3: return np.broadcast_to(BG.astype(f32), (H, W, 3)).copy()
        t = -(cam.c[1] + Y * cam.u[1]) / fy; row = lambda i: cam.c[i] + Y * cam.u[i] + t * cam.f[i]; x, z = (row(i)[:, None] + X * cam.r[i] for i in (0, 2)); ok = np.ones((H, W), bool); gx = [abs(cam.r[i]) / cam.s + np.abs(np.gradient(row(i)))[:, None] for i in (0, 2)]
    g = np.zeros((H, W), f32)
    with np.errstate(invalid='ignore'):
        for a, ft in ((x, gx[0]), (z, gx[1])): ft = np.maximum(ft, 1e-6); d = np.abs(a / step - np.round(a / step)) * step; l = np.clip(1.1 - d / ft, 0, 1) * np.clip(.06 / ft, 0, 1); l = np.where(np.abs(a) < ft * 1.2, 1.6, l); g = np.maximum(g, l)
        v = np.where(ok, .165 + .06 * g, .118).astype(f32)
        if shadow is not None:
            S, x0, z0, res = shadow; i = np.clip(np.nan_to_num((x - x0) / res, nan=0), 0, S.shape[0] - 1).astype(np.int32); j = np.clip(np.nan_to_num((z - z0) / res, nan=0), 0, S.shape[1] - 1).astype(np.int32); v = v * (1 - .72 * S[i, j] * ok)
    return np.nan_to_num(v)[..., None] * np.array([.97, 1.02, 1.08], f32)
def shadow_of(parts, res=.025, half=2.0):
    """soft contact shadow: everything dropped straight down (slightly along the light), the higher the fainter"""
    P = np.concatenate([p[0] for p in parts]); y = np.maximum(P[:, 1], 0); c = P[:, [0, 2]].mean(0); n = int(2 * half / res); k = LIGHT[[0, 2]] / LIGHT[1] * .35; i = ((P[:, [0, 2]] - y[:, None] * k - c + half) / res).astype(int); i = i[:, 0] * n + i[:, 1]; ok = (i >= 0) & (i < n * n)
    S = np.bincount(i[ok], np.exp(-y[ok] / .11) + .10, n * n).reshape(n, n).astype(np.float32); S[0] = S[-1] = 0; S[:, 0] = S[:, -1] = 0
    for _ in range(3): S = (S + np.roll(S, 1, 0) + np.roll(S, -1, 0)) / 3; S = (S + np.roll(S, 1, 1) + np.roll(S, -1, 1)) / 3
    S = 1 - np.exp(-S * .35); S[:2] = S[-2:] = 0; S[:, :2] = S[:, -2:] = 0; return S, c[0] - half, c[1] - half, res

def picture(parts, cam, SS=2, bg=None, shadow=True, alpha=None, cut=False):
    """one rendered cell (H,W,3). With alpha it is laid over bg instead of a fresh floor. cut = only the figure: (x, y, premultiplied colour, coverage)"""
    base = None if cut else floor(cam, cam.W, cam.H, shadow_of(parts) if shadow else None) if bg is None else bg; pj = []; lo, hi = np.full(2, 1e9), np.full(2, -1e9)
    for V, N, F, col, tag in parts:
        xy, z = cam.project(V); pj.append((xy, z)); lo = np.minimum(lo, xy.min(0)); hi = np.maximum(hi, xy.max(0))
    x0, y0 = max(0, int(lo[0]) - 2), max(0, int(lo[1]) - 2); x1, y1 = min(cam.W, int(hi[0]) + 3), min(cam.H, int(hi[1]) + 3); w, h = x1 - x0, y1 - y0
    if w <= 0 or h <= 0: return (0, 0, None, None) if cut else base
    ra = Raster(w * SS, h * SS)
    for (V, N, F, col, tag), (xy, z) in zip(parts, pj):
        V2, F2, c = shade(V, N, F, col, cam)
        if N is None: xy, z = xy[F].reshape(-1, 2), z[F].reshape(-1)
        ra.mesh(((xy - [x0, y0]) * SS).astype(np.float32), z.astype(np.float32), F2, c.astype(np.float32), tag, two_sided=N is None)
    z = ra.z.reshape(h * SS, w * SS); m = np.isfinite(z)
    if not m.any(): return (0, 0, None, None) if cut else base
    zz = np.where(m, z, z[m].max() + .5); e = np.zeros_like(zz)
    e[1:] = np.maximum(e[1:], zz[:-1] - zz[1:]); e[:-1] = np.maximum(e[:-1], zz[1:] - zz[:-1]); e[:, 1:] = np.maximum(e[:, 1:], zz[:, :-1] - zz[:, 1:]); e[:, :-1] = np.maximum(e[:, :-1], zz[:, 1:] - zz[:, :-1])
    k = m * (1 - .72 * np.clip((e - .05) / .08, 0, 1)); rgb = ra.rgb.reshape(h * SS, w * SS, 3) * k[..., None]; m = m.astype(np.float32)
    dn = (lambda a: (a[::2, ::2] + a[1::2, ::2] + a[::2, 1::2] + a[1::2, 1::2]) * .25) if SS == 2 else (lambda a: a.reshape((h, SS, w, SS) + a.shape[2:]).mean((1, 3))); cov, prem = dn(m), dn(rgb)
    if alpha is not None: cov, prem = cov * alpha, prem * alpha
    if cut: return x0, y0, prem, cov
    base = np.array(base, np.float32); base[y0:y1, x0:x1] = base[y0:y1, x0:x1] * (1 - cov[..., None]) + prem; return base
