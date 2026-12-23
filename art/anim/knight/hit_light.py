"""A blow gets through: it jerks chest and helmet round to the right, the right foot has to catch him, then he pulls the shield back in front of himself."""
from motion import *

def clip(c):
    c.frames(44); c.start()
    c.chest.key(4, turn=58, bend=-18, lean=13, ease='out3').key(9, turn=60, bend=-12, lean=13).key(19, turn=42, bend=29, lean=5, ease='io').key(27, turn=36, bend=21, lean=2)
    c.head.key(5, turn=38, bend=-20, lean=16, ease='out3').key(10, turn=30, bend=6, lean=10).key(20, turn=8, bend=22, lean=2, ease='io').key(29, turn=2, bend=9)
    c.pelvis.key(6, f=-.15, u=-.10, r=.05, turn=38, bend=-9, lean=6, ease='out').key(15, f=-.28, u=-.19, r=.04, turn=34, bend=7, lean=3).key(24, f=-.26, u=-.17, bend=10, r=.02, ease='stop')
    c.shield.key(5, arm=(-72, -24), face=(-64, 26), tilt=-20, ease='out3').key(12, arm=(-74, -46), face=(-60, 8), tilt=-10).key(24, arm=(-24, -46), face=(-12, 4), ease='io')
    c.weapon.key(2, arm=(108, -64, .92), blade=(66, -20)).key(8, arm=(104, -26, .93), blade=(82, 24), ease='io').key(16, arm=(102, -54, .92), blade=(74, -12)).key(26, arm=(110, -75, .92), blade=(62, -35), ease='io')
    c.step('r', 2, 11, to=(.17, -.45), turn=44, lift=.05, land='ball', roll=5).step('l', 14, 24, to=(-.15, -.03), turn=-4, lift=.04, land='ball', roll=5)
    c.event(27, 'cancel').finish(travel=(0, -.24), chest=3)
