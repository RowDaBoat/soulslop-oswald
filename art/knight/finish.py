"""FINISH: from parts to the game asset.

dense mesh (every plate at ~0.1 mm accuracy, exact border/curvature data)  --Cycles, art/smith/materials.py-->  colour, ORM, object space normals in the atlas
low mesh (a subset of the same grids, within the triangle budget)          --rasterised in numpy-->              the same normals in the low mesh's own tangent space
Both share one chart per part, so nothing is ray cast from one to the other and nothing can miss.
"""
import bpy, os, sys, math, time, json, subprocess, shutil, zlib
import numpy as np
from mathutils import Vector, Matrix
from forge import *
import forge, look
SMITH = os.path.join(ROOT, 'art', 'smith'); sys.path.append(SMITH)
import materials, detail, packer, paint, skyline, retro
from detail import png, blur
import re
T0 = time.time()
def log(*a): print(f'[finish {time.time() - T0:6.1f}s]', *a, flush=True)
RETRO_OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'retro')
WORK = os.path.join(os.environ.get('KNIGHT_WORK', '/tmp/oswald-knight'), 'bake')
SHARED = re.compile(r'(Cuisse|Greave|Poleyn|KneeDrum|HeelLame|SabHeel|SabToe|MailKnee|Vambrace|Rerebrace|Couter(?!Wing)|Cuff|Finger_|Glove_|Palm|Metacarpal|Knuckles|Wrist|Thumb_|Buckle|.*Buckle|.*Strap|.*Hinge|Shoe|Sole|Spur|Sab_|Clasp|BesagewStrap|HelmStrap)')
KIND = paint.KIND; TILED = ('mail', 'doublet'); WOOL = ('mantle',)              # skinned cloth with its own sheet (mantle(), wool.mantle)
srgb = lambda x: np.where(x <= .0031308, x * 12.92, 1.055 * np.maximum(x, 1e-9) ** (1 / 2.4) - .055)

# ------------------------------------------------------------------------------------------------------------ cycles bake
def gpu():
    materials.steady()
    p = bpy.context.preferences.addons['cycles'].preferences; p.compute_device_type = 'METAL'; p.get_devices()
    for d in p.devices: d.use = d.type == 'METAL'
    sc = bpy.context.scene; sc.render.engine = 'CYCLES'; sc.cycles.device = 'GPU'; sc.cycles.use_denoising = False; sc.cycles.use_adaptive_sampling = False; sc.cycles.max_bounces = 0
    b = sc.render.bake; b.margin = 0; b.use_clear = False; p.kernel_optimization_level = 'OFF'; b.target = 'IMAGE_TEXTURES'; b.normal_space = 'OBJECT'; b.normal_r, b.normal_g, b.normal_b = 'POS_X', 'POS_Y', 'POS_Z'
def bake(o, W, H, kind, what, samples):
    im = bpy.data.images.new('target', W, H, alpha=True, float_buffer=True, is_data=True); im.pixels.foreach_set(np.full(W * H * 4, -9, np.float32)); im.update()
    for s in o.material_slots:
        nt = s.material.node_tree; t = nt.nodes.get('TARGET') or nt.nodes.new('ShaderNodeTexImage'); t.name = 'TARGET'; t.image = im; nt.nodes.active = t; out, src = nt.nodes['OUT'], nt.nodes['BSDF'] if kind == 'NORMAL' else nt.nodes.get(what); nt.links.new(src.outputs[0], out.inputs[0])
    bpy.context.scene.cycles.samples = samples; bpy.ops.object.select_all(action='DESELECT'); o.select_set(True); bpy.context.view_layer.objects.active = o; o.data.uv_layers.active = o.data.uv_layers['Atlas']; o.data.uv_layers['Atlas'].active_render = True
    bpy.ops.object.bake(type=kind, margin=0, use_clear=False, uv_layer='Atlas'); a = np.empty(W * H * 4, np.float32); im.pixels.foreach_get(a); bpy.data.images.remove(im); a = a.reshape(H, W, 4); a[..., 3] = a[..., 0] > -5; a[..., :3] = np.where(a[..., 3:] > 0, a[..., :3], 0); return a

def halve(a):
    """half size through a 1 3 3 1 filter, only covered texels count. Lines and pits thinner than a texel turn into soft lines instead of dots"""
    a[..., :3] *= a[..., 3:]
    for ax in (0, 1): p = np.moveaxis(a, ax, 0); p = np.concatenate([p[:1], p, p[-1:]]); a = np.moveaxis((p[0:-3:2] + 3 * p[1:-2:2] + 3 * p[2:-1:2] + p[3::2]) / 8, 0, ax)
    a = np.ascontiguousarray(a); a[..., :3] /= np.maximum(a[..., 3:], 1e-6); a[..., 3] = a[..., 3] > .28; return a

def pushpull(a, m):
    a = a * m[..., None]; lv = [(a, m.astype(np.float32))]
    while min(lv[-1][0].shape[:2]) > 1 and not lv[-1][0].shape[0] % 2 | lv[-1][0].shape[1] % 2: x, w = lv[-1]; h, n = x.shape[0] // 2, x.shape[1] // 2; w2 = w.reshape(h, 2, n, 2).sum((1, 3)); x2 = x.reshape(h, 2, n, 2, -1).sum((1, 3)); lv.append((x2 / np.maximum(w2, 1e-6)[..., None], (w2 > 0).astype(np.float32)))
    x, w = lv[-1]; up = np.where(w[..., None] > 0, x, x.sum((0, 1)) / max(float(w.sum()), 1.))
    for x, w in lv[-2::-1]: up = np.repeat(np.repeat(up, 2, 0), 2, 1); up = np.where(w[..., None] > 0, x, up)
    return up
def dilate(a, m, n=5):
    a = a.copy(); m = m.astype(np.float32).copy()
    for _ in range(n):
        s, c = np.zeros_like(a), np.zeros(m.shape, np.float32)
        for d in ((0, 1), (0, -1), (1, 0), (-1, 0), (1, 1), (1, -1), (-1, 1), (-1, -1)): r = np.roll(m, d, (0, 1)); s += np.roll(a, d, (0, 1)) * r[..., None]; c += r
        g = (m == 0) & (c > 0); a[g] = s[g] / c[g][:, None]; m = np.where(g, 1, m)
    return pushpull(a, m)

def raster(uv, W, H):
    """uv: (n, 3, 2) in 0..1. returns triangle index (-1 = none) and barycentrics per texel"""
    P = uv * [W, H] - .5; lo = np.floor(P.min(1)).astype(int); hi = np.ceil(P.max(1)).astype(int); sz = np.maximum((hi - lo).max(1) + 1, 1); T = np.full((H, W), -1, np.int32); B = np.zeros((H, W, 2), np.float32); order = np.argsort(sz); i = 0
    d1, d2 = P[:, 1] - P[:, 0], P[:, 2] - P[:, 0]; det = d1[:, 0] * d2[:, 1] - d1[:, 1] * d2[:, 0]; det = np.where(np.abs(det) < 1e-12, 1e-12, det)
    while i < len(order):
        k = 4
        while k < sz[order[i]]: k *= 2
        j = int(np.searchsorted(sz[order], k, 'right')); j = min(j, i + max(int(3e6 // (k * k)), 1)); t = order[i:j]; g = np.stack(np.meshgrid(np.arange(k), np.arange(k)), -1).reshape(-1, 2); X = lo[t][:, None] + g[None]; q = X - P[t, 0][:, None]
        u = (q[..., 0] * d2[t, 1][:, None] - q[..., 1] * d2[t, 0][:, None]) / det[t][:, None]; v = (q[..., 1] * d1[t, 0][:, None] - q[..., 0] * d1[t, 1][:, None]) / det[t][:, None]; e = 1e-4; ok = (u >= -e) & (v >= -e) & (u + v <= 1 + e) & (X[..., 0] >= 0) & (X[..., 1] >= 0) & (X[..., 0] < W) & (X[..., 1] < H)
        a, b = np.where(ok); T[X[a, b, 1], X[a, b, 0]] = t[a]; B[X[a, b, 1], X[a, b, 0]] = np.stack([u[a, b], v[a, b]], 1); i = j
    return T, B

# ------------------------------------------------------------------------------------------------------------------ meshes
ORN = materials.ORN
# value of the whole plate, share of its rim that may be rubbed bright. Cuirass, helm and greaves are the measure (1, 1). Shoulders, elbow fans and rear plates face the light more than anything else on him: a touch darker, with fewer bright rims, they get the same value in the picture
LOOK = [(re.compile(k), v) for k, v in (('Scapular|RearLame', (.80, .25)), ('Pauldron|Haute|Spaudler', (.86, .60)), ('CouterWing', (.88, .50)), ('Couter|Rerebrace', (.94, .60)), ('Tasset', (1.0, .50)), ('Sab|Spur', (.94, .50)), ('Metacarpal|Knuckles|Finger|Cuff|Wrist|Thumb', (.90, .50)), ('PoleynWing', (.92, .42)), ('Skull|Brow|Visor|Nape|NeckLame|Bevor', (.96, .75)))]
# What the camera of the game sees: it follows him two paces behind, in a dim hall. Helm, shoulders and arms stand out against the floor only if their steel is clearly lighter than that of the trunk: measured with lockon.mjs.
# With the left arm in front the rear plates of the left shoulder mirror the fires of the altar: they stay dark, or a patch the colour of skin shines there. A lower gain is not enough, the light grazes the plate: RearLame.L is charred to a dull black (strip.z .35, paint.kn_metal).
# lift = gain of the base colour (soft limit in paint.kn_metal, recesses are lifted less), wide = 1: bright strokes on its borders are 3 to 5 mm wide instead of 1 to 3, the finer ones vanish at that distance
LIFT = [(re.compile(k), v) for k, v in (('Skull|Brow|Visor', (2.60, .80)), ('Nape|NeckLame|Bevor|Gorget', (2.55, .70)), ('Pauldron|Haute|Spaudler', (3.0, 1.0)), (r'Scapular\.L', (.80, .0)), (r'RearLame\.L', (1.0, .0)), ('Scapular', (1.50, .0)), ('RearLame', (1.90, .35)), ('Couter|Rerebrace', (2.75, .80)), ('Vambrace|Cuff|Metacarpal|Knuckles|Finger|Thumb|Wrist', (1.95, .60)), ('Breast|Plackart|Fauld|Back|Culet|Besagew', (1.55, .40)), ('Tasset|Cuisse|Greave|Sab|Spur|Poleyn|Knee|Heel', (1.22, .30)))]
def part_attrs(p, r, c, i):
    ix = np.ix_(r, c); n = len(r) * len(c); g = lambda k: p.at[k][ix].ravel(); d = dict(wear=1., grime=1., rust=1., etch=0., trim=0., orn=''); d.update(p.props); uv = p.UV[ix].reshape(-1, 2); row = ORN.index(d['orn']) if d['orn'] in ORN else -1.
    sd = (zlib.crc32(p.name.encode()) % 9973) / 9973.; return dict(edge=g('edge'), sides=np.stack([g('da'), g('db'), 0 * g('da')], 1), strip=np.concatenate([uv, np.full((n, 1), .35 if p.name.startswith('RearLame.L') else .10 if p.name.startswith('Scapular') else 0.)], 1), curv=np.stack([g('cvx'), g('ccv'), 0 * g('cvx')], 1), seed=np.full(n, sd), p1=np.tile([d['trim'], row, d['wear']], (n, 1)), p2=np.tile([d['grime'], d['rust'], d['etch']], (n, 1)), tear=np.zeros(n), hole=g('hole') if 'hole' in p.at else np.zeros(n), gash=np.stack([g('gs'), g('gm'), g('gd') if 'gd' in p.at else 0 * g('gm')], 1) if 'gs' in p.at else np.zeros((n, 3)), kn=np.stack([np.full(n, x) for x in next((v for k, v in LOOK if k.match(p.name)), (1., 1.))] + [g('hid') if 'hid' in p.at else np.zeros(n)], 1), kl=np.stack([np.full(n, x) for x in next((v for k, v in LIFT if k.match(p.name)), (1., 0.))] + [g('ed') if 'ed' in p.at else np.zeros(n)], 1))
def material_index(items, kinds): return np.concatenate([np.full(2 * (len(r) - 1) * (len(c) - 1), kinds.index(KIND.get(p.mat, p.mat))) for p, r, c in items])

def rivet_grids(seg, rings):
    U = rivet_part(seg, rings); nt, ns = U.shape[:2]; idx = np.arange(nt * ns).reshape(nt, ns); q = np.stack([idx[:-1, :-1], idx[1:, :-1], idx[1:, 1:], idx[:-1, 1:]], -1).reshape(-1, 4); F = np.concatenate([q[:, [0, 1, 2]], q[:, [0, 2, 3]]]); F = F[((F < ns).sum(1) < 2)]; uv = U[..., :2] * (1 + .30 * (1 - U[..., 2:]) ** 2); return U.reshape(-1, 3), F, uv.reshape(-1, 2)
def rings_(r): return 2 if r[3] >= .0040 else 1                               # small rivets are a low cone with the normals of a dome
def seg_(r): return GAD if .0074 <= r[3] < .0090 and r[5] == 'steel' else 9 if r[3] >= .0045 else 8 if r[3] >= .0040 else 6          # the big ones on belts are seen from close by
def rivet_mesh(seg, rings, list_, chart=None):
    """merged rivets. chart = {mat: (centre uv, radius uv)}"""
    V, N, T, Fs, bl, mt = [], [], [], [], [], []; base = 0
    for i, (c, n, b, r, h, m) in enumerate(list_):
        U, F, uv = rivet_grids(seg or seg_(list_[i]), rings or rings_(list_[i]))
        a = (zlib.crc32(np.round(np.asarray(c), 4).tobytes()) % 628) / 100.; t = unit(np.cross(n, [.31, .77, .55])); s = np.cross(n, t); t, s = t * math.cos(a) + s * math.sin(a), s * math.cos(a) - t * math.sin(a); V.append(c - n * .0005 + t * U[:, :1] * r + s * U[:, 1:2] * r + n * U[:, 2:] * r * h); nn = np.stack([U[:, 0] * h, U[:, 1] * h, U[:, 2]], 1) if len(U) % (GAD + 1) or (seg or seg_(list_[i])) != GAD else np.concatenate([np.stack([U[:, 0] * h, U[:, 1] * h, np.sqrt(U[:, 0] ** 2 + U[:, 1] ** 2 + .010)], 1)[:-GAD - 1], np.stack([U[-GAD - 1:, 0], U[-GAD - 1:, 1], .3 + 0 * U[-GAD - 1:, 2]], 1)]); N.append(unit(t * nn[:, :1] + s * nn[:, 1:2] + n * nn[:, 2:])); T.append(chart[m][0] + uv * chart[m][1] if chart else uv * r); Fs.append(F + base); base += len(U); bl.append(({b: None} if isinstance(b, str) else {k: np.full(len(U), w_, np.float32) for k, w_ in b.items()}, len(U))); mt += [m] * len(F)
    return np.concatenate(V), np.concatenate(N), np.concatenate(T), np.concatenate(Fs), bl, mt

MEMO = {}
def pick(p, t, inner=False):
    """forge.select with a memory on disk: most plates did not change since the last run"""
    k = (zlib.crc32(p.P.tobytes()), zlib.crc32(p.PL.tobytes()), round(t / p.imp * 1e7), inner)
    if k not in MEMO: MEMO[k] = select(p, t, inner)
    return MEMO[k]
def remember(load):
    import pickle; f = os.path.join(WORK, 'select.pkl')
    if load and os.path.exists(f): MEMO.update(pickle.load(open(f, 'rb')))
    if not load: pickle.dump(MEMO, open(f, 'wb'), -1)

# where triangles matter: outlines the camera meets, against what lies under the cape or inside a fist
WEIGHT = [(re.compile(k), w) for k, w in (('Skull|Brow', 1.6), ('Haute|Spur|Visor', 1.25), ('Pauldron|Scapular|RearLame|Nape', 1.10), ('TassetF[12]|TassetB|Wrist|Thumb', .70), ('Metacarpal|SabToe|SabHeel', .80), ('Back|Culet|Gorget|CouterD|Fauld_[45]', .60), ('Finger|Glove|Palm|GreaveB|TabardFlap|Shoe|Sole|Dag|Pouch', .80))]
# least baked light of parts that a pose uncovers: their occlusion was baked in the rest pose, where something else lies over them
MOVES = [(re.compile(k), x) for k, x in (('TassetF[12]', .80), ('Fauld', .40), ('KneeDrum|CouterDrum|HeelLame|RearLame', .62), ('PoleynU|PoleynD|CouterU|CouterD|Tasset[FB]|Shoe', .45), ('Nape|NeckLame|Scapular|Spaudler|Rerebrace|Vambrace|BevorLame|Metacarpal|Knuckles|Wrist|Thumb|Finger|Cuff|Greave|Sab_', .28))]
REV = 3                                                                       # raise it when forge.refine changes
def lean(p, t):
    """forge.refine with the same memory"""
    t = t / next((w for k, w in WEIGHT if k.match(p.name)), 1.)
    k = (zlib.crc32(p.PL.tobytes()), round(t / p.imp * 1e7), tuple(getattr(p, 'rows', [])), tuple(getattr(p, 'cols', [])), getattr(p, 'free', None), forge.OUTLINE, REV)
    if k not in MEMO: MEMO[k] = refine(p, t)
    return MEMO[k]
def fit(parts, target):
    """tolerance at which all parts together have about target triangles. Always starts from the tolerance of the delivered knight (56 600 triangles) and never from the last run: the same source must give the same mesh in any work folder"""
    f = os.path.join(WORK, 'tolerance.txt'); t = .0022355992567260315
    for _ in range(7):
        n = sum(lean(p, t)[3] for p in parts)
        if target * .985 < n <= target: break
        t *= (n / (target * .993)) ** 1.25
    open(f, 'w').write(repr(t)); return t

def tuck_under(V, N, own, tree, owner, d=.0024, D=.0090):
    """game mesh: what lies hidden under another plate is pushed inwards a little. The chords of a coarse mesh cut through a gap of one millimetre otherwise, and a lower lame shows in the middle of the upper one.
    V N own = vertices, normals and part of each vertex. tree, owner = forge.soup of the dense parts"""
    V = V.copy(); n = 0
    for i in range(len(V)):
        x, u = V[i], N[i]; h = tree.ray_cast((x + u * 3e-4).tolist(), u.tolist(), D)
        if h[0] is None or owner[h[2]] == own[i]: continue
        left, q, room = .012, x - u * 3e-4, 1.
        while left > 0:                                                       # not into what lies below it
            l = tree.ray_cast(q.tolist(), (-u).tolist(), left)
            if l[0] is None: break
            if owner[l[2]] != own[i]: room = float((x - np.array(l[0])) @ u); break
            left -= l[3] + 1e-5; q = np.array(l[0]) - u * 1e-5
        V[i] = x - u * min(d, max(.42 * room, 0)); n += 1
    return V, n

def tangent_space(me, Ti, Bc, n):
    """object space normals n (one per texel) -> the frame of the game mesh. Ti, Bc = triangle and barycentrics of every texel (raster)"""
    H, W = Ti.shape; ok = Ti >= 0; me.calc_tangents(uvmap='UVMap'); nl = len(me.loops); g = lambda k, z: (lambda a: (me.loops.foreach_get(k, a), a.reshape(-1, z) if z > 1 else a)[1])(np.empty(nl * z, np.float32)); lt, ln_, ls = g('tangent', 3).reshape(-1, 3, 3), g('normal', 3).reshape(-1, 3, 3), g('bitangent_sign', 1).reshape(-1, 3)[:, 0]
    w = np.stack([1 - Bc.sum(-1), Bc[..., 0], Bc[..., 1]], -1); t_ = np.zeros((H, W, 7), np.float32); ti = Ti[ok]; t_[ok] = np.concatenate([np.einsum('ij,ijk->ik', w[ok], lt[ti]), np.einsum('ij,ijk->ik', w[ok], ln_[ti]), ls[ti][:, None]], 1); t_ = dilate(t_, ok, 4); T, Nn, sg = unit(t_[..., :3]), unit(t_[..., 3:6]), np.where(t_[..., 6] < 0, -1., 1.)[..., None]
    Bt = np.cross(Nn, T) * sg; det = np.sum(np.cross(T, Bt) * Nn, -1, keepdims=True); tn = np.concatenate([np.sum(np.cross(Bt, Nn) * n, -1, keepdims=True), np.sum(np.cross(Nn, T) * n, -1, keepdims=True), np.sum(np.cross(T, Bt) * n, -1, keepdims=True)], -1) / np.where(np.abs(det) < 1e-6, 1, det); tn = unit(tn); tn[..., 2] = np.maximum(tn[..., 2], .08); return unit(tn).astype(np.float32)

def ao_nodes(m):
    """material that bakes the occlusion over two distances into red and green"""
    m.use_nodes = True; nt = m.node_tree; nt.nodes.clear(); ou = nt.nodes.new('ShaderNodeOutputMaterial'); ou.name = 'OUT'; e = nt.nodes.new('ShaderNodeEmission'); e.name = 'BAKE_ao'; c = nt.nodes.new('ShaderNodeCombineColor'); nt.links.new(c.outputs[0], e.inputs[0])
    for i, (d, k) in enumerate(((.09, 6), (.014, 4))): a = nt.nodes.new('ShaderNodeAmbientOcclusion'); a.samples = k; a.inputs['Distance'].default_value = d; nt.links.new(a.outputs['AO'], c.inputs[i])

class Mantle:
    """cowl, mantle and the flap of the tabard: skinned wool with its own mesh (Knight_mantle), its own sheet of cloth and the paint of the cape (wool.mantle). The strip of cloth is laid out in metres, so weave and stitches have the size they have on the cape"""
    W, H, M = 2048, 768, 8
    def __init__(s, parts, thin, over, first, final):
        s.parts, s.final = parts, final; c = next(p for p in parts if p.name == 'Cowl'); s.px = (s.W - 2 * s.M) / float(np.ptp(c.UV[..., 0])); s.at = {'Cowl': (s.M, s.M), 'TabardFlap': (24, 262)}
        it = [(p, q[0], q[1]) for p, q in zip(parts, thin)]; G = gather(it, True); n = [len(r) * len(k) for _, r, k in it]; st = np.r_[0, np.cumsum(n)]; own = np.repeat(np.arange(len(it)), n); V, _ = tuck_under(G['V'], G['N'], own + first, *over); F = np.concatenate([st[i] + q[2] for i, q in enumerate(thin)])[G['F']]; F = F[np.linalg.norm(np.cross(V[F[:, 1]] - V[F[:, 0]], V[F[:, 2]] - V[F[:, 0]]), axis=1) > 1e-11]; s.F = F
        s.A = np.concatenate([s.place(p, r, k) for p, r, k in it]); me = fast_mesh('Knight_mantle', V, F, G['N'], {'UVMap': s.A}); s.low = bpy.data.objects.new('Knight_mantle', me); bpy.context.scene.collection.objects.link(s.low); weights(s.low, G['blocks']); rigged(s.low); s.low.data.materials.append(bpy.data.materials.new('knight_cloth_mantle')); s.low.hide_render = True
        it = [(p, *pick(p, .00015, True)) for p in parts]; G = gather(it); s.dA = np.concatenate([s.place(p, r, k) for p, r, k in it]); s.dF, s.dN = G['F'], G['N']; g = lambda k, d: np.concatenate([(p.at[k] if k in p.at else np.full(p.P.shape[:2], d))[np.ix_(r, c)].ravel() for p, r, c in it]); s.f = dict(xm=np.concatenate([(p.at['xm'] if 'xm' in p.at else p.UV[..., 0])[np.ix_(r, c)].ravel() for p, r, c in it]), ym=np.concatenate([(p.at['ym'] if 'ym' in p.at else p.UV[..., 1])[np.ix_(r, c)].ravel() for p, r, c in it]), cut=g('cut', 9.), swag=g('swag', .5), hem=np.minimum(g('da', 9.), g('db', 9.)), flap=np.concatenate([np.full(len(r) * len(c), float(p.name != 'Cowl')) for p, r, c in it]))
        d = fast_mesh('DenseMantle', G['V'], G['F'], G['N'], {'Atlas': s.dA}); s.dense = bpy.data.objects.new('DenseMantle', d); bpy.context.scene.collection.objects.link(s.dense); d.materials.append(bpy.data.materials.new('mantle_ao'))
    def place(s, p, r, c): uv = p.UV[np.ix_(r, c)].reshape(-1, 2); x0, y0 = s.at[p.name]; return np.stack([((uv[:, 0] - p.UV[..., 0].min()) * s.px + x0) / s.W, 1 - ((p.UV[..., 1].max() - uv[:, 1]) * s.px + y0) / s.H], 1)
    def paint(s, q):
        import wool, cloth; W, H = s.W, s.H; ao_nodes(s.dense.data.materials[0]); ao = bake(s.dense, W // 2, H // 2, 'EMIT', 'BAKE_ao', 16 * q); ao = dilate(ao[..., :3], ao[..., 3] > .5, 4)[..., :2]; ao = blur(ao, 1.2, (False, False)); ao = np.repeat(np.repeat(ao, 2, 0), 2, 1); ao = blur(np.clip(ao[..., 0], 0, 1) ** .8 * (.35 + .65 * np.clip(ao[..., 1], 0, 1)), 1.0, (False, False))
        Ti, Bc = raster(s.dA[s.dF], W, H); ok = Ti >= 0; w = np.stack([1 - Bc.sum(-1), Bc[..., 0], Bc[..., 1]], -1)[ok]; t = s.dF[Ti[ok]]; f = np.zeros((H, W, 9), np.float32); f[ok] = np.concatenate([np.sum(w[..., None] * np.stack([s.f[k][t] for k in ('cut', 'swag', 'hem', 'flap', 'xm', 'ym')], -1), 1), np.einsum('ij,ijk->ik', w, s.dN[t])], 1); f = dilate(f, ok, 12); n = unit(f[..., 6:])
        Ti, Bc = raster(s.A[s.F], W, H); tn = tangent_space(s.low.data, Ti, Bc, n); up = lambda a: a[::-1]; f, tn, ao, okd = up(f), up(tn), up(ao), up(ok); yy, xx = np.indices((H, W), np.float32); c = next(p for p in s.parts if p.name == 'Cowl'); u0 = float(c.UV[..., 0].min()); sw = f[..., 1]; hollow = wool.sm(.03, .30, blur(sw, 13, (False, False)) - sw)
        F = dict(x=(xx + .5 - s.M) / s.px + u0, y=(yy + .5 - s.M) / s.px, px=s.px, xm=f[..., 4], ym=f[..., 5], cut=f[..., 0], swag=sw, hollow=hollow, ao=ao, nx=tn[..., 0], ny=tn[..., 1], nz=np.maximum(tn[..., 2], .25), ok=okd, flap=f[..., 3] > .5, hem=f[..., 2], rows=(s.M + 2, H), rips=[(float(cloth.spread(x + 180.)), h, hw, sl) for x, h, hw, sl in cloth.RIPS])
        np.savez_compressed(os.path.join(WORK, 'mantle_in.npz'), **{k: (v.astype(np.float16) if isinstance(v, np.ndarray) and v.dtype == np.float32 and k not in ('x', 'y', 'xm', 'ym') else v) for k, v in F.items()}); r = wool.mantle(WORK, F, W, H); shutil.copyfile(r['retro'], os.path.join(RETRO_OUT, 'knight_cloth_mantle.png')); bpy.data.objects.remove(s.dense); log('mantle painted'); return {k: r[k] for k in ('base', 'orm', 'normal')}

def make(B, extra_low=0, res=2048, final=False, target=52000, out=None, only=None, stage='all', tight=False):
    os.makedirs(WORK, exist_ok=True); atlas = [p for p in PARTS if p.mat not in TILED + WOOL]; tiled = [p for p in PARTS if p.mat in TILED]; soft_ = [p for p in PARTS if p.mat in WOOL]; sc = bpy.context.scene; rig = bpy.data.objects['Rig']; rig.data.pose_position = 'REST'
    for n in ('Body', 'Tights', 'Skirt'): bpy.data.objects[n].hide_render = True
    kinds = sorted({KIND.get(p.mat, p.mat) for p in atlas} | {'kn_steel', 'kn_brass'}, key=lambda k: (k not in materials.METALS, k)); rmat = sorted({r[5] for r in RIVETS}); nr = sum(len(rivet_grids(seg_(r), rings_(r))[1]) for r in RIVETS)
    remember(True); tol = fit(atlas + soft_, target - nr); thin = [lean(p, tol) for p in atlas]; low = [(p, q[0], q[1]) for p, q in zip(atlas, thin)]; dense = [(p, *pick(p, .00010 if final else .00020, True)) for p in atlas]; remember(False); log('low', sum(q[3] for q in thin), '+ rivets', nr, 'tolerance mm', round(tol * 1000, 3), 'dense', count([(r, c) for _, r, c in dense]))
    # ---- small parts that exist on both sides share one chart (the right one is an exact mirror image)
    names = {p.name: i for i, (p, _, _) in enumerate(low)}; twin = {}
    for i, (p, r, c) in enumerate(low):
        j = names.get(p.name.replace('.R', '.L')) if '.R' in p.name and SHARED.match(p.name) else None
        if j is not None and low[j][0].UV.shape == p.UV.shape and np.array_equal(low[j][1], r) and np.array_equal(low[j][2], c): twin[i] = j
    own = [i for i in range(len(low)) if i not in twin]; log('charts', len(own), '+', len(twin), 'shared')
    # ---- low mesh, packed
    G = gather(low, True); dens = np.concatenate([np.full(len(r) * len(c), p.dens) for p, r, c in low]); UV = G['UV'] * dens[:, None]; mv = len(G['V']); masters = []; start = np.concatenate([[0], np.cumsum([len(r) * len(c) for _, r, c in low])])
    V, N, F, bl = G['V'], G['N'], G['F'], G['blocks']; mi = material_index(low, kinds)
    for k, m in enumerate(rmat):                                             # one master chart per rivet metal, far away from the body
        v, n, t, f, _, _ = rivet_mesh(8, 3, [(np.array([3. + k, 0, 1.]), np.array([0, 0, 1.]), 'root', .0042, .62, m)]); masters.append((len(V), len(v))); F = np.concatenate([F, f + len(V)]); V, N, UV = np.concatenate([V, v]), np.concatenate([N, n]), np.concatenate([UV, t * 2.4]); mi = np.concatenate([mi, np.full(len(f), kinds.index(KIND.get(m, m)))])
    blocks = [(start[i], start[i + 1] - start[i], (len(low[i][1]), len(low[i][2]))) for i in own] + [(a0, n, (-1, 9)) for a0, n in masters]; A = np.zeros((len(V), 2))
    if tight:
        isl = np.full(len(V), -1); [isl.__setitem__(slice(a0, a0 + n), k) for k, (a0, n, _) in enumerate(blocks)]; T = UV[F]; e1, e2 = T[:, 1] - T[:, 0], T[:, 2] - T[:, 0]; good = (np.abs(e1[:, 0] * e2[:, 1] - e1[:, 1] * e2[:, 0]) > 1e-12) & (isl[F[:, 0]] >= 0); K = packer.pack(T[good], isl[F[good][:, 0]], 6, res); q = isl >= 0
        A[q] = np.einsum('nij,nj->ni', K['R'][isl[q]], UV[q]) * float(K['s']) + K['t'][isl[q]]; log('packed', len(blocks), 'charts, fill', round(float(K['fill']), 3))
    else:
        for (a0, n, _), (M, t) in zip(blocks, skyline.pack([UV[a0:a0 + n].reshape(*sh, 2) for a0, n, sh in blocks], 6, res, log=log)[0]): A[a0:a0 + n] = UV[a0:a0 + n] @ M.T + t
    for i, j in twin.items(): A[start[i]:start[i + 1]] = A[start[j]:start[j + 1]]
    def similarity(a, b): ca, cb = a.mean(0), b.mean(0); x, y = a - ca, b - cb; d = (x * x).sum(); c = (x * y).sum() / d; s = (x[:, 0] * y[:, 1] - x[:, 1] * y[:, 0]).sum() / d; return lambda q: (q - ca) @ np.array([[c, s], [-s, c]]) + cb, math.hypot(c, s)
    k = 0; X = []; scale = []
    for p, r, c in low: n = len(r) * len(c); f, sc_ = similarity(UV[k:k + n], A[k:k + n]); X.append((f, p.dens)); scale.append(sc_); k += n
    chart = {}
    for (a0, n), m in zip(masters, rmat): f, s_ = similarity(UV[a0:a0 + n], A[a0:a0 + n]); chart[m] = (f(np.zeros((1, 2)))[0], s_ * .0042 * 2.4)
    log('texels per metre', round(float(np.median(scale)) * res))
    # ---- final low mesh = plates + rivets
    V, N, F, A_, mi_ = V[:mv], N[:mv], np.concatenate([start[i] + q[2] for i, q in enumerate(thin)])[F[:len(G['F'])]], A[:mv], mi[:len(G['F'])]        # every row keeps only the columns it needs
    over = soup(atlas + soft_); V, hidden = tuck_under(V, N, np.repeat(np.arange(len(low)), np.diff(start)), *over); log('tucked under', hidden, 'of', len(V), 'vertices')
    if RIVETS: v, n, t, f, b2, mt = rivet_mesh(0, 0, RIVETS, chart); F = np.concatenate([F, f + mv]); V, N, A_ = np.concatenate([V, v]), np.concatenate([N, n]), np.concatenate([A_, t]); bl = bl + b2; mi_ = np.concatenate([mi_, [kinds.index(KIND.get(m, m)) for m in mt]])
    solid = np.linalg.norm(np.cross(V[F[:, 1]] - V[F[:, 0]], V[F[:, 2]] - V[F[:, 0]]), axis=1) > 1e-11; nplate = int(solid[:len(G['F'])].sum()); F, mi_ = F[solid], mi_[solid]                    # closed strap ends and poles leave a few triangles without area
    me = fast_mesh('Knight_plate', V, F, N, {'UVMap': A_}); L = bpy.data.objects.new('Knight_plate', me); sc.collection.objects.link(L); weights(L, bl); rigged(L); soft = np.array([k not in materials.METALS for k in kinds]); mats = [bpy.data.materials.new('knight_plate'), bpy.data.materials.new('knight_plate_soft')]
    for m in mats: me.materials.append(m)
    me.polygons.foreach_set('material_index', soft[mi_].astype(np.int32)); L.hide_render = True
    # ---- dense mesh
    dense, X = [dense[i] for i in own], [X[i] for i in own]; D = gather(dense); Au = np.concatenate([f(p.UV[np.ix_(r, c)].reshape(-1, 2) * d) for (p, r, c), (f, d) in zip(dense, X)]); at = [part_attrs(p, r, c, i) for i, (p, r, c) in enumerate(dense)]; at = {k: np.concatenate([a[k] for a in at]) for k in at[0]}; dV, dN, dF, dU, dm = D['V'], D['N'], D['F'], D['UV'], material_index(dense, kinds)
    for (m, (cu, ru)), k in zip(chart.items(), range(9)):
        u, f, uv = rivet_grids(24, 10); r = .0042; n = len(u); dF = np.concatenate([dF, f + len(dV)]); dV = np.concatenate([dV, np.array([3. + k, 0, 1.]) + u * [r, r, r * .62]]); dN = np.concatenate([dN, unit(u * [.62, .62, 1])]); Au = np.concatenate([Au, cu + uv * ru]); dU = np.concatenate([dU, uv * r]); dm = np.concatenate([dm, np.full(len(f), kinds.index(KIND.get(m, m)))])
        ed = np.where(u[:, 2] < .25, .004, .0015); add = dict(edge=ed, sides=np.full((n, 3), 9.), strip=np.zeros((n, 3)), curv=np.stack([95 * u[:, 2] ** 2, 0 * ed + 40 * (u[:, 2] < .15), 0 * ed], 1), seed=np.full(n, .37 + .2 * k), p1=np.tile([0, -1., 1.], (n, 1)), p2=np.tile([1., 1., 0], (n, 1)), tear=np.zeros(n), hole=np.zeros(n), gash=np.zeros((n, 3)), kn=np.tile([1., 1., 0.], (n, 1)), kl=np.tile([1.4, 0., 0.], (n, 1))); at = {q: np.concatenate([at[q], add[q]]) for q in at}
    dm_ = fast_mesh('Dense', dV, dF, dN, {'UVMap': dU, 'Atlas': Au}, at); O = bpy.data.objects.new('Dense', dm_); sc.collection.objects.link(O); log('dense mesh', len(dF), 'tris')
    for k in kinds: m = bpy.data.materials.new(k); m.use_nodes = True; dm_.materials.append(m)
    dm_.polygons.foreach_set('material_index', dm.astype(np.int32)); occ = []
    if RIVETS: v, n, t, f, _, _ = rivet_mesh(8, 2, RIVETS); q = bpy.data.objects.new('OccRivets', fast_mesh('OccRivets', v, f)); sc.collection.objects.link(q); occ.append(q)
    # ---- tiled underlayer
    tile_objs = []
    for m in TILED:
        it = [(p, *select(p, .0022)) for p in tiled if p.mat == m]
        if not it: continue
        g = gather(it, True); q = bpy.data.objects.new('Knight_' + m, fast_mesh('Knight_' + m, g['V'], g['F'], g['N'], {'UVMap': g['UV'] / (detail.MAIL_TILE[0] * .62 if m == 'mail' else .12)})); sc.collection.objects.link(q); weights(q, g['blocks']); rigged(q); q.data.materials.append(bpy.data.materials.new('knight_' + m)); tile_objs.append(q); log(q.name, len(g['F']), 'tris')
    cl_ = Mantle(soft_, [lean(p, tol) for p in soft_], over, len(atlas), final) if soft_ else None
    if cl_: tile_objs.append(cl_.low); log('mantle', len(cl_.low.data.polygons), 'tris')
    if stage == 'geometry': return dict(L=L, tiles=tile_objs, D=O)
    # ---- maps
    gpu(); q = 3 if final else 1; S = res
    for s in O.material_slots: ao_nodes(s.material)
    ms = min(S, 2048); ao = bake(O, ms, ms, 'EMIT', 'BAKE_ao', 12 * q); m = ao[..., 3] > .5; ao = dilate(ao[..., :3], m, 3); s = blur(ao, .8, (False, False)); ao = np.where(m[..., None], s, ao); ao[..., 2] = 0
    wf = cl_.paint(q) if cl_ else None
    ow = np.zeros(len(V), bool); [ow.__setitem__(slice(start[i], start[i + 1]), True) for i in own]; ow[mv:] = True; sel_ = np.where(ow[F[:, 0]])[0]; Ti, Bc = raster(A_[F[sel_]], S, S); Ti = np.where(Ti >= 0, sel_[np.maximum(Ti, 0)], -1); ok = Ti >= 0; pv = np.concatenate([np.repeat(np.arange(len(low)), np.diff(start)), np.full(len(V) - mv, -1)])
    fl_ = np.array([next((x for k, x in MOVES if k.match(p.name)), 0.) for p, _, _ in low] + [0.]); fm = np.zeros((S, S, 1), np.float32); fm[ok, 0] = fl_[pv[F[Ti[ok], 0]]]; fm = dilate(fm, ok, 4); fm = fm if ms == S else fm.reshape(ms, S // ms, ms, S // ms, 1).mean((1, 3)); ao[..., :2] = fm + (1 - fm) * ao[..., :2]; log('ao')
    im = bpy.data.images.new('ao_map', ms, ms, float_buffer=True, is_data=True); im.pixels.foreach_set(np.concatenate([ao, np.ones((ms, ms, 1), np.float32)], -1).astype(np.float32).ravel()); im.update()
    for s in O.material_slots: knight_material(s.material.name, {'ao': im})
    full = lambda kind, what: halve(bake(O, 2 * S, 2 * S, kind, what, 3)) if final else bake(O, S, S, kind, what, 3); C = full('EMIT', 'BAKE_color'); log('colour'); R = full('EMIT', 'BAKE_orm'); log('orm'); Nw = full('NORMAL', None); log('normals'); m = C[..., 3] > .5; n = Nw[..., :3] * 2 - 1; ln = np.linalg.norm(n, axis=-1); ln = np.where(m, np.clip(ln, .3, 1), 1); n = dilate(unit(n).astype(np.float32), m, 3)
    # ---- object space -> tangent space of the low mesh
    tn = tangent_space(me, Ti, Bc, n); ti = Ti[ok]
    riv = np.zeros((S, S), bool); riv[ok] = ti >= nplate                    # every rivet shares one chart but has its own frame: their dome is in the mesh normals, the map stays flat
    for ax in (0, 1, 0, 1): riv = riv | np.roll(riv, 1, ax) | np.roll(riv, -1, ax)
    tn[riv] = (0, 0, 1); log('tangent space')
    rough = R[..., 1]; al = rough ** 2; rough = np.sqrt(np.sqrt(np.minimum(al * al + np.minimum((1 - ln) / ln, .10), 1))); big = ao if ms == S else np.repeat(np.repeat(ao, S // ms, 0), S // ms, 1); occl = np.clip(big[..., 0], 0, 1) ** .8 * (.35 + .65 * np.clip(big[..., 1], 0, 1))
    of = np.array([p.props.get('open', 0.) for p, _, _ in low] + [0.]); op = np.zeros((S, S)); op[ok] = of[np.concatenate([np.repeat(np.arange(len(low)), np.diff(start)), np.full(len(V) - mv, -1)])[F[ti, 0]]]; occl = op + (1 - op) * occl      # free standing flanges are open to the sky on both sides, the occlusion of one side is too dark for the other
    base = dilate(C[..., :3], m); orm = dilate(np.stack([occl, rough, R[..., 2]], -1), m); nn = dilate(tn, m); nn = unit(nn); files = {}
    for k, a in (('base', srgb(np.clip(base, 0, 1))), ('orm', orm), ('normal', nn * .5 + .5)): p_ = os.path.join(WORK, f'plate_{k}.png'); png(p_, a[::-1]); files[k] = p_
    own_f = np.where(ow[F[:, 0]])[0]; E = np.concatenate([p.at['edge'][np.ix_(r, c)].ravel() for p, r, c in low] + [np.full(len(V) - mv, .001)]); cl = np.array([retro.cls_id(RETRO.get(k, 'steel')) for k in kinds])[mi_]; os.makedirs(RETRO_OUT, exist_ok=True); im = retro_plate(retro_inputs(A_, F, V, N, E, cl, base, nn, big, own_f, pv[F[:, 0]], [p.name for p, _, _ in low], orm))
    for k in ('knight_plate', 'knight_plate_soft'): png(os.path.join(RETRO_OUT, k + '.png'), im[::-1])
    log('textures written, coverage', round(float(m.mean()), 3)); bpy.data.objects.remove(O)
    for x in occ: bpy.data.objects.remove(x)
    return dict(L=L, tiles=tile_objs, files=dict(plate=files, mantle=wf))

retro.RAMP['steel'] = retro.hexes('1a1424 3a3548 6b6b78 a2a5b0 d6d8de ffffff')      # neutral grey, warm black in the shadows: with any blue in it he has the hue of the floor and the walls behind him
RETRO = {'kn_steel': 'steel', 'kn_brass': 'brass', 'kn_leather': 'leather', 'kn_glove': 'leather', 'kn_sole': 'leather', 'kn_wool': 'cloth_red'}
def retro_inputs(A, F, V, N, E, cls, base, nn, ao, own, part, names, orm, S=1024):
    """everything the 1997 atlas is painted from, small enough to keep: retro_try.py repaints it in seconds without a new bake"""
    k = base.shape[0] // S; sm = lambda a: a.reshape(S, a.shape[0] // S, S, a.shape[1] // S, -1).mean((1, 3)).astype(np.float32); d = dict(A=A.astype('f4'), F=F.astype('i4'), V=V.astype('f4'), N=N.astype('f4'), E=E.astype('f4'), cls=cls, own=own, part=part, names=np.array(names), base=sm(base), nn=sm(nn), ao=sm(ao[..., :1]), metal=sm(orm[..., 2:])); np.savez_compressed(os.path.join(WORK, 'retro_in.npz'), **d); return d

def retro_plate(d, size=256):
    """the 1997 atlas. Painted from the form (light from above, flutes, bright borders with a dark line behind them), not from the realistic colours: patina would only turn into camouflage.
    Eye slits and breaths are smaller than a texel, so they are set by hand, texel by texel"""
    A, F, V, N, E, cls, own, base = [d[k] for k in ('A', 'F', 'V', 'N', 'E', 'cls', 'own', 'base')]; S = base.shape[0]; names = [str(x) for x in d['names']]
    T, B = raster(A[F[own]], S, S); T = np.where(T >= 0, own[np.maximum(T, 0)], -1); ok = T >= 0; w = np.stack([1 - B.sum(-1), B[..., 0], B[..., 1]], -1)[ok]; t = F[T[ok]]; lu = base @ np.array([.21, .72, .07], np.float32)
    def at(x, fill=0.): r = np.full((S, S), fill, np.float32); r[ok] = np.sum(w * x[t], 1); return r
    up, side_ = at(N[:, 2]), np.abs(at(N[:, 0])); black = (lu < .0035) & ok; st = retro.cls_id('steel'); ids = np.full((S, S), st); ids[ok] = cls[T[ok]]; ids = np.where(black & (ids == st), retro.cls_id('black'), ids); a = np.clip(d['ao'][..., 0], 0, 1); part = np.full((S, S), -1); part[ok] = d['part'][T[ok]]
    light = np.clip(.60 + .38 * up - .10 * side_, 0, 1); lg = np.log(np.maximum(lu, 2e-3)); fine = np.where(ok, lg - blur(np.where(ok, lg, lg[ok].mean()), 5, (False, False)), 0); fine = np.sign(fine) * np.maximum(np.abs(fine) - .55, 0)      # only sharp marks: cuts, engraved lines
    flat = np.repeat(np.maximum(.10 + .5 * light * (.50 + .50 * a) + .10 * np.clip(fine, -1, 1), .01)[..., None], 3, -1); orm = np.stack([np.clip(.30 + .85 * a, 0, 1), a * 0 + .5, a * 0 + 1], -1)
    n = d['nn']; q = n[..., 1] - n[..., 0]; quiet = np.array([.42 if re.match(r'(Cuisse|Greave|Tasset|Vambrace|Cuff|Fauld|Breast|Plackart)', x) else 1. for x in names] + [1.], np.float32)[part]; q = np.sign(q) * np.maximum(np.abs(q) - .13, 0) * 1.35 * quiet; relief = np.stack([0 * q, q, n[..., 2]], -1)                                             # hammer marks are noise at this size, flutes and rivets are not
    plate = np.isin(ids, [st, retro.cls_id('brass')]); im = retro.paint(flat, orm, ok, size, cls=ids, light=light, edge=np.where(plate, .05, at(E, .05)), normal=relief, kind='steel', dither=.10); k = S // size; c = slice(k // 2, None, k); P = np.stack([at(V[:, i]) for i in range(3)], -1)[c, c]; e, pt = at(E, .05)[c, c], part[c, c]
    # Every plate of steel is painted like a sprite: four clear tones by its form (light from above, flutes and rolled rims), a dark border of two texels round it (one on narrow lames) and a light line behind that where the border looks up.
    # Two borders side by side are a dark line of three to four texels: it is still there when the renderer shows the picture one size smaller, and keeps the plates apart in warm light, where grey steel turns into khaki cloth otherwise
    R_ = retro.RAMP['steel']; dist = np.abs(im[:, :, None] - R_[None, None]).sum(-1); on_ = (retro.vote(ids, k, ok.astype(np.float32), len(retro.CLASSES)) == st) & (pt >= 0) & (dist.min(-1) < 1e-3); low = lambda x: retro.shrink(x, k, ok.astype(np.float32))[0][..., 0]
    tone = blur(np.where(ok, light, .5).astype(np.float32), 3, (False, False)) + .85 * np.clip(blur(relief[..., 1].astype(np.float32), 1.5, (False, False)), -.35, .35) - .30 * np.clip(.75 - a, 0, 1); v = low(tone); q_ = dist.argmin(-1); g = np.linalg.norm(np.stack([np.gradient(P[..., i], axis=x) for i in range(3) for x in (0, 1)], -1).reshape(size, size, 3, 2), axis=2).min(-1); es = low(at(E, .05)); ey = np.gradient(blur(es, .8, (False, False)), axis=0)
    for i in np.unique(pt[on_]):
        m = on_ & (pt == i); n_ = int(m.sum())
        if n_ < 12: continue
        px = float(np.clip(np.median(g[m]), .002, .012)); hide = float(np.clip(1 - np.median(low(a)[m]) * 1.35, 0, 1)); cut_ = np.quantile(v[m], np.array([.20 + .22 * hide, .56 + .24 * hide, .87 + .09 * hide])); lv = 1 + (v[m] > cut_[0]).astype(int) + (v[m] > cut_[1]) + (v[m] > cut_[2]); wide = np.quantile(es[m], .92) / px; b = 2.0 if wide > 5.2 else 1.05 if wide > 2.2 else .6
        lv = np.where(es[m] < b * px, 0, np.where((es[m] < (b + 1.05) * px) & (ey[m] < 0) & (wide > 3), np.minimum(lv + 1, 4), lv)); q_[m] = lv
    q_ = np.where(on_, retro.tidy(np.where(on_, q_, 0), on_, np.where(on_, pt, -1)), q_); im = np.where(on_[..., None], R_[q_], im)
    R_ = retro.RAMP['brass']; dist = np.abs(im[:, :, None] - R_[None, None]).sum(-1); q_ = dist.argmin(-1); on_ = (dist.min(-1) < 1e-3) & (pt >= 0); b_ = on_ & (e >= .0040) & (e < .0088); im = np.where(b_[..., None], R_[np.minimum(np.maximum(q_, 2) + 1, 4)], im)
    # sole, shoe and the strap of the spur: two steps darker than the belts. At the size of a console pixel light leather between the lames makes a bare foot
    R_ = retro.RAMP['leather']; dist = np.abs(im[:, :, None] - R_[None, None]).sum(-1); on_ = (dist.min(-1) < 1e-3) & np.isin(pt, [i for i, x in enumerate(names) if re.match(r'Sole|Shoe|SpurStrap', x)]); im = np.where(on_[..., None], R_[np.maximum(dist.argmin(-1) - 2, 0)], im)
    ang = np.abs(np.degrees(np.arctan2(P[..., 0], -(P[..., 1] + .062)))); z = P[..., 2]; yy, xx = np.indices(z.shape); is_ = lambda nm: pt == names.index(nm) if nm in names else np.zeros(z.shape, bool); S_ = retro.RAMP['steel']; D_ = retro.RAMP['black']
    f_ = (np.degrees(np.arctan2(P[..., 1] + .024, z - 1.4635)) + 6.) / 8.65 % 1                    # the flutes of the rear plates (arms.rear) are four texels wide: painted by hand, or they turn into noise. Only a third of a step darker in the valley: the chrome of the renderer makes black bars of a full one
    for nm in ('Scapular.L', 'Scapular.R', 'RearLame.L', 'RearLame.R'): im = np.where((is_(nm) & (e > .0088))[..., None], np.stack([S_[2] * .7 + S_[1] * .3, S_[2], S_[3]])[np.where(np.abs(f_ - .5) < .14, 0, np.where(f_ > .64, 2, 1))], im)
    vis, brow = is_('Visor'), is_('Brow'); eye = (ang > 9) & (ang < 59); im[vis & eye & (z > 1.648) & (e < .0200)] = D_[0]; im[brow & eye & (z < 1.718) & (e < .0095)] = D_[0];      # the slit is 7 mm high in truth and 29 mm here: the renderer shows this picture one size smaller, one dark texel would vanish
    br = vis & (ang > 16) & (ang < 49) & (z > 1.6205 + .0002 * ang) & (z < 1.6690 - .00012 * ang); im[br] = S_[3]; im[br & (xx % 2 == 0) & (yy % 2 == 0)] = D_[0]
    import repaint; return repaint.iron_dirt(im.astype(np.float32), d['metal'][..., 0].reshape(size, k, size, k).mean((1, 3)), (1.07, .98, .89))      # knight_plate has a retroTint (build.py) that turns this into grey

def knight_material(name, maps):
    return materials.build(name, maps)

def export(objs, man, out):
    rig = bpy.data.objects['Rig']; raw = os.path.join(WORK, 'raw.glb'); bpy.ops.object.select_all(action='DESELECT'); rig.hide_set(False); rig.select_set(True)
    for o in objs: o.hide_set(False); o.hide_render = False; o.select_set(True)
    bpy.context.view_layer.objects.active = rig
    for c in ('bone',):
        for o in objs:
            if c in o: del o[c]
    bpy.ops.export_scene.gltf(filepath=raw, export_format='GLB', use_selection=True, export_animations=False, export_skins=True, export_def_bones=False, export_yup=True, export_extras=True, export_image_format='NONE', export_materials='EXPORT', export_tangents=True, export_all_influences=False, export_influence_nb=4); man['out'] = out; mf = os.path.join(WORK, 'manifest.json'); json.dump(man, open(mf, 'w'), indent=1); log('exported')
    r = subprocess.run([shutil.which('node') or '/opt/homebrew/bin/node', os.path.join(os.path.dirname(os.path.abspath(__file__)), 'pack.mjs'), raw, mf, out], capture_output=True, text=True, cwd=ROOT); print(r.stdout, r.stderr[-3000:])
    if r.returncode: raise SystemExit('pack failed')
