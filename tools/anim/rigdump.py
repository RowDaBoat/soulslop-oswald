"""Base rig (art/base/<who>_base.blend) -> art/anim/rig/<who>.npz: skeleton, rest pose and bare body for the numpy toolkit, <who>_lo.npz the same with a light mesh for previews.
Only needed again if the base rig ever changes (the contract says it does not).
blender -b --factory-startup --disable-autoexec -P tools/anim/rigdump.py -- knight oswald"""
import bpy, os, sys, tempfile
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import rig as R
for who in sys.argv[sys.argv.index('--') + 1:]:
    bpy.ops.wm.open_mainfile(filepath=os.path.join(R.ROOT, f'art/base/{who}_base.blend'), load_ui=False, use_scripts=False)
    for o in bpy.data.objects: o.hide_set(False); o.select_set(o.name in ('Rig', 'Body'))
    bpy.context.view_layer.objects.active = bpy.data.objects['Rig']
    with tempfile.TemporaryDirectory() as d:
        f = os.path.join(d, 'b.glb'); bpy.ops.export_scene.gltf(filepath=f, export_format='GLB', use_selection=True, export_animations=False, export_def_bones=False, export_yup=True, export_skins=True)
        n = R.dump(f, os.path.join(R.ROOT, f'art/anim/rig/{who}.npz')); b = bpy.data.objects['Body']; m = b.modifiers.new('few', 'DECIMATE'); m.ratio = .24; b.modifiers.move(len(b.modifiers) - 1, 0); bpy.context.view_layer.objects.active = b
        bpy.ops.object.modifier_apply(modifier='few'); bpy.context.view_layer.objects.active = bpy.data.objects['Rig']; f = os.path.join(d, 'c.glb'); bpy.ops.export_scene.gltf(filepath=f, export_format='GLB', use_selection=True, export_animations=False, export_def_bones=False, export_yup=True, export_skins=True)
        R.dump(f, os.path.join(R.ROOT, f'art/anim/rig/{who}_lo.npz')); print('RIG', who, len(n))
