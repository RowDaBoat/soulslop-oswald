"""HIDDEN: finds the faces nobody can ever see, so that triangles and texels go where the player looks.

The complete armour is filmed in many moments of the real clips (helper bones driven and head turned to the player like in the runtime), from all sides and from the heights a camera gets to.
Every triangle has its own colour, so the pictures tell which ones were seen and how large they were. What never covers two pixels is left out (finish.seen_by, reduce.py).
"""
import bpy, os, math, json, subprocess, shutil
import numpy as np
from mathutils import Quaternion, Vector
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(os.path.dirname(HERE)); ANIMS = os.path.join(ROOT, 'public/assets/anims')
POSES = [('idle', 1.6), ('mace_light', .65), ('mace_light', 1.35), ('mace_light', 2.1), ('mace_light', 2.65), ('mace_heavy', 1.35), ('mace_heavy', 1.75), ('kneel', .3), ('rise', 1.8), ('stagger', 1.0), ('circlet', 1.0), ('walk_f', .35), ('death', 1.9), ('death', 3.0), ('death', 4.5)]
# the same with a look at the player in front of him, to his left and to his right (see gaze)
LOOKS = [('idle', 1.6, 0, -.35), ('idle', 1.6, 0, -.75), ('idle', 4.0, .7, -.6), ('idle', 4.0, -.7, -.6), ('idle', 1.6, 1.35, -.6), ('idle', 1.6, -1.35, -.6), ('walk_f', .4, .3, -.5), ('walk_f', 1.1, -.3, -.7), ('strafe_l', .6, -.5, -.6), ('strafe_r', .6, .5, -.6), ('turn_l', .8, 1.35, -.5), ('turn_r', .8, -1.35, -.5),
         ('idle', 5.2, 1.0, -.3), ('idle', 5.2, -1.0, -.3), ('walk_b', .7, 0, -.6), ('mace_light', .5, .35, -.45), ('mace_heavy', .8, -.35, -.45), ('rise', 3.6, 0, -.6)]
# poses he stays in for a long time: six times as many pictures of these
HELD = [('death', 4.55), ('kneel', 3.5), ('idle', 1.6), ('idle', 1.6, 0, -.55)] * 6
DRV = [('pauldron', 'upperarm', .55), ('couter', 'lowerarm', .5), ('poleyn', 'calf', .5), ('tasset_f', 'thigh', .6), ('tasset_b', 'thigh', .35)]
unit = lambda v: v / np.maximum(np.linalg.norm(v, axis=-1, keepdims=True), 1e-12)

def gaze(rig, side, pitch, chest=1.0):
    """The runtime lets him look at the player (src/characters/procedural.ts): side = that way from where his chest points (up to 1.35 rad), pitch = height of the look (down to -.75 rad: the player is half as tall)"""
    pb = rig.pose.bones; ahead = lambda b: (pb[b].matrix.to_quaternion() @ rig.data.bones[b].matrix_local.to_quaternion().inverted()) @ Vector((0, -1, 0)); wrap = lambda a: (a + math.pi) % (2 * math.pi) - math.pi; clamp = lambda x, a, b: max(a, min(b, x))
    h, c = ahead('head'), ahead('spine_03'); yaw = clamp(wrap(math.atan2(c.x, -c.y) + clamp(side, -1.35, 1.35) - math.atan2(h.x, -h.y)), -1.5, 1.5); pitch = clamp(clamp(pitch, -.75, .65) - math.asin(clamp(h.z, -1, 1)), -.8, .8); c = .24 * chest
    for b, y, p in (('spine_03', yaw * c, pitch * c * .6), ('neck_01', yaw * .32, pitch * .32), ('head', yaw * (.68 - c), pitch * (.68 - c * .6))):
        f = ahead(b); l = math.hypot(f.x, f.y); k = clamp((l - .08) / .27, 0, 1); p *= k * k * (3 - 2 * k); fx, fy = (f.x / l, f.y / l) if l > .05 else (0, -1); q = Quaternion((0, 0, 1), y) @ Quaternion((fy, -fx, 0), p); m = pb[b].matrix.copy(); t = m.translation.copy(); r = (q @ m.to_quaternion()).to_matrix().to_4x4(); r.translation = t
        pb[b].matrix = r; bpy.context.view_layer.update()

def readable(src, plain):
    """unpacks the compressed clips, Blender cannot read them"""
    js = "import {NodeIO} from '@gltf-transform/core';import {ALL_EXTENSIONS} from '@gltf-transform/extensions';import {MeshoptDecoder} from 'meshoptimizer';await MeshoptDecoder.ready;const io=new NodeIO().registerExtensions(ALL_EXTENSIONS).registerDependencies({'meshopt.decoder':MeshoptDecoder});const d=await io.read(process.argv[1]);d.getRoot().listExtensionsUsed().forEach(e=>e.dispose());await io.write(process.argv[2],d)"
    subprocess.run([shutil.which('node') or '/opt/homebrew/bin/node', '--input-type=module', '-e', js, src, plain], check=True, cwd=ROOT)
def matrices(work, folder=ANIMS):
    """skinning matrices {bone: 4x4} for every pose (clip, seconds) or (clip, seconds, side, pitch), the latter with a look at the player. The clips are those of folder/oswald.glb"""
    src, plain = os.path.join(folder, 'oswald.glb'), os.path.join(work, 'anims_plain.glb')
    readable(src, plain); sc = bpy.context.scene; sc.render.fps = 60; old = set(bpy.data.objects); bpy.ops.import_scene.gltf(filepath=plain); rig = bpy.data.objects['Rig']; out = []
    for o in [o for o in bpy.data.objects if o not in old]: bpy.data.objects.remove(o)
    rig.data.pose_position = 'POSE'; ad = rig.animation_data or rig.animation_data_create(); pb = rig.pose.bones
    for b in pb: b.rotation_mode = 'QUATERNION'
    for clip, t, *look in POSES:
        act = next((x for x in bpy.data.actions if x.name == clip or x.name.split('_Rig')[0] == clip or x.name.startswith(clip + '_') and x.name[len(clip) + 1:].lower().startswith(('rig', 'arm'))), None)
        if act is None: print('hidden: no clip', clip, [x.name for x in bpy.data.actions][:20]); continue
        ad.action = act
        if act.slots: ad.action_slot = act.slots[0]
        sc.frame_set(int(t * 60))
        for h, d, k in DRV:
            for s in 'lr': pb[f'{h}_{s}'].rotation_quaternion = Quaternion().slerp(pb[f'{d}_{s}'].rotation_quaternion, k)
        bpy.context.view_layer.update()
        if look: gaze(rig, *look)
        out.append({b.name: np.array(b.matrix @ rig.data.bones[b.name].matrix_local.inverted()) for b in pb})
    ad.action = None
    for b in pb: b.matrix_basis.identity()
    for x in list(bpy.data.actions): bpy.data.actions.remove(x)
    rig.data.pose_position = 'REST'; bpy.context.view_layer.update(); return out

def pose(V, spans, M):
    """spans: [(first vertex, number, {bone: weight})]"""
    P = np.zeros_like(V)
    for k, n, W in spans:
        tot = sum(np.broadcast_to(np.asarray(w, float), (n,)) for w in W.values())
        for b, w in W.items(): m = M[b]; P[k:k + n] += (V[k:k + n] @ m[:3, :3].T + m[:3, 3]) * (np.broadcast_to(np.asarray(w, float), (n,)) / tot)[:, None]
    return P

FILM = dict(idle=7, walk_f=24, walk_b=15, strafe_l=15, strafe_r=15, turn_l=10, turn_r=10, mace_light=36, mace_heavy=30, circlet=22, kneel=9, rise=22, stagger=22, roar=20, death=34)          # so many moments of every clip, and LOOKS and HELD: eight minutes in all, twenty on a busy machine
def filmed(V, F, spans, work, skip, per=24, res=(1100, 1300), film=FILM, looks=LOOKS + HELD, start=0, folder=ANIMS):
    """largest number of pixels of every triangle in any picture. Pictures are taken like the player sees him: from all sides, from the floor up to above his head, near and far,
    in the moments of the real clips that `film` asks for and in the poses of `looks`, `per` pictures each. skip = triangles that are left out (cloth moves by itself, so it must not hide anything), start = number of the first picture (other numbers, other angles).
    folder = clips that are not published yet: only the moments are filmed in which he holds himself differently than in the published ones"""
    keep = np.flatnonzero(~skip); n = len(keep); assert n < 1 << 18, ('no more than 262143 triangles have a colour of their own', n)
    def moments(folder):
        clips = json.load(open(os.path.join(folder, 'oswald.json'))); clips = clips.get('clips', clips); length = lambda c: float((clips.get(c) or {}).get('duration') or (clips.get(c) or {}).get('length') or 1.0); new = [c for c in clips if c not in FILM]
        if new: print('  WARNING: clips that nobody films, add them to FILM:', *new, flush=True)
        old = POSES[:]; POSES[:] = [(c, (i + .5) / k * length(c)) for c, k in film.items() for i in range(k)] + list(looks); names = POSES[:]; M = matrices(work, folder); POSES[:] = old; return names, M
    names, M = moments(folder)
    if folder == ANIMS: names, M = [('rest', 0)] + names, [None] + M
    else: k = [i for i, (a, b) in enumerate(zip(M, moments(ANIMS)[1])) if max(np.abs(a[x] - b[x]).max() for x in a) > .035]; names, M = [names[i] for i in k], [M[i] for i in k]; print('  other than published:', ' '.join(f'{q[0]}@{q[1]:.2f}' for q in names), flush=True)
    me = bpy.data.meshes.new('numbers'); me.vertices.add(3 * n); me.loops.add(3 * n); me.loops.foreach_set('vertex_index', np.arange(3 * n)); me.polygons.add(n); me.polygons.foreach_set('loop_start', np.arange(n) * 3); me.polygons.foreach_set('loop_total', np.full(n, 3)); me.update()
    k = np.arange(1, n + 1); c = np.concatenate([(np.stack([k & 63, k >> 6 & 63, k >> 12 & 63], 1) * 4 + 2) / 255., np.ones((n, 1))], 1); at = me.color_attributes.new('number', 'BYTE_COLOR', 'CORNER'); at.data.foreach_set('color_srgb', np.repeat(c, 3, 0).astype(np.float32).ravel()); me.color_attributes.active_color = at
    sc = bpy.data.scenes.new('film'); o = bpy.data.objects.new('numbers', me); sc.collection.objects.link(o); cam = bpy.data.objects.new('camera', bpy.data.cameras.new('camera')); sc.collection.objects.link(cam); sc.camera = cam; cam.data.clip_start = .02; sc.render.engine = 'BLENDER_WORKBENCH'; sh = sc.display.shading; sh.light = 'FLAT'; sh.color_type = 'VERTEX'; sc.display.render_aa = 'OFF'
    sc.view_settings.view_transform = 'Standard'; r = sc.render; r.film_transparent = True; r.dither_intensity = 0; r.resolution_x, r.resolution_y = res; r.resolution_percentage = 100; r.image_settings.file_format = 'PNG'; r.image_settings.compression = 0; r.filepath = os.path.join(work, 'numbers.png'); best = np.zeros(n + 1, int); q = start; buf = np.empty(res[0] * res[1] * 4, np.float32); where = np.zeros((n + 1, 3)); T = F[keep]
    for i, m in enumerate(M):
        P = V if m is None else pose(V, spans, m); me.vertices.foreach_set('co', P[T].astype(np.float32).ravel()); me.update(); mid = P[T[:, 0]]; lo, hi = np.percentile(mid, 3, 0), np.percentile(mid, 97, 0)
        for j in range(per if m is not None else per * 2):
            q += 1; a = q * 2.39996; h = (.10, .40, .75, 1.05, 1.45, 2.0, 2.9)[q % 7]; d = (1.15, 1.6, 2.4)[q % 3]; aim = lo + (hi - lo) * np.array([.5, .5, (.25, .5, .75)[q // 7 % 3]]); eye = np.array([aim[0] + d * math.sin(a), aim[1] - d * math.cos(a), h]); cam.location = eye; cam.rotation_euler = Vector(aim - eye).to_track_quat('-Z', 'Y').to_euler(); cam.data.angle = 2 * math.atan((.62 if d < 1.5 else .95) / d * 1.05)
            bpy.ops.render.render(write_still=True, scene='film'); im = bpy.data.images.load(r.filepath); im.colorspace_settings.name = 'Non-Color'; im.pixels.foreach_get(buf); bpy.data.images.remove(im); g = buf.reshape(-1, 4); g = np.round(g[g[:, 3] > .5, :3] * 255).astype(int) - 2 >> 2; cnt = np.bincount(g[:, 0] + (g[:, 1] << 6) + (g[:, 2] << 12), minlength=n + 1)[:n + 1]; w = cnt > best; best[w] = cnt[w]; where[w] = (i, a, h)
        if i % 40 == 0: print('  filmed', i, 'of', len(M), 'moments, seen', int((best > 1).sum()), flush=True)
    os.remove(r.filepath); bpy.data.scenes.remove(sc); bpy.data.meshes.remove(me); out = np.zeros(len(F), int); out[keep] = best[1:]; w = np.zeros((len(F), 3)); w[keep] = where[1:]; return out, w, names
