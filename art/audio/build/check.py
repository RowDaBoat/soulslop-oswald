"""
Reads what prove.mjs recorded: loudness (ebur128), true peak, clipped samples, holes, the look change. Draws pictures.
  python check.py <folder of prove.mjs> [fight-souls fight-retro swap live ...]
"""
import json, os, re, subprocess, sys
from dsp import *
import matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt

D = sys.argv[1]; names = sys.argv[2:] or [f[:-4] for f in sorted(os.listdir(D)) if f.endswith('.wav')]
def ebur(f):
    s = subprocess.run(['ffmpeg', '-hide_banner', '-nostats', '-i', f, '-af', 'ebur128=peak=true', '-f', 'null', '-'], capture_output=True, text=True).stderr; s = s[s.rindex('Summary:'):]; g = lambda k: float(re.search(k + r':\s+(-?[\d.]+|-inf)', s).group(1)); return dict(I=g('I'), LRA=g('LRA'), peak=g('Peak'))
def short(x, w=3.0, h=.1):
    k = highshelf(hp(x, 38), 1500, 4); p = np.cumsum(np.concatenate([[0], (k ** 2).sum(1)])); n, m = sec(w), sec(h); a = np.arange(0, len(x) - n, m); return a / SR + w / 2, -.691 + 10 * np.log10((p[a + n] - p[a]) / n + 1e-12)
COL = {'hit': '#7fd4ff', 'boss:impact': '#ffb65c', 'boss:telegraph': '#c7a6ff', 'circlet:burst': '#ffe27a', 'circlet:shoot': '#ffe27a', 'shockwave': '#ffd000', 'player:drink': '#7dff9a'}
for n in names:
    f = f'{D}/{n}.wav'; x = load(f, mono=False); e = ebur(f); a = np.abs(x).max(1); t, s = short(x); clip = int((a > .999).sum()); q = sec(.05); r = np.sqrt((x[:len(x) // q * q] ** 2).mean(1).reshape(-1, q).mean(1)); dc = float(np.abs(x.mean(0)).max())
    print(f'{n}: {len(x) / SR:.1f} s  {e["I"]:.1f} LUFS  range {e["LRA"]:.1f} LU  true peak {e["peak"]:.1f} dBTP  short-term {s.min():.1f}..{s.max():.1f}  clipped samples {clip}  offset {dc:.5f}  silent 50 ms windows {int((r < 1e-5).sum())}', flush=True)
    m = x.mean(1); ff, tt, S = signal.spectrogram(m[::2], SR // 2, nperseg=2048, noverlap=max(0, 2048 - max(256, len(m) // 2 // 1900))); fig, ax = plt.subplots(3, 1, figsize=(19, 10), height_ratios=[1, 2.4, 1], sharex=True)
    k = max(1, len(a) // 3800); ax[0].fill_between(np.arange(len(a) // k) * k / SR, 20 * np.log10(a[:len(a) // k * k].reshape(-1, k).max(1) + 1e-4), -60, color='#6db4ff', lw=0); ax[0].set_ylim(-60, 0); ax[0].axhline(-1.5, color='r', lw=.6); ax[0].set_ylabel('peak dB'); ax[0].set_title(f'{n}   {e["I"]:.1f} LUFS, true peak {e["peak"]:.1f}, range {e["LRA"]:.1f}')
    ax[1].pcolormesh(tt, ff, 10 * np.log10(S + 1e-11), vmin=-95, vmax=-35, cmap='magma', rasterized=True); ax[1].set_yscale('log'); ax[1].set_ylim(35, 12000); ax[2].plot(t, s, color='#e8c06a'); ax[2].set_ylim(-45, -8); ax[2].grid(alpha=.25); ax[2].set_ylabel('short-term LUFS')
    j = f'{D}/{n}.json'
    if os.path.exists(j):
        q = json.load(open(j))
        if isinstance(q, dict):
            for at, k_, o, w in q['said']:
                if k_ in COL: ax[0].axvline(at, color=COL[k_], lw=.7, alpha=.8)
            for at, state in q['marks']:
                for b in ax: b.axvline(at, color='w', lw=1)
                ax[1].text(at + .2, 9000, state, color='w', fontsize=9)
        else:
            for at in q:
                ax[1].axvline(at, color='w', lw=1); lvl = lambda u, v: 10 * np.log10((x[sec(u):sec(v)] ** 2).mean() + 1e-12); w = [lvl(at + i * .01, at + i * .01 + .02) for i in range(-30, 60)]; jump = np.abs(np.diff(x[sec(at - .02):sec(at + .2)], axis=0)).max(); usual = np.abs(np.diff(x[sec(at - 1):sec(at - .02)], axis=0)).max(); print(f'  change at {at}: before {lvl(at - .3, at):.1f} dB, after {lvl(at + .2, at + .5):.1f} dB, lowest 20 ms window during it {min(w[28:55]):.1f} dB, steepest step {jump:.3f} (usual {usual:.3f})')
    for b in ax: b.set_facecolor('#0c0c0e'); b.margins(x=0)
    plt.tight_layout(); plt.savefig(f'{D}/{n}.png', dpi=80, facecolor='#d8d8d8'); plt.close()
