"""Mesh accumulator. Vertices are stored GPU style (split wherever uv, chart or normal splits).
Every vertex belongs to one lightmap chart: LM = metres inside the chart, the packer (atlas.py) turns that into TEXCOORD_1."""
import numpy as np
V = np.asarray

def unit(v, axis=-1):
    v = V(v, np.float64); return v / np.maximum(np.linalg.norm(v, axis=axis, keepdims=True), 1e-12)

class Frame:
    """local (t, z, n) -> world. t = right when looking at the surface from the room, z = up, n = towards the room."""
    def __init__(s, O, N, Z=(0, 0, 1)):
        s.O = V(O, float); s.N = unit(N); s.Z = V(Z, float); s.T = unit(np.cross(s.Z, s.N)); s.Z = np.cross(s.N, s.T)
    def __call__(s, t, z, n=0.0):
        t, z, n = np.broadcast_arrays(V(t, float), V(z, float), V(n, float))
        return s.O + t[..., None] * s.T + z[..., None] * s.Z + n[..., None] * s.N
    def d(s, t, z, n):
        t, z, n = np.broadcast_arrays(V(t, float), V(z, float), V(n, float))
        return t[..., None] * s.T + z[..., None] * s.Z + n[..., None] * s.N
    def moved(s, t=0, z=0, n=0):
        f = Frame.__new__(Frame); f.O = s(t, z, n).reshape(3); f.T, f.Z, f.N = s.T, s.Z, s.N; return f

def grid_faces(nu, nv, closed_u=False, flip=False):
    """vertex index = i*nv + j, i along u (nu), j along v (nv)"""
    i = np.arange(nu if closed_u else nu - 1); j = np.arange(nv - 1); I, J = np.meshgrid(i, j, indexing='ij'); I = I.ravel(); J = J.ravel(); I2 = (I + 1) % nu
    a, b, c, d = I * nv + J, I2 * nv + J, I2 * nv + J + 1, I * nv + J + 1
    F = np.concatenate([np.stack([a, b, c], 1), np.stack([a, c, d], 1)])
    return F[:, ::-1] if flip else F

def face_normals(P, F):
    return np.cross(P[F[:, 1]] - P[F[:, 0]], P[F[:, 2]] - P[F[:, 0]])

def vnormals(P, F, weld=True, tol=1e-4):
    """area-weighted smooth normals; coincident vertices share a normal when weld is on"""
    P = V(P, float); fn = face_normals(P, F)
    if weld:
        _, inv = np.unique(np.round(P / tol).astype(np.int64), axis=0, return_inverse=True); inv = inv.ravel(); n = inv.max() + 1
    else: inv = np.arange(len(P)); n = len(P)
    N = np.zeros((n, 3))
    for k in range(3): np.add.at(N, inv[F[:, k]], fn)
    return unit(N)[inv]

class MB:
    def __init__(s, name, seed=0): s.name = name; s.items = []; s.charts = []; s.rng = np.random.default_rng(seed); s.region = ''
    def chart(s, w, h, dens):
        s.charts.append((float(max(w, 1e-3)), float(max(h, 1e-3)), float(dens))); return len(s.charts) - 1
    def add(s, mat, P, F, UV=None, N=None, LM=None, chart=-1, tint=1.0, cav=0.0, edge=0.0, bake=True, region=None, flags=0):
        P = V(P, np.float64).reshape(-1, 3); F = V(F, np.int64).reshape(-1, 3); n = len(P)
        if n == 0 or len(F) == 0: return
        assert F.max() < n, (s.name, mat)
        full = lambda x, k, t=np.float32: np.broadcast_to(V(x, t).reshape((-1, k) if np.ndim(x) > 0 and np.size(x) not in (1, k) else ((1, k) if np.size(x) == k else (1, 1))), (n, k)).copy()
        s.items.append(dict(mat=mat, region=s.region if region is None else region, P=P, F=F, N=vnormals(P, F) if N is None else unit(N),
            UV=np.zeros((n, 2)) if UV is None else V(UV, float).reshape(n, 2), LM=np.zeros((n, 2)) if LM is None else V(LM, float).reshape(n, 2),
            CH=np.broadcast_to(V(chart, np.int64), (n,)).copy(), TINT=full(tint, 3), CAV=full(cav, 1)[:, 0], EDGE=full(edge, 1)[:, 0],
            BK=np.broadcast_to(V(bake, bool), (len(F),)).copy(), FL=flags))
    def grid(s, mat, G, UV, dens=24, closed=False, flip=False, LM=None, N=None, bake=True, chart=None, **kw):
        """G (nu,nv,3) surface. LM defaults to a rectangle measured along the surface. Closed grids must repeat the first column."""
        G = V(G, float); nu, nv = G.shape[:2]
        F = grid_faces(nu, nv, False, flip); P = G.reshape(-1, 3)
        if LM is None:
            du = np.linalg.norm(np.diff(G, axis=0), axis=2).mean(1); dv = np.linalg.norm(np.diff(G, axis=1), axis=2).mean(0)
            u = np.concatenate([[0], np.cumsum(du)]); v = np.concatenate([[0], np.cumsum(dv)])
            LM = np.stack(np.meshgrid(u, v, indexing='ij'), -1); chart = s.chart(u[-1], v[-1], dens)
        if N is None:
            N = vnormals(P, F)
        kw = {k: (v.reshape(-1, v.shape[-1]) if isinstance(v, np.ndarray) and v.ndim == 3 else v.ravel() if isinstance(v, np.ndarray) and v.ndim == 2 and v.shape == (nu, nv) else v) for k, v in kw.items()}
        s.add(mat, P, F, V(UV, float).reshape(-1, 2), N, LM.reshape(-1, 2), chart, bake=bake, **kw)
    def tris(s): return sum(len(i['F']) for i in s.items)
    def save(s, path):
        """merge by (material, region) and store"""
        out = {}; keys = {}
        for it in s.items: keys.setdefault((it['mat'], it['region'], it['FL']), []).append(it)
        meta = []
        for k, (key, its) in enumerate(keys.items()):
            off = np.cumsum([0] + [len(i['P']) for i in its])
            for a in ('P', 'N', 'UV', 'LM', 'CH', 'TINT', 'CAV', 'EDGE'):
                x = np.concatenate([i[a] for i in its]); out[f'{k}_{a}'] = x.astype(np.int32 if a == 'CH' else np.float32)
            out[f'{k}_F'] = np.concatenate([i['F'] + o for i, o in zip(its, off)]).astype(np.int32); out[f'{k}_BK'] = np.concatenate([i['BK'] for i in its])
            meta.append('|'.join(map(str, key)))
        np.savez(path, meta=np.array(meta), charts=np.array(s.charts, float).reshape(-1, 3), **out)
        print(f'  part {s.name}: {s.tris()} tris, {len(s.charts)} charts, {len(keys)} groups')
