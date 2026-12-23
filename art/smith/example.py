"""WORKED EXAMPLE for README.md: a few plates with every kind of material, a cape, a sword, a shield and a flask.

    B=/Applications/Blender.app/Contents/MacOS/Blender
    $B -b --factory-startup -P art/smith/example.py -- /tmp/example.blend
    $B -b --factory-startup --disable-autoexec -P art/smith/bake.py -- /tmp/example.blend --id example --out public/assets/characters/_example.glb --no-retro
"""
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from smith import *
B = Body('knight'); T = B.torso(); bo = lambda A, z, s, t: .013 + .020 * bump(z, 1.30, .11) * np.cos(rad(A * .8)) ** 2
arm = curve((0, 92), (.35, 93), (.55, 80), (.75, 56), (.9, 48), (1, 50)); neck = lambda s: 1.405 + .075 * np.abs(2 * s - 1) ** 1.6

# 1. steel with a gilded, chased border: trim = width of the gilding in metres (make it about as wide as `band`), orn = pattern
plate('Breast', T, (lambda t: -arm(t), arm), (1.10, neck), 'spine_03', n=(61, 41), off=bo, shape=lambda A, z, s, t, d: .010 * soft_ridge(A, 7), band=.016, roll=.0042, rivets=dict(sides='aA', every=.05, inset=.024),
      props=dict(trim=.016, orn='scroll'))
# 2. blackened steel, etched all over, more battered than the rest
plate('Plackart', T, (-86, 86), (1.085, lambda s: 1.185 + .085 * np.exp(-np.abs(2 * s - 1) / .22)), 'spine_02', n=(73, 21), off=lambda A, z, s, t: bo(A, z, s, t) + .0035, band=.010, roll=.0035, mat='dark', props=dict(trim=.010, orn='leaf', etch=.8, wear=1.3))
# 3. a leather belt: any plate without a band. `sides`/`strip` coordinates give it stitches along both edges
plate('Belt', T, (-180, 180), (1.045, 1.085), 'pelvis', n=(65, 6), off=.021, closed=True, roll=.0015, mat='leather')
# 4. gold and brass
sh, el = B.head('upperarm_l'), B.head('lowerarm_l'); d = unit(el - sh); cap = Dome(sh + d * .035 + np.array([0, .002, -.012]), unit(d * .75 + np.array([.25, 0, .75])), (0, -1, 0), (.092, .098, .088), 2.2)
P = [plate('Pauldron.L', cap, (0, 360), (.5, 74), 'pauldron_l', n=(65, 21), off=lambda a, b, s, t: .006 + .008 * smooth(45, 74, b), closed=True, band=.014, roll=.0042, rivets=dict(sides='B', every=.045, inset=.020, mat='brass'), props=dict(trim=.014, orn='rune', seed=.37))]
mirror(P); P[0].data.materials[0] = material('gold')                                           # left one golden, right one steel

# 5. weapons: any objects called Sword*, Shield*, Mace*, Flask*, modelled in world space at their socket. Each becomes one node with one small atlas
def at(bone): b = B.rig.data.bones[bone]; return np.array(b.matrix_local)                      # socket space -> world
def box(name, bone, lo, hi, mat, taper=1.0):
    M = at(bone); me = bpy.data.meshes.new(name); bm = bmesh.new(); bmesh.ops.create_cube(bm, size=1)
    for v in bm.verts: p = np.array(v.co) + .5; q = np.array(lo) * (1 - p) + np.array(hi) * p; k = taper if p[1] > .5 else 1.0; v.co = (M @ [q[0] * k, q[1], q[2] * k, 1])[:3]
    bmesh.ops.bevel(bm, geom=bm.edges[:], offset=.0015, segments=2, affect='EDGES'); bm.to_mesh(me); bm.free(); me.shade_smooth(); return link(name, me, bone, mat)
box('Sword_blade', 'weapon_r', (-.024, .06, -.004), (.024, .92, .004), 'steel', .45)['wear'] = 1.4
box('Sword_guard', 'weapon_r', (-.11, .045, -.012), (.11, .065, .012), 'gold'); box('Sword_grip', 'weapon_r', (-.014, -.10, -.011), (.014, .045, .011), 'leather'); box('Sword_pommel', 'weapon_r', (-.022, -.13, -.018), (.022, -.10, .018), 'brass')
box('Shield_board', 'shield_l', (-.24, -.34, .04), (.24, .34, .055), 'wood'); box('Shield_rim', 'shield_l', (-.25, -.36, .036), (.25, -.33, .060), 'iron')
box('Flask_glass', 'weapon_r', (-.03, .0, -.03), (.03, .07, .03), 'glass', .6); box('Flask_fire', 'weapon_r', (-.02, .072, -.02), (.02, .08, .02), 'glow_fire')
for n, y in (('Sword_base', .10), ('Sword_tip', .92)): e = bpy.data.objects.new(n, None); bpy.context.scene.collection.objects.link(e); e.location = (at('weapon_r') @ [0, y, 0, 1])[:3]

# 6. cloth: one grid called Cloth_*, UV 0..1 with v = 1 at the pinned row, props cols and rows. The material tears it (o['tear'] 0..1)
c, r = 15, 22; u, v = np.meshgrid(np.linspace(0, 1, c), np.linspace(0, 1, r)); X = np.stack([(u - .5) * (.46 + .5 * (1 - v)), .17 + .10 * (1 - v) + .02 * np.sin(u * 19), .30 + 1.12 * v], -1).reshape(-1, 3); i = np.arange(c * r).reshape(r, c)
me = bpy.data.meshes.new('Cloth_Cape'); me.from_pydata(X.tolist(), [], np.stack([i[:-1, :-1], i[:-1, 1:], i[1:, 1:], i[1:, :-1]], -1).reshape(-1, 4).tolist()); me.update(); j = np.empty(len(me.loops), int); me.loops.foreach_get('vertex_index', j); me.uv_layers.new(name='UVMap').data.foreach_set('uv', np.stack([u, v], -1).reshape(-1, 2)[j].ravel()); me.shade_smooth()
o = link('Cloth_Cape', me, 'spine_03', 'cloth_red'); o['cols'], o['rows'], o['tear'] = c, r, .35

# 7. the body becomes chain mail (a tiling texture)
B.obj.data.materials.clear(); B.obj.data.materials.append(material('mail'))
bpy.ops.wm.save_as_mainfile(filepath=os.path.abspath(sys.argv[-1]))
