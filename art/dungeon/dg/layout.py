"""One source of truth for the floor plan. Blender axes: entrance +Y, altar -Y. three.js z = -y."""
import numpy as np, json, os
from .mb import Frame, unit
from .shapes import quarter
V = np.asarray
FLOOR = V([[-7.5, 12.5], [-10.5, 9.5], [-10.5, -9.5], [-7.5, -12.5], [7.5, -12.5], [10.5, -9.5], [10.5, 9.5], [7.5, 12.5]], float)
HULL = V([[-8.2, 13.4], [-11.4, 10.2], [-11.4, -10.2], [-8.2, -13.4], [8.2, -13.4], [11.4, -10.2], [11.4, 10.2], [8.2, 13.4]], float)
ZS = 5.0            # springing of the vault, top of the capitals
WOFF = .30          # wall plane lies this far behind the line of the pier centres
# pier centres, counter-clockwise from above. Bay i lies between P[i] and P[i+1]
P = V([[12, -10.5], [12, -3.5], [12, 3.5], [12, 10.5], [8.5, 14], [3.4, 14], [-3.4, 14], [-8.5, 14], [-12, 10.5], [-12, 3.5], [-12, -3.5], [-12, -10.5], [-8.5, -14], [-3.4, -14], [3.4, -14], [8.5, -14]], float)
NB = len(P)
BAY = ['cell_bed', 'collapse', 'cell_skeleton', 'stair', 'guard', 'entrance', 'drain', 'store', 'shackles', 'bifora', 'door', 'tomb', 'lancet_w', 'altar', 'lancet_e', 'ossuary']
IDX = {n: i for i, n in enumerate(BAY)}
def bay_len(i): return float(np.linalg.norm(P[(i + 1) % NB] - P[i]))
def bay_n(i): d = unit(P[(i + 1) % NB] - P[i]); return V([-d[1], d[0], 0.0])
def bay_frame(i):
    """origin mid-bay on the wall plane at floor level, t to the viewer's right, n into the room"""
    m = (P[i] + P[(i + 1) % NB]) / 2; n = bay_n(i); return Frame(V([m[0], m[1], 0]) - n * WOFF, n)
def pier_n(i): return unit(bay_n(i - 1) + bay_n(i))
def pier_frame(i): return Frame(V([P[i][0], P[i][1], 0]), pier_n(i))
def wall_apex(i): L = bay_len(i); return ZS + (4.2 if L > 6 else 3.45)
C_MID = V([0, 0, 11.75]); C_N = V([0, 7.0, 11.35]); C_S = V([0, -7.0, 11.35]); Z_TRANS = 11.0
OCULUS_R = 1.5
MOON_TARGET = V([-1.35, -.45, 0]); MOON_TILT = V([.225, .075, 1.0])     # direction towards the moon, unnormalised
BREACH = (1.55, .5, 1.6)      # broken web next to the oculus: x, y, radius
CORR = dict(w=4.2, y0=14.3, y1=23.5, h=4.9)      # entrance corridor
CHANCEL = dict(w=5.6, y0=-14.3, y1=-18.6, step=.17, n=3)
STONE = V([.94, .97, 1.0])
# narrow windows high in the back walls of three cells: t, sill, width, height, depth of the cell
SLIT = dict(cell_bed=(-.30, 1.80, .20, 1.10, -3.7), cell_skeleton=(-.10, 1.50, .20, 1.0, -3.6), bifora=(1.15, 1.75, .20, 1.10, -3.8)); SLIT_DEEP = .80
def stair_slit():
    """arrow slit in the wall of the stair shaft, its frame looks at the newel: the moon falls through it onto the foot of the stair"""
    fr = bay_frame(IDX['stair']); a = np.radians(-128); d = np.cos(a) * fr.T + np.sin(a) * fr.N; return Frame(fr(.35, 0, -2.0).reshape(3) + 1.435 * d, -d)
def wall_curve(i, n=33):
    """wall arch (formeret) of a bay in its frame: (t, z)"""
    L = bay_len(i); q = quarter(L / 2, wall_apex(i) - ZS, n); l = np.stack([-L / 2 + q[:, 0], ZS + q[:, 1]], 1); return np.concatenate([l, (l * (-1, 1))[::-1][1:]])

# torches: (pier index, height, flicker group, candela, range). Strong and weak ones alternate, so that the light pools
WALL_TORCH = [(1, 2.95, 0, 46, 13), (2, 2.95, 1, 32, 11.5), (9, 2.95, 1, 36, 12), (10, 2.95, 0, 44, 13), (5, 3.0, 2, 44, 13), (6, 3.0, 2, 44, 13), (0, 2.95, 3, 22, 9.5), (11, 2.95, 3, 32, 11)]
TORCH_N = .98       # flame distance in front of the pier centre
FIRE = (1.0, .60, .27)
# candles bright enough to be lights: top of the wick, height of the candle, candela, range
CANDLE = [((0.0, -17.12, 1.955), .44, 30, 9.5), ((-10.886, -13.735, 1.182), .30, 8, 6), ((10.490, -12.915, .985), .28, 8, 6), ((6.80, 15.70, 1.075), .235, 10, 7),
          (tuple(bay_frame(IDX['store'])(.12, 1.98, -1.45).reshape(3)), .10, 13, 8)]      # a lantern in the store room
def torch_list():
    """flames in Blender axes: pos, colour, candela, range, kind, group"""
    T = []
    for k, (i, z, g, cd, rg) in enumerate(WALL_TORCH): T.append((pier_frame(i)(0, z, TORCH_N).reshape(3), FIRE, cd, rg, 'wall', g))
    for k, x in enumerate((-4.35, 4.35)): T.append((V([x, -12.98, 1.42]), (1.0, .55, .22), 72, 16, 'brazier', 4 + 2 * k))
    for p, h, cd, rg in CANDLE: T.append((V(p, float), (1.0, .64, .32), cd, rg, 'candle', 5))
    return T
def write_arena(path):
    r = lambda x: [round(float(v), 3) for v in x]; t3 = lambda p: r((p[0], p[2], -p[1])); d = unit(MOON_TILT)
    A = dict(floor=[r((x, -y)) for x, y in FLOOR[::-1]], colliders=[], cameraHull=[r((x, -y)) for x, y in HULL[::-1]], cameraMaxY=7.0,
             playerSpawn=dict(x=0, z=-15.5, yaw=0), playerEntry=dict(x=0, z=-9.0), bossSpawn=dict(x=0, z=7.0, yaw=3.14159265),
             torches=[dict(pos=t3(p), color=list(c), intensity=i, range=rg, kind=k, group=g) for p, c, i, rg, k, g in torch_list()],
             moon=dict(pos=t3(MOON_TARGET + d * 17), target=t3(MOON_TARGET), color=[.55, .68, 1.0], intensity=3.2))
    json.dump(A, open(path, 'w'), indent=1); return A
