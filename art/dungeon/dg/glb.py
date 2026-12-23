"""Minimal GLB writer: numpy in, one node per (material, region)."""
import numpy as np, json, struct

def to_gltf(v): v = np.asarray(v, np.float32); return np.stack([v[:, 0], v[:, 2], -v[:, 1]], 1)

class Writer:
    def __init__(s): s.bin = bytearray(); s.j = dict(asset=dict(version='2.0', generator='art/dungeon'), scene=0, scenes=[dict(nodes=[])], nodes=[], meshes=[], materials=[], accessors=[], bufferViews=[], buffers=[]); s.mats = {}
    def acc(s, a, typ, comp, norm=False, target=34962, mm=False):
        a = np.ascontiguousarray(a); 
        while len(s.bin) % 4: s.bin.append(0)
        s.j['bufferViews'].append(dict(buffer=0, byteOffset=len(s.bin), byteLength=a.nbytes, target=target)); s.bin += a.tobytes(); d = dict(bufferView=len(s.j['bufferViews']) - 1, componentType=comp, count=len(a), type=typ)
        if norm: d['normalized'] = True
        if mm: d['min'] = [float(x) for x in a.min(0)]; d['max'] = [float(x) for x in a.max(0)]
        s.j['accessors'].append(d); return len(s.j['accessors']) - 1
    def material(s, name, **k):
        if name not in s.mats: s.mats[name] = len(s.j['materials']); s.j['materials'].append(dict(name=name, **k))
        return s.mats[name]
    def mesh(s, name, mat, P, N, UV, UV1, F, COL=None, MASK=None, extras=None, parent=None, translation=None, matkw=None):
        """dedupes vertices, writes one primitive"""
        P, N = to_gltf(P), to_gltf(N); U = np.asarray(UV, np.float32).copy(); U[:, 1] = 1 - U[:, 1]; U1 = np.asarray(UV1, np.float32).copy() if UV1 is not None else None
        if U1 is not None: U1[:, 1] = 1 - U1[:, 1]
        col = (np.c_[np.clip(COL, 0, 1), np.ones(len(P))] * 255 + .5).astype(np.uint8) if COL is not None else np.full((len(P), 4), 255, np.uint8); mk = (np.clip(MASK, 0, 1) * 255 + .5).astype(np.uint8) if MASK is not None else np.zeros((len(P), 4), np.uint8)
        key = np.c_[np.round(P * 1e4), np.round(N * 64), np.round(U * 2048), np.round((U1 if U1 is not None else U * 0) * 16384), (col >> 2).astype(float)].astype(np.int64); u, first, inv = np.unique(key, axis=0, return_index=True, return_inverse=True); inv = inv.ravel(); F = inv[F]; F = F[(F[:, 0] != F[:, 1]) & (F[:, 1] != F[:, 2]) & (F[:, 0] != F[:, 2])]
        a = dict(POSITION=s.acc(P[first], 'VEC3', 5126, mm=True), NORMAL=s.acc(N[first], 'VEC3', 5126), TEXCOORD_0=s.acc(U[first], 'VEC2', 5126))
        if U1 is not None: a['TEXCOORD_1'] = s.acc(U1[first], 'VEC2', 5126)
        a['COLOR_0'] = s.acc(col[first], 'VEC4', 5121, True); a['_MASK'] = s.acc(mk[first], 'VEC4', 5121, True)
        idx = F.astype(np.uint32).ravel(); prim = dict(attributes=a, indices=s.acc(idx, 'SCALAR', 5125, target=34963), material=s.material(mat, **(matkw or {})))
        s.j['meshes'].append(dict(name=name, primitives=[prim])); n = dict(name=name, mesh=len(s.j['meshes']) - 1)
        if extras: n['extras'] = extras
        if translation is not None: n['translation'] = translation
        s.node(n, parent); return len(F)
    def node(s, n, parent=None):
        s.j['nodes'].append(n); i = len(s.j['nodes']) - 1
        if parent is None: s.j['scenes'][0]['nodes'].append(i)
        else: s.j['nodes'][parent].setdefault('children', []).append(i)
        return i
    def save(s, path):
        while len(s.bin) % 4: s.bin.append(0)
        s.j['buffers'] = [dict(byteLength=len(s.bin))]; j = json.dumps(s.j, separators=(',', ':')).encode(); j += b' ' * (-len(j) % 4)
        with open(path, 'wb') as f: f.write(struct.pack('<III', 0x46546C67, 2, 28 + len(j) + len(s.bin)) + struct.pack('<II', len(j), 0x4E4F534A) + j + struct.pack('<II', len(s.bin), 0x004E4942) + s.bin)
        print(f'  glb {path} {(28 + len(j) + len(s.bin)) / 1e6:.1f} MB')
