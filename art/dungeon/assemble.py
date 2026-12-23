"""parts -> atlas + weathering -> cache/scene.npz (for Blender) and cache/dungeon_raw.glb (for pack.mjs), arena.json
   blender -b --factory-startup --disable-autoexec -P art/dungeon/assemble.py -- [--size 4096] [--only a,b]"""
import sys, os, json, time, glob
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE); sys.dont_write_bytecode = True
from dg import atlas, layout as L, glb
from dg.blend import load_part
from dg.weather import weather
argv = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []; opt = lambda k, d: argv[argv.index(k) + 1] if k in argv else d
SIZE = int(opt('--size', 4096)); PARTS = opt('--only', 'floor,piers,vault,bays,ends,props').split(',')      # prefixes of files in cache/parts
ENV = os.path.join(HERE, '../../public/assets/env')
def sane(P, F, BK, N):
    """no triangles without area, no normals without length: both turn into NaN pixels in the engine"""
    P = P.astype(np.float64); fn = np.cross(P[F[:, 1]] - P[F[:, 0]], P[F[:, 2]] - P[F[:, 0]]); ok = np.linalg.norm(fn, axis=1) > 1e-9; F, BK, fn = F[ok], BK[ok], fn[ok]
    N = N.astype(np.float64); l = np.linalg.norm(N, axis=1); bad = ~(l > .5)
    if bad.any():
        A = np.zeros_like(P)
        for k in range(3): np.add.at(A, F[:, k], fn / np.linalg.norm(fn, axis=1, keepdims=True))
        la = np.linalg.norm(A, axis=1, keepdims=True); one = np.zeros_like(P)
        for k in range(3): one[F[:, k]] = fn / np.linalg.norm(fn, axis=1, keepdims=True)
        N[bad] = np.where(la > .2, A / np.maximum(la, 1e-9), np.where(np.linalg.norm(one, axis=1, keepdims=True) > .5, one, (0, 0, 1.0)))[bad]; l = np.linalg.norm(N, axis=1)
    return F, BK, N / l[:, None]
def main():
    t0 = time.time(); groups = {}; charts = []; tri = {}
    for f in sorted(x for p in PARTS for x in glob.glob(os.path.join(HERE, 'cache/parts', p + '*.npz'))):
        p = os.path.basename(f)[:-4]
        gs, ch = load_part(f); off = len(charts); charts += [tuple(c) for c in ch]
        for g in gs: g['CH'] = np.where(g['CH'] >= 0, g['CH'] + off, -1); groups.setdefault((g['mat'], g['region']), []).append(g); tri[p] = tri.get(p, 0) + len(g['F'])
    print('  tris', tri, sum(tri.values())); lay = atlas.layout(charts, SIZE); w = glb.Writer(); mats = json.load(open(os.path.join(HERE, 'materials.json')))['materials']; out = {}; meta = []; gate_node = None
    for k, ((mat, region), gs) in enumerate(sorted(groups.items())):
        off = np.cumsum([0] + [len(g['P']) for g in gs]); c = {a: np.concatenate([g[a] for g in gs]) for a in ('P', 'N', 'UV', 'LM', 'CH', 'TINT', 'CAV', 'EDGE')}; F = np.concatenate([g['F'] + o for g, o in zip(gs, off)]); BK = np.concatenate([g['BK'] for g in gs])
        F, BK, c['N'] = sane(c['P'], F, BK, c['N'])
        U1 = atlas.uv1(c['LM'], np.maximum(c['CH'], 0), charts, lay, SIZE); BK = BK & (c['CH'][F[:, 0]] >= 0); COL, MSK = weather(mat, c['P'], c['N'], c['TINT'], c['CAV'], c['EDGE'])
        for a, x in dict(P=c['P'], N=c['N'], UV=c['UV'], UV1=U1, COL=COL, MSK=MSK, F=F, BK=BK).items(): out[f'{k}_{a}'] = x.astype(np.int32 if a == 'F' else bool if a == 'BK' else np.float32)
        meta.append(f'{mat}|{region}'); gate = region == 'gate'
        if gate and gate_node is None: gate_node = w.node(dict(name='Gate', extras=dict(openHeight=3.1, note='closed at rest, slides up to open')))
        w.mesh(f"{mat.replace('env_', '')}_{region}", mat, c['P'], c['N'], c['UV'], U1, F, COL, MSK, parent=gate_node if gate else None)
    for i, (p, col, cd, rg, kind, grp) in enumerate(L.torch_list()): w.node(dict(name=f'Flame_{kind}_{i}', translation=[float(p[0]), float(p[2]), float(-p[1])], extras=dict(kind=kind, group=grp, index=i)))
    np.savez(os.path.join(HERE, 'cache/scene.npz'), meta=np.array(meta), size=SIZE, **out); w.save(os.path.join(HERE, 'cache/dungeon_raw.glb')); L.write_arena(os.path.join(HERE, 'cache/arena.json')); print(f'ASSEMBLED {len(meta)} meshes {time.time() - t0:.1f}s')
main()
