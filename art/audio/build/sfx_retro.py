"""
The same fight on an arcade board of 1997: two-operator FM, pulse waves, a noise register, short samples at 11 kHz. Nothing here is recorded except the
voices and the crackle of the fire, which go through a coarse converter the way they did then. The game sends all of it through one more crusher and a
short echo instead of the hall.
"""
import sys
from kit import *
from chip import *

def seq(*notes):
    """(start, samples, dB) placed one after the other"""
    return mix(*[(y, g, t) for t, y, g in notes])
def nz(f0, f1, t, fall=None, short=False, curve=1.0):
    """register noise whose clock slides"""
    n = sec(t); k = np.linspace(0, 1, n) ** curve; return lfsr(f0 * (f1 / f0) ** k, n, short) * (decay(n, fall) if fall else 1)
def slide(f0, f1, t, wave=pulse, curve=1.0, **o): n = sec(t); return wave(f0 * (f1 / f0) ** (np.linspace(0, 1, n) ** curve), n, **o)
def swish(t, lo, hi, at=.4, w=.2, after=None): n = sec(t); b = bell(n, at, w, 2.0, after); return nz_curve(lo + (hi - lo) * b) * b
def nz_curve(f): return lfsr(f, len(f))
def fmbell(f, t60, t, ratio=3.53, index=3.0, fall=.15): n = sec(t); return fm(f, n, ratio, index, fall) * decay(n, t60)
def rep(x, d, n, g): return mix(*[(x, g * i, d * i) for i in range(n)])
def thump(f0=160, f1=48, t=.2, fall=.16): return drop(f0, f1, t, .02, fall)
def sampled(x, rate=11025, bits=8, pitch=0.0):
    """what a cheap converter makes of a recording"""
    y = norm(lp(semi(x, pitch), rate * .42, 4), -1); return board(y, rate, bits)
def voice(name, i, pitch=0.0, longest=1.2):
    """the voices of the realistic set, squeezed into the memory of the board"""
    p = f'{OUT}/souls/{name}_{i}.wav'; x = load(p); return fade(sampled(compress(x, -18, 4, .002, .06), pitch=pitch)[:sec(longest)], .001, .05)


# ---------------------------------------------------------------- the knight
@sound('sw_light', 4, -13)
def _(i): return swish(.2 + .015 * i, 2600, 15000 + 1500 * i, .36, .2)
@sound('sw_heavy', 3, -12)
def _(i): return mix((swish(.36, 1300, 8500 + 700 * i, .42, .2), 0), (slide(190, 70, .3, tri) * bell(sec(.3), .45, .25), -7))
@sound('sw_ghost', 2, -16)
def _(i): return seq(*[(j * .035, i_arp((77, 80, 84, 89, 92, 96)[j] + 2 * i, .09, .125), -j * 1.5) for j in range(6)])
from retro_music import i_arp, i_bell, i_brass, i_choir, i_lead, i_organ
@sound('hit_light', 5, -11)
def _(i): return mix((nz(15000, 3500, .16, .12), -2), (nz(17000 - 1500 * i, 9000, .2, .16, True), -5), (thump(220, 62, .14, .11), 0), (fmbell(420 * 1.06 ** i, .22, .25, 1.41, 5, .05), -8))
@sound('hit_heavy', 3, -10)
def _(i): return mix((nz(12000, 1500, .34, .26), -1), (nz(12000 - 1200 * i, 5000, .32, .26, True), -5), (thump(210, 42, .3, .24), 1), (fmbell(277 * 1.06 ** i, .45, .5, 1.41, 7, .09), -6))
@sound('hit_finisher', 2, -11)
def _(i): return mix((nz(9000, 700, .55, .42), -1), (thump(150, 34, .5, .42), 1), (slide(1600, 180, .34, pulse, .5, duty=.25) * decay(sec(.34), .3), -9), (rep(fmbell(587 * (1, 1.06)[i], .6, .7, 2.76, 4, .1), .09, 3, -5), -8))
@sound('shield_up', 2, -14)
def _(i): return mix((nz(3500, 6000, .07, .07), -3), (slide(150, 230, .08, pulse, duty=.5) * decay(sec(.08), .08), -4), (nz(9000, 9000, .06, .05, True), -8, .05))
@sound('shield_down', 2, -15)
def _(i): return mix((nz(5000, 2500, .07, .07), -3), (slide(210, 130, .08, pulse, duty=.5) * decay(sec(.08), .07), -5))
@sound('block', 4, -10)
def _(i): return mix((nz(10000 - 900 * i, 8000, .24, .19, True), -3), (nz(6000, 1200, .12, .09), -2), (thump(240, 70, .16, .13), 0), (fmbell(233 * 1.06 ** (i % 3), .3, .32, 1.41, 6, .06), -4))
@sound('block_heavy', 2, -9.5)
def _(i): return mix((nz(7000 - 800 * i, 5000, .4, .34, True), -3), (nz(7000, 600, .3, .24), -1), (thump(190, 36, .4, .32), 1), (fmbell(147 * 1.06 ** i, .6, .65, 1.41, 7, .12), -3))
@sound('parry', 3, -9.5, tail=False)
def _(i):
    """two bright strokes and a bell that stays. Everybody in the arcade turns round"""
    f = 1396.9 * (1, 1, .891)[i]; b = fmbell(f, 1.6, 1.9, 3.53, 3.2, .3); c = fmbell(f * 1.5, 1.3, 1.6, 3.53, 2.4, .2); spark = seq(*[(.05 + j * .028, i_arp(89 + (0, 7, 12, 19, 24)[j % 5] - 12 * (j % 2) + (0, 0, -2)[i], .05, .25), -j * 1.3) for j in range(10)])
    return fade(mix((nz(19000, 12000, .06, .05), -1), (nz(20000, 16000, .2, .16, True), -5), (b, -2), (c, -5, .055), (spark, -10), (thump(420, 110, .1, .08), -3)), .0005, .4)
@sound('parry_fail', 2, -11)
def _(i): return mix((nz(9000, 6000, .2, .16, True), -3), (slide(420, 150, .22, pulse, duty=.5) * decay(sec(.22), .2), -5), (thump(200, 60, .16, .12), 0), (nz(7000, 1500, .14, .1), -3))
@sound('parry_try', 2, -14)
def _(i): return mix((swish(.17, 1800, 9000, .35, .2), 0), (slide(330, 660 + 60 * i, .09, pulse, duty=.125) * decay(sec(.09), .09), -10, .02))
@sound('guard_break', 2, -10)
def _(i): return mix((nz(9000, 500, .7, .55), 0), (nz(6000, 3500, .5, .42, True), -5), (slide(700 - 80 * i, 70, .6, pulse, .7, duty=.5) * decay(sec(.6), .6), -5), (thump(170, 32, .5, .4), 1), (rep(fmbell(330, .2, .22, 1.41, 6, .05), .07, 4, -3), -7, .08))
@sound('step', 4, -14)
def _(i): return mix((nz(5200 + 500 * i, 1500, .05, .045), 0), (thump(150, 75, .05, .045), -3), (nz(11000, 11000, .045, .035, True), -11, .012))
@sound('plate', 3, -16)
def _(i): return rep(nz((14000, 16500, 12500)[i], 13000, .035, .03, True), .034, 2, -4)
@sound('cloth', 2, -17)
def _(i): return nz(4200 + 900 * i, 2600, .06, .055)
@sound('player_hit', 3, -9.5)
def _(i): return mix((nz(8000, 700, .32, .24), 0), (nz(6500 - 500 * i, 4000, .24, .2, True), -5), (thump(230, 40, .32, .26), 1), (slide(520, 90, .24, pulse, .6, duty=.5) * decay(sec(.24), .22), -6))
@sound('p_hurt', 4, -12)
def _(i): return voice('p_hurt', i, 1)
@sound('p_effort', 4, -13)
def _(i): return voice('p_effort', i, 1, .5)
@sound('p_heavy', 2, -12)
def _(i): return voice('p_heavy', i, 1, .8)
@sound('p_death', 1, -12.5, tail=False)
def _(i): return mix((voice('p_death', 0, .5, 1.6), 0), (echo_mono(voice('p_death', 0, .5, 1.6)), -5, .16))
def echo_mono(x, d=.16, n=4, g=-6): return rep(x, d, n, g)
@sound('p_breath', 2, -15)
def _(i): return voice('p_breath', i, 0, 1.4)
@sound('body_fall', 2, -11)
def _(i): return mix((thump(140, 40, .3, .24), 0), (nz(4500, 500, .3, .2), -2), (rep(nz(9000, 7000, .1, .08, True), .11, 3, -5), -6, .02))
@sound('body_kneel', 2, -12)
def _(i): return mix((thump(130, 52, .16, .13), 0), (nz(3500, 900, .12, .09), -3), (nz(9500 + 800 * i, 8000, .07, .06, True), -8, .02))
@sound('uncork', 1, -14)
def _(i): return mix((slide(300, 1250, .05, pulse, duty=.5) * decay(sec(.05), .06), 0), (nz(9000, 5000, .03, .025), -4))
@sound('drink', 1, -16)
def _(i): return seq(*[(j * .15, slide(210 + 24 * j, 430 + 40 * j, .085, fm, ratio=.5, index=1.6) * env(sec(.085), .004, .05, .5, .02), 0) for j in range(4)])
@sound('heal', 1, -15, tail=False)
def _(i):
    """the sound that every coin was worth"""
    up = [65, 69, 72, 77, 81, 84, 89, 93, 96, 101]; a = seq(*[(j * .055, i_arp(m, .16, .25), -j * .4) for j, m in enumerate(up)]); return fade(mix((a, -2), (a, -10, .118), (a, -15, .236), (i_choir([65, 69, 72], .9) * np.linspace(1, 0, sec(.9)), -2, .12), (rep(i_bell(101, .5), .09, 4, -4), -7, .5)), .001, .3)
@sound('flask_empty', 1, -15)
def _(i): return seq((0, pulse(196, sec(.07), .5) * env(sec(.07)), 0), (.1, pulse(147, sec(.11), .5) * env(sec(.11)), 0))
@sound('flask_drop', 1, -14)
def _(i): return mix((nz(19000, 15000, .16, .12, True), 0), (rep(fmbell(2100, .12, .14, 2.76, 3, .05), .05, 4, -3), -4))
@sound('heart', 1, -13)
def _(i): return mix((thump(110, 44, .13, .11), 0), (thump(95, 40, .15, .13), -2, .19))


# ------------------------------------------------------------------- Oswald
@sound('b_step', 4, -10)
def _(i): return mix((thump(120 - 6 * i, 30, .34, .28), 1), (nz(3000 + 300 * i, 350, .24, .17), -3), (nz(5200, 4200, .1, .08, True), -10, .02))
@sound('b_plate', 3, -15)
def _(i): return rep(nz((8200, 7000, 9300)[i], 6000, .07, .06, True), .062, 3, -4)
@sound('mace_whoosh', 3, -13.5)
def _(i): return mix((swish(1.0, 420, 4600 + 400 * i, .74, .3, .12), 0), (slide(52, 130, .95, tri) * bell(sec(.95), .76, .3, 2.0, .12), -2))
@sound('mace_circle', 2, -12.5)
def _(i): return mix((swish(.75, 500, 3600, .5, .24), -3), (swish(.85, 600, 5800 + 500 * i, .5, .24), 0, .6), (slide(50, 140, 1.4, tri) * bell(sec(1.4), .7, .3), -2))
@sound('mace_glow', 2, -16)
def _(i): t = .7; n = sec(t); return fm(np.linspace(170, 340, n) * (1, 1.12)[i], n, 2.01, 2.5) * bell(n, .4, .25) * (.6 + .4 * pulse(22, n, .5))
@sound('mace_hit', 3, -9.5)
def _(i): return mix((nz(7000 - 600 * i, 260, .8, .6, curve=.7), 0), (thump(170, 30, .6, .5), 2), (nz(5000, 3000, .34, .3, True), -7), (fmbell(98 * 1.06 ** i, .8, .85, 1.41, 7, .2), -5), (rep(nz(3000, 900, .05, .045), .085, 6, -2.4), -8, .2))
@sound('mace_slam', 2, -8.5, tail=False)
def _(i):
    n = sec(1.7); r_ = lfsr(6000 * (.04 ** np.linspace(0, 1, n)), n) * decay(n, 1.4); return fade(mix((r_, 1), (thump(190, 26, 1.1, .95), 3), (nz(4000, 2200, .5, .45, True), -7), (fmbell(65.4 * (1, 1.06)[i], 1.4, 1.5, 1.41, 8, .3), -4), (slide(900, 40, .5, pulse, .5, duty=.5) * decay(sec(.5), .5), -8), (rep(nz(2600, 700, .07, .06), .1, 9, -1.8), -8, .25)), .0005, .3)
@sound('mace_drag', 1, -19, loop=True)
def _(i): t = 1.2; n = sec(t); k = np.arange(n) / SR; x = lfsr(2600 + 900 * np.sign(np.sin(2 * np.pi * 10 * k)), n) * (.65 + .35 * np.sign(np.sin(2 * np.pi * 20 * k))); y = lfsr(7600, n, True) * (.5 + .5 * np.sign(np.sin(2 * np.pi * 10 * k + 1))); return mix((x, 0), (y, -9))
@sound('shockwave', 2, -11.5, tail=False)
def _(i): t = 1.1; n = sec(t); k = np.arange(n) / SR; return fade(mix((lfsr(1200 + 9000 * np.exp(-k / .3), n) * np.minimum(1, k / .03) * np.exp(-k / .36), 0), (fm(110 * (1 + 2.2 * np.exp(-k / .2)), n, 1.5, 4, .3) * np.exp(-k / .35), -2), (seq(*[(j * .05, i_arp(65 + (0, 5, 8, 12)[j % 4] + 12 * (j // 4), .07, .25), -j * 1.6) for j in range(12)]), -8)), .001, .3)
@sound('conjure', 3, -13, tail=False)
def _(i): b = (72, 74, 77)[i]; return fade(mix((seq(*[(j * .03, i_arp(b + (0, 5, 7, 12, 17, 19)[j % 6] + 12 * (j // 12), .05, .25), -9 + min(9, j * .7)) for j in range(20)]), -2), (i_bell(b + 24, .9), -4, .5)), .001, .15)
@sound('throw', 2, -12)
def _(i): return mix((slide(1900 + 200 * i, 420, .26, pulse, .6, duty=.25) * decay(sec(.26), .3), -4), (swish(.3, 3000, 14000, .22, .2), 0), (slide(950, 210, .26, fm, .6, ratio=2.0, index=2.0) * decay(sec(.26), .26), -5))
@sound('circlet_loop', 1, -17, loop=True)
def _(i):
    t = 1.0; n = sec(t); k = np.arange(n) / SR; trill = np.where((k * 16).astype(int) % 2 == 0, 1047.0, 1397.0); return pulse(trill, n, .25) * (.65 + .35 * np.sin(2 * np.pi * 8 * k)) * .6 + .5 * np.sin(2 * np.pi * 524 * k + 1.5 * np.sin(2 * np.pi * 1572 * k))
@sound('circlet_burst', 3, -11.5, tail=False)
def _(i): f = (96, 98, 94)[i]; return fade(mix((nz(20000, 9000, .4, .32, True), -3), (nz(14000, 2500, .22, .16), -1), (thump(240, 60, .2, .16), -1), (seq(*[(j * .036, i_arp(f - (0, 5, 8, 12, 17, 20, 24)[j % 7] - 12 * (j // 7), .07, .25), -j * 1.2) for j in range(14)]), -4), (i_bell(f, .8), -7)), .0005, .15)
@sound('tell_light', 2, -13)
def _(i): t = 1.6; return mix((slide(220, 780 + 60 * i, t, fm, 1.5, ratio=1.41, index=3.0) * bell(sec(t), .93, .5, 2.0, .035), 0), (nz(5000, 14000, t, None, True) * bell(sec(t), .93, .32, 2.0, .035), -10))
@sound('tell_heavy', 2, -12)
def _(i): t = 2.0; n = sec(t); k = np.arange(n) / SR; f = 49 * 2 ** (np.floor(k / .14) * (1.35, 1.5)[i] / 12); g = np.minimum(1, k / 1.9) ** 1.3; return mix((saw(f, n) * .6 * (.2 + .8 * g), 0), (pulse(f * 2.01, n, .25) * g * .5, -3), (seq(*[(j * .14, thump(120 + j * 6, 60, .1, .08), -12 + j) for j in range(14)]), 0))
@sound('tell_circlet', 2, -13.5, tail=False)
def _(i): q = (65, 72, 80) if i == 0 else (65, 73, 80); return fade(mix((seq(*[(j * .09, i_bell(m + 12, 1.1), 0) for j, m in enumerate(q)]), 0), (i_choir([m - 12 for m in q], 1.2) * bell(sec(1.2), .45, .4), 0), (seq(*[(j * .09 + .3, i_bell(m + 24, .7), -5) for j, m in enumerate(q)]), -3)), .001, .3)
@sound('b_grunt', 3, -12)
def _(i): return voice('b_grunt', (0, 2, 4)[i], .5, .8)
@sound('b_hurt', 3, -12)
def _(i): return voice('b_hurt', i, .5, .8)
@sound('b_roar', 2, -11.5, tail=False)
def _(i): x = voice('b_roar', i, .5, 2.4); return fade(mix((x, 0), (echo_mono(x, .2, 3), -7, .2)), .002, .6)
@sound('b_stagger', 1, -13)
def _(i): return voice('b_stagger', 0, .5, 1.3)
@sound('b_death', 1, -11, tail=False)
def _(i): x = voice('b_death', 0, 0, 3.0); return fade(mix((x, 0), (rep(x, .25, 4, -5), -5, .25)), .002, 1.0)
@sound('b_laugh', 1, -13, tail=False)
def _(i): return fade(voice('b_laugh', 0, .5, 2.6), .01, .5)
@sound('b_kneel', 2, -10.5)
def _(i): return mix((thump(105, 28, .5, .42), 1), (nz(2600, 300, .34, .24), -2), (nz(5000 - 500 * i, 4000, .16, .14, True), -8, .03))
@sound('b_fall', 1, -9, tail=False)
def _(i): return fade(mix((thump(120, 25, 1.0, .85), 2), (nz(3600, 200, .9, .65), 0), (rep(nz(5200, 4000, .16, .13, True), .19, 4, -4), -6, .04), (rep(thump(100, 34, .2, .16), .32, 2, -7), -3, .34)), .0005, .2)


# --------------------------------------------------------- room and interface
@sound('gate_open', 1, -13, tail=False)
def _(i): return fade(seq(*[(j * .14, mix((nz(5200 + 300 * (j % 2), 4200, .07, .06, True), 0), (thump(100 + 5 * j, 60, .08, .07), 0), (slide(70 + 6 * j, 78 + 6 * j, .13, pulse, duty=.5), -12)), 0) for j in range(12)]), .001, .4)
@sound('gate_close', 1, -9.5, tail=False)
def _(i): return fade(mix((slide(260, 70, .53, pulse, .6, duty=.5) * .5, -10), (nz(9000, 5000, .53, None, True) * np.linspace(.2, .6, sec(.53)), -12), (thump(150, 27, .9, .75), 2, .53), (nz(5000, 220, .8, .55), 0, .53), (nz(4200, 3000, .6, .5, True), -5, .53), (fmbell(73.4, 1.2, 1.3, 1.41, 8, .3), -4, .53), (nz(4200, 3000, .2, .16, True), -8, .7)), .001, .3)
@sound('torch', 2, -19, loop=True)
def _(i):
    # a fire that fits into two kilobytes: a slow hiss and a register click now and then
    a = load(f'{OUT}/souls/torch_{i}.wav')[:sec(3.0)]; a = hp(loopable(np.resize(a, sec(3.0)), 2.4, .3), 260); n = len(a); y = np.zeros(n)
    for j in range(17): k = sec(r(.02, 2.3)); c = nz(r(5000, 15000), 3000, .02, .016) * r(.2, 1); y[k:k + len(c)] += c
    return mix((sampled(compress(a, -26, 3, .001, .04), 11025, 7), -5), (norm(y, 0), -7))
@sound('drip', 4, -17)
def _(i): f = (900, 1180, 760, 1400)[i]; d = slide(f, f * 1.9, .05, fm, ratio=1.0, index=.8) * decay(sec(.05), .05); return mix((d, 0), (d, -9, .118), (d, -16, .236))
@sound('chain', 3, -17)
def _(i): return seq(*[(j * (.055 + .013 * ((j * 7 + i) % 3)), nz((13000, 15000, 11500)[(j + i) % 3], 11000, .045, .04, True), -abs(j - 3) * 1.6) for j in range(9)])
@sound('groan', 1, -18)
def _(i): t = 1.8; n = sec(t); return lp(fm(np.linspace(124, 96, n) * (1 + .02 * np.sin(2 * np.pi * 5 * np.arange(n) / SR)), n, .5, 7), 1800) * bell(n, .4, .3)
@sound('lock_on', 1, -14)
def _(i): return seq((0, pulse(988, sec(.035), .25) * env(sec(.035), .001, .03, .6, .01), 0), (.042, pulse(1319, sec(.09), .25) * env(sec(.09), .001, .05, .3, .03), 0))
@sound('lock_off', 1, -15)
def _(i): return seq((0, pulse(988, sec(.035), .25) * env(sec(.035), .001, .03, .6, .01), 0), (.042, pulse(659, sec(.08), .25) * env(sec(.08), .001, .05, .3, .03), 0))
@sound('ui_confirm', 1, -16, tail=False)
def _(i): return fade(seq(*[(j * .05, i_arp(m, .12 if j < 3 else .4, .25), 0) for j, m in enumerate((65, 72, 77, 84))]), .0005, .1)
@sound('ui_start', 1, -11, tail=False)
def _(i):
    """coin in"""
    a = seq((0, pulse(988, sec(.08), .5) * env(sec(.08), .001, .1, .8, .01), 0), (.08, pulse(1319, sec(.62), .5) * env(sec(.62), .001, .35, .12, .1), 0)); g = mix((fmbell(87.3, 2.2, 2.6, 1.41, 7, .5), 0), (thump(150, 30, .7, .6), 1), (i_organ([41, 48, 53, 56], 2.2) * np.linspace(1, 0, sec(2.2)), -2)); return fade(mix((a, -7), (g, 0, .88)), .001, .6)
@sound('ui_pause', 1, -15)
def _(i): return seq((0, pulse(523, sec(.05), .5) * env(sec(.05)), 0), (.06, pulse(392, sec(.05), .5) * env(sec(.05)), 0), (.12, pulse(523, sec(.09), .5) * env(sec(.09)), 0))
@sound('ui_style', 1, -14)
def _(i): return seq(*[(j * .028, i_arp(60 + (0, 7, 12, 19)[j % 4] + 12 * (j // 4), .05, .5), 0) for j in range(12)])


if __name__ == '__main__': build('retro', sys.argv[1:])
