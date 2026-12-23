from motion import *
from _walk import first_left, legs, heavy, weight

def clip(c):
    """He makes room for the mace, without hurry and without taking his eyes off anybody"""
    w = weight(first_left(lib('oswald', 'walk-large').stride(.8).reverse()).crouch(.02).lock_feet(), over=.045, drop=2., low=.05)
    heavy(c, legs(c, w), chest=(14, 10, 0), head=(0, 12, 0), weapon=((90, -73, .98), (16, -28)), left=(-44, -68, .93), swing=.7, roll=1.5, carry=w.carry + .02)
