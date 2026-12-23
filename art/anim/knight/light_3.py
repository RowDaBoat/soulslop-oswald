"""Third blow, the committed one: from the right shoulder the sword goes up over the head, the left foot stamps forward and he drops his whole weight into a straight chop."""
from motion import *

def clip(c):
    c.frames(76); c.start(pose_of('knight', 'light_2', 'chain_open')); c.between(start=None)
    # wind-up 0-21: he stretches, chest open and leaning back, the hand climbs above the right shoulder and the blade tips over behind his back
    c.pelvis.key(13, turn=34, u=-.10, bend=-3, lean=1, r=.02, ease='io')
    c.chest.key(15, turn=40, bend=-13, lean=3, ease='io')
    c.head.key(14, turn=2, bend=2, lean=0)
    c.weapon.key(9, arm=(104, 38, .84), blade=(142, 66), ease=(1.5, None)).key(16, arm=(104, 58, .76), blade=(216, 31), ease='stop').key(21, arm=(98, 62, .78), blade=(204, 19))
    c.shield.key(14, arm=(-18, -22), face=(-8, 12), ease='io')
    # strike: hips fall forward and down onto the left foot, chest and arm follow, the blade comes last
    c.pelvis.key(25, f=.40, ease=(0, 1.5)).key(25, turn=8, bend=15, lean=0, r=-.02, u=-.195, ease='go').key(33, turn=0, bend=19, u=-.235, ease='stop').key(37, f=.54, ease='stop')
    c.chest.key(19, turn=38, bend=-12).key(25, turn=2, bend=23, lean=-2, ease=(None, 1.5)).key(31, turn=-31, bend=34, lean=-8, ease='stop')
    c.head.key(26, turn=0, bend=2).key(33, turn=-2, bend=-4)
    c.weapon.key(23, arm=(77, 58, .87), blade=(160, 32)).key(25, arm=(22, 22, .98), blade=(38, 53)).key(27, arm=(-6, -26, .985), blade=(-22, 4)).key(32, arm=(-36, -53, .82), blade=(-104, -30), ease='stop')
    c.shield.key(26, arm=(-62, -46), face=(-46, 2)).key(33, arm=(-100, -26), face=(-78, 8), ease='stop')
    c.knee_l.key(0, 10).key(13, 11).key(23, 0, 'io'); c.knee_r.key(0, 8).key(13, 9).key(23, 0, 'io')      # as light_2 left them: room for the steel on both thighs
    c.step('l', 7, 23, to=(-.15, .81), turn=-5, lift=.085, toe=6, roll=3)
    c.pivot('r', 12, 26, turn=36, heel=30)
    # recovery: stuck low for a moment, then the back pulls him up and the sword is drawn to his right side
    c.pelvis.key(40, u=-.225, bend=17, f=.55).key(56, u=-.08, bend=4, turn=20, f=.60)
    c.chest.key(40, turn=-27, bend=29, lean=-7)
    c.weapon.key(38, arm=(-36, -54, .80), blade=(-107, -25)).key(47, arm=(3, -58, .77), blade=(-36, 0)).key(57, arm=(76, -70, .88), blade=(40, -21))
    c.step('r', 38, 50, to=(.17, .39), turn=42, lift=.05, land='ball')
    c.strike(21, 24, 30).event(0, 'track_on').event(45, 'chain_open').event(57, 'cancel')
    c.finish(travel=(0, .60), chest=3)
