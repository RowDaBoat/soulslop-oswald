from motion import *
from _walk import CARRY, sidestep, heavy

def clip(c):
    """Round the prey, to his left"""
    heavy(c, sidestep(c, -1), chest=(16, 13, 0), head=(0, 12, 0), weapon=((90, -72, .98), (14, -28)), left=(-46, -66, .92), swing=.8, roll=1.7, nod=1.2, sink=.014, carry=CARRY + .02)
