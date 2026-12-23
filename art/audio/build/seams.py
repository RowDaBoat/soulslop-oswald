"""
Are the loops really without a seam? Reads the finished m4a files, not the masters.
  python seams.py
For every loop: how far is the sound around the loop end from the sound around the loop start (they are the same music, encoded twice), how large is the step
at the jump compared with the largest step around it, and does the colour of the sound change there more than in the same bar when it is played through?
"""
import json, os, sys
from dsp import *

PUBLIC = os.environ.get('AUDIO_PUBLIC') or os.path.abspath(os.path.join(os.path.dirname(__file__), '../../../public/assets/audio')); m = json.load(open(f'{PUBLIC}/audio.json')); bad = 0
def colour(x):
    """change of the spectrum from one 21 ms window to the next, 0 = none"""
    f, t, S = signal.stft(x, SR, nperseg=1024, noverlap=512); L = np.log10(np.abs(S) + 1e-4); return np.abs(np.diff(L, axis=1)).mean(0)
def check(name, x, lo, hi, w=.12):
    global bad
    a, b, n = sec(lo), sec(hi), sec(w); u, v = x[a - n:a + n], x[b - n:b + n]; m_ = min(len(u), len(v)); u, v = u[:m_], v[:m_]; diff = 10 * np.log10(((u - v) ** 2).mean() / ((u ** 2).mean() + 1e-12) + 1e-12)
    q = sec(w); mono = lambda y: y if y.ndim == 1 else y.mean(1); j = np.concatenate([x[b - q:b], x[a:a + q]]); step = np.abs(j[q] - j[q - 1]).max(); usual = np.abs(np.diff(j, axis=0)).max(); here, through = colour(mono(j)).max(), max(colour(mono(u)).max(), colour(mono(v)).max())
    ok = diff < -18 and step <= usual * 1.05 and here <= through * 1.1; bad += not ok
    print(f'{"ok  " if ok else "FAIL"} {name:20s} loop {hi - lo:7.3f} s   both ends differ by {diff:6.1f} dB   step at the jump {step:.4f}, usual {usual:.4f}   change of colour {here:.3f}, played through {through:.3f}')


if __name__ == '__main__':
    for look in ('souls', 'retro'):
        for k, t in m['tracks'].items():
            if 'loop' in t: check(f'{k} {look}', load(f'{PUBLIC}/{t[look]}', mono=False), *t['loop'])
        x = load(f'{PUBLIC}/{m["atlas"][look]["file"]}'); lag = np.argmax(np.abs(x[:sec(.3)])) / SR - m['atlas'][look]['sync']
        for k in ('torch', 'mace_drag', 'circlet_loop'):
            for i, (off, n, wrap) in enumerate(m['sounds'][k][look]): check(f'{k}_{i} {look}', x, off + wrap + lag, off + wrap + n + lag, .1)
    sys.exit(1 if bad else 0)
