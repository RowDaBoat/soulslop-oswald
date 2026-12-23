"""The guard is smashed open: the shield arm is thrown out to the left, he staggers back two steps and hangs there with both arms down, open to everything, until his head comes up and he gets behind his shield again."""
from motion import *

def clip(c):
    c.frames(92); c.start(pose_of('knight', 'block', 0)); c.between(start=None)
    # hit 0-8: the arm goes first, it tears the chest around, the head stays behind
    c.shield.key(6, arm=(-92, 2), face=(-88, 34), tilt=-28, ease='out3').key(20, arm=(-104, -12), face=(-98, 22), tilt=-22)
    c.chest.key(8, turn=-24, bend=-15, lean=-12, ease='out3').key(20, turn=-14, bend=-18, lean=-7)
    c.head.key(9, turn=14, bend=-20, lean=-8, ease='out').key(20, turn=8, bend=-10, lean=-4)
    c.weapon.key(8, arm=(84, -14, .88), blade=(74, 34), ease='out').key(20, arm=(92, -20, .92), blade=(100, 26))
    c.pelvis.key(8, f=-.17, u=-.09, turn=4, bend=-6, lean=-4, r=-.03, ease='out').key(21, f=-.42, u=-.13, turn=12, bend=-2, lean=0, r=.02)
    # he falls backwards after his hips: right foot back, left foot back, right foot catches him
    c.step('r', 3, 13, to=(.22, -.56), turn=50, lift=.06, land='ball', roll=6).step('l', 14, 26, to=(-.15, -.37), turn=-4, lift=.06, land='ball', roll=6).step('r', 28, 38, to=(.17, -.79), turn=42, lift=.05, land='ball', roll=5)
    # 26-66 beaten: the third step throws his back forward over his knees, the arms stay where the blow has left them and only sink, the whole front lies open
    c.pelvis.key(40, f=-.64, u=-.225, turn=16, bend=15, lean=3, r=.02, ease='stop').key(62, f=-.63, u=-.21, turn=19, bend=14, lean=2, r=.015)
    c.chest.key(41, turn=2, bend=29, lean=9, ease='io').key(62, turn=9, bend=33, lean=5)
    c.head.key(39, turn=4, bend=40, lean=7, ease='io').key(57, turn=2, bend=37, lean=4)
    c.shield.key(38, arm=(-103, -20), face=(-100, 10), tilt=-19, ease='io').key(62, arm=(-97, -40), face=(-90, -5), tilt=-12)
    c.weapon.key(38, arm=(96, -30, .93), blade=(106, 0), ease='io').key(62, arm=(100, -47, .94), blade=(94, -18))
    # the head first, then the shield, then the back
    c.head.key(69, turn=0, bend=9, lean=0, ease='io')
    c.shield.key(80, arm=(-36, -48), face=(-20, 4), ease='io')
    c.weapon.loose(5, .5)
    heave = lambda amp, phase: lambda q: breath(amp, 26, phase)(q) * window(36, 74, 8)(q)
    c.chest.add(bend=heave(-4, .1)); c.shield.add(el=heave(2.5, .15)); c.weapon.add(el=heave(2, .15))
    c.event(75, 'cancel').finish(travel=(0, -.58), pelvis=8, chest=5)
