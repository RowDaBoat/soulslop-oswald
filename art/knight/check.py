"""CHECK: numbers about an exported knight.  blender -b --factory-startup --disable-autoexec -P art/knight/check.py -- FILE.glb
skin weights, bones per vertex, loose parts, and where rigid props (shield, weapon) cut through the armour in the rest pose"""
import bpy, sys, numpy as np
from mathutils.bvhtree import BVHTree
from mathutils import Vector
f = sys.argv[sys.argv.index('--') + 1]; bpy.ops.object.select_all(action='SELECT'); bpy.ops.object.delete(); bpy.ops.import_scene.gltf(filepath=f); dg = bpy.context.evaluated_depsgraph_get(); M = {o.name: o for o in bpy.data.objects if o.type == 'MESH' and o.name in ('Sword', 'Shield', 'Flask') or o.type == 'MESH' and o.name.startswith(('Knight_', 'Cloth_'))}
def world(o): me = o.data; me.calc_loop_triangles(); V = np.empty(len(me.vertices) * 3); me.vertices.foreach_get('co', V); V = V.reshape(-1, 3); m = np.array(o.matrix_world); T = np.empty(len(me.loop_triangles) * 3, int); me.loop_triangles.foreach_get('vertices', T); return V @ m[:3, :3].T + m[:3, 3], T.reshape(-1, 3)
W = {k: world(o) for k, o in M.items()}; tot = 0
for k, (V, F) in W.items():
    o = M[k]; tot += len(F); n = np.linalg.norm(np.cross(V[F[:, 1]] - V[F[:, 0]], V[F[:, 2]] - V[F[:, 0]]), axis=1) / 2; g = [[x.weight for x in v.groups if x.weight > 1e-4] for v in o.data.vertices]; s = np.array([sum(x) for x in g]); print(f"{k:14s} tris {len(F):6d}  zero-area {int((n < 1e-10).sum()):4d}  bounds z {V[:, 2].min():.3f}..{V[:, 2].max():.3f}" + (f"  weight sums {s.min():.3f}..{s.max():.3f}, most bones {max(map(len, g))}, unweighted {int((s < .01).sum())}" if s.max() > 0 else ''))
print('triangles', tot)
P = M['Knight_plate']; names = [g.name for g in P.vertex_groups]; dom = [names[max(v.groups, key=lambda g: g.weight).group] if v.groups else '-' for v in P.data.vertices]; V, F = W['Knight_plate']; T = BVHTree.FromPolygons([Vector(v) for v in V], F.tolist())
for k in ('Shield', 'Sword', 'Flask'):
    v, f_ = W[k]; hit = T.overlap(BVHTree.FromPolygons([Vector(x) for x in v], f_.tolist())); by = {}
    for a, b in hit: by.setdefault(dom[F[a][0]], []).append(V[F[a]].mean(0))
    print(k, 'cuts', len(hit), 'pairs:', {b: (len(p), np.round(np.mean(p, 0), 3).tolist()) for b, p in by.items()})
