"""Retarget CC0 library clips (art/anim/library/*.glb, T-pose rig) onto our A-pose characters.

As a module (inside Blender):   from retarget import Retargeter
    rt = Retargeter(rig_object); motion = rt.load('art/anim/library/sword-attack.glb'); rt.bake(motion, 'attack')
Command line (preview / placeholder export):
    blender -b --factory-startup -P tools/anim/retarget.py -- knight out.glb clip1[=name] clip2[=name] ... [--with-body]
"""
import bpy, sys, os, math
import numpy as np
from mathutils import Matrix, Quaternion, Vector
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
FPS = 60
unit = lambda v: v / max(np.linalg.norm(v), 1e-9)

def rot_between(a, b):
    return np.array(Vector(unit(a)).rotation_difference(Vector(unit(b))).to_matrix())
def basis(d, across):
    y = unit(d); z = unit(np.cross(across, y)); return np.stack([np.cross(y, z), y, z], 1)

FINGERS = ['thumb', 'index', 'middle', 'ring', 'pinky']
NEXT = {'upperarm': 'lowerarm', 'lowerarm': 'hand', 'thigh': 'calf', 'calf': 'foot'}

class Motion:
    """World-space bone motion on the target skeleton: rot[bone] = (n,3,3), pos[bone] = (n,3), times in seconds."""
    def __init__(self, t, rot, pos): self.t, self.rot, self.pos = t, rot, pos

class Retargeter:
    def __init__(self, rig):
        self.rig = rig; self.names = [b.name for b in rig.data.bones]
        self.parent = {b.name: (b.parent.name if b.parent else None) for b in rig.data.bones}
        M = {b.name: np.array(rig.matrix_world @ b.matrix_local) for b in rig.data.bones}
        self.rest = M; self.Rr = {k: m[:3, :3] for k, m in M.items()}; self.Pr = {k: m[:3, 3] for k, m in M.items()}
        self.tail = {b.name: np.array(rig.matrix_world @ b.tail_local) for b in rig.data.bones}

    def load(self, path):
        """-> Motion on our skeleton sampled at FPS"""
        before = set(bpy.data.objects); acts = set(bpy.data.actions)
        bpy.context.scene.render.fps = FPS
        bpy.ops.import_scene.gltf(filepath=path if os.path.isabs(path) else os.path.join(ROOT, path))
        new = [o for o in bpy.data.objects if o not in before]; src = next(o for o in new if o.type == 'ARMATURE')
        act = next(a for a in bpy.data.actions if a not in acts)
        ad = src.animation_data or src.animation_data_create()
        for tr in list(ad.nla_tracks): tr.mute = True
        ad.action = act
        if act.slots: ad.action_slot = act.slots[0]
        S = {b.name: np.array(src.matrix_world @ b.matrix_local) for b in src.data.bones}
        Sr = {k: m[:3, :3] / np.linalg.norm(m[:3, 0]) for k, m in S.items()}; Sp = {k: m[:3, 3] for k, m in S.items()}
        f0, f1 = act.frame_range; n = int(round(f1 - f0)) + 1; R = {k: np.empty((n, 3, 3)) for k in S}; X = {k: np.empty((n, 3)) for k in S}
        for i in range(n):
            bpy.context.scene.frame_set(int(f0) + i)
            for pb in src.pose.bones:
                m = np.array(src.matrix_world @ pb.matrix); R[pb.name][i] = m[:3, :3] / np.linalg.norm(m[:3, 0]); X[pb.name][i] = m[:3, 3]
        for o in new: bpy.data.objects.remove(o)
        bpy.data.actions.remove(act)
        # rest alignment: rotates our A-pose bone into the library's T-pose
        A = {k: np.eye(3) for k in self.names}
        for sd in 'lr':
            for b, nx in NEXT.items():
                b, nx = f'{b}_{sd}', f'{nx}_{sd}'; A[b] = rot_between(self.Pr[nx] - self.Pr[b], Sp[nx] - Sp[b])
            h = f'hand_{sd}'; m, i, p = f'middle_01_{sd}', f'index_01_{sd}', f'pinky_01_{sd}'
            A[h] = basis(Sp[m] - Sp[h], Sp[i] - Sp[p]) @ basis(self.Pr[m] - self.Pr[h], self.Pr[i] - self.Pr[p]).T
            for f in FINGERS:
                for k in (1, 2, 3):
                    b = f'{f}_0{k}_{sd}'; nx = f'{f}_0{k + 1}_{sd}' if k < 3 else None
                    dd = (self.Pr[nx] if nx else self.tail[b]) - self.Pr[b]; ds = (Sp[nx] if nx else Sp[f'{f}_04_leaf_{sd}']) - Sp[b]
                    A[b] = rot_between(A[h] @ dd, ds) @ A[h]
        k = self.Pr['pelvis'][2] / Sp['pelvis'][2]
        rot, pos = {}, {'pelvis': self.Pr['pelvis'] + k * (X['pelvis'] - Sp['pelvis'])}
        if 'root' in X: pos['root'] = k * (X['root'] - Sp['root'])
        for b in self.names:
            if b in R: rot[b] = R[b] @ Sr[b].T @ A[b] @ self.Rr[b]
        mo = Motion(np.arange(n) / FPS, rot, pos)
        # plant the feet where the source feet were (scaled)
        for sd in 'lr':
            sg = 1 if sd == 'l' else -1; f, th = f'foot_{sd}', f'thigh_{sd}'
            tgt = k * X[f].copy(); tgt[:, 0] += sg * (abs(self.Pr[th][0]) - k * abs(Sp[th][0])); tgt[:, 2] += self.Pr[f][2] - k * Sp[f][2]
            self.leg_ik(mo, sd, tgt)
        return mo

    # ---- kinematics on Motion ----
    def fk(self, mo, bones=None):
        """head positions (n,3) of every bone from rotations + pelvis"""
        P = {}
        for b in self.names:
            p = self.parent[b]
            if p is None: P[b] = mo.pos.get(b, np.zeros((len(mo.t), 3))); continue
            if b == 'pelvis': P[b] = mo.pos['pelvis']; continue
            off = self.Rr[p].T @ (self.Pr[b] - self.Pr[p]); Rp = mo.rot.get(p)
            P[b] = P[p] + (Rp @ off if Rp is not None else self.Rr[p] @ off)
        return P
    def two_bone(self, mo, a, b, c, target, pole=None):
        """rotate bones a,b so that joint c reaches target (n,3). Keeps the current bend plane unless pole (n,3) is given."""
        P = self.fk(mo); A0, B0, C0 = P[a], P[b], P[c]
        l1 = np.linalg.norm(self.Pr[b] - self.Pr[a]); l2 = np.linalg.norm(self.Pr[c] - self.Pr[b])
        for i in range(len(mo.t)):
            d = target[i] - A0[i]; L = np.clip(np.linalg.norm(d), abs(l1 - l2) + 1e-4, (l1 + l2) * .9995); d = unit(d)
            q = (pole[i] if pole is not None else B0[i]) - A0[i]; q = q - d * np.dot(q, d); q = unit(q)
            ca = (l1 * l1 + L * L - l2 * l2) / (2 * l1 * L); knee = A0[i] + d * l1 * ca + q * l1 * math.sqrt(max(0, 1 - ca * ca)); end = A0[i] + d * L
            mo.rot[a][i] = rot_between(B0[i] - A0[i], knee - A0[i]) @ mo.rot[a][i]
            mo.rot[b][i] = rot_between(C0[i] - B0[i], end - knee) @ mo.rot[b][i]
    def leg_ik(self, mo, sd, tgt): self.two_bone(mo, f'thigh_{sd}', f'calf_{sd}', f'foot_{sd}', tgt)
    def arm_ik(self, mo, sd, tgt, pole=None): self.two_bone(mo, f'upperarm_{sd}', f'lowerarm_{sd}', f'hand_{sd}', tgt, pole)

    def bake(self, mo, name, step=1):
        """Motion -> Blender action on the rig (quaternion keys on every bone, location on root and pelvis)"""
        rig = self.rig; act = bpy.data.actions.new(name); act.use_fake_user = True
        ad = rig.animation_data or rig.animation_data_create(); ad.action = act
        Wi = np.array(rig.matrix_world.inverted())[:3, :3]
        prev = {}
        for i in range(0, len(mo.t), step):
            fr = i
            G = {}
            for b in self.names:
                p = self.parent[b]; rl = (self.Rr[p].T @ self.Rr[b]) if p else self.Rr[b]
                Rp = G[p] if p else np.eye(3)
                R = mo.rot[b][i] if b in mo.rot else Rp @ rl
                G[b] = R; pb = rig.pose.bones[b]
                if b not in mo.rot and b not in mo.pos: continue
                q = Matrix((Rp @ rl).T @ R).to_quaternion()
                if b in prev and prev[b].dot(q) < 0: q.negate()
                prev[b] = q; pb.rotation_mode = 'QUATERNION'; pb.rotation_quaternion = q; pb.keyframe_insert('rotation_quaternion', frame=fr, group=b)
                if b in ('root', 'pelvis') and b in mo.pos:
                    if b == 'root': loc = self.Rr[b].T @ (mo.pos[b][i] - self.Pr[b])
                    else:
                        rp = mo.pos['root'][i] if 'root' in mo.pos else np.zeros(3); RR = G['root']
                        rest = rp + RR @ (self.Rr['root'].T @ (self.Pr[b] - self.Pr['root'])); loc = (Rp @ rl).T @ (mo.pos[b][i] - rest)
                    pb.location = Vector(loc); pb.keyframe_insert('location', frame=fr, group=b)
        return act

def export_glb(rig, path, with_body=False):
    for o in bpy.data.objects: o.hide_set(False); o.select_set(o == rig or (with_body and o.type == 'MESH' and o.name == 'Body'))
    bpy.context.view_layer.objects.active = rig
    bpy.ops.export_scene.gltf(filepath=path, export_format='GLB', use_selection=True, export_animations=True, export_animation_mode='ACTIONS',
        export_force_sampling=True, export_optimize_animation_size=True, export_optimize_animation_keep_anim_armature=False, export_def_bones=False, export_yup=True, export_skins=True)

def open_base(who):
    bpy.ops.wm.open_mainfile(filepath=os.path.join(ROOT, f'art/base/{who}_base.blend'), load_ui=False); bpy.context.scene.render.fps = FPS
    return bpy.data.objects['Rig']

if __name__ == '__main__':
    av = sys.argv[sys.argv.index('--') + 1:]; body = '--with-body' in av; av = [a for a in av if not a.startswith('--')]
    rig = open_base(av[0]); rt = Retargeter(rig)
    for c in av[2:]:
        lib, _, name = c.partition('='); rt.bake(rt.load(f'art/anim/library/{lib}.glb'), name or lib)
    export_glb(rig, os.path.abspath(av[1]), body); print('EXPORTED', av[1], [a.name for a in bpy.data.actions])
