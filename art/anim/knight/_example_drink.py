"""Example, not published: flask to the visor. The hand pose `flask` puts the sword away. Start for your own:  cp art/anim/knight/_example_drink.py art/anim/knight/drink.py"""
from motion import *

def clip(c):
    c.frames(84); c.start()
    c.hand_r.key(0, 'grip').key(8, 'flask', fade=6).key(70, 'flask').key(78, 'grip', fade=6)
    c.chest.key(14, turn=24, bend=4, ease='io').key(34, turn=16, bend=-3).key(54, turn=15, bend=-5)
    c.head.key(14, turn=6, bend=6, ease='io').key(36, turn=2, bend=-14).key(54, turn=2, bend=-18)
    c.weapon.key(14, pos=(.34, 1.16, .24), blade=(-20, 62), ease='io').key(27, pos=(.24, 1.44, .36), blade=(-70, 40)).key(38, pos=(.065, 1.69, .305), blade=(-140, -14), ease='out').key(56, pos=(.06, 1.725, .30), blade=(-140, -30)).key(68, pos=(.30, 1.30, .34), blade=(-30, 45))
    c.shield.key(38, arm=(-40, -58), face=(-30, 4)).key(56, arm=(-41, -57), face=(-31, 4))
    c.event(48, 'drink').event(72, 'cancel').finish()
