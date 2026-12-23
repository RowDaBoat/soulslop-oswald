from motion import *
from _walk import even, low, apart, carried

def clip(c):
    """Circling to his right, the sword side leads and the shield stays between them"""
    w = low(even(lib('knight', 'rifle-run')), .7).veer(90, hips=42, chest=8).crouch(.05).stride(.95).lock_feet(); w = apart(w, l=(.08, 12), r=(-.03, 18))
    carried(c, w, chest=(34, 12, 0), head=(1, 4, 0), weapon=((103, -65, .92), (68, -24)), shield=((-20, -43), (-8, 5)), swing=.7, bounce=1.2, side=3)
