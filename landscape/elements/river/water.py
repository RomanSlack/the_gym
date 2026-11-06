"""River water (river element 2; targets gorge_0 + falls_2: clear, cold, dark green-teal in the pools, the bed's stones
showing in the shallows, a moving surface with current lines, white riffles where it steps down, foam round the falls).

Was: one glassy sheet with a tea-brown tint (bc.water_material), no depth, no white water.
  body    the sheet solidified DOWN into a closed body (through the bed), so Cycles absorbs along each ray's path under
          water: the shallows show the bed, the deep pools go dark teal (ABSORB per metre)
  surface flow ripples stretched along the river (it runs north -> south, along y) + fine chop; stronger where it's fast
  white   'foam' 0..1 on the sheet's vertices: steep water (the cascade, any step), and rings round the foot of each falls;
          the shader breaks it into streaks along the flow and mixes a rough white water-foam in
"""
import json
from pathlib import Path

import bpy
import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
ABSORB = (0.62, 0.32, 0.36)          # absorbed per metre (R, G, B): red goes first -> green-teal
DENSITY = 0.55
SCATTER, SCATTER_D = (0.18, 0.62, 0.52), 0.06   # light scattered back out of the water: its colour
FOAM_R = 12.0                          # foam ring round the foot of a falls (m)


def foam_attr(ob, rocks=np.zeros((0, 3))):
    me = ob.data; mw = ob.matrix_world
    P = np.array([mw @ v.co for v in me.vertices])
    st = json.loads((ROOT / "model" / "building.json").read_text())["site"]["ravine"]["stations"]
    feet = np.array([(s["x"], s["y"]) for s in st if s.get("note", "").startswith(("plunge", "falls 2 pool"))])
    # steepness of the water: the height difference to the vertex's neighbours (the sheet is a 1 m grid)
    slope = np.zeros(len(P))
    for e in me.edges:
        a, b = e.vertices; d = abs(P[a, 2] - P[b, 2])
        slope[a] = max(slope[a], d); slope[b] = max(slope[b], d)
    f = 0.55 * np.clip((slope - 0.04) / 0.18, 0, 1)
    if len(rocks):                                              # white breaking round each rock, trailing downstream (-y)
        dx = P[:, None, 0] - rocks[None, :, 0]; dy = (P[:, None, 1] - rocks[None, :, 1]) * np.where(P[:, None, 1] < rocks[None, :, 1], 0.45, 1.6)
        f = np.maximum(f, np.clip(1.6 - np.hypot(dx, dy).min(1) / (rocks[:, 2].mean() * 1.8), 0, 1))
    if len(feet):
        d = np.min(np.hypot(P[:, None, 0] - feet[None, :, 0], P[:, None, 1] - feet[None, :, 1]), 1)
        f = np.maximum(f, np.clip(1 - d / FOAM_R, 0, 1) ** 0.8)
    a = me.attributes.get("foam") or me.attributes.new("foam", "FLOAT", "POINT")
    a.data.foreach_set("value", f.astype(np.float32))


def cascade_rocks(ob, rng):
    """Dark wet boulders through the cascades and steps, tops 0.1-0.45 m out of the water (a cascade is water breaking
    round rocks); returns their (x, y, r) for the foam."""
    import bmesh
    me = ob.data; mw = ob.matrix_world
    P = np.array([mw @ v.co for v in me.vertices]); slope = np.zeros(len(P))
    for e in me.edges:
        a_, b_ = e.vertices; d = abs(P[a_, 2] - P[b_, 2]); slope[a_] = max(slope[a_], d); slope[b_] = max(slope[b_], d)
    idx = np.where((slope > 0.12) & (slope < 2.0))[0]          # cascades, not the falls' drops
    if not len(idx):
        return np.zeros((0, 3))
    pick = rng.choice(idx, min(len(idx) // 4, 40), replace=False)
    bm = bmesh.new(); out = []
    for i in pick:
        x, y, z = P[i] + (rng.uniform(-0.5, 0.5), rng.uniform(-0.5, 0.5), 0)
        r = rng.uniform(0.5, 1.3)
        g = bmesh.ops.create_icosphere(bm, subdivisions=2, radius=1.0)
        for v in g["verts"]:
            n = v.co.normalized(); v.co = v.co * (1 + rng.normal(0, 0.12)); v.co.x *= r * rng.uniform(0.9, 1.4); v.co.y *= r * rng.uniform(0.9, 1.4)
            v.co.z *= r * 0.6
            v.co += __import__("mathutils").Vector((x, y, z - r * 0.6 + rng.uniform(0.1, 0.45)))
        out.append((x, y, r))
    rm = bpy.data.meshes.new("cascade_rocks"); bm.to_mesh(rm); bm.free()
    for p_ in rm.polygons:
        p_.use_smooth = True
    ro = bpy.data.objects.new("cascade_rocks", rm); ob.users_collection[0].objects.link(ro)
    w = rm.attributes.new("wet", "FLOAT", "POINT"); w.data.foreach_set("value", np.ones(len(rm.vertices), np.float32))
    rock = bpy.data.materials.get("gorge_rock")
    if rock:
        rm.materials.append(rock)
    return np.array(out)


def material():
    m = bpy.data.materials.new("river_clear"); m.use_nodes = True
    N, L = m.node_tree.nodes, m.node_tree.links
    out = N["Material Output"]; b = N["Principled BSDF"]
    b.inputs["Base Color"].default_value = (1, 1, 1, 1); b.inputs["Roughness"].default_value = 0.03
    b.inputs["IOR"].default_value = 1.333; b.inputs["Transmission Weight"].default_value = 1.0
    tc = N.new("ShaderNodeTexCoord")
    fo = N.new("ShaderNodeAttribute"); fo.attribute_name = "foam"

    def noise(scale, stretch, detail=6, rough=0.55):
        mp = N.new("ShaderNodeMapping"); mp.inputs["Scale"].default_value = (scale, scale * stretch, scale)
        L.new(tc.outputs["Object"], mp.inputs["Vector"])
        nz = N.new("ShaderNodeTexNoise"); nz.inputs["Detail"].default_value = detail; nz.inputs["Roughness"].default_value = rough
        L.new(mp.outputs[0], nz.inputs["Vector"]); return nz

    def bump(h, strength, dist, nrm=None):
        bp = N.new("ShaderNodeBump"); bp.inputs["Strength"].default_value = strength; bp.inputs["Distance"].default_value = dist
        L.new(h, bp.inputs["Height"])
        if nrm is not None:
            L.new(nrm, bp.inputs["Normal"])
        return bp.outputs[0]

    flow = noise(0.7, 0.18)                       # long current lines along y
    chop = noise(4.5, 0.55, 8, 0.6)               # fine chop
    fast = N.new("ShaderNodeMath"); fast.operation = "MULTIPLY_ADD"; L.new(fo.outputs["Fac"], fast.inputs[0])
    fast.inputs[1].default_value = 2.5; fast.inputs[2].default_value = 1.0      # rougher where it's white
    n1 = bump(flow.outputs["Fac"], 0.8, 0.12)
    ch = N.new("ShaderNodeMath"); ch.operation = "MULTIPLY"; L.new(chop.outputs["Fac"], ch.inputs[0]); L.new(fast.outputs[0], ch.inputs[1])
    n2 = bump(ch.outputs[0], 0.35, 0.02, n1)
    L.new(n2, b.inputs["Normal"])
    # white water: the foam attribute broken into streaks along the flow
    st = noise(1.6, 0.15, 10, 0.7)
    # streaks: only the noise's ridges foam, more of them the whiter the water (the threshold drops as foam rises)
    th = N.new("ShaderNodeMath"); th.operation = "MULTIPLY_ADD"; L.new(fo.outputs["Fac"], th.inputs[0])
    th.inputs[1].default_value = -0.22; th.inputs[2].default_value = 0.66
    dd = N.new("ShaderNodeMath"); dd.operation = "SUBTRACT"; L.new(st.outputs["Fac"], dd.inputs[0]); L.new(th.outputs[0], dd.inputs[1])
    sm = N.new("ShaderNodeMath"); sm.operation = "MULTIPLY"; L.new(dd.outputs[0], sm.inputs[0]); sm.inputs[1].default_value = 8.0
    sm2 = N.new("ShaderNodeMath"); sm2.operation = "MULTIPLY"; sm2.use_clamp = True; L.new(sm.outputs[0], sm2.inputs[0]); L.new(fo.outputs["Fac"], sm2.inputs[1])
    mr = N.new("ShaderNodeMath"); mr.operation = "MULTIPLY"; L.new(sm2.outputs[0], mr.inputs[0]); mr.inputs[1].default_value = 0.9   # aerated: never solid
    wf = N.new("ShaderNodeBsdfPrincipled"); wf.inputs["Base Color"].default_value = (0.86, 0.9, 0.9, 1)
    wf.inputs["Roughness"].default_value = 0.45; wf.inputs["Subsurface Weight"].default_value = 0.3
    L.new(n2, wf.inputs["Normal"])
    mx = N.new("ShaderNodeMixShader"); L.new(mr.outputs[0], mx.inputs[0]); L.new(b.outputs[0], mx.inputs[1]); L.new(wf.outputs[0], mx.inputs[2])
    L.new(mx.outputs[0], out.inputs["Surface"])
    va = N.new("ShaderNodeVolumeAbsorption"); va.inputs["Color"].default_value = (*[1 - a for a in ABSORB], 1)
    va.inputs["Density"].default_value = DENSITY
    vs = N.new("ShaderNodeVolumeScatter"); vs.inputs["Color"].default_value = (*SCATTER, 1)      # the teal glow from inside
    vs.inputs["Density"].default_value = SCATTER_D
    ad = N.new("ShaderNodeAddShader"); L.new(va.outputs[0], ad.inputs[0]); L.new(vs.outputs[0], ad.inputs[1])
    L.new(ad.outputs[0], out.inputs["Volume"])
    return m


def apply(sc):
    ob = bpy.data.objects["river"]
    foam_attr(ob, cascade_rocks(ob, np.random.default_rng(11)))
    ob.data.materials.clear(); ob.data.materials.append(material())
    so = ob.modifiers.new("body", "SOLIDIFY"); so.thickness = 9.0; so.offset = -1.0; so.use_even_offset = False
    so.use_rim = True; so.use_rim_only = False
    sc.cycles.volume_bounces = max(sc.cycles.volume_bounces, 2)
    sc.cycles.transmission_bounces = max(sc.cycles.transmission_bounces, 12)
    sc.cycles.max_bounces = max(sc.cycles.max_bounces, 16)
