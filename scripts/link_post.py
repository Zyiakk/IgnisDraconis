"""Editor script (AltUI edtest.sh, after BPGen), stage 2: ABP_ID_Post (assets/gen/id_bp_post.py) becomes SK_ID_Dragon's
PostProcessAnimBlueprint (BPGen builds the class, the mesh exists from scripts/import_dragon.py); saved and read back. Prints EDTEST PASS."""
import os, sys, unreal
W = os.environ["IGNISDRACONIS_DEV"]; sys.path[:0] = [os.path.join(W, "scripts"), os.path.join(W, "assets", "gen"),
                                                      os.path.join(os.environ["ALTUI_DEV"], "assets", "gen"),
                                                      os.path.join(os.environ["ALTUI_DEV"], "tests", "editor")]
from edtest_lib import report, run
from ignisdraconis import names
import id_bp_post as P


def main():
    sk = unreal.load_asset(names.SK_DRAGON); cls = unreal.load_class(None, P.POST_CLASS)
    if not report("mesh and post class exist", bool(sk and cls), "%s %s" % (sk, cls)): return
    sk.set_editor_property("post_process_anim_blueprint", cls)
    report("mesh saved", unreal.EditorAssetLibrary.save_loaded_asset(sk, False))
    got = unreal.load_asset(names.SK_DRAGON).get_editor_property("post_process_anim_blueprint")
    report("post process ABP set", bool(got) and got.get_path_name() == P.POST_CLASS, str(got))


run(main)
