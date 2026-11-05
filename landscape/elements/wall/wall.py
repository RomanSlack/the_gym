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
JOINTS = {}                                    # side -> [(x0, x1, z_bottom, z_top)] per stone, for the joint moss


def _mat(tex):
    """One stone photo, weathered per stone (Roman on v025: "slightly muddy ... very much weathered ... ours look like all
    the exact same"): a wide tone spread, some stones browner, a muddy splash toward the foot, darker water streaks
    running down, a green algae film on some, grime in the recesses (AO)."""
    m = bpy.data.materials.get("wall_" + tex)
    if m:
        return m
    m = bpy.data.materials.new("wall_" + tex); m.use_nodes = True
    N, L = m.node_tree.nodes, m.node_tree.links; b = N["Principled BSDF"]
    tc = N.new("ShaderNodeTexCoord"); oi = N.new("ShaderNodeObjectInfo"); gm = N.new("ShaderNodeNewGeometry")

    def mrange(x, a, b_, c, d):
        n_ = N.new("ShaderNodeMapRange"); L.new(x, n_.inputs[0]); n_.inputs[1].default_value, n_.inputs[2].default_value = a, b_
        n_.inputs[3].default_value, n_.inputs[4].default_value = c, d; return n_.outputs[0]

    def mix(fac, a, b_, blend="MIX"):
        n_ = N.new("ShaderNodeMix"); n_.data_type = "RGBA"; n_.blend_type = blend
        for k_, x_ in (("Factor", fac), ("A", a), ("B", b_)):
            if isinstance(x_, (int, float)):
                n_.inputs[k_].default_value = x_
            elif isinstance(x_, tuple):
                n_.inputs[k_].default_value = (*x_, 1)
            else:
                L.new(x_, n_.inputs[k_])
        return n_.outputs["Result"]

    def noise(vec, scale, detail=6, stretch=None):
        if stretch:
            mp_ = N.new("ShaderNodeMapping"); mp_.inputs["Scale"].default_value = stretch; L.new(vec, mp_.inputs["Vector"]); vec = mp_.outputs[0]
        n_ = N.new("ShaderNodeTexNoise"); n_.inputs["Scale"].default_value = scale; n_.inputs["Detail"].default_value = detail
        L.new(vec, n_.inputs["Vector"]); return n_.outputs["Fac"]

    off = N.new("ShaderNodeVectorMath"); off.operation = "MULTIPLY_ADD"                 # each stone a different part of the photo
    L.new(tc.outputs["Object"], off.inputs[0]); off.inputs[1].default_value = (1.4, 1.4, 1.4)
    rv = N.new("ShaderNodeCombineXYZ"); L.new(oi.outputs["Random"], rv.inputs[0]); L.new(oi.outputs["Random"], rv.inputs[1])
    sc_ = N.new("ShaderNodeVectorMath"); sc_.operation = "SCALE"; L.new(rv.outputs[0], sc_.inputs[0]); sc_.inputs["Scale"].default_value = 37.0
    L.new(sc_.outputs[0], off.inputs[2])
    t = N.new("ShaderNodeTexImage"); t.image = bpy.data.images.load(str(HERE / "maps" / f"{tex}_col.jpg"), check_existing=True)
    t.projection = "BOX"; t.projection_blend = 0.2; L.new(off.outputs[0], t.inputs["Vector"])
    th = N.new("ShaderNodeTexImage"); th.image = bpy.data.images.load(str(HERE / "maps" / f"{tex}_h.png"), check_existing=True)
    th.image.colorspace_settings.name = "Non-Color"; th.projection = "BOX"; th.projection_blend = 0.2; L.new(off.outputs[0], th.inputs["Vector"])
    hs = N.new("ShaderNodeHueSaturation"); L.new(t.outputs["Color"], hs.inputs["Color"]); hs.inputs["Saturation"].default_value = 0.75
    L.new(mrange(oi.outputs["Random"], 0, 1, 0.28, 0.72), hs.inputs["Value"])                      # tone: wide spread (v026 to 0.85: washed-out ones)
    r2 = N.new("ShaderNodeMath"); r2.operation = "FRACT"; m7 = N.new("ShaderNodeMath"); m7.operation = "MULTIPLY"
    L.new(oi.outputs["Random"], m7.inputs[0]); m7.inputs[1].default_value = 7.31; L.new(m7.outputs[0], r2.inputs[0])   # a second random
    c = mix(mrange(r2.outputs[0], 0.55, 1.0, 0.0, 0.55), hs.outputs[0], (0.5, 0.42, 0.32), "MULTIPLY")              # some stones browner
    w = N.new("ShaderNodeSeparateXYZ"); L.new(gm.outputs["Position"], w.inputs[0])
    mud = N.new("ShaderNodeMath"); mud.operation = "MULTIPLY"
    L.new(mrange(w.outputs["Z"], 0.0, 0.32, 1.0, 0.0), mud.inputs[0]); L.new(mrange(noise(tc.outputs["Object"], 5.0, 8), 0.35, 0.65, 0.0, 0.7), mud.inputs[1])   # (v029 0.22 high: more; v030 an even khaki: mottled)
    c = mix(mud.outputs[0], c, (0.1, 0.085, 0.06))                                                    # the muddy splash at the foot
    streak = mrange(noise(tc.outputs["Object"], 3.0, 4, (6.0, 6.0, 0.6)), 0.5, 0.7, 0.0, 0.55)        # water streaks, stretched down
    c = mix(streak, c, (0.35, 0.33, 0.3), "MULTIPLY")
    alg = N.new("ShaderNodeMath"); alg.operation = "MULTIPLY"
    L.new(mrange(noise(tc.outputs["Object"], 2.5), 0.5, 0.75, 0.0, 0.6), alg.inputs[0]); L.new(mrange(r2.outputs[0], 0.0, 0.35, 1.0, 0.0), alg.inputs[1])
    c = mix(alg.outputs[0], c, (0.12, 0.15, 0.06))                                                   # a green algae film on some
    ao = N.new("ShaderNodeAmbientOcclusion"); ao.inputs["Distance"].default_value = 0.05; ao.samples = 4
    c = mix(mrange(ao.outputs["AO"], 0.2, 1.0, 1.0, 0.0), c, (0.07, 0.07, 0.04))                     # grime in the recesses + joints
    jm = N.new("ShaderNodeMath"); jm.operation = "MULTIPLY"                                            # moss deep in the joints, in patches
    L.new(mrange(ao.outputs["AO"], 0.25, 0.65, 0.9, 0.0), jm.inputs[0]); L.new(mrange(noise(tc.outputs["Object"], 3.0, 6), 0.4, 0.6, 0.0, 1.0), jm.inputs[1])
    c = mix(jm.outputs[0], c, (0.09, 0.12, 0.03))
    # Roman on v029: "just need more debris or dirt on the stones": soil dust settled on every up-facing lip and ledge,
    # broad dirty patches over the faces
    nz = N.new("ShaderNodeSeparateXYZ"); L.new(gm.outputs["Normal"], nz.inputs[0])
    dust = N.new("ShaderNodeMath"); dust.operation = "MULTIPLY"
    L.new(mrange(nz.outputs["Z"], 0.35, 0.85, 0.0, 0.85), dust.inputs[0]); L.new(mrange(noise(tc.outputs["Object"], 7.0, 8), 0.4, 0.62, 0.05, 1.0), dust.inputs[1])   # (v030: an even sand layer)
    c = mix(dust.outputs[0], c, (0.085, 0.07, 0.048))
    c = mix(mrange(noise(tc.outputs["Object"], 1.6, 5), 0.45, 0.7, 0.0, 0.5), c, (0.42, 0.36, 0.28), "MULTIPLY")   # dirty patches
    L.new(c, b.inputs["Base Color"]); b.inputs["Roughness"].default_value = 0.88; b.inputs["Specular IOR Level"].default_value = 0.2
    bp = N.new("ShaderNodeBump"); bp.inputs["Strength"].default_value = 0.7; bp.inputs["Distance"].default_value = 0.012
    bh = N.new("ShaderNodeMath"); bh.operation = "MULTIPLY_ADD"; L.new(noise(tc.outputs["Object"], 6.0, 8), bh.inputs[0]); bh.inputs[1].default_value = 0.5
    L.new(th.outputs["Color"], bh.inputs[2]); L.new(bh.outputs[0], bp.inputs["Height"]); L.new(bp.outputs[0], b.inputs["Normal"])   # the photo's grain + gentle undulation
    return m


def _cut(bm, co, n):
    """Split off everything beyond the plane (co, n) and close the hole flat: a crisp new face."""
    r = bmesh.ops.bisect_plane(bm, geom=bm.verts[:] + bm.edges[:] + bm.faces[:], plane_co=co, plane_no=n, clear_outer=True)
    edges = [e for e in r["geom_cut"] if isinstance(e, bmesh.types.BMEdge)]
    if edges:
        bmesh.ops.holes_fill(bm, edges=[e for e in bm.edges if e.is_boundary], sides=0)


def stone(rng, name, L, H, D, sub=None):
    """A split block L x D x H (x along the wall, y into it, z up), its road face at local y = -D/2 (Roman on v025: "not
    rectangular or square enough ... way too rounded ... they almost look like stone bricks" in v4). A real box, split by
    real planes (crisp flat faces, a polygonal outline: v019-25 pushed sphere points onto planes, which never went straight),
    the edges eased by a small bevel (weathered, not rounded)."""
    bm = bmesh.new(); bmesh.ops.create_cube(bm, size=1.0)
    for v in bm.verts:
        v.co.x *= L; v.co.y *= D; v.co.z *= H
    half = np.array([L, D, H]) / 2
    cuts = [((rng.normal(0, 0.04), -1.0, rng.normal(0, 0.04)), 0.97)]          # the face: a hair off square
    for _ in range(rng.integers(3, 7)):                                         # split corners on the face's outline
        n = np.array([rng.choice([-1, 1]) * rng.uniform(0.3, 1), -rng.uniform(0.3, 1), rng.choice([-1, 1]) * rng.uniform(0.3, 1)])
        cuts.append((n, rng.uniform(0.86, 0.96)))
    for _ in range(rng.integers(1, 3)):                                         # a shallow facet across the face
        tt = rng.normal(0, 1, 3); tt[1] = 0; tt /= np.linalg.norm(tt) + 1e-9
        cuts.append((np.array([0, -1.0, 0]) + tt * rng.uniform(0.2, 0.45), rng.uniform(0.95, 0.99)))
    for n, frac in cuts:
        n = np.array(n, float); n /= np.linalg.norm(n)
        sup = np.abs(n) @ half                                                   # the box's extent along n
        _cut(bm, tuple(n * sup * frac), tuple(n))
    bmesh.ops.bevel(bm, geom=bm.edges[:], offset=rng.uniform(0.012, 0.028), segments=2, affect="EDGES", clamp_overlap=True, profile=0.5)
    # rough-faced, not machined (v026 read as cut ashlar): the faces and edges undulate a little
    bmesh.ops.triangulate(bm, faces=bm.faces[:])
    for _ in range(2):
        bmesh.ops.subdivide_edges(bm, edges=[e for e in bm.edges if e.calc_length() > 0.05], cuts=1, use_grid_fill=False)
        bmesh.ops.triangulate(bm, faces=bm.faces[:])
    import moss as _m
    bm.normal_update(); V = np.array([v.co[:] for v in bm.verts])
    amp = rng.uniform(0.008, 0.016); dsp = (_m.fbm(V + rng.uniform(0, 80, 3), 0.12, 3) - 0.5) * 2 * amp
    for v, d_ in zip(bm.verts, dsp):
        v.co += v.normal * float(d_)
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free()
    me.polygons.foreach_set("use_smooth", np.zeros(len(me.polygons), bool))
    return me


def build(rng, coll, x0, x1, y_face, side, top=0.6, batter=0.08, step=0.01):
    """Lays the wall from x0 to x1. Returns the stones' objects."""
    S = np.arange(x0, x1, step); h = np.zeros(len(S))
    import moss as _m
    tops = top + (_m.fbm(np.column_stack([S, np.zeros_like(S), np.zeros_like(S)]), 1.5, 2, 5) - 0.5) * 0.16   # the top line wanders
    mats = [_mat(t) for t in TEX]
    objs = []; i = 0; JOINTS[side] = []
    while True:
        open_ = h < tops - 0.05
        if not open_.any():
            break
        j0 = int(np.argmin(np.where(open_, h, 9)))
        while j0 > 0 and open_[j0 - 1] and abs(h[j0 - 1] - h[j0]) < 0.02:      # start at the gap's left edge
            j0 -= 1
        base = h[j0]; capzone = tops[j0] - base < 0.36
        # two courses of big squared blocks (Roman on v022: "three tall ... in just two rows much more like rectangular or square")
        L = rng.uniform(0.4, 0.72); H = rng.uniform(0.2, 0.28)   # brick proportions (v025 0.25-0.34 high: "too thick")
        if capzone:                                                           # the top course: to the line
            H = max(tops[j0] - base, 0.12); L = rng.uniform(0.38, 0.7)
        n = max(int(L / step), 4); j1 = min(j0 + n, len(S))
        b = h[j0:j1].max()
        if b > base + 0.06:                                                   # a step under it: shorten to the step
            j1 = j0 + max(int(np.argmax(h[j0:j1] > base + 0.06)), 4)
            b = h[j0:j1].max()
        L = (j1 - j0) * step - rng.uniform(0.002, 0.006)   # (v021 8-25 mm, v022 3-12: Roman "much more tighter")
        if L < 0.05:
            h[j0:j1] += 0.02; continue
        H = min(H, tops[j0] - b + 0.03) if capzone else H
        H = max(H, 0.06)
        D = rng.uniform(0.25, 0.35)
        me = stone(rng, f"st_{side}_{i}", L, H, D)
        o = bpy.data.objects.new(me.name, me); coll.objects.link(o); me.materials.append(mats[rng.choice(3, p=TW)])
        zc = b + H / 2
        yc = y_face + side * (D / 2 + batter * zc + rng.normal(0, 0.006))
        o.location = ((S[j0] + S[j1 - 1]) / 2 + step / 2, yc, zc)
        o.rotation_euler = (rng.normal(0, 0.04), rng.normal(0, 0.05), (0 if side > 0 else math.pi) + rng.normal(0, 0.05))
        h[j0:j1] = b + H + rng.uniform(0.0, 0.004)
        objs.append(o); i += 1; JOINTS[side].append((S[j0], S[j0] + L, b, b + H))
    # the soil backing: the joints read dark, never sky
    bm = bmesh.new(); bmesh.ops.create_cube(bm, size=1.0)
    me = bpy.data.meshes.new(f"wall_backing_{side}"); bm.to_mesh(me); bm.free()
    o = bpy.data.objects.new(me.name, me); coll.objects.link(o)
    o.location = ((x0 + x1) / 2, y_face + side * 0.45, top / 2 - 0.05); o.scale = (x1 - x0, 0.5, top - 0.02)
    sm = bpy.data.materials.get("wall_soil") or bpy.data.materials.new("wall_soil"); sm.diffuse_color = (0.02, 0.018, 0.012, 1)
    sm.use_nodes = True; sm.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (0.02, 0.018, 0.012, 1)
    me.materials.append(sm)
    print("wall", side, "stones", i, flush=True)
    return objs, (lambda x: np.interp(x, S, tops))


def dress(rng, coll, x0, x1, y_face, side, top, batter=0.08):
    """Roman on v022: "a little bit of debris in between those stones or on the lips or maybe a tiny bit of moss on the
    faces in between those cracks". Rays from the road find the real joints (a hit well behind the face plane); a trace
    of moss in some of them, a few fallen spruce needles in others and on the stones' front lips (tops stay clean)."""
    import moss as _m
    from mathutils import Vector
    # the rays see only the wall's own stones (a BVH of them): scene.ray_cast in the real approach scene first evaluated every
    # scatter in it (forest, heath, grass) and took 40 min+ on one thread (Roman: "research how to optimize for this")
    from mathutils.bvhtree import BVHTree
    V_, F_, kind_ = [], [], []
    for o_ in coll.objects:
        if o_.type == "MESH" and o_.name.startswith(("st_", "wall_backing")):
            mw_ = o_.matrix_basis; b0 = len(V_)
            V_ += [(mw_ @ v.co)[:] for v in o_.data.vertices]; F_ += [[b0 + i for i in p_.vertices] for p_ in o_.data.polygons]
            kind_ += [o_.name] * len(o_.data.polygons)
    bvh = BVHTree.FromPolygons(V_, F_)

    class _Hit:
        def __init__(self, nm):
            self.name = nm

    def ray(o, d):
        loc, nrm, fi, _d = bvh.ray_cast(o, d)
        return (loc is not None), loc, nrm, fi, (_Hit(kind_[fi]) if loc is not None else None), None
    P, Nr, Q = [], [], []
    n = int((x1 - x0) * top * 10000)   # (v031 2500: ~2k strands, invisible; Roman "need moss in between the rocks")
    for x, z in zip(rng.uniform(x0, x1, n), rng.uniform(0.02, top - 0.02, n)):
        o = Vector((x, y_face - side * 0.3, z)); hit, loc, nrm, _i, ob, _ = ray(o, Vector((0, side, 0)))
        if hit and ob.name.startswith(("st_", "wall_backing")) and (loc.y - y_face) * side - batter * z > 0.02:
            (P if rng.random() < 0.75 else Q).append(loc[:]); Nr.append(nrm[:]) if len(P) > len(Nr) else None
    for x, dy in zip(rng.uniform(x0, x1, int((x1 - x0) * 300)), rng.uniform(0.0, 0.12, int((x1 - x0) * 300))):   # the lips (v029: 60 / m)
        hit, loc, nrm, _i, ob, _ = ray(Vector((x, y_face + side * dy, 2.0)), Vector((0, 0, -1)))
        if hit and nrm.z > 0.7 and ob.name.startswith("st_"):
            Q.append(loc[:])
    P, Nr = np.array(P), np.array(Nr[:len(P)])
    keep = _m.fbm(P, 0.4, 2, 21) > 0.36
    _m.fuzz(rng, f"wall_crack_moss_{side}", coll, P[keep], -np.tile([0, side, 0], (int(keep.sum()), 1)) * 0.6 + Nr[keep] * 0.4, h=(0.006, 0.024), radius=0.0007, pal=_m.OLIVE, clump=0.05)
    # moss cushions squeezing out of the real joints (Roman on v031: "need moss in between the rocks a little"; the rays
    # rarely enter 2-6 mm joints, and lone strands are below a pixel): along each stone's front bottom edge and up its ends
    J = []
    for xa, xb, zb, zt in JOINTS.get(side, []):
        if zb > 0.02:                                                            # the bed joint under it (not the ground line)
            xs_ = rng.uniform(xa, xb, int((xb - xa) * 900)); J += [(x_, zb) for x_ in xs_]
        for xe in (xa, xb):                                                      # the end joints
            zs_ = rng.uniform(zb, zt, int((zt - zb) * 900)); J += [(xe, z_) for z_ in zs_]
    J = np.array(J)
    JP = np.column_stack([J[:, 0], y_face + side * (batter * J[:, 1] + 0.004), J[:, 1]])
    jk = _m.fbm(JP * np.array([1, 1, 3]), 0.35, 3, 31) > 0.47                    # in patches along the joints
    JP = JP[jk] + rng.normal(0, 0.004, (int(jk.sum()), 3))
    JN = np.tile([0.0, -side * 0.8, 0.5], (len(JP), 1)); JN /= np.linalg.norm(JN, axis=1, keepdims=True)
    _m.fuzz(rng, f"wall_joint_moss_{side}", coll, JP, JN, h=(0.008, 0.028), radius=0.0011, pal=_m.OLIVE, clump=0.04)
    Q = np.array(Q); m = len(Q)                                                  # needles: short brown straws lying on the ledge
    a = rng.uniform(0, 2 * math.pi, m); ln = rng.uniform(0.012, 0.025, m)
    d = np.column_stack([np.cos(a), np.sin(a) * 0.3, rng.normal(0, 0.1, m)]) * ln[:, None]
    pos = np.stack([Q + np.array([0, 0, 0.001]) - d / 2, Q + np.array([0, 0, 0.001]) + d / 2], 1).astype(np.float32)
    cv = bpy.data.hair_curves.new(f"wall_needles_{side}"); cv.add_curves([2] * m); cv.position_data.foreach_set("vector", pos.ravel())
    ra = cv.attributes.get("radius") or cv.attributes.new("radius", "FLOAT", "POINT"); ra.data.foreach_set("value", np.full(2 * m, 0.0005, np.float32))
    col = np.array([0.2, 0.11, 0.045]) * rng.uniform(0.6, 1.4, (m, 1))
    ca = cv.attributes.new("col", "FLOAT_COLOR", "CURVE"); ca.data.foreach_set("color", np.concatenate([col, np.ones((m, 1))], 1).astype(np.float32).ravel())
    cv.materials.append(_m.mat()); o = bpy.data.objects.new(cv.name, cv); coll.objects.link(o)
    # leaf fragments + soil crumbs: tiny flakes lying on the lips and in the joints
    k = rng.random(m); F = Q[k < 0.55]; nf = len(F)
    big = k[k < 0.55] < 0.25                                                     # leaf bits (else crumbs)
    sz = np.where(big, rng.uniform(0.006, 0.018, nf), rng.uniform(0.002, 0.006, nf))
    th = rng.uniform(0, 2 * math.pi, nf); V = []
    for j in range(3):
        a_ = th + j * 2.1 + rng.normal(0, 0.3, nf)
        V.append(F + np.column_stack([np.cos(a_), np.sin(a_), rng.normal(0, 0.15, nf)]) * sz[:, None] + np.array([0, 0, 0.0015]))
    V = np.stack(V, 1).reshape(-1, 3)
    me = bpy.data.meshes.new(f"wall_debris_{side}"); me.from_pydata(V.tolist(), [], [(3 * i, 3 * i + 1, 3 * i + 2) for i in range(nf)])
    leafc = np.array([[0.28, 0.17, 0.06], [0.36, 0.25, 0.1], [0.2, 0.12, 0.05], [0.3, 0.28, 0.12]])
    col = np.where(big[:, None], leafc[rng.integers(0, 4, nf)], np.array([0.07, 0.05, 0.03])) * rng.uniform(0.7, 1.3, (nf, 1))
    ca = me.attributes.new("col", "FLOAT_COLOR", "FACE"); ca.data.foreach_set("color", np.concatenate([col, np.ones((nf, 1))], 1).astype(np.float32).ravel())
    me.materials.append(_m.mat()); o = bpy.data.objects.new(me.name, me); coll.objects.link(o)
    print("wall dress", side, "crack moss", int(keep.sum()), "needles", m, "flakes", nf, flush=True)
