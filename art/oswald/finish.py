"""FINISH: from the forged parts to the game asset.

blender -b --factory-startup -P art/oswald/finish.py -- --coarse DIR --dense DIR --work DIR [--res 4096] [--under 2048] [--spp 4] [--only plate,under,cloth] [--clips DIR] [--out public/assets/characters/oswald.glb] [--check]
  --coarse   module caches of build.py --cache              (game mesh)
  --dense    module caches of build.py --cache --dense .0022 (sculpt)
  --only     paint just these sets again, take the other textures from the last run in --work
  --clips    folder with an oswald.glb and .json that are not published yet: faces that only these clips show are kept as well (see make.sh)
  --check    geometry, charts and budget only, nothing is baked      --preview 4   a quarter of the resolution, same charts

sculpt (3 million triangles, exact distances to borders and drawings)  --Cycles + paint.py-->  colour, ORM, object space normals
game mesh (about 98 000 triangles)                                     --rasterised in numpy-->  the same normals in its own tangent space
Both come from the same functions and share one chart per piece, so nothing is ray cast from one to the other.
The atlases of the 1997 look are painted along the way (--retro does only that).
"""
import bpy, os, sys, math, time, json, pickle, subprocess, shutil, zlib, argparse, re, warnings
warnings.simplefilter('ignore', DeprecationWarning)
import numpy as np
from concurrent.futures import ThreadPoolExecutor
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(os.path.dirname(HERE)); SMITH = os.path.join(ROOT, 'art', 'smith'); sys.path.insert(0, HERE); sys.path.append(SMITH)
from forge import Body, unit, smooth, MAIN, RIM, CAP
import materials, detail, packer, paint, cloth, mail
from reduce import triangles, reduce
from detail import png, blur
T0 = time.time()
def log(*a): print(f'[finish {time.time() - T0:6.1f}s]', *a, flush=True)
MODS = ('helm', 'torso', 'shoulders', 'arms', 'hands', 'legs', 'soft'); KIND = paint.KIND; ORN = materials.ORN
srgb = lambda x: np.where(x <= .0031308, x * 12.92, 1.055 * np.maximum(x, 1e-9) ** (1 / 2.4) - .055)

# ------------------------------------------------------------------------------------------------------------ what was cut into him: sword cuts as planes (A, B, direction of the blade, parts)
SCARS = [((-.178, -.20, 1.412), (.036, -.25, 1.190), (0, 1, 0), r'^(Breast|Rays)', 2.3), ((.095, -.22, 1.300), (.165, -.18, 1.225), (0, 1, 0), r'^Breast', .8), ((-.115, -.20, 1.190), (.010, -.24, 1.105), (0, 1, 0), r'^Plackart', .9),
         ((-.088, -.14, 1.735), (-.020, -.20, 1.600), (.3, 1, 0), r'^Visor', .85), ((.030, -.18, 1.690), (.085, -.14, 1.610), (-.3, 1, 0), r'^Visor', .7), ((-.070, -.07, 1.880), (.030, -.10, 1.825), (0, .8, -.6), r'^(Skull|Circlet|Ray)', .8), ((.030, .09, 1.760), (.085, .06, 1.640), (-.3, -1, 0), r'^Cheek', .8),
         ((.215, -.12, 1.600), (.330, -.14, 1.525), (0, .7, -.7), r'^Mantle\.L', 1.0), ((.270, .10, 1.620), (.350, .02, 1.560), (0, -.3, -.9), r'^Mantle\.L', .9), ((.300, -.17, 1.500), (.400, -.10, 1.430), (-.4, .9, 0), r'^(Cop|Lame1)\.L', .9), ((-.340, -.14, 1.520), (-.245, -.18, 1.405), (.2, 1, 0), r'^(Cop|Lame1|Lame2)\.R', 1.0),
         ((-.300, .12, 1.500), (-.380, .06, 1.420), (.3, -1, 0), r'^(Cop|Lame1)\.R', .8), ((-.190, -.25, .880), (-.055, -.28, .765), (0, 1, 0), r'^TassetF\.R_\d', 1.0), ((.080, -.28, .800), (.150, -.26, .730), (0, 1, 0), r'^TassetF\.L_\d', .8), ((.250, -.02, .900), (.300, .06, .790), (-1, .1, 0), r'^TassetS\.L_\d', .8), ((-.300, .02, .820), (-.250, .10, .930), (1, 0, 0), r'^TassetS\.R_\d', .9),
         ((.120, -.13, .400), (.205, -.14, .285), (0, 1, 0), r'^(ShinPlate|GreaveLame)\.L', 1.0), ((-.225, -.12, .340), (-.140, -.14, .250), (0, 1, 0), r'^ShinPlate\.R', .9), ((.120, -.18, .640), (.210, -.19, .585), (0, 1, 0), r'^(Cuisse|Poleyn)\.L', .7), ((-.150, .12, 1.440), (-.030, .14, 1.290), (0, -1, 0), r'^Back', 1.0), ((.060, .13, 1.330), (.140, .11, 1.240), (0, -1, 0), r'^(Back|Loin)', .8),
         ((-.470, -.06, 1.130), (-.420, -.09, 1.040), (.4, .8, .2), r'^(Vambrace|Cuff)\.R', .9), ((.420, -.08, 1.150), (.490, -.05, 1.060), (-.4, .8, .2), r'^(Vambrace|Cuff)\.L', .8), ((-.12, -.12, 1.55), (-.02, -.16, 1.49), (0, .9, -.4), r'^Gorget', .8), ((.04, -.15, 1.53), (.13, -.10, 1.56), (0, .9, -.4), r'^Gorget', .7)]
# stabs that went through: middle, direction of the thrust, how the blade was turned (degrees from upright), half its width and half its thickness, parts
STABS = [((.262, -.060, .845), (-1, .35, 0), 24, .0125, .0036, r'^TassetS\.L_2$'), ((.281, -.020, .862), (-1, .1, 0), -12, .0105, .0032, r'^TassetS\.L_2$'), ((-.098, -.24, 1.262), (.1, 1, 0), 38, .0135, .0036, r'^Breast'), ((-.145, .13, 1.330), (.1, -1, 0), -28, .0120, .0036, r'^Back$'), ((.330, -.09, 1.470), (-.8, .6, -.2), 15, .0110, .0034, r'^Lame1\.L'), ((-.175, -.16, .690), (0, 1, 0), -35, .0120, .0034, r'^Cuisse\.R')]
def scar_attr(name, V):
    d, k, z = np.full(len(V), 1.0), np.zeros(len(V)), np.full(len(V), 9.0)
    for A, B, v, rx, s in SCARS:
        if not re.search(rx, name): continue
        A, B, v = np.array(A), np.array(B), unit(np.array(v, float)); e = B - A; L = np.linalg.norm(e); e = e / L; n = unit(np.cross(e, v)); q = V - A; a = q @ e / L; x = q @ n; kk = s * smooth(-.04, .46, a) * smooth(1.04, .54, a) * (np.abs(q @ v) < .16); g = (kk > 0) & (np.abs(x) < np.abs(d)); d[g] = x[g]; k[g] = kk[g]
    for c, v, turn, a, b, rx in STABS:
        if re.search(rx, name): v = unit(np.array(v, float)); x = unit(np.cross(v, [0, 0, 1.])); y = np.cross(x, v); t = math.radians(turn); q = V - np.array(c); u, w = q @ (y * math.cos(t) + x * math.sin(t)), q @ (x * math.cos(t) - y * math.sin(t)); z = np.minimum(z, np.where(np.abs(q @ v) < .09, np.abs(u) / a + np.abs(w) / b, 9))
    return np.stack([d, k, z], 1)
HAND = re.compile(r'(Metacarpal|WristLame)')
# pieces that catch more light than their neighbours, because they are narrow or lie flat under the lamps: so much darker (0..1), measured with tint.py
SHADE = [(r'(Metacarpal|WristLame)', 1.0), (r'Visor', .35), (r'(Index|Middle|Ring|Pinky|Thumb)\d', .60), (r'(KneeLame|NeckLame)', .60), (r'(Sabaton|ToeCap)', .40), (r'Haute', .35)]
# ridges that run down the middle of a plate (place across it, 0..1): polished by every sleeve and every blow
RIDGES = [(r'^(Breast|Plackart_|ShinPlate|GreaveLame|Sabaton|ToeCap|Gorget|ArmLame|Vambrace|Tasset[FS]|Skull)', .5), (r'^Cuisse', .37), (r'^KneeLame', .395)]; SHELL = dict(Mantle=114, Cop=112, Lame1=108, Lame2=102)
def ridge_of(d):
    """distance of every vertex to the nearest such ridge, and to the lower border of the plate"""
    A = d['A']; n = len(A); r, low = np.full(n, 9.0), np.full(n, 9.0); m = np.nonzero(A[:, 4] == MAIN)[0]; st = d['style']; at = next((np.array([c]) for rx, c in RIDGES if re.match(rx, d['name'])), None); am = SHELL.get(d['name'].split('.')[0])
    if d['name'].endswith('_in') or not len(m) or not st.get('La'): return r, low
    if am and st.get('peaks'): at = (np.array(json.loads(st['peaks'])) + am) / (2 * am)
    s, t = A[m, 0], A[m, 1]; low[m] = np.where(t < .5, A[m, 7], 9.0)
    if at is None: return r, low
    b = np.minimum((t * 24).astype(int), 23); far = np.abs(s - .5) > .12; w = np.full(24, np.nan)
    for j in range(24): g = (b == j) & far; w[j] = np.median(np.abs(A[m, 8][g] / (s[g] - .5))) if g.sum() > 3 else np.nan
    ok = ~np.isnan(w)
    if ok.any(): r[m] = np.min(np.abs(s[:, None] - at), 1) * np.interp(t * 24 - .5, np.flatnonzero(ok), w[ok])
    return r, low

# ------------------------------------------------------------------------------------------------------------ parts and charts
def load(folder, mods=None): return [d for m in mods or MODS for d in pickle.load(open(os.path.join(folder, m + '.pkl'), 'rb'))]
def kind_of(d): return 'trophy' if d['style'].get('worn') and d['mat'] == 'steel' else d['mat']
SMALL = r'^(Fauld_1|Loin|NeckLame|Vert|Fin|KneeLame|ArmLame|Sabaton|Heel|ToeC|Key|Trophy|Ankle|Spur|Comb|L2Thorn|Belt|Chain)'                          # plates that live in the second set
def set_of(d): return 'cloth' if d['name'].startswith('Cloth_') else 'mail' if d['mat'] == 'mail' else 'glow' if d['mat'] == 'glow' else 'under' if d['tex'] == 'under' or re.match(SMALL, d['name']) else 'plate'
def gather(parts, best=True):
    """joins parts. Vertex arrays V, A(ttributes), part and island number, corner triangles F, normals, dup flags"""
    V, A, P, F, N, D = [], [], [], [], [], []; base = 0
    for pi, d in enumerate(parts):
        t, fi = triangles(d, best); f = d['f'].ravel()[t.ravel()].reshape(-1, 3); n = d['n'].reshape(-1, 3)[t.ravel()].reshape(-1, 3, 3); V.append(d['V']); A.append(d['A']); P.append(np.full(len(d['V']), pi)); F.append(f + base); N.append(n); D.append(d['dup'][fi]); base += len(d['V'])
    return dict(V=np.concatenate(V).astype(np.float64), A=np.concatenate(A).astype(np.float64), P=np.concatenate(P), F=np.concatenate(F), N=np.concatenate(N), dup=np.concatenate(D))
def charts(parts, G, res, margin, keep):
    """packs one chart per (part, island) of the game mesh, except those that no face in keep needs. Returns function(part numbers, attribute rows) -> atlas coordinates, usable for the sculpt as well"""
    dens = np.array([d['dens'] for d in parts]); isl = np.round(G['A'][:, 13]).astype(int); key = G['P'] * 1000 + isl; uv = G['A'][:, 10:12] * dens[G['P']][:, None]; T = uv[G['F']]; e1, e2 = T[:, 1] - T[:, 0], T[:, 2] - T[:, 0]; ar = np.abs(e1[:, 0] * e2[:, 1] - e1[:, 1] * e2[:, 0]); ok = ~G['dup'] & (ar > 1e-12) & np.isin(key[G['F'][:, 0]], np.unique(key[G['F'][keep][:, 0]])); ids = np.unique(key[G['F'][ok][:, 0]]); num = np.searchsorted(ids, key[G['F'][ok][:, 0]])
    X = packer.pack(T[ok], num, margin, res); s = float(X['s']); log(len(ids), 'charts,', round(float(X['fill']) * 100), '% filled,', round(s * res), 'texels per metre at density 1')
    def at(P, A): k = P * 1000 + np.round(A[:, 13]).astype(int); i = np.minimum(np.searchsorted(ids, k), len(ids) - 1); u = np.einsum('nij,nj->ni', X['R'][i], A[:, 10:12] * dens[P][:, None]) * s + X['t'][i]; u[ids[i] != k] = np.nan; return u
    return at

# ------------------------------------------------------------------------------------------------------------ blender meshes
def mesh(name, V, F, N=None, uvs=None, attrs=None):
    """triangle mesh straight from arrays. N per corner (n, 3, 3) or per vertex"""
    me = bpy.data.meshes.new(name); nv, nf = len(V), len(F); me.vertices.add(nv); me.vertices.foreach_set('co', np.asarray(V, np.float32).ravel()); me.loops.add(nf * 3); me.loops.foreach_set('vertex_index', np.asarray(F, np.int32).ravel()); me.polygons.add(nf); me.polygons.foreach_set('loop_start', np.arange(0, nf * 3, 3, dtype=np.int32))
    for k, u in (uvs or {}).items(): me.uv_layers.new(name=k).data.foreach_set('uv', np.asarray(u, np.float32)[F.ravel()].ravel())
    for k, v in (attrs or {}).items(): v = np.asarray(v, np.float32); me.attributes.new(k, 'FLOAT' if v.ndim == 1 else 'FLOAT_VECTOR', 'POINT').data.foreach_set('value' if v.ndim == 1 else 'vector', v.ravel())
    me.polygons.foreach_set('use_smooth', np.ones(nf, bool)); me.update(calc_edges=True)
    if N is not None: N = np.asarray(N, np.float32); me.normals_split_custom_set(N.reshape(-1, 3).tolist()) if N.ndim == 3 else me.normals_split_custom_set_from_vertices(N.tolist())
    o = bpy.data.objects.new(name, me); bpy.context.scene.collection.objects.link(o); return o
def skin(o, parts, G, used):
    """vertex groups. used = vertex numbers that are left, in order"""
    W = {}; start = np.concatenate([[0], np.cumsum([len(d['V']) for d in parts])]); new = np.full(len(G['V']), -1); new[used] = np.arange(len(used))
    for d, k in zip(parts, start):
        for b, w in (d['W'] or {d['bone']: 1.0}).items(): i = new[k:k + len(d['V'])]; w = np.broadcast_to(np.asarray(w, float), (len(i),)); g = (i >= 0) & (w > 1e-3); W.setdefault(b, []).append((i[g], w[g]))
    for b, L in W.items():
        g = o.vertex_groups.new(name=b); i, w = np.concatenate([x[0] for x in L]), np.round(np.concatenate([x[1] for x in L]), 3)
        for v in np.unique(w): g.add(i[w == v].tolist(), float(v), 'REPLACE')
    rig = bpy.data.objects['Rig']; m = o.modifiers.new('Armature', 'ARMATURE'); m.object = rig; o.parent = rig
def curvature(V, F, N):
    """largest convex and concave normal curvature along the edges, 1/m, lightly smoothed"""
    e = np.sort(np.concatenate([F[:, [0, 1]], F[:, [1, 2]], F[:, [2, 0]]]), 1); e = np.unique(e[:, 0].astype(np.int64) * len(V) + e[:, 1]); a, b = e // len(V), e % len(V); d = V[b] - V[a]; L2 = np.maximum((d * d).sum(1), 9e-7); ka, kb = -2 * (N[a] * d).sum(1) / L2, 2 * (N[b] * d).sum(1) / L2; vx, cc = np.zeros(len(V)), np.zeros(len(V))
    for i, k in ((a, ka), (b, kb)): np.maximum.at(vx, i, k); np.maximum.at(cc, i, -k)
    w = np.maximum(np.bincount(a, minlength=len(V)) + np.bincount(b, minlength=len(V)), 1)
    def sm(q): return q * .5 + (np.bincount(a, q[b], len(V)) + np.bincount(b, q[a], len(V))) / w * .5
    return sm(vx), sm(cc)

def gilded(parts):
    """which pieces have gilded borders, and how wide those are"""
    st = lambda d, k: d['style'].get(k) or 0; g = np.array([bool(d['gild']) and d['mat'] == 'steel' and not st(d, 'worn') for d in parts]); return g, np.where(g, [.0150 if d['name'] == 'Circlet' else st(d, 'band') or (.0004 if st(d, 'rim') > 0 else 0) for d in parts], 0.0)
ORNS = {'flame': 'flames', 'sunburst': 'flames', 'leaf': 'leaf', 'script': 'rune', 'crown': 'dogtooth', 'trophy': 'rope'}; TEETH = re.compile(r'(Fauld|Plackart|TassetS|TassetB|Cuisse|GreaveLame|Loin|Back|Couter|Vambrace)')
def row_of(d):
    """which strip runs along the border (paint.ornament), -1 = none, because it is too narrow"""
    k = ORNS.get(d['style'].get('orn')); return -1 if not k or not ((d['style'].get('band') or 0) > .0092 or d['name'] == 'Circlet') else paint.STRIPS.index('dogtooth' if k == 'flames' and TEETH.match(d['name']) else k)
def lumps(P, f, seed):
    """smooth noise in space, 0..1, f = lumps per metre"""
    q = P * f + seed * 17.31; i = np.floor(q); t = q - i; t = t * t * (3 - 2 * t); h = lambda x, y, z: (lambda v: v - np.floor(v))(np.sin((i[:, 0] + x) * 127.1 + (i[:, 1] + y) * 311.7 + (i[:, 2] + z) * 74.7) * 43758.5453); a = lambda y, z: h(0, y, z) * (1 - t[:, 0]) + h(1, y, z) * t[:, 0]; b = lambda z: a(0, z) * (1 - t[:, 1]) + a(1, z) * t[:, 1]; return b(0) * (1 - t[:, 2]) + b(1) * t[:, 2]
def attributes(parts, G, N):
    P, A = G['P'], G['A']; one = lambda f: np.array([f(d) for d in parts], float)[P]; st = lambda d, k, x=0: d['style'].get(k, x)
    gild = one(lambda d: bool(d['gild']) and (d['mat'] == 'steel') and not st(d, 'worn')); band = one(lambda d: st(d, 'band') or 0); rim = one(lambda d: (st(d, 'rim') or 0) > 0); trim = np.where(gild > 0, np.where(band > 0, band, rim * .0004), 0); trim = np.where(one(lambda d: d['name'] == 'Circlet') > 0, .0150, trim)
    row = one(row_of); seed = one(lambda d: (zlib.crc32(d['name'].encode()) % 9973) / 9973); spike = one(lambda d: st(d, 'kind') in ('spike', 'blade')); under = one(lambda d: d['tex'] == 'under')
    vx, cc = curvature(G['V'], G['F'], N); vx = np.where(A[:, 4] == RIM, vx * .25, vx); sides = A[:, 6:8].copy(); circ = one(lambda d: d['name'] == 'Circlet') > 0; sides[circ, 0] = 9
    etch = one(lambda d: .62 if re.match(r'(Mantle\.|Cop\.|Cuisse\.|Back$|Cheek|Tasset[FSB]\.[LR]_3$|Gorget$|Vambrace\.|Greave\.|Lame1\.)', d['name']) else 0); field = np.zeros((len(P), 3)); k = 0
    for d in parts:                                                                                  # etched foliage lies in the unrolled plate, its stem on the middle line
        n = len(d['V']); q = d['A']; m = np.nonzero(q[:, 4] == MAIN)[0]; c = q[m[np.argmin((q[m, 0] - .5) ** 2 + (q[m, 1] - .5) ** 2)], 10:12] if len(m) else 0; field[k:k + n, :2] = q[:, 10:12] - c; k += n
    wear = one(lambda d: 1.25 if d['name'] == 'Visor' else 1.15 if re.match(r'(Tasset[FSB]\.[LR]_3$|Knuckle|Claw|ShinPlate|Cuff)', d['name']) else .78 if st(d, 'kind') == 'finger' or HAND.match(d['name']) else .95)
    scar = np.stack([np.full(len(P), 1.0), np.zeros(len(P)), np.zeros(len(P))], 1); k = 0
    raw, torn = np.zeros(len(P), bool), np.zeros(len(P))
    for d in parts:                                                                                  # cuts, and edges where a piece was hacked out: no gold there, torn metal that darkens again, bright only at the very lip
        n = len(d['V']); scar[k:k + n] = scar_attr(d['name'], d['V']); b = d['style'].get('bite')
        if b:
            x, z = zip(*b[0]); q = d['A']; e = np.interp(q[:, 0], x, z, left=0, right=0); far = np.where(q[:, 4] == RIM, 0, q[:, 7]); mine = (e > .004) & ((q[:, 1] < .5) == (b[1] == 'b')); raw[k:k + n] = h = mine & (far < .03); lip = d['V'][mine & (far < 1e-5)].astype(float)
            if len(lip): D = np.concatenate([np.sqrt(((v[:, None] - lip[None]) ** 2).sum(-1)).min(1) for v in np.array_split(d['V'].astype(float), max(n // 2000, 1))]); torn[k:k + n] = np.interp(D, [.009, .034], [1, 0]); g = D < .020; scar[k:k + n][g, 0] = .0016 + D[g] * .9; scar[k:k + n][g, 1] = np.maximum(scar[k:k + n][g, 1], .85)
        k += n
    ridge, low_ = [np.concatenate(x) for x in zip(*[ridge_of(d) for d in parts])]; round_ = one(lambda d: 95.0 if st(d, 'kind') == 'finger' else 60.0 if HAND.match(d['name']) else 0.0); vx = np.maximum(vx - round_, 0) * np.where(one(lambda d: d['mat'] == 'steel') > 0, .22 + 1.10 * np.interp(lumps(G['V'], 31.0, 1) * .62 + lumps(G['V'], 74.0, 2) * .38, [.36, .62], [0, 1]), 1.0)                                        # a finger is thin, that alone does not make it a ridge
    sides[raw] = 9; A = np.where(raw[:, None] & (np.arange(A.shape[1]) == 5), .05, A)
    z = 0 * P; return dict(edge=A[:, 5], sides=np.stack([sides[:, 0], sides[:, 1], low_], 1), strip=np.stack([A[:, 8], A[:, 9], ridge], 1), curv=np.stack([vx, cc, one(lambda d: next((x for rx, x in SHADE if re.match(rx, d['name']) and d['mat'] == 'steel'), 0))], 1), seed=seed, p1=np.stack([trim, row, wear], 1), p2=np.stack([(1 + .25 * under) * one(lambda d: .35 if d['name'] == 'Visor' else .8 if d['name'].startswith(('Cheek', 'Skull')) else 1), 1 + z, etch], 1), aux=np.stack([np.where(gild > 0, A[:, 12], -9), A[:, 1] * spike, np.where((A[:, 4] == CAP) & (one(lambda d: st(d, 'kind') in ('spike', 'blade', 'ray')) > 0), -1.0, one(lambda d: 1.0 if re.match(r'(Ray_|Circlet|Point|SunBoss|SunCore|BeltSun)', d['name']) else .35 if d['mat'] == 'gold' else 0))], 1), scar=scar, field=field, tear=torn)

# ------------------------------------------------------------------------------------------------------------ cycles
def gpu():
    p = bpy.context.preferences.addons['cycles'].preferences; p.compute_device_type = 'METAL'; p.get_devices()
    for d in p.devices: d.use = d.type == 'METAL'
    p.kernel_optimization_level = 'OFF'; sc = bpy.context.scene; sc.render.engine = 'CYCLES'; c = sc.cycles; c.device = 'GPU'; c.use_denoising = False; c.use_adaptive_sampling = False; b = sc.render.bake; b.margin = 0; b.use_clear = False; b.target = 'IMAGE_TEXTURES'; b.normal_space = 'OBJECT'; b.normal_r, b.normal_g, b.normal_b = 'POS_X', 'POS_Y', 'POS_Z'; materials.steady()
def bake(o, res, kind, what, spp):
    im = bpy.data.images.new('target', res, res, alpha=True, float_buffer=True, is_data=True); im.pixels.foreach_set(np.full(res * res * 4, -9, np.float32)); im.update()
    for s in o.material_slots: nt = s.material.node_tree; t = nt.nodes.get('TARGET') or nt.nodes.new('ShaderNodeTexImage'); t.name = 'TARGET'; t.image = im; nt.nodes.active = t; nt.links.new((nt.nodes['BSDF'] if kind == 'NORMAL' else nt.nodes[what]).outputs[0], nt.nodes['OUT'].inputs[0])
    bpy.context.scene.cycles.samples = spp; bpy.ops.object.select_all(action='DESELECT'); o.select_set(True); bpy.context.view_layer.objects.active = o; o.data.uv_layers.active = o.data.uv_layers['Atlas']; o.data.uv_layers['Atlas'].active_render = True; bpy.ops.object.bake(type=kind, margin=0, use_clear=False, uv_layer='Atlas')
    a = np.empty(res * res * 4, np.float32); im.pixels.foreach_get(a); bpy.data.images.remove(im); a = a.reshape(res, res, 4); a[..., 3] = a[..., 0] > -5; a[..., :3] *= a[..., 3:]; return a
def pushpull(a, m):
    a = a * m[..., None]; lv = [(a, m.astype(np.float32))]
    while lv[-1][0].shape[0] > 1: x, w = lv[-1]; n = x.shape[0] // 2; w2 = w.reshape(n, 2, n, 2).sum((1, 3)); x2 = x.reshape(n, 2, n, 2, -1).sum((1, 3)); lv.append((x2 / np.maximum(w2, 1e-6)[..., None], (w2 > 0).astype(np.float32)))
    up = lv[-1][0]
    for x, w in lv[-2::-1]: up = np.repeat(np.repeat(up, 2, 0), 2, 1); up = np.where(w[..., None] > 0, x, up)
    return up
def dilate(a, m, n=5):
    """a few rings of real neighbours first, push-pull for the rest, so mip maps never see the background"""
    H, W = m.shape; a = a.astype(np.float32).copy(); A = a.reshape(H * W, -1); m = m.astype(bool).copy(); M = m.ravel(); D = [(0, 1), (0, -1), (1, 0), (-1, 0), (1, 1), (1, -1), (-1, 1), (-1, -1)]
    for _ in range(n):
        near = np.zeros_like(m)
        for d in D: near |= np.roll(m, d, (0, 1))
        g = np.flatnonzero(near & ~m); y, x = g // W, g % W; t, c = np.zeros((len(g), A.shape[1]), np.float32), np.zeros(len(g), np.float32)
        for dy, dx in D: q = ((y + dy) % H) * W + (x + dx) % W; k = M[q].astype(np.float32); t += A[q] * k[:, None]; c += k
        A[g] = t / c[:, None]; M[g] = True
    return pushpull(a, m)
def soft(a, s):
    """3 x 3 tent of width s texels: hairlines that fall between two samples become lines again instead of dots"""
    k = np.exp(-.5 / s ** 2); w = np.float32(1 / (1 + 2 * k)); k = np.float32(k) * w; b = a * w; b[1:] += a[:-1] * k; b[:-1] += a[1:] * k; b[0] += a[0] * k; b[-1] += a[-1] * k; c = b * w; c[:, 1:] += b[:, :-1] * k; c[:, :-1] += b[:, 1:] * k; c[:, 0] += b[:, 0] * k; c[:, -1] += b[:, -1] * k; return c
def raster(uv, res):
    """uv (n, 3, 2) in 0..1 -> triangle number (-1 = none) and two barycentrics per texel"""
    P = uv * res - .5; lo = np.floor(P.min(1)).astype(int); hi = np.ceil(P.max(1)).astype(int); sz = np.maximum((hi - lo).max(1) + 1, 1); T = np.full((res, res), -1, np.int32); B = np.zeros((res, res, 2), np.float32); order = np.argsort(sz); i = 0; d1, d2 = P[:, 1] - P[:, 0], P[:, 2] - P[:, 0]; det = d1[:, 0] * d2[:, 1] - d1[:, 1] * d2[:, 0]; det = np.where(np.abs(det) < 1e-12, 1e-12, det)
    while i < len(order):
        k = 4
        while k < sz[order[i]]: k *= 2
        j = min(int(np.searchsorted(sz[order], k, 'right')), i + max(int(3e6 // (k * k)), 1)); t = order[i:j]; g = np.stack(np.meshgrid(np.arange(k), np.arange(k)), -1).reshape(-1, 2); X = lo[t][:, None] + g[None]; q = X - P[t, 0][:, None]; u = (q[..., 0] * d2[t, 1][:, None] - q[..., 1] * d2[t, 0][:, None]) / det[t][:, None]; v = (q[..., 1] * d1[t, 0][:, None] - q[..., 0] * d1[t, 1][:, None]) / det[t][:, None]
        ok = (u >= -1e-3) & (v >= -1e-3) & (u + v <= 1.001) & (X[..., 0] >= 0) & (X[..., 1] >= 0) & (X[..., 0] < res) & (X[..., 1] < res); a, b = np.where(ok); T[X[a, b, 1], X[a, b, 0]] = t[a]; B[X[a, b, 1], X[a, b, 0]] = np.stack([u[a, b], v[a, b]], 1); i = j
    return T, B

def runs(parts, low, res, seed=11):
    """rust that water has washed out of rivets and collars. Every run follows the plate it runs down, however it leans. (res, res) 0..1"""
    from mathutils.bvhtree import BVHTree
    from mathutils.kdtree import KDTree
    me = low.data; nl = len(me.loops); u = np.empty(nl * 2, np.float32); me.uv_layers['Atlas'].data.foreach_get('uv', u); vi = np.empty(nl, np.int32); me.loops.foreach_get('vertex_index', vi); co = np.empty(len(me.vertices) * 3, np.float32); me.vertices.foreach_get('co', co); co = co.reshape(-1, 3); vi = vi.reshape(-1, 3)
    T, Bc = raster(u.reshape(-1, 3, 2).astype(float), res); on = np.flatnonzero(T >= 0); t = T.ravel()[on]; b = Bc.reshape(-1, 2)[on]; X = co[vi[t, 0]] * (1 - b.sum(1))[:, None] + co[vi[t, 1]] * b[:, :1] + co[vi[t, 2]] * b[:, 1:]; own = low.own[t]; order = np.argsort(own, kind='stable'); on, X, own = on[order], X[order], own[order]; out = np.zeros(res * res, np.float32); r = np.random.default_rng(seed)
    full = lambda d: np.where(np.asarray(d['f']) < 0, np.asarray(d['f'])[:, :1], np.asarray(d['f'])); polys = lambda f, k=0: [(q[:3] if q[3] == q[0] else q) for q in (f + k).tolist()]                              # the reduced mesh is made of triangles: (a, b, c, -1)
    sheets = [i for i, d in enumerate(parts) if d['style'].get('La') and d['mat'] == 'steel' and not d['name'].endswith('_in')]; V, F, who, k = [], [], [], 0
    if not sheets: return out.reshape(res, res)
    for i in sheets: d = parts[i]; V.append(d['V']); F += polys(full(d), k); who.append(np.full(len(d['f']), i)); k += len(d['V'])
    every = BVHTree.FromPolygons(np.concatenate(V).tolist(), F); who = np.concatenate(who); trees, kd = {}, {}; src = []
    for d in parts:                                                                                  # where the water comes from
        if d['style'].get('kind') == 'rivet':
            f = full(d); lab = np.arange(len(d['V']))
            if not len(f): continue
            while True:
                m = lab[f].min(1); n = lab.copy(); [np.minimum.at(n, f[:, j], m) for j in range(f.shape[1])]
                if (n == lab).all(): break
                lab = n
            for l in np.unique(lab[f[:, 0]]): v = d['V'][lab == l]; c = v.mean(0); src.append((c, float(np.linalg.norm(v - c, axis=1).max()), .85, True))
        elif d['name'].endswith('_col') and len(d['V']):
            c = d['V'].mean(0); a = float(np.linalg.norm(d['V'] - c, axis=1).max()); w = d['V'][np.argsort(d['V'][:, 2])[:max(len(d['V']) // 2, 3)]]; [src.append((w[j], min(a * .20, .0065) * r.uniform(.6, 1.2), 1.0, False)) for j in r.choice(len(w), min(6, len(w)), replace=False)]
    count = 0
    for c, rad, power, halo in src:
        q, n, f, dist = every.find_nearest(c.tolist(), .02)
        if q is None: continue
        i = int(who[f])
        if i not in kd:
            a, b = np.searchsorted(own, i), np.searchsorted(own, i, 'right'); d = parts[i]; trees[i] = BVHTree.FromPolygons(d['V'].tolist(), polys(full(d))); tree = KDTree(max(b - a, 1)); [tree.insert(p, j) for j, p in enumerate(X[a:b].tolist())]; tree.balance(); kd[i] = (tree, a, b)
        tree, a, b = kd[i]
        if b == a: continue
        near = tree.find_range(q, rad + .006) if halo else None
        if near: j = np.array([x[1] for x in near]); e = np.array([x[2] for x in near]); out[on[a + j]] = np.maximum(out[on[a + j]], np.exp(-np.maximum(e - rad, 0) / .0020) * .75 * power)
        for _ in range(r.integers(1, 4) if halo else 1):
            L = float(np.clip(r.lognormal(math.log(.034 if halo else .046), .60), .010, .115)); w0 = max(rad * r.uniform(.28, .62), .0011); p = np.array(q); nn = np.array(n); side = unit(np.cross(nn, [0, 0, 1.]) + 1e-9); path = [p + side * r.normal(0, rad * .5)]; step = .0025; bend = r.normal(0, .12)
            for _ in range(int(L / step)):
                g = np.array([0, 0, -1.]) + nn * nn[2]; ln = np.linalg.norm(g)
                if ln < .22: break
                bend = bend * .85 + r.normal(0, .10); x = path[-1] + unit(g / ln + np.cross(nn, g / ln) * bend) * step; y, m, _, e = trees[i].find_nearest(x.tolist(), .006)
                if y is None or e > .0016: break
                m = np.array(m); nn = m if m @ nn > 0 else -m; path.append(np.array(y))
            if len(path) < 3: continue
            path = np.array(path); s = np.linspace(0, 1, len(path)); hits = {}
            for x in path[::2]: hits.update({z[1]: 0 for z in tree.find_range(x.tolist(), w0 + .004)})
            j = np.fromiter(hits, int)
            if not len(j): continue
            Y = X[a + j]; best, st = np.full(len(j), 9.0), np.zeros(len(j))
            for k in range(len(path) - 1): d = path[k + 1] - path[k]; h = np.clip((Y - path[k]) @ d / (d @ d), 0, 1); e = np.linalg.norm(Y - path[k] - h[:, None] * d, axis=1); g = e < best; best[g] = e[g]; st[g] = (s[k] + h[g] * (s[k + 1] - s[k]))
            v = np.clip(1 - best / (w0 * (1 - .55 * st)), 0, 1) ** .6 * (1 - st) ** .55 * power; out[on[a + j]] = np.maximum(out[on[a + j]], v.astype(np.float32)); count += 1
    log('  ', count, 'runs from', len(src), 'rivets and collars'); return out.reshape(res, res)

def paint_set(name, parts, Gd, at, low, res, spp, work, occluders):
    """bakes the sculpt of one set and writes base, orm and normal"""
    keep = ~Gd['dup']; F = Gd['F'][keep]; N = np.zeros_like(Gd['V']); np.add.at(N, Gd['F'].ravel(), Gd['N'].reshape(-1, 3)); N = unit(N); G2 = {**Gd, 'F': F}; A = attributes(parts, G2, N); uv = np.nan_to_num(at(Gd['P'], Gd['A']), nan=2.0); used = np.zeros(len(N), bool); used[F.ravel()] = True; new = np.cumsum(used) - 1
    O = mesh('Sculpt_' + name, Gd['V'][used], new[F], N[used], {'UVMap': Gd['A'][used][:, 2:4], 'Atlas': uv[used]}, {k: v[used] for k, v in A.items()}); kinds = sorted({KIND[kind_of(d)] for d in parts}); mi = np.array([kinds.index(KIND[kind_of(d)]) for d in parts])[Gd['P'][F[:, 0]]]
    for k in kinds: m = bpy.data.materials.new(k); m.use_nodes = True; O.data.materials.append(m)
    O.data.polygons.foreach_set('material_index', mi.astype(np.int32)); O.data.update(); extra = []
    if Gd['dup'].any(): extra.append(mesh('Copies', Gd['V'], Gd['F'][Gd['dup']]))
    for o in occluders: o.hide_render = False
    log(name, 'sculpt', len(F), 'triangles,', kinds)
    for s in O.material_slots:                                                                       # occlusion: wide and contact
        nt = s.material.node_tree; nt.nodes.clear(); ou = nt.nodes.new('ShaderNodeOutputMaterial'); ou.name = 'OUT'; e = nt.nodes.new('ShaderNodeEmission'); e.name = 'BAKE_ao'; c = nt.nodes.new('ShaderNodeCombineColor'); nt.links.new(c.outputs[0], e.inputs[0])
        for i, (d, k) in enumerate(((.11, 6), (.016, 4))): a = nt.nodes.new('ShaderNodeAmbientOcclusion'); a.samples = k; a.inputs['Distance'].default_value = d; nt.links.new(a.outputs['AO'], c.inputs[i])
    ms = min(res, 2048); ao = bake(O, ms, 'EMIT', 'BAKE_ao', 12 * max(spp // 2, 1)); m = ao[..., 3] > .5; ao = dilate(ao[..., :3], m, 3); s = blur(ao, .8, (False, False)); ao = np.where(m[..., None], s, ao); ao[..., 2] = blur(runs(low.parts, low, ms)[..., None], .6, (False, False))[..., 0]; res < 2048 and png(os.path.join(work, name + '_runs.png'), np.repeat(np.clip(ao[..., 2:], 0, 1), 3, -1)[::-1]); log('  occlusion')
    im = bpy.data.images.new('ao_' + name, ms, ms, float_buffer=True, is_data=True); im.pixels.foreach_set(np.concatenate([ao, np.ones((ms, ms, 1), np.float32)], -1).astype(np.float32).ravel()); im.update()
    for s in O.material_slots: materials.build(s.material.name, {'ao': im})
    C = bake(O, res, 'EMIT', 'BAKE_color', spp); log('  colour'); R = bake(O, res, 'EMIT', 'BAKE_orm', spp); log('  roughness, metal'); Nw = bake(O, res, 'NORMAL', None, spp); log('  normals'); m = C[..., 3] > .5; n = Nw[..., :3] * 2 - 1; del Nw; ln = np.linalg.norm(n, axis=-1, keepdims=True); n = soft(dilate(n / np.maximum(ln, .3), m, 3), .62); ln = np.where(m, np.clip(np.minimum(ln[..., 0], 1) * np.linalg.norm(n, axis=-1), .3, 1), 1); n = unit(n).astype(np.float32)
    # ---- object space -> tangent space of the game mesh
    me = low.data; me.calc_tangents(uvmap='Atlas'); nl = len(me.loops)
    def g(k, z): a = np.empty(nl * z, np.float32); me.loops.foreach_get(k, a); return a.reshape(-1, 3, z)
    lt, lnn, ls = g('tangent', 3), g('normal', 3), g('bitangent_sign', 1)[:, 0, 0]; lu = np.empty(nl * 2, np.float32); me.uv_layers['Atlas'].data.foreach_get('uv', lu); sel = np.nonzero(~low['dup'])[0] if 'dup' in low else np.arange(nl // 3)
    Ti, Bc = raster(lu.reshape(-1, 3, 2)[sel].astype(float), res); ok = (Ti >= 0) & m; at_ = np.flatnonzero(ok); out = np.zeros((res * res, 3), np.float32); out[:, 2] = 1; tf, bf, nf = Ti.ravel(), Bc.reshape(-1, 2), n.reshape(-1, 3); stat = []; dot = lambda a, b: np.einsum('ij,ij->i', a, b)
    def part(i):
        j = at_[i:i + 400000]; t = sel[tf[j]]; b = bf[j]; w = np.stack([1 - b[:, 0] - b[:, 1], b[:, 0], b[:, 1]], 1)[..., None].astype(np.float32); T = (lt[t] * w).sum(1); N_ = (lnn[t] * w).sum(1); N_ /= np.maximum(np.linalg.norm(N_, axis=1, keepdims=True), 1e-9); Bt = np.cross(N_, T) * ls[t][:, None]; q = nf[j]; cr = np.cross(T, Bt); det = dot(cr, N_); bad = np.abs(det) < 1e-3; det = np.where(bad, 1, det)
        v = np.stack([dot(np.cross(Bt, N_), q) / det, dot(np.cross(N_, T), q) / det, dot(cr, q) / det], 1); v[bad] = (0, 0, 1); v /= np.maximum(np.linalg.norm(v, axis=1, keepdims=True), 1e-9); v[:, 2] = np.maximum(v[:, 2], .10); out[j] = v / np.linalg.norm(v, axis=1, keepdims=True); stat.append((bad.mean(), np.percentile(v[:, 2], [1, 5, 50])))
    with ThreadPoolExecutor(4) as ex: list(ex.map(part, range(0, len(at_), 400000)))
    out = out.reshape(res, res, 3); log('  tangent space,', round(float(np.mean([x[0] for x in stat])) * 100, 2), '% degenerate, steepness percentiles', np.round(np.mean([x[1] for x in stat], 0), 2)); del Ti, Bc
    rough = R[..., 1]; al = rough ** 2; rough = np.sqrt(np.sqrt(np.minimum(al * al + np.minimum((1 - ln) / ln, .10), 1))); big = ao if ms == res else np.repeat(np.repeat(ao, res // ms, 0), res // ms, 1); occ = np.clip(big[..., 0], 0, 1) ** .85 * (.35 + .65 * np.clip(big[..., 1], 0, 1))
    base = soft(dilate(C[..., :3], m), .5); orm = soft(dilate(np.stack([occ, rough, R[..., 2]], -1), m), .5); nn = unit(dilate(out, ok)); files = {}
    for k, a in (('base', srgb(np.clip(base, 0, 1))), ('orm', orm), ('normal', nn * .5 + .5)): p = os.path.join(work, f'{name}_{k}.png'); png(p, a[::-1]); files[k] = p
    sr = min(res, 1024); k = res // sr; sh = lambda a: a.reshape(sr, k, sr, k, -1).mean((1, 3)); np.savez(os.path.join(work, name + '_small.npz'), base=sh(base).astype(np.float16), orm=sh(orm).astype(np.float16), mask=sh(m[..., None].astype(np.float32))[..., 0] > .3); log('  written, coverage', round(float(m.mean()), 3))
    for o in extra + [O]: bpy.data.objects.remove(o)
    return files

# ------------------------------------------------------------------------------------------------------------ the 1997 look
BLACK = '060408 0c0a0f 17141a 332e34 8a8488 fff4e8'
# colours of the 1997 look, dark to bright, that replace the shared ones for him. No blue in them: moonlight and sky bring enough, and from about .3 of blue on the shader mirrors all of its sky (retro.ts)
RAMPS = dict(dark=BLACK, mail=BLACK, iron='100d0f 28242a 48434a 747076 a8a4a8 ece8ea', leather_black='080607 140e0f 251b1b 3d2e2c 64504a 9c8678', steel='101218 2a2e38 50586a 8690a2 bcc4d0 f4f6fa')
RETRO = dict(steel='dark', gold='gold', iron='iron', lining='leather_black', leather='leather', black='black', trophy='steel')
# where the gold stays. One texel is 8 mm wide: with every border and every drawing he would be a yellow knight with black gaps. So the small lames stay black, tassets and cuisses keep the line along their lower edge, and of the drawings only the suns are left
PLAIN, HEM, SUNS = re.compile(r'(ArmLame|Sabaton|ToeCap|Heel|NeckLame|KneeLame|GreaveLame|Greave\.|Loin|Vert|Metacarpal|Index|Middle|Ring|Pinky|Thumb|Trophy|Rays|Skull|Cheek|Comb|Tail)'), re.compile(r'(Visor|Fauld|Tasset|Cuisse|Vambrace|Back)'), {'Back': .0012, 'KneeSun': -.0010, 'ElbowSun': -.0010, 'PivotSun': 0.0}
def retro_plate(name, parts, low, work, size=256):
    """the atlas of the 1997 look, painted from what every texel is (material, distance to border and drawing, slope) and not guessed from the realistic colours"""
    import retro; retro.RAMP.update({k: retro.hexes(v) for k, v in RAMPS.items()})                          # only here, for Oswald
    z = np.load(os.path.join(work, name + '_small.npz')); base, orm = z['base'].astype(np.float32), z['orm'].astype(np.float32); S = len(base); im = bpy.data.images.load(os.path.join(work, name + '_normal.png')); im.colorspace_settings.name = 'Non-Color'; w, h = im.size; nn = np.empty(w * h * 4, np.float32); im.pixels.foreach_get(nn); bpy.data.images.remove(im); nn = nn.reshape(S, h // S, S, w // S, 4)[..., :3].mean((1, 3)) * 2 - 1
    me = low.data; nl = len(me.loops); u = np.empty(nl * 2, np.float32); me.uv_layers['Atlas'].data.foreach_get('uv', u); vi = np.empty(nl, np.int32); me.loops.foreach_get('vertex_index', vi); vi = vi.reshape(-1, 3); cn = np.empty(nl * 3, np.float32); me.corner_normals.foreach_get('vector', cn); cn = cn.reshape(-1, 3, 3); keep = np.nonzero(~low['dup'])[0]
    T, B = raster(u.reshape(-1, 3, 2)[keep].astype(float), S); ok = T >= 0; t = keep[T[ok]]; b = B[ok]; W = np.stack([1 - b.sum(1), b[:, 0], b[:, 1]], 1); own = low.own[t]
    def full(x, fill=0.0): r = np.full((S, S), fill, np.float32); r[ok] = x; return r
    of = lambda col: np.sum(W * low.A[:, col][vi[t]], 1); up, side = [np.sum(W * cn[t][:, :, k], 1) for k in (2, 0)]; e, draw = of(5), of(12); g, trim = gilded(parts); ids = np.array([retro.cls_id(RETRO[kind_of(d)]) for d in parts])[own]; rule = np.array([0 if PLAIN.match(d['name']) else 1 if HEM.match(d['name']) else 2 for d in parts])[own]; sun = np.array([next((v for k, v in SUNS.items() if d['name'].startswith(k)), 9.0) for d in parts])[own]
    co = np.empty(len(me.vertices) * 3, np.float32); me.vertices.foreach_get('co', co); Q = np.einsum('nk,nkj->nj', W, co.reshape(-1, 3)[vi[t]]); named = lambda rx: np.array([bool(re.match(rx, d['name'])) for d in parts])[own]
    q = Q - next((np.mean(d['V'], 0) for d in parts if d['name'] == 'SunBoss'), np.array([0, 0, 9.0])); star = named('Breast$') & (np.hypot(q[:, 0], q[:, 2]) < .056 + .038 * np.abs(np.cos(6 * np.arctan2(q[:, 0], q[:, 2]))) ** 1.6)      # the drawn rays are too thin, a bold disc with twelve teeth takes their place
    hem = (of(1) < .5) & (of(7) < of(6) + .002); gold = g[own] & (((e < np.maximum(trim[own], .0045)) & (trim[own] > 0) & ((rule == 2) | (rule == 1) & hem)) | (draw > sun) | star); ids[gold] = retro.cls_id('gold'); cls = np.full((S, S), retro.cls_id('dark')); cls[ok] = ids
    z = np.empty(len(me.vertices) * 3, np.float32); me.vertices.foreach_get('co', z); tall = np.sum(W * z[2::3][vi[t]], 1)      # the painted light comes from above and fades towards the floor, so that he is brightest where one should look: helm and chest
    light = full(np.clip((.60 + .38 * up - .10 * np.abs(side)) * (.42 + .58 * smooth(0, 1.05, tall)), 0, 1)); a = np.clip(orm[..., 0], 0, 1); lg = np.log(np.maximum(base @ np.array([.21, .72, .07], np.float32), 2e-3)); fine = np.where(ok, lg - blur(np.where(ok, lg, lg[ok].mean())[..., None], 5, (False, False))[..., 0], 0); fine = np.sign(fine) * np.maximum(np.abs(fine) - .55, 0)
    flat = np.repeat(np.maximum(.10 + .5 * light * (.5 + .5 * a) + .10 * np.clip(fine, -1, 1), .01)[..., None], 3, -1); q = nn[..., 1] - nn[..., 0]; q = np.sign(q) * np.maximum(np.abs(q) - .13, 0) * 1.35; relief = np.stack([0 * q, q, nn[..., 2]], -1)
    img = retro.paint(flat, np.stack([np.clip(.30 + .85 * a, 0, 1), a * 0 + .5, a * 0 + 1], -1), ok.astype(np.float32), size, cls=cls, light=light, edge=full(np.where(gold | ~g[own], .05, e), .05), normal=relief, kind='dark', dither=.10)
    # the light of the eyes lies on the bars in front of them, or nothing would be left of it at 240 lines: at eight metres every eye has to be two pixels wide
    face = named(r'(Visor|Slits)') & (Q[:, 1] < -.06); k = S // len(img)
    for c in json.load(open(os.path.join(HERE, 'eyes.json'))).values():
        dx, dz = (Q[:, 0] - c[0]) * np.sign(c[0]), Q[:, 2] - c[1]; r = np.hypot((dx - .001) / .0225, (dz - .16 * dx) / .0130); fire = full(np.where(face, 1.45 - r, 0)).reshape(len(img), k, len(img), k).max((1, 3)); img = np.where((fire > .45)[..., None], np.array([1.0, .10, .07]), img); img = np.where((fire > 1.02)[..., None], np.array([1.0, .50, .24]), img)
    out = os.path.join(HERE, 'retro'); os.makedirs(out, exist_ok=True); png(os.path.join(out, f'oswald_{name}.png'), img[::-1]); png(os.path.join(out, 'oswald_mail.png'), retro.mail_tile()[::-1]); log('  retro atlas', name)

def eye_textures(emit, base):
    """128 x 64: left the coal (a small orange heart, red body, its rim as bright as the hollow around it), right a ramp for what it lights up, dark on both sides so that small mip maps stay clean"""
    y, x = (np.mgrid[0:64, 0:64] + .5) / 32 - 1; r = np.hypot(x / .94, y / .94)[..., None]; body = .42 + .58 * smooth(1.02, .22, r) ** 1.2; hot = np.exp(-(np.hypot(x * .9, y * 1.35)[..., None] / .31) ** 2); coal = body * np.array([.60, .0034, .0008]) + hot * np.array([.40, .155, .0]); t = np.abs(np.linspace(-1, 1, 64))[None, :, None]; I = np.clip((1 - t) * 1.17 - .13, 0, 1) ** 1.5; ramp = I * np.array([.50, .0028, .0013]) * np.ones((64, 1, 1))      # more green than that and the heart turns yellow, none at all and the tone mapping makes it pink
    png(emit, srgb(np.clip(np.concatenate([coal, ramp], 1), 0, 1))); png(base, np.concatenate([np.ones((64, 64, 3)) * [.20, .015, .010], np.ones((64, 64, 3)) * [.055, .040, .036]], 1))

# ------------------------------------------------------------------------------------------------------------ hidden faces
SWAY = dict(Cloth_Skirt=dict(drag=.42, carry=.56), Cloth_Cape=dict(drag=1.15, bendV=2000, bendH=5200, carryTurn=.75))                      # how the cloth moves (src/characters/cloth.ts, ClothTuning). So the skirt stays under the cape: `node dev/characters.check.mjs layers`
BUDGET = 110000 - 11450                                                                             # triangles of the body, the mace comes on top
def seen_by(low, G, work, few=1, more=None):
    """pixels of every triangle in the picture that shows it largest (see hidden.py). They are kept in work/hidden.pkl as long as armour and clips stay the same.
    few = for a preview: pieces that were filmed before keep their pixels, new ones count as visible, and if nothing is known only every so many moments are filmed. more = folder with clips that are not published yet"""
    import hidden, hashlib
    f = os.path.join(work, 'hidden.pkl'); old = pickle.load(open(f, 'rb')) if os.path.exists(f) else {}; P = G['P'][G['F'][:, 0]]; h = hashlib.md5(open(os.path.join(ROOT, 'public/assets/anims/oswald.glb'), 'rb').read()); spans, k, own = [], 0, []
    for d in low:
        W = d['W'] or {d['bone']: 1.0}; spans.append((k, len(d['V']), W)); k += len(d['V']); me = d['name'].encode() + np.round(d['V'], 3).tobytes() + d['f'].tobytes() + b''.join(b.encode() + np.round(np.asarray(w, np.float32), 2).tobytes() for b, w in sorted(W.items())); h.update(me); own.append(hashlib.md5(me).hexdigest())
    soft = np.array([d['name'].startswith('Cloth_') for d in low])[P]; key = h.hexdigest(); new = dict(key=key); was = old.get('pieces', {}); first = np.searchsorted(P, np.arange(len(low) + 1)); known = [was[d['name']][1] if d['name'] in was and was[d['name']][0] == o else None for d, o in zip(low, own)]
    if few > 1 and old.get('key') != key and sum(x is not None for x in known) > len(low) / 3: log('not filmed,', sum(x is None for x in known), 'new pieces count as visible'); return np.concatenate([np.full(first[i + 1] - first[i], 99) if x is None else x for i, x in enumerate(known)])
    def film(**k): log('filming', int((~soft).sum()), 'triangles', k.get('folder', '')); return hidden.filmed(G['V'], G['F'], spans, work, soft, film={'idle': 1} if few > 9 else {k: max(1, n // few) for k, n in hidden.FILM.items()}, looks=(hidden.LOOKS + hidden.HELD)[::few], **k)[0]
    new['px'] = px = old['px'] if old.get('key') == key and 'px' in old else film()
    if old.get('key') == key: new.update({k: old[k] for k in ('key_more', 'px_more') if k in old})      # once filmed they count until armour or published clips change (--retro needs the same charts)
    if more: h.update(open(os.path.join(more, 'oswald.glb'), 'rb').read()); k = h.hexdigest(); new.get('key_more') == k or new.update(key_more=k, px_more=film(folder=os.path.abspath(more), start=70001, per=72))
    if 'px_more' in new: px = np.maximum(px, new['px_more'])
    pickle.dump(dict(new, pieces={d['name']: (own[i], px[first[i]:first[i + 1]]) for i, d in enumerate(low)}), open(f, 'wb')); log('never seen:', int((px <= 1).sum()), 'of', len(px), 'triangles'); return px

# ------------------------------------------------------------------------------------------------------------ main
def main():
    ap = argparse.ArgumentParser(); [ap.add_argument('--' + k, required=k in ('coarse', 'dense', 'work')) for k in ('coarse', 'dense', 'work', 'out', 'only')]; ap.add_argument('--res', type=int, default=4096); ap.add_argument('--under', type=int, default=2048); ap.add_argument('--spp', type=int, default=4); ap.add_argument('--preview', type=int, default=1); ap.add_argument('--check', action='store_true'); ap.add_argument('--retro', action='store_true', help='only paint the atlases of the 1997 look again'); ap.add_argument('--parts', help='regex: only these pieces, for trying out finishes'); ap.add_argument('--clips'); a = ap.parse_args(sys.argv[sys.argv.index('--') + 1:]); os.makedirs(a.work, exist_ok=True)
    B = Body('oswald'); rig = bpy.data.objects['Rig']; rig.data.pose_position = 'REST'
    for n in ('Body', 'Tights', 'Skirt'): bpy.data.objects[n].hide_render = True
    low, high = load(a.coarse), load(a.dense)
    if a.parts: low, high = [[d for d in q if re.match(a.parts, d['name'])] for q in (low, high)]
    by = {d['name']: d for d in high}; miss = [d['name'] for d in low if d['name'] not in by]; assert not miss and len(low) == len(high), ('sculpt and game mesh differ', miss[:5], len(low), len(high))
    for d in low:                                                                                    # the same charts?
        h = by[d['name']]
        for i in np.unique(d['A'][:, 13]): p, q = d['A'][d['A'][:, 13] == i][:, 10:12], h['A'][h['A'][:, 13] == i][:, 10:12]; e = max(np.abs(p.min(0) - q.min(0)).max(), np.abs(p.max(0) - q.max(0)).max()) if len(q) else 9; e > .004 and log('WARNING chart differs', d['name'], int(i), round(float(e), 4))
    low, tau = reduce(low, seen_by(low, gather(low), a.work, 99 if a.parts else a.preview, a.clips), BUDGET, a.work, log); os.makedirs(os.path.join(a.work, 'low'), exist_ok=True); at_ = 0
    for m, n in ([] if a.parts else [(m, len(load(a.coarse, [m]))) for m in MODS]): pickle.dump(low[at_:at_ + n], open(os.path.join(a.work, 'low', m + '.pkl'), 'wb')); at_ += n                       # what is left of the game mesh, for look.py and clash.py
    Gall = gather(low); keepf = np.ones(len(Gall['F']), bool); objs, man, files, total = [], dict(id='oswald', mode='final', materials={}), {}, 0; only = a.only.split(',') if a.only else None; sets, OWN = {}, {}
    for s in ('plate', 'under', 'mail', 'glow'):
        P = [d for d in low if set_of(d) == s]
        if not P: continue
        G = gather(P); ids = [i for i, d in enumerate(low) if set_of(d) == s]; kf = keepf[np.isin(Gall['P'][Gall['F'][:, 0]], ids)]
        F, N = G['F'][kf], G['N'][kf]; used = np.zeros(len(G['V']), bool); used[F.ravel()] = True; used = np.nonzero(used)[0]; new = np.full(len(G['V']), -1); new[used] = np.arange(len(used)); at = None
        if s in ('plate', 'under'): res = a.res if s == 'plate' else a.under; at = charts(P, G, res, 8 if res > 2048 else 6, kf); uv = at(G['P'], G['A']); assert not np.isnan(uv[used]).any(), 'vertices without a chart'
        else: uv = G['A'][:, 2:4] / (mail.TILE if s == 'mail' else .05)
        o = mesh('Oswald_' + s, G['V'][used], new[F], N, {'Atlas': uv[used]}); skin(o, P, G, used); o['dup'] = G['dup'][kf].tolist() if G['dup'].any() else [False] * len(F); m = bpy.data.materials.new('oswald_' + s + ('_glow_red' if s == 'glow' else '')); m.use_nodes = True; o.data.materials.append(m); o.hide_render = True; objs.append(o); total += len(F); sets[s] = (P, at, o); OWN[s] = G['P'][F[:, 0]], G['A'][used]; log(o.name, len(F), 'triangles', len(used), 'vertices'); np.savez(os.path.join(a.work, f'atlas_{s}.npz'), uv=uv[F].astype(np.float32), part=G['P'][F[:, 0]].astype(np.int16), name=np.array([d['name'] for d in P]))      # which piece lies where, for tint.py
    for d in [d for d in low if set_of(d) == 'cloth']:
        G = gather([d], False); o = mesh(d['name'], G['V'], G['F'], G['N'], {'Atlas': G['A'][:, 2:4]}); skin(o, [d], G, np.arange(len(G['V']))); o['cols'], o['rows'] = d['style']['cols'], d['style']['rows']; [o.__setitem__(k, v) for k, v in SWAY.get(d['name'], {}).items()]; m = bpy.data.materials.new('oswald_' + d['name'].lower()); m.use_nodes = True; o.data.materials.append(m); o.hide_render = True; objs.append(o); total += len(G['F']); sets[d['name']] = (d, None, o)
    log('body', total, 'triangles')
    if a.check:                                                                                       # picture of the charts, and a search for overlaps
        for s in ('plate', 'under'):
            P, at, o = sets[s]; n = 4096; u = np.empty(len(o.data.loops) * 2, np.float32); o.data.uv_layers['Atlas'].data.foreach_get('uv', u); u = u.reshape(-1, 3, 2)[~np.array(o['dup'], bool)].astype(float); T, _ = raster(u, n); e1, e2 = u[:, 1] - u[:, 0], u[:, 2] - u[:, 0]; area = np.abs(e1[:, 0] * e2[:, 1] - e1[:, 1] * e2[:, 0]).sum() / 2; R = np.random.RandomState(3).rand(len(u), 3) * .4; C = np.zeros((n, n, 3)); C[T >= 0] = .3 + R[T[T >= 0]]
            G = gather(P); kf = keepf[np.isin(Gall['P'][Gall['F'][:, 0]], [i for i, d in enumerate(low) if set_of(d) == s])]; own = (G['P'] * 1000 + np.round(G['A'][:, 13]).astype(int))[G['F'][kf][:, 0]][~np.array(o['dup'], bool)]; ids, iv = np.unique(own, return_inverse=True); ar = np.bincount(iv, np.abs(e1[:, 0] * e2[:, 1] - e1[:, 1] * e2[:, 0]) / 2 * n * n); ct = np.bincount(iv[T[T >= 0]], minlength=len(ids)); [log('  overlap', P[i // 1000]['name'], i % 1000, int(x), int(y)) for i, x, y in zip(ids, ar, ct) if x - y > max(.04 * x, 120)]
            png(os.path.join(a.work, f'charts_{s}.png'), C[::-4, ::4]); log(s, 'area of the triangles', round(area, 4), 'covered', round(float((T >= 0).mean()), 4))
        return
    gpu()
    for s in [x for x in ('plate', 'under') if x in sets]:
        P, at, o = sets[s]; f = {k: os.path.join(a.work, f'{s}_{k}.png') for k in ('base', 'orm', 'normal')}
        low_flags = np.array(o['dup'], bool); o.data.uv_layers.active = o.data.uv_layers['Atlas']; wrap = type('L', (), {'data': o.data, 'own': OWN[s][0], 'A': OWN[s][1], 'parts': P, '__contains__': lambda q, k: True, '__getitem__': lambda q, k: low_flags})()
        if not a.retro and ((only is None or s in only) or not all(map(os.path.exists, f.values()))): PD = [by[d['name']] for d in P]; Gd = gather(PD, False); f = paint_set(s, PD, Gd, at, wrap, (a.res if s == 'plate' else a.under) // a.preview, a.spp, a.work, [sets[x][2] for x in ('plate', 'under', 'mail') if x != s and x in sets]); [setattr(sets[x][2], 'hide_render', True) for x in ('plate', 'under', 'mail') if x in sets]
        if not a.parts: retro_plate(s, P, wrap, a.work)
        man['materials'][o.data.materials[0].name] = dict(files=f, alpha=False, extras=dict(chrome=1.0, detail=.15), tile=None, double=True, emissive=1.0)
    if a.retro: return
    man['materials']['oswald_mail'] = dict(files=mail.textures(a.work, 1024), alpha=False, extras=dict(chrome=.8, detail=0.0), tile='mail', double=True, emissive=1.0); e, k = [os.path.join(a.work, f) for f in ('eye_emit.png', 'eye_base.png')]; eye_textures(e, k)
    man['materials']['oswald_glow_glow_red'] = dict(files=dict(base=k, emit=e), alpha=False, extras=dict(chrome=0.0, glow='red', detail=0.0), tile=None, double=True, emissive=3.0)
    for n in [k for k in sets if k.startswith('Cloth_')]:
        f = {k: os.path.join(a.work, f'{n.lower()}_{k}.png') for k in ('base', 'orm', 'normal')}
        if (only is None or 'cloth' in only) or not all(map(os.path.exists, f.values())): f = cloth.garment(n, a.work); log('cloth', n)
        man['materials']['oswald_' + n.lower()] = dict(files=f, alpha=True, extras=dict(chrome=0.0), tile=None, double=True, emissive=1.0)
    for o in objs:
        if 'dup' in o: del o['dup']
        o.data.uv_layers['Atlas'].name = 'UVMap'
    raw = os.path.join(a.work, 'raw.glb'); bpy.ops.object.select_all(action='DESELECT'); rig.hide_set(False); rig.select_set(True)
    for o in objs: o.hide_set(False); o.hide_render = False; o.select_set(True)
    bpy.context.view_layer.objects.active = rig; bpy.ops.export_scene.gltf(filepath=raw, export_format='GLB', use_selection=True, export_animations=False, export_skins=True, export_def_bones=False, export_yup=True, export_extras=True, export_image_format='NONE', export_materials='EXPORT', export_tangents=True, export_all_influences=False, export_influence_nb=4)
    out = os.path.abspath(a.out or os.path.join(a.work, 'oswald.glb')); mf = os.path.join(a.work, 'manifest.json'); json.dump(man, open(mf, 'w'), indent=1); log('geometry exported')
    own, src = os.path.join(a.work, 'mace'), [os.path.join(HERE, 'remace.py'), os.path.join(ROOT, 'art/weapons/export/mace.glb'), os.path.join(ROOT, 'art/weapons/tex/mace_base.png')]; last = os.path.join(own, 'mace_runes_emit.png')
    if not os.path.exists(last) or os.path.getmtime(last) < max(map(os.path.getmtime, src)): import remace; remace.run(own)
    r = subprocess.run([shutil.which('node') or '/opt/homebrew/bin/node', os.path.join(HERE, 'assemble.mjs'), raw, mf, out] + (['--draft'] if a.preview > 1 else []) + (['--mace', own] if os.path.exists(last) else []), capture_output=True, text=True, cwd=ROOT); print(r.stdout, r.stderr[-3000:])
    if r.returncode: raise SystemExit('assemble failed')
    log('DONE', out)
if __name__ == '__main__': main()
