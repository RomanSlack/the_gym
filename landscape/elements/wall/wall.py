"""The dry-stone road walls, element 2 (Roman 2026-11-04: "with this same view lets work on the stones").

v4 (landscape/imagegen/entrance_v1/v4grandspruce_0.png): angular split granite, 20-60 cm, each stone with several flat
facets catching the light differently; three loose courses, tight dark joints, 0.5-0.7 m high, the face nearly upright;
dark charcoal in the shade, lighter grey with white lichen in the sun; a thin line of moss along the top.
What v005 got wrong (HANDOFF_ENTRANCE): 24 shapes, one box-projected texture, blocky, evenly coursed, lit flat on top.

Here every stone is its own shape (a rounded box split by 7-13 planes, one of them the roughly flat face toward the road,
edges worn back a little) on one of three generated stone photos (maps/), toned per stone. Laid like a waller: always the
lowest gap next, so the courses wander; bigger stones low, flatter ones on top; the joints dark (a soil backing behind);
crevices darker and greener (AO), moss on the up-facing tops.
    wall.build(rng, coll, x0, x1, y_face, side, top=0.6)   side +1: the bank is at +y (the face looks -y), -1 the other way
"""
import math
from pathlib import Path

import bmesh
import bpy
import numpy as np

HERE = Path(__file__).resolve().parent
TEX = ("granitedark", "granitelichen", "gneiss")
TW = np.array([0.55, 0.22, 0.23])


def _mat(tex):
    m = bpy.data.materials.get("wall_" + tex)
    if m:
        return m
    m = bpy.data.materials.new("wall_" + tex); m.use_nodes = True
    N, L = m.node_tree.nodes, m.node_tree.links; b = N["Principled BSDF"]
    tc = N.new("ShaderNodeTexCoord"); oi = N.new("ShaderNodeObjectInfo")
    off = N.new("ShaderNodeVectorMath"); off.operation = "MULTIPLY_ADD"                # each stone a different part of the photo
    L.new(tc.outputs["Object"], off.inputs[0]); off.inputs[1].default_value = (1.4, 1.4, 1.4)
    rv = N.new("ShaderNodeCombineXYZ"); L.new(oi.outputs["Random"], rv.inputs[0]); L.new(oi.outputs["Random"], rv.inputs[1])
    sc_ = N.new("ShaderNodeVectorMath"); sc_.operation = "SCALE"; L.new(rv.outputs[0], sc_.inputs[0]); sc_.inputs["Scale"].default_value = 37.0
    L.new(sc_.outputs[0], off.inputs[2])
    t = N.new("ShaderNodeTexImage"); t.image = bpy.data.images.load(str(HERE / "maps" / f"{tex}_col.jpg"), check_existing=True)
    t.projection = "BOX"; t.projection_blend = 0.25; L.new(off.outputs[0], t.inputs["Vector"])
    th = N.new("ShaderNodeTexImage"); th.image = bpy.data.images.load(str(HERE / "maps" / f"{tex}_h.png"), check_existing=True)
    th.image.colorspace_settings.name = "Non-Color"; th.projection = "BOX"; th.projection_blend = 0.25; L.new(off.outputs[0], th.inputs["Vector"])
    hs = N.new("ShaderNodeHueSaturation"); L.new(t.outputs["Color"], hs.inputs["Color"])       # per stone: lighter / darker
    vr = N.new("ShaderNodeMapRange"); L.new(oi.outputs["Random"], vr.inputs[0]); vr.inputs[3].default_value, vr.inputs[4].default_value = 0.32, 0.72   # (v019 0.5-0.95: pale vs v4's charcoal)
    L.new(vr.outputs[0], hs.inputs["Value"]); hs.inputs["Saturation"].default_value = 0.8
    # crevices + joints: darker and a little green (soil, algae); the up-facing tops: moss
    ao = N.new("ShaderNodeAmbientOcclusion"); ao.inputs["Distance"].default_value = 0.06; ao.samples = 4
    aor = N.new("ShaderNodeMapRange"); L.new(ao.outputs["AO"], aor.inputs[0]); aor.inputs[3].default_value, aor.inputs[4].default_value = 0.25, 1.0
    dk = N.new("ShaderNodeMix"); dk.data_type = "RGBA"; dk.blend_type = "MULTIPLY"; dk.inputs["Factor"].default_value = 1
    L.new(hs.outputs[0], dk.inputs["A"]); cm = N.new("ShaderNodeMix"); cm.data_type = "RGBA"; L.new(aor.outputs[0], cm.inputs["Factor"])
    cm.inputs["A"].default_value = (0.25, 0.3, 0.18, 1); cm.inputs["B"].default_value = (1, 1, 1, 1); L.new(cm.outputs["Result"], dk.inputs["B"])
    gm = N.new("ShaderNodeNewGeometry"); sep = N.new("ShaderNodeSeparateXYZ"); L.new(gm.outputs["Normal"], sep.inputs[0])
    ns = N.new("ShaderNodeTexNoise"); ns.inputs["Scale"].default_value = 9.0; ns.inputs["Detail"].default_value = 6; L.new(tc.outputs["Object"], ns.inputs["Vector"])
    up = N.new("ShaderNodeMath"); up.operation = "MULTIPLY_ADD"; L.new(ns.outputs["Fac"], up.inputs[0]); up.inputs[1].default_value = 0.6; L.new(sep.outputs["Z"], up.inputs[2])
    ps = N.new("ShaderNodeSeparateXYZ"); L.new(gm.outputs["Position"], ps.inputs[0])            # (v019: moss on every stone: only the top line)
    hi = N.new("ShaderNodeMapRange"); L.new(ps.outputs["Z"], hi.inputs[0]); hi.inputs[1].default_value, hi.inputs[2].default_value = 0.45, 0.6
    up2 = N.new("ShaderNodeMath"); up2.operation = "MULTIPLY"; L.new(up.outputs[0], up2.inputs[0]); L.new(hi.outputs[0], up2.inputs[1])
    mr = N.new("ShaderNodeMapRange"); L.new(up2.outputs[0], mr.inputs[0]); mr.inputs[1].default_value, mr.inputs[2].default_value = 1.0, 1.3
    ms = N.new("ShaderNodeTexImage"); ms.image = bpy.data.images.load(str(HERE.parents[1] / "maps" / "moss_col.jpg"), check_existing=True)
    ms.projection = "BOX"; L.new(off.outputs[0], ms.inputs["Vector"])
    mt = N.new("ShaderNodeMix"); mt.data_type = "RGBA"; mt.blend_type = "MULTIPLY"; mt.inputs["Factor"].default_value = 1
    L.new(ms.outputs["Color"], mt.inputs["A"]); mt.inputs["B"].default_value = (0.4, 0.42, 0.22, 1)
    mm = N.new("ShaderNodeMix"); mm.data_type = "RGBA"; L.new(mr.outputs[0], mm.inputs["Factor"])
    L.new(dk.outputs["Result"], mm.inputs["A"]); L.new(mt.outputs["Result"], mm.inputs["B"])
    L.new(mm.outputs["Result"], b.inputs["Base Color"])
    b.inputs["Roughness"].default_value = 0.85; b.inputs["Specular IOR Level"].default_value = 0.2
    bp = N.new("ShaderNodeBump"); bp.inputs["Strength"].default_value = 0.5; bp.inputs["Distance"].default_value = 0.01
    L.new(th.outputs["Color"], bp.inputs["Height"]); L.new(bp.outputs[0], b.inputs["Normal"])
    return m


def stone(rng, name, L, H, D, sub=4):
    """A split field stone L x D x H (x along the wall, y into it, z up), its road face at local y = -D/2."""
    bm = bmesh.new(); bmesh.ops.create_icosphere(bm, subdivisions=sub, radius=1.0)
    V = np.array([v.co[:] for v in bm.verts])
    n_ = 3.0 + rng.uniform(0, 1.5)                                         # a lumpy rounded box
    V = V / (np.abs(V) ** n_).sum(1, keepdims=True) ** (1 / n_)
    V *= np.array([L / 2, D / 2, H / 2])
    # split block (v020 read as a rubble pile: round lumps, voids, no face): flat beds top + bottom so they stack tight,
    # a flat front in the wall plane, the ends split, then a few chipped corners
    cuts = [((rng.normal(0, 0.06), -1.0, rng.normal(0, 0.06)), rng.uniform(0.74, 0.84)),     # the face toward the road
            ((0, 1.0, 0), 0.8),                                                            # the back (unseen)
            ((rng.normal(0, 0.1), rng.normal(0, 0.1), 1.0), rng.uniform(0.78, 0.9)),       # the top bed
            ((rng.normal(0, 0.1), rng.normal(0, 0.1), -1.0), rng.uniform(0.78, 0.9)),      # the bottom bed
            ((1.0, rng.normal(0, 0.15), rng.normal(0, 0.2)), rng.uniform(0.82, 0.95)),     # the ends
            ((-1.0, rng.normal(0, 0.15), rng.normal(0, 0.2)), rng.uniform(0.82, 0.95))]
    for _ in range(rng.integers(4, 9)):                                     # chipped corners and edges
        n = rng.normal(0, 1, 3); n[1] = -abs(n[1]) * 0.8 if rng.random() < 0.7 else n[1]; cuts.append((n, rng.uniform(0.8, 0.95)))
    for n, frac in cuts:
        n = np.array(n, float); n /= np.linalg.norm(n); s = V @ n; d = s.max() * frac
        V -= np.maximum(s - d, 0)[:, None] * n[None, :]
    for v, c in zip(bm.verts, V):
        v.co = c
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=0.002)
    bmesh.ops.smooth_vert(bm, verts=bm.verts, factor=0.12, use_axis_x=True, use_axis_y=True, use_axis_z=True)   # worn edges (v019 0.35: pillows)
    import moss as _m
    V = np.array([v.co[:] for v in bm.verts]); lump = (_m.fbm(V + rng.uniform(0, 50, 3), 0.08, 3) - 0.5) * 0.012
    bm.normal_update()
    for v, l_ in zip(bm.verts, lump):
        v.co += v.normal * float(l_)
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free()
    me.polygons.foreach_set("use_smooth", np.zeros(len(me.polygons), bool))   # (flat: the facets must read)
    return me


def build(rng, coll, x0, x1, y_face, side, top=0.6, batter=0.08, step=0.01):
    """Lays the wall from x0 to x1. Returns the stones' objects."""
    S = np.arange(x0, x1, step); h = np.zeros(len(S))
    import moss as _m
    tops = top + (_m.fbm(np.column_stack([S, np.zeros_like(S), np.zeros_like(S)]), 1.5, 2, 5) - 0.5) * 0.16   # the top line wanders
    mats = [_mat(t) for t in TEX]
    objs = []; i = 0
    while True:
        open_ = h < tops - 0.05
        if not open_.any():
            break
        j0 = int(np.argmin(np.where(open_, h, 9)))
        while j0 > 0 and open_[j0 - 1] and abs(h[j0 - 1] - h[j0]) < 0.02:      # start at the gap's left edge
            j0 -= 1
        base = h[j0]; low = base < 0.12; capzone = tops[j0] - base < 0.3
        L = rng.uniform(0.3, 0.55) if low else rng.uniform(0.22, 0.45)   # (v019: long flat loaves; v4 chunky)
        H = rng.uniform(0.2, 0.32) if low else rng.uniform(0.15, 0.26)
        if low and rng.random() < 0.15:                                       # the odd tall one spanning two courses
            H = rng.uniform(0.33, 0.45); L = rng.uniform(0.25, 0.4)
        if capzone:                                                           # the top: flatter stones to the line
            H = max(tops[j0] - base, 0.07); L = rng.uniform(0.3, 0.6)
        n = max(int(L / step), 4); j1 = min(j0 + n, len(S))
        b = h[j0:j1].max()
        if b > base + 0.06:                                                   # a step under it: shorten to the step
            j1 = j0 + max(int(np.argmax(h[j0:j1] > base + 0.06)), 4)
            b = h[j0:j1].max()
        L = (j1 - j0) * step - rng.uniform(0.003, 0.012)   # (v021 8-25 mm: open joints)
        if L < 0.05:
            h[j0:j1] += 0.02; continue
        H = min(H, tops[j0] - b + 0.03) if capzone else H
        H = max(H, 0.06)
        D = rng.uniform(0.3, 0.45)
        me = stone(rng, f"st_{side}_{i}", L, H, D, sub=4 if S[j0] > 88 else 3)
        o = bpy.data.objects.new(me.name, me); coll.objects.link(o); me.materials.append(mats[rng.choice(3, p=TW)])
        zc = b + H / 2
        yc = y_face + side * (D / 2 + batter * zc + rng.normal(0, 0.012))
        o.location = ((S[j0] + S[j1 - 1]) / 2 + step / 2, yc, zc)
        o.rotation_euler = (rng.normal(0, 0.04), rng.normal(0, 0.05), (0 if side > 0 else math.pi) + rng.normal(0, 0.05))
        h[j0:j1] = b + H + rng.uniform(0.0, 0.006)
        objs.append(o); i += 1
    # the soil backing: the joints read dark, never sky
    bm = bmesh.new(); bmesh.ops.create_cube(bm, size=1.0)
    me = bpy.data.meshes.new(f"wall_backing_{side}"); bm.to_mesh(me); bm.free()
    o = bpy.data.objects.new(me.name, me); coll.objects.link(o)
    o.location = ((x0 + x1) / 2, y_face + side * 0.45, top / 2 - 0.05); o.scale = (x1 - x0, 0.5, top - 0.02)
    sm = bpy.data.materials.get("wall_soil") or bpy.data.materials.new("wall_soil"); sm.diffuse_color = (0.02, 0.018, 0.012, 1)
    sm.use_nodes = True; sm.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (0.02, 0.018, 0.012, 1)
    me.materials.append(sm)
    print("wall", side, "stones", i, flush=True)
    return objs


def top_moss(rng, coll, x0, x1, y_face, side, dens=7000):
    """The moss line along the top course (v4): strands on the up-facing stone tops and the soil between them, found by
    casting down onto the built wall."""
    import moss as _m
    bpy.context.view_layer.update(); dg = bpy.context.evaluated_depsgraph_get(); sc = bpy.context.scene
    n = int((x1 - x0) * 0.4 * dens)
    xs = rng.uniform(x0, x1, n); ys = y_face + side * rng.uniform(0.06, 0.46, n)
    P, Nr = [], []
    from mathutils import Vector
    for x, y in zip(xs, ys):
        hit, loc, nrm, _i, ob, _m2 = sc.ray_cast(dg, Vector((x, y, 2.0)), Vector((0, 0, -1)))
        if hit and nrm.z > 0.55 and (ob.name.startswith("st_") or ob.name.startswith("wall_backing")):
            P.append(loc[:]); Nr.append(nrm[:])
    P, Nr = np.array(P), np.array(Nr)
    keep = _m.fbm(P, 0.25, 3, 11) > 0.38                                      # in patches, not a stripe
    return _m.fuzz(rng, f"wall_top_moss_{side}", coll, P[keep], Nr[keep], h=(0.008, 0.03), pal=_m.OLIVE, clump=0.08)
