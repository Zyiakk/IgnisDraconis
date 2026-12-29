"""Blender (headless): the skeletal FBX files for the kit (stage 1c) from build/ignisdraconis/model/dragon.blend.
  dragon.fbx   the armature with skin, hard, membrane and eyes (slots Scale, Horn, Membrane, Eye)
  saddle.fbx   the same armature with the saddle, reduced to SADDLE_TRIS (slots Leather, Bronze); the kit imports it onto the dragon's
               skeleton, the blueprint lets it follow the dragon's pose
Everything is mirrored in y first: the engine's FBX import mirrors y (measured with the stage 0 placeholder), so mirrored here the
bones `_l` arrive at y < 0 in the kit, the dragon's left as in scripts/ignisdraconis/dragon.py (x ahead, y right). Export settings as
VelvetPaws' cat_model.export: x100 on the armature with the scale applied, unit scale 0.01, -Z forward, Y up, no leaf bones; the
armature object is exported as 'Armature' (UE drops a Blender null of that name, so the bone 'root' is the skeleton's root).
Prints EXPORT OK <bones> <dragon tris> <saddle tris>.
Usage: blender -b --factory-startup --python-exit-code 1 --python tools/blender/id_export.py -- <build/ignisdraconis>"""
import os, sys
import bpy, bmesh
from mathutils import Matrix

argv = sys.argv[sys.argv.index("--") + 1:]
OUT = argv[0]; BLEND = os.path.join(OUT, "model", "dragon.blend")
DRAGON_PARTS = ("skin", "hard", "membrane", "eyes")
SADDLE_PARTS = ("saddle",)
SADDLE_TRIS = 20000
MAX_INFLUENCES = 4


def tris(o): return sum(len(p.vertices) - 2 for p in o.data.polygons)


def mirror_y(arm, meshes):
    """mesh data and bones mirrored in y (normals flipped back to outside, bone rolls negated)"""
    for o in meshes:
        o.data.transform(Matrix.Scale(-1, 4, (0, 1, 0))); o.data.flip_normals(); o.data.update()
    bpy.ops.object.select_all(action="DESELECT"); arm.select_set(True); bpy.context.view_layer.objects.active = arm
    bpy.ops.object.mode_set(mode="EDIT")
    for b in arm.data.edit_bones:
        b.head.y, b.tail.y = -b.head.y, -b.tail.y; b.roll = -b.roll
    bpy.ops.object.mode_set(mode="OBJECT")


def reduce(o, target):
    if tris(o) <= target: return
    d = o.modifiers.new("dec", "DECIMATE"); d.ratio = target / tris(o); d.use_collapse_triangulate = True
    bpy.ops.object.select_all(action="DESELECT"); o.select_set(True); bpy.context.view_layer.objects.active = o
    # the armature modifier first in the stack stays unapplied (weights are kept by the decimate)
    for m in list(o.modifiers):
        if m.type == "DECIMATE": bpy.ops.object.modifier_apply(modifier=m.name)


def limit_weights(o):
    bpy.ops.object.select_all(action="DESELECT"); o.select_set(True); bpy.context.view_layer.objects.active = o
    bpy.ops.object.vertex_group_limit_total(group_select_mode="ALL", limit=MAX_INFLUENCES)
    bpy.ops.object.vertex_group_normalize_all(group_select_mode="ALL", lock_active=False)


def export(parts, path, target=None):
    bpy.ops.wm.open_mainfile(filepath=BLEND)
    arm = bpy.data.objects["root"]; meshes = [bpy.data.objects[n] for n in parts]
    for o in list(bpy.data.objects):
        if o.type == "MESH" and o.name not in parts: bpy.data.objects.remove(o)
    if target:
        for o in meshes: reduce(o, target)
    for o in meshes:
        limit_weights(o)
        un = [v.index for v in o.data.vertices if not any(g.weight > 0 for g in v.groups)]
        if un: raise RuntimeError("%s: %d vertices without weight" % (o.name, len(un)))
    mirror_y(arm, meshes)
    sc = bpy.context.scene; sc.unit_settings.system = "METRIC"; sc.unit_settings.scale_length = 0.01
    arm.scale = (100, 100, 100); arm.name = "Armature"
    bpy.ops.object.select_all(action="DESELECT")
    for o in [arm] + meshes: o.select_set(True)
    bpy.context.view_layer.objects.active = arm; bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    bpy.ops.export_scene.fbx(filepath=path, use_selection=True, object_types={"ARMATURE", "MESH"}, apply_unit_scale=True,
                             apply_scale_options="FBX_SCALE_NONE", global_scale=1.0, add_leaf_bones=False, bake_anim=False,
                             use_armature_deform_only=False, primary_bone_axis="Y", secondary_bone_axis="X", mesh_smooth_type="FACE",
                             use_mesh_modifiers=False, axis_forward="-Z", axis_up="Y")
    return len(arm.data.bones), sum(tris(o) for o in meshes)


def main():
    nb, td = export(DRAGON_PARTS, os.path.join(OUT, "dragon.fbx"))
    nb2, ts = export(SADDLE_PARTS, os.path.join(OUT, "saddle.fbx"), SADDLE_TRIS)
    assert nb == nb2
    print("EXPORT OK %d %d %d" % (nb, td, ts))


main()
