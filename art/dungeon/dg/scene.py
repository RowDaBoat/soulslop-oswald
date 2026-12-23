"""scene.npz -> Blender with textured materials, the torches, the moon."""
import bpy, os, json, math
import numpy as np
V = np.asarray
from . import blend as B, layout as L
HERE = B.HERE; TEX = os.path.join(HERE, 'cache/tex')
def img(name, data=False):
    f = os.path.join(TEX, name + '.webp')
    if not os.path.exists(f): return None
    i = bpy.data.images.load(f, check_existing=True)
    if data: i.colorspace_settings.name = 'Non-Color'
    return i
def material(name, spec, textured=True):
    m = bpy.data.materials.new(name); m.use_nodes = True; nt = m.node_tree; nt.nodes.clear(); N = nt.nodes.new; Ln = nt.links.new; out = N('ShaderNodeOutputMaterial'); b = N('ShaderNodeBsdfPrincipled'); Ln(b.outputs[0], out.inputs[0]); vc = N('ShaderNodeVertexColor'); vc.layer_name = 'col'; tex = spec.get('tex'); b.inputs['Roughness'].default_value = spec.get('rough', .85); b.inputs['Metallic'].default_value = spec.get('metal', 0)
    a = img(tex + '_albedo') if tex and textured else None; mix = N('ShaderNodeMix'); mix.data_type = 'RGBA'; mix.blend_type = 'MULTIPLY'; mix.inputs[0].default_value = 1
    if a:
        t = N('ShaderNodeTexImage'); t.image = a; Ln(t.outputs[0], mix.inputs[6]); o = N('ShaderNodeTexImage'); o.image = img(tex + '_orm', True); sp = N('ShaderNodeSeparateColor'); Ln(o.outputs[0], sp.inputs[0]); Ln(sp.outputs[1], b.inputs['Roughness']);
        if spec.get('metal'): Ln(sp.outputs[2], b.inputs['Metallic'])
        nm = N('ShaderNodeNormalMap'); nm.uv_map = 'uv'; nm.inputs[0].default_value = spec.get('normal', 1.0); n = N('ShaderNodeTexImage'); n.image = img(tex + '_normal', True); Ln(n.outputs[0], nm.inputs[1]); Ln(nm.outputs[0], b.inputs['Normal'])
    else: mix.inputs[6].default_value = (*(spec.get('color') or (.25, .25, .25)), 1)
    Ln(vc.outputs[0], mix.inputs[7]); Ln(mix.outputs[2], b.inputs['Base Color'])
    if 'emissive' in spec:
        b.inputs['Emission Color'].default_value = (*spec['emissive'], 1); b.inputs['Emission Strength'].default_value = spec.get('emissiveStrength', 1)
        if spec.get('emit') and textured: e = N('ShaderNodeTexImage'); e.image = img(tex + '_emit'); Ln(e.outputs[0], b.inputs['Emission Color'])
    if spec.get('mask') and a: Ln(t.outputs[1], b.inputs['Alpha'])
    if spec.get('alpha', 1) < 1: b.inputs['Alpha'].default_value = spec['alpha']
    return m
def load(textured=True, only=None):
    z = np.load(os.path.join(HERE, 'cache/scene.npz')); specs = json.load(open(os.path.join(HERE, 'materials.json')))['materials']; mats = {}; obs = []
    for k, key in enumerate(z['meta']):
        mat, region = str(key).split('|')
        if only and not only(mat, region): continue
        if mat not in mats: mats[mat] = material(mat, specs.get(mat, {}), textured)
        o = B.make_mesh(f'{mat}|{region}', z[f'{k}_P'], z[f'{k}_F'], z[f'{k}_N'], z[f'{k}_UV'], z[f'{k}_UV1'], z[f'{k}_COL'], mats[mat]); obs.append(o)
    return obs
def lid(m):
    """keeps the moon from leaking in between the single-sided shells. Open above the oculus, the collapsed cell and the corridor shaft"""
    z = 12.7
    x, y = np.meshgrid(np.arange(-20, 24, .2), np.arange(-24, 30, .2), indexing='ij')
    d = V(L.MOON_TILT)
    shift = lambda h: (z - h) * d[:2]
    s1, s2, s3 = shift(11.75), shift(5.6), shift(7.5)
    qx, qy = x + .1, y + .1
    c = L.bay_frame(L.IDX['collapse'])(.3, 0, -3.0).reshape(3)
    hole = np.hypot(qx - .9 - s1[0], qy - .3 - s1[1]) < 3.6
    hole |= np.hypot(qx - c[0] - s2[0], qy - c[1] - s2[1]) < 2.2
    hole |= (np.abs(qx - s3[0]) < 2.3) & (np.abs(qy - 23.0 - s3[1]) < 1.3)
    i, j = np.nonzero(~hole[:-1, :-1])
    w = x.shape[1]
    at = lambda i, j: i * w + j
    F = np.concatenate([np.stack([at(i, j), at(i + 1, j), at(i + 1, j + 1)], 1), np.stack([at(i, j), at(i + 1, j + 1), at(i, j + 1)], 1)])
    return B.make_mesh('lid', np.stack([x, y, 0 * x + z], -1).reshape(-1, 3), F, mat=m)
def lights(moon=True, torches=True, flames=True, amb=.35):
    if torches:
        for i, (p, c, cd, rg, kind, g) in enumerate(L.torch_list()):
            B.point(p, cd, c, .12, f'torch_{i}')
            if flames:
                me = bpy.data.meshes.new('fl'); import bmesh; bm = bmesh.new(); bmesh.ops.create_icosphere(bm, subdivisions=2, radius=.07); bm.to_mesh(me); bm.free(); o = bpy.data.objects.new('flame', me); o.location = p; o.scale = (1, 1, 2.2); o.visible_diffuse = o.visible_shadow = False; m = bpy.data.materials.get('flame') or bpy.data.materials.new('flame'); m.use_nodes = True; m.node_tree.nodes.clear(); e = m.node_tree.nodes.new('ShaderNodeEmission'); e.inputs[0].default_value = (1, .45, .12, 1); e.inputs[1].default_value = 60; ot = m.node_tree.nodes.new('ShaderNodeOutputMaterial'); m.node_tree.links.new(e.outputs[0], ot.inputs[0]); me.materials.append(m); bpy.context.scene.collection.objects.link(o)
    if moon:
        m = bpy.data.materials.new('lid'); o = lid(m); o.visible_camera = o.visible_diffuse = o.visible_glossy = False
        B.sun(L.MOON_TARGET + L.unit(L.MOON_TILT) * 17, L.MOON_TARGET, 16.0, (.55, .68, 1.0), 1.0)      # as strong as in the game
    B.world((.010, .015, .026), amb)
