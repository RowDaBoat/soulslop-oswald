"""Repaints the 1997 atlas of the armour from the inputs the last bake left behind (seconds instead of a bake).
blender -b --factory-startup --disable-autoexec --python-exit-code 1 -P art/knight/retro_try.py -- [work folder]"""
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import finish; from finish import *
a = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []; d = dict(np.load(os.path.join(a[0] if a else finish.WORK, 'retro_in.npz'))); im = retro_plate(d); os.makedirs(RETRO_OUT, exist_ok=True)
for k in ('knight_plate', 'knight_plate_soft'): png(os.path.join(RETRO_OUT, k + '.png'), im[::-1])
print('retro atlas', im.shape, 'visor breaths', int((np.all(np.abs(im - retro.RAMP['black'][0]) < 1e-4, -1)).sum()), 'black texels')
