"""Everything that is not plate: mail, gloves, belt with chains, keys and a trophy, straps with buckles, cloth."""
from forge import *
import torso, legs, mail, voider

def mesh_part(name, o, keep, bone, mat, off, tex='under', uv=None, style=None, fit=None, halves=False, drop=None):
    """skinned Part from a Blender mesh object (weights included). keep(V) -> vertex mask, off = metres along the normal, uv(P, F) -> (vertex, u, v) for every face corner, a vertex on a seam is split, drop(P) -> vertex mask: faces that lie completely in it are left out"""
    me = o.data; n = len(me.vertices); V = np.empty(n * 3, np.float32); me.vertices.foreach_get('co', V); V = V.reshape(-1, 3).astype(float); N = np.empty(n * 3, np.float32); me.vertices.foreach_get('normal', N); N = N.reshape(-1, 3).astype(float); ok = keep(V); names = [g.name for g in o.vertex_groups]; W = {}
    for v in me.vertices:
        if ok[v.index]:
            for g in v.groups:
                if g.weight > 1e-3: W.setdefault(names[g.group], np.zeros(n))[v.index] = g.weight
    P = V + N * (off(V) if callable(off) else off)[:, None] if callable(off) else V + N * off; P = fit(P) if fit else P; U = P[:, 0], P[:, 2]; gone = drop(P) if drop else np.zeros(n, bool)
    F = [tuple(p.vertices) for p in me.polygons if all(ok[i] for i in p.vertices) and not all(gone[i] for i in p.vertices)]; used = np.zeros(n, bool)
    for f in F: used[list(f)] = True
    re = np.cumsum(used) - 1; q = Part(name, bone, mat, {**dict(kind='soft'), **(style or {})}, None, tex)
    if uv:
        f4 = np.array([(*f, -1) if len(f) == 3 else f for f in F]); ok4 = f4 >= 0; key, u, v = uv(P, f4); _, first, new = np.unique(key[ok4], return_index=True, return_inverse=True); rows = f4[ok4][first]; g4 = np.full(f4.shape, -1); g4[ok4] = new.ravel(); q.add(P[rows], None, (u[ok4][first], v[ok4][first])); q.raw(g4, N[np.where(ok4, f4, f4[:, :1])]); tot = sum(W.values()); q.W = {k: (w / np.maximum(tot, 1e-9))[rows] for k, w in W.items() if w[used].max() > 0}; return q
    if halves:                                                                                       # laid flat like the two halves of a glove, seen along the thinnest direction
        ax = np.linalg.svd(P[used] - P[used].mean(0), full_matrices=False)[2]; ax[2] = np.cross(ax[0], ax[1]); side = np.array([sum(np.cross(P[f[i]] - P[f[0]], P[f[i + 1]] - P[f[0]]) @ ax[2] for i in range(1, len(f) - 1)) > 0 for f in F]); rows = []
        for sg in (True, False):
            H = [f for f, s in zip(F, side) if s == sg]; use = np.unique(np.concatenate([np.array(f) for f in H])); new = np.full(n, -1); new[use] = np.arange(len(use)) + q.nv; q.add(P[use], None, (P[use] @ ax[0] * (1 if sg else -1), P[use] @ ax[1])); f4 = np.array([(*f, -1) if len(f) == 3 else f for f in H]); q.raw(np.where(f4 >= 0, new[f4], -1), N[np.where(f4 < 0, f4[:, :1], f4)]); rows.append(use)
        rows = np.concatenate(rows); tot = sum(W.values()); q.W = {k: (w / np.maximum(tot, 1e-9))[rows] for k, w in W.items() if w[used].max() > 0}; return q
    q.add(P[used], None, (U[0][used], U[1][used])); f4 = np.array([(*f, -1) if len(f) == 3 else f for f in F]); fn = N[np.where(f4 < 0, f4[:, :1], f4)]; f4 = np.where(f4 >= 0, re[f4], -1); q.raw(f4, fn); tot = sum(W.values()); q.W = {k: (w / np.maximum(tot, 1e-9))[used] for k, w in W.items() if w[used].max() > 0}; return q

def grid_cloth(name, P, W, tear=.3):
    """P[row][col], row 0 = pinned top. UV: u = column, v = 1 at the top. W: bone -> weight per column of the top row (used for the whole column)"""
    P = np.asarray(P, float); nr, nc = P.shape[:2]; q = Part(name, list(W)[0], 'cloth', dict(kind='cloth', cols=nc, rows=nr, tear=tear), None, name); u, v = np.meshgrid(np.linspace(0, 1, nc), 1 - np.linspace(0, 1, nr)); N = unit(np.cross(np.gradient(P, axis=1), np.gradient(P, axis=0))); k = q.add(P, (u, v), (u, v)); q.quads(k, N); q.W = {b: np.tile(np.asarray(w, float), (nr, 1)).ravel() for b, w in W.items()}; return q

def normal_on(S, a, b): return unit(S(a, b, 1.0) - S(a, b, 0.0))
def strap(name, P, N, bone, w=.022, th=.0032, at=.5, both=False):
    """leather strap with a gilded buckle at `at` and a rivet at the end"""
    P, N = np.asarray(P), np.asarray(N); r = ribbon(name, P, N, w, th, bone, 'leather', 'under', dict(orn='strap')); i = int(round(at * (len(P) - 1))); al = unit(np.gradient(P, axis=0))
    buckle(name + '_b', P[i] + N[i] * th, N[i], al[i], w, bone, r=.0024); e = Part(name + '_r', bone, 'gold', dict(kind='rivet')); rivet_heads(e, [P[-2] + N[-2] * th] + ([P[1] + N[1] * th] if both else []), [N[-2]] + ([N[1]] if both else []), .0045, .6, 8, 2); return r

def key(name, o, d, n, L, bone, k=0):
    """old gate key: three-lobed bow, ringed stem, notched bit. o = hole of the bow, d = where it points, n = facing"""
    d, n = unit(d), unit(np.asarray(n, float) - unit(d) * (np.asarray(n, float) @ unit(d))); x = np.cross(d, n); w = L * .30; c = np.asarray(o, float) + d * w * .42; q = Part(name, bone, 'iron' if k % 2 else 'gold', dict(kind='key'), None, 'plate', 1.2)
    for a in (0, 118, -118): link_mesh(q, c + (d * -math.cos(rad(a)) + x * math.sin(rad(a))) * w * .30, x, n, w * .52, w * .52, .0024, 4, 8)
    tube(name + '_s', [c + d * w * .45, o + d * L], .0036, bone, seg=6, m=2, mat=q.mat, style=dict(kind='key')); collar_ring(name + '_c', c + d * w * .52, d, x, .0030, .0068, .006, bone, 1, 8, mat=q.mat, rivets=0, style=dict(kind='key'))
    b0 = np.asarray(o, float) + d * L * (.74); g = L * .22; Q = np.array([(0, 0), (1, 0), (1, .28), (.62, .28), (.62, .44), (1, .44), (1, .72), (.55, .72), (.55, 1), (0, 1)]) * [g * .95, g]; poly_plate(name + '_w', Q, .0046, (b0, x, d, n), bone, mat=q.mat, style=dict(kind='key'))

def build(B):
    T = Fast(B.torso(), .87, 1.60); CA = legs.calf(B); fo = torso.fauld_off
    # ---------------------------------------------------------------------------------------------- mail under the plates
    J = {b: B.head(b) for b in ('upperarm_l', 'lowerarm_l', 'hand_l', 'thigh_l', 'calf_l', 'foot_l')}
    def cyl(P, f):
        """metric coordinates that follow the limbs, so that rows of rings run round them. Every face belongs to one limb, and the rings close where the ends of a sleeve meet"""
        ok = f >= 0; X = P[np.maximum(f, 0)]; c = (X * ok[..., None]).sum(1) / ok.sum(1)[:, None]; sx = np.where(c[:, 0] < 0, -1.0, 1.0); X = X * np.stack([sx, 1 + 0 * sx, 1 + 0 * sx], 1)[:, None]; x, z = np.abs(c[:, 0]), c[:, 2]; ring = mail.TILE / mail.NX; R = np.zeros(len(f), int)
        ang, v, r = np.arctan2(X[..., 0], -(X[..., 1] + .03)), X[..., 2].copy(), np.full(len(f), .15)
        for i, (a, b, rad_, sel) in enumerate((('upperarm_l', 'lowerarm_l', .078, (x > .215) & (z > 1.0)), ('lowerarm_l', 'hand_l', .048, (x > .415) & (z > 1.0)), ('thigh_l', 'calf_l', .085, z < .93), ('calf_l', 'foot_l', .06, z < .55))):
            d = unit(J[b] - J[a]); e1 = unit(np.cross(d, [0, 1., .1])); e2 = np.cross(d, e1); q = X[sel] - J[a]; ang[sel], v[sel], r[sel], R[sel] = np.arctan2(q @ e2, q @ e1), -(q @ d), rad_, i + 1
        turn = np.where(ok, np.round((ang[:, :1] - ang) / (2 * math.pi)), 0); r = np.maximum(np.round(r * 2 * math.pi / ring), 1) * ring / (2 * math.pi); u = (ang + turn * 2 * math.pi) * (r * sx)[:, None]
        return f * 1000 + (R * 20 + (sx > 0) * 10 + 3)[:, None] + turn.astype(int), u, v
    def tuck(P):
        """the hose stays inside the greaves"""
        P = P.copy(); m = np.where(P[:, 0] < 0, -1.0, 1.0); Q = P * np.stack([m, 0 * m + 1, 0 * m + 1], 1); b = (Q - CA.A) @ CA.d / CA.L; g = (P[:, 2] < .60) & (b > .02) & (b < 1.05); q = Q[g] - CA.A - CA.d * (b[g] * CA.L)[:, None]; r = np.linalg.norm(q, axis=1); a = np.degrees(np.arctan2(q @ CA.o, q @ CA.f)); R = np.linalg.norm(CA(a, b[g], 0.) - CA.A - CA.d * (b[g] * CA.L)[:, None], axis=1) - .0085; k = lerp(1, np.minimum(1, R / r), smooth(.02, .16, b[g])); Q[g] = Q[g] - q * (1 - k)[:, None]; P[g] = Q[g] * np.stack([m, 0 * m + 1, 0 * m + 1], 1)[g]
        ax = np.where(P[:, 2:3] > J['calf_l'][2], J['calf_l'] + (P[:, 2:3] - J['calf_l'][2]) / (J['thigh_l'][2] - J['calf_l'][2]) * (J['thigh_l'] - J['calf_l']), J['calf_l'] + (P[:, 2:3] - J['calf_l'][2]) / (J['foot_l'][2] - J['calf_l'][2]) * (J['foot_l'] - J['calf_l'])); knee = smooth(.425, .50, P[:, 2]) * smooth(.735, .655, P[:, 2]) * (np.abs(P[:, 0]) < .33); Q = P * np.stack([m, 0 * m + 1, 0 * m + 1], 1); q = Q - ax; q[:, 2] = 0; r = np.linalg.norm(q, axis=1); front = smooth(.03, -.05, q[:, 1]); Q = Q - q / np.maximum(r, 1e-6)[:, None] * (knee * lerp(.004, .0095, front))[:, None]; return np.where((knee > 0)[:, None], Q * np.stack([m, 0 * m + 1, 0 * m + 1], 1), P)
    def squeeze(P):
        """the sleeves stay inside the lames of the upper arm, the splint above the elbow and the couter"""
        m = np.where(P[:, 0] < 0, -1.0, 1.0); Q = P * np.stack([m, 0 * m + 1, 0 * m + 1], 1); A, E, W = J['upperarm_l'], J['lowerarm_l'], J['hand_l']; d1, d2 = unit(E - A), unit(W - E); on = (Q[:, 0] > .20) & (Q[:, 2] > 1.0)
        R = Revolve(A, d1, [.744, 0, .668], [0, -1., 0], None); b = (Q - A) @ d1; c = A + d1 * b[:, None] + np.array([0, .0060, 0]) * smooth(.225, .20, b)[:, None]; q = Q - c; r = np.linalg.norm(q, axis=1); a = np.degrees(np.arctan2(q @ R.f, q @ R.u))
        top = np.interp(b, [.09, .148, .158, .186, .196, .212, .224, .266, .285, .31], [.0880, .0845, .0795, .0780, .0732, .0722, .0590, .0580, .0640, .20]) - .0030 * smooth(80, 130, np.abs(a)); k = np.minimum(1, top / np.maximum(r, 1e-6)); k = 1 - (1 - k) * smooth(176, 158, np.abs(a)) * smooth(.085, .125, b) * on; Q = c + q * k[:, None]
        e = unit(d1 - d2); w = np.cross(d1, d2); w = unit(w * np.sign(w[0])); f = unit(d1 + d2); C = E - e * .004; q = Q - C; r = np.maximum(np.linalg.norm(q, axis=1), 1e-6); x = q @ e / r; top = 1 / np.sqrt((x / .078) ** 2 + (q @ w / r / .073) ** 2 + (q @ f / r / .084) ** 2) - .0075; k = np.minimum(1, top / r); k = 1 - (1 - k) * smooth(-.22, .02, x) * smooth(1.40, 1.15, r / top) * on
        return (C + q * k[:, None]) * np.stack([m, 0 * m + 1, 0 * m + 1], 1)
    def waist(P):
        """tied in under the lames of the waist, so that it does not come through when he bends sideways"""
        P = P.copy(); g = smooth(1.050, 1.105, P[:, 2]) * smooth(1.262, 1.205, P[:, 2]) * (np.abs(P[:, 0]) < .205); c = np.array([0, -.010]); P[:, :2] = c + (P[:, :2] - c) * (1 - .085 * g)[:, None]; return P
    ga, gz = np.meshgrid(np.arange(36., 325., 2.), np.arange(1.15, 1.53, .006)); G = T(ga, gz, -.0035).reshape(-1, 3); GN = unit(T(ga, gz, .01).reshape(-1, 3) - G)
    held = lambda P: smooth(1.165, 1.200, P[:, 2]) * smooth(1.500, 1.455, P[:, 2]) * smooth(.200, .176, np.abs(P[:, 0]))                                 # what breastplate and back plate cover
    def back(P):
        """pressed flat under the back plate and in the gap at the sides"""
        g = held(P) * np.maximum(smooth(-.045, -.015, P[:, 1]), smooth(.10, .13, np.abs(P[:, 0])) * smooth(-.13, -.10, P[:, 1])); P = P.copy()
        for k in np.flatnonzero(g > 0): i = np.argmin(np.sum((G - P[k]) ** 2, 1)); P[k] -= GN[i] * max((P[k] - G[i]) @ GN[i], 0) * g[k]
        return P
    hose = lambda P: back(waist(squeeze(tuck(P)))); arms = voider.build(B, T, voider.skin_of(bpy.data.objects['Tights'], .0045, hose))
    M = mesh_part('Mail', bpy.data.objects['Tights'], lambda V: (V[:, 2] > .06) & (V[:, 2] < 1.64), 'spine_03', 'mail', .0045, uv=cyl, style=dict(kind='mail'), fit=hose, drop=voider.covered(*arms)); g = held(np.concatenate(M.v)); M.W = {b: w * (1 - g) + g * (b == 'spine_03') for b, w in M.W.items()}          # and moves with it
    # mail skirt: open in front where the tabard hangs, hem cut into points
    SK = Sect([(1.050, 0, -.018, .120, .115, .166, .166, 2.2, 2.1), (.980, 0, -.018, .130, .132, .192, .192, 2.3, 2.1), (.860, 0, -.018, .138, .148, .212, .212, 2.4, 2.1), (.680, 0, -.018, .142, .156, .222, .222, 2.4, 2.1)]); K = 22
    F = surf(SK, (lambda t: 24 + 10 * (1 - t), lambda t: 336 - 10 * (1 - t)), (lambda s: .752 + .034 * np.abs(((s * K) % 1) * 2 - 1) + .055 * np.abs(2 * s - 1) ** 6, 1.052), 0.0); s, t = np.meshgrid(np.linspace(0, 1, K * 2 + 1), np.linspace(0, 1, 7)); p = Patch(F, None, False); q = Part('MailSkirt', 'pelvis', 'mail', dict(kind='mail'), None, 'under'); P = F(s, t); q.quads(q.add(P, (s, t), (s * 1.12, P[..., 2])), p.normal(s, t))
    P = P.reshape(-1, 3); w = smooth(1.02, .74, P[:, 2]) * .80; l = smooth(-.07, .07, P[:, 0]); q.W = {'pelvis': 1 - w, 'thigh_l': w * l, 'thigh_r': w * (1 - l)}
    # ---------------------------------------------------------------------------------------------- gloves
    for sd, sg in (('l', 1), ('r', -1)):
        o = B.obj.copy(); o.data = B.obj.data.copy(); bpy.context.scene.collection.objects.link(o); import bmesh; bm = bmesh.new(); bm.from_mesh(o.data); bm.verts.ensure_lookup_table(); W0 = B.head('hand_' + sd); dd = unit(B.head('hand_' + sd) - B.head('lowerarm_' + sd))
        bmesh.ops.delete(bm, geom=[v for v in bm.verts if v.co.x * sg < .3 or (np.array(v.co) - W0) @ dd < -.03], context='VERTS'); bm.to_mesh(o.data); bm.free(); o.modifiers.clear(); m = o.modifiers.new('d', 'DECIMATE'); m.ratio = .22; dg = bpy.context.evaluated_depsgraph_get(); me = bpy.data.meshes.new_from_object(o.evaluated_get(dg)); o.modifiers.clear(); o.data = me
        mesh_part('Glove.' + sd.upper(), o, lambda V: V[:, 2] > 0, 'hand_' + sd, 'leather', .0016, style=dict(kind='glove'), halves=True); bpy.data.objects.remove(o)
    # ---------------------------------------------------------------------------------------------- belt, slung a little lower on his left
    # careful: on the torso tube +a is his right, on every other surface his left
    on = lambda a, z, o: T(np.asarray(a, float), np.asarray(z, float) + 0 * np.asarray(a, float), fo(np.asarray(z, float)) + .0150 + o); zb = lambda a: 1.060 - .010 * np.cos(rad(a)) + .012 * np.sin(rad(a))
    a = np.linspace(-180, 180, 45); P = on(a, zb(a), .0026 * smooth(95, 150, np.abs(a))); Nh = unit(P - np.stack([0 * a, 0 * a - .03, zb(a) - .010], 1)); N = unit(Nh + [0, 0, .50]); ribbon('Belt', P, N, .038, .0050, 'pelvis', 'leather', style=dict(orn='belt'))
    ii = np.array([i for i in range(1, 45, 2) if abs(i - 22) > 2]); st = Part('BeltStuds', 'pelvis', 'gold', dict(kind='rivet')); rivet_heads(st, P[ii] + N[ii] * .0048, N[ii], .0070, .55, 7, 2)
    Ns = unit(Nh[22] + [0, 0, .10]); c = P[22] + Ns * .0135 - [0, 0, .005]; collar_ring('BeltSun', c, Ns, [0, 0, 1], .017, .038, .013, 'pelvis', 1.0, 20, rivets=0, style=dict(orn='sunboss')); boss('BeltSunCore', c + Ns * .0066, Ns, [0, 0, 1], .0205, .0085, 'pelvis', lambda x, y: crown_ink(x, y - .0008, .054), 18, 3, dens=1.6)
    # chains hang in two swags over the fauld, uneven like everything on him
    for nm, a0, a1, dz, L in (('ChainR', 24, 92, .052, .036), ('ChainL', -24, -70, .036, .036)):
        u = np.linspace(0, 1, 9); aa = lerp(a0, a1, u); z = zb(aa) - .010 - dz * 4 * u * (1 - u); chain(nm, on(aa, z, .012), 'pelvis', L, .023, .0041, mat='iron', up=(.2, .1, 1), seg=5, m=8)
        p = PARTS[-1]; V = np.concatenate(p.v); m = smooth(.15, .21, np.abs(V[:, 0])); f, g = (torso.swing(k, V[:, 2], 'r' if a0 > 0 else 'l') for k in 'FS'); p.W = {b: f.get(b, 0) * (1 - m) + g.get(b, 0) * m for b in {**f, **g}}      # where a tasset pushes up from below it is lifted
    # ---- ring of gate keys on the right hip. It swings with the tasset it lies on
    # The chain lies over the edges of the two lower fauld lames, the ring hangs free below them, the keys lean on the lowest edge of the second lame
    TS = torso.TB; mir = np.array([-1., 1, 1]); hs = lambda a, z, o: TS(np.array(float(a)), np.array(float(z)), o) * mir; nl = lambda a, z: unit(hs(a, z, 1.) - hs(a, z, 0.)); a0 = 68.; bn = 'tasset_b_r'; n = nl(a0, .93)
    def at(z, r): q = hs(a0, z, 0.); return q + n * (r - q @ n)                                                              # r = distance from the axis of the body along n
    q0 = len(PARTS); link_mesh(Part('KeyRing', bn, 'iron', dict(kind='key'), None, 'plate'), (at(.970, .2725) + at(.915, .2760)) / 2, at(.970, .2725) - at(.915, .2760), n, .056, .056, .0032, 5, 14)
    chain('KeyChain', [on(a0, zb(a0), .010), at(1.032, .2350), at(.986, .2725), at(.968, .2735)], 'pelvis', .026, .017, .0032, mat='iron', up=(0, 1, .1), seg=5, m=7)
    for i, (da, L, tw, h) in enumerate(((-8, .150, 5, .0475), (1, .172, 2, .0430), (9, .138, 5, .0445))):
        top = at(.918, .2775 + .0016 * i) + np.cross(n, [0, 0, 1.]) * .010 * (i - 1); tgt = hs(a0 + da, .790, h); key(f'Key_{i}', top, tgt - top, rot([0, 0, 1], tw) @ nl(a0 + da, .80), L, bn, i)
    torso.hangs('S', PARTS[q0:], 'r')                                                                                # still at the belt, further down it moves with the lames it lies on
    # ---- trophy on the left hip: the visor of a knight who came before
    hl = lambda a, z, o: TS(np.array(float(a)), np.array(float(z)), o); a1, bl = 74., 'tasset_b_l'; c = hl(a1, .915, .040); n = unit(hl(a1, .90, 1.) - hl(a1, .90, 0.)); y = unit(np.array([.10, -.05, 1.]) - n * (np.array([.10, -.05, 1.]) @ n)); x = np.cross(y, n)
    def FV(s, t, o=0.0):
        s, t = np.broadcast_arrays(np.asarray(s, float), np.asarray(t, float)); q = 2 * s - 1; h = lerp(-.056, .040, t) - .012 * (1 - np.abs(q)) * (1 - t); w = lerp(.030, .046, smooth(0, .55, t)); dd = .030 * (1 - np.abs(q) ** 1.6) * (1 - .25 * t) + .003 + .005 * (1 - t) + .003 * q + np.asarray(o, float); return c + x * (q * w)[..., None] + y * h[..., None] + n * dd[..., None]
    q0 = len(PARTS); sheet('Trophy', FV, bl, n=(11, 7), shape=lambda A, z, s, t: .007 * keel(s - .5, .18, .05), band=.006, rim=.0022, rim_seg=3, inner='iron', mat='steel', ks=[(.5, 0)], style=dict(orn='trophy', worn=1), dens=1.3)
    for sg in (-1, 1):
        s0, s1 = (.5 + sg * .10, .5 + sg * .39); Q = [(s0, .60), (s1, .66), (s1, .72), (s0, .69)]; W_ = np.array([FV(np.array(a_), np.array(b_), .0035 + .007 * float(keel(np.array(a_) - .5, .18, .05))) for a_, b_ in Q]); e = Part(f'TrophySlit{sg}', bl, 'black', dict(kind='void'), None, 'plate'); k = e.add(W_[[0, 1, 3, 2]].reshape(2, 2, 3), None, (np.array([[0, .02], [0, .02]]), np.array([[0, 0], [.005, .005]]))); e.dens = .5; e.quads(k, np.tile(n, (2, 2, 1)))
    for sg in (-1, 1): chain(f'TrophyChain{sg}', [on(-(a1 + sg * 7), zb(-a1), .010), FV(np.array(.5 + sg * .36), np.array(.93), .004)], bl, .026, .016, .0030, mat='iron', up=(0, 1, .1), seg=5, m=7)
    torso.hangs('S', PARTS[q0:], 'l', lambda p, zv: zv if 'Chain' in p.name else .5 * zv + .5 * .90)                  # half stiff, half like the lames it lies on
    # ---------------------------------------------------------------------------------------------- straps
    u7 = np.linspace(0, 1, 6)
    for nm, S, angs, off, bone in (('F', torso.TF, (-24, 25), .0215, 'tasset_f_l'), ('S', torso.TB, (74, 112), .0255, 'tasset_b_l'), ('B', torso.TB, (164,), .0215, 'tasset_b_l')):
        for i, a_ in enumerate(angs):
            z = lerp(1.012, .934, u7); aa = a_ + 0 * z; ln = torso.lean(nm, aa, z); P = S(aa, z, off - ln - .010 * smooth(.972, 1.004, z)); q0 = len(PARTS); strap(f'Strap{nm}{i}.L', P, normal_on(S, aa, z - .012) if nm == 'F' else normal_on(S, aa, z), bone, .021, at=.62)
            if nm != 'B': torso.hangs(nm, PARTS[q0:], 'l', lambda p, zv: zv if p.name.endswith('.L') else 0 * zv + zv.mean())        # leather bends with what it lies on, its buckle does not
            else:
                for p in PARTS[q0:]: zv = np.concatenate(p.v)[:, 2]; k = torso.HANG * (smooth(.996, .968, zv) if p.name.endswith('.L') else 1 + 0 * zv); p.W = {'pelvis': 1 - k, bone: k}
            for p in list(PARTS[q0:]):
                if not (nm == 'S' and i == 0): mirrored([p])                                                         # keys hang where that one would be
    for i, b in enumerate((.385, .610)):                                                                             # the halves of the greaves
        aa = np.linspace(34, 104, 9); off = .0100 * (1 - smooth(56, 72, aa)) + .0045 + .0042 * bump(aa, 62, 5); q0 = len(PARTS); strap(f'StrapG{i}.L', CA(aa, np.full(9, b), off), normal_on(CA, aa, np.full(9, b)), 'calf_l', .019, at=.70, both=True); mirrored(PARTS[q0:])
    CH = Fast(torso.CHEST, 1.08, 1.53, 180, 60)
    for sg in (1, -1):                                                                                               # breast to back
        aa = np.linspace(70, 114, 8); z = 1.250; ch = CH(sg * aa, z + 0 * aa, .0105); bk = T(sg * -aa, z + 0 * aa, .0225); f = smooth(84, 98, aa)[:, None]; P = ch * (1 - f) + bk * f; strap(f'StrapB{"L" if sg > 0 else "R"}', P, unit(P * [1, 1, 0] - [0, -.045, 0]), 'spine_03', .026, .0036, at=.30, both=True)
    # ---------------------------------------------------------------------------------------------- cloth
    # half cape: gathered into four deep pleats under gorget and mantle, falls behind the arm and opens towards the hem. The modelled pleats are the rest shape of the simulation
    nc, nr = 17, 22; top = path_pts([(.012, .143, 1.496), (.045, .143, 1.511), (.080, .136, 1.529), (.105, .126, 1.542), (.140, .137, 1.555), (.215, .115, 1.568), (.300, .055, 1.560)]); u = np.linspace(0, 1, nc); r = np.linspace(0, 1, nr)[:, None]; tp = top(u); tg = unit((top(np.minimum(u + .02, 1)) - top(np.maximum(u - .02, 0))) * [1, 1, 0]); out0 = np.stack([-tg[:, 1], tg[:, 0]], 1); out0 *= np.sign(out0[:, 1:2])
    bx, by, bz = lerp(-.045, .600, u ** .94), .250 - .105 * smooth(.45, 1, u), .375 + .150 * (1 - u) ** 1.5 + .04 * smooth(.8, 1, u); fall = r ** .82; drop = np.sin(r * math.pi / 2) ** .75; P = np.zeros((nr, nc, 3)); hem = np.stack([.12 + 0 * u, np.ones(nc)], 1); hem /= np.linalg.norm(hem, axis=1, keepdims=True)
    ph = 2 * math.pi * (4 * u + .10 + .10 * np.sin(2.2 * r + 5 * u) * r); wave = np.cos(ph) + .22 * np.sin(2.3 * ph + 1); grow = .0125 + (.0440 * (.75 + .25 * np.sin(u * 8 + 1)) - .0125) * smooth(.02, .85, r); shift = (wave - 1.05 * smooth(.45, 0, r)) * grow
    o = out0[None] * (1 - drop[..., None]) + hem[None] * drop[..., None]; P[..., 0] = lerp(tp[:, 0], bx, fall) + o[..., 0] * shift; P[..., 1] = lerp(tp[:, 1], by, drop) + o[..., 1] * shift; P[..., 2] = lerp(tp[:, 2], bz, r); wl = smooth(.05, .98, u); grid_cloth('Cloth_Cape', P[:, ::-1], {'spine_03': (1 - wl)[::-1], 'clavicle_l': wl[::-1]}, .55)
    # where it starts one sees how it is worn: gathered into a stitched strip of leather that is turned over the edge of the gorget, held by two gilded clasps with a chain between them
    uu = np.linspace(0, 1, 200); xx = top(uu)[:, 0]; at_ = lambda s: np.interp(lerp(.002, .101, np.asarray(s, float)), np.concatenate([[.0], xx]), np.concatenate([[0.], uu])); far = lambda s: np.minimum(lerp(.002, .101, np.asarray(s, float)) - .012, 0)
    drop_, away = curve((0, .033), (.30, .017), (.52, .004), (.72, -.007), (.86, -.0115), (1, -.0100)), curve((0, .0225), (.30, .0200), (.52, .0170), (.72, .0100), (.86, -.004), (1, -.0190))
    def FC(s, t, o=0.0):
        s, t = np.broadcast_arrays(np.asarray(s, float), np.asarray(t, float)); u_ = at_(s); b = top(u_); a_ = np.clip(u_, .012, .985); q = unit((top(a_ + .012) - top(a_ - .012)) * [1, 1, 0]); n_ = np.stack([-q[..., 1], q[..., 0]], -1); n_ = n_ * np.sign(n_[..., 1:2]); w = away(t) + np.asarray(o, float); return b + np.stack([far(s) + n_[..., 0] * w, n_[..., 1] * w, -drop_(t)], -1)
    held_by = lambda P_: (lambda c: {'spine_03': 1 - c, 'clavicle_l': c})(smooth(.05, .98, np.interp(P_[:, 0], xx[:150], uu[:150])))
    q0 = len(PARTS); sheet('CapeStrip', FC, 'spine_03', n=(29, 7), shape=lambda a_, b_, s, t: .0030 * np.abs(np.sin(s * math.pi * 11 + .5 * np.sin(s * 17))) ** .7 * smooth(0, .16, t) * smooth(1, .7, t) - .0032 * np.exp(-((t - .52) / .07) ** 2), rim=.0030, rim_seg=3, rim_edges='b', mat='leather', tex='under', style=dict(orn='strap', gild=''), dens=1.1)
    for i, (s_, r_) in enumerate(((.12, .0195), (.86, .0165))):
        n_ = unit(FC(np.array(s_), np.array(.34), 1.) - FC(np.array(s_), np.array(.34), 0.) + [0, 0, .12]); c = FC(np.array(s_), np.array(.30), .0040); collar_ring(f'Clasp{i}', c, n_, [0, 0, 1], r_ * .48, r_, .0065, 'spine_03', 1.0, 14, rivets=0, style=dict(orn='sunboss')); boss(f'ClaspCore{i}', c + n_ * .0034, n_, [0, 0, 1], r_ * .55, .0052, 'spine_03', None, 12, 2, mat='gold')
    c0, c1 = (FC(np.array(s_), np.array(.16), .0085) for s_ in (.22, .76)); u5 = np.linspace(0, 1, 7)[:, None]; chain('ClaspChain', lerp(c0, c1, u5) + np.array([0, .004, -.030]) * (4 * u5 * (1 - u5)), 'spine_03', .0165, .0105, .0021, mat='gold', up=(0, 1, .2), seg=5, m=7)
    for p in PARTS[q0:]: V_ = np.concatenate(p.v); p.W = held_by(V_ if p.name.startswith(('CapeStrip', 'ClaspChain')) else np.tile(V_.mean(0), (len(V_), 1)))
    w_ = np.linalg.norm(np.diff(P, axis=1), axis=2).sum(1); print('  cape: width of the cut cloth', [round(float(np.interp(x, np.linspace(0, 1, nr), w_)), 3) for x in np.linspace(0, 1, 9)], 'length', round(float(np.linalg.norm(np.diff(P, axis=0), axis=2).sum(0).mean()), 3))
    def flap(name, a0, a1, z1, grow, nc, nr, tear, fold, kf, tuck=.012):
        """hangs from the belt: lies on the fauld, then falls free. a in degrees on the torso tube"""
        zf = .958; a = np.linspace(a0, a1, nc); top = zb(a) + .006; P = np.zeros((nr, nc, 3)); u = np.linspace(-1, 1, nc)               # its upper edge follows the slanting belt and stays behind it
        for j, k in enumerate(np.linspace(0, 1, nr)):
            zz = lerp(top, z1, k); zs = np.maximum(zz, zf); X = T(a, zs, fauld(zs) + .0014 + .0040 * smooth(1.034, 1.020, zs) + .0080 * smooth(1.024, .985, zs) + .0030 * bump(a, 0, 11) * smooth(1.012, 1.001, zs)); f = smooth(1.03, .90, zz); P[j] = X; P[j, :, 2] = zz; P[j, :, 0] *= 1 + grow * (zf - np.minimum(zz, zf)) / (zf - z1); nrm = unit(X * [1, 1, 0] - np.array([0, -.03, 0])); P[j] += nrm * (fold * np.cos(u * kf) * f)[:, None]
        N = np.cross(P[0, 1] - P[0, 0], P[1, 0] - P[0, 0]); out = P[0, nc // 2] - np.array([0, -.03, P[0, nc // 2, 2]]); return grid_cloth(name, P if N @ out > 0 else P[:, ::-1], {'pelvis': np.ones(nc)}, tear)
    fauld = lambda z: fo(z) + .0084 + .0070 * smooth(1.0, .965, z)
    flap('Cloth_Tabard', -29, 29, .430, .16, 9, 15, .40, .006, 9.4)
    # The tail of the skirt hangs between the rear tassets, gathered into four deep pleats. The cape lies on it, and how the solver sees it decides whether the cape hangs still:
    # pleats three columns wide, because it takes the direction of the cloth from three columns on either side; both edges turn in towards the legs; and it stays narrow, away from where the cape goes round his side
    nc, nr = 13, 15; u = np.linspace(-1, 1, nc); P = np.zeros((nr, nc, 3)); a = 180 + 18.0 * u
    for j, zz in enumerate(np.linspace(1.064, .335, nr)):
        zs = max(zz, .958); X = T(a, np.full(nc, zs), fauld(zs) + .0050 + .008 * smooth(1.045, 1.00, zs)); half = np.abs(X[:, 0]).max(); fall = smooth(.97, .335, zz); amp = .0030 + .0300 * smooth(.99, .50, zz)
        P[j, :, 0] = np.sign(u) * np.abs(X[:, 0]) * (1 + .070 / half * smooth(.70, .335, zz)) * (1 - .35 * smooth(.95, .50, zz)); P[j, :, 1] = lerp(X[:, 1], X[nc // 2, 1] + .012, smooth(.98, .80, zz)) + .030 * fall - .020 * u ** 2 * smooth(.97, .62, zz) + amp * (-np.cos(math.pi * 4 * (u + 1) + .35 * np.sin(zz * 9)) * (1 - .25 * np.abs(u)) + .25 * smooth(.99, .8, zz)); P[j, :, 2] = zz
    N = np.cross(P[0, 1] - P[0, 0], P[1, 0] - P[0, 0]); grid_cloth('Cloth_Skirt', P if N[1] > 0 else P[:, ::-1], {'pelvis': np.ones(nc)}, .45); w_ = np.linalg.norm(np.diff(P, axis=1), axis=2).sum(1); print('  skirt: width of the cut cloth', [round(float(np.interp(x, np.linspace(0, 1, nr), w_)), 3) for x in np.linspace(0, 1, 8)], 'length', round(float(np.linalg.norm(np.diff(P, axis=0), axis=2).sum(0).mean()), 3))
