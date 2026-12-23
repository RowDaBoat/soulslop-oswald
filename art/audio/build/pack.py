"""
Puts all effects of a look into one long mono file (an atlas) and encodes everything as AAC in m4a, which every browser decodes, Safari included.

A codec adds some silence in front, and browsers do not agree on how much of it they remove. Each atlas therefore begins with a click at exactly 0.1 s.
The game finds it after decoding and knows the shift. Loops get a piece of themselves before and after, so that the loop points lie in continuous sound.
"""
import hashlib, json, os, shutil, subprocess, sys
from concurrent.futures import ThreadPoolExecutor
from dsp import *
from paths import *
from kit import RECIPES
import sfx_souls; SOULS = dict(RECIPES); RECIPES.clear()
import sfx_retro; RETRO = {k: v for k, v in RECIPES.items()}

SYNC, FIRST, GAP, WRAP = .1, .36, .07, .16
MEET = {'sw_light', 'sw_heavy', 'mace_whoosh', 'mace_circle', 'tell_light', 'tell_heavy'}           # their loudest moment is timed to the picture
KBPS = dict(souls=112, retro=96); MUSIC = dict(battle=160, rage=176, victory=144, defeat=144, dungeon=80)
RATE = {'dungeon': dict(souls=24000, retro=24000), **{k: dict(retro=32000) for k in ('battle', 'rage', 'victory', 'defeat')}}     # what the game decodes to: saves a third of the memory


AAC = ['aac_at', '-aac_at_mode', 'cvbr'] if ' aac_at ' in subprocess.run(['ffmpeg', '-hide_banner', '-encoders'], capture_output=True, text=True).stdout else ['aac']


def encode(wav, out, kbps):
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', wav, '-map_metadata', '-1', '-c:a', *AAC, '-b:a', f'{kbps}k', '-movflags', '+faststart', out], check=True); return os.path.getsize(out)
def atlas(look, recipes):
    parts = [np.zeros(sec(FIRST))]; k = sec(SYNC); parts[0][k - 1:k + 2] = (.55, 1.0, .55); pos = sec(FIRST); table = {}
    for name, q in recipes.items():
        table[name] = []
        for i in range(q['n']):
            x = load(f'{OUT}/{look}/{name}_{i}.wav')
            if q['loop']: w = sec(WRAP); table[name].append([round(pos / SR, 6), round(len(x) / SR, 6), WRAP]); x = np.concatenate([x[-w:], x, x[:w]])
            else: table[name].append([round(pos / SR, 6), round(len(x) / SR, 6), *([round(float(np.argmax(rms_env(x, .03))) / SR, 3)] if name in MEET else [])])
            parts += [x, np.zeros(sec(GAP))]; pos += len(x) + sec(GAP)
    y = np.concatenate(parts); save(f'{OUT}/{look}.wav', y); return table, len(y) / SR


if __name__ == '__main__':
    os.makedirs(PUBLIC, exist_ok=True); missing = set(SOULS) ^ set(RETRO)
    if missing: sys.exit(f'only in one look: {missing}')
    # everything is made beside the public folder and moved there in one go, so that a page which loads just now never gets half of it
    m = dict(version='', atlas={}, sounds={k: {} for k in SOULS}, tracks={}); new = f'{OUT}/public'; os.makedirs(new, exist_ok=True); jobs = []
    for look, r in (('souls', SOULS), ('retro', RETRO)):
        t, d = atlas(look, r); jobs.append((f'{OUT}/{look}.wav', f'{look}.m4a', KBPS[look])); m['atlas'][look] = dict(file=f'{look}.m4a', sync=SYNC); print(f'{look} atlas {d:.1f} s, {sum(len(v) for v in t.values())} sounds', flush=True)
        for k, v in t.items(): m['sounds'][k][look] = v
    for n, kb in MUSIC.items():
        info = json.load(open(f'{OUT}/music/{n}.json')); jobs += [(f'{OUT}/music/{n}.{look}.wav', f'{n}-{look}.m4a', kb) for look in ('souls', 'retro')]
        m['tracks'][n] = {**{look: f'{n}-{look}.m4a' for look in ('souls', 'retro')}, **{k: ([round(q, 6) for q in v] if isinstance(v, (list, tuple)) else round(v, 6)) for k, v in info.items()}, **({'rate': RATE[n]} if n in RATE else {})}
    with ThreadPoolExecutor(3) as pool: sizes = list(pool.map(lambda j: encode(j[0], f'{new}/{j[1]}', j[2]), jobs))
    for (_, f, _), size in zip(jobs, sizes): print(f'{f} {size / 1e6:.2f} MB')
    h = hashlib.sha256(); names = sorted(f for _, f, _ in jobs)
    for f in names: h.update(open(f'{new}/{f}', 'rb').read())
    m['version'] = h.hexdigest()[:10]; json.dump(m, open(f'{new}/audio.json', 'w'), separators=(',', ':'))
    for f in [*names, 'audio.json']: shutil.copyfile(f'{new}/{f}', f'{PUBLIC}/{f}.new')
    for f in [*names, 'audio.json']: os.replace(f'{PUBLIC}/{f}.new', f'{PUBLIC}/{f}')
    for f in set(os.listdir(PUBLIC)) - {*names, 'audio.json'}: print(f'not mine: {f}')
    print(f'total {sum(sizes) / 1e6:.2f} MB, version {m["version"]}')
