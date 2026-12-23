"""Light bakes, contract section 5. Needs cache/scene.npz (assemble.py).

    blender -b --factory-startup --disable-autoexec -P art/dungeon/bake.py -- [--size 4096] [--isize 2048] [--spp 64] [--ispp 192] [--rspp 256]
                                                                              [--do direct,indirect,refl] [--out public/assets/env]

lm_direct.webp    R share of all torch light that arrives, G share of the moon, B contact shadow (.4 .. 1)
lm_indirect.hdr   what bounces: torches + moon + the glow of the sky through the openings. Radiance of a white matte surface (Cycles: diffuse, indirect, no colour)
reflection.hdr    the room as seen from the middle of the floor, 1.7 m up
"""
import json
import math
import os
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.dont_write_bytecode = True
import bpy
import numpy as np
from mathutils import Vector
from dg import blend as B, imgs, layout as L, oidn, scene as S
from dg.mb import unit

V = np.asarray
argv = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
opt = lambda key, default: argv[argv.index(key) + 1] if key in argv else default
SIZE, ISIZE = int(opt('--size', 4096)), int(opt('--isize', 2048))
SPP, ISPP, RSPP = int(opt('--spp', 64)), int(opt('--ispp', 192)), int(opt('--rspp', 256))
DO = opt('--do', 'direct,indirect,refl').split(',')
OUT = opt('--out', os.path.join(HERE, '../../public/assets/env'))
CACHE = os.path.join(HERE, 'cache')
os.makedirs(OUT, exist_ok=True)

# the game shows the moon 5.2 times stronger than arena.json says: its bounce is baked at that strength
MOON = dict(strength=16.0, col=(.55, .68, 1.0), angle=1.1)
SKY = (.36, .52, 1.0)      # colour of the night sky seen through the openings
T0 = time.time()
log = lambda *x: print(f'[{time.time() - T0:6.1f}s]', *x, flush=True)


# ------------------------------------------------------------------ scene
def build():
    """two objects with vertex colours as albedo: what is baked, and what only casts shadows"""
    z = np.load(os.path.join(CACHE, 'scene.npz'))
    specs = json.load(open(os.path.join(HERE, 'materials.json')))
    acc, off = {True: [], False: []}, {True: 0, False: 0}
    for k, key in enumerate(z['meta']):
        mat, _region = str(key).split('|')
        if mat in ('env_water', 'env_sky', 'env_flame'):
            continue
        sp = specs['materials'].get(mat, {})
        st = specs['sets'].get(sp.get('tex', ''), {})
        base = V(sp.get('color') or st.get('mean') or (.12, .11, .10)) * (.6 if sp.get('metal') else 1)
        F, BK = z[f'{k}_F'], z[f'{k}_BK']
        for baked in (True, False):
            f = F[BK == baked]
            if len(f) == 0:
                continue
            u, iv = np.unique(f, return_inverse=True)
            acc[baked].append((z[f'{k}_P'][u], iv.reshape(-1, 3) + off[baked], z[f'{k}_N'][u], z[f'{k}_UV1'][u], z[f'{k}_COL'][u] * base))
            off[baked] += len(u)
    m = bpy.data.materials.new('bake')
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    out, dif, col = (nt.nodes.new(n) for n in ('ShaderNodeOutputMaterial', 'ShaderNodeBsdfDiffuse', 'ShaderNodeVertexColor'))
    col.layer_name = 'col'
    nt.links.new(col.outputs[0], dif.inputs[0])
    nt.links.new(dif.outputs[0], out.inputs[0])
    target = nt.nodes.new('ShaderNodeTexImage')
    nt.nodes.active = target
    obs = []
    for baked in (True, False):
        P, F, N, U, K = (np.concatenate(x) for x in zip(*acc[baked]))
        obs.append(B.make_mesh('bake' if baked else 'occ', P, F, N, None, U, K, m))
    log('scene:', len(obs[0].data.polygons), 'triangles baked,', len(obs[1].data.polygons), 'only cast shadows')
    S.lid(m)
    return obs[0], obs[1], m, target, out


# ------------------------------------------------------------------ lights
def windowed(light, rng):
    """the range window of three.js, (1 - (d / range)^4)^2, on top of the inverse square"""
    light.use_nodes = True
    nt = light.node_tree
    emit = next(x for x in nt.nodes if x.type == 'EMISSION')
    ray = nt.nodes.new('ShaderNodeLightPath').outputs['Ray Length']

    def math_(op, a, b, clamp=False):
        n = nt.nodes.new('ShaderNodeMath')
        n.operation, n.use_clamp = op, clamp
        for k, x in enumerate((a, b)):
            if isinstance(x, (int, float)):
                n.inputs[k].default_value = x
            else:
                nt.links.new(x, n.inputs[k])
        return n.outputs[0]
    q = math_('POWER', math_('DIVIDE', ray, float(rng)), 4.0)
    nt.links.new(math_('POWER', math_('SUBTRACT', 1.0, q, True), 2.0), emit.inputs['Strength'])


def lights(split=False):
    """split: torches red, moon green, so that one bake carries both"""
    torches = []
    for i, (p, c, cd, rg, _kind, _g) in enumerate(L.torch_list()):
        o = B.point(p, cd, (1, 0, 0) if split else c, .12, f'torch_{i}')
        windowed(o.data, rg)
        torches.append(o)
    return torches + [B.sun(L.MOON_TARGET + L.unit(L.MOON_TILT) * 20, L.MOON_TARGET, MOON['strength'], (0, 1, 0) if split else MOON['col'], MOON['angle'])]


def area(pos, look, w, h, radiance, col):
    l = bpy.data.lights.new('sky', 'AREA')
    l.shape, l.size, l.size_y = 'RECTANGLE', w, h
    l.energy, l.color = radiance * math.pi * w * h, col
    o = bpy.data.objects.new('sky', l)
    o.location = pos
    o.rotation_euler = (Vector(look) - Vector(pos)).to_track_quat('-Z', 'Y').to_euler()
    bpy.context.scene.collection.objects.link(o)
    return o


def spot(pos, look, cd, cone, col):
    l = bpy.data.lights.new('beam', 'SPOT')
    l.energy, l.color, l.shadow_soft_size, l.spot_size, l.spot_blend = cd * 4 * math.pi, col, .05, math.radians(cone), .2
    o = bpy.data.objects.new('beam', l)
    o.location = pos
    o.rotation_euler = (Vector(look) - Vector(pos)).to_track_quat('-Z', 'Y').to_euler()
    bpy.context.scene.collection.objects.link(o)
    return o


def sky_lights():
    """night sky behind the two windows, above the oculus, the collapsed cell and the corridor"""
    out = []
    for n in ('lancet_w', 'lancet_e'):
        fr = L.bay_frame(L.IDX[n])
        out.append(area(fr(0, 4.4, -.85).reshape(3), fr(0, 3.9, 3).reshape(3), 2.0, 4.6, .55, SKY))
    out.append(area((.9, .3, 12.3), (.6, .2, 0), 4.0, 4.0, 1.6, SKY))
    for name, (t, sill, w, h, n1) in L.SLIT.items():      # windows of the cells: soft sky, and a beam where the moon stands behind them
        fr = L.bay_frame(L.IDX[name])
        out.append(area(fr(t, sill + .12 + h / 2, n1 - L.SLIT_DEEP + .05).reshape(3), fr(t, sill - .4, n1 + 1.5).reshape(3), w, h, 5.0, SKY))
        if name != 'bifora':
            aim = fr(t, sill + .15 + h / 2, n1 - L.SLIT_DEEP * .5).reshape(3)
            out.append(spot(aim + unit(fr.d(-.30, 1.08, -1.0).reshape(3)) * 7.0, aim, 260, 14, MOON['col']))
    fr = L.bay_frame(L.IDX['stair'])
    out.append(area(fr(.35, 6.2, -2.0).reshape(3), fr(.35, 0, -2.0).reshape(3), 1.8, 1.8, 7.0, SKY))
    f = L.stair_slit()      # and through the arrow slit: soft sky, and the moon as a slanting blade of light
    out.append(area(f(0, 1.9, .10).reshape(3), f(0, 1.6, 2).reshape(3), .16, 1.1, 14.0, SKY))
    beam = f(0, 1.87, .11).reshape(3)
    out.append(area(beam, beam + fr.d(.62, -1.72, 2.38).reshape(3), .15, 1.05, 34.0, MOON['col']))
    out[-1].data.spread = math.radians(9)
    fr = L.bay_frame(L.IDX['collapse'])
    out.append(area(fr(.3, 8.2, -3.0).reshape(3), fr(.2, 0, -2.6).reshape(3), 1.8, 1.8, 2.8, SKY))
    fr = L.bay_frame(L.IDX['entrance'])
    out.append(area(fr(0, 7.3, -8.7).reshape(3), fr(0, 1.0, -7.4).reshape(3), 4.0, 1.8, .7, SKY))
    return out


def wipe(obs):
    for o in obs:
        d = o.data
        bpy.data.objects.remove(o)
        bpy.data.lights.remove(d)


# ------------------------------------------------------------------ baking
def bake(o, target, kind, size, spp, **k):
    """-> (h, w, 3) with the top row first, and which texels belong to a surface"""
    im = bpy.data.images.new('b', size, size, float_buffer=True, alpha=False, is_data=True)
    im.pixels.foreach_set(np.full(size * size * 4, -1, np.float32))
    target.image = im
    s = bpy.context.scene
    s.cycles.samples, s.cycles.use_denoising, s.cycles.use_adaptive_sampling = spp, False, False
    bpy.ops.object.select_all(action='DESELECT')
    o.select_set(True)
    bpy.context.view_layer.objects.active = o
    o.data.uv_layers.active = o.data.uv_layers['lm']
    bpy.ops.object.bake(type=kind, margin=0, use_clear=False, target='IMAGE_TEXTURES', **k)
    x = np.empty(size * size * 4, np.float32)
    im.pixels.foreach_get(x)
    bpy.data.images.remove(im)
    x = x.reshape(size, size, 4)[::-1, :, :3].copy()
    covered = x[..., 0] >= 0
    x[~covered] = 0
    return x, covered


def occlusion(ob, m, target, out, size, spp):
    """R: open sky within .45 m, G: within 4 cm (0 = the texel lies inside another stone)"""
    nt = m.node_tree
    old = out.inputs[0].links[0].from_socket
    comb = nt.nodes.new('ShaderNodeCombineColor')
    for k, d in enumerate((.45, .04)):
        n = nt.nodes.new('ShaderNodeAmbientOcclusion')
        n.samples = 8
        n.inputs['Distance'].default_value = d
        nt.links.new(n.outputs['AO'], comb.inputs[k])
    e = nt.nodes.new('ShaderNodeEmission')
    nt.links.new(comb.outputs[0], e.inputs[0])
    nt.links.new(e.outputs[0], out.inputs[0])
    x, _ = bake(ob, target, 'EMIT', size, spp)
    nt.links.new(old, out.inputs[0])
    return x


def png(path, I):
    im = bpy.data.images.new('o', I.shape[1], I.shape[0], alpha=False, is_data=True)
    x = np.ones(I.shape[:2] + (4,), np.float32)
    x[..., :3] = np.clip(I, 0, 1)
    im.pixels.foreach_set(x[::-1].ravel())
    im.filepath_raw, im.file_format = path, 'PNG'
    im.save()
    bpy.data.images.remove(im)


def direct(ob, m, target, out):
    ls = lights(True)
    lit, cov = bake(ob, target, 'DIFFUSE', SIZE, SPP, pass_filter={'DIRECT'})
    log('direct, with shadows. Atlas filled to', round(float(cov.mean()), 3))
    for o in ls:
        o.data.use_shadow = False
    free, _ = bake(ob, target, 'DIFFUSE', SIZE, max(4, SPP // 8), pass_filter={'DIRECT'})
    log('direct, without shadows')
    wipe(ls)
    ao = occlusion(ob, m, target, out, SIZE, max(8, SPP // 3))
    valid = cov & (ao[..., 1] > .04)
    log('occlusion,', round(1 - float(valid.sum() / cov.sum()), 3), 'of the texels are buried')
    np.save(os.path.join(CACHE, 'lm_valid.npy'), valid)
    x = oidn.channels(imgs.fill(np.stack([lit[..., 0], lit[..., 1], ao[..., 0]], -1), valid, 3))
    ao_ = np.clip(x[..., 2], 0, 1)
    k = .02
    R = np.clip((x[..., 0] + k * ao_) / (free[..., 0] + k), 0, 1)
    G = np.clip(x[..., 1] / (free[..., 1] + .05), 0, 1)
    M = np.stack([R, G, .4 + .6 * ao_], -1)      # the bounce light already knows its corners, B only adds contact
    M = imgs.fill(np.where(valid[..., None], M, 0), valid, 5)
    np.save(os.path.join(CACHE, 'lm_direct.npy'), (M * 255 + .5).astype(np.uint8))
    src, f = os.path.join(CACHE, 'lm_direct.png'), os.path.join(OUT, 'lm_direct.webp')
    png(src, M)
    # lossy WebP mixes the channels at every shadow edge (a false moon of up to .5), so nearly lossless: off by 2 of 255 at most, 5 instead of 2 MB
    subprocess.run(['cwebp', '-quiet', '-near_lossless', '60', '-m', '4', src, '-o', f], check=True)
    log('lm_direct.webp', round(os.path.getsize(f) / 1e6, 2), 'MB, mean', M[valid].mean(0).round(3))


def indirect(ob, m, target, out):
    ls = lights()
    fire, cov = bake(ob, target, 'DIFFUSE', ISIZE, ISPP, pass_filter={'INDIRECT'})
    log('bounce of fires and moon')
    wipe(ls)
    ls = sky_lights()
    sky, _ = bake(ob, target, 'DIFFUSE', ISIZE, ISPP // 2, pass_filter={'DIRECT', 'INDIRECT'})
    log('glow of the sky')
    wipe(ls)
    ao = occlusion(ob, m, target, out, ISIZE, 8)
    valid = cov & (ao[..., 1] > .04)
    np.savez(os.path.join(CACHE, 'lm_indirect_raw.npz'), fire=fire.astype(np.float16), sky=sky.astype(np.float16), valid=valid)
    I = np.maximum(oidn.denoise(imgs.fill(fire + sky, valid)), 0)
    I = imgs.fill(np.where(valid[..., None], I, 0), valid, 5)
    n = imgs.write_hdr(os.path.join(OUT, 'lm_indirect.hdr'), I)
    log('lm_indirect.hdr', round(n / 1e6, 2), 'MB, mean', I[valid].mean(0).round(4))


def reflection(ob, oc):
    """equirectangular picture with the real textures. u = .5 looks along +X, like three.js samples it"""
    bpy.data.objects.remove(ob)
    bpy.data.objects.remove(oc)
    S.load(True)
    S.lights(amb=0)
    for o in sky_lights():
        o.visible_camera = False
    w, h = 1024, 512
    B.cycles(RSPP, True, w, h, 5)
    sc = bpy.context.scene
    c = bpy.data.objects.new('pano', bpy.data.cameras.new('pano'))
    sc.collection.objects.link(c)
    c.location = (0, 0, 1.7)
    c.rotation_euler = Vector((1, 0, 0)).to_track_quat('-Z', 'Y').to_euler()
    c.data.type = 'PANO'
    if hasattr(c.data, 'panorama_type'):
        c.data.panorama_type = 'EQUIRECTANGULAR'
    else:
        c.data.cycles.panorama_type = 'EQUIRECTANGULAR'
    sc.camera = c
    sc.render.image_settings.file_format = 'HDR'
    sc.render.filepath = os.path.join(OUT, 'reflection.hdr')
    bpy.ops.render.render(write_still=True)
    log('reflection.hdr', round(os.path.getsize(sc.render.filepath) / 1e6, 2), 'MB')


def main():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    B.cycles(SPP, False, 64, 64, 6)
    sc = bpy.context.scene
    sc.cycles.diffuse_bounces = 5
    sc.cycles.sample_clamp_indirect = 4
    B.world((0, 0, 0), 0)
    ob, oc, m, target, out = build()
    if 'direct' in DO:
        direct(ob, m, target, out)
    if 'indirect' in DO:
        indirect(ob, m, target, out)
    if 'refl' in DO:
        reflection(ob, oc)
    log('BAKED')


main()
