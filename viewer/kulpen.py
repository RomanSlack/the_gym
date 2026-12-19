"""Extract Kulpen from the original stage 6 file, without opening the full scene."""
import json
from pathlib import Path
import sys

import bpy
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "viewer"))
from interiors import geometry


def export(dest):
    source = ROOT / "construction/out/stage_6.blend"
    items = json.loads((ROOT / "model/building.json").read_text())["furnishings"]
    kinds = {f["kind"] for f in items if f.get("zone") == "sauna"}
    with bpy.data.libraries.load(str(source)) as (src, dst):
        dst.objects = [name for name in src.objects if name.startswith("KU-")
                       or name == "terrain_kulpen" or name.split("-")[0] in kinds]
    scene = bpy.context.scene
    objects = []
    for obj in dst.objects:
        if obj.instance_collection and not (-27 < obj.location.x < -13 and 91 < obj.location.y < 101):
            continue
        if not obj.instance_collection and not obj.name.startswith("KU-") and obj.name != "terrain_kulpen":
            continue
        # The live renderer scatters its own blades on the exported surfaces.
        for mod in list(obj.modifiers):
            if mod.type == "NODES":
                obj.modifiers.remove(mod)
        scene.collection.objects.link(obj)
        objects.append(obj)
    graph = bpy.context.evaluated_depsgraph_get()
    arrays = {}
    names = []
    for obj in objects:
        for part in (obj.instance_collection.objects if obj.instance_collection else [obj]):
            if part.type != "MESH":
                continue
            matrix = obj.matrix_world @ part.matrix_local if obj.instance_collection else part.matrix_world
            v, ix, _ = geometry(part, graph)
            used, indices = np.unique(ix.ravel(),return_inverse=True)
            v = v[used]
            ix = indices.reshape(-1,3).astype(np.uint32)
            m = np.asarray(matrix)
            v[:,:3] = v[:,:3] @ m[:3,:3].T + m[:3,3]
            v[:,3:] = v[:,3:] @ np.linalg.inv(m[:3,:3])
            v[:,3:] /= np.linalg.norm(v[:,3:],axis=1)[:,None]
            key = str(len(names))
            names.append((obj.name, part.active_material.name))
            arrays["v"+key] = v
            arrays["i"+key] = ix
    print("Kulpen", len(objects), len(names), "mesh parts")
    np.savez(dest, names=names, **arrays)


if __name__ == "__main__":
    export(sys.argv[-1])
