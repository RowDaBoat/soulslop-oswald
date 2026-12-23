"""The arcade letters of src/ui/retro/fonts.ts as a web font, for the loading screen and the page of the last resort, which must work without a script.
One em is eight pixels: crisp at every font size that is a multiple of eight.   python3 src/ui/art/pixel-face.py   (then build-boot.mjs, which puts it into index.html)"""
import pathlib
import re

from fontTools.fontBuilder import FontBuilder
from fontTools.pens.ttGlyphPen import TTGlyphPen

here = pathlib.Path(__file__).parent
text = (here / '../retro/fonts.ts').read_text().split('export const ARCADE')[1].split('export const')[0]
UNIT, BASE = 128, 7   # font units per pixel, rows above the base line


def outlines(bits):
    """closed paths around the set pixels, corners only. The filled side lies to the right"""
    edges = {}
    for x, y in bits:
        for a, b, free in (((x, y), (x + 1, y), (x, y - 1)), ((x + 1, y), (x + 1, y + 1), (x + 1, y)),
                           ((x + 1, y + 1), (x, y + 1), (x, y + 1)), ((x, y + 1), (x, y), (x - 1, y))):
            if free not in bits:
                edges.setdefault(a, []).append(b)
    while edges:
        start = at = next(iter(edges)); path, way = [], None
        while True:
            ends = edges[at]
            # where two pixels touch by a corner only, turn right: each keeps its own path
            end = ends[0] if len(ends) == 1 or way is None else next(e for e in ends if (e[0] - at[0], e[1] - at[1]) == (-way[1], way[0]))
            ends.remove(end)
            if not ends:
                del edges[at]
            step = (end[0] - at[0], end[1] - at[1])
            if step != way:
                path.append(at)
            at, way = end, step
            if at == start:
                break
        first = (path[1][0] - path[0][0], path[1][1] - path[0][1])
        if (first[0] > 0) - (first[0] < 0) == way[0] and (first[1] > 0) - (first[1] < 0) == way[1]:
            path.pop(0)
        yield path


glyphs, widths, cmap = {'.notdef': TTGlyphPen(None).glyph(), 'space': TTGlyphPen(None).glyph()}, {'.notdef': (8 * UNIT, 0), 'space': (8 * UNIT, 0)}, {32: 'space', 160: 'space'}
for m in re.finditer(r"""(?:'(\\?.)'|"(')"): \[(\d+), (\d+), '([0-9a-f]+)'\]""", text):
    char = (m[1] or m[2])[-1]; w, adv, rows = int(m[3]), int(m[4]), m[5]; n = (w + 3) // 4; bits = set()
    for y in range(len(rows) // n):
        v = int(rows[y * n:y * n + n], 16)
        bits |= {(x, y) for x in range(w) if v >> (n * 4 - 1 - x) & 1}
    pen = TTGlyphPen(None)
    for path in outlines(bits):
        pen.moveTo((path[0][0] * UNIT, (BASE - path[0][1]) * UNIT))
        for x, y in path[1:]:
            pen.lineTo((x * UNIT, (BASE - y) * UNIT))
        pen.closePath()
    name = f'uni{ord(char):04X}'; glyphs[name] = pen.glyph(); widths[name] = (adv * UNIT, min((x for x, _ in bits), default=0) * UNIT); cmap[ord(char)] = name
f = FontBuilder(8 * UNIT, isTTF=True)
f.setupGlyphOrder(list(glyphs)); f.setupCharacterMap(cmap); f.setupGlyf(glyphs); f.setupHorizontalMetrics(widths)
f.setupHorizontalHeader(ascent=BASE * UNIT, descent=-UNIT); f.setupOS2(sTypoAscender=BASE * UNIT, sTypoDescender=-UNIT, usWinAscent=BASE * UNIT, usWinDescent=UNIT)
f.setupNameTable({'familyName': 'Hud Arcade', 'styleName': 'Regular', 'licenseDescription': 'SIL Open Font License 1.1. Drawn after a pixel font under the same licence, see docs/credits/ui.md'})
f.setupPost(keepGlyphNames=False); f.font.flavor = 'woff2'; f.save(here / 'arcade.woff2')
print('arcade.woff2', (here / 'arcade.woff2').stat().st_size, 'bytes,', len(cmap) - 2, 'letters')
