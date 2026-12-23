"""Rig data, vector maths, GLB reading and writing. Pure numpy, no Blender.

Space inside the toolkit = three.js / glTF: X = character's LEFT, Y = up, Z = forward, metres.
Bone orientations are kept as "deltas": D = world rotation relative to the rest pose, so D = identity everywhere is the
A-pose, and  child_position = parent_position + D_parent @ (rest_child - rest_parent).
"""
import json, os, struct
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(os.path.dirname(HERE))
FPS = 60
HELPERS = [f'{b}_{s}' for b in ('pauldron', 'couter', 'poleyn', 'tasset_f', 'tasset_b') for s in 'lr']       # driven by the runtime
SOCKETS = ['weapon_l', 'weapon_r', 'shield_l']
FINGERS = ['thumb', 'index', 'middle', 'ring', 'pinky']
HELPER_RULE = {'pauldron': ('upperarm', .55), 'couter': ('lowerarm', .5), 'poleyn': ('calf', .5), 'tasset_f': ('thigh', .6), 'tasset_b': ('thigh', .35)}

# ------------------------------------------------------------------------------------------------------------- maths
def norm(v): return np.sqrt((np.asarray(v) ** 2).sum(-1))
def unit(v, eps=1e-9):
    v = np.asarray(v, float); return v / np.maximum(norm(v), eps)[..., None]
def dot(a, b): return (np.asarray(a) * np.asarray(b)).sum(-1)
cross = np.cross
def T(R): return np.swapaxes(R, -1, -2)
def ap(R, v): return np.einsum('...ij,...j->...i', R, v)            # apply rotation(s) to vector(s)
def _r(a, i, j):
    a = np.asarray(a, float); R = np.zeros(a.shape + (3, 3)); k = 3 - i - j; R[..., k, k] = 1; c, s = np.cos(a), np.sin(a)
    R[..., i, i] = c; R[..., j, j] = c; R[..., i, j] = -s; R[..., j, i] = s; return R
def rx(a): return _r(a, 1, 2)
def ry(a): return _r(a, 2, 0)
def rz(a): return _r(a, 0, 1)

def quat(R):
    """(...,3,3) -> (...,4) xyzw, w >= 0"""
    R = np.asarray(R, float); m = R.reshape(-1, 3, 3); q = np.empty((len(m), 4))
    t = m[:, 0, 0] + m[:, 1, 1] + m[:, 2, 2]
    c = np.stack([m[:, 0, 0], m[:, 1, 1], m[:, 2, 2], t], 1).argmax(1)
    for k in range(4):
        i = np.nonzero(c == k)[0]
        if not len(i): continue
        M = m[i]
        if k == 3:
            q[i] = np.stack([M[:, 2, 1] - M[:, 1, 2], M[:, 0, 2] - M[:, 2, 0], M[:, 1, 0] - M[:, 0, 1], 1 + t[i]], 1)
        else:
            a, b, d = k, (k + 1) % 3, (k + 2) % 3; v = np.empty((len(i), 4))
            v[:, a] = 1 + M[:, a, a] - M[:, b, b] - M[:, d, d]; v[:, b] = M[:, a, b] + M[:, b, a]; v[:, d] = M[:, a, d] + M[:, d, a]; v[:, 3] = M[:, d, b] - M[:, b, d]; q[i] = v
    q /= np.linalg.norm(q, axis=1, keepdims=True); q[q[:, 3] < 0] *= -1
    return q.reshape(R.shape[:-2] + (4,))
def mat(q):
    q = np.asarray(q, float); q = q / np.linalg.norm(q, axis=-1, keepdims=True); x, y, z, w = np.moveaxis(q, -1, 0)
    return np.stack([np.stack([1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)], -1),
                     np.stack([2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)], -1),
                     np.stack([2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)], -1)], -2)
def rotvec(R):
    q = quat(R); v = q[..., :3]; s = norm(v); a = 2 * np.arctan2(s, q[..., 3]); return v * np.where(s > 1e-9, a / np.maximum(s, 1e-12), 2.0)[..., None]
def rotexp(v):
    v = np.asarray(v, float); a = norm(v); s = np.where(a > 1e-9, np.sin(a / 2) / np.maximum(a, 1e-12), .5)
    return mat(np.concatenate([v * s[..., None], np.cos(a / 2)[..., None]], -1))
def axis_rot(axis, ang): return rotexp(unit(axis) * np.asarray(ang, float)[..., None])
def rot_lerp(A, B, w):
    """from A (w=0) to B (w=1) along the shortest rotation, w may also be outside 0..1"""
    w = np.asarray(w, float); return A @ rotexp(rotvec(T(A) @ B) * w[..., None])
def rot_angle(A, B): return norm(rotvec(T(A) @ B))
def rot_between(a, b):
    """shortest rotation taking direction a to direction b"""
    a, b = np.broadcast_arrays(unit(a), unit(b)); c = cross(a, b); s = norm(c); d = dot(a, b)
    alt = cross(a, np.where((np.abs(a[..., :1]) < .7), np.array([1., 0, 0]), np.array([0, 1., 0])))     # any perpendicular, for the 180 degree case
    ax = np.where((s > 1e-7)[..., None], c, alt); return rotexp(unit(ax) * np.arctan2(s, d)[..., None])
def frame_yx(y, x):
    """rotation whose +Y is exactly y and whose +X is as close as possible to x. Columns are the axes."""
    y = unit(y); x = np.asarray(x, float); x = unit(x - y * dot(x, y)[..., None]); return np.stack(np.broadcast_arrays(x, y, cross(x, y)), -1)
def continuous(q):
    """flip quaternion signs along axis 0 so neighbours are on the same side"""
    q = np.array(q); s = np.sign(dot(q[1:], q[:-1])); s[s == 0] = 1; s = np.cumprod(s, 0); q[1:] *= s[..., None]; return q
def smoothstep(x, a=0., b=1.): u = np.clip((np.asarray(x, float) - a) / (b - a), 0, 1); return u * u * (3 - 2 * u)

# --------------------------------------------------------------------------------------------------------------- GLB
_CT = {5120: np.int8, 5121: np.uint8, 5122: np.int16, 5123: np.uint16, 5125: np.uint32, 5126: np.float32}; _NC = {'SCALAR': 1, 'VEC2': 2, 'VEC3': 3, 'VEC4': 4, 'MAT4': 16}
class GLB:
    """minimal reader for uncompressed glTF binaries"""
    def __init__(self, path):
        b = open(path, 'rb').read(); n = struct.unpack('<I', b[12:16])[0]; self.j = json.loads(b[20:20 + n]); self.bin = b[28 + n:]; self.path = path
        if any('meshopt' in e.lower() for e in self.j.get('extensionsRequired', [])): raise ValueError(f'{path} is meshopt-compressed: run node tools/glb-unpack.mjs first')
        self.nodes = self.j['nodes']; self.name = [n.get('name', f'#{i}') for i, n in enumerate(self.nodes)]; self.parent = [-1] * len(self.nodes)
        for i, nd in enumerate(self.nodes):
            for c in nd.get('children', []): self.parent[c] = i
    def acc(self, i):
        a = self.j['accessors'][i]; v = self.j['bufferViews'][a['bufferView']]; t = _CT[a['componentType']]; k = _NC[a['type']]; o = v.get('byteOffset', 0) + a.get('byteOffset', 0); st = v.get('byteStride', 0); sz = np.dtype(t).itemsize * k
        if st and st != sz: x = np.stack([np.frombuffer(self.bin, t, k, o + st * r) for r in range(a['count'])])
        else: x = np.frombuffer(self.bin, t, a['count'] * k, o).reshape(-1, k)
        if a.get('normalized'): x = np.maximum(x / {np.int8: 127., np.uint8: 255., np.int16: 32767., np.uint16: 65535.}[t], -1)
        return x[:, 0] if k == 1 else x
    def order(self):
        o = []; vis = lambda i: (o.append(i), [vis(c) for c in self.nodes[i].get('children', [])])
        for i, p in enumerate(self.parent):
            if p < 0: vis(i)
        return o
    def trs(self, i):
        nd = self.nodes[i]; return np.array(nd.get('translation', [0, 0, 0]), float), np.array(nd.get('rotation', [0, 0, 0, 1]), float)
    def world(self, trs=None):
        """-> R (N,3,3), P (N,3) of every node at rest, or for the (t, q) pairs given in trs {node: (t, q)} with a leading time axis"""
        R, P = [None] * len(self.nodes), [None] * len(self.nodes)
        for i in self.order():
            t, q = (trs or {}).get(i) or self.trs(i); r = mat(q); p = self.parent[i]
            R[i], P[i] = (r, t) if p < 0 else (R[p] @ r, P[p] + ap(R[p], t))
        return R, P

def write_glb(path, gltf, blobs):
    """gltf: dict whose bufferViews are filled here from blobs (list of numpy arrays, one per view)"""
    out = b''; views = []
    for x in blobs:
        raw = np.ascontiguousarray(x).tobytes(); views.append({'buffer': 0, 'byteOffset': len(out), 'byteLength': len(raw)}); out += raw + b'\0' * (-len(raw) % 4)
    g = dict(gltf); g['bufferViews'] = [{**v, **(g.get('viewExtra', {}).get(i, {}))} for i, v in enumerate(views)]; g.pop('viewExtra', None); g['buffers'] = [{'byteLength': len(out)}]
    j = json.dumps(g, separators=(',', ':')).encode(); j += b' ' * (-len(j) % 4)
    tmp = path + f'.tmp{os.getpid()}'
    with open(tmp, 'wb') as f: f.write(struct.pack('<4sII', b'glTF', 2, 28 + len(j) + len(out)) + struct.pack('<I4s', len(j), b'JSON') + j + struct.pack('<I4s', len(out), b'BIN\0') + out)
    os.replace(tmp, path)

# --------------------------------------------------------------------------------------------------------------- rig
class Rig:
    """names, parent (index), rest rotation Rr and position Pr of every bone in character space, local rest TRS, and the bare body mesh for previews"""
    _cache = {}
    def __new__(cls, who):
        if who not in cls._cache: o = super().__new__(cls); o._load(who); cls._cache[who] = o
        return cls._cache[who]
    def _load(self, who):
        self.who = who; self.path = os.path.join(ROOT, 'art/anim/rig', who + '.npz'); z = np.load(self.path)
        self.names = [str(x) for x in z['names']]; self.ix = {n: i for i, n in enumerate(self.names)}; self.parent = z['parent']
        self.Lt, self.Lq = z['local_t'], z['local_q']; self.Rr, self.Pr = z['R'], z['P']
        self.off = np.where(self.parent[:, None] >= 0, self.Pr - self.Pr[self.parent], self.Pr)
        self.V, self.F, self.J, self.W = z['V'], z['F'], z['J'], z['W']
        self.keyed = [n for n in self.names if n not in HELPERS and n not in ('weapon_l', 'shield_l')]     # weapon_r is keyed: the haft tilts inside the fist
        self.scale = 2.0 if who.startswith('oswald') else 1.0                                      # runtime scale, for world-space numbers only
    def p(self, b): return self.Pr[self.ix[b]]
    def seg(self, a, b): return float(np.linalg.norm(self.p(b) - self.p(a)))
    def fk(self, D, pelvis, root=None):
        """D: {bone: (n,3,3)} world deltas (missing bones follow their parent), pelvis (n,3), root (n,3) -> full D and P arrays (n,m,3,3), (n,m,3)"""
        n = len(pelvis); m = len(self.names); De = np.empty((n, m, 3, 3)); P = np.empty((n, m, 3))
        for i, b in enumerate(self.names):
            q = self.parent[i]; De[:, i] = D[b] if b in D else (De[:, q] if q >= 0 else np.eye(3))
            if q < 0: P[:, i] = 0 if root is None else root
            elif b == 'pelvis': P[:, i] = pelvis
            else: P[:, i] = P[:, q] + ap(De[:, q], self.off[i])
        return De, P
    def local(self, D, P):
        """world deltas -> local translation (n,m,3) and rotation quaternions (n,m,4), sign-continuous in time"""
        R = D @ self.Rr; par = np.maximum(self.parent, 0); L = np.where((self.parent >= 0)[None, :, None, None], T(R[:, par]) @ R, R); q = continuous(quat(L))
        t = np.where((self.parent >= 0)[None, :, None], ap(T(R[:, par]), P - P[:, par]), P); return t, q

def header(who, path=None):
    """the description inside the published character file, without its 13 to 26 MB of data. None if there is no character yet"""
    f = path or os.path.join(ROOT, 'public/assets/characters', who + '.glb')
    if not os.path.exists(f): return None
    with open(f, 'rb') as h: h.seek(12); n = struct.unpack('<I', h.read(4))[0]; h.seek(20); return json.loads(h.read(n))
def matrix(x):
    """a node's own transform as a 4x4 matrix"""
    if 'matrix' in x: return np.array(x['matrix'], float).reshape(4, 4).T
    L = np.eye(4); L[:3, :3] = mat(x.get('rotation', (0, 0, 0, 1))) * np.array(x.get('scale', (1, 1, 1)), float); L[:3, 3] = x.get('translation', (0, 0, 0)); return L
def skeleton_gap(who, path=None):
    """compares the bones of the published character with the rig the clips are solved for -> '' or what is wrong"""
    j = header(who, path)
    if not j: return ''
    N = j['nodes']; bones = {i for s in j.get('skins', []) for i in s['joints']}; at = {}; todo = [(i, np.eye(4)) for i in j['scenes'][j.get('scene', 0)]['nodes']]
    while todo:
        i, M = todo.pop(); M = M @ matrix(N[i]); todo += [(k, M) for k in N[i].get('children', [])]
        if i in bones: at[N[i].get('name')] = M
    r = Rig(who); gone = [b for b in r.names if b != 'root' and b not in at]; both = [b for b in r.names if b in at]
    if gone: return f'bones are missing: {" ".join(gone[:6])}'
    far = {b: float(norm(at[b][:3, 3] - r.p(b))) for b in both}; tw = {b: float(np.degrees(np.arccos(np.clip((np.trace(r.Rr[r.ix[b]].T @ (at[b][:3, :3] / norm(at[b][:3, :3].T))) - 1) / 2, -1, 1)))) for b in both}
    a, b = max(far, key=far.get), max(tw, key=tw.get); return ', '.join([f'{a} lies {far[a] * 100:.1f} cm away'] * (far[a] > .002) + [f'{b} is turned by {tw[b]:.1f} degrees'] * (tw[b] > .5))

def add_helpers(rig, D):
    """what the runtime does to the armour helper bones: slerp(rest, driver relative to its rest, k). D (n,m,3,3) in place"""
    for h, (drv, k) in HELPER_RULE.items():
        for s in 'lr':
            hi, di = rig.ix[f'{h}_{s}'], rig.ix[f'{drv}_{s}']; ph, pd = rig.parent[hi], rig.parent[di]
            # driver's local rotation relative to its local rest, applied in the same local frame on the helper
            Rd = D[:, di] @ rig.Rr[di]; Rp = D[:, pd] @ rig.Rr[pd]; rest = rig.Rr[pd].T @ rig.Rr[di]; dl = rest.T @ T(Rp) @ Rd
            hrest = rig.Rr[ph].T @ rig.Rr[hi]; Rh = D[:, ph] @ rig.Rr[ph] @ hrest @ rotexp(rotvec(dl) * k); D[:, hi] = Rh @ rig.Rr[hi].T
    return D

def armour(who, _c={}):
    """-> {bone: (points (k,3) in the rest pose, joint, parent bone)}: the outside of the real armour without spikes and cloth, from public/assets/characters/<who>.glb. Read again when that file is newer. {} if there is no character yet"""
    if who in _c: return _c[who]
    import subprocess
    src, out = os.path.join(ROOT, 'public/assets/characters', who + '.glb'), armour_file(who)
    if os.path.exists(src) and (not os.path.exists(out) or os.path.getmtime(out) < os.path.getmtime(src)):
        os.makedirs(os.path.dirname(out), exist_ok=True); t = f'{out}.{os.getpid()}'; p = subprocess.run(['node', os.path.join(HERE, 'armour.mjs'), src, t], cwd=ROOT, text=True, capture_output=True)
        if p.returncode: print(f'(armour of {who} not read, the older points are used: {p.stderr.strip()[-160:]})')
        elif os.path.exists(out) and open(out).read() == open(t).read(): os.remove(t); os.utime(out)                      # same armour in a newer file: nothing to solve again
        else: os.replace(t, out)
    A = json.load(open(out)) if os.path.exists(out) else dict(points={}, joints={}); _c[who] = {b: (np.array(v), np.array(A['joints'][b]['p']), A['joints'][b]['parent']) for b, v in A['points'].items()}; return _c[who]
def armour_file(who): return os.path.join(ROOT, 'art/anim/cache/armour', who + '.json')
def plates(rig, D, P, only=None):
    """outer points of the armour in every frame -> bone names, positions (n,k,3), index into the names for each point. only = function of the bone name"""
    D = add_helpers(rig, D.copy()); names, X, own = [], [], []
    for b, (pts, at, parent) in armour(rig.who).items():
        if (b not in rig.ix) or (only and not only(b)): continue
        i, q = rig.ix[b], rig.ix[parent]; X.append(np.einsum('nij,kj->nki', D[:, i], pts - at) + (P[:, q] + ap(D[:, q], at - rig.Pr[q]))[:, None]); own += [len(names)] * len(pts); names.append(b)
    return names, np.concatenate(X, 1) if X else np.zeros((len(P), 0, 3)), np.array(own, int)

def dump(glb_path, out):
    """glTF of a base body (Rig + Body, no clips) -> compact npz used by everything in tools/anim"""
    g = GLB(glb_path); sk = g.j['skins'][0]; R, P = g.world(); names = [g.name[i] for i in g.order() if i in sk['joints']]; at = {g.name[i]: i for i in range(len(g.nodes))}
    par = np.array([names.index(g.name[g.parent[at[n]]]) if g.parent[at[n]] in sk['joints'] else -1 for n in names])
    mi = next(i for i, nd in enumerate(g.nodes) if 'mesh' in nd and 'skin' in nd); V, F, J, W, o = [], [], [], [], 0
    for pr in g.j['meshes'][g.nodes[mi]['mesh']]['primitives']:
        a = pr['attributes']; v = g.acc(a['POSITION']); V.append(v); F.append(g.acc(pr['indices']).reshape(-1, 3).astype(np.int32) + o); J.append(g.acc(a['JOINTS_0'])); W.append(g.acc(a['WEIGHTS_0'])); o += len(v)
    V, F, J, W = map(np.concatenate, (V, F, J, W)); remap = np.array([names.index(g.name[i]) for i in sk['joints']])
    k = np.unique(np.round(V, 5), axis=0, return_index=True, return_inverse=True); V, J, W = V[k[1]], J[k[1]], W[k[1]]; F = k[2].reshape(-1)[F]             # weld the uv seams
    np.savez_compressed(out, names=np.array(names), parent=par, local_t=np.array([g.trs(at[n])[0] for n in names]), local_q=np.array([g.trs(at[n])[1] for n in names]),
        R=np.array([R[at[n]] for n in names]), P=np.array([P[at[n]] for n in names]), V=V.astype(np.float32), F=F.astype(np.int32), J=remap[J].astype(np.uint8), W=(W / W.sum(1, keepdims=True)).astype(np.float32))
    return names
