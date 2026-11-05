"""The approach road, element 3 (Roman 2026-11-04: "the asphalt, still that exact same view ... match that same color of
pavement, the same texture, and then we'll put the debris as well").

v4: dark neutral grey asphalt with a coarse aggregate (granite chips in bitumen, small pores), the road itself clean;
swept debris in a 20-30 cm band along each wall foot (reddish-brown spruce needles, small brown leaf bits, grit),
thinning out onto the road. What v005 got wrong (HANDOFF_ENTRANCE): smooth pale grey (0.55 vs v4's 0.31), no aggregate,
no darker edges, no debris.

  surface(coll, x0, x1, yc, w)       the asphalt: one generated photo (maps/asphalt, ~15 cm a tile) at two scales and angles
                                     blended by noise (no visible repeat), broad tone drift, darker grimy edges by the walls
  debris(rng, coll, x0, x1, y_wall, side)  needles + leaf litter + twigs + grit crumbs, dense at the wall foot (falling off
                                     over ~15 cm), sparse across the road
"""
import math
from pathlib import Path

import bmesh
import bpy
import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
BIRCH = ROOT / "plants" / "maps" / "birch"
import os
SRC = os.environ.get("ROAD_SRC", "gen")    # gen = our generated photo; or a Poly Haven CC0 scan for comparison (Roman: "a free
                                            # material might be best for asphalt to compare at the least"): asphalt_01, asphalt_track
PH = {"asphalt_01": 2.08, "asphalt_track": 2.0}   # their real-world tile sizes (m)
TONE = float(os.environ.get("ROAD_TONE", {"gen": 0.3}.get(SRC, 1.0)))   # albedo multiplier, ours only (v034 1.0: 0.64; v035 0.38: sunlit 0.53 vs v4's sunlit 0.45)


def asphalt_mat(edge_y=()):
    m = bpy.data.materials.new("asphalt"); m.use_nodes = True
    N, L = m.node_tree.nodes, m.node_tree.links; b = N["Principled BSDF"]
    gm = N.new("ShaderNodeNewGeometry")

    def tex(fn, scale, rot, nc=False):
        mp = N.new("ShaderNodeMapping"); mp.inputs["Scale"].default_value = (1 / scale, 1 / scale, 1); mp.inputs["Rotation"].default_value = (0, 0, rot)
        L.new(gm.outputs["Position"], mp.inputs["Vector"])
        t = N.new("ShaderNodeTexImage"); t.image = bpy.data.images.load(fn if fn.startswith("/") else str(HERE / "maps" / fn), check_existing=True)
        if nc:
            t.image.colorspace_settings.name = "Non-Color"
        L.new(mp.outputs[0], t.inputs["Vector"]); return t.outputs["Color"]

    def noise(scale, detail=4):
        n_ = N.new("ShaderNodeTexNoise"); n_.inputs["Scale"].default_value = scale; n_.inputs["Detail"].default_value = detail
        L.new(gm.outputs["Position"], n_.inputs["Vector"]); return n_.outputs["Fac"]

    def mrange(x, a, b_, c, d):
        n_ = N.new("ShaderNodeMapRange"); L.new(x, n_.inputs[0]); n_.inputs[1].default_value, n_.inputs[2].default_value = a, b_
        n_.inputs[3].default_value, n_.inputs[4].default_value = c, d; return n_.outputs[0]

    def mix(fac, a, b_, blend="MIX", dtype="RGBA"):
        n_ = N.new("ShaderNodeMix"); n_.data_type = dtype; n_.blend_type = blend
        for k_, x_ in (("Factor", fac), ("A", a), ("B", b_)):
            if isinstance(x_, (int, float)):
                n_.inputs[k_].default_value = x_
            elif isinstance(x_, tuple):
                n_.inputs[k_].default_value = (*x_, 1)
            else:
                L.new(x_, n_.inputs[k_])
        return n_.outputs["Result"]

    blend = mrange(noise(0.6), 0.4, 0.6, 0.0, 1.0)                                   # two scales, so no tile repeats
    nmap = None
    if SRC == "gen":                                  # (v034 0.16 / 0.23 m tiles: the chips too fine to read from the road)
        c = mix(blend, tex("asphalt_col.jpg", 0.3, 0.0), tex("asphalt_col.jpg", 0.42, 0.7))
        h = mix(blend, tex("asphalt_h.png", 0.3, 0.0, True), tex("asphalt_h.png", 0.42, 0.7, True), dtype="FLOAT")
    else:
        d_ = Path.home() / ".cache" / "the_gym" / "textures" / "polyhaven" / SRC; sz = PH[SRC]
        c = mix(blend, tex(str(d_ / "diff.jpg"), sz, 0.0), tex(str(d_ / "diff.jpg"), sz * 1.37, 0.7))
        h = mix(blend, tex(str(d_ / "disp.jpg"), sz, 0.0, True), tex(str(d_ / "disp.jpg"), sz * 1.37, 0.7, True), dtype="FLOAT")
        nmap = N.new("ShaderNodeNormalMap"); L.new(tex(str(d_ / "nor_gl.jpg"), sz, 0.0, True), nmap.inputs["Color"])
    c = mix(1.0, c, (TONE,) * 3, "MULTIPLY")
    c = mix(mrange(noise(0.25, 3), 0.3, 0.7, 0.0, 1.0), c, (0.82, 0.82, 0.8), "MULTIPLY")        # broad tone drift
    if edge_y:                                                                        # grimy, dusty edges by the walls
        sep = N.new("ShaderNodeSeparateXYZ"); L.new(gm.outputs["Position"], sep.inputs[0])
        e = None
        for y_ in edge_y:
            d = N.new("ShaderNodeMath"); d.operation = "SUBTRACT"; L.new(sep.outputs["Y"], d.inputs[0]); d.inputs[1].default_value = y_
            a_ = N.new("ShaderNodeMath"); a_.operation = "ABSOLUTE"; L.new(d.outputs[0], a_.inputs[0])
            e = a_.outputs[0] if e is None else _min(N, L, e, a_.outputs[0])
        band = N.new("ShaderNodeMath"); band.operation = "MULTIPLY"
        L.new(mrange(e, 0.0, 0.45, 1.0, 0.0), band.inputs[0]); L.new(mrange(noise(3.0, 6), 0.3, 0.65, 0.3, 1.0), band.inputs[1])
        c = mix(band.outputs[0], c, (0.075, 0.062, 0.045))
    L.new(c, b.inputs["Base Color"]); b.inputs["Roughness"].default_value = 0.82; b.inputs["Specular IOR Level"].default_value = 0.3
    bp = N.new("ShaderNodeBump"); bp.inputs["Strength"].default_value = 0.55 if nmap is None else 0.25; bp.inputs["Distance"].default_value = 0.004
    L.new(h, bp.inputs["Height"]); L.new(bp.outputs[0], b.inputs["Normal"])
    if nmap is not None:
        L.new(nmap.outputs[0], bp.inputs["Normal"])
    return m


def _min(N, L, a, b):
    n_ = N.new("ShaderNodeMath"); n_.operation = "MINIMUM"; L.new(a, n_.inputs[0]); L.new(b, n_.inputs[1]); return n_.outputs[0]


def bk_material():
    """ROAD_SRC=bk:<id8>: a free BlenderKit material as BlenderKit ships it (fetch_blenderkit.py), untouched."""
    import json
    bid = SRC[3:]; f = Path.home() / ".cache" / "the_gym" / "blenderkit" / bid / "material.blend"
    with bpy.data.libraries.load(str(f)) as (src, dst):
        dst.materials = list(src.materials)[:1]
    man = json.loads((ROOT / "assets" / "manifest.json").read_text())
    size = next(a_ for a_ in man["blenderkit"] if a_["id"].startswith(bid))["size_m"] or 1.0
    m = dst.materials[0]; boost = float(os.environ.get("ROAD_BOOST", 0))
    if boost:                                            # more relief + colour contrast, so the grain reads from the road
        N, L = m.node_tree.nodes, m.node_tree.links
        for n_ in N:
            if n_.bl_idname in ("ShaderNodeNormalMap", "ShaderNodeBump"):
                n_.inputs["Strength"].default_value *= 1 + boost
        bsdf = next(n_ for n_ in N if n_.bl_idname == "ShaderNodeBsdfPrincipled"); lk = bsdf.inputs["Base Color"].links
        if lk:
            bc_ = N.new("ShaderNodeBrightContrast"); bc_.inputs["Contrast"].default_value = 0.35 * boost
            L.new(lk[0].from_socket, bc_.inputs["Color"]); L.new(bc_.outputs[0], bsdf.inputs["Base Color"])
    if os.environ.get("ROAD_SPOTS") == "1":
        _spots(m)
    return m, size


def _spots(m):
    """Roman on x5: "some of the blacker spots too ... to break it up, give it that asphalt feel": near-black specks (dark
    chips, bitumen-rich pores), broad darker mottling, and the odd black tar splotch (smoother, a little glossy)."""
    N, L = m.node_tree.nodes, m.node_tree.links
    bsdf = next(n_ for n_ in N if n_.bl_idname == "ShaderNodeBsdfPrincipled")
    gm = N.new("ShaderNodeNewGeometry")

    def mrange(x, a, b_, c, d):
        n_ = N.new("ShaderNodeMapRange"); L.new(x, n_.inputs[0]); n_.inputs[1].default_value, n_.inputs[2].default_value = a, b_
        n_.inputs[3].default_value, n_.inputs[4].default_value = c, d; return n_.outputs[0]

    def noise(scale, detail=4, rough=0.5):
        n_ = N.new("ShaderNodeTexNoise"); n_.inputs["Scale"].default_value = scale; n_.inputs["Detail"].default_value = detail
        n_.inputs["Roughness"].default_value = rough; L.new(gm.outputs["Position"], n_.inputs["Vector"]); return n_.outputs["Fac"]

    def mul(a, b_):
        n_ = N.new("ShaderNodeMath"); n_.operation = "MULTIPLY"; L.new(a, n_.inputs[0]); L.new(b_, n_.inputs[1]); return n_.outputs[0]
    vo = N.new("ShaderNodeTexVoronoi"); vo.inputs["Scale"].default_value = 16.0   # (v006 45: ~3 mm specks, sub-pixel from the road); vo.inputs["Randomness"].default_value = 1.0
    L.new(gm.outputs["Position"], vo.inputs["Vector"])
    speck = mul(mrange(vo.outputs["Distance"], 0.1, 0.2, 1.0, 0.0), mrange(noise(12.0, 2), 0.5, 0.62, 0.0, 1.0))   # small dark specks, some cells
    mottle = mrange(noise(1.2, 5, 0.6), 0.42, 0.62, 0.0, 1.0)                                                       # broad darker patches
    tar = mrange(noise(0.35, 8, 0.7), 0.66, 0.7, 0.0, 1.0)                                                          # rare black splotches, crisp edges
    lk = bsdf.inputs["Base Color"].links; src = lk[0].from_socket if lk else None
    c = src
    warm = N.new("ShaderNodeValue"); warm.outputs[0].default_value = 1.0
    for fac, col in ((warm.outputs[0], (2.6, 2.45, 2.2)), (mottle, (0.75, 0.75, 0.73)), (speck, (0.2, 0.2, 0.19)), (tar, (0.18, 0.18, 0.17))):   # (v006 read blue: warmed)
        mx = N.new("ShaderNodeMix"); mx.data_type = "RGBA"; mx.blend_type = "MULTIPLY"; L.new(fac, mx.inputs["Factor"])
        if c is None:
            mx.inputs["A"].default_value = bsdf.inputs["Base Color"].default_value
        else:
            L.new(c, mx.inputs["A"])
        mx.inputs["B"].default_value = (*col, 1); c = mx.outputs["Result"]
    L.new(c, bsdf.inputs["Base Color"])
    # matte it (v006-8: the colour layers did nothing: at the road's grazing view the shipped specular map mirrored the pale
    # sky, so the road read sky-blue whatever its colour; v4's asphalt is matte)
    sl = bsdf.inputs["Specular IOR Level"].links
    if sl:
        sm = N.new("ShaderNodeMath"); sm.operation = "MULTIPLY"; sm.inputs[1].default_value = 0.35
        L.new(sl[0].from_socket, sm.inputs[0]); L.new(sm.outputs[0], bsdf.inputs["Specular IOR Level"])
    rl0 = bsdf.inputs["Roughness"].links
    if rl0:
        rm = N.new("ShaderNodeMath"); rm.operation = "MAXIMUM"; rm.inputs[1].default_value = 0.75
        L.new(rl0[0].from_socket, rm.inputs[0]); L.new(rm.outputs[0], bsdf.inputs["Roughness"])
    rl = bsdf.inputs["Roughness"].links                                                                              # the tar a little glossier
    rr = N.new("ShaderNodeMix"); rr.data_type = "FLOAT"; L.new(tar, rr.inputs["Factor"]); rr.inputs["B"].default_value = 0.45
    if rl:
        L.new(rl[0].from_socket, rr.inputs["A"])
    else:
        rr.inputs["A"].default_value = bsdf.inputs["Roughness"].default_value
    L.new(rr.outputs["Result"], bsdf.inputs["Roughness"])


def surface(coll, x0, x1, yc, w, edge_y=()):
    bm = bmesh.new(); uv = bm.loops.layers.uv.new("UVMap")
    mat, size = bk_material() if SRC.startswith("bk:") else (asphalt_mat(edge_y), 1.0)
    size *= float(os.environ.get("ROAD_SCALE", 1.0))       # (Roman on v037: "if it was scaled up a little so you could see the texture more")
    vs = [bm.verts.new(v) for v in ((x0, yc - w / 2, 0), (x1, yc - w / 2, 0), (x1, yc + w / 2, 0), (x0, yc + w / 2, 0))]
    f = bm.faces.new(vs)
    for lp in f.loops:                                   # UVs in tiles of the material's real-world size (as BlenderKit maps it)
        lp[uv].uv = (lp.vert.co.x / size, lp.vert.co.y / size)
    me = bpy.data.meshes.new("asphalt"); bm.to_mesh(me); bm.free()
    me.materials.append(mat); o = bpy.data.objects.new("asphalt", me); coll.objects.link(o)
    return o


def _col_mat():
    import moss as _m
    return _m.mat()                                   # (reads the per-curve / per-face "col" attribute)


def _leaf_mat():
    m = bpy.data.materials.get("litter_leaf")
    if m:
        return m
    m = bpy.data.materials.new("litter_leaf"); m.use_nodes = True
    N, L = m.node_tree.nodes, m.node_tree.links; b = N["Principled BSDF"]; out = N["Material Output"]
    at = N.new("ShaderNodeAttribute"); at.attribute_name = "col"; at.attribute_type = "GEOMETRY"
    ix = N.new("ShaderNodeAttribute"); ix.attribute_name = "card"; ix.attribute_type = "GEOMETRY"
    uv = N.new("ShaderNodeUVMap")
    # five birch cards side by side in one row of UV space: u in [card, card + 1) / 5
    prev = None
    for k in range(5):
        t = N.new("ShaderNodeTexImage"); t.image = bpy.data.images.load(str(BIRCH / f"leaf{k + 1}_col.png"), check_existing=True)
        sub = N.new("ShaderNodeVectorMath"); sub.operation = "MULTIPLY_ADD"; L.new(uv.outputs["UV"], sub.inputs[0])
        sub.inputs[1].default_value = (5, 1, 1); sub.inputs[2].default_value = (-k, 0, 0); L.new(sub.outputs[0], t.inputs["Vector"])
        cmp_ = N.new("ShaderNodeMath"); cmp_.operation = "COMPARE"; L.new(ix.outputs["Fac"], cmp_.inputs[0]); cmp_.inputs[1].default_value = k; cmp_.inputs[2].default_value = 0.5
        if prev is None:
            prev = (t.outputs["Color"], t.outputs["Alpha"])
            continue
        mc = N.new("ShaderNodeMix"); mc.data_type = "RGBA"; L.new(cmp_.outputs[0], mc.inputs["Factor"]); L.new(prev[0], mc.inputs["A"]); L.new(t.outputs["Color"], mc.inputs["B"])
        ma = N.new("ShaderNodeMix"); ma.data_type = "FLOAT"; L.new(cmp_.outputs[0], ma.inputs["Factor"]); L.new(prev[1], ma.inputs["A"]); L.new(t.outputs["Alpha"], ma.inputs["B"])
        prev = (mc.outputs["Result"], ma.outputs["Result"])
    bw = N.new("ShaderNodeRGBToBW"); L.new(prev[0], bw.inputs[0])                       # keep the veins, recolour dead
    k2 = N.new("ShaderNodeMath"); k2.operation = "MULTIPLY"; L.new(bw.outputs[0], k2.inputs[0]); k2.inputs[1].default_value = 2.6
    cm = N.new("ShaderNodeMix"); cm.data_type = "RGBA"; cm.blend_type = "MULTIPLY"; cm.inputs["Factor"].default_value = 1
    L.new(at.outputs["Color"], cm.inputs["A"]); L.new(k2.outputs[0], cm.inputs["B"])
    L.new(cm.outputs["Result"], b.inputs["Base Color"]); b.inputs["Roughness"].default_value = 0.7; b.inputs["Specular IOR Level"].default_value = 0.25
    tp = N.new("ShaderNodeBsdfTransparent"); mx2 = N.new("ShaderNodeMixShader")
    L.new(prev[1], mx2.inputs[0]); L.new(tp.outputs[0], mx2.inputs[1]); L.new(b.outputs[0], mx2.inputs[2]); L.new(mx2.outputs[0], out.inputs["Surface"])
    return m


def _dist(rng, n, x0, x1, y_wall, side, decay):
    """n points: x uniform, distance from the wall foot exponential (dense against it)."""
    d = rng.exponential(decay, n) + 0.005
    return np.column_stack([rng.uniform(x0, x1, n), y_wall - side * d, np.zeros(n)]), d


def debris(rng, coll, x0, x1, y_wall, side, road_w):
    """`y_wall`: the wall foot line; the road lies on the -side of it."""
    Lm = x1 - x0
    # needles: 1.2-2 cm, mostly reddish-brown, some greyed; ~1500 / m2 at the foot, ~15 cm fall-off; + sparse on the road
    Pn, _ = _dist(rng, int(Lm * 260), x0, x1, y_wall, side, 0.15)
    Pr = np.column_stack([rng.uniform(x0, x1, int(Lm * road_w * 6)), y_wall - side * rng.uniform(0, road_w, int(Lm * road_w * 6)), np.zeros(int(Lm * road_w * 6))])
    P = np.concatenate([Pn, Pr]); m = len(P)
    a = rng.uniform(0, 2 * math.pi, m); ln = rng.uniform(0.012, 0.02, m)
    d = np.column_stack([np.cos(a), np.sin(a), np.zeros(m)]) * ln[:, None]
    bend = np.column_stack([-np.sin(a), np.cos(a), np.zeros(m)]) * (ln * rng.normal(0, 0.08, m))[:, None]
    z = np.array([0, 0, 0.0008])
    pos = np.stack([P - d / 2 + z, P + bend + z + np.array([0, 0, 0.0004]), P + d / 2 + z], 1).astype(np.float32)
    cv = bpy.data.hair_curves.new(f"road_needles_{side}"); cv.add_curves([3] * m); cv.position_data.foreach_set("vector", pos.ravel())
    ra = cv.attributes.get("radius") or cv.attributes.new("radius", "FLOAT", "POINT"); ra.data.foreach_set("value", np.full(3 * m, 0.0006, np.float32))
    pal = np.array([[0.3, 0.13, 0.05], [0.24, 0.1, 0.04], [0.36, 0.2, 0.08], [0.2, 0.17, 0.13]]); k = rng.choice(4, m, p=[0.35, 0.3, 0.2, 0.15])
    col = pal[k] * rng.uniform(0.75, 1.25, (m, 1))
    ca = cv.attributes.new("col", "FLOAT_COLOR", "CURVE"); ca.data.foreach_set("color", np.concatenate([col, np.ones((m, 1))], 1).astype(np.float32).ravel())
    cv.materials.append(_col_mat()); o = bpy.data.objects.new(cv.name, cv); coll.objects.link(o)
    # twigs: 3-12 cm, a few kinks, dark grey-brown
    Pt, _ = _dist(rng, int(Lm * 4), x0, x1, y_wall, side, 0.2); nt = len(Pt); seg = 4
    a = rng.uniform(0, 2 * math.pi, nt); ln = rng.uniform(0.03, 0.12, nt)
    T = np.zeros((nt, seg + 1, 3), np.float32)
    for i in range(nt):
        dd = np.array([math.cos(a[i]), math.sin(a[i]), 0]); p = Pt[i] - dd * ln[i] / 2
        for j in range(seg + 1):
            T[i, j] = p + np.array([0, 0, 0.0015]); ang = a[i] + rng.normal(0, 0.35); p = p + np.array([math.cos(ang), math.sin(ang), 0]) * ln[i] / seg
    cv = bpy.data.hair_curves.new(f"road_twigs_{side}"); cv.add_curves([seg + 1] * nt); cv.position_data.foreach_set("vector", T.ravel())
    ra = cv.attributes.get("radius") or cv.attributes.new("radius", "FLOAT", "POINT")
    ra.data.foreach_set("value", np.repeat(rng.uniform(0.0008, 0.0016, nt), seg + 1).astype(np.float32))
    col = np.array([0.09, 0.07, 0.05]) * rng.uniform(0.7, 1.5, (nt, 1))
    ca = cv.attributes.new("col", "FLOAT_COLOR", "CURVE"); ca.data.foreach_set("color", np.concatenate([col, np.ones((nt, 1))], 1).astype(np.float32).ravel())
    cv.materials.append(_col_mat()); o = bpy.data.objects.new(cv.name, cv); coll.objects.link(o)
    # leaf litter: birch leaves 1.5-3.5 cm (some torn smaller), browned, lying a little curled
    Pl, _ = _dist(rng, int(Lm * 22), x0, x1, y_wall, side, 0.16)
    Pl = np.concatenate([Pl, np.column_stack([rng.uniform(x0, x1, int(Lm * road_w * 0.8)), y_wall - side * rng.uniform(0, road_w, int(Lm * road_w * 0.8)), np.zeros(int(Lm * road_w * 0.8))])])
    nl = len(Pl); bm = bmesh.new(); uvl = bm.loops.layers.uv.new("UVMap")
    ccol = []; cards = []
    leafc = np.array([[0.42, 0.26, 0.08], [0.32, 0.17, 0.06], [0.5, 0.36, 0.12], [0.24, 0.13, 0.05], [0.36, 0.3, 0.12]])
    for i in range(nl):
        k = int(rng.integers(0, 5)); s_ = rng.uniform(0.015, 0.035) * (0.5 if rng.random() < 0.3 else 1); asp = 0.75
        a = rng.uniform(0, 2 * math.pi); u = np.array([math.cos(a), math.sin(a), 0]); v = np.array([-math.sin(a), math.cos(a), 0])
        curl = rng.uniform(0, 0.08) * s_   # (v041 0.25: edges up in the air)
        q = [Pl[i] + (uu - 0.5) * s_ * asp * u + vv * s_ * v + np.array([0, 0, 0.0004 + curl * abs(uu - 0.5) * 2]) for uu, vv in ((0, 0), (1, 0), (1, 1), (0, 1))]
        f = bm.faces.new([bm.verts.new(p_) for p_ in q])
        for lp, (uu, vv) in zip(f.loops, ((0, 0), (1, 0), (1, 1), (0, 1))):
            lp[uvl].uv = ((k + uu) / 5, vv)
        ccol.append(leafc[rng.integers(0, 5)] * rng.uniform(0.7, 1.2)); cards.append(k)
    me = bpy.data.meshes.new(f"road_leaves_{side}"); bm.to_mesh(me); bm.free()
    ca = me.attributes.new("col", "FLOAT_COLOR", "FACE"); ca.data.foreach_set("color", np.concatenate([np.array(ccol), np.ones((nl, 1))], 1).astype(np.float32).ravel())
    cd = me.attributes.new("card", "FLOAT", "FACE"); cd.data.foreach_set("value", np.array(cards, np.float32))
    me.materials.append(_leaf_mat()); o = bpy.data.objects.new(me.name, me); coll.objects.link(o)
    # grit + soil crumbs: tiny dark flakes, densest right at the foot
    Pg, _ = _dist(rng, int(Lm * 400), x0, x1, y_wall, side, 0.08); ng = len(Pg)
    sz = rng.uniform(0.0015, 0.005, ng); th = rng.uniform(0, 2 * math.pi, ng)
    V = np.stack([Pg + np.column_stack([np.cos(th + j * 2.1), np.sin(th + j * 2.1), np.full(ng, 0.15)]) * sz[:, None] + np.array([0, 0, 0.0005]) for j in range(3)], 1).reshape(-1, 3)
    me = bpy.data.meshes.new(f"road_grit_{side}"); me.from_pydata(V.tolist(), [], [(3 * i, 3 * i + 1, 3 * i + 2) for i in range(ng)])
    gc = np.where(rng.random((ng, 1)) < 0.6, np.array([0.06, 0.045, 0.03]), np.array([0.2, 0.19, 0.17])) * rng.uniform(0.7, 1.3, (ng, 1))
    ca = me.attributes.new("col", "FLOAT_COLOR", "FACE"); ca.data.foreach_set("color", np.concatenate([gc, np.ones((ng, 1))], 1).astype(np.float32).ravel())
    me.materials.append(_col_mat()); o = bpy.data.objects.new(me.name, me); coll.objects.link(o)
    print("road debris", side, "needles", m, "twigs", nt, "leaves", nl, "grit", ng, flush=True)


# --- sweepings (Roman on v041: "a few more debris things on the sides of different sizes, like some sticks and bigger leaves,
# a little bit of smaller leaves, even some of those green leaves, like from the fern and some of the grass ... as if it kind
# of fell down ... some little stones on the side that are like those little asphalt chunks ... spread around a little bit
# too ... if you're sweeping it ... it would sort of pile up on those sides")

def _stone_mat():
    m = bpy.data.materials.get("road_chunk")
    if m:
        return m
    m = bpy.data.materials.new("road_chunk"); m.use_nodes = True
    N, L = m.node_tree.nodes, m.node_tree.links; b = N["Principled BSDF"]
    at = N.new("ShaderNodeAttribute"); at.attribute_name = "col"; at.attribute_type = "GEOMETRY"
    ns = N.new("ShaderNodeTexNoise"); ns.inputs["Scale"].default_value = 900; ns.inputs["Detail"].default_value = 4   # the chips in a broken chunk
    mr = N.new("ShaderNodeMapRange"); L.new(ns.outputs["Fac"], mr.inputs[0]); mr.inputs[1].default_value, mr.inputs[2].default_value = 0.45, 0.65
    mr.inputs[3].default_value, mr.inputs[4].default_value = 0.6, 1.6
    mx = N.new("ShaderNodeMix"); mx.data_type = "RGBA"; mx.blend_type = "MULTIPLY"; mx.inputs["Factor"].default_value = 1
    L.new(at.outputs["Color"], mx.inputs["A"]); L.new(mr.outputs[0], mx.inputs["B"]); L.new(mx.outputs["Result"], b.inputs["Base Color"])
    b.inputs["Roughness"].default_value = 0.85; b.inputs["Specular IOR Level"].default_value = 0.25
    bp = N.new("ShaderNodeBump"); bp.inputs["Strength"].default_value = 0.5; bp.inputs["Distance"].default_value = 0.001
    L.new(ns.outputs["Fac"], bp.inputs["Height"]); L.new(bp.outputs[0], b.inputs["Normal"])
    return m


def _swept(rng, n, x0, x1, y_wall, side, decay, seed):
    """n points swept against the wall foot: in drifts along it (where a broom left a heap, deeper and reaching further
    out), thin between them."""
    import moss as _m
    xs = rng.uniform(x0, x1, n * 5)
    w = np.clip((_m.fbm(np.column_stack([xs, np.full(len(xs), y_wall), np.full(len(xs), seed)]), 1.6, 3, seed) - 0.38) / 0.25, 0.03, 1) ** 2   # (v013 0.3/0.35, ^1.5: an even sprinkle, no heaps)
    keep = rng.random(len(xs)) < w; xs, w = xs[keep][:n], w[keep][:n]; m = len(xs)
    d = rng.exponential(decay * (0.5 + 1.3 * w)) + 0.004
    return np.column_stack([xs, y_wall - side * d, np.zeros(m)]), w


def _sticks(rng, coll, P, name, ln=(0.1, 0.45), rad=(0.003, 0.009)):
    n = len(P); seg = 6; T, R, C = [], [], []
    bark = np.array([[0.13, 0.1, 0.07], [0.2, 0.17, 0.13], [0.09, 0.07, 0.05], [0.26, 0.25, 0.22]])
    for i in range(n):
        L_ = rng.uniform(*ln) * (0.5 if rng.random() < 0.4 else 1); r = rng.uniform(*rad) * (L_ / ln[1]) ** 0.5 + 0.0012
        a = rng.uniform(0, 2 * math.pi); p = P[i] - np.array([math.cos(a), math.sin(a), 0]) * L_ / 2
        c = bark[rng.choice(4, p=[0.35, 0.3, 0.2, 0.15])] * rng.uniform(0.75, 1.3)
        branches = [(p, a, L_, r)]
        if rng.random() < 0.35:                                         # a side twig off it
            branches.append((None, a + rng.choice((-1, 1)) * rng.uniform(0.4, 0.9), L_ * rng.uniform(0.25, 0.45), r * 0.55))
        for b in branches:
            q, ang, l_, rr = b
            if q is None:
                q = T[-1][int(seg * rng.uniform(0.3, 0.7))].copy()
            pts = []
            for j in range(seg + 1):
                pts.append(q + np.array([0, 0, rr * 0.9])); ang += rng.normal(0, 0.18); q = q + np.array([math.cos(ang), math.sin(ang), 0]) * l_ / seg
            T.append(np.array(pts)); R.append(rr * (1 - 0.45 * np.linspace(0, 1, seg + 1))); C.append(c)
    cv = bpy.data.hair_curves.new(name); cv.add_curves([seg + 1] * len(T)); cv.position_data.foreach_set("vector", np.array(T, np.float32).ravel())
    ra = cv.attributes.get("radius") or cv.attributes.new("radius", "FLOAT", "POINT"); ra.data.foreach_set("value", np.array(R, np.float32).ravel())
    ca = cv.attributes.new("col", "FLOAT_COLOR", "CURVE"); ca.data.foreach_set("color", np.concatenate([np.array(C), np.ones((len(C), 1))], 1).astype(np.float32).ravel())
    cv.materials.append(_col_mat()); o = bpy.data.objects.new(name, cv); coll.objects.link(o)
    return len(T)


def _leaves(rng, coll, P, size, cols, name, lift):
    """Birch-card leaves lying a little curled; `size` (n,) m, `cols` (n, 3), `lift` (n,) m (stacked in a heap)."""
    nl = len(P); bm = bmesh.new(); uvl = bm.loops.layers.uv.new("UVMap"); cards = []
    for i in range(nl):
        k = int(rng.integers(0, 5)); s_ = size[i]; asp = 0.75
        a = rng.uniform(0, 2 * math.pi); u = np.array([math.cos(a), math.sin(a), 0]); v = np.array([-math.sin(a), math.cos(a), 0])
        curl = rng.uniform(0, 0.1) * s_ * (1 if rng.random() < 0.5 else 0)   # (v014 0-0.3 both edges + a tilt + 2 cm heap lift: Roman "almost look like they are sort of floating")
        q = [P[i] + (uu - 0.5) * s_ * asp * u + vv * s_ * v + np.array([0, 0, 0.0004 + lift[i] + curl * uu]) for uu, vv in ((0, 0), (1, 0), (1, 1), (0, 1))]
        f = bm.faces.new([bm.verts.new(p_) for p_ in q])
        for lp, (uu, vv) in zip(f.loops, ((0, 0), (1, 0), (1, 1), (0, 1))):
            lp[uvl].uv = ((k + uu) / 5, vv)
        cards.append(k)
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free()
    ca = me.attributes.new("col", "FLOAT_COLOR", "FACE"); ca.data.foreach_set("color", np.concatenate([cols, np.ones((nl, 1))], 1).astype(np.float32).ravel())
    cd = me.attributes.new("card", "FLOAT", "FACE"); cd.data.foreach_set("value", np.array(cards, np.float32))
    me.materials.append(_leaf_mat()); o = bpy.data.objects.new(name, me); coll.objects.link(o)


def _chunks(rng, coll, P, size, name):
    """Broken bits of asphalt + a few grey gravel stones: lumpy, flattish, sunk a little."""
    n = len(P); bm = bmesh.new(); cols = []
    for i in range(n):
        g = bmesh.ops.create_icosphere(bm, subdivisions=1, radius=1.0)["verts"]
        s = size[i] * np.array([rng.uniform(0.8, 1.3), rng.uniform(0.6, 1.0), rng.uniform(0.35, 0.6)]); yaw = rng.uniform(0, 2 * math.pi)
        cy, sy = math.cos(yaw), math.sin(yaw)
        for v in g:
            c = np.array(v.co) * s * rng.uniform(0.75, 1.15)
            v.co = (P[i][0] + c[0] * cy - c[1] * sy, P[i][1] + c[0] * sy + c[1] * cy, max(c[2] + s[2] * 0.45, 0.0002))
        gravel = rng.random() < 0.25
        cols.append((np.array([0.2, 0.19, 0.17]) if gravel else np.array([0.06, 0.06, 0.058])) * rng.uniform(0.7, 1.35))
    bm.faces.ensure_lookup_table()
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free()
    fc = np.repeat(np.array(cols), 20, 0)                               # icosphere(1): 20 faces each
    ca = me.attributes.new("col", "FLOAT_COLOR", "FACE"); ca.data.foreach_set("color", np.concatenate([fc, np.ones((len(fc), 1))], 1).astype(np.float32).ravel())
    me.materials.append(_stone_mat()); o = bpy.data.objects.new(name, me); coll.objects.link(o)


def _blades(rng, coll, P, name):
    """Fallen grass: blades lying on the road, gently curved, green and straw."""
    n = len(P); seg = 5; t = np.linspace(0, 1, seg + 1)
    a = rng.uniform(0, 2 * math.pi, n); ln = rng.uniform(0.07, 0.26, n); cu = rng.normal(0, 0.5, n)
    ang = a[:, None] + cu[:, None] * t[None, :]
    step = (ln / seg)[:, None]
    dx = np.cumsum(np.concatenate([np.zeros((n, 1)), np.cos(ang[:, :-1]) * step], 1), 1); dy = np.cumsum(np.concatenate([np.zeros((n, 1)), np.sin(ang[:, :-1]) * step], 1), 1)
    pos = np.stack([P[:, 0:1] + dx, P[:, 1:2] + dy, np.full((n, seg + 1), 0.0012) + 0.003 * np.sin(t * math.pi)[None, :] * rng.random((n, 1))], 2)
    cv = bpy.data.hair_curves.new(name); cv.add_curves([seg + 1] * n); cv.position_data.foreach_set("vector", pos.astype(np.float32).ravel())
    ra = cv.attributes.get("radius") or cv.attributes.new("radius", "FLOAT", "POINT"); ra.data.foreach_set("value", np.repeat((0.0014 * (1 - 0.7 * t))[None, :], n, 0).astype(np.float32).ravel())
    green, straw = np.array([0.08, 0.13, 0.035]), np.array([0.36, 0.3, 0.16])
    col = np.where(rng.random((n, 1)) < 0.45, green, straw) * rng.uniform(0.7, 1.25, (n, 1))
    ca = cv.attributes.new("col", "FLOAT_COLOR", "CURVE"); ca.data.foreach_set("color", np.concatenate([col, np.ones((n, 1))], 1).astype(np.float32).ravel())
    cv.materials.append(_col_mat()); o = bpy.data.objects.new(name, cv); coll.objects.link(o)


def _fern_bits(rng, coll, P, name):
    """Snapped-off fern frond tips and pinnae lying flat (the ferns' own cut-out photos)."""
    import sys
    sys.path.insert(0, str(HERE.parent / "ferns")); import fern
    if not fern.MATS:
        fern.load()
    cards = [c for c, _ in fern.SPECIES["male"] + fern.SPECIES["lady"] if c not in ("uncurling", "oldfrond")]
    bm = bmesh.new(); uv = bm.loops.layers.uv.new("UVMap")
    for p in P:
        k = int(rng.integers(0, len(cards))); L_ = rng.uniform(0.05, 0.22)
        fern.frond(bm, uv, k, p + np.array([0, 0, 0.003]), rng.uniform(0, 2 * math.pi), L_, fern.ATLAS[cards[k]]["aspect"],
                   0.0, rng.uniform(-0.15, 0.05), rng.normal(0, 0.3), rng.uniform(0.0, 0.2), droop=0.05, sway=rng.normal(0, 0.4), seg=6)
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free()
    for c in cards:
        me.materials.append(fern.MATS[c])
    o = bpy.data.objects.new(name, me); coll.objects.link(o)


def sweepings(rng, coll, x0, x1, y_wall, side, road_w):
    Lm = x1 - x0; seed = 11 if side > 0 else 23
    # sticks: 10-45 cm, a few with a side twig, in the heaps; a couple out on the road
    Ps, _ = _swept(rng, int(Lm * 3), x0, x1, y_wall, side, 0.12, seed)
    Pso = np.column_stack([rng.uniform(x0, x1, int(Lm * 0.15)), y_wall - side * rng.uniform(0.3, road_w, int(Lm * 0.15)), np.zeros(int(Lm * 0.15))])
    ns = _sticks(rng, coll, np.concatenate([Ps, Pso]), f"sweep_sticks_{side}")
    # leaves: big 4-8 cm, small 0.8-1.8 cm bits, ~15 % still green; stacked in the heaps
    Pb, wb = _swept(rng, int(Lm * 45), x0, x1, y_wall, side, 0.13, seed); Pm, wm = _swept(rng, int(Lm * 150), x0, x1, y_wall, side, 0.1, seed)
    P = np.concatenate([Pb, Pm]); w = np.concatenate([wb, wm]); n = len(P)
    size = np.concatenate([rng.uniform(0.04, 0.08, len(Pb)), rng.uniform(0.008, 0.018, len(Pm))])
    brown = np.array([[0.42, 0.26, 0.08], [0.32, 0.17, 0.06], [0.5, 0.36, 0.12], [0.24, 0.13, 0.05], [0.2, 0.15, 0.1]])
    cols = brown[rng.integers(0, 5, n)] * rng.uniform(0.35, 0.65, (n, 1))   # (v013 x0.7-1.2: bright orange confetti; v4's are dull)
    g = rng.random(n) < 0.15; cols[g] = np.array([0.12, 0.2, 0.04]) * rng.uniform(0.45, 0.8, (g.sum(), 1))
    _leaves(rng, coll, P, size, cols, f"sweep_leaves_{side}", rng.uniform(0, 0.003, n) * w)
    # green fall: snapped fern bits + grass blades
    _fern_bits(rng, coll, _swept(rng, int(Lm * 3), x0, x1, y_wall, side, 0.12, seed)[0], f"sweep_fern_{side}")
    _blades(rng, coll, _swept(rng, int(Lm * 80), x0, x1, y_wall, side, 0.12, seed)[0], f"sweep_grass_{side}")
    # asphalt chunks + gravel: 0.5-2.5 cm in the heaps, 2-4 cm a few, 3-10 mm spread across the road
    Pc, _ = _swept(rng, int(Lm * 160), x0, x1, y_wall, side, 0.09, seed); Pc2, _ = _swept(rng, int(Lm * 8), x0, x1, y_wall, side, 0.15, seed)
    nr = int(Lm * road_w * 2.5); Pr = np.column_stack([rng.uniform(x0, x1, nr), y_wall - side * rng.uniform(0, road_w, nr), np.zeros(nr)])
    _chunks(rng, coll, np.concatenate([Pc, Pc2, Pr]), np.concatenate([rng.uniform(0.005, 0.025, len(Pc)) / 2, rng.uniform(0.02, 0.04, len(Pc2)) / 2,
                                                                        rng.uniform(0.003, 0.01, nr) / 2]), f"sweep_chunks_{side}")
    print("sweepings", side, "sticks", ns, "leaves", n, "chunks", len(Pc) + len(Pc2) + nr, flush=True)
