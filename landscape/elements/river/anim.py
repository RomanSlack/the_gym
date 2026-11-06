"""Animation (river element, last in RIVER_EL; Roman 2026-11-06: "the water and trees in the wind and the river moving,
the splashing"): everything already built gets time.

  falls     the photo plates flow: the tutorials' scrolling texture (Corza, Blender Shenanigans: the mapping driven by
            #frame), as two copies half a cycle apart crossfaded (a flowmap), so it never jumps back; still at the lip
  water     the river's waves drift downstream + evolve (4D noise, W = time); the foam and mist textures evolve
  splash    each droplet flies a ballistic arc from its spot, on its own phase
  wind      ferns and the trees' prototypes sway, more toward their tips (a noise gust field moving across the gorge)

studio.py renders frames 1..ANIM_FRAMES when called with `anim`.
"""
import bpy

FPS = 24
VIDEO_FRAMES = 241                   # the clips' length (10 s at 24 fps)
FLOW_RATE, FLOW_STEP = 2.0, 0.22    # crossfade cycles per s; how far (UV) the photo slides per cycle (0.44 v/s ~ 3.7 m/s)
DRIFT = 1.1                          # the river's waves drift downstream (m/s, toward -y)
EVOLVE = 0.35                        # how fast the noise patterns change (W per s)
WIND_FERN, WIND_TREE = 0.07, 0.025   # sway (m per m of height)


def time_value(N):
    v = N.new("ShaderNodeValue"); d = v.outputs[0].driver_add("default_value").driver
    d.type = "SCRIPTED"; d.expression = f"frame / {FPS}"
    return v.outputs[0]


def _m(N, L, op, a, b=None):
    n = N.new("ShaderNodeMath"); n.operation = op
    for i, x in enumerate((a, b)):
        if x is None:
            continue
        if isinstance(x, (int, float)):
            n.inputs[i].default_value = x
        else:
            L.new(x, n.inputs[i])
    return n.outputs[0]


def video_plates():
    """The tutorials' best way (Grant Abbitt, Artof JoseVega: real footage on the plane): our photo plates animated into
    10 s clips (Kling i2v, padded 16:9: landscape/imagegen/falls_tex_v1/*loop_0.mp4), keyed the same way."""
    from pathlib import Path
    done = set(); maps = Path(__file__).resolve().parent / "maps"
    for m in bpy.data.materials:
        if not m.name.startswith("falls_plate_"):
            continue
        N, L = m.node_tree.nodes, m.node_tree.links
        tx = next(n for n in N if n.bl_idname == "ShaderNodeTexImage")
        mv = maps / (Path(tx.image.filepath).stem + ".mp4")
        if not mv.exists():
            continue
        im = bpy.data.images.load(str(mv), check_existing=True); im.source = "MOVIE"
        tx.image = im; iu = tx.image_user
        iu.frame_duration = VIDEO_FRAMES; iu.frame_start = 1; iu.frame_offset = 0; iu.use_auto_refresh = True; iu.use_cyclic = True
        uvsrc = tx.inputs["Vector"].links[0].from_socket                 # the photo sits in the middle 1536 of the padded 1820 px
        sp = N.new("ShaderNodeSeparateXYZ"); L.new(uvsrc, sp.inputs[0]); cv = N.new("ShaderNodeCombineXYZ")
        L.new(_m(N, L, "ADD", _m(N, L, "MULTIPLY", sp.outputs["X"], 1536 / 1820), 142 / 1820), cv.inputs[0]); L.new(sp.outputs["Y"], cv.inputs[1])
        L.new(cv.outputs[0], tx.inputs["Vector"]); done.add(m.name)
    print("video plates:", sorted(done), flush=True)
    return done


def flow_plates(skip=()):
    for m in bpy.data.materials:
        if not m.name.startswith("falls_plate_") or m.name in skip:
            continue
        N, L = m.node_tree.nodes, m.node_tree.links
        tx = next(n for n in N if n.bl_idname == "ShaderNodeTexImage")
        uvsrc = tx.inputs["Vector"].links[0].from_socket
        users = [l_.to_socket for l_ in tx.outputs["Color"].links]
        t = time_value(N); sp = N.new("ShaderNodeSeparateXYZ"); L.new(uvsrc, sp.inputs[0])
        still = N.new("ShaderNodeMapRange"); L.new(sp.outputs["Y"], still.inputs[0])      # no slide at the lip (v 0.91), full by v 0.75
        still.inputs[1].default_value = 0.91; still.inputs[2].default_value = 0.75
        cols, ws = [], []
        for k in (0.0, 0.5):
            ph = _m(N, L, "FRACT", _m(N, L, "ADD", _m(N, L, "MULTIPLY", t, FLOW_RATE), k))
            w = _m(N, L, "SUBTRACT", 1.0, _m(N, L, "ABSOLUTE", _m(N, L, "SUBTRACT", 1.0, _m(N, L, "MULTIPLY", ph, 2.0))))
            off = _m(N, L, "MULTIPLY", _m(N, L, "MULTIPLY", ph, FLOW_STEP), still.outputs[0])
            cv = N.new("ShaderNodeCombineXYZ"); L.new(sp.outputs["X"], cv.inputs[0]); L.new(_m(N, L, "ADD", sp.outputs["Y"], off), cv.inputs[1])
            t2 = N.new("ShaderNodeTexImage"); t2.image = tx.image; t2.extension = tx.extension; L.new(cv.outputs[0], t2.inputs["Vector"])
            cols.append(t2.outputs["Color"]); ws.append(w)
        mx = N.new("ShaderNodeMix"); mx.data_type = "RGBA"; L.new(ws[1], mx.inputs["Factor"])
        L.new(cols[0], mx.inputs["A"]); L.new(cols[1], mx.inputs["B"])
        for u in users:
            L.new(mx.outputs["Result"], u)


def evolve_shaders():
    for m in bpy.data.materials:
        if not m.use_nodes or not m.name.startswith(("falls_foam", "falls_mist", "river_clear")):
            continue
        N, L = m.node_tree.nodes, m.node_tree.links; t = None
        for n in list(N):
            if n.bl_idname in ("ShaderNodeTexNoise", "ShaderNodeTexVoronoi"):
                t = t or time_value(N)
                if n.bl_idname == "ShaderNodeTexNoise":
                    n.noise_dimensions = "4D"
                else:
                    n.voronoi_dimensions = "4D"
                L.new(_m(N, L, "MULTIPLY", t, EVOLVE), n.inputs["W"])


def drift_waves():
    g = bpy.data.node_groups.get("river_waves")
    if not g:
        return
    N, L = g.nodes, g.links
    st = N.new("GeometryNodeInputSceneTime")
    pos = next(n for n in N if n.bl_idname == "GeometryNodeInputPosition")
    sh = N.new("ShaderNodeVectorMath"); sh.operation = "MULTIPLY_ADD"
    L.new(st.outputs["Seconds"], sh.inputs[0]); sh.inputs[1].default_value = (0.0, DRIFT, 0.0); L.new(pos.outputs[0], sh.inputs[2])
    for l_ in list(pos.outputs[0].links):
        if l_.to_node.bl_idname == "ShaderNodeVectorMath" and l_.to_node != sh:   # the noises' inputs (not Set Position; not the shift itself: a cycle emptied the river)
            to = l_.to_socket; L.remove(l_); L.new(sh.outputs[0], to)
    for n in N:
        if n.bl_idname == "ShaderNodeTexNoise":
            n.noise_dimensions = "4D"
            mm = N.new("ShaderNodeMath"); mm.operation = "MULTIPLY"; L.new(st.outputs["Seconds"], mm.inputs[0]); mm.inputs[1].default_value = EVOLVE
            L.new(mm.outputs[0], n.inputs["W"])


def splash():
    """falls_points: Mesh to Points -> + a ballistic offset per droplet: v random (up 1-3.5 m/s, out 0-1.5), phase random,
    t = fract(time / 0.9 + phase) * 0.9 s."""
    g = bpy.data.node_groups.get("falls_points")
    if not g:
        return
    N, L = g.nodes, g.links
    mp = next(n for n in N if n.bl_idname == "GeometryNodeMeshToPoints")
    nxt = mp.outputs[0].links[0].to_socket
    st = N.new("GeometryNodeInputSceneTime")
    def rnd(lo, hi, seed):
        r = N.new("FunctionNodeRandomValue"); r.data_type = "FLOAT"; r.inputs["Min"].default_value = lo; r.inputs["Max"].default_value = hi
        r.inputs["Seed"].default_value = seed; return r.outputs["Value"]
    ph = _m(N, L, "FRACT", _m(N, L, "ADD", _m(N, L, "DIVIDE", st.outputs["Seconds"], 0.9), rnd(0, 1, 1)))
    tt = _m(N, L, "MULTIPLY", ph, 0.9)
    vx, vy, vz = rnd(-1.0, 1.0, 2), rnd(-1.5, 0.2, 3), rnd(1.0, 3.5, 4)
    oz = _m(N, L, "SUBTRACT", _m(N, L, "MULTIPLY", vz, tt), _m(N, L, "MULTIPLY", _m(N, L, "MULTIPLY", tt, tt), 4.9))
    cv = N.new("ShaderNodeCombineXYZ")
    L.new(_m(N, L, "MULTIPLY", vx, tt), cv.inputs[0]); L.new(_m(N, L, "MULTIPLY", vy, tt), cv.inputs[1]); L.new(oz, cv.inputs[2])
    sp = N.new("GeometryNodeSetPosition"); L.new(mp.outputs[0], sp.inputs["Geometry"]); L.new(cv.outputs[0], sp.inputs["Offset"])
    L.new(sp.outputs[0], nxt)


def wind_group():
    g = bpy.data.node_groups.new("river_wind", "GeometryNodeTree"); N, L = g.nodes, g.links
    g.interface.new_socket("Geometry", in_out="INPUT", socket_type="NodeSocketGeometry")
    s = g.interface.new_socket("Amount", in_out="INPUT", socket_type="NodeSocketFloat")
    g.interface.new_socket("Geometry", in_out="OUTPUT", socket_type="NodeSocketGeometry")
    gi, go = N.new("NodeGroupInput"), N.new("NodeGroupOutput")
    pos = N.new("GeometryNodeInputPosition"); st = N.new("GeometryNodeInputSceneTime")
    oi = N.new("GeometryNodeObjectInfo"); oi.inputs["Object"].default_value = None
    sep = N.new("ShaderNodeSeparateXYZ"); L.new(pos.outputs[0], sep.inputs[0])
    h = N.new("ShaderNodeMath"); h.operation = "MAXIMUM"; L.new(sep.outputs["Z"], h.inputs[0]); h.inputs[1].default_value = 0.0
    hh = N.new("ShaderNodeMath"); hh.operation = "POWER"; L.new(h.outputs[0], hh.inputs[0]); hh.inputs[1].default_value = 1.5   # tips move most
    # a gust field moving across: noise on (position * 0.4 + time * (0.8, 0.3)), W = time
    so = N.new("GeometryNodeSelfObject"); oinf = N.new("GeometryNodeObjectInfo"); L.new(so.outputs[0], oinf.inputs["Object"])
    wp = N.new("ShaderNodeVectorMath"); wp.operation = "ADD"; L.new(pos.outputs[0], wp.inputs[0]); L.new(oinf.outputs["Location"], wp.inputs[1])
    mv = N.new("ShaderNodeVectorMath"); mv.operation = "MULTIPLY_ADD"; L.new(wp.outputs[0], mv.inputs[0]); mv.inputs[1].default_value = (0.4, 0.4, 0.4)
    sc = N.new("ShaderNodeVectorMath"); sc.operation = "SCALE"; L.new(st.outputs["Seconds"], sc.inputs["Scale"]); sc.inputs[0].default_value = (0.8, 0.3, 0.0)
    L.new(sc.outputs[0], mv.inputs[2])
    nz = N.new("ShaderNodeTexNoise"); nz.noise_dimensions = "4D"; nz.inputs["Scale"].default_value = 1.0; nz.inputs["Detail"].default_value = 2
    L.new(mv.outputs[0], nz.inputs["Vector"]); L.new(st.outputs["Seconds"], nz.inputs["W"])
    c = N.new("ShaderNodeVectorMath"); c.operation = "SUBTRACT"; L.new(nz.outputs["Color"], c.inputs[0]); c.inputs[1].default_value = (0.5, 0.5, 0.5)
    fl = N.new("ShaderNodeVectorMath"); fl.operation = "MULTIPLY"; L.new(c.outputs[0], fl.inputs[0]); fl.inputs[1].default_value = (1.0, 1.0, 0.2)
    a = N.new("ShaderNodeMath"); a.operation = "MULTIPLY"; L.new(hh.outputs[0], a.inputs[0]); L.new(gi.outputs["Amount"], a.inputs[1])
    off = N.new("ShaderNodeVectorMath"); off.operation = "SCALE"; L.new(fl.outputs[0], off.inputs[0]); L.new(a.outputs[0], off.inputs["Scale"])
    sp = N.new("GeometryNodeSetPosition"); L.new(gi.outputs["Geometry"], sp.inputs["Geometry"]); L.new(off.outputs[0], sp.inputs["Offset"])
    L.new(sp.outputs[0], go.inputs[0])
    N.remove(oi)
    return g


def wind():
    groups = {}; n = 0
    def add(o, amt):                                    # (a modifier's input can't be set per object here: a group per amount, its default)
        nonlocal n
        if amt not in groups:
            groups[amt] = wind_group(); groups[amt].interface.items_tree["Amount"].default_value = amt
        md = o.modifiers.new("wind", "NODES"); md.node_group = groups[amt]; n += 1
    rims = bpy.data.collections.get("gorge_rims")
    for o in (rims.all_objects if rims else []):
        if o.type == "MESH" and "grass" not in o.name:
            add(o, WIND_FERN)
    for c in bpy.data.collections:
        if c.name[:1] == "v" and "_L" in c.name:
            for o in c.objects:
                if o.type == "MESH":
                    add(o, WIND_TREE)
    print("wind on", n, "objects", flush=True)


def apply(sc):
    import os
    on = os.environ.get("ANIM_ONLY", "plates,evolve,drift,splash,wind").split(",")   # (debug: which parts)
    if "plates" in on:
        flow_plates(video_plates())
    if "evolve" in on:
        evolve_shaders()
    if "drift" in on:
        drift_waves()
    if "splash" in on:
        splash()
    if "wind" in on:
        wind()
    sc.render.fps = FPS
