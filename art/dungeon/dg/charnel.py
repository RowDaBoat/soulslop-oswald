"""The wall of bones: one arrangement, used by ossuary.py (paints it as a tiling picture from the full scans) and by props.py (stands real skulls in front of the painted ones)."""
import numpy as np
W = 2.4            # the picture repeats after this many metres, both ways
PERIOD = .60       # one row of skulls and six rows of bone ends
SKULL_H, BONE_H = .150, .0750
def rows():
    """skulls: (x, z, yaw, pitch, roll, size, tone), bone ends: (x, z, out, kind, turn, size, tone). x, z in metres inside the tile, z = lowest point of a skull or middle of a bone"""
    rng = np.random.default_rng(4400); S, B = [], []
    for p in range(4):
        z0 = p * PERIOD; m = 16; off = rng.random()
        for k in range(m):
            x = (k + off + rng.normal(0, .04)) * W / m
            if rng.random() < .07:      # one is missing, bones were pushed into the gap
                for q in range(5): B.append((x + rng.normal(0, .035), z0 + .04 + .030 * q, rng.uniform(-.09, -.02), int(rng.integers(4)), rng.uniform(0, 360), rng.uniform(.85, 1.0), rng.uniform(.5, .8)))
                continue
            S.append((x, z0 + rng.uniform(.0, .008), rng.normal(0, 13), rng.normal(-2, 6), rng.normal(0, 7), rng.uniform(.94, 1.07), rng.uniform(.62, 1.08)))
        for r in range(6):
            z = z0 + SKULL_H + (r + .5) * BONE_H; m = 27; off = rng.random()
            for lay in (0, 1):      # a second layer looks through the gaps of the first
                for k in range(m):
                    if lay == 0 and rng.random() < .035: continue
                    B.append(((k + off + .5 * lay + rng.normal(0, .045)) * W / m, z + (.5 * BONE_H if lay else 0) + rng.normal(0, .0035), rng.normal(-.008, .013) - .038 * lay, int(rng.choice([0, 0, 0, 0, 0, 0, 1, 1, 2, 3])), rng.normal(0, 7) + (180 if rng.random() < .3 else 0), rng.uniform(.98, 1.14), rng.uniform(.60, 1.08) * (.8 if lay else 1)))
    return S, B
