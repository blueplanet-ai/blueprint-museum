"""
Keep the roadway clear from end to end in golden_gate_bridge.blend.

    python -c "exec(open('scripts/fix_road.py').read())"     (with the `bpy` module, from the model folder)

Two repairs, each safe to rerun:
  - The hills are cut back along the approaches, so the ground never comes up through the road. The
    cut is flat beside the road and slopes out at the sides; past each end of the road the ground
    rises back to the natural hill.
  - The floor beams of the stiffening truss are lowered to just under the asphalt they carry.
Run scripts/export_web.py afterwards.
"""

import os

import bpy
from mathutils import Vector
from mathutils.bvhtree import BVHTree

MODEL_DIR = os.getcwd()
FLAT = 4.6          # half-width of the level strip; the terrain mesh is coarse, so wider than the road
BANK = 0.62         # slope of the cut's sides
UNDER_VIADUCT = 0.85  # the ground stays this far below the road where piers carry it (clears the girders)
AT_GRADE = 0.10     # and this far below it where the road meets the land
BEAM_GAP = 0.03


def smooth(x, a, b):
    t = min(1.0, max(0.0, (x - a) / (b - a)))
    return t * t * (3 - 2 * t)


def main():
    bpy.ops.wm.open_mainfile(filepath=os.path.join(MODEL_DIR, "golden_gate_bridge.blend"))
    road = bpy.data.objects["Deck_Roadway_Asphalt"]
    tree = BVHTree.FromPolygons([road.matrix_world @ v.co for v in road.data.vertices], [p.vertices for p in road.data.polygons])

    def surface(x, y=0.3):
        hit = tree.ray_cast(Vector((x, y, 50)), Vector((0, 0, -1)))[0]
        return hit.z if hit else None

    xs = [(road.matrix_world @ v.co).x for v in road.data.vertices]
    for name, end in (("Env_Marin_Headlands_North", max(xs)), ("Env_Presidio_Bluffs_South", min(xs))):
        ob = bpy.data.objects[name]
        inv = ob.matrix_world.inverted()
        side = 1 if end > 0 else -1
        end = abs(end)
        level = surface(side * (end - 0.2))
        lowered = 0
        for v in ob.data.vertices:
            p = ob.matrix_world @ v.co
            x = p.x * side
            if x < 90 or abs(p.y) > 60:
                continue
            z = (surface(p.x) if x < end - 0.2 else level)
            limit = z - (UNDER_VIADUCT + (AT_GRADE - UNDER_VIADUCT) * smooth(x, end - 9, end - 2))
            limit += BANK * max(0.0, abs(p.y) - FLAT) + 0.45 * max(0.0, x - end - 5)
            if p.z > limit + 1e-4:
                p.z = limit
                v.co = inv @ p
                lowered += 1
        ob.data.update()
        print(name, "lowered", lowered, "points")

    truss = bpy.data.objects["Deck_Stiffening_Truss"]
    down = truss.matrix_world.inverted().to_3x3() @ Vector((0, 0, -1))
    # Loose pieces of the mesh; the floor beams are the ones that reach from side to side
    parent = list(range(len(truss.data.vertices)))

    def find(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i
    for e in truss.data.edges:
        parent[find(e.vertices[0])] = find(e.vertices[1])
    pieces = {}
    for v in truss.data.vertices:
        pieces.setdefault(find(v.index), []).append(v)
    moved = 0
    for vs in pieces.values():
        ps = [truss.matrix_world @ v.co for v in vs]
        if min(p.y for p in ps) > -0.9 or max(p.y for p in ps) < 0.9:
            continue  # chords, posts and diagonals stand beside the asphalt
        x = sum(p.x for p in ps) / len(ps)
        over = max(p.z for p in ps) - (surface(x) - BEAM_GAP)
        if over > 1e-4:
            for v in vs:
                v.co += down * over
            moved += 1
    truss.data.update()
    print("floor beams lowered", moved)
    bpy.ops.wm.save_mainfile(compress=True)


main()
