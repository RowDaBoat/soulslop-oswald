"""MATERIALS: layered procedural PBR materials for forged, used, centuries-old gear.

    import materials; materials.build('steel')      -> a Cycles/EEVEE material, also usable for a look inside Blender
bake.py builds them for you and bakes them into the texture atlas. Modellers only choose names and custom properties, see README.md.

The first half is a tiny shader language: Python expressions over Blender nodes.
    n = noise(P * 40, detail=3); h = smooth(.4, .6, n) * .001; colour = mix((.1, .1, .12), (.5, .5, .5), n)

Per-vertex attributes used (smith.plate writes edge/sides/strip, bake.py adds the rest and fills in defaults):
    edge   metres to the border of the plate, negative on the rolled rim          sides  (da, db) distance to the left/right and to the top/bottom borders
    strip  metric coordinates centred on the plate                                curv   (convex, concave) largest curvature in 1/m
    seed   random per plate                                                       p1     (trim width m, ornament row, wear)      p2 (grime, rust, etch)
"""
import bpy, os, sys, math
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import detail
from detail import ORN, ORN_LEN, SCRATCH_TILE, PANEL_TILE, WEAVE_TILE

# ------------------------------------------------------------------------------------------------- tiny shader language
class Sock:
    """an output socket with arithmetic. k: 'f' number, 'v' vector or colour"""
    __slots__ = ('g', 's', 'k')
    def __init__(s, g, sock, k): s.g, s.s, s.k = g, sock, k
    def __add__(a, b): return a.g.op('ADD', a, b)
    def __radd__(a, b): return a.g.op('ADD', b, a)
    def __sub__(a, b): return a.g.op('SUBTRACT', a, b)
    def __rsub__(a, b): return a.g.op('SUBTRACT', b, a)
    def __mul__(a, b): return a.g.op('MULTIPLY', a, b)
    def __rmul__(a, b): return a.g.op('MULTIPLY', b, a)
    def __truediv__(a, b): return a.g.op('DIVIDE', a, b)
    def __rtruediv__(a, b): return a.g.op('DIVIDE', b, a)
    def __pow__(a, b): return a.g.op('POWER', a, b)
    def __neg__(a): return a * -1.0
    @property
    def x(s): return s.g.sep(s, 0)
    @property
    def y(s): return s.g.sep(s, 1)
    @property
    def z(s): return s.g.sep(s, 2)

class Graph:
    def __init__(s, mat, maps=None):
        s.mat = mat; s.nt = mat.node_tree; s.nt.nodes.clear(); s.maps = maps or {}; s.cache = {}; s.n = 0
    def node(s, t, **p):
        n = s.nt.nodes.new(t); n.location = ((s.n % 40) * 180, -(s.n // 40) * 260); s.n += 1
        for k, v in p.items(): setattr(n, k, v)
        return n
    def put(s, inp, v):
        if isinstance(v, Sock): s.nt.links.new(v.s, inp)
        elif isinstance(v, (tuple, list)):
            v = tuple(v); inp.default_value = v + (1.0,) if len(inp.default_value) == 4 and len(v) == 3 else v
        elif inp.type in ('VECTOR', 'RGBA'): inp.default_value = (v,) * 3 if inp.type == 'VECTOR' else (v, v, v, 1)
        else: inp.default_value = float(v)
    def op(s, o, a, b=None, c=None):
        vec = any((isinstance(q, Sock) and q.k == 'v') or isinstance(q, (tuple, list)) for q in (a, b, c))
        if not vec:
            n = s.node('ShaderNodeMath', operation=o)
            for i, q in enumerate((a, b, c)):
                if q is not None: s.put(n.inputs[i], q)
            return Sock(s, n.outputs[0], 'f')
        if o == 'MULTIPLY':
            for u, w in ((a, b), (b, a)):
                if not isinstance(w, (tuple, list)) and (not isinstance(w, Sock) or w.k == 'f'):
                    n = s.node('ShaderNodeVectorMath', operation='SCALE'); s.put(n.inputs[0], u); s.put(n.inputs[3], w); return Sock(s, n.outputs[0], 'v')
        n = s.node('ShaderNodeVectorMath', operation=o)
        for i, q in enumerate((a, b, c)):
            if q is not None: s.put(n.inputs[i], q)
        return Sock(s, n.outputs[0], 'v')
    def sep(s, v, i):
        k = ('sep', v.s.node.name, v.s.identifier)
        if k not in s.cache: n = s.node('ShaderNodeSeparateXYZ'); s.put(n.inputs[0], v); s.cache[k] = n
        return Sock(s, s.cache[k].outputs[i], 'f')
    def once(s, k, make):
        if k not in s.cache: s.cache[k] = make()
        return s.cache[k]
    def pos(s): return s.once('pos', lambda: Sock(s, s.node('ShaderNodeNewGeometry').outputs['Position'], 'v'))
    def nrm(s): return s.once('nrm', lambda: Sock(s, s.node('ShaderNodeNewGeometry').outputs['Normal'], 'v'))
    def attr(s, name): return s.once('a' + name, lambda: Sock(s, s.node('ShaderNodeAttribute', attribute_name=name).outputs[2], 'f'))
    def attrv(s, name): return s.once('v' + name, lambda: Sock(s, s.node('ShaderNodeAttribute', attribute_name=name).outputs['Vector'], 'v'))
    def uv(s, name): return s.once('u' + name, lambda: Sock(s, s.node('ShaderNodeUVMap', uv_map=name).outputs[0], 'v'))
    def image(s, img, vec, interp='Linear', ext='REPEAT'):
        n = s.node('ShaderNodeTexImage', interpolation=interp, extension=ext); n.image = img; s.put(n.inputs[0], vec); return Sock(s, n.outputs[0], 'v')
    def lib(s, name, vec, interp='Linear'):
        p = os.path.join(detail.ensure(name), name + '.png'); im = bpy.data.images.get('lib_' + name)
        if not im: im = bpy.data.images.load(p); im.name = 'lib_' + name; im.colorspace_settings.name = 'Non-Color'
        return s.image(im, vec, interp)

G = lambda *a: next(q.g for q in a if isinstance(q, Sock))
def vec(x, y, z=0.0):
    g = G(x, y, z); n = g.node('ShaderNodeCombineXYZ')
    for i, q in enumerate((x, y, z)): g.put(n.inputs[i], q)
    return Sock(g, n.outputs[0], 'v')
def smooth(a, b, x, lo=0.0, hi=1.0, kind='SMOOTHSTEP'):
    g = G(a, b, x, lo, hi); n = g.node('ShaderNodeMapRange', interpolation_type=kind)
    for i, q in enumerate((x, a, b, lo, hi)): g.put(n.inputs[i], q)
    return Sock(g, n.outputs[0], 'f')
def linear(a, b, x, lo=0.0, hi=1.0): return smooth(a, b, x, lo, hi, 'LINEAR')
def mix(a, b, t):
    if not any(isinstance(q, Sock) for q in (a, b, t)): return tuple(x + (y - x) * t for x, y in zip(a, b)) if isinstance(a, tuple) else a + (b - a) * t
    g = G(a, b, t); v = any(isinstance(q, (tuple, list)) or (isinstance(q, Sock) and q.k == 'v') for q in (a, b)); n = g.node('ShaderNodeMix', data_type='RGBA' if v else 'FLOAT', clamp_factor=True); g.put(n.inputs[0], t); i = 6 if v else 2
    g.put(n.inputs[i], a); g.put(n.inputs[i + 1], b); return Sock(g, n.outputs[2 if v else 0], 'v' if v else 'f')
def clamp(x, a=0.0, b=1.0): g = G(x, a, b); return g.op('MINIMUM', g.op('MAXIMUM', x, a), b)
def mx(a, b): return G(a, b).op('MAXIMUM', a, b)
def mn(a, b): return G(a, b).op('MINIMUM', a, b)
def absf(a): return a.g.op('ABSOLUTE', a)
def sqrt(a): return a.g.op('SQRT', a)
def fract(a): return a.g.op('FRACT' if a.k == 'f' else 'FRACTION', a)
def floor(a): return a.g.op('FLOOR', a)
def sin(a): return a.g.op('SINE', a)
def less(a, b): return G(a, b).op('LESS_THAN', a, b)
def greater(a, b): return G(a, b).op('GREATER_THAN', a, b)
def inv(a): return 1.0 - a
def screen(a, b): return 1.0 - (1.0 - a) * (1.0 - b)
def noise(v, scale=1.0, detail=2.0, rough=.5, distort=0.0, lac=2.0, dim='3D', color=False):
    g = G(v); n = g.node('ShaderNodeTexNoise', noise_dimensions=dim); g.put(n.inputs['Vector'], v)
    for k, q in (('Scale', scale), ('Detail', detail), ('Roughness', rough), ('Lacunarity', lac), ('Distortion', distort)): g.put(n.inputs[k], q)
    return Sock(g, n.outputs[1 if color else 0], 'v' if color else 'f')
def voronoi(v, scale=1.0, feature='F1', rnd=1.0, smoothness=.5, dim='3D', out='Distance', detail=0.0):
    g = G(v); n = g.node('ShaderNodeTexVoronoi', voronoi_dimensions=dim, feature=feature); g.put(n.inputs['Vector'], v)
    for k, q in (('Scale', scale), ('Randomness', rnd), ('Smoothness', smoothness), ('Detail', detail)):
        if k in n.inputs: g.put(n.inputs[k], q)
    r = [Sock(g, n.outputs[o], 'v' if o in ('Color', 'Position') else 'f') for o in (out if isinstance(out, (tuple, list)) else [out])]
    return r if isinstance(out, (tuple, list)) else r[0]
def rot2(v, a):
    """rotates (x, y) by a, radians"""
    g = G(v); n = g.node('ShaderNodeVectorRotate', rotation_type='Z_AXIS'); g.put(n.inputs['Vector'], v); g.put(n.inputs['Angle'], a); return Sock(g, n.outputs[0], 'v')

# -------------------------------------------------------------------------------------------------------- shared inputs
class C:
    """everything a material needs to know about the point it is shading"""
    def __init__(c, g):
        c.g = g; c.P = g.pos(); c.seed = g.attr('seed'); s = c.seed
        c.Q = c.P + vec(s * 13.7, s * 31.1 - 7.0, s * 57.3)                                     # 3D coordinates with a random offset per plate
        c.uv = g.uv('UVMap'); c.edge = g.attr('edge'); c.sides = g.attrv('sides'); c.strip = g.attrv('strip'); cu = g.attrv('curv'); c.convex, c.concave = cu.x, cu.y
        p1, p2 = g.attrv('p1'), g.attrv('p2'); c.trim, c.orn, c.weark = p1.x, p1.y, p1.z; c.grimek, c.rustk, c.etch = p2.x, p2.y, p2.z
        if 'ao' in g.maps: m = g.image(g.maps['ao'], g.uv('Atlas'), ext='EXTEND'); c.ao, c.tight, c.drip = m.x, m.y, m.z
        else:
            def a(d): n = g.node('ShaderNodeAmbientOcclusion', samples=8); n.inputs['Distance'].default_value = d; return Sock(g, n.outputs['AO'], 'f')
            c.ao, c.tight, c.drip = a(.09), a(.014), c.seed * 0.0
        c.up = g.nrm().z
        # fine-tuned noises every material shares
        c.big = noise(c.Q, 7.0, 2, .5); c.mid = noise(c.Q, 26.0, 3, .55); c.fine = noise(c.Q, 120.0, 3, .6); c.grit = noise(c.Q, 460.0, 2, .6)
    def scratch(c, k=1.0, rot=0.0, shift=0.0): return c.g.lib('scratch', rot2(c.uv / SCRATCH_TILE * k + vec(c.seed * 17.3 + shift, c.seed * 5.9 + shift * .37), c.seed * 6.0 + rot))

def finish(g, color, metal, rough, height=None, emission=None, alpha=None, bump=1.0):
    """wires a Principled BSDF and remembers the raw channels for bake.py"""
    out = g.node('ShaderNodeOutputMaterial'); out.name = 'OUT'; b = g.node('ShaderNodeBsdfPrincipled'); b.name = 'BSDF'; g.put(b.inputs['Base Color'], color); g.put(b.inputs['Metallic'], metal); g.put(b.inputs['Roughness'], rough)
    if height is not None:
        n = g.node('ShaderNodeBump'); g.put(n.inputs['Height'], height); n.inputs['Strength'].default_value = bump; n.inputs['Distance'].default_value = 1.0; g.nt.links.new(n.outputs[0], b.inputs['Normal'])
    if emission is not None: g.put(b.inputs['Emission Color'], emission); b.inputs['Emission Strength'].default_value = 1
    if alpha is not None: g.put(b.inputs['Alpha'], alpha)
    g.nt.links.new(b.outputs[0], out.inputs[0])
    for name, v in (('BAKE_color', color), ('BAKE_orm', vec(alpha if isinstance(alpha, Sock) else g.pos().x * 0.0 + (1.0 if alpha is None else alpha), rough, metal)), ('BAKE_emit', emission)):
        if v is None: continue
        e = g.node('ShaderNodeEmission'); e.name = name; g.put(e.inputs[0], v)
    return dict(color=color, metal=metal, rough=rough, height=height)

# -------------------------------------------------------------------------------------------------------------- metals
# linear reflectances. dark..light = patina range, warm = heat and age, edge = freshly rubbed metal, rough = (polished, matt)
STEEL = dict(dark=(.085, .096, .120), light=(.285, .310, .355), warm=(.225, .200, .172), edge=(.62, .625, .635), grime=(.014, .0105, .008), rough=(.27, .60), wear=1.0, coat=0.0)
BLACK = dict(dark=(.044, .049, .063), light=(.135, .146, .180), warm=(.115, .092, .078), edge=(.52, .54, .58), grime=(.006, .005, .005), rough=(.32, .64), wear=.85, coat=1.0)
GOLD = dict(dark=(.40, .205, .050), light=(.84, .53, .175), warm=(.62, .29, .070), edge=(1.0, .78, .38), grime=(.022, .012, .006), rough=(.22, .50), wear=.7, coat=0.0)
BRASS = dict(dark=(.23, .135, .045), light=(.54, .37, .14), warm=(.36, .175, .06), edge=(.88, .68, .34), grime=(.016, .011, .006), rough=(.26, .56), wear=.8, coat=0.0)
IRON = dict(dark=(.066, .062, .060), light=(.170, .160, .155), warm=(.150, .098, .066), edge=(.46, .45, .44), grime=(.012, .009, .007), rough=(.40, .74), wear=.8, coat=0.0)

def wear_masks(c, k=1.0):
    """worn: bare bright metal on rims, ridges and corners.  cav: dirt that stays in recesses.  Both 0..1, with ragged borders"""
    n = c.mid * .6 + c.fine * .4; w = c.weark * k; lazy = noise(c.Q + 2.3, 13.0, 2)
    rim = smooth(linear(.35, .65, lazy, .0035, .0110), .0004, c.edge + (n - .5) * .014); roll = smooth(.0004, -.0012, c.edge) * smooth(.30, .50, n + w * .10)
    ridge = smooth(24.0, 95.0, c.convex + (n - .5) * 90.0); worn = clamp(mx(mx(rim * .85, roll), ridge) * smooth(.24, .60, n + w * .13) * w)
    cav = smooth(.90, .34, c.tight + (n - .5) * .45); cav = mx(cav, smooth(22.0, 110.0, c.concave + (n - .5) * 70.0)); cav = mx(cav, smooth(.80, .20, c.ao + (c.mid - .5) * .6) * .9)
    return worn, clamp(cav * c.grimek)

def battered(c, hammer, dents, scratches, pits, cav):
    """what tools and enemies did to the sheet: height in metres and the masks that follow from it"""
    warp = c.Q + (noise(c.Q, 16.0, 1, color=True) - .5) * .016; r = {}
    f = voronoi(warp, 44.0, 'SMOOTH_F1', smoothness=.35); g = voronoi(warp + 5.0, 83.0, 'SMOOTH_F1', smoothness=.35); much = smooth(.30, .66, noise(c.Q + 8.0, 6.5, 1)) * .85 + .15          # planishing: overlapping shallow dishes
    r['facet'] = f; h = (f * f * .00200 + g * g * .00055) * much * hammer + (noise(c.Q, 9.0, 1.5, .45) - .5) * .0042
    d, col = voronoi(c.Q + (c.mid - .5) * .012, 8.0, out=('Distance', 'Color')); hit = greater(col.x, 1.0 - .34 * dents); rad = .13 + col.y * .16                                                    # blows: a dish with a raised, rubbed lip
    dish = smooth(1.0, .0, d / rad) * hit; lip = smooth(.55, .95, d / rad) * smooth(1.45, 1.0, d / rad) * hit; h = h - dish * (.0010 + col.z * .0022) + lip * .00035; r['lip'] = lip; r['dish'] = dish
    d2, c2 = voronoi(c.Q + 3.1, 38.0, out=('Distance', 'Color')); ding = smooth(.20, .02, d2) * greater(c2.x, 1.0 - .20 * dents); h = h - ding * (.00018 + c2.y * .00040); r['ding'] = ding
    s1, s2 = c.scratch(.62), c.scratch(1.35, 1.1, .31); where = smooth(.42, .62, noise(c.Q, 11.0, 2) + dish * .15); cuts = mx(s1.y, s2.y * .8) * where * scratches; r['cut'] = cuts; r['burr'] = mx(s1.z, s2.z * .7) * where * scratches
    r['old'] = smooth(.46, .56, noise(c.Q + 6.0, 14.0, 1)); r['fine'] = s2.x * smooth(.35, .65, c.mid) * scratches                                                               # old cuts are full of dirt, new ones shine
    pit = smooth(.57, .70, noise(c.Q, 260.0, 2, .55)) * smooth(.50, .68, c.mid * .5 + c.big * .25 + cav * .35) * pits; r['pit'] = pit
    r['h'] = h - cuts * .00065 + r['burr'] * .00022 - r['fine'] * .00003 - pit * .00030; return r

def metal(g, pal, hammer=1.0, scratches=1.0, dents=1.0, gild=True, pits=1.0):
    c = C(g); worn, cav = wear_masks(c, pal['wear']); b = battered(c, hammer, dents * c.weark, scratches, pits, cav); h = b['h']; r0, r1 = pal['rough']; soot = pal['coat']
    # --- patina: every plate a little lighter or darker, clouds, stains with dark outlines, water marks running down
    own = fract(c.seed * 91.7) - .5; cloud = noise(c.Q, 13.0, 9, .72, .35); stain = noise(c.Q + 4.4, 8.0, 8, .60, .5); ring = smooth(.016, .0, absf(stain - .56)); blot = smooth(.555, .570, stain); run = noise(c.Q * (75.0, 75.0, 4.5), 1.0, 3, .6)
    tone = clamp(smooth(.34, .66, cloud) * .66 + (c.fine - .5) * .50 + (c.grit - .5) * .35 + own * .30 + (run - .5) * .40 + b['facet'] * .16 - blot * .16); base = mix(pal['dark'], pal['light'], tone)
    base = mix(base, pal['warm'], smooth(.46, .66, noise(c.Q + 3.7, 7.0, 8, .68)) * .60); base = base * (1.0 - ring * .22)
    rough = clamp(mix(r1, r0, smooth(.32, .74, cloud * .75 + own * .12 + (1.0 - b['facet']) * .16 + (c.fine - .5) * .35)) + blot * .07 + (c.grit - .5) * .14 + b['fine'] * .06)
    if soot: thin = smooth(.57, .72, noise(c.Q, 27.0, 5, .68) + worn * .14 + smooth(24.0, 80.0, c.convex) * .10 + b['lip'] * .08) * .55; base = mix(base, (.27, .285, .32), thin * smooth(.3, .6, c.fine)); rough = mix(rough, .34, thin)      # blackening is rubbed off in patches
    # --- bare metal on edges, lips of dents and in fresh cuts
    fresh = b['cut'] * (1.0 - b['old']); bare = clamp(mx(mx(worn, fresh), b['lip'] * smooth(.40, .62, c.fine) * .8) + b['burr'] * .5 + b['fine'] * (.10 + .16 * soot) + b['ding'] * .25); base = mix(base, mix(pal['edge'], pal['light'], c.grit * .55), bare); rough = mix(rough, r0, bare * .85)
    # --- oil and soot in recesses, rust where water stood, drips under rivets, dust on top
    rn = noise(c.Q, 62.0, 5, .70); wet = c.drip * mix(.45, 1.0, smooth(.25, .60, noise(c.Q * (240.0, 240.0, 6.0), 1.0, 2))); rust = clamp((smooth(.52, .68, rn * .66 + cav * .30 + wet * .42 + (cloud - .5) * .25) + b['pit'] * .7) * c.rustk * (1.0 - .9 * worn))
    grime = clamp(mx(mx(cav * smooth(.10, .46, c.mid * .5 + c.fine * .5 + .08), wet * .85), b['cut'] * b['old']) + b['pit'] * .3) * (1.0 - worn * .75)
    base = mix(base, mix((.028, .011, .005), (.170, .060, .017), smooth(.35, .7, rn + (c.grit - .5) * .3)), rust * .75); base = mix(base, pal['grime'], grime * .92); dust = smooth(.50, .95, c.up) * smooth(.40, .70, c.mid * .6 + c.fine * .4) * c.grimek * .22; base = mix(base, (.13, .115, .095), dust)
    m = clamp(1.0 - grime * .85 - rust * .70 - dust * .8); rough = mix(mix(mix(rough, .84, grime * .85), .80, rust * .8), .88, dust)
    # --- gilded border with chased ornament
    if gild:
        o, band = ornament(c); relief = o.x; ground = smooth(.34, .10, relief); nn = c.mid * .5 + c.fine * .5
        gone = smooth(.53, .66, nn + smooth(.0020, -.0030, c.edge) * .16 + smooth(.75, 1.0, relief) * .06 + b['cut'] * .5 + c.weark * .06 - .05); gold = mix(mix(GOLD['dark'], GOLD['light'], clamp(relief * .55 + tone * .6)), GOLD['edge'], smooth(.62, 1.0, relief) * .6 * smooth(.3, .6, c.fine))
        gg = clamp(ground * .88 + cav * .55); gold = mix(gold, GOLD['grime'], gg * .93); gr = mix(mix(.42, .24, relief) + (c.grit - .5) * .12, .82, gg); under = mix(base, mix(pal['dark'], pal['edge'], smooth(.6, 1.0, relief) * .7), .55)
        cover = band * (1.0 - gone); base = mix(base, mix(under, gold, 1.0 - gone), band); rough = mix(rough, gr, cover); m = mix(m, 1.0 - gg * .75, cover); h = h + band * ((relief - .35) * .00080 + (noise(c.Q, 900.0, 1) - .5) * .00016 * ground - gone * .00006)
        e, em = etching(c); base = mix(base, mix(pal['grime'], pal['edge'], e * .55), em * .62); rough = mix(rough, mix(.72, r0, e), em * .7); h = h + em * e * .00022
    return finish(g, base, clamp(m), clamp(rough, .14, .95), h)

def ornament(c):
    """relief strip that follows the border. Returns the texture and the band mask"""
    da, db = c.sides.x, c.sides.y; w = mx(c.trim, .001); side = less(da, db); across = clamp(mix(db, da, side) / w, .004, .996); along = mix(absf(c.strip.x), absf(c.strip.y), side) / w / ORN_LEN + floor(c.seed * 8.0) * .125
    row = (len(ORN) - 1.0 - c.orn + across) / len(ORN); t = c.g.lib('orn', vec(along, row)); band = less(c.edge, c.trim) * greater(c.trim, .0011); plain = less(c.orn, -.5)
    # corners get a boss instead of cut-off foliage
    a, b = da / w, db / w; corner = less(da, c.trim) * less(db, c.trim); dx, dy = a - .5, b - .5; r = sqrt(dx * dx + dy * dy); boss = mx(smooth(.24, .02, r), smooth(.07, .0, absf(r - .36)) * .85); rel = mix(t.x, boss, corner)
    fl = mx(smooth(.045, .0, absf(across - .05)), smooth(.045, .0, absf(across - .95))) * .9; rel = mix(rel, mx(fl, .42), plain)
    # on the rolled rim there is only gilding
    rim = less(c.edge, 0.0); rel = mix(rel, .8, rim); return vec(rel, t.y, t.z), band
def etching(c):
    t = c.g.lib('panel', c.strip / PANEL_TILE * (1.0, 1.0, 0.0) + vec(c.seed * 0.0 + .5, .5)); fade = smooth(.004, .010, c.edge - c.trim); return smooth(.10, .45, t.x), clamp(c.etch * fade * smooth(.22, .5, c.mid + .1))

def steel(g): return metal(g, STEEL)
def dark(g): return metal(g, BLACK, scratches=1.15)
def iron(g): return metal(g, IRON, pits=1.6)
def gold(g): return metal(g, GOLD, hammer=.6, gild=False, pits=.4)
def brass(g): return metal(g, BRASS, hammer=.6, gild=False, pits=.5)

# -------------------------------------------------------------------------------------------------------- soft materials
def leather(g, a=(.016, .0085, .0055), b=(.072, .036, .019), raw=(.21, .130, .072)):
    """thick strap leather: pebbled grain, creases across the strap, rubbed pale at the edges, a row of stitches along both borders"""
    c = C(g); worn, cav = wear_masks(c, 1.0); lx, ly = less(c.sides.x, 5.0), less(c.sides.y, 5.0); far = 9.0; dx, dy = mix(far, c.sides.x, lx), mix(far, c.sides.y, ly); side = less(dx, dy); across = mn(dx, dy); along = mix(c.strip.x, c.strip.y, side); has = mx(lx, ly)
    crease = smooth(.030, .0, absf(noise(vec(along * 1.0 + c.seed * 9.0, across * .16, c.seed) + (c.fine - .5) * .004, 70.0, 2, .5) - .5)) * smooth(.50, .62, c.big * .5 + c.mid * .5); fold = noise(c.Q, 42.0, 4, .60); grain = voronoi(c.Q + (c.grit - .5) * .0006, 720.0, 'SMOOTH_F1', smoothness=.7); crack = smooth(.055, .0, voronoi(c.Q + (noise(c.Q, 90.0, 2, color=True) - .5) * .010, 310.0, 'DISTANCE_TO_EDGE')) * smooth(.55, .72, c.mid + worn * .2)
    st = fract(along / .0058); line = absf(across - .0042); sw = smooth(.00085, .00045, line) * smooth(.10, .20, st) * smooth(.90, .80, st) * has; groove = smooth(.0017, .0005, line) * has; hole = smooth(.0011, .0006, line) * mx(smooth(.12, .02, st), smooth(.88, .98, st)) * has
    tone = clamp(smooth(.30, .70, c.mid) * .55 + (c.fine - .5) * .5 + (c.big - .5) * .9 + .12); col = mix(a, b, tone); s1 = c.scratch(1.3, .7); rub = clamp(mx(worn * .9, smooth(.52, .72, fold + (c.fine - .5) * .4) * .55) * (.55 + .45 * smooth(.35, .6, c.fine)) + s1.y * .6 + s1.x * .15)
    col = mix(col, raw, rub * .60); col = mix(col, (.006, .0038, .0028), clamp(crease * .75 + crack * .6 + cav * .9 + groove * .55 + hole)); col = mix(col, mix((.13, .10, .062), (.045, .032, .020), c.fine), sw * .9)
    rough = mix(mix(.42, .70, smooth(.3, .7, fold)), .84, clamp(rub * .8 + cav * .7)) + (c.grit - .5) * .08; h = (fold - .5) * .0016 - crease * .00070 - crack * .00022 + grain * .00016 - groove * .00050 + sw * .00080 - hole * .0006 - s1.y * .00035
    return finish(g, col, 0.0, clamp(rough, .3, .95), h)

def cloth(g, a, b, mud=(.040, .028, .019), wet=(.012, .0065, .0060)):
    """heavy wool. Vertical folds that faded where they catch the light, stains, a stitched hem, mud and water climbing up from below (v = 0 of the cloth grid)"""
    c = C(g); w = g.lib('weave', c.uv / WEAVE_TILE); uv = g.uv('Atlas'); s = c.seed; big = noise(c.Q, 4.2, 6, .62, .4); n = c.mid * .6 + c.fine * .4; grid = greater(g.attr('tear'), .0005); v = mix(1.0, uv.y, grid)
    fold = noise(vec(uv.x * 7.0 + s * 9.0 + (big - .5) * .5, uv.y * .55 + s * 4.0), 1.0, 3, .55); high = smooth(.50, .72, fold); low = smooth(.48, .30, fold); fade = smooth(.46, .66, noise(c.Q + 2.0, 6.5, 7, .66))
    climb = v + (big - .5) * .34 + (n - .5) * .20 + (fold - .5) * .16; damp = smooth(.40, .06, climb); splash = greater(voronoi(c.Q + (c.fine - .5) * .02, 60.0, out='Color').x, linear(.0, .55, v, .62, 1.02)) * smooth(.40, .20, voronoi(c.Q + (c.fine - .5) * .02, 60.0)); dirt = clamp(mx(smooth(.24, .02, climb), splash * .8) * smooth(.30, .55, n))
    thread = clamp(w.x * .38 + (w.z - .5) * .30 + (c.fine - .5) * .8 + (c.mid - .5) * .4 + .22); col = mix(a, b, thread); col = col * (.66 + .42 * smooth(.32, .68, big) + .34 * high - .36 * low); col = mix(col, mix(b, (.24, .155, .125), .55), clamp(fade * .22 + high * .22) * smooth(.3, .6, c.fine))
    stain = smooth(.545, .575, noise(c.Q + 7.0, 5.0, 7, .58)); col = col * (1.0 - stain * .32); col = mix(col, wet, clamp(damp * .72 + (1.0 - c.ao) * .45)); col = mix(col, mud, dirt * .75)
    # a turned and stitched border on both sides, 2.4 cm wide
    e = mn(uv.x, 1.0 - uv.x) + (n - .5) * .004; seam = smooth(.0050, .0015, absf(e - .034)) * grid; roll = smooth(.036, .028, e) * grid; col = col * (1.0 - seam * .6) * (1.0 + roll * .12)
    rough = clamp(mix(.94, .58, damp * smooth(.42, .62, n)) - w.x * .06 + dirt * .1, .4, 1.0); h = w.x * .00055 + (noise(c.Q, 240.0, 3, .7) - .5) * .0006 + (noise(c.Q, 24.0, 3) - .5) * .0040 + (fold - .5) * .006 + roll * .0012 - seam * .0010 + dirt * .0006
    return finish(g, col, 0.0, rough, h, alpha=tears(c))
def tears(c):
    """rags: long tongues at the hem, slits that open downwards, moth holes, loose threads. Only on Cloth_* grids (attribute tear > 0), v = 1 is the pinned row"""
    t = c.g.attr('tear'); uv = c.g.uv('Atlas'); s = c.seed; n = noise(vec(uv.x + s * 9.1, uv.y * .35 + s * 3.3), 5.0, 5, .66); tongue = noise(vec(uv.x * 1.0 + s * 5.0, s), 9.0, 2, .5); teeth = noise(vec(uv.x + s * 2.0, s + 3.0), 46.0, 3, .7); thread = noise(vec(uv.x + (n - .5) * .02, uv.y * .02 + s), 240.0, 1)
    edge = t * (n * .35 + tongue * .80 + teeth * .28 + thread * .10 - .42); hem = greater(uv.y, edge)
    d = noise(vec(uv.x * 1.15 + (n - .5) * .045, uv.y * .10 + s * 7.0), 5.2, 1) - .5; reach = noise(vec(uv.x * 2.0 + s, s), 3.0, 1); slit = less(absf(d) - (thread - .5) * .006, (edge + t * (.55 + reach * .75) - uv.y) * .034)                         # wedge: closed at the top, wide at the hem
    hole = greater(noise(vec(uv.x + s * 2.0, uv.y * 1.35, s), 11.0, 5, .62) + smooth(.0, .7, uv.y) * .10, .322); return mix(1.0, hem * hole * (1.0 - slit), greater(t, .001))
def cloth_red(g): return cloth(g, (.048, .0040, .0050), (.29, .021, .018))
def cloth_black(g): return cloth(g, (.0125, .0115, .0135), (.078, .071, .076), (.050, .040, .031), (.0080, .0068, .0070))

def mail(g):
    """only for looks inside Blender: the game uses a tiling texture (bake.py, tile sets)"""
    c = C(g); worn, cav = wear_masks(c); t = g.lib('mail', c.uv / detail.MAIL_TILE[0]); col = mix((.02, .02, .022), mix((.10, .105, .115), (.38, .39, .41), t.z * .6 + c.mid * .4), t.y * smooth(.2, .7, t.x)); return finish(g, mix(col, STEEL['grime'], cav * .7), smooth(.2, .5, t.x), mix(.7, .38, t.x), t.x * .003)
def wood(g):
    """old oak. Grain runs along the long side (v of the metric UV)"""
    c = C(g); worn, cav = wear_masks(c); u = c.uv + (noise(c.Q, 6.0, 2, color=True) - .5) * .030; s = c.seed * 40.0; ring = noise(vec(u.x * 55.0, u.y * 2.2, s), 1.0, 4, .60, .8); fibre = noise(vec(u.x * 620.0, u.y * 16.0, s), 1.0, 3, .6); vein = smooth(.36, .62, ring)
    crack = smooth(.018, .0, absf(noise(vec(u.x * 60.0, u.y * .9, s + 5.0), 1.0, 1, .5) - .5)) * smooth(.50, .60, noise(vec(c.uv.x * 14.0, c.uv.y * 3.0, s), 1.0, 2)); knot = smooth(.06, .02, voronoi(vec(c.uv.x * 5.0, c.uv.y * 2.4, s), 1.0))
    col = mix(mix((.020, .0115, .0070), (.120, .070, .040), clamp(vein * .75 + (fibre - .5) * .7 + (c.big - .5) * .5)), (.105, .092, .078), smooth(.45, .7, noise(c.Q + 2.0, 7.0, 5, .66)) * .55); col = mix(col, (.23, .165, .105), worn * .6); col = mix(col, (.0045, .0032, .0025), clamp(crack + knot * .7 + cav * .85))
    return finish(g, col, 0.0, clamp(mix(.74, .92, ring) + (fibre - .5) * .10), (ring - .5) * .0008 + (fibre - .5) * .00020 - crack * .0020)
def bone(g):
    c = C(g); worn, cav = wear_masks(c); col = mix((.26, .20, .125), (.60, .52, .38), c.mid * .6 + c.fine * .4); return finish(g, mix(col, (.05, .032, .018), cav * .85), 0.0, mix(.45, .75, c.fine), (c.fine - .5) * .0006)
def glass(g):
    c = C(g); worn, cav = wear_masks(c); return finish(g, mix((.10, .022, .010), (.02, .012, .008), cav), 0.0, mix(.08, .35, smooth(.5, .8, c.mid)), (c.mid - .5) * .0004)
def void(g): c = C(g); return finish(g, c.P * 0.0 + (.0015, .0015, .002), 0.0, .95)
def glow(rgb, dark, k):
    def f(g): c = C(g); n = noise(c.Q, 60.0, 3, .6); e = mix(.55, 1.15, n) * k; return finish(g, mix(dark, tuple(min(q * .4, 1) for q in rgb), n), 0.0, .35, (n - .5) * .0004, emission=(c.P * 0.0 + rgb) * e)
    return f
MATERIALS = dict(steel=steel, dark=dark, iron=iron, gold=gold, brass=brass, leather=leather, leather_black=lambda g: leather(g, (.010, .0085, .0080), (.050, .040, .035), (.17, .135, .105)), cloth_red=cloth_red, cloth_black=cloth_black, mail=mail, wood=wood, bone=bone, glass=glass, black=void, void=void,
                 glow_blue=glow((.35, .72, 1.0), (.05, .08, .1), 1.0), glow_red=glow((1.0, .06, .02), (.1, .01, .0), 1.0), glow_gold=glow((1.0, .62, .16), (.1, .06, .01), 1.0), glow_fire=glow((1.0, .30, .04), (.1, .03, .0), 1.0))
ALIAS = dict(cloth='cloth_red', cape='cloth_red', silver='steel', plate='steel', strap='leather', rope='leather', blackened='dark', gilt='gold', eyes='glow_red')
METALS = {'steel', 'dark', 'iron', 'gold', 'brass', 'mail'}
def kind(name): n = name.split('.')[0].split('@')[0]; n = ALIAS.get(n, n); return n if n in MATERIALS else None

def steady():
    """Cycles compiles its Metal kernels anew (minutes!) for every new combination of shader features in the scene. A speck of a triangle that
    uses all of them keeps the combination the same for every bake of everybody, so it is compiled once and then comes from the cache."""
    if bpy.data.objects.get('_steady'): return
    m = bpy.data.materials.new('_steady'); m.use_nodes = True; g = Graph(m); P = g.pos(); a = g.node('ShaderNodeAmbientOcclusion', samples=1); v = voronoi(P, 5.0, 'SMOOTH_F1') + voronoi(P, 5.0, 'DISTANCE_TO_EDGE') + voronoi(P, 5.0, 'F2'); lp = Sock(g, g.node('ShaderNodeLightPath').outputs[0], 'f')
    o_ = g.node('ShaderNodeOutputMaterial'); b = g.node('ShaderNodeBsdfPrincipled'); g.put(b.inputs['Base Color'], noise(P) * Sock(g, a.outputs['AO'], 'f') + lp * .01); b.inputs['Alpha'].default_value = .5; n = g.node('ShaderNodeBump'); g.put(n.inputs['Height'], v); g.nt.links.new(n.outputs[0], b.inputs['Normal'])
    e = g.node('ShaderNodeEmission'); s = g.node('ShaderNodeAddShader'); g.nt.links.new(b.outputs[0], s.inputs[0]); g.nt.links.new(e.outputs[0], s.inputs[1]); g.nt.links.new(s.outputs[0], o_.inputs[0])
    me = bpy.data.meshes.new('_steady'); me.from_pydata([(90, 90, -90), (90.001, 90, -90), (90, 90.001, -90)], [], [(0, 1, 2)]); me.materials.append(m); bpy.context.scene.collection.objects.link(bpy.data.objects.new('_steady', me))

def build(name, maps=None, suffix=''):
    """makes (or refreshes) the material. maps: {'ao': image} with ao, contact ao and drips on UV layer 'Atlas'"""
    k = kind(name); m = bpy.data.materials.get(name + suffix) or bpy.data.materials.new(name + suffix); m.use_nodes = True; m['smith'] = k; g = Graph(m, maps); MATERIALS[k](g); steady(); return m
