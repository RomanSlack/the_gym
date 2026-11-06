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
STRANDS, G, SPLASH, CLUMPS = 58, 9.81, 30000, 450   # (more drawn: the flow profile skips the gaps; 110 strands spreading 2.2x stacked ~5 deep at the foot: a milky wall, no holes) CLUMPS: per m of strand width per s of fall
SHUTTER = 0.7   # frames at 24 fps: ~1/35 s: falling water streaks 15-25 cm, the pool stays sharp (0.4: the clots froze into grey gravel; 1.5: silk)
LACE_OPEN = 0.26   # how far the holes in the falling sheet open by its foot
LAYERS = ((0.0, 0.4, 1.6, 3.0, 1.1), (0.3, 0.3, 1.1, 2.4, 1.0), (0.65, 0.2, 0.8, 1.9, 0.85), (1.05, 0.06, 0.6, 1.4, 0.7),
          (1.5, 0.03, 0.4, 1.0, 0.6))   # (m behind the lip, share of the strands, launch speed m/s lo-hi, width x)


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
    # lace (falls_2: the white is a net torn by long dark holes, the rock showing through): voronoi cells stretched
    # down the strand, the white on their borders, the holes opening wider as the water falls and tears apart
    lm = N.new("ShaderNodeMapping"); lm.inputs["Scale"].default_value = (4.0, 6.0, 1.0); L.new(uv.outputs[0], lm.inputs["Vector"])
    lw = N.new("ShaderNodeVectorMath"); lw.operation = "MULTIPLY_ADD"; L.new(nz.outputs["Color"], lw.inputs[0]); lw.inputs[1].default_value = (0.5, 0.5, 0.5); L.new(lm.outputs[0], lw.inputs[2])
    vo = N.new("ShaderNodeTexVoronoi"); vo.feature = "DISTANCE_TO_EDGE"; vo.inputs["Scale"].default_value = 1.0; L.new(lw.outputs[0], vo.inputs["Vector"])
    hr = N.new("ShaderNodeMath"); hr.operation = "MULTIPLY_ADD"; L.new(sp.outputs["Y"], hr.inputs[0]); hr.inputs[1].default_value = LACE_OPEN; hr.inputs[2].default_value = 0.03
    hd = N.new("ShaderNodeMath"); hd.operation = "SUBTRACT"; L.new(hr.outputs[0], hd.inputs[0]); L.new(vo.outputs["Distance"], hd.inputs[1])
    hm = N.new("ShaderNodeMath"); hm.operation = "MULTIPLY"; hm.use_clamp = True; L.new(hd.outputs[0], hm.inputs[0]); hm.inputs[1].default_value = 25.0
    hs = N.new("ShaderNodeMath"); hs.operation = "MAXIMUM"; L.new(hm.outputs[0], hs.inputs[0]); L.new(st.outputs[0], hs.inputs[1])   # threads + lace
    hl = N.new("ShaderNodeMath"); hl.operation = "MULTIPLY"; L.new(hs.outputs[0], hl.inputs[0]); L.new(hm.outputs[0], hl.inputs[1])
    hx = N.new("ShaderNodeMath"); hx.operation = "MAXIMUM"; L.new(hl.outputs[0], hx.inputs[0]); L.new(hm.outputs[0], hx.inputs[1])
    al = N.new("ShaderNodeMath"); al.operation = "MULTIPLY"; L.new(hx.outputs[0], al.inputs[0]); L.new(e3.outputs[0], al.inputs[1])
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
    d3 = N.new("ShaderNodeMath"); d3.operation = "MULTIPLY"; L.new(d2.outputs[0], d3.inputs[0]); d3.inputs[1].default_value = 0.35   # (0.9 veiled the falls grey)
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
    drop = f["top"] - f["bot"]; notch = lip_profile(rng, f["hw"]); flow = flow_profile(rng, f["hw"]); land = []; arcs = []
    for dyl, share, vlo, vhi, wmul in LAYERS:
        xs = np.sort(rng.uniform(-f["hw"] * 0.95, f["hw"] * 0.95, int(STRANDS * share)))
        for x0 in xs:
            q = flow(x0)
            if rng.random() > q or rng.random() < (abs(x0) / f["hw"]) ** 2 * 0.6:   # pours and gaps; thinner toward the sides
                continue
            w = rng.uniform(0.35, 1.2) * wmul * (0.35 + 0.65 * q); v0 = rng.uniform(vlo, vhi); uoff = rng.uniform(0, 50)   # (w: a rivulet in a gap, a sheet in a pour)
            z0 = f["top"] - notch(x0); T = math.sqrt(2 * (z0 - f["bot"] + 0.3) / G)
            sway = rng.normal(0, 0.12)                                  # a strand drifts sideways a little as it falls
            rows = []
            for k in range(33):
                t = T * k / 32
                y = f["y"] - dyl - v0 * t; z = z0 - 0.5 * G * t * t
                wob = 0.02 * math.sin(k * 0.8 + uoff) + sway * (k / 32) ** 2
                ww = w * (1 + 0.5 * (k / 32) ** 1.5)                   # spreads as it falls, faster near the bottom
                rows.append([bm.verts.new((f["x"] + x0 - ww / 2 + wob, y, z)), bm.verts.new((f["x"] + x0 + ww / 2 + wob, y, z))])
            land.append((f["x"] + x0, f["y"] - dyl - v0 * T))
            arcs.append((f["x"] + x0, f["y"] - dyl, z0, v0, T, w, q))
            for k in range(32):
                face = bm.faces.new((rows[k][0], rows[k][1], rows[k + 1][1], rows[k + 1][0]))
                for lp, (u, v) in zip(face.loops, ((0, k / 32), (1, k / 32), (1, (k + 1) / 32), (0, (k + 1) / 32))):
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
        if flow(-f["hw"] * 0.97 + 2 * f["hw"] * 0.97 * (c + 0.5) / cols) < 0.3:
            continue                                                     # no tongue over the gaps: dark rock there (its edges fade: cut at 0.45 they read as glass slabs)
        for k in range(12):
            face = bm.faces.new((grid[c][k], grid[c + 1][k], grid[c + 1][k + 1], grid[c][k + 1]))
            for lp, (u, v) in zip(face.loops, ((c / cols, k / 12), ((c + 1) / cols, k / 12), ((c + 1) / cols, (k + 1) / 12), (c / cols, (k + 1) / 12))):
                lp[uvl].uv = (u * 6, v)
    tm = bpy.data.meshes.new(f"falls_tongue_{f['name']}"); bm.to_mesh(tm); bm.free(); tm.materials.append(tongue_mat)
    fa = tm.attributes.new("flow", "FLOAT", "POINT")
    fa.data.foreach_set("value", np.array([np.clip((flow(v.co.x - f["x"]) - 0.3) / 0.4, 0, 1) for v in tm.vertices], np.float32))
    for p_ in tm.polygons:
        p_.use_smooth = True
    coll.objects.link(bpy.data.objects.new(tm.name, tm))
    # the splash: droplets thrown up where the strands land, densest low, a few flung high
    L_ = np.array(land); n = SPLASH
    pick = L_[rng.integers(len(L_), size=n)]
    P = np.c_[pick[:, 0] + rng.normal(0, 0.45, n), pick[:, 1] + rng.normal(0, 0.9, n), f["bot"] + np.abs(rng.normal(0, 0.55, n)) ** 1.4 * 1.6]
    pm = bpy.data.meshes.new(f"falls_splash_{f['name']}"); pm.from_pydata([tuple(p_) for p_ in P], [], [])
    r = pm.attributes.new("radius", "FLOAT", "POINT"); r.data.foreach_set("value", (rng.uniform(0.004, 0.02, n) * (1 + (rng.random(n) < 0.05) * 2)).astype(np.float32))
    po = bpy.data.objects.new(pm.name, pm); coll.objects.link(po)
    # thrown up and out: each droplet moving (the shutter streaks it)
    sv = np.c_[rng.normal(0, 1.5, n), -np.abs(rng.normal(1.0, 1.5, n)), rng.normal(0.5, 2.0, n)]
    pm.attributes.new("velocity", "FLOAT_VECTOR", "POINT").data.foreach_set("vector", sv.astype(np.float32).ravel())
    plunge(f, rng, coll, L_)
    g = bpy.data.node_groups.get("falls_points") or _points_nodes(drop_mat)
    po.modifiers.new("points", "NODES").node_group = g
    clumps(f, rng, coll, arcs)


def clumps(f, rng, coll, arcs):
    """The falling water itself as aerated clots (a real fall isn't a sheet: it breaks into jets and clumps that tear
    apart as they speed up), each moving at its arc's speed so the camera's shutter streaks it: the water rushes.
    Few at the lip (still one glassy tongue), more and bigger and looser toward the bottom."""
    P, V, R = [], [], []
    for x, y0, z0, v0, T, w, q in arcs:
        n = int(CLUMPS * w * q * (0.5 + T))
        t = T * (0.25 + 0.75 * rng.random(n) ** 0.6)                    # more low down (the tongue owns the lip)
        k = t / T
        ww = w * (1 + 0.5 * k ** 1.5)
        dx = rng.normal(0, 0.3, n) * ww; dy = rng.normal(0, 0.05 + 0.25 * k, n)   # tears out of the sheet as it falls
        P.append(np.c_[x + dx, y0 - v0 * t + dy, z0 - 0.5 * G * t * t + rng.normal(0, 0.05, n)])
        V.append(np.c_[rng.normal(0, 0.3, n), -v0 + rng.normal(0, 0.3, n), -G * t + rng.normal(0, 0.4, n)])
        R.append(rng.uniform(0.012, 0.035, n) * (1 + 1.6 * k) * (1 + (rng.random(n) < 0.08) * 1.5))
    P, V, R = np.concatenate(P), np.concatenate(V), np.concatenate(R)
    pm = bpy.data.meshes.new(f"falls_clumps_{f['name']}"); pm.vertices.add(len(P)); pm.vertices.foreach_set("co", P.astype(np.float32).ravel())
    pm.attributes.new("radius", "FLOAT", "POINT").data.foreach_set("value", R.astype(np.float32))
    pm.attributes.new("velocity", "FLOAT_VECTOR", "POINT").data.foreach_set("vector", V.astype(np.float32).ravel())
    o = bpy.data.objects.new(pm.name, pm); coll.objects.link(o)
    g = bpy.data.node_groups.get("falls_clump_points") or _points_nodes(None, "falls_clump_points", white=True)
    o.modifiers.new("points", "NODES").node_group = g
    print("falls clumps:", f["name"], len(P), flush=True)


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
            v[fl] = math.exp(-abs(y - yl) / 9.0) * (1.0 if abs(x - f["x"]) < f["hw"] * 1.05 else 0.45)   # (2.6 m: a thin line from a camera this low)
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
    fs = N.new("ShaderNodeVectorMath"); fs.operation = "MULTIPLY"; L.new(gm.outputs["Position"], fs.inputs[0]); fs.inputs[1].default_value = (1.0, 0.3, 1.0)   # clots drawn out downstream: the foam streams away
    L.new(fs.outputs[0], wv.inputs[2]); L.new(wv.outputs[0], vo.inputs["Vector"])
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


def _points_nodes(mat, name="falls_points", white=False):
    if white:
        mat = clump_material()
    g = bpy.data.node_groups.new(name, "GeometryNodeTree"); N, L = g.nodes, g.links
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
    fl = N.new("ShaderNodeAttribute"); fl.attribute_name = "flow"
    bf = N.new("ShaderNodeMath"); bf.operation = "MULTIPLY"; L.new(brc.outputs[0], bf.inputs[0]); L.new(fl.outputs["Fac"], bf.inputs[1]); brc = bf
    tp = N.new("ShaderNodeBsdfTransparent")
    m3 = N.new("ShaderNodeMixShader"); L.new(brc.outputs[0], m3.inputs[0]); L.new(tp.outputs[0], m3.inputs[1]); L.new(m2.outputs[0], m3.inputs[2])
    L.new(m3.outputs[0], out.inputs["Surface"])
    return m


def clump_material():
    """Aerated water in the air: white, scattering inside (bubbles), a little glassy sheen."""
    m = bpy.data.materials.new("falls_clump"); m.use_nodes = True; b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (0.95, 0.97, 0.98, 1); b.inputs["Roughness"].default_value = 0.3
    N, L = m.node_tree.nodes, m.node_tree.links
    tl = N.new("ShaderNodeBsdfTranslucent"); tl.inputs["Color"].default_value = (0.9, 0.95, 0.95, 1)   # backlit, the light comes through (as Principled alone: grey gravel)
    mx = N.new("ShaderNodeMixShader"); mx.inputs[0].default_value = 0.5; L.new(b.outputs[0], mx.inputs[1]); L.new(tl.outputs[0], mx.inputs[2])
    L.new(mx.outputs[0], N["Material Output"].inputs["Surface"])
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
    sc.render.use_motion_blur = True; sc.render.motion_blur_shutter = SHUTTER   # moving things carry a velocity: they streak
