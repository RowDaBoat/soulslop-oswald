"""Death: the blow empties him. The knees go, he stays up on them for a moment with the sword as a crutch, then he drops forward over it, helmet to the side. The fingers give up and the hilt slips round in them. He stays down."""
from motion import *
from _carry import carry, nudge, path
import rig as R

def on_toes(w, down, up, pitch=66):
    """while he kneels he stands on bent toes, the heels straight above them. In the library they tip over, that would fold a steel shoe by 110 degrees. down, up: (start, end) of getting there and of letting go"""
    c = w.copy(); q = np.arange(w.n, dtype=float); on = smoothstep(q, *down) * (1 - smoothstep(q, *up))
    for s in 'lr':
        m = w.A.leg[s]['B'] - w.A.leg[s]['A']; F = c.a[f'foot_{s}']; ball = c.a[f'ank_{s}'] + R.ap(F, m); tip = np.arctan2(-F[:, 1, 2], F[:, 1, 1]); F = F @ R.rx(-np.maximum(tip - np.radians(pitch), 0) * on)
        flat = R.frame_yx(np.broadcast_to([0, 1., 0], (w.n, 3)), np.cross([0, 1., 0], F[:, :, 1])); c.a[f'toe_{s}'] = R.rot_lerp(c.a[f'toe_{s}'], flat, on); ball[:, 1] += (.02 - ball[:, 1]) * on; c.a[f'foot_{s}'], c.a[f'ank_{s}'] = F, ball - R.ap(F, m)
    return c

def clip(c):
    n = 180; c.frames(n); c.start(); c.between(end=None)
    w = lib('knight', 'death-a').retime((92, 0), (98, 8), (110, 20), (128, 33), (140, 40), (146, 47), (164, 63), (176, 73), (188, 83), (200, 92), (212, 99), (224, 106), (231, 111), (262, 138), (262, n)).lock_feet()
    w = carry(w, l=(path((0, .065), (90, .06), (106, .0, 'io')), path((0, .155), (84, .16), (106, .06, 'io')), -4), r=(path((0, .006), (90, .01), (106, .02, 'io')), path((0, -.212), (58, -.21), (106, .06, 'io')), path((0, 42), (22, 42), (41, 24, 'io'), (106, 8, 'io'))),
              f=path((20, 0), (44, -.14), (66, -.17), (84, -.12), (104, 0)), u=lambda q: jolt(41, -.022, 5, .3)(q) + jolt(106, .022, 5, .35)(q))
    w = on_toes(w, (28, 41), (86, 104))
    w = nudge(w, pelvis=dict(turn=path((0, 24), (40, 16), (84, 12), (106, -4)), lean=path((0, 0), (24, 5), (44, -4), (70, 3), (90, 4), (106, 0))),
        chest=dict(turn=path((0, 32), (14, 12), (40, 26), (66, 14), (106, -12)), bend=path((0, 9), (9, 24, 'out'), (24, 22), (42, 26), (60, 10), (84, 14), (100, 0)), lean=path((0, 0), (12, 7), (30, -4), (48, -7), (72, 8), (92, 9), (106, 0)), roll=path((86, 0), (107, 34, 'io'))),
        head=dict(turn=path((0, 0), (12, 10), (44, 4), (84, 0), (110, 6, 'io')), bend=path((0, 3), (10, -6), (24, 14), (46, 52), (60, 44), (74, 14), (100, -8)), lean=path((0, 0), (40, -8), (70, 10), (100, 0)), roll=path((84, 0), (110, 50, 'io'))))
    c.use(w, parts=['pelvis', 'chest', 'head', 'legs'], w=lambda q: smoothstep(np.asarray(q, float), 0, 9))
    c.weapon.key(12, arm=(74, -48, .94), blade=(34, -6), ease='out').key(41, arm=(52, -62, .93), blade=(20, -34), ease='in').key(66, arm=(50, -60, .90), blade=(26, -36)).key(84, arm=(48, -56, .92), blade=(22, -28)).key(103, arm=(64, -29, .92), blade=(-8, -3), edge=(80, 0), ease='in').key(107, arm=(65, -25, .93), blade=(-14, 4), edge=(75, 0), ease='out').key(112, arm=(66, -29, .93), blade=(-20, -3), edge=(70, 0), ease='in').key(122, arm=(66, -29, .93), blade=(-23, -3), edge=(67, 0), ease='stop')\
        .key(134, arm=(66, -29, .93), blade=(-23, -3), edge=(67, 0)).key(147, arm=(66, -29, .93), blade=(-41, -4), edge=(49, 0), ease=(1.2, .6)).key(151, arm=(66, -29, .93), blade=(-42, -3), edge=(48, 0), ease='stop')         # the fingers give up and the hilt slips round in them
    c.shield.key(12, arm=(-52, -40), face=(-42, 12), ease='out').key(41, arm=(-54, -62), face=(-50, 6)).key(66, arm=(-50, -66), face=(-52, 4)).key(84, arm=(-58, -48), face=(-58, 26), tilt=10).key(105, arm=(-44, -6), face=(-90, 84), tilt=46, ease='in').key(118, arm=(-46, -6), face=(-90, 86), tilt=46)
    c.hand_r.key(0, 'grip').key(250, 'relaxed', fade=150)                          # never quite open: the hilt stays in the loose fingers
    c.event(41, 'kneel').event(106, 'thud')
