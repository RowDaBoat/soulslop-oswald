"""REMACE: the mace in Oswald's hand wears corrected copies of its pictures. Mesh, atlas and the originals stay those of art/weapons, they are only read.

flanges  one bold gilded line around every face, scrolls only in its middle (at five metres they were brown noise), quieter light on them
core     molten gold with white-hot spots instead of orange lava, and the light it throws on the metal around it follows
The picture of the 1997 look is art/weapons/retro/mace.png (black iron, gold borders), nothing to correct there.

python3 art/oswald/remace.py OUT_FOLDER     (needs numpy and PIL; finish.py calls run() inside Blender, which needs neither)     writes mace_base/orm/normal/emit.png and mace_runes_emit.png
"""
import os, sys, json, struct, math
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(os.path.dirname(HERE)); SRC = os.path.join(ROOT, 'art/weapons'); F = np.float32
sys.path.append(os.path.join(ROOT, 'art/smith'))
def load(p):
    """(rows from the top, columns, 3) 0..1, as stored"""
    try: from PIL import Image; return np.asarray(Image.open(p).convert('RGB'), F) / 255
    except ImportError:
        import bpy; im = bpy.data.images.load(p); im.colorspace_settings.name = 'Non-Color'; w, h = im.size; a = np.empty(w * h * im.channels, F); im.pixels.foreach_get(a); a = a.reshape(h, w, -1)[::-1, :, :3].copy(); bpy.data.images.remove(im); return a if a.shape[2] == 3 else np.repeat(a[..., :1], 3, -1)
def save(p, a): from detail import png; os.makedirs(os.path.dirname(p), exist_ok=True); png(p, np.clip(a, 0, 1).astype(F))
lin = lambda c: np.where(c <= .04045, c / 12.92, ((c + .055) / 1.055) ** 2.4).astype(F); enc = lambda c: np.where(c <= .0031308, c * 12.92, 1.055 * np.maximum(c, 1e-9) ** (1 / 2.4) - .055).astype(F)
def sm(a, b, x): t = np.clip((x - a) / (b - a), 0, 1); return t * t * (3 - 2 * t)
def mix(a, b, t): return a + (b - a) * (t[..., None] if np.ndim(t) == 2 and np.ndim(a) == 3 else t)
c3 = lambda *q: np.array(q, F)
def blur(a, s):
    k = np.exp(-.5 * (np.arange(-int(3 * s + 1), int(3 * s + 2)) / s) ** 2).astype(F); k /= k.sum(); r = len(k) // 2
    for ax in (0, 1): p = np.pad(a, [(r, r) if i == ax else (0, 0) for i in range(a.ndim)], 'edge'); a = sum(w * np.take(p, range(i, i + a.shape[ax]), ax) for i, w in enumerate(k))
    return a
def noise(n, cell, seed, octaves=4):
    r, out, amp, tot = np.random.RandomState(seed), np.zeros((n, n), F), 1., 0.
    for _ in range(octaves):
        g = r.uniform(-1, 1, (int(n / cell) + 3,) * 2).astype(F); x = np.arange(n) / cell; i = x.astype(int); f = (x - i).astype(F); f = f * f * (3 - 2 * f); a = g[i][:, i] * (1 - f) + g[i][:, i + 1] * f; b = g[i + 1][:, i] * (1 - f) + g[i + 1][:, i + 1] * f; out += amp * (a * (1 - f[:, None]) + b * f[:, None]); tot += amp; amp *= .55; cell = max(cell / 2, 2)
    return out / tot
def away(out, R):
    """texels to the nearest one where out is true, at most R"""
    H, W = out.shape; i = np.arange(H, dtype=F)[:, None]; up = np.maximum.accumulate(np.where(out, i, F(-1e6)), 0); dn = np.minimum.accumulate(np.where(out, i, F(1e6))[::-1], 0)[::-1]; g = np.minimum(np.minimum(i - up, dn - i), F(R)) ** 2; best = g.copy()
    for k in range(1, R + 1): np.minimum(best[:, k:], g[:, :-k] + k * k, out=best[:, k:]); np.minimum(best[:, :-k], g[:, k:] + k * k, out=best[:, :-k])
    return np.sqrt(best)

def holes(m):
    """what is enclosed by a mask"""
    out = ~m; keep = np.zeros_like(m); keep[0], keep[-1], keep[:, 0], keep[:, -1] = out[0], out[-1], out[:, 0], out[:, -1]
    while True:                                                                                      # sweeps in four directions until nothing more is reached
        old = keep.sum()
        for ax, rev in ((0, 0), (0, 1), (1, 0), (1, 1)):
            k, o = (np.moveaxis(x, ax, 0)[::-1 if rev else 1] for x in (keep, out))
            for i in range(1, len(k)): k[i] |= k[i - 1] & o[i]
        if keep.sum() == old: return out & ~keep

def glb(path):
    b = open(path, 'rb').read(); n = struct.unpack('<I', b[12:16])[0]; J = json.loads(b[20:20 + n]); B = b[28 + n:]; T = {5121: 'u1', 5123: '<u2', 5125: '<u4', 5126: '<f4'}; C = dict(SCALAR=1, VEC2=2, VEC3=3, VEC4=4)
    def acc(i): a = J['accessors'][i]; v = J['bufferViews'][a['bufferView']]; t = np.dtype(T[a['componentType']]); c = C[a['type']]; w = t.itemsize * c; s = v.get('byteStride') or w; q = np.frombuffer(B, np.uint8, s * (a['count'] - 1) + w, v.get('byteOffset', 0) + a.get('byteOffset', 0)); return np.lib.stride_tricks.as_strided(q, (a['count'], w), (s, 1)).copy().view(t).reshape(a['count'], c)
    return J, acc
def raster(uv, val, n):
    """triangles (m, 3, 2) in 0..1 with values (m, 3, k) -> mask and values per texel"""
    M, O = np.zeros((n, n), bool), np.zeros((n, n, val.shape[2]), F)
    for t, w in zip(uv * n - .5, val):
        a, b = np.floor(t.min(0)).astype(int), np.ceil(t.max(0)).astype(int) + 1; a, b = np.maximum(a, 0), np.minimum(b, n); X, Y = np.meshgrid(np.arange(a[0], b[0]), np.arange(a[1], b[1])); d1, d2 = t[1] - t[0], t[2] - t[0]; det = d1[0] * d2[1] - d1[1] * d2[0]
        if abs(det) < 1e-9: continue
        qx, qy = X - t[0, 0], Y - t[0, 1]; u, v = (qx * d2[1] - qy * d2[0]) / det, (qy * d1[0] - qx * d1[1]) / det; ok = (u >= -.002) & (v >= -.002) & (u + v <= 1.002); y, x = Y[ok], X[ok]; M[y, x] = True; O[y, x] = w[0] + u[ok][:, None] * (w[1] - w[0]) + v[ok][:, None] * (w[2] - w[0])
    return M, O

def shapes(n=2048):
    """faces of the flanges: metres inside the gilded line (> 0 = the panel), and the molten core"""
    J, acc = glb(os.path.join(SRC, 'export/mace.glb')); p = next(p for m in J['meshes'] for p in m['primitives'] if J['materials'][p['material']]['name'] == 'mace'); P, U, I = acc(p['attributes']['POSITION']).astype(float), acc(p['attributes']['TEXCOORD_0']).astype(float), acc(p['indices']).ravel().reshape(-1, 3)
    key = np.unique(np.round(U * 8192).astype(int), axis=0, return_inverse=True)[1].ravel(); T = key[I]; lab = np.arange(key.max() + 1)
    while True:
        k = lab[T].min(1); q = lab.copy()
        for j in range(3): np.minimum.at(q, T[:, j], k)
        q = q[q]
        if (q == lab).all(): break
        lab = q
    L = lab[T[:, 0]]; rho = np.hypot(P[:, 0], P[:, 1]); panel, face, core = np.full((n, n), -1., F), np.zeros((n, n), bool), np.zeros((n, n), bool); px = 2112; glow = load(os.path.join(SRC, 'tex/mace_emit.png')).max(-1); best = 0; eye = np.full((n, n), 9., F)
    for l in np.unique(L):
        g = L == l; q = P[I[g]]; z = q[..., 2]; far = rho[I[g]]; A = np.linalg.norm(np.cross(q[:, 1] - q[:, 0], q[:, 2] - q[:, 0]), axis=1).sum() / 2
        if A > .03 and far.max() > .11 and np.ptp(z) > .35:                                             # big and reaches far out: both sides of a flange (several flanges share a chart)
            M, O = raster(U[I[g]], far[..., None], n); hole = holes(M); full = M | hole; d = away(~full, 80); inner = full & (d < 2.5) & (O[..., 0] < far.min() + .006); outer = full & (d < 2.5) & ~inner; q = np.minimum(away(outer, 120) / px - .0255, away(inner, 120) / px - .0145); panel = np.where(M, q, panel); face |= M; eye = np.where(M, np.minimum(eye, away(hole, 60) / px), eye)
        elif A > .01 and far.max() < .10:
            M = raster(U[I[g]], far[..., None], n)[0]; x = float(glow[M].mean()) if M.any() else 0
            if x > best: best, core = x, M
    return panel, face, core, eye

def souls(out, panel, face, core, eye, n=2048):
    T = lambda k: os.path.join(SRC, 'tex', k + '.png'); base, orm, nor, em, rune = lin(load(T('mace_base'))), load(T('mace_orm')), load(T('mace_normal')), lin(load(T('mace_emit'))), lin(load(T('mace_runes_emit'))); lum = base @ c3(.3, .59, .11); q = panel
    # ---- the scrolls stay in the middle of a face. The rest gets the ground that lies between them
    inside = face & (q > -.0095) & (eye > .010); ground = inside & (away(~(lum < .020), 4) > 2.0); w = ground[..., None].astype(F); soft = lambda a, s: blur(a * w, s) / np.maximum(blur(w, s), 1e-3); keep = np.minimum(q, eye - .010); clean = sm(.0165, .0125, keep + .004 * noise(n, 90, 3)) * inside * sm(-.0095, -.0060, q); clean = blur(clean[..., None].astype(F), 1.2)[..., 0]
    grain = noise(n, 60, 5) * .35 + noise(n, 7, 6) * .25; base = mix(base, np.maximum(soft(base, 9) * (1 + grain)[..., None], .004), clean); r = soft(orm, 9); r[..., 1] += .06 * grain; orm = mix(orm, r, clean); flat = nor.copy(); flat[..., :2] = .5 + (soft(nor, 5)[..., :2] - .5) * .5; flat[..., 2] = 1; nor = mix(nor, flat, clean)
    # ---- the line: 5 mm, raised, worn through in a few places
    worn = noise(n, 120, 8) + .5 * noise(n, 14, 9); left = sm(.62, .42, worn) * face; half = .0026; ring = eye - .0052; at = np.where(np.abs(ring) - .0052 < np.abs(q) - half, np.abs(ring) * half / .0052, np.abs(q)); line = sm(half + .0004, half - .0004, at) * left; dirt = sm(half + .0022, half, at) * face; base = mix(base, c3(.006, .005, .004)[None, None] + 0 * base, dirt * .7); tone = .5 + .5 * noise(n, 40, 10); gold = mix(c3(.60, .335, .085)[None, None] + 0 * base, c3(.98, .70, .28)[None, None] + 0 * base, np.clip(tone * .8 + .35 * sm(half, 0, at), 0, 1)); base = mix(base, gold, line)
    orm = mix(orm, np.stack([np.maximum(orm[..., 0], .8), .30 + .16 * tone, np.ones((n, n), F)], -1), line); hgt = blur((np.sqrt(np.clip(1 - (np.abs(q) / half) ** 2, 0, 1)) * line)[..., None], 1.2)[..., 0]; gy, gx = np.gradient(hgt * .0011 * 2112); add = np.stack([-gx, gy], -1); v = nor * 2 - 1; v[..., :2] += add * 1.0; v /= np.maximum(np.linalg.norm(v, axis=-1, keepdims=True), 1e-6); nor = v * .5 + .5
    # ---- light: gold, white where it is hottest. On the flanges it is only a glow that fades outwards, without the drawing
    e = em @ c3(.45, .45, .10); f = face[..., None].astype(F); e = np.where(face, (blur(e[..., None] * f, 12) / np.maximum(blur(f, 12), 1e-3))[..., 0] * .8, e); def_ = lambda x: np.stack([x, x * (.46 + .20 * sm(.04, .45, x)), x * (.10 + .42 * sm(.30, .95, x))], -1)
    hot = em.max(-1); hot = np.clip(hot / max(float(np.percentile(hot[core], 98)), 1e-4), 0, 1.1) if core.any() else hot; em2 = np.where(core[..., None], np.stack([hot ** .9, hot * (.62 + .30 * sm(.15, .9, hot)), hot * (.10 + .66 * sm(.45, 1.0, hot))], -1), def_(e * 1.5)); x = rune.max(-1); rune = np.stack([x, x * (.60 + .28 * sm(.2, .9, x)), x * (.14 + .50 * sm(.45, 1., x))], -1)
    for k_, a in (('base', enc(np.clip(base, 0, 1))), ('orm', orm), ('normal', nor), ('emit', enc(np.clip(em2, 0, 1)))): save(os.path.join(out, f'mace_{k_}.png'), a)
    save(os.path.join(out, 'mace_runes_emit.png'), enc(np.clip(rune, 0, 1)))

def run(out):
    s = shapes(); souls(out, *s); print('  mace: flanges', round(float(s[1].mean()), 3), 'of the atlas, core', round(float(s[2].mean()), 4))
if __name__ == '__main__': run(os.path.abspath(sys.argv[1]))
