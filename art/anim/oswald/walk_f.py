from motion import *
from _walk import first_left, legs, heavy, weight

def clip(c):
    """Slow and inevitable: long flat steps, the mace low beside him"""
    w = weight(first_left(lib('oswald', 'walk-large').stride(1.9)).crouch(.035).lock_feet())
    heavy(c, legs(c, w), chest=(8, 15, 0), head=(0, 12, 0), weapon=((92, -71, .98), (26, -27)), left=(-44, -68, .93), roll=1.8, swing=1.25, carry=w.carry + .02)
