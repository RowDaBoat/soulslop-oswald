from motion import *
from _turn import turned, root_yaw

def clip(c):
    """A quarter turn to his right. The mace swings out first and drags him round"""
    c.frames(120); c.start(); T = turned(1); c.between(end=None)
    c.step('r', 14, 34, to=(.22, -.20), turn=92, lift=.09, land='flat').step('l', 43, 65, to=T['feet']['l'][:2], turn=T['feet']['l'][2], lift=.10, land='flat').step('r', 73, 91, to=T['feet']['r'][:2], turn=T['feet']['r'][2], lift=.08, land='flat')
    c.head.key(18, turn=36, bend=14, lean=-1).key(44, turn=74, bend=14).key(72, turn=92, bend=13)
    c.chest.key(9, turn=14, bend=13, lean=0).key(36, turn=60, bend=15, lean=-2).key(66, turn=98, bend=15, lean=4).key(88, turn=112, bend=13, lean=3)
    c.pelvis.key(13, r=-.11, u=-.055, f=.03, turn=15, bend=4, lean=-2).key(37, r=.04, u=-.085, f=-.08, turn=46, bend=5, lean=0).key(45, r=.12, u=-.075, f=-.12, turn=56, bend=4, lean=2).key(67, r=.10, u=-.09, f=.02, turn=88, bend=5).key(75, r=.09, u=-.075, f=.10, turn=94, bend=4).key(94, r=-.02, u=-.075, f=.03, turn=106, bend=4)
    c.weapon.key(8, arm=(84, -73, .985), blade=(2, -26)).key(34, arm=(134, -62, .97), blade=(72, -24)).key(66, arm=(172, -66, .975), blade=(104, -25)).key(90, arm=(186, -73, .98), blade=(108, -27)).key(104, arm=(182, -75, .985), blade=(100, -28))
    c.left.key(16, arm=(-30, -66, .92)).key(40, arm=(12, -60, .90)).key(70, arm=(44, -64, .91)).key(96, arm=(50, -69, .93))
    c.event(104, 'cancel'); root_yaw(c, 1, 10, 98); c.finish(T, pelvis=10, chest=5)
