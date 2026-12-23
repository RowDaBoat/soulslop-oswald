"""Helpers for Oswald's clips that the toolkit does not have: a foot that swings round the other one, and a body that hangs against the mace while it flies round him."""
import numpy as np
from rig import smoothstep

def clock(c, *pairs):
    """c.retime without kinks: (authored frame, final frame) pairs, in between the speed changes smoothly. Where two neighbouring pairs say the same time on both sides nothing changes.
    A heavy thing gathers speed slowly. Its way is easiest to draw in even keys, how long each part of it takes is said here, body and mace together.
    -> function final frame -> authored frame, for events that have to come at a certain time"""
    from curves import Track
    p = sorted(pairs); tr = Track(); same = lambda i: 0 < i < len(p) and p[i][0] == p[i][1] and p[i - 1][0] == p[i - 1][1]
    for i, (a, f) in enumerate(p): tr.key(f, a, ease='lin' if same(i) else None)
    fin = np.arange(p[0][1], p[-1][1] + .1, .25); au = tr.eval(fin, plain=True); c.retime(*zip(au, fin)); return lambda f: float(np.interp(f, fin, au))

def orbit(c, side, a, b, to, round, turn, lift=.16, tuck=1., way=-1, **kw):
    """a step from a to b that swings round the point `round` = (right, forward) instead of going straight. way = -1: to his left (counter-clockwise from above).
    tuck < 1 pulls the foot in to that part of the distance half way round"""
    c.step(side, a, b, to=to, turn=turn, lift=lift, **kw); c.__dict__.setdefault('orbits', []).append((side, a, b, tuple(to), tuple(round), tuck, way))
    if '_feet' in c.__dict__: return
    plain = c._feet
    def feet(q):
        ft = plain(q)
        for sd, a, b, to, ce, tuck, way in c.orbits:
            ball = ft[sd]['ball']; i = (q > a) & (q < b); k = int(np.searchsorted(q, a, 'right')) - 1; p = np.array([-ball[k, 0], ball[k, 2]]); d0, d1 = p - ce, np.array(to, float) - ce
            z0, z1 = np.arctan2(*d0), np.arctan2(*d1); z1 = z0 + way * ((way * (z1 - z0)) % (2 * np.pi)); r0, r1 = np.hypot(*d0), np.hypot(*d1)
            u = (q[i] - a) / (b - a); e = .35 * smoothstep(u, 0, .97) + .65 * u * u * u * (u * (6 * u - 15) + 10); z = z0 + (z1 - z0) * e; r = (r0 + (r1 - r0) * e) * (1 - (1 - tuck) * np.sin(np.pi * e) ** 1.5)
            ball[i, 0] = -(ce[0] + r * np.sin(z)); ball[i, 2] = ce[1] + r * np.cos(z)
        return ft
    c._feet = feet

def against(c, az, win, hips=.12, chest=12.):
    """he hangs against the pull of the mace: hips and chest lean away from the direction az(q) (degrees, clip space) in which its head flies. win(q) = 0..1"""
    rad = lambda q: np.radians(az(np.asarray(q, float)))
    c.pelvis.add(r=lambda q: -hips * win(q) * np.sin(rad(q)), f=lambda q: -hips * win(q) * np.cos(rad(q)))
    rel = lambda q: rad(q) - np.radians(c.chest.tr['turn'].eval(q, plain=True))
    c.chest.add(bend=lambda q: -chest * win(q) * np.cos(rel(q)), lean=lambda q: -chest * win(q) * np.sin(rel(q)))

# ---- the standing mace. Its spike stays where it is in the floor and the haft turns round it.
# Before the altar he holds it like a staff, thumb up. In the fight his thumb points to the head of the mace. The hand is solved for a staff there, and the mace points the other way in his fist until he takes a new grip.
SPIKE = 1.58                                                                                # from the grip to the tip of the spike, m
def stand(c, tip=None, staff=False, since=None, turn=None, lift=None, blend=16, deep=.05, roll=(0, 0)):
    """The mace stands with its spike in the floor at tip = (right, forward), left out: where the keys bring it at `since`. c.weapon.key(pos=...) says where he wants the grip, the haft gives the distance.
    since .. lift: first and last frame, before and after it follows its keys. staff: he holds it with the thumb up. turn = (a, b): then his hand opens and goes round the haft into the grip of the fight.
    c.haft(a, b, at) as always, + = towards the head. roll: where the flank of a staff points"""
    import solve as S
    from rig import unit, dot, cross, ap, T, rot_between, rotexp, rotvec, axis_rot, frame_yx
    t = None if tip is None else np.array([-tip[0], -deep, tip[1]]); plain, plain_arms = c._constrain, c._arms; beg = -np.inf if since is None else since; end = np.inf if lift is None else lift; sp = {}
    if staff and (not c.weapon.k or c.weapon.k[0]['blade'] is None): c.weapon.key(c.weapon.k[0]['t'] if c.weapon.k else 0, blade=(180, 80))
    on = lambda q: (q >= beg) & (q <= end)
    def constrain(g, q, n, pos, y):
        pos, y = plain(g, q, n, pos, y); fr = lambda x: int(np.searchsorted(q, x)); sp['t'] = t if t is not None else (pos[fr(beg)] + y[fr(beg)] * SPIKE) * [1, 0, 1] - [0, deep, 0]
        d = unit(pos - sp['t']); a = pos - c.V['r']; a = unit(a - d * dot(a, d)[:, None]); u = smoothstep(q, *turn) if turn else np.zeros(n); ps, ys = sp['t'] + d * SPIKE, ap(axis_rot(a, -np.pi * u), d) if staff else -d
        w = [(fr(x), f) for x, f in ((beg, smoothstep(q, beg - blend, beg)), (end, 1 - smoothstep(q, end, end + blend))) if np.isfinite(x)]; k = on(q)[:, None]
        for i, f in w: f = f * ((q < beg) if i == fr(beg) and np.isfinite(beg) else (q > end)); v = rotvec(rot_between(y[i], ys[i])); pos = pos + (ps[i] - pos[i]) * f[:, None]; y = ap(rotexp(v * f[:, None]), y)
        s = pos[:, 1] / c.tip
        for _ in range(7): s = np.clip((pos[:, 1] - c.low(np.clip(s, -.99, .99))) / c.tip, -.99, .99)                                    # still above the floor after the corrections
        y = np.where((y[:, 1] < -s)[:, None], unit(y * [1, 0, 1]) * np.sqrt(1 - s * s)[:, None] - np.array([0, 1, 0]) * s[:, None], y); return np.where(k, ps, pos), np.where(k, ys, y)
    def arms(q, n, L, Dc, Pc, uses):
        own, c.hafts = c.hafts, []; o = plain_arms(q, n, L, Dc, Pc, uses); c.hafts = own
        if own:                                                                             # the left hand on the staff, thumb up as well
            r = o['r']; h = np.where(on(q)[:, None], unit(sp['t'] - r['pos']), r['axis']); w = np.zeros(n); at = np.zeros(n)
            for a, b, of, bi, bo in own: u = (smoothstep(q, a - bi, a) if a > 0 else np.ones(n)) * (1 - smoothstep(q, b, b + bo) if b < c.N else 1); at = np.where((u > w) | (w == 0), of, at); w = np.maximum(w, u)
            l = S.arm(c.A, 'l', Dc, Pc, r['pos'] + h * at[:, None], -h, None, c.left.sw.eval(q, c.N if L else None), L, pref=(.55, -.80, -.05)); c.haft_w = w; o['l'] = l if w.min() > .999 else S.blend_arm(c.A, 'l', Dc, Pc, l, o['l'], 1 - w, L)
        return o
    def post(c):
        c.weapon.pins.append((max(beg, 0), min(end, c.N), 6, True))                         # tells the checks that it is stuck on purpose
        if not staff: return
        r = c.rig; i = r.ix['weapon_r']; W = c.D[:, i] @ r.Rr[i]; q = c.q; k = on(q); a, e = np.radians(roll); x = np.array([-np.sin(a) * np.cos(e), np.sin(e), np.cos(a) * np.cos(e)]); F = frame_yx(sp['t'] - c.P[:, i], np.broadcast_to(x, (len(q), 3)))
        if lift is not None: j = int(np.searchsorted(q, end)); c.left_over = rotvec(F[j] @ W[j].T); W = rotexp(c.left_over * (1 - smoothstep(q, end, end + 24))[:, None]) @ W
        c.D[:, i] = np.where(k[:, None, None], F, W) @ r.Rr[i].T
    c._constrain = constrain; c.post.append(post)
    if staff: c._arms = arms
    if turn: c.regrip = [(turn[0] - 6, turn[1] + 4)]; c.hand_r.key(0, 'grip').key(turn[0] + 1, 'open', 6).key(turn[1] + 3, 'grip', 7)

def shrug(c, side, up=None, fwd=None, carry=1.):
    """a shoulder comes up and forward, degrees of the collar bone as functions of the frame. carry = 1: the arm hangs from it and goes along, 0: the hand stays where it is"""
    import solve as S
    from rig import T, rx, ry, rz
    plain = c._arms
    def arms(q, n, L, Dc, Pc, uses):
        o = plain(q, n, L, Dc, Pc, uses); a = o[side]; s = c.A.arm[side]['out']; f = lambda x: np.zeros(n) if x is None else np.radians(np.asarray(x(q), float)); cl = Dc @ ry(-s * f(fwd)) @ rz(s * f(up)) @ T(Dc) @ a['clavicle']
        d = S.shoulder(c.A, side, Dc, Pc, cl)[1] - a['shoulder']; k = {k: a[k] for k in ('miss', 'bent')}; o[side] = {**S.compose(c.A, side, Dc, Pc, cl, a['wrist'] + d * carry, a['hand'], a['pole'], sl=a['slack']), **k}; return o
    c._arms = arms

def at_chest(c, t, r, u, f):
    """where a point fixed to the chest (metres right, up, forward of its joint) is at frame t, for c.left.key(pos=...). The hips and the chest must have their keys already"""
    from motion import orient
    g = c.rig; p, h = c.pelvis.at(t), c.chest.at(t); Dp, Dc = orient(p['turn'], p['bend'], p['lean']), orient(h['turn'], h['bend'], h['lean']); from rig import rotvec, rotexp, T
    x = g.p('pelvis') + [-p['r'], p['u'], p['f']]; v = rotvec(T(Dp) @ Dc); b = ['pelvis', 'spine_01', 'spine_02', 'spine_03']
    for i, k in enumerate((0, .34, .68)): x = x + Dp @ rotexp(v * k) @ (g.p(b[i + 1]) - g.p(b[i]))
    x = x + Dc @ np.array([-r, u, f]); return (-x[0], x[1], x[2])
