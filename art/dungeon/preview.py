"""blender -b ... -P preview.py -- out_prefix view[,view] [--spp 48] [--res 1280x720] [--notex]     stills from the player's camera
   ... --check     counts pixels where one looks through a hole or at the back of a single-sided face. View "random60": 60 random places of the player"""
import sys, os, time, json, math
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE); sys.dont_write_bytecode = True
import bpy, numpy as np; from dg import blend as B, scene as S
V = np.asarray
VIEWS = {'altar': ((0.3, 9.5, 2.0), (0, -8, 2.6)), 'altar2': ((-1.5, -4.5, 1.8), (0, -15, 3.0)), 'entrance': ((1.2, -9.0, 2.0), (0, 14, 2.8)), 'entrance2': ((-1.5, 6.5, 1.7), (0.4, 15, 2.6)), 'east': ((-6.5, 1.0, 1.9), (12, 0.2, 2.4)), 'west': ((6.5, -.5, 1.9), (-12, .4, 2.4)), 'up': ((-2.6, 3.4, 1.7), (1.2, -1.4, 9.5)), 'vault': ((0, 8, 1.7), (0, -6, 7.5)), 'floor': ((-3.6, 3.2, 1.7), (0, -.4, 0)), 'en': ((3.0, 4.0, 1.8), (13, 7.4, 2.0)), 'es': ((3.0, -4.0, 1.8), (13, -7.4, 2.0)), 'wn': ((-3.0, 4.0, 1.8), (-13, 7.4, 2.0)), 'ws': ((-3.0, -4.0, 1.8), (-13, -7.4, 2.0)), 'ne': ((2.5, 6.5, 1.8), (10.5, 14, 2.2)), 'nw': ((-2.5, 6.5, 1.8), (-10.5, 14, 2.2)), 'se': ((2.5, -6.5, 1.8), (10.5, -14, 2.2)), 'sw': ((-2.5, -6.5, 1.8), (-10.5, -14, 2.2)), 'corr': ((0.2, 21.6, 1.75), (0, 4, 2.4)), 'top': ((0, .01, 34), (0, 0, 0)),
         'pier': ((8.6, 5.2, 1.6), (12, 3.4, 1.9)), 'coll': ((8.2, 1.8, 1.7), (13.4, -.4, 1.4)), 'altar3': ((1.2, -10.6, 1.7), (0, -17.5, 2.5)), 'east_n': ((6.5, 7.0, 1.8), (14, 7.0, 1.7)), 'west_n': ((-6.5, 7.0, 1.8), (-14, 7.0, 1.7)), 'west_c': ((-6.5, 0, 1.8), (-14, 0, 1.7)), 'west_s': ((-6.5, -7.0, 1.8), (-14, -7.0, 1.7)), 'east_s': ((6.5, -7.0, 1.8), (14, -7.0, 1.7)), 'low': ((-1.6, 6.8, 1.0), (.4, -6, 1.9))}
a = sys.argv[sys.argv.index('--') + 1:]; opt = lambda k, d: a[a.index(k) + 1] if k in a else d; CHECK = '--check' in a; w, h = map(int, opt('--res', '640x400' if CHECK else '1280x720').split('x')); t = time.time()
bpy.ops.wm.read_factory_settings(use_empty=True); S.load(not CHECK and '--notex' not in a); B.cycles(int(opt('--spp', 4 if CHECK else 48)), not CHECK, w, h, 5); S.lights(amb=float(opt('--amb', .35)), torches=not CHECK, moon=not CHECK)
if CHECK:      # holes: the void is magenta, single-sided faces seen from behind are red, everything else is grey by its angle. Counted below, both should be nothing
    two = {k for k, v in json.load(open(os.path.join(HERE, 'materials.json')))['materials'].items() if v.get('double')}; B.world((1, 0, 1), 1); bpy.context.scene.view_settings.view_transform = 'Raw'; bpy.context.scene.cycles.pixel_filter_type = 'BOX'
    B.make_mesh('sky', V([[-18, -18, 17], [18, -18, 17], [18, 18, 17], [-18, 18, 17]]), V([[0, 2, 1], [0, 3, 2]]), None, V([[0, 0]] * 4), mat=bpy.data.materials.new('sky')).data.materials[0].use_nodes = True      # the game hangs its sky here
    for m in bpy.data.materials:
        if not m.node_tree: continue
        nt = m.node_tree; nt.nodes.clear(); N = nt.nodes.new; g = N('ShaderNodeNewGeometry'); e = N('ShaderNodeEmission'); r = N('ShaderNodeEmission'); r.inputs[0].default_value = (1, 0, 0, 1); mx = N('ShaderNodeMixShader'); d = N('ShaderNodeVectorMath'); d.operation = 'DOT_PRODUCT'; nt.links.new(g.outputs['Normal'], d.inputs[0]); nt.links.new(g.outputs['Incoming'], d.inputs[1]); nt.links.new(d.outputs['Value'], e.inputs[0]); mx.inputs[0].default_value = 0; nt.links.new(e.outputs[0], mx.inputs[1]); nt.links.new(r.outputs[0], mx.inputs[2]); o = N('ShaderNodeOutputMaterial'); nt.links.new(mx.outputs[0], o.inputs[0])
        if m.name.split('.')[0] not in two: nt.links.new(g.outputs['Backfacing'], mx.inputs[0])
views = a[1].split(',')
if views[0].startswith('random'):      # randomN: N places and directions anywhere the player can stand
    rng = np.random.default_rng(5); views = []
    while len(views) < int(a[1][6:]):
        p = rng.uniform((-10.4, -12.2), (10.4, 12.2)); y = rng.uniform(0, 6.283); e = rng.uniform(-.15, .5)
        if abs(p[0]) / 10.4 + abs(p[1]) / 12.2 < 1.62: views.append('/'.join(f'{x:.3f}' for x in (*p, rng.uniform(.5, 2.4), p[0] + math.cos(y), p[1] + math.sin(y), 0)).rsplit('/', 1)[0] + '/PZ'); z = float(views[-1].split('/')[2]); views[-1] = views[-1].replace('PZ', f'{z + e:.3f}')
bpy.context.scene.view_settings.exposure = 0 if CHECK else float(opt('--ev', 1.2)); print('loaded', round(time.time() - t, 1))
tot = np.zeros(2)
for i, v in enumerate(views):      # a name, or x/y/z/tx/ty/tz[/fov] in Blender axes
    q = [float(x) for x in v.split('/')] if '/' in v else None; name = f'v{i}' if q else v
    t = time.time(); c = B.camera(*((q[:3], q[3:6]) if q else VIEWS[v]), q[6] if q and len(q) > 6 else 55, w, h); B.render(f'{a[0]}_{name}.png')
    if CHECK:
        im = bpy.data.images.load(f'{a[0]}_{name}.png'); im.colorspace_settings.name = 'Non-Color'; x = np.empty(w * h * 4, np.float32); im.pixels.foreach_get(x); bpy.data.images.remove(im); x = x.reshape(h, w, 4)[::-1]; q = [(x[..., 0] > .6) & (x[..., 1] < .4) & (x[..., 2] > .6), (x[..., 0] > .6) & (x[..., 1] < .4) & (x[..., 2] < .4)]; n = V([b.sum() for b in q]); tot += n; where = [tuple(int(c) for c in np.argwhere(b)[len(np.argwhere(b)) // 2][::-1]) if b.any() else None for b in q]; print(f'CHECK {name:10s} void {n[0]:6d} {where[0]}  back faces {n[1]:6d} {where[1]}   {v}')
        if not n.any(): os.remove(f'{a[0]}_{name}.png')
    else: print(name, round(time.time() - t, 1), 's')
if CHECK: print('CHECK total', int(tot[0]), 'void,', int(tot[1]), 'back face pixels of', w * h * len(views))
