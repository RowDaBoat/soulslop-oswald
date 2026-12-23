"""Renders the potion icon: a round glass flask in a brass cage, corked, with a glowing amber-red liquid.
   Blender -b --factory-startup --disable-autoexec -P src/ui/art/flask.py -- <out dir> [samples] [quick]
   Writes flask-{empty,full,spec}.png and flask.json (where the surface of the liquid sits in the picture at every height)."""
import bpy, bmesh, math, sys, json, os
from mathutils import Vector
from bpy_extras.object_utils import world_to_camera_view
a = sys.argv[sys.argv.index('--') + 1:]; OUT = a[0]; SPP = int(a[1]) if len(a) > 1 else 128; QUICK = len(a) > 2
W, H = (384, 512) if QUICK else (768, 1024)
sc = bpy.context.scene
for o in list(bpy.data.objects): bpy.data.objects.remove(o)

def lathe(name, prof, seg=128, smooth=True, a0=0, a1=math.tau):
    """revolve (r,z) points around z"""
    bm = bmesh.new(); rings = []; full = abs(a1 - a0 - math.tau) < 1e-6; n = seg if full else seg + 1
    for r, z in prof: rings.append([bm.verts.new((r * math.cos(a0 + (a1 - a0) * i / seg), r * math.sin(a0 + (a1 - a0) * i / seg), z)) for i in range(n)] if r > 1e-5 else [bm.verts.new((0, 0, z))])
    for A, B in zip(rings, rings[1:]):
        for i in range(seg):
            j = (i + 1) % n
            if len(A) == 1 and len(B) == 1: continue
            if len(A) == 1: bm.faces.new((A[0], B[j], B[i]))
            elif len(B) == 1: bm.faces.new((A[i], A[j], B[0]))
            else: bm.faces.new((A[i], A[j], B[j], B[i]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces); me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free(); o = bpy.data.objects.new(name, me); sc.collection.objects.link(o)
    if smooth:
        for p in me.polygons: p.use_smooth = True
    return o
def smoothp(pts, n=8):
    """Catmull-Rom through control points"""
    r = []; P = [pts[0]] + pts + [pts[-1]]
    for i in range(1, len(P) - 2):
        for k in range(n):
            t = k / n; q = []
            for d in (0, 1):
                p0, p1, p2, p3 = (P[i + j][d] for j in (-1, 0, 1, 2)); q.append(.5 * (2 * p1 + (p2 - p0) * t + (2 * p0 - 5 * p1 + 4 * p2 - p3) * t * t + (3 * p1 - p0 - 3 * p2 + p3) * t ** 3))
            r.append((max(0, q[0]), q[1]))
    return r + [pts[-1]]
def node_mat(name): m = bpy.data.materials.new(name); m.use_nodes = True; m.node_tree.nodes.clear(); return m, m.node_tree.nodes, m.node_tree.links
def add(ns, t, **kw):
    n = ns.new(t)
    for k, v in kw.items():
        if k.startswith('i_'): n.inputs[k[2:].replace('_', ' ')].default_value = v
        else: setattr(n, k, v)
    return n

# ---- shape. outer glass belly is a slightly squat sphere
C, R = 3.75, 3.45; TH = .2
def belly(off, z0, z1, n=48): return [(max(0, math.sqrt(max(0, (R - off) ** 2 - ((z - C) / 1.0) ** 2))), z) for z in (z0 + (z1 - z0) * i / n for i in range(n + 1))]
zb = .55; zn = 6.72
outer = [(0, zb), (1.05, zb)] + [p for p in belly(0, zb + .02, zn) if p[0] > 1.05] + smoothp([(1.72, zn + .05), (1.32, 7.12), (1.16, 7.7), (1.12, 8.5), (1.2, 8.95), (1.5, 9.12), (1.56, 9.3), (1.4, 9.42)], 6)
inner_belly = belly(TH, C - (R - TH) + .001, zn - .12, 64)
inner = [(0, C - (R - TH))] + inner_belly + smoothp([(1.5, zn + .06), (1.1, 7.16), (.94, 7.7), (.9, 8.5), (.95, 9.1), (1.1, 9.4), (1.4, 9.42)], 6)
glass = lathe('glass', outer + inner[::-1])

# brass: foot, collar, lip ring, stopper cap, ribs
foot = lathe('foot', smoothp([(0, 0), (2.25, 0), (2.42, .1), (2.36, .26), (2.02, .36), (1.96, .5), (2.12, .62), (2.3, .74), (2.22, .92), (1.9, .86), (0, .5)], 5))
collar = lathe('collar', smoothp([(1.2, 6.72), (1.98, 6.62), (2.1, 6.76), (1.98, 6.92), (1.62, 7.0), (1.5, 7.14), (1.46, 7.5), (1.6, 7.6), (1.68, 7.74), (1.58, 7.88), (1.36, 7.92), (1.1, 7.9)], 5))
ring2 = lathe('ring2', smoothp([(1.1, 8.52), (1.4, 8.5), (1.52, 8.62), (1.46, 8.76), (1.24, 8.82), (1.1, 8.8)], 5))
cork = lathe('cork', smoothp([(0, 8.0), (.86, 8.0), (.9, 8.6), (1.04, 9.5), (1.1, 9.95), (.98, 10.08), (0, 10.12)], 6))
cap = lathe('cap', smoothp([(1.12, 9.82), (1.24, 9.84), (1.28, 9.98), (1.2, 10.14), (.95, 10.28), (.56, 10.42), (.34, 10.56), (.3, 10.74), (.44, 10.84), (.62, 11.02), (.66, 11.24), (.56, 11.46), (.3, 11.6), (.12, 11.78), (0, 12.0)], 6))
def rib(az):
    """a brass strap over the belly that opens into a pointed trefoil half way: bent from a flat outline"""
    bm = bmesh.new(); N = 40; z0, z1 = .8, 6.74; prev = None
    for i in range(N + 1):
        t = i / N; ph = math.asin(max(-1, min(1, (z0 + (z1 - z0) * t - C) / (R + .02)))); w = .2 + .13 * (abs(2 * t - 1) ** 3) + .17 * math.exp(-((t - .5) / .045) ** 2)
        def at(u, off): r = (R + off) * math.cos(ph); an = az + u / max(1.1, (R + off) * math.cos(ph)); return (r * math.cos(an), r * math.sin(an), C + (R + off) * math.sin(ph))
        row = [bm.verts.new(at(u, o)) for u, o in ((-w, .0), (-w * .92, .1), (-w * .4, .15), (w * .4, .15), (w * .92, .1), (w, .0))]
        if prev: [bm.faces.new((prev[k], prev[k + 1], row[k + 1], row[k])) for k in range(5)]
        prev = row
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces); me = bpy.data.meshes.new('rib'); bm.to_mesh(me); bm.free(); o = bpy.data.objects.new('rib', me); sc.collection.objects.link(o)
    for p in me.polygons: p.use_smooth = True
    return o
ribs = [rib(math.radians(-90 + d)) for d in (-52, 52, 180 - 52, 180 + 52)]
# two small rings on the collar and a cord
def torus(R0, r0, loc, rot):
    bpy.ops.mesh.primitive_torus_add(major_radius=R0, minor_radius=r0, major_segments=48, minor_segments=14, location=loc, rotation=rot); o = bpy.context.object
    for p in o.data.polygons: p.use_smooth = True
    return o
ears = [torus(.46, .1, (s * 2.02, 0, 7.36), (math.pi / 2, 0, 0)) for s in (-1, 1)]
def tube(pts, r, name):
    cu = bpy.data.curves.new(name, 'CURVE'); cu.dimensions = '3D'; cu.bevel_depth = r; cu.bevel_resolution = 5; sp = cu.splines.new('NURBS'); sp.points.add(len(pts) - 1); sp.use_endpoint_u = True; sp.order_u = 4
    for i, p in enumerate(pts): sp.points[i].co = (*p, 1)
    o = bpy.data.objects.new(name, cu); sc.collection.objects.link(o); return o
cord = [tube([(1.36 * math.cos(t), 1.36 * math.sin(t), 8.0 + .055 * t / math.pi) for t in (i * math.pi / 8 for i in range(-4, 60))], .1, 'cord'),
        tube([(.35, -1.38, 8.2), (.62, -1.75, 7.95), (.95, -2.15, 7.3), (1.12, -2.75, 6.5), (1.22, -3.18, 5.6), (1.3, -3.5, 4.7)], .09, 'cord'), tube([(.2, -1.38, 8.2), (.3, -1.85, 7.8), (.5, -2.35, 7.15), (.62, -2.9, 6.3), (.6, -3.3, 5.5)], .09, 'cord')]

# ---- liquid, filled to just below the neck
liquid = lathe('liquid', [(0, C - (R - TH) + .012)] + [(r * .996, z) for r, z in belly(TH + .012, C - (R - TH) + .02, 6.7, 64)] + [(1.35, 6.86), (1.05, 7.1), (.9, 7.5), (0, 7.5)])

# a few bubbles clinging to the glass and rising
import random
random.seed(5); bubbles = []
for i in range(16):
    az = math.radians(-90 + random.uniform(-38, 38)); z = random.uniform(1.6, 6.0); rr = math.sqrt(max(.1, (R - TH) ** 2 - (z - C) ** 2)) * random.uniform(.72, .9)
    bpy.ops.mesh.primitive_uv_sphere_add(segments=20, ring_count=12, radius=random.choice((.05, .07, .07, .1, .14)), location=(rr * math.cos(az), rr * math.sin(az), z)); bubbles.append(bpy.context.object)
    for p in bubbles[-1].data.polygons: p.use_smooth = True

# ---- materials
m, ns, ln = node_mat('glass'); out = add(ns, 'ShaderNodeOutputMaterial'); g = add(ns, 'ShaderNodeBsdfGlass', i_IOR=1.45, i_Roughness=.012, i_Color=(.93, .97, .95, 1)); ln.new(g.outputs[0], out.inputs[0])
nz = add(ns, 'ShaderNodeTexNoise', i_Scale=1.1, i_Detail=2.0); bp = add(ns, 'ShaderNodeBump', i_Strength=.05, i_Distance=.3); ln.new(nz.outputs[0], bp.inputs['Height']); ln.new(bp.outputs[0], g.inputs['Normal']); glass.data.materials.append(m)
def brass(name, base, dark):
    m, ns, ln = node_mat(name); out = add(ns, 'ShaderNodeOutputMaterial'); p = add(ns, 'ShaderNodeBsdfPrincipled', i_Metallic=1.0, i_Roughness=.3); ln.new(p.outputs[0], out.inputs[0])
    ao = add(ns, 'ShaderNodeAmbientOcclusion', samples=8, i_Distance=.55); n1 = add(ns, 'ShaderNodeTexNoise', i_Scale=2.3, i_Detail=8.0, i_Roughness=.65); n2 = add(ns, 'ShaderNodeTexNoise', i_Scale=14.0, i_Detail=5.0)
    r1 = add(ns, 'ShaderNodeValToRGB'); r1.color_ramp.elements[0].position = .38; r1.color_ramp.elements[1].position = .62; r1.color_ramp.elements[0].color = (*dark, 1); r1.color_ramp.elements[1].color = (*base, 1); ln.new(n1.outputs[0], r1.inputs[0])
    mx = add(ns, 'ShaderNodeMix', data_type='RGBA', blend_type='MULTIPLY'); mx.inputs[0].default_value = .85; ln.new(r1.outputs[0], mx.inputs[6]); ln.new(ao.outputs[0], mx.inputs[7]); ln.new(mx.outputs[2], p.inputs['Base Color'])
    mr = add(ns, 'ShaderNodeMapRange'); mr.inputs[3].default_value = .22; mr.inputs[4].default_value = .52; ln.new(n2.outputs[0], mr.inputs[0]); ln.new(mr.outputs[0], p.inputs['Roughness'])
    b = add(ns, 'ShaderNodeBump', i_Strength=.22, i_Distance=.06); ln.new(n2.outputs[0], b.inputs['Height']); ln.new(b.outputs[0], p.inputs['Normal']); return m
B = brass('brass', (.86, .58, .22), (.38, .2, .07))
for o in [foot, collar, ring2, cap, *ribs, *ears]: o.data.materials.append(B)
m, ns, ln = node_mat('cork'); out = add(ns, 'ShaderNodeOutputMaterial'); p = add(ns, 'ShaderNodeBsdfPrincipled', i_Roughness=.85); n1 = add(ns, 'ShaderNodeTexNoise', i_Scale=5.0, i_Detail=9.0); r1 = add(ns, 'ShaderNodeValToRGB'); r1.color_ramp.elements[0].color = (.09, .045, .02, 1); r1.color_ramp.elements[1].color = (.42, .25, .12, 1); ln.new(n1.outputs[0], r1.inputs[0]); ln.new(r1.outputs[0], p.inputs['Base Color']); ln.new(p.outputs[0], out.inputs[0]); cork.data.materials.append(m)
m, ns, ln = node_mat('cord'); out = add(ns, 'ShaderNodeOutputMaterial'); p = add(ns, 'ShaderNodeBsdfPrincipled', i_Roughness=.75); p.inputs['Base Color'].default_value = (.3, .025, .018, 1); ln.new(p.outputs[0], out.inputs[0])
for o in cord: o.data.materials.append(m)
m, ns, ln = node_mat('liquid'); out = add(ns, 'ShaderNodeOutputMaterial'); g = add(ns, 'ShaderNodeBsdfGlass', i_IOR=1.12, i_Roughness=.02); g.inputs['Color'].default_value = (1, 1, 1, 1); ln.new(g.outputs[0], out.inputs[0])
# volume: absorbs blue and green, glows amber near the lower middle
tc = add(ns, 'ShaderNodeTexCoord'); sp = add(ns, 'ShaderNodeVectorMath', operation='DISTANCE'); sp.inputs[1].default_value = (0.15, -.35, 2.75); ln.new(tc.outputs['Object'], sp.inputs[0])
mr = add(ns, 'ShaderNodeMapRange', interpolation_type='SMOOTHSTEP'); mr.inputs[1].default_value = 0; mr.inputs[2].default_value = 3.3; mr.inputs[3].default_value = 1; mr.inputs[4].default_value = 0; ln.new(sp.outputs['Value'], mr.inputs[0])
swirl = add(ns, 'ShaderNodeTexNoise', i_Scale=.62, i_Detail=5.0, i_Distortion=2.4); sr = add(ns, 'ShaderNodeMapRange'); sr.inputs[1].default_value = .3; sr.inputs[2].default_value = .72; sr.inputs[3].default_value = .35; sr.inputs[4].default_value = 1.5; ln.new(swirl.outputs[0], sr.inputs[0])
mu = add(ns, 'ShaderNodeMath', operation='MULTIPLY'); ln.new(mr.outputs[0], mu.inputs[0]); ln.new(sr.outputs[0], mu.inputs[1]); st = add(ns, 'ShaderNodeMath', operation='MULTIPLY_ADD'); st.inputs[1].default_value = .86; st.inputs[2].default_value = .016; ln.new(mu.outputs[0], st.inputs[0])
ab = add(ns, 'ShaderNodeVolumeAbsorption', i_Density=.62); ab.inputs['Color'].default_value = (.95, .1, .01, 1); em = add(ns, 'ShaderNodeEmission'); cr = add(ns, 'ShaderNodeValToRGB'); cr.color_ramp.elements[0].color = (.7, .012, .003, 1); cr.color_ramp.elements[1].color = (1.0, .7, .2, 1); cr.color_ramp.elements[1].position = 1.0; mid = cr.color_ramp.elements.new(.42); mid.color = (1.0, .2, .02, 1); ln.new(mu.outputs[0], cr.inputs[0]); ln.new(cr.outputs[0], em.inputs[0]); ln.new(st.outputs[0], em.inputs[1])
ad = add(ns, 'ShaderNodeAddShader'); ln.new(ab.outputs[0], ad.inputs[0]); ln.new(em.outputs[0], ad.inputs[1]); ln.new(ad.outputs[0], out.inputs['Volume']); liquid.data.materials.append(m)

m, ns, ln = node_mat('bubble'); out = add(ns, 'ShaderNodeOutputMaterial'); mx = add(ns, 'ShaderNodeMixShader'); fr = add(ns, 'ShaderNodeLayerWeight', i_Blend=.42); t1 = add(ns, 'ShaderNodeBsdfTransparent'); e = add(ns, 'ShaderNodeEmission'); e.inputs[0].default_value = (1, .62, .28, 1); e.inputs[1].default_value = 1.1; ln.new(fr.outputs['Facing'], mx.inputs[0]); ln.new(t1.outputs[0], mx.inputs[1]); ln.new(e.outputs[0], mx.inputs[2]); ln.new(mx.outputs[0], out.inputs[0])
for o in bubbles: o.data.materials.append(m)

# ---- light: a tall Gothic window on the left, a torch behind on the right, a cool breath from above. The room stays dark.
def panel(name, loc, size, col, power, look=(0, 0, 4), window=False):
    if window:
        # a pointed window with a mullion, so that the glass reflects a window and not a softbox
        bm = bmesh.new(); w, hgt = size
        for s in (-1, 1):
            pts = [(s * .04 * w, -hgt / 2), (s * w / 2, -hgt / 2), (s * w / 2, hgt * .14)] + [(s * w / 2 * math.cos(t) * (1 - .12 * math.sin(t)), hgt * .14 + hgt * .36 * math.sin(t)) for t in (k * math.pi / 24 for k in range(1, 11))] + [(s * .04 * w, hgt * .49)]
            vs = [bm.verts.new((x, y, 0)) for x, y in pts]; bm.faces.new(vs)
        me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free(); o = bpy.data.objects.new(name, me); sc.collection.objects.link(o)
    else: bpy.ops.mesh.primitive_plane_add(size=1); o = bpy.context.object; o.scale = (*size, 1)
    o.location = loc; o.rotation_euler = (Vector(look) - Vector(loc)).to_track_quat('Z', 'Y').to_euler(); m, ns, ln = node_mat(name); ou = add(ns, 'ShaderNodeOutputMaterial'); e = add(ns, 'ShaderNodeEmission'); e.inputs[0].default_value = (*col, 1); e.inputs[1].default_value = power; ln.new(e.outputs[0], ou.inputs[0]); o.data.materials.append(m); o.visible_camera = False; return o
panel('window', (-13, -13, 10), (9, 18), (.72, .85, 1.0), 9.5, window=True)
panel('torch', (12, 6, 7), (5, 9), (1.0, .5, .17), 15)
panel('front', (9, -17, 3), (3.5, 8), (1.0, .72, .42), 2.4)
panel('top', (0, 2, 19), (9, 7), (.7, .82, 1.0), 4)
wd = bpy.data.worlds.new('w'); sc.world = wd; wd.use_nodes = True; wd.node_tree.nodes['Background'].inputs[0].default_value = (.012, .014, .02, 1); wd.node_tree.nodes['Background'].inputs[1].default_value = 1

# ---- camera and render
cam = bpy.data.objects.new('cam', bpy.data.cameras.new('cam')); sc.collection.objects.link(cam); sc.camera = cam; cam.data.lens = 95; cam.data.sensor_width = 36; pitch = math.radians(13); d = 37.5; tgt = Vector((0, 0, 5.92)); cam.location = tgt + Vector((0, -d * math.cos(pitch), d * math.sin(pitch))); cam.rotation_euler = (tgt - cam.location).to_track_quat('-Z', 'Y').to_euler()
r = sc.render; r.engine = 'CYCLES'; r.resolution_x = W; r.resolution_y = H; r.film_transparent = True; r.image_settings.file_format = 'PNG'; r.image_settings.color_mode = 'RGBA'; r.image_settings.color_depth = '16'
cy = sc.cycles; cy.samples = SPP; cy.use_denoising = True; cy.film_transparent_glass = True; cy.film_transparent_roughness = .1; cy.max_bounces = 24; cy.transmission_bounces = 20; cy.transparent_max_bounces = 16; cy.volume_bounces = 0; cy.caustics_refractive = True; cy.sample_clamp_indirect = 6; cy.seed = 4
try:
    pr = bpy.context.preferences.addons['cycles'].preferences; pr.compute_device_type = 'METAL'; pr.get_devices(); [setattr(x, 'use', True) for x in pr.devices]; cy.device = 'GPU'
except Exception as e: print('cpu', e)
sc.view_settings.view_transform = 'Standard'; sc.view_settings.exposure = 0
metal = [foot, collar, ring2, cap, cork, *ribs, *ears, *cord]
def shot(name): r.filepath = os.path.join(OUT, name); bpy.ops.render.render(write_still=True)
shot('flask-full.png'); liquid.hide_render = True
for o in bubbles: o.hide_render = True
shot('flask-empty.png')
# highlights only: the glass as a black mirror, the metal cuts holes
m, ns, ln = node_mat('mirror'); ou = add(ns, 'ShaderNodeOutputMaterial'); mx = add(ns, 'ShaderNodeMixShader'); fr = add(ns, 'ShaderNodeFresnel', i_IOR=1.45); bl = add(ns, 'ShaderNodeEmission'); bl.inputs[1].default_value = 0; gl = add(ns, 'ShaderNodeBsdfGlossy', i_Roughness=.02); ln.new(fr.outputs[0], mx.inputs[0]); ln.new(bl.outputs[0], mx.inputs[1]); ln.new(gl.outputs[0], mx.inputs[2]); ln.new(mx.outputs[0], ou.inputs[0]); glass.data.materials[0] = m
for o in metal: o.is_holdout = True
shot('flask-spec.png')

# ---- where the surface sits: y and half width in picture heights, for every height of the belly
bpy.context.view_layer.update()
def uv(p): q = world_to_camera_view(sc, cam, Vector(p)); return q.x, 1 - q.y
prof = []; zs = [C - (R - TH) + .02 + (6.62 - (C - (R - TH)) - .02) * i / 40 for i in range(41)]
for z in zs: rr = math.sqrt(max(0, (R - TH) ** 2 - (z - C) ** 2)); x0, y0 = uv((-rr, 0, z)); x1, _ = uv((rr, 0, z)); prof.append([round(y0, 4), round((x1 - x0) / 2 * W / H, 4)])
_, yf = uv((0, -(R - TH), C)); _, yb = uv((0, R - TH, C)); x1, _ = uv((R - TH, 0, C)); x0, _ = uv((-(R - TH), 0, C))
json.dump(dict(width=384, height=512, axis=round(uv((0, 0, C))[0], 4), squash=round((yf - yb) / ((x1 - x0) * W / H), 4), bottom=.05, top=.84, profile=prof), open(os.path.join(OUT, 'flask.json'), 'w'))
