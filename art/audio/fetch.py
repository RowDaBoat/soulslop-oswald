"""
Gets the original recordings listed in sources.json, checks their fingerprints and unpacks the archives.

    python3 art/audio/fetch.py <folder>          about 60 MB, afterwards AUDIO_SRC=<folder> for art/audio/build

Nothing of this is needed to play or to build the game, only to make the sounds again. Needs `tar` from libarchive (macOS, Windows, most Linux: bsdtar) for .7z files.
"""
import hashlib, json, os, subprocess, sys, time, urllib.request, zipfile

HERE = os.path.dirname(os.path.abspath(__file__)); AGENT = 'Mozilla/5.0 (compatible; asset-fetch)'


def get(url):
    for i in range(5):
        try: return urllib.request.urlopen(urllib.request.Request(url, headers={'User-Agent': AGENT}), timeout=90).read()
        except OSError as e: err = e; time.sleep(3 * (i + 1))
    raise SystemExit(f'{url}: {err}')


def unpack(path, to):
    os.makedirs(to, exist_ok=True)
    if path.endswith('.zip'):
        with zipfile.ZipFile(path) as z:
            for n in z.namelist():
                if os.path.isabs(n) or '..' in n.split('/'): raise SystemExit(f'{path}: suspicious name {n}')
            z.extractall(to)
    else: subprocess.run(['tar', '-xf', path, '-C', to], check=True)


if __name__ == '__main__':
    if len(sys.argv) < 2: raise SystemExit(__doc__)
    root = sys.argv[1]; todo = json.load(open(os.path.join(HERE, 'sources.json'))); new = 0
    for s in todo:
        d = os.path.join(root, s['key']); p = os.path.join(d, s['file']); os.makedirs(d, exist_ok=True)
        if not os.path.exists(p): b = get(s['url']); open(p, 'wb').write(b); new += 1; time.sleep(.4)
        if hashlib.sha256(open(p, 'rb').read()).hexdigest() != s['sha256']: raise SystemExit(f'{p}: not the file this was made from')
        if p.endswith(('.zip', '.7z')) and not os.path.isdir(os.path.join(d, 'x')): unpack(p, os.path.join(d, 'x'))
    print(f'{len(todo)} originals in {root}, {new} downloaded')
