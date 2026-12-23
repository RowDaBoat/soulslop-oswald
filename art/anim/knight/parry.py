"""Parry: out of the hips the shield is punched into the blow and sweeps it away to the left. For a third of a second it works, then he stands there open."""
from motion import *

def clip(c):
    c.frames(54); c.start()
    c.shield.key(3, arm=(-2, -38), face=(12, 2), tilt=8, ease='out').key(6, arm=(-14, -10), face=(2, 12), tilt=6, ease='in').key(10, arm=(-52, 0), face=(-40, 18), tilt=-10).key(17, arm=(-84, -4), face=(-78, 22), tilt=-20, ease='stop').key(33, arm=(-86, -22), face=(-80, 12), tilt=-14)
    c.chest.key(3, turn=42, bend=10, lean=3, ease='out').key(9, turn=10, bend=14, lean=-4, ease=(.6, 1.2)).key(17, turn=-20, bend=7, lean=-8, ease='stop').key(33, turn=-14, bend=9, lean=-5)
    c.head.key(3, turn=2, bend=6).key(10, turn=-2, bend=8).key(20, turn=-3, bend=5, lean=-2).key(33, turn=0, bend=6)
    c.pelvis.key(3, turn=30, u=-.09, bend=4, f=.0, ease='out').key(9, turn=12, f=.14, u=-.125, bend=7, ease=(None, 1.)).key(16, turn=-2, f=.20, u=-.12, bend=4, r=-.03, ease='stop').key(33, turn=2, f=.19, u=-.11, r=-.02)
    c.weapon.key(5, arm=(102, -62, .87), blade=(62, -12)).key(16, arm=(110, -46, .86), blade=(82, 10), ease='io').key(33, arm=(108, -50, .87), blade=(76, 2))
    c.step('l', 1, 8, to=(-.17, .41), turn=-10, lift=.03, land='flat', heel=8, peel=1)
    c.pivot('r', 4, 16, turn=26, heel=22)
    c.event(5, 'parry_on').event(5, 'whoosh').event(18, 'parry_off').event(36, 'cancel')
    c.step('l', 34, 44, to=(-.15, .21), turn=-4, lift=.035, land='ball', roll=4)
    c.finish(chest=2)
