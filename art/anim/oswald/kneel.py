"""Before the altar: on the right knee, both hands on the standing mace, the helm bowed beside it. Two slow breaths."""
from motion import *
from _moves import stand, shrug

TIP = (.35, .80)                                                                            # where the spike stands in the floor
LOW = 8                                                                                     # so much lower than the arms would like the shoulders stay, degrees: the bowed helm needs the room between the collars
def clip(c):
    n = 420; b = n / 2; c.loops(n)
    c.feet((-.22, .34, -14), (.20, -.52, 8)); c.heel('r', 0, 58)
    sway = lambda amp, k=1, ph=0.: (lambda q: amp * (np.sin(2 * np.pi * (k * q / n + ph)) - np.sin(2 * np.pi * ph)))
    c.pelvis.key(0, r=.0, u=-.40, f=-.06, turn=8, bend=6).add(u=breath(.004, b), r=sway(.006))
    c.chest.key(0, turn=20, bend=24, lean=3).add(bend=breath(-2.6, b, .02), turn=sway(.8, 1, .1))
    c.head.key(0, turn=6, bend=42, lean=6).add(bend=breath(1.6, b, .1), turn=sway(.9, 1, .2))
    c.knee_l.key(0, 6); c.knee_r.key(0, 4)
    c.weapon.key(0, pos=(.32, 1.46, .34), blade=(184, 73)); c.haft(0, n, at=.33); stand(c, TIP, staff=True); c.left.sw.key(0, 25)
    for s in 'lr': shrug(c, s, up=lambda q: np.full(len(q), -LOW), carry=0)
    c.between(start=None, end=None)
