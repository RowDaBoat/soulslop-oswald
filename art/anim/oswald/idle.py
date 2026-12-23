"""He stands like a tower and breathes like a bellows. Once in every two breaths the weight goes over to the leg behind the mace, the helm tilts as if he were choosing the spot, the mace comes up a hand and drops again."""
from motion import *
from _moves import shrug

def clip(c):
    n = 384; b = n / 2                                                # two breaths of 3.2 s
    c.loops(n); c.start()
    sway = lambda amp, k=1, ph=0.: (lambda q: amp * (np.sin(2 * np.pi * (k * q / n + ph)) - np.sin(2 * np.pi * ph)))
    on = lambda amp, a, b, d, e: (lambda q: amp * smoothstep(q, a, b) * (1 - smoothstep(q, d, e)))
    c.pelvis.add(r=sway(.010), f=sway(.006, 2, .1), u=breath(.005, b), turn=sway(1.0, 1, .1), lean=sway(.5, 1, .02))
    c.chest.add(bend=breath(-2.9, b, .02), turn=sway(1.0, 1, .18), lean=sway(-.6, 1, .08))
    c.head.add(bend=breath(1.4, b, .1), turn=noise(1.2, .25, 3, n), lean=noise(.5, .2, 4, n))
    c.weapon.add(el=breath(1.2, b, .05), az=sway(.8, 1, .2), bel=sway(1.0, 2, .3), baz=sway(1.5, 1, .32))
    c.left.add(el=breath(2.0, b, .06), az=sway(1.6, 1, .26))
    lift = breath(3.2, b, .03); shrug(c, 'r', up=lift, carry=.6); shrug(c, 'l', up=lift, carry=.6)
    # the shift: hips, shoulders, helm, mace, one after the other
    c.pelvis.add(r=on(.036, 112, 168, 282, 352), u=on(-.010, 112, 160, 282, 340), lean=on(1.6, 112, 168, 282, 352), turn=on(3.0, 116, 172, 286, 354))
    c.chest.add(turn=on(-6.0, 124, 182, 292, 362), lean=on(-2.6, 122, 178, 290, 358), bend=on(2.0, 130, 184, 290, 356)); c.head.add(lean=on(6.5, 138, 194, 300, 368), turn=on(-3.5, 138, 196, 300, 368), bend=on(2.5, 140, 196, 300, 366))
    c.weapon.add(bel=on(7.5, 172, 206, 218, 229), baz=on(-7., 168, 204, 214, 240), el=on(3., 172, 206, 218, 232)); c.weapon.add(bel=lambda q: np.where(q > 229, 1.6 * np.exp(-(q - 229) / 7.) * np.sin((q - 229) * .75), 0.) * (q < 300))
    c.left.add(el=on(4., 176, 212, 300, 356), reach=on(-.02, 176, 212, 300, 356)); c.hand_l.key(176, 'relaxed').key(204, 'fist', 26).key(262, 'fist').key(318, 'relaxed', 44)
