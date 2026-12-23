"""BAKE: from a .blend made with smith.py to the finished game asset.

blender -b --factory-startup --disable-autoexec -P art/smith/bake.py -- IN.blend --id knight [--mode preview|final] [options]
  --mode     preview = 1024 px, few samples, under a minute. final = full size
  --res      plate=4096,sword=1024   overrides the texture size per set (or one number for all)
  --only     plate,sword             bake just these sets, take the others from the last run (same mode)
  --out      default public/assets/characters/<id>.glb
  --work     folder for the intermediate PNGs, default <scratch>/materials/bake/<id>_<mode>
  --no-retro
See README.md for what the .blend must contain.
"""
import bpy, sys, os, math, time, json, argparse, subprocess, shutil, zlib
import numpy as np
from mathutils import Vector, Matrix
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(os.path.dirname(HERE)); sys.path.insert(0, HERE)
import materials, detail, packer, retro
from detail import png, blur
T0 = time.time()
def log(*a): print(f'[bake {time.time() - T0:6.1f}s]', *a, flush=True)
SCRATCH = '/tmp/oswald-bake'
WEAPONS = {'Sword': 'weapon_r', 'Mace': 'weapon_r', 'Flask': 'weapon_r', 'Shield': 'shield_l'}
TIPS = {'Sword': (.10, .92), 'Mace': (.10, 1.15), 'Shield': None, 'Flask': None}
FINAL_RES = {'plate': 2048, 'sword': 1024, 'shield': 1024, 'mace': 2048, 'flask': 512, 'cloth': 1024}
OID = {}
DEFAULTS = dict(wear=1.0, grime=1.0, rust=1.0, etch=0.0, trim=0.0, orn='', density=1.0)

# ------------------------------------------------------------------------------------------------------------ collect
def visible_meshes():
    vl = bpy.context.view_layer; return [o for o in vl.objects if o.type == 'MESH' and not o.hide_render and not o.name.startswith('_') and len(o.data.polygons)]
def set_of(o):
    if o.get('set'): return str(o['set'])
    for w in WEAPONS:
        if o.name.split('_')[0].split('.')[0] == w: return w.lower()
    if o.name.startswith('Cloth_'): return o.name.lower()
    k = {materials.kind(s.material.name) for s in o.material_slots if s.material}
    return 'mail' if k == {'mail'} else 'plate'

def realise(o):
    """a plain copy of the evaluated mesh in world space, without the armature"""
    for m in o.modifiers:
        if m.type == 'ARMATURE': m.show_viewport = m.show_render = False
    dg = bpy.context.evaluated_depsgraph_get(); e = o.evaluated_get(dg); me = bpy.data.meshes.new_from_object(e, preserve_all_data_layers=True, depsgraph=dg); me.transform(o.matrix_world)
    if o.matrix_world.determinant() < 0: me.flip_normals()
    n = bpy.data.objects.new(o.name + '#', me); bpy.context.scene.collection.objects.link(n)
    for g in o.vertex_groups: n.vertex_groups.new(name=g.name)
    for k in o.keys():
        try: n[k] = o[k]
        except Exception: pass
    return n

def attr(me, name, kind, data):
    a = me.attributes.get(name)
    if a: me.attributes.remove(a)
    a = me.attributes.new(name, kind, 'POINT'); a.data.foreach_set('value' if kind == 'FLOAT' else 'vector', np.asarray(data, np.float32).ravel())
def curvature(me):
    """per vertex largest convex and concave normal curvature along the edges, 1/m"""
    n = len(me.vertices); co = np.empty(n * 3, np.float32); me.vertices.foreach_get('co', co); co = co.reshape(-1, 3); e = np.empty(len(me.edges) * 2, int); me.edges.foreach_get('vertices', e); e = e.reshape(-1, 2)
    no = np.empty(n * 3, np.float32); me.vertices.foreach_get('normal', no); no = no.reshape(-1, 3); a, b = e[:, 0], e[:, 1]; d = co[b] - co[a]; L2 = np.maximum((d * d).sum(1), 1e-10); L = np.sqrt(L2)
    ka, kb = -2 * (no[a] * d).sum(1) / np.maximum(L2, 9e-6), 2 * (no[b] * d).sum(1) / np.maximum(L2, 9e-6); vx, cc = np.zeros(n), np.zeros(n)
    for i, k in ((a, ka), (b, kb)): np.maximum.at(vx, i, k); np.maximum.at(cc, i, -k)
    w = np.zeros(n); np.add.at(w, a, 1); np.add.at(w, b, 1); w = np.maximum(w, 1)
    def sm(q): s = np.zeros(n); np.add.at(s, a, q[b]); np.add.at(s, b, q[a]); return q * .6 + s / w * .4
    return sm(vx), sm(cc)
def fill_attributes(o, rng):
    me = o.data; n = len(me.vertices); has = lambda k: k in me.attributes; P = {k: o.get(k, d) for k, d in DEFAULTS.items()}
    if not has('edge'): attr(me, 'edge', 'FLOAT', np.full(n, 1.0))
    if not has('sides'): attr(me, 'sides', 'FLOAT_VECTOR', np.full((n, 3), 9.0))
    if not has('strip'): attr(me, 'strip', 'FLOAT_VECTOR', np.zeros((n, 3)))
    vx, cc = curvature(me); attr(me, 'curv', 'FLOAT_VECTOR', np.stack([vx, cc, 0 * vx], 1)); seed = float(o['seed']) if 'seed' in o else (zlib.crc32(o.name.encode()) % 9973) / 9973.0
    attr(me, 'seed', 'FLOAT', np.full(n, seed)); me.attributes.new('oid', 'INT', 'POINT').data.foreach_set('value', np.full(n, OID.setdefault(o.name, len(OID)), np.int32)); orn = P['orn']; row = materials.ORN.index(orn) if orn in materials.ORN else -1.0
    attr(me, 'p1', 'FLOAT_VECTOR', np.tile([P['trim'], row, P['wear']], (n, 1))); attr(me, 'p2', 'FLOAT_VECTOR', np.tile([P['grime'], P['rust'], P['etch']], (n, 1))); attr(me, 'tear', 'FLOAT', np.full(n, float(o.get('tear', .30 if o.name.startswith('Cloth_') else 0))))

# ---------------------------------------------------------------------------------------------------------------- UV
def uv_array(me, name): u = np.empty(len(me.loops) * 2, np.float32); me.uv_layers[name].data.foreach_get('uv', u); return u.reshape(-1, 2)
def activate(o):
    bpy.ops.object.select_all(action='DESELECT'); o.select_set(True); bpy.context.view_layer.objects.active = o
def ensure_uv(o, again=False):
    """every object gets a layer 'Atlas' in metres (or keeps its own packed one, returns True then)"""
    me = o.data; names = [l.name for l in me.uv_layers]
    if 'Atlas' in names: return True
    def unwrap(): activate(o); bpy.ops.object.mode_set(mode='EDIT'); bpy.ops.mesh.select_all(action='SELECT'); bpy.ops.uv.smart_project(angle_limit=1.1, island_margin=.01); bpy.ops.object.mode_set(mode='OBJECT')
    if not names: unwrap(); me.uv_layers[0].name = 'UVMap'; names = ['UVMap']
    if 'UVMap' not in names: me.uv_layers[0].name = 'UVMap'
    src = uv_array(me, 'UVAtlas' if 'UVAtlas' in names else 'UVMap'); me.calc_loop_triangles(); t = np.empty(len(me.loop_triangles) * 3, int); me.loop_triangles.foreach_get('loops', t); v = np.empty(len(me.loop_triangles) * 3, int); me.loop_triangles.foreach_get('vertices', v)
    co = np.empty(len(me.vertices) * 3, np.float32); me.vertices.foreach_get('co', co); co = co.reshape(-1, 3)[v].reshape(-1, 3, 3); uv = src[t].reshape(-1, 3, 2); A3 = np.linalg.norm(np.cross(co[:, 1] - co[:, 0], co[:, 2] - co[:, 0]), axis=1).sum(); e1, e2 = uv[:, 1] - uv[:, 0], uv[:, 2] - uv[:, 0]; A2 = np.abs(e1[:, 0] * e2[:, 1] - e1[:, 1] * e2[:, 0]).sum()
    if A2 < A3 * 1e-7 and not again: log('note: collapsed UV map, unwrapping', o.name); me.uv_layers.active_index = 0; unwrap(); [me.uv_layers.remove(me.uv_layers[n]) for n in names[1:]]; me.uv_layers[0].name = 'UVMap'; return ensure_uv(o, True)
    metric = 'edge' in me.attributes and 'UVAtlas' in names; sheet = o.name.startswith('Cloth_'); k = 1.0 if metric or sheet else math.sqrt(A3 / max(A2, 1e-12))      # a cloth keeps its 0..1 (the cloth solver relies on it), anything else that is no smith plate is scaled to metres
    me.uv_layers.new(name='Atlas').data.foreach_set('uv', (src * k * (1.0 if sheet else float(o.get('density', 1.0)))).ravel())
    if not metric and not sheet: me.uv_layers['UVMap'].data.foreach_set('uv', (uv_array(me, 'UVMap') * k).ravel())
    return False
def pack(o, res): return packer.pack_mesh(o.data, 'Atlas', {4096: 8, 2048: 6, 1024: 4}.get(res, 3), res, 'oid')

def raster(o, res, layer='Atlas'):
    """which triangle covers which texel: (triangle index or -1, barycentric b, c), row 0 at the bottom. Plain numpy, good to about half a texel"""
    me = o.data; u = uv_array(me, layer).astype(np.float32) * res; me.calc_loop_triangles(); T = np.empty(len(me.loop_triangles) * 3, int); me.loop_triangles.foreach_get('loops', T); T = u[T].reshape(-1, 3, 2); tri = np.full(res * res, -1, np.int32); B, C = np.zeros(res * res, np.float32), np.zeros(res * res, np.float32)
    L = np.linalg.norm(T - np.roll(T, 1, 1), axis=2).max(1); step = np.clip(np.ceil(L * 1.7).astype(int), 1, None); step = np.where(step > 12, (np.ceil(step / 8) * 8).astype(int), step)
    for q in np.unique(step):
        i, j = np.meshgrid(np.arange(q + 1), np.arange(q + 1), indexing='ij'); ok = i + j <= q; b, c = (i[ok] / q).astype(np.float32), (j[ok] / q).astype(np.float32); k = np.where(step == q)[0]
        for part in np.array_split(k, max(len(k) * len(b) // 4000000, 1)):
            X = [T[part, 0, d:d + 1] * (1 - b - c) + T[part, 1, d:d + 1] * b + T[part, 2, d:d + 1] * c for d in (0, 1)]; at = (np.clip(X[1].astype(int), 0, res - 1) * res + np.clip(X[0].astype(int), 0, res - 1)).ravel(); tri[at] = np.repeat(part, len(b)); B[at] = np.tile(b, len(part)); C[at] = np.tile(c, len(part))
    return tri, B, C
def spread(o, R, val):
    """interpolates per-vertex values over the texels of raster()"""
    me = o.data; V = np.empty(len(me.loop_triangles) * 3, int); me.loop_triangles.foreach_get('vertices', V); V = V.reshape(-1, 3)[R[0]]; val = np.asarray(val, np.float32); b, c = R[1], R[2]
    if val.ndim > 1: b, c = b[:, None], c[:, None]
    return val[V[:, 0]] * (1 - b - c) + val[V[:, 1]] * b + val[V[:, 2]] * c
def points(me, what='co'): a = np.empty(len(me.vertices) * 3, np.float32); me.vertices.foreach_get(what, a); return a.reshape(-1, 3)
def rivets_of(o):
    """centres and radii of the separate little domes in an object made by smith.rivets_at"""
    me = o.data; e = np.empty(len(me.edges) * 2, int); me.edges.foreach_get('vertices', e); e = e.reshape(-1, 2); lab = np.arange(len(me.vertices)); co = points(me)
    while True:
        new = lab.copy(); np.minimum.at(new, e[:, 0], lab[e[:, 1]]); np.minimum.at(new, e[:, 1], lab[e[:, 0]]); new = new[new]
        if (new == lab).all(): break
        lab = new
    k = np.unique(lab, return_inverse=True)[1]; n = np.bincount(k); ctr = np.stack([np.bincount(k, co[:, i]) / n for i in range(3)], 1); r = np.zeros(len(n)); np.maximum.at(r, k, np.linalg.norm(co - ctr[k], axis=1)); return np.concatenate([ctr, r[:, None]], 1)
def drips(P, on, rivets, seed=3):
    """rust and dirt that rain washed down from the rivets. P: position of every texel, on: covered. 0..1"""
    out = np.zeros(len(P), np.float32); cell = .008; r = np.random.default_rng(seed)
    if not len(rivets): return out
    idx = np.where(on)[0]; q = np.floor(P[idx] / cell).astype(np.int64) + 4096; key = (q[:, 0] << 26) | (q[:, 1] << 13) | q[:, 2]; o_ = np.argsort(key); idx, key = idx[o_], key[o_]
    for x, y, z, rad in rivets:
        n = r.integers(1, 4); length = float(np.clip(r.lognormal(math.log(.040), .55), .014, .100)); c = np.floor(np.array([x, y, z]) / cell).astype(np.int64) + 4096; g = np.stack(np.meshgrid(np.arange(-2, 3), np.arange(-2, 3), np.arange(-int(length / cell) - 2, 2), indexing='ij'), -1).reshape(-1, 3) + c; k = (g[:, 0] << 26) | (g[:, 1] << 13) | g[:, 2]
        a, b = np.searchsorted(key, k), np.searchsorted(key, k, 'right'); at = np.concatenate([idx[i:j] for i, j in zip(a, b) if j > i] or [np.zeros(0, int)])
        if not len(at): continue
        d = P[at] - (x, y, z); down = -d[:, 2]; side = np.hypot(d[:, 0], d[:, 1]); v = np.exp(-np.maximum(np.linalg.norm(d, axis=1) - rad, 0) / .0022) * .8
        # sideways = along the plate, whichever way it faces
        across = d[:, 0] if np.ptp(d[:, 0]) > np.ptp(d[:, 1]) else d[:, 1]
        for _ in range(n): L = length * r.uniform(.4, 1); w = rad * r.uniform(.30, .70); off = r.normal(0, rad * .55); k = np.clip(down / L, 0, 1); v = np.maximum(v, np.clip(1 - np.abs(across - off) / (w * (1 - .55 * k)), 0, 1) ** .6 * (1 - k) ** .55 * (down > 0) * (side < rad * 3))
        out[at] = np.maximum(out[at], v)
    return out

# --------------------------------------------------------------------------------------------------------------- bake
def gpu():
    p = bpy.context.preferences.addons['cycles'].preferences; p.compute_device_type = 'METAL'; p.get_devices()
    for d in p.devices: d.use = d.type == 'METAL'
    sc = bpy.context.scene; sc.render.engine = 'CYCLES'; sc.cycles.device = 'GPU'; sc.cycles.use_denoising = False; sc.cycles.use_adaptive_sampling = False; sc.render.bake.margin = 0; sc.render.bake.use_clear = False; sc.render.bake.target = 'IMAGE_TEXTURES'; sc.render.use_persistent_data = False
    p.kernel_optimization_level = 'OFF'; b = sc.render.bake; b.normal_space = 'TANGENT'; b.normal_r, b.normal_g, b.normal_b = 'POS_X', 'POS_Y', 'POS_Z'
def bake(o, res, kind, what, samples):
    """kind EMIT with one of the BAKE_* emission nodes, or NORMAL. Returns (res, res, 4) float32, row 0 at the bottom"""
    im = bpy.data.images.new('target', res, res, alpha=True, float_buffer=True, is_data=True); im.pixels.foreach_set(np.full(res * res * 4, -9, np.float32)); im.update(); materials.steady()
    for s in o.material_slots:
        nt = s.material.node_tree; t = nt.nodes.get('TARGET') or nt.nodes.new('ShaderNodeTexImage'); t.name = 'TARGET'; t.image = im; nt.nodes.active = t; out, src = nt.nodes['OUT'], nt.nodes['BSDF'] if kind == 'NORMAL' else nt.nodes.get(what)
        if src is None: src = nt.nodes.get('BLACK') or nt.nodes.new('ShaderNodeEmission'); src.name = 'BLACK'; src.inputs[0].default_value = (0, 0, 0, 1)
        nt.links.new(src.outputs[0], out.inputs[0])
    bpy.context.scene.cycles.samples = samples; activate(o); o.data.uv_layers.active = o.data.uv_layers['Atlas']; o.data.uv_layers['Atlas'].active_render = True; bpy.ops.object.bake(type=kind, margin=0, use_clear=False, uv_layer='Atlas')
    a = np.empty(res * res * 4, np.float32); im.pixels.foreach_get(a); bpy.data.images.remove(im); a = a.reshape(res, res, 4); a[..., 3] = a[..., 0] > -5; a[..., :3] = np.maximum(a[..., :3], 0) if kind != 'NORMAL' else a[..., :3]; return a

def fill(a, m):
    """push-pull: every empty texel takes the colour of its nearest neighbourhood, so mip maps never see the background"""
    a = a * m[..., None]; lv = [(a, m.astype(np.float32))]
    while lv[-1][0].shape[0] > 1:
        x, w = lv[-1]; n = x.shape[0] // 2; w2 = w.reshape(n, 2, n, 2).sum((1, 3)); x2 = x.reshape(n, 2, n, 2, -1).sum((1, 3)); lv.append((x2 / np.maximum(w2, 1e-6)[..., None] * (w2 > 0)[..., None], (w2 > 0).astype(np.float32)))
    up = lv[-1][0]
    for x, w in lv[-2::-1]: up = np.repeat(np.repeat(up, 2, 0), 2, 1); up = np.where(w[..., None] > 0, x, up)
    return up
def dilate(a, m, n=6):
    """a few rings of real neighbours first, push-pull for the rest. Works on the ring pixels only, that is what makes 4096 bearable"""
    a = a.copy(); h, w = m.shape; on = m > 0; A = a.reshape(h * w, -1)
    for _ in range(n):
        g = on.copy()
        for ax in (0, 1): g = g | np.roll(g, 1, ax) | np.roll(g, -1, ax)
        i = np.flatnonzero(g & ~on)
        if not len(i): break
        y, x = np.divmod(i, w); s, c = np.zeros((len(i), A.shape[1]), np.float32), np.zeros(len(i), np.float32)
        for dy, dx in ((0, 1), (0, -1), (1, 0), (-1, 0), (1, 1), (1, -1), (-1, 1), (-1, -1)): j = (y - dy) % h * w + (x - dx) % w; q = on.ravel()[j].astype(np.float32); s += A[j] * q[:, None]; c += q
        A[i] = s / c[:, None]; on = g
    return fill(a, on.astype(np.float32))
srgb = lambda x: np.where(x <= .0031308, x * 12.92, 1.055 * np.maximum(x, 1e-9) ** (1 / 2.4) - .055)

def geometry(o, res, rivets=()):
    """what the mesh itself knows about every texel, for the drips and for the retro painter"""
    me = o.data; R = raster(o, res); on = R[0] >= 0; sh = (res, res); P = spread(o, R, points(me)); e = np.empty(len(me.vertices), np.float32); me.attributes['edge'].data.foreach_get('value', e); mi = np.empty(len(me.polygons), int); me.polygons.foreach_get('material_index', mi); tp = np.empty(len(me.loop_triangles), int); me.loop_triangles.foreach_get('polygon_index', tp)
    kinds = np.array([retro.cls_id(s.material.name.split('@')[0]) for s in o.material_slots]); p1 = np.empty(len(me.vertices) * 3, np.float32); me.attributes['p1'].data.foreach_get('vector', p1); cls = kinds[mi[tp[R[0]]]]; edge = spread(o, R, e); trim = spread(o, R, p1.reshape(-1, 3)[:, 0])
    cls = np.where((trim > .001) & (edge < trim), retro.cls_id('gold'), cls); return on.reshape(sh), dict(drip=drips(P, on, rivets).reshape(sh), cls=cls.reshape(sh), edge=np.where(on, edge, 1).reshape(sh), light=(retro.form_light(spread(o, R, points(me, 'normal'))) * on).reshape(sh))
def bake_set(name, o, res, final, work, rivets=()):
    """bakes one joined object, writes <work>/<name>_{base,orm,normal,emit}.png and returns the maps for the retro pass"""
    q = 4 if final else 1; t = time.time(); mres = min(res, 2048)
    for s in o.material_slots:                                                                       # pass 1: mesh maps. R wide occlusion, G contact, B drips
        nt = s.material.node_tree; nt.nodes.clear(); out = nt.nodes.new('ShaderNodeOutputMaterial'); out.name = 'OUT'; e = nt.nodes.new('ShaderNodeEmission'); e.name = 'BAKE_ao'; c = nt.nodes.new('ShaderNodeCombineColor'); nt.links.new(c.outputs[0], e.inputs[0])
        for i, (d, k) in enumerate(((.09, 6), (.014, 4))): a = nt.nodes.new('ShaderNodeAmbientOcclusion'); a.samples = k; a.inputs['Distance'].default_value = d * float(o.get('ao_scale', 1)); nt.links.new(a.outputs['AO'], c.inputs[i])
    ao = bake(o, mres, 'EMIT', 'BAKE_ao', 16 * q); m = ao[..., 3] > .5; ao = dilate(ao[..., :3], m.astype(np.float32), 3); s = blur(ao, .8, (False, False)); ao = np.where(m[..., None], s, ao); on, info = geometry(o, mres, rivets); ao[..., 2] = blur(info.pop('drip'), .7, (False, False))
    im = bpy.data.images.new('ao_' + name, mres, mres, float_buffer=True, is_data=True); im.pixels.foreach_set(np.concatenate([ao, np.ones((mres, mres, 1), np.float32)], -1).astype(np.float32).ravel()); im.update()
    for s in o.material_slots: materials.build(s.material.name, {'ao': im})
    emis = any(s.material.node_tree.nodes.get('BAKE_emit') for s in o.material_slots); C = bake(o, res, 'EMIT', 'BAKE_color', 4 * q); R = bake(o, res, 'EMIT', 'BAKE_orm', 4 * q); N = bake(o, res, 'NORMAL', None, 4 * q); E = bake(o, res, 'EMIT', 'BAKE_emit', 4 * q) if emis else None
    m = (C[..., 3] > .5).astype(np.float32); cover = m.mean(); n = N[..., :3] * 2 - 1; L = np.linalg.norm(n, axis=-1); L = np.where(m > 0, np.clip(L, .3, 1), 1); n = n / np.maximum(np.linalg.norm(n, axis=-1, keepdims=True), 1e-6); n[..., 2] = np.maximum(n[..., 2], .05)
    rough = R[..., 1]; al = rough ** 2; rough = np.sqrt(np.sqrt(np.minimum(al * al + np.minimum((1 - L) / L, .10), 1)))                 # lost normal detail becomes roughness, so highlights do not sparkle
    big = ao if mres == res else np.repeat(np.repeat(ao, res // mres, 0), res // mres, 1); alpha = R[..., 0]; occ = np.clip(big[..., 0], 0, 1) ** .8 * (.35 + .65 * np.clip(big[..., 1], 0, 1))
    base = dilate(np.concatenate([C[..., :3], alpha[..., None]], -1), m); orm = dilate(np.stack([occ, rough, R[..., 2]], -1), m); nn = dilate(n, m); nn /= np.maximum(np.linalg.norm(nn, axis=-1, keepdims=True), 1e-6); out = {}
    has_alpha = bool((alpha[m > 0] < .5).any())
    def write(k, a): p = os.path.join(work, f'{name}_{k}.png'); png(p, a[::-1]); out[k] = p
    write('base', np.concatenate([srgb(np.clip(base[..., :3], 0, 1)), base[..., 3:]], -1) if has_alpha else srgb(np.clip(base[..., :3], 0, 1))); write('orm', orm); write('normal', nn * .5 + .5)
    if E is not None: write('emit', srgb(np.clip(dilate(E[..., :3], m), 0, 1)))
    log(f'{name}: {res}px, {cover * 100:.0f}% used, {time.time() - t:.1f}s'); return dict(files=out, alpha=has_alpha, res=res, cover=round(float(cover), 3), np=dict(base=base, orm=orm, normal=nn, mask=m, ao=big, **info))

# --------------------------------------------------------------------------------------------------------------- main
def main():
    ap = argparse.ArgumentParser(); ap.add_argument('src'); ap.add_argument('--id', required=True); ap.add_argument('--mode', default='preview'); ap.add_argument('--res', default=''); ap.add_argument('--only', default=''); ap.add_argument('--out'); ap.add_argument('--work'); ap.add_argument('--no-retro', action='store_true'); a = ap.parse_args(sys.argv[sys.argv.index('--') + 1:])
    final = a.mode == 'final'; work = a.work or os.path.join(SCRATCH, f'{a.id}_{a.mode}'); os.makedirs(work, exist_ok=True); out = os.path.abspath(a.out or os.path.join(ROOT, 'public/assets/characters', a.id + '.glb')); only = [x for x in a.only.split(',') if x]
    bpy.ops.wm.open_mainfile(filepath=os.path.abspath(a.src), load_ui=False, use_scripts=False); sc = bpy.context.scene; rig = bpy.data.objects['Rig']; rig.data.pose_position = 'REST'; gpu(); bpy.context.view_layer.update()
    over = {}; 
    for x in a.res.split(','):
        if '=' in x: k, v = x.split('='); over[k] = int(v)
        elif x: over['*'] = int(x)
    def final_res(s): b = s.split('_')[0]; return FINAL_RES.get(s) or FINAL_RES.get(b) or 1024
    def resolution(s): return over.get(s) or over.get(s.split('_')[0]) or over.get('*') or final_res(s) // (1 if final else 2)
    # ---- collect and prepare
    src = visible_meshes(); empties = {o.name: o.matrix_world.copy() for o in bpy.data.objects if o.type == 'EMPTY'}; rng = np.random.default_rng(1); sets = {}; tri = lambda o: sum(len(p.vertices) - 2 for p in o.data.polygons)
    for o in src:
        n = realise(o); ready = bool(o.get('baked')); own = ready or (fill_attributes(n, rng), ensure_uv(n))[1]; sets.setdefault(set_of(o), []).append((o, n, own))
        for s in () if ready else n.material_slots:
            if s.material is None or not materials.kind(s.material.name): log('WARNING: unknown material', o.name, s.material and s.material.name, '-> steel'); s.material = bpy.data.materials.get('steel') or bpy.data.materials.new('steel')
    for k, v in sets.items():
        own = [x[0].name for x in v if x[0].get('baked')]
        if own and len(own) < len(v): raise SystemExit(f'set "{k}" mixes finished objects {own} with {[x[0].name for x in v if not x[0].get("baked")]}: remove those or give them another o["set"]')
        for f in {x[0]['baked'] for x in v if x[0].get('baked')}:
            if not os.path.exists(os.path.join(ROOT, f)): raise SystemExit(f'set "{k}": {f} (from o["baked"]) does not exist')          # say so now, not after the bake
    log('sets', {k: (len(v), sum(tri(n) for _, n, _ in v)) for k, v in sets.items()})
    rivets = [rivets_of(n) for L in sets.values() for o, n, _ in L if 'rivet' in o.name.lower() and len(n.data.vertices)]; rivets = np.concatenate(rivets) if rivets else np.zeros((0, 4))
    # ---- join, one object per set
    joined = {}
    for s, L in sets.items():
        first = L[0][0]; bpy.ops.object.select_all(action='DESELECT')
        for _, n, _ in L: n.select_set(True)
        bpy.context.view_layer.objects.active = L[0][1]
        if len(L) > 1: bpy.ops.object.join()
        o = bpy.context.view_layer.objects.active; o.name = '@' + s; o.data.name = o.name; joined[s] = o; o['own'] = all(x[2] for x in L)
        if first.get('baked'): continue                                                                   # brings its own finished textures and material names
        for i, sl in enumerate(o.material_slots):                                                        # private copies, so every set can have its own maps
            k = materials.kind(sl.material.name); nm = f'{k}@{s}'; m = bpy.data.materials.get(nm) or bpy.data.materials.new(nm); m.use_nodes = True; sl.material = m
    for o in src: o.hide_render = True
    # ---- pack
    for s, o in joined.items():
        if s == 'mail' or s.startswith('cloth_') or o['own']: continue
        X = pack(o, final_res(s)); log('packed', s, f'{float(X["fill"]) * 100:.0f}% filled,', round(float(X['s']) * final_res(s)), 'texels per metre at full size')
    # ---- bake
    man = dict(id=a.id, mode=a.mode, materials={}); done = {}
    for s, o in joined.items():
        if s == 'mail' or o.get('baked'): continue
        meta = os.path.join(work, s + '.json')
        if only and s not in only and os.path.exists(meta): done[s] = json.load(open(meta)); continue
        done[s] = r = bake_set(s, o, resolution(s), final, work, rivets); json.dump({k: v for k, v in r.items() if k != 'np'}, open(meta, 'w'))
    if 'mail' in joined: done['mail'] = dict(files=detail.mail_textures(work, 1024 if final else 512), alpha=False)
    # ---- final objects
    keep = []; ready_retro = []
    for s, o in joined.items():
        me = o.data; kinds = [sl.material.name.split('@')[0] for sl in o.material_slots]; f = done.get(s, {}); names = []; cls = []; ready = o.get('baked'); uvn = 'UVMap' if s == 'mail' else 'Atlas' if 'Atlas' in me.uv_layers else me.uv_layers[0].name
        if ready:
            info = json.load(open(os.path.join(ROOT, ready)))['materials']; [v.update(files={k: os.path.join(ROOT, p) for k, p in v['files'].items()}) for v in info.values()]; man['materials'].update(info); folder = os.path.join(os.path.dirname(os.path.dirname(os.path.join(ROOT, ready))), 'retro'); ready_retro += [(n, os.path.join(folder, n + '.png')) for n in info]
            for sl in o.material_slots:
                if sl.material.name not in info: log('WARNING:', s, 'material', sl.material.name, 'is not in', ready)
            log(s, 'comes with its own textures:', ', '.join(info)); kinds = []
        for k in kinds: names.append(f'{a.id}_mail' if s == 'mail' else f'{a.id}_{s}' + (f'_{k}' if k.startswith('glow') else '' if k in materials.METALS or all(q not in materials.METALS for q in kinds) else '_soft')); cls.append(k)
        uniq = list(dict.fromkeys(names)); idx = np.empty(len(me.polygons), int); me.polygons.foreach_get('material_index', idx); lut = np.array([uniq.index(n) for n in names], int)
        if not ready: me.materials.clear()
        for n in uniq:
            m = bpy.data.materials.get(n) or bpy.data.materials.new(n); m.use_nodes = True; me.materials.append(m); k = cls[names.index(n)]; ex = dict(chrome=.3 if k == 'mail' else 1.0 if k in materials.METALS else 0.0, **({'detail': 0.0 if k == 'mail' else .15} if k in materials.METALS else {}))
            if k.startswith('glow_'): ex['glow'] = k[5:]
            man['materials'][n] = dict(files=f.get('files', {}), alpha=f.get('alpha', False), extras=ex, tile='mail' if s == 'mail' else None, double=True, emissive=3.0 if k.startswith('glow_') else 1.0)
        if not ready: me.polygons.foreach_set('material_index', lut[idx])
        me.update()
        for l in [l.name for l in me.uv_layers]:
            if l != uvn: me.uv_layers.remove(me.uv_layers[l])
        if s == 'mail': u = uv_array(me, 'UVMap') / detail.MAIL_TILE; me.uv_layers[0].data.foreach_set('uv', u.astype(np.float32).ravel())
        for at in [x.name for x in me.attributes if x.name in ('edge', 'sides', 'strip', 'curv', 'seed', 'p1', 'p2', 'tear', 'oid')]: me.attributes.remove(me.attributes[at])
        w = next((w for w in WEAPONS if w.lower() == s), None); srcs = [x[0] for x in sets[s]]
        for k in [k for k in o.keys()]:
            if k not in ('_RNA_UI',): del o[k]
        if w:
            bone = WEAPONS[w]; o.vertex_groups.clear(); M = rig.matrix_world @ rig.data.bones[bone].matrix_local; M = Matrix.Identity(4) if srcs[0].get('space') == 'socket' else M.inverted(); me.transform(M); hang(o, rig, bone)       # o['space'] = 'socket': modelled at the origin, as the socket sees it
            for x in srcs: x.name = 'old_' + x.name
            o.name = w; keep.append(o)
            for e, y in zip(('base', 'tip'), TIPS[w] or ()):
                n = f'{w}_{e}'; b = bpy.data.objects.get(n); L = M @ empties[n].translation if n in empties else Vector((0, y, 0))
                if b: bpy.data.objects.remove(b)
                b = bpy.data.objects.new(n, None); sc.collection.objects.link(b); b.parent = o; b.location = L; keep.append(b)
                if n not in empties: log('note: no empty', n, '- placed at', y)
        else:
            o.parent = rig; md = o.modifiers.new('Armature', 'ARMATURE'); md.object = rig; keep.append(o); real = srcs[0].name if s.startswith('cloth_') else f'{a.id.capitalize()}_{s}'
            if s.startswith('cloth_'):
                srcs[0].name = 'old_' + real
                for k in ('cols', 'rows'): o[k] = int(srcs[0].get(k, 0)); 
                if not o['cols']: log('WARNING:', real, 'has no cols/rows properties')
            o.name = real
    for o in keep: o.data and setattr(o.data, 'name', o.name)
    raw = os.path.join(work, 'raw.glb'); bpy.ops.object.select_all(action='DESELECT'); rig.hide_set(False); rig.select_set(True)
    for o in keep: o.hide_set(False); o.select_set(True)
    bpy.context.view_layer.objects.active = rig; bpy.ops.export_scene.gltf(filepath=raw, export_format='GLB', use_selection=True, export_animations=False, export_skins=True, export_def_bones=False, export_yup=True, export_extras=True, export_image_format='NONE', export_materials='EXPORT', export_tangents=False, export_all_influences=False, export_influence_nb=4)
    man['out'] = out; json.dump(man, open(os.path.join(work, 'manifest.json'), 'w'), indent=1); log('geometry exported')
    node = shutil.which('node') or '/opt/homebrew/bin/node'; r = subprocess.run([node, os.path.join(HERE, 'pack.mjs'), raw, os.path.join(work, 'manifest.json'), out], capture_output=True, text=True); print(r.stdout, r.stderr[-3000:])
    if r.returncode: raise SystemExit('pack failed')
    if not a.no_retro:
        retro.make(a.id, done, man, final, log)
        for n, p in ready_retro:
            if os.path.exists(p): shutil.copy(p, os.path.join(retro.OUT, n + '.png'))
    log('DONE', out)
def hang(o, rig, bone):
    """parents o to a bone so that its local space is the bone's rest space (glTF: child of the joint without a transform)"""
    o.parent = rig; o.parent_type = 'BONE'; o.parent_bone = bone; L = rig.data.bones[bone].length; o.matrix_parent_inverse = Matrix.Identity(4); o.matrix_basis = Matrix.Translation((0, -L, 0))
if __name__ == '__main__': main()
