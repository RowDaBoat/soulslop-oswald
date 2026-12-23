#!/usr/bin/env python3
"""Builds the whole dungeon: sources -> textures -> geometry -> atlas -> dungeon.glb -> light bakes -> public/assets/env.

    python3 art/dungeon/build.py                      everything, final quality
    python3 art/dungeon/build.py --draft              small lightmaps, few samples (about 10 minutes)
    python3 art/dungeon/build.py --from parts         start later: fetch, textures, parts, assemble, pack, bake
    python3 art/dungeon/build.py --from parts --parts props:altar,ossuary   rebuild only these parts, then the rest

Results are written to cache/out first and moved to public/assets/env together: lightmaps only fit the model they were baked with.
Needs Blender 5.1 (or BLENDER=/path), node and cwebp.
"""
import argparse, os, shutil, subprocess, sys, time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
OUT, ENV = os.path.join(HERE, 'cache/out'), os.path.join(ROOT, 'public/assets/env')
BLENDER = [os.environ.get('BLENDER', '/Applications/Blender.app/Contents/MacOS/Blender'), '-b', '--factory-startup', '--disable-autoexec', '--python-exit-code', '1', '-P']
STEPS = ['fetch', 'textures', 'parts', 'assemble', 'pack', 'bake']
GROUPS = [['vault', 'ends', 'floor'], ['bays', 'piers'], ['props']]      # three processes side by side
FILES = ['arena.json', 'dungeon.glb', 'lm_direct.webp', 'lm_indirect.hdr', 'reflection.hdr']

ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
ap.add_argument('--draft', action='store_true')
ap.add_argument('--from', dest='start', choices=STEPS, default='fetch')
ap.add_argument('--parts', nargs='*', help='geometry parts, for example props:altar bays:door floor')
ap.add_argument('--keep', action='store_true', help='leave the result in cache/out')
arg = ap.parse_args()
SIZE, ISIZE, SPP, ISPP, RSPP = (2048, 1024, 32, 96, 64) if arg.draft else (4096, 2048, 64, 256, 256)
t0 = time.time()


def note(line):
    keep = line.startswith(('PART', 'PACKED', 'ASSEMBLED', '[', '  tris', '  atlas')) or 'rror' in line or 'no spec' in line
    if keep:
        print(f'{time.time() - t0:6.0f}s  {line[:180]}', flush=True)


def run(*commands):
    """all at the same time, stops when one fails"""
    ps = [subprocess.Popen(c, cwd=ROOT, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True) for c in commands]
    tail = []
    for p in ps:
        for line in p.stdout:
            tail = (tail + [line.rstrip()])[-25:]
            note(line.rstrip())
        if p.wait():
            sys.exit('\n'.join(tail) + f'\nfailed: {" ".join(p.args)}')


blender = lambda script, *a: BLENDER + [os.path.join(HERE, script), '--', *map(str, a)]
os.makedirs(OUT, exist_ok=True)
for step in STEPS[STEPS.index(arg.start):]:
    if step == 'fetch':
        run(['node', os.path.join(HERE, 'fetch.mjs')])
    elif step == 'textures':
        run(['node', os.path.join(HERE, 'textures.mjs')])
        wall, made_from = os.path.join(HERE, 'cache/tex/bonewall_orm.webp'), [os.path.join(HERE, f) for f in ('ossuary.py', 'dg/charnel.py')]
        if not os.path.exists(wall) or os.path.getmtime(wall) < max(map(os.path.getmtime, made_from)):
            run(blender('ossuary.py'))      # four minutes, so only when its sources have changed
    elif step == 'parts':
        run(*([blender('gen.py', *arg.parts)] if arg.parts else [blender('gen.py', *g) for g in GROUPS]))
    elif step == 'assemble':
        run(blender('assemble.py', '--size', SIZE))
        shutil.copy(os.path.join(HERE, 'cache/arena.json'), OUT)
    elif step == 'pack':
        run(['node', os.path.join(HERE, 'pack.mjs'), '--out', os.path.join(OUT, 'dungeon.glb')])
    elif step == 'bake':
        run(blender('bake.py', '--size', SIZE, '--isize', ISIZE, '--spp', SPP, '--ispp', ISPP, '--rspp', RSPP, '--out', OUT))
missing = [f for f in FILES if not os.path.exists(os.path.join(OUT, f))]
if missing:
    sys.exit(f'missing {missing}')
if not arg.keep:
    os.makedirs(ENV, exist_ok=True)
    for f in FILES:
        shutil.move(os.path.join(OUT, f), os.path.join(ENV, f))
print(f'{time.time() - t0:6.0f}s  done,', ', '.join(f'{f} {os.path.getsize(os.path.join(OUT if arg.keep else ENV, f)) / 1e6:.1f} MB' for f in FILES))
