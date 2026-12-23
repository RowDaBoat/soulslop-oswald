"""Two-handed overhead slam with shockwave. The mace is the main actor: he levers it up, it sinks behind him, and when it lands everything ends in it."""
from motion import *

def clip(c):
    c.frames(236); c.start(); c.weapon.sink = lambda q: np.where(q < 96, 0, .075)              # the blow drives the head 7 cm into the floor
    c.root.key(0, f=0).key(84, f=0).key(91, f=.09).key(97, f=.24).key(102, f=.37, ease=(None, 0)).key(158, f=.37).key(170, f=.42).key(181, f=.52).key(191, f=.55)   # still as long as the mace is stuck: the game stretches the way of the root
    # 0-26 gather: he bends down to the mace, its head touches the floor, the left hand finds the haft
    c.pelvis.key(17, r=.02, f=-.13, u=-.17, turn=26, bend=16, ease='io')
    c.chest.key(19, turn=40, bend=36, lean=6, ease='io')
    c.head.key(17, turn=2, bend=10, lean=2)
    c.weapon.key(16, pos=(.36, .65, .15), blade=(4, -22), ease='io')
    c.haft(26, 112, at=-.17, blend=14, off=10)
    # 26-75 heave: he leans back against the weight with long arms and levers the head up. It hangs there for a moment, he gets under it and pushes it over his head
    c.pelvis.key(27, r=.02, f=-.14, u=-.175, turn=26, bend=17).key(38, f=-.17, u=-.115, turn=24, bend=3).key(45, r=.025, f=-.165, u=-.135, turn=22, bend=-1).key(74, r=.03, f=-.12, u=-.01, turn=14, bend=-9, ease='stop')
    c.chest.key(27, turn=40, bend=37, lean=6).key(39, turn=38, bend=3, lean=6).key(46, turn=36, bend=-2, lean=6).key(74, turn=14, bend=-20, lean=5, ease='stop')
    c.head.key(42, turn=0, bend=7).key(74, turn=0, bend=6)
    c.weapon.key(26, pos=(.35, .63, .20), blade=(4, -21)).key(37, pos=(.31, .82, .17), blade=(5, -1)).key(45, pos=(.31, .87, .18), blade=(7, 8)).key(54, pos=(.27, 1.11, .31), blade=(15, 47)).key(61, pos=(.15, 1.48, .31), blade=(50, 71)).key(68, pos=(.10, 1.83, .14), blade=(140, 62)).key(76, pos=(.10, 1.95, .03), blade=(158, 47), ease='stop')
    # 74-86 he holds it up there, trembling, and lets it sink behind him before he heaves it over
    tremble = window(70, 80, 8)
    c.weapon.key(79, pos=(.10, 1.95, .01), blade=(160, 43)).key(85.5, pos=(.10, 1.90, -.13), blade=(168, 14), ease='io').add(baz=noise(1.5, 5, 1, win=tremble), bel=noise(1.8, 5, 2, win=tremble))
    c.chest.key(79, turn=14, bend=-21, lean=5).key(86, turn=13, bend=-26, lean=3, ease='io').add(bend=noise(.5, 6, 3, win=tremble)); c.pelvis.key(80, u=-.02, turn=13, bend=-10)
    # 80-102 slam: the hips already fall forward while the mace still sinks back. It comes over slowly and gathers speed until it strikes the stone, over the stamping left foot
    c.pelvis.key(102, f=.31, ease=(0, 2)).key(99, turn=0, bend=18, ease=(0, 1.3)).key(102, r=.0, u=-.28, ease=(0, 1.5)).key(111, f=.36, u=-.32, bend=26, turn=-4, ease='stop')
    c.chest.key(102, turn=-4, bend=55, lean=0, ease=(.4, .9)).key(109, turn=-6, bend=62, ease='stop')
    c.head.key(94, bend=6).key(104, bend=26, turn=0).key(112, bend=22)
    c.weapon.key(89.3, pos=(.08, 2.02, .12), blade=(171, 28)).key(94.7, pos=(.05, 1.84, .67), blade=(168, 78)).key(98.7, pos=(.03, 1.22, 1.07), blade=(2, 40)).key(102, pos=(.04, .40, .80), blade=(0, -14), ease=(None, 1.3), hit=True)
    c.step('l', 76, 95, to=(-.24, .70), turn=-10, lift=.17, land='flat', roll=2)
    c.pivot('r', 90, 104, turn=24, heel=30)
    # impact: body and head fall on for three frames after the mace has stopped
    c.strike(84, 97, 102, 'mace_slam', trail=(90, 103), whoosh=90).event(102, 'impact', k='mace_slam').event(102, 'shockwave')
    c.pelvis.add(u=jolt(102, -.035, 5, .35)); c.chest.add(bend=jolt(102, 8, 6, .3)); c.head.add(bend=jolt(103, 13, 6.5, .28))
    # 110-162 stuck: he comes up as far as the arm lets him, the left hand on the knee, breathes hard, tugs once in vain, loads, rips it out
    c.weapon.pin(102, 162, blend=6)
    c.weapon.key(112, pos=(.03, .37, .82), blade=(0, -13)).key(128, pos=(.05, .52, .84), blade=(0, -20), swivel=14).key(136, pos=(.05, .575, .86), blade=(0, -23), swivel=10).key(146, pos=(.05, .52, .84), blade=(0, -20), swivel=14).key(154, pos=(.04, .42, .81), blade=(0, -15)).key(163, pos=(.15, .57, .74), blade=(2, -18))
    c.pelvis.key(128, f=.335, u=-.24, turn=2, bend=18).key(136, f=.305, u=-.23, turn=4, bend=16).key(147, f=.335, u=-.245, turn=2, bend=19).key(155, f=.35, u=-.29, turn=0, bend=24)
    c.chest.key(128, turn=6, bend=43, lean=3).key(136, turn=8, bend=38, lean=5).key(147, turn=6, bend=44, lean=3).key(155, turn=-1, bend=54, lean=1).add(bend=lambda q: breath(2.2, 40)(q - 108) * window(114, 150, 8)(q))
    c.left.key(120, pos=(-.11, .71, .85), fingers=(4, -24), palm=(-20, -66), swivel=26)
    for t, u, f in (130, .69, .72), (137, .70, .675), (147, .69, .72), (156, .68, .75): c.left.key(t, pos=(-.27, u, f), fingers=(14, -34), palm=(0, -76), swivel=20)
    # recover: he straightens up over the front leg, the arm grows long again, the head drags along
    c.event(164, 'drag_on').event(186, 'drag_off')
    c.pelvis.key(169, f=.405, r=-.035, u=-.20, turn=4, bend=16).key(189, f=.54, r=-.075, u=-.10, turn=10, bend=7)
    c.chest.key(170, turn=8, bend=40, lean=1).key(190, turn=18, bend=20, lean=3)
    c.head.key(170, bend=15).key(194, bend=13)
    c.weapon.key(176, arm=(60, -76, .95), blade=(6, -25)).key(196, arm=(84, -77, .985), blade=(8, -29))
    c.left.key(177, arm=(-46, -56, .86)).key(200, arm=(-36, -68, .92))
    c.step('r', 173, 191, to=(.24, .40), turn=32, lift=.06, land='flat')
    c.event(0, 'track_on').event(162, 'track_on').event(204, 'cancel')
    c.finish(travel=(0, .55), pelvis=12, chest=8)
