"""An arcade board of the nineties in numpy: pulse and saw voices without aliasing, two-operator FM, a shift-register noise and sampled-looking drums."""
import numpy as np
from dsp import SR, sec, db, rng, signal, lp, hp, bp

A4 = 440.0
hz = lambda m: A4 * 2 ** ((np.asarray(m, float) - 69) / 12)
_N = dict(c=0, d=2, e=4, f=5, g=7, a=9, b=11)
def note(s):
    """'eb5' -> 75"""
    p = _N[s[0]]; i = 1
    while i < len(s) and s[i] in '#b': p += 1 if s[i] == '#' else -1; i += 1
    return p + 12 * (int(s[i:]) + 1)


def phase(f, n):
    f = np.asarray(f, float); return np.cumsum(np.broadcast_to(f, (n,)) if f.ndim == 0 else f) / SR, (np.broadcast_to(f, (n,)) if f.ndim == 0 else f) / SR
def _blep(t, dt):
    """polynomial correction around a jump at t = 0 (t in 0..1)"""
    y = np.zeros(len(t)); a = t < dt; q = t[a] / dt[a]; y[a] = q + q - q * q - 1; b = t > 1 - dt; q = (t[b] - 1) / dt[b]; y[b] = q * q + q + q + 1; return y
def saw(f, n):
    p, d = phase(f, n); t = p % 1; return 2 * t - 1 - _blep(t, d)
def pulse(f, n, duty=.5):
    p, d = phase(f, n); t = p % 1; u = (p + 1 - duty) % 1; return (np.where(t < duty, 1.0, -1.0) + _blep(t, d) - _blep(u, d)) - (2 * np.mean(duty) - 1)
def tri(f, n):
    p, _ = phase(f, n); t = p % 1; return np.round((4 * np.abs(t - .5) - 1) * 7.5) / 7.5     # sixteen steps, like the old ones
def fm(f, n, ratio=1.0, index=2.0, fall=None, feedback=0.0):
    """carrier + modulator. index may fall over time (seconds until 1/e)"""
    p, _ = phase(f, n); i = index * (np.exp(-np.arange(n) / (fall * SR)) if fall else 1); m = np.sin(2 * np.pi * p * ratio)
    if feedback: m = np.sin(2 * np.pi * p * ratio + feedback * m)
    return np.sin(2 * np.pi * p + i * m)
def lfsr(rate, n, short=False):
    """noise of a 15-bit shift register clocked at `rate` Hz (number or array). short: the metallic 93-step loop"""
    L = 93 if short else 32767; r = np.random.default_rng(5 if short else 6); tab = r.integers(0, 2, L) * 2.0 - 1; k = (np.cumsum(np.broadcast_to(np.asarray(rate, float), (n,))) / SR).astype(int) % L; return tab[k]


def env(n, a=.003, d=.1, s=.6, r=.03, gate=None):
    """attack, decay to s, release that ends with the note"""
    t = np.arange(n) / SR; e = np.minimum(1, t / max(a, 1e-4)) * (s + (1 - s) * np.exp(-np.maximum(0, t - a) / max(d, 1e-4))); k = min(n, sec(r)); e[n - k:] *= np.linspace(1, 0, k); return e
def vibrato(f, n, depth=.25, rate=5.6, delay=.18, scoop=0.0):
    t = np.arange(n) / SR; return f * 2 ** ((depth * np.sin(2 * np.pi * rate * t) * np.clip((t - delay) / .15, 0, 1) - scoop * np.exp(-t / .02)) / 12)
def board(x, rate=24000, bits=11):
    """through the converter of the machine"""
    from math import gcd
    g = gcd(rate, SR); y = signal.resample_poly(x, rate // g, SR // g, axis=0); q = 2 ** (bits - 1); y = np.round(y * q) / q; return signal.resample_poly(y, SR // g, rate // g, axis=0)[:len(x)]
