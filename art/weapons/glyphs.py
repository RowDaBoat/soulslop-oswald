"""The priory cipher: an invented script for sword and mace. Staves, crescents, lancet arches, rings and dots, drawn as polylines in a unit box
(x across 0..1, y up 0..1). It resembles no living or historical alphabet on purpose."""
import math
import numpy as np
def arc(cx, cy, r, a0, a1, n=9, ry=None): t = np.radians(np.linspace(a0, a1, n)); return np.stack([cx + r * np.cos(t), cy + (ry or r) * np.sin(t)], 1)
def dot(x, y, r=.035): return arc(x, y, r, 0, 360, 5)
L = lambda *p: np.array(p, float)
LANCET = np.concatenate([L((.12, 0), (.12, .52)), arc(.88, .52, .76, 180, 120, 6)[1:], arc(.12, .52, .76, 60, 0, 6), L((.88, .52), (.88, 0))])
def spiral(cx, cy, r0, r1, a0, a1, n=22): t = np.linspace(0, 1, n); a = np.radians(a0 + (a1 - a0) * t); r = r0 + (r1 - r0) * t; return np.stack([cx + r * np.cos(a), cy + r * np.sin(a)], 1)
GLYPHS = [
    [L((.30, 0), (.30, 1)), L((.30, .92), (.86, .70)), L((.30, .60), (.70, .44)), dot(.80, .16)],                         # banner
    [LANCET, L((.50, .06), (.50, .44)), dot(.50, .62)],                                                                    # arch with a candle
    [L((.5, 0), (.5, .42)), arc(.5, .70, .28, 0, 360, 13), dot(.5, .70)],                                                  # eye on a stem
    [arc(.46, .5, .44, 52, 308, 13), arc(.68, .5, .35, 78, 282, 11), L((.88, .06), (.88, .94))],                             # sickle and stave
    [arc(.5, .78, .22, 0, 360, 13), L((.5, .56), (.5, 0)), L((.5, .06), (.84, .06)), L((.5, .27), (.74, .27))],                 # key
    [L((.5, 1), (.12, .5), (.5, 0), (.88, .5), (.5, 1)), L((.5, .26), (.5, .74))],                                         # shut lozenge
    [L((.5, 0), (.5, 1)), arc(.5, .98, .40, 205, 335, 7), arc(.5, .52, .40, 205, 335, 7)],                                 # two bowls on a stave
    [L((.08, .10), (.08, .84), (.30, .46), (.50, 1), (.70, .46), (.92, .84), (.92, .10), (.08, .10))],                         # crown
    [arc(.5, .34, .34, 180, 360, 9), L((.16, .34), (.16, 1)), L((.84, .34), (.84, .80)), dot(.5, .56)],                      # hook and bead
    [L((.5, .02), (.5, .76)), arc(.5, .40, .38, 180, 360, 9), arc(.5, .88, .12, 0, 360, 9), L((.26, .62), (.74, .62))],    # anchor
    [spiral(.5, .48, .46, .07, 80, 650)],                                                                                  # whirl
    [L((.14, 0), (.14, .72), (.38, .72), (.38, 1)), L((.62, .84), (.62, .50), (.86, .50), (.86, 0)), dot(.5, .2)],         # broken tower
    [L((.5, 0), (.5, .60)), L((.14, .60), (.86, .60)), L((.14, .60), (.14, 1)), L((.86, .60), (.86, 1)), dot(.5, .86)],    # chalice
    [arc(.5, .04, .44, 0, 180, 11), arc(.5, .04, .22, 0, 180, 9), L((.5, .60), (.5, .82)), dot(.5, .95)],                   # candle on a hill
    [L((.20, 0), (.20, 1)), L((.80, 0), (.80, 1)), L((.20, .82), (.80, .18)), dot(.5, .92), dot(.5, .08)],                 # barred gate
    [L((.5, 0), (.5, 1)), L((.18, .22), (.82, .22)), L((.26, .5), (.74, .5)), L((.34, .78), (.66, .78))],                   # spire
]
def line(seq, h, w, pitch, start=0.0, sep=False):
    """glyphs in a row along +Y as seen on a blade held upright: every glyph stands across the row (its up is -X). returns polylines in (x, y), and the end"""
    out = []; y = start
    for g in seq:
        for p in GLYPHS[g % len(GLYPHS)]: out.append(np.stack([h / 2 - p[:, 1] * h, y + p[:, 0] * w], 1))
        y += pitch
        if sep: out.append(np.stack([[0, 1e-5], [y - (pitch - w) / 2, y - (pitch - w) / 2]], 1))
    return out, y
