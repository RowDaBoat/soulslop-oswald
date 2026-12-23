"""Quick looks at the work in progress.

blender -b --factory-startup -P art/oswald/look.py -- IN.blend|IN.glb OUT.png [--cache DIR [--mods helm,torso]] --shots "front@0,1.05,2.3;q@0,1.6,.6" [--light studio|dark|clay|sil] [--res 500x700] [--cols 4]
        [--clip mace_heavy --t 1.2] [--clip mace_heavy:1.2:1.5,circlet:.7] [--anims public/assets/anims/oswald.glb] [--hide REGEX] [--only REGEX] [--persp]
shot = view@centre x, centre z, height in metres[,centre y]. Views: front q ql side sider back bq bql top low lowq lowback, or az:el in degrees (az 0 = front, 90 = his left).
--clip NAME --t 0.5,1.0,...  poses the rig (one column per time, one row per shot), helper bones driven like the runtime does it.
"""
import bpy, sys, os, re, math, tempfile, argparse
import numpy as np
from mathutils import Vector, Quaternion
a = argparse.ArgumentParser(); a.add_argument('src'); a.add_argument('out'); a.add_argument('--shots', default='front@0,1.08,2.35;q@0,1.08,2.35;side@0,1.08,2.35;back@0,1.08,2.35'); a.add_argument('--light', default='studio'); a.add_argument('--res', default='520x760')
a.add_argument('--cols', type=int, default=4); a.add_argument('--clip'); a.add_argument('--t', default='0'); a.add_argument('--anims', default=''); a.add_argument('--hide'); a.add_argument('--only'); a.add_argument('--persp', action='store_true'); a.add_argument('--samples', type=int, default=16); a.add_argument('--exp', type=float, default=0.0); a.add_argument('--cache'); a.add_argument('--mods', default='')
a = a.parse_args(sys.argv[sys.argv.index('--') + 1:])
if a.cache:
    import pickle, glob; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); from forge import Body, to_object, fmat; import bmesh; B = Body('oswald'); bm = bmesh.new(); bm.from_mesh(B.obj.data); bm.verts.ensure_lookup_table(); bmesh.ops.delete(bm, geom=[v for v in bm.verts if B.dom[v.index].startswith('head') and v.co.z > 1.6], context='VERTS'); bm.to_mesh(B.obj.data); bm.free(); B.obj.data.materials.clear(); B.obj.data.materials.append(fmat('mail'))
    for n in ('Tights', 'Skirt'): bpy.data.objects[n].hide_render = True
    for f in sorted(glob.glob(os.path.join(a.cache, '*.pkl'))):
        if a.mods and os.path.basename(f)[:-4] not in a.mods.split(','): continue
        for d in pickle.load(open(f, 'rb')):
            if not (a.hide and re.search(a.hide, d['name'])) and not (a.only and not re.search(a.only, d['name'])): to_object(d)
elif a.src.endswith('.blend'): bpy.ops.wm.open_mainfile(filepath=os.path.abspath(a.src), load_ui=False)
else: bpy.ops.wm.read_factory_settings(use_empty=True); bpy.ops.import_scene.gltf(filepath=os.path.abspath(a.src))
sc = bpy.context.scene; W, H = map(int, a.res.split('x'))
for o in bpy.data.objects:
    if o.type in {'LIGHT', 'CAMERA'}: bpy.data.objects.remove(o); continue
    if o.type == 'MESH' and ((a.hide and re.search(a.hide, o.name)) or (a.only and not re.search(a.only, o.name)) or o.name.startswith('Icosphere')): o.hide_render = True
rig = next(o for o in bpy.data.objects if o.type == 'ARMATURE')
sc.render.resolution_x, sc.render.resolution_y, sc.render.resolution_percentage = W, H, 100; sc.render.image_settings.file_format = 'PNG'; sc.render.film_transparent = False
sc.view_settings.view_transform = 'AgX'; sc.view_settings.exposure = a.exp
clay, sil, dark = a.light == 'clay', a.light == 'sil', a.light == 'dark'
if clay or sil:
    sc.render.engine = 'BLENDER_WORKBENCH'; sh = sc.display.shading; sh.light = 'FLAT' if sil else 'STUDIO'; sh.color_type = 'SINGLE'; sh.single_color = (0, 0, 0) if sil else (.62, .60, .58); sh.show_cavity = not sil; sh.cavity_type = 'BOTH'; sh.show_shadows = clay
    sc.view_settings.view_transform = 'Standard'; w = bpy.data.worlds.new('w'); sc.world = w; w.color = (.55, .57, .6) if sil else (.18, .19, .2); sc.display.render_aa = '8'
else:
    sc.render.engine = 'BLENDER_EEVEE'; sc.eevee.taa_render_samples = a.samples
    try: sc.eevee.use_raytracing = True; sc.eevee.ray_tracing_options.resolution_scale = '2'
    except Exception: pass
    # environment with soft boxes so that metal has something to reflect
    h, wd = 256, 512; el = (np.arange(h) + .5) / h * math.pi - math.pi / 2; az = (np.arange(wd) + .5) / wd * 2 * math.pi - math.pi; AZ, EL = np.meshgrid(az, el); E = np.zeros((h, wd, 4), np.float32); E[..., 3] = 1
    base = (.010, .012, .018) if dark else (.10, .105, .115); E[..., :3] = np.array(base) * (1 + .8 * np.sin(EL))[..., None]
    def box(a0, e0, da, de, col, p): d = ((AZ - math.radians(a0) + math.pi) % (2 * math.pi) - math.pi) / math.radians(da); k = np.exp(-np.abs(d) ** 6 - np.abs((EL - math.radians(e0)) / math.radians(de)) ** 6); E[..., :3] += (k[..., None] * np.array(col) * p).astype(np.float32)
    if dark: box(-140, 20, 22, 28, (1, .55, .22), 1.6); box(55, 38, 26, 22, (.45, .62, 1), .9); box(-40, 8, 14, 20, (1, .5, .2), .35); box(150, 15, 10, 25, (1, .55, .25), .6)
    else: box(-130, 30, 28, 24, (1, .96, .9), 3.0); box(50, 35, 30, 20, (.85, .92, 1), 2.4); box(-20, 60, 40, 14, (1, 1, 1), 1.6); box(-70, 0, 8, 40, (1, 1, 1), .9); box(130, 10, 14, 34, (.9, .95, 1), 1.2)
    im = bpy.data.images.new('env', wd, h, float_buffer=True); im.pixels.foreach_set(E.ravel()); w = bpy.data.worlds.new('w'); sc.world = w; w.use_nodes = True; nt = w.node_tree; bg = next(n for n in nt.nodes if n.type == 'BACKGROUND'); te = nt.nodes.new('ShaderNodeTexEnvironment'); te.image = im
    lp = nt.nodes.new('ShaderNodeLightPath'); mx = nt.nodes.new('ShaderNodeMix'); mx.data_type = 'RGBA'; nt.links.new(lp.outputs['Is Camera Ray'], mx.inputs[0]); nt.links.new(te.outputs[0], mx.inputs[6]); mx.inputs[7].default_value = (.010, .011, .015, 1) if dark else (.16, .165, .18, 1); nt.links.new(mx.outputs[2], bg.inputs[0])
    def sun(n, d, e, c, ang=6): L = bpy.data.lights.new(n, 'SUN'); L.energy, L.color, L.angle = e, c, math.radians(ang); o = bpy.data.objects.new(n, L); sc.collection.objects.link(o); o.rotation_euler = (-Vector(d)).to_track_quat('-Z', 'Y').to_euler()
    if dark: sun('key', (-1, -.75, .75), 3.4, (1, .62, .32)); sun('rim', (.8, .9, .9), 3.2, (.5, .68, 1)); sun('fill', (.6, -1, .1), .25, (.6, .7, 1), 40)
    else: sun('key', (-.9, -1, 1.1), 2.6, (1, .96, .9)); sun('rim', (.9, .8, .9), 2.2, (.85, .92, 1)); sun('fill', (1, -.8, .2), .7, (.9, .94, 1), 30)
cam = bpy.data.objects.new('cam', bpy.data.cameras.new('cam')); sc.collection.objects.link(cam); sc.camera = cam; cam.data.clip_start = .01; cam.data.clip_end = 60
V = {'front': (0, 3), 'q': (-36, 12), 'ql': (36, 12), 'side': (-90, 3), 'sider': (90, 3), 'back': (180, 5), 'bq': (-144, 14), 'bql': (144, 14), 'top': (0, 89), 'low': (0, -28), 'lowq': (-34, -26), 'lowql': (34, -26), 'lowback': (165, -26), 'lowside': (-90, -25)}
SH = []
for s in a.shots.split(';'):
    v, r = s.strip().split('@'); x = [float(q) for q in r.split(',')]; az, el = V[v] if v in V else map(float, v.split(':')); SH.append((az, el, x[0], x[1], x[2], x[3] if len(x) > 3 else -.04))
DRV = [('pauldron', 'upperarm', .55), ('couter', 'lowerarm', .5), ('poleyn', 'calf', .5), ('tasset_f', 'thigh', .6), ('tasset_b', 'thigh', .35)]
def pose(clip, t):
    act = bpy.data.actions.get(clip) or next(x for x in bpy.data.actions if x.name.split('_Rig')[0] == clip or clip in x.name); ad = rig.animation_data or rig.animation_data_create()
    for tr in list(ad.nla_tracks): tr.mute = True
    ad.action = act
    if act.slots: ad.action_slot = act.slots[0]
    f = t * sc.render.fps; sc.frame_set(int(f), subframe=f - int(f)); pb = rig.pose.bones
    for b in pb: b.rotation_mode = 'QUATERNION'
    sc.frame_set(int(f), subframe=f - int(f))
    for h_, d, k in DRV:
        for sd in 'lr': pb[f'{h_}_{sd}'].rotation_quaternion = Quaternion().slerp(pb[f'{d}_{sd}'].rotation_quaternion, k)
    bpy.context.view_layer.update()
times = [None]
if a.clip:
    if a.anims:
        old = set(bpy.data.objects); sc.render.fps = 60; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); import hidden; f_ = os.path.join(tempfile.mkdtemp(), 'anims.glb'); hidden.readable(os.path.abspath(a.anims), f_); bpy.ops.import_scene.gltf(filepath=f_)
        for o in [o for o in bpy.data.objects if o not in old]: bpy.data.objects.remove(o)
    times = [(c, float(x)) for c in a.clip.split(',') for x in a.t.split(',')] if ':' not in a.clip else [(c.split(':')[0], float(x)) for c in a.clip.split(',') for x in c.split(':')[1:]]
tmp = tempfile.mkdtemp(); cells = []
for az, el, cx, cz, h, cy in SH:
    for tm in times:
        c = Vector((cx, cy, cz))
        if tm: pose(*tm); r = rig.pose.bones['pelvis'].matrix @ rig.data.bones['pelvis'].matrix_local.inverted(); q = r @ Vector((0, -.007, 1.02)); c = Vector((q.x + cx, q.y, cz))
        d = Vector((math.sin(math.radians(az)) * math.cos(math.radians(el)), -math.cos(math.radians(az)) * math.cos(math.radians(el)), math.sin(math.radians(el))))
        if a.persp: cam.data.type = 'PERSP'; cam.data.lens_unit = 'FOV'; cam.data.angle = math.radians(38); cam.data.sensor_fit = 'VERTICAL'; dist = h / 2 / math.tan(math.radians(19))
        else: cam.data.type = 'ORTHO'; cam.data.ortho_scale = h * max(1, W / H); dist = 8
        cam.location = c + d * dist; cam.rotation_euler = (-d).to_track_quat('-Z', 'Y').to_euler(); fp = os.path.join(tmp, 'x.png'); sc.render.filepath = fp; bpy.ops.render.render(write_still=True)
        im = bpy.data.images.load(fp); px = np.empty(W * H * 4, np.float32); im.pixels.foreach_get(px); cells.append(px.reshape(H, W, 4)); bpy.data.images.remove(im)
cols = len(times) if a.clip else min(a.cols, len(cells)); rows = [cells[i:i + cols] for i in range(0, len(cells), cols)]; rows[-1] += [np.zeros((H, W, 4), np.float32)] * (cols - len(rows[-1])); G = np.concatenate([np.concatenate(r, 1) for r in rows[::-1]], 0)
im = bpy.data.images.new('sheet', G.shape[1], G.shape[0], alpha=True); im.pixels.foreach_set(G.ravel()); im.filepath_raw = os.path.abspath(a.out); im.file_format = 'PNG'; im.save(); print('WROTE', a.out, G.shape[1], G.shape[0])
