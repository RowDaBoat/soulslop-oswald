from motion import *
from _walk import even, first_left, low, apart, carried

def clip(c):
    """Quick steps back behind the shield, the weight stays over the front of the feet"""
    w = low(first_left(even(lib('knight', 'rifle-run')).stride(.85).reverse()), .55).crouch(.05).turn(pelvis=14).lock_feet(); w = apart(w, l=(0., 6), r=(0., 6))
    carried(c, w, late=.05, chest=(28, 13, 0), head=(1, 4, 0), weapon=((106, -71, .90), (66, -30)), shield=((-26, -42), (-12, 5)), swing=.8, bounce=1.2)
