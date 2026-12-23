"""Look-dev: quick procedural materials, a softbox studio / dungeon light and multi-view contact sheets, all inside one Blender run."""
import bpy, math, os, tempfile
import numpy as np
from mathutils import Vector
from forge import *

def _node(nt, t, **k):
    n = nt.nodes.new(t)
    for a, v in k.items(): setattr(n, a, v)
    return n

def quick_material(n):
    m = bpy.data.materials.get('look_' + n)
    if m: return m
    m = bpy.data.materials.new('look_' + n); m.use_nodes = True; m.use_backface_culling = False; nt = m.node_tree; b = nt.nodes['Principled BSDF']; L = nt.links.new
    spec = {'steel': ((.17, .175, .19), 1, .36), 'brass': ((.42, .29, .13), 1, .38), 'leather': ((.055, .032, .02), 0, .55), 'mail': ((.15, .155, .165), 1, .45), 'cloth': ((.19, .012, .012), 0, .9), 'mantle': ((.19, .012, .012), 0, .9), 'doublet': ((.05, .04, .035), 0, .85), 'black': ((.003, .003, .004), 0, .9), 'glove': ((.045, .028, .02), 0, .6), 'sole': ((.06, .034, .021), 0, .7)}
    col, met, ro = spec.get(n, ((.3, .3, .3), 0, .5)); b.inputs['Metallic'].default_value = met; b.inputs['Roughness'].default_value = ro; b.inputs['Base Color'].default_value = (*col, 1)
    if n in ('steel', 'brass'):
        tc = _node(nt, 'ShaderNodeNewGeometry'); e = _node(nt, 'ShaderNodeAttribute', attribute_name='edge'); cv = _node(nt, 'ShaderNodeAttribute', attribute_name='cvx'); cc = _node(nt, 'ShaderNodeAttribute', attribute_name='ccv')
        ns = _node(nt, 'ShaderNodeTexNoise'); ns.inputs['Scale'].default_value = 38; ns.inputs['Detail'].default_value = 6; n2 = _node(nt, 'ShaderNodeTexNoise'); n2.inputs['Scale'].default_value = 9; n2.inputs['Detail'].default_value = 5
        L(tc.outputs['Position'], ns.inputs['Vector']); L(tc.outputs['Position'], n2.inputs['Vector'])
        def math_(op, a, b_=None, c=None):
            x = _node(nt, 'ShaderNodeMath', operation=op)
            for i, v in enumerate((a, b_, c)):
                if v is None: continue
                if isinstance(v, (int, float)): x.inputs[i].default_value = v
                else: L(v, x.inputs[i])
            return x.outputs[0]
        def mr(v, a, b_, c=0., d=1.):
            x = _node(nt, 'ShaderNodeMapRange', interpolation_type='SMOOTHSTEP'); L(v, x.inputs[0])
            for i, q in enumerate((a, b_, c, d)): x.inputs[i + 1].default_value = q
            return x.outputs[0]
        ed = mr(e.outputs['Fac'], .0035, -.0004); cx = mr(cv.outputs['Fac'], 60, 260); wear = math_('MAXIMUM', math_('MULTIPLY', ed, .8), cx); wear = mr(math_('ADD', wear, math_('MULTIPLY', math_('SUBTRACT', ns.outputs[0], .5), 1.5)), .35, .95); grime = mr(cc.outputs['Fac'], 25, 160)
        mx = _node(nt, 'ShaderNodeMix', data_type='RGBA'); mx.inputs['A'].default_value = (*col, 1); mx.inputs['B'].default_value = (*(min(1, c * 3.0) for c in col), 1); L(wear, mx.inputs['Factor'])
        m2 = _node(nt, 'ShaderNodeMix', data_type='RGBA'); L(mx.outputs['Result'], m2.inputs['A']); m2.inputs['B'].default_value = (.012, .010, .009, 1); L(math_('MULTIPLY', grime, .7), m2.inputs['Factor']); L(m2.outputs['Result'], b.inputs['Base Color'])
        L(math_('ADD', math_('ADD', mr(n2.outputs[0], .3, .7, .24, .46), math_('MULTIPLY', math_('SUBTRACT', ns.outputs[0], .5), .22)), math_('MULTIPLY', wear, -.06)), b.inputs['Roughness'])
        bm = _node(nt, 'ShaderNodeBump'); bm.inputs['Strength'].default_value = .10; bm.inputs['Distance'].default_value = .004; L(n2.outputs[0], bm.inputs['Height']); L(bm.outputs[0], b.inputs['Normal'])
    return m

def show(parts=None, tol=.00022, by=('mat',), rivs=True):
    """builds preview meshes (dense) for all parts, one object per material"""
    parts = PARTS if parts is None else parts; G = {}; n = 0; objs = []
    for p in parts: G.setdefault(p.mat, []).append((p, *select(p, tol, True)))
    for k, it in G.items(): o, _ = join(it, 'P_' + k, quick_material(k)); n += count([(r, c) for _, r, c in it]); objs.append(o)
    if rivs and RIVETS: objs += rivet_mesh()
    return objs, n

def show_low(parts, thin):
    """the game mesh of these parts: thin = finish.lean of each of them"""
    G = {}; n = 0; objs = []
    for p, q in zip(parts, thin): G.setdefault(p.mat, []).append((p, q))
    for k, it in G.items():
        V, N, F, bl, base = [], [], [], [], 0
        for p, q in it: v, nn, _, f, _ = mesh_of(p, q[0], q[1], True); f = q[2][f]; f = f[np.linalg.norm(np.cross(v[f[:, 1]] - v[f[:, 0]], v[f[:, 2]] - v[f[:, 0]]), axis=1) > 1e-11]; V.append(v); N.append(nn); F.append(f + base); base += len(v); n += len(f)
        V, N, F = np.concatenate(V), np.concatenate(N), np.concatenate(F); me = fast_mesh('L_' + k, V, F, N, {'UVMap': np.zeros((len(V), 2))}, {'edge': np.full(len(V), .02), 'cvx': np.zeros(len(V)), 'ccv': np.zeros(len(V))}); o = bpy.data.objects.new('L_' + k, me); bpy.context.scene.collection.objects.link(o); me.materials.append(quick_material(k)); objs.append(o)
    if RIVETS: objs += rivet_mesh(8, 2)
    return objs, n

def rivet_mesh(seg=10, rings=3):
    U = rivet_part(seg, rings); nt, ns = U.shape[:2]; idx = np.arange(nt * ns).reshape(nt, ns); q = np.stack([idx[:-1, :-1], idx[1:, :-1], idx[1:, 1:], idx[:-1, 1:]], -1).reshape(-1, 4); G = {}
    for c, n, b, r, h, m in RIVETS:
        t = unit(np.cross(n, [.31, .77, .55])); s = np.cross(n, t); G.setdefault(m, []).append((c - n * .0004 + (t * U[..., :1] * r + s * U[..., 1:2] * r + n * U[..., 2:] * r * h).reshape(-1, 3), b))
    out = []
    for m, L in G.items():
        me = bpy.data.meshes.new('rivets_' + m); V = np.concatenate([v for v, _ in L]); F = np.concatenate([q + i * nt * ns for i in range(len(L))]); me.from_pydata(V.tolist(), [], F.tolist()); me.update(); me.shade_smooth()
        for k, v in (('edge', .003), ('cvx', 120.), ('ccv', 0.)): me.attributes.new(k, 'FLOAT', 'POINT').data.foreach_set('value', np.full(len(V), v, np.float32))
        o = bpy.data.objects.new(me.name, me); bpy.context.scene.collection.objects.link(o); me.materials.append(quick_material(m)); W = {}
        for i, (_, b) in enumerate(L): W.setdefault(b if isinstance(b, str) else max(b, key=b.get), []).extend(range(i * nt * ns, (i + 1) * nt * ns))
        for b, ids in W.items(): o.vertex_groups.new(name=b).add(ids, 1., 'REPLACE')
        md = o.modifiers.new('Armature', 'ARMATURE'); md.object = bpy.data.objects['Rig']; o.parent = bpy.data.objects['Rig']; out.append(o)
    return out

def environment(kind='studio'):
    H, W = 256, 512; v, u = np.meshgrid((np.arange(H) + .5) / H, (np.arange(W) + .5) / W, indexing='ij'); az = (u - .5) * 360; el = (v - .5) * 180; I = np.zeros((H, W, 4), np.float32); I[..., 3] = 1
    def box(a, e, wa, we, col, soft=.35):
        d = np.maximum(np.abs((az - a + 180) % 360 - 180) / wa, np.abs(el - e) / we); I[..., :3] += (1 - smooth(1 - soft, 1, d))[..., None] * np.array(col)
    # blender equirect: u=.5 looks along -Y?  az 0 = +X ... calibrated below: front (-Y) is az = -90
    F = -90
    if kind == 'studio':
        I[..., :3] += (.10 + .16 * smooth(-60, 80, el))[..., None] * np.array([.9, .97, 1.08]); box(F - 48, 38, 34, 26, (5.5, 5.2, 4.8)); box(F + 62, 22, 14, 44, (2.6, 2.9, 3.4)); box(F + 180 - 50, 34, 26, 24, (3.2, 3.5, 4.1)); box(F + 180 + 40, 24, 14, 40, (2.4, 2.4, 2.4)); box(F, 80, 180, 8, (1.6, 1.6, 1.7))
    else:
        I[..., :3] += (.010 + .018 * smooth(-60, 80, el))[..., None] * np.array([.7, .85, 1.2]); box(F - 58, 12, 9, 13, (30, 13, 4.2), .7); box(F + 95, 14, 6, 9, (16, 7, 2.2), .7); box(F + 180 - 28, 62, 26, 16, (3.2, 4.2, 6.2), .8); box(F + 180 + 70, 10, 6, 9, (10, 4.5, 1.5), .7)
    im = bpy.data.images.new('env_' + kind, W, H, float_buffer=True); im.pixels.foreach_set(I.ravel()); im.pack(); w = bpy.data.worlds.new(kind); bpy.context.scene.world = w; w.use_nodes = True; nt = w.node_tree; bg = nt.nodes['Background'] if 'Background' in nt.nodes else nt.nodes.new('ShaderNodeBackground')
    t = nt.nodes.new('ShaderNodeTexEnvironment'); t.image = im; lp = nt.nodes.new('ShaderNodeLightPath'); mx = nt.nodes.new('ShaderNodeMix'); mx.data_type = 'RGBA'; nt.links.new(lp.outputs['Is Camera Ray'], mx.inputs['Factor']); nt.links.new(t.outputs[0], mx.inputs['A']); mx.inputs['B'].default_value = (.12, .125, .135, 1) if kind == 'studio' else (.006, .007, .010, 1); nt.links.new(mx.outputs['Result'], bg.inputs[0])
    try: w.probe_resolution = '1024'
    except Exception: pass

VIEW = {'front': (0, -1, .08), 'q': (-.62, -1, .22), 'ql': (.62, -1, .22), 'side': (-1, 0, .06), 'sidel': (1, 0, .06), 'back': (0, 1, .12), 'bq': (.72, 1, .32), 'bqr': (-.72, 1, .32), 'top': (0, -.25, 1), 'low': (-.5, -1, -.3), 'game': (.12, 1, .34)}
def render(out, views, size=(560, 760), kind='studio', key=True, samples=16, lens=70, cols=None):
    """views: list of (pose, view name or direction x:y:z towards the camera, centre, height of the framed area in metres)"""
    sc = bpy.context.scene; sc.render.engine = 'BLENDER_EEVEE'; W, H = size; sc.render.resolution_x, sc.render.resolution_y, sc.render.resolution_percentage = W, H, 100; sc.view_settings.view_transform = 'AgX'; sc.render.image_settings.file_format = 'PNG'
    try: sc.view_settings.look = 'AgX - Medium High Contrast'
    except Exception: pass
    sc.eevee.taa_render_samples = samples
    try: sc.eevee.use_raytracing = True; sc.eevee.ray_tracing_options.resolution_scale = '2'
    except Exception: pass
    environment(kind)
    for o in [o for o in bpy.data.objects if o.type in ('LIGHT', 'CAMERA')]: bpy.data.objects.remove(o)
    def light(name, loc, e, col, sz): L = bpy.data.lights.new(name, 'AREA'); L.energy, L.color, L.size = e, col, sz; o = bpy.data.objects.new(name, L); sc.collection.objects.link(o); o.location = loc; o.rotation_euler = (Vector((0, 0, 1.1)) - o.location).to_track_quat('-Z', 'Y').to_euler()
    if key:
        if kind == 'studio': light('key', (-1.8, -2.4, 3.0), 110, (1, .95, .88), 1.0); light('rim', (1.9, 2.4, 2.7), 120, (.82, .9, 1), .9)
        else: light('key', (-2.2, -1.9, 2.0), 130, (1, .52, .2), .35); light('rim', (1.1, 2.2, 3.6), 170, (.55, .72, 1), .5); light('r2', (2.6, -.4, 1.9), 40, (1, .5, .2), .3)
    cam = bpy.data.objects.new('cam', bpy.data.cameras.new('cam')); sc.collection.objects.link(cam); sc.camera = cam; cam.data.lens = lens; cam.data.sensor_fit = 'VERTICAL'; cam.data.sensor_height = 24; cam.data.clip_start = .01; tmp = tempfile.mkdtemp(); C = []
    for i, (w, v, c, h) in enumerate(views):
        for o in bpy.data.objects:
            if 'pose' in o: o.hide_render = o['pose'] != w
        d = Vector(VIEW.get(v) or tuple(map(float, v.split(':'))) if isinstance(v, str) else v).normalized(); c = Vector(c); cam.location = c + d * (h / 2 / math.tan(math.atan(12 / lens))); cam.rotation_euler = (-d).to_track_quat('-Z', 'Y').to_euler(); fp = os.path.join(tmp, f'{i}.png'); sc.render.filepath = fp; bpy.ops.render.render(write_still=True)
        im = bpy.data.images.load(fp); px = np.empty(W * H * 4, np.float32); im.pixels.foreach_get(px); C.append(px.reshape(H, W, 4)); bpy.data.images.remove(im); os.remove(fp)
    os.rmdir(tmp); cols = cols or len(C); rows = [np.concatenate(C[i:i + cols] + [np.zeros_like(C[0])] * (cols - len(C[i:i + cols])), 1) for i in range(0, len(C), cols)]; g = np.concatenate(rows[::-1], 0); im = bpy.data.images.new('sheet', g.shape[1], g.shape[0], alpha=False); im.pixels.foreach_set(g.ravel()); im.filepath_raw = os.path.abspath(out); im.file_format = 'PNG'; im.save(); print('WROTE', out, g.shape[1], g.shape[0])
