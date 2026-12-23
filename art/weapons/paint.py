"""PAINT: paints the baked texture sets of the props with numpy, texel by texel, like a texture artist with mesh maps.

1. raster()   position, normal, metric UV and the UV gradients of every texel of the atlas
2. Canvas     adds distance to convex / concave edges, two ambient occlusion maps (Cycles) and helpers: noise, scratches, strokes
3. the prop's own paint(c) fills colour, roughness, metallic, height (metres) and glow with the materials at the end of this file
4. finish()   turns the height field into an exact tangent space normal map, rounds hard edges, writes PNGs, makes the Blender materials
All colours are linear. Heights are metres. Arrays are flat: one row per covered texel.
"""
import bpy, math, os, sys, time, zlib, struct
import numpy as np
from mathutils.kdtree import KDTree
from forge import *
F32 = np.float32
def lerp(a, b, t): return a + (b - a) * t
def sstep(e0, e1, x): t = np.clip((x - e0) / (e1 - e0), 0, 1); return t * t * (3 - 2 * t)
def mix(a, b, t): return a + (np.asarray(b, F32) - a) * (t[:, None] if np.ndim(a) == 2 and np.ndim(t) == 1 else t)
def lum(c): return c @ np.array([.2126, .7152, .0722], F32)
from concurrent.futures import ThreadPoolExecutor
POOL = ThreadPoolExecutor(5)
def par(f, n, size=32768):
    """f(slice) -> array, over chunks that fit the cache, on a few threads (numpy lets go of the interpreter lock)"""
    return f(slice(0, n)) if n <= size else np.concatenate(list(POOL.map(f, [slice(k, min(k + size, n)) for k in range(0, n, size)])))

# ---------------------------------------------------------------------------------------------------------------- noise
_V = np.random.default_rng(12).random(64**3).astype(F32) * 2 - 1
_R = np.linalg.qr(np.random.default_rng(3).normal(size=(3, 3)))[0].astype(F32)
def vnoise(p, seed=0):
    """smooth value noise, -1..1, p (n,3)"""
    p = p + F32(seed * 17.31); i = np.floor(p); f = p - i; i = i.astype(np.int32) & 63; j = (i + 1) & 63; u = f * f * f * (f * (f * 6 - 15) + 10); ux, uy, uz = u.T; x0, y0, z0 = i.T; x1, y1, z1 = j.T; y0, y1, z0, z1 = y0 << 6, y1 << 6, z0 << 12, z1 << 12
    a = _V[z0 | y0 | x0]; a = a + (_V[z0 | y0 | x1] - a) * ux; b = _V[z0 | y1 | x0]; b = b + (_V[z0 | y1 | x1] - b) * ux; a = a + (b - a) * uy
    c = _V[z1 | y0 | x0]; c = c + (_V[z1 | y0 | x1] - c) * ux; d = _V[z1 | y1 | x0]; d = d + (_V[z1 | y1 | x1] - d) * ux; c = c + (d - c) * uy; return a + (c - a) * uz
def fbm(p, freq, octaves=4, gain=.5, seed=0, stretch=None):
    """-1..1 (about). freq in cycles per metre, stretch = per axis factor"""
    return par(lambda k: _fbm(p[k], freq, octaves, gain, seed, stretch), len(p))
def _fbm(p, freq, octaves, gain, seed, stretch):
    q = p.astype(F32) * F32(freq); q = q * np.asarray(stretch, F32) if stretch is not None else q @ _R; s, a, t = 0, 1.0, 0
    for o in range(octaves): s = s + a * vnoise(q, seed + o * 5); t += a * .55; a *= gain; q = (q * F32(2.03)) @ (_R if stretch is None else np.eye(3, dtype=F32))
    return s / t
def ridged(p, freq, octaves=3, seed=0, **k): return 1 - np.abs(fbm(p, freq, octaves, seed=seed, **k)) * 2
def cells(uv, freq, seed=0, jitter=.9):
    """2D cellular noise in metric coordinates: distance to nearest and second nearest point (in cells) and a random id per cell"""
    return par(lambda k: np.stack(_cells(uv[k], freq, seed, jitter), 1), len(uv)).T
def _cells(uv, freq, seed, jitter):
    q = uv.astype(F32) * F32(freq); i = np.floor(q).astype(np.int32); f = q - i; d1 = np.full(len(q), 9, F32); d2 = d1.copy(); ident = np.zeros(len(q), F32); r = np.random.default_rng(seed); T = r.random((3, 4096)).astype(F32)
    for a in (-1, 0, 1):
        for b in (-1, 0, 1):
            h = ((i[:, 0] + a) * 73 + (i[:, 1] + b) * 1129) & 4095; dx = a + .5 + (T[0][h] - .5) * jitter - f[:, 0]; dy = b + .5 + (T[1][h] - .5) * jitter - f[:, 1]; d = dx * dx + dy * dy; n = d < d1; d2 = np.where(n, d1, np.minimum(d2, d)); ident = np.where(n, T[2][h], ident); d1 = np.where(n, d, d1)
    return np.sqrt(d1), np.sqrt(d2), ident

# --------------------------------------------------------------------------------------------------------------- raster
def raster(me, W, H, skip):
    """everything a texel needs to know, from the Blender mesh. skip: face mask of shared copies"""
    me.calc_loop_triangles(); n = len(me.loop_triangles); g = lambda c, a, d, t=np.float32: (lambda x: (c.foreach_get(a, x), x.reshape(-1, d) if d > 1 else x)[1])(np.empty(len(c) * d, t))
    LT, LV, LP = g(me.loop_triangles, 'loops', 3, np.int32), g(me.loop_triangles, 'vertices', 3, np.int32), g(me.loop_triangles, 'polygon_index', 1, np.int32); V = g(me.vertices, 'co', 3); CN = g(me.corner_normals, 'vector', 3)
    A = g(me.uv_layers['Atlas'].data, 'uv', 2) * [W, H]; M = g(me.uv_layers['UVMap'].data, 'uv', 2); part = g(me.attributes['part'].data, 'value', 1, np.int32)
    buf = {k: np.zeros((H, W, d), F32) for k, d in (('P', 3), ('N', 3), ('gu', 3), ('gv', 3), ('uv', 2))}; pid = np.full((H, W), -1, np.int32); fid = np.full((H, W), -1, np.int32)
    keep = np.where(~skip[LP])[0]
    for t in keep:
        a = A[LT[t]]; x0, y0 = np.floor(a.min(0) - .5).astype(int); x1, y1 = np.ceil(a.max(0) + .5).astype(int); x0, y0 = max(x0, 0), max(y0, 0); x1, y1 = min(x1, W), min(y1, H)
        if x1 <= x0 or y1 <= y0: continue
        e1, e2 = a[1] - a[0], a[2] - a[0]; det = e1[0] * e2[1] - e1[1] * e2[0]
        if abs(det) < 1e-9: continue
        X = np.arange(x0, x1) + .5 - a[0, 0]; Y = (np.arange(y0, y1) + .5 - a[0, 1])[:, None]; b1 = (X * e2[1] - Y * e2[0]) / det; b2 = (Y * e1[0] - X * e1[1]) / det; ins = (b1 >= -1e-4) & (b2 >= -1e-4) & (b1 + b2 <= 1.0001)
        if not ins.any(): continue
        p = V[LV[t]]; E = np.stack([p[1] - p[0], p[2] - p[0]], 1).astype(float); G = E.T @ E
        if np.linalg.det(G) < 1e-22: continue
        Gi = np.linalg.inv(G); gu = E @ (Gi @ [e1[0], e2[0]]); gv = E @ (Gi @ [e1[1], e2[1]]); w = np.stack([1 - b1 - b2, b1, b2], -1)[ins]; iy, ix = np.nonzero(ins); iy += y0; ix += x0
        buf['P'][iy, ix] = w @ p; buf['N'][iy, ix] = w @ CN[LT[t]]; buf['uv'][iy, ix] = w @ M[LT[t]]; buf['gu'][iy, ix] = gu; buf['gv'][iy, ix] = gv; pid[iy, ix] = part[LP[t]]; fid[iy, ix] = LP[t]
    return buf, pid, fid

def edge_data(prop, me, parts, lim=24.0):
    """sharp edges per part as sample points: {part: (convex pts, mean normals, angle), (concave ...)}. Vertices are welded by position"""
    V = np.array([v.co for v in me.vertices]); key = {}; wid = np.empty(len(V), int)
    for i, v in enumerate(np.round(V / 2e-5).astype(int).tolist()): wid[i] = key.setdefault(tuple(v), len(key))
    pid = np.empty(len(me.polygons), int); me.attributes['part'].data.foreach_get('value', pid); E = {}
    for f in me.polygons:
        vs = [int(wid[v]) for v in f.vertices];
        for a, b in zip(vs, vs[1:] + vs[:1]):
            if a != b: E.setdefault((min(a, b), max(a, b)), []).append(f.index)
    W = np.empty((len(key), 3)); W[wid] = V; res = {}
    fn = np.array([f.normal for f in me.polygons]); fc = np.array([f.center for f in me.polygons])
    for (a, b), fs in E.items():
        if len(fs) != 2: continue
        n0, n1 = fn[fs[0]], fn[fs[1]]; ang = math.degrees(math.acos(max(-1, min(1, float(n0 @ n1)))))
        if ang < lim or ang > 176: continue
        cvx = float(n0 @ (fc[fs[1]] - fc[fs[0]])) < 0; m = n0 + n1; m = m / np.linalg.norm(m); L = np.linalg.norm(W[b] - W[a]); k = max(int(L / .0007), 1) + 1; t = np.linspace(0, 1, k)[:, None]; pts = W[a] * (1 - t) + W[b] * t
        for p in {int(pid[fs[0]]), int(pid[fs[1]])}: res.setdefault(p, ([], []))[0 if cvx else 1].append((pts, m, ang))
    return res

def cycles(samples):
    sc = bpy.context.scene; sc.render.engine = 'CYCLES'; sc.cycles.samples = samples; sc.cycles.use_denoising = False; sc.cycles.use_adaptive_sampling = False; sc.render.bake.margin = 0; sc.render.bake.use_clear = True; sc.render.bake.target = 'IMAGE_TEXTURES'
    try:
        p = bpy.context.preferences.addons['cycles'].preferences; p.compute_device_type = 'METAL'; p.get_devices(); [setattr(d, 'use', d.type == 'METAL') for d in p.devices]; sc.cycles.device = 'GPU'
    except Exception as e: print('  CPU', e); sc.cycles.device = 'CPU'
def cycles_glow(prop, me, skip, emit, W, H, samples=96):
    """light that the glowing faces (mask emit) throw on everything else: radiance of a white matt surface for an emitter of radiance 1"""
    import bmesh; cycles(samples); sc = bpy.context.scene; sc.cycles.max_bounces = 2; sc.cycles.diffuse_bounces = 2
    def sub(drop, name, mat):
        bm = bmesh.new(); bm.from_mesh(me); bm.faces.ensure_lookup_table(); bmesh.ops.delete(bm, geom=[f for f in bm.faces if drop[f.index]], context='FACES'); m = bpy.data.meshes.new(name); bm.to_mesh(m); bm.free(); o = bpy.data.objects.new(name, m); sc.collection.objects.link(o); o.data.materials.clear(); o.data.materials.append(mat); o.data.polygons.foreach_set('material_index', np.zeros(len(o.data.polygons), np.int32)); return o
    a = bpy.data.materials.new('g_white'); a.use_nodes = True; b = a.node_tree.nodes['Principled BSDF']; b.inputs['Base Color'].default_value = (.5, .5, .5, 1); b.inputs['Roughness'].default_value = 1; b.inputs['Specular IOR Level'].default_value = 0; im = a.node_tree.nodes.new('ShaderNodeTexImage'); a.node_tree.nodes.active = im
    e = bpy.data.materials.new('g_emit'); e.use_nodes = True; nt = e.node_tree; nt.nodes.clear(); em = nt.nodes.new('ShaderNodeEmission'); ou = nt.nodes.new('ShaderNodeOutputMaterial'); nt.links.new(em.outputs[0], ou.inputs[0]); em.inputs[1].default_value = 1
    obs = [sub(skip | emit, 'g1', a), sub(~emit, 'g2', e)] + ([sub(~skip | emit, 'g3', a)] if (skip & ~emit).any() else []); t = obs[0]; w = bpy.data.worlds.new('dark'); sc.world = w; w.color = (0, 0, 0)
    bpy.ops.object.select_all(action='DESELECT'); t.select_set(True); bpy.context.view_layer.objects.active = t; t.data.uv_layers.active = t.data.uv_layers['Atlas']; img = bpy.data.images.new('g', W, H, float_buffer=True, alpha=False); im.image = img; r = sc.render.bake; r.use_pass_direct = r.use_pass_indirect = True; r.use_pass_color = False
    bpy.ops.object.bake(type='DIFFUSE', pass_filter={'DIRECT', 'INDIRECT'}, margin=0, use_clear=True); px = np.empty(W * H * 4, F32); img.pixels.foreach_get(px); bpy.data.images.remove(img); [bpy.data.objects.remove(o) for o in obs]; sc.world = None; return px.reshape(H, W, 4)[..., 0].copy()
def cycles_ao(prop, me, skip, W, H, dists, samples):
    """ambient occlusion within given distances, baked with everything in place. returns list of (H, W)"""
    cycles(samples); sc = bpy.context.scene; res = []; import bmesh
    def sub(mask, name):
        bm = bmesh.new(); bm.from_mesh(me); bm.faces.ensure_lookup_table(); bmesh.ops.delete(bm, geom=[f for f in bm.faces if mask[f.index]], context='FACES'); m = bpy.data.meshes.new(name); bm.to_mesh(m); bm.free(); o = bpy.data.objects.new(name, m); sc.collection.objects.link(o); return o
    tgt = sub(skip, 'bake'); occ = sub(~skip, 'occ') if skip.any() else None; mat = bpy.data.materials.new('ao'); mat.use_nodes = True; nt = mat.node_tree; nt.nodes.clear(); ao = nt.nodes.new('ShaderNodeAmbientOcclusion'); em = nt.nodes.new('ShaderNodeEmission'); ou = nt.nodes.new('ShaderNodeOutputMaterial'); im = nt.nodes.new('ShaderNodeTexImage')
    nt.links.new(ao.outputs['AO'], em.inputs[0]); nt.links.new(em.outputs[0], ou.inputs[0]); ao.samples = 4; nt.nodes.active = im
    for o in (tgt, occ):
        if o: o.data.materials.clear(); o.data.materials.append(mat); o.data.polygons.foreach_set('material_index', np.zeros(len(o.data.polygons), np.int32))
    tgt.data.uv_layers.active = tgt.data.uv_layers['Atlas']; bpy.ops.object.select_all(action='DESELECT') if bpy.context.object else None; tgt.select_set(True); bpy.context.view_layer.objects.active = tgt
    for d in dists:
        img = bpy.data.images.new('ao', W, H, float_buffer=True, alpha=False); im.image = img; ao.inputs['Distance'].default_value = d; bpy.ops.object.bake(type='EMIT', margin=0, use_clear=True); px = np.empty(W * H * 4, F32); img.pixels.foreach_get(px); res.append(px.reshape(H, W, 4)[..., 0].copy()); bpy.data.images.remove(img)
    for o in (tgt, occ):
        if o: bpy.data.objects.remove(o)
    return res

# --------------------------------------------------------------------------------------------------------------- canvas
class Canvas:
    def __init__(s, prop, me, W, H, sheet, ao_samples=12, ao_scale=2):
        s.prop, s.W, s.H, s.sheet = prop, W, H, sheet; t = time.time(); pf = np.empty(len(me.polygons), np.int32); me.attributes['part'].data.foreach_get('value', pf); on = np.array([getattr(p, 'sheet', 'main') == sheet for p in prop.parts]); sh = np.array(prop.shared)
        skip = ~on[pf] | sh[pf]; B, pid, s.fid = raster(me, W, H, skip); s.pid = pid; s.ok = pid >= 0; s.iy, s.ix = np.nonzero(s.ok); s.n = len(s.iy)
        for k, v in B.items(): setattr(s, k, v[s.ok])
        s.N = s.N / np.maximum(np.linalg.norm(s.N, axis=1, keepdims=True), 1e-9); s.part = pid[s.ok]; s.names = np.array([p.name for p in prop.parts]); s.mats = np.array([p.mat for p in prop.parts]); s.name, s.mat = s.names[s.part], s.mats[s.part]; s.scale = np.maximum(np.linalg.norm(s.gu, axis=1), np.linalg.norm(s.gv, axis=1)); s.px = 1 / s.scale
        s.rnd = np.random.default_rng(5).random(len(prop.parts)).astype(F32)[s.part]; t1 = time.time()
        # distances to hard edges, part by part
        s.dcvx = np.full(s.n, 1.0, F32); s.dccv = np.full(s.n, 1.0, F32); s.ncvx = s.N.copy(); s.nccv = s.N.copy(); s.acvx = np.zeros(s.n, F32); ed = edge_data(prop, me, None); order = np.argsort(s.part, kind='stable'); cuts = np.searchsorted(s.part[order], np.arange(len(prop.parts) + 1))
        def near(kd, ii):
            q = [kd.find(x)[1:] for x in s.P[ii].tolist()]; return np.array([a for a, _ in q], int), np.array([b for _, b in q], F32)
        coarse = (s.iy % 2 == 0) & (s.ix % 2 == 0) if W > 1024 else np.ones(s.n, bool); look = np.full((H // 2 + 1, W // 2 + 1), -1, np.int64); look[s.iy[coarse] // 2, s.ix[coarse] // 2] = np.nonzero(coarse)[0]
        for p, lists in ed.items():
            ii = order[cuts[p]:cuts[p + 1]]
            if not len(ii): continue
            if W > 1024: jj = look[s.iy[ii] // 2, s.ix[ii] // 2]; good = (jj >= 0) & (s.part[jj] == p)
            for which, L in enumerate(lists):
                if not L: continue
                X = np.concatenate([x[0] for x in L]); NN = np.concatenate([np.repeat(x[1][None], len(x[0]), 0) for x in L]); AA = np.concatenate([np.full(len(x[0]), x[2]) for x in L]); kd = KDTree(len(X)); [kd.insert(x, i) for i, x in enumerate(X.tolist())]; kd.balance()
                if W > 1024:
                    J = np.zeros(s.n, int); D = np.zeros(s.n, F32); c_ = ii[coarse[ii]]; J[c_], D[c_] = near(kd, c_) if len(c_) else (0, 0); j, d = J[jj], D[jj]; ex = ~good | (d < .0042); ex &= ~coarse[ii]; j[ex], d[ex] = near(kd, ii[ex]) if ex.any() else (0, 0); far_ = ~ex; d[far_] = np.linalg.norm(s.P[ii[far_]] - X[j[far_]], axis=1)
                else: j, d = near(kd, ii)
                if which == 0: s.dcvx[ii] = d; s.ncvx[ii] = NN[j]; s.acvx[ii] = AA[j]
                else: s.dccv[ii] = d; s.nccv[ii] = NN[j]
        t2 = time.time(); w, h = max(W // ao_scale, 8), max(H // ao_scale, 8); near, far = cycles_ao(prop, me, skip, w, h, (.010, .090), ao_samples); s.aon, s.aof = [s.up(s.fill(a, s.ok[ao_scale // 2::ao_scale, ao_scale // 2::ao_scale] if ao_scale > 1 else s.ok), ao_scale) for a in (near, far)]
        s._me, s._skip, s._pf = me, skip, pf
        s.col = np.zeros((s.n, 3), F32); s.rough = np.full(s.n, .5, F32); s.metal = np.zeros(s.n, F32); s.h = np.zeros(s.n, F32); s.glow = np.zeros((s.n, 3), F32); s.alpha = np.ones(s.n, F32); s.ao = s.aof.copy()
        sys.stdout.flush(); print(f'CANVAS {sheet} {W}x{H} texels={s.n} raster {t1 - t:.1f}s edges {t2 - t1:.1f}s ao {time.time() - t2:.1f}s', flush=True)
    # -- between flat arrays and pictures
    def full(s, a, fill=0): r = np.full((s.H, s.W) + a.shape[1:], fill, F32); r[s.ok] = a; return r
    def fill(s, img, ok, steps=12):
        """spreads values into empty texels"""
        img = img.astype(F32).copy(); ok = ok.copy(); v = img if img.ndim == 3 else img[..., None]
        for _ in range(steps):
            if ok.all(): break
            acc = np.zeros_like(v); w = np.zeros(ok.shape, F32)
            for dy, dx, k in ((0, 1, 1), (0, -1, 1), (1, 0, 1), (-1, 0, 1), (1, 1, .5), (1, -1, .5), (-1, 1, .5), (-1, -1, .5)):
                sl = lambda d, n: (slice(max(d, 0), n + min(d, 0)), slice(max(-d, 0), n + min(-d, 0))); (a0, b0), (a1, b1) = sl(dy, ok.shape[0]), sl(dx, ok.shape[1]); m = ok[b0, b1] * F32(k); acc[a0, a1] += v[b0, b1] * m[..., None]; w[a0, a1] += m
            new = (w > 0) & ~ok; v[new] = acc[new] / w[new][:, None]; ok |= new
        return v if img.ndim == 3 else v[..., 0]
    def up(s, img, k):
        """bilinear enlargement, sampled at the covered texels"""
        if k == 1: return img[s.ok]
        h, w = img.shape; y = (s.iy + .5) / k - .5; x = (s.ix + .5) / k - .5; y0 = np.clip(np.floor(y).astype(int), 0, h - 1); x0 = np.clip(np.floor(x).astype(int), 0, w - 1); y1 = np.minimum(y0 + 1, h - 1); x1 = np.minimum(x0 + 1, w - 1); fy = np.clip(y - y0, 0, 1).astype(F32); fx = np.clip(x - x0, 0, 1).astype(F32)
        return (img[y0, x0] * (1 - fx) + img[y0, x1] * fx) * (1 - fy) + (img[y1, x0] * (1 - fx) + img[y1, x1] * fx) * fy
    def glowlight(s, *keys, scale=4, samples=96):
        """0..1 light received from the parts with these names or material keys"""
        t = np.array([(n in keys) or (m in keys) for n, m in zip(s.names, s.mats)])[s._pf]; w, h = max(s.W // scale, 8), max(s.H // scale, 8); a = cycles_glow(s.prop, s._me, s._skip, t, w, h, samples); ok = s.ok[scale // 2::scale, scale // 2::scale]; return np.clip(s.up(s.fill(a, ok), scale), 0, 4)
    def blur(s, a, m):
        """gaussian-like blur of a flat array inside the islands, radius m metres (uses the median texel size)"""
        r = m / float(np.median(s.px)); k = max(int(round(r)), 0)
        if k < 1: return a
        x = s.full(a); w = s.ok.astype(F32)
        def box(b):
            for ax in (0, 1):
                c = np.cumsum(np.pad(b, [(k + 1, k) if i == ax else (0, 0) for i in range(2)]), axis=ax, dtype=np.float64); n = b.shape[ax]; b = ((np.take(c, np.arange(2 * k + 1, 2 * k + 1 + n), ax) - np.take(c, np.arange(0, n), ax)) / (2 * k + 1)).astype(F32)
            return b
        for _ in range(2): x, w = box(x), box(w)
        return (x / np.maximum(w, 1e-4))[s.ok]
    def sel(s, *keys):
        """texels of parts by name or material key"""
        t = np.array([(n in keys) or (m in keys) for n, m in zip(s.names, s.mats)]); return t[s.part]
    # -- marks
    def scratches(s, count, length, seed=0, width=.0006, where=None, along=None, spread=3.2, curve_=.3, prob=None):
        """thin random strokes over the atlas -> 0..1. length and width in metres (mean), along = preferred direction (3D vector) with angular spread"""
        r = np.random.default_rng(seed); idx = np.arange(s.n) if where is None else np.nonzero(where)[0]; out = np.zeros((s.H, s.W), F32)
        if not len(idx) or count < 1: return out[s.ok]
        c = r.choice(idx, count, p=None if prob is None else prob[idx] / prob[idx].sum()); L = np.clip(np.exp(r.normal(math.log(length), .6, count)), length * .15, length * 5) * s.scale[c]; th = r.uniform(0, TAU, count)
        if along is not None: a = np.asarray(along, float); th = np.arctan2(s.gv[c] @ a, s.gu[c] @ a) + r.normal(0, spread, count)
        bend, amp, wid_ = r.normal(0, curve_, count), r.uniform(.25, 1, count), r.uniform(.6, 1.3, count); order = np.argsort(L); flat = out.ravel(); pf_ = s.pid.ravel()
        for g in np.array_split(order, max(1, min(12, count // 40))):                                    # strokes of like length together, a sample per texel is enough
            m = int(np.clip(L[g].max() * 1.35, 6, 700)); t = np.linspace(-.5, .5, m, dtype=F32)[None]; ang = (th[g][:, None] + bend[g][:, None] * t).astype(F32); step = (L[g][:, None] / m).astype(F32); cs, sn = np.cos(ang), np.sin(ang); dx_, dy_ = np.cumsum(cs * step, 1), np.cumsum(sn * step, 1)
            X = s.ix[c[g]][:, None] + F32(.5) + dx_ - dx_[:, -1:] / 2; Y = s.iy[c[g]][:, None] + F32(.5) + dy_ - dy_[:, -1:] / 2; p0 = s.pid[s.iy[c[g]], s.ix[c[g]]][:, None]; w = width * s.scale[c[g]][:, None] * wid_[g][:, None]; a = amp[g][:, None] * np.clip(1.25 - np.abs(t * 2) ** 2.5 * 1.25, 0, 1) * np.minimum(w / .9, 1); w = np.maximum(w, .9); R_ = math.ceil((w.max() * .5 + .25) * 1.08 * 2)
            for o in np.arange(-R_, R_ + 1) * .5:
                k = np.clip(1.15 - (np.abs(o) / (w * .5 + .25)) ** 2, 0, 1) * a; x, y = X - sn * o - .5, Y + cs * o - .5; ix, iy = np.floor(x).astype(np.int32), np.floor(y).astype(np.int32); fx, fy = x - ix, y - iy
                for dx, dy, q in ((0, 0, (1 - fx) * (1 - fy)), (1, 0, fx * (1 - fy)), (0, 1, (1 - fx) * fy), (1, 1, fx * fy)):
                    v = k * q; jx, jy = ix + dx, iy + dy; good = (v > .02) & (jx >= 0) & (jy >= 0) & (jx < s.W) & (jy < s.H); j = (jy.astype(np.int64) * s.W + jx)[good]; v = v[good]; own_ = pf_[j] == np.broadcast_to(p0, good.shape)[good]; np.maximum.at(flat, j[own_], v[own_].astype(F32))
        return np.clip(out[s.ok] * 1.35, 0, 1)
    def strokes(s, where, uv, lines, cap=.03):
        """distance (metres) from each texel of `where` to a set of polylines given in the uv coordinates (n,2 for the texels in where). far = cap"""
        d = np.full(len(uv), cap, F32); uv = uv.astype(F32)
        for L in lines:
            L = np.asarray(L, F32); lo, hi = L.min(0) - cap, L.max(0) + cap; m = np.nonzero((uv[:, 0] > lo[0]) & (uv[:, 1] > lo[1]) & (uv[:, 0] < hi[0]) & (uv[:, 1] < hi[1]))[0]
            if not len(m): continue
            q = uv[m]; b = d[m]
            def seg(k, L=L):
                qx, qy, r = q[k, 0], q[k, 1], b[k] ** 2
                for (ax, ay), (ex, ey) in zip(L[:-1], L[1:]): vx, vy = ex - ax, ey - ay; wx, wy = qx - ax, qy - ay; t = np.clip((wx * vx + wy * vy) / max(vx * vx + vy * vy, F32(1e-12)), 0, 1); wx, wy = wx - t * vx, wy - t * vy; r = np.minimum(r, wx * wx + wy * wy)
                return np.sqrt(r)
            d[m] = par(seg, len(m), 16384)
        return d
    def put(s, m, col=None, rough=None, metal=None, h=None, k=None):
        """writes a finished layer into texels m with opacity k"""
        k = np.ones(m.sum(), F32) if k is None else k
        if col is not None: s.col[m] = mix(s.col[m], col, k)
        if rough is not None: s.rough[m] = lerp(s.rough[m], rough, k)
        if metal is not None: s.metal[m] = lerp(s.metal[m], metal, k)
        if h is not None: s.h[m] += h * k

# --------------------------------------------------------------------------------------------------------------- output
def png(path, a):
    """8 bit, rows bottom-up in, top-down out"""
    a = np.clip(a, 0, 1); a = a[..., None] if a.ndim == 2 else a; q = np.round(a[::-1] * 255).astype('u1'); h, w, c = q.shape; f = np.zeros((h, 1 + w * c), 'u1'); r = q.reshape(h, -1).astype(np.int16); f[1:, 0] = 2; f[0, 1:] = r[0]; f[1:, 1:] = (r[1:] - r[:-1]) & 255                                 # "up" filter packs better
    ch = lambda t, d: struct.pack('>I', len(d)) + t + d + struct.pack('>I', zlib.crc32(t + d)); tmp = path + f'.{os.getpid()}'
    open(tmp, 'wb').write(b'\x89PNG\r\n\x1a\n' + ch(b'IHDR', struct.pack('>IIBBBBB', w, h, 8, {1: 0, 3: 2, 4: 6}[c], 0, 0, 0)) + ch(b'IDAT', zlib.compress(f.tobytes(), 4)) + ch(b'IEND', b'')); os.replace(tmp, path)
def srgb(c): c = np.clip(c, 0, 1); return np.where(c <= .0031308, c * 12.92, 1.055 * np.power(np.maximum(c, 1e-9), 1 / 2.4) - .055)

def normals(c, round_=.0011, fillet=.0011):
    """tangent space normal from the height field + rounded convex and filleted concave edges"""
    H = c.full(c.h); lab = c.pid; ok = c.ok
    def diff(ax):
        a, b = np.roll(H, -1, ax), np.roll(H, 1, ax); va, vb = (np.roll(lab, -1, ax) == lab) & ok, (np.roll(lab, 1, ax) == lab) & ok; J = 4 * np.maximum(c.full(c.px), 1e-5); da = np.where(va & (np.abs(a - H) < J), a - H, 0); db = np.where(vb & (np.abs(H - b) < J), H - b, 0); n = va.astype(F32) + vb; return ((da + db) / np.maximum(n, 1))[ok]
    hu, hv = diff(1), diff(0); r = round_ if np.ndim(round_) else np.full(c.n, round_, F32); w = np.clip(1 - c.dcvx / np.maximum(r, 1e-6), 0, 1) ** 1.35; w2 = np.clip(1 - c.dccv / fillet, 0, 1) ** 1.35; N = c.N
    n = N * (1 - w)[:, None] + c.ncvx * w[:, None]; n = n * (1 - w2 * .9)[:, None] + c.nccv * (w2 * .9)[:, None]; T, B = c.gu / c.scale[:, None], c.gv / c.scale[:, None]
    tt, bb, tb = np.sum(T * T, 1), np.sum(B * B, 1), np.sum(T * B, 1); nt, nb = np.sum(n * T, 1), np.sum(n * B, 1); det = np.maximum(tt * bb - tb * tb, 1e-6); x = (nt * bb - nb * tb) / det - hu * c.scale; y = (nb * tt - nt * tb) / det - hv * c.scale; z = np.maximum(np.sum(n * N, 1), .05); q = np.stack([x, y, z], 1); return q / np.linalg.norm(q, axis=1, keepdims=True)

def finish(c, name, mat, glow=None, strength=3.0, alpha=False, round_=.0011, extras=None, tex=None):
    """writes <name>_{base,normal,orm[,emit]}.png and returns the Blender material `mat`"""
    d = os.path.join(HERE, 'tex'); os.makedirs(d, exist_ok=True); n = normals(c, round_); steps = max(6, int(10 * c.W / 2048)) + 4; I = {}
    I['normal'] = c.fill(c.full(n * .5 + .5, .5), c.ok, steps); I['normal'][~c.ok & (np.abs(I['normal'] - .5).sum(-1) < 1e-6)] = [.5, .5, 1]
    I['base'] = srgb(c.fill(c.full(np.concatenate([c.col, c.alpha[:, None]], 1) if alpha else c.col), c.ok, steps));
    if alpha: I['base'][..., 3] = c.fill(c.full(c.alpha), c.ok, steps)
    I['orm'] = c.fill(c.full(np.stack([c.ao, np.clip(c.rough, .05, 1), np.clip(c.metal, 0, 1)], 1)), c.ok, steps)
    if glow: I['emit'] = srgb(c.fill(c.full(c.glow), c.ok, steps))
    m = bpy.data.materials.new(mat); m.use_nodes = True; nt = m.node_tree; b = nt.nodes['Principled BSDF']; uvn = nt.nodes.new('ShaderNodeUVMap'); uvn.uv_map = 'Atlas'; b.inputs['Roughness'].default_value = 1
    for k, v in I.items():
        p = os.path.join(d, f'{name}_{k}.png'); png(p, v); im = bpy.data.images.load(p); im.name = f'{name}_{k}'; im.colorspace_settings.name = 'sRGB' if k in ('base', 'emit') else 'Non-Color'; t = nt.nodes.new('ShaderNodeTexImage'); t.image = im; nt.links.new(uvn.outputs[0], t.inputs[0])
        if k == 'base': nt.links.new(t.outputs['Color'], b.inputs['Base Color']); (nt.links.new(t.outputs['Alpha'], b.inputs['Alpha']) if alpha else None)
        elif k == 'normal': q = nt.nodes.new('ShaderNodeNormalMap'); q.uv_map = 'Atlas'; nt.links.new(t.outputs[0], q.inputs['Color']); nt.links.new(q.outputs[0], b.inputs['Normal'])
        elif k == 'orm':
            q = nt.nodes.new('ShaderNodeSeparateColor'); nt.links.new(t.outputs[0], q.inputs[0]); nt.links.new(q.outputs[1], b.inputs['Roughness']); nt.links.new(q.outputs[2], b.inputs['Metallic'])
            g = bpy.data.node_groups.get('glTF Material Output') or bpy.data.node_groups.new('glTF Material Output', 'ShaderNodeTree')
            if not g.interface.items_tree: g.interface.new_socket('Occlusion', in_out='INPUT', socket_type='NodeSocketFloat')
            gn = nt.nodes.new('ShaderNodeGroup'); gn.node_tree = g; nt.links.new(q.outputs[0], gn.inputs['Occlusion'])
        elif k == 'emit': nt.links.new(t.outputs[0], b.inputs['Emission Color']); b.inputs['Emission Strength'].default_value = strength; m['glow'] = glow
    for k, v in (extras or {}).items(): m[k] = v
    if alpha: m.surface_render_method = 'BLENDED'
    m['chrome'] = (extras or {}).get('chrome', 1.0); m.use_backface_culling = True
    MANIFEST[mat] = dict(files={k: os.path.relpath(os.path.join(d, f'{name}_{k}.png'), ROOT) for k in I}, alpha=alpha, alphaMode='BLEND' if alpha else 'OPAQUE', extras={**({'glow': glow} if glow else {}), 'chrome': m['chrome'], **{k: v for k, v in (extras or {}).items() if k != 'chrome'}}, tile=None, double=False, emissive=strength if glow else 1.0); return m

MANIFEST = {}
def run(prop, mod, name):
    """atlas for every sheet, canvases, the prop's paint(), final object"""
    t0 = time.time(); sheets = {}; parts = prop.parts; k = getattr(prop, 'res_k', 1.0)
    for p in parts: sheets.setdefault(getattr(p, 'sheet', 'main'), []).append(p)
    size = {}; shared = {}
    for sh, ps in sheets.items():
        q = Prop(prop.name + '/' + sh, tuple(max(int(v * k), 16) for v in prop.sheets[sh]) if hasattr(prop, 'sheets') else prop.atlas, prop.pad); q.parts = ps; q.layout(); size[sh] = q.atlas; shared.update({id(p): f for p, f in zip(ps, q.shared)})
    prop.shared = [shared[id(p)] for p in parts]; me = prop.mesh(); names = list(sheets)
    mats = []
    for sh in names: c = Canvas(prop, me, *size[sh], sh, ao_samples=12 if k >= 1 else 6); t = time.time(); mats.append(mod.paint(c, sh)); print(f'  painted {sh} {time.time() - t:.1f}s'); del c
    o = bpy.data.objects.new(prop.name, me); bpy.context.scene.collection.objects.link(o); pf = np.empty(len(me.polygons), np.int32); me.attributes['part'].data.foreach_get('value', pf); me.materials.clear(); [me.materials.append(m) for m in mats]
    me.polygons.foreach_set('material_index', np.array([names.index(getattr(p, 'sheet', 'main')) for p in parts], np.int32)[pf]); me.attributes.remove(me.attributes['part']); me.uv_layers.active = me.uv_layers['Atlas']; me.uv_layers['Atlas'].active_render = True
    return o

# ------------------------------------------------------------------------------------------------------------- materials
def edge_wear(c, m, width=.0010, rough_=.9, seed=1, chips=.5, amin=22):
    """0..1 how much the edges are rubbed bright: ragged, stronger on sharp and exposed edges"""
    P = c.P[m]; n = fbm(P, 95, 4, seed=seed); n2 = fbm(P, 420, 2, seed=seed + 3); k = sstep(amin, amin + 28, c.acvx[m]) * sstep(.12, .55, c.aof[m]); w = width * (1 + rough_ * n * 1.5) * (.35 + .65 * k); w = np.maximum(w, 1e-5)
    e = 1 - sstep(.35, 1.0, c.dcvx[m] / w + n2 * .25); ch = (1 - sstep(1.0, 3.6, c.dcvx[m] / width)) * sstep(.30, .52, fbm(P, 520, 3, .6, seed=seed + 7) + .25 * n) * k * chips; return np.clip(np.maximum(e * (.25 + .75 * k), ch), 0, 1)
def grime(c, m, amount=1.0, seed=2, reach=.0028):
    """0..1 dirt in recesses"""
    n = fbm(c.P[m], 70, 4, seed=seed); a = (1 - c.aon[m]) * 1.25 + (1 - sstep(0, reach, c.dccv[m] * (1 + .6 * n))) * .75 + (1 - c.aof[m]) * .35 + n * .22 - .20; return np.clip(a * amount, 0, 1)
DIRT, SOOT, RUST = np.array([.020, .015, .011], F32), np.array([.010, .0095, .010], F32), np.array([.110, .042, .016], F32)
def metal(c, m, base, worn, rough=.38, worn_rough=.24, wear=.0016, chips=.5, mottle=.35, pits=.6, scr=1.0, dirt=1.0, rust=.25, along=None, seed=0, hammer=0.0):
    """forged and used metal: mottled skin, fine directional polish, pits, scratches, bright rubbed edges, dirt and a little rust in the corners"""
    if not m.any(): return
    P = c.P[m]; base, worn = np.array(base, F32), np.array(worn, F32); A = c.scale[m] * .001                                 # texels per mm, keeps fine noise above the pixel size
    lo = fbm(P, 22, 4, seed=seed); mid = fbm(P, 130, 4, .6, seed=seed + 1); fine = fbm(P, 520, 2, seed=seed + 2); col = base * (1 + mottle * (lo * .9 + mid * .55 + fine * .25))[:, None]; col = col * (1 + np.array([.05, .0, -.06], F32) * lo[:, None] * mottle * 2); r = rough * (1 + .30 * lo + .22 * mid + .10 * fine); h = mid * .00002 + fine * .000008
    if along is not None: st = np.where(np.abs(np.asarray(along, float)) > .5, 14.0, 900.0); q = fbm(P, 1.0, 2, .7, seed=seed + 4, stretch=st); col *= (1 + .10 * q)[:, None]; r = r * (1 + .16 * q); h = h + q * .000006
    if hammer: d1, d2, _ = cells(c.uv[m], 1 / hammer, seed=seed + 5); h = h - (1 - np.clip(d1 / .75, 0, 1) ** 2) * hammer * .018
    if pits: pt = sstep(.34, .60, fbm(P, 330, 3, .65, seed=seed + 8) + .22 * lo) * pits; h = h - pt * .00008; col = col * (1 - .45 * pt)[:, None]; r = r + .22 * pt
    c.put(m, col, r, 1.0, h)
    if scr:
        area = float((c.px[m] ** 2).sum()); f = c.scratches(int(area * 20000 * scr), .018, seed=seed + 11, width=.00035, where=m)[m] * .7; g = c.scratches(int(area * 2600 * scr), .020, seed=seed + 12, width=.0010, where=m)[m]; k = np.maximum(f, g); c.col[m] = mix(c.col[m], worn * .8, k * .38); c.rough[m] = lerp(c.rough[m], worn_rough, k * .45); c.h[m] -= f * .000010 + g * .000055
    e = edge_wear(c, m, wear, seed=seed + 21, chips=chips); c.put(m, worn * (1 + .16 * mid + .10 * fine)[:, None], worn_rough * (1 + .25 * fine), 1.0, -e * 0, k=e)
    if rust: ru = sstep(.12, .50, fbm(P, 60, 5, .62, seed=seed + 31) + (1 - c.aof[m]) * .55 + (1 - c.aon[m]) * .35 - .30) * (1 - e) * rust; c.put(m, RUST * (1 + .8 * fbm(P, 400, 3, seed=seed + 32))[:, None], .86, .15, .00003, k=np.clip(ru, 0, 1))
    if dirt: g = grime(c, m, dirt, seed=seed + 41) * (1 - e * .8); c.put(m, DIRT, .82, .25, k=g)
def leather(c, m, base=(.075, .038, .020), worn=(.21, .120, .066), rough=.55, grain=.0016, wear=1.0, seed=0, crease=1.0):
    P = c.P[m]; d1, d2, idc = cells(c.uv[m] + fbm(P, 300, 2, seed=seed)[:, None] * .0004, 1 / grain, seed=seed + 1); peb = sstep(.02, .34, d2 - d1); lo = fbm(P, 30, 4, seed=seed + 2); mid = fbm(P, 150, 3, seed=seed + 3); cr = sstep(.80, .97, ridged(P, 85, 3, seed=seed + 4)) * crease
    h = peb * .00007 - cr * .00022 + mid * .00006; col = np.array(base, F32) * (1 + .5 * lo + .25 * mid + .15 * (idc - .5))[:, None] * (.62 + .38 * peb)[:, None]; w = np.clip(edge_wear(c, m, .0022, seed=seed + 5, amin=8) + sstep(.25, .75, lo * .6 + mid * .5) * .5, 0, 1) * wear * (.4 + .6 * peb); c.put(m, col, rough + .12 * mid - .10 * lo + .1 * (1 - peb), 0, h); c.put(m, np.array(worn, F32) * (1 + .3 * mid)[:, None], rough + .12, 0, k=w * .75)
    sc = c.scratches(int(float((c.px[m] ** 2).sum()) * 9000), .010, seed=seed + 7, width=.0006, where=m)[m]; c.col[m] = mix(c.col[m], np.array(worn, F32), sc * .4); c.h[m] -= sc * .00006; g = grime(c, m, 1.0, seed=seed + 6); c.put(m, DIRT * .8, .7, 0, k=g)
def cloth_wrap(c, m, base=(.040, .033, .027), seed=0):
    P = c.P[m]; u = c.uv[m]; t = np.sin(u[:, 0] * TAU / .0011) * np.sin(u[:, 1] * TAU / .0011); lo = fbm(P, 40, 4, seed=seed); c.put(m, np.array(base, F32) * (1 + .5 * lo + .25 * t)[:, None], .88, 0, t * .00005 + lo * .0002)
_LIB = {}
def lib(name):
    """height map drawn by art/smith/detail.py: (H, W, 3), rows bottom-up"""
    if name not in _LIB:
        sys.path.insert(0, os.path.join(ROOT, 'art/smith')); import detail; p = os.path.join(detail.ensure(name), name + '.png'); im = bpy.data.images.load(p); im.colorspace_settings.name = 'Non-Color'; w, h = im.size; a = np.empty(w * h * im.channels, F32); im.pixels.foreach_get(a); _LIB[name] = (a.reshape(h, w, im.channels)[..., :3].copy(), detail); bpy.data.images.remove(im)
    return _LIB[name]
def sample(img, u, v, wrap=(True, True)):
    """bilinear lookup, u and v in 0..1 tiles"""
    h, w = img.shape[:2]; x, y = u * w - .5, v * h - .5; x0, y0 = np.floor(x).astype(int), np.floor(y).astype(int); fx, fy = (x - x0).astype(F32), (y - y0).astype(F32); ix = lambda a: a % w if wrap[0] else np.clip(a, 0, w - 1); iy = lambda a: a % h if wrap[1] else np.clip(a, 0, h - 1); a = img if img.ndim == 2 else img[..., 0]
    return (a[iy(y0), ix(x0)] * (1 - fx) + a[iy(y0), ix(x0 + 1)] * fx) * (1 - fy) + (a[iy(y0 + 1), ix(x0)] * (1 - fx) + a[iy(y0 + 1), ix(x0 + 1)] * fx) * fy
def ornament(kind, along, across, width):
    """relief 0..1 of a band: along in metres, across 0..1"""
    a, d = lib('orn'); k = d.ORN.index(kind); n = len(d.ORN); h = a.shape[0] // n; s = a[(n - 1 - k) * h:(n - k) * h, :, 0]; return sample(s, along / width / d.ORN_LEN, np.clip(across, .002, .998), (True, False)) * ((across > 0) & (across < 1))
def inside(q, poly):
    """even-odd test, q (n,2)"""
    r = np.zeros(len(q), bool); x, y = q[:, 0], q[:, 1]; p = np.asarray(poly, F32)
    for (x0, y0), (x1, y1) in zip(p, np.roll(p, -1, 0)):
        if y0 != y1: r ^= ((y0 > y) != (y1 > y)) & (x < (x1 - x0) * (y - y0) / (y1 - y0) + x0)
    return r
def shape(c, m, q, poly, cap=.02):
    """signed distance to a closed polygon in metres, negative inside"""
    p = np.asarray(poly, F32); d = c.strokes(m, q, [np.concatenate([p, p[:1]])], cap=cap); return np.where(inside(q, p), -d, d)
def slash(q, cuts, wob=None):
    """sword cuts [(x0, y0, x1, y1, bend, half width)], tapered at both ends -> V groove 0..1, raised lip 0..1, fine crush zone 0..1"""
    g, lip, near = (np.zeros(len(q), F32) for _ in range(3)); wob = 0 if wob is None else wob
    for x0, y0, x1, y1, bend, w in cuts:
        d = np.array([x1 - x0, y1 - y0], F32); L = float(np.hypot(*d)); d /= L; e = q - np.array([x0, y0], F32); u = (e @ d) / L; v = e @ np.array([-d[1], d[0]], F32) - bend * 4 * u * (1 - u) + wob * w * .3; k = (u > 0) & (u < 1); W_ = w * np.maximum(np.clip(4 * u * (1 - u), 0, 1) ** .45, 1e-3); a = np.abs(v)
        g = np.maximum(g, np.clip(1 - a / W_, 0, 1) * k); lip = np.maximum(lip, np.exp(-((v / W_ - 1.35) / .45) ** 2) * k); near = np.maximum(near, np.exp(-(a / (W_ * 2.4)) ** 2) * k)
    return g, lip, near
def groove(d, w, soft=.35): return 1 - sstep(w * (1 - soft), w * (1 + soft), d)
