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
STRANDS, G, SPLASH = 110, 9.81, 30000   # (more drawn: the flow profile skips the gaps)
LEDGES, BOULDERS = 3, 9   # rocks the water hits: ledges jutting out of the face, boulders at the foot
LAYERS = ((0.0, 0.4, 1.6, 3.0, 1.1), (0.3, 0.3, 1.1, 2.4, 1.0), (0.65, 0.2, 0.8, 1.9, 0.85), (1.05, 0.12, 0.6, 1.4, 0.7),
          (1.5, 0.08, 0.4, 1.0, 0.6))   # (m behind the lip, share of the strands, launch speed m/s lo-hi, width x)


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
    ae = N.new("ShaderNodeMapRange"); ae.interpolation_type = "SMOOTHSTEP"; ae.inputs[1].default_value = 0.06; ae.inputs[2].default_value = 0.42   # glassy and dark over the lip for longer
    L.new(sp.outputs["Y"], ae.inputs[0])
    gl = N.new("ShaderNodeBsdfPrincipled"); gl.inputs["Base Color"].default_value = (1, 1, 1, 1); gl.inputs["Roughness"].default_value = 0.05
    gl.inputs["Transmission Weight"].default_value = 1.0; gl.inputs["IOR"].default_value = 1.333
    wm = N.new("ShaderNodeMixShader"); L.new(ae.outputs[0], wm.inputs[0]); L.new(gl.outputs[0], wm.inputs[1]); L.new(b.outputs[0], wm.inputs[2])
    # streaks along the strand: noise on (u * 9, v * 0.6) + per-strand offset (the UV's x carries it)
    sc = N.new("ShaderNodeMapping"); sc.inputs["Scale"].default_value = (3.0, 0.7, 1.0); L.new(uv.outputs[0], sc.inputs["Vector"])   # (9, 4.5 read as combed hair)
    nz = N.new("ShaderNodeTexNoise"); nz.inputs["Scale"].default_value = 3.0; nz.inputs["Detail"].default_value = 8; nz.inputs["Roughness"].default_value = 0.65
    L.new(sc.outputs[0], nz.inputs["Vector"])
    bl = N.new("ShaderNodeTexNoise"); bl.inputs["Scale"].default_value = 2.2; bl.inputs["Detail"].default_value = 5   # aerated clots
    blm = N.new("ShaderNodeMapping"); blm.inputs["Scale"].default_value = (1.5, 2.5, 1.0); L.new(uv.outputs[0], blm.inputs["Vector"]); L.new(blm.outputs[0], bl.inputs["Vector"])
    nzb = N.new("ShaderNodeMix"); nzb.data_type = "FLOAT"; nzb.inputs["Factor"].default_value = 0.45
    L.new(nz.outputs["Fac"], nzb.inputs[2]); L.new(bl.outputs["Fac"], nzb.inputs[3]); nz_out = nzb.outputs[0]
    # the threshold rises toward the bottom: the strand tears into threads and spray
    th = N.new("ShaderNodeMath"); th.operation = "MULTIPLY_ADD"; L.new(sp.outputs["Y"], th.inputs[0]); th.inputs[1].default_value = 0.15; th.inputs[2].default_value = 0.34   # (0.38: a thin veil in shade; 0.3: smooth as fabric)
    dd = N.new("ShaderNodeMath"); dd.operation = "SUBTRACT"; L.new(nz_out, dd.inputs[0]); L.new(th.outputs[0], dd.inputs[1])
    st = N.new("ShaderNodeMath"); st.operation = "MULTIPLY"; st.use_clamp = True; L.new(dd.outputs[0], st.inputs[0]); st.inputs[1].default_value = 11.0   # crisper threads + gaps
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
    pv = N.new("ShaderNodeVolumePrincipled"); pv.inputs["Color"].default_value = (0.92, 0.95, 0.96, 1); pv.inputs["Anisotropy"].default_value = 0.6   # forward scatter: the plume glows against the light
    pos = N.new("ShaderNodeNewGeometry"); sp = N.new("ShaderNodeSeparateXYZ"); L.new(pos.outputs["Position"], sp.inputs[0])
    hz = N.new("ShaderNodeMapRange"); hz.inputs[1].default_value = f["bot"]; hz.inputs[2].default_value = f["bot"] + 6.5
    hz.inputs[3].default_value = 1.0; hz.inputs[4].default_value = 0.0; L.new(sp.outputs["Z"], hz.inputs[0])
    dy = N.new("ShaderNodeMapRange"); dy.inputs[1].default_value = f["y"] - 1.0; dy.inputs[2].default_value = f["y"] - 9.0   # thins away from the falls
    dy.inputs[3].default_value = 1.0; dy.inputs[4].default_value = 0.0; L.new(sp.outputs["Y"], dy.inputs[0])
    nz = N.new("ShaderNodeTexNoise"); nz.inputs["Scale"].default_value = 0.6; nz.inputs["Detail"].default_value = 4; L.new(pos.outputs["Position"], nz.inputs["Vector"])
    nr = N.new("ShaderNodeMapRange"); nr.interpolation_type = "SMOOTHSTEP"; nr.inputs[1].default_value = 0.35; nr.inputs[2].default_value = 0.7
    L.new(nz.outputs["Fac"], nr.inputs[0])
    d1 = N.new("ShaderNodeMath"); d1.operation = "MULTIPLY"; L.new(hz.outputs[0], d1.inputs[0]); L.new(dy.outputs[0], d1.inputs[1])
    d2 = N.new("ShaderNodeMath"); d2.operation = "MULTIPLY"; L.new(d1.outputs[0], d2.inputs[0]); L.new(nr.outputs[0], d2.inputs[1])
    d3 = N.new("ShaderNodeMath"); d3.operation = "MULTIPLY"; L.new(d2.outputs[0], d3.inputs[0]); d3.inputs[1].default_value = 0.9
    L.new(d3.outputs[0], pv.inputs["Density"]); L.new(pv.outputs[0], out.inputs["Volume"])
    return m


def flow_profile(rng, hw):
    """How much water pours over each part of the lip: 4-5 main pours (Gaussian lobes) with dark wet rock between them
    where only a few thin rivulets run (falls_2), 0.12 .. 1."""
    cs = np.sort(rng.uniform(-hw * 0.8, hw * 0.8, rng.integers(3, 5)))
    ws = rng.uniform(1.0, 1.7, len(cs)); amp = rng.uniform(0.75, 1.0, len(cs))
    return lambda x: float(np.clip(0.07 + np.max(amp * np.exp(-((x - cs) / ws) ** 2)), 0, 1))   # (^4 cut the pours like pipes; base .12 + 5 lobes filled the lip)


def lip_profile(rng, hw):
    """The lip isn't a ruler edge: knots every ~0.8 m, each 0-0.35 m down (notches the water pours through)."""
    xs = np.arange(-hw - 1, hw + 1.6, 0.8); dz = rng.uniform(0, 0.35, len(xs)) * rng.uniform(0.3, 1.0, len(xs))
    return lambda x: float(np.interp(x, xs, dz))


def build(f, rng, coll, mat, tongue_mat, drop_mat):
    """Strands in LAYERS (depth behind the lip, share of strands, launch speed): the front ones are thrown farthest,
    so the curtain fans out into a thick body as it falls instead of one plane; each leaves the lip at its notch."""
    bm = bmesh.new(); uvl = bm.loops.layers.uv.new("UVMap")
    drop = f["top"] - f["bot"]; notch = lip_profile(rng, f["hw"]); flow = flow_profile(rng, f["hw"]); land = []
    boxes = rocks_in_fall(f, np.random.default_rng(len(f["name"]) * 7 + 1), coll, flow); hits = []   # own seed: the strands stay v050's
    for dyl, share, vlo, vhi, wmul in LAYERS:
        xs = np.sort(rng.uniform(-f["hw"] * 0.95, f["hw"] * 0.95, int(STRANDS * share)))
        for x0 in xs:
            q = flow(x0)
            if rng.random() > q or rng.random() < (abs(x0) / f["hw"]) ** 2 * 0.6:   # pours and gaps; thinner toward the sides
                continue
            w = rng.uniform(0.35, 1.2) * wmul * (0.35 + 0.65 * q); v0 = rng.uniform(vlo, vhi); uoff = rng.uniform(0, 50)   # (w: a rivulet in a gap, a sheet in a pour)
            z0 = f["top"] - notch(x0)
            for seg in trace(f, rng, f["x"] + x0, f["y"] - dyl, z0, v0, w, boxes, hits, land):
                n = len(seg) - 1
                rows = [[bm.verts.new((x - ww / 2, y, z)), bm.verts.new((x + ww / 2, y, z))] for x, y, z, ww, _v in seg]
                for k in range(n):
                    face = bm.faces.new((rows[k][0], rows[k][1], rows[k + 1][1], rows[k + 1][0]))
                    va, vb = seg[k][4], seg[k + 1][4]
                    for lp, (u, v) in zip(face.loops, ((0, va), (1, va), (1, vb), (0, vb))):
                        lp[uvl].uv = (uoff + u * 0.999, v)
    me = bpy.data.meshes.new(f"falls_strands_{f['name']}"); bm.to_mesh(me); bm.free()
    me.materials.append(mat)
    o = bpy.data.objects.new(me.name, me); coll.objects.link(o)
    # the tongue: one glassy sheet curling over the whole lip before it breaks into the strands
    bm = bmesh.new(); uvl = bm.loops.layers.uv.new("UVMap"); cols = 48; T0 = math.sqrt(2 * 1.4 / G); grid = []
    for c in range(cols + 1):
        x = -f["hw"] * 0.97 + 2 * f["hw"] * 0.97 * c / cols; z0 = f["top"] - notch(x); row = []
        for k in range(13):
            t = T0 * k / 12
            row.append(bm.verts.new((f["x"] + x, f["y"] + 0.25 - 1.6 * t - (0.25 if k == 0 else 0.0), z0 + (0.02 if k == 0 else -0.5 * G * t * t))))
        grid.append(row)
    for c in range(cols):
        if flow(-f["hw"] * 0.97 + 2 * f["hw"] * 0.97 * (c + 0.5) / cols) < 0.45:
            continue                                                     # no tongue over the gaps: dark rock there
        for k in range(12):
            face = bm.faces.new((grid[c][k], grid[c + 1][k], grid[c + 1][k + 1], grid[c][k + 1]))
            for lp, (u, v) in zip(face.loops, ((c / cols, k / 12), ((c + 1) / cols, k / 12), ((c + 1) / cols, (k + 1) / 12), (c / cols, (k + 1) / 12))):
                lp[uvl].uv = (u * 6, v)
    tm = bpy.data.meshes.new(f"falls_tongue_{f['name']}"); bm.to_mesh(tm); bm.free(); tm.materials.append(tongue_mat)
    for p_ in tm.polygons:
        p_.use_smooth = True
    coll.objects.link(bpy.data.objects.new(tm.name, tm))
    # the splash: droplets thrown up where the strands land, densest low, a few flung high
    L_ = np.array(land); n = SPLASH
    pick = L_[rng.integers(len(L_), size=n)]
    P = np.c_[pick[:, 0] + rng.normal(0, 0.45, n), pick[:, 1] + rng.normal(0, 0.9, n), f["bot"] + np.abs(rng.normal(0, 0.55, n)) ** 1.4 * 1.6]
    if hits:                                                            # bursts where the water smashes onto the rocks: thrown up and out, a cloud of drops
        H_ = np.array(hits); m_ = int(SPLASH * 0.6); hk = H_[rng.integers(len(H_), size=m_)]
        sz = hk[:, 3]                                                   # the burst's size: how far it fell before it hit
        P = np.r_[P, np.c_[hk[:, 0] + rng.normal(0, 0.35, m_) * sz, hk[:, 1] - np.abs(rng.normal(0, 0.5, m_)) * sz,
                           hk[:, 2] + np.abs(rng.normal(0, 0.45, m_)) ** 1.3 * sz]]
        n = len(P)
    pm = bpy.data.meshes.new(f"falls_splash_{f['name']}"); pm.from_pydata([tuple(p_) for p_ in P], [], [])
    r = pm.attributes.new("radius", "FLOAT", "POINT"); r.data.foreach_set("value", (rng.uniform(0.004, 0.02, n) * (1 + (rng.random(n) < 0.05) * 2)).astype(np.float32))
    po = bpy.data.objects.new(pm.name, pm); coll.objects.link(po)
    plunge(f, rng, coll, L_)
    g = bpy.data.node_groups.get("falls_points") or _points_nodes(drop_mat)
    po.modifiers.new("points", "NODES").node_group = g


def rocks_in_fall(f, rng, coll, flow):
    """What the water hits (falls_2: it runs down a broken face and smashes on rock, not a clean drop): 2-3 ledges
    jutting out of the face under the pours (each a granite block) and a pile of boulders at the foot, half out of the
    plunge. Returns their boxes (x0, x1, y_front, y_back, z_top, kind)."""
    import rocks as R
    drop = f["top"] - f["bot"]; bm = bmesh.new(); boxes = []
    wet = bm.verts.layers.float.new("wet")
    def block(cx, cy, cz, sx, sy, sz, kind):
        me_ = R.block_mesh(rng, "falls_blk")
        co = np.array([v.co[:] for v in me_.vertices]); lo, hi = co.min(0), co.max(0)
        co = (co - (lo + hi) / 2) / (hi - lo) * (sx, sy, sz) + (cx, cy, cz)
        vs = [bm.verts.new(tuple(c)) for c in co]
        for v in vs:
            v[wet] = 1.0
        for p_ in me_.polygons:
            try:
                bm.faces.new([vs[i] for i in p_.vertices])
            except ValueError:
                pass
        bpy.data.meshes.remove(me_)
        boxes.append((cx - sx / 2, cx + sx / 2, cy - sy / 2, cy + sy / 2, cz + sz / 2, kind))
    # ledges: under the pours, at 30-75 % of the drop, jutting 0.8-2 m out of the face (the face: about the lip's line)
    for k in range(LEDGES):
        x = rng.uniform(-f["hw"] * 0.8, f["hw"] * 0.8)
        if flow(x) < 0.4:
            x = -x
        zt = f["top"] - drop * rng.uniform(0.35, 0.7); wx = rng.uniform(1.4, 3.0); hz = rng.uniform(0.8, 1.6)
        tf = math.sqrt(2 * (f["top"] - zt) / G); front = 2.6 * tf + rng.uniform(0.1, 0.5)   # out past the curtain's front there: the water lands ON it (inside the curtain it hid)
        block(f["x"] + x, f["y"] + 0.5 - (front + 0.5) / 2, zt - hz / 2, wx, front + 0.5, hz, 0)
    # boulders at the foot, where the curtain lands (1.5-3.5 m out from the lip), tops 0.2-1.2 m out of the pool
    for k in range(BOULDERS):
        x = rng.uniform(-f["hw"] * 0.9, f["hw"] * 0.9); s_ = rng.uniform(0.9, 2.2)
        block(f["x"] + x, f["y"] - rng.uniform(1.2, 3.8), f["bot"] + rng.uniform(0.2, 1.0) - s_ * 0.4, s_ * rng.uniform(1.0, 1.5), s_, s_ * 0.8, 1)
    me = bpy.data.meshes.new(f"falls_rocks_{f['name']}"); bm.to_mesh(me); bm.free()
    for p_ in me.polygons:
        p_.use_smooth = False
    rock = bpy.data.materials.get("gorge_rock")
    if rock:
        me.materials.append(rock)
    o = bpy.data.objects.new(me.name, me); coll.objects.link(o)
    bv = o.modifiers.new("bevel", "BEVEL"); bv.width = 0.06; bv.segments = 2
    return boxes


def trace(f, rng, x, y, z, v0, w, boxes, hits, land, v_start=0.0):
    """One strand down the fall: a ballistic arc until it meets a rock; there it bursts (a hit, for the spray) and what's
    left spills off the rock's front edge, wider and white, slower; down to the pool. Returns its segments, each a list
    of rows (x, y, z, width, v) with v the aeration (0 glassy at the lip .. 1 torn spray)."""
    segs = []; sway = rng.normal(0, 0.1); fell = 0.0
    while True:
        rows = []; t = 0.0; dt = 0.03; hit = None
        while True:
            yy = y - v0 * t; zz = z - 0.5 * G * t * t
            k = min(1.0, v_start + (fell + z - zz) / (f["top"] - f["bot"]) * (1 - v_start))
            rows.append((x + sway * t * t, yy, zz, w * (1 + 1.0 * k ** 1.5), k))
            if zz < f["bot"] - 0.3:
                land.append((x, yy)); break
            for bx in boxes:
                if bx[0] < x < bx[1] and bx[2] < yy < bx[3] and zz <= bx[4] < zz + G * t * dt + 0.2 and t > 0.05:
                    hit = bx; break
            if hit:
                break
            t += dt
        if len(rows) > 1:
            segs.append(rows)
        if not hit:
            return segs
        drop_h = (z - hit[4]) + 0.3
        hits.append((x, rows[-1][1], hit[4], min(1.1, 0.35 + drop_h * 0.15)))   # (0.6 + 0.35 h: a white wall of spray)
        if hit[5] == 1:                                                  # a boulder at the foot: it smashes there, the pool takes the rest
            land.append((x, rows[-1][1])); return segs
        fell += z - hit[4]; z = hit[4] + 0.05; y = hit[2] - 0.05      # spills off the ledge's front edge
        v0 = rng.uniform(0.5, 1.3); w = w * rng.uniform(1.2, 1.6); v_start = max(rows[-1][4], 0.55)
        x += rng.normal(0, 0.15)


def plunge(f, rng, coll, land):
    """The boil where it lands: a foam surface just over the pool, heaped into a soft mound along the landing line
    (up to 0.4 m), its white torn into clots and lace further out, fading 6-7 m downstream."""
    yl = float(np.median(land[:, 1])); x0, x1 = f["x"] - f["hw"] - 1.0, f["x"] + f["hw"] + 1.0
    nx, ny = 110, 120; ys = np.linspace(yl - 16.0, f["y"] + 0.2, ny); xs = np.linspace(x0, x1, nx)
    bm = bmesh.new(); vs = []; fl = bm.verts.layers.float.new("near")   # (a layer added after the verts invalidates them)
    fe = bm.verts.layers.float.new("edge")
    sstep = lambda t: 0.0 if t <= 0 else 1.0 if t >= 1 else t * t * (3 - 2 * t)
    for y in ys:
        row = []
        for x in xs:
            near = math.exp(-abs(y - yl) / 2.2) * (1.0 if abs(x - f["x"]) < f["hw"] else 0.35)
            h = 0.4 * near * (0.6 + 0.4 * math.sin(x * 2.3 + y * 1.7) * math.sin(x * 0.9 - y * 2.9))
            v = bm.verts.new((x, y, f["bot"] + 0.03 + h))
            v[fe] = sstep(min(x - x0, x1 - x) / 2.0) * sstep((y - ys[0]) / 6.0)
            v[fl] = math.exp(-abs(y - yl) / 6.5) * (1.0 if abs(x - f["x"]) < f["hw"] * 1.05 else 0.45)   # (2.6 m: a thin line from a camera this low)
            row.append(v)
        vs.append(row)
    for j in range(ny - 1):
        for i in range(nx - 1):
            bm.faces.new((vs[j][i], vs[j][i + 1], vs[j + 1][i + 1], vs[j + 1][i]))
    me = bpy.data.meshes.new(f"falls_plunge_{f['name']}"); bm.to_mesh(me); bm.free()
    for p_ in me.polygons:
        p_.use_smooth = True
    me.materials.append(bpy.data.materials.get("falls_foam") or foam_material())
    o = bpy.data.objects.new(me.name, me); coll.objects.link(o)
    sd = o.modifiers.new("sub", "SUBSURF"); sd.levels = sd.render_levels = 2


def foam_material():
    """Aerated white water: bright, rough, a little subsurface; clotted (cells + noise), solid where 'near' is high."""
    m = bpy.data.materials.new("falls_foam"); m.use_nodes = True
    N, L = m.node_tree.nodes, m.node_tree.links; out = N["Material Output"]; b = N["Principled BSDF"]
    b.inputs["Base Color"].default_value = (0.9, 0.94, 0.95, 1); b.inputs["Roughness"].default_value = 0.5
    b.inputs["Subsurface Weight"].default_value = 0.5; b.inputs["Subsurface Radius"].default_value = (0.2, 0.3, 0.35)
    gm = N.new("ShaderNodeNewGeometry"); at = N.new("ShaderNodeAttribute"); at.attribute_name = "near"
    vo = N.new("ShaderNodeTexVoronoi"); vo.inputs["Scale"].default_value = 3.5; vo.inputs["Randomness"].default_value = 1.0
    wn = N.new("ShaderNodeTexNoise"); wn.inputs["Scale"].default_value = 1.2; wn.inputs["Detail"].default_value = 4
    L.new(gm.outputs["Position"], wn.inputs["Vector"])
    wv = N.new("ShaderNodeVectorMath"); wv.operation = "MULTIPLY_ADD"; L.new(wn.outputs["Color"], wv.inputs[0]); wv.inputs[1].default_value = (0.6, 0.6, 0.6)
    L.new(gm.outputs["Position"], wv.inputs[2]); L.new(wv.outputs[0], vo.inputs["Vector"])
    nz = N.new("ShaderNodeTexNoise"); nz.inputs["Scale"].default_value = 2.5; nz.inputs["Detail"].default_value = 8; L.new(gm.outputs["Position"], nz.inputs["Vector"])
    cl = N.new("ShaderNodeMath"); cl.operation = "MULTIPLY"; L.new(vo.outputs["Distance"], cl.inputs[0]); L.new(nz.outputs["Fac"], cl.inputs[1])
    # coverage: threshold falls as 'near' rises (solid white at the landing line, clots and lace further out)
    th = N.new("ShaderNodeMath"); th.operation = "MULTIPLY_ADD"; L.new(at.outputs["Fac"], th.inputs[0]); th.inputs[1].default_value = -0.55; th.inputs[2].default_value = 0.3
    thf = N.new("ShaderNodeMath"); thf.operation = "MAXIMUM"; L.new(th.outputs[0], thf.inputs[0]); thf.inputs[1].default_value = 0.035   # (below 0 the whole patch went a white veil)
    dd = N.new("ShaderNodeMath"); dd.operation = "SUBTRACT"; L.new(cl.outputs[0], dd.inputs[0]); L.new(thf.outputs[0], dd.inputs[1])
    a1 = N.new("ShaderNodeMath"); a1.operation = "MULTIPLY"; a1.use_clamp = True; L.new(dd.outputs[0], a1.inputs[0]); a1.inputs[1].default_value = 6.0
    ed = N.new("ShaderNodeAttribute"); ed.attribute_name = "edge"                          # fades out at the patch's edges
    a1e = N.new("ShaderNodeMath"); a1e.operation = "MULTIPLY"; L.new(a1.outputs[0], a1e.inputs[0]); L.new(ed.outputs["Fac"], a1e.inputs[1]); a1 = a1e
    a2 = N.new("ShaderNodeMath"); a2.operation = "MULTIPLY"; L.new(a1.outputs[0], a2.inputs[0]); a2.inputs[1].default_value = 0.95
    bp = N.new("ShaderNodeBump"); bp.inputs["Strength"].default_value = 0.6; bp.inputs["Distance"].default_value = 0.03
    L.new(cl.outputs[0], bp.inputs["Height"]); L.new(bp.outputs[0], b.inputs["Normal"])
    tp = N.new("ShaderNodeBsdfTransparent"); mx = N.new("ShaderNodeMixShader")
    L.new(a2.outputs[0], mx.inputs[0]); L.new(tp.outputs[0], mx.inputs[1]); L.new(b.outputs[0], mx.inputs[2])
    L.new(mx.outputs[0], out.inputs["Surface"])
    return m


def _points_nodes(mat):
    g = bpy.data.node_groups.new("falls_points", "GeometryNodeTree"); N, L = g.nodes, g.links
    g.interface.new_socket("Geometry", in_out="INPUT", socket_type="NodeSocketGeometry")
    g.interface.new_socket("Geometry", in_out="OUTPUT", socket_type="NodeSocketGeometry")
    gi, go = N.new("NodeGroupInput"), N.new("NodeGroupOutput")
    ra = N.new("GeometryNodeInputNamedAttribute"); ra.data_type = "FLOAT"; ra.inputs["Name"].default_value = "radius"
    mp = N.new("GeometryNodeMeshToPoints"); L.new(gi.outputs[0], mp.inputs["Mesh"]); L.new(ra.outputs["Attribute"], mp.inputs["Radius"])
    sm = N.new("GeometryNodeSetMaterial"); sm.inputs["Material"].default_value = mat; L.new(mp.outputs[0], sm.inputs["Geometry"])
    L.new(sm.outputs[0], go.inputs[0])
    return g


def tongue_material():
    m = bpy.data.materials.new("falls_tongue"); m.use_nodes = True
    N, L = m.node_tree.nodes, m.node_tree.links; out = N["Material Output"]; N.remove(N["Principled BSDF"])
    gl = N.new("ShaderNodeBsdfGlossy"); gl.inputs["Roughness"].default_value = 0.04
    tl = N.new("ShaderNodeBsdfTranslucent"); tl.inputs["Color"].default_value = (0.55, 0.75, 0.7, 1)
    tw = N.new("ShaderNodeBsdfPrincipled"); tw.inputs["Base Color"].default_value = (0.9, 0.94, 0.95, 1); tw.inputs["Roughness"].default_value = 0.4
    lw = N.new("ShaderNodeLayerWeight"); lw.inputs["Blend"].default_value = 0.35
    m1 = N.new("ShaderNodeMixShader"); L.new(lw.outputs["Fresnel"], m1.inputs[0]); L.new(tl.outputs[0], m1.inputs[1]); L.new(gl.outputs[0], m1.inputs[2])
    uv = N.new("ShaderNodeUVMap"); sp = N.new("ShaderNodeSeparateXYZ"); L.new(uv.outputs[0], sp.inputs[0])
    sc = N.new("ShaderNodeMapping"); sc.inputs["Scale"].default_value = (5.0, 0.8, 1.0); L.new(uv.outputs[0], sc.inputs["Vector"])
    nz = N.new("ShaderNodeTexNoise"); nz.inputs["Scale"].default_value = 3.0; nz.inputs["Detail"].default_value = 6; L.new(sc.outputs[0], nz.inputs["Vector"])
    wh = N.new("ShaderNodeMapRange"); wh.interpolation_type = "SMOOTHSTEP"; L.new(sp.outputs["Y"], wh.inputs[0])
    wh.inputs[1].default_value = 0.35; wh.inputs[2].default_value = 1.0                     # it whitens as it falls (late: the lip stays glassy)
    wn = N.new("ShaderNodeMath"); wn.operation = "MULTIPLY"; L.new(wh.outputs[0], wn.inputs[0]); L.new(nz.outputs["Fac"], wn.inputs[1])
    wn2 = N.new("ShaderNodeMath"); wn2.operation = "MULTIPLY"; wn2.use_clamp = True; L.new(wn.outputs[0], wn2.inputs[0]); wn2.inputs[1].default_value = 1.8
    m2 = N.new("ShaderNodeMixShader"); L.new(wn2.outputs[0], m2.inputs[0]); L.new(m1.outputs[0], m2.inputs[1]); L.new(tw.outputs[0], m2.inputs[2])
    fa = N.new("ShaderNodeMapRange"); fa.interpolation_type = "SMOOTHSTEP"; L.new(sp.outputs["Y"], fa.inputs[0])
    fa.inputs[1].default_value = 0.55; fa.inputs[2].default_value = 1.0; fa.inputs[3].default_value = 1.0; fa.inputs[4].default_value = 0.0
    br = N.new("ShaderNodeMath"); br.operation = "MULTIPLY"; L.new(fa.outputs[0], br.inputs[0])            # torn at its end
    nb = N.new("ShaderNodeMath"); nb.operation = "ADD"; L.new(nz.outputs["Fac"], nb.inputs[0]); nb.inputs[1].default_value = 0.35
    L.new(nb.outputs[0], br.inputs[1])
    brc = N.new("ShaderNodeMath"); brc.operation = "MINIMUM"; L.new(br.outputs[0], brc.inputs[0]); brc.inputs[1].default_value = 0.92
    tp = N.new("ShaderNodeBsdfTransparent")
    m3 = N.new("ShaderNodeMixShader"); L.new(brc.outputs[0], m3.inputs[0]); L.new(tp.outputs[0], m3.inputs[1]); L.new(m2.outputs[0], m3.inputs[2])
    L.new(m3.outputs[0], out.inputs["Surface"])
    return m


def drop_material():
    m = bpy.data.materials.new("falls_drops"); m.use_nodes = True; b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (0.92, 0.95, 0.96, 1); b.inputs["Roughness"].default_value = 0.15
    b.inputs["Transmission Weight"].default_value = 0.55; b.inputs["IOR"].default_value = 1.333
    return m


def mist(f, coll):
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
    mat = strand_material(); tmat = tongue_material(); dmat = drop_material(); rng = np.random.default_rng(5)
    for f in falls():
        build(f, rng, coll, mat, tmat, dmat); mist(f, coll)
    sc.cycles.transparent_max_bounces = max(sc.cycles.transparent_max_bounces, 64)
    sc.cycles.volume_bounces = max(sc.cycles.volume_bounces, 2)
