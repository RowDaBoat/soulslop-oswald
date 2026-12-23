"""What his four gaits share. The legs come from the library. In all of them the left foot lands at frame 0 and the right one about half a loop later, so that the game can mix them.
Above the hips it is four hundred pounds of plate and iron: every footfall presses him down, the shoulders roll over the leg that carries, the mace nods after them and the helm stays on the enemy."""
from motion import *
from motion import angles, orient

def _roll(w, k):
    c = w.copy(); n = w.n - 1
    for key, v in c.a.items(): x = np.roll(v[:n], -k, axis=0); c.a[key] = np.concatenate([x, x[:1]])
    return c
def first_left(w):
    """starts the loop when the left foot lands"""
    on = ~w.a['air_l'][:-1]; return _roll(w, next(i for i in range(len(on)) if on[i] and not on[i - 1]))

def weight(w, over=.05, drop=3., low=.04, sink=.012, narrow=.04):
    """Puts his weight into a library walk: man-sized actors leave their hips in the middle, he would fall over. over: how far the hips go over the leg that carries (m), drop: how far they hang down on the side of the free leg (degrees),
    low: how much deeper he passes over the standing leg, sink: how far a footfall presses him down, narrow: each foot closer to the middle (m)"""
    n = w.n - 1; p = np.arange(w.n) / n; air = {s: np.flatnonzero(w.a['air_' + s][:n]) / n for s in 'lr'}; lift = {s: (a[0], a[-1]) for s, a in air.items()}; mid = np.mean(lift['l'])                             # the right leg carries while the left one is in the air
    down = lambda at: (lambda x: np.where(x < .3, np.sin(np.pi * np.minimum(x / .3, 1.)) ** 2 * (1 - x / .3), 0.) * 1.7)((p - at) % 1.); free = np.interp(p, [lift['r'][0], np.mean(lift['r']), lift['r'][1], lift['l'][0], mid, lift['l'][1]], [0, 1, 0, 0, 1, 0]); free = free * free * (3 - 2 * free)
    P = w.a['pelvis_p'].copy(); P[:, 0] = P[:, 0].mean() - over * np.cos(2 * np.pi * (p - mid)); P[:, 1] -= low * free + sink * (down(.01) + down(lift['r'][1] + .01)); w.a['pelvis_p'] = P
    turn, bend, lean = angles(w.a['pelvis']); w.a['pelvis'] = orient(turn, bend, -drop * np.cos(2 * np.pi * (p - mid)))
    for s, k in (('l', -1), ('r', 1)): w.a['ank_' + s] = w.a['ank_' + s] + np.array([k * narrow, 0, 0])
    w.carry = mid; return w

def heavy(c, n, chest, head, weapon, left, sink=.008, roll=1., nod=1., swing=1., late=.07, right=.5, carry=.74):
    """everything above the legs in a loop of n frames. chest, head: (turn, bend, lean), weapon: (arm, blade), left: (az, el, reach). sink: how far a footfall presses him down (m), roll: shoulders over the carrying leg,
    nod: what the footfalls do to trunk and mace, swing: arms and shoulders against the legs, late: when he is lowest after a footfall, right: when the right foot lands, carry: when the right leg carries him alone, all as part of the loop.
    sink needs keyed hips (the sidesteps), a library walk gets it from weight()"""
    wave = lambda amp, k=1, at=0.: (lambda q: amp * np.cos(2 * np.pi * k * (np.asarray(q, float) / n - at)))                       # k times per loop, highest at `at`. k = 2: once per step
    def thump(amp, at=0., last=.30):                                                                                             # a blow at each footfall that dies away, for heavy things
        def f(q):
            p = np.asarray(q, float) / n; y = 0.
            for foot in (0., right): x = (p - foot - at) % 1.; y = y + np.where(x < last, np.sin(np.pi * np.minimum(x / last, 1.)) ** 2 * (1 - x / last), 0.)
            return amp * 1.7 * y
        return f
    c.pelvis.add(u=thump(-sink, late - .07, .24))
    t, b, l = chest; c.chest.key(0, turn=t, bend=b, lean=l).add(turn=wave(5.0 * swing, 1, .54), bend=thump(4.2 * nod, .0, .34), lean=wave(3.0 * roll, 1, carry))
    t, b, l = head; c.head.key(0, turn=t, bend=b, lean=l).add(turn=wave(1.2 * swing, 1, .57), bend=thump(-1.6 * nod, .06, .34), lean=wave(1.4 * roll, 1, carry + .06))
    arm, blade = weapon; c.weapon.key(0, arm=arm, blade=blade).add(az=wave(-8 * swing, 1, .06), el=thump(-2.2 * nod, .05, .32), bel=thump(-4.5 * nod, .09, .36), baz=wave(-6 * swing, 1, .13))
    c.left.key(0, arm=left).add(az=wave(-5 * swing, 1, .60), el=wave(10 * swing, 1, .56), reach=wave(-.02 * swing, 1, .56)); c.hand_l.key(0, 'relaxed')

def legs(c, w):
    c.loops(w.n - 1); c.use(w); return w.n - 1

CARRY = .81                                                                                                                      # when the right leg carries him alone in a sidestep, both ways
def sidestep(c, way, speed=.58, n=80, depth=.14, near=.02):
    """Sideways without crossing the legs and without turning the hips away: the front foot goes past in front of the rear one. way: -1 left, 1 right. near: how far the feet still are apart when the second one has followed, seen from the front"""
    c.loops(n, speed=speed, heading=90 * way); go = speed * n / 60; lead, tail = ('r', 'l') if way > 0 else ('l', 'r'); a, b = (10, n / 2) if way > 0 else (n / 2 + 10, n); front = {'l': depth, 'r': -depth}
    x = go / 2 + near / 2 + .03                                                                                                  # where the leading foot lands, the other one follows half a loop later
    c.step(lead, a, b, to=(way * x, front[lead]), turn=-20 if lead == 'l' else 34, lift=.085, heel=16, land='flat', roll=6, sway=-.02)
    a, b = (a + n / 2) % n, (b - 1 + n / 2) % n + 1; c.step(tail, a, b, to=(way * (x - go / 2 - near), front[tail]), turn=-16 if tail == 'l' else 30, lift=.085, heel=20, land='flat', roll=6, sway=.03)
    on = b if way < 0 else b                                                                                                     # the feet are together then: he is tall and slow. A quarter loop after the other landing he is low and quick
    wide = (on + n / 2) % n; c.pelvis.key(on, r=-way * .035, u=-.055, f=-.02, turn=12, bend=4, lean=way * 1.5).key(wide, r=way * .045, u=-.115, f=-.02, turn=10 + way * 3, bend=7, lean=-way * 1.5)
    c.pelvis.add(lean=lambda q: -2.5 * np.cos(2 * np.pi * (np.asarray(q, float) / n - CARRY)))                                        # the side of the free leg hangs down
    return n
