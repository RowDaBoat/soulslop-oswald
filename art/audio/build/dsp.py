"""Small sound workshop on numpy/scipy. Everything is float, 48 kHz, mono = (n,), stereo = (n, 2)."""
import subprocess, wave
from fractions import Fraction
import numpy as np
from scipy import signal

SR = 48000
rng = np.random.default_rng(1997)
db = lambda x: 10 ** (x / 20)
sec = lambda t: int(round(t * SR))


# ---------------------------------------------------------------- files
def load(path, mono=True, ss=None, t=None, sr=SR):
    c = ['ffmpeg', '-v', 'error'] + (['-ss', f'{ss:.6f}'] if ss else []) + ['-i', str(path)] + (['-t', f'{t:.6f}'] if t else [])
    c += ['-map', '0:a:0', '-ac', '1' if mono else '2', '-ar', str(sr), '-f', 'f32le', '-']
    x = np.frombuffer(subprocess.run(c, capture_output=True, check=True).stdout, np.float32).astype(np.float64)
    return x if mono else x.reshape(-1, 2)


def save(path, x):
    y = np.clip(np.asarray(x), -1, 1)
    if y.ndim == 1: y = y[:, None]
    d = np.round(y * 8388607).astype('<i4'); b = d.reshape(-1).view(np.uint8).reshape(-1, 4)[:, :3].tobytes()
    with wave.open(str(path), 'wb') as w: w.setnchannels(y.shape[1]); w.setsampwidth(3); w.setframerate(SR); w.writeframes(b)


# -------------------------------------------------------------- filters
def _sos(x, sos, zero=False): return (signal.sosfiltfilt if zero else signal.sosfilt)(sos, x, axis=0)
def hp(x, f, order=2, zero=False): return _sos(x, signal.butter(order, f, 'high', fs=SR, output='sos'), zero)
def lp(x, f, order=2, zero=False): return _sos(x, signal.butter(order, min(f, SR * .49), 'low', fs=SR, output='sos'), zero)
def bp(x, lo, hi, order=2, zero=False): return _sos(x, signal.butter(order, [lo, min(hi, SR * .49)], 'band', fs=SR, output='sos'), zero)


def _biquad(kind, f, gain, q):
    A = 10 ** (gain / 40); w = 2 * np.pi * f / SR; c, s = np.cos(w), np.sin(w); a = s / (2 * q); r = 2 * np.sqrt(A) * a
    if kind == 'peak': b = [1 + a * A, -2 * c, 1 - a * A]; d = [1 + a / A, -2 * c, 1 - a / A]
    elif kind == 'low': b = [A * ((A + 1) - (A - 1) * c + r), 2 * A * ((A - 1) - (A + 1) * c), A * ((A + 1) - (A - 1) * c - r)]; d = [(A + 1) + (A - 1) * c + r, -2 * ((A - 1) + (A + 1) * c), (A + 1) + (A - 1) * c - r]
    elif kind == 'high': b = [A * ((A + 1) + (A - 1) * c + r), -2 * A * ((A - 1) + (A + 1) * c), A * ((A + 1) + (A - 1) * c - r)]; d = [(A + 1) - (A - 1) * c + r, 2 * ((A - 1) - (A + 1) * c), (A + 1) - (A - 1) * c - r]
    return np.array([[*[v / d[0] for v in b], *[v / d[0] for v in d]]])
def peak(x, f, gain, q=1.0): return _sos(x, _biquad('peak', f, gain, q))
def lowshelf(x, f, gain, q=.7): return _sos(x, _biquad('low', f, gain, q))
def highshelf(x, f, gain, q=.7): return _sos(x, _biquad('high', f, gain, q))


def sweep(x, f, q=.8, kind='low'):
    """state variable filter whose frequency f (array, Hz) moves"""
    f = np.broadcast_to(np.asarray(f, float), (len(x),)); g = np.tan(np.pi * np.minimum(f, SR * .45) / SR); k = 1 / q; a = b = 0.0; y = np.empty(len(x)); X = x.tolist(); G = g.tolist(); Y = y.tolist(); bandp = kind == 'band'; high = kind == 'high'
    for i, (v, w) in enumerate(zip(X, G)):
        h = (v - (w + k) * a - b) / (1 + w * (w + k)); bd = a + w * h; lw = b + w * bd; a = 2 * bd - a; b = 2 * lw - b; Y[i] = bd * k if bandp else h if high else lw
    return np.array(Y)


# --------------------------------------------------------- time, pitch, level
def speed(x, r):
    """varispeed: r = 2 is an octave up and half as long. Bigger things sound slower and lower"""
    if abs(r - 1) < 1e-4: return x
    f = Fraction(1 / r).limit_denominator(160); return signal.resample_poly(x, f.numerator, f.denominator, axis=0, window=('kaiser', 7.0))
def semi(x, s): return speed(x, 2 ** (s / 12))


def stretch(x, k, n=2048):
    """longer (k > 1) or shorter at the same pitch, phase vocoder with locked transients"""
    if abs(k - 1) < 1e-3: return x
    h = n // 4; w = np.hanning(n + 1)[:-1]; x = np.pad(x, (n, n * 2)); hs = h; ha = h / k; m = int((len(x) - n * 2) / ha); om = 2 * np.pi * np.arange(n // 2 + 1) * 1.0 / n
    y = np.zeros(int(m * hs + n * 2)); ph = None; last = None; W = np.zeros(len(y))
    for i in range(m):
        p = int(i * ha); A = np.fft.rfft(x[p:p + n] * w)
        mag, an = np.abs(A), np.angle(A)
        if ph is None: ph = an
        else:
            C = np.fft.rfft(x[max(0, p - hs):max(0, p - hs) + n] * w); d = an - np.angle(C) - om * hs; d -= 2 * np.pi * np.round(d / (2 * np.pi)); ph = ph + om * hs + d
            if last is not None and mag.sum() > 1.9 * last: ph = an
        last = mag.sum(); s = int(i * hs); y[s:s + n] += np.fft.irfft(mag * np.exp(1j * ph)) * w; W[s:s + n] += w * w
    y = y / np.maximum(W, .4); a = int(n * k * 1.0); return y[a:a + int((len(x) - 3 * n) * k)]


def fade(x, a=.002, b=.02, curve=2.0):
    """soft ends"""
    y = np.array(x, float); i, j = min(sec(a), len(y)), min(sec(b), len(y)); sh = (slice(None),) + (None,) * (y.ndim - 1)
    if i: y[:i] *= (np.linspace(0, 1, i, endpoint=False) ** .7)[sh]
    if j: y[-j:] *= (np.linspace(1, 0, j) ** curve)[sh]
    return y
def cut(x, a, b=None, fi=.002, fo=.02): return fade(x[sec(a):sec(b) if b is not None else None], fi, fo)
def pad(x, t): n = sec(t); return np.concatenate([x, np.zeros((max(0, n - len(x)),) + x.shape[1:])])
def shape(x, pts, curve='lin'):
    """multiplies with a line through (t, gain) points"""
    t, g = zip(*pts); e = np.interp(np.arange(len(x)) / SR, t, g); e = e * e if curve == 'sq' else e; return x * (e if x.ndim == 1 else e[:, None])
def decay(n, t60): return 10 ** (-3 * np.arange(n) / (t60 * SR))
def mix(*parts):
    """parts: (signal, gain dB, start s). Mono and stereo may be mixed"""
    st = any(p[0].ndim == 2 for p in parts); n = max(sec(p[2] if len(p) > 2 else 0) + len(p[0]) for p in parts); y = np.zeros((n, 2) if st else n)
    for p in parts:
        s, g, a = p[0], db(p[1]) if len(p) > 1 else 1, sec(p[2]) if len(p) > 2 else 0
        if st and s.ndim == 1: s = s[:, None]
        y[a:a + len(s)] += s * g
    return y
def sat(x, drive=6.0, asym=0.0):
    """tape-like: loud parts get dense, new overtones"""
    g = db(drive); y = np.tanh((x + asym * np.abs(x)) * g) / np.tanh(g); return y - (np.mean(y) if asym else 0)
def deepen(x, amount=-6.0, below=130, lo=170, hi=620):
    """Overtones for what lies below `below` Hz, so that a laptop, which cannot play the bass itself, still tells how heavy a thing is.
    amount: their peak in dB against the peak of the bass"""
    b = lp(x, below, 3); p = np.abs(b).max()
    if p < 1e-6: return x
    b = b / p; y = bp(np.tanh(4 * b) + .7 * np.abs(b), lo, hi); return x + y / (np.abs(y).max() + 1e-9) * p * db(amount)
def rms_env(x, win=.01):
    y = x if x.ndim == 1 else np.sqrt((x ** 2).mean(1)); n = max(1, sec(win)); c = np.cumsum(np.concatenate([[0], y ** 2, np.zeros(n)])); e = np.sqrt(np.maximum(0, c[n:] - c[:-n]) / n); return e[:len(y)]
def compress(x, thr=-18, ratio=3, att=.004, rel=.08, makeup=0):
    e = np.abs(x) if x.ndim == 1 else np.abs(x).max(1); D = 16; m = len(e) // D + 1; p = np.pad(e, (0, m * D - len(e))).reshape(m, D).max(1); a, r = np.exp(-D / (att * SR)), np.exp(-D / (rel * SR)); s = 0.0; o = np.empty(m)
    for i, v in enumerate(p.tolist()): k = a if v > s else r; s = k * s + (1 - k) * v; o[i] = s
    g = np.minimum(0, (thr - 20 * np.log10(o + 1e-9)) * (1 - 1 / ratio)); g = np.interp(np.arange(len(e)), np.arange(m) * D, g); g = 10 ** ((g + makeup) / 20); return x * (g if x.ndim == 1 else g[:, None])
def transient(x, amount=6.0, fast=.002, slow=.04):
    """more (or less) attack: gain follows the difference of a fast and a slow envelope"""
    e = np.abs(x); f = signal.lfilter([1 - np.exp(-1 / (fast * SR))], [1, -np.exp(-1 / (fast * SR))], e); s = signal.lfilter([1 - np.exp(-1 / (slow * SR))], [1, -np.exp(-1 / (slow * SR))], e)
    d = np.clip((f - s) / (np.maximum(f, s) + 1e-6), 0, 1); return x * db(amount * d)
def gate(x, thr=-50, hold=.03, rel=.08, depth=-40):
    e = rms_env(x, .005); D = 48; m = len(e) // D + 1; p = np.pad(e, (0, m * D - len(e))).reshape(m, D).max(1); on = p > db(thr); g = 0.0; h = 0; o = np.empty(m); r = np.exp(-D / (rel * SR))
    for i, v in enumerate(on.tolist()):
        if v: h = int(hold * SR / D); g = 1.0
        elif h > 0: h -= 1
        else: g = max(db(depth), g * r)
        o[i] = g
    return x * np.interp(np.arange(len(x)), np.arange(m) * D, o)
def denoise(x, ref=None, amount=1.6, floor=.08, n=1024):
    """spectral subtraction. ref: a piece of the recording with nothing but noise, otherwise the quietest tenth"""
    f, t, S = signal.stft(x, SR, nperseg=n, noverlap=n * 3 // 4); M = np.abs(S)
    N = np.abs(signal.stft(ref, SR, nperseg=n, noverlap=n * 3 // 4)[2]).mean(1) if ref is not None else np.sort(M, 1)[:, :max(2, M.shape[1] // 10)].mean(1) * 1.3
    g = np.clip(1 - (amount * N[:, None] / (M + 1e-9)) ** 2, floor ** 2, 1) ** .5; g = signal.convolve2d(g, np.ones((3, 3)) / 9, 'same', 'symm'); return signal.istft(S * g, SR, nperseg=n, noverlap=n * 3 // 4)[1][:len(x)]


# --------------------------------------------------------------- measuring
_K = np.vstack([signal.butter(2, 38, 'high', fs=SR, output='sos'), _biquad('high', 1500, 4, .7)])
def loud(x, win=.1):
    """loudest moment in LUFS over a window: how hard a short sound hits"""
    y = x if x.ndim == 1 else x; k = signal.sosfilt(_K, np.concatenate([y, np.zeros((sec(win),) + y.shape[1:])]), axis=0); p = k ** 2 if k.ndim == 1 else (k ** 2).sum(1); n = sec(win); c = np.cumsum(np.concatenate([[0], p])); return float(-.691 + 10 * np.log10(((c[n:] - c[:-n]) / n).max() + 1e-12))
def top(x): return float(20 * np.log10(np.abs(x).max() + 1e-12))
def tp(x):
    """true peak, 4 x oversampled"""
    y = x if x.ndim == 2 else x[:, None]; return max(top(signal.resample_poly(y[:, c], 4, 1)) for c in range(y.shape[1]))
def norm(x, peak=-1.0): return x * db(peak - top(x))
def level(x, lufs, win=.1, ceil=-1.0):
    """to a loudness, peaks rounded off softly when they would not fit"""
    y = x * db(lufs - loud(x, win))
    for _ in range(4):
        if top(y) <= ceil: break
        y = soft(y, ceil); y = y * db(min(0.0, 99) if loud(y, win) >= lufs - .1 else min(1.5, lufs - loud(y, win)))
    return soft(y, ceil)
def soft(x, ceil=-1.0, knee=.72):
    """rounds everything above knee * ceiling towards the ceiling"""
    c = db(ceil); k = knee * c; a = np.abs(x); o = a > k
    if not o.any(): return x
    y = np.array(x); y[o] = np.sign(x[o]) * (k + (c - k) * np.tanh((a[o] - k) / (c - k))); return y
def onset(x, rel=-26):
    """first sample that comes within rel dB of the peak"""
    a = np.abs(x) if x.ndim == 1 else np.abs(x).max(1); return int(np.argmax(a > a.max() * db(rel)))
def trim(x, pre=.0015, rel=-26, tail=-52):
    """starts right at the attack and ends where it has become inaudible"""
    i = max(0, onset(x, rel) - sec(pre)); y = x[i:]; e = rms_env(y, .02); on = np.nonzero(e > e.max() * db(tail))[0]; j = min(len(y), (on[-1] if len(on) else len(y)) + sec(.02)); return fade(y[:j], pre * .6, min(.06, j / SR * .3))


# --------------------------------------------------------------- synthesis
def noise(t, color=0.0):
    """color 0 white, -3 pink, -6 brown (dB per octave)"""
    n = sec(t); X = np.fft.rfft(rng.standard_normal(n + 64)); f = np.arange(len(X)) / (n + 64) * SR; X *= np.maximum(f, 20) ** (color / 6.02); x = np.fft.irfft(X)[:n]; return x / (np.abs(x).max() + 1e-9)
def tone(f, t, phase=0.0):
    """sine whose frequency may be a number, a pair (from, to) falling exponentially, or an array"""
    n = sec(t); f = np.asarray(f, float); q = f if f.shape == (n,) else np.full(n, float(f)) if f.ndim == 0 else f[0] * (f[1] / f[0]) ** np.linspace(0, 1, n); return np.sin(2 * np.pi * np.cumsum(q) / SR + phase)
def drop(f0, f1, t, fall=.05, t60=None):
    """the pitch falls quickly from f0 to f1 and stays there: body of a big blow"""
    n = sec(t); q = f1 + (f0 - f1) * np.exp(-np.arange(n) / (fall * SR)); return np.sin(2 * np.pi * np.cumsum(q) / SR) * decay(n, t60 or t) * np.minimum(1, np.arange(n) / sec(.002))
def modes(freqs, t60s, amps, t, jitter=0.0, beat=0.0):
    """ringing metal or glass: a bundle of decaying partials. beat: every partial is a pair, slightly out of tune, as in real plates"""
    n = sec(t); k = np.arange(n) / SR; y = np.zeros(n)
    for f, d, a in zip(freqs, t60s, amps):
        f = f * (1 + jitter * rng.uniform(-1, 1))
        if f > SR * .46: continue
        w = 2 * np.pi * f * k + rng.uniform(0, 6.28); s = np.sin(w) if not beat else .6 * np.sin(w) + .4 * np.sin(w * (1 + beat * rng.uniform(.4, 1.6) / f) + rng.uniform(0, 6.28)); y += a * s * 10 ** (-3 * k / d)
    return y
def grains(t, rate, make, env=None):
    """random crumbs: make(i) gives one grain, rate per second (number or function of time)"""
    y = np.zeros(sec(t) + SR); s = 0.0; i = 0
    while True:
        r = rate(s) if callable(rate) else rate; s += rng.exponential(1 / max(r, .1))
        if s >= t: break
        g = make(i) * (env(s) if env else 1); a = sec(s); y[a:a + len(g)] += g[:len(y) - a]; i += 1
    return y[:sec(t) + SR // 2]
def room(x, t60=.35, wet=-12, pre=.006, size=1.0, bright=5000):
    """a short piece of real space around a dry recording"""
    n = sec(t60 * 1.1); ir = rng.standard_normal(n) * decay(n, t60); ir = lp(hp(ir, 120), bright); ir[:sec(.002)] *= np.linspace(0, 1, sec(.002))
    for d, g in ((.0071, .7), (.0113, -.55), (.0173, .5), (.0239, -.4), (.0313, .33)): ir[sec(d * size)] += g * np.abs(ir).max() * 6
    ir /= np.sqrt((ir ** 2).sum()); w = signal.fftconvolve(x, ir); return mix((x, 0, 0), (w, wet, pre))
