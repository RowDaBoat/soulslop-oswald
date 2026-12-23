from motion import *
from _walk import even, apart, carried

def clip(c):
    """The slow advance: guard up, short firm steps. Also his gait while he blocks"""
    w = even(lib('knight', 'rifle-walk').stretch(.8)).stride(1.1).crouch(.045).turn(pelvis=12).lock_feet(); w = apart(w, l=(0., 6), r=(0., 6))
    carried(c, w, chest=(24, 10, 0), head=(1, 4, 0), weapon=((108, -71, .90), (66, -30)), shield=((-32, -44), (-18, 4)))
