"""Example, not published: a fall from the library with weapon and shield keyed by hand. Start for your own:  cp art/anim/knight/_example_death.py art/anim/knight/death.py"""
from motion import *

def clip(c):
    w = lib('knight', 'death-a').cut(96, 262).lock_feet(); c.frames(w.n - 1); c.use(w); c.between(start=None, end=None)
    c.weapon.key(0, arm=(70, -62, .92), blade=(20, -18)).key(56, arm=(58, -60, .94), blade=(20, -24), ease='io').key(92, arm=(52, -58, .96), blade=(10, -12)).key(118, arm=(50, -16, .90), blade=(-14, 0), edge=(76, 0), ease='in')
    c.shield.key(0, arm=(-46, -62), face=(-38, 6)).key(56, arm=(-58, -52), face=(-60, 18), ease='io').key(92, arm=(-62, -40), face=(-60, 36), tilt=10).key(118, arm=(-60, -10), face=(-90, 86), tilt=60, ease='in')
    c.event(52, 'kneel').event(118, 'thud')
