"""
Simplify the straightened scan pieces to a size the web can load.

    python scripts/lighten.py <work folder>        (after straighten.py; needs the `bpy` module)

The scan has 14 million triangles, most of them on small castings and wires. Each piece is
collapsed on its own, so thin wires and strut fittings keep their shape. The cloth surfaces and
the chains are left out: build_model.py makes those fresh. Writes <work>/light.npz.
"""

import os
import subprocess
import sys

import numpy as np

SKIP = ("upper", "lower", "Rudder_Air_Surfaces")
CHAINS = {"197", "214", "215", "237", "239"}
CLOTH = {"192", "193"}
# Share of the triangles to keep, and the most to keep in one piece
KEEP = {
    "048": (1, 45000),                                     # the engine case: big smooth faces that crack if cut too far
    "070": (0.3, 5000),                                    # the camshaft, with its slotted sprocket
    "Engine_Assy": (0.045, 32000), "Magneto": (0.05, 7000), "Wing_Struts": (0.012, 620),
    "Radiator": (0.3, 9000), "Support_Wires": (0.22, 12000), "Control_Line_Assy": (0.16, 4600),
    "Left_Prop_Assembly": (0.08, 6500), "Right_Prop_Assembly": (0.08, 6500),
    "Fuel_hose": (0.02, 2200), "Frame": (0.14, 9000), "Elevator_Strut_Brackets": (0.05, 400),
    "Rudder_Strut_and_Support_Assy": (0.06, 420), "Air_Speed_Indicator": (0.1, 4000),
}


def weld(v, f, grid=0.0006):
    """Merge points closer than about half a millimetre; the collapse is far slower without it."""
    _, first, inv = np.unique(np.round(v / grid).astype(np.int64), axis=0, return_index=True, return_inverse=True)
    f = inv.reshape(-1)[f]
    f = f[(f[:, 0] != f[:, 1]) & (f[:, 1] != f[:, 2]) & (f[:, 0] != f[:, 2])]
    return v[first], f[np.unique(np.sort(f, 1), axis=0, return_index=True)[1]]


def reduce(work, share, shares):
    import bpy
    parts = np.load(os.path.join(work, "parts.npz"))
    keys = [k[:-1] for k in parts.files if k.endswith("V")]
    keys = [k for k in keys if k.split("|")[1] not in SKIP and k.split("|")[0] not in CHAINS | CLOTH]
    keys.sort(key=lambda k: -parts[k + "F"].size)
    out = {}
    for k in keys[share::shares]:
        v, f = parts[k + "V"], parts[k + "F"]
        ratio, most = KEEP.get(k.split("|")[0]) or KEEP.get(k.split("|")[1], (0.12, 3000))
        target = max(min(len(f), 90), min(len(f) * ratio, most))
        if len(f) > 20000:
            v, f = weld(v, f)
        if len(f) > target * 1.1:
            mesh = bpy.data.meshes.new("piece")
            mesh.from_pydata(v, [], f.tolist())
            obj = bpy.data.objects.new("piece", mesh)
            bpy.context.collection.objects.link(obj)
            mod = obj.modifiers.new("Decimate", 'DECIMATE')
            mod.ratio, mod.use_collapse_triangulate = target / len(f), True
            light = obj.evaluated_get(bpy.context.evaluated_depsgraph_get()).to_mesh()
            v = np.empty(len(light.vertices) * 3, np.float32)
            light.vertices.foreach_get("co", v)
            f = np.empty(len(light.polygons) * 3, np.int32)
            light.polygons.foreach_get("vertices", f)
            v, f = v.reshape(-1, 3), f.reshape(-1, 3)
            bpy.data.objects.remove(obj)
            bpy.data.meshes.remove(mesh)
        out[k + "V"], out[k + "F"] = v, f
    np.savez(os.path.join(work, f"light-{share}.npz"), **out)


def main():
    work = sys.argv[1]
    if len(sys.argv) > 2:
        return reduce(work, int(sys.argv[2]), int(sys.argv[3]))
    n = os.cpu_count() or 1
    jobs = [subprocess.Popen([sys.executable, os.path.abspath(__file__), work, str(i), str(n)]) for i in range(n)]
    if any([j.wait() for j in jobs]):
        sys.exit("A simplifying job failed")
    out = {}
    for i in range(n):
        path = os.path.join(work, f"light-{i}.npz")
        with np.load(path) as part:
            out.update({k: part[k] for k in part.files})
        os.remove(path)
    np.savez(os.path.join(work, "light.npz"), **out)
    print("kept", sum(len(v) for k, v in out.items() if k.endswith("F")), "triangles")


main()
