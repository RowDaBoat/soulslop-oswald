"""The last blow drives him back, three heavy steps, the mace scrapes along. He puts it in front of him like a crutch, but the knees give way, one, then the other. He hangs on the haft with both hands,
lifts the helm once more to the one who did this. Then the spike slips, the mace slides away and he goes down with it, on his face. Nothing moves any more."""
from motion import *
from motion import orient
import rig as R
from _moves import stand, at_chest, shrug

S = -1.02                                                                                   # that far back his knees give way
UPRIGHT = 78                                                                                # the pitch of his feet while he kneels, degrees
def body(n, r, l, fall):
    """from the library: the legs, down on the knees and later flat on the floor. r, l: when the right and the left knee hit the floor, fall: (start, end). And the helm lying on its side"""
    w = lib('oswald', 'death-a').lock_feet(); q = np.arange(n, dtype=float); o = w.copy()
    for s, hit, to, yaw in (('l', l, (-.27, S + .07), -14), ('r', r, (.25, S - .01), 14)):
        f = np.interp(q, [hit - 26, hit - 13, hit, hit + 12, fall[0], fall[1], fall[1] + 1], [100, 118, 137, 152, 170, 230, 230]); t = w.copy()._map(f); k = w.A.leg[s]; m = k['B'] - k['A']; O = R.ry(-np.full(n, np.radians(yaw))); F = t.a[f'foot_{s}']
        ball = t.a[f'ank_{s}'] + R.ap(F, m); ball = R.ap(O, ball - ball[0] * [1, 0, 1]) + [-to[0], 0, to[1]]; toe = t.a[f'toe_{s}']
        # on his knees he stands on bent toes. In a steel shoe the heel stays straight above them, tipped over as in the library it folds them by 110 degrees.
        # When he goes down the left shin swings up and drops back on the instep, a moment after he himself. The right foot falls to its side
        up = smoothstep(q, hit - 14, hit - 1); left = s == 'l'; go = fall[0] + 9; off = smoothstep(q, go, go + (10 if left else 22)); tip = np.arctan2(-F[:, 1, 2], F[:, 1, 1]); F = F @ R.rx(-np.maximum(tip - np.radians(UPRIGHT), 0) * up * (1 - off * left))
        on = up * (1 - off); toe = R.rot_lerp(toe, R.frame_yx(np.broadcast_to([0, 1., 0], (n, 3)), np.cross([0, 1., 0], F[:, :, 1])), on); ball[:, 1] += (.02 - ball[:, 1]) * on
        if left: ball[:, 1] += .22 * smoothstep(q, go - 1, go + 11) * (1 - np.clip((q - go - 12) / 13, 0, 1) ** 2) + jolt(go + 25, .012, 5, .25)(q)
        o.a[f'foot_{s}'], o.a[f'toe_{s}'], o.a[f'pole_{s}'], o.a[f'air_{s}'], o.a[f'ank_{s}'] = O @ F, O @ toe, R.ap(O, t.a[f'pole_{s}']), t.a[f'air_{s}'], ball - R.ap(O @ F, m)
    o.a = {k: v if len(v) == n else np.repeat(v[:1], n, 0) for k, v in o.a.items()}; o.a['head'] = np.repeat((orient(8, 86, 0) @ R.ry(np.radians(-62)))[None], n, 0); o.n = n; return o

def clip(c):
    c.frames(276); c.start(); c.between(start=None, end=None); KR, KL = 94, 103; FALL = (186, 212)
    lb = body(c.N + 1, KR, KL, FALL); c.use(lb, parts=['legs'], w=lambda q: smoothstep(q, KR - 26, KR - 20)).use(lb, parts=['head'], w=lambda q: smoothstep(q, 200, 226))
    # the blow bends him back and drives him over the floor
    c.step('r', 1, 17, to=(.30, -.67), turn=32, lift=.11, land='ball', roll=6); c.step('l', 21, 38, to=(-.31, -.62), turn=-20, lift=.10, land='ball', roll=6); c.step('r', 41, 55, to=(.25, S - .01), turn=14, lift=.06, land='ball', roll=5); c.step('l', 55, 68, to=(-.27, S + .07), turn=-14, lift=.05, land='flat')
    c.pelvis.key(0, r=-.02, u=-.045, f=-.03, turn=8, bend=-8, lean=0).key(20, r=.06, u=-.10, f=-.41, turn=17, bend=-6, lean=4).key(34, r=.05, u=-.14, f=-.68, turn=17, bend=11, lean=0).key(48, r=-.05, u=-.10, f=-.82, turn=6, bend=8, lean=-3).key(66, r=-.01, u=-.09, f=S + .06, turn=4, bend=4, lean=0)
    c.chest.key(0, turn=3, bend=-13, lean=-5).key(10, turn=-9, bend=-27, lean=-11, ease='out').key(31, turn=25, bend=28, lean=7).key(49, turn=12, bend=32, lean=-7).key(66, turn=16, bend=10, lean=0)
    c.head.key(0, turn=-8, bend=-20, lean=-7).key(9, turn=-15, bend=-44, lean=-13, ease='out').key(29, turn=9, bend=36, lean=7).key(49, turn=2, bend=46, lean=-8).key(65, turn=0, bend=14, lean=0)
    # the knees
    c.pelvis.key(80, r=.01, u=-.20, f=S + .14, turn=6, bend=6).key(KR, r=.03, u=-.355, f=S + .23, turn=8, bend=8, lean=4, ease=(None, 1.5)).key(KL, r=.0, u=-.40, f=S + .30, turn=4, bend=10, lean=0, ease=(None, 1.4)).key(150, r=.0, u=-.40, f=S + .32, turn=4, bend=12)
    c.chest.key(KR - 6, turn=16, bend=14).key(KL + 5, turn=14, bend=43, lean=2, ease='pass').key(KL + 22, turn=13, bend=33, lean=1)
    c.head.key(KR - 4, turn=3, bend=12, lean=2).key(KL + 9, turn=9, bend=54, lean=4, ease='pass').key(KL + 24, turn=8, bend=46, lean=4)
    c.event(KR, 'kneel').event(KL, 'kneel')
    # looks up once more. The arm gives way, he catches himself, then it leaves him
    c.head.key(131, turn=8, bend=46, lean=4).key(151, turn=0, bend=8, lean=0, ease='io').key(159, bend=9).key(166, turn=5, bend=28, lean=0, ease='in').key(175, turn=2, bend=14, lean=0).key(187, turn=8, bend=44, lean=4, ease='in')
    c.chest.key(129, turn=13, bend=34).key(152, turn=10, bend=21, lean=0, ease='io').key(159, turn=10, bend=22).key(166, turn=15, bend=36, lean=-4, ease='in').key(176, turn=11, bend=29, lean=-2).key(184, turn=10, bend=40, lean=0)
    c.pelvis.key(158, r=.0, u=-.395, f=S + .33, turn=4, bend=12).key(166, r=-.02, u=-.405, f=S + .35, turn=7, bend=16, lean=-2, ease='in').key(177, r=-.005, u=-.395, f=S + .36, turn=5, bend=15, lean=0)
    # down
    c.pelvis.key(196, r=.01, u=-.47, f=S + .58, turn=4, bend=40, ease='in').key(211, r=.02, u=-.785, f=S + .80, turn=4, bend=86, ease=(None, 1.3))
    c.chest.key(195, turn=8, bend=56, lean=2).key(210, turn=4, bend=88, lean=0, ease=(None, 1.3)); c.head.key(197, turn=8, bend=38, lean=2).key(212, turn=6, bend=76, lean=0, ease=(None, 1.3))
    c.pelvis.add(u=jolt(212, .022, 4.5, .35)); c.chest.add(bend=jolt(212, -4, 5, .32)); c.head.add(bend=jolt(213, -9, 5.5, .3))                       # so much steel does not stop dead
    c.event(211, 'thud')
    # the mace: flies out with the arm, scrapes along, is heaved to his side, carries him, slips
    c.weapon.key(0, arm=(98, -58, .97), blade=(24, -34)).key(11, arm=(110, -46, .97), blade=(42, -40)).key(29, arm=(74, -64, .97), blade=(30, -36)).key(46, arm=(74, -64, .97), blade=(28, -34)).key(61, arm=(66, -18, .95), blade=(22, -36))
    c.weapon.key(74, pos=(.63, 1.27, S + .66), blade=(33, -53), ease=(None, 1.3)); stand(c, since=74, lift=181, deep=.03)
    c.weapon.key(KL, pos=(.62, 1.30, S + .78)).key(158, pos=(.62, 1.30, S + .78)).key(166, pos=(.70, 1.21, S + .76), ease='in').key(176, pos=(.66, 1.25, S + .79)).key(181, pos=(.65, 1.23, S + .82), blade=(44, -52))
    c.weapon.key(196, arm=(52, 26, .97), blade=(42, -44)).key(209, arm=(74, -8, .97), blade=(38, 3)).key(224, arm=(74, -9, .97), blade=(37, 5))
    shrug(c, 'r', up=lambda q: -9 * window(86, 188, 12)(q), carry=0)                       # the arm hangs on the haft, the shoulder does not come up to the helm: that is where the collar of the armour stands
    # the left hand flies up, then it clutches the breast where the blow went in
    c.left.key(0, arm=(-68, -4, .88)).key(10, arm=(-100, 27, .94), ease='out').key(30, arm=(-58, -36, .88)).key(46, arm=(-54, -34, .82))
    c.left.key(54, pos=at_chest(c, 54, -.12, .02, .38), fingers=(44, 8), palm=(134, 0), rel='chest')
    for t in (62, 72, 82, KR, KL, KL + 6, KL + 14, KL + 24, 134, 143, 151, 159, 166, 172, 178): c.left.key(t, pos=at_chest(c, t, .0, .07, .325), fingers=(98, 12), palm=(-172, 0), rel='chest', swivel=30)
    c.left.key(194, arm=(-28, -30, .84)).key(210, arm=(-46, -10, .92)).key(224, arm=(-50, -12, .93))
    c.hand_l.key(0, 'splay').key(24, 'relaxed', 12).key(178, 'relaxed').key(200, 'open', 14).key(250, 'relaxed', 30); c.hand_r.key(0, 'grip')
    c.event(5, 'drag_on').event(50, 'drag_off').event(182, 'drag_on').event(199, 'drag_off')
    c.retime((0, 0), (158, 162), (211, 216), (276, 276))                                     # with the slow motion of the last blow he hits the floor 4.6 s after it, on the great hit of the victory music
    c.root.key(0, f=0).key(70, f=S + .16, ease='io').key(184, f=S + .18).key(224, f=S + .66, ease='io').key(276, f=S + .66)
