"""A big mossy erratic for the banks (Roman on ferns v009: "add in that rock too, might as well get the rock looking good
too"; v4: a rounded boulder ~2 m across, half sunk into the right bank, mostly under thick moss cushions, grey lichen
granite showing on its flanks, the plants overlapping its foot).

Shape: an ellipsoid sheared by 6-10 split planes, smoothed back (glacially worn, not crisp), low lumps, sunk ~35 %.
Surface: the lichen granite photo (landscape/maps/boulder) box-projected; moss where the face looks up, in cushion patches
(attribute "moss" on the vertices: the shader mixes the moss photo in, and the moss swells the surface out 2-5 cm);
moss.fuzz strands on top of it.
    o, P, Nrm = boulder.make(rng, "boulder", coll, loc, size=(2.2, 1.7, 1.4))   P, Nrm: points on its moss, for moss.fuzz
"""
import math
from pathlib import Path

import bmesh
import bpy
import numpy as np
from mathutils import Vector

ROOT = Path(__file__).resolve().parents[2]
MAPS = ROOT / "landscape" / "maps"


def material():
    m = bpy.data.materials.get("boulder_moss")
    if m:
        return m
    m = bpy.data.materials.new("boulder_moss"); m.use_nodes = True
    N, L = m.node_tree.nodes, m.node_tree.links; b = N["Principled BSDF"]
    tc = N.new("ShaderNodeTexCoord"); mp = N.new("ShaderNodeMapping"); mp.inputs["Scale"].default_value = (0.8,) * 3
    L.new(tc.outputs["Object"], mp.inputs["Vector"])

    def tex(fn, nc=False, scale=None):
        t = N.new("ShaderNodeTexImage"); t.image = bpy.data.images.load(str(MAPS / fn), check_existing=True)
        t.projection = "BOX"; t.projection_blend = 0.35
        if nc:
            t.image.colorspace_settings.name = "Non-Color"
        if scale:
            m2 = N.new("ShaderNodeMapping"); m2.inputs["Scale"].default_value = (scale,) * 3; L.new(tc.outputs["Object"], m2.inputs["Vector"]); L.new(m2.outputs[0], t.inputs["Vector"])
        else:
            L.new(mp.outputs[0], t.inputs["Vector"])
        return t
    st, sh, ms, mh = tex("boulder_col.jpg"), tex("boulder_h.png", True), tex("moss_col.jpg", scale=2.5), tex("moss_h.png", True, 2.5)
    stone = N.new("ShaderNodeMix"); stone.data_type = "RGBA"; stone.blend_type = "MULTIPLY"; stone.inputs["Factor"].default_value = 1
    L.new(st.outputs["Color"], stone.inputs["A"]); stone.inputs["B"].default_value = (0.28, 0.28, 0.26, 1)   # (v011 0.55, v017 0.36: pale concrete in the sun)   # (v011 0.55: lit near white; v4's shows dark grey)
    mossc = N.new("ShaderNodeMix"); mossc.data_type = "RGBA"; mossc.blend_type = "MULTIPLY"; mossc.inputs["Factor"].default_value = 1
    L.new(ms.outputs["Color"], mossc.inputs["A"]); mossc.inputs["B"].default_value = (0.34, 0.33, 0.14, 1)
    at = N.new("ShaderNodeAttribute"); at.attribute_name = "moss"
    mx = N.new("ShaderNodeMix"); mx.data_type = "RGBA"; L.new(at.outputs["Fac"], mx.inputs["Factor"])
    L.new(stone.outputs["Result"], mx.inputs["A"]); L.new(mossc.outputs["Result"], mx.inputs["B"])
    # a dark earthy band at the foot (where it meets the ground: soil splash, damp)
    sep = N.new("ShaderNodeSeparateXYZ"); L.new(tc.outputs["Object"], sep.inputs[0])
    foot = N.new("ShaderNodeMapRange"); L.new(sep.outputs["Z"], foot.inputs[0]); foot.inputs[1].default_value, foot.inputs[2].default_value = 0.0, 0.25
    foot.inputs[3].default_value, foot.inputs[4].default_value = 0.45, 1.0
    dk = N.new("ShaderNodeMix"); dk.data_type = "RGBA"; dk.blend_type = "MULTIPLY"; L.new(mx.outputs["Result"], dk.inputs["A"])
    cmb = N.new("ShaderNodeCombineColor"); L.new(foot.outputs[0], cmb.inputs[0]); L.new(foot.outputs[0], cmb.inputs[1]); L.new(foot.outputs[0], cmb.inputs[2])
    L.new(cmb.outputs[0], dk.inputs["B"]); dk.inputs["Factor"].default_value = 1
    L.new(dk.outputs["Result"], b.inputs["Base Color"])
    rg = N.new("ShaderNodeMapRange"); L.new(at.outputs["Fac"], rg.inputs[0]); rg.inputs[3].default_value, rg.inputs[4].default_value = 0.75, 0.9
    L.new(rg.outputs[0], b.inputs["Roughness"]); b.inputs["Specular IOR Level"].default_value = 0.2
    hm = N.new("ShaderNodeMix"); hm.data_type = "FLOAT"; L.new(at.outputs["Fac"], hm.inputs["Factor"])
    L.new(sh.outputs["Color"], hm.inputs["A"]); L.new(mh.outputs["Color"], hm.inputs["B"])
    bp = N.new("ShaderNodeBump"); bp.inputs["Strength"].default_value = 0.6; bp.inputs["Distance"].default_value = 0.02
    L.new(hm.outputs["Result"], bp.inputs["Height"]); L.new(bp.outputs[0], b.inputs["Normal"])
    return m


def make(rng, name, coll, loc, size=(2.2, 1.7, 1.4), sink=0.35, yaw=0.0):
    bm = bmesh.new(); bmesh.ops.create_icosphere(bm, subdivisions=6, radius=1.0)
    V = np.array([v.co[:] for v in bm.verts])
    for _ in range(rng.integers(6, 11)):                               # split faces
        n = rng.normal(0, 1, 3); n[2] = abs(n[2]) * 0.6 if rng.random() < 0.7 else n[2]; n /= np.linalg.norm(n)
        d = rng.uniform(0.72, 0.92); s = V @ n   # (v017 from 0.62: sliced faces)
        V -= np.maximum(s - d, 0)[:, None] * n[None, :]
    f = 0.06 * np.sin(V[:, 0] * 2.1 + 1) * np.sin(V[:, 1] * 2.7) + 0.03 * np.sin(V[:, 2] * 5.3 + V[:, 0] * 3.1)
    V *= (1 + f)[:, None]
    for v, c in zip(bm.verts, V):
        v.co = c
    bmesh.ops.smooth_vert(bm, verts=bm.verts, factor=0.5, use_axis_x=True, use_axis_y=True, use_axis_z=True)
    bmesh.ops.smooth_vert(bm, verts=bm.verts, factor=0.5, use_axis_x=True, use_axis_y=True, use_axis_z=True)
    bmesh.ops.smooth_vert(bm, verts=bm.verts, factor=0.5, use_axis_x=True, use_axis_y=True, use_axis_z=True)
    for v in bm.verts:                                                  # to size, sunk
        v.co = Vector((v.co.x * size[0] / 2, v.co.y * size[1] / 2, v.co.z * size[2] / 2 + size[2] / 2 * (1 - 2 * sink)))
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=0.004)            # (verts flattened onto a split plane collapse: NaN normals)
    bm.normal_update()
    V = np.array([v.co[:] for v in bm.verts]); Nn = np.nan_to_num(np.array([v.normal[:] for v in bm.verts]))
    W = V.copy(); W[:, :2] = W[:, :2] @ np.array([[math.cos(yaw), math.sin(yaw)], [-math.sin(yaw), math.cos(yaw)]])
    # moss where the face looks up (a little on the flanks), in cushion patches; the shaded north side mossier
    import moss as _m
    up = Nn[:, 2] + 0.5 * (_m.fbm(W, 0.6, 3, 7) - 0.5) + 0.25 * Nn[:, 1]       # up-facing, an irregular edge; the sunlit south flank barer (v4; v017 0.45: all bare)
    mv = np.clip((up + 0.05) / 0.3, 0, 1)   # (v011 from 0.05: too little moss; v013 from -0.3: a velvet pillow)
    mv = mv * np.clip((_m.fbm(V, 0.09, 4, 3) - 0.3) / 0.12, 0, 1)        # small breaks where the stone shows (v014: big sine blobs)
    mv = np.where(mv > 0.3, np.clip(mv * 1.5, 0, 1), mv * 0.3)
    for v, nrm, k in zip(bm.verts, Nn, mv):                             # the moss swells the surface: cushions
        v.co += Vector(nrm) * (0.04 * k)
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free()
    me.polygons.foreach_set("use_smooth", np.ones(len(me.polygons), bool))
    at = me.attributes.new("moss", "FLOAT", "POINT"); at.data.foreach_set("value", mv.astype(np.float32))
    me.materials.append(material())
    o = bpy.data.objects.new(name, me); coll.objects.link(o); o.location = loc; o.rotation_euler = (0, 0, yaw)
    # fuzz roots: area-weighted samples on the mossy faces, above the ground
    me.calc_loop_triangles(); mw = o.matrix_basis   # (matrix_world is stale until a depsgraph update)
    Vw = np.array([(mw @ v.co)[:] for v in me.vertices]); Nw = np.array([(mw.to_3x3() @ v.normal).normalized()[:] for v in me.vertices])
    tri = np.array([t.vertices[:] for t in me.loop_triangles]); a = Vw[tri[:, 0]]; b = Vw[tri[:, 1]]; c = Vw[tri[:, 2]]
    area = 0.5 * np.linalg.norm(np.cross(b - a, c - a), axis=1) * mv[tri].mean(1) ** 1.5
    area = np.nan_to_num(area); area[(a[:, 2] + b[:, 2] + c[:, 2]) / 3 < loc[2] + 0.05] = 0
    n_ = int(area.sum() * 22000)
    k = rng.choice(len(tri), n_, p=area / area.sum()); r1, r2 = rng.random(n_), rng.random(n_)
    s1 = np.sqrt(r1); w0, w1, w2 = 1 - s1, s1 * (1 - r2), s1 * r2
    P = a[k] * w0[:, None] + b[k] * w1[:, None] + c[k] * w2[:, None]
    Nr = Nw[tri[k, 0]] * w0[:, None] + Nw[tri[k, 1]] * w1[:, None] + Nw[tri[k, 2]] * w2[:, None]
    Nr /= np.linalg.norm(Nr, axis=1, keepdims=True)
    return o, P, Nr
