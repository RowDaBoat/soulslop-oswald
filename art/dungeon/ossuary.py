"""Paints the wall of the charnel niche: hundreds of real skulls and long bones from the scans, seen from the front, as one tiling picture with normals and height.

    blender -b --factory-startup --disable-autoexec -P art/dungeon/ossuary.py        -> cache/tex/bonewall_{albedo,normal,orm}.webp, cache/models/bonewall_height.npy
"""
import os, subprocess, sys, time
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE); sys.dont_write_bytecode = True
import bpy, numpy as np
from dg import blend as B, bones as K, charnel as C
from dg.mb import MB, vnormals
from dg.noise import fbm, smooth
V = np.asarray; N_PX = 2048; T0 = time.time(); log = lambda *x: print(f'[{time.time() - T0:6.1f}s]', *x, flush=True)
bpy.ops.wm.read_factory_settings(use_empty=True)
skull = K.Skull(9000, 135); mb = MB('wall', 1); rng = np.random.default_rng(7); tones = []
# the wall is the plane y = 0, seen from -Y. x to the right, z up. Scans look along -Y already
def end(kind, seed):
    """end of a long bone, towards the viewer: 0 the two knuckles of a thigh bone, 1 the ball of the hip with its pit, 2 the head of a shin bone, 3 the head of an upper arm"""
    nu, nv = 30, 20; a = np.linspace(0, 2 * np.pi, nu + 1)[:-1]; t = np.linspace(.012, np.pi * .62, nv); A, Th = np.meshgrid(a, t, indexing='ij'); d = np.stack([np.sin(Th) * np.cos(A), -np.cos(Th), np.sin(Th) * np.sin(A)], -1); X, Y, Z = d[..., 0], d[..., 1], d[..., 2]; r = np.random.default_rng(seed); g = lambda q, w: np.exp(-(q / w) ** 2)
    if kind == 0: s = 1 - g(X, .30) * (.10 + .34 * smooth(-.35, .75, Z)) + .10 * g(np.abs(X) - .72, .3) * (-Z); D = d * s[..., None] * (.044, .034, .031)
    elif kind == 1: s = 1 - .16 * g(np.hypot(X - .12, Z + .15), .20); D = d * s[..., None] * (.0275, .026, .0275)
    elif kind == 2: s = 1 - .13 * (g(np.hypot(X - .45, Z), .34) + g(np.hypot(X + .45, Z), .34)) + .05 * g(np.hypot(X, Z), .16) - .12 * smooth(.2, .9, Z) * np.abs(X); D = d * s[..., None] * (.041, .020, .030)
    else: s = 1 + .16 * g(np.hypot(X - .75, Z - .35), .30) - .10 * g(np.hypot(X - .45, Z - .25), .14); D = d * s[..., None] * (.030, .027, .029)
    D = D + d * (fbm(d.reshape(-1, 3) * 2.1 + seed, seed, 3) * .0022).reshape(nu, nv, 1); lim = np.minimum(1, .017 / np.maximum(np.hypot(D[..., 0], D[..., 2]), 1e-6)); neck = smooth(.42, .62, Th / np.pi)[..., None]; D = D * (1 - neck) + np.stack([D[..., 0] * lim, D[..., 1] + .05 * neck[..., 0] ** 2, D[..., 2] * lim], -1) * neck
    i, j = np.meshgrid(np.arange(nu), np.arange(nv - 1), indexing='ij'); i2 = (i + 1) % nu; F = np.concatenate([np.stack([i * nv + j, i * nv + j + 1, i2 * nv + j + 1], -1).reshape(-1, 3), np.stack([i * nv + j, i2 * nv + j + 1, i2 * nv + j], -1).reshape(-1, 3)]); P = D.reshape(-1, 3); Nn = vnormals(P, F)
    if (Nn * d.reshape(-1, 3)).sum() < 0: F = F[:, ::-1]; Nn = -Nn
    return dict(P=P, UV=K.tile_uv(V([[.62, .30]]) + r.uniform(0, .25, (1, 2)) + P[:, [0, 2]] * 1.4, 'bone', 'skull'), F=F, N=Nn)
ends = [[end(k, 10 * k + s) for s in range(4)] for k in range(4)]
S, Bo = C.rows()
for x, z, yaw, pitch, roll, size, tone in S: skull.put(mb, V([x, .045, z]), yaw=yaw, pitch=pitch, roll=roll, jaw=False, scale=size, rng=rng, tint=(tone, tone, tone))
n_scan = sum(len(i['P']) for i in mb.items)
for x, z, out, kind, turn, size, tone in Bo: K.put(mb, ends[kind][rng.integers(4)], K.ry(turn), V([x, -.030 - out, z]), V([0, 0, 0.0]), size, rng, (tone, tone, tone))
P = np.concatenate([i['P'] for i in mb.items]); off = np.cumsum([0] + [len(i['P']) for i in mb.items]); F = np.concatenate([i['F'] + o for i, o in zip(mb.items, off)]); N = np.concatenate([i['N'] for i in mb.items]); UV = np.concatenate([i['UV'] for i in mb.items]); COL = np.concatenate([i['TINT'] for i in mb.items]); COL = np.c_[COL, np.arange(len(P)) < n_scan]; log(len(S), 'skulls,', len(Bo), 'bone ends,', len(F), 'triangles')
m = bpy.data.materials.new('w'); m.use_nodes = True; nt = m.node_tree; nt.nodes.clear(); nn = nt.nodes.new; out = nn('ShaderNodeOutputMaterial'); em = nn('ShaderNodeEmission'); nt.links.new(em.outputs[0], out.inputs[0])
tx = nn('ShaderNodeTexImage'); tx.image = bpy.data.images.load(os.path.join(HERE, 'cache/tex/bone_albedo.webp')); vc = nn('ShaderNodeVertexColor'); vc.layer_name = 'col'; mul = nn('ShaderNodeMix'); mul.data_type = 'RGBA'; mul.blend_type = 'MULTIPLY'; mul.inputs[0].default_value = 1; nt.links.new(tx.outputs[0], mul.inputs[6]); nt.links.new(vc.outputs[0], mul.inputs[7])
nm = nn('ShaderNodeNormalMap'); nm.uv_map = 'uv'; ti = nn('ShaderNodeTexImage'); ti.image = bpy.data.images.load(os.path.join(HERE, 'cache/tex/bone_normal.webp')); ti.image.colorspace_settings.name = 'Non-Color'; nt.links.new(ti.outputs[0], nm.inputs[1])
en = nn('ShaderNodeVectorMath'); en.operation = 'MULTIPLY_ADD'; en.inputs[1].default_value = en.inputs[2].default_value = (.5, .5, .5); nt.links.new(nm.outputs[0], en.inputs[0])
geo = nn('ShaderNodeNewGeometry')
# bone ends have no scan: spongy bone from noise. The alpha of the vertex colour says which is which
ns = nn('ShaderNodeTexNoise'); ns.inputs['Scale'].default_value = 55; ns.inputs['Detail'].default_value = 5; nt.links.new(geo.outputs['Position'], ns.inputs['Vector']); pt = nn('ShaderNodeTexNoise'); pt.inputs['Scale'].default_value = 330; pt.inputs['Detail'].default_value = 2; nt.links.new(geo.outputs['Position'], pt.inputs['Vector'])
def math(op, a, b=0.0):
    q = nn('ShaderNodeMath'); q.operation = op
    for i_, s_ in enumerate((a, b)):
        if isinstance(s_, (int, float)): q.inputs[i_].default_value = s_
        else: nt.links.new(s_, q.inputs[i_])
    return q.outputs[0]
def mix(f, a, b):
    q = nn('ShaderNodeMix'); q.data_type = 'VECTOR'; nt.links.new(f, q.inputs[0]); nt.links.new(a, q.inputs[4]); nt.links.new(b, q.inputs[5]); return q.outputs[1]
pit = math('MULTIPLY', math('MAXIMUM', math('SUBTRACT', .44, pt.outputs[0]), 0.0), 3.2); tone_ = math('MULTIPLY', math('ADD', .13, math('MULTIPLY', ns.outputs[0], .46)), math('SUBTRACT', 1.0, math('MINIMUM', pit, .62))); sp = nn('ShaderNodeVectorMath'); sp.operation = 'SCALE'; warm = nn('ShaderNodeVectorMath'); warm.operation = 'MULTIPLY'; warm.inputs[1].default_value = (1.10, .98, .74); nt.links.new(vc.outputs[0], warm.inputs[0]); nt.links.new(warm.outputs[0], sp.inputs[0]); nt.links.new(tone_, sp.inputs['Scale']); col = mix(vc.outputs[1], sp.outputs[0], mul.outputs[2])
bp = nn('ShaderNodeBump'); bp.inputs['Distance'].default_value = .0016; bp.inputs['Strength'].default_value = .8; nt.links.new(math('SUBTRACT', math('MULTIPLY', ns.outputs[0], 1.4), pit), bp.inputs['Height']); e2 = nn('ShaderNodeVectorMath'); e2.operation = 'MULTIPLY_ADD'; e2.inputs[1].default_value = e2.inputs[2].default_value = (.5, .5, .5); nt.links.new(bp.outputs[0], e2.inputs[0]); nrm = mix(vc.outputs[1], e2.outputs[0], en.outputs[0])
ao = nn('ShaderNodeAmbientOcclusion'); ao.samples = 8; ao.inputs['Distance'].default_value = .09
o = B.make_mesh('wall', P, F, N, UV, None, COL, m); back = B.make_mesh('back', V([[-3, .10, -3], [6, .10, -3], [6, .10, 6], [-3, .10, 6]]), V([[0, 1, 2], [0, 2, 3]]), None, V([[0, 0]] * 4), None, np.zeros((4, 3)), m)
for i in (-1, 0, 1):
    for j in (-1, 0, 1):
        if i or j: c = bpy.data.objects.new('w', o.data); c.location = (i * C.W, 0, j * C.W); bpy.context.scene.collection.objects.link(c)
sc = bpy.context.scene; B.cycles(64, False, N_PX, N_PX, 1); B.world((0, 0, 0), 0); cam = bpy.data.objects.new('c', bpy.data.cameras.new('c')); sc.collection.objects.link(cam); cam.data.type = 'ORTHO'; cam.data.ortho_scale = C.W; cam.location = (C.W / 2, -3, C.W / 2); cam.rotation_euler = (np.pi / 2, 0, 0); sc.camera = cam
sc.view_settings.view_transform = 'Raw'; sc.render.image_settings.file_format = 'OPEN_EXR'; sc.render.image_settings.color_depth = '32'; tmp = os.path.join(HERE, 'cache/tmp.exr')
def shot(sock, spp):
    nt.links.new(sock, em.inputs[0]); sc.cycles.samples = spp; sc.render.filepath = tmp; bpy.ops.render.render(write_still=True); im = bpy.data.images.load(tmp); im.colorspace_settings.name = 'Non-Color'; x = np.empty(N_PX * N_PX * 4, np.float32); im.pixels.foreach_get(x); bpy.data.images.remove(im); return x.reshape(N_PX, N_PX, 4)[::-1, :, :3].copy()
A = shot(col, 32); log('colour'); Nw = shot(nrm, 32) * 2 - 1; log('normals'); D = -shot(geo.outputs['Position'], 32)[..., 1]; log('height', D.min().round(3), D.max().round(3)); O = shot(ao.outputs['AO'], 40)[..., 0]; log('occlusion', O.mean().round(3)); os.remove(tmp)
# ---- ageing: dirt in every gap, brown and grey stains, dust on what sticks out
y, x = np.mgrid[0:N_PX, 0:N_PX] / N_PX; a2 = lambda f, s, o_=3: fbm(np.c_[(np.cos(x * 2 * np.pi) * f).ravel(), (np.sin(x * 2 * np.pi) * f).ravel(), (np.cos(y * 2 * np.pi) * f + 9.1).ravel()] + np.c_[0 * x.ravel(), 0 * x.ravel(), (np.sin(y * 2 * np.pi) * f).ravel()] * .7, s, o_).reshape(x.shape)
n1, n2 = a2(1.3, 3), a2(4.5, 5); L = A.mean(2, keepdims=True); A = L * V([1.15, 1.0, .72]) * .75 + A * .25; A *= .30 / np.median(A[O > .6].mean(1)) if (O > .6).any() else 1
gap = np.clip(1 - O, 0, 1)[..., None] ** .9; A = A * (1 - gap * .55) * (1 + .22 * n1 + .16 * n2)[..., None]; A = A * (1 - smooth(.05, .7, n2 + .5 * n1)[..., None] * (1 - V([.66, .50, .34]))); deep = smooth(-.01, -.09, D)[..., None]; A = A * (1 - deep) + deep * V([.030, .024, .018]) * (1 + .5 * n2)[..., None]
A = np.clip(A, .004, .8); T = np.stack([Nw[..., 0], Nw[..., 2], -Nw[..., 1]], -1); T[..., 2] = np.maximum(T[..., 2], .12); T /= np.linalg.norm(T, axis=2, keepdims=True); srgb = np.where(A <= .0031308, A * 12.92, 1.055 * A ** (1 / 2.4) - .055)
R = np.clip(.62 + .18 * n2 + .2 * gap[..., 0], .4, 1); orm = np.stack([np.clip(.15 + .85 * O, 0, 1), R, 0 * R], -1)
def save(name, I, q):
    im = bpy.data.images.new(name, N_PX, N_PX, alpha=False, is_data=True); p = np.ones((N_PX, N_PX, 4), np.float32); p[..., :3] = np.clip(I, 0, 1); im.pixels.foreach_set(p[::-1].ravel()); f = os.path.join(HERE, 'cache/tex', name); im.filepath_raw, im.file_format = f + '.png', 'PNG'; im.save(); subprocess.run(['cwebp', '-quiet', '-q', str(q), '-m', '5', '-sharp_yuv', '-resize', '1536', '1536', f + '.png', '-o', f + '.webp'], check=True); os.remove(f + '.png'); log(name, os.path.getsize(f + '.webp') // 1024, 'k')
save('bonewall_albedo', srgb, 84); save('bonewall_normal', T * .5 + .5, 86); save('bonewall_orm', orm, 80)
k = 16; H = D.reshape(N_PX // k, k, N_PX // k, k).transpose(0, 2, 1, 3).reshape(N_PX // k, N_PX // k, -1); H = np.clip(np.quantile(H, .7, axis=2), -.10, .2)[::-1]; np.save(os.path.join(HERE, 'cache/models/bonewall_height.npy'), H.astype(np.float32)); log('height map', H.shape, H.min().round(3), H.max().round(3))      # row 0 = z 0
