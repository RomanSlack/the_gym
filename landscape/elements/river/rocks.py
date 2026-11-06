"""Gorge walls as big cohesive granite blocks (Roman on walls v9: "barely anything changed ... we need those rock brushes ...
in the reference it's very obviously a bunch of bigger rocks that through actual geology and nature are in that place ...
ours feel like a bunch of little bumps stacked together").

The cliff-generator method (planar slicing, cf. Rock Forge's cuts, tomgia's tangent-plane slices) + a kitbash:
  blocks   PROTOS granite blocks, each a box cut by 7-12 planes, most of them along granite's three joint sets (flat
           beds, two vertical sets) and a few at random, so every cut leaves a real flat fracture face; then fused through
           a volume (edges eased a few cm, as weathered granite is) and given the rock_face_03 scan's chips and pits
  stacking points along the old cliff skin ~SPACING apart; at each a block 2.5-6 m, its flat face turned to the gorge,
           set into the wall by a third of its depth, a little lean and yaw; none in front of a falls
  the skin stays behind them, pushed back, as the dark rock in the gaps
Each block knows its water level and spray (instance attributes 'water', 'spray') for the wet band in the shader.
"""
import json
import math
from pathlib import Path

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Vector

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
SCAN = Path.home() / ".cache" / "the_gym" / "textures" / "polyhaven"
PROTOS, SPACING = 16, 2.6
SIZE = (2.5, 6.0)                      # block's longest side, m


def stations():
    return json.loads((ROOT / "model" / "building.json").read_text())["site"]["ravine"]["stations"]


def water_at(y):
    st = sorted(stations(), key=lambda s: s["y"])
    return float(np.interp(y, [s["y"] for s in st], [s["water"] for s in st]))


def block_mesh(rng, name):
    """A granite block: a box cut by flat joint planes. Local frame: x along the wall, y out of it (the face), z up."""
    w, d, h = rng.uniform(1.0, 1.6), rng.uniform(0.7, 1.1), rng.uniform(1.0, 2.2)   # proportions; tall blocks
    bm = bmesh.new(); bmesh.ops.create_cube(bm, size=1.0)
    bmesh.ops.scale(bm, vec=(w, d, h), verts=bm.verts)
    half = np.array([w, d, h]) / 2
    for k in range(rng.integers(7, 13)):
        r = rng.random()
        if r < 0.3:      # bedding: near horizontal
            n = np.array([rng.normal(0, 0.12), rng.normal(0, 0.12), rng.choice([-1, 1])])
        elif r < 0.55:   # vertical joints across the wall
            n = np.array([rng.choice([-1, 1]), rng.normal(0, 0.2), rng.normal(0, 0.15)])
        elif r < 0.8:    # vertical joints along the wall: the faces
            n = np.array([rng.normal(0, 0.25), rng.choice([-1, 1]), rng.normal(0, 0.2)])
        else:            # a random fracture (a corner knocked off)
            n = rng.normal(0, 1, 3)
        n = n / np.linalg.norm(n)
        reach = np.abs(n) @ half                                    # support of the box along n
        off = reach * rng.uniform(0.62, 0.92)
        co = Vector(n * off)
        res = bmesh.ops.bisect_plane(bm, geom=bm.verts[:] + bm.edges[:] + bm.faces[:], plane_co=co, plane_no=Vector(n),
                                     clear_outer=True)
        pts = [v.co.copy() for v in bm.verts]
        bm.free(); bm = bmesh.new()
        for p in pts:
            bm.verts.new(p)
        bmesh.ops.convex_hull(bm, input=bm.verts[:])
        for f in [f for f in bm.faces]:
            pass
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free()
    # normalise: longest side 1
    co = np.array([v.co for v in me.vertices]); c = (co.max(0) + co.min(0)) / 2; s = (co.max(0) - co.min(0)).max()
    for v in me.vertices:
        v.co = (v.co - Vector(c)) / s
    return me


def fuse_nodes(mat):
    """Per block: fused through a volume (edges eased), then the scan's chips and pits pushed out along the normal."""
    ng = bpy.data.node_groups.get("granite_block")
    if ng:
        return ng
    ng = bpy.data.node_groups.new("granite_block", "GeometryNodeTree"); N, L = ng.nodes, ng.links
    ng.interface.new_socket("Geometry", in_out="INPUT", socket_type="NodeSocketGeometry")
    ng.interface.new_socket("Geometry", in_out="OUTPUT", socket_type="NodeSocketGeometry")
    gi, go = N.new("NodeGroupInput"), N.new("NodeGroupOutput")
    tr = N.new("GeometryNodeTransform"); tr.inputs["Scale"].default_value = (4.0, 4.0, 4.0)   # build at 4 m, voxel in metres
    L.new(gi.outputs[0], tr.inputs["Geometry"])
    mv = N.new("GeometryNodeMeshToVolume"); mv.inputs["Resolution Mode"].default_value = "Size"; mv.inputs["Voxel Size"].default_value = 0.035
    L.new(tr.outputs[0], mv.inputs["Mesh"])
    vm = N.new("GeometryNodeVolumeToMesh"); L.new(mv.outputs[0], vm.inputs["Volume"])
    vm.inputs["Adaptivity"].default_value = 0.0
    pos, nrm = N.new("GeometryNodeInputPosition"), N.new("GeometryNodeInputNormal")

    def tri(path, tile):
        im = bpy.data.images.load(str(path), check_existing=True); im.colorspace_settings.name = "Non-Color"
        sp, sn = N.new("ShaderNodeSeparateXYZ"), N.new("ShaderNodeSeparateXYZ"); L.new(pos.outputs[0], sp.inputs[0]); L.new(nrm.outputs[0], sn.inputs[0])
        acc = wsum = None
        for a, b_, w_ in (("Y", "Z", "X"), ("X", "Z", "Y"), ("X", "Y", "Z")):
            cv = N.new("ShaderNodeCombineXYZ"); L.new(sp.outputs[a], cv.inputs["X"]); L.new(sp.outputs[b_], cv.inputs["Y"])
            sc = N.new("ShaderNodeVectorMath"); sc.operation = "SCALE"; sc.inputs["Scale"].default_value = 1 / tile; L.new(cv.outputs[0], sc.inputs[0])
            tx = N.new("GeometryNodeImageTexture"); tx.inputs["Image"].default_value = im; L.new(sc.outputs[0], tx.inputs["Vector"])
            ab = N.new("ShaderNodeMath"); ab.operation = "ABSOLUTE"; L.new(sn.outputs[w_], ab.inputs[0])
            pw = N.new("ShaderNodeMath"); pw.operation = "POWER"; L.new(ab.outputs[0], pw.inputs[0]); pw.inputs[1].default_value = 6.0
            sc_ = N.new("FunctionNodeSeparateColor"); L.new(tx.outputs["Color"], sc_.inputs[0])
            mu = N.new("ShaderNodeMath"); mu.operation = "MULTIPLY"; L.new(sc_.outputs[0], mu.inputs[0]); L.new(pw.outputs[0], mu.inputs[1])
            if acc is None:
                acc, wsum = mu.outputs[0], pw.outputs[0]
            else:
                a1 = N.new("ShaderNodeMath"); a1.operation = "ADD"; L.new(acc, a1.inputs[0]); L.new(mu.outputs[0], a1.inputs[1]); acc = a1.outputs[0]
                a2 = N.new("ShaderNodeMath"); a2.operation = "ADD"; L.new(wsum, a2.inputs[0]); L.new(pw.outputs[0], a2.inputs[1]); wsum = a2.outputs[0]
        dv = N.new("ShaderNodeMath"); dv.operation = "DIVIDE"; L.new(acc, dv.inputs[0]); L.new(wsum, dv.inputs[1])
        mr = N.new("ShaderNodeMath"); mr.operation = "MULTIPLY_ADD"; L.new(dv.outputs[0], mr.inputs[0]); mr.inputs[1].default_value = 1.0; mr.inputs[2].default_value = -0.5
        return mr.outputs[0]

    a = N.new("ShaderNodeMath"); a.operation = "MULTIPLY"; L.new(tri(SCAN / "rock_face_03" / "disp.jpg", 2.0), a.inputs[0]); a.inputs[1].default_value = 0.16
    b = N.new("ShaderNodeMath"); b.operation = "MULTIPLY"; L.new(tri(SCAN / "rock_face_03" / "disp.jpg", 0.7), b.inputs[0]); b.inputs[1].default_value = 0.04
    t = N.new("ShaderNodeMath"); t.operation = "ADD"; L.new(a.outputs[0], t.inputs[0]); L.new(b.outputs[0], t.inputs[1])
    off = N.new("ShaderNodeVectorMath"); off.operation = "SCALE"; L.new(nrm.outputs[0], off.inputs[0]); L.new(t.outputs[0], off.inputs["Scale"])
    sp = N.new("GeometryNodeSetPosition"); L.new(vm.outputs[0], sp.inputs["Geometry"]); L.new(off.outputs[0], sp.inputs["Offset"])
    tb = N.new("GeometryNodeTransform"); tb.inputs["Scale"].default_value = (0.25, 0.25, 0.25); L.new(sp.outputs[0], tb.inputs["Geometry"])
    ss = N.new("GeometryNodeSetShadeSmooth"); L.new(tb.outputs[0], ss.inputs["Geometry"])
    sm = N.new("GeometryNodeSetMaterial"); sm.inputs["Material"].default_value = mat; L.new(ss.outputs[0], sm.inputs["Geometry"])
    L.new(sm.outputs[0], go.inputs[0])
    return ng


def surface(ob, evaluated=False):
    """World points + normals of a mesh object's vertices (evaluated: after its modifiers, e.g. the building's cut)."""
    if evaluated:
        dg = bpy.context.evaluated_depsgraph_get(); oe = ob.evaluated_get(dg); me = oe.to_mesh()
    else:
        me = ob.data
    mw = ob.matrix_world; nm = mw.to_3x3().inverted().transposed()
    P = np.array([mw @ v.co for v in me.vertices]); Nn = np.array([(nm @ v.normal).normalized() for v in me.vertices])
    if evaluated:
        oe.to_mesh_clear()
    return P, Nn


def ground_walls(voids, rng):
    """The ravine's own steep faces in the building's ground patch (the cliff skin keeps 3 m off the building; this is
    natural rock too, e.g. beside falls 1): steep FACES (a 6 m drop is one 1 m cell, so its vertex normals point half up),
    points spread over each by area, below the rims, not within 1.5 m of an enclosed volume."""
    ob = bpy.data.objects["terrain_building"]
    dg = bpy.context.evaluated_depsgraph_get(); oe = ob.evaluated_get(dg); me = oe.to_mesh(); mw = ob.matrix_world
    nm = mw.to_3x3().inverted().transposed(); V = np.array([mw @ v.co for v in me.vertices]); P, Nn = [], []
    for f in me.polygons:
        n = (nm @ f.normal).normalized()
        if abs(n.z) > 0.5:
            continue
        vs = V[list(f.vertices)]
        for _ in range(max(1, int(round(f.area / 1.5)))):
            w = rng.dirichlet(np.ones(len(vs))); P.append(w @ vs); Nn.append(tuple(n))
    oe.to_mesh_clear()
    P, Nn = np.array(P), np.array(Nn)
    keep = P[:, 2] < 0.0
    for (x0, y0, x1, y1), zb, zt in voids:
        keep &= ~((P[:, 0] > x0 - 1.5) & (P[:, 0] < x1 + 1.5) & (P[:, 1] > y0 - 1.5) & (P[:, 1] < y1 + 1.5) & (P[:, 2] > zb - 1.5) & (P[:, 2] < zt + 1.5))
    return P[keep], Nn[keep]


def placements(rng, P, Nn, avoid):
    """(position, rotation matrix, scale, proto) along the rock walls: flat face to the gorge, set into the wall."""
    order = rng.permutation(len(P)); taken = []; out = []
    for i in order:
        p, n = P[i], Nn[i]
        nh = np.array([n[0], n[1], 0.0])
        if np.linalg.norm(nh) < 0.45:                       # a flat top cell: not a wall
            continue
        if any(x0 < p[0] < x1 and y0 < p[1] < y1 and p[2] < z1 + 2 for x0, y0, x1, y1, z1 in avoid):
            continue
        if taken and np.min(np.linalg.norm(np.array(taken) - p, axis=1)) < SPACING:
            continue
        taken.append(p)
        nh /= np.linalg.norm(nh)
        yv = Vector(nh); zv = Vector((0, 0, 1)); xv = yv.cross(zv).normalized(); zv = xv.cross(yv)
        R = Matrix((xv, yv, zv)).transposed()
        R = R @ Matrix.Rotation(rng.normal(0, 0.18), 3, "Z") @ Matrix.Rotation(rng.normal(0, 0.08), 3, "X") @ Matrix.Rotation(rng.normal(0, 0.05), 3, "Y")
        s = rng.uniform(*SIZE)
        c = Vector(p) - Vector(nh) * s * 0.2 + Vector((0, 0, rng.normal(0, 0.4)))
        out.append((c, R, s, int(rng.integers(PROTOS))))
    return out


def apply(sc):
    rng = np.random.default_rng(23)
    mat = bpy.data.materials.get("gorge_rock")
    assert mat, "rocks needs walls (RIVER_EL=walls,rocks)"
    skin = bpy.data.objects["cliff_face"]
    # the falls: keep their fronts clear (the sheets' bounding boxes)
    avoid = []
    for o in bpy.data.objects:
        if o.name.startswith("falls_"):
            bb = np.array([o.matrix_world @ Vector(c) for c in o.bound_box])
            avoid.append((bb[:, 0].min() + 0.5, bb[:, 1].min() - 3, bb[:, 0].max() - 0.5, bb[:, 1].max() + 3, bb[:, 2].max()))   # its width only: the side walls keep their blocks
    coll = bpy.data.collections.new("gorge_blocks"); sc.collection.children.link(coll)
    protos = bpy.data.collections.new("gorge_block_protos"); sc.collection.children.link(protos)
    ng = fuse_nodes(mat)
    for k in range(PROTOS):
        o = bpy.data.objects.new(f"granite_block_{k:02d}", block_mesh(rng, f"granite_block_{k:02d}")); protos.objects.link(o)
        o.modifiers.new("fuse", "NODES").node_group = ng
    protos.hide_render = True
    for o in protos.objects:
        o.hide_render = False                                   # (rendered through the instancer only: the collection is excluded below)
    lc = bpy.context.view_layer.layer_collection.children[protos.name]; lc.exclude = True
    P1, N1 = surface(skin)
    P2, N2 = ground_walls(json.loads((ROOT / "construction" / "out" / "voids.json").read_text()), rng)
    pl = placements(rng, np.concatenate([P1, P2]), np.concatenate([N1, N2]), avoid)
    import falls as F_                                          # no big blocks standing above a falls' lip (Roman: "janky ... imposing ... out of place")
    def above(c):
        return any(abs(c.x - f["x"]) < f["hw"] + 4 and f["y"] - 3 < c.y < f["y"] + 8 and c.z > f["top"] - 0.5 for f in F_.falls())
    pl = [(c - Vector((0, 0, s * 0.25)), R, s * 0.5, k) if above(c) else (c, R, s, k) for c, R, s, k in pl]   # toned down: half size, set lower (removed, the bare terrain showed brown)
    # the instancer: a point per block (attributes: proto, rotation, scale, water, spray) -> Instance on Points
    lips = np.array([(s["x"], s["y"]) for s in stations() if "lip" in s.get("note", "")])
    me = bpy.data.meshes.new("gorge_block_points"); me.from_pydata([tuple(c) for c, *_ in pl], [], [])
    eul = [R.to_euler("XYZ") for _, R, _, _ in pl]
    def attr(name, typ, vals):
        a = me.attributes.new(name, typ, "POINT"); a.data.foreach_set("vector" if typ == "FLOAT_VECTOR" else "value", np.asarray(vals, np.float32 if typ != "INT" else np.int32).ravel())
    attr("rot", "FLOAT_VECTOR", [tuple(e) for e in eul]); attr("size", "FLOAT", [s for _, _, s, _ in pl]); attr("proto", "INT", [k for *_, k in pl])
    attr("water", "FLOAT", [water_at(c.y) for c, *_ in pl]); attr("block", "FLOAT", [1.0] * len(pl))
    attr("spray", "FLOAT", [float(np.clip(1 - np.min(np.hypot(lips[:, 0] - c.x, lips[:, 1] - c.y)) / 22.0, 0, 1)) ** 0.7 if len(lips) else 0.0 for c, *_ in pl])
    inst = bpy.data.objects.new("gorge_blocks", me); coll.objects.link(inst)
    g = bpy.data.node_groups.new("gorge_block_scatter", "GeometryNodeTree"); N, L = g.nodes, g.links
    g.interface.new_socket("Geometry", in_out="INPUT", socket_type="NodeSocketGeometry")
    g.interface.new_socket("Geometry", in_out="OUTPUT", socket_type="NodeSocketGeometry")
    gi, go = N.new("NodeGroupInput"), N.new("NodeGroupOutput")
    ci = N.new("GeometryNodeCollectionInfo"); ci.inputs["Collection"].default_value = protos
    ci.inputs["Separate Children"].default_value = True; ci.inputs["Reset Children"].default_value = True
    ip = N.new("GeometryNodeInstanceOnPoints"); ip.inputs["Pick Instance"].default_value = True
    L.new(gi.outputs[0], ip.inputs["Points"]); L.new(ci.outputs[0], ip.inputs["Instance"])
    def named(n_, t_):
        a_ = N.new("GeometryNodeInputNamedAttribute"); a_.data_type = t_; a_.inputs["Name"].default_value = n_; return a_.outputs["Attribute"]
    L.new(named("proto", "INT"), ip.inputs["Instance Index"]); L.new(named("rot", "FLOAT_VECTOR"), ip.inputs["Rotation"])
    sv = N.new("ShaderNodeCombineXYZ")
    for ax in ("X", "Y", "Z"):
        L.new(named("size", "FLOAT"), sv.inputs[ax])
    L.new(sv.outputs[0], ip.inputs["Scale"])
    L.new(ip.outputs[0], go.inputs[0])
    inst.modifiers.new("scatter", "NODES").node_group = g
    # the skin behind: pushed back into the wall (the dark rock between the blocks)
    md = skin.modifiers.get("gorge_wall")
    if md:
        for n_ in md.node_group.nodes:
            if n_.bl_idname == "ShaderNodeMath" and n_.operation == "ADD" and abs(n_.inputs[1].default_value - 0.25) < 1e-6:
                n_.inputs[1].default_value = -1.0          # (its swell poked through in front of the blocks)
            if n_.bl_idname == "ShaderNodeMath" and n_.operation == "MULTIPLY" and abs(n_.inputs[1].default_value - 1.4) < 1e-6:
                n_.inputs[1].default_value = 0.4
    print("gorge blocks:", len(pl), flush=True)
