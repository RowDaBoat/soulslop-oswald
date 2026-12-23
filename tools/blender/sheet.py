"""Contact-sheet renderer: look at any model (or animation frames) from several angles in one PNG.

blender -b --factory-startup --disable-autoexec -P tools/blender/sheet.py -- IN OUT.png [options]
  --views front,q,side,back,ql,top   which cameras (default front,q,side,back)
  --res 560                          size of each cell in px (square-ish, height = res*aspect)
  --aspect 1.4                       cell height / width
  --engine eevee|workbench
  --zoom x0,x1,z0,z1                 crop to a fraction of the bounding box (0..1), e.g. 0,1,0.75,1 = head
  --anim NAME --frames 0,10,20       one row per view, one column per frame (names: see printed list)
  --action-from FILE.glb             take the animation from another GLB with the same bone names
  --hide REGEX                       hide objects whose name matches
  --dark                             moody key/rim light instead of the neutral studio
  --stats                            only print stats, no render
"""
import bpy, sys, os, re, math, tempfile, argparse
import numpy as np
from mathutils import Vector

argv = sys.argv[sys.argv.index('--') + 1:]
ap = argparse.ArgumentParser()
ap.add_argument('src'); ap.add_argument('out', nargs='?')
ap.add_argument('--views', default='front,q,side,back'); ap.add_argument('--res', type=int, default=560)
ap.add_argument('--aspect', type=float, default=1.4); ap.add_argument('--engine', default='eevee')
ap.add_argument('--zoom'); ap.add_argument('--anim'); ap.add_argument('--action-from'); ap.add_argument('--frames'); ap.add_argument('--hide')
ap.add_argument('--dark', action='store_true'); ap.add_argument('--stats', action='store_true')
a = ap.parse_args(argv)

ext = os.path.splitext(a.src)[1].lower()
if ext == '.blend':
    bpy.ops.wm.open_mainfile(filepath=a.src, load_ui=False, use_scripts=False)
    for o in list(bpy.data.objects):
        if o.type in {'CAMERA', 'LIGHT'}: bpy.data.objects.remove(o)
else:
    bpy.ops.wm.read_factory_settings(use_empty=True)
    if ext in ('.glb', '.gltf'): bpy.ops.import_scene.gltf(filepath=a.src)
    elif ext == '.fbx': bpy.ops.import_scene.fbx(filepath=a.src)
    elif ext == '.obj': bpy.ops.wm.obj_import(filepath=a.src)
    else: raise SystemExit('unsupported ' + ext)
sc = bpy.context.scene
if a.action_from:
    keep_o, keep_a = set(bpy.data.objects), set(bpy.data.actions)
    bpy.ops.import_scene.gltf(filepath=a.action_from)
    new = [x for x in bpy.data.actions if x not in keep_a]
    for o in [o for o in bpy.data.objects if o not in keep_o]: bpy.data.objects.remove(o)
    for x in list(keep_a): bpy.data.actions.remove(x)
    a.anim = new[0].name
for o in bpy.data.objects:
    if a.hide and re.search(a.hide, o.name): o.hide_render = True
    if o.name.startswith('Icosphere') and o.type == 'MESH' and not o.data.materials: o.hide_render = True
meshes = [o for o in sc.objects if o.type == 'MESH' and not o.hide_render]
dg = bpy.context.evaluated_depsgraph_get()

def bbox():
    lo = np.full(3, 1e9); hi = -lo; tris = 0
    dg.update()
    for o in meshes:
        e = o.evaluated_get(dg); m = e.to_mesh()
        n = len(m.vertices)
        if n:
            c = np.empty(n * 3, np.float32); m.vertices.foreach_get('co', c)
            M = np.array(o.matrix_world); p = c.reshape(-1, 3) @ M[:3, :3].T + M[:3, 3]
            lo = np.minimum(lo, p.min(0)); hi = np.maximum(hi, p.max(0))
        m.calc_loop_triangles(); tris += len(m.loop_triangles); e.to_mesh_clear()
    return lo, hi, tris
lo, hi, tris = bbox()
arms = [o for o in sc.objects if o.type == 'ARMATURE']
print(f'STATS {os.path.basename(a.src)} tris={tris} meshes={len(meshes)} bbox={np.round(hi-lo,3).tolist()} min={np.round(lo,3).tolist()}')
print('  objects', [(o.name, len(o.data.polygons)) for o in meshes][:40])
print('  materials', [m.name for m in bpy.data.materials][:30])
print('  images', [(i.name, *i.size) for i in bpy.data.images if i.size[0]][:30])
print('  bones', [(o.name, len(o.data.bones)) for o in arms], [b.name for o in arms for b in o.data.bones][:90])
print('  actions', [(x.name, tuple(round(v) for v in x.frame_range)) for x in bpy.data.actions][:80])
if a.stats or not a.out: sys.exit(0)

sc.render.engine = 'BLENDER_EEVEE' if a.engine == 'eevee' else 'BLENDER_WORKBENCH'
W, H = a.res, int(a.res * a.aspect)
sc.render.resolution_x, sc.render.resolution_y, sc.render.resolution_percentage = W, H, 100
sc.render.film_transparent = False
sc.view_settings.view_transform = 'AgX'
sc.render.image_settings.file_format = 'PNG'
if a.engine == 'eevee':
    try: sc.eevee.taa_render_samples = 24
    except Exception: pass
    try: sc.eevee.use_raytracing = True
    except Exception: pass
else:
    sc.display.shading.light = 'STUDIO'; sc.display.shading.show_cavity = True; sc.display.shading.color_type = 'MATERIAL'
w = bpy.data.worlds.new('w'); sc.world = w; w.use_nodes = True
bg = next((n for n in w.node_tree.nodes if n.type == 'BACKGROUND'), None) or w.node_tree.nodes.new('ShaderNodeBackground')
bg.inputs[0].default_value = (0.012, 0.014, 0.02, 1) if a.dark else (0.22, 0.23, 0.25, 1)
bg.inputs[1].default_value = 1.0
if a.zoom:
    x0, x1, z0, z1 = map(float, a.zoom.split(','))
    s = hi - lo; l2 = lo.copy(); h2 = hi.copy()
    l2[0], h2[0] = lo[0] + s[0] * x0, lo[0] + s[0] * x1
    l2[2], h2[2] = lo[2] + s[2] * z0, lo[2] + s[2] * z1
    f = (h2[2] - l2[2]) / max(s[2], 1e-6); cy = (lo[1] + hi[1]) / 2
    lo, hi = l2, h2
ctr = Vector(((lo + hi) / 2).tolist()); size = hi - lo
R = float(np.linalg.norm(size)) / 2
def light(name, d, energy, col, sz):
    L = bpy.data.lights.new(name, 'AREA'); L.energy = energy * R * R; L.color = col; L.size = sz * R
    o = bpy.data.objects.new(name, L); sc.collection.objects.link(o)
    o.location = ctr + Vector(d) * R * 3; o.rotation_euler = (ctr - o.location).to_track_quat('-Z', 'Y').to_euler()
if a.dark:
    light('key', (-0.8, -1, 0.9), 160, (1, .72, .42), .7); light('rim', (0.9, 1, 0.8), 260, (.5, .66, 1), .8); light('fill', (1, -0.8, 0.1), 18, (.6, .7, 1), 2)
else:
    light('key', (-0.9, -1.1, 1.0), 150, (1, .96, .9), 1.2); light('rim', (1.0, 1.0, 0.9), 170, (.8, .88, 1), 1.0); light('fill', (1.2, -0.9, 0.2), 45, (.85, .9, 1), 2.4)
cam = bpy.data.objects.new('cam', bpy.data.cameras.new('cam')); sc.collection.objects.link(cam); sc.camera = cam
cam.data.type = 'ORTHO'; cam.data.clip_end = R * 20 + 10; cam.data.clip_start = 0.001
DIR = {'front': (0, -1, .06), 'q': (-.72, -1, .28), 'ql': (.72, -1, .28), 'side': (-1, 0, .05), 'sider': (1, 0, .05), 'back': (0, 1, .1), 'bq': (.72, 1, .3), 'top': (0, -.02, 1), 'low': (-.5, -1, -.25)}
views = a.views.split(',')
frames = [None]
if a.anim:
    act = bpy.data.actions.get(a.anim) or next((x for x in bpy.data.actions if a.anim.lower() in x.name.lower()), None)
    if not act: raise SystemExit('no action ' + a.anim)
    for ar in arms:
        ad = ar.animation_data or ar.animation_data_create()
        for t in list(ad.nla_tracks): t.mute = True
        ad.action = act
        try:
            if act.slots: ad.action_slot = act.slots[0]
        except Exception as e: print('slot', e)
    r = act.frame_range
    frames = [float(x) for x in a.frames.split(',')] if a.frames else list(np.linspace(r[0], r[1], 8))
tmp = tempfile.mkdtemp(); rows = []
for v in views:
    cells = []
    for fi, fr in enumerate(frames):
        if fr is not None: sc.frame_set(int(math.floor(fr)), subframe=fr - math.floor(fr))
        d = Vector(DIR[v]).normalized()
        cam.location = ctr + d * R * 6
        cam.rotation_euler = (-d).to_track_quat('-Z', 'Y').to_euler()
        ext_w = (abs(d.y) * size[0] + abs(d.x) * size[1]) / max(1e-6, math.hypot(d.x, d.y)) if v != 'top' else max(size[0], size[1])
        ext_h = size[2] if v != 'top' else size[1]
        pad = 1.08 if not a.anim else 1.5
        cam.data.ortho_scale = max(ext_w * a.aspect if a.aspect > 1 else ext_w, ext_h if a.aspect >= 1 else ext_h / a.aspect, 1e-4) * pad
        fp = os.path.join(tmp, f'{v}_{fi}.png'); sc.render.filepath = fp
        bpy.ops.render.render(write_still=True)
        im = bpy.data.images.load(fp); px = np.empty(W * H * 4, np.float32); im.pixels.foreach_get(px); cells.append(px.reshape(H, W, 4)); bpy.data.images.remove(im)
    rows.append(cells)
if a.anim: grid = np.concatenate([np.concatenate(r, 1) for r in rows[::-1]], 0)
else: grid = np.concatenate([r[0] for r in rows], 1)
gh, gw = grid.shape[:2]
oi = bpy.data.images.new('sheet', gw, gh, alpha=True); oi.pixels.foreach_set(grid.ravel()); oi.filepath_raw = os.path.abspath(a.out); oi.file_format = 'PNG'; oi.save()
print('WROTE', a.out, gw, gh)
