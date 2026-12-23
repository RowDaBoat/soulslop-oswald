"""ORIENT: does the outside of every part face away from the body? A plate that is inside out looks right in Blender (two-sided) and black in the game.
blender -b --factory-startup --disable-autoexec -P art/knight/orient.py"""
import sys, os, numpy as np
sys.dont_write_bytecode = True; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from forge import *
from mathutils.bvhtree import BVHTree
from mathutils import Vector
B = Body('knight')
for m in ('helm', 'torso', 'arms', 'hands', 'legs', 'under', 'cloth', 'gear'): section(m, B)
V, F, own, n = [], [], [], 0
def tris(p):
    P = np.asarray(p.P, float)[::3, ::3]; r, c = P.shape[:2]; i = np.arange(r * c).reshape(r, c); return P.reshape(-1, 3), np.stack([i[:-1, :-1], i[1:, :-1], i[1:, 1:], i[:-1, 1:]], -1).reshape(-1, 4)
for k, p in enumerate(PARTS): v, f = tris(p); V.append(v); F.append(f + n); own += [k] * len(f); n += len(v)
T = BVHTree.FromPolygons(np.concatenate(V).tolist(), np.concatenate(F).tolist()); bad = 0
def hits(o, d, me):
    """number of surfaces of other parts along the ray within 0.6 m"""
    k, o = 0, Vector(o) + Vector(d) * .0006; left = .6
    while left > 0:
        h = T.ray_cast(o, Vector(d), left)
        if h[0] is None: break
        k += own[h[2]] != me; left -= h[3] + 1e-4; o = h[0] + Vector(d) * 1e-4
    return k
for k, p in enumerate(PARTS):
    r0, r1, c0, c1 = p.main; P, N = np.asarray(p.P, float)[r0:r1, c0:c1].reshape(-1, 3), np.asarray(p.N, float)[r0:r1, c0:c1].reshape(-1, 3); s = np.linspace(0, len(P) - 1, 29).astype(int); a = np.array([(hits(P[i], N[i], k), hits(P[i], -N[i], k)) for i in s])
    if np.mean(a[:, 0] > a[:, 1]) > .5: bad += 1; print(f'INSIDE OUT? {p.name:18s} surfaces in front {a[:, 0].mean():4.1f}, behind {a[:, 1].mean():4.1f} at {P.mean(0).round(2)}')
print('checked', len(PARTS), 'parts, suspicious:', bad)
