"""Half of his life is gone. He folds over the wound, draws himself up on one long breath, and then it breaks out of him: arms wide, the mace flung out to his side, the whole body shakes with it.
The roar lifts the mace until it stands above him, and he smashes it into the stone at his right. In front of him everything stays free, nothing of this strikes the player."""
from motion import *
from _moves import shrug, at_chest

F = .15                                                                                     # the stamp brings him this much nearer
OUT, HIT = 44, 114                                                                          # it breaks out of him, the mace strikes the floor
def clip(c):
    c.frames(158); c.start(); c.weapon.sink = lambda q: np.where((q > 106) & (q < 126), .05, 0.); c.root.key(0, f=0).key(34, f=0).key(54, f=F, ease='io').key(158, f=F)
    # 0-13 he folds over his breast
    c.pelvis.key(11, r=-.01, u=-.11, f=-.055, turn=17, bend=12, lean=1, ease='io'); c.chest.key(13, turn=24, bend=32, lean=4, ease='io'); c.head.key(13, turn=4, bend=40, lean=3, ease='io')
    # 13-44 the breath: hips, breast, shoulders, helm, one after the other, tall and far back over the right foot. The head of the mace scrapes round to his side
    c.step('r', 11, 27, to=(.34, -.30), turn=44, lift=.08, land='ball', roll=5)
    c.pelvis.key(34, r=.06, u=-.01, f=-.14, turn=26, bend=-9, lean=2, ease='io').key(40, r=.055, u=-.005, f=-.145, turn=26, bend=-10, lean=2)
    c.chest.key(41, turn=22, bend=-26, lean=3, ease='io').key(45, turn=22, bend=-28, lean=3); c.head.key(42, turn=2, bend=-31, lean=2, ease='io').key(46, turn=2, bend=-32, lean=2)
    # 44-88 the roar: the left foot stamps, the breast is thrown at the player, then it rears up under it and the arms go up with it
    c.step('l', 35, 51, to=(-.23, .15 + F), turn=-14, lift=.14, land='flat', roll=2)
    c.pelvis.key(56, r=.02, u=-.17, f=.045, turn=6, bend=8, lean=0, ease='io').key(63, u=-.18, f=.05, bend=6).key(88, r=.03, u=-.09, f=.0, turn=8, bend=-8)
    c.chest.key(54, turn=-2, bend=20, lean=0, ease=(0, .6)).key(62, turn=-3, bend=17).key(87, turn=4, bend=-22, lean=1, ease='io'); c.head.key(54, turn=0, bend=8, lean=0, ease=(0, .5)).key(64, turn=-8, bend=3).key(76, turn=8, bend=-10).key(88, turn=0, bend=-20)
    shake = lambda q: window(OUT + 4, 94, 5)(q) * np.interp(q, [OUT, 58, 94], [.7, 1, .7])
    c.chest.add(bend=noise(2.2, 9, 1, win=shake), turn=noise(2.0, 8, 2, win=shake), lean=noise(1.4, 7, 3, win=shake)); c.head.add(bend=noise(2.8, 9, 4, win=shake), turn=noise(3.0, 8, 5, win=shake)); c.pelvis.add(u=noise(.006, 8, 6, win=shake))
    c.left.add(az=noise(2.2, 9, 7, win=shake), el=noise(2.6, 8, 8, win=shake)); c.weapon.add(el=noise(1.0, 8, 9, win=shake), bel=noise(2.2, 9, 10, win=shake), baz=noise(2.0, 8, 11, win=shake))
    c.weapon.key(11, arm=(94, -72, .985), blade=(18, -31)).key(25, arm=(122, -66, .985), blade=(62, -35)).key(37, arm=(144, -64, .985), blade=(100, -37)).key(43, arm=(148, -63, .985), blade=(105, -37))
    c.weapon.key(54, arm=(100, -25, .985), blade=(94, 8), ease='go').key(62, arm=(103, -22, .985), blade=(97, 12)).key(84, arm=(106, -12, .985), blade=(102, 22))
    # 88-114 it stands above him and comes down on the stone at his right, the right foot stamps with it
    c.step('r', 90, 107, to=(.25, -.15 + F), turn=32, lift=.13, land='flat', roll=2)
    c.pelvis.key(100, r=-.01, u=-.04, f=.02, turn=14, bend=-9, lean=-4).key(HIT, r=.05, u=-.26, f=.10, turn=30, bend=17, lean=4, ease=(0, 1.5)).key(HIT + 7, r=.055, u=-.28, f=.105, turn=31, bend=20, lean=5)
    c.chest.key(101, turn=16, bend=-23, lean=-9).key(HIT, turn=40, bend=37, lean=6, ease=(.3, 1.1)).key(HIT + 7, turn=44, bend=42, lean=6, ease='stop'); c.head.key(100, turn=0, bend=0, lean=-4).key(HIT + 1, turn=0, bend=20, lean=4).key(HIT + 8, turn=0, bend=16)
    c.weapon.key(93, arm=(100, 26, .96), blade=(112, 58)).key(100, arm=(78, 50, .90), blade=(222, 70), ease='io')
    c.weapon.key(105, arm=(71, 46, .91), blade=(238, 74)).key(107, arm=(69, 36, .93), blade=(150, 88)).key(109, arm=(67, 18, .96), blade=(62, 70)).key(111, arm=(65, -8, .98), blade=(60, 41)).key(112.5, arm=(63, -31, .98), blade=(60, 13)).key(HIT, arm=(62, -54, .97), blade=(60, -20), ease=(None, 1.3), hit=True)
    c.weapon.key(HIT + 4, arm=(62, -57, .93), blade=(60, -19)); c.weapon.pin(HIT, HIT + 9, blend=4); c.pelvis.add(u=jolt(HIT, -.03, 5.5, .35)); c.chest.add(bend=jolt(HIT, 7, 6.5, .3)); c.head.add(bend=jolt(HIT + 1, 10, 7, .28))
    # he comes up, the helm first
    c.weapon.key(HIT + 9, arm=(66, -57, .96), blade=(58, -21)).key(136, arm=(80, -70, .98), blade=(28, -28)); c.pelvis.key(128, r=.03, u=-.20, f=.13, turn=26, bend=14, lean=3); c.chest.key(129, turn=34, bend=33, lean=5)
    # the left hand on the wound, flung wide, up, behind him as a counterweight
    c.left.key(0, swivel=0).key(5, pos=at_chest(c, 5, -.20, -.10, .33), fingers=(30, -14), palm=(120, -10), rel='chest')
    for t in (11, 19, 27, 35): c.left.key(t, pos=at_chest(c, t, .0, .05, .325), fingers=(98, 12), palm=(-172, 0), rel='chest', swivel=30)
    c.left.key(43, arm=(-40, -8, .62), fingers=(10, 40), palm=(150, 20), swivel=10).key(53, arm=(-98, 6, .96), fingers=(-92, 20), palm=(-8, 30), ease='go', swivel=0).key(84, arm=(-108, 26, .97), fingers=(-102, 42), palm=(-16, 24))
    c.left.key(101, arm=(-72, 6, .92)).key(HIT + 1, arm=(-112, -30, .93)).key(HIT + 12, arm=(-92, -44, .92))
    c.hand_l.key(0, 'relaxed').key(13, 'relaxed').key(36, 'fist', 12).key(51, 'splay', 6).key(92, 'splay').key(106, 'relaxed', 12)
    up = lambda a, b, d, k: (lambda q: window(a, d, 1)(q) * smoothstep(q, a, b) * (1 - smoothstep(q, d - 8, d)) * k)
    for s in 'lr': shrug(c, s, up=up(13, 39, 53, 15), fwd=up(13, 39, 53, -10), carry=.4)
    c.event(0, 'track_on').event(OUT, 'whoosh').event(8, 'drag_on').event(OUT + 1, 'drag_off').event(102, 'track_off').event(105, 'trail_on').event(HIT + 1, 'trail_off').event(HIT, 'impact', k='mace_down').event(HIT + 10, 'drag_on').event(138, 'drag_off').event(139, 'cancel')
    c.finish(travel=(0, F), pelvis=10, chest=6)
