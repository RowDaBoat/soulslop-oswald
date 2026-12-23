"""Cowl and mantle (skinned), cape and tabard (simulated grids Cloth_*)."""
from forge import *
from torso import TORSO

def folds(u, v, seed=0, fu=2.2, fv=9., warp=.8):
    """long soft folds running along u. u, v in metres-ish units -> -1..1"""
    z = 0 * u + seed * 7.3; w = warp * noise3(np.stack([u * fu * .7, v * fv * .25, z + 3], -1), seed); n = noise3(np.stack([u * fu, v * fv + w * 2, z], -1), seed + 1); r = 1 - np.abs(noise3(np.stack([u * fu * .8 + 5, v * fv * .8 + w * 2.2, z], -1), seed + 2)) * 2.4; return .6 * n + .5 * r

def cowl_w(P):
    """what the cloth on the shoulders follows"""
    n = .50 * smooth(1.50, 1.56, P[:, 2]) * smooth(.190, .120, np.hypot(P[:, 0], P[:, 1] + .036)); c = .35 * smooth(.09, .17, np.abs(P[:, 0])) * (1 - .75 * smooth(.02, .09, P[:, 1])); l = P[:, 0] > 0; return {'neck_01': n, 'clavicle_l': c * l * (1 - n), 'clavicle_r': c * ~l * (1 - n), 'spine_03': 1 - n - c * (1 - n)}

# ---- what presses on the mantle: the shield strap (a plane cut through the shoulders, see gear.guige) down to the place under the left shoulder plate where it dives below the cloth, and the rear plates of the pauldrons (arms.rear)
STRAP = np.array([(-.103, -.030, 1.522), (.20, .075, 1.300), (.20, -.120, 1.254)]); STRAP_N = unit(np.cross(STRAP[1] - STRAP[0], STRAP[2] - STRAP[0])); DIVE = (.066, .096); STRAP_W = .034; BUCKLE = np.array([-.052, .170, 1.440])
MANTLE_R = curve((1.30, .2250), (1.35, .2180), (1.39, .2118), (1.47, .2070), (1.522, .2040), (1.56, .2070))                       # radius of the mantle at the back without its folds, axis (0, -.036)
def pressed(P, h):
    """relief h of the cloth at P, flattened where something lies on it, pushed up along both edges of the strap. The rear shoulder plates reach to 15 degrees from the spine on his left, 20 on his right"""
    z = P[..., 2]; az = np.degrees(np.arctan2(P[..., 0], P[..., 1] + .036)); on_ = np.maximum(smooth(9, 14.5, az), smooth(-14, -19.5, az)) * smooth(78, 66, np.abs(az)) * smooth(1.366, 1.385, z) * smooth(1.538, 1.518, z); h = lerp(h, h * .14 - .0030 - .0150 * smooth(24, 40, np.abs(az)), on_)
    h = lerp(h, h * .22 - .0060, np.exp(-(np.linalg.norm((P - BUCKLE) * [1, .4, 1], axis=-1) / .031) ** 6)); d = np.abs((P - STRAP[0]) @ STRAP_N); on_ = smooth(DIVE[1], DIVE[0], P[..., 0]) * smooth(-.115, -.08, P[..., 1]); return lerp(h, h * .30 - .0042, smooth(.0235, .0165, d) * on_) + .0032 * np.exp(-((d - .0270) / .0065) ** 2) * on_

LN = (.4004, .1223, .0913)                                                     # length of the profile at the back, at the sides, in front (metres)
def share_(a):
    """a (degrees from the front) -> weights of the three profiles"""
    c = np.cos(rad(a)); f, b = np.maximum(c, 0) ** 1.6, np.maximum(-c, 0) ** 1.2; s = np.maximum(1 - f - b, 0); t = f + b + s; return f / t, s / t, b / t
def length(a): f, s, b = share_(a); return b * LN[0] + s * LN[1] + f * LN[2]
def torn(x):
    """torn lower edge of the mantle in units of the profile. x = degrees from the spine, + = his right. It hangs over the shoulder blades and runs on below both rear shoulder plates: to his left it covers the place where the shield
    strap dives. wool.mantle cuts this line into the cloth with teeth, rips and threads, the mesh goes on for another MARGIN"""
    x = np.asarray(x, float); c = .960 + .022 * np.sin(rad(x * 7.3) + .8) + .012 * np.sin(rad(x * 17.) + 2.) - .060 * smooth(-22, -46, x) - .085 * smooth(14, 40, x); return lerp(c - .24 * smooth(33, 45, x) * smooth(94, 76, x) - .26 * smooth(-50, -60, x) * smooth(-94, -76, x), .985, smooth(84, 100, np.abs(x)))
MARGIN = .016
def lift(x):
    """the lower edge of the mantle stands this much further off the back, or the simulated cape swallows it when he bends or turns. x = degrees from the spine, + = his right: at the sides the cape lies closest, and the raised sword
    arm swings it out. (It is swallowed in any case if the runtime takes the mantle for a part of the body, see pack.mjs)"""
    return .009 + .013 * smooth(8, 34, x) + .008 * smooth(-8, -34, x)
RIPS = [(-41, .070, .0060, .2), (-29, .050, .0040, -.2), (-17, .105, .0070, .10), (-6.5, .045, .0035, .0), (3.5, .120, .0085, -.12), (13.5, .060, .0045, .15), (21, .095, .0065, .10), (31, .050, .0040, -.1), (-52, .040, .0035, .1), (112, .022, .0030, .2), (147, .030, .0035, -.2), (-128, .026, .0030, .1), (-160, .018, .0030, .0)]      # tears that run up from the lower edge: degrees from the spine, height, half width, slant
def spread(a):
    """place on the strip of cloth (metres from the front centre) for the angle a: as wide as the mantle is at the back, narrower in front, where the ring is small"""
    q = np.linspace(0, 360, 721); d = lerp(.208, .150, smooth(100, 135, np.abs(q - 180))); return np.interp(np.asarray(a, float) % 360.0001, q, np.r_[0, np.cumsum((d[1:] + d[:-1]) / 2) * rad(.5)])

def cowl():
    """a wool cowl bunched round the neck in overlapping swags, with a short ragged mantle falling from it over the upper back. profile (radius, z) for front, side, back"""
    n = 7; b_ = np.linspace(0, 1, n)
    pf = [(.122, 1.474), (.1375, 1.500), (.157, 1.510), (.176, 1.496), (.184, 1.467), (.178, 1.438), (.166, 1.416)]
    ps = [(.113, 1.498), (.125, 1.531), (.144, 1.548), (.161, 1.541), (.1695, 1.513), (.175, 1.488), (.183, 1.468)]
    pb = [(.134, 1.548), (.141, 1.574), (.163, 1.588), (.190, 1.578), (.2065, 1.552), (.204, 1.522), (.207, 1.470), (.211, 1.390), (.216, 1.275)]      # at the back a thick roll that hides the foot of the neck lames, then the mantle
    ln = np.r_[0, np.cumsum(np.hypot(*np.diff(np.array(pb), axis=0).T))]; cs = [[curve(*zip(t, [q[k] for q in p])) for k in (0, 1)] for p, t in ((pf, b_), (ps, b_), (pb, ln / ln[-1]))]
    def S(a, b, off=0):
        a, b = np.broadcast_arrays(np.asarray(a, float), np.asarray(b, float)); t = rad(a); wf, ws, wb = share_(a); high = lift(a % 360 - 180)
        ev = lambda k, x: wf * cs[0][k](x) + ws * cs[1][k](x) + wb * cs[2][k](x) + (high * wb * smooth(.66, .95, x) if k == 0 else 0); r, z = ev(0, b), ev(1, b); e = 1e-2; dr, dz = ev(0, b + e) - ev(0, b - e), ev(1, b + e) - ev(1, b - e); L = np.hypot(dr, dz) + 1e-9; r, z = r + off * -dz / L, z + off * dr / L; return np.stack([r * np.sin(t), -.036 - r * np.cos(t), z], -1)
    back = lambda A: np.maximum(-np.cos(rad(A)), 0) ** .8; X_ = lambda A: np.asarray(A, float) % 360 - 180; K = .52
    def down(a, t): h = np.minimum(torn(X_(a)) + MARGIN / length(a), 1.03); return np.where(t < K, t, K + (t - K) / (1 - K) * (h - K))      # row 0..1 -> place on the profile. Only the lower half follows the hem
    pleats = [(-47, .0085, 5.2, 4.), (-35, .0100, 4.6, 3.), (-23, .0070, 3.8, 0.), (-12.5, .0105, 3.5, -4.), (-3.5, .0080, 3.0, -2.), (5.0, .0110, 3.5, 2.), (14.5, .0085, 3.4, 4.), (25, .0080, 4.4, 2.)]
    def fold(c):
        """five swags that hang from the shoulders round the nape: each rises slowly and falls off sharply over the next one. Below the last one pleats run down to the hem"""
        x = X_(c.A); A = rad(c.A); b = down(c.A, c.B); bk = back(c.A); Lr = length(c.A) / LN[0]; w = noise3(np.stack([np.cos(A) * 1.5, np.sin(A) * 1.5, b * 1.6], -1), 21)
        ph = (b - .058 + .026 * w + .013 * np.sin(rad(x) * 2 + 1.0) + .0092 * np.sin(rad(x))) / .0920; k = np.floor(ph); t = ph - k; high = .0142 * Lr ** .75 * np.clip(.86 + .62 * noise3(np.stack([np.sin(A) * 1.25 + k * 5.3, k * 2.71, np.cos(A) * 1.25], -1), 17), .35, 1.25)
        sw = high * smooth(0, .64, t) * (1 - smooth(.70, .985, t)) * smooth(.030, .10, b) * smooth(.655, .560, b)
        pl = sum(h * np.exp(-np.abs((x - o - dr * (b - .6) / .4) / wd) ** 1.7) for o, h, wd, dr in pleats) * smooth(.50, .72, b) * smooth(.05, .5, bk)
        cr = (1 - 2.2 * np.abs(noise3(np.stack([np.sin(A) * 2.6 + b * 9, b * 7 - np.cos(A) * 1.4, np.cos(A) * 2.6 + 3.], -1), 9))) * .0016 * smooth(.08, .2, b) * (1 - .5 * smooth(.6, .8, b)); tuck = smooth(34, 56, np.abs(np.abs(x) - 180)) * smooth(128, 108, np.abs(np.abs(x) - 180)) * smooth(.40, .66, c.B); return (sw + cr) * (1 - .80 * tuck) + 1.35 * pl - .0035 - .0015 * tuck      # smooth where it goes in under the shoulder plates, so that they meet along a clean line
    fine = lambda c: .0012 * noise3(c.P * 34, 12) * smooth(0, .1, c.B) + .0006 * noise3(c.P * 85, 5)
    p = sheet('Cowl', lambda a, b, off=0: S(a, down(*np.broadcast_arrays(np.asarray(a, float), np.asarray(b, float))), off), (0, 360), (.0, 1.0), cowl_w, closed=True, shape=lambda c: pressed(c.P, fold(c)), fine=fine, rim=None, mat='mantle', res=.003, wob=0, imp=.62)
    v = p.UV[..., 1] - p.UV[:1, :, 1]; p.UV = np.stack([spread(p.ctx.A), -v], -1); X = p.P; m = int(np.argmin(np.abs(p.ctx.A[0] - 180))); ring = np.concatenate([0 * X[:, :1, 0], np.cumsum(np.linalg.norm(np.diff(X, axis=1), axis=-1), 1)], 1); k = np.hanning(43); k /= k.sum(); pad = lambda a: np.concatenate([a[:1].repeat(21, 0), a, a[-1:].repeat(21, 0)]); ring = np.stack([np.convolve(q, k, 'valid') for q in pad(ring - ring[:, m:m + 1]).T], 1)      # length along the ring from the spine, evened out from row to row
    p.at['xm'] = ring.astype(np.float32); p.at['ym'] = np.concatenate([0 * X[:1, :, 0], np.cumsum(np.linalg.norm(np.diff(X, axis=0), axis=-1), 0)]).astype(np.float32)
    p.at['cut'] = ((torn(X_(p.ctx.A)) - down(p.ctx.A, p.ctx.B)) * length(p.ctx.A)).astype(np.float32); p.at['swag'] = (fold(p.ctx) / .012).astype(np.float32)      # metres to the torn edge, and the folds, for wool.mantle

COLS, ROWS = 19, 22                                                            # three columns for each of the five to six pleats of wool.cape_fold
def cape_grid():
    """rest shape of the cape (wool.cape_row). returns (rows, cols, 3) and the texture coordinate across; row 0 = pinned top, tucked under the mantle"""
    from wool import cape_row, cape_columns, seen; fine = np.linspace(0, 1, 1601); G = np.zeros((ROWS, COLS, 3)); U = np.zeros((ROWS, COLS))
    for j, t in enumerate(np.linspace(0, 1, ROWS)): P = cape_row(fine, t); U[j] = cape_columns(COLS, t); x = seen(U[j], t); G[j] = np.stack([np.interp(x, fine, P[:, i]) for i in range(3)], 1)
    return G, U
TC, TR = 7, 12
TY = curve((0, -.1765), (.05, -.1870), (.09, -.1950), (.18, -.2125), (.28, -.2190), (.6, -.212), (1, -.206))                # over the belts and the fauld, then straight down
def tabard_grid():
    u = np.linspace(-1, 1, TC); v = np.linspace(0, 1, TR); G = np.zeros((TR, TC, 3))
    for j, t in enumerate(v): G[j] = np.stack([u * (.074 + .026 * t), TY(t) + .016 * np.sin(u * 4.4 + .7) * smooth(.15, .6, t) + .020 * np.abs(u) ** 2 * (1 - .4 * t), 1.080 - .60 * t + 0 * u], 1)
    return G

def grid_object(name, G, w, mat, flip=False, U=None):
    nr, nc = G.shape[:2]; me = bpy.data.meshes.new(name); idx = np.arange(nr * nc).reshape(nr, nc); q = np.stack([idx[:-1, :-1], idx[1:, :-1], idx[1:, 1:], idx[:-1, 1:]], -1).reshape(-1, 4); me.from_pydata(G.reshape(-1, 3).tolist(), [], (q[:, ::-1] if flip else q).tolist()); me.update(); me.shade_smooth()
    uv = np.stack(np.meshgrid(np.linspace(0, 1, nc), np.linspace(1, 0, nr)), -1); uv[..., 0] = uv[..., 0] if U is None else U; uv = uv.reshape(-1, 2); ul = me.uv_layers.new(name='UVMap'); li = np.empty(len(me.loops), int); me.loops.foreach_get('vertex_index', li); ul.data.foreach_set('uv', uv[li].ravel().astype(np.float32)); o = bpy.data.objects.new(name, me); bpy.context.scene.collection.objects.link(o)
    for b, f in w.items():
        W = np.broadcast_to(f(G), (nr, nc)).ravel(); g = o.vertex_groups.new(name=b)
        for i, x in enumerate(W):
            if x > 1e-4: g.add([i], float(x), 'REPLACE')
    md = o.modifiers.new('Armature', 'ARMATURE'); md.object = bpy.data.objects['Rig']; o.parent = bpy.data.objects['Rig']; me.materials.append(mat); o['cols'], o['rows'] = nc, nr; return o

def objects(mc, mt):
    t = lambda G: (np.linspace(0, 1, G.shape[0])[:, None] + 0 * G[..., 0]); low = lambda G: smooth(.25, .7, t(G))
    G, U = cape_grid(); a = grid_object('Cloth_Cape', G, {'spine_03': lambda G: 1 - low(G), 'pelvis': low}, mc, flip=True, U=U); b = grid_object('Cloth_Tabard', tabard_grid(), {'pelvis': lambda G: 1 + 0 * G[..., 0]}, mt); return a, b

def flap():
    """the upper end of the tabard: one hand's breadth of wool folded over the waist belt. Hides the pinned row of the simulated strip. Not longer: the game clamps the strip down to the edge of this flap, and a raised thigh needs the room below it"""
    of = curve((0, .0130), (.10, .0152), (.18, .0192), (.27, .0232), (.42, .0275), (.60, .0350), (.80, .0440), (1, .0480), (1.2, .0505)); zz = curve((0, 1.092), (.10, 1.1085), (.18, 1.1145), (.27, 1.1090), (.42, 1.0890), (.60, 1.0660), (.80, 1.0395), (1, 1.0130), (1.2, .9865))
    def S(a, b, off=0):
        a, b = np.broadcast_arrays(np.asarray(a, float), np.asarray(b, float)); x = a * (.0765 - .0165 * smooth(.25, 1, b)) - .004 - .006 * smooth(.4, 1, b); z = zz(b); A = np.degrees(np.arctan2(x, .146 + 0 * x)); return TORSO(A, z, of(b) + off)
    roll = lambda c: ((.0024 + .0056 * smooth(.30, .85, c.B)) * (1 + np.sin(c.A * 8.2 + .9 + 1.4 * np.sin(c.A * 2.3) + .8 * c.B)) + .0034 * (1 - 2.2 * np.abs(noise3(np.stack([c.A * 4.6 + .6 * c.B, c.B * 1.5, 0 * c.A + 4.], -1), 9)))) * smooth(.12, .30, c.B)
    hem = lambda s: .85 - .13 * smooth(.15, .95, s) + .030 * np.sin(s * 9.4 + .6) + .060 * noise3(np.stack([s * 9., 0 * s, 0 * s + 2.], -1), 41) - .24 * np.clip(1 - np.abs(s - .62) / .040, 0, 1) ** .8 - .13 * np.clip(1 - np.abs(s - .27) / .028, 0, 1)
    sheet('TabardFlap', S, (-1, 1), (0, hem), 'pelvis', shape=roll, fine=lambda c: .0013 * noise3(c.P * 44, 6) + .0007 * noise3(c.P * 90, 5), rim=('thin:.003', 'thin:.003', None, 'thin:.003'), mat='mantle', res=.0028, wob=0, imp=.8); PARTS[-1].UV = PARTS[-1].UV * [1, -1]

def build(B): cowl(); flap()
