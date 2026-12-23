"""A gulp from the flask: the sword goes away, he breaks eye contact, tips the helmet back and drinks, then wipes the arm down and takes the sword again. Only spine, arms and head are seen over his legs."""
from motion import *

def clip(c):
    c.frames(84); c.start()
    c.hand_r.key(0, 'grip').key(8, 'flask', fade=6).key(70, 'flask').key(78, 'grip', fade=6)
    c.chest.key(12, turn=27, bend=11, ease='io').key(34, turn=15, bend=-4).key(48, turn=13, bend=-9).key(57, turn=14, bend=-9).key(70, turn=26, bend=11, ease='io')
    c.head.key(11, turn=12, bend=16, lean=3, ease='io').key(34, turn=1, bend=-14).key(48, turn=0, bend=-25).key(57, turn=0, bend=-24).key(69, turn=2, bend=8, ease='io')
    c.weapon.key(13, pos=(.30, 1.08, .24), blade=(-20, 66), ease='io').key(26, pos=(.24, 1.40, .37), blade=(-70, 42)).key(37, pos=(.065, 1.69, .305), blade=(-140, -10), ease='out').key(48, pos=(.06, 1.735, .275), blade=(-140, -38)).key(57, pos=(.06, 1.735, .275), blade=(-140, -40)).key(68, pos=(.28, 1.30, .36), blade=(-30, 45))
    c.shield.key(14, arm=(-30, -50), face=(-20, 2)).key(38, arm=(-44, -58), face=(-34, 6)).key(56, arm=(-46, -56), face=(-36, 7))
    c.event(48, 'drink').event(72, 'cancel').finish()
