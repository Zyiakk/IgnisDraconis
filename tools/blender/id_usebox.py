"""Blender (headless): the invisible use box at the dragon's left shoulder (SM_ID_UseBox.fbx) from scripts/ignisdraconis/dragon.py.
(Until stage 1c this script also built the placeholder dragon of boxes.)
Usage: blender -b --factory-startup --python id_usebox.py -- <outdir>"""
import os, sys
import bpy

W = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(W, "scripts"))
from ignisdraconis import dragon as S

out = sys.argv[sys.argv.index("--") + 1]
os.makedirs(out, exist_ok=True)


def clear():
    bpy.ops.object.select_all(action="SELECT"); bpy.ops.object.delete()


def cube(name, centre, size, mat=None):
    """A box at a place of dragon.py. The engine's FBX import mirrors y (measured 2026-12-27: the use box at y -1.2 came in at
    +1.2), so the Blender mesh is built mirrored in y and the import mirrors it back (as an earlier vehicle mod does)."""
    centre = (centre[0], -centre[1], centre[2])
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=centre)
    o = bpy.context.active_object; o.name = name; o.scale = size
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    if mat: o.data.materials.append(mat)
    return o


def export(name):
    bpy.ops.object.select_all(action="SELECT")
    bpy.ops.export_scene.fbx(filepath=os.path.join(out, name + ".fbx"), use_selection=True, global_scale=1.0, apply_unit_scale=True,
                             bake_space_transform=True, object_types={"MESH"}, mesh_smooth_type="FACE", add_leaf_bones=False)


clear()
cube("SM_ID_UseBox", S.USE_BOX[0], S.USE_BOX[1])
bpy.ops.object.origin_set(type="ORIGIN_CURSOR")
export("SM_ID_UseBox")
print("USEBOX OK")
