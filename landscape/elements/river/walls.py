"""Gorge walls (river element 1; targets gorge_0 + falls_2: grey lichen granite jointed into tall blocks and ledges, black and
wet near the water and the falls, moss cushions on every ledge and top).

Replaces the scene's crystal-faceted cliff skin (bc.cliff_face: 12.5 cm flat-shaded facets) on the same base mesh:
  shape  subdivided to ~6 cm and smooth-shaded; joint blocks from a Voronoi stretched tall (vertical joints JX apart,
         bedding JZ apart), each block stepped out by its own depth, the joints rounded (weathered, not chipped)
  colour two generated photos (maps/rockdry, maps/rockwet), box-projected so their streaks run down; wet = within WET_H of
         the local water level (the ravine stations' water, interpolated along y) or within FALLS_R of a falls' lip
  moss   the moss photo where the face looks up (ledges, block tops, the rim), broken by noise
The fallen blocks at the cliff toes get the same material.
"""
import json
from pathlib import Path

import bpy
import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
MAPS = HERE / "maps"
JX, JZ, STEP, LIFT, VOXEL, TILT = 3.4, 6.0, 0.32, 0.0, 0.12, 0.9          # joint spacing across / up the face (m), how far a block can stand out
WET_H, FALLS_R = 1.1, 22.0
TILE = 2.2                              # metres per photo tile


def water_at(y):
    st = sorted(json.loads((ROOT / "model" / "building.json").read_text())["site"]["ravine"]["stations"], key=lambda s: s["y"])
    return np.interp(y, [s["y"] for s in st], [s["water"] for s in st])


def wet_attr(ob):
    """'wet' 0..1 on the base vertices: near the local water, or near a falls' lip (spray)."""
    me = ob.data; mw = ob.matrix_world
    P = np.array([mw @ v.co for v in me.vertices])
    st = json.loads((ROOT / "model" / "building.json").read_text())["site"]["ravine"]["stations"]
    lips = np.array([(s["x"], s["y"]) for s in st if "falls" in s.get("note", "") and "lip" in s.get("note", "")])
    w = np.clip(1 - (P[:, 2] - water_at(P[:, 1])) / WET_H, 0, 1)
    if len(lips):
        d = np.min(np.hypot(P[:, None, 0] - lips[None, :, 0], P[:, None, 1] - lips[None, :, 1]), 1)
        w = np.maximum(w, np.clip(1 - d / FALLS_R, 0, 1) ** 0.7)
    a = me.attributes.get("wet") or me.attributes.new("wet", "FLOAT", "POINT")
    a.data.foreach_set("value", w.astype(np.float32))


def shape_nodes(mat):
    ng = bpy.data.node_groups.new("gorge_wall_shape", "GeometryNodeTree")
    N, L = ng.nodes, ng.links
    ng.interface.new_socket("Geometry", in_out="INPUT", socket_type="NodeSocketGeometry")
    ng.interface.new_socket("Geometry", in_out="OUTPUT", socket_type="NodeSocketGeometry")
    gi, go = N.new("NodeGroupInput"), N.new("NodeGroupOutput")
    # the 1 m height grid makes vertical faces a sawtooth of fins (blurring it ramps the drop into a slope): fuse the skin into
    # one solid rock mass instead: points over it -> a volume -> a 15 cm mesh, the fins merged, the faces still vertical
    dp = N.new("GeometryNodeDistributePointsOnFaces"); dp.inputs["Density"].default_value = 80.0
    L.new(gi.outputs[0], dp.inputs["Mesh"])
    pv = N.new("GeometryNodePointsToVolume"); pv.inputs["Resolution Mode"].default_value = "Size"
    pv.inputs["Voxel Size"].default_value = VOXEL; pv.inputs["Radius"].default_value = 0.3
    L.new(dp.outputs["Points"], pv.inputs["Points"])
    vm = N.new("GeometryNodeVolumeToMesh"); L.new(pv.outputs[0], vm.inputs["Volume"])
    # the wet attribute back from the skin onto the new mesh
    wa = N.new("GeometryNodeInputNamedAttribute"); wa.data_type = "FLOAT"; wa.inputs["Name"].default_value = "wet"
    sn = N.new("GeometryNodeSampleNearestSurface"); sn.data_type = "FLOAT"
    L.new(gi.outputs[0], sn.inputs["Mesh"]); L.new(wa.outputs["Attribute"], sn.inputs["Value"])
    st = N.new("GeometryNodeStoreNamedAttribute"); st.data_type = "FLOAT"; st.domain = "POINT"; st.inputs["Name"].default_value = "wet"
    L.new(vm.outputs[0], st.inputs["Geometry"]); L.new(sn.outputs["Value"], st.inputs["Value"])
    sd = st
    pos, nrm = N.new("GeometryNodeInputPosition"), N.new("GeometryNodeInputNormal")
    sc = N.new("ShaderNodeVectorMath"); sc.operation = "MULTIPLY"; sc.inputs[1].default_value = (1 / JX, 1 / JX, 1 / JZ)
    L.new(pos.outputs[0], sc.inputs[0])
    vor = N.new("ShaderNodeTexVoronoi"); vor.voronoi_dimensions = "3D"; vor.inputs["Randomness"].default_value = 0.8
    L.new(sc.outputs[0], vor.inputs["Vector"])
    cell = N.new("FunctionNodeSeparateColor"); L.new(vor.outputs["Color"], cell.inputs[0])
    depth = N.new("ShaderNodeMath"); depth.operation = "MULTIPLY_ADD"; depth.inputs[1].default_value = STEP
    depth.inputs[2].default_value = LIFT                                # the blurred skin sits inside the fins: lift it clear of the terrain
    L.new(cell.outputs[0], depth.inputs[0])
    edge = N.new("ShaderNodeTexVoronoi"); edge.voronoi_dimensions = "3D"; edge.feature = "DISTANCE_TO_EDGE"
    edge.inputs["Randomness"].default_value = 0.8; L.new(sc.outputs[0], edge.inputs["Vector"])
    rnd = N.new("ShaderNodeMapRange"); rnd.interpolation_type = "SMOOTHSTEP"          # rounded joints: the block eases in
    rnd.inputs[1].default_value = 0.0; rnd.inputs[2].default_value = 0.07; rnd.inputs[3].default_value = 0.0; rnd.inputs[4].default_value = 1.0
    L.new(edge.outputs["Distance"], rnd.inputs[0])
    # each block's face its own tilted plane (granite breaks along flat fractures): + (G-.5) * along + (B-.5) * up, from the cell point
    rel = N.new("ShaderNodeVectorMath"); rel.operation = "SUBTRACT"; L.new(sc.outputs[0], rel.inputs[0]); L.new(vor.outputs["Position"], rel.inputs[1])
    rs = N.new("ShaderNodeSeparateXYZ"); L.new(rel.outputs[0], rs.inputs[0])
    along = N.new("ShaderNodeMath"); along.operation = "ADD"; L.new(rs.outputs["X"], along.inputs[0]); L.new(rs.outputs["Y"], along.inputs[1])
    def tilt(chan, axis):
        c = N.new("ShaderNodeMath"); c.operation = "SUBTRACT"; L.new(cell.outputs[chan], c.inputs[0]); c.inputs[1].default_value = 0.5
        t = N.new("ShaderNodeMath"); t.operation = "MULTIPLY"; L.new(c.outputs[0], t.inputs[0]); L.new(axis, t.inputs[1])
        return t.outputs[0]
    tl = N.new("ShaderNodeMath"); tl.operation = "ADD"; L.new(tilt("Green", along.outputs[0]), tl.inputs[0]); L.new(tilt("Blue", rs.outputs["Z"]), tl.inputs[1])
    tk = N.new("ShaderNodeMath"); tk.operation = "MULTIPLY"; tk.inputs[1].default_value = TILT; L.new(tl.outputs[0], tk.inputs[0])
    face = N.new("ShaderNodeMath"); face.operation = "ADD"; L.new(depth.outputs[0], face.inputs[0]); L.new(tk.outputs[0], face.inputs[1])
    blk = N.new("ShaderNodeMath"); blk.operation = "MULTIPLY"; L.new(face.outputs[0], blk.inputs[0]); L.new(rnd.outputs[0], blk.inputs[1])
    nz = N.new("ShaderNodeTexNoise"); nz.inputs["Scale"].default_value = 2.2; nz.inputs["Detail"].default_value = 8
    nz.inputs["Roughness"].default_value = 0.6; L.new(pos.outputs[0], nz.inputs["Vector"])
    nzr = N.new("ShaderNodeMapRange"); nzr.inputs[3].default_value = -0.04; nzr.inputs[4].default_value = 0.04
    L.new(nz.outputs["Fac"], nzr.inputs[0])
    tot = N.new("ShaderNodeMath"); tot.operation = "ADD"; L.new(blk.outputs[0], tot.inputs[0]); L.new(nzr.outputs[0], tot.inputs[1])
    off = N.new("ShaderNodeVectorMath"); off.operation = "SCALE"; L.new(nrm.outputs[0], off.inputs[0]); L.new(tot.outputs[0], off.inputs["Scale"])
    sp = N.new("GeometryNodeSetPosition"); L.new(sd.outputs["Geometry"], sp.inputs["Geometry"]); L.new(off.outputs[0], sp.inputs["Offset"])
    sm = N.new("GeometryNodeSetShadeSmooth"); sm.inputs["Shade Smooth"].default_value = True
    L.new(sp.outputs[0], sm.inputs["Geometry"])
    ms = N.new("GeometryNodeSetMaterial"); ms.inputs["Material"].default_value = mat          # (the volume mesh has none)
    L.new(sm.outputs[0], ms.inputs["Geometry"]); L.new(ms.outputs[0], go.inputs[0])
    return ng


def material():
    m = bpy.data.materials.new("gorge_rock"); m.use_nodes = True
    N, L = m.node_tree.nodes, m.node_tree.links; b = N["Principled BSDF"]
    tc = N.new("ShaderNodeTexCoord"); mp = N.new("ShaderNodeMapping"); mp.inputs["Scale"].default_value = (1 / TILE,) * 3
    L.new(tc.outputs["Object"], mp.inputs["Vector"])

    def img(path, data=False, scale=None):
        t = N.new("ShaderNodeTexImage"); t.image = bpy.data.images.load(str(path), check_existing=True)
        t.projection = "BOX"; t.projection_blend = 0.5
        if data:
            t.image.colorspace_settings.name = "Non-Color"
        if scale:
            m2 = N.new("ShaderNodeMapping"); m2.inputs["Scale"].default_value = (1 / scale,) * 3
            L.new(tc.outputs["Object"], m2.inputs["Vector"]); L.new(m2.outputs[0], t.inputs["Vector"])
        else:
            L.new(mp.outputs[0], t.inputs["Vector"])
        return t

    def mix(fac, a, b_, rgba=True):
        x = N.new("ShaderNodeMix"); x.data_type = "RGBA" if rgba else "FLOAT"
        L.new(fac, x.inputs["Factor"])
        for k, v in (("A", a), ("B", b_)):
            sock = x.inputs[k] if rgba else x.inputs[2 if k == "A" else 3]
            L.new(v, sock) if not isinstance(v, (int, float, tuple)) else setattr(sock, "default_value", v)
        return x.outputs["Result"] if rgba else x.outputs[0]

    def ramp(src, lo, hi):
        r = N.new("ShaderNodeMapRange"); r.interpolation_type = "SMOOTHSTEP"; r.inputs[1].default_value = lo; r.inputs[2].default_value = hi
        L.new(src, r.inputs[0]); return r.outputs[0]

    dry, drh = img(MAPS / "rockdry_col.jpg"), img(MAPS / "rockdry_h.png", True)
    wet, weh = img(MAPS / "rockwet_col.jpg"), img(MAPS / "rockwet_h.png", True)
    moss, mh = img(ROOT / "landscape" / "maps" / "moss_col.jpg", scale=1.2), img(ROOT / "landscape" / "maps" / "moss_h.png", True, scale=1.2)
    at = N.new("ShaderNodeAttribute"); at.attribute_name = "wet"
    wn = N.new("ShaderNodeTexNoise"); wn.inputs["Scale"].default_value = 0.9; L.new(tc.outputs["Object"], wn.inputs["Vector"])
    wf = N.new("ShaderNodeMath"); wf.operation = "MULTIPLY"; L.new(at.outputs["Fac"], wf.inputs[0]); L.new(ramp(wn.outputs["Fac"], 0.3, 0.6), wf.inputs[1])
    wet_f = ramp(wf.outputs[0], 0.15, 0.55)
    # moss: faces looking up, broken by noise; none in the wet splash zone right at the water
    sep = N.new("ShaderNodeSeparateXYZ"); gn = N.new("ShaderNodeNewGeometry"); L.new(gn.outputs["Normal"], sep.inputs[0])
    mn = N.new("ShaderNodeTexNoise"); mn.inputs["Scale"].default_value = 1.6; mn.inputs["Detail"].default_value = 6
    L.new(tc.outputs["Object"], mn.inputs["Vector"])
    up = N.new("ShaderNodeMath"); up.operation = "ADD"; L.new(sep.outputs["Z"], up.inputs[0])
    nm = N.new("ShaderNodeMapRange"); nm.inputs[3].default_value = -0.25; nm.inputs[4].default_value = 0.25; L.new(mn.outputs["Fac"], nm.inputs[0])
    L.new(nm.outputs[0], up.inputs[1])
    moss_f = ramp(up.outputs[0], 0.22, 0.45)
    nowet = N.new("ShaderNodeMath"); nowet.operation = "SUBTRACT"; nowet.inputs[0].default_value = 1.0; L.new(at.outputs["Fac"], nowet.inputs[1])
    mf = N.new("ShaderNodeMath"); mf.operation = "MULTIPLY"; L.new(moss_f, mf.inputs[0]); L.new(ramp(nowet.outputs[0], 0.2, 0.6), mf.inputs[1])
    rock_col = mix(wet_f, dry.outputs["Color"], wet.outputs["Color"])
    col = mix(mf.outputs[0], rock_col, moss.outputs["Color"])
    L.new(col, b.inputs["Base Color"])
    rgh = mix(wet_f, 0.82, 0.22, rgba=False)
    L.new(mix(mf.outputs[0], rgh, 0.95, rgba=False), b.inputs["Roughness"])
    b.inputs["Specular IOR Level"].default_value = 0.3
    hgt = mix(mf.outputs[0], mix(wet_f, drh.outputs["Color"], weh.outputs["Color"]), mh.outputs["Color"])
    bp = N.new("ShaderNodeBump"); bp.inputs["Strength"].default_value = 0.6; bp.inputs["Distance"].default_value = 0.03
    L.new(hgt, bp.inputs["Height"]); L.new(bp.outputs[0], b.inputs["Normal"])
    return m


def apply(sc):
    mat = material(); ng = shape_nodes(mat)
    for name in ("cliff_face", "fallen_blocks"):
        ob = bpy.data.objects.get(name)
        if not ob:
            continue
        wet_attr(ob)
        ob.data.materials.clear(); ob.data.materials.append(mat)
        if name == "cliff_face":
            for md in list(ob.modifiers):
                ob.modifiers.remove(md)
            ob.modifiers.new("gorge_wall", "NODES").node_group = ng
        else:
            for p in ob.data.polygons:
                p.use_smooth = False
