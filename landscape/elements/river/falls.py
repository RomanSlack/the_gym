"""The waterfalls (river element 3; target falls_2: white water pouring over a dark lip in strands and sheets, the black wet
rock showing between them, spray and mist rising off the plunge, foam spreading on the pool). Roman: "look at how to
actually make a realistic waterfall ... ours is just a giant white sheet".

The way waterfall systems build it (3D Tudor's waterfall nodes, the Waterfall Generator: falling strands + splash rings +
rising mist, not a fluid sim), for each falls in the ravine stations (a drop > 2 m within 6 m):
  strands  STRANDS ribbons across the lip, each on a real ballistic arc (it leaves the lip at 1-2.5 m/s and drops under
           gravity), 0.15-0.7 m wide, in three depth layers, with gaps; glassy and see-through at the lip, aerated white as
           it falls; its alpha streaked along its length and torn up toward the bottom
  mist     a volume over the plunge, densest at the water, thinning upward, broken up by noise
  (the pool's foam ring is the water element's)
The old flat sheets (falls_LIP, falls_F2L) are hidden.
"""
import json
import math
from pathlib import Path

import bmesh
import bpy
import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
STRANDS, G = 70, 9.81


def falls():
    st = sorted(json.loads((ROOT / "model" / "building.json").read_text())["site"]["ravine"]["stations"], key=lambda s: -s["y"])
    out = []
    for a, b in zip(st, st[1:]):
        if a["water"] - b["water"] > 2 and a["y"] - b["y"] < 6:
            ym = (a["y"] + b["y"]) / 2
            out.append(dict(name=a["id"], x=(a["x"] + b["x"]) / 2, y=ym + 0.6, top=a["water"], bot=b["water"], hw=a["half_bed"] + 0.5))
    return out


def strand_material():
    m = bpy.data.materials.new("falls_strand"); m.use_nodes = True
    N, L = m.node_tree.nodes, m.node_tree.links; out = N["Material Output"]; b = N["Principled BSDF"]
    b.inputs["Base Color"].default_value = (0.9, 0.94, 0.95, 1); b.inputs["Roughness"].default_value = 0.35
    b.inputs["Subsurface Weight"].default_value = 0.4; b.inputs["Subsurface Radius"].default_value = (0.3, 0.4, 0.45)
    uv = N.new("ShaderNodeUVMap"); sp = N.new("ShaderNodeSeparateXYZ"); L.new(uv.outputs[0], sp.inputs[0])
    # aeration: glassy at the lip (v=0), white within the first third of the drop
    ae = N.new("ShaderNodeMapRange"); ae.interpolation_type = "SMOOTHSTEP"; ae.inputs[1].default_value = 0.02; ae.inputs[2].default_value = 0.3
    L.new(sp.outputs["Y"], ae.inputs[0])
    gl = N.new("ShaderNodeBsdfPrincipled"); gl.inputs["Base Color"].default_value = (1, 1, 1, 1); gl.inputs["Roughness"].default_value = 0.05
    gl.inputs["Transmission Weight"].default_value = 1.0; gl.inputs["IOR"].default_value = 1.333
    wm = N.new("ShaderNodeMixShader"); L.new(ae.outputs[0], wm.inputs[0]); L.new(gl.outputs[0], wm.inputs[1]); L.new(b.outputs[0], wm.inputs[2])
    # streaks along the strand: noise on (u * 9, v * 0.6) + per-strand offset (the UV's x carries it)
    sc = N.new("ShaderNodeMapping"); sc.inputs["Scale"].default_value = (9.0, 0.7, 1.0); L.new(uv.outputs[0], sc.inputs["Vector"])
    nz = N.new("ShaderNodeTexNoise"); nz.inputs["Scale"].default_value = 3.0; nz.inputs["Detail"].default_value = 8; nz.inputs["Roughness"].default_value = 0.65
    L.new(sc.outputs[0], nz.inputs["Vector"])
    # the threshold rises toward the bottom: the strand tears into threads and spray
    th = N.new("ShaderNodeMath"); th.operation = "MULTIPLY_ADD"; L.new(sp.outputs["Y"], th.inputs[0]); th.inputs[1].default_value = 0.16; th.inputs[2].default_value = 0.38
    dd = N.new("ShaderNodeMath"); dd.operation = "SUBTRACT"; L.new(nz.outputs["Fac"], dd.inputs[0]); L.new(th.outputs[0], dd.inputs[1])
    st = N.new("ShaderNodeMath"); st.operation = "MULTIPLY"; st.use_clamp = True; L.new(dd.outputs[0], st.inputs[0]); st.inputs[1].default_value = 7.0
    # soft edges across the strand: 1 - |2 frac(u) - 1|^2
    fr = N.new("ShaderNodeMath"); fr.operation = "FRACT"; L.new(sp.outputs["X"], fr.inputs[0])
    e1 = N.new("ShaderNodeMath"); e1.operation = "MULTIPLY_ADD"; L.new(fr.outputs[0], e1.inputs[0]); e1.inputs[1].default_value = 2.0; e1.inputs[2].default_value = -1.0
    e2 = N.new("ShaderNodeMath"); e2.operation = "POWER"; L.new(e1.outputs[0], e2.inputs[0]); e2.inputs[1].default_value = 2.0
    e3 = N.new("ShaderNodeMath"); e3.operation = "SUBTRACT"; e3.inputs[0].default_value = 1.0; L.new(e2.outputs[0], e3.inputs[1])
    al = N.new("ShaderNodeMath"); al.operation = "MULTIPLY"; L.new(st.outputs[0], al.inputs[0]); L.new(e3.outputs[0], al.inputs[1])
    # at the lip it's one smooth glassy tongue: full there, streaked below
    lip = N.new("ShaderNodeMapRange"); lip.inputs[1].default_value = 0.0; lip.inputs[2].default_value = 0.12; lip.inputs[3].default_value = 1.0; lip.inputs[4].default_value = 0.0
    L.new(sp.outputs["Y"], lip.inputs[0])
    a2 = N.new("ShaderNodeMath"); a2.operation = "MAXIMUM"; L.new(al.outputs[0], a2.inputs[0])
    lipm = N.new("ShaderNodeMath"); lipm.operation = "MULTIPLY"; L.new(lip.outputs[0], lipm.inputs[0]); L.new(e3.outputs[0], lipm.inputs[1])
    L.new(lipm.outputs[0], a2.inputs[1])
    tr = N.new("ShaderNodeBsdfTransparent")
    mx = N.new("ShaderNodeMixShader"); L.new(a2.outputs[0], mx.inputs[0]); L.new(tr.outputs[0], mx.inputs[1]); L.new(wm.outputs[0], mx.inputs[2])
    L.new(mx.outputs[0], out.inputs["Surface"])
    m.blend_method = "HASHED" if hasattr(m, "blend_method") else None
    return m


def mist_material(f):
    m = bpy.data.materials.new(f"falls_mist_{f['name']}"); m.use_nodes = True
    N, L = m.node_tree.nodes, m.node_tree.links; out = N["Material Output"]
    N.remove(N["Principled BSDF"])
    pv = N.new("ShaderNodeVolumePrincipled"); pv.inputs["Color"].default_value = (0.92, 0.95, 0.96, 1); pv.inputs["Anisotropy"].default_value = 0.35
    pos = N.new("ShaderNodeNewGeometry"); sp = N.new("ShaderNodeSeparateXYZ"); L.new(pos.outputs["Position"], sp.inputs[0])
    hz = N.new("ShaderNodeMapRange"); hz.inputs[1].default_value = f["bot"]; hz.inputs[2].default_value = f["bot"] + 4.5
    hz.inputs[3].default_value = 1.0; hz.inputs[4].default_value = 0.0; L.new(sp.outputs["Z"], hz.inputs[0])
    dy = N.new("ShaderNodeMapRange"); dy.inputs[1].default_value = f["y"] - 1.0; dy.inputs[2].default_value = f["y"] - 9.0   # thins away from the falls
    dy.inputs[3].default_value = 1.0; dy.inputs[4].default_value = 0.0; L.new(sp.outputs["Y"], dy.inputs[0])
    nz = N.new("ShaderNodeTexNoise"); nz.inputs["Scale"].default_value = 0.6; nz.inputs["Detail"].default_value = 4; L.new(pos.outputs["Position"], nz.inputs["Vector"])
    nr = N.new("ShaderNodeMapRange"); nr.interpolation_type = "SMOOTHSTEP"; nr.inputs[1].default_value = 0.35; nr.inputs[2].default_value = 0.7
    L.new(nz.outputs["Fac"], nr.inputs[0])
    d1 = N.new("ShaderNodeMath"); d1.operation = "MULTIPLY"; L.new(hz.outputs[0], d1.inputs[0]); L.new(dy.outputs[0], d1.inputs[1])
    d2 = N.new("ShaderNodeMath"); d2.operation = "MULTIPLY"; L.new(d1.outputs[0], d2.inputs[0]); L.new(nr.outputs[0], d2.inputs[1])
    d3 = N.new("ShaderNodeMath"); d3.operation = "MULTIPLY"; L.new(d2.outputs[0], d3.inputs[0]); d3.inputs[1].default_value = 0.35
    L.new(d3.outputs[0], pv.inputs["Density"]); L.new(pv.outputs[0], out.inputs["Volume"])
    return m


def build(f, rng, coll, mat):
    bm = bmesh.new(); uvl = bm.loops.layers.uv.new("UVMap")
    drop = f["top"] - f["bot"]
    for layer, dyl in enumerate((0.0, 0.35, 0.7)):                 # three depth layers
        xs = np.sort(rng.uniform(-f["hw"] * 0.92, f["hw"] * 0.92, STRANDS // 3 + 6))
        for x0 in xs:
            if rng.random() < (abs(x0) / f["hw"]) ** 2 * 0.85:      # thinner toward the sides: the wet rock shows between
                continue
            w = rng.uniform(0.12, 0.6); v0 = rng.uniform(1.0, 2.5); uoff = rng.uniform(0, 50)
            T = math.sqrt(2 * (drop + 0.3) / G)
            rows = []
            for k in range(25):
                t = T * k / 24
                y = f["y"] - dyl - v0 * t; z = f["top"] - 0.5 * G * t * t
                wob = 0.05 * math.sin(k * 0.9 + uoff)
                ww = w * (1 + 0.8 * k / 24)                            # spreads as it falls
                rows.append([bm.verts.new((f["x"] + x0 - ww / 2 + wob, y, z)), bm.verts.new((f["x"] + x0 + ww / 2 + wob, y, z))])
            for k in range(24):
                face = bm.faces.new((rows[k][0], rows[k][1], rows[k + 1][1], rows[k + 1][0]))
                for lp, (u, v) in zip(face.loops, ((0, k / 24), (1, k / 24), (1, (k + 1) / 24), (0, (k + 1) / 24))):
                    lp[uvl].uv = (uoff + u * 0.999, v)
    me = bpy.data.meshes.new(f"falls_strands_{f['name']}"); bm.to_mesh(me); bm.free()
    me.materials.append(mat)
    o = bpy.data.objects.new(me.name, me); coll.objects.link(o)
    # mist over the plunge
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(f["x"], f["y"] - 5.0, f["bot"] + 2.4))
    mist = bpy.context.object; mist.name = f"falls_mist_{f['name']}"; mist.scale = (f["hw"] * 2 + 2, 12.0, 5.0)
    for c in mist.users_collection:
        c.objects.unlink(mist)
    coll.objects.link(mist); mist.data.materials.append(mist_material(f))


def apply(sc):
    for o in bpy.data.objects:
        if o.name.startswith("falls_") and o.type == "MESH":
            o.hide_render = True; o.hide_viewport = True
    coll = bpy.data.collections.new("falls"); sc.collection.children.link(coll)
    mat = strand_material(); rng = np.random.default_rng(5)
    for f in falls():
        build(f, rng, coll, mat)
    sc.cycles.transparent_max_bounces = max(sc.cycles.transparent_max_bounces, 64)
    sc.cycles.volume_bounces = max(sc.cycles.volume_bounces, 2)
