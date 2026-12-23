"""Skeletons. The CC0 classroom skeleton is cut into rigid bones, given a forward-kinematic rig, posed, aged and scattered."""
import numpy as np, os, json
from .mb import MB, unit, vnormals, Frame
from .noise import Waves, smooth, fbm
from . import layout as L
V = np.asarray
_AT = json.load(open(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'materials.json')))['atlases']
def memo(name, fn):
    """decimated scans are kept in cache/models"""
    d = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'cache/models'); f = os.path.join(d, name + '.npy')
    if os.path.exists(f): return np.load(f, allow_pickle=True).item()['x']
    x = fn(); os.makedirs(d, exist_ok=True); np.save(f, dict(x=x), allow_pickle=True); return x
def tile_uv(UV, atlas, tile):
    """0..1 of a scan -> its box in the shared picture"""
    W, H = _AT[atlas]['size']; x, y, n = _AT[atlas]['tiles'][tile]['box']; U = np.clip(V(UV, float), .002, .998); return np.stack([(x + U[:, 0] * n) / W, 1 - (y + (1 - U[:, 1]) * n) / H], 1)
SRC = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'cache/src')

def load_glb(path, ratio=None, target=None, weld=True, maxside=None, pick=None):
    """imports a GLB/glTF through Blender, applies transforms, optionally decimates. -> list of dict(P,N,UV,F,name)"""
    import bpy, bmesh
    keep = set(bpy.data.objects); bpy.ops.import_scene.gltf(filepath=path); new = [o for o in bpy.data.objects if o not in keep]; out = []; tot = sum(len(o.data.polygons) for o in new if o.type == 'MESH' and (pick is None or pick(o.name)))
    for o in new:
        if o.type != 'MESH' or (pick and not pick(o.name)): continue
        me = o.data; r = ratio if ratio else (min(1, target / max(1, tot)) if target else 1)
        if weld: bm = bmesh.new(); bm.from_mesh(me); bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-5); bm.to_mesh(me); bm.free()
        if r < .999: m = o.modifiers.new('d', 'DECIMATE'); m.ratio = r; m.use_collapse_triangulate = True
        e = o.evaluated_get(bpy.context.evaluated_depsgraph_get()); m2 = e.to_mesh(); m2.calc_loop_triangles(); n = len(m2.vertices); co = np.empty(n * 3, np.float32); m2.vertices.foreach_get('co', co); M = V(o.matrix_world); P = co.reshape(-1, 3) @ M[:3, :3].T + M[:3, 3]
        lt = np.empty(len(m2.loop_triangles) * 3, np.int32); m2.loop_triangles.foreach_get('loops', lt); lv = np.empty(len(m2.loops), np.int32); m2.loops.foreach_get('vertex_index', lv); uv = np.zeros(len(m2.loops) * 2, np.float32)
        if m2.uv_layers.active: m2.uv_layers.active.data.foreach_get('uv', uv)
        uv = uv.reshape(-1, 2); key = np.c_[lv, np.round(uv * 8192).astype(np.int64)]; u, first, inv = np.unique(key, axis=0, return_index=True, return_inverse=True); inv = inv.ravel(); F = inv[lt].reshape(-1, 3); P2 = P[u[:, 0]]
        if np.linalg.det(M[:3, :3]) < 0: F = F[:, ::-1]
        out.append(dict(name=o.name, mat=me.materials[0].name if me.materials and me.materials[0] else '', P=P2.astype(float), UV=uv[first].astype(float), F=F, N=vnormals(P2, F))); e.to_mesh_clear()
    for o in new: bpy.data.objects.remove(o)
    return out

# joints of the model (metres, Blender axes, facing -Y), x > 0 = its left
J = dict(pelvis=(0, .06, .10), lumbar=(0, .085, .20), chest=(0, .09, .34), neck=(0, .085, .64), skull=(0, .045, .735), hip=(.093, .025, .005), knee=(.120, .035, -.420), ankle=(.125, .068, -.815), shoulder=(.200, .098, .585), elbow=(.262, .112, .268), wrist=(.314, .050, .045))
PARENT = dict(lumbar='pelvis', chest='lumbar', neck='chest', skull='neck', hip='pelvis', knee='hip', ankle='knee', shoulder='chest', elbow='shoulder', wrist='elbow')
BONES = ['pelvis', 'lumbar', 'chest', 'neck', 'skull'] + [f'{b}_{s}' for s in 'lr' for b in ('hip', 'knee', 'ankle', 'shoulder', 'elbow', 'wrist')]
def joint(b): n, _, s = b.partition('_'); p = V(J[n], float); return p * (-1, 1, 1) if s == 'r' else p
def parent(b): n, _, s = b.partition('_'); q = PARENT.get(n); return None if q is None else (f'{q}_{s}' if q in ('hip', 'knee', 'shoulder', 'elbow') else q)

def segment(P, F):
    """bone index per vertex of the welded model"""
    n = len(P); lab = np.full(n, -1); par = np.arange(n)      # loose parts
    from collections import deque
    adj = [[] for _ in range(n)]
    for a, b, c in F: adj[a] += [b, c]; adj[b] += [a, c]; adj[c] += [a, b]
    comp = np.full(n, -1); k = 0
    for i in range(n):
        if comp[i] >= 0: continue
        dq = deque([i]); comp[i] = k
        while dq:
            x = dq.popleft()
            for y in adj[x]:
                if comp[y] < 0: comp[y] = k; dq.append(y)
        k += 1
    x, y, z = P.T; idx = {b: i for i, b in enumerate(BONES)}
    for c in range(k):
        m = comp == c; arm = np.abs(x[m]).min() > .12
        if arm:
            s = 'l' if x[m].mean() > 0 else 'r'; lab[m & (z >= .262)] = idx['shoulder_' + s]; lab[m & (z < .262) & (z >= .045)] = idx['elbow_' + s]; lab[m & (z < .045)] = idx['wrist_' + s]
        else:
            lab[m] = idx['chest']; lab[m & (z < .335) & (np.abs(x) < .055) & (y > .02)] = idx['lumbar']; lab[m & (z < .205)] = idx['pelvis']; lab[m & (z < .205) & (z > .15) & (np.abs(x) < .055) & (y > .05)] = idx['lumbar']
            lab[m & (z > .640) & (np.abs(x) < .075)] = idx['neck']; lab[m & (z > .715)] = idx['skull']; lab[m & (z > .675) & (y < .02)] = idx['skull']
            for s, sg in (('l', 1), ('r', -1)):
                h = joint('hip_' + s); leg = m & (x * sg > .02) & ((z < -.075) | ((z < .06) & (np.hypot(x - h[0], (y - h[1])) < .062 + .25 * np.clip(-z, 0, .1)) & (x * sg > .080)) | ((z < .035) & (x * sg > .125)))
                lab[leg] = idx['hip_' + s]; lab[m & (x * sg > .02) & (z < -.425)] = idx['knee_' + s]; lab[m & (x * sg > .02) & (z < -.815)] = idx['ankle_' + s]
            lab[m & (z < -.886)] = -2      # classroom stand
    return lab
def rx(a): c, s = np.cos(np.radians(a)), np.sin(np.radians(a)); return V([[1, 0, 0], [0, c, -s], [0, s, c]])
def ry(a): c, s = np.cos(np.radians(a)), np.sin(np.radians(a)); return V([[c, 0, s], [0, 1, 0], [-s, 0, c]])
def rz(a): c, s = np.cos(np.radians(a)), np.sin(np.radians(a)); return V([[c, -s, 0], [s, c, 0], [0, 0, 1]])
def euler(x, y, z): return rz(z) @ ry(y) @ rx(x)

class Skeleton:
    def __init__(s, ratio=.55): s.parts = memo(f'skeleton_{ratio}', lambda: s.make(ratio))
    def make(s, ratio):
        o = load_glb(os.path.join(SRC, 'skeleton/m.glb'))[0]; P, F = o['P'], o['F']
        _, inv = np.unique(np.round(P / 1e-5).astype(np.int64), axis=0, return_inverse=True); inv = inv.ravel(); first = np.unique(inv, return_index=True)[1]; lab = segment(P[first], inv[F])[inv]
        s.parts = {}
        for i, b in enumerate(BONES):
            f = F[(lab[F] == i).all(1)]; u, iv = np.unique(f, return_inverse=True); s.parts[b] = dict(P=P[u], UV=o['UV'][u], F=iv.reshape(-1, 3))
        s.decimate(ratio); return s.parts
    def decimate(s, ratio):
        import bpy, bmesh
        for b, p in s.parts.items():
            r = ratio * (1.25 if b == 'skull' else .62 if b == 'chest' else .95 if b.startswith('wrist') else .8); me = bpy.data.meshes.new('b'); bm = bmesh.new(); vs = [bm.verts.new(x) for x in p['P']]; uvl = bm.loops.layers.uv.new('uv')
            for f in p['F']:
                try: q = bm.faces.new([vs[i] for i in f])
                except ValueError: continue
                for l, i in zip(q.loops, f): l[uvl].uv = p['UV'][i]
            bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-5); bmesh.ops.holes_fill(bm, edges=[e for e in bm.edges if e.is_boundary], sides=200 if b.startswith('ankle') else 60); bmesh.ops.triangulate(bm, faces=bm.faces); bm.to_mesh(me); bm.free(); o = bpy.data.objects.new('b', me); bpy.context.scene.collection.objects.link(o)
            if r < .999: m = o.modifiers.new('d', 'DECIMATE'); m.ratio = min(1, r)
            e = o.evaluated_get(bpy.context.evaluated_depsgraph_get()); m2 = e.to_mesh(); m2.calc_loop_triangles(); co = np.empty(len(m2.vertices) * 3, np.float32); m2.vertices.foreach_get('co', co); co = co.reshape(-1, 3); lt = np.empty(len(m2.loop_triangles) * 3, np.int32); m2.loop_triangles.foreach_get('loops', lt); lv = np.empty(len(m2.loops), np.int32); m2.loops.foreach_get('vertex_index', lv); uv = np.empty(len(m2.loops) * 2, np.float32); m2.uv_layers[0].data.foreach_get('uv', uv); uv = uv.reshape(-1, 2)
            key = np.c_[lv, np.round(uv * 8192).astype(np.int64)]; u, first, inv = np.unique(key, axis=0, return_index=True, return_inverse=True); inv = inv.ravel(); Q = co[u[:, 0]].astype(float); f = inv[lt].reshape(-1, 3); s.parts[b] = dict(P=Q, UV=tile_uv(uv[first], 'bone', 'skeleton'), F=f, N=vnormals(Q, f)); e.to_mesh_clear(); bpy.data.objects.remove(o); bpy.data.meshes.remove(me)
        print('  skeleton', sum(len(p['F']) for p in s.parts.values()), {b: len(p['F']) for b, p in s.parts.items()})
    def pose(s, mb, rot, root, R0=np.eye(3), skip=(), scale=1.0, seed=0, tint=(1, 1, 1), loose=(), mat='env_bone', drop=.0):
        """rot[bone] = (x,y,z) degrees about its joint in rest axes. Children follow. root = world position of the pelvis joint"""
        X = {}; rng = np.random.default_rng(seed)
        for b in BONES:
            r = euler(*rot.get(b, (0, 0, 0))); p = parent(b); j = joint(b)
            if p is None: X[b] = (R0 @ r, V(root, float))
            else: Rp, tp = X[p]; X[b] = (Rp @ r, tp + Rp @ ((j - joint(p)) * scale))
        for b in BONES:
            if b in skip: continue
            put(mb, s.parts[b], *X[b], joint(b), scale, rng, tint, mat)
        return X

def put(mb, p, R, t, pivot, scale=1.0, rng=None, tint=(1, 1, 1), mat='env_bone', dens=46, bake=True):
    """one rigid piece, lightmap = box projection onto its two largest axes, front and back side by side"""
    Q0 = p['P'] - pivot; W = Q0 * scale @ R.T + t; N = p['N'] @ R.T; lo, hi = Q0.min(0), Q0.max(0); d = (hi - lo) * scale; ax = np.argsort(-d)[:2]; third = 3 - ax.sum(); q = (Q0[:, ax] - lo[ax]) * scale
    fn = np.cross(p['P'][p['F'][:, 1]] - p['P'][p['F'][:, 0]], p['P'][p['F'][:, 2]] - p['P'][p['F'][:, 0]])[:, third] > 0; g = .03; ch = mb.chart(d[ax[0]] * 2 + g, d[ax[1]], dens); rng = rng or np.random.default_rng(0); tt = V(tint, float) * (1 + rng.normal(0, .05))
    for side in (True, False):
        f = p['F'][fn == side]
        if len(f) == 0: continue
        u, iv = np.unique(f, return_inverse=True); lm = q[u] + (0 if side else d[ax[0]] + g, 0); mb.add(mat, W[u], iv.reshape(-1, 3), p['UV'][u], N[u], lm, ch, tint=tt, cav=np.clip(.35 + .5 * fbm(p['P'][u] * 9, 3, 3), 0, .85), bake=bake)
def lay(mb, p, R, t, pivot, scale=1.0, rng=None, tint=(1, 1, 1), mat='env_bone', dens=46, yaw=0.0):
    """one small piece that lies on the ground. Lightmap = seen from above; what faces the ground borrows that light, nobody can look under it. yaw = direction of its long side"""
    B = rz(yaw); Q = (p['P'] - pivot) * scale @ R.T @ B; lo, hi = Q.min(0), Q.max(0); d = hi - lo; W = Q @ B.T + t; ch = mb.chart(d[0], d[1], dens); rng = rng or np.random.default_rng(0); up = np.cross(W[p['F'][:, 1]] - W[p['F'][:, 0]], W[p['F'][:, 2]] - W[p['F'][:, 0]])[:, 2] > 0
    mb.add(mat, W, p['F'], p['UV'], p['N'] @ R.T, (Q - lo)[:, :2], ch, tint=V(tint, float) * (1 + rng.normal(0, .05)), cav=np.clip(.30 + .5 * fbm(p['P'] * 9, 3, 3), 0, .80), bake=up)

# rotations in degrees about x (bend forward / limbs: negative swings to the front), y (sideways), z (twist). R0 = attitude of the pelvis in the world
POSES = {
    'slumped': dict(root=(0, 0, .105), R0=(-14, 0, 0), rot=dict(lumbar=(10, 0, 4), chest=(16, 4, 6), neck=(-2, 10, 8), skull=(-6, 17, 18), hip_l=(-68, -16, 0), knee_l=(6, 0, 0), ankle_l=(-28, 0, -18), hip_r=(-96, 14, 0), knee_r=(88, 0, 0), ankle_r=(-14, 0, 0), shoulder_l=(4, -14, 0), elbow_l=(-24, 0, 0), wrist_l=(0, 20, 0), shoulder_r=(-38, 12, 0), elbow_r=(-22, 0, 10), wrist_r=(26, 0, 0))),
    'hanging': dict(root=(0, 0, 1.12), R0=(4, 0, 0), rot=dict(lumbar=(4, 3, 0), chest=(6, 4, 0), neck=(12, 9, 8), skull=(4, 19, 12), hip_l=(-12, -3, 0), knee_l=(22, 0, 0), ankle_l=(38, 0, 0), hip_r=(-3, 4, 0), knee_r=(10, 0, 0), ankle_r=(42, 0, 0), shoulder_l=(-10, -148, 0), elbow_l=(-10, -8, 0), wrist_l=(0, -20, 0), shoulder_r=(-10, 156, 0), elbow_r=(-6, 4, 0), wrist_r=(10, 24, 0))),
    'prone': dict(root=(0, 0, .13), R0=(84, 0, 0), rot=dict(lumbar=(-6, 6, 4), chest=(-8, 8, 6), neck=(-30, 6, 0), skull=(-52, 12, 22), hip_l=(4, -10, 0), knee_l=(6, 0, 0), ankle_l=(50, 0, 0), hip_r=(-34, 34, 0), knee_r=(62, 0, 0), ankle_r=(40, 0, 0), shoulder_l=(-158, -20, 0), elbow_l=(-12, 0, 0), wrist_l=(20, 0, 0), shoulder_r=(-20, 46, 0), elbow_r=(-70, 0, 0), wrist_r=(10, 0, 0))),
    'gibbet': dict(root=(0, 0, .72), R0=(-6, 0, 0), rot=dict(lumbar=(12, 4, 0), chest=(16, 6, 8), neck=(24, 10, 0), skull=(30, 20, 10), hip_l=(-52, -6, 0), knee_l=(84, 0, 0), ankle_l=(10, 0, 0), hip_r=(-34, 6, 0), knee_r=(66, 0, 0), ankle_r=(12, 0, 0), shoulder_l=(-46, -34, 0), elbow_l=(-8, 0, 0), wrist_l=(30, 0, 0), shoulder_r=(8, 10, 0), elbow_r=(-34, 0, 0), wrist_r=(0, 10, 0))),
    'supine': dict(root=(0, 0, .11), R0=(-86, 0, 0), rot=dict(lumbar=(6, 0, 4), chest=(10, 0, 4), neck=(8, 8, 0), skull=(14, 26, 0), hip_l=(-6, -14, 0), knee_l=(14, 0, 0), hip_r=(-46, 20, 0), knee_r=(78, 0, 0), ankle_r=(10, 0, 0), shoulder_l=(6, -64, 0), elbow_l=(-16, 0, 0), wrist_l=(0, 0, 0), shoulder_r=(-26, 22, 0), elbow_r=(-96, 0, 0), wrist_r=(-10, 0, 0))),
    'dying': dict(root=(0, 0, .11), R0=(-24, 6, 0), rot=dict(lumbar=(8, 6, 4), chest=(12, 10, 6), neck=(-2, 14, 0), skull=(-12, 20, 10), hip_l=(-60, -22, 0), knee_l=(12, 0, 0), ankle_l=(-20, 0, -20), hip_r=(-58, 12, 0), knee_r=(30, 0, 0), ankle_r=(-24, 0, 14), shoulder_l=(10, -30, 0), elbow_l=(-30, 0, 0), wrist_l=(0, 20, 0), shoulder_r=(-30, 30, 0), elbow_r=(-60, 0, 0), wrist_r=(16, 0, 0))),
}

class Skull:
    """the CC0 classroom skull without its stand, jaw apart from the cranium"""
    def __init__(s, tris=700, low=230):
        s.hi = memo(f'skull_{tris}', lambda: s.cut(tris)); s.lo = memo(f'skull_{low}', lambda: s.cut(low))
    def cut(s, tris):
        o = load_glb(os.path.join(SRC, 'skull/m.glb'), target=tris * 1.12)[0]; P, F = o['P'], o['F']; _, inv = np.unique(np.round(P / 1e-4).astype(np.int64), axis=0, return_inverse=True); inv = inv.ravel(); n = inv.max() + 1; par = np.arange(n)
        def root(i):
            while par[i] != i: par[i] = par[par[i]]; i = par[i]
            return i
        for a, b, c in inv[F]: ra = root(a); par[root(b)] = ra; par[root(c)] = root(ra)
        lab = V([root(i) for i in range(n)])[inv]; out = []; UV = tile_uv(o['UV'], 'bone', 'skull')
        for l in np.unique(lab):
            f = F[lab[F[:, 0]] == l]; u, iv = np.unique(f, return_inverse=True); p = P[u]
            if p[:, 2].max() < -.74: continue      # stand
            out.append(dict(P=(p - (0, -.05, 0)) * .118, UV=UV[u], F=iv.reshape(-1, 3), N=o['N'][u], top=p[:, 2].max()))
        out.sort(key=lambda q: -q['top']); m = lambda L_: dict(P=np.concatenate([q['P'] for q in L_]), UV=np.concatenate([q['UV'] for q in L_]), N=np.concatenate([q['N'] for q in L_]), F=np.concatenate([q['F'] + k for q, k in zip(L_, np.cumsum([0] + [len(q['P']) for q in L_]))])) if L_ else None
        cr = [q for q in out if q['top'] > .2]; jw = [q for q in out if q['top'] <= .2]; print('  skull', [(len(q['F']), round(q['top'], 2)) for q in out]); return m(cr), m(jw)
    def put(s, mb, pos, yaw=0, pitch=0, roll=0, jaw=True, low=False, scale=1.0, rng=None, tint=(1, 1, 1), front_only=False, crack=None, dens=70, jaw_open=0.0):
        """pos = lowest point of the cranium's base. yaw 0 looks along -Y"""
        rng = rng or np.random.default_rng(0); cr, jw = s.lo if low else s.hi; R = rz(yaw) @ rx(pitch) @ ry(roll); piv = V([0, .0, -.045]); f = R @ V([0, -1.0, 0])
        for k, q in enumerate((cr, jw)):
            if q is None or (k and not jaw): continue
            q = dict(q)
            if front_only: fn = np.cross(q['P'][q['F'][:, 1]] - q['P'][q['F'][:, 0]], q['P'][q['F'][:, 2]] - q['P'][q['F'][:, 0]]); q['F'] = q['F'][fn[:, 1] < .35 * np.linalg.norm(fn, axis=1)]
            if crack is not None and k == 0:
                d = np.linalg.norm(q['P'] - V(crack[0]), axis=1) + .012 * fbm(q['P'] * 45, crack[2] if len(crack) > 2 else 1, 2); keep = (d[q['F']] > crack[1]).any(1); inner = dict(P=q['P'] * .955, UV=q['UV'], N=-q['N'], F=q['F'][keep][:, ::-1]); q['F'] = q['F'][keep]; inner['F'] = inner['F'][(np.linalg.norm(q['P'] - V(crack[0]), axis=1)[inner['F']] < crack[1] * 2.6).any(1) | (q['P'][inner['F']][..., 2].mean(1) < 0)]; put(mb, inner, R, V(pos, float), piv, scale, rng, V(tint) * .32, dens=30)
            Rk = R if k == 0 or not jaw_open else R @ rx(-jaw_open); put(mb, q, Rk, V(pos, float), piv, scale, rng, tint, dens=dens)
