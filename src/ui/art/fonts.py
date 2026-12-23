"""Subsets the hud's typefaces (all SIL OFL 1.1, see docs/credits/ui.md) to what the game prints.
   python3 -I src/ui/art/fonts.py <folder with the original google/fonts files> public/assets/ui/fonts"""
import sys, os
from fontTools.ttLib import TTFont
from fontTools.subset import Subsetter, Options
from fontTools.varLib import instancer
src, out = sys.argv[1], sys.argv[2]
TEXT = ''.join(chr(c) for c in range(0x20, 0x7f)) + '\u00a0\u00b7\u00d7\u2013\u2014\u2018\u2019\u201c\u201d\u2026\u2212'
JOBS = [
    ('cinzel/Cinzel-wght.ttf', 'cinzel.woff2', dict(wght=(400, 700)), 'kern liga'),
    ('ebgaramond/EBGaramond-wght.ttf', 'ebgaramond.woff2', dict(wght=(400, 600)), 'kern liga smcp c2sc lnum onum pnum tnum case'),
    ('ebgaramond/EBGaramond-Italic-wght.ttf', 'ebgaramond-italic.woff2', dict(wght=400), 'kern liga'),
]
for f, name, axes, feats in JOBS:
    font = TTFont(os.path.join(src, f))
    o = Options(); o.flavor = 'woff2'; o.layout_features = feats.split(); o.hinting = False; o.desubroutinize = True; o.name_IDs = [0, 1, 2, 3, 4, 5, 6, 13, 14]; o.notdef_outline = True
    s = Subsetter(o); s.populate(unicodes=[ord(c) for c in TEXT]); s.subset(font)
    font = instancer.instantiateVariableFont(font, axes); font.flavor = 'woff2'
    p = os.path.join(out, name); font.save(p); print(name, os.path.getsize(p), 'glyphs', len(font.getGlyphOrder()))
