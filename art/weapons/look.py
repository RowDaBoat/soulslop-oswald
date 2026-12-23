"""Preview renderer for props: a sheet of perspective views in one PNG (EEVEE).

blender -b --factory-startup --disable-autoexec -P art/weapons/look.py -- IN.blend|IN.glb OUT.png "view;view;..." [--dark] [--cell 900x500] [--cols 2] [--clay] [--obj Name] [--roll]
view = "yaw,pitch,dist,x,y,z[,fov]"   camera on a sphere round the point (x, y, z) of the prop. yaw 0 looks at the flat (+Z), 90 at the edge (+X), 180 at the back.
The picture's up is the prop's +Y, with "h" appended to the yaw (e.g. 0h) the prop lies on its side, tip to the right.
"""
import bpy, sys, os, math, tempfile, argparse, re
import numpy as np
from mathutils import Vector, Matrix
argv = sys.argv[sys.argv.index('--') + 1:]
ap = argparse.ArgumentParser(); ap.add_argument('src'); ap.add_argument('out'); ap.add_argument('views'); ap.add_argument('--dark', action='store_true'); ap.add_argument('--clay', action='store_true')
ap.add_argument('--cell', default='900x500'); ap.add_argument('--cols', type=int, default=2); ap.add_argument('--samples', type=int, default=32); ap.add_argument('--hide'); ap.add_argument('--exposure', type=float, default=0); a = ap.parse_args(argv)
if a.src.endswith('.blend'): bpy.ops.wm.open_mainfile(filepath=a.src, load_ui=False, use_scripts=False)
else:
    bpy.ops.wm.read_factory_settings(use_empty=True); bpy.ops.import_scene.gltf(filepath=a.src)
    for o in [o for o in bpy.context.scene.objects if o.type == 'MESH']: M = o.matrix_world.copy(); o.parent = None; o.matrix_world = Matrix.Identity(4)
sc = bpy.context.scene
for o in list(bpy.data.objects):
    if o.type in {'CAMERA', 'LIGHT'}: bpy.data.objects.remove(o)
    elif a.hide and re.search(a.hide, o.name): o.hide_render = True
if a.clay:
    m = bpy.data.materials.new('clay'); m.use_nodes = True; b = m.node_tree.nodes['Principled BSDF']; b.inputs['Base Color'].default_value = (.35, .35, .36, 1); b.inputs['Roughness'].default_value = .42; b.inputs['Metallic'].default_value = .0; bpy.context.view_layer.material_override = m
W, H = map(int, a.cell.split('x')); sc.render.engine = 'BLENDER_EEVEE'; sc.render.resolution_x, sc.render.resolution_y, sc.render.resolution_percentage = W, H, 100; sc.view_settings.view_transform = 'AgX'; sc.view_settings.exposure = a.exposure
try: sc.view_settings.look = 'AgX - Medium High Contrast'
except Exception: pass
sc.eevee.taa_render_samples = a.samples
try: sc.eevee.use_raytracing = True; sc.eevee.ray_tracing_options.resolution_scale = '1'
except Exception: pass
w = bpy.data.worlds.new('w'); sc.world = w; w.use_nodes = True; nt = w.node_tree; nt.nodes.clear(); out = nt.nodes.new('ShaderNodeOutputWorld'); bg = nt.nodes.new('ShaderNodeBackground'); nt.links.new(bg.outputs[0], out.inputs[0])
# procedural room: warm and cold soft boxes on a dark gradient, so metal has something to reflect
tc = nt.nodes.new('ShaderNodeTexCoord'); acc = None
def box(d, size, col, strength):
    global acc
    dot = nt.nodes.new('ShaderNodeVectorMath'); dot.operation = 'DOT_PRODUCT'; dot.inputs[1].default_value = Vector(d).normalized(); nt.links.new(tc.outputs['Generated'], dot.inputs[0]); mr = nt.nodes.new('ShaderNodeMapRange'); mr.interpolation_type = 'SMOOTHSTEP'
    mr.inputs['From Min'].default_value = math.cos(math.radians(size * 1.5)); mr.inputs['From Max'].default_value = math.cos(math.radians(size)); nt.links.new(dot.outputs['Value'], mr.inputs['Value']); mx = nt.nodes.new('ShaderNodeVectorMath'); mx.operation = 'SCALE'; mx.inputs[0].default_value = [c * strength for c in col]; nt.links.new(mr.outputs[0], mx.inputs['Scale'])
    if acc is None: acc = mx
    else: ad = nt.nodes.new('ShaderNodeVectorMath'); nt.links.new(acc.outputs[0], ad.inputs[0]); nt.links.new(mx.outputs[0], ad.inputs[1]); acc = ad
if a.dark:
    for d, s, c, k in (((-1, -.5, .35), 9, (1, .5, .2), 9), ((.8, -1, .2), 7, (1, .5, .2), 5), ((.3, .4, 1), 16, (.5, .65, 1), 3.2), ((1, .8, .1), 10, (.5, .65, 1), 1.4), ((0, 0, -1), 60, (.35, .3, .28), .10), ((0, -1, 0), 100, (.4, .5, .7), .06)): box(d, s, c, k)
else:
    for d, s, c, k in (((-1, -.7, .5), 22, (1, .95, .88), 5), ((1, -.4, .2), 16, (.85, .92, 1), 3), ((0, .2, 1), 30, (.9, .95, 1), 2.2), ((0, 0, -1), 60, (.5, .48, .45), .25), ((0, -1, 0), 120, (.6, .62, .66), .32), ((0, 1, 0), 90, (.6, .62, .66), .3)): box(d, s, c, k)
nt.links.new(acc.outputs[0], bg.inputs[0]); lp = nt.nodes.new('ShaderNodeLightPath'); mix = nt.nodes.new('ShaderNodeMixShader'); b2 = nt.nodes.new('ShaderNodeBackground'); b2.inputs[0].default_value = (.010, .012, .016, 1) if a.dark else (.13, .135, .145, 1); nt.links.new(lp.outputs['Is Camera Ray'], mix.inputs[0]); nt.links.new(bg.outputs[0], mix.inputs[1]); nt.links.new(b2.outputs[0], mix.inputs[2]); nt.links.new(mix.outputs[0], out.inputs[0])
cam = bpy.data.objects.new('cam', bpy.data.cameras.new('cam')); sc.collection.objects.link(cam); sc.camera = cam; cam.data.clip_start = .005; rig = []
def light(d, e, col, s, r):
    L = bpy.data.lights.new('l', 'AREA'); L.energy = e; L.color = col; L.size = s; o = bpy.data.objects.new('l', L); sc.collection.objects.link(o); rig.append((o, Vector(d).normalized(), e, r)); return o
if a.dark: light((-1, .9, .9), 5.5, (1, .60, .30), .25, 1.0); light((1, .8, -1.1), 8, (.45, .62, 1), .3, 1.0); light((.9, -.3, 1), .5, (.6, .7, 1), .6, 1.0)
else: light((-1, 1.1, 1.0), 7, (1, .96, .9), .45, 1.0); light((1.0, .9, -1.0), 7, (.8, .88, 1), .4, 1.0); light((1.1, .1, .8), 2, (.85, .9, 1), .8, 1.0)
cells = []; tmp = tempfile.mkdtemp()
for i, v in enumerate(a.views.split(';')):
    p = v.split(','); lying = 'h' in p[0]; yaw, pit = math.radians(float(p[0].replace('h', ''))), math.radians(float(p[1])); dist = float(p[2]); T = Vector(tuple(map(float, p[3:6]))); fov = float(p[6]) if len(p) > 6 else 28
    d = Vector((math.sin(yaw) * math.cos(pit), math.sin(pit), math.cos(yaw) * math.cos(pit)))
    if lying: d = Vector((-math.sin(pit), 0, 0)) + Vector((0, 0, 0)); d = Vector((-math.sin(pit), math.sin(yaw) * math.cos(pit), math.cos(yaw) * math.cos(pit)))
    up = Vector((-1, 0, 0)) if lying else Vector((0, 1, 0)); z = d.normalized(); x = up.cross(z).normalized(); y = z.cross(x); M = Matrix((x, y, z)).transposed()
    cam.matrix_world = Matrix.Translation(T + d * dist) @ M.to_4x4(); cam.data.angle = math.radians(fov)
    for o, q, e, r in rig: w_ = M @ q; o.location = T + w_ * dist * r; o.rotation_euler = (-w_).to_track_quat('-Z', 'Y').to_euler(); o.data.energy = e * dist * dist; o.data.size = .4 * dist
    sc.render.filepath = os.path.join(tmp, f'{i}.png'); bpy.ops.render.render(write_still=True); im = bpy.data.images.load(sc.render.filepath); px = np.empty(W * H * 4, np.float32); im.pixels.foreach_get(px); cells.append(px.reshape(H, W, 4)[::-1])
while len(cells) % a.cols: cells.append(np.zeros_like(cells[0]))
G = np.concatenate([np.concatenate(cells[r:r + a.cols], 1) for r in range(0, len(cells), a.cols)], 0)[::-1]
im = bpy.data.images.new('s', G.shape[1], G.shape[0]); im.pixels.foreach_set(G.ravel()); im.filepath_raw = os.path.abspath(a.out); im.file_format = 'PNG'; im.save(); print('WROTE', a.out, G.shape)
