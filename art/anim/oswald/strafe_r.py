from motion import *
from _walk import CARRY, sidestep, heavy

def clip(c):
    """Round the prey, to his right, the mace goes first"""
    heavy(c, sidestep(c, 1), chest=(18, 13, 0), head=(0, 12, 0), weapon=((94, -71, .98), (24, -28)), left=(-40, -68, .92), swing=.8, roll=1.7, nod=1.2, sink=.014, carry=CARRY + .02)
