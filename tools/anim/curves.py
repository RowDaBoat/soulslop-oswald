"""Timing: keys with eases, momentum, ring-down, and the additive wobble curves. Time unit = frames at 60 fps.

A segment between two keys is a cubic whose end speeds are chosen by the ease. Speeds are multiples of the segment's mean speed:
0 = stands still there, 1 = linear, 3 = as hard as a cubic can accelerate (70 % of the way in the last third).
Automatic keys: extremes stand still, keys on the way are passed smoothly. A key that is reached with a forced speed and left
automatically keeps its momentum. 'hit' keys stop dead, 'ring' keys turn the arrival speed into a damped overshoot:
ring=(Hz, damping) or (Hz, damping, size of the first overshoot in the channel's own unit, degrees for directions).
"""
import numpy as np
import rig as R
from rig import unit, dot, norm, cross, ap, T

EASE = {None: (None, None), 'smooth': (None, None), 'lin': (1, 1), 'io': (0, 0),
        'in': (0, 2), 'in3': (0, 3), 'slam': (0, 3),            # accelerate into the key. slam = in3 + dead stop
        'out': (2, 0), 'out3': (3, 0), 'snap': (2.6, .4),        # leave at once, arrive softly
        'go': (0, None), 'stop': (None, 0), 'pass': (None, 1)}

class Mistake(ValueError):
    """something in a clip file that cannot work: the animator gets the line and this text instead of a stack trace"""

class Key:
    __slots__ = ('t', 'x', 'dep', 'arr', 'hit', 'ring')
    def __init__(s, t, x, dep=None, arr=None, hit=False, ring=None): s.t, s.x, s.dep, s.arr, s.hit, s.ring = float(t), x, dep, arr, hit, ring

def mk(t, x, ease=None, v=None, hit=False, ring=None):
    """v: speed at this key itself, 0 = stand still, a number = multiple of the mean speed of the segment before (and carried on)"""
    if isinstance(ease, tuple) and len(ease) == 2: d, a = ease
    else:
        if ease not in EASE: raise Mistake(f"unknown ease {ease!r}, use one of {' '.join(k for k in EASE if k)} or a (departure, arrival) pair")
        d, a = EASE[ease]
    if v is not None: a = v
    k = Key(t, x, None, a, hit or ease == 'slam', ring); return k, d           # d belongs to the previous key's departure

def _auto(s0, s1, h0, h1, vec):
    """slope of an automatic key between secants s0, s1"""
    if vec:
        a, b = norm(s0), norm(s1)
        if a < 1e-9 or b < 1e-9: return s0 * 0
        c = float(dot(s0, s1) / (a * b)); f = R.smoothstep(c, -.35, .35); v = (h1 * s0 + h0 * s1) / (h0 + h1); m = 2.2 * min(a, b); q = norm(v); return v * f * min(1, m / max(q, 1e-9))
    w0, w1 = 2 * h1 + h0, h1 + 2 * h0; return (w0 + w1) / (w0 / s0 + w1 / s1) if s0 * s1 > 1e-18 else 0.0

def speeds(keys, sec, loop=None, vec=False):
    """keys sorted, sec[i] = secant (units per frame) of segment i -> arrival and departure speed per key"""
    n = len(keys); z = np.zeros_like(sec[0]) if len(sec) else np.zeros(1); vi, vo = [z] * n, [z] * n; h = [keys[i + 1].t - keys[i].t for i in range(n - 1)]
    for i, k in enumerate(keys):
        if 0 < i < n - 1: a = _auto(sec[i - 1], sec[i], h[i - 1], h[i], vec)
        elif loop and n > 2: a = _auto(sec[-1], sec[0], h[-1], h[0], vec)
        else: a = z
        vi[i] = a if k.arr is None or i == 0 else sec[i - 1] * k.arr
        if k.hit or k.ring: vo[i] = z
        elif k.dep is not None and i < n - 1: vo[i] = sec[i] * k.dep
        elif k.arr is not None and i and i < n - 1:                                      # carry the momentum on, as far as the next segment allows
            s = sec[i]
            if vec: m = norm(s); d = float(dot(vi[i], s) / max(m, 1e-9)); q = norm(vi[i]); vo[i] = vi[i] * (min(1, 3 * m / max(q, 1e-9)) * R.smoothstep(d / max(q, 1e-9), -.2, .5))
            else: vo[i] = np.where(vi[i] * s > 0, np.sign(s) * np.minimum(np.abs(vi[i]), 3 * np.abs(s)), 0.0)
        else: vo[i] = a
    return vi, vo

def ringing(q, t0, freq, damp):
    """unit-speed impulse response of a damped spring starting at t0. freq in Hz, damp 0..1"""
    w = 2 * np.pi * freq / R.FPS; wd = w * np.sqrt(max(1e-4, 1 - damp * damp)); x = np.maximum(q - t0, 0); return np.exp(-damp * w * x) * np.sin(wd * x) / wd
def overshoot(q, k, v, seg, unit_=1.0):
    """ring-down after key k that was reached with speed v (number or vector). Without a given size it follows from the speed, but never more than a third of the way just travelled"""
    f, d = k.ring[:2]; r = ringing(q, k.t, f, d); pk = ringing(np.linspace(k.t, k.t + 60, 600), k.t, f, d).max(); m = float(norm(np.atleast_1d(v))); size = k.ring[2] * unit_ if len(k.ring) > 2 else min(m * pk, .33 * seg); return r * (size / pk) if np.ndim(v) == 0 and m < 1e-12 else (r * (size / pk) * np.sign(v) if np.ndim(v) == 0 else r[:, None] * (size / pk) * (np.asarray(v) / max(m, 1e-12)))

class Track:
    """a scalar channel with keys, additive curves and time shift"""
    def __init__(s, default=0.0): s.keys, s.default, s.adds, s.shift = {}, default, [], 0.0
    def key(s, t, x, ease=None, v=None, hit=False, ring=None):
        k, d = mk(t, float(x), ease, v, hit, ring); s.keys[float(t)] = (k, d); return s
    def add(s, fn): s.adds.append(fn); return s
    def value(s, t): return float(s.eval(np.array([float(t)]), plain=True)[0])
    def sorted(s):
        ks = [s.keys[t] for t in sorted(s.keys)]
        for i in range(1, len(ks)): ks[i - 1][0].dep = ks[i][1]
        if ks: ks[-1][0].dep = None
        return [k for k, _ in ks]
    def eval(s, q, loop=None, plain=False):
        """q: frames. loop = clip length in frames: keys repeat with that period"""
        q = np.asarray(q, float) - (0 if plain else s.shift); K = s.sorted(); y = np.full(len(q), float(s.default))
        if loop and K:
            if K[-1].t - K[0].t < loop - 1e-6: e = Key(K[0].t + loop, K[0].x, None, s.keys[K[0].t][0].arr, False, None); K[-1].dep = s.keys[K[0].t][1]; K = K + [e]
            q = (q - K[0].t) % loop + K[0].t
        if len(K) == 1: y[:] = K[0].x
        elif K:
            t = np.array([k.t for k in K]); x = np.array([k.x for k in K]); sec = [np.float64((x[i + 1] - x[i]) / (t[i + 1] - t[i])) for i in range(len(K) - 1)]; vi, vo = speeds(K, sec, loop)
            j = np.clip(np.searchsorted(t, q, 'right') - 1, 0, len(K) - 2); h = t[j + 1] - t[j]; u = np.clip((q - t[j]) / h, 0, 1); vo, vi = np.array(vo, float), np.array(vi, float)
            y = x[j] * (1 + 2 * u) * (1 - u) ** 2 + x[j + 1] * u * u * (3 - 2 * u) + vo[j] * h * u * (1 - u) ** 2 - vi[j + 1] * h * u * u * (1 - u)
            for i, k in enumerate(K):
                if k.ring and i: y = y + overshoot(q, k, float(vi[i]), abs(x[i] - x[i - 1]))
        if not plain:
            for f in s.adds: y = y + (f(q) if callable(f) else np.asarray(f))
        return y

class RotTrack:
    """an orientation channel. Keys are rotation matrices, or directions (then the frame is carried along without twist)"""
    def __init__(s): s.keys, s.shift = {}, 0.0
    def key(s, t, y, x=None, ease=None, v=None, hit=False, ring=None):
        """y = main direction (world), x = second direction or None"""
        k, d = mk(t, (unit(y), None if x is None else np.asarray(x, float)), ease, v, hit, ring); s.keys[float(t)] = (k, d); return s
    def sorted(s, loop=None):
        ks = [s.keys[t] for t in sorted(s.keys)]; out, F = [], None
        for i, (k, d) in enumerate(ks):
            y, x = k.x
            if x is not None: F = R.frame_yx(y, x)
            elif F is None: F = R.frame_yx(y, np.array([0, -1., 0]) if abs(y[1]) < .9 else np.array([0, 0, 1.]))
            else: F = R.rot_between(F[:, 1], y) @ F
            q = Key(k.t, F, None, k.arr, k.hit, k.ring); out.append(q)
            if i: out[i - 1].dep = d
        return out
    def eval(s, q, loop=None):
        q = np.asarray(q, float) - s.shift; K = s.sorted()
        if loop and K[-1].t - K[0].t < loop - 1e-6: k0, d0 = s.keys[min(s.keys)]; K[-1].dep = d0; K.append(Key(K[0].t + loop, K[0].x, None, k0.arr)); q = (q - K[0].t) % loop + K[0].t
        if len(K) == 1: return np.broadcast_to(K[0].x, (len(q), 3, 3)).copy()
        t = np.array([k.t for k in K]); X = np.array([k.x for k in K]); d = R.rotvec(X[1:] @ T(X[:-1])); h = np.diff(t)
        vi, vo = speeds(K, [d[i] / h[i] for i in range(len(h))], loop, vec=True); vi, vo = np.array(vi), np.array(vo); lim = lambda v, hh: v * np.minimum(1, 1.5 / np.maximum(norm(v) * hh / 3, 1e-9))[:, None]   # control points stay within 86 degrees
        j = np.clip(np.searchsorted(t, q, 'right') - 1, 0, len(K) - 2); u = np.clip((q - t[j]) / h[j], 0, 1)
        a, b = X[j], X[j + 1]; c1 = R.rotexp(lim(vo[j], h[j]) * (h[j] / 3)[:, None]) @ a; c2 = R.rotexp(-lim(vi[j + 1], h[j]) * (h[j] / 3)[:, None]) @ b
        L = R.rot_lerp; p, m, n = L(a, c1, u), L(c1, c2, u), L(c2, b, u); y = L(L(p, m, u), L(m, n, u), u)
        for i, k in enumerate(K):
            if k.ring and i: y = R.rotexp(overshoot(q, k, vi[i], float(norm(d[i - 1])), np.pi / 180)) @ y
        return y

# ------------------------------------------------------------------------------------------------- additive curves (functions of the frame)
def jolt(t0, amp, freq=6., damp=.25, attack=1.5):
    """impact shake: a kick at t0 that rings down. amp = size of the first swing. Negative amp = first swing the other way"""
    k = ringing(np.linspace(t0, t0 + 60, 600), t0, freq, damp).max(); return lambda q: amp / k * ringing(q, t0, freq, damp) * np.clip((q - t0) / attack, 0, 1) if attack else amp / k * ringing(q, t0, freq, damp)
def pulse(a, b, amp, peak=.4):
    """one soft bump between frames a and b"""
    def f(q): u = np.clip((np.asarray(q, float) - a) / (b - a), 0, 1); w = np.where(u < peak, u / peak, (1 - u) / (1 - peak)); return amp * w * w * (3 - 2 * w)
    return f
def window(a, b, fade=6): return lambda q: R.smoothstep(q, a - fade, a) * (1 - R.smoothstep(q, b, b + fade)) if fade else ((q >= a) & (q <= b)).astype(float)
def noise(amp, freq=1.2, seed=0, loop=None, win=None):
    """smooth organic drift that is 0 at frame 0. With loop = clip length it repeats exactly. win = window(...) limits it in time"""
    g = np.random.default_rng(seed); n = 5; f = freq * np.array([.55, .8, 1.0, 1.35, 1.9]); a = 1 / np.sqrt(f / freq); a = a / np.sqrt((a ** 2).sum() / 2); p = g.uniform(0, 2 * np.pi, n)
    if loop: f = np.maximum(1, np.round(f * loop / R.FPS)) * R.FPS / loop
    w = lambda q: (a * np.sin(2 * np.pi * f * np.asarray(q, float)[..., None] / R.FPS + p)).sum(-1); return lambda q: amp * .7 * (w(q) - (0 if win else w(0.))) * (win(q) if win else 1)
def breath(amp, period, phase=0., sharp=.3):
    """breathing: quicker in than out, starts at 0 and repeats with period (frames)"""
    f = lambda q: np.sin(2 * np.pi * (q / period - phase) + sharp * np.sin(2 * np.pi * (q / period - phase))); return lambda q: amp * (f(np.asarray(q, float)) - f(0.0))

def smooth(x, sigma, loop=False):
    """gaussian low-pass along axis 0"""
    if sigma <= 0: return np.asarray(x, float)
    x = np.asarray(x, float); r = max(1, int(np.ceil(3 * sigma))); k = np.exp(-.5 * (np.arange(-r, r + 1) / sigma) ** 2); k /= k.sum(); n = len(x)
    if loop: i = (np.arange(-r, n + r)) % (n - 1) if n > 1 else np.zeros(n + 2 * r, int)
    p = x[i] if loop else np.concatenate([np.repeat(x[:1], r, 0), x, np.repeat(x[-1:], r, 0)]); y = p.reshape(len(p), -1); o = np.stack([np.convolve(y[:, c], k, 'valid') for c in range(y.shape[1])], 1); return o.reshape(x.shape)
def smooth_rot(D, sigma, loop=False):
    if sigma <= 0: return D
    q = R.continuous(R.quat(D)); return R.mat(smooth(q, sigma, loop))
def envelope(x, hold, sigma, loop=False):
    """upper envelope of x: widened by hold frames, then smoothed. Used for heel lifts and pelvis drops so they start early and never pop. In a loop the last value is the first one again"""
    x = np.asarray(x, float)
    if loop and len(x) > 2: y = x[:-1]; m = np.max([np.roll(y, k) for k in range(-int(hold), int(hold) + 1)], 0); return smooth(np.append(m, m[0]), sigma, True)
    e = np.concatenate([np.repeat(x[:1], hold), x, np.repeat(x[-1:], hold)]); return smooth(np.max([e[k:k + len(x)] for k in range(2 * int(hold) + 1)], 0), sigma, False)

def spring(x, freq, damp=.6, lead=True, loop=False, sub=4):
    """x (n,...) driven through a damped spring: lags into motion, overshoots out of it. lead = read ahead so the timing stays put"""
    x = np.asarray(x, float); n = len(x); w = 2 * np.pi * freq / R.FPS; d = 2 * damp / w if lead else 0.0; q = np.arange(n) + d; i = np.floor(q).astype(int); f = (q - i).reshape((-1,) + (1,) * (x.ndim - 1)); g = (lambda k: x[k % (n - 1)]) if loop else (lambda k: x[np.clip(k, 0, n - 1)]); t = g(i) * (1 - f) + g(i + 1) * f
    y = np.empty_like(t); p, v = t[0].copy() if hasattr(t[0], 'copy') else t[0], np.zeros_like(t[0]); h = 1 / sub
    for r in range(2 if loop else 1):
        for k in range(n):
            a = t[k - 1] if k else t[0]
            for m in range(sub): u = a + (t[k] - a) * (m + 1) / sub; v = v + h * (w * w * (u - p) - 2 * damp * w * v); p = p + h * v
            y[k] = p
    return y
def spring_rot(D, freq, damp=.6, lead=True, loop=False):
    q = R.continuous(R.quat(D)); return R.mat(spring(q, freq, damp, lead, loop))
