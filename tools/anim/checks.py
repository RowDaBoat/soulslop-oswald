"""Does it look heavy, and is it physically and anatomically possible? As numbers. Used by  anim check, see README.md

Every finding is (severity, frame, text): 2 = wrong, fix it. 1 = look at it. Facts are measurements without a verdict.
All speeds and lengths at human scale (Oswald is shown twice as large).
"""
import os
import numpy as np
import rig as R, curves as C, solve as S, draw as G
from rig import unit, norm, dot, cross, ap, T, FPS
from motion import angles, build, Clip, stance_of, NoClip
MAIN = ['pelvis', 'spine_01', 'spine_02', 'spine_03', 'neck_01', 'head'] + [f'{b}_{s}' for s in 'lr' for b in ('clavicle', 'upperarm', 'lowerarm', 'hand', 'thigh', 'calf', 'foot')]
LIMITS = {  # name: (low, high) in degrees. A bit inside is a warning, clearly outside an error
    'elbow bend': (3, 148), 'forearm twist': (-82, 88), 'wrist flex': (-60, 66), 'wrist to the little finger': (-28, 50), 'upper arm twist': (-95, 82),
    'knee bend': (1.5, 145), 'hip flex': (-30, 122), 'hip spread': (-32, 55), 'ankle': (-64, 40), 'knee against toes': (-42, 42),
    'spine turn': (-52, 52), 'spine bend': (-30, 78), 'spine lean': (-36, 36), 'neck turn': (-76, 76), 'neck bend': (-58, 58), 'neck lean': (-38, 38)}

def runs(mask, gap=1):
    """[(first, last)] of the true stretches"""
    i = np.nonzero(mask)[0]
    if not len(i): return []
    cut = np.nonzero(np.diff(i) > gap)[0]; return list(zip(i[np.r_[0, cut + 1]], i[np.r_[cut, len(i) - 1]]))
def span(a, b): return f'{a}' if a == b else f'{a}-{b}'
def segseg(p1, q1, p2, q2):
    """closest distance between segments (n,3) and where on the first one (0..1)"""
    d1, d2, r = q1 - p1, q2 - p2, p1 - p2; a, e, f, c, b = dot(d1, d1) + 1e-12, dot(d2, d2) + 1e-12, dot(d2, r), dot(d1, r), dot(d1, d2); den = a * e - b * b; s = np.where(den > 1e-9, np.clip((b * f - c * e) / np.maximum(den, 1e-9), 0, 1), 0.); t = (b * s + f) / e; s = np.where(t < 0, np.clip(-c / a, 0, 1), np.where(t > 1, np.clip((b - c) / a, 0, 1), s)); t = np.clip(t, 0, 1); return norm(p1 + d1 * s[..., None] - p2 - d2 * t[..., None]), s
def hull_margin(p, pts):
    """distance of p to the edge of the convex hull of pts, positive inside"""
    q = sorted(map(tuple, pts))
    def chain(it):
        h = []
        for x in it:
            while len(h) > 1 and (h[-1][0] - h[-2][0]) * (x[1] - h[-2][1]) - (h[-1][1] - h[-2][1]) * (x[0] - h[-2][0]) <= 0: h.pop()
            h.append(x)
        return h
    a, b = chain(q), chain(q[::-1]); H = np.array(a[:-1] + b[:-1]) if len(q) > 2 else np.array(q); m = 1e9; inside = len(H) > 2
    for i in range(len(H)):
        u, v = H[i], H[(i + 1) % len(H)]; d = v - u; L = max(np.hypot(*d), 1e-9); w = p - u; side = (d[0] * w[1] - d[1] * w[0]) / L; k = np.clip(w @ d / L / L, 0, 1); m = min(m, np.hypot(*(w - d * k))); inside &= side >= 0
    return m if inside else -m

def joints(c):
    """{limit name: {side: degrees over time}}"""
    r = c.rig; D = lambda b: c.D[:, r.ix[b]]; o = {k: {} for k in LIMITS}
    for s in 'lr':
        a = c.arms[s]; o['elbow bend'][s], o['forearm twist'][s], o['wrist flex'][s], o['wrist to the little finger'][s], o['upper arm twist'][s] = a['elbow_flex'], a['pron'], a['flex'], a['dev'], a['rho']
        sg = 1 if s == 'l' else -1; H, K, F = (c.bone(f'{b}_{s}') for b in ('thigh', 'calf', 'foot')); th, sh = unit(K - H), unit(F - K); tp = ap(T(D('pelvis')), th); o['knee bend'][s] = np.degrees(np.arccos(np.clip(dot(th, sh), -1, 1))); o['hip flex'][s] = np.degrees(np.arctan2(tp[:, 2], -tp[:, 1])); o['hip spread'][s] = np.degrees(np.arcsin(np.clip(tp[:, 0] * sg, -1, 1)))
        up = ap(T(D(f'foot_{s}')), -sh); o['ankle'][s] = np.degrees(np.arctan2(up[:, 2], up[:, 1])); hx = unit(cross(th, sh) + 1e-9); fx = D(f'foot_{s}')[:, :, 0]; fx = unit(fx - sh * dot(fx, sh)[:, None]); o['knee against toes'][s] = np.where(o['knee bend'][s] > 14, np.degrees(np.arctan2(-dot(cross(fx, hx), sh), dot(fx, hx))), 0)     # turn of the shin about itself: hinge of the knee against the width of the foot
    for n, a, b in (('spine', 'pelvis', 'spine_03'), ('neck', 'spine_03', 'head')): t, be, l = angles(T(D(a)) @ D(b)); o[f'{n} turn'][''], o[f'{n} bend'][''], o[f'{n} lean'][''] = t, be, l
    return o

def idle_pose(who):
    try: c = build(who, 'idle')
    except NoClip: c = Clip(who, 'stance', stance_of(who)); c.frames(1); c.start(); c.solve()
    return c.D[0], c.P[0] - c.root_p[0]

def unseen(c):
    """what is keyed after the last frame, and steps of one foot that run into each other -> [(severity, frame, text)]"""
    end = c.tmap[-1, 0] if c.tmap is not None else c.N; o = []; k = {}
    for nm in ('pelvis', 'chest', 'head', 'root'): k[nm] = [t for tr in getattr(c, nm).tr.values() for t in tr.keys]
    for nm in ('weapon', 'left', 'shield'): k[nm] = [q['t'] for q in getattr(c, nm).k]
    for nm in ('hand_l', 'hand_r'): k[nm] = list(getattr(c, nm).k)
    for nm in ('heel_l', 'heel_r', 'knee_l', 'knee_r', 'bank_l', 'bank_r'): k[nm] = list(getattr(c, nm).keys)
    if not c.loop:
        for nm, t in k.items():
            t = sorted({x for x in t if x > end + 1e-6})
            if t: o.append((1, end, f'{nm} has keys after the last frame ({end:.0f}): {" ".join(f"{x:g}" for x in t)}. Longer clip, or earlier keys?'))
    for s, w in (('l', 'left'), ('r', 'right')):
        mv = sorted(c.moves[s], key=lambda m: m['a']); mv += [dict(m, a=m['a'] + c.N, b=m['b'] + c.N) for m in mv[:1]] if c.loop and len(mv) > 1 else []
        for m, n in zip(mv, mv[1:]):
            if n['a'] < m['b'] - 1e-6: o.append((2, n['a'], f"the {w} foot starts a {n['k']} at {n['a']:g} while its {m['k']} from {m['a']:g} runs until {m['b']:g}"))
        if not c.loop: o += [(2, m['a'], f"the {w} foot is still in the air at the last frame ({end:.0f}), its step ends at {m['b']:g}") for m in mv if m['k'] == 'step' and m['a'] < end < m['b'] - 1e-6]
    return o

def run(c):
    """-> facts {name: text}, findings [(severity, frame, text)]"""
    r = c.rig; n = c.N + 1; F, X = {}, unseen(c); bad = lambda sev, f, t: X.append((sev, int(f), t)); P, D = c.P, c.D; ix = r.ix; ev = {}; [ev.setdefault(nm, []).append(t) for t, nm, _ in c.ev]; tip, grip = c.tip_path(); hits = [(a, b) for a, b in zip(ev.get('hit_on', []), ev.get('hit_off', []))]; big = 2. if c.who == 'oswald' else 1.
    g = c.ground(np.arange(n)); g = np.stack([-g[:, 0], np.zeros(n), g[:, 1]], 1); walk = c.loop and c.speed != 0
    if walk:
        want = asked().get(c.who, {}).get(c.name); k = want / c.speed if want else 1.; F['walks'] = f'{c.speed:.2f} m/s, heading {c.heading or 0:.0f}' + (f'. The fight goes up to {want:.2f}: {k:.1f} times as fast' if want else '') + (' (human scale)' if big > 1 else '')
        if k > 2.45: bad(2, 0, f'feet will slide: the fight walks up to {want:.1f} m/s here, {k:.1f} times the clip. The game can make steps 1.3 times longer and 1.9 times quicker, no more')
        elif k > 1.6: bad(1, 0, f'legs hurry: the fight walks up to {want:.1f} m/s here, {k:.1f} times the clip. Longer steps, or start from a faster clip')
    if c.name in WAYS:
        if not walk: bad(2, 0, f'{c.name} needs a ground speed: loops(n, speed=..., heading={WAYS[c.name]})')
        elif abs(((c.heading or 0) - WAYS[c.name] + 180) % 360 - 180) > 30: bad(2, 0, f'{c.name} goes the wrong way: heading {c.heading or 0:.0f} instead of {WAYS[c.name]}')
    # --- feet
    worst = 0
    for s in 'lr':
        b = P[:, ix[f'ball_{s}']] + g * [1, 0, 1]; st = ~(c.ft[s]['air'] | c.ft[s]['slide']); a = 0
        for i, j in runs(st):
            q = b[i:j + 1, [0, 2]]; d = np.hypot(*(q - np.median(q, 0)).T); v = np.hypot(*np.diff(q, axis=0).T).max() * FPS if j > i else 0; a = max(a, d.max()); worst = max(worst, d.max())
            if d.max() > .012: bad(2 if d.max() > .03 else 1, i + d.argmax(), f'{"left" if s == "l" else "right"} foot slides {d.max() * 100:.1f} cm while planted ({span(i, j)}), up to {v:.2f} m/s' + (': the leg is too short for this stance' if c.leg_miss[s][i:j + 1].max() > .004 else ''))
        m = c.leg_miss[s] * (P[:, ix['pelvis'], 1] > .42)                                             # when he lies nobody sees a foot that is a little short
        if m.max() > .01 and a < .012: bad(1, m.argmax(), f'{s} leg cannot reach its foot by {m.max() * 100:.1f} cm')
        k = c.A.leg[s]; an, Df = P[:, ix[f'foot_{s}']], D[:, ix[f'foot_{s}']]; sole = np.stack([an + ap(Df, k['B'] - k['A']) - [0, k['sole'], 0], an + ap(Df, k['heel'] - k['A'])]) + g; low = sole[:, :, 1].argmin(0); pt = sole[low, np.arange(n)]
        for i, j in runs((pt[:, 1] < .007) & c.ft[s]['air'] & ~c.ft[s]['slide']):                                       # touches the floor without standing on it
            i0 = max(i - 1, 0); way = np.hypot(*np.diff(sole[low[i], i0:j + 1][:, [0, 2]], axis=0).T).sum() if j > i0 else 0
            if way > .08: bad(2 if way > .16 else 1, i, f'{"left" if s == "l" else "right"} foot skates: {way * 100:.0f} cm over the floor without standing on it ({span(i, j)}). Lift it, or let it stand')
    F['foot slide'] = f'{worst * 100:.1f} cm'
    if c.drop.max() > .04: bad(1, c.drop.argmax(), f'pelvis had to come down {c.drop.max() * 100:.0f} cm by itself so the legs reach: key it lower, or step closer')
    # --- floor
    lo = R.Rig(c.who + '_lo'); Wd = np.zeros((len(lo.V), len(lo.names)), np.float32); [np.add.at(Wd, (np.arange(len(lo.V)), lo.J[:, k]), lo.W[:, k]) for k in range(lo.J.shape[1])]
    M = np.concatenate([D[:, :, 1], (P - np.einsum('nmij,mj->nmi', D, r.Pr))[:, :, 1:2]], 2).astype(np.float32); Y = np.einsum('nvk,vk->nv', np.einsum('vm,nmk->nvk', Wd, M, optimize=True), np.concatenate([lo.V, np.ones((len(lo.V), 1), np.float32)], 1)); own = lo.J[np.arange(len(lo.V)), lo.W.argmax(1)]; y = Y.min(1); i = y.argmin(); F['lowest skin point'] = f'{y[i] * 100:.1f} cm'
    nm, Q, own2 = R.plates(r, D, P)
    if not nm:
        if y[i] < -.02: bad(2 if y[i] < -.035 else 1, i, f'{lo.names[own[Y[i].argmin()]]} is {-y[i] * 100:.1f} cm below the floor')
    else:                                                                                                # the real armour, without its spikes
        h = Q[:, :, 1]; i = h.min(1).argmin(); F['lowest point of the armour'] = f'{h[i].min() * 100:.1f} cm'; worst = {}
        for k, b in enumerate(nm):
            z = h[:, own2 == k].min(1); g_, w = part(b); worst.setdefault(g_, []).append((z.min(), w, z))
        for g_, l in worst.items():
            d, w, z = min(l, key=lambda q: q[0]); a, b = (-.06, -9) if g_[:6] == 'tasset' or w[-8:] == 'shoulder' else (-.025, -.06)              # thigh plates hang loose like a skirt, a collar plate under the neck is not seen
            if d < a: bad(2 if d < b else 1, z.argmin(), f'{w} is {-d * 100:.0f} cm in the floor ({span(*max(runs(z < a, 2), key=lambda q: q[1] - q[0]))})')
    if c.raised.max() > .03: k = c.raised.argmax(); bad(1, k, f'hips were raised {c.raised[k] * 100:.0f} cm by themselves so that the armour lies on the floor, not in it ({span(*max(runs(c.raised > .03, 2), key=lambda q: q[1] - q[0]))}). Fine if it looks right, better: key them higher') if c.pelvis.used else F.__setitem__('raised', f'up to {c.raised[k] * 100:.0f} cm at {k}: the armour is thicker than the body the motion was made for')
    st = ~(c.ft['l']['air'] & c.ft['r']['air']); hi = np.where(st, np.minimum(y, Q[:, :, 1].min(1)) if nm else y, 0)
    if hi.max() > .02: bad(1, hi.argmax(), f'whole body floats {hi.max() * 100:.1f} cm above the floor although a foot is planted')
    fl = c.hand_r.ev(c.q).get('flask', np.zeros(n)) > .5                                                  # the flask is in his hand, not the sword
    for w in G.WEAPONS[c.who]:
        so, (v, _, _) = G.STANDIN[w]; k = ix[so]; Rw = D[:, k] @ r.Rr[k]; yy = (Rw[:, 1] @ v.T) + P[:, k, 1:2]; m = np.where(fl & (w == 'sword'), 0, yy.min(1)); lim = -.03 if w == 'mace' else -.012
        for a, b, *_ in (c.weapon.pins if w == 'mace' else []): i = (c.q >= a - 1.01) & (c.q <= b + 6); m = np.where(i, np.minimum(m + .10, np.maximum(m, 0)), m)                     # stuck in the floor on purpose, up to 10 cm deep
        i = m.argmin()
        if m[i] < lim: bad(2 if m[i] < lim - .03 else 1, i, f'{w} goes {-m[i] * 100:.0f} cm into the floor ({span(*runs(m < lim)[0])})')
    for t in ev.get('drink', []) if c.who == 'knight' else []:
        i = min(int(round(t)), n - 1); k, hd = ix['weapon_r'], ix['head']; ax = (D[i, k] @ r.Rr[k])[:, 1]; d = float(np.linalg.norm(P[i, k] + ax * .082 - P[i, hd] - D[i, hd] @ [0, -.01, .22])); F['flask'] = f'{d * 100:.0f} cm from the visor, tipped by {-np.degrees(np.arcsin(ax[1])):.0f} degrees'
        if d > .07: bad(2 if d > .15 else 1, i, f'the mouth of the flask is {d * 100:.0f} cm away from the visor when he drinks')
        if ax[1] > -.1: bad(1, i, 'nothing runs out of the flask: its belly must be higher than its mouth')
    # --- balance
    load = R.smoothstep(c.gap(), .0, .05) if c.who == 'oswald' else 1.; com = S.com(r, D, P, load); body = S.com(r, D, P, 0.); cs = C.smooth(body + g, 3, c.loop)                      # a mace that lies on the floor weighs nothing
    v = np.gradient(cs, axis=0) * FPS if n > 3 else cs * 0; ac = np.gradient(v, axis=0) * FPS if n > 3 else cs * 0; mg = np.full(n, np.nan); zm = np.full(n, np.nan)          # zm: is there a foot on the side he pushes against?
    k = np.array([part(b)[0][:4] not in ('foot', 'tass') for b in nm], bool); props = Q[:, k[own2]] if nm else []
    for i in range(n):
        pts = []
        for s in 'lr':
            f = c.ft[s]
            if f['air'][i]: continue
            A = c.A.leg[s]; Df = D[i, ix[f'foot_{s}']]; an = P[i, ix[f'foot_{s}']]; h = an + Df @ (A['heel'] - A['A']); b = P[i, ix[f'ball_{s}']]; t = b + D[i, ix[f'ball_{s}']] @ np.array([0, 0, .075]); side = Df[:, 0] * .042; pts += [b + side, b - side, t + side * .6, t - side * .6] + ([h + side * .7, h - side * .7] if h[1] < .025 else [])
        if len(props): p_ = props[i][props[i, :, 1] < .02]; pts += list(p_)                                                                     # knees, hips, back, hands on the floor carry him too
        if pts and np.ndim(load) and load[i] < .5: pts += [grip[i] + [.05, 0, 0], grip[i] - [.05, 0, 0]]                                          # he can lean on a mace that stands on the floor
        if pts: q = np.array(pts)[:, [0, 2]]; mg[i] = hull_margin(com[i, [0, 2]], q); h_ = ac[i, [0, 2]]; k = np.hypot(*h_); zm[i] = ((q - com[i, [0, 2]]) @ (-h_ / max(k, 1e-6))).max() - .15 * k * com[i, 1] / max(9.81 + ac[i, 1], 4) if k > 3 else 1.
    if not walk:
        slow = (P[:, ix['pelvis'], 1] > .42) & (norm(v * [1, 0, 1]) < .22) & (norm(ac * [1, 0, 1]) < 1.6) & np.isfinite(mg); q = np.where(slow, np.nan_to_num(mg, nan=1), 1.); F['balance when slow'] = f'{q.min() * 100:.0f} cm inside the feet' if slow.any() and q.min() >= 0 else (f'{-q.min() * 100:.0f} cm OUTSIDE' if slow.any() else 'never slow')
        for i, j in runs(q < -.02, 2):
            if j - i > 3: k = i + q[i:j + 1].argmin(); bad(2 if q[k] < -.06 else 1, k, f'would tip over: mass {-q[k] * 100:.0f} cm outside the feet while he is almost still ({span(i, j)})')
        ah = norm(ac * [1, 0, 1]); hit_ = np.zeros(n, bool); [hit_.__setitem__(slice(max(0, int(t) - 3), int(t) + 6), True) for t in ev.get('impact', []) + ev.get('thud', [])]; q = np.where(hit_, 0, ah); i = q.argmax(); F['body'] = f'up to {norm(v * [1, 0, 1]).max():.1f} m/s, pushed with {q[i] / 9.81:.1f} g at {i}'
        if q[i] > 14.5: bad(2 if q[i] > 26 else 1, i, f'the body is thrown with {q[i] / 9.81:.1f} g ({span(*max(runs(q > 11, 1), key=lambda u: u[1] - u[0]))}), legs in armour push about 1 g: start the hips earlier, stop them later')
        z = np.where(ac[:, 1] > -3, np.nan_to_num(zm, nan=1), 1.)                     # not while he lets himself fall
        for i, j in runs(z < 0, 1):
            if j - i > 6: k = i + z[i:j + 1].argmin(); bad(1, k, f'he pushes against nothing ({span(i, j)}): the body gains or loses {ah[k]:.0f} m/s2 but no foot stands on the other side')
    # --- joints
    for nm, sides in joints(c).items():
        a, b = LIMITS[nm]
        for s, q in sides.items():
            o = np.maximum(a - q, q - b); i = o.argmax()
            if o[i] > 0: bad(2 if o[i] > 10 else 1, i, f'{dict(l="left ", r="right ").get(s, "")}{nm} {q[i]:.0f} degrees, limit {a if q[i] < a else b} ({span(*max(runs(o > 0, 2), key=lambda u: u[1] - u[0]))})')
    # --- pops
    if n > 6:
        for b, lim in [('pelvis', 9.)] + [(b, 45.) for b in MAIN[1:]]:
            v_ = norm(np.diff(P[:, ix[b]], axis=0)) * FPS; i = v_.argmax()
            if v_[i] > lim: bad(2, i, f'{b} moves with {v_[i]:.0f} m/s: two keys that do not belong together')
        for b in MAIN + ['weapon_r']:
            p = r.parent[ix[b]]; L = T(D[:, p]) @ D[:, ix[b]] if b not in ('pelvis', 'weapon_r') else D[:, ix[b]]; w = np.degrees(R.rotvec(L[1:] @ T(L[:-1]))); a = norm(np.diff(w, axis=0)); a = np.r_[0, a, 0]; k = np.ones(7) / 6; k[3] = 0; nb = np.convolve(np.pad(a, 3, 'edge'), k, 'valid'); lim = 9 if b in ('pelvis', 'spine_01', 'spine_02', 'spine_03', 'neck_01', 'head') else 26 if b[:4] in ('hand', 'weap') else 17
            hit = np.zeros(n, bool); [hit.__setitem__(slice(max(0, int(t) - 2), int(t) + 3), True) for t in ev.get('impact', []) + ev.get('thud', [])]; q = np.where((a > 2.3 * nb) & ~hit, a, 0)
            for on, off in (hits if lim > 9 else []): q[max(0, int(on) - 3):int(off) + 4] *= .6                      # a whip is allowed to be a whip
            i = q.argmax()
            if q[i] > lim: bad(2 if q[i] > 2 * lim else 1, i, f'{b} jumps: {q[i]:.0f} degrees per frame faster from one frame to the next')
    # --- weapon
    sp = norm(np.gradient(tip, axis=0)) * FPS if n > 1 else np.zeros(n); yb = unit(tip - grip); dg = np.degrees(np.arccos(np.clip(dot(yb[1:], yb[:-1]), -1, 1))); F['tip speed'] = f'{sp.max():.0f} m/s at {sp.argmax()}' + (f' ({sp.max() * 2:.0f} in the game)' if big > 1 else ''); prev = 0; c.swing = []
    for h, (on, off) in enumerate(hits):
        a, b = int(max(prev, on - 16)), int(min(c.N, off + 4)); k = a + int(sp[a:b + 1].argmax()); pk = sp[k]; i0 = k
        while i0 > prev and sp[i0 - 1] > .13 * pk and (sp[i0 - 1] < sp[i0] * 1.6 or sp[i0] > .4 * pk): i0 -= 1
        j0 = k
        while j0 < c.N and sp[j0] > .2 * pk: j0 += 1
        arc = dg[i0:j0].sum(); cu = np.r_[0, np.cumsum(dg[i0:j0])] / max(arc, 1e-6); fast = float(np.diff(np.interp([.1, .9], cu, np.arange(i0, i0 + len(cu))))[0]); sweep = max(1, round(off) - round(on)); hold = i0
        while hold > 0 and sp[hold - 1] < .13 * pk: hold -= 1
        ang = lambda bn: C.smooth(np.r_[0, norm(np.degrees(R.rotvec(D[2:, ix[bn]] @ T(D[:-2, ix[bn]])))) / 2, 0], .8); lo_, hi_ = max(prev, i0 - 6), min(c.N, int(off) + 3); order = [(nm, lo_ + int(ang(bn)[lo_:hi_ + 1].argmax())) for nm, bn in (('pelvis', 'pelvis'), ('chest', 'spine_03'), ('arm', 'upperarm_r'), ('weapon', 'weapon_r'))]; e = j0
        while e < c.N and sp[e] > .06 * pk: e += 1
        F[f'strike {h + 1}' if len(hits) > 1 else 'strike'] = f'{arc:.0f} degrees from frame {i0} to {j0}, the middle 80 % in {fast:.1f} frames. Peak {pk:.0f} m/s at {k}, window {on:.0f}-{off:.0f}. Still for {i0 - hold} frames before, swings out until {e}. Peaks: ' + ', '.join(f'{a} {b}' for a, b in order); c.swing.append((i0, j0, k))
        if sp[int(round(on))] < .3 * pk: bad(1, on, f'hit_on although the weapon has only {sp[int(round(on))]:.0f} of {pk:.0f} m/s')
        if not on - 1 <= k <= off + 1: bad(1, k, f'fastest at frame {k}, outside of hit_on..hit_off ({on:.0f}-{off:.0f})')
        t = [f for _, f in order]
        if c.who == 'knight':
            if fast > 6: bad(1, k, f'the swing is spread over {fast:.1f} frames, a snap is 4 to 6')
            if t[0] > t[1] + 2 or t[1] > t[3] + 1 or t[2] > t[3] + 2: bad(1, k, 'the body does not lead the weapon (order of the peaks: ' + ', '.join(f'{a} {b}' for a, b in order) + ')')
        else:                                                                               # a mace of this weight gathers speed over a long way, and then it takes him along
            half = fast / max(arc, 90) * 180; go = norm(np.gradient(P[:, ix['pelvis']], axis=0))[max(prev, i0 - 4):i0 + 2].max() * FPS
            if not 8 <= half <= 15: bad(1, k, f'half a turn of the mace takes {half:.1f} frames: below 8 it is a stick, above 15 it crawls')
            if go < .2: bad(1, i0, f'the mace starts and the hips stand still ({go:.2f} m/s): they go first')
        prev = j0
    # --- weapon and arms against the body
    if c.weapon.used:
        Q = {b: P[:, ix[b]] for b in r.names}; up = lambda b, k: Q[b] + ap(D[:, ix[b]], np.array([0, k, .02])); aw = [('sword', grip + yb * .10, tip, .006)] if c.who == 'knight' else [('haft', grip - yb * .28, grip + yb * .9, .024), ('mace head', tip - yb * .04, tip + yb * .14, .16)]
        caps = [('belly', Q['pelvis'], Q['spine_02'], .125), ('chest', Q['spine_02'], Q['neck_01'] - ap(D[:, ix['spine_03']], np.array([0, .06, 0])), .13), ('head', up('head', .06), up('head', .13), .105), ('left thigh', Q['thigh_l'] * .8 + Q['calf_l'] * .2, Q['calf_l'], .065), ('right thigh', Q['thigh_r'] * .8 + Q['calf_r'] * .2, Q['calf_r'], .065), ('left shin', Q['calf_l'], Q['foot_l'], .05), ('right shin', Q['calf_r'], Q['foot_r'], .05)]
        if not c.hafts: caps += [('left forearm', Q['lowerarm_l'], Q['hand_l'], .04), ('left upper arm', Q['upperarm_l'], Q['lowerarm_l'], .045)]
        for wn, a, b, rad in aw + [('right forearm', Q['lowerarm_r'], Q['hand_r'], .03), ('left forearm', Q['lowerarm_l'], Q['hand_l'], .03)]:
            for bn, u, w, rb in caps:
                if 'forearm' in wn and bn not in ('belly', 'chest', 'head'): continue
                d, _ = segseg(a, b, u, w); d = np.where(fl & (wn == 'sword'), 0, rad + rb - d); i = d.argmax()
                if d[i] > .012: bad(2 if d[i] > .045 else 1, i, f'{wn} cuts {d[i] * 100:.0f} cm into the {bn} ({span(*max(runs(d > .012, 2), key=lambda q: q[1] - q[0]))})')
        if c.who == 'knight':
            k = ix['shield_l']; Rs = D[:, k] @ r.Rr[k]; loc = lambda p: ap(T(Rs), p - P[:, k]); a, b = loc(grip - yb * .13), loc(tip); u = np.clip((.01 - a[:, 2]) / np.where(np.abs(b[:, 2] - a[:, 2]) < 1e-6, 1e-6, b[:, 2] - a[:, 2]), -1, 2); q = a + (b - a) * u[:, None]; half = np.interp(q[:, 1], G.SHIELD[:, 0], G.SHIELD[:, 1]); hit = (u >= 0) & (u <= 1) & (np.abs(q[:, 0]) < half - .015) & (q[:, 1] > G.SHIELD[0, 0] + .02) & (q[:, 1] < G.SHIELD[-1, 0] - .015) & ~fl
            for i, j in runs(hit, 1): bad(2, i, f'sword goes through the shield ({span(i, j)})')
    # --- hands
    for s, what in (('r', 'the weapon'),) + ((('l', 'the strap of the shield'),) if c.who == 'knight' else ()):
        q = closed(c, s)
        for a, b in getattr(c, 'regrip', []) if s == 'r' else []: q = np.where((c.q >= a) & (c.q <= b), np.maximum(q, 140), q)             # the weapon stands in the floor by itself and the hand takes a new grip on purpose
        i = q.argmin(); F.setdefault('fists', ''); F['fists'] += f'{dict(l=", left", r="right")[s]} bent {q[i]:.0f} degrees or more'
        if q[i] < 118: bad(2 if q[i] < 95 else 1, i, f'{dict(l="left", r="right")[s]} hand opens ({span(*max(runs(q < 118, 2), key=lambda u: u[1] - u[0]))}) although it holds {what}')
    for a, b, at, *_ in c.hafts:
        for v_ in (at.values() if isinstance(at, dict) else [at]):
            if not any(lo_ + .035 <= v_ <= hi_ - .035 for lo_, hi_ in LEATHER): bad(1, a, f'left hand holds the haft at {v_:+.2f}, on a gilded ring. Leather is around -.17, 0 and +.30')
    # --- did the arms do what was asked
    for s in 'lr':
        m = c.arms[s]['miss']; nm = dict(l='left', r='right')[s]
        if m.max() > .018: bad(2 if m.max() > .06 else 1, m.argmax(), f'{nm} arm is {m.max() * 100:.0f} cm too short for what is keyed ({span(*max(runs(m > .012, 2), key=lambda q: q[1] - q[0]))})')
        b = c.arms[s]['bent']
        if b.max() > 7: k = b.argmax(); W = c.arms[s]; fa = unit(W['wrist'][k] - W['elbow'][k]); an = np.degrees(np.arccos(np.clip(fa @ c.want[1][k], -1, 1))) if s == 'r' and hasattr(c, 'want') else 90; bad(2 if b.max() > 18 else 1, k, f'{nm} wrist cannot hold the weapon like that, blade is {b.max():.0f} degrees off ({span(*max(runs(b > 5, 2), key=lambda q: q[1] - q[0]))}). ' + (f'It is keyed {an:.0f} degrees from the line of the forearm, 30 is the least: lower the hand or raise the tip' if an < 34 else 'Turn the arm, or put a breakdown key there'))
    # --- start and end
    if not c.loop:
        Di, Pi = idle_pose(c.who); body = [ix[b] for b in MAIN]
        for nm, f, want in (('start', 0, c.expect[0]), ('end', c.N, c.expect[1])):
            if not want: continue
            a = np.degrees(R.rot_angle(D[f, body], Di[body])); dp = norm(P[f, body] - c.root_p[f] - Pi[body]); k = a.argmax(); F[f'{nm} to idle'] = f'{a.mean():.1f} degrees mean, {a[k]:.0f} worst ({MAIN[k]}), {dp.max() * 100:.0f} cm'
            if a.mean() > 6 or a[k] > 25 or dp.max() > .08: bad(2 if a.mean() > 15 else 1, f, f'{nm} pose is {a.mean():.0f} degrees (worst {MAIN[k]} {a[k]:.0f}) and {dp.max() * 100:.0f} cm away from idle')
            v_ = norm(P[f, body] - P[1 if f == 0 else f - 1, body]).max() * FPS
            if v_ > (2.5 if f == 0 else .5): bad(1, f, f'moving with {v_:.1f} m/s at the {nm}')
        F['root travel'] = f'{c.root_p[-1, 2]:+.2f} m forward' + (f', {-c.root_p[-1, 0]:+.2f} right' if abs(c.root_p[-1, 0]) > .005 else '')
    else:
        a = np.degrees(R.rot_angle(D[0], D[-1])).max(); dp = norm(P[0] - P[-1] - (g[0] - g[-1]) * 0).max(); w = [np.degrees(R.rotvec(D[i + 1] @ T(D[i]))) for i in (c.N - 3, c.N - 2, c.N - 1, 0, 1, 2)]; near = np.max([norm(w[i + 1] - w[i]) for i in (0, 1, 3, 4)], 0); k = norm(w[3] - w[2]); i = (k - 2 * near).argmax(); F['loop seam'] = f'{a:.2f} degrees, {dp * 100:.2f} cm'
        if a > .5 or dp > .005: bad(2, 0, f'loop does not close: {a:.1f} degrees, {dp * 100:.1f} cm')
        elif k[i] > max(1.2, 2 * near[i]): bad(1, 0, f'loop has a kink: {r.names[i]} changes speed by {k[i]:.1f} degrees per frame at the seam, just before and after only by {near[i]:.1f}')
    # --- events
    for a, b in (('hit_on', 'hit_off'), ('trail_on', 'trail_off'), ('parry_on', 'parry_off'), ('drag_on', 'drag_off')):
        x, y_ = ev.get(a, []), ev.get(b, [])
        if len(x) != len(y_) or any(q <= p for p, q in zip(x, y_)): bad(2, x[0] if x else 0, f'{a} and {b} do not pair up')
    for on, off in hits:
        locks = [t for t in ev.get('track_off', []) if t <= on]
        if not locks: bad(1, on, 'no track_off before hit_on: he would still turn during the blow')
    for t, nm, d in c.ev:
        if not 0 <= t <= c.N: bad(2, t, f'event {nm} at {t:.0f} is outside of the clip')
        if nm not in NAMES: bad(2, t, f"the game does not know the event '{nm}'")
        if nm in ('impact', 'shockwave') and c.who == 'oswald':
            i = int(round(t)); h = c.gap()[i]
            if h > .05: bad(2, i, f'{nm} while the mace head is still {h * 100:.0f} cm above the floor')
        if nm in ('hit_on', 'impact') and c.who == 'oswald' and d.get('k') not in KINDS: bad(2, t, f"{nm} does not say which blow it is: k={' or '.join(map(repr, KINDS))}")
        if nm in ('conjure', 'shoot') and d.get('i') not in (0, 1, 2): bad(2, t, f'{nm} does not say which circlet it is: i=0, 1 or 2')
    if c.who == 'oswald' and not c.loop:                                      # sparks and scraping noise belong to a head that slides over the floor, and only to that
        h = c.gap(); v = norm(np.gradient(c.tip_path()[0], axis=0)[:, [0, 2]]) * FPS; on = np.zeros(n, bool)
        for a, b in zip(ev.get('drag_on', []), ev.get('drag_off', [])):
            i, j = int(np.clip(a, 0, c.N)), int(np.clip(b, 0, c.N)); on[i:j + 1] = True; k = i + h[i:j + 1].argmax()
            if h[k] > .08: bad(2, k, f'drag_on, but the mace head is {h[k] * 100:.0f} cm above the floor')
        for a, b in runs((h < .01) & (v > .8) & ~on, 2):
            if b - a > 3: bad(1, a, f'the mace head slides over the floor with {v[a:b + 1].max():.1f} m/s ({span(a, b)}) but there is no drag_on / drag_off: no sparks, no noise')
    if not c.loop and c.expect[1] and hits and not ev.get('cancel'): bad(1, c.N, 'no cancel event: he can never get out of this clip early')
    F['length'] = f'{c.N} frames = {c.N / FPS:.2f} s'; X.sort(key=lambda x: (-x[0], x[1])); return F, X
PART = dict(poleyn='knee cop', couter='elbow cop', pauldron='shoulder plate', tasset_f='front thigh plate', tasset_b='back thigh plate', calf='shin', ball='toes', foot='foot', thigh='thigh', lowerarm='forearm', upperarm='upper arm', hand='hand', clavicle='shoulder', spine_03='chest', spine_02='chest', spine_01='belly', pelvis='hips', head='helmet', neck_01='neck')
def part(b):
    """bone name -> (which limb, words)"""
    s, k = (b[-1], b[:-2]) if b[-2:] in ('_l', '_r') else ('', b); side = dict(l='left ', r='right ').get(s, ''); w = PART.get(k, 'fingers')
    g = 'arm' if k in ('lowerarm', 'upperarm', 'couter') else 'leg' if k in ('thigh', 'calf', 'poleyn') else 'foot' if k in ('foot', 'ball') else 'tasset' if k[:6] == 'tasset' else 'hand' if w in ('hand', 'fingers') else 'head' if k in ('head', 'neck_01') else 'hips' if k in ('pelvis', 'spine_01') else 'chest'
    return (g + s if g not in ('chest', 'hips', 'head') else g), side + w
def closed(c, s):
    """how far the four fingers are bent, degrees (n,). A hand round a haft or a sword grip has about 140, an open one less than 80"""
    r = c.rig; o = 0
    for f in ('index', 'middle', 'ring', 'pinky'):
        for a, b in (('hand', f + '_01'), (f + '_01', f + '_02'), (f + '_02', f + '_03')): o = o + np.degrees(R.rot_angle(c.D[:, r.ix[f'{a}_{s}']], c.D[:, r.ix[f'{b}_{s}']])) / 4
    return o
LEATHER = ((-.23, -.10), (-.08, .09), (.22, .38))                                                        # where a hand can hold the mace, between them are gilded rings
def asked(_c={}):
    """fastest ground speed of every walk in the fight, m/s at human scale, from src/core/config.ts (Oswald's side and back steps: src/gameplay/boss.ts)"""
    if not _c:
        import re
        try: t = open(os.path.join(R.ROOT, 'src/core/config.ts')).read()
        except OSError: t = ''
        f = lambda k, d: float(m.group(1)) if (m := re.search(rf'\b{k}:\s*([\d.]+)', t)) else d; b = f('bossScale', 2.)
        _c.update(knight=dict(walk_f=f('blockSpeed', 1.8), run_f=f('runSpeed', 4.6), walk_b=f('lockBack', 2.6), strafe_l=f('lockStrafe', 3.), strafe_r=f('lockStrafe', 3.)), oswald=dict(walk_f=f('approachSpeed', 3.4) / b, walk_b=.7 / b, strafe_l=1.15 / b, strafe_r=1.15 / b))
    return _c
WAYS = {'walk_f': 0, 'run_f': 0, 'walk_b': 180, 'strafe_l': -90, 'strafe_r': 90}
KINDS = ('mace_down', 'mace_up', 'mace_circle', 'mace_slam')
NAMES = set('hit_on hit_off trail_on trail_off whoosh track_on track_off impact shockwave conjure shoot drag_on drag_off chain_open cancel parry_on parry_off drink step_l step_r land kneel thud'.split())

def report(c, facts=True):
    F, X = run(c); o = [f'{c.who}/{c.name}: ' + (f'{sum(x[0] == 2 for x in X)} errors, {sum(x[0] == 1 for x in X)} warnings' if X else 'clean')]
    if facts: o += [f'    {k}: {v}' for k, v in F.items()]
    return '\n'.join(o + [f'  {"ERROR" if s == 2 else "look "} {f:4d}  {t}' for s, f, t in X]), X
