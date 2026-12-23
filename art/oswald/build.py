"""Builds Oswald.

blender -b --factory-startup -P art/oswald/build.py -- [--parts helm,torso,shoulders,arms,hands,legs,soft] [--cache DIR] [--dense .002] [--out work.blend]
--cache DIR stores each module as DIR/<module>.pkl; look.py --cache DIR shows whatever is there, so modules can be built separately.
--dense S builds the sculpt with all fine relief at S metres spacing instead of the game mesh.
--finer K builds the game mesh with grids K times as fine as written: round where it is round. finish.py takes away the triangles that nobody would miss (reduce.py) until the budget fits.
"""
import sys, os, time, argparse, importlib
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
from forge import *
import forge
ap = argparse.ArgumentParser(); ap.add_argument('--parts', default='helm,torso,shoulders,arms,hands,legs,soft'); ap.add_argument('--out', default=''); ap.add_argument('--cache', default=''); ap.add_argument('--dense', type=float, default=0); ap.add_argument('--finer', type=float, default=1.0, help='game mesh with finer grids, for reduce.py')
a = ap.parse_args(sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else [])
t0 = time.time(); B = Body('oswald'); forge.dense(a.dense); forge.finer(a.finer)
for m in a.parts.split(','):
    if os.path.exists(os.path.join(HERE, m + '.py')):
        t1 = time.time(); n0 = len(PARTS); importlib.import_module(m).build(B); print(f'  {m} {time.time() - t1:.1f}s cpu {time.process_time():.1f}')
        if a.cache: import pickle; os.makedirs(a.cache, exist_ok=True); D = [pack(p) for p in PARTS[n0:]]; f = os.path.join(a.cache, m + '.pkl'); pickle.dump(D, open(f + '.tmp', 'wb')); os.replace(f + '.tmp', f)
report()
if a.out:
    for p in PARTS: to_object(p)
    bpy.ops.wm.save_as_mainfile(filepath=os.path.abspath(a.out)); print(f'SAVED {a.out} {time.time() - t0:.1f}s')
