"""Where the originals are (fetch.py puts them there) and where the finished pieces go. Both stay outside the repository."""
import functools, glob, os, sys
SRC = os.environ.get('AUDIO_SRC'); OUT = os.environ.get('AUDIO_OUT')
if not SRC or not OUT: sys.exit('set AUDIO_SRC (folder made by fetch.py) and AUDIO_OUT (empty work folder)')
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '../../..')); PUBLIC = os.environ.get('AUDIO_PUBLIC') or os.path.join(ROOT, 'public/assets/audio')


def src(key, part=''):
    """one original: src('music/sb_fate'), src('sfx/bt_winch', 'Marker #8'), src('fs/370203')"""
    p = _find(key, part); w = (p[len(SRC):].lstrip('/'), using[0])
    if w not in _noted: _noted.add(w); open(f'{OUT}/used.txt', 'a').write('\t'.join(w) + '\n')      # what really went into what, for sources.json and the credits
    return p
using = ['']; _noted = set()                                                                       # name of the sound that is being made
@functools.lru_cache(None)
def _find(key, part):
    hits = sorted(p for p in glob.glob(os.path.join(SRC, key, '**', '*'), recursive=True) if p.lower().endswith(('.wav', '.ogg', '.mp3', '.flac', '.aif', '.aiff', '.m4a')) and part.lower() in p[len(SRC):].lower())
    if not hits: raise FileNotFoundError(f'{key} {part}')
    return sorted(hits, key=len)[0]
