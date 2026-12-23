"""The light sequence: one-handed blow from beside the helm, the head of the mace is torn round over the floor in one long step, rises through the front and carries him round in a full circle."""
from motion import *
from _moves import orbit, against, clock
from _stance import STANCE

T = 1.30                                                                                    # he ends this far in front of where he began
def clip(c):
    c.frames(286); c.start(); c.weapon.sink = lambda q: np.where((q > 66) & (q < 96), .05, 0.)
    # the root lies still while the mace lies in the floor (the game shortens and stretches the way of the root, that would pull the head through the stone), then it stays right under the hips: .8 m until the second blow
    t = clock(c, (0, 0), (90, 90), (120.5, 113.5), (124.28, 120.5), (127.5, 127.5), (136, 136.5), (146, 146), (163, 164), (169.5, 169.5), (178, 178), (286, 286))
    c.root.key(0, f=0).key(50, f=0).key(60, f=.11).key(68, f=.345).key(75, f=.55, ease=(None, 0)).key(90, f=.55).key(97, f=.64).key(106, f=.90).key(115, f=1.13).key(123, f=1.24).key(134, f=T)
    L = (-.22, T + .15)                                                                     # here the left foot stands from the long step to the end: the whole circle turns on it
    # 0-44 he goes down to the mace, drags its head out to the right, heaves with the hips and gets under it: high beside the helm, the weight on the back foot, the helm on the player
    c.pelvis.key(15, r=-.08, f=-.05, u=-.17, turn=25, bend=12, lean=4, ease='io').key(28, r=-.06, f=-.10, u=-.10, turn=35, bend=1, lean=-3).key(43, r=.05, f=-.16, u=-.035, turn=40, bend=-11, lean=3, ease='stop')
    c.chest.key(16, turn=34, bend=33, lean=9, ease='io').key(29, turn=50, bend=8, lean=-11).key(45, turn=52, bend=-17, lean=-7, ease='stop')
    c.head.key(12, turn=5, bend=14).key(30, turn=0, bend=2).key(47, turn=-3, bend=5, lean=-4)
    c.weapon.key(17, arm=(98, -66, .98), blade=(48, -19), ease='io').key(24, arm=(134, -44, .98), blade=(76, -15)).key(30, arm=(138, -12, .97), blade=(98, 14)).key(36, arm=(116, 6, .95), blade=(119, 44)).key(44, arm=(62, 36, .88), blade=(146, 61), ease='stop')
    # 44-57 there it hangs. The hips already creep forward, the chest stays back, the mace sinks behind him
    c.weapon.key(57, arm=(56, 42, .85), blade=(163, 31), ease='io')
    c.pelvis.key(47, f=-.13).key(55, r=-.02, f=-.01, u=-.075, turn=40, bend=-8, lean=2)
    c.chest.key(56, turn=57, bend=-23, lean=-8, ease='io')
    c.left.key(30, arm=(-20, -36, .8)).key(46, arm=(-12, -8, .84)).key(58, arm=(-10, -6, .88)); c.hand_l.key(40, 'splay', 14)
    # 53-75 the right leg passes, the hips fall, the mace comes over slowly at first and gathers speed until it strikes the stone
    c.step('r', 54, 69, to=(.25, .82), turn=8, lift=.15, land='flat', roll=2); c.pivot('l', 54, 74, turn=-34, heel=16)
    c.pelvis.key(75, f=.55, ease=(.6, 1.4)).key(73, turn=-14, bend=16, ease=(0, 1.2)).key(75, r=.04, u=-.29, lean=0, ease=(0, 1.5)).key(82, f=.60, u=-.32, turn=-20, bend=24, ease='stop')
    c.chest.key(75, turn=-26, bend=46, lean=-3, ease=(.3, 1.0)).key(82, turn=-33, bend=55, ease='stop')
    c.head.key(66, bend=8, lean=0).key(77, turn=0, bend=26).key(84, bend=20)
    c.weapon.key(62.3, arm=(52, 50, .85), blade=(170, 15)).key(66.6, arm=(28, 50, .92), blade=(174, 56)).key(69.7, arm=(6, 27, .98), blade=(0, 80)).key(72.6, arm=(-2, -14, .98), blade=(-2, 33)).key(75, arm=(-8, -62, .96), blade=(-2, -20), ease=(None, 1.3), hit=True)
    c.left.key(70, arm=(-40, -20, .8)).key(77, arm=(-112, -38, .9)).key(86, arm=(-118, -46, .9)); c.hand_l.key(66, 'relaxed', 8)
    c.strike(57, 69, 77, 'mace_down', trail=(63, 78), whoosh=63).event(75, 'impact', k='mace_down')
    c.pelvis.add(u=jolt(75, -.03, 5.5, .35)); c.chest.add(bend=jolt(75, 7, 6.5, .3)); c.head.add(bend=jolt(76, 11, 7, .28))
    c.knee_r.key(58, 0).key(72, -20).key(90, -20).key(102, 0)                                  # the thigh makes room for the arm
    # 75-90 a quarter of a second it lies there. 84: hips and chest begin to pull
    c.weapon.pin(75, 89, blend=4, tip=False).key(84, arm=(-6, -56, .93), blade=(-2, -19)).key(90, arm=(0, -56, .94), blade=(0, -19))
    c.pelvis.key(90, f=.62, r=.05, u=-.27, turn=-10, bend=20)
    c.chest.key(90, turn=-20, bend=50)
    # 90-121 the long step: the head of the mace scrapes round his right side while the left leg passes, he coils and goes down again
    c.event(90, 'track_on').event(90, 'drag_on').event(t(125), 'drag_off')
    c.pelvis.key(99, f=.745, r=.07, u=-.17, turn=14, bend=12).key(109, f=1.00, r=.05, u=-.12, turn=32, bend=7).key(119, f=1.22, r=.01, u=-.235, turn=38, bend=12)
    c.chest.key(99, turn=14, bend=35, lean=6).key(109, turn=48, bend=27, lean=9).key(120, turn=65, bend=30, lean=10)
    c.head.key(100, turn=2, bend=14).key(118, turn=0, bend=12)
    c.step('l', 94, 116, to=L, turn=-8, lift=.13, land='heel', toe=10); c.pivot('r', 100, 116, turn=26, heel=16)
    c.weapon.key(97, arm=(20, -64, .98), blade=(14, -26)).key(104, arm=(50, -58, .98), blade=(56, -30)).key(111, arm=(92, -56, .98), blade=(98, -34)).key(120, arm=(136, -52, .98), blade=(142, -36))
    c.left.key(100, arm=(-70, -40, .86)).key(117, arm=(-22, -34, .86))
    # 117-134 up through the front, out of legs and hips
    c.pelvis.key(125.5, turn=18, f=1.27, r=-.05, u=-.21).key(130.5, turn=-16, bend=5).key(136, turn=-66, f=1.37, r=-.17, u=-.015, bend=-5)
    c.chest.key(127, turn=36, bend=24, lean=8).key(131.5, turn=-14, bend=8, lean=0).key(137, turn=-74, bend=-13, lean=-7)
    c.weapon.key(124, arm=(114, -55, .98), blade=(120, -34)).key(126.2, arm=(62, -58, .98), blade=(68, -26)).key(127.9, arm=(10, -51, .92), blade=(10, -16)).key(129.6, arm=(-30, -26, .90), blade=(-22, 12)).key(131.6, arm=(-60, 4, .96), blade=(-52, 42)).key(136, arm=(-86, 20, .95), blade=(-80, 57))
    c.strike(t(121), t(125), t(132), 'mace_up', trail=(t(121), t(133)), whoosh=t(121))
    # 134-180 it does not let go of him: once round. The body runs ahead, the mace hangs at his left, falls and is torn after him
    tu = lambda *kv: [c.pelvis.key(t, turn=p) and c.chest.key(t + 1, turn=k) for t, p, k in kv]
    tu((140, -116, -112), (146, -184, -174), (152, -244, -234), (158, -290, -284), (164, -324, -325), (171, -346, -350), (175, -358, -374), (180, -380, -410), (187, -393, -424))
    c.pelvis.key(146, f=1.42, r=-.20, u=-.11, bend=4).key(158, f=1.38, r=-.17, u=-.17, bend=7).key(167, f=1.33, r=-.125, u=-.195, bend=9.5).key(176, f=1.28, r=-.045, u=-.225, bend=12.5).key(188, f=1.23, r=.04, u=-.255, bend=16)
    c.chest.key(146, bend=6, lean=0).key(158, bend=16).key(170, bend=22).key(186, bend=38, lean=-6)
    path = [(136, -80), (138, -82), (141, -86), (144, -90), (147, -97), (150, -114), (155, -158), (160, -216), (165, -286), (170, -355), (175, -416), (179, -450), (184, -476)]
    c.weapon.key(138, arm=(-98, 20, .95), blade=(-82, 54)).key(141, arm=(-112, 9, .96), blade=(-86, 37)).key(144, arm=(-124, -8, .97), blade=(-90, 14)).key(147, arm=(-134, -24, .98), blade=(-97, -6)).key(150, arm=(-150, -32, .98), blade=(-114, -14))
    for t, z in path[6:10]: c.weapon.key(t, arm=(z - 36, -36, .98), blade=(z, -16))
    c.weapon.key(174, arm=(-396, -46, .985), blade=(-402, -15)).key(179, arm=(-410, -54, .97), blade=(-448, -17)).key(184, arm=(-420, -54, .92), blade=(-476, -18)).key(190, arm=(-404, -62, .92), blade=(-474, -29)).key(199, arm=(-390, -69, .94), blade=(-460, -27), ease='stop')
    against(c, lambda q: np.interp(q, [t for t, _ in path], [z for _, z in path]), window(141, 176, 9), hips=.06, chest=20)
    c.pivot('l', 123, 176, turn=-8 - 366, heel=14)
    orbit(c, 'r', 125, 146, to=(-.66, L[1] - .05), round=L, turn=-190, tuck=.75, land='flat', roll=3)
    orbit(c, 'r', 151, 165, to=(.40, T - .22), round=L, turn=-318, lift=.12, land='flat'); c.pivot('r', 170, 187, turn=-342, heel=20)
    c.strike(146, 147, 183, 'mace_circle')
    for t in (134, 140, 146, 152, 158, 164, 170): z = c.chest.at(t)['turn']; c.left.key(t, arm=(z - 78, -28, .84))
    c.left.key(180, arm=(-452, -40, .9)).key(192, pos=(-.33, .68, 1.52), fingers=(-30, -40), palm=(0, -80)).key(214, pos=(-.32, .70, 1.51), fingers=(-30, -40), palm=(0, -80))
    c.head.key(127, turn=-4, bend=8).key(134, turn=-40, bend=4).key(141, turn=-110).key(148, turn=-205, bend=8).key(155, turn=-300).key(162, turn=-352, bend=12).key(172, turn=-364).key(186, turn=-364, bend=24).key(202, turn=-370, bend=40, lean=-4).key(218, turn=-364, bend=30, lean=-2)
    # 180-214 both hands catch it, it scrapes to rest at his left. Bent low, open
    fin = {k: dict(v) for k, v in STANCE.items() if k in ('pelvis', 'chest', 'head')}
    for k in fin: fin[k]['turn'] -= 360
    c.event(189, 'drag_on').event(199, 'drag_off')
    c.pelvis.key(201, f=1.23, r=.035, u=-.275, turn=-386, bend=19).key(216, f=1.23, r=.03, u=-.255, turn=-381, bend=17)
    c.chest.key(202, turn=-414, bend=45).key(216, turn=-406, bend=42).add(bend=lambda q: breath(3.4, 36)(q - 190) * window(196, 222, 9)(q))
    # 212-256 he draws it back over the floor, steps, straightens up
    c.event(216, 'drag_on').event(254, 'drag_off')
    c.weapon.key(212, arm=(-388, -70, .94), blade=(-457, -26)).key(226, arm=(-404, -66, .94), blade=(-426, -34)).key(240, arm=(-320, -74, .97), blade=(-376, -32)).key(256, arm=(-276, -77, .98), blade=(-353, -29))
    c.step('r', 226, 243, to=(.24, T - .15), turn=-328, lift=.06, land='flat')
    c.pelvis.key(234, f=1.26, r=-.08, u=-.17, turn=-360, bend=10)
    c.chest.key(236, turn=-364, bend=30, lean=2)
    c.head.key(236, turn=-360, bend=16)
    c.left.key(226, arm=(-420, -50, .86)).key(248, arm=(-400, -66, .92))
    c.finish({**STANCE, **fin}, travel=(0, T), pelvis=14, chest=8)
    c.event(0, 'track_on').event(256, 'cancel')
