"""Gorge walls (river element 1; targets gorge_0 + falls_2: grey lichen granite jointed into tall blocks and ledges, black and
wet near the water and the falls, moss cushions on every ledge and top).

Replaces the scene's crystal-faceted cliff skin (bc.cliff_face: 12.5 cm flat-shaded facets) on the same base mesh:
  shape  (Roman on the noise-block version: "look just like bumps and not actual rock that was formed"; "see tutorials for
         realistic cliff walls"): the skin fused into one solid mass (points -> volume -> 10 cm mesh), smoothed, then pushed out
         by two photo-scanned rock height maps (Poly Haven, CC0, via tools/assets.py) sampled triplanar in world space:
         aerial_rocks_02 at 14 m a tile for the fractured slabs, blocks and ledges, rock_face_03 at 2.7 m for the planes,
         chips and cracks; the scans' occlusion darkens the real joints in the shader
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
VOXEL, LIFT = 0.07, 0.25
SWELL, SWELL_AMP, MACRO, MACRO_AMP, DETAIL, DETAIL_AMP = 14.0, 1.4, 7.0, 0.6, 1.6, 0.1   # scan tiles (m) and their relief (m)
SCAN = Path.home() / ".cache" / "the_gym" / "textures" / "polyhaven"   # tools/assets.py          # joint spacing across / up the face (m), how far a block can stand out
WET_H, FALLS_R = 1.1, 22.0
DAMP, ROCK_VAL = 0.5, 0.7   # the whole gorge half wet (spray, seeps); the granite's albedo down (ours read 1.7x falls_2's)
MOSS_SAT, MOSS_VAL = 0.9, 0.42   # wet moss: deeper, darker green (Roman: "splashed all the time ... darker green"; was 0.72, 0.62)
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
    # smooth the remesh's sphere-union lumps away first (the "bumps" Roman saw); the 9 m drop survives 3 passes at 10 cm
    pb = N.new("GeometryNodeInputPosition")
    bb = N.new("GeometryNodeBlurAttribute"); bb.data_type = "FLOAT_VECTOR"; bb.inputs["Iterations"].default_value = 3
    L.new(pb.outputs[0], bb.inputs["Value"])
    spb = N.new("GeometryNodeSetPosition"); L.new(sd.outputs["Geometry"], spb.inputs["Geometry"]); L.new(bb.outputs[0], spb.inputs["Position"])
    # the form from real rock: two photo-scanned height maps, sampled triplanar in world space, pushed out along the normal
    #   aerial_rocks_02 at MACRO m a tile: the fractured slabs, blocks and ledges; rock_face_03 at DETAIL m: planes, chips, cracks
    pos, nrm = N.new("GeometryNodeInputPosition"), N.new("GeometryNodeInputNormal")

    def triplanar(img_path, tile):
        im = bpy.data.images.load(str(img_path), check_existing=True); im.colorspace_settings.name = "Non-Color"
        sep_p = N.new("ShaderNodeSeparateXYZ"); L.new(pos.outputs[0], sep_p.inputs[0])
        sep_n = N.new("ShaderNodeSeparateXYZ"); L.new(nrm.outputs[0], sep_n.inputs[0])
        acc, wsum = None, None
        for a, b_, w_ in (("Y", "Z", "X"), ("X", "Z", "Y"), ("X", "Y", "Z")):
            cv = N.new("ShaderNodeCombineXYZ"); L.new(sep_p.outputs[a], cv.inputs["X"]); L.new(sep_p.outputs[b_], cv.inputs["Y"])
            sc_ = N.new("ShaderNodeVectorMath"); sc_.operation = "SCALE"; sc_.inputs["Scale"].default_value = 1 / tile
            L.new(cv.outputs[0], sc_.inputs[0])
            tx = N.new("GeometryNodeImageTexture"); tx.inputs["Image"].default_value = im; tx.extension = "REPEAT"
            L.new(sc_.outputs[0], tx.inputs["Vector"])
            ab = N.new("ShaderNodeMath"); ab.operation = "ABSOLUTE"; L.new(sep_n.outputs[w_], ab.inputs[0])
            pw = N.new("ShaderNodeMath"); pw.operation = "POWER"; L.new(ab.outputs[0], pw.inputs[0]); pw.inputs[1].default_value = 4.0
            sp_ = N.new("FunctionNodeSeparateColor"); L.new(tx.outputs["Color"], sp_.inputs[0])
            mu = N.new("ShaderNodeMath"); mu.operation = "MULTIPLY"; L.new(sp_.outputs[0], mu.inputs[0]); L.new(pw.outputs[0], mu.inputs[1])
            if acc is None:
                acc, wsum = mu.outputs[0], pw.outputs[0]
            else:
                a1 = N.new("ShaderNodeMath"); a1.operation = "ADD"; L.new(acc, a1.inputs[0]); L.new(mu.outputs[0], a1.inputs[1]); acc = a1.outputs[0]
                a2 = N.new("ShaderNodeMath"); a2.operation = "ADD"; L.new(wsum, a2.inputs[0]); L.new(pw.outputs[0], a2.inputs[1]); wsum = a2.outputs[0]
        dv = N.new("ShaderNodeMath"); dv.operation = "DIVIDE"; L.new(acc, dv.inputs[0]); L.new(wsum, dv.inputs[1])
        return dv.outputs[0]

    def scaled(h, amp, mid=0.5):
        m1 = N.new("ShaderNodeMath"); m1.operation = "SUBTRACT"; L.new(h, m1.inputs[0]); m1.inputs[1].default_value = mid
        m2 = N.new("ShaderNodeMath"); m2.operation = "MULTIPLY"; L.new(m1.outputs[0], m2.inputs[0]); m2.inputs[1].default_value = amp
        return m2.outputs[0]
    swell = scaled(triplanar(SCAN / "aerial_rocks_02" / "disp.jpg", SWELL), SWELL_AMP)     # the big planes and slabs (v7)
    big = scaled(triplanar(SCAN / "rock_face_03" / "disp.jpg", MACRO), MACRO_AMP)         # a real cliff face, scaled up: the form
    fine = scaled(triplanar(SCAN / "rock_face_03" / "disp.jpg", DETAIL), DETAIL_AMP)      # the same face small: chips
    t1 = N.new("ShaderNodeMath"); t1.operation = "ADD"; L.new(big, t1.inputs[0]); L.new(fine, t1.inputs[1])
    tot = N.new("ShaderNodeMath"); tot.operation = "ADD"; L.new(t1.outputs[0], tot.inputs[0]); L.new(swell, tot.inputs[1])
    lift = N.new("ShaderNodeMath"); lift.operation = "ADD"; L.new(tot.outputs[0], lift.inputs[0]); lift.inputs[1].default_value = LIFT
    off = N.new("ShaderNodeVectorMath"); off.operation = "SCALE"; L.new(nrm.outputs[0], off.inputs[0]); L.new(lift.outputs[0], off.inputs["Scale"])
    sp = N.new("GeometryNodeSetPosition"); L.new(spb.outputs[0], sp.inputs["Geometry"]); L.new(off.outputs[0], sp.inputs["Offset"])
    sm = N.new("GeometryNodeSetShadeSmooth"); sm.inputs["Shade Smooth"].default_value = True
    L.new(sp.outputs[0], sm.inputs["Geometry"])
    ms = N.new("GeometryNodeSetMaterial"); ms.inputs["Material"].default_value = mat          # (the volume mesh has none)
    L.new(sm.outputs[0], ms.inputs["Geometry"]); L.new(ms.outputs[0], go.inputs[0])
    return ng


def material():
    m = bpy.data.materials.new("gorge_rock"); m.use_nodes = True
    N, L = m.node_tree.nodes, m.node_tree.links; b = N["Principled BSDF"]
    tc = N.new("ShaderNodeNewGeometry"); wpos = tc.outputs["Position"]          # world space (blocks are instances)
    mp = N.new("ShaderNodeMapping"); mp.inputs["Scale"].default_value = (1 / TILE,) * 3
    L.new(wpos, mp.inputs["Vector"])

    def img(path, data=False, scale=None):
        t = N.new("ShaderNodeTexImage"); t.image = bpy.data.images.load(str(path), check_existing=True)
        t.projection = "BOX"; t.projection_blend = 0.5
        if data:
            t.image.colorspace_settings.name = "Non-Color"
        if scale:
            m2 = N.new("ShaderNodeMapping"); m2.inputs["Scale"].default_value = (1 / scale,) * 3
            L.new(wpos, m2.inputs["Vector"]); L.new(m2.outputs[0], t.inputs["Vector"])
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
    at0 = N.new("ShaderNodeAttribute"); at0.attribute_name = "wet"
    # the granite blocks (rocks.py, instances) carry their water level + spray instead: wet = their band above the water
    def inst(name):
        a_ = N.new("ShaderNodeAttribute"); a_.attribute_type = "INSTANCER"; a_.attribute_name = name; return a_.outputs["Fac"]
    gz = N.new("ShaderNodeSeparateXYZ"); L.new(wpos, gz.inputs[0])
    dz = N.new("ShaderNodeMath"); dz.operation = "SUBTRACT"; L.new(gz.outputs["Z"], dz.inputs[0]); L.new(inst("water"), dz.inputs[1])
    band = N.new("ShaderNodeMapRange"); band.inputs[1].default_value = 0.0; band.inputs[2].default_value = WET_H
    band.inputs[3].default_value = 1.0; band.inputs[4].default_value = 0.0; L.new(dz.outputs[0], band.inputs[0])
    bw = N.new("ShaderNodeMath"); bw.operation = "MAXIMUM"; L.new(band.outputs[0], bw.inputs[0]); L.new(inst("spray"), bw.inputs[1])
    bk = N.new("ShaderNodeMath"); bk.operation = "MULTIPLY"; L.new(bw.outputs[0], bk.inputs[0]); L.new(inst("block"), bk.inputs[1])
    at = N.new("ShaderNodeMath"); at.operation = "MAXIMUM"; L.new(at0.outputs["Fac"], at.inputs[0]); L.new(bk.outputs[0], at.inputs[1])
    wn = N.new("ShaderNodeTexNoise"); wn.inputs["Scale"].default_value = 0.9; L.new(wpos, wn.inputs["Vector"])
    wf = N.new("ShaderNodeMath"); wf.operation = "MULTIPLY"; L.new(at.outputs[0], wf.inputs[0]); L.new(ramp(wn.outputs["Fac"], 0.3, 0.6), wf.inputs[1])
    wet_f = ramp(wf.outputs[0], 0.15, 0.55)
    dmp = N.new("ShaderNodeMath"); dmp.operation = "MAXIMUM"; L.new(wet_f, dmp.inputs[0]); dmp.inputs[1].default_value = DAMP
    wet_f = dmp.outputs[0]                                         # a gorge is damp all over (falls_2: dark, glossy walls; dry: dusty grey-yellow)
    # moss: faces looking up, broken by noise; none in the wet splash zone right at the water
    sep = N.new("ShaderNodeSeparateXYZ"); gn = N.new("ShaderNodeNewGeometry"); L.new(gn.outputs["Normal"], sep.inputs[0])
    mn = N.new("ShaderNodeTexNoise"); mn.inputs["Scale"].default_value = 1.6; mn.inputs["Detail"].default_value = 6
    L.new(wpos, mn.inputs["Vector"])
    up = N.new("ShaderNodeMath"); up.operation = "ADD"; L.new(sep.outputs["Z"], up.inputs[0])
    nm = N.new("ShaderNodeMapRange"); nm.inputs[3].default_value = -0.25; nm.inputs[4].default_value = 0.25; L.new(mn.outputs["Fac"], nm.inputs[0])
    L.new(nm.outputs[0], up.inputs[1])
    moss_f = ramp(up.outputs[0], 0.12, 0.35)   # more of it (Roman: "not enough moss"; was 0.22-0.45)
    nowet = N.new("ShaderNodeMath"); nowet.operation = "SUBTRACT"; nowet.inputs[0].default_value = 1.0; L.new(at.outputs[0], nowet.inputs[1])
    mf = N.new("ShaderNodeMath"); mf.operation = "MULTIPLY"; L.new(moss_f, mf.inputs[0]); L.new(ramp(nowet.outputs[0], 0.2, 0.6), mf.inputs[1])
    rock_col = mix(wet_f, dry.outputs["Color"], wet.outputs["Color"])
    # the scans' occlusion darkens the real cracks and joints (same world coordinates as the displacement)
    ao_big, ao_fine = img(SCAN / "rock_face_03" / "ao.jpg", True, MACRO), img(SCAN / "rock_face_03" / "ao.jpg", True, DETAIL)
    ao = N.new("ShaderNodeMix"); ao.data_type = "RGBA"; ao.blend_type = "MULTIPLY"; ao.inputs["Factor"].default_value = 1.0
    L.new(ao_big.outputs["Color"], ao.inputs["A"]); L.new(ao_fine.outputs["Color"], ao.inputs["B"])
    aoc = N.new("ShaderNodeGamma"); L.new(ao.outputs["Result"], aoc.inputs["Color"]); aoc.inputs["Gamma"].default_value = 1.6
    rk = N.new("ShaderNodeMix"); rk.data_type = "RGBA"; rk.blend_type = "MULTIPLY"; rk.inputs["Factor"].default_value = 1.0
    L.new(rock_col, rk.inputs["A"]); L.new(aoc.outputs["Color"], rk.inputs["B"]); rock_col = rk.outputs["Result"]
    mhs = N.new("ShaderNodeHueSaturation"); mhs.inputs["Saturation"].default_value = MOSS_SAT; mhs.inputs["Value"].default_value = MOSS_VAL
    L.new(moss.outputs["Color"], mhs.inputs["Color"])            # (under the warm sun + grade 02 the photo's moss went neon)
    rv = N.new("ShaderNodeMix"); rv.data_type = "RGBA"; rv.blend_type = "MULTIPLY"; rv.inputs["Factor"].default_value = 1.0
    L.new(rock_col, rv.inputs["A"]); rv.inputs["B"].default_value = (ROCK_VAL, ROCK_VAL, ROCK_VAL, 1); rock_col = rv.outputs["Result"]
    col = mix(mf.outputs[0], rock_col, mhs.outputs["Color"])
    L.new(col, b.inputs["Base Color"])
    rgh = mix(wet_f, 0.82, 0.22, rgba=False)
    L.new(mix(mf.outputs[0], rgh, 0.95, rgba=False), b.inputs["Roughness"])
    b.inputs["Specular IOR Level"].default_value = 0.3
    scan_h = img(SCAN / "rock_face_03" / "disp.jpg", True, DETAIL)
    rh = N.new("ShaderNodeMix"); rh.data_type = "RGBA"; rh.inputs["Factor"].default_value = 0.6
    L.new(mix(wet_f, drh.outputs["Color"], weh.outputs["Color"]), rh.inputs["A"]); L.new(scan_h.outputs["Color"], rh.inputs["B"])
    hgt = mix(mf.outputs[0], rh.outputs["Result"], mh.outputs["Color"])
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
