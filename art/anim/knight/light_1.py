"""First cut of the combo: from over the right shoulder down to the left hip, one long step forward."""
from motion import *

def clip(c):
    c.frames(62); c.start()
    # wind-up 0-14: weight onto the right foot, hips and chest coil, the blade swings up behind the head
    c.pelvis.key(5, f=-.03, r=.04, ease='io').key(10, turn=44, u=-.10, bend=1, lean=2, ease='io')
    c.chest.key(12, turn=72, bend=0, lean=9, ease='io')
    c.head.key(11, turn=6, bend=2, lean=3)
    c.weapon.key(6, arm=(100, -28, .80), blade=(80, 16)).key(12, arm=(106, 18, .68), blade=(172, 54), ease='stop').key(15, arm=(107, 19, .68), blade=(181, 47))
    c.shield.key(12, arm=(-34, -32), face=(-8, 5), ease='io')
    # strike: the hips drive forward from frame 6 on while the blade still sinks back, then chest, elbow, blade
    c.pelvis.key(19, f=.19, ease=(0, 2)).key(21, turn=2, u=-.14, bend=6, lean=0, r=-.01, ease='go').key(30, turn=-14, u=-.155, r=-.02, bend=9, ease='stop').key(33, f=.42, ease='stop')
    c.chest.key(20.5, turn=0, bend=15, lean=-3, ease=(.5, None)).key(27, turn=-40, bend=25, lean=-7, ease='stop')
    c.head.key(21, turn=-2, bend=8, lean=0).key(30, turn=-6, bend=12)
    c.weapon.key(17, arm=(78, 8, .84), blade=(132, 46)).key(19, arm=(33, -14, .98), blade=(46, 28)).key(21, arm=(-10, -34, .98), blade=(-50, -3)).key(27, arm=(-36, -53, .80), blade=(-114, -26), ease='stop')
    c.shield.key(21, arm=(-70, -44), face=(-40, 14), rel='chest').key(28, arm=(-78, -50), face=(-52, 12), rel='chest', ease='stop')                       # beside the front thigh, never in it
    # feet: the left lands with the blow, the right pushes from the ball, is dragged along by the lunge and drawn up afterwards
    c.step('l', 6, 18, to=(-.15, .69), turn=-6, lift=.06, toe=10, roll=5)
    c.pivot('r', 11, 19, turn=26, heel=26).slide('r', 19, 31, to=(.17, -.04), turn=30, heel=30).step('r', 38, 50, to=(.17, .27), turn=42, lift=.045, land='ball')
    # recovery: slow start, he rises over the front leg, the tip comes up in front of him and sinks back into the guard
    c.pelvis.key(37, turn=-11, f=.435, u=-.15, r=-.03, bend=11).key(48, f=.50, r=-.04)
    c.chest.key(37, turn=-37, bend=23, lean=-6)
    c.weapon.key(36, arm=(-35, -55, .78), blade=(-110, -20)).key(44, arm=(4, -58, .76), blade=(-34, 2)).key(52, arm=(66, -68, .86), blade=(30, -18))
    c.strike(14, 17, 23).event(0, 'track_on').event(35, 'chain_open').event(43, 'cancel')
    c.finish(travel=(0, .48), chest=3)
