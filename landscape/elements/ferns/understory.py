"""The matrix the ferns sit in (Roman on ferns v006: "it's not like just a bunch of ferns everywhere. It's like a couple bigger
ferns and smaller ones and then it's just a lot of that scraggle sort of like grass and plants material").

Nothing here is instanced: every blade and every bush is grown on its own (instanced tufts were the clones of v005).
  grass(...)    hair curves (Blender's Curves object: real thin round strands): wavy hair-grass tussocks with dead straw
                blades through them, taller tussock grass, loose single blades between
  bilberry(...) Vaccinium myrtillus: green angular zig-zag stems, small oval leaves (plants/maps/blueberry cut-outs)
"""
import math
from pathlib import Path

import bmesh
import bpy
import numpy as np

ROOT = Path(__file__).resolve().parents[3]
BLUE = ROOT / "plants" / "maps" / "blueberry"
GREEN, STRAW = np.array([0.075, 0.13, 0.035]), np.array([0.36, 0.30, 0.16])


def grass_mat():
    m = bpy.data.materials.get("scraggle")
    if m:
        return m
    m = bpy.data.materials.new("scraggle"); m.use_nodes = True
    N, L = m.node_tree.nodes, m.node_tree.links; b = N["Principled BSDF"]
    at = N.new("ShaderNodeAttribute"); at.attribute_name = "col"; at.attribute_type = "GEOMETRY"
    L.new(at.outputs["Color"], b.inputs["Base Color"]); b.inputs["Roughness"].default_value = 0.55
    b.inputs["Specular IOR Level"].default_value = 0.3
    tr = N.new("ShaderNodeBsdfTranslucent"); L.new(at.outputs["Color"], tr.inputs["Color"])
    mx = N.new("ShaderNodeMixShader"); mx.inputs[0].default_value = 0.35
    L.new(b.outputs[0], mx.inputs[1]); L.new(tr.outputs[0], mx.inputs[2]); L.new(mx.outputs[0], N["Material Output"].inputs["Surface"])
    return m


def grass(rng, name, coll, ground, x0, x1, y0, y1, tussocks_m2=10.0, loose_m2=220.0, seg=6, keep=lambda x, y: True):
    """`ground(x, y)` -> z. Tussocks: 25-70 blades from a 4-9 cm crown, arching out every way, 15-45 cm (a few taller
    tussock-grass ones to 65 cm), 20-35 % dead straw; plus loose single blades between them."""
    area = (x1 - x0) * (y1 - y0)
    blades = []                                                      # (base xyz, azimuth, height, lean, col, radius)
    for _ in range(int(area * tussocks_m2)):
        cx, cy = rng.uniform(x0, x1), rng.uniform(y0, y1)
        if not keep(cx, cy):
            continue
        tall = rng.random() < 0.15
        n = rng.integers(25, 70); r0 = rng.uniform(0.04, 0.09); hmax = rng.uniform(0.4, 0.65) if tall else rng.uniform(0.15, 0.45)
        dead = rng.uniform(0.15, 0.35); tone = rng.uniform(0.75, 1.25)
        for _k in range(n):
            a, rr = rng.uniform(0, 2 * math.pi), r0 * math.sqrt(rng.random())
            bx, by = cx + rr * math.cos(a), cy + rr * math.sin(a)
            out = rr / r0                                            # the outer blades lean further out
            col = STRAW * rng.uniform(0.7, 1.15) if rng.random() < dead else GREEN * tone * rng.uniform(0.8, 1.25)
            blades.append(((bx, by, ground(bx, by) - 0.02), a + rng.normal(0, 0.5), hmax * rng.uniform(0.55, 1.0),
                           0.25 + 0.9 * out * rng.uniform(0.6, 1.2), col, 0.0018 if tall else 0.0013))   # (v007 0.8-1.1 mm: sub-pixel, the grass vanished)
    for _ in range(int(area * loose_m2)):
        bx, by = rng.uniform(x0, x1), rng.uniform(y0, y1)
        if not keep(bx, by):
            continue
        col = STRAW * rng.uniform(0.7, 1.1) if rng.random() < 0.25 else GREEN * rng.uniform(0.7, 1.3)
        blades.append(((bx, by, ground(bx, by) - 0.02), rng.uniform(0, 2 * math.pi), rng.uniform(0.08, 0.3), rng.uniform(0.3, 1.2), col, 0.0012))
    n = len(blades)
    cv = bpy.data.hair_curves.new(name); cv.add_curves([seg + 1] * n)
    P = np.empty((n, seg + 1, 3), np.float32); R = np.empty((n, seg + 1), np.float32); C = np.empty((n, 4), np.float32)
    t = np.linspace(0, 1, seg + 1)
    for i, (b, az, h, lean, col, rad) in enumerate(blades):
        d = np.array([math.cos(az), math.sin(az)])
        wob = rng.normal(0, 0.012, (seg + 1, 2)) * t[:, None]         # a little wave: no two blades straight alike
        P[i, :, 0] = b[0] + d[0] * lean * h * t ** 1.8 + wob[:, 0]
        P[i, :, 1] = b[1] + d[1] * lean * h * t ** 1.8 + wob[:, 1]
        P[i, :, 2] = b[2] + h * (t - 0.45 * lean * t ** 2)             # rises, then arches over (lean 1.2: the tip falls)
        R[i] = rad * (1 - 0.8 * t); C[i] = (*np.clip(col, 0, 1), 1)
    cv.position_data.foreach_set("vector", P.ravel())
    ra = cv.attributes.get("radius") or cv.attributes.new("radius", "FLOAT", "POINT"); ra.data.foreach_set("value", R.ravel())
    ca = cv.attributes.new("col", "FLOAT_COLOR", "CURVE"); ca.data.foreach_set("color", C.ravel())
    cv.materials.append(grass_mat())
    o = bpy.data.objects.new(name, cv); coll.objects.link(o)
    print(name, "blades", n, flush=True)
    return o


def leaf_mat(card):
    m = bpy.data.materials.get("bil_" + card)
    if m:
        return m
    m = bpy.data.materials.new("bil_" + card); m.use_nodes = True
    N, L = m.node_tree.nodes, m.node_tree.links; b = N["Principled BSDF"]; out = N["Material Output"]
    t = N.new("ShaderNodeTexImage"); t.image = bpy.data.images.load(str(BLUE / f"{card}_col.png"), check_existing=True)
    oi = N.new("ShaderNodeObjectInfo"); hs = N.new("ShaderNodeHueSaturation"); L.new(t.outputs["Color"], hs.inputs["Color"])
    vr = N.new("ShaderNodeMapRange"); L.new(oi.outputs["Random"], vr.inputs[0]); vr.inputs[3].default_value, vr.inputs[4].default_value = 0.4, 0.7
    L.new(vr.outputs[0], hs.inputs["Value"]); hs.inputs["Saturation"].default_value = 0.85
    L.new(hs.outputs[0], b.inputs["Base Color"]); b.inputs["Roughness"].default_value = 0.45; b.inputs["Specular IOR Level"].default_value = 0.35
    tr = N.new("ShaderNodeBsdfTranslucent"); L.new(hs.outputs[0], tr.inputs["Color"])
    mx = N.new("ShaderNodeMixShader"); mx.inputs[0].default_value = 0.25; L.new(b.outputs[0], mx.inputs[1]); L.new(tr.outputs[0], mx.inputs[2])
    tp = N.new("ShaderNodeBsdfTransparent"); mx2 = N.new("ShaderNodeMixShader")
    L.new(t.outputs["Alpha"], mx2.inputs[0]); L.new(tp.outputs[0], mx2.inputs[1]); L.new(mx.outputs[0], mx2.inputs[2])
    L.new(mx2.outputs[0], out.inputs["Surface"])
    return m


STEM = None


def bilberry(rng, name, coll, loc):
    """One bush, 15-40 cm: 3-9 green angular stems from the ground, each zig-zagging up with 2-4 side shoots; small oval
    leaves (2-3 cm) alternate along the upper shoots, tilted toward the light."""
    global STEM
    if STEM is None:
        STEM = bpy.data.materials.new("bil_stem"); STEM.use_nodes = True
        STEM.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (0.06, 0.1, 0.03, 1)
    bm = bmesh.new(); uv = bm.loops.layers.uv.new("UVMap")
    H = rng.uniform(0.25, 0.5)

    def stem(p0, d, length, depth):
        pts = [np.array(p0)]
        for k in range(7):                                          # zig-zag: each internode kinks
            d = d + rng.normal(0, 0.35, 3); d[2] = abs(d[2]) + 0.4; d /= np.linalg.norm(d)
            pts.append(pts[-1] + d * length / 7)
        for a, b in zip(pts, pts[1:]):                               # a thin square stem (bilberry's are angular)
            ax = b - a; ax /= np.linalg.norm(ax); s1 = np.cross(ax, (0, 0, 1)) + 1e-6; s1 /= np.linalg.norm(s1); s2 = np.cross(ax, s1)
            r = 0.0015 * (1.6 - depth * 0.5)
            ring = lambda c: [bm.verts.new(c + r * (s1 * math.cos(q) + s2 * math.sin(q))) for q in (0, 1.57, 3.14, 4.71)]
            ra, rb = ring(a), ring(b)
            for j in range(4):
                f = bm.faces.new((ra[j], ra[(j + 1) % 4], rb[(j + 1) % 4], rb[j])); f.material_index = 2
        for k, p in enumerate(pts[1:], 1):
            if k >= 2:                                                # leaves on the upper part, alternate
                for _ in range(rng.integers(2, 5)):
                    leaf(p, rng.uniform(0, 2 * math.pi))
            if depth < 1 and k in (2, 3) and rng.random() < 0.7:
                sd = np.array([rng.normal(), rng.normal(), 0.6]); stem(p, sd / np.linalg.norm(sd), length * 0.55, depth + 1)

    def leaf(p, az):
        card = rng.integers(0, 2); L_ = rng.uniform(0.026, 0.04); W = L_ * 0.58
        d = np.array([math.cos(az), math.sin(az), rng.uniform(0.1, 0.5)]); d /= np.linalg.norm(d)
        s = np.cross(d, (0, 0, 1)); s /= np.linalg.norm(s) + 1e-9
        n_ = np.cross(s, d); cup = n_ * W * 0.15
        q = [p - s * W / 2 + cup, p + s * W / 2 + cup, p + d * L_ + s * W / 2 + cup, p + d * L_ - s * W / 2 + cup]
        f = bm.faces.new([bm.verts.new(v) for v in q]); f.material_index = card; f.smooth = True
        for lp, u in zip(f.loops, ((0, 0), (1, 0), (1, 1), (0, 1))):
            lp[uv].uv = u

    for _ in range(rng.integers(5, 13)):
        d = np.array([rng.normal(0, 0.3), rng.normal(0, 0.3), 1.0]); d /= np.linalg.norm(d)
        stem((rng.normal(0, 0.05), rng.normal(0, 0.05), -0.02), d, H * rng.uniform(0.6, 1.0), 0)
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free()
    for mt in (leaf_mat("leaf1"), leaf_mat("leaf2"), STEM):
        me.materials.append(mt)
    o = bpy.data.objects.new(name, me); coll.objects.link(o); o.location = loc
    return o
