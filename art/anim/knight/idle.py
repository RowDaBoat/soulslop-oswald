"""Guard: shield side leads, sword low at his right. He breathes under the plate and moves his weight from one foot to the other, slowly, never quite still."""
from motion import *

def clip(c):
    n = 240; b = n / 2; c.loops(n); c.start()                                 # two breaths of 2 s and one shift of weight
    sway = lambda amp, k=1, ph=0.: (lambda q: amp * (np.sin(2 * np.pi * (k * q / n + ph)) - np.sin(2 * np.pi * ph)))
    c.pelvis.add(r=sway(.034), f=sway(.014, 1, .22), u=lambda q: breath(.007, b)(q) - .008 * np.sin(np.pi * q / n) ** 2, turn=sway(3.2, 1, .12), lean=sway(-1.8, 1, .03))
    c.chest.add(bend=breath(-3.6, b, .02), turn=sway(3.4, 1, .20), lean=sway(2.1, 1, .08))
    c.head.add(bend=breath(1.3, b, .1), turn=noise(2.4, .5, 3, n), lean=noise(.8, .5, 4, n))
    c.weapon.add(el=breath(2.2, b, .06), az=sway(2.4, 1, .28), bel=breath(3.8, b, .12), baz=noise(3.2, .5, 5, n))
    c.shield.add(el=breath(2.8, b, .05), az=sway(-2.4, 1, .14), bend=breath(-2.2, b, .1), turn=noise(1.8, .5, 7, n), lean=sway(1.2, 1, .3))
