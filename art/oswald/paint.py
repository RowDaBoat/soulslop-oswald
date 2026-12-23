"""PAINT: Oswald's own finishes, written in the shader language of art/smith/materials.py.

os_black   blackened steel, hammered and cut. Borders, rims and the drawings (attribute aux.x = signed distance to them) carry thick fire gilding, chased and worn through
os_gold    parts that are gilded all over: crown, collars, halo
os_iron    chains, inner faces       os_steel   the trophy of another man       os_leather / os_lining   straps, gloves, padding

Attributes on top of the shared ones: aux = (distance to the gilded drawing, position along a thorn 0..1, how well the gold holds or -1 on the face of a break), scar = (distance to a sword cut, its strength and width, distance to the middle of a stab in units of its size),
strip.z = distance to the ridge down the middle of a plate, sides.z = distance to its lower border, curv.z = how much darker this piece is than the others, tear = 1 where a piece was hacked out of the border
"""
import os
import bpy
import materials as M
from materials import *
import orn
STRIPS = M.ORN + orn.ROWS                                                                             # the borders: the shared strips, then his own
def ornament(c):
    """materials.ornament with his own strips behind the shared ones"""
    da, db = c.sides.x, c.sides.y; w = mx(c.trim, .001); side = less(da, db); across = clamp(mix(db, da, side) / w, .004, .996); along = mix(absf(c.strip.x), absf(c.strip.y), side) / w / ORN_LEN + floor(c.seed * 8.0) * .125; n, k = len(M.ORN), len(orn.ROWS)
    a = c.g.lib('orn', vec(along, (n - 1.0 - c.orn + across) / n)); im = bpy.data.images.get('lib_oswald')
    if not im: im = bpy.data.images.load(orn.PATH if os.path.exists(orn.PATH) else orn.make()); im.name = 'lib_oswald'; im.colorspace_settings.name = 'Non-Color'
    t = mix(a, c.g.image(im, vec(along, (k - 1.0 - (c.orn - n) + across) / k), 'Linear'), greater(c.orn, n - .5)); band = less(c.edge, c.trim) * greater(c.trim, .0011); plain = less(c.orn, -.5)
    a, b = da / w, db / w; corner = less(da, c.trim) * less(db, c.trim); dx, dy = a - .5, b - .5; r = sqrt(dx * dx + dy * dy); boss = mx(smooth(.24, .02, r), smooth(.07, .0, absf(r - .36)) * .85); rel = mix(t.x, boss, corner)
    fl = mx(smooth(.045, .0, absf(across - .05)), smooth(.045, .0, absf(across - .95))) * .9; rel = mix(rel, mx(fl, .42), plain); return vec(mix(rel, .8, less(c.edge, 0.0)), t.y, t.z), band
# three fires, equally bright: grey from the scale, blue from the oil, brown from old rust that was rubbed off again
BLACK_ = dict(dark=(.0315, .0302, .0296), light=(.0950, .0905, .0860), blue=((.0270, .0305, .0385), (.0800, .0900, .1090)), brown=((.0400, .0300, .0225), (.1180, .0885, .0655)), warm=(.084, .056, .038), edge=(.52, .50, .47), grime=(.0050, .0040, .0034), rough=(.25, .63), wear=.90, coat=1.0)
IRON_ = dict(dark=(.030, .029, .030), light=(.098, .093, .090), warm=(.095, .056, .036), edge=(.42, .41, .40), grime=(.008, .006, .005), rough=(.38, .70), wear=.85, coat=0.0)
OLD_ = dict(dark=(.085, .092, .108), light=(.265, .275, .295), warm=(.190, .140, .098), edge=(.60, .60, .60), grime=(.012, .0085, .006), rough=(.34, .66), wear=1.1, coat=0.0)
GOLD_ = dict(deep=(.47, .235, .058), dark=(.58, .305, .068), light=(.98, .640, .205), edge=(1.0, .785, .385), grime=(.0165, .0085, .0042), copper=(.40, .150, .048))

def gilding(c, relief, tone, cav, worn, scarred, keep=0.0):
    """fire gilding: thick, reddish in the depth, pale where hands rubbed it. The ground between the ornaments is gold, too, only matt and dirty. Returns colour, roughness, metalness, how much of it is left, height"""
    nn = c.mid * .55 + c.fine * .45; patch = noise(c.Q + 9.0, 17.0, 5, .62, .3); lost = clamp(smooth(.555, .640, patch * .62 + nn * .30 + relief * .040 + worn * .115 + (c.weark - 1.0) * .05 - keep * .10) + scarred)
    blush = smooth(.42, .70, noise(c.Q + 2.7, 9.0, 4, .6)); gold = mix(GOLD_['dark'], GOLD_['light'], clamp(relief * .46 + tone * .50 + .12)); gold = mix(gold, GOLD_['copper'], blush * .34 * (1.0 - relief * .6)); gold = mix(gold, GOLD_['edge'], clamp(smooth(.58, 1.0, relief) * .38 + worn * .48) * smooth(.25, .60, c.fine))
    ground = smooth(.42, .12, relief); dirt = clamp(ground * smooth(.38, .64, nn + (.5 - c.tight) * .5) * .56 + cav * .72); gold = mix(gold, GOLD_['deep'], ground * .72); gold = mix(gold, GOLD_['grime'], dirt * .80); tarnish = smooth(.55, .75, noise(c.Q + 6.1, 38.0, 4, .7)) * .30; gold = mix(gold, GOLD_['grime'], tarnish * (1.0 - worn))
    rough = clamp(mix(mix(mix(.50, .24, relief), .17, worn), .58, ground * .7) + (c.grit - .5) * .12 + tarnish * .35); rough = mix(rough, .78, dirt * .8); return gold, rough, 1.0 - dirt * .45, 1.0 - lost, (c.grit - .5) * .00006 - lost * .00016 + ground * (noise(c.Q, 900.0, 1) - .5) * .00020

def scars(c):
    """cuts of swords and axes: a groove with raised, torn lips. Stabs: a slot that went through, its edges bent in"""
    s = c.g.attrv('scar'); d = absf(s.x + (c.fine - .5) * .0010 + (c.mid - .5) * .0008); k = s.y; w = .30 + 1.15 * k; cut = smooth(.0021, .0003, d / w) * clamp(k * 1.5); lip = smooth(.0043, .0021, d / w + (c.mid - .5) * .0024) * smooth(.0008, .0018, d / w) * clamp(k * 1.2) * smooth(.47 - .12 * k, .62 - .10 * k, c.mid * .5 + c.fine * .5); near = smooth(.0068, .0022, d / mix(.8, 1.5, k) + (c.mid - .5) * .005) * clamp(k * 1.4)
    r = s.z + (c.fine - .5) * .22 + (c.mid - .5) * .20; hole = smooth(1.02, .92, r); ring = smooth(1.9, 1.1, r) * smooth(.95, 1.05, r); return cut, clamp(lip + ring * .8), clamp(near + smooth(2.3, 1.5, r)), hole, ring, k

def foliage(c):
    """etched scrolls: the line swells and thins like one that a hand drew, and it is lost where the plate was rubbed"""
    t = c.g.lib('panel', c.strip / PANEL_TILE * (1.0, 1.0, 0.0) + vec(c.seed * 0.0 + .5, .5)); fade = smooth(.004, .010, c.edge - c.trim); thick = noise(c.Q + 3.3, 24.0, 2, .5); lo = linear(.32, .68, thick, .44, .04); lost = smooth(.50, .60, noise(c.Q + 7.7, 12.0, 4, .62) + smooth(.030, .004, c.g.attrv('strip').z) * .16)
    return smooth(lo, lo + .22, t.x), clamp(c.etch * 1.15 * fade * (1.0 - lost) * smooth(.24, .46, c.mid + .1))

def plate(g, pal, solid=False, scratches=.34, hammer=1.0, dents=1.0, pits=1.0, gild=True):
    c = C(g); worn, cav = wear_masks(c, pal['wear']); b = battered(c, hammer, dents * c.weark, scratches, pits, cav); h = b['h']; r0, r1 = pal['rough']; soot = pal['coat']; nn = c.mid * .5 + c.fine * .5; aux = g.attrv('aux'); cut, lip, near, hole, ring_, force = scars(c); raw = smooth(.30, .66, g.attr('tear') + (nn - .5) * .95); rd, low = g.attrv('strip').z, g.attrv('sides').z
    # ---- the skin of the steel: clouds, stains with dark outlines, water marks. Every plate comes out of another fire
    own = fract(c.seed * 91.7) - .5; cloud = noise(c.Q, 13.0, 9, .72, .35); stain = noise(c.Q + 4.4, 8.0, 8, .60, .5); ring = smooth(.016, .0, absf(stain - .56)); blot = smooth(.555, .570, stain); run = noise(c.Q * (75.0, 75.0, 4.5), 1.0, 3, .6)
    tone = clamp(smooth(.32, .68, cloud) * .64 + (c.fine - .5) * .46 + (c.grit - .5) * .32 + own * .30 + (run - .5) * .40 + b['facet'] * .18 - blot * .16); dk, lt = pal['dark'], pal['light']
    if 'blue' in pal:
        hue = noise(c.Q + 11.0, 5.2, 4, .58, .4) + own * .16; to_blue, to_brown = smooth(.535, .640, hue), smooth(.475, .385, hue); dk, lt = [mix(mix(x, u, to_blue), w, to_brown) for x, u, w in zip((dk, lt), pal['blue'], pal['brown'])]
    base = mix(dk, lt, tone); base = mix(base, pal['warm'], smooth(.46, .66, noise(c.Q + 3.7, 7.0, 8, .68)) * .42); base = base * (1.0 - ring * .25)
    # ---- what oil, sleeves and rain have polished: the middle of every plate, both sides of its ridge, the lip above the lower border. In patches as wide as a hand, so that they carry over the length of the hall
    patch = noise(c.Q + 1.9, 8.3, 3, .52, .3); halo = smooth(.034, .003, rd + (c.mid - .5) * .016); open_ = smooth(.42, .88, c.ao + (c.big - .5) * .25) * smooth(.004, .040, c.edge - c.trim); high = clamp(open_ * .62 + halo * .46 + smooth(.024, .004, low - c.trim) * .34 * smooth(.30, .75, c.ao)); shine = smooth(.375, .625, patch * .62 + cloud * .26 + own * .10 + (c.fine - .5) * .16 + (high - .5) * .16)
    base = base * mix(.96, 2.65, high * mix(.45, 1.0, shine)) if soot else base * mix(.95, 1.25, high)
    shade = g.attrv('curv').z; base = base * (1.0 - shade * .55)
    rough = clamp(mix(r1, r0, shine) + shade * .08 + blot * .06 + (c.grit - .5) * .13 + b['fine'] * .06 - b['facet'] * .05)
    oxide = shine * 0.0      # Blackened steel wears a skin of oxide. A mirror as dark as this one shows nothing but the dark hall: the skin scatters a little light, and that is what gives belly and arms their form
    if soot: thin = smooth(.56, .72, noise(c.Q, 27.0, 5, .68) + worn * .16 + smooth(24.0, 80.0, c.convex) * .11 + b['lip'] * .08) * .50; base = mix(base, (.190, .187, .184), thin * .75 * smooth(.3, .6, c.fine)); rough = mix(rough, .34, thin); oxide = mix(.42, .24, shine) * (1.0 - thin)
    # foliage bitten into the large fields: the blacking is gone, a breath of gold is left in the lines
    old, c.strip = c.strip, g.attrv('field') * 1.35; e, em = foliage(c); c.strip = old; em = em * (1.0 - smooth(-.0060, -.0022, aux.x)); base = mix(base, mix(pal['grime'], mix((.23, .185, .115), GOLD_['dark'], smooth(.42, .58, noise(c.Q + 5.0, 14.0, 4, .6))), e), em * mix(.62, 1.0, e)); rough = mix(rough, mix(.72, .28, e), em * .8); h = h + em * (e - .4) * .00060
    # ---- bare metal: rubbed edges, dents, cuts, the points of the thorns, and a line of steel along the ridge that runs down the middle of a plate
    tip = smooth(.38, 1.0, aux.y + (nn - .5) * .42); line_ = linear(.36, .64, noise(c.Q + 5.5, 27.0, 5, .70), -.0014, .0019); keel_ = smooth(.0009, .0, rd - line_ + (c.fine - .5) * .0042 + (c.grit - .5) * .0016 - b['fine'] * .0012) * smooth(.36, .54, nn + halo * .03 + .03);      # nobody drew it with a ruler
    fresh = b['cut'] * (1.0 - b['old']); bare = clamp(mx(mx(worn, fresh), b['lip'] * smooth(.36, .70, nn) * .34) + b['burr'] * .5 + b['fine'] * (.10 + .14 * soot) + b['ding'] * .25 + tip * .62); bare = clamp(mx(mx(bare, keel_ * .88), mx(cut * .92, lip * .90)))
    base = mix(base, mix(pal['edge'], pal['light'], c.grit * .55), bare); inner = smooth(.62, .95, cut) * .85; base = mix(base, pal['grime'], inner); rough = mix(mix(rough, r0 + .03, bare * .85), .85, inner); h = h - cut * (.0011 + .0013 * force) + lip * .00062 - hole * .0030 + ring_ * .00050
    # where a piece was hacked out of the border: grey, granular, darkened again long ago. Only the lip itself still shines
    burr_ = smooth(.0058, .0024, absf(c.g.attrv('scar').x) + (nn - .5) * .0030); crumb = noise(c.Q, 210.0, 4, .72); old_ = mix((.022, .0195, .0180), (.165, .156, .148), smooth(.36, .66, crumb * .6 + c.fine * .4)); old_ = mix(old_, (.088, .036, .014), smooth(.50, .64, noise(c.Q + 8.0, 70.0, 4, .7)) * .55); base = mix(base, old_, raw * (1.0 - burr_ * .80)); rough = mix(rough, mix(.62, .44, crumb), raw * (1.0 - burr_ * .6)); h = h + raw * ((crumb - .5) * .00090 + (noise(c.Q + 2.0, 95.0, 3, .6) - .5) * .0014)
    # ---- soot and oil in recesses, rust where water stood, dust on top
    rn = noise(c.Q, 62.0, 5, .70); wet = c.drip * mix(.40, 1.0, smooth(.25, .60, noise(c.Q * (240.0, 240.0, 6.0), 1.0, 2))); rust = clamp((smooth(.53, .69, rn * .66 + cav * .30 + wet * .46 + (cloud - .5) * .25) + b['pit'] * .6) * c.rustk * (1.0 - .9 * bare)); grime = clamp((mx(mx(cav * smooth(.10, .46, nn + .08), wet * .45), b['cut'] * b['old']) + b['pit'] * .3) * (1.0 - worn * .75))
    base = mix(base, mix((.026, .010, .0045), (.150, .052, .015), smooth(.35, .7, rn + (c.grit - .5) * .3)), rust * .66); base = mix(base, pal['grime'], grime * .93); dust = smooth(.55, .95, c.up) * smooth(.40, .70, nn) * c.grimek * .16; base = mix(base, (.115, .100, .080), dust)
    m = clamp(1.0 - grime * .85 - rust * .66 - dust * .8) * (1.0 - oxide * (1.0 - bare) * (1.0 - raw)); rough = mix(mix(mix(rough, .84, grime * .85), .80, rust * .8), .88, dust)
    floor_ = c.P.z + (c.mid - .5) * .055 + (c.fine - .5) * .030; splash = smooth(.34, .20, voronoi(c.Q + (c.fine - .5) * .02, 46.0)) * greater(voronoi(c.Q + (c.fine - .5) * .02, 46.0, out='Color').x, linear(.02, .34, c.P.z, .55, 1.01)); mud = clamp(mx(smooth(.046, .006, floor_) * smooth(.26, .50, nn + (1.0 - c.tight) * .3), splash * .75) * (1.0 - bare * .7)); mud = mud * less(c.P.z, .36)      # what he waded through
    base = mix(base, mix((.020, .0145, .0100), (.098, .076, .054), smooth(.35, .65, c.fine * .6 + c.grit * .4)), mud * .88); m = m * (1.0 - mud * .9); rough = mix(rough, .90, mud * .9); h = h + mud * (c.fine - .30) * .00090
    # ---- gilding
    if gild or solid:
        if solid: o, band = ornament(c); relief = mix(clamp(.62 + (nn - .5) * .5 + smooth(10.0, 70.0, c.convex) * .3), o.x, band); mask = c.P.x * 0.0 + 1.0; h = h * .55 + band * (o.x - .35) * .00100
        else:
            o, band = ornament(c); e = c.edge; inside = smooth(-.00025, .00040, aux.x + (c.fine - .5) * .0014 + (c.mid - .5) * .0008); crest = clamp(.50 + aux.x * 95.0 + (nn - .5) * .35); relief = mix(crest, o.x, band); mask = mx(band, inside); h = h + band * (o.x - .35) * .00125 + inside * .00030
            line = smooth(.00150, .00050, absf(e - c.trim - .0034)) * greater(c.trim, .0060); base = mix(base, pal['grime'], line * .85); rough = mix(rough, .8, line * .8); h = h - line * .00055                                      # a graver followed the border
            deep = linear(.35, .65, noise(c.Q + 4.0, 30.0, 2), .55, 1.45); seam = smooth(.0021, .0006, absf(aux.x + .0006) / deep) * smooth(-.004, -.0004, aux.x); base = mix(base, pal['grime'], seam * (1.0 - inside) * .85); h = h - seam * (1.0 - inside) * deep * .00042                    # and every drawing: sometimes he pressed harder
        gc, gr, gm, left, gh = gilding(c, relief, tone, cav, clamp(worn + lip + keel_ * .6), clamp(near * 1.1 + mud * .5 + raw * 1.4), mx(aux.z, 0.0)); cover = mask * left; under = mix(base, mix(pal['dark'], pal['edge'], smooth(.6, 1.0, relief) * .6), .5 * mask); base = mix(mix(base, under, mask * (1.0 - mx(near, raw))), gc, cover); rough = mix(rough, gr, cover); m = mix(m, gm, cover); h = h + gh * mask
        veil = wet * mask * smooth(.30, .62, nn + wet * .25) * .62; base = mix(base, mix((.020, .0075, .0032), (.105, .036, .011), smooth(.35, .7, rn)), veil); rough = mix(rough, .80, veil); m = m * (1.0 - veil * .7)
    base = mix(base, (.0012, .0010, .0010), hole); m = m * (1.0 - hole); rough = mix(rough, .95, hole)
    # ---- where a thorn or a ray has snapped off: grainy, dark iron, a few crystals still catch the light, rust in the pits
    snap = smooth(-.15, -.75, aux.z); grain = noise(c.Q, 520.0, 3, .75); lump = noise(c.Q + 1.7, 150.0, 3, .6); fc = clamp(smooth(.40, .66, grain) * .8 + smooth(.50, .70, lump) * .35); face = mix(mix((.012, .010, .009), (.105, .098, .092), fc), (.40, .385, .36), smooth(.62, .72, grain) * .7); face = mix(face, (.085, .034, .013), smooth(.48, .62, noise(c.Q + 8.0, 90.0, 4, .7)) * .55)
    base = mix(base, face, snap); m = mix(m, clamp(.45 + fc * .5), snap); rough = mix(rough, mix(.82, .46, fc), snap); h = mix(h, (grain - .5) * .00075 + (lump - .5) * .0016, snap)
    return finish(g, base, clamp(m), clamp(rough, .15, .95), h)

M.MATERIALS.update(os_black=lambda g: plate(g, BLACK_), os_gold=lambda g: plate(g, BLACK_, solid=True, hammer=.5, dents=.5), os_iron=lambda g: plate(g, IRON_, gild=False, pits=1.5), os_steel=lambda g: plate(g, OLD_, gild=False, pits=1.4, dents=1.5),
                   os_leather=lambda g: M.leather(g, (.0135, .0068, .0042), (.066, .031, .0155), (.19, .115, .062)), os_lining=lambda g: M.leather(g, (.006, .0045, .004), (.028, .020, .016), (.075, .055, .042)), os_void=M.void)
KIND = dict(steel='os_black', gold='os_gold', iron='os_iron', lining='os_lining', leather='os_leather', black='os_void', trophy='os_steel')
M.METALS.update({'os_black', 'os_gold', 'os_iron', 'os_steel'})
