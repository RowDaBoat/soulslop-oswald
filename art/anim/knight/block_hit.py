"""A mace on the shield: arm and shoulder are driven back into him, the back takes it, the knees give, then he pushes the shield out again."""
from motion import *

def clip(c):
    c.frames(40); c.start(pose_of('knight', 'block', 0)); c.between(start=None, end=None)
    c.shield.key(3, arm=(-71, -37), face=(-25, 30), tilt=-10, ease='out3').key(9, arm=(-69, -33), face=(-21, 25), tilt=-7).key(20, arm=(-64, 2), face=(-13, 5), tilt=8, ease='io')
    c.chest.key(4, turn=18, bend=-4, lean=8, ease='out3').key(10, turn=22, bend=1, lean=6).key(22, turn=46, bend=23, lean=-8, ease='io')
    c.head.key(5, turn=-6, bend=32, lean=7, ease='out').key(12, turn=-3, bend=25, lean=4).key(25, turn=4, bend=7, lean=-4, ease='io')
    c.weapon.key(5, arm=(100, -36, .76), blade=(76, 32), ease='out').key(12, arm=(98, -42, .73), blade=(68, 36)).key(26, arm=(79, -41, .59), blade=(38, 51), ease='io')
    c.pelvis.key(6, f=-.13, u=-.185, bend=2, turn=20, lean=2, ease='out').key(12, f=-.135, u=-.19, bend=5, turn=22).key(26, f=-.01, u=-.10, bend=9, turn=31, ease='io')
    c.chest.add(bend=jolt(1, -3.5, 9, .3)); c.head.add(bend=jolt(3, 4, 8, .3)); c.shield.add(bend=jolt(1, 5, 13, .22), lean=jolt(1, 3, 11, .25))
    c.pivot('r', 0, 14, turn=46, heel=6)
    c.event(22, 'cancel').finish(pose_of('knight', 'block', 0))
