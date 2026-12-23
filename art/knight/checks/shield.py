"""which parts of the knight come through the FRONT of the shield, in every frame of every clip: blender -b -P art/knight/checks/shield.py -- FILE.glb [step=1] [clip=a,b] [parts=regex]
The left elbow wing did in every guard, 10 to 16 mm. Prints part | clip, seconds, how far, at which second, how many points"""
import bpy, sys, os, json, struct, re, numpy as np
sys.dont_write_bytecode = True; K_ = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path[:0] = [K_, os.path.join(os.path.dirname(K_), 'smith')]
from mathutils.bvhtree import BVHTree
from forge import *
from posing import Clips
import posing
a = sys.argv[sys.argv.index('--') + 1:]; opt = dict(x.split('=', 1) for x in a[1:]); K = Clips(os.environ['KNIGHT_WORK'] + '/poses.json'); step = int(opt.get('step', 1))
b = open(a[0], 'rb').read(); n = struct.unpack('<I', b[12:16])[0]; J = json.loads(b[20:20 + n]); D = b[20 + n + 8:]
def acc(i):
    x = J['accessors'][i]; v = J['bufferViews'][x['bufferView']]; T = {5126: np.float32, 5123: np.uint16, 5125: np.uint32}[x['componentType']]; k = {'SCALAR': 1, 'VEC3': 3}[x['type']]; s = v.get('byteStride') or k * np.dtype(T).itemsize; o = v.get('byteOffset', 0) + x.get('byteOffset', 0); q = np.lib.stride_tricks.as_strided(np.frombuffer(D, np.uint8)[o:], (x['count'], k * np.dtype(T).itemsize), (s, 1)); return np.ascontiguousarray(q).view(T).reshape(x['count'], k)
nd = J['nodes']; par = {c: i for i, x in enumerate(nd) for c in x.get('children', [])}
def local(x):
    t, q, s = np.array(x.get('translation', [0, 0, 0.])), np.array(x.get('rotation', [0, 0, 0, 1.])), np.array(x.get('scale', [1, 1, 1.])); X, Y, Z, W = q; m = np.eye(4); m[:3, :3] = np.array([[1 - 2 * (Y * Y + Z * Z), 2 * (X * Y - Z * W), 2 * (X * Z + Y * W)], [2 * (X * Y + Z * W), 1 - 2 * (X * X + Z * Z), 2 * (Y * Z - X * W)], [2 * (X * Z - Y * W), 2 * (Y * Z + X * W), 1 - 2 * (X * X + Y * Y)]]) * s; m[:3, 3] = t; return m
def world(i): m = local(nd[i]); return m if i not in par else world(par[i]) @ m
sh = next(i for i, x in enumerate(nd) if x.get('name') == 'Shield'); V, F, o = [], [], 0
def meshes(i):
    r = [i] if 'mesh' in nd[i] else []
    for c in nd[i].get('children', []): r += meshes(c)
    return r
for i in meshes(sh):
    for p in J['meshes'][nd[i]['mesh']]['primitives']: v = acc(p['attributes']['POSITION']); m = world(i); V.append(np.c_[v, np.ones(len(v))] @ m.T[:, :3]); f = acc(p['indices']).reshape(-1, 3).astype(int); F.append(f + o); o += len(v)
V = np.concatenate(V); F = np.concatenate(F); hand = nd[par[par[sh]]]['name'] if nd[par[sh]]['name'].startswith('shield') else nd[par[sh]]['name']; print('shield', len(F), 'tris, parent', nd[par[sh]]['name'], '->', hand)
S = world(par[sh]); T = BVHTree.FromPolygons(V.tolist(), F.tolist()); c = V.mean(0)
# front direction: the grips and the bent edges reach further back than the boss reaches forward, so the front is the shorter side
q = (V - S[:3, 3]) @ S[:3, :3]; print('extent in the socket frame', np.ptp(q, 0).round(3), q.min(0).round(3), q.max(0).round(3)); ax = int(np.ptp(q, 0).argmin()); s = 1 if abs(q[:, ax].max()) < abs(q[:, ax].min()) else -1; front = S[:3, ax] * s; print('front axis', 'xyz'[ax], s, front.round(2))
B = Body('knight')
for m in ('arms', 'hands', 'torso', 'helm', 'cloth', 'gear', 'legs', 'under'): section(m, B)
rx = re.compile(opt.get('parts', r'.*[.]L$')); G = lambda a: np.stack([a[..., 0], a[..., 2], -a[..., 1]], -1).reshape(-1, 3); R = {}
# height map of the front surface in the frame of the socket: u, v along the shield, w towards the front
E = S[:3, :3]; o_ = [k for k in range(3) if k != ax]; Q = (V - S[:3, 3]) @ E; u0, v0 = Q[:, o_[0]].min(), Q[:, o_[1]].min(); d_ = .004; nu, nv = int(np.ptp(Q[:, o_[0]]) / d_) + 2, int(np.ptp(Q[:, o_[1]]) / d_) + 2; HM = np.full((nu, nv), np.nan)
for i in range(nu):
    for j in range(nv):
        l = np.zeros(3); l[o_[0]] = u0 + i * d_; l[o_[1]] = v0 + j * d_; l[ax] = s * .6; h = T.ray_cast((S[:3, 3] + E @ l).tolist(), (-front).tolist(), 1.2)
        if h[0] is not None: HM[i, j] = ((np.array(h[0]) - S[:3, 3]) @ E)[ax] * s
L = []
for p in [p for p in PARTS if rx.search(p.name)]:
    r0, r1, c0, c1 = p.main; r, k = np.unique(np.linspace(r0, r1 - 1, min(40, r1 - r0)).round().astype(int)), np.unique(np.linspace(c0, c1 - 1, min(40, c1 - c0)).round().astype(int)); g = np.ix_(r, k); X = G(np.asarray(p.P, float)[g]); W = {p.bone: np.ones(len(X))} if isinstance(p.bone, str) else {b_: np.asarray(v, float)[g].ravel() for b_, v in p.bone.items()}; L.append((p.name, np.c_[X, np.ones(len(X))], W))
Cl = dict(K.clips); Cl['rest'] = [K.rest.tolist()]
if 'clip' in opt: Cl = {k: v for k, v in Cl.items() if k in opt['clip'].split(',')}
for clip, fr in Cl.items():
    M = K.pose(fr[::step]); H = np.linalg.inv(M[:, K.ix[hand]])
    for name, X, W in L:
        Y = sum(w[None, :, None] * np.einsum('fij,pj->fpi', (H @ M[:, K.ix[b_]])[:, :3], X) for b_, w in W.items()); q = (Y - S[:3, 3]) @ E; i = np.round((q[..., o_[0]] - u0) / d_).astype(int); j = np.round((q[..., o_[1]] - v0) / d_).astype(int); ok = (i >= 0) & (j >= 0) & (i < nu) & (j < nv); h = np.where(ok, q[..., ax] * s - HM[i.clip(0, nu - 1), j.clip(0, nv - 1)], np.nan); h = np.where(np.isfinite(h) & (h < .25), h, -9); m = h.max(1)
        for f in np.where(m > .001)[0]: k = int(h[f].argmax()); R.setdefault(name, {}).setdefault(clip, []).append((float(m[f]) * 1000, f * step / 30, int((h[f] > .001).sum()), (X[k, :3]).round(3).tolist()))
print(len(L), 'parts tested, points in front of the shield face:')
for name, d in sorted(R.items(), key=lambda t: -max(max(q)[0] for q in t[1].values())):
    print(f'{name:18s}', ' | '.join('%s %.2f-%.2f s %.0f mm (%.2f s, %d pts)' % (k, min(x[1] for x in v), max(x[1] for x in v), max(v)[0], max(v)[1], max(v)[2]) for k, v in sorted(d.items(), key=lambda t: -max(t[1])[0])[:6]), '  tip', max(max(v) for v in d.values())[3])
