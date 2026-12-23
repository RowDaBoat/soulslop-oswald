"""Example, not published: kneeling on the knee cop, all keys by hand. Start for your own:  cp art/anim/oswald/_example_kneel.py art/anim/oswald/kneel.py"""
from motion import *

def clip(c):
    c.loops(180); c.feet((-.20, .30, -8), (.20, -.50, 4)); c.heel('r', 0, 60)
    c.pelvis.key(0, u=-.40, f=-.02, turn=10, bend=8); c.chest.key(0, turn=6, bend=30).add(bend=breath(1.4, 180)); c.head.key(0, turn=2, bend=46).add(bend=breath(1.2, 180, .1))
    c.weapon.key(0, arm=(78, -66, .96), blade=(22, -30)); c.left.key(0, pos=(-.21, .66, .34), fingers=(24, -30), palm=(0, -80))
