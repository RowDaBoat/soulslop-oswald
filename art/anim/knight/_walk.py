"""What his five gaits share. The legs come from the library. In all of them the left foot lands at frame 0 and the right one in the middle of the loop, so the game can mix them.
The rest is the man in 25 kg of steel: he sinks into every footfall, the chest turns against the hips, shield and sword follow a moment later, the helmet stays level and looks at the enemy."""
from motion import *
from _carry import carry
import rig as R

def even(w):
    """left and right step alike: half of the gait, half of its mirror image half a loop later"""
    n = w.n - 1
    if n % 2: w = w.stretch((n + 1) / n); n += 1
    return first_left(w.blend(_roll(w.mirror(), n // 2), .5).contacts())
def _roll(w, k):
    c = w.copy(); n = w.n - 1
    for key, v in c.a.items(): x = np.roll(v[:n], -k, axis=0); c.a[key] = np.concatenate([x, x[:1]])
    return c
def first_left(w):
    """starts the loop when the left foot lands"""
    on = ~w.a['air_l'][:-1]; return _roll(w, next(i for i in range(len(on)) if on[i] and not on[i - 1]))

def low(w, k):
    """feet in the air are lifted only k times as high: nobody throws his knees up with steel on his shins. Measured from the line between lift-off and landing, so both stay as they are"""
    c = w.copy(); n = w.n - 1
    for e in 'lr':
        y = c.a[f'ank_{e}'].copy(); air = c.a[f'air_{e}'][:n]; h = y[:n, 1].copy()
        for i in [i for i in range(n) if air[i] and not air[i - 1]]:
            m = next(m for m in range(1, n) if not air[(i + m) % n]); a, b = h[i - 1], h[(i + m) % n]                       # in the air for m frames
            for q in range(m): v = h[(i + q) % n]; base = a + (b - a) * (q + 1) / (m + 1); y[(i + q) % n, 1] = base + (v - base) * (k if v > base else 1)
        y[n:, 1] = y[:len(y) - n, 1]; c.a[f'ank_{e}'] = y
    return c

def apart(w, **legs):
    """legs that pass each other need room for the steel on them: l= and r= (metres the whole track of that foot lies further ahead, degrees its knee turns outward[, (degrees more, when in the loop)]).
    The planted feet still move with the ground"""
    c = carry(w, l=(0., legs['l'][0]), r=(0., legs['r'][0])); q = np.arange(w.n) / (w.n - 1)
    for e, k in (('l', 1), ('r', -1)):
        out, more = legs[e][1], legs[e][2] if len(legs[e]) > 2 else (0., 0.); c.a[f'pole_{e}'] = R.ap(R.ry(k * (out + more[0] * np.cos(2 * np.pi * (q - more[1]))) * np.pi / 180), c.a[f'pole_{e}'])
    return c

def carried(c, w, sink=.008, late=.07, chest=None, head=None, weapon=None, shield=None, swing=1., bounce=1., side=0.):
    """legs of w, everything above them ours. sink: how far the armour presses him down after a footfall, late: when, as part of the loop. swing: arms and shoulders, bounce: what the footfalls do to trunk and arms.
    side: which way the shoulders lean while he goes sideways, + = right"""
    n = w.n - 1; c.loops(n); wave = lambda amp, k=1, at=0.: (lambda q: amp * np.cos(2 * np.pi * k * (np.asarray(q, float) / n - at)))      # k times per loop, highest at `at`. k = 2: once per step
    w = carry(w, u=wave(-sink, 2, late)); c.use(w)
    t, b, l = chest; c.chest.key(0, turn=t, bend=b, lean=l + side).add(turn=wave(4.5 * swing, 1, .53), bend=wave(2.0 * bounce, 2, late + .03), lean=wave(1.8 * swing, 1, .82))
    t, b, l = head; c.head.key(0, turn=t, bend=b, lean=l).add(turn=wave(1.0 * swing, 1, .56), bend=wave(1.0 * bounce, 2, late + .07), lean=wave(.8 * swing, 1, .85))
    arm, blade = weapon; c.weapon.key(0, arm=arm, blade=blade).add(az=wave(-7 * swing, 1, .05), el=wave(1.4 * bounce, 2, late + .06), bel=wave(3.0 * bounce, 2, late + .12), baz=wave(-4 * swing, 1, .11))
    arm, face = shield; c.shield.key(0, arm=arm, face=face).add(az=wave(3 * swing, 1, .57), el=wave(-2.0 * bounce, 2, late + .07), turn=wave(3 * swing, 1, .60), bend=wave(1.6 * bounce, 2, late + .10), lean=wave(1.0 * swing, 1, .3))
