"""Shared by the effect recipes: registry, taking single hits out of long recordings, a few recurring layers."""
import functools, inspect, os, sys
from dsp import *
from paths import *

RECIPES = {}
def sound(name, n, lufs=-12.0, ceil=-1.0, loop=False, tail=True, deep=None, mid=0.0):
    """registers a recipe: f(i) makes variation i of n. Every variation is brought to the same loudness, the mix is made in src/audio/sounds.ts.
    deep: overtones for the bass in dB, see deepen(). mid: dB for everything above 260 Hz, so that a heavy sound is not only bass"""
    def deco(f): RECIPES[name] = dict(f=f, n=n, lufs=lufs, ceil=ceil, loop=loop, tail=tail, deep=deep, mid=mid); return f
    return deco


def raw(key, part=''): return _raw(src(key, part))
@functools.lru_cache(None)
def _raw(path): return load(path)
def fs(i): return raw(f'fs/{i}')
def pk(pack, part): return raw(f'sfx/{pack}', part)


def takes(x, thr=-30, gap=.12, shortest=.03, pre=.004, longest=9.0):
    """splits a recording with several events into single ones"""
    e = rms_env(x, .006); e = np.concatenate([np.zeros(sec(.003)), e])[:len(e)]; on = e > e.max() * db(thr); d = np.diff(np.concatenate([[0], on.astype(int), [0]])); a, b = np.nonzero(d == 1)[0], np.nonzero(d == -1)[0]; out = []
    for i, j in zip(a, b):
        if out and i - out[-1][1] < sec(gap): out[-1][1] = j
        else: out.append([i, j])
    return [fade(x[max(0, i - sec(pre)):min(j + sec(.03), i + sec(longest))], .001, .02) for i, j in out if j - i > sec(shortest)]
def take(x, k, **o): t = takes(x, **o); return t[k % len(t)]
def hit(x, length=None, pre=.0015, fo=None):
    """starts at the attack, optionally shortened"""
    y = trim(x, pre); return y if length is None or len(y) <= sec(length) else fade(y[:sec(length)], .0008, fo or length * .5)
def r(a, b): return float(rng.uniform(a, b))
def bell(n, at, width, sharp=2.0, after=None): t = np.linspace(0, 1, n); return np.exp(-np.abs((t - at) / np.where(t < at, width, after or width)) ** sharp)


def air(t, lo, hi, at=.45, width=.22, q=.9, color=-1.5, flutter=0.0, rate=20, after=None):
    """a blade or a club pulled through air: noise whose colour rises and falls with the speed"""
    n = sec(t); b = bell(n, at, width, 2.0, after); x = sweep(noise(t, color), lo + (hi - lo) * bell(n, at, width * .9, 2.0, after and after * .9), q, 'band'); g = b * b
    if flutter: g = g * (1 - flutter * (.5 + .5 * np.sin(2 * np.pi * rate * np.arange(n) / SR * (1 + .5 * b))))
    return x * g / (np.abs(x * g).max() + 1e-9)
def crumbs(t, rate, lo=900, hi=5200, small=.004, big=.03, fall=.5, seed=None):
    """gravel: many tiny impacts of different size"""
    def g(i):
        d = r(small, big); f = r(lo, hi) * (1 - .5 * d / big); n = sec(d * 4); return bp(rng.standard_normal(n), f * .6, f * 1.6, 1) * decay(n, d * 3) * r(.15, 1) ** 2
    return grains(t, lambda s: rate * np.exp(-s / fall), g, lambda s: np.exp(-s / fall) ** .5)
def helmet(x, size=1.0, wet=.5):
    """a voice inside a closed helm: resonances of the metal shell, no treble, a very short slap"""
    y = hp(x, 110 / size); y = peak(y, 430 / size, 5, 2.2); y = peak(y, 1150 / size, 4.5, 3); y = peak(y, 2350 / size, 3, 3.5); y = highshelf(y, 5200, -9); d = sec(.00092 * size); c = np.array(y)
    for k, g in ((1, -.5), (2, .32), (3, -.2), (5, .12)): c[d * k:] += y[:-d * k] * g
    return sat(norm(y * (1 - wet) + c * wet, -3), 4)
def tile(x, length, cross=.12):
    """repeats a piece until it is long enough, the copies overlap"""
    n, c = sec(length), sec(cross); w = np.sin(np.linspace(0, np.pi / 2, c)); u = np.array(x); u[:c] *= w; u[-c:] *= w[::-1]; y = np.zeros(n + c + len(u)); p = 0
    while p < n + c: y[p:p + len(u)] += u[:len(y) - p]; p += len(u) - c
    return y[c:n + c]
def loopable(x, length, cross=.5):
    """cuts a stretch that can run in circles: the end is blended into what came before the start"""
    n, c = sec(length), sec(cross); assert len(x) >= n + c, 'too short'; y = np.array(x[:n + c]); w = np.linspace(0, 1, c); y[:c] = y[:c] * np.sqrt(w) + y[n:n + c] * np.sqrt(1 - w); return y[:n]


def build(module, want):
    """renders the registered recipes to OUT/<set>/<name>_<i>.wav"""
    d = f'{OUT}/{module}'; os.makedirs(d, exist_ok=True)
    for name, q in RECIPES.items():
        if want and not any(name == w or (w.endswith('*') and name.startswith(w[:-1])) for w in want): continue
        using[0] = name
        for i in range(q['n']):
            rng.bit_generator.state = np.random.default_rng(abs(hash_(name)) + i * 7919).bit_generator.state
            try:
                x = q['f'](i)
                if q['deep'] is not None: x = deepen(x, q['deep'])
                if q['mid']: x = highshelf(x, 260, q['mid'])
                if q['loop']: x = level(x, q['lufs'], .4, q['ceil'])
                else: x = trim(x, .001, -34, -58) if q['tail'] else fade(x, .001, .01); x = hp(x, 24); x = level(x, q['lufs'], .1, q['ceil'])
                save(f'{d}/{name}_{i}.wav', x); print(f'{name}_{i}  {len(x) / SR:.2f} s  loud {loud(x):.1f}  peak {top(x):.1f}', flush=True)
            except Exception as e: print('ERR', name, i, repr(e), flush=True); import traceback; traceback.print_exc()
def hash_(s):
    h = 5381
    for c in s: h = (h * 33 + ord(c)) & 0x3fffffff
    return h
