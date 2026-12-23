"""Quarter turns on the spot in three heavy steps. The yaw is in the root bone, the feet stay where they stand."""
from motion import *
from rig import ry, smoothstep
from _stance import STANCE

def about(way, r, f):
    """a point of the stance after the quarter turn"""
    return (f * way, -r * way)
def turned(way):
    """the stance, a quarter further round. way: -1 to his left, 1 to his right"""
    s = {k: dict(v) if isinstance(v, dict) else v for k, v in STANCE.items()}; t = 90 * way
    p = s['pelvis']; p['r'], p['f'] = about(way, p['r'], p['f'])
    for k in ('pelvis', 'chest', 'head'): s[k]['turn'] = s[k].get('turn', 0) + t
    s['feet'] = {k: (*about(way, v[0], v[1]), v[2] + t) for k, v in s['feet'].items()}
    s['weapon'] = dict(s['weapon'], arm=(s['weapon']['arm'][0] + t, *s['weapon']['arm'][1:]), blade=(s['weapon']['blade'][0] + t, s['weapon']['blade'][1])); s['left'] = dict(s['left'], arm=(s['left']['arm'][0] + t, *s['left']['arm'][1:]))
    return s
def root_yaw(c, way, a, b):
    """the root bone turns from frame a to b, the hips are counted from it"""
    def f(c): y = 90 * way * smoothstep(np.arange(c.N + 1), a, b); c.D[:, c.rig.ix['root']] = ry(-np.radians(y))
    c.post.append(f); c.root.key(0, r=0, f=0)
