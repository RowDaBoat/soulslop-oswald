"""Three golden rings out of the empty hand. The mace hangs low in the right and swings against him. The first ring is hurled overhand with a stamp of the right foot, the second leaves the hand in a wide sweep
to the left with a step of the left foot, the third is pushed away with the open palm, like an order. Each comes a little sooner than the one before."""
from motion import *
from _stance import STANCE

F = .44                                                                                     # he comes this much nearer
A, B, C = (22, 61), (78, 107), (128, 152)                                                   # gold in the hand, gone. One and three: the arm is out two frames before, the ring goes on where the hand stops
def clip(c):
    c.frames(226); c.start(); c.event(0, 'track_on').event(C[1] + 4, 'track_off')
    for i, (a, b) in enumerate((A, B, C)): c.event(a, 'conjure', i=i).event(b, 'shoot', i=i).event(b - 5, 'whoosh')
    # --- one: overhand
    c.pelvis.key(20, r=-.05, u=-.08, f=-.01, turn=9, bend=7).key(42, r=-.10, u=-.05, f=.08, turn=-19, bend=-6, lean=-4, ease='io').key(60, r=.02, u=-.11, f=.25, turn=29, bend=12, lean=1, ease=(None, 1.8)).key(71, r=.05, u=-.13, f=.30, turn=36, bend=14, lean=2)
    c.chest.key(22, turn=20, bend=22, lean=-2).key(46, turn=-52, bend=-21, lean=-12, ease='io').key(62, turn=40, bend=26, lean=7, ease=(None, 1.6)).key(73, turn=48, bend=30, lean=8)
    c.head.key(20, turn=-6, bend=28, lean=-3).key(45, turn=-3, bend=2, lean=-6).key(63, turn=0, bend=18, lean=2).key(75, turn=6, bend=22)
    c.step('r', 41, 57, to=(.25, -.15 + F), turn=30, lift=.12, land='heel')
    c.left.key(0, swivel=0).key(22, pos=(-.08, 1.20, .51), fingers=(40, 12), palm=(100, 68), ease='io', swivel=35).key(30, pos=(-.18, 1.27, .51), fingers=(28, 18), palm=(92, 64), swivel=35).key(37, arm=(-76, 6, .80), fingers=(-46, 42), palm=(62, 22), swivel=35).key(46, arm=(-132, 47, .92), fingers=(-160, 58), palm=(-26, 30), ease='io', swivel=0)
    c.left.key(53, arm=(-104, 54, .86), fingers=(-140, 66), palm=(-6, 14)).key(56.5, arm=(-46, 46, .84), fingers=(-60, 78), palm=(0, -10)).key(60, arm=(-9, 15, .985), fingers=(-4, 40), palm=(2, -46), ease=(None, .75)).key(65, arm=(0, 5, .985), fingers=(2, 16), palm=(4, -70)).key(70, arm=(14, -11, .93), fingers=(16, -14), palm=(120, -72))
    # --- two: the sweep
    c.pelvis.key(90, r=.06, u=-.09, f=.31, turn=42, bend=8, lean=2, ease='io').key(107, r=-.05, u=-.11, f=.43, turn=-7, bend=8, lean=-2, ease=(None, 1.8)).key(117, r=-.07, u=-.12, f=.44, turn=-13, bend=7)
    c.chest.key(92, turn=64, bend=13, lean=5, ease='io').key(109, turn=-34, bend=8, lean=-6, ease=(None, 1.6)).key(119, turn=-45, bend=7, lean=-6)
    c.head.key(90, turn=8, bend=20, lean=2).key(109, turn=-3, bend=12, lean=-2)
    c.step('l', 90, 105, to=(-.24, .15 + F), turn=-16, lift=.10, land='heel', toe=8)
    c.left.key(78, pos=(.24, 1.14, .74), fingers=(60, 14), palm=(148, 62), ease='io').key(85, pos=(.36, 1.24, .77), fingers=(88, 16), palm=(196, 52)).key(93, pos=(.42, 1.32, .60), fingers=(112, 10), palm=(204, 8), ease='io')
    c.left.key(102, arm=(26, 2, .82), fingers=(54, 6), palm=(144, 4)).key(107, arm=(-24, 6, .98), fingers=(-6, 6), palm=(84, 0), ease='go').key(113, arm=(-68, 9, .985), fingers=(-54, 12), palm=(34, 4)).key(123, arm=(-86, 6, .95), fingers=(-70, 10), palm=(20, 10))
    # --- three: the palm
    c.pelvis.key(137, r=-.02, u=-.08, f=.38, turn=-10, bend=-2, lean=0, ease='io').key(150, r=-.11, u=-.15, f=.45, turn=22, bend=14, lean=0, ease=(None, 1.8)).key(172, r=-.11, u=-.14, f=.44, turn=22, bend=10).key(202, r=-.02, u=-.06, f=F - .03, turn=14, bend=4, lean=0)
    c.chest.key(140, turn=-47, bend=-9, lean=-4, ease='io').key(152, turn=38, bend=15, lean=1, ease=(None, 1.6), ring=(3.2, .45, .06)).key(174, turn=37, bend=12, lean=0)
    c.head.key(138, turn=-2, bend=16, lean=0).key(153, turn=0, bend=8).key(176, turn=0, bend=11)
    c.left.key(133, pos=(-.40, 1.14, .60), fingers=(-14, 26), palm=(70, 40)).key(141, arm=(-74, -12, .56), fingers=(-26, 66), palm=(44, -8), ease='io')
    c.left.key(147, arm=(-26, 0, .82), fingers=(-14, 60), palm=(34, -18)).key(150.5, arm=(-6, 5, .97), fingers=(-6, 60), palm=(0, -30), ease=(None, 1.2)).key(157, arm=(-3, 6, .985), fingers=(-6, 61), palm=(0, -29), ease='out').key(174, arm=(-4, 3, .98), fingers=(-6, 57), palm=(0, -33)).key(204, arm=(-36, -58, .9))
    c.hand_l.key(0, 'relaxed').key(20, 'cast', 12).key(54, 'cast').key(62, 'splay', 6).key(78, 'cast', 10).key(103, 'cast').key(110, 'splay', 6).key(125, 'cast', 8).key(143, 'open', 8).key(152, 'splay', 6).key(176, 'splay').key(206, 'relaxed', 20)
    # the mace hangs just over the floor and swings against him
    c.weapon.key(22, arm=(94, -72, .985), blade=(16, -27)).key(45, arm=(86, -60, .97), blade=(0, -25)).key(64, arm=(112, -56, .97), blade=(28, -28)).key(80, arm=(116, -60, .97), blade=(36, -29)).key(93, arm=(118, -58, .97), blade=(40, -28)).key(111, arm=(88, -62, .97), blade=(6, -27))
    c.weapon.key(139, arm=(84, -62, .97), blade=(2, -26)).key(154, arm=(110, -56, .97), blade=(28, -30)).key(174, arm=(106, -62, .98), blade=(26, -26.5)).key(190, arm=(98, -70, .98), blade=(16, -26.5))
    c.event(190, 'cancel'); c.finish(STANCE, travel=(0, F), pelvis=8, chest=4)
