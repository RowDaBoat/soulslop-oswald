"""Cut out of the run: the last push of the right leg becomes a leap, the shield goes ahead, the blade comes round from behind him, and he lands on the left foot with his whole weight behind it.
It begins where the legs pass each other, so it fits a run on either foot, and it ends like light_1: low on the left, the same swings may follow."""
from motion import *

RUN = 4.6; CONTACT = 20                                                       # m/s, frame in which the blade is down on a man (measured by the game)
def run_out(q):
    """what the rules leave of the run (CFG.player): 9 m/s2 less until .05 s after the contact, then the brakes"""
    t = np.asarray(q, float) / 60; a = CONTACT / 60 + .05; v = RUN - 9 * a; u = np.clip(t - a, 0, v / 30); s = np.minimum(t, a); return RUN * s - 4.5 * s * s + v * u - 15 * u * u
def leap(q, a=10, b=34):
    """what the clip gives back: in the air nothing slows him down, from frame a on the landing takes the speed out of him until he stands at b"""
    q = np.asarray(q, float); u = np.clip(q - a, 0, b - a); return RUN / 60 * (np.minimum(q, a) + u - u * u / (2 * (b - a))) - run_out(q)

def clip(c):
    c.frames(68); c.momentum(run_out); c.start(pose_of('knight', 'run_f', 37)); c.between(start=None); END = float(leap(68)); on = lambda f: float(run_out(68) - run_out(f)); stand = .21 + END      # on(f) = how far he still glides after frame f
    c.feet(l=(-.13, -1.05, -2), r=(.12, .0, 10))
    # leap 0-18: down on the right leg, off, and both hands go up and back while the left knee drives forward
    c.pelvis.key(4, u=-.205).key(11, u=-.045, turn=40, bend=4, lean=2, ease='io').key(18, u=-.12)
    for q, back in ((4, .07), (8, .07), (11, .065), (14, .055), (17, .04), (20, .03), (24, .025), (28, .03), (33, .04)): c.pelvis.key(q, f=float(leap(q)) - back)
    c.chest.key(11, turn=68, bend=4, lean=8, ease='io')
    c.head.key(11, turn=5, bend=2, lean=2)
    c.weapon.key(5, arm=(124, -28, .82), blade=(108, 16)).key(12, arm=(107, 22, .69), blade=(170, 54), ease='stop').key(15, arm=(107, 23, .69), blade=(180, 46))
    c.shield.key(8, arm=(-34, -20), face=(-6, 14), ease='io').key(12, arm=(-34, -20), face=(-6, 10))       # over the knee that comes up under it
    # strike: the front foot stamps down, the hips are already on their way, then chest, elbow, blade
    c.pelvis.key(22, turn=0, u=-.17, bend=9, lean=0, ease='go').key(29, turn=-15, u=-.225, r=-.02, bend=13, ease='stop')
    c.chest.key(21, turn=-2, bend=20, lean=-3, ease=(.5, None)).key(28, turn=-42, bend=31, lean=-8, ease='stop')
    c.head.key(21, turn=-2, bend=4, lean=0).key(30, turn=-6, bend=8)
    c.weapon.key(17, arm=(80, 12, .86), blade=(134, 46)).key(19, arm=(35, -11, .98), blade=(48, 28)).key(21, arm=(-9, -33, .98), blade=(-50, -3)).key(28, arm=(-36, -53, .80), blade=(-114, -26), ease='stop')
    c.shield.key(21, arm=(-70, -42), face=(-42, 16), rel='chest').key(29, arm=(-80, -48), face=(-54, 14), rel='chest', ease='stop')
    # feet: the left lands with the blow, the right hangs behind him in the air, touches down on its ball and is drawn up afterwards
    c.step('l', -12, 18, to=(-.15, stand + on(18)), turn=-5, lift=.24, toe=16, roll=5)
    c.step('r', 7, 22, to=(.18, stand - .66 + on(22)), turn=24, lift=.10, land='ball').step('r', 40, 54, to=(.17, -.21 + END), turn=42, lift=.05, land='ball')
    # recovery: he rises over the front leg, the tip comes up in front of him and sinks back into the guard
    c.pelvis.key(40, turn=-11, f=stand - .25, u=-.17, r=-.03, bend=12).key(52, f=stand - .19, r=-.04)
    c.chest.key(40, turn=-37, bend=24, lean=-6)
    c.weapon.key(39, arm=(-35, -55, .78), blade=(-110, -20)).key(48, arm=(4, -58, .76), blade=(-34, 2)).key(57, arm=(66, -68, .86), blade=(30, -18))
    c.strike(15, 18, 24).event(0, 'track_on').event(38, 'chain_open').event(47, 'cancel')
    c.finish(travel=(0, END), chest=3)
