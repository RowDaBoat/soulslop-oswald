"""Guard: the shield up to the eyes and out over the left shoulder, so that the player sees two thirds of it past the cape, the sword cocked beside it with the tip up. The game lays spine, arms and head over his legs."""
from motion import *

n = 192                                                                     # two breaths, quicker than in idle
def clip(c):
    b = n / 2; c.loops(n); c.start()
    c.pelvis.key(0, u=-.105, bend=8, turn=30, f=.02); c.chest.key(0, turn=42, bend=17, lean=-6); c.head.key(0, turn=0, bend=8, lean=-2)
    c.shield.key(0, arm=(-69, -3), face=(-13, 8), tilt=4)
    c.weapon.key(0, arm=(80, -40, .60), blade=(40, 50))
    c.feet((-.17, .26, -4), (.19, -.24, 42)); c.between(start=None, end=None)
    # he leans into the shield and breathes behind it
    c.pelvis.add(u=breath(.004, b), f=lambda q: .006 * np.sin(2 * np.pi * q / n))
    c.chest.add(bend=breath(-1.7, b, .02), turn=lambda q: 1.1 * np.sin(2 * np.pi * q / n + .6), lean=noise(.5, .4, 11, n))
    c.head.add(bend=breath(.7, b, .1), turn=noise(1.4, .5, 12, n), lean=noise(.6, .4, 13, n))
    c.shield.add(el=breath(1.5, b, .05), bend=breath(-1.0, b, .1), turn=noise(1.2, .5, 14, n), az=noise(.8, .5, 15, n))
    c.weapon.add(el=breath(.9, b, .08), bel=breath(1.8, b, .14), baz=noise(1.8, .5, 16, n))
