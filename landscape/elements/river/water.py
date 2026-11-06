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
ABSORB = (0.75, 0.3, 0.3)          # absorbed per metre (R, G, B): red goes first -> green-teal
DENSITY = 0.35                     # (0.55: the bed and its stones lost; falls_2 sees a metre down)
BED_N = 160
SCATTER, SCATTER_D = (0.1, 0.6, 0.6), 0.02   # light scattered back out of the water: its colour  (0.08: sunlit, the 9 m body went milky white)
TRAIL, LACE = 22.0, 0.0          # foam carried downstream (m to fade); the lace's cover on calm water
WAVE_CALM, WAVE_WHITE = 0.07, 0.45   # (calm 0.11: the pool's chop turned to the sky, a white sheen hiding the bed)   # wave height (m, peak-to-peak-ish) on calm water / added where it's white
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
        # a V trail streaming downstream (-y), widening as it goes; short and soft upstream (riffles read as dots otherwise)
        dn = rocks[None, :, 1] - P[:, None, 1]                                     # metres downstream of the rock
        dx = (P[:, None, 0] - rocks[None, :, 0]) / (1.0 + 0.12 * np.clip(dn, 0, None))
        dy = np.where(dn > 0, dn * 0.16, -dn * 1.6)
        f = np.maximum(f, np.clip(1.25 - (np.hypot(dx, dy) / (rocks[None, :, 2] * 1.6)).min(1), 0, 1))
    if len(feet):
        d = np.min(np.hypot(P[:, None, 0] - feet[None, :, 0], P[:, None, 1] - feet[None, :, 1]), 1)
        f = np.maximum(f, np.clip(1 - d / FOAM_R, 0, 1) ** 0.8)
    a = me.attributes.get("foam") or me.attributes.new("foam", "FLOAT", "POINT")
    a.data.foreach_set("value", f.astype(np.float32))
    # 'trail': the foam the current carries off downstream (the river runs to -y): from each falls' foot and each step,
    # fading over TRAIL m, so the pools below them are laced with drifting foam (Roman: "the water feels too flat")
    src = list(feet) + [tuple(P[i, :2]) for i in np.where(slope > 0.12)[0][::7]]
    t = np.zeros(len(P))
    for sx, sy in src:
        down = sy - P[:, 1]
        t = np.maximum(t, np.where((down > -2) & (np.abs(P[:, 0] - sx) < 9), np.exp(-np.clip(down, 0, None) / TRAIL), 0))
    a2 = me.attributes.get("trail") or me.attributes.new("trail", "FLOAT", "POINT")
    a2.data.foreach_set("value", t.astype(np.float32))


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
    import falls as F_
    lips = F_.falls()
    for i in pick:
        x, y, z = P[i] + (rng.uniform(-0.5, 0.5), rng.uniform(-0.5, 0.5), 0)
        if any(abs(x - f["x"]) < f["hw"] + 1 and abs(y - f["y"]) < 2.5 for f in lips):
            continue                                              # none on a falls' lip (dark lumps along its top edge)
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


def reach_rocks(ob, rng, n=34):
    """Boulders through the calm reaches (not only the cascade): tops from 0.12 m under to 0.35 m over the water. The ones
    under make a riffle with no rock showing, as a real river does."""
    import bmesh
    from mathutils import Vector
    me = ob.data; mw = ob.matrix_world
    P = np.array([mw @ v.co for v in me.vertices])
    ok = np.where((P[:, 1] > -100) & (P[:, 1] < 30))[0]
    bm = bmesh.new(); out = []
    for i in rng.choice(ok, min(n, len(ok)), replace=False):
        x, y, z = P[i]; r = rng.uniform(0.3, 0.9); top = rng.uniform(-0.12, 0.35)
        g = bmesh.ops.create_icosphere(bm, subdivisions=2, radius=1.0)
        for v in g["verts"]:
            v.co = v.co * (1 + rng.normal(0, 0.12)); v.co.x *= r * rng.uniform(0.9, 1.4); v.co.y *= r * rng.uniform(0.9, 1.6); v.co.z *= r * 0.55
            v.co += Vector((x, y, z - r * 0.55 + top))
        out.append((x, y, r * (1.6 if top < 0 else 1.0)))
    rm = bpy.data.meshes.new("reach_rocks"); bm.to_mesh(rm); bm.free()
    for p_ in rm.polygons:
        p_.use_smooth = True
    ro = bpy.data.objects.new("reach_rocks", rm); ob.users_collection[0].objects.link(ro)
    w = rm.attributes.new("wet", "FLOAT", "POINT"); w.data.foreach_set("value", np.ones(len(rm.vertices), np.float32))
    if bpy.data.materials.get("gorge_rock"):
        rm.materials.append(bpy.data.materials["gorge_rock"])
    return np.array(out)


def bed_stones(ob, rng, n=BED_N):
    """Rounded stones on the bed, seen through the clear water (falls_2: the pool's floor shows, stones a metre down):
    where the bed is 0.4-3 m under the surface, the stone tops 0.25-1.2 m under it."""
    import bmesh
    from mathutils import Vector
    import rocks as R
    H = np.load(ROOT / "construction" / "out" / "finished_1m.npy")
    xs = np.array([v.co.x for v in ob.data.vertices]); ys = np.array([v.co.y for v in ob.data.vertices])
    bm = bmesh.new(); k = 0
    for _ in range(n * 20):
        if k >= n:
            break
        i = rng.integers(len(xs)); x, y = xs[i] + rng.uniform(-0.5, 0.5), ys[i] + rng.uniform(-0.5, 0.5)
        w = R.water_at(y); zb = float(H[int(np.floor(y)) + 1000, int(np.floor(x)) + 1000])
        if not (0.4 < w - zb < 3.0):
            continue
        r = rng.uniform(0.25, 0.8); top = w - rng.uniform(0.25, 1.2)
        g = bmesh.ops.create_icosphere(bm, subdivisions=2, radius=1.0)
        sq = (rng.uniform(1.0, 1.6), rng.uniform(0.9, 1.4), rng.uniform(0.45, 0.7))
        for v in g["verts"]:
            v.co = v.co * (1 + rng.normal(0, 0.07)); v.co = Vector((v.co.x * r * sq[0], v.co.y * r * sq[1], v.co.z * r * sq[2]))
            v.co += Vector((x, y, min(top, zb + r * sq[2] * 0.8) - r * sq[2]))
        k += 1
    me = bpy.data.meshes.new("bed_stones"); bm.to_mesh(me); bm.free()
    for p_ in me.polygons:
        p_.use_smooth = True
    me.attributes.new("wet", "FLOAT", "POINT").data.foreach_set("value", np.ones(len(me.vertices), np.float32))
    rock = bpy.data.materials.get("gorge_rock")
    if rock:
        me.materials.append(rock)
    ob.users_collection[0].objects.link(bpy.data.objects.new("bed_stones", me))
    print("bed stones:", k, flush=True)


def waves(ob):
    """Real waves (a bump on a flat sheet reads flat): the 1 m sheet subdivided to 12.5 cm and its z displaced by long
    swells stretched along the flow + chop, both scaled up where the water is white (boiling under a falls, standing
    waves in a cascade)."""
    ng = bpy.data.node_groups.new("river_waves", "GeometryNodeTree"); N, L = ng.nodes, ng.links
    ng.interface.new_socket("Geometry", in_out="INPUT", socket_type="NodeSocketGeometry")
    ng.interface.new_socket("Geometry", in_out="OUTPUT", socket_type="NodeSocketGeometry")
    gi, go = N.new("NodeGroupInput"), N.new("NodeGroupOutput")
    sd = N.new("GeometryNodeSubdivideMesh"); sd.inputs["Level"].default_value = 3; L.new(gi.outputs[0], sd.inputs["Mesh"])
    pos = N.new("GeometryNodeInputPosition")
    fo = N.new("GeometryNodeInputNamedAttribute"); fo.data_type = "FLOAT"; fo.inputs["Name"].default_value = "foam"

    def nz(sx, sy, detail):
        m = N.new("ShaderNodeVectorMath"); m.operation = "MULTIPLY"; m.inputs[1].default_value = (sx, sy, 0.0); L.new(pos.outputs[0], m.inputs[0])
        t = N.new("ShaderNodeTexNoise"); t.inputs["Detail"].default_value = detail; t.inputs["Roughness"].default_value = 0.6
        L.new(m.outputs[0], t.inputs["Vector"])
        c = N.new("ShaderNodeMath"); c.operation = "SUBTRACT"; L.new(t.outputs["Fac"], c.inputs[0]); c.inputs[1].default_value = 0.5
        return c.outputs[0]
    swell, chop = nz(0.45, 0.12, 3), nz(1.8, 0.9, 6)
    amp1 = N.new("ShaderNodeMath"); amp1.operation = "MULTIPLY_ADD"; L.new(fo.outputs["Attribute"], amp1.inputs[0])
    amp1.inputs[1].default_value = WAVE_WHITE; amp1.inputs[2].default_value = WAVE_CALM
    a = N.new("ShaderNodeMath"); a.operation = "MULTIPLY"; L.new(swell, a.inputs[0]); L.new(amp1.outputs[0], a.inputs[1])
    amp2 = N.new("ShaderNodeMath"); amp2.operation = "MULTIPLY_ADD"; L.new(fo.outputs["Attribute"], amp2.inputs[0])
    amp2.inputs[1].default_value = WAVE_WHITE * 0.6; amp2.inputs[2].default_value = WAVE_CALM * 0.5
    b_ = N.new("ShaderNodeMath"); b_.operation = "MULTIPLY"; L.new(chop, b_.inputs[0]); L.new(amp2.outputs[0], b_.inputs[1])
    h = N.new("ShaderNodeMath"); h.operation = "ADD"; L.new(a.outputs[0], h.inputs[0]); L.new(b_.outputs[0], h.inputs[1])
    off = N.new("ShaderNodeCombineXYZ"); L.new(h.outputs[0], off.inputs["Z"])
    sp = N.new("GeometryNodeSetPosition"); L.new(sd.outputs[0], sp.inputs["Geometry"]); L.new(off.outputs[0], sp.inputs["Offset"])
    sm = N.new("GeometryNodeSetShadeSmooth"); L.new(sp.outputs[0], sm.inputs["Geometry"]); L.new(sm.outputs[0], go.inputs[0])
    ob.modifiers.new("waves", "NODES").node_group = ng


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
    mr0 = N.new("ShaderNodeMath"); mr0.operation = "MULTIPLY"; L.new(sm2.outputs[0], mr0.inputs[0]); mr0.inputs[1].default_value = 0.9   # aerated: never solid
    # foam lace: the drifting net of foam on moving water (Voronoi cell edges, stretched along the flow), thick under the
    # falls and the steps (trail), a thin scatter everywhere else; broken into patches by a big noise
    tr_ = N.new("ShaderNodeAttribute"); tr_.attribute_name = "trail"
    lm = N.new("ShaderNodeMapping"); lm.inputs["Scale"].default_value = (2.6, 0.9, 2.6); L.new(tc.outputs["Object"], lm.inputs["Vector"])
    lw = N.new("ShaderNodeTexNoise"); lw.inputs["Scale"].default_value = 1.5; lw.inputs["Detail"].default_value = 3; L.new(lm.outputs[0], lw.inputs["Vector"])
    lwm = N.new("ShaderNodeVectorMath"); lwm.operation = "MULTIPLY_ADD"; L.new(lw.outputs["Color"], lwm.inputs[0]); lwm.inputs[1].default_value = (0.5, 0.5, 0.5)
    L.new(lm.outputs[0], lwm.inputs[2])                                      # warped: the cells drawn out and bent, not a grid
    vo = N.new("ShaderNodeTexVoronoi"); vo.feature = "DISTANCE_TO_EDGE"; vo.inputs["Scale"].default_value = 1.0; vo.inputs["Randomness"].default_value = 1.0; L.new(lwm.outputs[0], vo.inputs["Vector"])
    ln = N.new("ShaderNodeMapRange"); ln.inputs[1].default_value = 0.0; ln.inputs[2].default_value = 0.07; ln.inputs[3].default_value = 1.0; ln.inputs[4].default_value = 0.0
    L.new(vo.outputs["Distance"], ln.inputs[0])
    cov = N.new("ShaderNodeMath"); cov.operation = "MULTIPLY_ADD"; L.new(tr_.outputs["Fac"], cov.inputs[0]); cov.inputs[1].default_value = 0.85; cov.inputs[2].default_value = LACE
    pn = noise(0.25, 0.4, 2)
    pm = N.new("ShaderNodeMapRange"); pm.interpolation_type = "SMOOTHSTEP"; pm.inputs[1].default_value = 0.42; pm.inputs[2].default_value = 0.62
    L.new(pn.outputs["Fac"], pm.inputs[0])
    c2 = N.new("ShaderNodeMath"); c2.operation = "MAXIMUM"; L.new(pm.outputs[0], c2.inputs[0]); L.new(tr_.outputs["Fac"], c2.inputs[1])
    fr = noise(1.1, 0.5, 4)                                        # the lines torn into fragments (a whole net read as tiles)
    frm = N.new("ShaderNodeMapRange"); frm.interpolation_type = "SMOOTHSTEP"; frm.inputs[1].default_value = 0.42; frm.inputs[2].default_value = 0.56
    L.new(fr.outputs["Fac"], frm.inputs[0])
    lnf = N.new("ShaderNodeMath"); lnf.operation = "MULTIPLY"; L.new(ln.outputs[0], lnf.inputs[0]); L.new(frm.outputs[0], lnf.inputs[1])
    lace = N.new("ShaderNodeMath"); lace.operation = "MULTIPLY"; lace.use_clamp = True; L.new(lnf.outputs[0], lace.inputs[0]); L.new(cov.outputs[0], lace.inputs[1])
    lace2 = N.new("ShaderNodeMath"); lace2.operation = "MULTIPLY"; L.new(lace.outputs[0], lace2.inputs[0]); L.new(c2.outputs[0], lace2.inputs[1])
    mr = N.new("ShaderNodeMath"); mr.operation = "MAXIMUM"; L.new(mr0.outputs[0], mr.inputs[0]); L.new(lace2.outputs[0], mr.inputs[1])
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
    rk = cascade_rocks(ob, np.random.default_rng(11)); rr = reach_rocks(ob, np.random.default_rng(12))
    foam_attr(ob, np.concatenate([rk, rr]) if len(rr) else rk)
    bed_stones(ob, np.random.default_rng(13))
    ob.data.materials.clear(); ob.data.materials.append(material())
    waves(ob)
    so = ob.modifiers.new("body", "SOLIDIFY"); so.thickness = 9.0; so.offset = -1.0; so.use_even_offset = False
    so.use_rim = True; so.use_rim_only = False
    sc.cycles.volume_bounces = max(sc.cycles.volume_bounces, 2)
    sc.cycles.transmission_bounces = max(sc.cycles.transmission_bounces, 12)
    sc.cycles.max_bounces = max(sc.cycles.max_bounces, 16)
