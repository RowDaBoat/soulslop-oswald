"""Library falls are played on the spot and by a man without a stance. These two bend them into shape: carry() makes him travel, nudge() lays turns, bends and rolls of our own over the trunk."""
from motion import *
import rig as R
from curves import Track

EDGE = (-129, -56)                                                            # where his knuckles point in the stance. Needed at the end of clips that force the edge somewhere else

def path(*keys):
    """(frame, value[, ease]) ... -> function of the frame"""
    t = Track(0.); [t.key(k[0], k[1], k[2] if len(k) > 2 else None) for k in keys]; return lambda q: t.eval(np.asarray(q, float))
def _f(v, n): return np.broadcast_to(np.asarray(v(np.arange(n, dtype=float)) if callable(v) else v, float), (n,))

def carry(w, body=0., l=(0.,), r=(0.,), u=0., f=0.):
    """body: metres forward for hips and feet, u and f: hips alone up and forward, l and r: (right, forward, turn, up) of one foot on top, turned on its ball. Numbers or path(...)"""
    c = w.copy(); n = w.n; z = np.zeros(n); go = lambda a, b: np.stack([-_f(a, n), z, _f(b, n)], 1); all_ = go(0., body); c.a['pelvis_p'] = c.a['pelvis_p'] + all_ + np.stack([z, _f(u, n), _f(f, n)], 1)
    for e, v in dict(l=l, r=r).items():
        x, y, t, up = (*v, 0., 0., 0.)[:4]; k = w.A.leg[e]; m = k['B'] - k['A']; O = R.ry(-_f(t, n) * np.pi / 180); F = c.a[f'foot_{e}']; ball = c.a[f'ank_{e}'] + R.ap(F, m) + all_ + go(x, y) + np.stack([z, _f(up, n), z], 1); F = O @ F
        c.a[f'foot_{e}'], c.a[f'toe_{e}'], c.a[f'pole_{e}'], c.a[f'ank_{e}'] = F, O @ c.a[f'toe_{e}'], R.ap(O, c.a[f'pole_{e}']), ball - R.ap(F, m)
    return c
def nudge(w, **parts):
    """nudge(w, chest=dict(turn=, bend=, lean=, roll=), head=..., pelvis=...): degrees on top of the library, as seen from him. roll = around his own long axis, + = to his right"""
    c = w.copy(); n = w.n; G = lambda d: (R.ry(-_f(d.get('turn', 0), n) * np.pi / 180) @ R.rx(_f(d.get('bend', 0), n) * np.pi / 180) @ R.rz(_f(d.get('lean', 0), n) * np.pi / 180), R.ry(-_f(d.get('roll', 0), n) * np.pi / 180))
    E = np.broadcast_to(np.eye(3), (n, 3, 3)); P, C, H = (G(parts[k]) if k in parts else (E, E) for k in ('pelvis', 'chest', 'head')); mix = lambda a, b, x: tuple(R.rot_lerp(p, q, np.full(n, x)) for p, q in zip(a, b))
    for b, (g, r) in dict(pelvis=P, spine_01=mix(P, C, .34), spine_02=mix(P, C, .68), chest=C, neck_01=mix(C, H, .45), head=H).items():
        if b in c.a: c.a[b] = g @ c.a[b] @ r
    return c
