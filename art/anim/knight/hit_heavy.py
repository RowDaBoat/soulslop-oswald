"""The mace takes him off his feet: he folds around the blow, flies backwards, slams onto his back, slides, lies there for a breath and fights his way up again behind the shield."""
from motion import *
from _carry import carry, nudge, path, EDGE

from curves import smooth
BACK = -1.50
C_smooth = lambda x: smooth(np.concatenate([x[:1] * 0 + (x[0] - (x[1] - x[0]) * k) for k in range(12, 0, -1)] + [x]), 2.)[12:]
def clip(c):
    c.frames(134); c.start(); c.between(start=None)                              # the first frame is already the blow, the game fades into it in .05 s
    fall = lib('knight', 'hit-knockback').retime((3.4, 0), (8, 7), (19, 21), (24, 26), (37, 46))
    up = lib('knight', 'laytoidle').retime((3, 0), (14, 13), (28, 27), (46, 40), (60, 52), (77, 68), (92, 90))
    w = fall.then(up, 12).lock_feet(clear=.04)
    # 3.2 m/s through the air, then the back plate scrapes to a halt
    fly = lambda q: np.where(q < 21, -3.2 / 60 * q, np.maximum(-1.12 - .378 * (1 - (1 - np.clip((q - 21) / 15, 0, 1)) ** 2), BACK))
    w = carry(w, lambda q: C_smooth(fly(q)), l=(path((46, 0), (62, .11, 'io')), path((46, 0), (62, -.04, 'io')), path((46, 0), (62, -8, 'io')), pulse(48, 64, .05)), r=(path((40, 0), (52, -.05, 'io'), (86, -.05), (102, -.11, 'io')), 0., path((86, 0), (102, -2, 'io')), pulse(43, 57, .07)))
    # flat on the stone: back plate first, then the helmet bangs down, then the chin comes up again
    w = nudge(w, pelvis=dict(bend=path((14, 0), (22, 14, 'in'), (29, 11), (37, 7), (44, 12), (58, 0, 'io'))), chest=dict(bend=path((14, 0), (22, -14, 'in'), (29, -31), (37, -24), (45, -9), (57, 0, 'io'))),
        head=dict(bend=path((15, 0), (24, -24, 'in'), (27, -12, 'out'), (31, -16, 'in'), (44, -4), (58, 0, 'io'))))
    c.use(w, parts=['pelvis', 'chest', 'head'], w=lambda q: 1 - smoothstep(np.asarray(q, float), 98, 124)).use(w, parts=['legs'])
    c.weapon.key(4, arm=(44, -34, .92), blade=(28, 22), ease='out').key(11, arm=(34, 12, .95), blade=(40, 66)).key(16, arm=(78, 12, .97), blade=(112, 50)).key(22, arm=(104, -14, .96), blade=(150, -3), edge=(66, 0), ease=(1., .8)).key(25, arm=(104, -11, .96), blade=(150, 6), edge=(66, 0), ease='out').key(29, arm=(104, -20, .96), blade=(149, -2), edge=(65, 0), ease='in').key(38, arm=(103, -17, .96), blade=(147, -2), edge=(62, 0)).key(48, arm=(102, -14, .95), blade=(144, -2), edge=(60, 0))
    c.weapon.key(58, arm=(96, -38, .94), blade=(110, 8), edge=(28, 0)).key(69, arm=(80, -8, .92), blade=(108, 50), edge=(20, 0)).key(82, arm=(52, -13, .94), blade=(66, 54), edge=(38, -28)).key(90, arm=(54, -20, .95), blade=(50, 32), edge=(62, -57)).key(98, arm=(65, -39, .88), blade=(34, 8), edge=(-7, -80)).key(104, arm=(84, -58, .85), blade=(45, -10), edge=(-130, -78)).key(112, arm=(103, -72, .91), blade=(59, -28), edge=EDGE)
    c.shield.key(6, arm=(-68, -24), face=(-56, 16), ease='out').key(12, arm=(-86, 6), face=(-72, 36)).key(21, arm=(-68, -12), face=(-92, 72), tilt=10, ease='in').key(27, arm=(-62, -16), face=(-90, 78), tilt=12).key(40, arm=(-90, -16), face=(-88, 68), tilt=26).key(50, arm=(-98, -16), face=(-88, 62), tilt=26).key(68, arm=(-100, -30), face=(-88, 34), tilt=0).key(86, arm=(-84, -44), face=(-70, 26), tilt=-8).key(99, arm=(-64, -40), face=(-50, 18), tilt=-2).key(114, arm=(-27, -44), face=(-12, 5))
    c.event(21, 'thud').event(102, 'cancel').finish(travel=(0, BACK + .03), pelvis=6, chest=4)
