"""blender -b --factory-startup --disable-autoexec -P art/dungeon/gen.py -- part [part...]     builds geometry parts into cache/parts/*.npz
   parts: piers vault floor bays ends props. Sub-parts keep the other files untouched: bays:collapse,door   props:candles"""
import sys, os, time, importlib
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE); sys.dont_write_bytecode = True
OUT = os.path.join(HERE, 'cache', 'parts'); os.makedirs(OUT, exist_ok=True)
for a in sys.argv[sys.argv.index('--') + 1:]:
    a, _, sub = a.partition(':'); m = importlib.import_module('dg.' + a)
    for name, build in (m.parts(sub.split(',') if sub else None) if hasattr(m, 'parts') else [(a, m.build)]):
        t = time.time(); mb = build(); mb.save(os.path.join(OUT, name + '.npz')); print(f'PART {name} {time.time() - t:.1f}s tris={mb.tris()}', flush=True)
