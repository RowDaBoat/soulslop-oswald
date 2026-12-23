"""Builds the props: geometry, atlas, painted texture set, .blend for the character artists and .glb for the engine.

blender -b --factory-startup --disable-autoexec -P art/weapons/make.py -- sword|shield|flask|mace [--geo] [--res 2048] [--keep]
  --geo   geometry with stand-in materials only (seconds)          --res  atlas width for a quick look (default: the prop's own)
writes art/weapons/<name>.blend, art/weapons/export/<name>.glb and (without --geo) art/weapons/tex/<name>_*.png, art/weapons/retro/<material>.png
"""
import sys, os, importlib, time; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy
from forge import *
EMPTY = {'sword': dict(Sword_base=(0, .10, 0), Sword_tip=(0, .92, 0)), 'shield': dict(Shield_base=(0, -.52, .03), Shield_tip=(0, .30, .04)), 'flask': dict(Flask_base=(0, -.108, 0), Flask_tip=(0, .081, 0)), 'mace': dict(Mace_base=(0, .10, 0), Mace_tip=(0, 1.15, 0))}

def publish(name, o):
    """the .blend has one object at the origin and its empties. The .glb stands the prop upright (+Y up) under a node called Display"""
    for n, p in EMPTY[name].items(): empty(n, p, o)
    out = os.path.join(HERE, name + '.blend'); bpy.context.preferences.filepaths.save_version = 0; tmp = out[:-6] + f'.tmp{os.getpid()}.blend'
    for im in bpy.data.images:
        if im.source == 'FILE' and im.filepath: im.filepath = bpy.path.relpath(bpy.path.abspath(im.filepath), start=HERE)
    bpy.ops.wm.save_as_mainfile(filepath=tmp, compress=True, relative_remap=True); os.replace(tmp, out)
    d = bpy.data.objects.new('Display', None); bpy.context.scene.collection.objects.link(d); d.rotation_euler = (math.pi / 2, 0, 0); o.parent = d; g = os.path.join(HERE, 'export', name + '.glb')
    bpy.ops.export_scene.gltf(filepath=g, export_format='GLB', export_extras=True, export_yup=True, export_image_format='WEBP', export_image_quality=90, export_apply=False, export_animations=False)
    print(f'PUBLISHED {out} {os.path.getsize(out) // 1024} KB   {g} {os.path.getsize(g) // 1024} KB')

if __name__ == '__main__':
    a = sys.argv[sys.argv.index('--') + 1:]; name = a[0]; t0 = time.time(); new_scene(); mod = importlib.import_module(name); P = mod.build(); P.report()
    if '--geo' in a: o = make_object(P)
    else:
        import paint; res = int(a[a.index('--res') + 1]) if '--res' in a else P.atlas[0]; k = res / P.atlas[0]; P.atlas = (res, int(P.atlas[1] * k)); P.pad = max(2, int(P.pad * k)); P.res_k = k; o = paint.run(P, mod, name); import json; j = os.path.join(HERE, 'tex', name + '.json'); json.dump(dict(materials=paint.MANIFEST), open(j, 'w'), indent=1); o['baked'] = os.path.relpath(j, ROOT)
    publish(name, o); import subprocess, shutil
    if '--geo' not in a: subprocess.run([shutil.which('node') or '/opt/homebrew/bin/node', os.path.join(HERE, 'retro.mjs'), name], check=False)      # the 128 px textures of the 1997 look
    print(f'{name} {time.time() - t0:.1f}s')
