"""POSING: any frame of any clip on the parts, long before there is a GLB. Used by motion.py (tests over all frames) and build.py --look (pictures).
node art/knight/motion.mjs $KNIGHT_WORK/poses.json   writes the clips as numbers. Everything inside is glTF space (Y up); parts live in Blender space (Z up)."""
import json, os
import numpy as np
HELP = (('upperarm', 'pauldron', .55), ('lowerarm', 'couter', .5), ('calf', 'poleyn', .5), ('thigh', 'tasset_f', .6), ('thigh', 'tasset_b', .35))      # contract: helper bones take this share of the turn
FILE = os.path.join(os.environ.get('KNIGHT_WORK', '/tmp/oswald-knight'), 'poses.json')

def qmul(a, b): x1, y1, z1, w1 = np.moveaxis(a, -1, 0); x2, y2, z2, w2 = np.moveaxis(b, -1, 0); return np.stack([w1 * x2 + x1 * w2 + y1 * z2 - z1 * y2, w1 * y2 - x1 * z2 + y1 * w2 + z1 * x2, w1 * z2 + x1 * y2 - y1 * x2 + z1 * w2, w1 * w2 - x1 * x2 - y1 * y2 - z1 * z2], -1)
def inv(q): return q * np.array([-1, -1, -1, 1.])
def share(q, k):
    """the turn q, only its share k"""
    q = np.where(q[..., 3:] < 0, -q, q); h = np.arccos(np.clip(q[..., 3:], -1, 1)); s = np.maximum(np.sin(h), 1e-9); return np.concatenate([q[..., :3] / s * np.sin(h * k), np.cos(h * k)], -1)
def quat(axis, deg): a = np.asarray(axis, float); a = a / np.linalg.norm(a); h = np.radians(deg) / 2; return np.r_[a * np.sin(h), np.cos(h)]
G = np.array([[1, 0, 0, 0], [0, 0, 1, 0], [0, -1, 0, 0], [0, 0, 0, 1.]])                      # Blender -> glTF

class Clips:
    def __init__(s, file=FILE):
        J = json.load(open(file)); s.names, s.par, s.clips = J['names'], J['parent'], J['clips']; s.ix = {n: i for i, n in enumerate(s.names)}; s.rest = np.array(J['rest'], float); s.R0 = np.linalg.inv(s.mats(s.rest[None])[0])
    def mats(s, P):
        """(frames, bones, 7) local positions and rotations -> world matrices"""
        x, y, z, w = np.moveaxis(P[..., 3:], -1, 0); M = np.zeros(P.shape[:2] + (4, 4)); M[..., 3, 3] = 1; M[..., :3, 3] = P[..., :3]
        M[..., :3, :3] = np.stack([1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w), 2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w), 2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)], -1).reshape(P.shape[:2] + (3, 3))
        done = {}
        def world(i):
            if i not in done: done[i] = M[:, i] if s.par[i] < 0 else world(s.par[i]) @ M[:, i]
            return done[i]
        return np.stack([world(i) for i in range(P.shape[1])], 1)
    def pose(s, frames):
        """frames of a clip -> matrices rest -> posed (glTF space), helper bones included"""
        P = np.array(frames, float)
        for k in 'lr':
            for d, h, w in HELP:
                i, j = s.ix.get(f'{d}_{k}'), s.ix.get(f'{h}_{k}')
                if i is not None and j is not None: P[:, j, 3:] = qmul(share(qmul(P[:, i, 3:], inv(s.rest[i, 3:])), w), s.rest[j, 3:])
        return s.mats(P) @ s.R0
    def at(s, spec):
        """'idle@.5' one moment, standing on the spot. 'rest'. 'rest+calf_l:x:90+thigh_l:x:-60' turns bones by hand (axis x y z of the world, degrees). -> {bone: 4x4 in Blender space}"""
        head, *turns = spec.split('+'); clip, _, t = head.partition('@'); F = np.array(s.rest if clip == 'rest' else s.clips[clip][min(int(round(float(t or 0) * 30)), len(s.clips[clip]) - 1)], float)[None]
        r = s.ix.get('root', 0); F[:, r] = s.rest[r]
        for q in turns:
            b, ax, d = q.split(':'); i = s.ix[b]; W = s.mats(F)[0]; p = s.par[i]; Rp = W[p][:3, :3] if p >= 0 else np.eye(3); a = np.array(dict(x=(1., 0, 0), y=(0, 0, -1.), z=(0, 1., 0))[ax]); F[0, i, 3:] = qmul(quat(Rp.T @ a, float(d)), F[0, i, 3:])      # world axis of Blender, brought into the frame of the parent
        M = s.pose(F)[0]; I = np.linalg.inv(G); return {n: I @ M[i] @ G for n, i in s.ix.items()}

def move(M, W, X, N=None):
    """skinned points (and directions). W = bone name or {bone: weights}"""
    sh = X.shape; X = X.reshape(-1, 3).astype(float); w = {W: None} if isinstance(W, str) else W; o = 0; d = 0
    for b, k in w.items():
        k = 1. if k is None else np.asarray(k, float).reshape(-1, 1); m = M[b]; o = o + k * (X @ m[:3, :3].T + m[:3, 3])
        if N is not None: d = d + k * (N.reshape(-1, 3) @ m[:3, :3].T)
    return (o.reshape(sh), (d / np.maximum(np.linalg.norm(d, axis=1, keepdims=True), 1e-9)).reshape(sh)) if N is not None else o.reshape(sh)

def posed(parts, rivs, M):
    """copies of parts and rivets in that pose"""
    out = []
    for p in parts:
        q = p.__class__(); q.__dict__.update(p.__dict__); q.P, q.N = move(M, p.bone, p.P, p.N); q.PL, q.NL = move(M, p.bone, p.PL, p.NL); out.append(q)
    R = []
    for c, n, b, r, h, m in rivs: c2, n2 = move(M, b if isinstance(b, str) else {k: np.array([v]) for k, v in b.items()}, np.asarray(c)[None], np.asarray(n)[None]); R.append((c2[0], n2[0], b, r, h, m))
    return out, R

def gap(a, b, step=2):
    """signed distance of the points of part a from the surface of part b (> 0 on the outside of b), and the points. Points beyond the border of b count as nan"""
    from mathutils.bvhtree import BVHTree; from mathutils import Vector
    r0, r1, c0, c1 = b.main; r, c = np.arange(r0, r1, step), np.arange(c0, c1, step); X = b.P[np.ix_(r, c)]; N = b.N[np.ix_(r, c)].reshape(-1, 3); nr, nc = len(r), len(c); i = np.arange(nr * nc).reshape(nr, nc); F = np.stack([i[:-1, :-1], i[1:, :-1], i[1:, 1:], i[:-1, 1:]], -1).reshape(-1, 4); T = BVHTree.FromPolygons(X.reshape(-1, 3).tolist(), F.tolist())
    r0, r1, c0, c1 = a.main; Q = a.P[r0:r1:step * 2, c0:c1:step * 2].reshape(-1, 3); edge = np.zeros((nr, nc), bool); edge[0] = edge[-1] = True
    if not b.closed: edge[:, 0] = edge[:, -1] = True
    edge = edge.ravel(); out = np.full(len(Q), np.nan)
    for k, q in enumerate(Q):
        p, n, f, d = T.find_nearest(Vector(q))
        if p is None or edge[F[f]].any(): continue
        out[k] = d * np.sign((q - np.array(p)) @ N[F[f][0]] + 1e-12)
    return out, Q
