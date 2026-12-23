"""Heavy cut: the sword is shouldered and goes on over the head until it hangs down his back, he walks two steps into it and throws hips, back and blade over the top, down to the left knee.
From behind, where the player sees him, the blade across the back is what tells this wind-up from the one of light_1."""
from motion import *

def clip(c):
    c.frames(90); c.start()
    # wind-up 0-33: sword onto the shoulder and over it, the right foot passes with the shoulder turned in, the shield stays between them, the trunk leans back
    c.pelvis.key(7, f=-.03, r=.03, u=-.08, turn=34, ease='io').key(24, turn=60, u=-.145, bend=-2, lean=3, ease='io')
    c.chest.key(12, turn=62, bend=2, lean=8, ease='io').key(28, turn=86, bend=-10, lean=13, ease='io')
    c.head.key(14, turn=6, bend=3, lean=2).key(28, turn=15, bend=1, lean=4)
    c.weapon.key(5, arm=(97, -36, .79), blade=(74, 12)).key(12, arm=(98, 0, .64), blade=(136, 70), ease='stop').key(19, arm=(106, 6, .62), blade=(160, 58), ease='io').key(26, arm=(104, 50, .78), blade=(236, 0), ease='io')
    c.shield.key(14, arm=(-24, -30), face=(-4, 8), ease='io').key(27, arm=(-20, -18), face=(-2, 18), ease='io')
    # strike: the elbow goes first, the blade still hangs at 35 and whips over the top
    c.pelvis.key(18, f=.19).key(36, f=.79, u=-.215, ease=(None, 1.2)).key(39, turn=4, bend=14, lean=-1, r=-.03, ease='go').key(47, u=-.27, ease='stop').key(49, turn=-20, bend=19, ease='stop').key(50, f=1.07, ease='stop')
    c.chest.key(37.5, turn=8, bend=22, lean=-4, ease=(.6, 1.3)).key(46, turn=-46, bend=42, lean=-10, ease='stop')
    c.head.key(39, turn=-2, bend=12, lean=0).key(47, turn=-6, bend=18)
    c.weapon.key(33, arm=(102, 54, .78), blade=(250, -26)).key(35, arm=(94, 54, .84), blade=(238, -22)).key(37, arm=(54, 38, .97), blade=(140, 74)).key(39, arm=(6, -20, .985), blade=(-10, 22)).key(41, arm=(-20, -46, .95), blade=(-62, -14)).key(46, arm=(-34, -62, .82), blade=(-112, -26), ease='stop')
    c.shield.key(34, arm=(-40, -28), face=(-16, 24)).key(39, arm=(-72, -38), face=(-42, 18), rel='chest').key(47, arm=(-82, -42), face=(-54, 22), rel='chest', ease='stop')      # over the rising knee, then beside it
    c.step('r', 7, 20, to=(.20, .40), turn=48, lift=.06, toe=10, roll=4)
    c.step('l', 21, 36, to=(-.16, 1.31), turn=-6, lift=.10, toe=4, roll=3)
    c.pivot('r', 28, 38, turn=30, heel=30).slide('r', 38, 48, to=(.19, .56), turn=32, heel=34)
    # recovery: low and stuck, then up
    c.pelvis.key(59, turn=-17, u=-.262, f=1.085, bend=18).key(74, u=-.09, turn=16, bend=5, f=1.09)
    c.chest.key(57, turn=-42, bend=40, lean=-9)
    c.weapon.key(56, arm=(-33, -64, .80), blade=(-108, -20)).key(66, arm=(8, -62, .76), blade=(-34, 0)).key(76, arm=(68, -68, .87), blade=(32, -18))
    c.step('r', 57, 71, to=(.17, .89), turn=42, lift=.05, land='ball')
    c.strike(33, 37, 44, whoosh=34, trail=(34, 46)).event(0, 'track_on').event(57, 'chain_open').event(72, 'cancel')
    c.finish(travel=(0, 1.10), chest=4)
