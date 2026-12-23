"""
The orchestral tracks, cut from two recordings by Scott Buckley (CC-BY 4.0), and the dungeon.

  battle   "Juggernaut", 125 bpm, exactly 1.92 s per bar. A slow march that grows for almost two minutes. Bars 1, 2, 15..72, then back to bar 17.
  rage     "Fate and Fortune": the great opening, the whispered chant, the full chant. The run at its end leads back to the opening.
  victory  the last chord of "Fate and Fortune" (it turns to major), so it closes what was playing when Oswald falls
  defeat   the last chord of "Juggernaut" with a funeral bell
  dungeon  a loop of wind, a low drone and far water

A loop never jumps at a cut. The file runs on past the seam into a repetition of the first bars, and the jump happens inside that repetition, where both sides
are the same sound. Whatever delay a decoder adds does not matter then.
"""
import sys
from dsp import *
from paths import *

BAR = 1.92
xf = lambda n: (np.sin(np.linspace(0, np.pi / 2, n))[:, None], np.cos(np.linspace(0, np.pi / 2, n))[:, None])


def ride(x, target=-17.0, ratio=.5, win=4.0, most=6.0):
    """slow hand on the fader: quiet passages come up so that they survive a sword fight, the growth stays"""
    k = signal.sosfilt(np.vstack([signal.butter(2, 38, 'high', fs=SR, output='sos')]), x, axis=0); p = (k ** 2).sum(1); h = sec(.1); m = len(p) // h; p = p[:m * h].reshape(m, h).mean(1)
    w = np.hanning(int(win / .1) | 1); w /= w.sum(); s = 10 * np.log10(np.convolve(np.pad(p, len(w) // 2, 'edge'), w, 'valid') + 1e-9); g = np.clip((target - s) * ratio, -most, most)
    return x * db(np.interp(np.arange(len(x)), np.arange(m) * h + h / 2, g))[:, None]
def master(x, lufs, ceil=-1.5):
    """room for the effects: a dip where swords ring, less mud, nothing below 32 Hz. Then to loudness and under the ceiling"""
    x = hp(x, 32); x = peak(x, 3200, -1.8, .7); x = peak(x, 240, -1.0, .8); y = x * db(lufs - integrated(x)); return limit(y, ceil)
def integrated(x):
    k = signal.sosfilt(np.vstack([signal.butter(2, 38, 'high', fs=SR, output='sos')]), x, axis=0); k = highshelf(k, 1500, 4); p = (k ** 2).sum(1); n = sec(.4); h = sec(.1); c = np.cumsum(np.concatenate([[0], p])); b = np.array([(c[i + n] - c[i]) / n for i in range(0, len(p) - n, h)]); L = -.691 + 10 * np.log10(b + 1e-12); b = b[L > -70]; L = -.691 + 10 * np.log10(b.mean()); b2 = b[-.691 + 10 * np.log10(b) > L - 10]; return float(-.691 + 10 * np.log10(b2.mean()))
def limit(x, ceil=-1.5, look=.004):
    """look-ahead limiter on true peaks"""
    n = sec(look); a = np.max(np.abs(signal.resample_poly(x, 2, 1, axis=0)), axis=1); a = np.maximum(a[::2], a[1::2])[:len(x)]; need = np.minimum(1, db(ceil) / (a + 1e-9))
    from scipy.ndimage import minimum_filter1d; g = minimum_filter1d(need, 2 * n + 1); D = 32; m = len(g) // D; q = g[:m * D].reshape(m, D).min(1); r = np.exp(-D / (.18 * SR)); s = 1.0; o = np.empty(m)
    for i, v in enumerate(q.tolist()): s = v if v < s else 1 - (1 - s) * r if 1 - (1 - s) * r < v else v; o[i] = s
    g = np.minimum(np.interp(np.arange(len(x)), np.arange(m) * D + D / 2, o), g); w = np.hanning(n | 1); g = signal.fftconvolve(np.pad(g, n // 2, 'edge'), w / w.sum(), 'valid')[:len(x)]; return x * np.minimum(g, need)[:, None]
def join(a, b, at_a, at_b, width):
    """a until at_a, then b from at_b, equal-power crossfade of `width` seconds that ends exactly on the joint"""
    i, j, w = sec(at_a), sec(at_b), sec(width); up, down = xf(w); m = a[i - w:i] * down + b[j - w:j] * up; return np.concatenate([a[:i - w], m, b[j:]])


def battle():
    """opening stroke and one more bar, the two bars before the theme, then bars 17 to 72. After them bar 17 comes back"""
    x = load(src('music/sb_juggernaut'), mono=False); x = lowshelf(highshelf(ride(x), 900, 2.5), 95, -2.5); a, cut, back, end, more = .80, 12, 17, 73, 2
    y = join(x, x, 3 * BAR, (3 + cut) * BAR, .22); y = join(y, x[:sec((back + more) * BAR + .6)], (end - cut) * BAR, back * BAR, .22)
    y = y[sec(a):]; y[:sec(.02)] *= np.linspace(0, 1, sec(.02))[:, None]; loop = ((back - cut + more) * BAR - a, (end - cut + more) * BAR - a)
    return master(y, -18), dict(start=0.0, loop=loop, beat=BAR / 4, first=BAR - a)


# the chords of the opening are free in time, the chant is 144 bpm in three, one bar = 1.25 s
FATE = dict(breath=.76, hit=1.848, chant=26.35, full=46.35, run=66.37, end=72.02)
def rage():
    x = load(src('music/sb_fate'), mono=False); x = ride(x, -15.5, .35); f = FATE; more = 2.2
    # the breath before the first chord already sounds under the last bar of the run
    w = f['hit'] - f['breath']; y = np.array(x[:sec(f['end'])]); n = sec(w); b = x[sec(f['breath']):sec(f['hit'])]; up = np.linspace(0, 1, n)[:, None] ** 1.2; y[-n:] = y[-n:] * (1 - .35 * up) + b * up
    k = sec(.03); u, d = xf(k); tail = x[sec(f['end']):sec(f['end']) + k]; z = np.array(x[sec(f['hit']):sec(f['hit'] + more + .6)]); z[:k] = z[:k] * u + tail * d
    y = np.concatenate([y, z])[sec(f['breath']):]; y[:sec(.02)] *= np.linspace(0, 1, sec(.02))[:, None]; o = f['breath']
    return master(y, -16.5), dict(start=0.0, loop=(f['hit'] + more - o, f['end'] + more - o), beat=60 / 144, first=f['chant'] - o, peak=f['hit'] - o)


def victory():
    x = load(src('music/sb_fate'), mono=False, ss=FATE['end'] - 1.05, t=11.5); g = np.interp(np.arange(len(x)) / SR, [0, .9, 1.02, 6.6, 7.6], [.3, .75, 1, .82, .8]); x = x * g[:, None]
    # after the last bow stroke the hall keeps ringing
    n = sec(5); ir = np.stack([lp(hp(rng.standard_normal(n), 150), 5200) * decay(n, 4.2) for _ in range(2)], 1); ir /= np.sqrt((ir ** 2).sum(0)); wet = np.stack([signal.fftconvolve(x[:, c], ir[:, c]) for c in range(2)], 1); y = np.concatenate([x, np.zeros((len(wet) - len(x), 2))]) + wet * db(-9)
    y = fade(y[:sec(14)], .05, 3.0); return master(y, -17), dict(start=0.0, peak=1.05)
def defeat():
    hit = 109 * BAR; x = load(src('music/sb_juggernaut'), mono=False, ss=hit - .5, t=13.0); x = x * np.interp(np.arange(len(x)) / SR, [0, .42, .5, 2, 12], [0, .5, .8, .9, 1.6])[:, None]; x = highshelf(x, 2500, -3)
    b = load(src('fs/329324'), mono=False); i = onset(b.mean(1), -14); b = b[max(0, i - sec(.003)):][:sec(9)]; b = speed(b, .80); b = hp(b, 70); b = fade(b * db(-1 - top(b)), .002, 4)
    boom = drop(90, 33, 2.6, .07, 2.2); y = mix((x, 0, 0), (b, -9, .5), (b * .5, -9, 4.3), (boom, -9, .5)); return master(fade(y[:sec(13)], .02, 4), -18), dict(start=0.0, peak=.5)


def dungeon():
    """48 seconds in a circle: air in a deep shaft, wind far above, a drone on C (the key the battle begins in), water somewhere"""
    L, C = 48.0, 6.0; n = sec(L + C); k = np.arange(n) / SR
    def bed(key, ss, *o):
        x = load(src(key), mono=False, ss=ss); m = sec(1.5)
        while len(x) < n: y = x[:len(x) - m]; w = np.sin(np.linspace(0, np.pi / 2, m))[:, None]; x = np.concatenate([y, x[-m:] * w[::-1] + x[:m] * w, x[m:]])
        return x[:n] * db(-30 - 10 * np.log10((x[:n] ** 2).mean() + 1e-12))
    air = lp(hp(bed('fs/530161', 6), 40), 700); wind = hp(lp(bed('fs/130975', 2), 2600), 130); tonal = hp(lp(bed('fs/397091', 1), 3200), 180); deep = lp(hp(bed('fs/516566', 20), 45), 1200); water = hp(bed('sfx/qb_drip', 0), 500)
    gust = lambda p, a: 1 + a * np.sin(2 * np.pi * k / L * p[0] + p[1]) * np.sin(2 * np.pi * k / L * p[2] + 1)
    d = np.zeros((n, 2))
    for f, g in ((32.70, .9), (65.41, 1.0), (98.0, .5), (130.8, .28), (155.56, .10), (196.0, .08)):
        for c in (0, 1): q = round(f * (1 + (.0011 if c else -.0009)) * L) / L; d[:, c] += g * (np.sin(2 * np.pi * q * k + 2 * c) + .6 * np.sin(2 * np.pi * round(f * 1.0031 * L) / L * k + c)) * (1 + .35 * np.sin(2 * np.pi * k * (2 + c) / L + f))
    d *= db(-33 - 10 * np.log10((d ** 2).mean()))
    x = air * db(1) + wind * gust((2, 0, 3), .6)[:, None] * db(-3) + tonal[:, ::-1] * gust((3, 2, 2), .7)[:, None] * db(-5) + deep * db(-2) + water * db(-17) + d
    c = sec(C); w = np.linspace(0, 1, c)[:, None]; y = x[:sec(L)].copy(); y[:c] = y[:c] * np.sqrt(w) + x[sec(L):sec(L) + c] * np.sqrt(1 - w); y = hp(np.concatenate([y[-sec(2):], y, y[:sec(1.6)]]), 28)[sec(1):]
    y = y * db(-26 - integrated(y)); return limit(y, -3), dict(start=0.0, loop=(1.0, 1.0 + L))


if __name__ == '__main__':
    import json, os
    os.makedirs(f'{OUT}/music', exist_ok=True); want = sys.argv[1:] or ['battle', 'rage', 'victory', 'defeat', 'dungeon']
    for n in want:
        using[0] = n; y, info = globals()[n](); save(f'{OUT}/music/{n}.souls.wav', y); json.dump(info, open(f'{OUT}/music/{n}.json', 'w')); print(n, f'{len(y) / SR:.2f} s  {integrated(y):.1f} LUFS  peak {tp(y):.1f}', info, flush=True)
