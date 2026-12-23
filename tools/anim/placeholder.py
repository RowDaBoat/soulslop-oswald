"""Publishes stand-in characters and clips under the final contract names, straight from the CC0 library.
blender -b --factory-startup -P tools/anim/placeholder.py -- knight|oswald"""
import bpy, sys, os, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from retarget import Retargeter, open_base, export_glb, ROOT, FPS
who = sys.argv[-1]
E = lambda *p: [dict(t=t, n=n, **({'data': d[0]} if d else {})) for t, n, *d in p]
def swing(kind_events=(), a=.34, b=.40, c=.56, o=.66, z=.86): return [(0, 'track_on'), (a, 'track_off'), (a, 'whoosh'), (a, 'trail_on'), (b, 'hit_on'), (c, 'hit_off'), (c, 'trail_off'), (o, 'chain_open'), (z, 'cancel'), *kind_events]
STEPS = [(.02, 'step_r'), (.52, 'step_l')]
MAPS = {
 'knight': {  # name: (library clip, loop, natural speed m/s, events as fractions of the duration)
  'idle': ('idle-shield', 1, 0, []), 'walk_f': ('walk', 1, 1.6, STEPS), 'walk_b': ('walk-backwards', 1, 1.4, STEPS), 'run_f': ('jog', 1, 3.6, STEPS),
  'strafe_l': ('strafe-left', 1, 1.8, STEPS), 'strafe_r': ('strafe-right', 1, 1.8, STEPS),
  'light_1': ('sword-regular-a', 0, 0, swing()), 'light_2': ('sword-regular-b', 0, 0, swing()), 'light_3': ('sword-regular-c', 0, 0, swing()),
  'heavy_1': ('sword-attack', 0, 0, swing()), 'heavy_2': ('one-hand-slash-combo', 0, 0, swing()),
  'block': ('idle-shield', 1, 0, []), 'block_hit': ('hit-chest', 0, 0, [(.6, 'cancel')]), 'guard_break': ('idle-shield-break', 0, 0, [(.85, 'cancel')]),
  'parry': ('shield-oneshot', 0, 0, [(.12, 'parry_on'), (.45, 'parry_off'), (.8, 'cancel')]), 'drink': ('consume', 0, 0, [(.55, 'drink'), (.85, 'cancel')]),
  'hit_light': ('hit-head', 0, 0, [(.7, 'cancel')]), 'hit_heavy': ('hit-knockback', 0, 0, [(.35, 'thud'), (.9, 'cancel')]), 'death': ('death-a', 0, 0, [(.45, 'kneel'), (.75, 'thud')])},
 'oswald': {
  'kneel': ('tired-kneeling', 1, 0, []), 'rise': ('laytoidle', 0, 0, [(.95, 'cancel')]), 'idle': ('idle-subtle', 1, 0, []), 'walk_f': ('walk-large', 1, 1.15, STEPS), 'walk_b': ('walk-backwards', 1, 1.0, STEPS),
  'strafe_l': ('strafe-left', 1, 1.1, STEPS), 'strafe_r': ('strafe-right', 1, 1.1, STEPS), 'turn_l': ('turn-left-90', 0, 0, [(.3, 'step_l'), (.7, 'step_r'), (.9, 'cancel')]), 'turn_r': ('turn-right-90', 0, 0, [(.3, 'step_r'), (.7, 'step_l'), (.9, 'cancel')]),
  'mace_light': ('sword-regular-combo', 0, 0, [(0, 'track_on'), (.16, 'track_off'), (.18, 'whoosh'), (.18, 'trail_on'), (.2, 'hit_on', {'k': 'mace_down'}), (.28, 'hit_off'), (.28, 'impact', {'k': 'mace_down'}), (.29, 'trail_off'), (.34, 'track_on'), (.35, 'drag_on'), (.42, 'track_off'), (.42, 'drag_off'), (.43, 'trail_on'), (.43, 'whoosh'), (.44, 'hit_on', {'k': 'mace_up'}), (.52, 'hit_off'), (.58, 'whoosh'), (.6, 'hit_on', {'k': 'mace_circle'}), (.74, 'hit_off'), (.75, 'trail_off'), (.92, 'cancel')]),
  'mace_heavy': ('two-handed-overhead-slam', 0, 0, [(0, 'track_on'), (.42, 'track_off'), (.44, 'trail_on'), (.44, 'whoosh'), (.46, 'hit_on', {'k': 'mace_slam'}), (.56, 'hit_off'), (.56, 'impact', {'k': 'mace_slam'}), (.56, 'shockwave'), (.6, 'trail_off'), (.92, 'cancel')]),
  'circlet': ('spell-simple-shoot', 0, 0, [(0, 'track_on'), (.1, 'conjure', {'i': 0}), (.25, 'shoot', {'i': 0}), (.35, 'conjure', {'i': 1}), (.5, 'shoot', {'i': 1}), (.6, 'conjure', {'i': 2}), (.75, 'shoot', {'i': 2}), (.92, 'cancel')]),
  'stagger': ('dizzy', 0, 0, [(.2, 'step_l'), (.9, 'cancel')]), 'death': ('death-b', 0, 0, [(.4, 'kneel'), (.75, 'thud')])},
}[who]
# library clips are quick human moves: stretch the boss's so the sequences have roughly their final length
STRETCH = {'mace_light': 3.2, 'mace_heavy': 3.4, 'circlet': 5.5, 'stagger': 1.6, 'rise': 1.4} if who == 'oswald' else {'block_hit': 2.2, 'hit_light': 2.4}
rig = open_base(who); rt = Retargeter(rig); lib = {}
import numpy as np
for name, (src, loop, speed, ev) in MAPS.items():
    mo = rt.load(f'art/anim/library/{src}.glb'); k = STRETCH.get(name, 1)
    if k != 1:
        n = len(mo.t); m = int((n - 1) * k) + 1; idx = np.clip(np.round(np.linspace(0, n - 1, m)).astype(int), 0, n - 1)
        x = np.linspace(0, n - 1, m); i0 = np.floor(x).astype(int); i1 = np.minimum(i0 + 1, n - 1); w = (x - i0)[:, None]
        def lerpR(R):
            A = R[i0] * (1 - w[..., None]) + R[i1] * w[..., None]; u, _, v = np.linalg.svd(A); return u @ v
        mo.rot = {b: lerpR(R) for b, R in mo.rot.items()}; mo.pos = {b: p[i0] * (1 - w) + p[i1] * w for b, p in mo.pos.items()}; mo.t = np.arange(m) / FPS
    rt.bake(mo, name); d = (len(mo.t) - 1) / FPS
    lib[name] = dict(duration=round(d, 4), loop=bool(loop), speed=speed, events=sorted(E(*[(round(e[0] * d, 4), *e[1:]) for e in ev]), key=lambda e: e['t']))
out = os.path.join(ROOT, 'public/assets')
export_glb(rig, f'{out}/anims/{who}.glb'); json.dump(dict(fps=FPS, placeholder=True, clips=lib), open(f'{out}/anims/{who}.json', 'w'), indent=1)
for a in list(bpy.data.actions): bpy.data.actions.remove(a)
export_glb(rig, f'{out}/characters/{who}.glb', with_body=True); print('PLACEHOLDER', who, len(lib))
