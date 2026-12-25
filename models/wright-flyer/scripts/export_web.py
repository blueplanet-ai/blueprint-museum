"""
Export the Wright Flyer and its moving parts to web/model.glb for the site.

    python scripts/export_web.py      (with the `bpy` module, after animate.py)

Object names are kept: the site finds parts and hotspots by name (see docs/adding-a-model.md).
The exporter samples animation once a frame, which would blur the chains' quick step from 1 back
to 0, so their tracks are written into the file afterwards. The .blend file is never saved.
"""

import json
import os
import struct

import bpy

MODEL_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(MODEL_DIR, "web", "model.glb")
FPS = 30


def chain_tracks():
    """Exact (time, value) keys of every chain's Step shape key."""
    out = {}
    for o in bpy.data.objects:
        if o.type == 'MESH' and o.data.shape_keys and "Step" in o.data.shape_keys.key_blocks:
            for layer in o.data.shape_keys.animation_data.action.layers:
                for strip in layer.strips:
                    for bag in strip.channelbags:
                        for fc in bag.fcurves:
                            out[o.name] = [(k.co[0] / FPS, k.co[1]) for k in fc.keyframe_points]
    return out


def patch(path, tracks):
    data = open(path, "rb").read()
    n = struct.unpack("<I", data[12:16])[0]
    doc = json.loads(data[20:20 + n])
    blob = bytearray(data[20 + n + 8:])
    names = {i: node.get("name") for i, node in enumerate(doc["nodes"])}

    def accessor(values):
        while len(blob) % 4:
            blob.append(0)
        doc["bufferViews"].append({"buffer": 0, "byteOffset": len(blob), "byteLength": 4 * len(values)})
        blob.extend(struct.pack(f"<{len(values)}f", *values))
        doc["accessors"].append({"bufferView": len(doc["bufferViews"]) - 1, "componentType": 5126, "count": len(values),
                                 "type": "SCALAR", "min": [min(values)], "max": [max(values)]})
        return len(doc["accessors"]) - 1
    # The browser's softer lighting washes the varnished wood out, so deepen it there
    for m in doc["materials"]:
        if m["name"] in ("Wood", "Rail_Wood"):
            m["pbrMetallicRoughness"]["baseColorFactor"] = [0.8, 0.62, 0.42, 1]
    done = set()
    for anim in doc["animations"]:
        for ch in anim["channels"]:
            name = names[ch["target"]["node"]]
            if ch["target"]["path"] == "weights" and name in tracks:
                keys = tracks[name]
                anim["samplers"].append({"input": accessor([t for t, _ in keys]),
                                         "output": accessor([v for _, v in keys]), "interpolation": "LINEAR"})
                ch["sampler"] = len(anim["samplers"]) - 1
                done.add(name)
    assert done == set(tracks), f"no track for {set(tracks) - done}"
    doc["buffers"][0]["byteLength"] = len(blob)
    text = json.dumps(doc, separators=(",", ":")).encode()
    text += b" " * (-len(text) % 4)
    blob += b"\0" * (-len(blob) % 4)
    with open(path, "wb") as f:
        f.write(struct.pack("<4sII", b"glTF", 2, 28 + len(text) + len(blob)))
        f.write(struct.pack("<I4s", len(text), b"JSON") + text + struct.pack("<I4s", len(blob), b"BIN\0") + blob)


def main():
    bpy.ops.wm.open_mainfile(filepath=os.path.join(MODEL_DIR, "wright_flyer.blend"))
    scene = bpy.context.scene
    tracks = chain_tracks()
    scene.frame_set(1)
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    bpy.ops.export_scene.gltf(
        filepath=OUT,
        export_format='GLB',
        export_apply=False,                                  # the shape keys must survive
        export_morph=True,
        export_morph_normal=False,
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
    patch(OUT, tracks)
    print("Exported web/model.glb", round(os.path.getsize(OUT) / 1e6, 1), "MB")


main()
