"""Control space -> skeleton. Legs from planted feet, arms from the weapon, elbows where a body would put them.

All arrays run over frames (n, ...). D = world rotation relative to rest (see rig.py).
"""
import numpy as np
import rig as R
from rig import unit, dot, norm, cross, ap, T, smoothstep
import curves as C

DEG = np.pi / 180
UP = np.array([0, 1., 0]); FWD = np.array([0, 0, 1.]); LEFT = np.array([1., 0, 0])

class Anatomy:
    """constants of one rig: segment lengths, rest directions, hinge axes, wrist axes"""
    _c = {}
    def __new__(cls, rig):
        if rig.who not in cls._c: o = super().__new__(cls); cls._c[rig.who] = o; o._init(rig)
        return cls._c[rig.who]
    def _init(A, r):
        A.rig = r; A.arm, A.leg, A.fp = {}, {}, {}
        for s in 'lr':
            S, E, W, K = (r.p(f'{b}_{s}') for b in ('upperarm', 'lowerarm', 'hand', 'weapon')); u, f = unit(E - S), unit(W - E); h = unit(cross(u, f)); Rs = r.Rr[r.ix[f'weapon_{s}']]; X, Y, Z = Rs.T; palm = -Z if s == 'r' else Z
            af, ad = unit(cross(X, palm)), unit(cross(X, -Y)); b0 = R.rotvec(R.rot_between(f, X))
            A.arm[s] = dict(a=norm(E - S), b=norm(W - E), u0=u, f0=f, h0=h, Fu=R.frame_yx(u, h).T, Ff=R.frame_yx(f, h).T, Rs=Rs, off=K - W, af=af, ad=ad, flex0=dot(b0, af), dev0=dot(b0, ad), psgn=-1 if s == 'r' else 1, S=S, C=r.p(f'clavicle_{s}'), out=-1 if s == 'r' else 1)
            H, K, F = (r.p(f'{b}_{s}') for b in ('thigh', 'calf', 'foot')); u, f, d = unit(K - H), unit(F - K), unit(F - H); e = unit(FWD - d * d[2]); h = cross(e, d); B = r.p(f'ball_{s}')
            A.leg[s] = dict(a=norm(K - H), b=norm(F - K), u0=u, f0=f, Fu=R.frame_yx(u, h).T, Ff=R.frame_yx(f, h).T, H=H, A=F, B=B, heel=np.array([F[0], 0, F[2] - .062]), sole=B[1])
        A.total = lambda s: A.leg[s]['a'] + A.leg[s]['b']
        A.neck = r.p('neck_01'); A.chest = r.p('spine_03')

def two_bone(S, W, a, b, e, lim=.9992, soft=.006):
    """joint positions of a two-segment limb from S to W whose middle joint leans towards e. -> middle, end, axis, hinge, missing reach"""
    d = W - S; L = np.maximum(norm(d), 1e-6); dh = d / L[..., None]; mx = (a + b) * lim; k = (a + b) * soft; Lc = np.where(L > mx - k, mx - k * np.exp(-(np.maximum(L, mx - k) - (mx - k)) / k), L); Lc = np.maximum(Lc, abs(a - b) + .02)
    ca = np.clip((a * a + Lc * Lc - b * b) / (2 * a * Lc), -1, 1); e = unit(e - dh * dot(e, dh)[..., None]); M = S + dh * (a * ca)[..., None] + e * (a * np.sqrt(1 - ca * ca))[..., None]; return M, S + dh * Lc[..., None], dh, cross(e, dh), L - Lc

# -------------------------------------------------------------------------------------------------------------- legs
def leg(A, s, H, F, pole):
    k = A.leg[s]; K, F2, d, h, miss = two_bone(H, F, k['a'], k['b'], pole); u, f = unit(K - H), unit(F2 - K); return R.frame_yx(u, h) @ k['Fu'], R.frame_yx(f, h) @ k['Ff'], K, F2, miss
def foot_pose(A, s, ball, yaw, pitch, bank, y):
    """ball: flat footprint position of the ball joint on the ground (n,3 with y ignored), pitch > 0 heel up around the ball, < 0 toes up around the heel -> ankle, D foot, D toes"""
    k = A.leg[s]; Y = R.ry(-yaw); D = Y @ R.rx(pitch) @ R.rz(bank); base = np.stack([ball[..., 0], y, ball[..., 2]], -1); up = pitch >= 0
    Bw = base + [0, k['sole'], 0]; a = Bw + ap(D, k['A'] - k['B']); Hw = base + ap(Y, k['heel'] - [k['B'][0], 0, k['B'][2]]); b = Hw + ap(D, k['A'] - k['heel']); ank = np.where(up[..., None], a, b)
    toe = np.where(up, np.minimum(pitch, np.arcsin(np.clip((y + .004) / .075, 0, 1))), pitch); return ank, D, Y @ R.rx(toe) @ R.rz(bank * .5)
SHOE = {'knight': (.0145, .166), 'oswald': (.015, .262)}                                                  # the steel shoes: sole below the ball joint, tip in front of it (measured on the armour)
def turn_up(y0, Y, Z, want):
    """smallest turn about the hinge that lifts a point to the height `want`: height = y0 + Y cos t + Z sin t. -> t <= 0, zero where it is high enough already"""
    k = np.maximum(np.hypot(Y, Z), 1e-6); f = np.arctan2(Z, Y); g = np.arccos(np.clip((want - y0) / k, -1, 1)); w = lambda t: (t + np.pi) % (2 * np.pi) - np.pi
    a, b = w(f + g), w(f - g); a, b = np.where(a > 1e-9, -9, a), np.where(b > 1e-9, -9, b); return np.where(y0 + Y >= want - 1e-6, 0., np.maximum(np.maximum(a, b), -np.pi / 2))
def toes_up(A, s, ank, D, toe, loop=False, clear=.012):
    """bends the toes as long as the tip of the long steel shoe would dig into the floor, in the air a little more"""
    k = A.leg[s]; dn, L = SHOE[A.rig.who.split('_')[0]]; y0 = (ank + ap(D, k['B'] - k['A']))[:, 1]; a, b = toe[:, 1, 1], toe[:, 1, 2]; dn = min(dn, k['sole']); up = np.clip((y0 - k['sole']) * .3, 0, clear)
    return toe @ R.rx(-np.minimum(C.envelope(-turn_up(y0, -dn * a + L * b, -dn * b - L * a, up), 1, 1.4, loop), 80 * DEG))
def lay(D, P, pts, deep=.008, most=45.):
    """smallest turn about its joint that brings a stiff part out of the floor. D (n,3,3), P (n,3) joint, pts (k,3) in the rest frame -> rotation vectors (n,3), depth it had"""
    n = len(P); V = np.zeros((n, 3)); D0 = D; first = None
    for _ in range(10):
        X = np.einsum('nij,kj->nki', D, pts); y = P[:, 1:2] + X[:, :, 1]; i = y.argmin(1); r = X[np.arange(n), i]; d = -deep - y.min(1); first = d.max() if first is None else first; m = d > .001
        if not m.any(): break
        k = norm(r); a = np.arcsin(np.clip((-deep - P[:, 1]) / k, -1, 1)) - np.arcsin(np.clip(r[:, 1] / k, -1, 1)); D = R.axis_rot(cross(r, np.broadcast_to(UP, r.shape)) + [1e-9, 0, 0], np.where(m, np.maximum(a, 0), 0)) @ D; V = R.rotvec(D @ T(D0)); k = np.maximum(norm(V), 1e-9); V = V * np.minimum(1, most * DEG / k)[:, None]; D = R.rotexp(V) @ D0
    return V, first
ELBOW_UP = .085                                                                                           # an elbow in armour is this thick
def lay_shield(A, a, loop=False):
    """the shield rests on the floor. a: solved left arm -> rotation of forearm and shield about the elbow, None if there is nothing to do"""
    from draw import SHIELD
    r = A.rig; i = r.ix['shield_l']; off = r.Pr[i] - r.p('lowerarm_l'); v = np.array([[x * w, y, .04 - .95 * (x * w) ** 2] for y, w in SHIELD for x in (-1, -.5, 0, .5, 1)]) @ r.Rr[i].T + off; t, d = lay(a['lowerarm'], a['elbow'], v, most=120.)
    return R.rotexp(C.smooth(t, 1.5, loop)) if d > .003 else None
def swing(S0, W, M, want):
    """smallest turn of the middle joint M about the line S0-W that brings it to the height `want` -> angle (n,), how much is missing at best"""
    dh = unit(W - S0); mid = S0 + dh * dot(M - S0, dh)[:, None]; e1 = M - mid; e2 = cross(dh, e1); top = mid[:, 1] + np.hypot(e1[:, 1], e2[:, 1]) - .001; w = np.minimum(want, top)
    a, b = turn_up(mid[:, 1], e1[:, 1], e2[:, 1], w), -turn_up(mid[:, 1], e1[:, 1], -e2[:, 1], w); return a if np.abs(a).sum() <= np.abs(b).sum() else b, np.maximum(0, want - np.maximum(w, M[:, 1]))
def off_floor(A, s, Dc, Pc, o, a, loop=False):
    """hand and elbow of a library arm (o: clavicle, wrist, hand, pole, a: the same solved) come up until they lie on the floor"""
    k = A.arm[s]; W = o['wrist']; f = ap(o['hand'], k['Rs'][:, 0])[:, 1]; d = np.maximum(0, .05 - np.minimum(W[:, 1], W[:, 1] + .09 * f)); W = W + UP * C.envelope(d, 1, 1.5, loop)[:, None]
    M, W2, dh, h, _ = two_bone(a['shoulder'], W, k['a'], k['b'], o['pole']); t, _ = swing(a['shoulder'], W2, M, ELBOW_UP); return dict(o, wrist=W, pole=ap(R.axis_rot(dh, C.smooth(t, 1.5, loop)), o['pole']))
def auto_heel(A, s, H, ball, yaw, bank, pole, planted, stretch=.9935, dorsi=34, y=0.):
    """smallest heel lift that lets the leg reach the planted foot and keeps the ankle inside its range"""
    k = A.leg[s]; th = np.arange(0, 66, 2.0) * DEG; n = len(H); g = lambda x: np.repeat(x[:, None], len(th), 1); P = np.broadcast_to(th, (n, len(th))); a, D, _ = foot_pose(A, s, g(ball), g(yaw), P, g(bank), np.zeros_like(P) + np.reshape(y, (-1, 1)))
    L = norm(a - H[:, None]); K, F2, *_ = two_bone(np.broadcast_to(H[:, None], a.shape), a, k['a'], k['b'], np.broadcast_to(pole[:, None], a.shape)); sh = unit(K - F2); loc = ap(T(D), sh); dors = np.arctan2(loc[..., 2], loc[..., 1]) / DEG
    bad = np.maximum(0, L / (k['a'] + k['b']) - stretch) * 60 + np.maximum(0, dors - dorsi) / 10; ok = bad < 1e-3; i = np.where(ok.any(1), ok.argmax(1), bad.argmin(1)); return np.where(planted, th[i], 0.0)

def ease_heel(A, s, H, ank, D, pole, stretch=.9935, dorsi=37):
    """the same for feet that come from the library: how far the heel must rise around the ball so that the ankle stays inside its range and a trailing leg reaches"""
    k = A.leg[s]; th = np.arange(0, 45, 1.5) * DEG; n = len(H); m = k['B'] - k['A']; ball = ank + ap(D, m); g = lambda x: np.broadcast_to(x[:, None], (n, len(th)) + x.shape[1:]); Dx = g(D) @ R.rx(np.broadcast_to(th, (n, len(th)))); a = g(ball) - ap(Dx, m)
    L = norm(a - H[:, None]); K, F2, *_ = two_bone(g(H), a, k['a'], k['b'], g(pole)); loc = ap(T(Dx), unit(K - F2)); dors = np.arctan2(loc[..., 2], loc[..., 1]) / DEG; rolls = ball[:, 1] - k['sole'] <= (ank + ap(D, k['heel'] - k['A']))[:, 1] + .01
    bad = np.maximum(0, L / (k['a'] + k['b']) - stretch) * 60 * rolls[:, None] + np.maximum(0, dors - dorsi) / 10; ok = bad < 1e-3; i = np.where(ok.any(1), ok.argmax(1), bad.argmin(1)); return th[i]

# -------------------------------------------------------------------------------------------------------------- arms
def over(x, lo, hi): return np.maximum(0, np.maximum(lo - x, x - hi))
def softclip(x, lo, hi, s=6.):
    y = np.asarray(x, float); y = hi - s * np.logaddexp(0, (hi - y) / s) + 0; y = lo + s * np.logaddexp(0, (y - lo) / s); return y
def wrist(k, Fo, H):
    """hand relative to the hinge-true forearm -> pronation, flexion, ulnar deviation in degrees, twist angle (rad), bend rotation vector"""
    q = R.quat(T(Fo) @ H); f0 = k['f0']; v, w = q[..., :3], q[..., 3]; p = v @ f0; r = np.maximum(np.hypot(p, w), 1e-9); st, ct = p / r, w / r; tw = 2 * np.arctan2(st, ct); tw = (tw + np.pi) % (2 * np.pi) - np.pi
    sv = ct[..., None] * v - (st * w)[..., None] * f0 - st[..., None] * cross(np.broadcast_to(f0, v.shape), v); sw = np.clip(ct * w + st * p, -1, 1); m = norm(sv); b = sv * (2 * np.arctan2(m, sw) / np.maximum(m, 1e-9))[..., None]          # swing = twist^-1 * q
    return k['psgn'] * tw / DEG, (b @ k['af'] + k['flex0']) / DEG, (b @ k['ad'] + k['dev0']) / DEG, tw, b
def humerus(k, Dc, u, h):
    """inward (+) / outward (-) rotation of the upper arm in degrees, and how trustworthy the number is (0 straight overhead)"""
    uc, hc = ap(T(Dc), u), ap(T(Dc), h); ref = ap(R.rot_between(np.broadcast_to(-UP, uc.shape), uc), -LEFT); rho = np.arctan2(dot(cross(ref, hc), uc), dot(ref, hc)) / DEG; return k['out'] * rho, 1 - smoothstep(uc[..., 1], .55, .92)

def slack_of(dev, amount=1.):
    """how far the haft tilts inside the fist, degrees. A fist holds a sword anywhere between 'hammer' (90 degrees to the forearm) and 'handshake' (diagonal
    through the palm), so the wrist only has to do about half of the bend. This is the one thing clips key on the weapon_r socket"""
    return amount * softclip((np.asarray(dev, float) - 10) * .62, -8, 34, 2.)
def tilt(F, sl): return F @ R.rz(np.asarray(sl) * DEG)                                               # weapon frame -> frame of the fist around it

ELBOW = np.array([.40, -.74, -.54])        # where elbows like to be, in chest space: out, down, back
def shoulder(A, s, Dc, Pc, clav):
    k = A.arm[s]; Cj = Pc + ap(Dc, k['C'] - A.chest); return Cj, Cj + ap(clav, k['S'] - k['C'])
def clavicle(A, s, Dc, u, reach=None):
    """collar bone follows the upper arm: up with a raised arm, forward when reaching across, back when pulled back. u = upper arm direction"""
    o = A.arm[s]['out']; uc = ap(T(Dc), u); el = np.arcsin(np.clip(uc[..., 1], -1, 1)) / DEG; az = np.arctan2(uc[..., 2], uc[..., 0] * o) / DEG; w = np.cos(el * DEG); w = np.clip(w * 1.3, 0, 1)
    e = -3 + 34 * smoothstep(el, -55, 85); p = w * (23 * smoothstep(az, 15, 115) * (az < 180) - 17 * smoothstep(-az, 0, 75)); return Dc @ R.ry(-o * p * DEG) @ R.rz(o * e * DEG)

def _result(A, s, Dc, clav, S, M, W2, u, f, h, H, e, twist_share, sl=0., extra=None):
    k = A.arm[s]; n = len(u); Fo = R.frame_yx(f, h) @ k['Ff']; pron, flex, dev, tw, _ = wrist(k, Fo, H); sl = np.broadcast_to(np.asarray(sl, float), (n,)); Rw = H @ k['Rs'] @ R.rz(-sl * DEG); rho, tr = humerus(k, Dc, u, h)
    return dict(clavicle=clav, upperarm=R.frame_yx(u, h) @ k['Fu'], lowerarm=Fo @ R.axis_rot(np.broadcast_to(k['f0'], (n, 3)), tw * twist_share), hand=H, socket=Rw @ k['Rs'].T, slack=sl, pos=W2 + ap(H, k['off']), axis=Rw[:, :, 1], edge=Rw[:, :, 0], elbow=M, shoulder=S, wrist=W2,
                miss=np.zeros(n), bent=np.zeros(n), pron=pron, flex=flex, dev=dev, rho=np.where(tr > .5, rho, 0), elbow_flex=np.degrees(np.arccos(np.clip(dot(u, f), -1, 1))), pole=e, hinge=h, **(extra or {}))

def _relaxed(k, Fo, hang):
    """hand hanging from the forearm: pronation, flexion, ulnar deviation in degrees"""
    n = len(Fo); return Fo @ R.axis_rot(np.broadcast_to(k['f0'], (n, 3)), np.full(n, hang[0] * k['psgn'] * DEG)) @ R.rotexp(np.broadcast_to(k['af'] * (hang[1] * DEG - k['flex0']) + k['ad'] * (hang[2] * DEG - k['dev0']), (n, 3)))

def arm(A, s, Dc, Pc, pos, y=None, x=None, swivel=0., loop=False, clav=None, give=True, stiff=5.0, pref=None, twist_share=.6, torso=(.20, .165), hang=None, slack=1.):
    """Solve one arm to a gripped object.
    pos, y, x: grip position, long axis of the object (thumb side), knuckle direction. x = None: the hand may roll around the object
    swivel: degrees, + lifts the elbow outwards. pref: own preferred elbow direction in chest space. hang: no object, hand relaxed at (pron, flex, dev)"""
    k = A.arm[s]; n = len(pos); o = k['out']; a, b = k['a'], k['b']; own = clav is not None; clav = clav if own else Dc; free = x is None and hang is None
    K = 48; ph = np.arange(K) * 2 * np.pi / K; cp, sp = np.cos(ph)[None, :, None], np.sin(ph)[None, :, None]; sw = np.broadcast_to(np.asarray(swivel, float), (n,)); pr = ap(Dc, unit((np.asarray(pref, float) if pref is not None else ELBOW) * [o, 1, 1])); Dck = Dc[:, None]
    if hang is None: y = unit(y); yk = np.broadcast_to(y[:, None], (n, K, 3)); X = None if free else unit(x); sl = np.zeros(n)
    else: H = Dc
    e = None; ITER = 5 if free else 3
    for it in range(ITER):
        Cj, S = shoulder(A, s, Dc, Pc, clav)
        if hang is None:
            if free and it == 0: X = unit(pos - S - y * dot(pos - S, y)[:, None])
            H = tilt(R.frame_yx(y, X), sl) @ k['Rs'].T
        W = pos - ap(H, k['off']); d = W - S; dh = unit(d); p = unit(pr - dh * dot(pr, dh)[:, None]); q = cross(dh, p) * o            # +phi lifts the elbow outwards on both sides
        g = lambda v: np.broadcast_to(v[:, None], (n, K, 3)); ek = cp * p[:, None] + sp * q[:, None]; M, W2, dk, h, _ = two_bone(g(S), g(W), a, b, ek); u, f = unit(M - g(S)), unit(W2 - M); rho, tr = humerus(k, Dck, u, h)
        c = tr * ((over(rho, -78, 66) / 16) ** 2 + .05 * (rho / 60) ** 2) + .8 * (1 - np.cos(ph[None] - sw[:, None] * DEG))
        if hang is None:
            Fo = R.frame_yx(f, h) @ k['Ff']; Hk = R.frame_yx(yk, f) @ k['Rs'].T if free else np.broadcast_to(H[:, None], (n, K, 3, 3)); pron, flex, dv0, _, _ = wrist(k, Fo, Hk); slk = slack_of(dv0, slack); dev = dv0 - slk
            c = c + (over(flex, -42, 48) / 14) ** 2 + .12 * (flex / 45) ** 2 + 1.4 * (over(dev, -14, 36) / 11) ** 2 + .15 * ((dev - 14) / 25) ** 2 + (over(pron, -72, 72) / 15) ** 2 + .45 * (pron / 70) ** 2
        m = ap(T(Dck), M - Pc[:, None]) + [0, 0, -.03]; ins = 1 - np.sqrt((m[..., 0] / torso[0]) ** 2 + (m[..., 2] / torso[1]) ** 2); c = c + 9 * np.clip(ins, 0, 1) * (m[..., 1] > -.25) * (m[..., 1] < .27) + 60 * np.clip(ELBOW_UP - M[..., 1], 0, .3)
        if not loop and n > 2:                                                                                                 # both ends as if the pose stood alone, so that clips meet in the same arm
            for i in (0, n - 1): c[i] = c[i] + 40 * (1 - np.cos(ph - ph[c[i].argmin()]))
        ec = ap(T(Dck), ek); reps = 3 if loop else 1; idx = np.tile(np.arange(n - 1 if loop else n), reps) if n > 1 else np.zeros(1, int); acc = c[idx[0]].copy(); back = np.zeros((len(idx), K), int)
        for t in range(1, len(idx)):
            m_ = acc[:, None] + stiff * (1 - ec[idx[t - 1]] @ ec[idx[t]].T); j = m_.argmin(0); back[t] = j; acc = m_[j, np.arange(K)] + c[idx[t]]
        path = np.empty(len(idx), int); path[-1] = acc.argmin()
        for t in range(len(idx) - 1, 0, -1): path[t - 1] = back[t, path[t]]
        if loop and n > 1: path = path[n - 1:2 * (n - 1)]; path = np.append(path, path[0])
        e = ap(Dc, unit(C.smooth(ec[np.arange(n), path], 2.0, loop))); M, W2, dh, h, miss = two_bone(S, W, a, b, e); u, f = unit(M - S), unit(W2 - M)
        if not own: clav = C.smooth_rot(clavicle(A, s, Dc, u), 1.5, loop)
        Xo = X if hang is None else None
        if free: Xn = unit(C.smooth(unit(f - y * dot(f, y)[:, None]), 1.0, loop)); X = Xn if it == 0 else unit(X + Xn + 1e-9)               # half steps, or it can flip between two solutions
        if hang is None: sn = C.smooth(slk[np.arange(n), path], 1.5, loop); sl = sn if it == 0 else (sl + sn) / 2
        if free and it >= 2 and dot(X, Xo).min() > .9998: break
        if hang is not None: H = _relaxed(k, R.frame_yx(f, h) @ k['Ff'], hang)
    Cj, S = shoulder(A, s, Dc, Pc, clav); F = R.frame_yx(y, X) if hang is None else None; H = tilt(F, sl) @ k['Rs'].T if hang is None else H; sl = sl if hang is None else 0.
    for it in range(3):                                                                                                         # let the wrist give way instead of breaking
        W = pos - ap(H, k['off']); M, W2, dh, h, miss = two_bone(S, W, a, b, e); u, f = unit(M - S), unit(W2 - M); Fo = R.frame_yx(f, h) @ k['Ff']
        if it == 2: break
        if hang is not None: H = _relaxed(k, Fo, hang); continue
        if not give: break
        pron, flex, dev, tw, bv = wrist(k, Fo, H); sl2 = C.smooth(slack_of(dev + sl, slack), 1.0, loop); d_ = sl - sl2; sl = sl2; H = H @ (k['Rs'] @ R.rz(-d_ * DEG) @ k['Rs'].T); pron, flex, dev, tw, bv = wrist(k, Fo, H); fl, dv = C.smooth(softclip(flex, -56, 60, 3) - flex, 1.4, loop), C.smooth(softclip(dev, -27, 46, 3) - dev, 1.4, loop); H = Fo @ R.axis_rot(np.broadcast_to(k['f0'], (n, 3)), tw) @ R.rotexp(bv + (fl * DEG)[:, None] * k['af'] + (dv * DEG)[:, None] * k['ad'])
    r = _result(A, s, Dc, clav, S, M, W2, u, f, h, H, e, twist_share, sl); r['miss'] = norm(r['pos'] - pos)                          # the hand is where the arm really ends
    if hang is None: r['bent'] = np.degrees(np.arccos(np.clip(dot(r['axis'], y), -1, 1)))
    return r

def roll_towards(A, s, a, ang, loop=False, want=1.):
    """a: solved arm. ang: roll about the haft (radians) that would align the edge. -> the part of it that forearm and wrist can do, smooth in time"""
    k = A.arm[s]; Fo = R.frame_yx(unit(a['wrist'] - a['elbow']), a['hinge']) @ k['Ff']; fr = np.linspace(0, 1, 13); n = len(ang); g = np.broadcast_to; Y = g(a['axis'][:, None], (n, 13, 3)); H = R.axis_rot(Y, ang[:, None] * fr) @ a['hand'][:, None]; pron, flex, dev, *_ = wrist(k, Fo[:, None], H)
    c = (over(flex, -36, 42) / 9) ** 2 + (over(pron, -66, 70) / 10) ** 2 + (over(dev, -16, 42) / 9) ** 2 + .12 * (pron / 70) ** 2 + .12 * (flex / 45) ** 2 + want * 1.6 * ((1 - fr) * ang[:, None] / 1.0) ** 2; w = np.exp(-(c - c.min(1, keepdims=True)) * 3); f = (w * fr).sum(1) / w.sum(1); return C.smooth(ang * f, 1.6, loop)

def hang(A, s, Dc, Pc, pos, swivel=0., loop=False, pose=(22, 12, 4)): return arm(A, s, Dc, Pc, pos, swivel=swivel, loop=loop, hang=pose)
def compose(A, s, Dc, Pc, clav, W, H, e, twist_share=.6, sl=0.):
    """arm from wrist position, hand orientation and elbow direction"""
    k = A.arm[s]; Cj, S = shoulder(A, s, Dc, Pc, clav); M, W2, dh, h, miss = two_bone(S, W, k['a'], k['b'], e); return _result(A, s, Dc, clav, S, M, W2, unit(M - S), unit(W2 - M), h, H, e, twist_share, sl)
def blend_arm(A, s, Dc, Pc, a, b, w, loop=False):
    """from solution a (w = 0) to b (w = 1): wrist, hand and elbow are mixed and the arm is solved again"""
    w = np.asarray(w, float); m = w[:, None]; rel = lambda x: x - Pc; W = Pc + rel(a['wrist']) * (1 - m) + rel(b['wrist']) * m; r = compose(A, s, Dc, Pc, R.rot_lerp(a['clavicle'], b['clavicle'], w), W, R.rot_lerp(a['hand'], b['hand'], w), unit(a['pole'] * (1 - m) + b['pole'] * m + 1e-9), sl=a['slack'] * (1 - w) + b['slack'] * w)
    r['miss'] = a['miss'] * (1 - w) + b['miss'] * w; r['bent'] = a['bent'] * (1 - w) + b['bent'] * w
    if 'shield_pos' in a and 'shield_pos' in b: r['shield_pos'] = a['shield_pos'] * (1 - m) + b['shield_pos'] * m
    return r

def shield_arm(A, s, Dc, Pc, u, face, up, clav=None, loop=False, fist=0.):
    """the shield is strapped to the forearm, so its orientation IS the forearm's. u = direction from shoulder to elbow"""
    r = A.rig; k = A.arm[s]; i = r.ix['shield_l']; Z = unit(face); Y = unit(up - Z * dot(up, Z)[:, None]); Rw = np.stack([cross(Y, Z), Y, Z], -1); Df = Rw @ r.Rr[i].T; u = unit(u); clav = C.smooth_rot(clavicle(A, s, Dc, u), 1.5, loop) if clav is None else clav; Cj, S = shoulder(A, s, Dc, Pc, clav)
    f = ap(Df, k['f0']); h = cross(u, f); hn = norm(h); h = unit(np.where((hn > .12)[:, None], h, C.smooth(h, 2, loop) + 1e-6)); M = S + u * k['a']; W2 = M + f * k['b']; Du = R.frame_yx(u, h) @ k['Fu']; H = Df @ R.axis_rot(np.broadcast_to(k['af'], (len(u), 3)), np.full(len(u), fist * DEG)); Fo = R.frame_yx(f, h) @ k['Ff']; pron, flex, dev, *_ = wrist(k, Fo, H); rho, tr = humerus(k, Dc, u, h)
    P = M + ap(Df, r.Pr[i] - r.p(f'lowerarm_{s}')); Rh = H @ k['Rs']
    return dict(clavicle=clav, upperarm=Du, lowerarm=Df, hand=H, socket=H, slack=np.zeros(len(u)), pos=W2 + ap(H, k['off']), axis=Rh[:, :, 1], edge=Rh[:, :, 0], elbow=M, shoulder=S, wrist=W2, miss=np.zeros(len(u)), bent=np.zeros(len(u)), pron=pron, flex=flex, dev=dev, rho=np.where(tr > .5, rho, 0), elbow_flex=np.degrees(np.arccos(np.clip(dot(u, f), -1, 1))), pole=unit(M - (S + W2) / 2), shield_pos=P)

# ----------------------------------------------------------------------------------------------------------- fingers
FPOSE = {   # degrees of curl per joint (knuckle, middle, tip) and spread. grip and flask have no numbers: those hands close until they touch
    'grip': dict(around=dict(knight=.018, oswald=.022)),                                     # radius of the sword's grip and of the mace's haft
    'flask': dict(around=dict(knight=.015, oswald=.015)),
    'fist': dict(index=(80, 96, 56), middle=(82, 98, 58), ring=(84, 98, 58), pinky=(86, 94, 56), spread=0, thumb='fist'),
    'open': dict(index=(6, 10, 6), middle=(4, 8, 5), ring=(6, 10, 6), pinky=(8, 12, 8), spread=5, thumb=(0, 4, 4, -4, 0)),
    'relaxed': dict(index=(20, 28, 14), middle=(26, 34, 18), ring=(30, 38, 20), pinky=(34, 38, 22), spread=1, thumb=(4, 12, 12, 8, 4)),
    'cast': dict(index=(-6, 24, 18), middle=(10, 30, 20), ring=(16, 34, 22), pinky=(8, 30, 20), spread=9, thumb=(-4, 14, 16, -12, 0)),
    'splay': dict(index=(-12, 6, 4), middle=(-10, 4, 4), ring=(-8, 6, 4), pinky=(-6, 8, 6), spread=13, thumb=(-6, 2, 2, -20, 0)),
}
THUMB = {   # closed thumbs, fitted once so that the pad lies on index and middle finger: turn of the first joint (axis * degrees, right hand's socket frame), bend of the other two
    .015: (-19.8, -5.6, -14.8, -3.4, 13.7), .018: (-30.2, -16.5, 1.2, -1.6, 14.0), .022: (-42.8, -27.4, 24.2, 2.5, 21.0), 'fist': (-19.7, -4.9, 32.1, 60.3, 28.8)}
THUMB_HINGE = unit(np.array([-.50, -.12, -.86])); FOURF = ('index', 'middle', 'ring', 'pinky')

def _close(J, ax, o, Y, d, lim=(95, 108, 80), start=(-10, -5, -5)):
    """curls that lay a finger round a cylinder of radius d (axis Y through o): each joint bends until its bone touches"""
    D = np.eye(3); P = J[0]; out = []; u = np.linspace(0, 1, 13)[1:]; rad = lambda x: norm((x - o) - (x - o) @ Y[:, None] * Y)
    for j in range(3):
        v = J[j + 1] - J[j]; a = np.arange(start[j], lim[j] + .5, 1.); e = ap(D @ R.axis_rot(np.broadcast_to(ax, (len(a), 3)), a * DEG), v); q = P + e[:, None] * u[None, :, None]; m = rad(q).min(1); hit = m < min(d, float(rad(P[None])[0]) - 1e-4) - 1e-4; k = int(hit.argmax()) - 1 if hit.any() else len(a) - 1; k = max(k, 0); out.append(float(a[k])); D = D @ R.axis_rot(ax[None], a[k:k + 1] * DEG)[0]; P = P + D @ v
    return out
def _fingers0(A, s):
    """{preset: {bone: rotation vector relative to the parent finger joint}}"""
    r = A.rig; k = A.arm[s]; Rs = k['Rs']; X, Y, Z = Rs.T; palm = -Z if s == 'r' else Z; o = r.p(f'weapon_{s}'); out = {}; mir = np.array([1., 1, 1]) if s == 'r' else np.array([-1., -1, 1])
    def tip(f): i = r.ix[f'{f}_03_{s}']; V = r.V[(r.W * (r.J == i)).sum(1) > .6]; d = unit(r.p(f'{f}_03_{s}') - r.p(f'{f}_02_{s}')); h = V @ d; return V[h > np.percentile(h, 92)].mean(0)
    for nm, fp in FPOSE.items():
        w = {}
        for fi, fg in enumerate(FOURF):
            J = [r.p(f'{fg}_0{j}_{s}') for j in (1, 2, 3)] + [tip(fg)]; d = unit(J[1] - J[0]); ax = unit(cross(d, palm)); cu = _close(J, ax, o, Y, fp['around'][r.who] + .0072) if 'around' in fp else fp[fg]; sp = R.axis_rot(unit(cross(d, unit(Y - d * dot(Y, d))))[None], np.array([fp.get('spread', 0) * (1.4, .3, -.8, -1.9)[fi] * DEG]))[0]
            for j in range(3): w[f'{fg}_0{j + 1}_{s}'] = R.rotvec((sp if j == 0 else np.eye(3)) @ R.axis_rot(ax[None], np.array([cu[j] * DEG]))[0])
        th = fp['around'][r.who] if 'around' in fp else fp['thumb']
        if not isinstance(th, tuple): x = THUMB[th]; h = Rs @ (THUMB_HINGE * mir); w[f'thumb_01_{s}'] = Rs @ (np.array(x[:3]) * DEG * mir); w[f'thumb_02_{s}'], w[f'thumb_03_{s}'] = h * x[3] * DEG, h * x[4] * DEG
        else:
            t1, t2 = r.p(f'thumb_01_{s}'), r.p(f'thumb_02_{s}'); d = unit(t2 - t1); ax = unit(cross(d, unit(-Y * .75 + palm * .35 + X * .1))); ac = unit(cross(d, palm)); q = lambda a, g: R.axis_rot(a[None], np.array([g * DEG]))[0]
            w[f'thumb_01_{s}'] = R.rotvec(q(ac, th[3]) @ q(d, th[4] * (1 if s == 'r' else -1)) @ q(ax, th[0])); w[f'thumb_02_{s}'], w[f'thumb_03_{s}'] = ax * th[1] * DEG, ax * th[2] * DEG
        out[nm] = w
    return out
def fingers(A, s, mix):
    """mix: {preset: weight (n,)}. -> {bone: (n,3,3)} deltas relative to the hand's delta"""
    if s not in A.fp: A.fp[s] = _fingers0(A, s)
    tot = np.maximum(sum(mix.values()), 1e-6); out = {}
    for f in R.FINGERS:
        D = None
        for j in (1, 2, 3): b = f'{f}_0{j}_{s}'; L = R.rotexp(sum((v / tot)[:, None] * A.fp[s][p][b] for p, v in mix.items())); D = L if D is None else D @ L; out[b] = D
    return out

# --------------------------------------------------------------------------------------------------- mass and balance
MASS = [  # segment, bones it spans, centre along them, fraction of body mass (Dempster / Winter)
    ('pelvis', 'pelvis', 'spine_01', .3, .142), ('spine_01', 'spine_01', 'spine_03', .6, .139), ('spine_03', 'spine_03', 'neck_01', .45, .216), ('head', 'neck_01', 'head', 1.35, .081)] + \
    [(f'{b}_{s}', f'{b}_{s}', f'{c}_{s}', k, m) for s in 'lr' for b, c, k, m in (('upperarm', 'lowerarm', .436, .028), ('lowerarm', 'hand', .43, .016), ('hand', 'weapon', .9, .006), ('thigh', 'calf', .433, .1), ('calf', 'foot', .433, .0465), ('foot', 'ball', .5, .0145))]
ARMOUR = {'knight': 1.30, 'oswald': 1.45}; WMASS = {'knight': [('weapon_r', .22, 1.4), ('shield_l', .0, 3.5)], 'oswald': [('weapon_r', 1.0, 9.0)]}          # mass at a distance along the socket's +Y, human-scale kg
BODYKG = {'knight': 80., 'oswald': 98.}
def com(rig, D, P, weapon=1.0):
    """centre of mass of body, armour and weapon, (n,3). weapon: how much of the weapon's weight he carries, 0 while its head lies on the floor"""
    M = 0; c = 0; w = np.broadcast_to(np.asarray(weapon, float), (len(D),))[:, None]
    for own, a, b, k, m in MASS:
        m = m * BODYKG[rig.who] * ARMOUR[rig.who]; off = rig.p(a) + (rig.p(b) - rig.p(a)) * k - rig.p(own); c = c + m * (P[:, rig.ix[own]] + ap(D[:, rig.ix[own]], off)); M = M + m
    for so, at, m in WMASS[rig.who]:
        i = rig.ix[so]; m = m * (w if so == 'weapon_r' else 1.); c = c + m * (P[:, i] + ap(D[:, i], rig.Rr[i][:, 1] * at)); M = M + m
    return c / M
