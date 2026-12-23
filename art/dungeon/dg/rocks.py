"""Broken stone: convex blocks cut by fracture planes, crisp arrises, own lightmap chart seen from above."""
import numpy as np
from .mb import unit
from .noise import fbm, Waves
V = np.asarray

def split_normals(P, F, deg=38.0):
    """hard edges where faces meet at more than deg. -> P, F, N, source index"""
    fn = np.cross(P[F[:, 1]] - P[F[:, 0]], P[F[:, 2]] - P[F[:, 0]]); un = unit(fn); c = np.cos(np.radians(deg)); inc = [[] for _ in range(len(P))]
    for i, f in enumerate(F):
        for k in range(3): inc[f[k]].append(i)
    keys = {}; src = []; N = []; F2 = np.empty_like(F)
    for i, f in enumerate(F):
        for k in range(3):
            v = f[k]; a = inc[v]; w = un[a] @ un[i] > c; n = fn[a][w].sum(0); n = n / (np.linalg.norm(n) + 1e-12); key = (v, *np.round(n * 24).astype(int))
            if key not in keys: keys[key] = len(src); src.append(v); N.append(n)
            F2[i, k] = keys[key]
    src = V(src); return P[src], F2, V(N), src

def hull(rng, half, bevel=.10, corners=2, planes=1, lumps=0):
    """bevelled block with broken corners. half sizes in metres"""
    import bmesh
    h = V(half, float); bm = bmesh.new(); bmesh.ops.create_cube(bm, size=2.0)
    for v in bm.verts: v.co = [c * (1 + rng.normal(0, .05)) for c in v.co]
    def cut(n, d):
        n = unit(V(n, float)); g = bm.verts[:] + bm.edges[:] + bm.faces[:]; r = bmesh.ops.bisect_plane(bm, geom=g, plane_co=tuple(n * d), plane_no=tuple(n), clear_outer=True); e = [x for x in r['geom_cut'] if isinstance(x, bmesh.types.BMEdge) and x.is_valid]
        if len(e) > 2: bmesh.ops.contextual_create(bm, geom=e)
    # cuts live in a space where the block is a cube, so bevels follow the proportions only roughly: that is what makes them look broken
    mn = h.min()
    for a in range(3 if bevel else 0):
        for sa in (-1, 1):
            for sb in (-1, 1):
                b = (a + 1) % 3; n = np.zeros(3); w = bevel * mn * rng.uniform(.25, 1.7); n[a] = sa / h[a]; n[b] = sb / h[b]; n = n * h * 1.0      # normal in cube space of a 45 degree plane in metres
                k = 1 - w / (2 * h[a]) + 1 - w / (2 * h[b]); nn = V([0.0, 0, 0]); nn[a] = sa; nn[b] = sb; cut(nn + rng.normal(0, .07, 3), k / np.sqrt(2) + rng.normal(0, .01))
    for _ in range(corners):
        s = rng.choice([-1, 1], 3); cut(s * rng.uniform(.55, 1.2, 3), np.sqrt(3) * rng.uniform(.52, .80))
    for _ in range(planes): n = rng.normal(0, 1, 3); n = unit(n); cut(n, np.abs(n).sum() * rng.uniform(.50, .80))
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=.03); bmesh.ops.recalc_face_normals(bm, faces=bm.faces); bmesh.ops.triangulate(bm, faces=bm.faces)
    for _ in range(lumps): bmesh.ops.subdivide_edges(bm, edges=[e for e in bm.edges if (V(e.verts[0].co) - V(e.verts[1].co)) @ (V(e.verts[0].co) - V(e.verts[1].co)) > .30], cuts=1, use_grid_fill=False); bmesh.ops.triangulate(bm, faces=bm.faces)
    bm.verts.ensure_lookup_table(); bm.verts.index_update(); P = V([v.co[:] for v in bm.verts]); F = V([[v.index for v in f.verts] for f in bm.faces]); bm.free()
    if len(F) == 0: return None
    c = P[F].mean(1); fn = np.cross(P[F[:, 1]] - P[F[:, 0]], P[F[:, 2]] - P[F[:, 0]])
    if ((c * fn).sum(1)).sum() < 0: F = F[:, ::-1]
    return P * h, F

def rock(mb, mat, o, half, rng, R=None, dens=40, tint=(1, 1, 1), uv=2.2, lumps=0, corners=2, planes=1, bevel=.10, rough=.012, cav=.12, bake=True, dirt_z=None, region=None):
    """one stone at o. R = rotation matrix (random when None)"""
    r = hull(rng, half, bevel, corners, planes, lumps)
    if r is None: return
    L, F = r; s = float(np.mean(half))
    if lumps: nn = unit(L); L = L + nn * (fbm(L / max(s, .05) * 1.4 + rng.uniform(0, 50), 3, 3) * rough * (s / .15) ** .5)[:, None]
    if R is None: q = unit(rng.normal(0, 1, 4)); w, x, y, z = q; R = V([[1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)], [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)], [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)]])
    P = L @ V(R).T; P2, F2, N, src = split_normals(P, F); L2 = L[src]
    # texture: box mapping in the block's own axes, one corner of a triangle decides for the whole face
    fn = np.cross(L[F[:, 1]] - L[F[:, 0]], L[F[:, 2]] - L[F[:, 0]]); ax = np.abs(fn).argmax(1); off = rng.random((3, 2)); key = {}; idx = []; UV = []; F3 = np.empty_like(F2)
    for i, f in enumerate(F2):
        a = ax[i]; b, c = (a + 1) % 3, (a + 2) % 3
        for k in range(3):
            kk = (f[k], a)
            if kk not in key: key[kk] = len(idx); idx.append(f[k]); UV.append([L2[f[k], b] / uv + off[a, 0], L2[f[k], c] / uv + off[a, 1]])
            F3[i, k] = key[kk]
    P3, N3 = P2[idx], N[idx]; d = unit(P3 - P.mean(0)); ang = np.arccos(np.clip(d[:, 2], -1, 1)) / np.pi; hd = unit(d[:, :2] + 1e-9); size = 2.6 * s * 1.35; lm = (.5 + hd * np.minimum(ang / 1.5, .5)[:, None]) * size; fw = np.cross(P3[F3[:, 1]] - P3[F3[:, 0]], P3[F3[:, 2]] - P3[F3[:, 0]]); down = unit(fw)[:, 2] < -.72
    cv = np.clip(cav + .5 * np.clip(-d[:, 2], 0, 1), 0, 1); mb.add(mat, P3 + V(o, float), F3, UV, N3, lm, mb.chart(size, size, dens), tint=V(tint, float) * (1 + rng.normal(0, .12)) * (1 + rng.normal(0, .025, 3)), cav=cv, edge=.35, bake=bake & ~down, region=region)

def settle(rng, half, flat=.8):
    """lies on one of its larger faces, slightly askew"""
    a = rng.uniform(0, 2 * np.pi); t, u = rng.normal(0, .16, 2) if rng.random() < flat else rng.normal(0, .6, 2); ca, sa = np.cos(a), np.sin(a); Rz = V([[ca, -sa, 0], [sa, ca, 0], [0, 0, 1]]); Rx = V([[1, 0, 0], [0, np.cos(t), -np.sin(t)], [0, np.sin(t), np.cos(t)]]); Ry = V([[np.cos(u), 0, np.sin(u)], [0, 1, 0], [-np.sin(u), 0, np.cos(u)]]); return Rz @ Rx @ Ry
def heap(mb, pts, sizes, seed, mat='env_stone', tint=(1, 1, 1), dens=40, blocks=.55, region=None):
    """broken wall stones and shards at pts (lowest point), size = longest side"""
    rng = np.random.default_rng(seed)
    for p, s in zip(pts, sizes):
        ash = rng.random() < blocks and s > .16; h = s * .5 * (V([1, rng.uniform(.5, .8), rng.uniform(.38, .62)]) if ash else V([1, rng.uniform(.6, .95), rng.uniform(.4, .75)])); R = settle(rng, h); z = np.abs(R[2]) @ h
        rock(mb, mat, V(p, float) + (0, 0, z * .72), h, rng, R, dens=dens if s > .2 else 46, tint=tint, lumps=1 if s > .42 else 0, corners=(int(rng.integers(1, 4)) if ash else 2) if s > .1 else 0, planes=(0 if ash else 2) if s > .1 else 3, bevel=(.12 if ash else .05) if s > .13 else 0, rough=.014, region=region)
