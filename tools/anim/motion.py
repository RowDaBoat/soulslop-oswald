"""Combat animation in control space. Manual: tools/anim/README.md. A clip file is  art/anim/<who>/<clip>.py  with  def clip(c): ...

Units: frames at 60 fps, metres at human scale, degrees.
Directions: everything positive goes RIGHT, UP or FORWARD, seen from the character.
    positions (right, up, forward)      directions (azimuth, elevation): (0, 0) = straight ahead, (90, 0) = right, (0, 90) = up
    turn + = to the right               bend + = forward            lean + = to the right
Pelvis, chest, head, feet, arm and blade are all given in clip space (the character's space at frame 0), never relative to each other.
"""
import os, sys, math, importlib.util
import numpy as np
import rig as R, curves as C, solve as S
from rig import unit, dot, norm, cross, ap, T, FPS, ROOT, smoothstep
from curves import jolt, pulse, window, noise, breath, spring, smooth, Track, RotTrack, Mistake
from solve import DEG, UP, FWD
from draw import HEAD
__all__ = ['jolt', 'pulse', 'window', 'noise', 'breath', 'sec', 'pose_of', 'lib', 'np', 'smoothstep', 'mix_pose', 'mirror_pose']

def sec(s): """seconds -> frames"""; return s * FPS
def vec(p): return np.array([-p[0], p[1], p[2]], float)                                            # (right, up, forward) -> internal
def direction(az, el): a, e = az * DEG, el * DEG; return np.array([-math.sin(a) * math.cos(e), math.sin(e), math.cos(a) * math.cos(e)])
def azel(d): d = unit(d); return np.degrees(np.arctan2(-d[..., 0], d[..., 2])), np.degrees(np.arcsin(np.clip(d[..., 1], -1, 1)))
def orient(turn, bend, lean): return R.ry(-np.asarray(turn) * DEG) @ R.rx(np.asarray(bend) * DEG) @ R.rz(np.asarray(lean) * DEG)
def angles(D):
    """inverse of orient -> turn, bend, lean in degrees"""
    f = D[..., :, 2]; bend = np.arcsin(np.clip(-f[..., 1], -1, 1)); turn = np.arctan2(-f[..., 0], f[..., 2]); lean = np.arctan2(D[..., 1, 0], D[..., 1, 1]); return turn / DEG, bend / DEG, lean / DEG

class NoClip(Mistake, FileNotFoundError): """there is no such clip file"""
def _values(**k):
    """arm=(value, 'azimuth, elevation, reach'): refuse a direction or position with the wrong number of values here, where the line in the clip is still known"""
    for nm, (v, words) in k.items():
        if v is not None and (np.ndim(v) != 1 or len(v) != words.count(',') + 1): raise Mistake(f'{nm} wants ({words}), not {v!r}')
def _side(side):
    if side not in ('l', 'r'): raise Mistake(f"the side is 'l' or 'r', not {side!r}")
def _span(what, a, b):
    if not b > a: raise Mistake(f'{what} has to end after it starts, not {a} to {b}')

class Channel:
    """named scalar tracks keyed together:  c.pelvis.key(18, turn=40, u=-.08, ease='out')"""
    def __init__(s, **d): s.tr = {k: Track(v) for k, v in d.items()}
    def key(s, at, ease=None, v=None, hit=False, ring=None, **vals):
        for k, x in vals.items():
            if k not in s.tr: raise Mistake(f"there is no '{k}' here, only {' '.join(s.tr)}")
            s.tr[k].key(at, x, ease, v, hit, ring)
        return s
    def hold(s, a, b, **drift):
        """moving hold: from frame a to b the values creep on by the given amounts instead of freezing"""
        for k, t in s.tr.items(): x = t.value(a); t.key(a, x, v=None) if a not in t.keys else None; t.key(b, x + drift.get(k, 0))
        return s
    def add(s, **f):
        for k, x in f.items(): s.tr[k].add(x)
        return s
    def lead(s, frames):
        """shift the whole channel earlier (+) or later (-)"""
        for t in s.tr.values(): t.shift = -frames
        return s
    def at(s, t): return {k: x.value(t) for k, x in s.tr.items()}
    def ev(s, q, loop): return {k: t.eval(q, loop) for k, t in s.tr.items()}
    @property
    def used(s): return any(t.keys for t in s.tr.values())

class Grip:
    """a hand on a weapon, or a free hand. arm = (azimuth, elevation, reach) from the shoulder to the grip, reach 1 = straight arm"""
    def __init__(s, side): s.side = side; s.k = []; s.sw = Track(0.0); s.adds = {}; s.pins, s.tows = [], []; s.lag_arm = s.lag_blade = 0.0; s.springs = {}; s.sink = 0.; s.edge_lead = None
    def key(s, at, arm=None, pos=None, blade=None, edge=None, fingers=None, palm=None, swivel=None, rel=None, ease=None, v=None, hit=False, ring=None):
        """arm=(az, el, reach) or pos=(r, u, f) on the ground plan. blade=(az, el) where the weapon points, edge=(az, el) where the knuckles point (left out = natural).
        free hand: fingers=(az, el) and palm=(az, el), left out = relaxed. swivel = degrees, lifts the elbow. rel='chest': blade/fingers/palm turn with the chest"""
        ae = 'azimuth, elevation'; _values(arm=(arm, ae + ', reach'), pos=(pos, 'right, up, forward'), blade=(blade, ae), edge=(edge, ae), fingers=(fingers, ae), palm=(palm, ae)); C.mk(0, 0, ease, v, hit, ring)
        if arm is not None and pos is not None: raise Mistake('arm says where the hand is, pos too: give only one of them')
        if arm is not None and not .1 < arm[2] < 1.3: raise Mistake(f'the third value of arm is the reach, 1 = straight arm, .7 = well bent. {arm[2]} cannot be')
        if rel not in (None, 'chest'): raise Mistake(f"rel is 'chest' or left out, not {rel!r}")
        s.k.append(dict(t=float(at), arm=arm, pos=pos, blade=blade, edge=edge, fingers=fingers, palm=palm, rel=rel, kw=dict(ease=ease, v=v, hit=hit, ring=ring)))
        if swivel is not None: s.sw.key(at, swivel, 'io')
        return s
    def add(s, **f):
        """additive curves in degrees (az, el for the arm, baz, bel for the blade) or metres (reach)"""
        for k, x in f.items(): s.adds.setdefault(k, []).append(x)
        return s
    def lag(s, arm=0., blade=0.): s.lag_arm, s.lag_blade = arm, blade; return s
    def loose(s, freq=6., damp=.6, arm=None):
        """run the blade (and with arm=(freq, damp) the hand) through a spring: it lags into every swing and carries past every stop"""
        s.springs['blade'] = (freq, damp); s.springs['arm'] = arm; return s
    def pin(s, a, b, blend=8, tip=True):
        """from frame a to b the weapon head stays where it was at a (tip=True, the haft may tilt) or the whole weapon does. blend = frames to let go"""
        s.pins.append((a, b, blend, tip)); return s
    def tow(s, a, b, height=None, blend=6):
        """the head drags along the floor behind the hand, pulled like a heavy thing on a rope. height = of the head's centre, left out: it touches the floor"""
        s.tows.append((a, b, height, blend)); return s
    @property
    def used(s): return bool(s.k)

class Shield:
    """strapped to the left forearm: where the elbow is and where the shield faces, that is the whole arm"""
    def __init__(s): s.k = []; s.adds = {}; s.shift = 0.0
    def key(s, at, arm=None, face=None, tilt=0., rel=None, ease=None, v=None, hit=False, ring=None):
        """arm=(az, el) from the left shoulder to the elbow, face=(az, el) where the shield faces, tilt + = its top leans right.
        rel='chest': directions as seen from the chest, so the shield swings along when the body turns"""
        _values(arm=(arm, 'azimuth, elevation'), face=(face, 'azimuth, elevation')); C.mk(0, 0, ease, v, hit, ring)
        if rel not in (None, 'chest'): raise Mistake(f"rel is 'chest' or left out, not {rel!r}")
        s.k.append(dict(t=float(at), arm=arm, face=face, tilt=tilt, rel=rel, kw=dict(ease=ease, v=v, hit=hit, ring=ring))); return s
    def add(s, **f):
        """additive curves in degrees: az, el move the elbow, turn, bend, lean the shield"""
        for k, x in f.items():
            if k not in ('az', 'el', 'turn', 'bend', 'lean'): raise Mistake(f"shield.add knows az el turn bend lean, not '{k}'")
            s.adds.setdefault(k, []).append(x)
        return s
    @property
    def used(s): return bool(s.k)

class Hand:
    """finger presets over time: grip fist open relaxed cast splay flask"""
    def __init__(s, default): s.k = {}; s.default = default
    def key(s, at, pose, fade=8):
        if pose not in S.FPOSE: raise Mistake(f"no hand pose '{pose}', there are {' '.join(S.FPOSE)}")
        s.k[float(at)] = (pose, fade); return s
    def ev(s, q):
        ks = sorted(s.k.items()); w = {(ks[0][1][0] if ks else s.default): np.ones(len(q))}
        for t, (p, fd) in ks[1:]:
            u = smoothstep(q, t - fd, t); w = {k: v * (1 - u) for k, v in w.items()}; w[p] = w.get(p, 0) + u
        return w

class Clip:
    def __init__(c, who, name, pose=None):
        c.who, c.name, c.rig, c.A = who, name, R.Rig(who), S.Anatomy(R.Rig(who)); c.N = 60; c.loop = False; c.speed = 0.0; c.heading = None; c.glide = None; c.events = []; c.tmap = None
        c.pelvis = Channel(r=0, u=0, f=0, turn=0, bend=0, lean=0); c.chest = Channel(turn=0, bend=0, lean=0); c.head = Channel(turn=0, bend=0, lean=0); c.root = Channel(r=0, f=0)
        c.weapon = Grip('r'); c.left = Grip('l'); c.shield = Shield(); c.hafts = []; c.hand_r = Hand('grip'); c.hand_l = Hand('relaxed' if who == 'oswald' else 'fist')
        c.heel_l, c.heel_r = Track(0.), Track(0.); c.knee_l, c.knee_r = Track(0.), Track(0.); c.bank_l, c.bank_r = Track(0.), Track(0.); c.feet0 = {'l': (-.2, 0, 0), 'r': (.2, 0, 0)}; c.moves = {'l': [], 'r': []}
        c.uses = []; c.auto_drop = True; c.auto_heel = True; c.auto_floor = True; c.raised = np.zeros(1); c.weapon.edge_lead = 1.0 if who == 'knight' else 0.0; c.bal = None; c.post = []
        c.stance = pose; c.travel = (0., 0.); c.expect = ['idle', 'idle']; c.deps = set()

    # ---- length, stance, events
    def frames(c, n): """clip runs from frame 0 to n"""; c.N = int(round(n)); return c
    def loops(c, n, speed=0.0, heading=None):
        """seamless loop of n frames: all keys and steps repeat, a step may run across the end. For walking in place: speed = ground speed in m/s, heading = where he goes, 0 ahead, 90 right, -90 left, 180 back.
        Planted feet then move with the ground by themselves. When the legs come from a library walk both are taken from there"""
        c.N = int(round(n)); c.loop = True; c.speed = float(speed); c.heading = heading; return c
    @property
    def flow(c):
        """how far he gets per frame when he walks in place, metres (right, forward)"""
        h = (c.heading or 0.) * DEG; return np.array([math.sin(h), math.cos(h)]) * (c.speed / FPS if c.loop else 0.)
    def momentum(c, way):
        """he comes in running and the game lets that run die away by itself, on top of the root motion: way(frame) = metres forward so far, 0 at frame 0.
        Steps are given as he sees them when they land, afterwards the ground carries them back"""
        c.glide = way; return c
    def ground(c, q):
        """how far the ground has passed under him at frame q, metres (right, forward)"""
        g = c.flow * np.asarray(q, float)[..., None]
        if c.glide: g = g + np.asarray(c.glide(np.asarray(q, float)))[..., None] * np.array([0., 1.])
        return g
    def start(c, pose=None, at=0):
        """key the whole body in a pose (default: the character's stance)"""
        p = pose or c.stance; c._pose(p, at, (0, 0), None); c.feet0 = {s: tuple(p['feet'][s]) for s in 'lr'}; return c
    def finish(c, pose=None, at=None, travel=(0., 0.), ease='out', **late):
        """key the pose again at the end, moved by travel = (right, forward). late: frames each channel arrives earlier, e.g. pelvis=8, chest=4"""
        c.travel = tuple(map(float, travel)); c._pose(pose or c.stance, c.N if at is None else at, c.travel, ease, late); return c
    def _pose(c, p, at, tr, ease, early=None):
        e = lambda k: at - (early or {}).get(k, 0)
        for k in ('pelvis', 'chest', 'head'):
            v = dict(p[k])
            if k == 'pelvis': v['r'] = v.get('r', 0) + tr[0]; v['f'] = v.get('f', 0) + tr[1]
            getattr(c, k).key(e(k), ease=ease, v=0, **v)
        for k in ('weapon', 'left', 'shield'):
            if p.get(k):
                q = dict(p[k])
                if q.get('pos'): q['pos'] = (q['pos'][0] + tr[0], q['pos'][1], q['pos'][2] + tr[1])
                getattr(c, k).key(e(k), ease=ease, v=0, **q)
        for s in 'lr':
            if p.get('hands'): getattr(c, f'hand_{s}').key(at, p['hands'][s], 10)
            if p.get('knee'): getattr(c, f'knee_{s}').key(at, p['knee'][s], ease)
            if p.get('heel'): getattr(c, f'heel_{s}').key(at, p['heel'][s], ease)
    def between(c, start='idle', end='idle'):
        """which poses the checks expect at both ends. None = anything goes, e.g. between(end=None) for a death"""
        c.expect = [start, end]; return c
    def event(c, at, name, **data): c.events.append((float(at), name, data)); return c
    def strike(c, lock, on, off, kind=None, trail=None, whoosh=None):
        """the usual events of one blow: may turn until lock, whoosh, trail, damage window on..off"""
        d = {'k': kind} if kind else {}; tr = trail or (on - 2, off + 1); c.event(lock, 'track_off').event(on - 2 if whoosh is None else whoosh, 'whoosh', **d).event(tr[0], 'trail_on').event(on, 'hit_on', **d).event(off, 'hit_off').event(tr[1], 'trail_off'); return c
    def retime(c, *pairs):
        """play the authored frames on another clock: retime((0, 0), (18, 24), (30, 36)) = authored frame -> final frame"""
        c.tmap = np.array(sorted(pairs), float); return c

    # ---- feet
    def feet(c, l, r): c.feet0 = {'l': tuple(l), 'r': tuple(r)}; return c
    def step(c, side, a, b, to, turn=None, lift=.07, heel=None, land='heel', roll=5, peel=5, toe=14, sway=0.0, sound=True):
        """foot leaves the floor at frame a and is planted again at b. to = (right, forward) on the ground plan, turn = where the toes point.
        land: 'heel' strikes and rolls down, 'flat' stamps, 'ball' comes down on the ball. peel = frames the heel rises before a, by `heel` degrees (default: 38 forward, 14 backward), roll = frames to flatten after b"""
        _side(side); _span('a step', a, b); _values(to=(to, 'right, forward'))
        if land not in ('heel', 'flat', 'ball'): raise Mistake(f"land is 'heel', 'flat' or 'ball', not {land!r}")
        c.moves[side].append(dict(k='step', a=a, b=b, to=to, turn=turn, lift=lift, heel=heel, land=land, roll=roll, peel=peel, toe=toe, sway=sway))
        if sound: c.event(b, f'step_{side}')
        return c
    def slide(c, side, a, b, to, turn=None, heel=24, ease='io'):
        """the foot drags along the floor on its ball from frame a to b (a wanted slide, not counted as an error)"""
        _side(side); _span('a slide', a, b); _values(to=(to, 'right, forward')); c.moves[side].append(dict(k='slide', a=a, b=b, to=to, turn=turn, heel=heel)); return c
    def pivot(c, side, a, b, turn, heel=12):
        """turn on the ball of the foot"""
        _side(side); _span('a pivot', a, b); c.moves[side].append(dict(k='pivot', a=a, b=b, to=None, turn=turn, heel=heel)); return c
    def heel(c, side, at, deg, ease=None): _side(side); getattr(c, f'heel_{side}').key(at, deg, ease); return c
    def haft(c, a, b, at=-.17, blend=8, off=None):
        """the left hand holds the weapon from frame a to b, `at` metres from the right hand towards the head. blend = frames to get there, off = frames to let go. The fingers close and open by themselves.
        at may be a dict {frame: metres}: the hand slides along the haft"""
        _span('the grip on the haft', a, b); c.hafts.append((a, b, at, blend, blend if off is None else off)); return c
    def use(c, ctl, parts=None, w=None, steps=True):
        """lay library motion under the keys. parts: any of pelvis chest head legs arm_l arm_r fingers_l fingers_r root (default: everything that has no keys).
        w: weight, number or function of the frame. steps: add step_l / step_r events where its feet land"""
        c.uses.append((ctl, parts, w)); ctl.steps = steps; return c
    def balance(c, amount=.5, sigma=8): """lean the pelvis so that body and weapon together stay over the feet"""; c.bal = (amount, sigma); return c

    # ---- evaluation
    def _moves(c, s):
        """what one foot does, in order. In a loop also the cycles before and the one after"""
        mv = sorted(c.moves[s], key=lambda m: m['a']); return [dict(m, a=m['a'] + k * c.N, b=m['b'] + k * c.N) for k in (-2, -1, 0, 1) for m in mv] if c.loop else mv
    def _feet(c, q):
        """worked out on the ground he walks over, where a planted foot stands still, then seen from him"""
        out = {}
        for s in 'lr':
            p = np.array(c.feet0[s][:2], float); yaw = float(c.feet0[s][2]); n = len(q); B = np.tile(p, (n, 1)); Y = np.full(n, yaw); pit = np.zeros(n); y = np.zeros(n); air = np.zeros(n, bool); mv = np.zeros(n, bool); own = np.zeros(n, bool)
            for m in c._moves(s):
                a, b = m['a'], m['b']; to = np.array(m['to'], float) + c.ground(b) if m['to'] is not None else p; ty = yaw if m['turn'] is None else float(m['turn']); u = np.clip((q - a) / (b - a), 0, 1); i = q > a; on = (q > a) & (q < b)
                if m['k'] == 'step' and m['heel'] is None: dv = to - p; m = dict(m, heel=26 + 12 * float(np.clip((dv[0] * math.sin(yaw * DEG) + dv[1] * math.cos(yaw * DEG)) / .15, -1, 1)))
                if m['k'] == 'step':
                    e = u * u * u * (u * (6 * u - 15) + 10); e = .35 * smoothstep(u, 0, .97) + .65 * e; dv = to - p; side = np.array([dv[1], -dv[0]]) * m['sway'] / max(np.hypot(*dv), .05); B[i] = p + dv * e[i, None] + side * np.sin(np.pi * u[i, None]); Y[i] = yaw + (ty - yaw) * smoothstep(u[i], .05, .9)
                    pk = .42; h = np.where(u < pk, smoothstep(u / pk) ** .8, 1 - (np.maximum(u - pk, 0) / (1 - pk)) ** 2.2); y[on] = m['lift'] * h[on]; air |= on
                    ld = {'heel': -m['toe'], 'flat': 0., 'ball': 22.}[m['land']]; pe = (q > a - m['peel']) & (q <= a); pit[pe] = m['heel'] * smoothstep(q[pe], a - m['peel'], a) ** 1.4; own |= pe
                    x = u[on]; pit[on] = (m['heel'] + 6 * np.sin(np.pi * np.clip(x * 2, 0, 1))) * (1 - smoothstep(x, .2, .85)) + ld * smoothstep(x, .55, 1.); r = (q >= b) & (q < b + m['roll']); pit[r] = ld * (1 - np.clip((q[r] - b) / m['roll'], 0, 1)) ** 1.6; own |= on | r
                elif m['k'] == 'slide': e = smoothstep(u); B[i] = p + (to - p) * e[i, None]; Y[i] = yaw + (ty - yaw) * e[i]; mv |= on; k = np.sin(np.pi * np.clip((q - a + 4) / (b - a + 8), 0, 1)); pit = np.maximum(pit, m['heel'] * k)
                else: e = smoothstep(u); Y[i] = yaw + (ty - yaw) * e[i]; pit = np.maximum(pit, m['heel'] * np.sin(np.pi * u))
                p, yaw = to, ty
            kh = getattr(c, f'heel_{s}').eval(q, c.N if c.loop else None); pit = np.where(own, np.where(air | (pit < 0), pit, np.maximum(pit, kh)), np.maximum(pit, kh)); B = B - c.ground(q); ball = np.stack([-B[:, 0], np.zeros(n), B[:, 1]], 1)
            out[s] = dict(ball=ball, yaw=Y * DEG, pitch=pit * DEG, y=y, bank=getattr(c, f'bank_{s}').eval(q) * DEG, air=air, slide=mv, end=(p[0], p[1], yaw))
        return out

    def solve(c):
        """channels -> skeleton. When he kneels or lies, the armour must rest on the floor, not in it: then hips, feet and helmet are corrected and it is done again"""
        n = c.N + 1; c.raised = np.zeros(n); c.rest = dict(l=np.zeros(n), r=np.zeros(n), knee_l=np.zeros(n), knee_r=np.zeros(n), head=np.zeros((n, 3))); c._solve()
        for k in range(7 if c.auto_floor else 0):
            if k == 6 or not c._rest(): break
            c._solve(arms=False)
        else: k = 0
        if k: c._solve()
        for f in c.post: f(c)
        return c
    def _rest(c, deep=.008):
        """how far trunk, thighs, knees, feet and helmet are in the floor -> corrections for the next pass. False if there is nothing left to do"""
        r = c.rig; n = c.N + 1; low = lambda *b: c.P[:, [r.ix[x] for x in b], 1].min(1); on = np.minimum(low('pelvis') - .1, low('calf_l', 'calf_r')) < .4
        if not on.any(): return False
        _need(R.armour_file(c.who)); nm, X, own = R.plates(r, c.D[on], c.P[on]); again = False
        if not nm: return False
        def need(test):
            k = np.isin(own, [i for i, b in enumerate(nm) if test(b)]); o = np.zeros(n); o[on] = np.maximum(0, -deep - X[:, k, 1].min(1)); return o
        d = need(lambda b: b[:-2] == 'pauldron' or b in ('pelvis', 'spine_01', 'spine_02', 'spine_03'))
        lies = 1 - smoothstep(c.P[:, r.ix['pelvis'], 1] - c.raised, .38, .52)
        for s in 'lr':                                                                                    # knees: kneeling lifts the hips. When he lies, the knee falls to the side, and if that is not enough the whole leg comes up
            H, K, F = (c.P[:, r.ix[f'{b}_{s}']] for b in ('thigh', 'calf', 'foot')); k = need(lambda b: b in (f'thigh_{s}', f'poleyn_{s}')); d = np.maximum(d, k * (1 - lies)); k = k * lies
            if k.max() > .004: t, lack = S.swing(H, F, K, K[:, 1] + k); c.rest['knee_' + s] = c.rest['knee_' + s] + C.smooth(t * (k > 0), 2.5, c.loop); d = np.maximum(d, lack); c.rest[s] = c.rest[s] + C.envelope(lack, 2, 3., c.loop); again = True
        if d.max() > .004: c.raised = c.raised + C.envelope(d, 2, 3., c.loop); again = True
        for s in 'lr':
            d = need(lambda b: b in (f'foot_{s}', f'ball_{s}'))
            if d.max() > .01: c.rest[s] = c.rest[s] + C.envelope(d, 2, 2.5, c.loop); again = True
        pts, at, _ = R.armour(c.who)['head']; i = r.ix['head']; v, m = S.lay(c.D[:, i], c.P[:, i], pts - at, deep)
        if m > .01: c.rest['head'] = c.rest['head'] + C.smooth(v, 2., c.loop); again = True
        return again
    def _solve(c, arms=True):
        A, rig = c.A, c.rig; n = c.N + 1; out = np.arange(n, dtype=float); q = np.interp(out, c.tmap[:, 1], c.tmap[:, 0]) if c.tmap is not None else out; c.q = q; lp = c.N if c.loop else None; L = c.loop
        inv = (lambda t: float(np.interp(t, c.tmap[:, 0], c.tmap[:, 1]))) if c.tmap is not None else float; c.ev = sorted(((t % c.N if L else inv(t), nm, d) for t, nm, d in c.events), key=lambda e: e[0])
        # library underlay: (controls resampled to our frames, parts, weight)
        uses = []
        for ctl, parts, w in c.uses:
            steps = getattr(ctl, 'steps', True); ctl = ctl.fit(n, L); parts = parts or [p for p, ch in (('pelvis', c.pelvis), ('chest', c.chest), ('head', c.head)) if not ch.used] + ([] if c.moves['l'] or c.moves['r'] else ['legs']) + (['arm_l', 'fingers_l'] if not (c.left.used or c.shield.used) else []) + (['arm_r', 'fingers_r'] if not c.weapon.used else [])
            w = np.ones(n) if w is None else np.asarray(w(q), float) if callable(w) else np.full(n, float(w)); uses.append((ctl, set(parts), w))
            if 'legs' in parts and L and not c.speed: c.speed, c.heading = ctl.speed, ctl.heading if c.heading is None else c.heading
            if 'legs' in parts and steps:
                for sd in 'lr':
                    on = ~ctl.a[f'air_{sd}']; k = [i for i in range(1, n) if on[i] and not on[i - 1] and w[i] > .5] + ([0] if L and on[0] and not on[-2] else []); c.ev += [(float(i), f'step_{sd}', {}) for i in k if not L or i < c.N]
        c.ev.sort(key=lambda e: e[0])
        def under(part, mine, key, rot=True):
            """authored array mixed with the library's"""
            for ctl, parts, w in uses:
                if part in parts: lib_ = ctl.a[key]; mine = lib_ if mine is None else (R.rot_lerp(mine, lib_, w) if rot else mine + (lib_ - mine) * w[:, None])
            return mine
        # body
        pv = c.pelvis.ev(q, lp); Dp = orient(pv['turn'], pv['bend'], pv['lean']); Pp = rig.p('pelvis') + np.stack([-pv['r'], pv['u'], pv['f']], 1); Dp = under('pelvis', Dp, 'pelvis'); Pp = under('pelvis', Pp, 'pelvis_p', False)
        ch = c.chest.ev(q, lp); Dc = under('chest', orient(ch['turn'], ch['bend'], ch['lean']), 'chest'); hd = c.head.ev(q, lp); Dh = under('head', orient(hd['turn'], hd['bend'], hd['lean']), 'head')
        ft = c._feet(q); Pp = Pp + UP * c.raised[:, None]; Dh = R.rotexp(c.rest['head']) @ Dh if c.rest['head'].any() else Dh
        if c.bal: Pp = c._balanced(Pp, Dp, Dc, ft)
        # legs: heels rise when the leg runs out, then the pelvis comes down
        legs = {}; hipoff = {s: A.leg[s]['H'] - rig.p('pelvis') for s in 'lr'}; libfeet = [(ctl, w) for ctl, parts, w in uses if 'legs' in parts]; drop = np.zeros(n)
        for s in 'lr':
            f = ft[s]; kn = getattr(c, f'knee_{s}').eval(q, lp) * DEG * (1 if s == 'l' else -1); f['pole'] = ap(R.ry(-f['yaw'] + kn), np.broadcast_to(FWD, (n, 3))) * .75 + ap(Dp, FWD * [1, 0, 1]) * .25; f['auto'] = np.zeros(n)
            if c.auto_heel and not libfeet:
                H = Pp + ap(Dp, hipoff[s]); th = S.auto_heel(A, s, H, f['ball'], f['yaw'], f['bank'], f['pole'], ~f['air']); th = C.envelope(th, 2, 2.2, L); th = np.minimum(th, 60 * DEG); f['auto'] = th; f['pitch'] = np.where(f['air'] | (f['pitch'] < -.01), f['pitch'], np.maximum(f['pitch'], th))
                hangs = C.envelope(S.auto_heel(A, s, H, f['ball'], f['yaw'], f['bank'], f['pole'], f['air'], 1.2, 16, f['y']), 1, 2.4, L) if f['air'].any() else th * 0
                for m in c._moves(s):                                                    # the automatic lift hands over to the step without a jump, a foot in the air hangs from the shin
                    if m['k'] != 'step': continue
                    i = (q > m['a']) & (q < m['b']); e = th[np.argmin(np.abs(q - (m['a'] % c.N if L else m['a'])))]; u = (q[i] - m['a']) / (m['b'] - m['a']); pt = f['pitch'][i]; pt = pt + np.maximum(0, e - pt) * (1 - smoothstep(u, .2, .85)); f['pitch'][i] = pt + np.maximum(0, hangs[i] - pt) * smoothstep(u, 0, .45) * (1 - smoothstep(u, .55, .97))
            f['ank'], f['D'], f['toe'] = S.foot_pose(A, s, f['ball'], f['yaw'], f['pitch'], f['bank'], f['y'])
            for ctl, w in libfeet: f['ank'] = f['ank'] + (ctl.a[f'ank_{s}'] - f['ank']) * w[:, None]; f['D'] = R.rot_lerp(f['D'], ctl.a[f'foot_{s}'], w); f['toe'] = R.rot_lerp(f['toe'], ctl.a[f'toe_{s}'], w); f['pole'] = f['pole'] + (ctl.a[f'pole_{s}'] - f['pole']) * w[:, None]; f['air'] = np.where(w > .5, ctl.a[f'air_{s}'], f['air'])
            if c.auto_heel and libfeet:
                m = A.leg[s]['B'] - A.leg[s]['A']; th = C.envelope(S.ease_heel(A, s, Pp + ap(Dp, hipoff[s]), f['ank'], f['D'], unit(f['pole'])), 2, 2.2, L); ball = f['ank'] + ap(f['D'], m); f['D'] = f['D'] @ R.rx(th); f['ank'] = ball - ap(f['D'], m); f['auto'] = th
            f['ank'] = f['ank'] + UP * c.rest[s][:, None]
            if c.rest['knee_' + s].any(): m = R.axis_rot(f['ank'] - Pp - ap(Dp, hipoff[s]), c.rest['knee_' + s]); f['D'], f['toe'], f['pole'] = m @ f['D'], m @ f['toe'], ap(m, unit(f['pole']))      # lying on the side of the knee: shin and foot turn along
            f['toe'] = S.toes_up(A, s, f['ank'], f['D'], f['toe'], L); H = Pp + ap(Dp, hipoff[s]); d = f['ank'] - H; hz = np.hypot(d[:, 0], d[:, 2]); mx = A.total(s) * .9975; drop = np.maximum(drop, (-d[:, 1]) - np.sqrt(np.maximum(mx * mx - hz * hz, .04)))
        c.drop = C.envelope(np.maximum(drop, 0), 2, 3.0, L) if c.auto_drop else np.zeros(n); Pp = Pp - UP * c.drop[:, None]
        D = {'root': np.broadcast_to(np.eye(3), (n, 3, 3)), 'pelvis': Dp}; c.leg_miss = {}
        for s in 'lr': f = ft[s]; H = Pp + ap(Dp, hipoff[s]); D[f'thigh_{s}'], D[f'calf_{s}'], _, an, miss = S.leg(A, s, H, f['ank'], unit(f['pole'])); D[f'foot_{s}'], D[f'ball_{s}'] = f['D'], f['toe']; c.leg_miss[s] = miss
        rel = R.rotvec(T(Dp) @ Dc)
        for b, k in (('spine_01', .34), ('spine_02', .68)): D[b] = under('chest', Dp @ R.rotexp(rel * k), b) if any('chest' in p and 'pelvis' in p and b in ctl.a for ctl, p, _ in uses) else Dp @ R.rotexp(rel * k)
        D['spine_03'] = Dc; D['neck_01'] = R.rot_lerp(Dc, Dh, np.full(n, .45)); D['head'] = Dh
        P1 = Pp + ap(Dp, rig.p('spine_01') - rig.p('pelvis')); P2 = P1 + ap(D['spine_01'], rig.p('spine_02') - rig.p('spine_01')); Pc = P2 + ap(D['spine_02'], rig.p('spine_03') - rig.p('spine_02'))
        c.Dc, c.Pc = Dc, Pc; arms = c._arms(q, n, L, Dc, Pc, uses) if arms else c.arms            # hips that only come up leave the arms as they are
        for s in 'lr':
            a = arms[s]
            for b in ('clavicle', 'upperarm', 'lowerarm', 'hand'): D[f'{b}_{s}'] = a[b]
            D[f'weapon_{s}'] = a['socket'] if s == 'r' else a['hand']
            mx = getattr(c, f'hand_{s}').ev(q)
            if s == 'l' and c.hafts and getattr(c, 'haft_w', None) is not None: g = smoothstep(c.haft_w, .55, .97); mx = {k: v * (1 - g) for k, v in mx.items()}; mx['grip'] = mx.get('grip', 0) + g       # closes round the haft by itself
            fg = S.fingers(A, s, mx)
            for ctl, parts, w in uses:
                if f'fingers_{s}' in parts: fg = {b: R.rot_lerp(x, ctl.a[b], w) for b, x in fg.items()}
            for b, x in fg.items(): D[b] = a['hand'] @ x
        # root motion
        rt = np.stack([-c.root.ev(q, lp)['r'], np.zeros(n), c.root.ev(q, lp)['f']], 1) if c.root.used else c._auto_root(Pp)
        for ctl, parts, w in uses:
            if 'root' in parts: rt = ctl.a['root']
        c.ft, c.arms = ft, arms; c.D, c.P = rig.fk(D, Pp, rt); c.root_p = rt

    def _auto_root(c, Pp):
        """the root glides under the pelvis: same start, same end, no wobble"""
        n = len(Pp); tr = np.array([-c.travel[0], 0, c.travel[1]]);
        if c.loop or norm(tr) < 1e-4: return np.zeros((n, 3))
        p = (Pp - Pp[0]) * [1, 0, 1]; x = p @ unit(tr) / norm(tr); x = np.clip(np.maximum.accumulate(C.smooth(x, 3.5)), 0, None); x = (x - x[0]) / max(x[-1] - x[0], 1e-6) if x[-1] > .2 else smoothstep(np.linspace(0, 1, n)); return tr * x[:, None]

    def _balanced(c, Pp, Dp, Dc, ft):
        k, sg = c.bal; sup = (ft['l']['ball'] + ft['r']['ball']) / 2; rel = c.A.neck - c.rig.p('pelvis'); w = .55 * ap(Dc, rel * [1, 1, 1]); est = Pp + w * .6; off = (est - sup) * [1, 0, 1]; off = off - off[0]; return Pp - C.smooth(off, sg, c.loop) * k

    # ---- arms
    def _grip_path(c, g, q, n, L, V, Dc):
        """keys of a hand -> grip position, long axis and knuckle direction per frame"""
        lp = c.N if L else None; at = lambda X, t: X[int(np.clip(np.searchsorted(q, t), 0, n - 1))] if t <= q[-1] else X[-1]; lin = lambda X, t: np.array([np.interp(t, q, X[:, i]) for i in range(3)]); arm, dist, bl, hd = RotTrack(), Track(), RotTrack(), RotTrack(); full = c.reach[g.side]; relaxed = Track(1.0)
        for k in sorted(g.k, key=lambda k: k['t']):
            t, kw = k['t'], k['kw']; M = at(Dc, t) if k['rel'] == 'chest' else np.eye(3); w = lambda a: M @ direction(*a)
            if k['arm'] is not None: arm.key(t, direction(*k['arm'][:2]), **kw); dist.key(t, k['arm'][2] * full, **kw)
            elif k['pos'] is not None: d = vec(k['pos']) - lin(V, t); arm.key(t, d, **kw); dist.key(t, norm(d), **kw)
            if k['blade'] is not None: bl.key(t, w(k['blade']), None if k['edge'] is None else w(k['edge']), **kw)
            if k['fingers'] is not None:
                x = unit(w(k['fingers'])); pm = w(k['palm']) if k['palm'] is not None else M @ np.array([-g_out(g.side) * 1., -.2, 0]); hd.key(t, cross(pm, x) * (1 if g.side == 'l' else -1), x, **kw); relaxed.key(t, 0., 'io')
            elif g.side == 'l' and k['blade'] is None and (k['arm'] is not None or k['pos'] is not None): relaxed.key(t, 1., 'io')
        for tr in (arm, dist): tr.shift = g.lag_arm
        bl.shift = g.lag_blade; F = arm.eval(q, lp)[:, :, 1]; rh = dist.eval(q, lp); ex = lambda k: sum((f(q) if callable(f) else np.asarray(f)) for f in g.adds.get(k, [])) if k in g.adds else None
        wob = c._wobble; F = wob(F, ex('az'), ex('el')); rh = rh + (ex('reach') if 'reach' in g.adds else 0)
        if g.springs.get('arm'): v = spring(F * rh[:, None], *g.springs['arm'], loop=L); rh = norm(v); F = unit(v)
        pos = V + F * rh[:, None]
        y = x = None
        if bl.keys:
            B = bl.eval(q, lp)
            if g.springs.get('blade'): B = C.spring_rot(B, *g.springs['blade'], loop=L)
            y = wob(B[:, :, 1], ex('baz'), ex('bel')); x = B[:, :, 0] if any(k['edge'] is not None for k in g.k) else None
        return pos, y, x, (hd.eval(q, lp) if hd.keys else None), relaxed.eval(q, lp)

    def _wobble(c, d, az, el):
        """directions turned by small angles: az to the right, el up"""
        if az is None and el is None: return d
        n = len(d); az = np.zeros(n) if az is None else az; el = np.zeros(n) if el is None else el; up = np.broadcast_to(UP, d.shape); ax = unit(cross(up, d) + [1e-6, 0, 0]); return ap(R.axis_rot(up, -az * DEG) @ R.axis_rot(ax, -el * DEG), d)

    def low(c, s):
        """how far the weapon's head reaches below its centre (mace) or tip (sword) when it points down, s = sine of that angle. The mace: flanges and the long spike"""
        s = np.clip(np.asarray(s, float), 0, 1)
        if c.who == 'knight': return s * 0 + .02
        return (HEAD[:, 0] * s[..., None] + HEAD[:, 1] * np.sqrt(1 - s * s)[..., None]).max(-1)
    def gap(c): """height of the lowest point of the weapon's head over the floor, (n,)"""; tip, grip = c.tip_path(); return tip[:, 1] - c.low((grip[:, 1] - tip[:, 1]) / c.tip)

    def _constrain(c, g, q, n, pos, y):
        """floor, pinned head, towed head"""
        Lt = c.tip; sink = np.broadcast_to(np.asarray(g.sink(q) if callable(g.sink) else g.sink, float), (n,)); fr = lambda a: int(np.clip(np.searchsorted(q, a - 1e-6), 0, n - 1))
        def steep(h, sk):
            """sine of the angle at which the head just touches the floor from grip height h"""
            s = np.clip(h / Lt, -.99, .99)
            for _ in range(7): s = np.clip((h + sk - c.low(s)) / Lt, -.99, .99)
            return s
        def lift(pos, y):
            need = -steep(pos[:, 1], sink); bad = y[:, 1] < need; h = unit(y * [1, 0, 1] + [0, 0, 1e-6]); return np.where(bad[:, None], h * np.sqrt(1 - need * need)[:, None] + UP * need[:, None], y)
        pos = c._over(pos); y = lift(pos, y)
        for a, b, h, bl in g.tows:
            i0, i1 = fr(a), fr(b); p = pos[i0] + y[i0] * Lt; w = smoothstep(q, a - 1e-3, a + bl) * (1 - smoothstep(q, b, b + bl)); yy = y.copy()
            for i in range(i0, min(n, fr(b + bl) + 1)):
                g3 = pos[i]; s = float(steep(g3[1:2], sink[i:i + 1])[0]) if h is None else float(np.clip((g3[1] - h) / Lt, -1, 1)); d = (p - g3) * [1, 0, 1]; p = g3 + unit(d) * Lt * math.sqrt(1 - s * s) - UP * Lt * s; yy[i] = unit(p - g3)
            y = unit(y + (yy - y) * w[:, None])
        for a, b, bl, tip in g.pins:
            i0 = fr(a); w = np.where(q < a, 0, 1 - smoothstep(q, b, b + bl)) if bl else ((q >= a) & (q <= b)).astype(float); P0, y0 = pos[i0], y[i0]
            if tip: t0 = P0 + y0 * Lt; yy = unit(t0 - pos); pp = t0 - yy * Lt
            else: yy, pp = np.broadcast_to(y0, y.shape), np.broadcast_to(P0, pos.shape)
            pos = pos + (pp - pos) * w[:, None]; y = unit(y + (yy - y) * w[:, None])
        return pos, lift(pos, y)

    def _over(c, pos, least=.05):
        """a hand lies on the floor, not in it"""
        d = least - pos[:, 1]; return pos + UP * C.envelope(np.maximum(d, 0), 1, 1.5, c.loop)[:, None] if c.auto_floor and d.max() > .003 else pos
    def _arms(c, q, n, L, Dc, Pc, uses):
        A = c.A; V = {s: S.shoulder(A, s, Dc, Pc, Dc)[1] for s in 'lr'}; c.V = V; out = {}; g = c.weapon; out_ = np.arange(n); lp = c.N if L else None; c.reach = {s: A.arm[s]['a'] + A.arm[s]['b'] + .085 for s in 'lr'}
        c.tip = {'knight': .92, 'oswald': 1.15}[c.who]
        libarm = lambda s: [(ctl, w) for ctl, p, w in uses if f'arm_{s}' in p]
        if g.used:
            pos, y, x, *_ = c._grip_path(g, q, n, L, V['r'], Dc)
            if y is None: raise Mistake('the weapon has arm keys but no blade keys')
            pos, y = c._constrain(g, q, n, pos, y); sw = g.sw.eval(q, lp); a = S.arm(A, 'r', Dc, Pc, pos, y, x, sw, L); c.edge_err = np.zeros(n)
            if x is None and g.edge_lead:                                                                # cutting edge follows the tip while it is fast
                tip = a['pos'] + a['axis'] * c.tip; v = np.gradient(tip, axis=0) * FPS; sp = norm(v); w = smoothstep(sp, 7, 14) * g.edge_lead; w = C.smooth(w, 1.0, L); ends = 1. if L else smoothstep(out_, 0, 9) * (1 - smoothstep(out_, n - 10, n - 1)); vy = unit(v - a['axis'] * dot(v, a['axis'])[:, None] + 1e-9); X0 = a['edge']; ang = np.arctan2(dot(cross(X0, vy), a['axis']), dot(X0, vy)); i = 0
                while i < n:                                                                             # one side of the blade per swing: the one closer to a natural hand
                    if w[i] < .05: i += 1; continue
                    j = i
                    while j < n and w[j] >= .05: j += 1
                    if (w[i:j] * np.cos(ang[i:j])).sum() < 0: ang[i:j] += np.pi
                    i = j
                ang = (ang + np.pi) % (2 * np.pi) - np.pi; ang = S.roll_towards(A, 'r', a, C.smooth(np.clip(ang, -1.5, 1.5) * w, 1.2, L), L) * ends; X = ap(R.axis_rot(a['axis'], ang), X0); a = S.arm(A, 'r', Dc, Pc, pos, y, X, sw, L)
            out['r'] = a; c.want = (pos, y)
        # left side
        if c.shield.used:
            k_ = c.shield; po, fa = RotTrack(), RotTrack()
            for k in sorted(k_.k, key=lambda k: k['t']):
                t, kw = k['t'], k['kw']; i = int(np.clip(np.searchsorted(q, t), 0, n - 1)); M = Dc[i] if k['rel'] == 'chest' else np.eye(3)
                if k['arm'] is not None: po.key(t, M @ direction(*k['arm'][:2]), **kw)
                if k['face'] is not None: z = M @ direction(*k['face']); u = UP if abs(z[1]) < .93 else FWD * -np.sign(z[1]); fa.key(t, z, R.axis_rot(z, k['tilt'] * DEG) @ unit(u - z * dot(u, z)), **kw)
            po.shift = fa.shift = k_.shift; ex = lambda k: np.zeros(n) + (sum(f(q) for f in k_.adds[k]) if k in k_.adds else 0.0); F = fa.eval(q, lp); d = c._wobble(po.eval(q, lp)[:, :, 1], ex('az'), ex('el'))
            z, u = F[:, :, 1], F[:, :, 0]; M = orient(ex('turn'), ex('bend'), ex('lean')) if k_.adds else np.eye(3); z, u = ap(M, z), ap(M, u); out['l'] = S.shield_arm(A, 'l', Dc, Pc, d, z, u, loop=L)
            if c.auto_floor:                                                                             # elbow and shield lie on the floor, not in it
                k_ = A.arm['l']; e = np.clip((S.ELBOW_UP - out['l']['shoulder'][:, 1]) / k_['a'], -1, .5); hz = unit(d * [1, 0, 1] + 1e-9); low = C.envelope(np.maximum(e - d[:, 1], 0), 1, 1.5, L); e = d[:, 1] + low; d = np.where((low > 1e-3)[:, None], hz * np.sqrt(np.maximum(0, 1 - e * e))[:, None] + UP * e[:, None], d); out['l'] = S.shield_arm(A, 'l', Dc, Pc, d, z, u, loop=L) if low.max() > 1e-3 else out['l']
                v = S.lay_shield(A, out['l'], L)
                if v is not None: out['l'] = S.shield_arm(A, 'l', Dc, Pc, d, ap(v, z), ap(v, u), loop=L)
        else:
            free = None; g = c.left
            if g.used:
                pos, _, _, hF, rel = c._grip_path(g, q, n, L, V['l'], Dc); pos = c._over(pos); sw = g.sw.eval(q, lp); free = S.hang(A, 'l', Dc, Pc, pos, sw, L)
                if hF is not None: o = S.arm(A, 'l', Dc, Pc, pos, hF[:, :, 1], hF[:, :, 0], sw, L); free = S.blend_arm(A, 'l', Dc, Pc, o, free, C.smooth(rel, 1.5, L), L)
            if c.hafts and 'r' in out:
                a = out['r']; w = np.zeros(n); at = np.zeros(n)
                for f0, f1, of, bi, bo in c.hafts: u = smoothstep(q, f0 - bi, f0) * (1 - smoothstep(q, f1, f1 + bo)) if f1 < c.N else smoothstep(q, f0 - bi, f0) if f0 > 0 else np.ones(n); at = np.where((u > w) | (w == 0), _slide(of, q), at); w = np.maximum(w, u)
                pt = a['pos'] + a['axis'] * at[:, None]; h = S.arm(A, 'l', Dc, Pc, pt, a['axis'], None, g.sw.eval(q, lp), L, pref=(.55, -.80, -.05)); c.haft_w = w; out['l'] = h if free is None or w.min() > .999 else S.blend_arm(A, 'l', Dc, Pc, h, free, 1 - w, L)
            elif free is not None: out['l'] = free
        for s in 'lr':                                                                                    # library arms ride on our chest
            for ctl, w in libarm(s):
                o = dict(clavicle=Dc @ ctl.a[f'clav_{s}'], wrist=Pc + ap(Dc, ctl.a[f'wrist_{s}']), hand=Dc @ ctl.a[f'hand_{s}'], pole=ap(Dc, ctl.a[f'elbow_{s}'])); o = c._lib_arm(s, o, q, L, Dc, Pc); out[s] = o if s not in out else S.blend_arm(A, s, Dc, Pc, out[s], o, w, L)
            if s not in out: out[s] = S.hang(A, s, Dc, Pc, V[s] + ap(Dc, unit([(.32 if s == 'l' else -.32), -1, .12])) * c.reach[s] * .93, 0., L)
        return out

    def _lib_arm(c, s, o, q, L, Dc, Pc):
        """an arm of the library, with hand, elbow, weapon and shield kept out of the floor"""
        A = c.A; go = lambda o: S.compose(A, s, Dc, Pc, o['clavicle'], o['wrist'], o['hand'], o['pole']); a = go(o)
        if not c.auto_floor or min(a['wrist'][:, 1].min(), a['elbow'][:, 1].min()) > .75: return a
        o = S.off_floor(A, s, Dc, Pc, o, a, L); a = go(o); g = c.weapon
        if s == 'r' and not g.used:                                                                       # the weapon would go through the floor: turn the hand
            pos, y = c._constrain(g, q, len(Pc), a['pos'], a['axis']); k = np.degrees(np.arccos(np.clip(dot(y, a['axis']), -1, 1)))
            if k.max() > 2: a = S.blend_arm(A, s, Dc, Pc, a, S.arm(A, s, Dc, Pc, pos, y, None, 0., L), C.envelope(smoothstep(k, 1, 10), 3, 3., L), L)
        if s == 'l' and c.who == 'knight':
            v = S.lay_shield(A, a, L)
            if v is not None: a = go(dict(o, wrist=a['elbow'] + ap(v, a['wrist'] - a['elbow']), hand=v @ a['hand']))
        return a

    # ---- results
    def bone(c, b): return c.P[:, c.rig.ix[b]]
    def tip_path(c):
        """weapon tip (sword) or head centre (mace) and grip in clip space, (n,3) each"""
        i = c.rig.ix['weapon_r']; y = (c.D[:, i] @ c.rig.Rr[i])[:, :, 1]; return c.P[:, i] + y * c.tip, c.P[:, i]
    @property
    def duration(c): return c.N / FPS
    def frame_of(c, name):
        """frame of the first event with this name, also 'hit_on+3'"""
        import re; m = re.fullmatch(r'([a-z_]+)([+-][0-9.]+)?', name); t = [t for t, n, _ in c.ev if m and n == m[1]]
        if not t: raise Mistake(f"{c.who}/{c.name} has no event '{m[1] if m else name}', only {' '.join(dict.fromkeys(n for _, n, _ in c.ev)) or 'none at all'}")
        return t[0] + float(m[2] or 0)
    def pose_at(c, t):
        """the pose at frame t in the same words as a stance, seen from where the root is then. Use it to start a follow-up clip"""
        i = int(np.clip(round(t), 0, c.N)); r0 = c.root_p[i]; D, P = c.D[i], c.P[i]; ix = c.rig.ix; an = lambda M: dict(zip(('turn', 'bend', 'lean'), (round(float(x), 2) for x in angles(M)))); pp = P[ix['pelvis']] - c.rig.p('pelvis') - r0
        o = dict(pelvis=dict(r=round(float(-pp[0]), 4), u=round(float(pp[1]), 4), f=round(float(pp[2]), 4), **an(D[ix['pelvis']])), chest=an(D[ix['spine_03']]), head=an(D[ix['head']]), feet={})
        for s in 'lr': f = c.ft[s]; b = f['ball'][i] - r0; o['feet'][s] = (round(float(-b[0]), 4), round(float(b[2]), 4), round(float(f['yaw'][i] / DEG), 2))
        a = c.arms['r']; v = a['pos'][i] - c.V['r'][i]; o['weapon'] = dict(arm=(*(round(float(x), 2) for x in azel(v)), round(float(norm(v) / c.reach['r']), 4)), blade=tuple(round(float(x), 2) for x in azel(a['axis'][i])))
        if c.shield.used: a = c.arms['l']; v = a['elbow'][i] - a['shoulder'][i]; Rw = a['lowerarm'][i] @ c.rig.Rr[ix['shield_l']]; z, y = Rw[:, 2], Rw[:, 1]; u = unit(UP - z * z[1]); tl = math.degrees(math.atan2(dot(cross(u, y), z), dot(u, y))); o['shield'] = dict(arm=tuple(round(float(x), 2) for x in azel(v)), face=tuple(round(float(x), 2) for x in azel(z)), tilt=round(tl, 2))
        else: a = c.arms['l']; v = a['pos'][i] - c.V['l'][i]; o['left'] = dict(arm=(*(round(float(x), 2) for x in azel(v)), round(float(norm(v) / c.reach['l']), 4)))
        o['hands'] = {s: max(getattr(c, f'hand_{s}').ev(np.array([c.q[i]])).items(), key=lambda kv: kv[1][0])[0] for s in 'lr'}; return o

def g_out(side): return -1 if side == 'r' else 1
def _slide(at, q):
    if not isinstance(at, dict): return np.full(len(q), float(at))
    t = Track()
    for k, v in at.items(): t.key(k, v, 'io')
    return t.eval(q)
def mix_pose(a, b, w):
    """pose between two stances, 0 = a"""
    m = lambda x, y: {k: m(x[k], y[k]) if k in y else x[k] for k in x} if isinstance(x, dict) else tuple(m(p, q) for p, q in zip(x, y)) if isinstance(x, tuple) else x + (y - x) * w if isinstance(x, (int, float)) else (x if w < .5 else y); return m(a, b)
def mirror_pose(p):
    """left and right swapped (body and feet only, weapon hands stay where they are)"""
    q = {k: ({**v, **{n: -v[n] for n in ('r', 'turn', 'lean') if n in v}} if k in ('pelvis', 'chest', 'head') else v) for k, v in p.items()}; q['feet'] = {s: (-p['feet'][o][0], p['feet'][o][1], -p['feet'][o][2]) for s, o in (('l', 'r'), ('r', 'l'))}; return q

# ------------------------------------------------------------------------------------------------------------ loading clips
def clip_dir(who): return os.path.join(ROOT, 'art/anim', who)
_built = {}; _open = []                                                                # _open: dependency sets of the clips being built right now
def _need(*paths):
    for s in _open: s.update(paths)
def _module(path):
    _need(path)
    d = os.path.dirname(path)
    for p in (d, R.HERE):
        if p not in sys.path: sys.path.insert(0, p)
    nm = 'clipfile_' + os.path.basename(path)[:-3]; spec = importlib.util.spec_from_file_location(nm, path); m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m); return m
def stance_of(who):
    f = os.path.join(clip_dir(who), '_stance.py'); return _module(f).STANCE if os.path.exists(f) else None
def build(who, name, solve=True):
    """load art/anim/<who>/<name>.py, run it, solve it"""
    if (who, name) in _built: c = _built[who, name]; _need(*c.deps); return c
    f = os.path.join(clip_dir(who), name + '.py')
    if not os.path.exists(f): raise NoClip(f'there is no {who}/{name}, only ' + ' '.join(clips(who)))
    if any(getattr(s, 'clip', None) == (who, name) for s in _open): raise RecursionError(f'{who}/{name} needs itself')
    d = _Deps(); d.clip = (who, name); _open.append(d)
    try:
        c = Clip(who, name, stance_of(who)); _module(f).clip(c); art = os.path.join(ROOT, 'art/anim')
        _need(*[m.__file__ for m in list(sys.modules.values()) if (getattr(m, '__file__', None) or '').startswith(art)])
        if solve: c.solve()
    finally: _open.remove(d)
    c.deps = set(d); _need(*d); _built[who, name] = c; return c
class _Deps(set): pass
def clips(who): """the clip files of a character, examples and helpers left out"""; return sorted(f[:-3] for f in os.listdir(clip_dir(who)) if f.endswith('.py') and not f.startswith('_'))
def pose_of(who, name, frame):
    """pose of another authored clip at a frame (number or event name), as a start pose for a follow-up"""
    c = build(who, name)
    if isinstance(frame, str): frame = c.frame_of(frame)
    return c.pose_at(frame)
def lib(who, name, **k):
    """motion from the CC0 library as controls (see library.py)"""
    import library; _need(os.path.join(library.DIR, name + '.glb')); return library.load(who, name, **k)
