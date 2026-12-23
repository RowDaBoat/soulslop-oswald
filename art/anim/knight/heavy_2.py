"""Second heavy: from the left knee where the first one ended he drives up through the right foot, the blade rises across him and ends high over the right shoulder."""
from motion import *

def clip(c):
    c.frames(88); c.start(pose_of('knight', 'heavy_1', 'chain_open')); c.between(start=None)
    # wind-up 0-28: he stays down, coils to the left over the front knee, the sword is drawn back past the left hip under the shield
    c.pelvis.key(9, f=.05).key(14, turn=-36, u=-.25, bend=16, lean=-3, r=-.045, ease='io').key(22, turn=-35)
    c.chest.key(16, turn=-66, bend=34, lean=-9, ease='io').key(26, turn=-69, bend=31, lean=-10)
    c.head.key(14, turn=-6, bend=12, lean=-3)
    c.weapon.key(16, arm=(-64, -58, .76), blade=(-128, -14), ease='io').key(28, arm=(-68, -57, .76), blade=(-132, -18))
    c.shield.key(12, arm=(-66, -38), face=(-68, 0), rel='chest', ease='io')
    # strike: up
    c.pelvis.key(33, f=.52, u=-.20, ease=(0, 1.6)).key(30, turn=4, bend=9, lean=0, r=-.01, ease=(.6, 1.8)).key(40, turn=42, bend=-2, u=-.075, r=.02, ease='stop').key(56, f=1.0, ease=(None, 1))
    c.chest.key(33, turn=-4, bend=16, lean=2, ease=(.6, 1.8)).key(41, turn=66, bend=-8, lean=9, ease='stop')
    c.head.key(34, turn=0, bend=6, lean=0).key(44, turn=6, bend=2)
    c.weapon.key(31, arm=(-50, -54, .90), blade=(-128, -28)).key(33, arm=(-16, -38, .96), blade=(-84, -14)).key(35, arm=(34, -8, .985), blade=(-8, 18)).key(37, arm=(68, 24, .985), blade=(62, 62)).key(43, arm=(92, 46, .92), blade=(150, 58), ease='stop')
    c.shield.key(27, arm=(-80, -36), face=(-84, 4), rel='chest').key(34, arm=(-76, -46), face=(-70, 2), rel='chest').key(43, arm=(-52, -48), face=(-50, 2), rel='chest', ease='stop')
    c.step('r', 9, 30, to=(.20, .82), turn=20, lift=.09, toe=8, roll=4)
    c.pivot('l', 22, 32, turn=18, heel=22).slide('l', 32, 42, to=(-.14, .36), turn=26, heel=36)
    # recovery
    c.pelvis.key(48, u=-.07, r=.05).key(57, turn=38, u=-.10, bend=1, r=-.02).key(68, f=1.05, r=-.07, turn=30, ease='stop')
    c.chest.key(54, turn=64, bend=-6, lean=8)
    c.weapon.key(54, arm=(94, 42, .92), blade=(152, 50)).key(66, arm=(98, -22, .84), blade=(96, 32)).key(77, arm=(106, -62, .90), blade=(72, -16))
    c.knee_l.key(24, 0).key(36, 14, 'io').key(47, 16, 'io').key(58, 0, 'io'); c.knee_r.key(24, 0).key(36, 10, 'io').key(47, 10, 'io').key(58, 0, 'io')      # room for the steel on both thighs
    c.step('l', 42, 56, to=(-.15, 1.21), turn=-4, lift=.07, land='flat').step('r', 66, 78, to=(.17, .79), turn=42, lift=.045, land='ball')
    c.strike(29, 33, 40, whoosh=30, trail=(30, 42)).event(0, 'track_on').event(54, 'chain_open').event(70, 'cancel')
    c.finish(travel=(0, 1.0), chest=4)
