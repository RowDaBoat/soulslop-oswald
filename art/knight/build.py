"""The knight. blender -b --factory-startup --disable-autoexec -P art/knight/build.py -- [--only torso,helm] [--look OUT.png --views spec;spec] [--light studio|dungeon]
view spec: name@x,y,z,height"""
import sys, os, argparse, time, importlib
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
from forge import *
import look
ap = argparse.ArgumentParser(); ap.add_argument('--only', default='helm,torso,arms,hands,legs,under,cloth,gear'); ap.add_argument('--cache-only', action='store_true'); ap.add_argument('--look'); ap.add_argument('--views', default='front@0,-.03,1.2,.8;q@0,-.03,1.2,.8;back@0,-.03,1.2,.8'); ap.add_argument('--light', default='studio'); ap.add_argument('--size', default='560x760'); ap.add_argument('--cols', type=int); ap.add_argument('--body', type=int, default=1); ap.add_argument('--tol', type=float, default=.00022)
ap.add_argument('--nocape', action='store_true'); ap.add_argument('--bake'); ap.add_argument('--res', type=int, default=1024); ap.add_argument('--final', action='store_true'); ap.add_argument('--tris', type=int, default=50000); ap.add_argument('--tight', action='store_true'); ap.add_argument('--work'); ap.add_argument('--hide', default=''); ap.add_argument('--low', type=float, default=0, help='show the game mesh instead of the dense one, at this tolerance in mm (2.3 = that of the last bakes)')
a = ap.parse_args(sys.argv[sys.argv.index('--') + 1:]); t0 = time.time(); B = Body('knight')
for s in a.only.split(','): section(s, B)
if a.cache_only: print(a.only, len(PARTS), 'parts', round(time.time() - t0, 1), 's'); sys.exit(0)
import battle; print('cuts on plates', battle.scars(PARTS)); print('PARTS', len(PARTS), 'rivets', len(RIVETS), 'grid points', sum(p.P.shape[0] * p.P.shape[1] for p in PARTS), 'time', round(time.time() - t0, 2))
if a.look:                                                                       # view spec may start with a pose: idle@.5|bq@x,y,z,height (posing.py)
    sheet_, last, keep = [], None, (list(PARTS), list(RIVETS)); B.obj.hide_render = True; bpy.data.objects['Tights'].hide_render = bpy.data.objects['Skirt'].hide_render = True; import re; V = []
    def centre(w, q):                                                            # x,y,z or a bone, with an offset in metres: hand_r or hand_r:0:-.05:.02
        if q[0][0].isdigit() or q[0][0] in '-+.': return [float(x) for x in q[:3]]
        import posing; b, *d = q[0].split(':'); M = posing.Clips().at(w)[b]; h = M[:3, :3] @ B.head(b) + M[:3, 3]; return [float(h[i]) + float(d[i] if d else 0) for i in range(3)]
    for v in a.views.split(';'): w, _, q = v.strip().rpartition('|'); c = q.split('@')[1].split(','); V.append((w or 'rest', q.split('@')[0], centre(w or 'rest', c), float(c[-1])))
    if a.hide: keep = ([p for p in keep[0] if not re.match(a.hide, p.name)], keep[1])
    if a.low: import finish; print('game mesh', sum(finish.lean(p, a.low / 1000)[3] for p in keep[0]), 'triangles + rivets', sum(len(finish.rivet_grids(finish.seg_(r), finish.rings_(r))[1]) for r in keep[1]))
    for w in dict.fromkeys(v[0] for v in V):
        P_, R_ = keep
        if w != 'rest': import posing; M = posing.Clips().at(w); P_, R_ = posing.posed(*keep, M)
        RIVETS[:] = R_; objs, n = look.show(P_, tol=a.tol) if not a.low else look.show_low(P_, [finish.lean(p, a.low / 1000) for p in keep[0]])
        if w == 'rest' and 'cloth' in a.only and not a.nocape: import cloth; objs += cloth.objects(look.quick_material('cloth'), look.quick_material('cloth'))
        for o in objs: o['pose'] = w; o.modifiers.clear()
    print('preview tris', n, 'time', round(time.time() - t0, 2)); look.render(a.look, V, size=tuple(map(int, a.size.split('x'))), kind=a.light, cols=a.cols); print('time', round(time.time() - t0, 2))
if a.bake:
    import finish, cloth; from finish import *
    if a.work: finish.WORK = os.path.join(os.path.dirname(finish.WORK), a.work)              # tests must not touch the files of a running bake
    import wool; os.makedirs(finish.WORK, exist_ok=True); WF = os.path.join(os.path.dirname(finish.WORK), 'wool'); mt = detail.mail_textures(finish.WORK, 1024 if a.final else 512); tex = {w: wool.cached(w, WF, 1) for w in ('cape', 'tabard', 'doublet')}; finish.log('cloth and mail painted')
    import shutil; os.makedirs(finish.RETRO_OUT, exist_ok=True); [shutil.copyfile(tex[w]['retro'], os.path.join(finish.RETRO_OUT, f'knight_cloth_{w}.png')) for w in ('cape', 'tabard')]      # cheap things first: a mistake here must not cost a bake
    r = finish.make(B, res=a.res, final=a.final, target=a.tris, tight=a.tight); man = dict(id='knight', mode='final' if a.final else 'preview', materials={}); objs = [r['L'], *r['tiles']]; f = r['files']['plate']
    man['materials']['knight_plate'] = dict(files=f, alpha=False, extras=dict(chrome=.85, detail=.15, retroTint=[.72, .90, 1.22]), double=True, emissive=1); man['materials']['knight_plate_soft'] = dict(files=f, alpha=False, extras=dict(chrome=0.0), double=True, emissive=1)
    for t in r['tiles']: n = t.data.materials[0].name; man['materials'][n] = dict(files=r['files']['mantle'] if 'mantle' in n else mt if 'mail' in n else tex['doublet'], alpha='mantle' in n, extras=dict(chrome=1.0, detail=0.0) if 'mail' in n else dict(chrome=0.0), double=True, emissive=1)
    mc, mb = bpy.data.materials.new('knight_cloth_cape'), bpy.data.materials.new('knight_cloth_tabard'); cape, tab = cloth.objects(mc, mb)
    for o, w in ((cape, 'cape'), (tab, 'tabard')): man['materials'][o.data.materials[0].name] = dict(files=tex[w], alpha=True, extras=dict(chrome=0.0), double=True, emissive=1); objs.append(o)
    import rack; objs += rack.attach(man, finish.log)
    finish.export(objs, man, os.path.abspath(a.bake)); print('time', round(time.time() - t0, 2))
