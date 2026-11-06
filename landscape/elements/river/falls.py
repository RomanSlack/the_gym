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
FILM, FACE_LEAN, BOULDERS = True, 0.09, 4   # the water as a film down a rock face (FILM) leaning out 9 cm per m; boulders at the foot
SIDE_STREAMS = ((-4.65, 1.0), (-3.9, 0.6), (5.35, 0.8))   # (m from the falls' centre, width): water spilling down the side stones' faces
PLATE, PLATE_EMIT, PLATE_KEY = True, 0.25, (0.07, 0.5)   # the water as photo plates (the tutorials' way); the photo's own light; the key (black .. white)
FACE_DARK = 0.4                               # the soaked face behind the water, darker than the wet walls
WAKE_M = 1.6                                  # a knob's dark wake fades over this many m of 0.6 bump below it
FILM_FLOW, FILM_T = 0.55, 0.75                # the film's coverage: + flow in the pours, - the threshold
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
    d3 = N.new("ShaderNodeMath"); d3.operation = "MULTIPLY"; L.new(d2.outputs[0], d3.inputs[0]); d3.inputs[1].default_value = 0.3   # (0.9 veiled the film milky)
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
    film_face(f, rng, coll, flow, land)                                  # the water runs down a rock face (falls_2), not free noodles
    for dyl, share, vlo, vhi, wmul in (LAYERS if not FILM else ()):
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
                wob = 0.06 * math.sin(k * 0.8 + uoff) + sway * (k / 32) ** 2
                ww = w * (1 + 1.2 * (k / 32) ** 1.5)                   # spreads as it falls, faster near the bottom
                rows.append([bm.verts.new((f["x"] + x0 - ww / 2 + wob, y, z)), bm.verts.new((f["x"] + x0 + ww / 2 + wob, y, z))])
            land.append((f["x"] + x0, f["y"] - dyl - v0 * T))
            for k in range(32):
                face = bm.faces.new((rows[k][0], rows[k][1], rows[k + 1][1], rows[k + 1][0]))
                for lp, (u, v) in zip(face.loops, ((0, k / 32), (1, k / 32), (1, (k + 1) / 32), (0, (k + 1) / 32))):
                    lp[uvl].uv = (uoff + u * 0.999, v)
    me = bpy.data.meshes.new(f"falls_strands_{f['name']}"); bm.to_mesh(me); bm.free()
    me.materials.append(mat)
    o = bpy.data.objects.new(me.name, me); coll.objects.link(o)
    # the tongue: one glassy sheet curling over the whole lip before it breaks into the strands
    bm = bmesh.new(); uvl = bm.loops.layers.uv.new("UVMap"); cols = 48; T0 = math.sqrt(2 * (0.9 if FILM else 1.4) / G); grid = []; tv = 0.6 if FILM else 1.6
    for c in range(cols + 1):
        x = -f["hw"] * 0.97 + 2 * f["hw"] * 0.97 * c / cols; z0 = f["top"] - notch(x); row = []
        for k in range(13):
            t = T0 * k / 12
            row.append(bm.verts.new((f["x"] + x, f["y"] + 0.25 - tv * t - ((1.3 if PLATE else 0.25) if k == 0 else 0.0), z0 + ((0.2 if PLATE else 0.02) if k == 0 else -0.5 * G * t * t))))   # (PLATE: back over the rock lip, which stands 0.17 m proud of the water: Roman's "black edge")
        grid.append(row)
    for c in range(cols):
        if PLATE or flow(-f["hw"] * 0.97 + 2 * f["hw"] * 0.97 * (c + 0.5) / cols) < 0.45:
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
    pm = bpy.data.meshes.new(f"falls_splash_{f['name']}"); pm.from_pydata([tuple(p_) for p_ in P], [], [])
    r = pm.attributes.new("radius", "FLOAT", "POINT"); r.data.foreach_set("value", (rng.uniform(0.003, 0.012, n) * (1 + (rng.random(n) < 0.05) * 2)).astype(np.float32))
    po = bpy.data.objects.new(pm.name, pm); coll.objects.link(po)
    plunge(f, rng, coll, L_)
    g = bpy.data.node_groups.get("falls_points") or _points_nodes(drop_mat)
    po.modifiers.new("points", "NODES").node_group = g


def _field(rng, shape, sz, sx):
    from scipy import ndimage
    r = ndimage.gaussian_filter(rng.normal(size=shape), (sz, sx), mode="wrap"); return r / r.std()


def film_face(f, rng, coll, flow, land):
    """falls_2 read closely: a steep knobbly granite face under the lip (vertical columns + knobs, leaning out a little
    toward the foot) and the water a thin lace film running down it: whiter where it pours over a knob, holes where the
    rock shows, thin in the gaps between the pours. Then 3-5 boulders at the foot for it to smash on."""
    drop = f["top"] - f["bot"]; nx, nz = 300, 220
    xs = np.linspace(-f["hw"] - 0.6, f["hw"] + 0.6, nx); zs = np.linspace(f["top"] - 0.05, f["bot"] - 0.6, nz)
    dzc = (zs[0] - zs[-1]) / nz; dxc = (xs[-1] - xs[0]) / nx
    cols_ = _field(rng, (nz, nx), 1.4 / dzc, 0.35 / dxc); knobs = _field(rng, (nz, nx), 0.09 / dzc, 0.09 / dxc)   # (0.35 m knobs: a few big blobs)
    fine = _field(rng, (nz, nx), 0.1 / dzc, 0.1 / dxc)
    out = 0.28 * cols_ + 0.12 * knobs + 0.03 * fine                       # protrusion toward the camera (m)
    from scipy import ndimage
    bump = out - ndimage.gaussian_filter(out, (0.25 / dzc, 0.25 / dxc)); bump = np.clip(bump / (2 * bump.std()), -1, 1)
    wake = bump.copy()                                                  # the water parts round a knob and leaves a dark trail under it (falls_2's long dark gaps)
    for i in range(1, nz):
        wake[i] = np.maximum(wake[i], wake[i - 1] - dzc / WAKE_M)
    down = (f["top"] - zs)[:, None] / drop
    yface = f["y"] - 0.3 - FACE_LEAN * down * drop - out                # (the lip's line, leaning out toward the foot)
    X = np.broadcast_to(f["x"] + xs[None, :], (nz, nx)); Z = np.broadcast_to(zs[:, None], (nz, nx))
    def grid_obj(name, Y, mat, attrs, Zo=None):
        me = bpy.data.meshes.new(name); V = np.c_[X.ravel(), Y.ravel(), (Z if Zo is None else Zo).ravel()]
        idx = np.arange(nz * nx).reshape(nz, nx)
        F = np.c_[idx[:-1, :-1].ravel(), idx[:-1, 1:].ravel(), idx[1:, 1:].ravel(), idx[1:, :-1].ravel()]
        me.from_pydata(V.tolist(), [], F.tolist())
        for k, v in attrs.items():
            me.attributes.new(k, "FLOAT", "POINT").data.foreach_set("value", np.ascontiguousarray(v, np.float32).ravel())
        for p_ in me.polygons:
            p_.use_smooth = True
        if mat:
            me.materials.append(mat)
        o = bpy.data.objects.new(name, me); coll.objects.link(o); return o
    lipf = np.clip(1 - (f["top"] - zs) / 0.5, 0, 1)[:, None]; overf = np.clip(1 - (f["top"] - zs) / 0.7, 0, 1)[:, None] ** 2
    yface_d = yface + (lipf * 0.75 + overf * 1.5 if PLATE else 0.0)     # its top tucked back under the plates' drape (it stood in front: the dark band at the top)
    grid_obj(f"falls_face_{f['name']}", yface_d, face_material(), {"wet": np.ones((nz, nx))},
             np.broadcast_to(zs[:, None], yface.shape) + (overf * 0.4 if PLATE else 0.0))
    fl = (0.3 + 0.7 * np.array([flow(x) for x in xs]))[None, :] * np.ones((nz, 1))   # thin lace even between the pours (falls_2: water across the whole face)
    sep = 0.04 + 0.25 * down ** 1.5 * fl                                 # the film lifts off the rock as it speeds up
    yfilm = yface - sep - 0.08 * np.clip(bump, 0, 1)                    # and boils up over the knobs
    edge = np.clip((f["hw"] + 0.3 - np.abs(xs)) / 0.8, 0, 1)[None, :] * np.ones((nz, 1))
    if PLATE:
        plates(f, xs, zs, yface, grid_obj)
    else:
        grid_obj(f"falls_film_{f['name']}", yfilm, film_material(), {"flow": fl * edge, "bump": bump, "wake": wake, "down": down * np.ones((1, nx))})
    # where it lands: along the foot, in the pours
    yb = float(np.median(yface[-1])) - 0.4
    for x in rng.uniform(-f["hw"], f["hw"], 400):
        if rng.random() < flow(x):
            land.append((f["x"] + x, yb - abs(rng.normal(0, 0.4))))
    boulders(f, rng, coll, yb, land)
    if PLATE:
        for dx, w in SIDE_STREAMS:
            side_stream(f, f["x"] + dx, w, rng, coll, land)


def boulders(f, rng, coll, yb, land):
    """Rounded granite boulders at the foot, half out of the boil (falls_2: one dark boulder in the white); the water
    smashes on them: more landing points (spray) round each."""
    bm = bmesh.new(); from mathutils import Vector
    for k in range(BOULDERS):
        x = f["x"] + rng.uniform(-f["hw"] * 0.85, f["hw"] * 0.85); y = yb - rng.uniform(0.3, 2.8); r = rng.uniform(0.45, 1.1)
        g = bmesh.ops.create_icosphere(bm, subdivisions=3, radius=1.0)
        sq = (rng.uniform(1.0, 1.5), rng.uniform(0.9, 1.3), rng.uniform(0.6, 0.85))
        for v in g["verts"]:
            v.co = v.co * (1 + rng.normal(0, 0.06)); v.co = Vector((v.co.x * r * sq[0], v.co.y * r * sq[1], v.co.z * r * sq[2]))
            v.co += Vector((x, y, f["bot"] + rng.uniform(0.15, 0.55) - r * sq[2] * 0.5))
        for _ in range(int(160 * r)):
            land.append((x + rng.normal(0, r * 0.6), y + rng.normal(0, r * 0.4)))
    me = bpy.data.meshes.new(f"falls_boulders_{f['name']}"); bm.to_mesh(me); bm.free()
    me.attributes.new("wet", "FLOAT", "POINT").data.foreach_set("value", np.ones(len(me.vertices), np.float32))
    for p_ in me.polygons:
        p_.use_smooth = True
    rock = bpy.data.materials.get("gorge_rock")
    if rock:
        me.materials.append(rock)
    coll.objects.link(bpy.data.objects.new(me.name, me))


def plates(f, xs, zs, yface, grid_obj):
    """The way the waterfall tutorials do it (Grant Abbitt, Blender Shenanigans, Artof JoseVega): a photo of real falling
    water on a dark background, its brightness as the alpha (colour ramp), on a plane hugging the rock and bent over the
    lip; a second plate in front for depth. Our photos are generated (gpt-image-2 from falls_2: landscape/imagegen/falls_tex_v1)."""
    from scipy import ndimage
    nz, nx = yface.shape
    u = (xs - xs[0]) / (xs[-1] - xs[0])
    v = np.interp(zs, [f["bot"] - 0.15, f["top"] + 0.05], [0.07, 0.91])  # the photo's water: 9-93 % down the frame
    UV = np.stack(np.broadcast_arrays(u[None, :], v[:, None]), -1)
    ys = ndimage.gaussian_filter(yface, (6, 6))                          # over the columns, not into every knob
    down = ((f["top"] - zs) / (f["top"] - f["bot"]))[:, None]
    lip = np.clip(1 - (f["top"] - zs) / 0.5, 0, 1)[:, None]             # bent back over the lip
    for name, img, dy, gain in (("whole", "falls_el_whole.png", 0.12, 1.0), ("curtain", "falls_el_curtain.png", 0.45, 0.45)):
        Y = ys - dy - 0.25 * down ** 1.5 + lip * (0.35 + dy)
        over = np.clip(1 - (f["top"] - zs) / 0.7, 0, 1)[:, None] ** 2      # its top drapes up and back over the rock lip (it stands 0.17 m proud of the water: the black edge)
        Y = Y + over * 1.4; Zo = np.broadcast_to(zs[:, None], Y.shape) + over * 0.45   # (0.9 back, 0.3 up: the lip rock still showed)
        o = grid_obj(f"falls_plate_{name}_{f['name']}", Y, plate_material(img, gain), {}, Zo)
        uvl = o.data.uv_layers.new(name="UVMap"); lu = np.array([l_.vertex_index for l_ in o.data.loops])
        uvl.data.foreach_set("uv", UV.reshape(-1, 2)[lu].astype(np.float32).ravel())


def side_stream(f, x, w, rng, coll, land):
    """Water spilling off the side rocks (falls_2: it splashes onto the stones at the edges and runs down their faces
    in separate streams, not swallowed behind them): the front face of whatever stands at x, found by casting toward
    the falls from downstream every 0.2 m of height, and a narrow photo plate hanging 12 cm in front of it."""
    from mathutils import Vector
    from scipy import ndimage
    dg = bpy.context.evaluated_depsgraph_get(); sc = bpy.context.scene
    zs = np.linspace(f["top"] + 0.05, f["bot"] - 0.3, 40); ys = []
    for z in zs:
        o_ = Vector((x, f["y"] - 5.0, z)); yy = f["y"] - 0.3        # (from 14 m out it hit the side walls first)
        for _ in range(6):
            hit, loc, _n, _i, ob, _m = sc.ray_cast(dg, o_, Vector((0, 1, 0)), distance=7.0)
            if not hit or loc.y > f["y"] + 2:
                break
            if not ob.name.startswith(("falls_", "water", "river")):
                yy = loc.y; break
            o_ = loc + Vector((0, 0.02, 0))
        ys.append(yy - 0.12)
    print("side stream", round(x, 2), np.round(ys[::5], 2), flush=True)
    ys = ndimage.median_filter(np.array(ys), 5); ys = ndimage.gaussian_filter1d(ys, 1.5)
    nx = 8; xs = np.linspace(x - w / 2, x + w / 2, nx)
    bm = bmesh.new(); uvl = bm.loops.layers.uv.new("UVMap"); u0 = rng.choice([0.03, 0.12, 0.85]); rows = []
    for k, z in enumerate(zs):
        rows.append([bm.verts.new((xx + 0.04 * math.sin(k * 0.5), ys[k], z)) for xx in xs])
    vv = np.interp(zs, [f["bot"] - 0.15, f["top"] + 0.05], [0.07, 0.91])
    for k in range(len(zs) - 1):
        for i in range(nx - 1):
            face = bm.faces.new((rows[k][i], rows[k][i + 1], rows[k + 1][i + 1], rows[k + 1][i]))
            for lp, (a_, b_) in zip(face.loops, ((i, k), (i + 1, k), (i + 1, k + 1), (i, k + 1))):
                lp[uvl].uv = (u0 + 0.1 * a_ / (nx - 1), vv[b_])
    me = bpy.data.meshes.new(f"falls_side_{f['name']}_{x:.1f}"); bm.to_mesh(me); bm.free()
    for p_ in me.polygons:
        p_.use_smooth = True
    me.materials.append(bpy.data.materials.get("falls_plate_falls_el_whole.png") or plate_material("falls_el_whole.png", 1.0))
    coll.objects.link(bpy.data.objects.new(me.name, me))
    for _ in range(int(120 * w)):
        land.append((x + rng.normal(0, w * 0.5), ys[-1] - abs(rng.normal(0, 0.5))))


def plate_material(img, gain):
    m = bpy.data.materials.new(f"falls_plate_{img}"); m.use_nodes = True
    N, L = m.node_tree.nodes, m.node_tree.links; out = N["Material Output"]; b = N["Principled BSDF"]
    tx = N.new("ShaderNodeTexImage"); tx.image = bpy.data.images.load(str(HERE / "maps" / img), check_existing=True); tx.extension = "CLIP"
    uv = N.new("ShaderNodeUVMap"); L.new(uv.outputs[0], tx.inputs["Vector"])
    L.new(tx.outputs["Color"], b.inputs["Base Color"]); b.inputs["Roughness"].default_value = 0.45
    L.new(tx.outputs["Color"], b.inputs["Emission Color"]); b.inputs["Emission Strength"].default_value = PLATE_EMIT   # (JoseVega: the photo's own light, so it reads in shade)
    bw = N.new("ShaderNodeRGBToBW"); L.new(tx.outputs["Color"], bw.inputs[0])
    cr = N.new("ShaderNodeMapRange"); L.new(bw.outputs[0], cr.inputs[0]); cr.inputs[1].default_value = PLATE_KEY[0]; cr.inputs[2].default_value = PLATE_KEY[1]
    cr.inputs[4].default_value = gain                                    # the colour ramp: black -> clear, white -> water
    # fade the plate's sides (Shenanigans: the edges of a plane give it away)
    sp = N.new("ShaderNodeSeparateXYZ"); L.new(uv.outputs[0], sp.inputs[0])
    e1 = N.new("ShaderNodeMapRange"); L.new(sp.outputs["X"], e1.inputs[0]); e1.inputs[1].default_value = 0.0; e1.inputs[2].default_value = 0.04
    e2 = N.new("ShaderNodeMapRange"); L.new(sp.outputs["X"], e2.inputs[0]); e2.inputs[1].default_value = 1.0; e2.inputs[2].default_value = 0.96
    a1 = _m(N, L, "MULTIPLY", cr.outputs[0], e1.outputs[0]); a2 = _m(N, L, "MULTIPLY", a1, e2.outputs[0])
    tp = N.new("ShaderNodeBsdfTransparent"); mx = N.new("ShaderNodeMixShader")
    L.new(a2, mx.inputs[0]); L.new(tp.outputs[0], mx.inputs[1]); L.new(b.outputs[0], mx.inputs[2]); L.new(mx.outputs[0], out.inputs["Surface"])
    return m


def face_material():
    """The rock behind the water: the gorge rock, soaked: near black and glossy (falls_2; as gorge_rock alone it read
    pale grey behind the lace)."""
    src = bpy.data.materials.get("gorge_rock")
    if not src:
        return None
    m = bpy.data.materials.get("falls_face") or src.copy()
    if m.name == "falls_face":
        return m
    m.name = "falls_face"; N, L = m.node_tree.nodes, m.node_tree.links
    b = next(n for n in N if n.bl_idname == "ShaderNodeBsdfPrincipled")
    lk = b.inputs["Base Color"].links[0]; src_s = lk.from_socket; L.remove(lk)
    mul = N.new("ShaderNodeMix"); mul.data_type = "RGBA"; mul.blend_type = "MULTIPLY"; mul.inputs["Factor"].default_value = 1.0
    mul.inputs["B"].default_value = (FACE_DARK, FACE_DARK, FACE_DARK, 1); L.new(src_s, mul.inputs["A"]); L.new(mul.outputs["Result"], b.inputs["Base Color"])
    for l_ in list(b.inputs["Roughness"].links):
        L.remove(l_)
    b.inputs["Roughness"].default_value = 0.12
    return m


def film_material():
    """The water film: aerated white (subsurface), its coverage = streams drawn down the face (noise stretched along z)
    + a lace of holes (voronoi edges), thickest in the pours, whiter over the knobs, glassy over the first ~8 %."""
    m = bpy.data.materials.get("falls_film")
    if m:
        return m
    m = bpy.data.materials.new("falls_film"); m.use_nodes = True
    N, L = m.node_tree.nodes, m.node_tree.links; out = N["Material Output"]; b = N["Principled BSDF"]
    b.inputs["Base Color"].default_value = (0.92, 0.95, 0.96, 1); b.inputs["Roughness"].default_value = 0.35
    b.inputs["Subsurface Weight"].default_value = 0.5; b.inputs["Subsurface Radius"].default_value = (0.2, 0.3, 0.35)
    M = lambda op, a_, b_=None: _m(N, L, op, a_, b_)
    at = lambda n: (lambda a_: (setattr(a_, "attribute_name", n), a_.outputs["Fac"])[1])(N.new("ShaderNodeAttribute"))
    fl, bu, dn, wk = at("flow"), at("bump"), at("down"), at("wake")
    gm = N.new("ShaderNodeNewGeometry"); sp = N.new("ShaderNodeSeparateXYZ"); L.new(gm.outputs["Position"], sp.inputs[0])
    def tex(sx, sz, kind="noise"):
        cv = N.new("ShaderNodeCombineXYZ"); L.new(M("MULTIPLY", sp.outputs["X"], sx), cv.inputs[0]); L.new(M("MULTIPLY", sp.outputs["Z"], sz), cv.inputs[1])
        if kind == "noise":
            t_ = N.new("ShaderNodeTexNoise"); t_.inputs["Scale"].default_value = 1.0; t_.inputs["Detail"].default_value = 8; t_.inputs["Roughness"].default_value = 0.6
            L.new(cv.outputs[0], t_.inputs["Vector"]); return t_.outputs["Fac"], t_.outputs["Color"]
        wn = N.new("ShaderNodeTexNoise"); wn.inputs["Scale"].default_value = 1.5; L.new(cv.outputs[0], wn.inputs["Vector"])
        wv = N.new("ShaderNodeVectorMath"); wv.operation = "MULTIPLY_ADD"; L.new(wn.outputs["Color"], wv.inputs[0]); wv.inputs[1].default_value = (0.6, 0.6, 0.6); L.new(cv.outputs[0], wv.inputs[2])
        t_ = N.new("ShaderNodeTexVoronoi"); t_.feature = "DISTANCE_TO_EDGE"; L.new(wv.outputs[0], t_.inputs["Vector"]); return t_.outputs["Distance"], None
    s1, _ = tex(2.2, 0.22); s2, _ = tex(7.0, 0.6); s3, _ = tex(22.0, 0.9)   # long streams down the face + finer streams + threads (falls_2: hundreds of fine crisp threads)
    streams = M("ADD", M("ADD", M("MULTIPLY", s1, 0.4), M("MULTIPLY", s2, 0.25)), M("MULTIPLY", s3, 0.35))
    sh = N.new("ShaderNodeMapRange"); L.new(s3, sh.inputs[0]); sh.inputs[3].default_value = 0.6; sh.inputs[4].default_value = 1.0   # the white shaded thread by thread, not flat paint
    shc = N.new("ShaderNodeMix"); shc.data_type = "RGBA"; shc.blend_type = "MULTIPLY"; shc.inputs["Factor"].default_value = 1.0
    shc.inputs["A"].default_value = (0.92, 0.95, 0.96, 1); L.new(sh.outputs[0], shc.inputs["B"]); L.new(shc.outputs["Result"], b.inputs["Base Color"])
    lace, _ = tex(2.6, 0.55, "voronoi")                                  # the net, its holes long down the face
    # coverage: streams + flow + knobs - threshold; the lace cuts holes (wider down the face)
    c1 = M("ADD", M("MULTIPLY", streams, 1.0), M("MULTIPLY", fl, FILM_FLOW))
    c2 = M("ADD", c1, M("MULTIPLY", bu, -0.25))                        # thicker in the grooves between the knobs
    cov = M("MULTIPLY", M("SUBTRACT", c2, FILM_T), 5.0); cov = _clamp(N, L, cov)   # (x6: solid white paint)
    hole = _clamp(N, L, M("ADD", M("MULTIPLY", M("SUBTRACT", M("SUBTRACT", 0.4, M("MULTIPLY", dn, 0.2)), lace), 6.0), 0.15))   # small lace holes, soft (x14 cut them out like cookie dough)
    kn = N.new("ShaderNodeMapRange"); kn.interpolation_type = "SMOOTHSTEP"; L.new(wk, kn.inputs[0]); kn.inputs[1].default_value = 0.4; kn.inputs[2].default_value = 0.55
    kn.inputs[3].default_value = 1.0; kn.inputs[4].default_value = 0.0   # the big dark holes: where a knob of rock pushes through the water (falls_2)
    a_ = _clamp(N, L, M("MULTIPLY", M("MULTIPLY", cov, _clamp(N, L, hole)), kn.outputs[0]))
    gl = N.new("ShaderNodeBsdfPrincipled"); gl.inputs["Base Color"].default_value = (1, 1, 1, 1); gl.inputs["Roughness"].default_value = 0.05
    gl.inputs["Transmission Weight"].default_value = 1.0; gl.inputs["IOR"].default_value = 1.333
    ae = N.new("ShaderNodeMapRange"); ae.interpolation_type = "SMOOTHSTEP"; L.new(dn, ae.inputs[0]); ae.inputs[1].default_value = 0.0; ae.inputs[2].default_value = 0.12
    wm = N.new("ShaderNodeMixShader"); L.new(ae.outputs[0], wm.inputs[0]); L.new(gl.outputs[0], wm.inputs[1]); L.new(b.outputs[0], wm.inputs[2])
    tp = N.new("ShaderNodeBsdfTransparent"); mx = N.new("ShaderNodeMixShader")
    L.new(a_, mx.inputs[0]); L.new(tp.outputs[0], mx.inputs[1]); L.new(wm.outputs[0], mx.inputs[2]); L.new(mx.outputs[0], out.inputs["Surface"])
    return m


def _m(N, L, op, a_, b_=None):
    n = N.new("ShaderNodeMath"); n.operation = op
    for i, v in enumerate((a_, b_)):
        if v is None:
            continue
        if isinstance(v, (int, float)):
            n.inputs[i].default_value = v
        else:
            L.new(v, n.inputs[i])
    return n.outputs[0]


def _clamp(N, L, s_):
    n = N.new("ShaderNodeClamp"); L.new(s_, n.inputs[0]); return n.outputs[0]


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
    wh.inputs[1].default_value = 0.08 if PLATE else 0.35; wh.inputs[2].default_value = 0.5 if PLATE else 1.0   # it whitens as it falls (PLATE: soon, the glassy band read as a glass shelf)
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
