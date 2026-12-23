"""Builds the shared rigged base bodies from the CC0 MakeHuman mesh.

blender -b --factory-startup -P art/base/build_base.py -- knight|oswald
 -> art/base/<name>_base.blend   (objects: Rig, Body, Tights, Skirt)   Z up, facing -Y, metres, feet on z=0

Both characters share ONE skeleton layout (UE-style names, same as the CC0 clip library) and are authored at human
scale. Oswald is scaled x2 at runtime. Rest pose = MakeHuman A-pose.
"""
import bpy, json, os, sys, math
import numpy as np
from mathutils import Vector, Matrix

HERE = os.path.dirname(os.path.abspath(__file__)); SRC = os.path.join(HERE, 'src')
who = sys.argv[sys.argv.index('--') + 1]
SPEC = {
    # targets: MakeHuman morphs and weights, height: barefoot body height in metres
    'knight': dict(height=1.80, targets={
        'caucasian-male-young': 1.0, 'universal-male-young-averagemuscle-averageweight': .35, 'universal-male-young-maxmuscle-averageweight': .65,
        'male-young-averagemuscle-averageweight-idealproportions': .25, 'male-young-maxmuscle-averageweight-idealproportions': .55, 'torso-vshape-incr': .25}),
    'oswald': dict(height=1.84, targets={
        'caucasian-male-young': 1.0, 'universal-male-young-maxmuscle-averageweight': .6, 'universal-male-young-maxmuscle-maxweight': .4,
        'male-young-maxmuscle-averageweight-idealproportions': .55, 'male-young-maxmuscle-maxweight-idealproportions': .35,
        'male-young-maxmuscle-averageweight-maxheight': .35, 'torso-vshape-incr': .55, 'torso-muscle-dorsi-incr': .8, 'torso-muscle-pectoral-incr': .4}),
}[who]

# --- mesh -----------------------------------------------------------------------------------------------------------
V, faces, group, cur = [], [], [], None
for ln in open(os.path.join(SRC, 'base.obj')):
    if ln.startswith('v '): V.append([float(x) for x in ln.split()[1:4]])
    elif ln.startswith('g '): cur = ln.split()[1]
    elif ln.startswith('f '):
        idx = [int(t.split('/')[0]) - 1 for t in ln.split()[1:]]
        if len(idx) == 4 and idx[3] == idx[0]: idx = idx[:3]
        faces.append(idx); group.append(cur)
V = np.array(V)
for name, w in SPEC['targets'].items():
    for ln in open(os.path.join(SRC, 'targets', name + '.target')):
        p = ln.split()
        if len(p) == 4 and not ln.startswith('#'): V[int(p[0])] += w * np.array([float(x) for x in p[1:]])
V = np.stack([V[:, 0], -V[:, 2], V[:, 1]], 1) * 0.1                      # dm, Y up -> m, Z up, facing -Y
gverts = {}
for f, g in zip(faces, group): gverts.setdefault(g, set()).update(f)
body = np.array(sorted(gverts['body']))
zmin, zmax = V[body, 2].min(), V[body, 2].max(); s = SPEC['height'] / (zmax - zmin)
V = (V - [0, 0, zmin]) * s
J = {g: V[sorted(v)].mean(0) for g, v in gverts.items() if g.startswith('joint-')}
J['joint-ground'] = np.zeros(3)

bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene; sc.unit_settings.system = 'METRIC'; sc.render.fps = 60
def make_mesh(name, grp):
    fs = [f for f, g in zip(faces, group) if g == grp]; used = sorted({i for f in fs for i in f}); re = {o: n for n, o in enumerate(used)}
    m = bpy.data.meshes.new(name); m.from_pydata(V[used].tolist(), [], [[re[i] for i in f] for f in fs]); m.update()
    m.shade_smooth(); o = bpy.data.objects.new(name, m); sc.collection.objects.link(o); return o, used

# --- skeleton -------------------------------------------------------------------------------------------------------
rig = json.load(open(os.path.join(SRC, 'rig.game_engine.json')))
def pos(e): return J[e['cube_name']] if e['strategy'] == 'CUBE' else V[e['vertex_indices']].mean(0)
arm = bpy.data.armatures.new('Rig'); ro = bpy.data.objects.new('Rig', arm); sc.collection.objects.link(ro)
bpy.context.view_layer.objects.active = ro; bpy.ops.object.mode_set(mode='EDIT'); eb = arm.edit_bones
def add(name, h, t, parent, roll=0.0, deform=True):
    b = eb.new(name); b.head, b.tail, b.roll = Vector(h), Vector(t), roll; b.use_deform = deform
    if parent: b.parent = eb[parent]
    return b
order = []
def visit(n):
    if n in order: return
    if rig[n]['parent']: visit(rig[n]['parent'])
    order.append(n)
for n in rig: visit(n)
nm = lambda n: 'root' if n == 'Root' else n
for n in order:
    b = rig[n]; h, t = pos(b['head']), pos(b['tail'])
    if n == 'Root': h, t = np.zeros(3), np.array([0, -.25, 0])            # flat on the ground, pointing forward
    add(nm(n), h, t, nm(b['parent']) if b['parent'] else None, b['roll'], n != 'Root')
v = lambda n, e='head': np.array(getattr(eb[n], e))
unit = lambda x: x / np.linalg.norm(x)
def frame(name, origin, y, z, length, parent, deform):
    """bone whose local +Y is y and local +Z is (as close as possible) z"""
    y = unit(np.array(y)); z = np.array(z) - y * np.dot(z, y); z = unit(z); x = np.cross(y, z)
    b = add(name, origin, np.array(origin) + y * length, parent, 0, deform)
    b.matrix = Matrix([[x[0], y[0], z[0], origin[0]], [x[1], y[1], z[1], origin[1]], [x[2], y[2], z[2], origin[2]], [0, 0, 0, 1]]); b.length = length
for sd, sg in (('l', 1), ('r', -1)):
    # helper bones: rigid armour pieces bridging a joint. Runtime sets local rotation = slerp(rest, driver delta, k)
    for nme, joint, par in (('pauldron', 'upperarm', 'clavicle'), ('couter', 'lowerarm', 'upperarm'), ('poleyn', 'calf', 'thigh')):
        src = eb[f'{joint}_{sd}']; b = add(f'{nme}_{sd}', src.head, np.array(src.head) + (np.array(src.tail) - np.array(src.head)) * .45, f'{par}_{sd}', src.roll)
    th = eb[f'thigh_{sd}']
    for nme in ('tasset_f', 'tasset_b'):
        add(f'{nme}_{sd}', th.head, np.array(th.head) + (np.array(th.tail) - np.array(th.head)) * .45, 'pelvis', th.roll)
# weapon socket in the right fist: local +Y = grip->tip, local +X = cutting edge (out over the knuckles), +Z completes the frame
for sd in ('r', 'l'):
    kn = [v(f'{f}_01_{sd}') for f in ('index', 'middle', 'ring', 'pinky')]; wrist = v(f'hand_{sd}'); mid = np.mean(kn, 0)
    across = unit(kn[0] - kn[3]); fwd = unit(mid - wrist); fwd = unit(fwd - across * np.dot(fwd, across))
    palm = np.cross(across, fwd) * (1 if sd == 'l' else -1)
    if np.dot(palm, v(f'thumb_02_{sd}') - mid) < 0: palm = -palm
    o = wrist + (mid - wrist) * .82 + palm * .032
    frame(f'weapon_{sd}', o, across, np.cross(fwd, across), .12, f'hand_{sd}', False)
# shield socket on the back of the left forearm: local +Y = shield up, local +Z = shield face normal (away from the arm)
e, w = v('lowerarm_l'), v('hand_l'); d = unit(w - e)
kn = [v(f'{f}_01_l') for f in ('index', 'middle', 'ring', 'pinky')]; across = unit(kn[0] - kn[3]); mid = np.mean(kn, 0)
palm = np.cross(across, unit(mid - w));  palm = palm if np.dot(palm, v('thumb_02_l') - mid) > 0 else -palm
n = unit(-palm - d * np.dot(-palm, d)); up = unit(np.cross(d, n))
frame('shield_l', e + (w - e) * .55 + n * .06, up, n, .15, 'lowerarm_l', False)
bpy.ops.object.mode_set(mode='OBJECT')

# --- skinning -------------------------------------------------------------------------------------------------------
W = json.load(open(os.path.join(SRC, 'weights.game_engine.json')))['weights']
for name, grp in (('Body', 'body'), ('Tights', 'helper-tights'), ('Skirt', 'helper-skirt')):
    o, used = make_mesh(name, grp); re = {a: b for b, a in enumerate(used)}
    for bone, lst in W.items():
        if bone == 'Root' or not lst: continue
        vg = o.vertex_groups.new(name=bone)
        for i, w_ in lst:
            if i in re and w_ > 1e-4: vg.add([re[i]], w_, 'REPLACE')
    m = o.modifiers.new('Armature', 'ARMATURE'); m.object = ro; o.parent = ro
    mat = bpy.data.materials.new(name); mat.diffuse_color = {'Body': (.55, .42, .36, 1), 'Tights': (.3, .32, .36, 1), 'Skirt': (.4, .1, .1, 1)}[name]; o.data.materials.append(mat)
    if name != 'Body': o.hide_render = True; o.hide_set(True)
arm.display_type = 'STICK'; ro.show_in_front = True
sc['character'] = who
out = os.path.join(HERE, f'{who}_base.blend'); bpy.ops.wm.save_as_mainfile(filepath=out, compress=True)
bn = {b.name: [round(x, 4) for x in b.head_local] for b in arm.bones}
json.dump({'height': SPEC['height'], 'joints': bn, 'lengths': {b.name: round(b.length, 4) for b in arm.bones}}, open(os.path.join(HERE, f'{who}_joints.json'), 'w'), indent=0)
print('BASE', who, 'bones', len(arm.bones), 'shoulder width', round(2 * bn['upperarm_l'][0], 3), 'hip z', bn['thigh_l'][2], 'knee z', bn['calf_l'][2], 'head joint z', bn['head'][2])
