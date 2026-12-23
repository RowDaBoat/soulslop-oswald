"""npz parts -> Blender objects, preview materials, lights, cameras, Cycles on Metal."""
import bpy, os, json, math
import numpy as np
from mathutils import Vector, Matrix
HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); CACHE = os.path.join(HERE, 'cache')

def load_part(path):
    z = np.load(path); out = []
    for k, key in enumerate(z['meta']):
        mat, region, fl = str(key).split('|'); out.append(dict(mat=mat, region=region, FL=int(fl), **{a: z[f'{k}_{a}'] for a in ('P', 'N', 'UV', 'LM', 'CH', 'TINT', 'CAV', 'EDGE', 'F', 'BK')}))
    return out, z['charts']

def make_mesh(name, P, F, N=None, UV=None, UV1=None, COL=None, mat=None):
    me = bpy.data.meshes.new(name); n, m = len(P), len(F); me.vertices.add(n); me.vertices.foreach_set('co', np.asarray(P, np.float32).ravel())
    me.loops.add(m * 3); me.loops.foreach_set('vertex_index', np.asarray(F, np.int32).ravel()); me.polygons.add(m)
    me.polygons.foreach_set('loop_start', np.arange(0, m * 3, 3, dtype=np.int32)); me.polygons.foreach_set('loop_total', np.full(m, 3, np.int32)); me.polygons.foreach_set('use_smooth', np.ones(m, bool))
    L = np.asarray(F).ravel()
    for nm, U in (('uv', UV), ('lm', UV1)):
        if U is not None: l = me.uv_layers.new(name=nm); l.data.foreach_set('uv', np.asarray(U, np.float32)[L].ravel())
    if COL is not None:
        c = me.color_attributes.new('col', 'FLOAT_COLOR', 'POINT'); a = np.ones((n, 4), np.float32); a[:, :COL.shape[1]] = COL; c.data.foreach_set('color', a.ravel())
    me.update(calc_edges=True); me.validate(verbose=False, clean_customdata=False)
    if N is not None and len(me.vertices) == n: me.normals_split_custom_set_from_vertices(np.asarray(N, np.float32))
    if mat: me.materials.append(mat)
    o = bpy.data.objects.new(name, me); bpy.context.scene.collection.objects.link(o); return o

def cycles(samples=64, denoise=True, w=1280, h=720, bounces=6):
    sc = bpy.context.scene; sc.render.engine = 'CYCLES'; p = bpy.context.preferences.addons['cycles'].preferences; p.compute_device_type = 'METAL'; p.get_devices()
    for d in p.devices: d.use = d.type == 'METAL'
    c = sc.cycles; c.device = 'GPU'; c.samples = samples; c.use_adaptive_sampling = True; c.adaptive_threshold = .02; c.use_denoising = denoise; c.max_bounces = bounces; c.diffuse_bounces = min(bounces, 5); c.glossy_bounces = 2; c.transparent_max_bounces = 4
    c.sample_clamp_indirect = 8; c.caustics_reflective = c.caustics_refractive = False; sc.render.use_persistent_data = True
    try: c.denoiser = 'OPENIMAGEDENOISE'; c.denoising_use_gpu = True
    except Exception: pass
    sc.render.resolution_x, sc.render.resolution_y, sc.render.resolution_percentage = w, h, 100; sc.view_settings.view_transform = 'AgX'; sc.render.image_settings.file_format = 'PNG'

def world(col=(.01, .013, .02), strength=1.0):
    w = bpy.data.worlds.new('w'); bpy.context.scene.world = w; w.use_nodes = True; bg = next((n for n in w.node_tree.nodes if n.type == 'BACKGROUND'), None) or w.node_tree.nodes.new('ShaderNodeBackground')
    bg.inputs[0].default_value = (*col, 1); bg.inputs[1].default_value = strength; return w

def camera(eye, at, fov=55, w=1280, h=720):
    c = bpy.data.objects.new('cam', bpy.data.cameras.new('cam')); bpy.context.scene.collection.objects.link(c); c.location = eye; c.rotation_euler = (Vector(at) - Vector(eye)).to_track_quat('-Z', 'Y').to_euler()
    c.data.sensor_fit = 'VERTICAL'; c.data.angle_y = math.radians(fov); c.data.clip_start = .03; c.data.clip_end = 300; bpy.context.scene.camera = c; return c

def point(pos, cd, col, r=.12, name='torch'):
    l = bpy.data.lights.new(name, 'POINT'); l.energy = cd * 4 * math.pi; l.color = col; l.shadow_soft_size = r; o = bpy.data.objects.new(name, l); o.location = pos; bpy.context.scene.collection.objects.link(o); return o

def sun(pos, target, strength, col, angle=1.2):
    l = bpy.data.lights.new('moon', 'SUN'); l.energy = strength; l.color = col; l.angle = math.radians(angle); o = bpy.data.objects.new('moon', l); o.location = pos; o.rotation_euler = (Vector(target) - Vector(pos)).to_track_quat('-Z', 'Y').to_euler(); bpy.context.scene.collection.objects.link(o); return o

def render(path):
    bpy.context.scene.render.filepath = path; bpy.ops.render.render(write_still=True); print('RENDER', path)
