"""Pictures of a solved clip: contact sheet, strobe, arc plot, charts. Used by the command line tool, see README.md"""
import numpy as np, os
from concurrent.futures import ThreadPoolExecutor
import rig as R, draw as G, curves as C
from rig import unit, norm, dot, cross, ap, T, FPS
from draw import text, polyline, disc, rect, heat, INK, DIM, BG, Cam

STICK = [('pelvis', 'spine_03'), ('spine_03', 'neck_01'), ('neck_01', 'head')] + [(f'{a}_{s}', f'{b}_{s}') for s in 'lr' for a, b in (('clavicle', 'upperarm'), ('upperarm', 'lowerarm'), ('lowerarm', 'hand'), ('hand', 'middle_01'), ('thigh', 'calf'), ('calf', 'foot'), ('foot', 'ball'))]
VIEWS = ('q', 'side', 'top')

class Data:
    """what the pictures need from a clip, small enough to send to a worker process"""
    def __init__(d, c):
        d.who, d.name, d.N, d.loop = c.who, c.name, c.N, c.loop; d.D = R.add_helpers(c.rig, c.D.copy()).astype(np.float32); d.P = c.P.astype(np.float32); d.tip, d.grip = c.tip_path(); d.root = c.root_p; d.ev = [(t, n, k) for t, n, k in c.ev]; d.ft = {s: dict(air=c.ft[s]['air'], slide=c.ft[s]['slide']) for s in 'lr'}
        d.flask = c.hand_r.ev(c.q).get('flask', np.zeros(c.N + 1)) > .5; d.tip = np.where(d.flask[:, None], d.grip + (d.tip - d.grip) * (.082 / c.tip), d.tip)                        # the mouth of the flask instead of a sword nobody sees
        d.sp = norm(np.gradient(d.tip, axis=0)) * FPS if c.N else np.zeros(1); k = np.nonzero(np.diff(d.flask.astype(int)))[0]; d.sp[[j for i in k for j in (i, i + 1)]] = 0; d.speed = c.speed if c.loop else 0.
    def weapons(d, i): w = list(G.WEAPONS[d.who]); return (['flask'] + w[1:]) if d.flask[i] else w
    def marks(d, i): return [n for t, n, _ in d.ev if i - .5 <= t < i + .5]

def pick(d, k):
    """k frames, half of them by time and half by how far the weapon and the body travel, so fast parts get more pictures"""
    n = d.N + 1
    if k >= n: return list(range(n))
    b = norm(np.gradient(d.P, axis=0)).mean(1) if n > 1 else np.zeros(n); w = norm(np.gradient(d.tip, axis=0)) if n > 1 else np.zeros(n); m = 1.0 / n + .7 * w / max(w.sum(), 1e-6) + .5 * b / max(b.sum(), 1e-6)
    if d.loop: m = np.ones(n)
    s = np.concatenate([[0], np.cumsum((m[1:] + m[:-1]) / 2)]); s /= s[-1]; f = [int(round(x)) for x in np.interp(np.linspace(0, 1, k + (1 if d.loop else 0)), s, np.arange(n))]
    if d.loop: f = f[:-1]
    for i in range(1, len(f)): f[i] = max(f[i], f[i - 1] + 1)
    for i in range(len(f) - 1, -1, -1): f[i] = min(f[i], n - 1 - (len(f) - 1 - i))
    return f
def parse_frames(d, spec):
    """'12' = that many, '0,10,18-30/2,44' = these, 'hit_on' or 'hit_on-6' style names work too"""
    if spec is None: return pick(d, 12)
    spec = str(spec)
    if spec.isdigit(): return pick(d, int(spec))
    ev = {n: t for t, n, _ in reversed(d.ev)}; out = []; isnum = lambda x: x.replace('.', '', 1).isdigit()
    for p in spec.split(','):
        st = 1
        if '/' in p: p, st = p.split('/')
        name = next((n for n in sorted(ev, key=len, reverse=True) if p.startswith(n)), None)
        if name: r = p[len(name):]; out.append(int(round(ev[name] + (float(r) if r else 0)))); continue
        a, _, b = p.partition('-')
        if not isnum(a) or b and not isnum(b) or not str(st).isdigit(): raise C.Mistake(f"--frames: '{p}' is no frame and no event of this clip. Its events: {' '.join(ev) or 'none'}")
        out += list(range(int(float(a)), int(float(b)) + 1, int(st))) if b else [int(float(a))]
    return [int(np.clip(f, 0, d.N)) for f in out]

def framing(d, frames, view, W, H, pad=1.06, follow=True):
    """centre offset from the root and visible height so that every shown frame fits"""
    cam = Cam(view, (0, 0, 0), 1, W, H); lo, hi = np.full(2, 1e9), np.full(2, -1e9)
    for i in frames:
        o = d.root[i] if follow else d.root[0] * 0; r = .19 if d.who == 'oswald' else .03; pts = [d.P[i] - o] + [np.array([d.tip[i] + e for e in r * np.vstack([np.eye(3), -np.eye(3)])]) - o, [d.tip[i] - o + (d.tip[i] - d.grip[i]) * (.38 if d.who == 'oswald' else 0)]]; p = np.concatenate(pts); p = np.concatenate([p, [p[:, :].max(0) * [0, 1, 0] + [d.P[i, d.ih, 0] - o[0], .17, d.P[i, d.ih, 2] - o[2]]]]) if hasattr(d, 'ih') else p
        x, y = p @ cam.r, p @ cam.u; lo = np.minimum(lo, [x.min() - .08, y.min() - .06]); hi = np.maximum(hi, [x.max() + .08, y.max() + .10])
    s = max(hi[1] - lo[1], (hi[0] - lo[0]) * H / W) * pad; m = (lo + hi) / 2; return cam.r * m[0] + cam.u * m[1], max(s, 1.2)

def _cell(a):
    d, i, view, W, H, center, span, opt = a; zoom = opt.get('zoom'); b = _body(d.who, bool(zoom)); o = d.root[i] * (1 if opt.get('follow', True) else 0)
    if zoom: r = b.rig; k = r.ix[zoom[0]]; cam = Cam(view, d.P[i, k] + d.D[i, k] @ (r.Pr[r.ix[zoom[0].replace('hand', 'middle_01')]] - r.Pr[k]) * .8, zoom[1], W, H)
    elif view == 'game': cam = game_cam(d, i, W, H)
    else: cam = Cam(view, center + o, span, W, H)
    im = G.picture(b.parts(d.D[i], d.P[i], d.weapons(i)), cam)
    k = max(0, i - opt.get('tail', 12)); k = max([k] + [j + 1 for j in range(k, i) if d.flask[j] != d.flask[j + 1]]); p, _ = cam.project(d.tip[k:i + 1])
    if len(p) > 1: polyline(im, p, heat(d.sp[k:i + 1] / opt['vmax']), 2.2, np.linspace(.15, .95, len(p)))
    mk = d.marks(i); text(im, 5, 3, f'{i}', INK, 'm'); text(im, 5 + 11 * len(str(i)) + 6, 8, f'{i / FPS:.3f}s', DIM)
    for j, m in enumerate(mk): text(im, W - 5, 4 + 14 * j, m, G.GOLD if m in ('hit_on', 'impact', 'shockwave') else [.6, .8, .9], align='r')
    for s, x, c in (('l', 6, G.BLUE), ('r', 20, G.ORANGE)):
        y = H - 12; st = d.ft[s]; col = c if not st['air'][i] else np.array([.22, .22, .24]); disc(im, x + 4, y, 4.5, col); disc(im, x + 4, y, 2, BG) if st['slide'][i] else None
    im[:, -1] = .06; im[-1] = .06; return im
_bodies = {}
def _body(who, fine=False):
    if (who, fine) not in _bodies: _bodies[who, fine] = G.Body(who, fine=fine)
    return _bodies[who, fine]
def game_cam(d, i, W, H):
    """knight: over the shoulder like the lock-on camera. oswald: how the player sees him, half as tall and a few steps away"""
    r = d.root[i]
    if d.who == 'knight': return Cam('game', r + [0, 1.15, .9], 0, W, H, eye=r + [.55, 2.0, -3.3], fov=48)
    return Cam('game', r * .5 + [0, 1.05, 0], 0, W, H, eye=[-.35, .95, 3.1], fov=48)

_pool = None
def pool():
    global _pool
    if _pool is None: _pool = ThreadPoolExecutor(6)
    return _pool
def sheet(d, frames, views=VIEWS, size=(260, 300), cols=6, follow=True, tail=12, par=True, title=None, zoom=None):
    """zoom=(bone, metres): follow one bone instead of the whole figure, e.g. ('hand_l', .4) to look at the fingers"""
    d.ih = R.Rig(d.who).ix['head']; _body(d.who, bool(zoom)); W, H = size; jobs = []; vmax = max(12., float(np.percentile(d.sp, 99))); cols = min(cols, len(frames))
    for v in views:
        c, s = framing(d, frames, v, W, H, follow=follow) if v != 'game' and not zoom else (np.zeros(3), 1)
        jobs += [(d, i, v, W, H, c, s, dict(follow=follow, tail=0 if zoom else tail, vmax=vmax, zoom=zoom)) for i in frames]
    ims = list(pool().map(_cell, jobs)) if par and len(jobs) > 5 else [_cell(j) for j in jobs]
    rows = []; k = 0; hd = np.broadcast_to(BG * .7, (22, W * cols, 3)).copy(); text(hd, 6, 3, title or f"{d.who} / {d.name}   {d.N} frames = {d.N / FPS:.2f} s{'  loop' if d.loop else ''}   peak tip speed {d.sp.max():.0f} m/s", INK); W * cols > 1000 and text(hd, W * cols - 6, 3, 'right = orange, left = blue, grid 0.5 m', DIM, align='r'); rows.append(hd)
    for v in views:
        row = ims[k:k + len(frames)]; k += len(frames)
        for r in range(0, len(row), cols):
            x = row[r:r + cols]; x += [np.broadcast_to(BG * .7, (H, W, 3))] * (cols - len(x)); x = np.concatenate(x, 1).copy(); text(x, 5, H - 34, v, DIM) if r == 0 else None; rows.append(x)
    return np.concatenate(rows, 0)

def strobe(d, frames=None, view='side', size=(1000, 640), body=5):
    """all weapon positions of the swing in one picture, bodies at a few of them, older = fainter. The classic test for arcs and spacing"""
    b = _body(d.who); on = next((t for t, n, _ in d.ev if n in ('trail_on', 'whoosh')), None); off = next((t for t, n, _ in d.ev if n in ('trail_off',)), None)
    if frames is None: frames = list(range(max(0, int(on) - 4), min(d.N, int(off) + 5))) if on is not None and off is not None else pick(d, 14)
    W, H = size; d.ih = R.Rig(d.who).ix['head']; c, s = framing(d, frames, view, W, H, follow=False); cam = Cam(view, c, s, W, H); im = None; bod = {frames[int(round(k))] for k in np.linspace(0, len(frames) - 1, min(body, len(frames)))}; vm = max(12., d.sp.max())
    im = G.floor(cam, W, H); al = [.16 + .84 * ((j + 1) / len(frames)) ** 1.6 for j in range(len(frames))]
    def one(ji): j, i = ji; p = b.parts(d.D[i], d.P[i], d.weapons(i)); return G.picture(p if i in bod else p[1:2], cam, SS=2, alpha=al[j] if i in bod else .35 + .4 * al[j], cut=True)
    for x0, y0, prem, cov in pool().map(one, enumerate(frames)):
        if cov is not None: h, w = cov.shape; im[y0:y0 + h, x0:x0 + w] = im[y0:y0 + h, x0:x0 + w] * (1 - cov[..., None]) + prem
    lo, hi = max(0, frames[0] - 4), min(d.N, frames[-1] + 4); p, _ = cam.project(d.tip[lo:hi + 1]); polyline(im, p, heat(d.sp[lo:hi + 1] / vm), 2.4)
    for k in range(lo, hi + 1): x, y = p[k - lo]; disc(im, x, y, 3.2, heat(d.sp[k] / vm)); text(im, x + 5, y - 7, k, INK) if k in frames[::2] else None
    text(im, 8, 6, f'{d.name}  strobe {view}  frames {frames[0]}-{frames[-1]}', INK, 'm'); return im

def arcs(d, size=(520, 470), a=0, b=None):
    """tip and hand paths from the front, the side and the top, one dot per frame, coloured by speed"""
    b = d.N if b is None else b; r = R.Rig(d.who); W, H = size; vm = max(12., d.sp.max()); names = {n: i for i, n in enumerate(r.names)}; ev = {int(round(t)): n for t, n, _ in d.ev if n in ('hit_on', 'hit_off', 'impact', 'track_off', 'chain_open', 'cancel')}; d.ih = names['head']
    def one(v):
        c, s = framing(d, range(a, b + 1), v, W, H, follow=False); cam = Cam(v, c, s, W, H); im = G.floor(cam, W, H) * .82; hit = next((int(round(t)) for t, n, _ in d.ev if n == 'hit_on'), None)
        keys = [a, b] + ([hit] if hit is not None else []); keys += [int(np.argmax(d.sp))] if hit is None else []
        for i in sorted(set(keys)):
            q, _ = cam.project(d.P[i]); al = .75 if i == hit else .32
            for x, y in STICK: polyline(im, q[[names[x], names[y]]], G.BLUE if x.endswith('_l') else G.ORANGE if x.endswith('_r') else G.GREY, 2.2, al)
            e, _ = cam.project(np.stack([d.grip[i], d.tip[i]])); polyline(im, e, INK, 2.2, al)
        g, _ = cam.project(d.grip[a:b + 1]); polyline(im, g, [.55, .6, .65], 1.3, .8); p, _ = cam.project(d.tip[a:b + 1]); polyline(im, p, heat(d.sp[a:b + 1] / vm), 2.0)
        for i in range(a, b + 1):
            x, y = p[i - a]; disc(im, x, y, 2.6, heat(d.sp[i] / vm)); disc(im, *g[i - a], 1.5, [.7, .75, .8])
            if i in ev or i % 10 == 0: text(im, x + 5, y - 7, f'{i} {ev[i]}' if i in ev else i, G.GOLD if i in ev else DIM)
        text(im, 6, 4, v, INK, 'm'); im[:, -1] = .06; return im
    return np.concatenate(list(pool().map(one, ('front', 'side', 'top'))), 1)

def _ang_speed(D):
    q = np.zeros(len(D));
    if len(D) > 2: q[1:-1] = norm(R.rotvec(D[2:] @ T(D[:-2]))) / 2; q[0], q[-1] = q[1], q[-2]
    return np.degrees(q) * FPS
def charts(d, size=(1560, 430)):
    """speed of tip and hand, turning speed of pelvis, chest, arm, weapon (should peak in that order), pelvis height, feet, events"""
    W, H = size; im = np.broadcast_to(BG * .8, (H, W, 3)).copy(); r = R.Rig(d.who); n = d.N + 1; x0, x1 = 52, W - 14; X = lambda i: x0 + (x1 - x0) * np.asarray(i, float) / max(d.N, 1); ix = r.ix
    def panel(y0, y1, series, unit_, top=None):
        m = top or max(max(float(np.max(s)) for s, *_ in series) * 1.08, 1e-6); rect(im, x0, y0, x1, y1, [.085, .09, .1])
        for g in np.linspace(0, m, 4)[1:]: y = y1 - (y1 - y0) * g / m; rect(im, x0, y, x1, y + 1, [.16, .165, .18]); text(im, x0 - 4, y - 7, f'{g:.0f}' if m > 8 else f'{g:.2f}', DIM, align='r')
        for k in range(0, n, 10): rect(im, X(k), y0, X(k) + 1, y1, [.13, .135, .15] if k % 60 else [.22, .22, .25])
        lx = x0 + 6
        for s, c, nm in series: polyline(im, np.stack([X(np.arange(n)), y1 - (y1 - y0) * np.clip(np.asarray(s) / m, 0, 1)], 1), c, 1.8); lx += text(im, lx, y0 + 3, nm, c) + 12
        text(im, x1 - 4, y0 + 3, unit_, DIM, align='r')
    gv = norm(np.gradient(d.grip, axis=0)) * FPS if n > 1 else np.zeros(n); panel(16, 150, [(d.sp, G.GOLD, 'tip'), (gv, [.5, .8, 1], 'hand')], 'm/s')
    B = lambda b: _ang_speed(d.D[:, ix[b]]); panel(158, 288, [(B('pelvis'), [.65, .5, .9], 'pelvis'), (B('spine_03'), [.4, .75, .5], 'chest'), (B('upperarm_r'), [.95, .6, .3], 'upper arm'), (B('weapon_r'), [.95, .9, .5], 'weapon')], 'deg/s')
    pel = d.P[:, ix['pelvis'], 1]; lo = pel.min() - .02; hgt = max(pel.max() - lo, .1); panel(296, 366, [(pel - lo, [.65, .5, .9], f'pelvis height {pel.min():.2f}-{pel.max():.2f} m')], '', hgt * 1.25)
    for k, s in enumerate('lr'):
        y = 374 + 12 * k; text(im, x0 - 4, y - 5, s.upper(), DIM, align='r'); a = d.ft[s]['air']; sl = d.ft[s]['slide']
        for i in range(n - 1): rect(im, X(i), y, X(i + 1), y + 8, [.14, .14, .16] if a[i] else ((G.BLUE if s == 'l' else G.ORANGE) * (.5 if sl[i] else .9)))
    rows = [-1e9] * 3
    for t, nm, k in d.ev:
        x = X(t); c = G.GOLD if nm in ('hit_on', 'hit_off', 'impact', 'shockwave') else [.5, .7, .8]; rect(im, x, 16, x + 1, 398, c, .55); lb = nm + (f":{k['k']}" if 'k' in k else ''); j = next((j for j in range(3) if x > rows[j] + 4), 2); rows[j] = x + 8 * len(lb); text(im, min(x + 2, W - 8 * len(lb)), 398 + 11 * j - 1, lb, c) if j < 3 else None
    for k in range(0, n, 10): text(im, X(k), 1, k, DIM, align='c')
    return im

def movie(d, path, views=('q', 'side', 'game'), size=(420, 480), slow=1, loops=2):
    """mp4 for people. Needs ffmpeg"""
    import subprocess; d.ih = R.Rig(d.who).ix['head']; _body(d.who); W, H = size; fr = list(range(d.N + 1)); vm = max(12., d.sp.max()); jobs = []
    fm = {v: (framing(d, fr[::3], v, W, H) if v != 'game' else (np.zeros(3), 1)) for v in views}
    for i in fr: jobs += [(d, i, v, W, H, *fm[v], dict(vmax=vm)) for v in views]
    p = subprocess.Popen(['ffmpeg', '-y', '-loglevel', 'error', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', f'{W * len(views)}x{H}', '-r', str(FPS // slow), '-i', '-', '-c:v', 'libx264', '-pix_fmt', 'yuv420p', '-crf', '20', path], stdin=subprocess.PIPE); ims = list(pool().map(_cell, jobs)); k = len(views)
    for _ in range(loops):
        for i in range(0, len(ims), k): p.stdin.write((np.clip(np.concatenate(ims[i:i + k], 1), 0, 1) * 255).astype(np.uint8).tobytes())
    p.stdin.close(); p.wait()
