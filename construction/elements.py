"""One building element -> Blender objects (shared by the full build, construction/scene.py, and the patch, construction/patch_saved.py,
so a patch can rebuild any element in place: walls with openings, stairs, cladding; Roman 2026-11-06: "why do we have to rebuild the
entire place rather than just the stairwell?")."""
import math

import bpy
import numpy as np

import bl_common as bc


def build(e, MAT, coll, prng=None, ROOF_BEAMS_E=(), STAGE=5):
    """Build element `e` into `coll` with the scene's materials MAT (element material key -> material); returns nothing."""
    if e.get("temporary") and STAGE >= 4:
        return  # the cofferdam is pulled once the river wall is closed
    mat = MAT.get(e["material"], MAT["concrete"])
    if STAGE >= 4 and e.get("finish") == "black_stain":
        mat = MAT["timber_clad"]
    z0, z1 = e["z"]
    if "pattern" in e and e["type"] == "slab" and e["pattern"]["kind"] in ("boards", "slabs", "poured"):
        bc.floor_slab(e, mat, coll, prng)
    elif "pattern" in e and e["type"] == "slab" and e["pattern"]["kind"] == "wave":
        bc.pattern_wave_ceiling(e, mat, coll, ROOF_BEAMS_E)
    elif "pattern" in e and e["type"] == "slab" and e["pattern"]["kind"] == "slats":
        bc.pattern_ceiling(e, mat, coll, ROOF_BEAMS_E)
    elif e["type"] == "wall" and e.get("kind") == "lining":
        bc.pattern_lining(e, mat, coll, prng, backing_mat=MAT["felt_black"])
    elif e["type"] in ("slab", "footing", "blinding") and "rect" in e:
        bc.rect_slab(e, mat, coll)
    elif e["type"] in ("wall", "sheetpile", "membrane", "drain_layer", "strip_footing") and "mullions" not in e and e.get("kind") not in ("clad", "lining"):
        ob = bc.oriented_box(e["id"], e["from"], e["to"], e["size"][0], z0, z1, mat, coll)
        (wx0, wy0), (wx1, wy1) = e["from"], e["to"]
        WL = math.hypot(wx1 - wx0, wy1 - wy0); ux, uy = (wx1 - wx0) / WL, (wy1 - wy0) / WL
        for k, op in enumerate(e.get("openings", [])):  # formed openings (windows, doors) cut with booleans
            cut_ob = bc.oriented_box(f"{e['id']}_op{k}", (wx0 + ux * op["s"][0], wy0 + uy * op["s"][0]), (wx0 + ux * op["s"][1], wy0 + uy * op["s"][1]),
                                     e["size"][0] + 1.0, op["z"][0], op["z"][1], mat, coll)
            cut_ob.hide_render = True; cut_ob.hide_viewport = True
            md = ob.modifiers.new(f"op{k}", "BOOLEAN"); md.operation = "DIFFERENCE"; md.object = cut_ob
    elif e["type"] == "wall" and "mullions" in e:  # divided glazing: glass + dark frames, mullions, transoms
        (wx0, wy0), (wx1, wy1) = e["from"], e["to"]; WL = math.hypot(wx1 - wx0, wy1 - wy0); ux, uy = (wx1 - wx0) / WL, (wy1 - wy0) / WL
        P = lambda s_: (wx0 + ux * s_, wy0 + uy * s_)
        ops_ = [o for o in e.get("openings", []) if o["type"] in ("door", "opening")]
        cuts_ = sorted({0.0, WL, *[v for o in ops_ for v in o["s"]]})
        fw, fd = 0.07, max(0.12, e["size"][0])
        for k, (sa, sb) in enumerate(zip(cuts_, cuts_[1:])):  # glass, minus door openings (glass continues above them)
            o_ = next((o for o in ops_ if o["s"][0] <= (sa + sb) / 2 <= o["s"][1]), None)
            za = z0 if o_ is None else o_["z"][1]
            if z1 - za > 0.05:
                bc.oriented_box(f"{e['id']}_g{k}", P(sa), P(sb), 0.03, za, z1, mat, coll)
            for zt in [z0, z1 - fw] + e.get("transoms", []):
                if o_ is None or zt >= o_["z"][1] - 0.01:
                    bc.oriented_box(f"{e['id']}_t{k}_{zt:.2f}", P(sa), P(sb), fd, zt, zt + fw, MAT["frame"], coll)
            if o_ is not None:  # door head
                bc.oriented_box(f"{e['id']}_head{k}", P(sa), P(sb), fd, o_["z"][1], o_["z"][1] + fw, MAT["frame"], coll)
        for k, s_ in enumerate([0.0] + e["mullions"] + [WL]):
            a_, b_ = max(0.0, s_ - fw / 2), min(WL, s_ + fw / 2)
            o_ = next((o for o in ops_ if o["s"][0] + 0.01 < s_ < o["s"][1] - 0.01), None)
            if o_ is not None:  # inside a door opening the mullion carries on above it only (the glass does too)
                if z1 - o_["z"][1] > 0.05:
                    bc.oriented_box(f"{e['id']}_m{k}", P(a_), P(b_), fd, o_["z"][1], z1, MAT["frame"], coll)
                continue
            bc.oriented_box(f"{e['id']}_m{k}", P(a_), P(b_), fd, z0, z1, MAT["frame"], coll)
    elif e["type"] == "wall" and e.get("kind") == "clad":  # black board-on-board: the wall + a top board every 0.3 m (real geometry, arrayed)
        ob = bc.oriented_box(e["id"], e["from"], e["to"], e["size"][0], z0, z1, mat, coll)
        (wx0, wy0), (wx1, wy1) = e["from"], e["to"]; WL = math.hypot(wx1 - wx0, wy1 - wy0); ux, uy = (wx1 - wx0) / WL, (wy1 - wy0) / WL
        mx_, my_ = (wx0 + wx1) / 2, (wy0 + wy1) / 2
        cx_, cy_ = min(((-17.95, -11.0), (21.25, 11.9)), key=lambda c_: math.hypot(c_[0] - mx_, c_[1] - my_))
        out_side = 1 if ((-uy) * (mx_ - cx_) + ux * (my_ - cy_)) > 0 else -1  # boards on the outside face only
        boards_ = []
        for side in (out_side,):
            nx_, ny_ = -uy * side * (e["size"][0] / 2 + 0.011), ux * side * (e["size"][0] / 2 + 0.011)
            bd = bc.oriented_box(f"{e['id']}_boards{side}", (wx0 + nx_, wy0 + ny_), (wx0 + nx_ + ux * 0.1, wy0 + ny_ + uy * 0.1), 0.022, z0, z1, mat, coll)
            arr = bd.modifiers.new("boards", "ARRAY"); arr.use_relative_offset = False; arr.use_constant_offset = True
            arr.constant_offset_displace = (ux * 0.3, uy * 0.3, 0); arr.count = max(1, int(WL / 0.3))
            boards_.append(bd)
        if e.get("openings"):
            for k, op in enumerate(e["openings"]):
                cut_ob = bc.oriented_box(f"{e['id']}_op{k}", (wx0 + ux * op["s"][0], wy0 + uy * op["s"][0]), (wx0 + ux * op["s"][1], wy0 + uy * op["s"][1]),
                                         e["size"][0] + 1.0, op["z"][0], op["z"][1], mat, coll)
                cut_ob.hide_render = True; cut_ob.hide_viewport = True
                md = ob.modifiers.new(f"op{k}", "BOOLEAN"); md.operation = "DIFFERENCE"; md.object = cut_ob
                for bd in boards_:  # the boards too (they ran across the W1 / W2 exit doors, 2026-11-06)
                    md = bd.modifiers.new(f"op{k}", "BOOLEAN"); md.operation = "DIFFERENCE"; md.object = cut_ob
    elif e["type"] == "column":
        (x, y), (w, d) = e["at"], e["size"]; bc.box(e["id"], x - w / 2, y - d / 2, z0, x + w / 2, y + d / 2, z1, mat, coll)
    elif e["type"] == "beam":
        (bx0, by0), (bx1, by1) = e["from"], e["to"]; L = math.hypot(bx1 - bx0, by1 - by0); d = z1 - z0
        c0, c1 = e.get("cantilever", (0, 0)); tip = e.get("tip_depth", d)
        if "cantilever" in e:  # tapered tails past both supports, top stays flat
            prof = [(-c0, z1), (L + c1, z1), (L + c1, z1 - (tip if c1 else d)), (L, z0), (0, z0), (-c0, z1 - (tip if c0 else d))]
        else:  # tapers root -> tip (outriggers)
            prof = [(0, z1), (L, z1), (L, z1 - tip), (0, z0)]
        bc.extrude_profile(e["id"], e["from"], e["to"], e["size"][0], prof, mat, coll)
    elif e["type"] == "stair_flight":
        (fx0, fy0), (fx1, fy1) = e["from"], e["to"]; L = math.hypot(fx1 - fx0, fy1 - fy0)
        n = e["risers"]; r = (z1 - z0) / n; g = L / (n - 1); wv = e["size"][1] * 1.3
        prof = [(0, z0)]
        for k in range(n):
            prof += [(k * g, z0 + (k + 1) * r), ((k + 1) * g if k < n - 1 else L, z0 + (k + 1) * r)]
        prof = prof[:-1] + [(L, z1 - wv), (0, z0 + r - wv)]
        bc.extrude_profile(e["id"], e["from"], e["to"], e["size"][0], prof, mat, coll)
    elif e["type"] == "spiral_stair":  # open helix: inner + outer steel stringers, oak treads, no centre post
        (cx, cy), (ri, ro) = e["center"], e["r"]; n = e["risers"]; r = (z1 - z0) / n; da = e["step_deg"]; a0 = e["a0"]
        for k, rr in (("in", ri), ("out", ro)):
            bc.helix_plate(f"{e['id']}_stringer_{k}", (cx, cy), rr, 0.025, 0.36, a0, a0 + da * n, z0 + r - 0.06, z1 - 0.06, mat, coll)
        for k in range(n):
            aa, ab = math.radians(a0 + da * k - 1), math.radians(a0 + da * (k + 1) + 1)
            pts = [(cx + rad * math.cos(t), cy + rad * math.sin(t)) for rad, t in ((ri, aa), (ro, aa), (ro, (aa + ab) / 2), (ro, ab), (ri, ab))]
            bc.poly_slab(f"{e['id']}_t{k}", pts, z0 + r * (k + 1) - 0.06, z0 + r * (k + 1), MAT["oak"], coll)
    elif e["type"] == "pad_footing":
        (x, y), (w, d) = e["at"], e["size"]; bc.box(e["id"], x - w / 2, y - d / 2, z0, x + w / 2, y + d / 2, z1, mat, coll)
    elif e["type"] == "anchor_field":  # one instanced bar per grid point
        bpy.ops.mesh.primitive_cylinder_add(radius=e["dia"] / 2, depth=z1 - z0, vertices=8, location=(0, 0, -1000))
        proto = bpy.context.object; proto.name = e["id"] + "_bar"; proto.data.materials.append(mat)
        for o in list(proto.users_collection):
            o.objects.unlink(proto)
        coll.objects.link(proto)
        pts = np.array(e["points"], float)
        holder = bc.mesh_from(e["id"], np.column_stack([pts, np.full(len(pts), (z0 + z1) / 2)]), np.zeros((0, 4), int), coll=coll)
        proto.parent = holder; proto.location = (0, 0, 0); holder.instance_type = "VERTS"
    elif e["type"] == "drain_pipe":
        p0, p1 = np.array(e["from"] + [z0]), np.array(e["to"] + [z0]); L = float(np.linalg.norm(p1 - p0))
        bpy.ops.mesh.primitive_cylinder_add(radius=e["dia"] / 2, depth=L, vertices=12, location=tuple((p0 + p1) / 2))
        o = bpy.context.object; o.name = e["id"]
        o.rotation_euler = (0, math.pi / 2, math.atan2(p1[1] - p0[1], p1[0] - p0[0]))
        o.data.materials.append(mat)
        for cc in list(o.users_collection):
            cc.objects.unlink(o)
        coll.objects.link(o)

