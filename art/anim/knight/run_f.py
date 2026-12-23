from motion import *
from _walk import even, low, apart, carried

def clip(c):
    """A run in plate: low, no hang time, the weight drives forward. The shield is held close, the sword trails low at his side"""
    w = low(even(lib('knight', 'polearm-run')), .85).stride(1.10).crouch(.095).turn(pelvis=6).lock_feet(); w = apart(w, l=(0., 6), r=(0., 6))
    carried(c, w, sink=.012, chest=(10, 21, 0), head=(0, 5, 0), weapon=((132, -59, .90), (102, -25)), shield=((-40, -46), (-34, 6)), swing=1.9, bounce=1.7)
