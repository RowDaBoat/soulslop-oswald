"""RACK: takes Sword, Shield and Flask from art/weapons and hangs them on the rig's sockets, with the weapons artist's own textures. repaint.py then corrects a few of these pictures for the knight (copies, art/weapons stays as it is)."""
import bpy, bmesh, os, json, math
from mathutils import Matrix, Vector
from forge import ROOT
HOOK = (('Sword', 'weapon_r'), ('Shield', 'shield_l'), ('Flask', 'weapon_r'))

def hang(o, rig, bone):
    """origin of the object = origin of the bone, same axes"""
    o.parent = rig; o.parent_type = 'BONE'; o.parent_bone = bone; o.matrix_parent_inverse = Matrix.Identity(4); o.matrix_basis = Matrix.Translation((0, -rig.data.bones[bone].length, 0))

def lighten(o, name):
    """fewer triangles, same look: faces of the sword and the shield that lie in one plane within 2 degrees become one (texture seams stay), the flask is a few centimetres tall in a fist"""
    m = o.modifiers.new('d', 'DECIMATE')
    if name == 'Flask': m.ratio = .6
    else: m.decimate_type = 'DISSOLVE'; m.angle_limit = math.radians(2); m.delimit = {'UV', 'MATERIAL', 'SHARP', 'SEAM'}
    dg = bpy.context.evaluated_depsgraph_get(); me = bpy.data.meshes.new_from_object(o.evaluated_get(dg), preserve_all_data_layers=True, depsgraph=dg); o.modifiers.remove(m); o.data = me

def rounder(o, low=.235, long_=.028):
    """the iron rim along the top of the shield gets twice as many segments, on a curve through the old ones: it lies at the bottom edge of every close-up of his head. Corners stay corners"""
    bm = bmesh.new(); bm.from_mesh(o.data); bm.edges.ensure_lookup_table(); seen, best = set(), []
    for v in bm.verts:                                                         # the rim is the largest loose part
        if v in seen: continue
        st, comp = [v], [v]; seen.add(v)
        while st:
            for e in st.pop().link_edges:
                for y in e.verts:
                    if y not in seen: seen.add(y); st.append(y); comp.append(y)
        if len(comp) > len(best): best = comp
    rim = set(best); E = [e for e in bm.edges if e.verts[0] in rim and min(v.co.y for v in e.verts) > low and abs(e.verts[0].co.x - e.verts[1].co.x) > long_ and len(e.link_faces) == 2]; along = set(E); mids = []
    def beyond(e, v):
        """end of the next edge of the same line past v (it shares no face with e), or None at a corner"""
        f = [x for x in v.link_edges if x in along and x is not e and not set(x.link_faces) & set(e.link_faces)]; return f[0].other_vert(v).co if len(f) == 1 else None
    for e in E:
        A, B = [v.co.copy() for v in e.verts]; P, Q = beyond(e, e.verts[0]), beyond(e, e.verts[1]); L = (B - A).length; ta = (B - P) * (L / ((A - P).length + L)) if P is not None else None; tb = (Q - A) * (L / ((Q - B).length + L)) if Q is not None else None
        if ta is None and tb is not None: ta = (B - A) * 1.5 - tb * .5
        if tb is None and ta is not None: tb = (B - A) * 1.5 - ta * .5
        mids.append(((A + B) / 2, (A + B) / 2 + ((ta - tb) / 8 if ta is not None else Vector((0, 0, 0)))))
    got = bmesh.ops.subdivide_edges(bm, edges=E, cuts=1, use_grid_fill=True); n = 0
    for v in [v for v in got['geom_inner'] if isinstance(v, bmesh.types.BMVert)]:
        m = min(mids, key=lambda q: (q[0] - v.co).length_squared)
        if (m[0] - v.co).length < 1e-5: v.co = m[1]; n += 1
    bm.normal_update(); bm.to_mesh(o.data); bm.free(); o.data.update(); return len(E), n

def attach(man, log=print):
    rig = bpy.data.objects['Rig']; out = []
    for name, bone in HOOK:
        f = os.path.join(ROOT, 'art', 'weapons', name.lower() + '.blend')
        if not os.path.exists(f): log('no', f); continue
        with bpy.data.libraries.load(f, link=False) as (src, dst): dst.objects = [n for n in src.objects if n == name or n.startswith(name + '_')]
        got = [o for o in dst.objects if o]; main = next(o for o in got if o.type == 'MESH' and o.name.split('.')[0] == name)
        for o in got: bpy.context.scene.collection.objects.link(o)
        if name == 'Shield': log('rim', *rounder(main))
        lighten(main, name); hang(main, rig, bone); out += got; js = main.get('baked'); tris = sum(len(p.vertices) - 2 for p in main.data.polygons)
        if js and os.path.exists(os.path.join(ROOT, js)): man['materials'].update(json.load(open(os.path.join(ROOT, js)))['materials'])
        log(name, tris, 'tris', 'painted' if js else 'NOT painted yet', [m.name for m in main.data.materials])
    import repaint
    for k, files in repaint.run(os.path.join(os.environ.get('KNIGHT_WORK', os.path.join(ROOT, 'art', 'knight', 'work')), 'repaint'), log).items():
        if k in man['materials']: man['materials'][k]['files'].update(files)
    if 'sword_runes' in man['materials']: man['materials']['sword_runes']['emissive'] = 4.0
    return out
