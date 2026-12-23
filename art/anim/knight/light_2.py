"""Second cut: out of the first one the blade wheels up over the left shoulder, the right foot passes and the back edge comes across, flat and rising, to the right shoulder."""
from motion import *

def clip(c):
    c.frames(64); c.start(pose_of('knight', 'light_1', 'chain_open')); c.between(start=None)
    # wind-up 0-13: he comes up a little over the front leg and coils to the left, the hand goes to the left shoulder, the blade hangs behind it
    c.pelvis.key(10, turn=-26, u=-.14, bend=5, lean=-2, r=-.045, ease='io')
    c.chest.key(10, turn=-62, bend=9, lean=-7, ease='io')
    c.head.key(9, turn=-4, bend=5, lean=-2)
    c.weapon.key(4, arm=(-66, -32, .72), blade=(-104, 26)).key(10, arm=(-90, 6, .62), blade=(-160, 46), ease='io').key(13, arm=(-91, 7, .62), blade=(-166, 40))
    c.shield.key(7, arm=(-92, -62), face=(-72, -8), rel='chest', ease='io')
    # strike: the hips turn over the left leg while the right one swings through
    c.pelvis.key(18, f=.39, ease=(0, 1.5)).key(19, turn=16, bend=9, u=-.17, lean=0, r=-.02, ease='go').key(28, turn=38, bend=9, u=-.195, lean=2, r=.02, ease='stop').key(33, f=.56, ease='stop')
    c.chest.key(17.5, turn=-2, bend=13, lean=0, ease=(.6, 1.6)).key(26, turn=60, bend=13, lean=9, ease='stop')
    c.head.key(19, turn=0, bend=8, lean=0).key(29, turn=5, bend=6)
    c.weapon.key(15, arm=(-62, 2, .78), blade=(-136, 31)).key(17, arm=(-12, -14, .96), blade=(-76, 10)).key(19, arm=(41, -14, .98), blade=(7, 15)).key(21, arm=(76, -6, .98), blade=(80, 38)).key(26, arm=(88, 2, .92), blade=(108, 46), ease='stop')
    c.shield.key(19, arm=(-66, -58), face=(-56, 0), rel='chest').key(28, arm=(-50, -48), face=(-46, 4), rel='chest', ease='stop')
    c.step('r', 3, 18, to=(.19, .77), turn=18, lift=.07, toe=12, roll=4)
    c.pivot('l', 11, 25, turn=26, heel=40)
    # recovery: he stands for a moment on the right leg, then the left foot goes ahead again and the sword sinks into the guard
    c.pelvis.key(38, turn=37, f=.58, u=-.18, bend=8, lean=1, r=.05).key(50, f=.66, u=-.08, r=-.055, turn=27)
    c.chest.key(38, turn=58, bend=12, lean=7)
    c.weapon.key(37, arm=(89, -2, .91), blade=(112, 40)).key(47, arm=(96, -40, .84), blade=(88, 14)).key(55, arm=(106, -65, .90), blade=(70, -20))
    c.knee_l.key(12, 0).key(25, 10, 'io').key(45, 10, 'io').key(55, 0, 'io'); c.knee_r.key(12, 0).key(25, 8, 'io').key(45, 8, 'io').key(55, 0, 'io')      # room for the steel on both thighs
    c.step('l', 37, 50, to=(-.15, .85), turn=-4, lift=.06, land='flat').step('r', 47, 57, to=(.17, .43), turn=42, lift=.04, land='ball')
    c.strike(13, 16, 22).event(0, 'track_on').event(36, 'chain_open').event(44, 'cancel')
    c.finish(travel=(0, .64), chest=3)
