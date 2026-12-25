"""
Export the Saturn V, Eagle and their moving parts to web/model.glb for the site.

    python scripts/export_web.py      (with the `bpy` module, after animate.py)

Object names are kept: the site finds parts and hotspots by name (see docs/adding-a-model.md).
"""

import os

import bpy

MODEL_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def main():
    bpy.ops.wm.open_mainfile(filepath=os.path.join(MODEL_DIR, "saturn_v.blend"))
    bpy.context.scene.frame_set(1)
    os.makedirs(os.path.join(MODEL_DIR, "web"), exist_ok=True)
    out = os.path.join(MODEL_DIR, "web", "model.glb")
    bpy.ops.export_scene.gltf(
        filepath=out,
        export_format='GLB',
        export_apply=False,                                  # no modifiers, and shared meshes stay shared
        export_texcoords=True,
        export_image_format='AUTO',
        export_cameras=False,
        export_lights=False,
        export_animations=True,
        export_animation_mode='SCENE',
        export_anim_scene_split_object=False,
        export_force_sampling=True,
        export_optimize_animation_size=True,
    )
    print("Exported web/model.glb", round(os.path.getsize(out) / 1e6, 1), "MB")


main()
