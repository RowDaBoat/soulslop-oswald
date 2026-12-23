from motion import *
from _turn import turned, root_yaw

def clip(c):
    """A quarter turn to his left. The helm first, then the shoulders, then three heavy steps, the mace comes round last"""
    c.frames(120); c.start(); T = turned(-1); c.between(end=None)
    c.step('l', 14, 34, to=(-.30, -.03), turn=-70, lift=.09, land='flat').step('r', 43, 65, to=T['feet']['r'][:2], turn=T['feet']['r'][2], lift=.10, land='flat').step('l', 73, 91, to=T['feet']['l'][:2], turn=T['feet']['l'][2], lift=.08, land='flat')
    c.head.key(18, turn=-34, bend=14, lean=2).key(44, turn=-74, bend=14).key(72, turn=-92, bend=13)
    c.chest.key(10, turn=20, bend=13, lean=2).key(36, turn=-26, bend=15, lean=4).key(66, turn=-64, bend=15, lean=-2).key(88, turn=-78, bend=13)
    c.pelvis.key(13, r=.09, u=-.055, f=-.09, turn=12, bend=4, lean=2).key(37, r=-.06, u=-.085, f=-.07, turn=-24, bend=5, lean=0).key(45, r=-.17, u=-.075, f=-.04, turn=-34, bend=4, lean=-2).key(67, r=-.05, u=-.09, f=.05, turn=-62, bend=5).key(75, r=.07, u=-.075, f=.13, turn=-68, bend=4).key(94, r=.05, u=-.075, f=.0, turn=-78, bend=4)
    c.weapon.key(12, arm=(94, -74, .985), blade=(14, -27)).key(38, arm=(66, -68, .975), blade=(2, -26)).key(68, arm=(26, -68, .975), blade=(-44, -26)).key(90, arm=(-4, -72, .98), blade=(-88, -27)).key(104, arm=(-2, -75, .985), blade=(-86, -28))
    c.left.key(16, arm=(-50, -66, .92)).key(40, arm=(-94, -62, .90)).key(70, arm=(-138, -64, .91)).key(96, arm=(-134, -69, .93))
    c.event(104, 'cancel'); root_yaw(c, -1, 10, 98); c.finish(T, pelvis=10, chest=5)
