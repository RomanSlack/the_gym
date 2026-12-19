"""Compile the original room and garden construction recipes without rendering."""
import json
from pathlib import Path
import sys

import bpy
from mathutils.bvhtree import BVHTree
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "construction"))
import furniture as furn
sys.path.insert(0, str(ROOT))
from viewer.room_layout import connector, room_item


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
    wood = mesh.attributes.get("prand")
    seeds = None
    if wood is not None:
        seed = np.empty(len(xyz),np.float32)
        wood.data.foreach_get("value", seed)
        seeds = seed[corners[keep]]
    return vertices[keep], index.ravel()[triangles].astype(np.uint32), seeds


def bake_contacts(data, meshes):
    """Cosine-weighted visibility within the upholstered assembly, in metres."""
    points, triangles = [], []
    for tag, _ in meshes:
        triangles.extend((data[tag+"i"].reshape(-1,3) + len(points)).tolist())
        points.extend(data[tag+"v"][:,:3].tolist())
    tree = BVHTree.FromPolygons(points, triangles, all_triangles=True)
    # Deterministic directions on the sphere. Ignore the back hemisphere.
    z = (np.arange(40)+.5)/20-1
    a = np.arange(40)*2.39996323
    r = np.sqrt(1-z*z)
    rays = np.column_stack((r*np.cos(a),r*np.sin(a),z))
    for tag, name in meshes:
        v = data[tag+"v"]
        origin = v[:,:3]+.0015*v[:,3:]
        shade = np.zeros(len(v))
        reach = .33 if name == "felt_fjord" else .18
        for ray in rays:
            cosine = v[:,3:] @ ray
            for j in np.flatnonzero(cosine>0):
                distance = tree.ray_cast(origin[j],ray,reach)[3]
                if distance is not None:
                    shade[j] += cosine[j]*(1-distance/reach)**2
        data[tag+"ao"] = np.maximum(.32,1-.084*shade).astype(np.float32)


def door_mirrors(part):
    # Before bevels, identify the two large faces of each glass plate.
    # Reject the one against the oak, independent of hinge direction.
    glass = part.bms[furn.M["mirror"]]
    glass.normal_update()
    oak = BVHTree.FromBMesh(part.bms[furn.M["oak"]])
    for face in glass.faces:
        if face.calc_area() < .01:
            continue
        n = face.normal
        if oak.ray_cast(face.calc_center_median()-.001*n,n,.009)[0] is not None:
            continue
        corners = [v.co for v in face.verts]
        a = corners[0]
        b = max(corners,key=lambda q:(q-a).length)
        yield [list(a),list(b),list(n)]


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
        if not room_item(f):
            continue
        kwargs, key = furn.proto_key(f)
        # Identical geometry can have different finishes. Keep the per-board
        # attributes and metal palette independent of furnishing order.
        key = (key, connector(f))
        if key in prototypes:
            prototypes[key]["ids"].append(f["id"])
            continue
        kind = f["kind"]
        part = furn.Part(kind)
        furn.BUILDERS[kind](part, **kwargs)
        part.vary = connector(f)
        if part.vary:
            for mesh in part.bms.values():
                mesh.verts.index_update()
        meshes = []
        prototypes[key] = {"kind": kind, "ids": [f["id"]], "meshes": meshes}
        if kind == "locker_hall":
            prototypes[key]["mirrors"] = list(door_mirrors(part))
        # Keep edge highlights on furniture. Do not tessellate the tiny
        # strokes of the menu or the hundreds of individual hanging fins.
        bevel = 0 if kind in ("rug", "rug_round", "elva", "menu_board", "glass_lift") else .004
        objects = part.build(bpy.context.scene.collection, bevel=bevel)
        for ob in objects:
            for bevel in ob.modifiers:
                bevel.segments = 2
                if kind == "bridge_bench" and ob.data.materials[0].name == "sheepskin":
                    bevel.show_viewport = False
                if kind in ("nest", "foam_fortress", "window_nest") and ob.data.materials[0].name.startswith("felt_"):
                    bevel.width = .018 if kind == "foam_fortress" else .009
                    bevel.segments = 4
        graph.update()
        for ob in objects:
            mat = ob.data.materials[0]
            v, i, seeds = geometry(ob, graph)
            if not len(i):
                continue
            tag = str(len(data))
            data[tag+"v"], data[tag+"i"] = v, i
            name = mat.name.split(".")[0]
            if name == "oak" and seeds is not None:
                data[tag+"seed"] = seeds
            meshes.append((tag, name))
        if kind in ("nest", "foam_fortress", "grooming_bar", "wash_place", "shoe_cubbies",
                    "bridge_bench", "speed_gates", "round_seat", "vanity"):
            bake_contacts(data, [(tag,name) for tag,name in meshes if not name.startswith("glass")])
        if not meshes:
            raise ValueError(f["id"])
        for ob in objects:
            mesh = ob.data
            bpy.data.objects.remove(ob, do_unlink=True)
            bpy.data.meshes.remove(mesh)
    data["palette"] = json.dumps(furn.PALETTE)
    data["drum_glass"] = json.dumps(dict(furn.DRUM_GLASS))
    with open(dest, "wb") as stream:
        np.savez(stream, manifest=json.dumps(list(prototypes.values())), **data)
    print(len(prototypes), "furnishing prototypes")


if __name__ == "__main__":
    export(sys.argv[-1])
