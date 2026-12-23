"""CC0 library clips (art/anim/library/*.glb, T-pose rig) as control channels on our rigs. Pure numpy.

    w = lib('oswald', 'walk-large')                    # -> Ctl at 60 fps
    w = w.retime((0, 0), (40, 70)).exaggerate(pelvis=1.3, chest=1.2).mirror().lock_feet()
    c.use(w)                                           # everything the clip file does not key itself
Arms are stored relative to the chest, feet in clip space, so they can be laid under other bodies.
"""
import os, re
import numpy as np
import rig as R, curves as C, solve as S
from rig import unit, norm, dot, cross, ap, T, FPS, ROOT, smoothstep
DIR = os.path.join(ROOT, 'art/anim/library'); DEG = np.pi / 180
CYCLES = re.compile('walk|run|jog|sprint|strafe|idle|swim')                      # library clips that were made as loops
NEXT = {'upperarm': 'lowerarm', 'lowerarm': 'hand', 'thigh': 'calf', 'calf': 'foot'}

def cubic(y, q, loop=False):
    """Catmull-Rom through samples y at fractional positions q (axis 0)"""
    y = np.asarray(y, float); n = len(y)
    if n == 1: return np.repeat(y, len(q), 0)
    i = np.clip(np.floor(q).astype(int), 0, n - 2); u = (np.asarray(q, float) - i).reshape((-1,) + (1,) * (y.ndim - 1)); g = (lambda k: y[k % (n - 1)]) if loop else (lambda k: y[np.clip(k, 0, n - 1)]); a, b, c, d = g(i - 1), y[i], y[i + 1], g(i + 2) if not loop else y[np.where(i + 2 > n - 1, i + 2 - (n - 1), i + 2)]
    if not loop: a = np.where((i > 0).reshape(u.shape), a, 2 * b - c); d = np.where((i < n - 2).reshape(u.shape), d, 2 * c - b)
    return b + .5 * u * (c - a + u * (2 * a - 5 * b + 4 * c - d + u * (3 * (b - c) + d - a)))
def cubic_rot(M, q, loop=False):
    k = R.continuous(R.quat(M)); return R.mat(cubic(k, q, loop and dot(k[0], k[-1]) > .9))

def _source(name, loop=False):
    """-> world rotation and position of every library bone at 60 fps, its rest pose, number of frames, is it a closed loop"""
    p = os.path.join(DIR, name + '.glb')
    if not os.path.exists(p):
        import difflib; have = sorted(f[:-4] for f in os.listdir(DIR) if f.endswith('.glb')); raise C.Mistake(f"no library clip '{name}'. Close: {' '.join(difflib.get_close_matches(name, have, 6, .3))}")
    g = R.GLB(p); an = g.j['animations'][0]; ch = {}; tmax = 0; dt = 1.
    for c in an['channels']:
        s = an['samplers'][c['sampler']]; t = g.acc(s['input']).astype(float); ch[c['target']['node'], c['target']['path']] = (t, g.acc(s['output']).astype(float), s.get('interpolation', 'LINEAR')); tmax = max(tmax, t[-1]); dt = min(dt, np.diff(t).min()) if len(t) > 2 else dt
    fps = min((24, 30, 60), key=lambda f: abs(1 / f - dt)); m = int(round(tmax * fps)) + 1; tk = np.arange(m) / fps; trs = {}; key = {}
    for (i, path), (k, v, itp) in ch.items():
        v = R.continuous(v) if path == 'rotation' else v; j = np.clip(np.searchsorted(k, tk + 1e-5, 'right') - 1, 0, max(len(k) - 2, 0)); u = np.zeros(m) if len(k) < 2 or itp == 'STEP' else np.clip((tk - k[j]) / (k[j + 1] - k[j]), 0, 1); w = v[j] * (1 - u[:, None]) + v[np.minimum(j + 1, len(k) - 1)] * u[:, None]
        key[i, path] = w / norm(w)[:, None] if path == 'rotation' else w
    if loop and m > 3:                                                                                                 # some cycles end with their first key, others leave the way back to it out
        rot = [w for (_, path), w in key.items() if path == 'rotation']; ang = lambda a, b: np.mean([2 * np.degrees(np.arccos(np.clip(abs((w[a] * w[b]).sum()), 0, 1))) for w in rot]); gap, step = ang(0, -1), (ang(0, 1) + ang(-2, -1)) / 2; loop = gap < max(3 * step, 4)
        if loop: key = {k: np.concatenate([w if gap > .5 * step else w[:-1], w[:1] * (np.sign((w[0] * w[-1]).sum()) if k[1] == 'rotation' else 1)]) for k, w in key.items()}; m += gap > .5 * step
    n = int(round((m - 1) / fps * FPS)) + 1; q = np.linspace(0, m - 1, n) if loop else np.clip(np.arange(n) / FPS * fps, 0, m - 1)
    for i in range(len(g.nodes)):
        t0, r0 = g.trs(i); t = np.repeat(t0[None], n, 0); r = np.repeat(r0[None], n, 0)
        for path in ('translation', 'rotation'):
            if (i, path) not in key: continue
            w = key[i, path]; w = cubic(w, q, loop and (path != 'rotation' or dot(w[0], w[-1]) > 0)); t, r = (w, r) if path == 'translation' else (t, w)
        trs[i] = (t, r)
    W, X = g.world(trs); W0, X0 = g.world(); nm = g.name; f = lambda A: {nm[i]: A[i] for i in range(len(nm))}; return f(W), f(X), f(W0), f(X0), n, loop

_cache = {}
def _elbow(e, s, loop=False):
    """direction in which an elbow points, from its distance to the line shoulder-wrist (n,3). A straight arm points nowhere: there its neighbours in time decide, so it cannot flip"""
    w = np.clip((norm(e) - .02) / .04, 0, 1)[:, None]; return unit(unit(e + 1e-9) * w + unit(C.smooth(e, 6., loop) + S.ELBOW * [1 if s == 'l' else -1, 1, 1] * .006) * (1 - w) + 1e-9)
def load(who, name, loop=None):
    """loop: closed without a seam. Default: everything that is called walk, run, strafe, idle and so on"""
    loop = bool(CYCLES.search(name)) if loop is None else loop
    if (who, name, loop) in _cache: return _cache[who, name, loop].copy()
    rig = R.Rig(who); A = S.Anatomy(rig); W, X, W0, X0, n, closed = _source(name, loop); p = rig.p
    # rest alignment: our A-pose bone -> the library's T-pose
    Al = {b: np.eye(3) for b in rig.names}; bas = lambda d, ac: R.frame_yx(d, cross(d, cross(ac, d)))
    def hb(P, s): m, i, k = f'middle_01_{s}', f'index_01_{s}', f'pinky_01_{s}'; return R.frame_yx(P(m) - P(f'hand_{s}'), P(i) - P(k))
    for s in 'lr':
        for b, nx in NEXT.items(): Al[f'{b}_{s}'] = R.rot_between(p(f'{nx}_{s}') - p(f'{b}_{s}'), X0[f'{nx}_{s}'] - X0[f'{b}_{s}'])
        Al[f'hand_{s}'] = hb(lambda b: X0[b], s) @ hb(p, s).T
        for f in R.FINGERS:
            for k in (1, 2, 3):
                b = f'{f}_0{k}_{s}'; nx = f'{f}_0{k + 1}_{s}'
                if k < 3: a_, b_ = p(nx) - p(b), X0[nx] - X0[b]
                else: a_, b_ = p(b) - p(f'{f}_02_{s}'), X0[b] - X0[f'{f}_02_{s}']
                Al[b] = R.rot_between(Al[f'hand_{s}'] @ a_, b_) @ Al[f'hand_{s}']
    D = {b: W[b] @ W0[b].T @ Al[b] for b in rig.names if b in W}; k = p('pelvis')[1] / X0['pelvis'][1]; a = {}
    a['root'] = k * (X['root'] - X0['root']) * [1, 0, 1]; a['pelvis_p'] = p('pelvis') + k * (X['pelvis'] - X0['pelvis']); a['pelvis'], a['chest'], a['head'] = D['pelvis'], D['spine_03'], D['head']
    for b in ('spine_01', 'spine_02', 'neck_01'): a[b] = D[b]
    P1 = a['pelvis_p'] + ap(D['pelvis'], p('spine_01') - p('pelvis')); P2 = P1 + ap(D['spine_01'], p('spine_02') - p('spine_01')); Pc = P2 + ap(D['spine_02'], p('spine_03') - p('spine_02')); Dc = D['spine_03']; rel = lambda x: ap(T(Dc), x)
    for s in 'lr':
        sg = 1 if s == 'l' else -1; f, th = f'foot_{s}', f'thigh_{s}'; an = k * X[f]; an = an + [sg * (abs(p(th)[0]) - k * abs(X0[th][0])), p(f)[1] - k * X0[f][1], 0]; a[f'ank_{s}'], a[f'foot_{s}'], a[f'toe_{s}'] = an, D[f], D[f'ball_{s}']
        H, K = k * X[th], k * X[f'calf_{s}']; d = unit(k * X[f] - H); e = K - H; e = e - d * dot(e, d)[:, None]; fw = ap(D[f], S.FWD) * [1, 0, 1] + 1e-9; w = np.clip((norm(e) - .02) / .04, 0, 1)[:, None]; a[f'pole_{s}'] = unit(unit(e) * w + unit(fw - d * dot(fw, d)[:, None]) * (1 - w) + 1e-9)
        Cj = Pc + ap(Dc, p(f'clavicle_{s}') - p('spine_03')); Sh = Cj + ap(D[f'clavicle_{s}'], p(f'upperarm_{s}') - p(f'clavicle_{s}')); E = Sh + ap(D[f'upperarm_{s}'], p(f'lowerarm_{s}') - p(f'upperarm_{s}')); Wr = E + ap(D[f'lowerarm_{s}'], p(f'hand_{s}') - p(f'lowerarm_{s}'))
        d = unit(Wr - Sh); e = E - Sh; e = e - d * dot(e, d)[:, None]; hb_ = D[f'upperarm_{s}'] @ T(np.broadcast_to(np.eye(3), D[f'upperarm_{s}'].shape)); a[f'clav_{s}'] = T(Dc) @ D[f'clavicle_{s}']; a[f'wrist_{s}'] = rel(Wr - Pc); a[f'hand_{s}'] = T(Dc) @ D[f'hand_{s}']; a[f'elbow_{s}'] = _elbow(rel(e), s, closed)
        for f in R.FINGERS:
            for j in (1, 2, 3): b = f'{f}_0{j}_{s}'; a[b] = T(D[f'hand_{s}']) @ D[b]
    c = Ctl(who, name, a, n); c.loop = closed; c.contacts(); _cache[who, name, loop] = c; return c.copy()

class Ctl:
    ROT = lambda s, k: s.a[k].ndim == 3
    def __init__(s, who, name, a, n): s.who, s.name, s.a, s.n, s.loop = who, name, a, n, False; s.rig = R.Rig(who); s.A = S.Anatomy(s.rig); s.speed, s.heading, s.slip = 0., 0., np.zeros(3)
    def copy(s): c = Ctl(s.who, s.name, dict(s.a), s.n); c.loop, c.speed, c.heading, c.slip = s.loop, s.speed, s.heading, s.slip; return c
    def _map(s, q):
        for k, v in s.a.items(): s.a[k] = (v[np.clip(np.round(q).astype(int), 0, s.n - 1)] if v.dtype == bool else cubic_rot(v, q, s.loop) if v.ndim == 3 else cubic(v, q, s.loop))
        k = (q[-1] - q[0]) / max(len(q) - 1, 1); s.speed, s.slip = s.speed * k, s.slip * k; s.n = len(q); return s                     # played slower = walks slower
    def fit(s, n, loop=False):
        """resampled to n frames (stretches or squeezes)"""
        c = s.copy(); return c if n == c.n else c._map(np.linspace(0, c.n - 1, n))
    def retime(s, *pairs):
        """(library frame, new frame) pairs, straight lines in between with rounded corners. The last pair sets the new length"""
        p = np.array(sorted(pairs), float); m = int(round(p[-1, 1])) + 1; q = np.interp(np.arange(m), p[:, 1], p[:, 0]); e = q[[0, -1]]; q = C.smooth(q, 2.0); q[0], q[-1] = e; return s.copy()._map(np.clip(q, 0, s.n - 1))
    def stretch(s, k): return s.copy()._map(np.linspace(0, s.n - 1, int(round((s.n - 1) * k)) + 1))
    def cut(s, a, b): c = s.copy(); c.a = {k: v[int(a):int(b) + 1] for k, v in c.a.items()}; c.n = int(b) - int(a) + 1; c.loop = False; return c
    def mirror(s):
        """left and right swapped"""
        c = s.copy(); M = np.diag([-1., 1, 1]); o = {}
        for k, v in s.a.items(): kk = k[:-1] + ('r' if k.endswith('l') else 'l') if k[-2:] in ('_l', '_r') else k; o[kk] = v if v.dtype == bool else M @ v @ M if v.ndim == 3 else v * [-1, 1, 1] if v.ndim == 2 else v
        c.a = o; c.slip = s.slip * [-1, 1, 1]; c.heading = -s.heading if s.heading != 180 else 180.; return c
    def exaggerate(s, pelvis=1., chest=1., head=1., bob=1., arms=1., about=None):
        """bigger swings around the average pose. bob = vertical pelvis travel"""
        c = s.copy()
        for k, f in (('pelvis', pelvis), ('chest', chest), ('spine_01', (pelvis + chest) / 2), ('spine_02', (pelvis + chest) / 2), ('neck_01', head), ('head', head)):
            if f == 1: continue
            v = c.a[k]; m = R.mat(R.continuous(R.quat(v)).mean(0)); c.a[k] = m @ R.rotexp(R.rotvec(m.T @ v) * f)
        if bob != 1: p = c.a['pelvis_p'].copy(); p[:, 1] = p[:, 1].mean() + (p[:, 1] - p[:, 1].mean()) * bob; c.a['pelvis_p'] = p
        if arms != 1:
            for d in 'lr': w = c.a[f'wrist_{d}']; c.a[f'wrist_{d}'] = w.mean(0) + (w - w.mean(0)) * arms
        return c
    def crouch(s, d): c = s.copy(); c.a['pelvis_p'] = c.a['pelvis_p'] - [0, d, 0]; return c
    def turn(s, pelvis=0., chest=0., head=0., lean=0., bend=0.):
        """constant extra turn / lean / bend in degrees, e.g. to carry a walk with the shield side forward"""
        c = s.copy(); O = lambda t, b=0., l=0.: R.ry(-t * DEG) @ R.rx(b * DEG) @ R.rz(l * DEG)
        c.a['pelvis'] = O(pelvis) @ c.a['pelvis']; c.a['chest'] = O(chest, bend, lean) @ c.a['chest']; c.a['spine_01'] = O(pelvis + (chest - pelvis) * .34, bend * .34, lean * .34) @ c.a['spine_01']; c.a['spine_02'] = O(pelvis + (chest - pelvis) * .68, bend * .68, lean * .68) @ c.a['spine_02']; c.a['neck_01'] = O((chest + head) / 2, bend / 2) @ c.a['neck_01']; c.a['head'] = O(head) @ c.a['head']; return c
    def veer(s, heading, hips=None, feet=None, chest=0., head=0.):
        """the legs carry him somewhere else while he keeps looking ahead: a run becomes a strafe. heading = where he goes (90 right, -90 left).
        hips, feet = how far pelvis and feet turn that way (default 45 and 72 % of it), chest and head likewise (default not at all)"""
        c = s.copy(); d = (heading - s.heading + 180) % 360 - 180; hips = .45 * d if hips is None else hips; feet = .72 * d if feet is None else feet; O = lambda t: R.ry(-t * DEG); P = c.a['pelvis_p']; m = P.mean(0) * [1, 0, 1]; go = lambda x: m + ap(O(d), x - m)
        for e in 'lr':
            k = s.A.leg[e]; F = c.a[f'foot_{e}']; ball = go(c.a[f'ank_{e}'] + ap(F, k['B'] - k['A'])); F = O(feet) @ F; c.a[f'foot_{e}'], c.a[f'toe_{e}'], c.a[f'pole_{e}'] = F, O(feet) @ c.a[f'toe_{e}'], ap(O((feet + hips) / 2), c.a[f'pole_{e}']); c.a[f'ank_{e}'] = ball - ap(F, k['B'] - k['A'])
        c.a['pelvis_p'] = go(P); c.heading = 180. if abs(heading) == 180 else float(heading); c.slip = O(d) @ s.slip; return c.turn(pelvis=hips, chest=chest, head=head)
    def reverse(s):
        """played backwards: a walk or run ahead becomes one to the back"""
        c = s.copy(); c.a = {k: v[::-1].copy() for k, v in s.a.items()}; h = (s.heading + 360) % 360 - 180; c.heading = 180. if h == -180 else h; c.slip = -s.slip; return c
    def blend(s, o, w, parts=None):
        """towards the clip o. w: number or array, 1 = all o"""
        c = s.copy(); o = o.fit(s.n); w = np.broadcast_to(np.asarray(w, float), (s.n,)); m = w[:, None]
        for k, v in c.a.items():
            if parts and not any(k.startswith(p) for p in parts): continue
            c.a[k] = np.where(w > .5, o.a[k], v) if v.dtype == bool else R.rot_lerp(v, o.a[k], w) if v.ndim == 3 else v * (1 - m) + o.a[k] * m
        return c
    def then(s, o, fade=8):
        """this clip, then o, crossfaded over `fade` frames. o continues from where the root is"""
        n = s.n + o.n - fade; r = s.a['root'][-1] - 0 * o.a['root'][0]; w = smoothstep(np.arange(n), s.n - fade, s.n - 1); ia = np.minimum(np.arange(n), s.n - 1); ib = np.clip(np.arange(n) - (s.n - fade), 0, o.n - 1); x = Ctl(s.who, s.name + '+' + o.name, {k: v[ia] for k, v in s.a.items()}, n); y = Ctl(o.who, o.name, {k: v[ib] for k, v in o.a.items()}, n)
        for k in ('root', 'pelvis_p', 'ank_l', 'ank_r'): y.a[k] = y.a[k] + r
        return x.blend(y, w)
    def loopify(s, k=8):
        """closes a loop that is not one yet: what is missing between the last and the first pose is added over the last k frames, the motion itself runs on"""
        if s.loop: return s.copy()
        c = s.copy(); w = smoothstep(np.arange(s.n), s.n - 1 - k, s.n - 1)
        for key, v in c.a.items():
            if v.dtype == bool: continue
            c.a[key] = v @ R.rotexp(R.rotvec(v[-1].T @ v[0]) * w[:, None]) if v.ndim == 3 else v + (v[0] - v[-1]) * w[:, None] if v.ndim == 2 else v
        c.loop = True; return c
    def soft(s, sigma, parts=('pelvis', 'chest', 'spine', 'neck', 'head')):
        """low-pass on some channels, e.g. to calm a jittery source"""
        c = s.copy()
        for k, v in c.a.items():
            if v.dtype != bool and any(k.startswith(p) for p in parts): c.a[k] = C.smooth_rot(v, sigma, s.loop) if v.ndim == 3 else C.smooth(v, sigma, s.loop)
        return c
    # ---- feet
    def _sole(s, d):
        k = s.A.leg[d]; an, F = s.a[f'ank_{d}'], s.a[f'foot_{d}']; return an + ap(F, k['B'] - k['A']) - [0, k['sole'], 0], an + ap(F, k['heel'] - k['A'])
    def contacts(s, height=.022, still=.6):
        """marks when each foot stands (low, and at rest on the ground) and measures how fast and where an in-place walk goes: speed in m/s, heading 0 ahead, 90 right, -90 left, 180 back"""
        lows, sps, v = {}, {}, []
        for d in 'lr':
            b, h = s._sole(d); up = np.minimum(b[:, 1], h[:, 1]) > height; sp = (np.gradient(b, axis=0) if not s.loop else np.gradient(np.concatenate([b[-2:-1], b, b[1:2]]), axis=0)[1:-1]) * FPS if s.n > 2 else b * 0; st = (~up) & (b[:, 1] < height) if (~up).any() else ~up; lows[d], sps[d] = ~up, sp; v.append(sp[st]) if st.any() else None
        m = np.median(np.concatenate(v), 0) if v else np.zeros(3); fast = np.hypot(m[0], m[2]); run = fast > 2.5                       # running: short contacts, the foot is never quite at rest
        for d in 'lr':
            if run: b, h = s._sole(d); lows[d] = np.minimum(b[:, 1], h[:, 1]) < .03
            st = lows[d] & (C.smooth(norm((sps[d] - m) * [1, 0, 1]), 1., s.loop) < (.45 * fast if run else still))                               # a foot that brushes over the floor does not stand
            for on, least in ((False, 3), (True, 4), (False, 5)) if run else ((True, 7), (False, 5)):                     # no contact below 7 frames (running 4), no hop below 5
                i = 0
                while i < s.n:
                    j = i
                    while j < s.n and st[j] == st[i]: j += 1
                    if st[i] == on and j - i < least and i > 0 and j < s.n: st[i:j] = not on
                    i = j
            up = np.nonzero(~st)[0]
            for g in (np.split(up, np.nonzero(np.diff(up) > 1)[0] + 1) if len(up) else []):                              # it never left the floor and hardly moved: it stood all the time
                if g[0] > 0 and g[-1] < s.n - 1 and lows[d][g].all() and np.linalg.norm(((sps[d][g] - m) * [1, 0, 1]).sum(0)) / FPS < .10: st[g] = True
            b, h = s._sole(d); y = np.minimum(b[:, 1], h[:, 1]); N = s.n - 1; was = st.copy()                             # it stands as soon as it has come down, even if the source still skids for a few frames
            for i in np.nonzero(was & ~np.concatenate([[was[N - 1] if s.loop else True], was[:-1]]))[0]:
                gap = next((j for j in range(1, 12) if (was[(i - j) % N] if s.loop else i - j < 0 or was[i - j])), 12) - 1
                for j in range(1, min(5, gap - 5) + 1):                                                                    # but a step keeps at least 5 frames
                    q = (i - j) % N if s.loop else i - j
                    if q < 0 or was[q] or abs(y[q] - y[i]) > .007: break
                    st[q] = True
            if s.loop: st[-1] = st[0]
            s.a[f'air_{d}'] = ~st
        h = float(np.degrees(np.arctan2(m[0], -m[2]))) if np.hypot(m[0], m[2]) > .12 else 0.; r = 90. * round(h / 90); h = r if abs(h - r) < 20 else h; s.heading = 180. if h == -180 else h; h = np.radians(s.heading)
        s.slip = m; s.speed = float(m[0] * np.sin(h) - m[2] * np.cos(h)); return s
    @property
    def way(s): return 'on the spot' if abs(s.speed) < .12 else f'{s.speed:.2f} m/s ' + {0.: 'forward', 180.: 'backward', 90.: 'to the right', -90.: 'to the left'}.get(s.heading, f'towards {s.heading:.0f} degrees')
    def stride(s, k):
        """longer or shorter steps, along the way he walks"""
        c = s.copy(); h = np.radians(s.heading); u = np.array([-np.sin(h), 0, np.cos(h)]); m = (c.a['ank_l'] + c.a['ank_r']).mean(0) / 2
        for d in 'lr': x = c.a[f'ank_{d}']; c.a[f'ank_{d}'] = x + u * ((x - m) @ u)[:, None] * (k - 1)
        c.speed, c.slip = s.speed * k, s.slip * k; return c                                                              # when a foot stands does not change
    def lock_feet(s, speed=None, heading=None, fade=8, floor=True, lift=8, corner=1.0, clear=0.):
        """standing feet stand still. In walks the planted foot moves with the ground at exactly this speed (m/s) and heading, default: the clip's own.
        fade, lift = frames before and after a contact over which the correction along the floor and in height comes and goes. corner = how round the path is where a foot takes off.
        clear = height in metres that a foot reaches at least in the middle of a step, for sources that drag it over the floor"""
        c = s.copy(); c.speed = s.speed if speed is None else float(speed); c.heading = s.heading if heading is None else float(heading); h = np.radians(c.heading); v = np.array([-np.sin(h), 0, np.cos(h)]) * c.speed / FPS; n = s.n; t = np.arange(n)
        for d in 'lr':
            an = c.a[f'ank_{d}'].copy(); b, h = c._sole(d); piv = np.where((b[:, 1] <= h[:, 1] + .004)[:, None], b, b); g = piv + v * t[:, None]; st = ~c.a[f'air_{d}']; off = np.zeros((n, 3)); wt = np.zeros(n); runs = []; i = 0
            while i < n:
                if not st[i]: i += 1; continue
                j = i
                while j < n and st[j]: j += 1
                runs.append((i, j)); i = j
            if s.loop and len(runs) > 1 and runs[0][0] == 0 and runs[-1][1] == n: runs[-1] = (runs[-1][0], n + runs[0][1] - 1); runs.pop(0)                 # a stance that wraps around the loop
            acc = np.zeros((n, 3)); w = np.zeros(n)
            for a_, b_ in runs:
                k = np.arange(a_, b_); kk = k % (n - 1) if s.loop else k; gg = piv[kk] + v * k[:, None]; tgt = np.median(gg, 0); lo, hi = a_ - fade, b_ + fade
                for q in range(lo, hi):
                    r = q % (n - 1) if s.loop else q
                    if r < 0 or r >= n: continue
                    u = 1. if a_ <= q < b_ else float(smoothstep(q, lo - 1, a_) * (1 - smoothstep(q, b_ - 1, hi))); ref = tgt - v * q; dlt = (ref - piv[r]) * [1, 0, 1] if a_ <= q < b_ else ((tgt - v * np.clip(q, a_, b_ - 1)) - piv[int(np.clip(q, a_, b_ - 1)) % ((n - 1) if s.loop else n)]) * [1, 0, 1]
                    acc[r] += dlt * u; w[r] += u
            off = acc / np.maximum(w, 1)[:, None]
            if s.loop: off[-1] = off[0]
            an = an + off; at = (lambda q: q % (n - 1)) if s.loop else (lambda q: q); k = np.zeros(n)
            for a_, b_ in runs:                                                                                          # round the corner where the foot takes off or touches down, a hard one makes the knee pop
                for e in (a_ - .5, b_ - .5):
                    for q in range(int(e - 6), int(e + 7)):
                        if s.loop or 0 <= q < n: k[at(q)] = max(k[at(q)], np.exp(-.5 * ((q - e) / 2.2) ** 2))
            if s.loop: k[-1] = k[0]
            if corner: e = (C.smooth(an, corner, s.loop) - an) * k[:, None] * [1, 0, 1]; an = an + e * np.minimum(1, .009 / np.maximum(norm(e), 1e-9))[:, None]                  # never more than 9 mm: a planted foot must not slide
            c.a[f'ank_{d}'] = an; b, h = c._sole(d); lo = np.minimum(b[:, 1], h[:, 1])
            if not floor: continue
            dy = np.zeros(n); both = np.zeros(n)
            for a_, b_ in runs:                                                                                          # the height is handed back slowly while the foot rises, or the knee pops
                for q in [*range(a_ - lift, a_), *range(b_, b_ + lift)]:
                    if s.loop or 0 <= q < n: e, u = (a_, a_ - q) if q < a_ else (b_ - 1, q - b_ + 1); f = float(1 - smoothstep(u, 0, lift + 1)); dy[at(q)] += -lo[at(e)] * f; both[at(q)] += f
            dy = dy / np.maximum(both, 1)
            if s.loop: dy[-1] = dy[0]
            an[:, 1] += C.smooth(np.where(st, -lo, np.maximum(dy, -lo)), 1.2, s.loop); c.a[f'ank_{d}'] = an
            if not clear: continue
            b, h = c._sole(d); lo = np.minimum(b[:, 1], h[:, 1]); up = np.zeros(n)
            for i, (a_, b_) in enumerate(runs):
                nx = runs[i + 1][0] if i + 1 < len(runs) else runs[0][0] + n - 1 if s.loop else None
                if nx is None or nx <= b_: continue
                q = np.arange(b_, nx); k = q % (n - 1) if s.loop else q; up[k] = np.maximum(0, clear * np.sin(np.pi * (q - b_ + 1) / (nx - b_ + 1)) - lo[k])
            if s.loop: up[-1] = up[0]
            an[:, 1] += C.smooth(up, 1.5, s.loop)
        return c

def names(like=''): return sorted(f[:-4] for f in os.listdir(DIR) if f.endswith('.glb') and like in f)
