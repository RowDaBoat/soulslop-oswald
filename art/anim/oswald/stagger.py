"""The parry throws the mace out of its path, up and behind him. Chest, head and arms fly back, the hips hardly: he has to stay within the reach of the answer. The mace crashes on the floor at his side,
the right knee gives way where he stands. There he hangs on the haft and gasps, open, breast and helm towards the knight. Then he pulls himself up on it. In front of him everything is free for 2.6 s."""
from motion import *
from _moves import shrug, stand
from _stance import STANCE

F = .08                                                                                     # he gets up over the front foot
def clip(c):
    c.frames(194); c.between(start=None); c.root.key(0, f=0).key(118, f=0).key(150, f=F)
    # thrown back: hips, chest and head one after the other. The hips give way by 0.12 m, no more, the chest arches over them: the first swing of the knight comes after 0.3 s and has to find him
    c.pelvis.key(0, r=.02, u=-.06, f=-.06, turn=22, bend=-9, lean=3).key(10, r=.06, u=-.12, f=-.11, turn=32, bend=-12, lean=6, ease='out').key(20, r=.09, u=-.16, f=-.12, turn=29, bend=-7, lean=5)
    c.chest.key(0, turn=44, bend=-20, lean=8).key(9, turn=58, bend=-38, lean=14, ease='out').key(18, turn=52, bend=-33, lean=14).key(30, turn=34, bend=2, lean=12).key(40, turn=20, bend=24, lean=10)
    c.head.key(0, turn=16, bend=-22, lean=-8).key(7, turn=16, bend=-32, lean=-15, ease='out').key(18, turn=17, bend=-25, lean=-12).key(31, turn=10, bend=2, lean=0).key(41, turn=5, bend=26, lean=0)
    c.feet((-.22, .15, -14), (.24, -.15, 32))
    c.step('r', -8, 11, to=(.29, -.46), turn=40, lift=.12, land='ball', roll=6); c.step('l', 2, 16, to=(-.23, .15 + F), turn=-14, lift=.08, land='flat')
    # down on the knee, and he stays there
    c.slide('r', 33, 47, to=(.23, -.54), turn=12, heel=34); c.heel('r', 28, 0).heel('r', 47, 58).heel('r', 122, 58).heel('r', 134, 20); c.event(46, 'kneel')
    c.pelvis.key(33, r=.09, u=-.20, f=-.11, turn=20, bend=9, lean=2).key(46, r=.06, u=-.42, f=-.08, turn=14, bend=13, lean=4, ease=(None, 1.6)).key(110, r=.055, u=-.42, f=-.085, turn=12, bend=15, lean=3)
    c.chest.key(51, turn=15, bend=38, lean=11, ease='pass').key(64, turn=17, bend=28, lean=11).key(108, turn=14, bend=30, lean=9)
    c.head.key(56, turn=2, bend=56, lean=2, ease='pass').key(70, turn=0, bend=42, lean=1).key(88, turn=-5, bend=38, lean=1).key(99, turn=3, bend=42, lean=0).key(108, turn=0, bend=36, lean=0)
    gasp = window(54, 120, 10); c.chest.add(bend=lambda q: breath(-5.5, 46, .1)(q - 58) * gasp(q)); c.head.add(bend=lambda q: breath(4, 46, .22)(q - 58) * gasp(q)); c.pelvis.add(u=lambda q: breath(.008, 46)(q - 58) * gasp(q))
    for s in 'lr': shrug(c, s, up=lambda q: (4 - breath(4, 46, .05)(q - 58)) * gasp(q), carry=.3 if s == 'l' else 0)
    shrug(c, 'l', up=lambda q: -20 * window(5, 20, 6)(q), fwd=lambda q: 10 * window(5, 20, 6)(q)); shrug(c, 'r', up=lambda q: -15 * window(42, 122, 12)(q), carry=0)      # the shoulders stay down where the helm falls between the collars
    # the helm comes up, he pulls himself up
    c.head.key(124, turn=0, bend=17, lean=0)
    c.pelvis.key(122, r=.045, u=-.41, f=-.04, turn=16, bend=20, lean=0).key(148, r=-.03, u=-.10, f=F - .02, turn=18, bend=14, ease='io')
    c.chest.key(124, turn=20, bend=38, lean=5).key(150, turn=30, bend=18, lean=5, ease='io')
    c.step('r', 126, 146, to=(.24, -.15 + F), turn=32, lift=.09, heel=66, peel=3, land='flat', roll=4)
    # the mace: it stands above his hand, topples over it and falls beside him. It slides until the spike catches, he hangs on it, then sweeps it round to the front
    c.weapon.key(0, arm=(80, 34, .96), blade=(60, 72)).key(9, arm=(104, 30, .98), blade=(66, 50), ease='go').key(17, arm=(110, 10, .98), blade=(72, 8)).key(24, arm=(110, -8, .97), blade=(84, -25)).key(30, arm=(108, -10, .93), blade=(104, -44), ease=(None, 1.3), hit=True)
    c.weapon.key(38, arm=(104, 8, .92), blade=(110, -52)).key(45, pos=(.84, 1.27, -.28), blade=(116, -56), ease='out').key(112, pos=(.84, 1.27, -.27)).key(136, pos=(.86, 1.20, -.12), blade=(128, -48)); stand(c, since=45, lift=134, deep=.035)
    c.weapon.key(152, arm=(88, -16, .985), blade=(80, -49)).key(166, arm=(84, -42, .985), blade=(42, -39)).key(180, arm=(88, -68, .985), blade=(14, -32))
    c.event(30, 'drag_on').event(45, 'drag_off').event(137, 'drag_on').event(188, 'drag_off').event(156, 'cancel')
    c.left.key(0, arm=(-66, 14, .9)).key(10, arm=(-92, 34, .95), ease='out').key(20, arm=(-86, 24, .94)).key(34, arm=(-52, -22, .86)); c.hand_l.key(0, 'splay').key(38, 'splay').key(52, 'relaxed', 10)
    c.left.key(52, pos=(-.21, .64, .33), fingers=(20, -28), palm=(0, -78)).key(118, pos=(-.21, .64, .34), fingers=(20, -28), palm=(0, -78)).key(142, arm=(-34, -58, .88))
    c.finish(STANCE, travel=(0, F), pelvis=14, chest=8)
