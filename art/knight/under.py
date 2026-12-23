"""Smooth-skinned underlayer: mail voiders, sleeves and skirt, arming hose, leather gloves and shoes. Only what can be seen."""
from forge import *
import legs
from arms import TURN

class Skin:
    """skin weights copied from a source mesh by nearest surface point"""
    def __init__(self, obj, only=None):
        me = obj.data; self.V = np.array([v.co for v in me.vertices]); F = [tuple(p.vertices) for p in me.polygons]; self.F = F; self.bvh = BVHTree.FromPolygons([Vector(v) for v in self.V], F); self.names = [g.name for g in obj.vertex_groups]
        self.W = np.zeros((len(me.vertices), len(self.names)), np.float32)
        for v in me.vertices:
            for g in v.groups: self.W[v.index, g.group] = g.weight
        self.W /= np.maximum(self.W.sum(1, keepdims=True), 1e-9)
    def __call__(self, P):
        R = np.zeros((len(P), len(self.names)), np.float32)
        for i, p in enumerate(P):
            q, n, f, d = self.bvh.find_nearest(Vector(p)); ids = list(self.F[f]); w = 1 / (np.linalg.norm(self.V[ids] - np.array(q), axis=1) ** 2 + 1e-7); R[i] = (w[:, None] * self.W[ids]).sum(0) / w.sum()
        R[R < .02] = 0; keep = np.argsort(-R, 1)[:, :4]; M = np.zeros_like(R); np.put_along_axis(M, keep, np.take_along_axis(R, keep, 1), 1); M /= M.sum(1, keepdims=True); return {n: M[:, i] for i, n in enumerate(self.names) if M[:, i].max() > 0}

def build(B):
    body = Skin(B.obj); sk = Skin(bpy.data.objects['Skirt']); x = lambda s: 2 * s - 1
    # mail skirt under the fauld, dagged hem
    F = Form([(.74, -.020, .150, .150, .212, 2.2, 2.2), (.85, -.020, .146, .146, .212, 2.2, 2.2), (.95, -.022, .140, .138, .200, 2.1, 2.1), (1.06, -.030, .124, .116, .172, 2.1, 2.1)])
    def skirt_w(P):                                                           # mail under a tasset moves exactly like the tasset (same weights as in legs.py), so neither cuts through the other. In between it follows the body
        W = {k: np.array(v, float) for k, v in sk(P).items()}; z = P[:, 2]; az = np.degrees(np.arctan2(np.abs(P[:, 0]), -(P[:, 1] + .02))); dn = smooth(.962, .895, z); f = smooth(19, 31, az) * smooth(86, 64, az) * dn; b = smooth(64, 86, az) * smooth(150, 126, az) * dn      # its top stays with the pelvis, under the fauld
       
        calm = lerp(.45, .80, smooth(.90, .79, z)); legs_ = W['thigh_l'] + W['thigh_r']; W['pelvis'] = W['pelvis'] + legs_ * (1 - calm)      # between the tassets the mail hangs from the belly: a raised knee comes out in front of it instead of lifting it over the fauld
        for k in ('thigh_l', 'thigh_r'): W[k] = W[k] * calm
        for k in W: W[k] *= 1 - f - b
        tb = .55 * smooth(.915, .76, z)
        for s, on_ in (('l', P[:, 0] > 0), ('r', P[:, 0] <= 0)):
            tf = legs.share(legs.mail_share, s)(P)
            for k, v in ((f'thigh_{s}', f * tf[f'thigh_{s}'] + b * tb), (f'tasset_f_{s}', f * tf[f'tasset_f_{s}']), (f'tasset_b_{s}', b * (1 - tb)), ('pelvis', f * tf['pelvis'])): W[k] = W.get(k, 0) + v * on_
        n = list(W); M = np.stack([np.broadcast_to(W[k], z.shape) for k in n], 1).copy(); M[M < np.sort(M, 1)[:, -4:-3]] = 0; M /= M.sum(1, keepdims=True); return {k: M[:, i] for i, k in enumerate(n) if M[:, i].max() > 0}      # four bones at most
    def fold(c):                                                              # it dips under the inner edge of the front tassets, but stays above the upper rim of the cuisses
        az = np.degrees(np.arctan2(np.abs(c.P[..., 0]), -(c.P[..., 1] + .02))); z = c.P[..., 2]
        return .005 * np.sin(rad(c.A * 9) + 1.3 * np.sin(rad(c.A * 2))) * smooth(1.0, .82, c.B) - .0170 * bump(az, 29, 14) * (1 - .50 * bump(z, .885, .030)) * smooth(.965, .93, z)
    sheet('MailSkirt', F, (0, 360), (lambda s: .792 + .012 * np.abs((s * 26) % 1 - .5) * 2 + .006 * np.sin(s * 17) + .058 * smooth(27, 5, np.minimum(s, 1 - s) * 360), 1.02), skirt_w, closed=True, shape=fold, rim=(None, None, 'thin', None), mat='mail', res=.008, wob=0, imp=.9)
    # torso mail: visible at the armpits and above the breast
    T = B.torso(); sheet('MailTorso', T, (0, 360), (1.18, 1.478), body, closed=True, off=.004, rim=None, mat='mail', res=.012, wob=0, imp=.3)
    with side('LR'):
        Sh, El, Hd = B.head('upperarm_l'), B.head('lowerarm_l'), B.head('hand_l'); du, df = unit(El - Sh), unit(Hd - El)
        ax = [Sh - du * .05 + np.array([0, .004, -.012]), Sh + du * .05, Sh + (El - Sh) * .55, El - du * .035, El + df * .035, El + (Hd - El) * .55]; A = Arch(ax, (.749, 0, .662), (curve((0, .062), (.2, .072), (.5, .058), (.72, .052), (1, .044)), curve((0, .085), (.2, .082), (.5, .057), (.72, .050), (1, .044)), curve((0, .074), (.2, .070), (.5, .056), (.72, .052), (1, .044)), curve((0, .078), (.2, .074), (.5, .056), (.72, .052), (1, .044)), 2.), side=(0, 1, 0))
        up_ = lambda P: ((P - Sh) @ du) / np.linalg.norm(El - Sh); lo_ = lambda P: ((P - El) @ df) / np.linalg.norm(Hd - El); tuck = lambda c: -.0125 * smooth(.35, .445, up_(c.P)) * smooth(.87, .79, up_(c.P)) - .0135 * smooth(.10, .24, lo_(c.P))      # skinned mail bends, the rerebrace over it does not: where the plate covers it, it keeps clear
        def sleeve(P):                                                        # below the lames of the shoulder the mail turns with them (arms.turn)
            W = body(P); b = up_(P); w = np.clip((TURN[1] - b) / (TURN[1] - TURN[0]), 0, 1) * smooth(.06, .24, b); W = {k: v * (1 - w) for k, v in W.items()}; W['pauldron_l'] = w; n = list(W); M = np.stack([W[k] for k in n], 1); M[M < np.sort(M, 1)[:, -4:-3]] = 0; M /= M.sum(1, keepdims=True); return {k: M[:, i] for i, k in enumerate(n) if M[:, i].max() > 0}
        sheet('MailArm.L', A, (0, 360), (.0, 1.0), sleeve, closed=True, shape=lambda c: .0022 * np.sin(c.B * 90 + 2 * np.sin(rad(c.A))) * bump(c.B, .74, .12) + tuck(c), rim=None, mat='mail', res=.009, wob=0, imp=.4)
        Hip, Kn, An = B.head('thigh_l'), B.head('calf_l'), B.head('foot_l'); dt, dc = unit(Kn - Hip), unit(An - Kn)
        TH = Tube(B.bvh('thigh', 'calf', 'pelvis'), np.array([Hip + (Kn - Hip) * t for t in np.linspace(.05, 1.0, 11)]), (0, -1, 0), harmonics=2, prange=(.05, 1.0), maxr=.16)
        sheet('Hose.L', TH, (0, 360), (.06, .845), body, closed=True, off=lambda a, b, s, t: .0045 - .0045 * smooth(.74, .80, b), shape=lambda c: .0018 * np.sin(c.B * 60 + 1.5 * np.sin(rad(c.A * 2))) * smooth(.6, .9, c.B), rim=None, mat='doublet', res=.012, wob=0, imp=.4)
        # mail behind and round the knee, slack in the bend
        CA = Tube(B.bvh('calf', 'foot', 'thigh'), np.array([Kn + (An - Kn) * t for t in np.linspace(-.24, .30, 10)]), (0, -1, 0), harmonics=3, prange=(-.24, .30)); sheet('MailKnee.L', CA, (0, 360), (-.235, .26), body, closed=True, off=.0066, shape=lambda c: .0016 * np.sin(c.B * 105 + 2 * np.sin(rad(c.A))) * smooth(100, 150, c.A) * smooth(260, 210, c.A) - .0085 * smooth(85, 52, np.abs((c.A + 180) % 360 - 180)) * smooth(-.040, -.095, c.B), rim=None, mat='mail', res=.009, wob=0, imp=.6)
