"""VOIDER: the loose mail under the arms. It is laced to the arming coat under the edges of the cuirass and to the sleeve under the first arm lame.

A clean grid of its own, because the skin of the body has too few edges in the armpit and no slack: rows run round the arm hole, columns from the ribs to the sleeve. At rest it hangs in two folds, so that a lifted arm has
something to pull out. Every row belongs to one place between trunk and arm; the pauldron helper, which turns half as far as the arm, carries the middle, so the turn is shared out evenly and nothing collapses."""
from forge import *
NU, NV = 45, 18
#        angle on the torso tube (his left is negative), height: a line 2 to 4 cm behind the edges of breast plate and back plate, from the collar bone down in front, round under the armpit and up behind
RING = [(-40, 1.500), (-43, 1.455), (-50, 1.405), (-60, 1.355), (-70, 1.305), (-78, 1.262), (-90, 1.228), (-102, 1.262), (-107, 1.308), (-114, 1.350), (-126, 1.405), (-136, 1.450), (-142, 1.490)]

def grid(B, T, skin, n=(NU, NV)):
    """points [row][column], (u, v) in metres, place along the way 0..1 (row). skin(P) -> distance in front of the hose (negative = inside) and its normal"""
    A, E = B.head('upperarm_l'), B.head('lowerarm_l'); d = unit(E - A); up = np.array([.744, 0, .668]); up = unit(up - d * (up @ d)); fr = np.array([0, -1., 0]); fr = unit(fr - d * (fr @ d)); nu, nv = n
    a, z = np.array(RING, float).T; P0 = T(a, z, -.0010); N0 = unit(T(a, z, .01) - P0); f = path_pts(P0); L = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(P0, axis=0), axis=1))]); L /= L[-1]; low = L[6]
    u = np.linspace(0, 1, nu); u = np.interp(u, [0, .5, 1], [0, low, 1]); g = np.interp(u, [0, low, 1], [-1, 0, 1]); p0 = f(u); n0 = unit(np.stack([np.interp(u, L, N0[:, i]) for i in range(3)], 1)); mid = np.array([.215, -.030, 1.385])
    th = 180 + np.sign(g) * (np.abs(g) ** .92) * 122; ring = lambda b, r: A + d * b + (up * np.cos(rad(th))[:, None] - fr * np.sin(rad(th))[:, None]) * np.asarray(r, float).reshape(-1, 1); p1 = ring(.150, .0800 + 0 * g)
    t0 = mid - p0; t0 = unit(t0 - n0 * np.sum(t0 * n0, 1, keepdims=True)); D = np.linalg.norm(p1 - p0, axis=1)[:, None]; v = np.linspace(0, 1, nv)[:, None, None]; h = (2 * v ** 3 - 3 * v ** 2 + 1, v ** 3 - 2 * v ** 2 + v, 3 * v ** 2 - 2 * v ** 3, v ** 3 - v ** 2)
    P = h[0] * p0 + h[1] * (t0 * D * 1.05) + h[2] * p1 + h[3] * (d * D * 1.15); under = np.exp(-(g / .42) ** 2)[None, :]; v = v[..., 0]; wave = np.sin(v * math.pi) ** .8
    def clear(P, room):
        for k in range(8):                                                                           # over the muscles of the shoulder, smooth where it bridges a hollow
            e, m = skin(P); P = P + m * np.maximum(room - e, 0)[..., None]; Q = P.copy(); Q[1:-1] = (P[:-2] + 2 * P[1:-1] + P[2:]) / 4; Q[:, 1:-1] = (Q[:, :-2] + 2 * Q[:, 1:-1] + Q[:, 2:]) / 4; Q[0], Q[-1] = P[0], P[-1]; P = Q
        e, m = skin(P); return P + m * np.maximum(room - e, 0)[..., None]
    def even(P):
        e = np.concatenate([np.zeros((1, nu)), np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=2), 0)]); e /= e[-1:]; return np.stack([np.stack([np.interp(v[:, 0], e[:, j], P[:, j, i]) for i in range(3)], -1) for j in range(nu)], 1)      # rows at equal distances
    P = clear(P, .0035 * wave - .0010); N = unit(np.cross(np.gradient(P, axis=1), np.gradient(P, axis=0))); N *= np.sign(np.sum(N[-3:] * (P[-3:] - P[-3:].mean(1, keepdims=True)), -1).mean())
    P = even(P)
    sag = .012 * under * wave ** 2; roll = SLACK * (.30 + .70 * under) * (np.sin((v - .5) * 2 * math.pi * 2.0 + 1.1 + .35 * np.sin(5.0 * g)) + .15) * wave; pleat = .0030 * np.cos(g * 21 + 1.3 * np.sin(v * 4)) * wave
    P = P + N * (sag * .45 + roll + pleat)[..., None] + np.array([.10, 0, -1.]) * (sag * .75)[..., None]; e, m = skin(P); P = P + m * np.maximum(.0025 * wave - .0010 - e, 0)[..., None]; P = even(even(P))
    row = np.concatenate([np.zeros((1, nu)), np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=2), 0)]); V = row * (1 + .50 * under); U = np.cumsum(np.concatenate([[0], np.linalg.norm(np.diff(P[nv * 2 // 3], axis=0), axis=1)])); return P, np.tile(U, (nv, 1)), -V, row / row[-1:], g
SLACK = .0110

def weights(way):
    """evenly along the way: first the pauldron helper takes over from the trunk, then the arm from the helper"""
    x = np.clip((way - .03) / .92, 0, 1) * 2; r = lambda x: np.clip(x, 0, 1); a = r(x); b = r(x - 1); return {'spine_03': 1 - a, 'pauldron_l': a - b, 'upperarm_l': b}

def build(B, T, skin):
    P, U, V, way, g = grid(B, T, skin); q = Part('Voider.L', 'upperarm_l', 'mail', dict(kind='mail'), None, 'under'); s, t = np.meshgrid(np.linspace(0, 1, P.shape[1]), np.linspace(0, 1, P.shape[0])); N = unit(np.cross(np.gradient(P, axis=1), np.gradient(P, axis=0))); N *= np.sign(np.sum(N[-3:] * (P[-3:] - P[-3:].mean(1, keepdims=True)), -1).mean())
    W = weights(way)
    for k in range(3):                                                                               # no corners where one bone hands over to the next
        for b in W: w = W[b]; w[1:-1] = (w[:-2] + 2 * w[1:-1] + w[2:]) / 4
    q.quads(q.add(P, (s, t), (U, V)), N); q.W = {b: w.ravel() for b, w in W.items()}; mirrored([q]); return P, way

def covered(P, way):
    """which points of the hose lie under the voider and can go"""
    G = P.reshape(-1, 3); w = way.ravel(); g = np.abs(np.tile(np.linspace(-1, 1, P.shape[1]), (P.shape[0], 1))).ravel()
    def f(X): Q = np.abs(X) * [1, 0, 0] + X * [0, 1, 1]; near = Q[:, 0] > .10; out = np.zeros(len(X), bool); i = np.flatnonzero(near); D = ((Q[i][:, None] - G[None]) ** 2).sum(-1); k = D.argmin(1); out[i] = (D.min(1) < .060 ** 2) & (w[k] > .16) & (w[k] < .92) & (g[k] < .86); return out
    return f

def skin_of(o, off, fit):
    """distance in front of a Blender mesh that is fitted to the plates by fit()"""
    from mathutils.bvhtree import BVHTree
    me = o.data; n = len(me.vertices); V = np.empty(n * 3, np.float32); me.vertices.foreach_get('co', V); V = V.reshape(-1, 3).astype(float); N = np.empty(n * 3, np.float32); me.vertices.foreach_get('normal', N); V = fit(V + N.reshape(-1, 3) * off); tree = BVHTree.FromPolygons(V.tolist(), [tuple(p.vertices) for p in me.polygons], epsilon=0.0)
    def f(P):
        e, m = np.zeros(P.shape[:-1]), np.zeros(P.shape)
        for i in np.ndindex(e.shape): c, nn, _, r = tree.find_nearest(P[i].tolist()); q = P[i] - np.array(c); s = 1 if q @ np.array(nn) >= 0 else -1; e[i] = r * s; m[i] = q / r * s if r > 1e-5 else np.array(nn)
        return e, m
    return f
