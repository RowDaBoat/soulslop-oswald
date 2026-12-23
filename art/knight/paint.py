"""PAINT: the knight's own finishes on top of art/smith/materials.py.

kn_steel    hammered, oil-blackened gunmetal. Rubbed bright in places on rims and corners, black in hollows, sword cuts, etched border bands (black ground, no gold), breath holes
kn_brass    old latten: brown in the recesses, dull gold where it is touched
kn_leather  dark harness leather, kn_glove the darker, softer one of the gloves
kn_wool     the cowl, same colours as the cape (wool.py)
"""
import materials as M
from materials import *
STEEL_ = dict(dark=(.068, .075, .091), light=(.228, .242, .270), warm=(.165, .138, .113), edge=(.362, .368, .378), crest=(.225, .232, .246), grime=(.0085, .0070, .0058), rough=(.33, .51), worn=.25, wear=1.0, sheen=(.238, .247, .266))
BRASS_ = dict(dark=(.105, .058, .021), light=(.33, .205, .072), warm=(.20, .085, .036), edge=(.62, .45, .21), crest=(.46, .32, .135), grime=(.010, .007, .005), rough=(.32, .54), worn=.25, wear=.85, sheen=(.40, .262, .100))

def kn_metal(g, pal, hammer=1.0, scratches=1.0, dents=1.0, pits=1.0, band=True):
    c = C(g); nn = c.mid * .55 + c.fine * .45; w = c.weark * pal['wear']; kn = g.attrv('kn'); dim, rimk, hid = kn.x, kn.y, kn.z; kl = g.attrv('kl'); lift, broad, keel = kl.x, kl.y, kl.z      # gain and width of the bright strokes (finish.LIFT), crest of a comb or keel (1 in a strip of 5 mm).   value and share of bright rim of this plate (finish.LOOK), part that lies under the next plate at rest
    # ---- wear: rims are rubbed bright only where something touches them: corners, the outer side of the limbs, and stretches of 3 to 8 cm that differ from plate to plate. In between they are as dark as the rest.
    # The bright line is 0.5 to 3 mm wide. Flutes are polished less than rims, and never along their whole length
    nz = g.nrm(); outer = smooth(-.10, .85, nz.x * (greater(c.P.x, 0.0) * 2.0 - 1.0)); corner = smooth(.052, .010, mx(c.sides.x, c.sides.y)); low = noise(c.Q + 7.7, 19.0, 2, .5); low2 = noise(c.Q + 31.3, 27.0, 2, .5)
    gate = smooth(.462, .545, low + corner * .16 + (outer - .5) * .10 + (nn - .5) * .16 - (1.0 - rimk) * .125); wide = mix(.0008, .0030, smooth(.38, .64, low2 + corner * .10)); wide = mix(wide, mix(.0024, .0052, smooth(.40, .62, low2)), broad); rim = smooth(wide * 1.25, wide * .45, c.edge + (nn - .5) * .0034) * greater(c.edge, -.0002) * gate
    roll = smooth(.0002, -.0020, c.edge) * mix(.12, .96, gate) * smooth(.24, .46, nn + (gate - .5) * .2); flute = smooth(34.0, 130.0, c.convex + (nn - .5) * 95.0) * smooth(.47, .60, low2 + (nn - .5) * .25 + (outer - .5) * .06) * greater(c.edge, .0030)
    dull = smooth(.0010, -.0014, c.edge) * (1.0 - gate) * (.45 + .55 * smooth(1.0, .5, rimk))            # a rolled rim nobody touches is as black as the hollow behind it: a bright tube of even width would draw an outline round every plate
    crown = keel * smooth(.445, .505, low * .7 + low2 * .3 + (nn - .5) * .10); worn = clamp(mx(mx(rim, roll), crown) * smooth(.16, .42, c.fine * .5 + c.mid * .5 + w * .10) * w);      # the comb is rubbed bright in stretches of a finger's length
    polished = clamp(flute * smooth(.26, .60, c.fine * .5 + c.mid * .5 + w * .10) * w * .85)
    cav = mx(smooth(.90, .34, c.tight + (nn - .5) * .34) * .95, mx(smooth(20.0, 150.0, c.concave + (nn - .5) * 60.0) * .80, smooth(.62, .12, c.ao + (c.mid - .5) * .45) * .52)); cav = clamp(cav * c.grimek)
    # ---- form: planished in overlapping dishes, blows with a raised bright lip, thin blade cuts (old ones hold dirt, fresh ones shine), pitting
    b = M.battered(c, hammer * .62, dents * c.weark * .55, scratches * .80, pits, cav); h = b['h'] + b['cut'] * .00036 - b['burr'] * .00012 + b['pit'] * .00016; fresh = b['cut'] * (1.0 - b['old'])
    ga = c.g.attrv('gash'); gq = absf(ga.x) + (c.fine - .5) * .16; gm = ga.y; groove = smooth(1.05, .10, gq) * smooth(.0, .25, gm); lip = smooth(2.15, 1.40, gq) * smooth(.85, 1.20, gq) * smooth(.05, .4, gm) * (.45 + .55 * smooth(-.5, .5, ga.x)); shine = smooth(.47, .56, noise(c.Q + 3.1, 48.0, 2, .5) + (gm - .5) * .06); core = smooth(.62, .12, gq) * smooth(.1, .5, gm) * mix(1.0, .55, shine); h = h - groove * (gm * .6 + .4) * .0018 + lip * .00055 - ga.z      # the big blows (battle.py): more metal piled up on one side
    # ---- colour: oil-blackened skin with clouds, stains with a dark outline and water marks; every plate comes from another batch
    own = fract(c.seed * 91.7) - .5; cloud = noise(c.Q, 13.0, 9, .72, .35); stain = noise(c.Q + 4.4, 8.0, 8, .60, .5); ring = smooth(.016, .0, absf(stain - .56)); blot = smooth(.555, .570, stain); run = noise(c.Q * (75.0, 75.0, 4.5), 1.0, 3, .6)
    tone = clamp(smooth(.32, .68, cloud) * .62 + (c.fine - .5) * .42 + (c.grit - .5) * .30 + own * .34 + (run - .5) * .34 + b['facet'] * .18 - blot * .14); calm = clamp((lift - 1.0) * .34); tone = mix(tone, .43, calm); base = mix(pal['dark'], pal['light'], tone); base = mix(base, pal['warm'], smooth(.46, .68, noise(c.Q + 3.7, 7.0, 8, .68)) * .50 * (1.0 - calm * .75));      # light steel shows its clouds twice as much as dark steel: calmer there, or the form drowns in marble
    base = base * (1.0 - ring * .24)
    # what lies open towards a border is rubbed smoother and lighter over 1 to 2 cm, what lies below the next plate stays dull and dark. No line, a slope: it keeps the lames apart at five metres
    shade = smooth(.80, .34, c.ao + (nn - .5) * .20); sheen = clamp(smooth(.0215, .0020, c.edge + (nn - .5) * .011) * (1.0 - shade) * (.42 + .58 * gate) * w * mix(.45, 1.0, rimk)); base = mix(base * (1.0 - shade * .34), pal['sheen'], sheen * .62)
    r0, r1 = pal['rough']; rough = clamp(mix(r1, r0, smooth(.30, .74, cloud * .75 + own * .12 + (1.0 - b['facet']) * .16 + (c.fine - .5) * .30)) + blot * .06 + (c.grit - .5) * .12 + b['fine'] * .05 + shade * .05); rough = mix(rough, r0, sheen * .75)
    bare = clamp(mx(mx(mx(worn, fresh), mx(groove * mix(.16, .90, shine), lip * mix(.10, .85, shine))), b['lip'] * smooth(.40, .62, c.fine) * .45) + b['burr'] * .45 + b['fine'] * .12 + b['ding'] * .20); base = mix(base, pal['crest'], polished * (1.0 - bare)); base = mix(base, mix(pal['edge'], pal['light'], c.grit * .45), bare); rough = mix(mix(rough, r0, polished * .7), pal['worn'], bare * .90)
    # ---- rust where water stood, oil and soot in the recesses, dust on top
    rn = noise(c.Q, 62.0, 5, .70); rust = clamp((smooth(.54, .72, rn * .64 + cav * .20 + (cloud - .5) * .24) + b['pit'] * .55) * c.rustk * (1.0 - .88 * worn)); grime = clamp((mx(mx(cav * smooth(.08, .46, nn + .06), b['cut'] * b['old']), core * .88) + b['pit'] * .3) * (1.0 - worn * .75))
    base = mix(base, mix((.024, .0095, .0045), (.125, .044, .013), smooth(.35, .7, rn + (c.grit - .5) * .3)), rust * .60); base = mix(base, pal['grime'], grime * .93); dust = smooth(.55, .95, c.up) * smooth(.40, .72, nn) * c.grimek * .18; base = mix(base, (.11, .10, .085), dust)
    m = clamp(1.0 - grime * .82 - rust * .58 - dust * .8); rough = mix(mix(rough, .80, grime * .85), .78, rust * .7); rough = mix(rough, .85, dust)
    # ---- etched band along the border: acid-blackened ground, the figure stands in rubbed steel
    if band:
        o, bm = ornament(c); inside = smooth(.0002, .0010, c.edge); bm = bm * inside; fig = smooth(.30, .62, o.x); gone = smooth(.60, .76, nn + b['cut'] * .4 + worn * .22); ground = mix(pal['grime'], pal['dark'], .22 + .3 * gone); figc = mix(mix(pal['dark'], pal['light'], .80), pal['edge'], fig * smooth(.3, .62, c.fine) * .30 * rimk)
        eb = mix(ground, figc, fig); eb = mix(eb, pal['grime'], grime * .75); er = mix(.68, r0 * 1.05, fig); em = mix(.90, 1.0, fig) * (1.0 - grime * .35); k = bm * (1.0 - gone * .80) * mix(.62, 1.0, rimk); base = mix(base, eb, k); rough = mix(rough, er, k); m = mix(m, em, k); h = h + bm * (fig * .00042 - .00012) * (1.0 - gone * .6)
        # bold etched foliage inside large panels, only a ghost of it left
        e, emk = etching(c); base = mix(base, mix(base * .42, pal['light'], e * .75), emk * .75); rough = mix(rough, mix(.66, r0, e), emk * .6); h = h + emk * e * .00016
    # the ground of the band has to stay metal: as an oxide it would scatter the cold light of the hall and draw a pale border round every plate. The rear plates on the mantle (share of bright rim .25) get the darkest border
    still = smooth(.40, .27, rimk) * smooth(.0098, .0080, c.edge); base = base * (1.0 - .45 * still); m = mix(m, mx(m, .90), still)
    # what slides under the next plate: never oiled, never polished, scored along the way it moves
    score = smooth(.56, .70, noise(vec(c.uv.x * 620.0, c.uv.y * 9.0, c.seed * 31.0), 1.0, 3, .6)) * smooth(.34, .62, c.mid) * hid; base = mix(base * (1.0 - .52 * hid), pal['crest'], score * .55); rough = mix(mix(rough, .60, hid * .7), .30, score * .6)
    base = base * dim * (1.0 - .50 * dull); rough = mix(rough, .66, dull * .85)
    # lighter steel where the camera needs it. Dark tones gain most, bright ones run into a limit, dirt stays as black as it is: so the relief stays. strip.z = extra roughness (finish.LIFT)
    # On these plates soot has settled along the borders nobody rubs and in the valleys of the flutes: next to it the worn stretches of the same border shine
    soil = clamp(mx(smooth(.0150, .0020, c.edge + (nn - .5) * .012) * (1.0 - gate) * .85, smooth(9.0, 46.0, c.concave + (nn - .5) * 26.0) * smooth(.36, .56, nn * .6 + low * .4)) * (1.0 - bare) * (1.0 - polished))
    up = mix(lift, 1.0 + (lift - 1.0) * .10, clamp(grime * 1.1 + cav * .30 + soil * .62)); lum = base.x * .3 + base.y * .6 + base.z * .1; base = base * (up / (1.0 + lum * (up - 1.0) * 1.25)); rough = rough + ((lift - 1.0) * .035 + c.strip.z) * (1.0 - bare)
    char = smooth(.25, .34, c.strip.z); base = base * (1.0 - .94 * char); m = m * (1.0 - char); rough = mix(rough, .93, char)      # charred to a dull black: no metal is left that could mirror a fire
    hole = clamp(c.g.attr('hole')); base = mix(base, (.0012, .0011, .0012), hole); m = m * (1.0 - hole); rough = mix(rough, .95, hole)
    return finish(g, base, clamp(m), clamp(rough, .14, .95), h)

def kn_leather(g):
    """harness leather: M.leather with the clouds taken down. A strap is one hide, dyed once: only its edges, holes and the inner side of its bends change colour"""
    c = C(g); worn, cav = wear_masks(c, 1.0); lx, ly = less(c.sides.x, 5.0), less(c.sides.y, 5.0); far = 9.0; dx, dy = mix(far, c.sides.x, lx), mix(far, c.sides.y, ly); side = less(dx, dy); across = mn(dx, dy); along = mix(c.strip.x, c.strip.y, side); has = mx(lx, ly)
    crease = smooth(.026, .0, absf(noise(vec(along * 1.0 + c.seed * 9.0, across * .16, c.seed) + (c.fine - .5) * .004, 70.0, 2, .5) - .5)) * smooth(.52, .64, c.big * .5 + c.mid * .5); fold = noise(c.Q, 42.0, 4, .60); grain = voronoi(c.Q + (c.grit - .5) * .0006, 720.0, 'SMOOTH_F1', smoothness=.7); crack = smooth(.050, .0, voronoi(c.Q + (noise(c.Q, 90.0, 2, color=True) - .5) * .010, 310.0, 'DISTANCE_TO_EDGE')) * smooth(.60, .76, c.mid + worn * .2)
    st = fract(along / .0058); line = absf(across - .0042); sw = smooth(.00085, .00045, line) * smooth(.10, .20, st) * smooth(.90, .80, st) * has; groove = smooth(.0017, .0005, line) * has; hole = smooth(.0011, .0006, line) * mx(smooth(.12, .02, st), smooth(.88, .98, st)) * has
    tone = clamp(.40 + (c.big - .5) * .55 + (c.mid - .5) * .30 + (c.fine - .5) * .22 + (fract(c.seed * 37.7) - .5) * .30); col = mix((.0165, .0085, .0052), (.0560, .0270, .0138), tone); s1 = c.scratch(1.3, .7); rim = has * smooth(.0030, .0004, across + (c.fine - .5) * .0022); rub = clamp(mx(rim * .85, worn * .7) * (.35 + .65 * smooth(.38, .62, c.mid)) + s1.y * .45 + s1.x * .12 + smooth(.60, .78, fold) * .14)
    col = mix(col, (.128, .073, .040), rub * .55); col = mix(col, (.006, .0038, .0028), clamp(crease * .70 + crack * .5 + cav * .85 + groove * .55 + hole)); col = mix(col, mix((.112, .084, .052), (.045, .032, .020), c.fine), sw * .85)
    rough = mix(mix(.44, .62, smooth(.3, .7, fold)), .80, clamp(rub * .7 + cav * .7)) + (c.grit - .5) * .07; h = (fold - .5) * .0012 - crease * .00070 - crack * .00020 + grain * .00016 - groove * .00050 + sw * .00080 - hole * .0006 - s1.y * .00035
    return finish(g, col, 0.0, clamp(rough, .3, .95), h)

def kn_wool(g):
    """thick wool of the cowl"""
    c = C(g); w = g.lib('weave', c.uv / WEAVE_TILE); big = noise(c.Q, 6.0, 4, .62, .5); nn = c.mid * .6 + c.fine * .4; val = clamp(.34 + w.x * .16 + (w.z - .5) * .16 + (nn - .5) * .9 + (big - .5) * .8); col = mix((.020, .0017, .0017), (.122, .0068, .0048), val)
    fade = clamp(smooth(8.0, 60.0, c.convex + (nn - .5) * 40.0) * .5 + (big - .45) * .9); col = mix(col, (.138, .025, .014), fade * .42); deep = clamp(smooth(.95, .35, c.tight) * .7 + smooth(.8, .2, c.ao) * .65 + smooth(10.0, 80.0, c.concave) * .5); col = mix(col, (.010, .0022, .0028), deep * .88); stain = smooth(.54, .74, noise(c.Q + 5.0, 9.0, 4, .6)); col = mix(col, (.026, .012, .008), stain * .62)
    fr = smooth(.010, .0, c.edge + (c.fine - .5) * .008); col = mix(col, (.016, .006, .005), fr * .5); h = w.x * .00016 + (c.fine - .5) * .0006 + (c.mid - .5) * .0016; return finish(g, col, 0.0, clamp(mix(.99, .95, stain) - w.x * .03, .4, 1.0), h)

def kn_glove(g):
    """deerskin glove: soft folds, black creases where the hand closes, a welted seam with stitches, a shiny dark palm from years of a sword grip. gash.x = creases, gash.y = seam (arms.glove)"""
    c = C(g); ga = c.g.attrv('gash'); cr, sm = clamp(ga.x), clamp(ga.y); nn = c.mid * .6 + c.fine * .4; grain = voronoi(c.Q + (c.grit - .5) * .0005, 820.0, 'SMOOTH_F1', smoothness=.7); fold = noise(c.Q, 46.0, 4, .60); big = noise(c.Q + 2.2, 17.0, 4, .6)
    tone = clamp(.42 + (big - .5) * .8 + (nn - .5) * .55 + (c.grit - .5) * .18); col = mix((.0210, .0118, .0076), (.0640, .0360, .0225), tone); rub = clamp(smooth(20.0, 120.0, c.convex + (nn - .5) * 60.0) * .8 + smooth(.56, .74, fold) * .35) * smooth(.30, .60, c.fine); col = mix(col, (.128, .080, .050), rub * .45)
    grip = clamp(smooth(.50, .72, noise(c.Q + 9.1, 22.0, 5, .62)) * .8 + smooth(.70, .30, c.ao) * .8); col = mix(col, (.0120, .0072, .0050), grip * .55); dark = clamp(cr * 1.15 + smooth(.75, .30, c.tight + (nn - .5) * .2) * .6); col = mix(col, (.0045, .0028, .0021), dark * .90)
    st = fract((c.strip.x + c.strip.y) / .0052); ridge = smooth(.45, .85, sm); stitch = ridge * smooth(.12, .22, st) * smooth(.88, .78, st); gutter = smooth(.05, .30, sm) * (1.0 - ridge); col = mix(col, (.0060, .0038, .0028), gutter * .75); col = mix(col, (.150, .108, .068), stitch * .60 * smooth(.25, .5, c.fine + .1))
    rough = clamp(mix(.66, .50, grip * (1.0 - dark)) + (fold - .5) * .22 + dark * .22 + (c.grit - .5) * .08, .34, .95); h = (fold - .5) * .0012 + grain * .00012 - cr * .0005 + ridge * .0003 + stitch * .0003; return finish(g, col, 0.0, rough, h)

def kn_sole(g):
    """sole leather seen from below: scoured by stone in the middle, black with wet dirt towards the border, scratches along the step, iron nails worn bright. gash.x = nails, gash.y = border (legs.sabaton)"""
    c = C(g); ga = c.g.attrv('gash'); na, bo = clamp(ga.x), clamp(ga.y); nn = c.mid * .55 + c.fine * .45; big = noise(c.Q, 15.0, 5, .62, .4); s1, s2 = c.scratch(1.2, .8), c.scratch(2.6, .5, 9.0); grit = noise(c.Q, 260.0, 2, .6)
    tone = clamp(.50 + (big - .5) * 1.3 + (nn - .5) * .8 + (grit - .5) * .35); col = mix((.0230, .0140, .0095), (.0760, .0440, .0280), tone)
    worn = clamp(smooth(.52, .70, big + (nn - .5) * .4) * smooth(.75, .35, bo) * .75 + s1.y * .55 + s2.y * .35); col = mix(col, (.1350, .0920, .0620), worn * .85)                      # scoured by stone, pale
    dirt = clamp(bo * 1.05 + smooth(.56, .30, big + (nn - .5) * .5) * .85 + smooth(.8, .3, c.ao) * .6 + s1.x * .5); col = mix(col, (.0135, .0098, .0074), dirt * .62); welt = smooth(.30, .42, bo) * smooth(.56, .44, bo); col = mix(col, (.0050, .0038, .0030), welt * .7)      # wet dirt, and the groove of the seam 5 mm inside the border
    ring = smooth(.05, .30, na) * smooth(.75, .45, na); head = smooth(.50, .80, na); col = mix(col, (.0060, .0042, .0032), ring * .85); col = mix(col, mix((.060, .056, .054), (.330, .335, .345), smooth(.35, .65, nn)), head); return finish(g, col, head * .85, clamp(mix(.82, .42, head) + (grit - .5) * .10 + dirt * .06, .3, .96), (big - .5) * .0008 + (grit - .5) * .0002 - s1.y * .0004 - s2.y * .0003 - welt * .0009 + head * .0007)

M.MATERIALS.update(kn_steel=lambda g: kn_metal(g, STEEL_), kn_brass=lambda g: kn_metal(g, BRASS_, hammer=.5, pits=.5, dents=.4, band=False), kn_leather=kn_leather,
                   kn_glove=kn_glove, kn_wool=kn_wool, kn_sole=kn_sole)
KIND = dict(steel='kn_steel', brass='kn_brass', leather='kn_leather', glove='kn_glove', cloth='kn_wool', sole='kn_sole')
M.METALS.update({'kn_steel', 'kn_brass'})
