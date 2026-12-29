"""Blender (headless), stage 2: the dragon's ground sequences (scripts/ignisdraconis/anims.py) on the skeleton of
build/ignisdraconis/model/dragon.blend, exported as FBX for the kit's animimport: <build>/anim/<A_ID_*>.fbx.

Own pose code, no Blender constraints: every frame is solved into armature-space matrices of every bone (DragonRig.solve) - the body
(bob, pitch, roll), spine, neck and tail as rotations about each bone's head on top of the rest chain, the legs by a two-bone IK to a
foot target (the knee or elbow stays in its rest plane), wrist, hock and toes held level, the wings folded (id_model.FOLD) and the
membrane's helper bones placed between the folded edges (id_model.solve_helpers, the same rule). Then:
  export   like tools/blender/id_export.py: mirrored in y (the engine's FBX import mirrors it back), x100 (cm), 'Armature', no leaf
           bones; the mirrored pose of a bone is S M C with S the y mirror and C the turn between the mirrored rest and the
           mirrored bone's own rest (a bone keeps its name; its axes change hand).
  review   with --review: posed static look FBX of chosen frames (<build>/anim/look/<seq>_<frame>.fbx, look space like id_model).
Gates (raise): every leg reaches its target within IK_MISS, loops close (first frame = frame n), no foot under the ground.
Prints ANIMS OK <sequences> <frames>.
Usage: blender -b <build>/model/dragon.blend --python-exit-code 1 --python tools/blender/id_anims.py -- <build> [--review]"""
import math, os, sys
import bpy
from mathutils import Matrix, Quaternion, Vector

HERE = os.path.dirname(os.path.abspath(__file__)); W = os.path.dirname(os.path.dirname(HERE))
sys.path[:0] = [os.path.join(W, "scripts"), HERE]
argv = sys.argv[sys.argv.index("--") + 1:]
OUT = argv[0]; REVIEW = "--review" in argv
ONLY = next((a.split("=", 1)[1].split(",") for a in argv if a.startswith("--only=")), None)   # review only: these sequences
sys.argv = sys.argv[:sys.argv.index("--") + 1] + [os.path.join(OUT, "model")]      # id_model reads its out dir from argv
import id_model as M
from ignisdraconis import rig as R, anims as A

ANIM = os.path.join(OUT, "anim"); os.makedirs(ANIM, exist_ok=True)
from id_dragon_rig import DragonRig, sequence, complete, S3, IK_MISS

# ------------------------------------------------------------------------------------------------------------------ export
def export_armature(rig):
    """the mirrored armature in cm (as id_export: heads and tails y negated, rolls 0 negated stay 0), named 'Armature'"""
    data = bpy.data.armatures.new("ArmatureData"); ob = bpy.data.objects.new("Armature", data); bpy.context.scene.collection.objects.link(ob)
    bpy.context.view_layer.objects.active = ob; bpy.ops.object.mode_set(mode="EDIT")
    for b in rig.arm.data.bones:
        e = data.edit_bones.new(b.name)
        e.head = Vector((b.head_local.x, -b.head_local.y, b.head_local.z)) * 100.0
        e.tail = Vector((b.tail_local.x, -b.tail_local.y, b.tail_local.z)) * 100.0
        e.roll = 0.0
        e.use_deform = b.use_deform
    for b in rig.arm.data.bones:
        if b.parent: data.edit_bones[b.name].parent = data.edit_bones[b.parent.name]
    bpy.ops.object.mode_set(mode="OBJECT")
    for pb in ob.pose.bones: pb.rotation_mode = "QUATERNION"
    return ob


def mirrored(rig, ex, M4):
    """armature-space matrices of the export armature (cm) from the rig's (m)"""
    out = {}
    for n, Mx in M4.items():
        R0 = rig.rest[n].to_3x3(); R1 = ex.data.bones[n].matrix_local.to_3x3()
        C = (S3 @ R0).inverted() @ R1
        Rm = S3 @ Mx.to_3x3() @ C
        p = Mx.to_translation(); out[n] = Matrix.Translation(Vector((p.x, -p.y, p.z)) * 100.0) @ Rm.to_4x4()
    return out


def key_pose(ob, Mx, f):
    bones = ob.data.bones
    for pb in ob.pose.bones:
        b = bones[pb.name]; par = b.parent
        rest_local = b.matrix_local if par is None else par.matrix_local.inverted() @ b.matrix_local
        basis = rest_local.inverted() @ ((Mx[par.name].inverted() if par else Matrix.Identity(4)) @ Mx[pb.name])
        pb.rotation_quaternion = basis.to_quaternion().normalized(); pb.location = basis.to_translation()
        pb.keyframe_insert("rotation_quaternion", frame=f); pb.keyframe_insert("location", frame=f)


def build(rig, ex, name):
    n = A.frames(name); act = bpy.data.actions.new(name); ex.animation_data_create(); ex.animation_data.action = act
    first = None; low = 1e9; lowat = ""
    for f in range(n + 1):
        M4 = complete(rig, rig.solve(sequence(rig, name, f / A.FPS)))
        if f == 0: first = M4
        if f == n and name not in A.ONCE:
            gap = max((M4[b].to_translation() - first[b].to_translation()).length for b in M4)
            if gap > 1e-4: raise RuntimeError("%s does not loop: %.4f m" % (name, gap))
        if A.grounded(name, f / A.FPS):          # in the air (flight, after the leap, before touchdown) the ground is far below
            z, b = min(((M4[b] @ Vector((0, 0, 0))).z, b) for b in M4 if b.startswith(("fingers", "toes", "tail")))
            if z < low: low, lowat = z, "%s frame %d" % (b, f)
        key_pose(ex, mirrored(rig, ex, M4), f)
        if getattr(ex.animation_data, "action_slot", None) is None and getattr(act, "slots", None) and len(act.slots):
            ex.animation_data.action_slot = act.slots[0]
    if low < -0.01: raise RuntimeError("%s: a toe or the tail %.3f m under the ground (%s)" % (name, low, lowat))
    sc = bpy.context.scene; sc.frame_start = 0; sc.frame_end = n; sc.render.fps = A.FPS
    return act, n


REST_FRAME = -1       # the exporter writes the current pose as the bones' rest: the rest is keyed here and exported from it (VelvetPaws)


def export_fbx(ex, path):
    sc = bpy.context.scene; sc.unit_settings.system = "METRIC"; sc.unit_settings.scale_length = 0.01
    for pb in ex.pose.bones:
        pb.rotation_quaternion = Quaternion(); pb.location = Vector()
        pb.keyframe_insert("rotation_quaternion", frame=REST_FRAME); pb.keyframe_insert("location", frame=REST_FRAME)
    sc.frame_set(REST_FRAME)
    bpy.ops.object.select_all(action="DESELECT"); ex.select_set(True); bpy.context.view_layer.objects.active = ex
    bpy.ops.export_scene.fbx(filepath=path, use_selection=True, object_types={"ARMATURE"}, apply_unit_scale=True,
                             apply_scale_options="FBX_SCALE_NONE", global_scale=1.0, add_leaf_bones=False, bake_anim=True,
                             bake_anim_use_all_bones=True, bake_anim_use_nla_strips=False, bake_anim_use_all_actions=False,
                             bake_anim_force_startend_keying=True, bake_anim_step=1.0, bake_anim_simplify_factor=0.0,
                             use_armature_deform_only=False, primary_bone_axis="Y", secondary_bone_axis="X", axis_forward="-Z", axis_up="Y")
    for pb in ex.pose.bones:
        pb.keyframe_delete("rotation_quaternion", frame=REST_FRAME); pb.keyframe_delete("location", frame=REST_FRAME)
    sc.frame_set(0)


# ------------------------------------------------------------------------------------------------------------------ review
REVIEW_FRAMES = {"A_ID_Idle": (0, 90), "A_ID_Walk": (0, 10, 20, 30), "A_ID_Run": (0, 6, 12, 18), "A_ID_TurnR": (0, 9, 18, 27),
                 "A_ID_TurnL": (0, 18), "A_ID_Breathe": (60,), "A_ID_KneelHold": (0,),
                 "A_ID_Hover": (0, 6, 12, 18), "A_ID_Flap": (0, 8, 15, 23), "A_ID_Glide": (0,), "A_ID_Dive": (0,),
                 "A_ID_TakeOff": (0, 13, 20, 30, 45), "A_ID_Land": (0, 15, 22, 35, 48),
                 "A_ID_Bite": (9, 14), "A_ID_ClawL": (11, 15), "A_ID_ClawR": (15,), "A_ID_TailWhipL": (12, 19), "A_ID_TailWhipR": (19,)}


def review(rig):
    """posed static copies (look space) of the review frames, posed on the model's own armature"""
    os.makedirs(os.path.join(ANIM, "look"), exist_ok=True)
    arm = rig.arm; parts = [bpy.data.objects[n] for n in ("skin", "hard", "membrane", "eyes", "saddle")]
    for pb in arm.pose.bones: pb.rotation_mode = "QUATERNION"
    M.OUT = os.path.join(ANIM, "look"); bpy.context.scene.unit_settings.scale_length = 1.0     # the export set cm
    for name, frs in REVIEW_FRAMES.items():
        if ONLY and name[5:] not in ONLY: continue
        for f in frs:
            M4 = complete(rig, rig.solve(sequence(rig, name, f / A.FPS)))
            for n in rig.order:
                pb = arm.pose.bones[n]; b = arm.data.bones[n]; par = b.parent
                rl = b.matrix_local if par is None else par.matrix_local.inverted() @ b.matrix_local
                pb.matrix_basis = rl.inverted() @ ((M4[par.name].inverted() if par else Matrix.Identity(4)) @ M4[n])
            bpy.context.view_layer.update()
            M.export_look("%s_%03d" % (name, f), parts)
    for pb in arm.pose.bones: pb.matrix_basis = Matrix()


def main():
    arm = bpy.data.objects["root"]
    missing = [b for b in R.BONES if b[0] not in arm.data.bones]
    if missing: raise RuntimeError("dragon.blend lacks bones %s (rebuild the model)" % [b[0] for b in missing][:4])
    rig = DragonRig(arm)
    ex = export_armature(rig); total = 0
    for name in A.SEQS:
        if ONLY and name[5:] not in ONLY: continue
        rig.miss = 0.0
        act, n = build(rig, ex, name)
        if rig.miss > IK_MISS: raise RuntimeError("%s: a foot misses its target by %.3f m" % (name, rig.miss))
        export_fbx(ex, os.path.join(ANIM, name + ".fbx")); total += n
        print("ANIM %s frames %d miss %.4f" % (name, n, rig.miss))
    if REVIEW: review(rig)
    print("ANIMS OK %d %d" % (len(A.SEQS), total))


main()
