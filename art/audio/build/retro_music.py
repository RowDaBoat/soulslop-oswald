"""
The arcade cabinet's own music for Oswald. An original composition that follows the plan of the orchestral tracks: same tempo, same keys, same length, same
loop points. So F1 lands on the same beat in the same key.

  battle   125 bpm. C minor, then E flat minor, back to C minor for the loop
  rage     three in a bar at 144, B flat minor, a waltz for a giant
"""
import sys, json
from chip import *
from dsp import *
from paths import *


class Song:
    def __init__(s, seconds): s.n = sec(seconds); s.tracks = {}
    def add(s, name, t, y, gain=0.0, pan=0.0):
        b = s.tracks.setdefault(name, np.zeros((s.n, 2))); i = sec(t)
        if i < 0: y = y[-i:]; i = 0
        y = y[:max(0, s.n - i)] * db(gain); a = (pan + 1) * np.pi / 4; b[i:i + len(y), 0] += y * np.cos(a) * 1.414; b[i:i + len(y), 1] += y * np.sin(a) * 1.414


# ------------------------------------------------------------- instruments
def i_bass(m, d): n = sec(d); f = hz(m); return .8 * fm(f, n, 1, 3.2, .09, .6) * env(n, .002, .16, .55, .02) + .35 * tri(f, n) * env(n, .002, .3, .7, .02)
def i_arp(m, d, duty=.25): n = sec(d); return pulse(hz(m), n, duty) * env(n, .001, .05, .35, .015)
def i_lead(m, d, prev=None): n = sec(d); f = vibrato(hz(m), n, .28, 5.8, .16, .8); return (.6 * pulse(f, n, .5) + .5 * saw(f * 1.004, n)) * env(n, .004, .25, .7, .03)
def i_second(m, d): n = sec(d); f = vibrato(hz(m), n, .2, 5.2, .2); return pulse(f, n, .125) * env(n, .006, .2, .6, .03)
def i_organ(ms, d):
    n = sec(d); y = np.zeros(n)
    for m in ms:
        f = float(hz(m))
        for r, a in ((.5, .5), (1, 1), (1.5, .28), (2, .6), (3, .3), (4, .35), (6, .12)): y += a * np.sin(2 * np.pi * f * r * (np.arange(n) / SR) + r)
    return y / len(ms) * .5 * env(n, .012, .4, .85, .05)
def i_choir(ms, d):
    """the sampled 'aah' of every arcade board"""
    n = sec(d); y = np.zeros(n)
    for m in ms:
        for c in (-.09, 0, .08): y += saw(vibrato(hz(m + c), n, .16, 5.1 + c * 4, .1), n)
    y = sum(g * bp(y, f * .86, f * 1.16, 1) for f, g in ((520, 1.0), (900, .8), (2450, .3), (3300, .16))); return y / len(ms) * .8 * env(n, .07, .5, .9, .12)
def i_bell(m, d): n = sec(d); return fm(hz(m), n, 3.53, 2.4, .22) * decay(n, max(.3, d))
def i_brass(m, d): n = sec(d); f = vibrato(hz(m), n, .12, 5, .25, 1.2); t = np.arange(n) / SR; p, _ = phase(f, n); i = 3.4 * (1 - np.exp(-t / .03)) * (.55 + .45 * np.exp(-t / .2)); return np.sin(2 * np.pi * p + i * np.sin(2 * np.pi * p)) * env(n, .015, .3, .75, .04)
def d_kick(): return drop(170, 46, .24, .022, .26) + .25 * hp(lfsr(22000, sec(.24)), 3000) * decay(sec(.24), .02)
def d_snare(): n = sec(.2); return .75 * lfsr(11000, n) * decay(n, .17) + .6 * drop(260, 180, .2, .02, .1)
def d_hat(o=False): n = sec(.18 if o else .05); return hp(lfsr(22050, n), 6000) * decay(n, .16 if o else .045)
def d_tom(m): return drop(hz(m) * 1.8, hz(m), .3, .05, .32) + .12 * lfsr(7000, sec(.3)) * decay(sec(.3), .05)
def d_crash(): n = sec(1.4); return hp(.6 * lfsr(21000, n) + .4 * lfsr(9000, n, True), 3500) * decay(n, 1.3)


def echo(x, t, fb=.34, wet=-9, dull=3600):
    y = np.zeros((len(x), 2)); s = lp(x, dull, 1); k = sec(t); g = 1.0
    for i in range(1, 6):
        g *= fb if i > 1 else 1; m = s[:max(0, len(x) - k * i)]; y[k * i:] += (m[:, ::-1] if i % 2 else m) * g
    return x + y * db(wet)
def finish(song, levels, echoes, lufs):
    from music import integrated, limit
    y = np.zeros((song.n, 2))
    for k, b in song.tracks.items(): y += (echo(b, *echoes[k]) if k in echoes else b) * db(levels.get(k, -12))
    y = hp(y, 34); y = board(y * db(-6 - top(y)), 32000, 12); y = y * db(lufs - integrated(y)); return limit(y, -1.5)


def melody(text):
    """'c5 - eb5 .' one token per step: note, - holds, . rests"""
    out = []
    for i, w in enumerate(text.split()):
        if w == '-' and out: out[-1][1] += 1
        elif w not in '.-': out.append([i, 1, note(w)])
    return out
CH = dict(cm='c3 eb3 g3', ab='ab2 c3 eb3', g='g2 b2 d3', g7='g2 b2 d3 f3', fm='f2 ab2 c3', dd='d3 f3 ab3', bb='bb2 d3 f3', eb='eb3 g3 bb3', ebm='eb3 gb3 bb3', cb='b2 eb3 gb3', abm='ab2 b2 eb3', gb='gb2 bb2 db3', fd='f3 ab3 b3', bb7='bb2 d3 f3 ab3',
          db7='db3 f3 ab3 b3', bbm='bb2 db3 f3', abM='ab2 c3 eb3', gbM='gb2 bb2 db3', f='f2 a2 c3', f7='f2 a2 c3 eb3', dbM='db3 f3 ab3', eflm='eb3 gb3 bb3')
CH = {k: [note(q) for q in v.split()] for k, v in CH.items()}


# ----------------------------------------------------------------- battle
BAR, S16 = 1.92, .12
A8 = ['c5 - - - eb5 - d5 c5', 'g5 - - - f5 - eb5 d5', 'eb5 - - c5 ab4 - c5 eb5', 'd5 - - b4 g4 - - .', 'f5 - - - ab5 - g5 f5', 'eb5 - - - g5 - f5 eb5', 'd5 - f5 - ab5 - f5 d5', 'g5 - - - b4 - d5 -']
A8b = ['c6 - - - b5 - c6 -', 'g5 - eb5 - c5 - eb5 g5', 'ab5 - - g5 f5 - eb5 f5', 'g5 - - - d5 - b4 -', 'c5 - f5 - ab5 - c6 -', 'g5 - - f5 eb5 - d5 c5', 'd5 - ab5 - f5 - d5 -', 'b4 - d5 - g5 - - .']
B8 = ['eb5 - gb5 - bb5 - - ab5', 'gb5 - - f5 eb5 - b4 -', 'ab5 - b5 - bb5 ab5 gb5 ab5', 'f5 - - d5 bb4 - - .', 'bb5 - - - b5 - bb5 ab5', 'bb5 - - gb5 db5 - gb5 -', 'ab5 - f5 - b4 - f5 -', 'd5 - f5 - ab5 - d5 -']
B8b = ['eb6 - - - d6 - eb6 -', 'b5 - bb5 - gb5 - eb5 -', 'b5 - - bb5 ab5 - gb5 ab5', 'bb5 - - - f5 - d5 -', 'gb5 - bb5 - eb6 - db6 b5', 'bb5 - - ab5 gb5 - f5 gb5', 'ab5 - b5 - ab5 - f5 -', 'bb5 - ab5 - f5 - d5 -']
P_A = 'cm cm ab g fm cm dd g7'.split(); P_B = 'ebm cb abm bb ebm gb fd bb7'.split(); P_Q = 'ebm abm db7 gb cb fd bb7 ebm'.split(); P_R = 'abm fd bb7 ebm cb abm dd g7'.split()
def battle():
    T0 = 1.12; form = [0, 1, 14, 15, *range(16, 72), *range(16, 20)]; s = Song(T0 + len(form) * BAR)      # bar 1 starts at T0, as in the orchestral file
    plan = ['cm'] * 8 + ['cm', 'cm', 'ab', 'ab', 'fm', 'fm', 'g', 'g7'] + P_A + P_A + ['cm', 'ab', 'fm', 'g', 'ab', 'fm', 'dd', 'bb7'] + P_B + P_B + P_Q + P_R
    for k, q in enumerate(form):
        c = plan[q]; ch = CH[c]; r = ch[0]; t = T0 + k * BAR; soft = q < 8; mid = 8 <= q < 16; full = q >= 16; B = q >= 40; run = 56 <= q < 72; root = r - 12 if r > 45 else r
        while root > 43: root -= 12
        # bass: gallop
        pat = [(0, 2), (2, 1), (3, 1), (4, 2), (6, 1), (7, 1), (8, 2), (10, 1), (11, 1), (12, 2), (14, 1), (15, 1)] if full or mid else [(0, 3), (4, 3), (8, 3), (12, 3)]
        for a, d in pat: s.add('bass', t + a * S16, i_bass(root + (12 if full and a in (6, 14) else 0), d * S16 * .92), 0 if a % 4 == 0 else -2.5)
        # figures
        tri4 = [ch[0] + 12, ch[1] + 12, ch[2] + 12, ch[0] + 24]
        if run:                                                              # the old sequence of falling fifths, broken as an organist would
            hi = [x + 24 for x in ch[:3]]; order = [2, 1, 0, 1, 2, 1, 0, 1, 2, 1, 0, 1, 2, 1, 0, 1] if (q % 2 == 0) else [0, 1, 2, 1, 0, 1, 2, 1, 0, 1, 2, 1, 0, 1, 2, 1]
            for j, o in enumerate(order): s.add('arp', t + j * S16, i_arp(hi[o] - (12 if j % 4 == 2 else 0), S16 * .95, .25), 5 if j % 4 == 0 else 3.5, .35)
            for j in range(0, 16, 2): s.add('arp2', t + j * S16, i_arp(tri4[(j // 2 * 3) % 4], S16 * 1.6, .5), -3, -.4)
        else:
            order = [0, 1, 2, 3, 2, 1, 0, 1, 2, 3, 2, 1, 0, 1, 2, 3] if not soft else [0, None, 2, None, 1, None, 2, None] * 2
            for j, o in enumerate(order):
                if o is not None: s.add('arp', t + j * S16, i_arp(tri4[o] + (12 if B and j % 8 == 6 else 0), S16 * .9, .25 if full else .125), (-6 + q * .6) if soft else (0 if j % 4 == 0 else -2), .35 * (1 if j % 2 else -1))
        # chords
        if soft: s.add('organ', t, i_organ([x + 12 for x in ch[:2]] + [r], BAR * .98), -7 + q * .5)
        elif not run: s.add('choir', t, i_choir([x + 12 for x in ch[:3]], BAR * 1.0), 0, 0)
        if run or mid: s.add('organ', t, i_organ([x + 12 for x in ch], BAR * .97), 0, 0)
        # tune
        line = None
        if 16 <= q < 24: line, dbl = A8[q - 16], None
        elif 24 <= q < 32: line, dbl = A8b[q - 24], A8[q - 24]
        elif 40 <= q < 48: line, dbl = B8[q - 40], None
        elif 48 <= q < 56: line, dbl = B8b[q - 48], B8[q - 48]
        if line:
            for a, d, m in melody(line): s.add('lead', t + a * 2 * S16, i_lead(m, d * 2 * S16 * .96), 0, -.12)
            if dbl:
                for a, d, m in melody(dbl): s.add('second', t + a * 2 * S16, i_second(m - 12 if m > 74 else m, d * 2 * S16 * .94), 0, .45)
        if 32 <= q < 40:                                                      # the brass calls, twice, always higher
            up = q - 32; a, b, c2 = ch[0] + 24, ch[1] + 24, ch[2] + 24
            for st, ln, m in ((0, 3, a), (3, 1, a), (4, 4, c2), (8, 3, b), (11, 1, b), (12, 4, c2 if up % 2 else a + 12)): s.add('brass', t + st * S16, i_brass(m, ln * S16 * .95), -2 + up * .35, 0)
        if 56 <= q < 72:                                                      # over the sequence: long suspended notes that resolve on the third beat
            m, m2 = [(note(x), note(y)) for x, y in zip('bb5 b5 b5 bb5 bb5 ab5 ab5 gb5 eb6 d6 d6 db6 b5 b5 ab5 g5'.split(), 'bb5 ab5 ab5 gb5 gb5 f5 f5 eb5 b5 b5 bb5 bb5 gb5 ab5 f5 f5'.split())][q - 56]
            s.add('lead', t, i_lead(m, BAR * .5), -1, -.1); s.add('lead', t + BAR / 2, i_lead(m2, BAR * .48), -1, -.1); s.add('brass', t, i_brass(m - 12, BAR * .97), -4, .15)
        # drums
        K, Sn, H = ([0, 6, 8, 14], [4, 12], range(0, 16, 2)) if full else ([0, 8], [12] if mid else [], range(0, 16, 4) if mid else [])
        if q >= 40: K = [0, 3, 6, 8, 11, 14] if q % 2 else [0, 6, 8, 10, 14]
        fill = q % 8 == 7 and q > 14
        for a in K: s.add('drums', t + a * S16, d_kick(), 0)
        for a in Sn: s.add('drums', t + a * S16, d_snare(), -2)
        for a in H: s.add('drums', t + a * S16, d_hat(a % 8 == 6 and full), -9 if a % 4 == 0 else -13, .3)
        if soft and q >= 4:
            for a in (0, 10): s.add('drums', t + a * S16, d_tom(36 + (a > 0) * 5), -5, -.2)
        if fill:
            for j, a in enumerate(range(8, 16)): s.add('drums', t + a * S16, d_tom([48, 48, 45, 45, 41, 41, 38, 36][j]), -4, .5 - j * .13)
        if q % 8 == 0: s.add('drums', t, d_crash(), -8 if q else -14, .1)
    # a breath before bar 1, like the orchestra
    n = sec(1.1); s.add('organ', .02, i_organ([note('c3'), note('g3')], 1.1) * np.linspace(0, 1, n) ** 2, -4)
    lv = dict(bass=-5.5, arp=-15, arp2=-17, organ=-12, choir=-13, lead=-9.5, second=-16, brass=-9, drums=-5)
    y = finish(s, lv, dict(arp=(S16 * 3, .38, -10), arp2=(S16 * 3, .3, -12), lead=(S16 * 3, .36, -10), second=(S16 * 2, .3, -10), brass=(S16 * 3, .3, -12)), -18)
    return y, None


# ------------------------------------------------------------------- rage
def rage():
    from music import FATE
    f = FATE; o = f['breath']; hit = f['hit'] - o; s = Song(f['end'] - o + 2.9); grid = []                       # list of (time, bar length)
    A = (f['chant'] - f['hit']) / 20; C = (f['run'] - f['chant']) / 32; R = (f['end'] - f['run']) / 4
    grid = [(hit + i * A, A) for i in range(20)] + [(f['chant'] - o + i * C, C) for i in range(32)] + [(f['run'] - o + i * R, R) for i in range(4)]; end = f['end'] - o; grid += [(end + i * A, A) for i in range(3)]
    pa = 'bbm bbm abM abM gbM gbM f f bbm dbM abM abM gbM eflm f f7 gbM eflm f7 f7'.split()
    pb = 'bbm gbM f bbm gbM dbM abM dbM bbm dbM abM bbm gbM eflm f7 bbm'.split(); pc = pb; plan = pa + pb + pc + 'gbM abM f f7'.split() + pa[:3]
    big = ['bb4 - - db5 - f5', 'bb5 - - - a5 bb5', 'c6 - - ab5 - eb5', 'ab5 - - - g5 ab5', 'bb5 - - gb5 - db5', 'gb5 - - - f5 gb5', 'a5 - - f5 - c5', 'f5 - - - - .', 'db6 - - bb5 - f5', 'ab5 - f5 - ab5 db6', 'c6 - - ab5 - eb5', 'eb6 - - - c6 ab5', 'bb5 - gb5 - bb5 db6', 'eb6 - - bb5 - gb5', 'c6 - - a5 - f5', 'eb6 - - - c6 a5', 'db6 - bb5 - gb5 -', 'bb5 - gb5 - eb5 -', 'a5 - c6 - eb6 -', 'f6 - - - - .']
    chant = ['bb4 . bb4 . c5 .', 'db5 - - . c5 .', 'bb4 - - . a4 .', 'bb4 - - - - .', 'db5 . db5 . eb5 .', 'f5 - - . eb5 .', 'db5 - - . c5 .', 'db5 - - - - .', 'f5 . f5 . gb5 .', 'ab5 - - . gb5 .', 'f5 - - . eb5 .', 'f5 - - - - .', 'gb5 - - . f5 .', 'eb5 - - . db5 .', 'c5 - - . a4 .', 'bb4 - - - - .']
    for k, (t, L) in enumerate(grid):
        ch = CH[plan[k]]; e = L / 6; q = k if k < 56 else k - 56; part = 'big' if q < 20 else 'low' if q < 36 else 'full' if q < 52 else 'run'; root = ch[0]
        while root > 43: root -= 12
        loud = part in ('big', 'full')
        for j in range(6): s.add('bass', t + j * e, i_bass(root + (12 if j in (2, 5) and loud else 0) + (7 if j == 4 and not loud else 0), e * .85), 0 if j == 0 else -3)
        three = [ch[0] + 12, ch[1] + 12, ch[2] + 12]
        if part == 'low':
            for j in range(6): s.add('pluck', t + j * e, i_arp(three[[0, 2, 1, 2, 1, 2][j]] + 12, e * .55, .125), -2 if j else 0, .4 * (-1) ** j)
        elif part == 'run':
            up = [note(x) for x in 'db4 eb4 gb4 bb4 db5 gb5 eb4 ab4 c5 eb5 ab5 c6 f4 a4 c5 f5 a5 c6 a4 c5 eb5 a5 c6 eb6'.split()]
            for j in range(12): s.add('arp', t + j * e / 2, i_arp(up[(q - 52) * 6 + j // 2] + (12 if j % 2 else 0), e * .48, .25), -2, .3)
            s.add('choir', t, i_choir([x + 12 for x in ch[:3]], L), -1)
        else:
            for j in range(12): s.add('arp', t + j * e / 2, i_arp([three[0], three[1], three[2], three[0] + 12][[0, 1, 2, 3, 2, 1][j % 6]] + 12, e * .48, .25), 0 if j % 2 == 0 else -2, .4 * (-1) ** j)
            s.add('choir', t, i_choir(three, L * 1.0), 1); s.add('organ', t, i_organ([root + 12] + three, L * .98), 0)
        if q % 8 == 0 or part == 'run': s.add('bell', t, i_bell(ch[0] + 24, 2.0), -2, -.3)
        line = big[q] if part == 'big' else chant[(q - 20) % 16] if part != 'run' else None
        if line:
            for a, d, m in melody(line):
                if part == 'low': s.add('voice', t + a * e, i_choir([m, m - 12], d * e * .96), 2)
                else:
                    s.add('lead', t + a * e, i_lead(m if part == 'big' else m + 12, d * e * .96), 0, -.1); s.add('brass', t + a * e, i_brass(m - 12 if part == 'big' else m, d * e * .95), -1, .15)
        D = {'big': ([0, 3], [2, 4]), 'full': ([0, 3, 5], [2, 4]), 'low': ([0], []), 'run': ([0, 2, 4], range(6))}[part]
        for a in D[0]: s.add('drums', t + a * e, d_kick(), 0)
        for a in D[1]: s.add('drums', t + a * e, d_snare(), -3 if part != 'run' else -8 + (q - 52) * 1.2 + a * .2)
        if loud:
            for a in range(6): s.add('drums', t + a * e, d_hat(a == 5), -10 if a % 2 == 0 else -14, .3)
        if part == 'low' and q % 4 == 3:
            for j in range(6): s.add('drums', t + j * e, d_tom([41, 41, 38, 38, 36, 36][j]), -6, .3 - j * .1)
        if q in (0, 8, 16, 36, 44): s.add('drums', t, d_crash(), -7, .1)
    n = sec(hit); sw = hp(noise(hit), 1500) * np.linspace(0, 1, n) ** 3; s.add('drums', 0, sw, -8); s.add('choir', 0, i_choir([note('bb3'), note('f4')], hit) * np.linspace(0, 1, n) ** 1.5, 2)
    m = sec(1.09); s.add('drums', end - 1.09, hp(noise(1.09), 1500) * np.linspace(0, 1, m) ** 3, -8)
    lv = dict(bass=-5.5, arp=-16, pluck=-13, organ=-14, choir=-11, voice=-7, bell=-15, lead=-10, brass=-11, drums=-5)
    return finish(s, lv, dict(arp=(.208 * 1.5, .3, -11), pluck=(.208 * 2, .4, -8), lead=(.208 * 2, .34, -10), brass=(.208 * 2, .3, -13), bell=(.208 * 3, .4, -8), voice=(.208 * 2, .3, -11)), -16.5), None


def jingle(seq, total, lufs, lv):
    s = Song(total)
    for name, t, y, g, p in seq: s.add(name, t, y, g, p)
    return finish(s, lv, dict(lead=(.18, .4, -9), bell=(.27, .45, -8), brass=(.18, .3, -12)), lufs)
def victory():
    """arcade fanfare in B flat major, the waltz has turned to light"""
    q, seq, t = .14, [], 1.05; N = lambda x: [note(i) for i in x.split()]
    for i, m in enumerate(N('f4 bb4 d5 f5')): seq.append(('lead', t - .56 + i * q, i_lead(m, q * .9), -2, 0))
    prog = [('bb3 d4 f4', 0, 3), ('gb3 bb3 db4', 3, 1.5), ('ab3 c4 eb4', 4.5, 1.5), ('bb3 d4 f4', 6, 14)]; tune = [('bb5', 0, 2), ('bb5', 2, .5), ('bb5', 2.5, .5), ('bb5', 3, 1.5), ('c6', 4.5, 1.5), ('d6', 6, 12)]; b = .28
    for c, a, d in prog: seq += [('choir', t + a * b, i_choir(N(c), d * b), 0, 0), ('organ', t + a * b, i_organ(N(c), d * b), 0, 0), ('bass', t + a * b, i_bass(N(c)[0] - 12, d * b * .9), 0, 0)]
    for m, a, d in tune: seq += [('lead', t + a * b, i_lead(note(m), d * b * .95) * (np.linspace(1, .1, sec(d * b * .95)) if d > 4 else 1), 0, -.1), ('brass', t + a * b, i_brass(note(m) - 12, d * b * .95) * (np.linspace(1, .1, sec(d * b * .95)) if d > 4 else 1), 0, .15)]
    for i in range(24): seq.append(('bell', t + 6 * b + i * q, i_bell(N('bb4 d5 f5 bb5 d6 f6')[i % 6] + 12 * (i // 12), .9), -i * .7, .5 * (-1) ** i))
    for a in (0, 2, 2.5, 3, 4.5, 6): seq += [('drums', t + a * b, d_kick(), 0, 0), ('drums', t + a * b, d_snare(), -4, 0)]
    seq.append(('drums', t + 6 * b, d_crash(), -6, 0)); return jingle(seq, 8, -17, dict(lead=-9, brass=-10, choir=-10, organ=-14, bass=-5, bell=-14, drums=-6)), None
def defeat():
    """down the minor scale into the dark. The insert-coin moment"""
    N = lambda x: [note(i) for i in x.split()]; seq = []; t = .5; b = .42
    for i, (m, c) in enumerate(zip(N('eb5 d5 c5 b4 c5'), ['c4 eb4 g4', 'g3 b3 d4', 'ab3 c4 eb4', 'g3 b3 f4', 'c3 g3 c4 eb4'])):
        d = b if i < 4 else 5; e = np.linspace(1, .05, sec(d)) if i == 4 else 1; seq += [('lead', t + i * b, i_lead(m, d) * e, 0, 0), ('organ', t + i * b, i_organ(N(c), d) * e, 0, 0), ('bass', t + i * b, i_bass(N(c)[0] - 12, d * .95) * (e if i < 4 else np.linspace(1, .05, sec(d * .95))), 0, 0), ('drums', t + i * b, d_tom([43, 41, 38, 36, 31][i]), 0, 0)]
    for i, m in enumerate(N('c6 g5 eb5 c5')): seq.append(('bell', t + 4 * b + .4 + i * .3, i_bell(m, 1.5), -4 - i * 2, .4 * (-1) ** i))
    return jingle(seq, 8, -18, dict(lead=-10, organ=-11, bass=-5, bell=-14, drums=-6)), None


def dungeon():
    """the attract screen: a drip of bells over a low hum, 48 seconds, C minor"""
    L = 48.0; s = Song(L + 6); q = .5; prog = ['cm', 'ab', 'fm', 'g', 'cm', 'eb', 'dd', 'g']; bells = ['c5 . . g4 . eb5 . . d5 . . . .', '. ab4 . . c5 . . eb5 . . . .', 'f5 . . . c5 . ab4 . . . . .', '. . b4 . d5 . . . g4 . . .', 'g5 . . eb5 . . c5 . . . . .', '. bb4 . . g4 . eb5 . . . . .', 'ab5 . f5 . d5 . . . . . . .', '. . g5 . . b4 . . . . . .']
    for k in range(9):
        c = CH[prog[k % 8]]; t = k * 6.0; n = sec(6.4); root = c[0] - 12 if c[0] > 40 else c[0]; e = np.interp(np.arange(n) / SR, [0, 1.2, 5.2, 6.4], [0, 1, 1, 0]); s.add('hum', t, fm(hz(root), n, 1, 1.4 + .8 * np.sin(np.arange(n) / SR)) * e, 0, 0); s.add('hum', t, tri(hz(root - 12), n) * e, -3, 0)
        s.add('pad', t, i_choir([x + 12 for x in c[:3]], 6.4) * e, 0, 0); w = np.interp(np.arange(n) / SR, [0, 3, 6.4], [2200, 5200, 2200]); s.add('wind', t, bp(lfsr(w, n), 250, 1600, 1) * e, 0, .3 * (-1) ** k)
        for a, d, m in melody(bells[k % 8]): s.add('bell', t + a * q, i_bell(m + 12, 1.6), -2 if a else 0, .5 * (-1) ** a)
    lv = dict(hum=-9, pad=-19, wind=-21, bell=-16); y = finish(s, lv, dict(bell=(.375, .5, -5), pad=(.375, .3, -10)), -26)
    return circle(y, L), None
def circle(y, L):
    """[-1 s, L + 1.6 s] of something that repeats every L seconds. What rings over the end is laid over the beginning"""
    n = sec(L); z = y[:n].copy(); r_ = y[n:]; m = sec(1.2); w = np.concatenate([np.linspace(0, 1, m), np.ones(n - m)])[:, None]; z = z * w; h = r_[:m] * (1 - w[:m]); z[:m] += h; return np.concatenate([z[-sec(1):], z, z[:sec(1.6)]])


if __name__ == '__main__':
    import os
    os.makedirs(f'{OUT}/music', exist_ok=True); from music import integrated
    for n in sys.argv[1:] or ['battle', 'rage', 'victory', 'defeat', 'dungeon']: y, _ = globals()[n](); save(f'{OUT}/music/{n}.retro.wav', y); print(n, f'{len(y) / SR:.2f} s  {integrated(y):.1f} LUFS  peak {tp(y):.1f}', flush=True)
