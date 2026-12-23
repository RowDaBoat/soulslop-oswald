from motion import *
from _walk import even, low, apart, carried

def clip(c):
    """Circling to his left, shield first"""
    w = low(even(lib('knight', 'rifle-run')), .7).veer(-90, hips=-29, feet=-60, chest=-4).crouch(.05).stride(.95).lock_feet(); w = apart(w, l=(-.035, 16, (8, .46)), r=(.085, 16, (4, .46)))
    carried(c, w, chest=(12, 12, 0), head=(0, 4, 0), weapon=((106, -70, .90), (68, -28)), shield=((-32, -43), (-18, 5)), swing=.7, bounce=1.2, side=-3)
