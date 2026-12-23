"""He wakes: the helm comes up first, then he pushes himself up along the mace, far too tall, rolls the shoulders, takes a new grip, tears the mace out of the floor and lets it hang."""
from motion import *
from _moves import stand, shrug
from _stance import STANCE
from kneel import TIP, LOW

F = .19                                                                                     # the left foot stays where it knelt, so he ends this much further forward
def clip(c):
    c.frames(240); c.start(pose_of('oswald', 'kneel', 0)); c.between(start=None); c.heel('r', 0, 58).heel('r', 62, 58).heel('r', 80, 0)
    # the helm first, slowly. Then a breath
    c.head.key(6, turn=6, bend=42, lean=6).key(40, turn=4, bend=7, lean=-4, ease='io')
    c.head.key(60, bend=4).key(84, turn=2, bend=5, lean=-4).key(112, turn=0, bend=10)
    c.chest.key(22, turn=20, bend=24, lean=3).key(50, turn=15, bend=17, lean=0, ease='io')
    # leans on the mace, pushes himself up
    c.pelvis.key(40, r=.0, u=-.40, f=-.06, turn=8, bend=6).key(64, r=-.02, u=-.40, f=.0, turn=8, bend=16, lean=0, ease='io')
    c.chest.key(68, turn=18, bend=34, lean=0, ease='io')
    c.pelvis.key(90, r=-.05, u=-.20, f=.13, turn=8, bend=22).key(120, r=-.01, u=-.025, f=.13, turn=6, bend=2, ease='io')
    c.chest.key(92, turn=20, bend=33, lean=-2).key(124, turn=2, bend=0, lean=0, ease='io')
    c.step('r', 80, 106, to=(.24, -.15 + F), turn=32, lift=.10, heel=66, peel=4, land='flat', roll=4)
    c.weapon.key(0, pos=(.32, 1.46, .34)).key(44, pos=(.32, 1.46, .34)).key(88, pos=(.32, 1.5, .80), ease='io').key(128, pos=(.35, 1.5, .73), ease='io').key(162, pos=(.36, 1.5, .70))
    c.haft(0, 97, at=.33, off=14); c.left.key(122, arm=(-44, -48, .84)).key(140, arm=(-52, -58, .86)).key(166, arm=(-44, -66, .92))
    # rolls the shoulders, one after the other, and the neck. The left hand closes
    c.pelvis.key(137, r=.035, u=-.012, f=.12, turn=5, bend=-2, lean=-2).key(154, r=-.03, u=-.018, f=.13, turn=11, bend=-1, lean=2).key(168, r=-.01, u=-.02, f=.135, turn=8, bend=1, lean=0)
    c.chest.key(136, turn=-11, bend=-10, lean=8).key(152, turn=12, bend=-8, lean=-8).key(166, turn=6, bend=2, lean=0)
    c.head.key(134, turn=7, bend=5, lean=-19).key(150, turn=-7, bend=10, lean=18).key(166, turn=0, bend=17, lean=0)
    hump = lambda a, b, k=1: (lambda q: np.sin(np.pi * np.clip((q - a) / (b - a), 0, 1)) ** 2 * k); ring = lambda a, b, k: (lambda q: np.sin(2 * np.pi * np.clip((q - a) / (b - a), 0, 1)) * window(a, b, 6)(q) * k)
    low = lambda *w: (lambda q: -LOW * sum(window(a, b, 14)(q) for a, b in w)); shrug(c, 'r', up=low((-20, 104), (168, 190)), carry=0); shrug(c, 'l', up=lambda q: 1.7 * low((26, 104))(q) + low((-20, 12))(q), carry=0); c.left.sw.key(0, 25).key(97, 25).key(122, 0)
    shrug(c, 'r', up=hump(118, 146, 23), fwd=ring(118, 150, 18), carry=0); shrug(c, 'l', up=hump(132, 160, 25), fwd=ring(132, 164, 19), carry=.9)
    c.hand_l.key(0, 'relaxed').key(130, 'relaxed').key(146, 'fist', 10).key(176, 'fist')
    # new grip, out with it
    stand(c, TIP, staff=True, turn=(158, 176), lift=189)
    c.pelvis.key(184, r=.01, u=-.065, f=.17, turn=16, bend=9, lean=0).key(198, r=-.04, u=-.0, f=.09, turn=20, bend=-6, lean=-2, ease='snap').key(212, r=-.05, u=-.03, f=.11, turn=22, bend=2, lean=-2)
    c.chest.key(185, turn=16, bend=17, lean=3).key(200, turn=30, bend=-9, lean=-6, ease='snap').key(214, turn=32, bend=4, lean=-6)
    c.head.key(186, turn=2, bend=20).key(204, turn=0, bend=8).key(218, bend=13)
    c.left.key(186, arm=(-34, -58, .88)).key(202, arm=(-66, -52, .9)).key(218, arm=(-52, -60, .92)); c.hand_l.key(212, 'relaxed', 14)
    c.weapon.key(184, pos=(.36, 1.5, .70)).key(189, pos=(.36, 1.5, .70), blade=(0, -85), ease='io')
    c.weapon.key(195, pos=(.42, 1.60, .58), blade=(2, -80), ease='in').key(207, arm=(74, -6, .86), blade=(10, -26)).key(218, arm=(86, -40, .92), blade=(16, -10)).key(231, arm=(90, -74, .985), blade=(10, -33), ease='in')
    c.event(188, 'drag_on').event(196, 'drag_off').event(228, 'cancel')
    c.finish(STANCE, travel=(0, F), pelvis=4, chest=2, weapon=0)
