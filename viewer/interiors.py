"""Compile the original room and garden construction recipes without rendering."""
import json
from pathlib import Path
import sys

import bpy
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "construction"))
import furniture as furn


# Use material identifiers instead of loading the offline texture library.
class Palette(dict):
    def __missing__(self, name):
        self[name] = bpy.data.materials.new(name)
        return self[name]


def geometry(obj, graph):
    evaluated = obj.evaluated_get(graph)
    mesh = evaluated.data
    mesh.calc_loop_triangles()
    xyz = np.empty((len(mesh.vertices), 3), np.float32)
    mesh.vertices.foreach_get("co", xyz.ravel())
    corners = np.empty(len(mesh.loops), np.int32)
    mesh.loops.foreach_get("vertex_index", corners)
    normals = np.empty((len(corners), 3), np.float32)
    mesh.corner_normals.foreach_get("vector", normals.ravel())
    triangles = np.empty((len(mesh.loop_triangles), 3), np.int32)
    mesh.loop_triangles.foreach_get("loops", triangles.ravel())
    points = xyz[corners]
    a, b, c = points[triangles].transpose(1, 0, 2)
    faces = np.cross(b-a, c-a)
    lengths = np.linalg.norm(faces, axis=1)
    valid = lengths > 1e-12
    triangles = triangles[valid]
    bad = ~(np.linalg.norm(normals, axis=1) > .5)
    if bad.any():
        directions = faces[valid] / lengths[valid, None]
        for column in triangles.T:
            mask = bad[column]
            normals[column[mask]] = directions[mask]
    # Weld only identical corners. Preserve bevel and hard-edge normals.
    vertices = np.column_stack((points, normals))
    _, keep, index = np.unique(vertices.view("V24"), return_index=True, return_inverse=True)
    return vertices[keep], index.ravel()[triangles].astype(np.uint32)


def export(dest):
    model = json.loads((ROOT / "model/building.json").read_text())
    furn.M = Palette()
    furn.bc.pbr_material = lambda name, *args, **kw: furn.M[name]
    furn._canvas_mat = lambda image: furn.M["painting"]
    bpy.context.scene.render.threads_mode = "FIXED"
    bpy.context.scene.render.threads = 2
    graph = bpy.context.evaluated_depsgraph_get()
    data = {}
    prototypes = {}
    for f in model["furnishings"]:
        if f["zone"] not in ("cafe", "reception", "daycare", "garden") or f["kind"] == "light_only":
            continue
        kwargs, key = furn.proto_key(f)
        if key in prototypes:
            prototypes[key]["ids"].append(f["id"])
            continue
        kind = f["kind"]
        part = furn.Part(kind)
        furn.BUILDERS[kind](part, **kwargs)
        meshes = []
        prototypes[key] = {"kind": kind, "ids": [f["id"]], "meshes": meshes}
        # Keep edge highlights on furniture. Do not tessellate the tiny
        # strokes of the menu or the hundreds of individual hanging fins.
        bevel = 0 if kind in ("rug", "rug_round", "elva", "menu_board", "glass_lift") else .004
        objects = part.build(bpy.context.scene.collection, bevel=bevel)
        for ob in objects:
            for bevel in ob.modifiers:
                bevel.segments = 2
        graph.update()
        for ob in objects:
            mat = ob.data.materials[0]
            v, i = geometry(ob, graph)
            if not len(i):
                continue
            tag = str(len(data))
            data[tag+"v"], data[tag+"i"] = v, i
            meshes.append((tag, mat.name.split(".")[0]))
        if not meshes:
            raise ValueError(f["id"])
        for ob in objects:
            mesh = ob.data
            bpy.data.objects.remove(ob, do_unlink=True)
            bpy.data.meshes.remove(mesh)
    data["palette"] = json.dumps(furn.PALETTE)
    with open(dest, "wb") as stream:
        np.savez(stream, manifest=json.dumps(list(prototypes.values())), **data)
    print(len(prototypes), "furnishing prototypes")


if __name__ == "__main__":
    export(sys.argv[-1])
