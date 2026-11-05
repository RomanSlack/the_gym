"""The entrance landscape, direction B "stone carpet" with A's planting (Roman 2026-11-03: "good very good, i like that plan";
research in docs/greenery/ENTRANCE_RESEARCH.md). A design study laid over the saved stage 5 scene, ONE shot per process:

    systemd-run --user --scope -p MemoryMax=12G -p MemorySwapMax=0 nice -n 19 \
        blender -b construction/out/stage_5.blend -t 12 --python landscape/entrance_study.py -- SHOT

SHOT: arrive (from the drop-off), corner (from the birch grove across the forecourt), door (out from the vestibule), aerial.
- the stone carpet: one forecourt of flamed light Iddefjord granite, 1200 x 600 slabs in running bond parallel to the facade,
  from the glass out 9.6 m, 14.5 m wide round the vestibule, falling 1:60 away from the building; a slot drain along the glass
  and across the vestibule threshold; flush blackened-steel edges where it meets the heath
- flag paths of the same granite: 2.5 m to the drop-off, 1.8 m to the accessible bays / trailhead path and to the bike shelter
- heath everywhere else (no lawn): lingonberry, heather, blueberry, hair grass on a generated heath ground (landscape/maps/heath)
- a multi-stem birch grove on a low mound north of the forecourt; granite boulders in the heath
- a planted swale south of the main path that takes the forecourt's water (and the plowed snow in winter), river stones in its bed
Renders kept as construction/renders/stage_5_ent_<shot>_vNNN.jpg.
"""
import math
import os
import sys
from pathlib import Path

import bmesh
import bpy
import numpy as np
from mathutils import Vector

ROOT = Path(__file__).resolve().parents[1]
for p in (ROOT / "construction", ROOT / "plants", ROOT / "walls"):
    sys.path.insert(0, str(p))
import bl_common as bc  # noqa: E402
import ground  # noqa: E402
import shoot  # noqa: E402

SHOT = sys.argv[sys.argv.index("--") + 1:][0]
DRAFT = "draft" in sys.argv[sys.argv.index("--") + 1:]                   # quick look: 32 samples, 60 % size
import time as _t
_T0 = _t.time()
import resource as _res


def tick(what):
    print(f"[time] {what}: {_t.time() - _T0:.0f} s, peak RAM {_res.getrusage(_res.RUSAGE_SELF).ru_maxrss / 1e6:.1f} GB", flush=True)
scene = bpy.context.scene
if SHOT in ("stones", "build_only"):
    bpy.ops.wm.read_factory_settings(use_empty=True); scene = bpy.context.scene; bc.world_and_render(scene)
    if SHOT == "build_only": bc.gpu_or_stop = lambda: None
    scene.render.engine = "CYCLES"; scene.cycles.device = "GPU"; scene.cycles.samples = 64; scene.cycles.use_denoising = True
    scene.render.resolution_x, scene.render.resolution_y, scene.render.resolution_percentage = 1600, 900, 100
bc.gpu_or_stop()
# the sky (round 7, "look real": the midday HDRI gave soft, nearly shadowless light): ENT_SKY=late (low late-afternoon sun from
# the south-east, raking across the facade + the walk: long crisp shadows) or dusk (the lit glass + bollards); none = midday
WALLS = os.environ.get("ENT_WALLS", "1") == "1"            # the road walls (REALISM_RULES 2), see the road's banks
SKY = os.environ.get("ENT_SKY", "golden")                  # (late is the default: Roman "we want it to look real"; ENT_SKY=noon for the old midday)
SKY = "" if SKY == "noon" else SKY
SKIES = {"late": ("qwantani_late_afternoon_puresky_4k.hdr", 105.0, 0.7), "dusk": ("qwantani_dusk_2_puresky_4k.hdr", 250.0, 2.6),
         "golden": ("qwantani_late_afternoon_puresky_4k.hdr", 105.0, 0.7, "kloofendal_48d_partly_cloudy_puresky_4k.hdr"),
         "bright": ("kloofendal_48d_partly_cloudy_puresky_4k.hdr", 210.0, 1.2),
         "v4": ("kloofendal_38d_partly_cloudy_puresky_4k.hdr", 215.0, 1.2),   # (tested: its sun is behind thin cloud, the scene went soft and grey)
         "lamp": ("kloofendal_48d_partly_cloudy_puresky_4k.hdr", 215.0, 1.2)}   # the sky's light only (its sun clipped out) + a Sun lamp we place (ENT_SUN_EL / _W / _K)   # v4's light read from its shadows: front-left, ~30-38 deg, a summer afternoon   # (REALISM_RULES 7: a 48 deg sun clears the 25 m forest by the road; the 19 deg one left the cut in shade)   # (round 14: crisper cumulus, was kloppenheim_06)
# (round 11, "golden": the late light as before, but the camera sees a blue sky with white cumulus (the plain gradient read
# bland; a cloudy HDRI as the light itself put the scene in grey shade): Light Path "is camera ray" picks the sky plate, its
# sun turned to the same azimuth, its brightness matched to the light sky's)
if SKY:
    fn_, az_, ex_, *plate_ = SKIES[SKY]
    # REALISM_RULES 7 (Roman on v027 vs v4: "the lighting ... looks super different and bad ... the direction of the sun"): the
    # approach looks west with the sun behind it (105, ESE): flat front light. v4: low, ahead-left (SW) behind the left trees:
    # the banks rim-lit, tree shadows across the road, the facade in shade with the glass glowing. Per shot, like choosing the hour.
    az_ = float(os.environ.get("ENT_SUN", {"approach": 195.0}.get(SHOT, az_)))
    if plate_:
        assert bc.hdri_world(scene, plate_[0], sun_azimuth_deg=az_), "run tools/assets.py: " + plate_[0]
        wp_ = scene.world; ep_ = next(n_ for n_ in wp_.node_tree.nodes if n_.bl_idname == "ShaderNodeTexEnvironment")
        rp_ = tuple(next(n_ for n_ in wp_.node_tree.nodes if n_.bl_idname == "ShaderNodeMapping").inputs["Rotation"].default_value)
    assert bc.hdri_world(scene, fn_, sun_azimuth_deg=az_), "run tools/assets.py: " + fn_
    if plate_:
        def _sky_med(img):
            w_, h_ = img.size; px = np.empty(w_ * h_ * 4, np.float32); img.pixels.foreach_get(px)
            return float(np.median(px.reshape(h_, w_, 4)[h_ // 2 + h_ // 36: h_ * 3 // 4, :, :3].mean(-1)))   # 10-45 deg up
        N_, L_ = scene.world.node_tree.nodes, scene.world.node_tree.links
        el_ = next(n_ for n_ in N_ if n_.bl_idname == "ShaderNodeTexEnvironment")
        tc_ = N_.new("ShaderNodeTexCoord"); mp_ = N_.new("ShaderNodeMapping"); mp_.inputs["Rotation"].default_value = rp_
        pe_ = N_.new("ShaderNodeTexEnvironment"); pe_.name = "sky_plate"; pe_.image = ep_.image
        L_.new(tc_.outputs["Generated"], mp_.inputs["Vector"]); L_.new(mp_.outputs[0], pe_.inputs["Vector"])
        bg_ = N_.new("ShaderNodeBackground"); L_.new(pe_.outputs["Color"], bg_.inputs["Color"])
        bg_.inputs["Strength"].default_value = _sky_med(el_.image) / max(_sky_med(ep_.image), 1e-6); pe_["strength"] = bg_.inputs["Strength"].default_value
        lp_ = N_.new("ShaderNodeLightPath"); mx_ = N_.new("ShaderNodeMixShader"); L_.new(lp_.outputs["Is Camera Ray"], mx_.inputs[0])
        L_.new(N_["Background"].outputs[0], mx_.inputs[1]); L_.new(bg_.outputs[0], mx_.inputs[2])
        L_.new(mx_.outputs[0], N_["World Output"].inputs["Surface"])
        print("sky plate", plate_[0], "strength", round(bg_.inputs["Strength"].default_value, 3))
    if SKY == "lamp":                                  # v4's light read from its own shadows: front-left, ~30-35 deg, warm (Roman: "have we confirmed if the lighting is impossible?")
        Nw_, Lw_ = scene.world.node_tree.nodes, scene.world.node_tree.links
        ev_ = next(n_ for n_ in Nw_ if n_.bl_idname == "ShaderNodeTexEnvironment" and n_.name != "sky_plate")
        cl_ = Nw_.new("ShaderNodeVectorMath"); cl_.operation = "MINIMUM"; cl_.inputs[1].default_value = (6.0, 6.0, 6.0)   # the HDRI's sun clipped
        for l_ in list(ev_.outputs["Color"].links):
            to_ = l_.to_socket; Lw_.remove(l_); Lw_.new(cl_.outputs[0], to_)
        Lw_.new(ev_.outputs["Color"], cl_.inputs[0])
        el_s = math.radians(float(os.environ.get("ENT_SUN_EL", 32))); az_s = math.radians(az_)
        to_sun_ = Vector((math.sin(az_s) * math.cos(el_s), math.cos(az_s) * math.cos(el_s), math.sin(el_s)))
        sl_ = bpy.data.lights.new("sun_v4", "SUN"); sl_.energy = float(os.environ.get("ENT_SUN_W", 4.4)); sl_.angle = math.radians(0.8)
        k_ = float(os.environ.get("ENT_SUN_K", 0.5)); sl_.color = (1.0, 1.0 - 0.15 * k_, 1.0 - 0.32 * k_)   # warm: k 0 white .. 1 golden
        so_ = bpy.data.objects.new("sun_v4", sl_); scene.collection.objects.link(so_); so_.rotation_euler = (-to_sun_).to_track_quat("-Z", "Y").to_euler()
        scene["sun_elevation_deg"] = round(math.degrees(el_s), 1)
    scene.view_settings.exposure = float(os.environ.get("ENT_EXPO", ex_))
    print("sky:", SKY, "sun elevation", scene.get("sun_elevation_deg"), "exposure", scene.view_settings.exposure)
EXPO = scene.view_settings.exposure
scene.view_settings.view_transform = "AgX"; scene.view_settings.look = "AgX - High Contrast"   # (round 6 Medium High; REALISM_RULES 7: High, with the shadow lift in aerial_haze, -0.2 EV; tuned on the EXR with landscape/grade_test.py)
EXPO -= 0.2
scene.cycles.samples = int(os.environ.get("ENT_SAMPLES", 512)); scene.cycles.adaptive_threshold = 0.004   # (REALISM_RULES 7: 128 + the denoiser smeared detail: edge strength half a photo's)


def aerial_haze(scene, length=2000.0, amount=0.15, far=20000.0):   # (0.3 -> 0.15, REALISM_RULES 7: "still looks super washed out")
      # (0.75 / 1200 m washed the far treeline milky: Roman "the sky looks bad"; "no fog ... a sunny slightly cloudy day")
    """Aerial perspective (round 10, the guides' first tell: the far forest was black cut-outs as crisp as the foreground).
    The scenery is rendered over a transparent film (the sky comes back from the Environment pass), so tree edges against
    the sky are unmixed: per pixel the scenery's own distance d = (mist - (1 - a)) / a (mist linear 0..`far` m), its
    colour mixed toward the sky's horizon colour (the HDRI's median radiance 0-4 deg up) by amount * (1 - exp(-d / length)),
    as real air does, then laid back over the sky"""
    env = scene.world.node_tree.nodes.get("sky_plate") or next((n_ for n_ in scene.world.node_tree.nodes if n_.bl_idname == "ShaderNodeTexEnvironment"), None)
    col = (0.6, 0.68, 0.78)                                          # (the sky the camera sees: the plate, if there is one)
    if env:
        w_, h_ = env.image.size; px = np.empty(w_ * h_ * 4, np.float32); env.image.pixels.foreach_get(px)
        band = px.reshape(h_, w_, 4)[h_ // 2: h_ // 2 + max(1, h_ * 4 // 180), :, :3].reshape(-1, 3)
        col = tuple(float(c_) * env.get("strength", 1.0) for c_ in np.median(band, 0))
    scene.render.film_transparent = True
    vl = scene.view_layers[0]; vl.use_pass_mist = True; vl.use_pass_environment = True
    scene.cycles.use_denoising = False; vl.cycles.denoising_store_passes = True                 # (denoised below, after the haze)
    ms = scene.world.mist_settings; ms.start, ms.depth, ms.falloff = 0.0, far, "LINEAR"
    ng = bpy.data.node_groups.new("aerial_haze", "CompositorNodeTree"); scene.compositing_node_group = ng
    N, L = ng.nodes, ng.links
    ng.interface.new_socket("Image", in_out="OUTPUT", socket_type="NodeSocketColor")
    rl = N.new("CompositorNodeRLayers"); out = N.new("NodeGroupOutput")

    def m(op, a, b=None):
        n_ = N.new("ShaderNodeMath"); n_.operation = op
        for k_, x_ in enumerate((a, b)):
            if x_ is None:
                continue
            if isinstance(x_, (int, float)):
                n_.inputs[k_].default_value = x_
            else:
                L.new(x_, n_.inputs[k_])
        return n_.outputs[0]

    a = rl.outputs["Alpha"]; a_ = m("MAXIMUM", a, 1e-3)
    d = m("DIVIDE", m("SUBTRACT", rl.outputs["Mist"], m("SUBTRACT", 1.0, a)), a_)          # the scenery's own mist (0..1)
    f = m("MULTIPLY", m("SUBTRACT", 1.0, m("EXPONENT", m("MULTIPLY", m("MAXIMUM", d, 0.0), -far / length))), amount)
    # premultiplied, so no division by the (noisy, undenoised) alpha: Image * (1 - f) + a * f * haze
    keep = N.new("ShaderNodeVectorMath"); keep.operation = "SCALE"; L.new(rl.outputs["Image"], keep.inputs[0]); L.new(m("SUBTRACT", 1.0, f), keep.inputs["Scale"])
    hzc = N.new("ShaderNodeVectorMath"); hzc.operation = "SCALE"; hzc.inputs[0].default_value = col; L.new(m("MULTIPLY", f, a), hzc.inputs["Scale"])
    pre = N.new("ShaderNodeVectorMath"); pre.operation = "ADD"; L.new(keep.outputs[0], pre.inputs[0]); L.new(hzc.outputs[0], pre.inputs[1])
    sk = N.new("ShaderNodeVectorMath"); sk.operation = "SCALE"; L.new(rl.outputs["Environment"], sk.inputs[0]); L.new(m("SUBTRACT", 1.0, a), sk.inputs["Scale"])
    tot = N.new("ShaderNodeVectorMath"); tot.operation = "ADD"; L.new(pre.outputs[0], tot.inputs[0]); L.new(sk.outputs[0], tot.inputs[1])
    # one denoise over the final picture (the render's own denoise left the alpha noisy: white speckle where leaves met the sky)
    dn = N.new("CompositorNodeDenoise"); L.new(tot.outputs[0], dn.inputs["Image"])
    L.new(rl.outputs["Denoising Albedo"], dn.inputs["Albedo"]); L.new(rl.outputs["Denoising Normal"], dn.inputs["Normal"])
    # the grade (round 11): a soft vignette (corners -20 %), and the greens calmed toward real Innlandet photos (Roman: "too
    # unnaturally green"; Commons photos of forest roads at Lindsjøen measured green saturation 0.38, hue 86-100 deg; ours
    # 0.61 and 77 deg, yellow-lime): saturation x0.88 (x0.8 hit 0.37: a touch dull), the hue a hair away from yellow
    # REALISM_RULES 7 (Roman: "the shadows look so dark ... everything looks washed out"; 19 % of pixels near black vs 9 % in
    # the photo): a photographer's shadow fill, x * (1 + 5 t / (x + t)), t = 0.006: the deep darks up to 6x, the lights untouched
    lt_ = N.new("ShaderNodeVectorMath"); lt_.operation = "ADD"; L.new(dn.outputs[0], lt_.inputs[0]); lt_.inputs[1].default_value = (0.006, 0.006, 0.006)
    lr_ = N.new("ShaderNodeVectorMath"); lr_.operation = "DIVIDE"; lr_.inputs[0].default_value = (0.03, 0.03, 0.03); L.new(lt_.outputs[0], lr_.inputs[1])
    lm_ = N.new("ShaderNodeVectorMath"); lm_.operation = "MULTIPLY_ADD"; L.new(dn.outputs[0], lm_.inputs[0]); L.new(lr_.outputs[0], lm_.inputs[1]); L.new(dn.outputs[0], lm_.inputs[2])
    hsn = N.new("CompositorNodeHueSat"); L.new(lm_.outputs[0], hsn.inputs["Image"]); hsn.inputs["Saturation"].default_value = 1.05   # (0.88 x 1.2: the fill + High Contrast desaturate)
    hsn.inputs["Hue"].default_value = 0.5   # (0.51 pushed the conifers blue-grey: v4's are warm green)
    ic = N.new("CompositorNodeImageCoordinates"); L.new(dn.outputs[0], ic.inputs["Image"])
    cv = N.new("ShaderNodeVectorMath"); cv.operation = "MULTIPLY_ADD"; L.new(ic.outputs["Normalized"], cv.inputs[0])
    cv.inputs[1].default_value = (2.0, 2.0, 0.0); cv.inputs[2].default_value = (-1.0, -1.0, 0.0)
    r2 = N.new("ShaderNodeVectorMath"); r2.operation = "DOT_PRODUCT"; L.new(cv.outputs[0], r2.inputs[0]); L.new(cv.outputs[0], r2.inputs[1])
    vg = N.new("ShaderNodeMapRange"); vg.interpolation_type = "SMOOTHSTEP"; L.new(r2.outputs["Value"], vg.inputs[0])
    vg.inputs[1].default_value, vg.inputs[2].default_value, vg.inputs[3].default_value, vg.inputs[4].default_value = 0.5, 2.0, 1.0, 0.8
    vgs = N.new("ShaderNodeVectorMath"); vgs.operation = "SCALE"; L.new(hsn.outputs[0], vgs.inputs[0]); L.new(vg.outputs[0], vgs.inputs["Scale"])
    shp_ = N.new("CompositorNodeFilter"); shp_.inputs["Type"].default_value = "Diamond Sharpen"; shp_.inputs["Factor"].default_value = float(os.environ.get("ENT_SHARP", 0.2))
    L.new(vgs.outputs[0], shp_.inputs["Image"])                # (REALISM_RULES 7: edge strength half a photo's: everything sharp)
    # Roman picked grade 02 (landscape/grades/approach_v1, by eye against v4): warm white balance + saturation x1.3 (our shade
    # read blue-green, hue 113 vs v4's 75; saturation 0.34 vs 0.43)
    wb_ = N.new("ShaderNodeVectorMath"); wb_.operation = "MULTIPLY"; L.new(shp_.outputs[0], wb_.inputs[0]); wb_.inputs[1].default_value = (1.08, 1.0, 0.82)
    hs2_ = N.new("CompositorNodeHueSat"); L.new(wb_.outputs[0], hs2_.inputs["Image"]); hs2_.inputs["Saturation"].default_value = 1.3
    sa = N.new("CompositorNodeSetAlpha"); L.new(hs2_.outputs[0], sa.inputs["Image"]); sa.inputs["Alpha"].default_value = 1.0
    L.new(sa.outputs[0], out.inputs[0])
    print("haze colour", [round(c_, 3) for c_ in col])


scene.cycles.transparent_max_bounces = 64      # (round 10: the far forest's stacked alpha cards ran out at 8 and rendered black)
if SKY:
    aerial_haze(scene)
rng = np.random.default_rng(11)
coll = bpy.data.collections.new("7 · entrance landscape"); scene.collection.children.link(coll)

# ---------------------------------------------------------------- the ground as it is (before anything is added)
X0, X1, Y0, Y1, STEP = 28.0, 78.0, -16.0, 32.0, 0.25
dg = bpy.context.evaluated_depsgraph_get()
xs, ys = np.arange(X0, X1 + 1e-6, STEP), np.arange(Y0, Y1 + 1e-6, STEP)
TER = np.full((len(ys), len(xs)), 0.12)
# rays against the ground meshes only (scene.ray_cast through the whole building took 3+ minutes)
from mathutils.bvhtree import BVHTree  # noqa: E402
def _bvh(o):
    try:
        return BVHTree.FromObject(o, dg)
    except ValueError:                                   # (lawn_ground carries the grass GN: use its base mesh)
        mw = o.matrix_world
        return BVHTree.FromPolygons([mw @ v.co for v in o.data.vertices], [tuple(p_.vertices) for p_ in o.data.polygons])


_trees = [_bvh(bpy.data.objects[n]) for n in ("terrain_building", "lawn_ground") if n in bpy.data.objects]
for i, y in enumerate(ys):
    for j, x in enumerate(xs):
        best = None
        for t_ in _trees:
            loc, *_ = t_.ray_cast(Vector((x, y, 2.9)), Vector((0, 0, -1)))
            if loc is not None and (best is None or loc.z > best):
                best = loc.z
        if best is not None:
            TER[i, j] = best


_far = BVHTree.FromObject(bpy.data.objects["terrain_detail"], dg) if "terrain_detail" in bpy.data.objects else None


def ground_far(x, y):
    hit = _far.ray_cast(Vector((float(x), float(y), 80.0)), Vector((0, 0, -1)))[0] if _far else None
    return hit.z if hit else 0.0


def terrain(x, y, raw=False):
    j = np.clip((np.asarray(x) - X0) / STEP, 0, len(xs) - 1.001); i = np.clip((np.asarray(y) - Y0) / STEP, 0, len(ys) - 1.001)
    j0, i0 = np.floor(j).astype(int), np.floor(i).astype(int); fj, fi = j - j0, i - i0
    T_ = TER_RAW if raw else TER
    return (T_[i0, j0] * (1 - fj) * (1 - fi) + T_[i0, j0 + 1] * fj * (1 - fi) + T_[i0 + 1, j0] * (1 - fj) * fi + T_[i0 + 1, j0 + 1] * fj * fi)


tick("ground sampled")
CAMS = {
    "arrive": ((52.6, 12.48), 1.65, (31.75, 11.3, 2.2), 24),   # on the walk's axis
    "corner": ((45.2, 22.6), 1.7, (33.0, 9.8, 1.0), 22),
    "door": ((33.7, 16.6), 1.62, (48.0, 8.5, 0.9), 20),
    "aerial": ((63.5, -5.0), 21.0, (46.0, 11.0, 0.0), 22),
    "loop": ((66.5, 2.8), 1.65, (36.0, 13.5, 1.8), 22),
    "bikes": ((45.6, 7.8), 1.7, (41.0, -3.4, 1.0), 24),
    "overview": ((92.0, -34.0), 46.0, (52.0, 8.0, 0.0), 24),
    "approach": ((104.0, 12.4), 1.55, (60.0, 12.0, 2.4), 30),
    "island": ((80.0, 12.6), 1.6, (60.0, 12.6, 7.0), 18),           # from the road across the loop: the whole spruce, the building behind
}
CAM_XY = np.array(CAMS[SHOT][0]) if SHOT in CAMS else np.array([44.6, 16.6])
NEAR_R = 1e9 if SHOT == "aerial" else 0.0 if SHOT == "overview" else 32.0          # 3D heath only within this of the camera (all of it ran the GPU out)

# the lawn's grass goes from the whole parking roof (the heath replaces it)
lg = bpy.data.objects.get("lawn_ground")
if lg:
    bm = bmesh.new(); bm.from_mesh(lg.data)
    bmesh.ops.delete(bm, geom=[f for f in bm.faces if 30.4 < f.calc_center_median().x < 77.0 and -15.0 < f.calc_center_median().y < 31.0], context="FACES")
    bm.to_mesh(lg.data); bm.free()

# ---------------------------------------------------------------- the forest floor all round (Roman: "busted ... the weird terrain ...
# out further beyond"): the ground material's pine-stand and clearing layers read as orange sand; Elverum's pine floor is lichen,
# crowberry, lingonberry and needles, the clearings heath. Swapped for two generated photos (landscape/maps/pinefloor, heath).
tmat = bpy.data.materials.get("terrain_finished")
if tmat:
    SWAP = {"forest_leaves_04": "moss", "withered_grass": "moss", "forest_floor": "moss"}   # (round 11, "green ... mystical ... evergreen": a feather-moss carpet everywhere, was grey lichen pinefloor + the pale heath that lit up like snow)
    for n_ in tmat.node_tree.nodes:
        if n_.bl_idname == "ShaderNodeTexImage" and n_.image:
            for old, new in SWAP.items():
                if f"/{old}/" in n_.image.filepath:
                    if n_.image.filepath.endswith("diff.jpg"):
                        n_.image = bpy.data.images.load(str(ROOT / "landscape" / "maps" / f"{new}_col.jpg"), check_existing=True)
                    # (roughness + normal of the old layer kept: they are generic ground)
        if n_.bl_idname == "ShaderNodeMix" and n_.blend_type == "MULTIPLY" and n_.data_type == "RGBA":
            b_ = tuple(n_.inputs["B"].default_value)[:3]
            if (abs(b_[0] - 0.45) < 1e-3 and abs(b_[1] - 0.55) < 1e-3) or b_ in ((0.75, 0.72, 0.55), (0.7, 0.68, 0.5)) or (abs(b_[0] - 0.75) < 1e-3 and abs(b_[1] - 0.72) < 1e-3) or (abs(b_[0] - 0.7) < 1e-3 and abs(b_[1] - 0.68) < 1e-3):
                n_.inputs["B"].default_value = (0.92, 0.95, 0.9, 1)     # the old browning tints off
    for n_ in tmat.node_tree.nodes:
        if n_.bl_idname == "ShaderNodeBsdfPrincipled":
            n_.inputs["Specular IOR Level"].default_value = 0.15  # (round 11: the snow-like glare against the low sun)
    print("terrain: forest floor swapped to moss/heath")

# ---------------------------------------------------------------- materials
granite = bc.pbr_material("granite_iddefjord_flamed", "granite_flamed_gridless", 1.2, box=True, tint=(1.0, 0.99, 0.97), sat=0.3, val=1.2,
                          rough_mul=0.9, rough_add=0.25, piece_var=0.13)   # (0.07 read machine-uniform)


def weather(m, ao_dist=0.06, grime=0.45, patch=0.12):
    """outdoor stone weathering (round 6, "look real"): grime in the joints + where planting meets the edge (ambient occlusion
    over a few cm) and faint broad patches, multiplied into the base colour"""
    N, L = m.node_tree.nodes, m.node_tree.links
    b = N["Principled BSDF"]; src = b.inputs["Base Color"].links[0].from_socket
    ao = N.new("ShaderNodeAmbientOcclusion"); ao.inputs["Distance"].default_value = ao_dist; ao.samples = 8; ao.only_local = True   # (other objects: the litter cards darkened squares)
    gm = N.new("ShaderNodeMapRange"); gm.inputs[3].default_value = 1 - grime; gm.inputs[4].default_value = 1.0
    L.new(ao.outputs["AO"], gm.inputs[0])
    tc = N.new("ShaderNodeTexCoord"); nz = N.new("ShaderNodeTexNoise"); nz.inputs["Scale"].default_value = 0.35; nz.inputs["Detail"].default_value = 3.0
    L.new(tc.outputs["Object"], nz.inputs["Vector"])
    pm = N.new("ShaderNodeMapRange"); pm.inputs[1].default_value = 0.35; pm.inputs[2].default_value = 0.7; pm.inputs[3].default_value = 1 - patch; pm.inputs[4].default_value = 1.0
    L.new(nz.outputs["Fac"], pm.inputs[0])
    mt = N.new("ShaderNodeMath"); mt.operation = "MULTIPLY"; L.new(gm.outputs[0], mt.inputs[0]); L.new(pm.outputs[0], mt.inputs[1])
    mx = N.new("ShaderNodeMix"); mx.data_type = "RGBA"; mx.blend_type = "MULTIPLY"; mx.inputs["Factor"].default_value = 1.0
    L.new(src, mx.inputs["A"]); cb = N.new("ShaderNodeCombineXYZ")
    for k_ in range(3):
        L.new(mt.outputs[0], cb.inputs[k_])
    L.new(cb.outputs[0], mx.inputs["B"]); L.new(mx.outputs["Result"], b.inputs["Base Color"])


weather(granite)
steel = bpy.data.materials.get("blackened_steel_d") or bc.material("blackened_steel", (0.03, 0.029, 0.028), 0.62, metal=0.7)
slot = bc.material("drain_slot", (0.004, 0.004, 0.004), 0.5)


def heath_material():
    m = bpy.data.materials.new("heath_ground"); m.use_nodes = True
    N, L = m.node_tree.nodes, m.node_tree.links
    b = N["Principled BSDF"]
    tc = N.new("ShaderNodeTexCoord"); mp = N.new("ShaderNodeMapping"); mp.inputs["Scale"].default_value = (1 / 1.7,) * 3
    L.new(tc.outputs["Object"], mp.inputs["Vector"])
    ci = N.new("ShaderNodeTexImage"); ci.image = bpy.data.images.load(str(ROOT / "landscape" / "maps" / "moss_col.jpg"), check_existing=True)   # (round 11: moss, was the pale heath photo that lit up like snow)
    hi = N.new("ShaderNodeTexImage"); hi.image = bpy.data.images.load(str(ROOT / "landscape" / "maps" / "moss_h.png"), check_existing=True); hi.image.colorspace_settings.name = "Non-Color"
    for t in (ci, hi):
        L.new(mp.outputs[0], t.inputs["Vector"])
    mhs_ = N.new("ShaderNodeHueSaturation"); mhs_.inputs["Saturation"].default_value = 0.75; mhs_.inputs["Value"].default_value = 0.58   # (in full sun the moss read lime)
    L.new(ci.outputs["Color"], mhs_.inputs["Color"]); L.new(mhs_.outputs[0], b.inputs["Base Color"]); b.inputs["Roughness"].default_value = 0.85
    b.inputs["Specular IOR Level"].default_value = 0.15     # (round 11: against the low sun the bare ground glared white like snow)
    bp = N.new("ShaderNodeBump"); bp.inputs["Strength"].default_value = 0.6; bp.inputs["Distance"].default_value = 0.02
    L.new(hi.outputs["Color"], bp.inputs["Height"]); L.new(bp.outputs[0], b.inputs["Normal"])
    return m


def mesh_obj(name, V, F, mat, face_attrs=None, smooth=False):
    me = bpy.data.meshes.new(name); me.from_pydata([tuple(v) for v in V], [], [tuple(f) for f in F])
    for k, v in (face_attrs or {}).items():
        a = me.attributes.new(k, "FLOAT", "FACE"); a.data.foreach_set("value", np.asarray(v, np.float32))
    me.polygons.foreach_set("use_smooth", np.full(len(F), smooth))
    o = bpy.data.objects.new(name, me); coll.objects.link(o); me.materials.append(mat)
    return o


class Boxes:
    """oriented boxes into one mesh, each with its own 'prand' (pbr_material shifts + tones every piece)"""
    def __init__(self):
        self.V, self.F, self.P = [], [], []

    def add(self, c, u, along, across, top, depth, pr=None, slope=0.0):
        u = np.array([u[0], u[1], 0.0]); u /= np.linalg.norm(u); v = np.array([-u[1], u[0], 0.0])
        o = len(self.V)
        for dz in (top - depth, top):
            for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
                self.V.append(np.array([c[0], c[1], dz + slope * a * along / 2]) + u * a * along / 2 + v * b * across / 2)
        for f in ((0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)):
            self.F.append([o + k for k in f])
        self.P += [rng.random() if pr is None else pr] * 6

    def obj(self, name, mat):
        return mesh_obj(name, self.V, self.F, mat, {"prand": self.P})


print("terrain over the forecourt: min %.3f  mean %.3f  max %.3f" % (TER[(ys[:, None] > 4) & (ys[:, None] < 18.5) & (xs[None] > 31) & (xs[None] < 52)].min(),
      TER[(ys[:, None] > 4) & (ys[:, None] < 18.5) & (xs[None] > 31) & (xs[None] < 52)].mean(), TER[(ys[:, None] > 4) & (ys[:, None] < 18.5) & (xs[None] > 31) & (xs[None] < 52)].max()))


TER = np.clip(TER, -0.3, None)                       # (a few rays fell through a hole onto the parking roof)
TER_RAW = TER.copy()                                  # (the loop's asphalt + kerbs read the ground without the island)
_GX, _GY = np.meshgrid(xs, ys); _RI = np.hypot(_GX - 62.0, _GY - 13.0)
ISLAND_BASE = float(np.median(TER[(_RI > 5.0) & (_RI < 6.0)]))            # the loop's level round the island
ISLAND_H = float(os.environ.get("ENT_ISLAND_H", 0.7))            # (0.3 till approach v011; Roman: "the hill it's on needs to be a little bit more of a hill ... you can barely see the island")
ISLAND_TOP = lambda r: ISLAND_BASE + 0.12 + ISLAND_H * np.clip(1 - (r / 4.5) ** 3, 0, 1) ** 1.2   # kerb 12 cm, then a broad soft dome (v4)
TER = np.where(_RI < 4.6, ISLAND_TOP(_RI), TER)


def fall(x, y=11.3):
    """the carpet's top: one plane, the floor level at the glass falling 1:60 away from the building"""
    return 0.125 - np.clip(np.asarray(x) - 30.9, 0, None) / 60.0 + 0 * np.asarray(y)


SHELTER = (36.0, -6.0, 49.0, -1.0)             # the covered bike shelter (model site.bike_shelter): open to the forecourt (north)
_sx, _sy = np.meshgrid(np.linspace(SHELTER[0], SHELTER[2], 27), np.linspace(SHELTER[1], SHELTER[3], 11))
SHELTER_Z = float(np.percentile(terrain(_sx, _sy), 70)) + 0.02                   # its floor: on the ground there, level


def path_top(pts):
    """a path's top along its length s: from the carpet's edge level down (or up) to the ground at its far end"""
    P = np.array(pts, float); L = np.hypot(*np.diff(P, axis=0).T).sum()
    z0 = float(fall(P[0][0])); z1 = float(terrain(*P[-1])) + 0.015
    if SHELTER[0] - 0.5 < P[-1][0] < SHELTER[2] + 0.5 and SHELTER[1] - 0.5 < P[-1][1] < SHELTER[3] + 0.5:
        z1 = SHELTER_Z                                                    # (the bike path lands on the shelter's floor)
    return lambda sv: z0 + (z1 - z0) * np.clip(sv / L, 0, 1)


# ---------------------------------------------------------------- the stone carpet
CX0, CX1, CY0, CY1 = 30.9, 40.5, 4.0, 18.5            # glass face (granite plinth) -> 9.6 m out; 14.5 m wide
VEST = (30.5, 33.0, 9.3, 13.3)                       # the vestibule's porch floor (already built)
S = Boxes()
J = 0.006                                            # joint
for r in range(int(round((CX1 - CX0) / 0.6))):
    x = CX0 + 0.3 + r * 0.6
    edges = np.arange(CY0 - (0.6 if r % 2 else 0.0), CY1 + 1.2, 1.2)
    for a, b in zip(edges[:-1], edges[1:]):
        spans = [(max(a, CY0), min(b, CY1))]
        if x - 0.3 < VEST[1]:                                            # cut round the vestibule
            spans = [(s0, min(s1, VEST[2])) for s0, s1 in spans if s0 < VEST[2]] + [(max(s0, VEST[3]), s1) for s0, s1 in spans if s1 > VEST[3]]
        for s0, s1 in spans:
            if s1 - s0 > 0.05:
                S.add(((x, (s0 + s1) / 2)), (1, 0), 0.6 - J, s1 - s0 - J, float(fall(x, (s0 + s1) / 2)) + rng.normal(0, 0.0008), 0.25)


# ---------------------------------------------------------------- flag paths (courses of 0.6 across the path, split once at random)
def resample(pts, step):
    P = np.array(pts, float); seg = np.diff(P, axis=0); L = np.hypot(*seg.T); cum = np.r_[0, np.cumsum(L)]
    out = []
    for t in np.arange(step / 2, cum[-1], step):
        i = min(np.searchsorted(cum, t, side="right") - 1, len(seg) - 1); f = (t - cum[i]) / L[i]
        # tangent smoothed over the neighbouring segments so the courses turn gently at a bend
        tg = seg[i] / L[i]
        if 0 < i and f < 0.25:
            tg = tg + (seg[i - 1] / L[i - 1]) * (0.25 - f) * 2
        if i < len(seg) - 1 and f > 0.75:
            tg = tg + (seg[i + 1] / L[i + 1]) * (f - 0.75) * 2
        out.append((P[i] + seg[i] * f, tg / np.linalg.norm(tg)))
    return out


PATHS = {  # name: (polyline, width)
    "to_dropoff": ([(40.5, 11.79), (52.2, 12.45)], 2.5),   # dead straight on the axis from the doors (31.75, 11.3) to the spruce (62, 13)
    "to_bays": ([(39.6, 18.5), (43.5, 19.4), (47.0, 20.6), (49.8, 22.2)], 1.8),
    "to_bikes": ([(36.4, 4.0), (37.2, 1.6), (38.6, -0.6)], 1.8),
}
PATH_Z = {}
for name, (pts, w) in PATHS.items():
    zf = PATH_Z[name] = path_top(pts)
    for k_, (c, t) in enumerate(resample(pts, 0.6)):
        n = np.array([-t[1], t[0]]); sp = rng.uniform(0.35, 0.65) * w
        for a, b in ((-w / 2, -w / 2 + sp), (-w / 2 + sp, w / 2)):
            cc = c + n * (a + b) / 2
            s_ = 0.3 + 0.6 * k_
            S.add(cc, t, 0.6 - J, b - a - J, float(zf(s_)) + rng.normal(0, 0.001), 0.25, slope=float(zf(s_ + 0.3) - zf(s_ - 0.3)) / 0.6)
S.obj("granite_forecourt", granite)

# slot drains: along the glass both sides of the vestibule, and across its threshold
D = Boxes()
for (x, y0, y1) in ((CX0 + 0.12, CY0, VEST[2]), (CX0 + 0.12, VEST[3], CY1)):
    D.add((x, (y0 + y1) / 2), (0, 1), y1 - y0, 0.03, float(fall(x, (y0 + y1) / 2)) + 0.0005, 0.05, 0.5)
D.add((VEST[1] + 0.15, (VEST[2] + VEST[3]) / 2), (0, 1), VEST[3] - VEST[2], 0.03, float(fall(VEST[1], 11.3)) + 0.0005, 0.05, 0.5)
D.obj("slot_drains", slot)
# flush steel edges where the carpet meets the heath (gaps where the paths leave)
E = Boxes()
for (p0, p1) in (((CX1, CY0), (CX1, 10.54)), ((CX1, 13.04), (CX1, 17.6)), ((CX0 + 0.3, CY1), (39.0, CY1)),
                 ((CX0 + 0.3, CY0), (35.5, CY0)), ((37.3, CY0), (CX1, CY0))):
    p0, p1 = np.array(p0), np.array(p1); d = p1 - p0
    E.add((p0 + p1) / 2, d, np.linalg.norm(d), 0.008, float(fall((p0[0] + p1[0]) / 2, (p0[1] + p1[1]) / 2)) + 0.002, 0.15, 0.5)
E.obj("steel_edges", steel)
# a waiting bench (Roman: "more intentional"): one granite monolith on the carpet's edge, north of where the drop-off path
# leaves, facing the island so people waiting for a lift see the car come round; the seat floats on a recessed plinth
BN = Boxes()
BN.add((39.55, 15.2), (0, 1), 3.2, 0.36, float(fall(39.55)) + 0.08, 0.1)
BN.add((39.55, 15.2), (0, 1), 3.6, 0.5, float(fall(39.55)) + 0.45, 0.37)
BN.obj("waiting_bench", granite)
# bollards (round 3): the walk's axis framed by four pairs of low blackened-steel bollards, 0.8 m, a warm 2700 K slot facing the
# walk at 0.6 m (Elverum's winter afternoons are dark); 0.45 m off the walk's edges, every 3 m
glow = bc.material("bollard_glow", (1.0, 0.8, 0.55), 0.4, emit=((1.0, 0.72, 0.45), 6.0))
BO, BG = Boxes(), Boxes()
_wp = np.array(PATHS["to_dropoff"][0]); _wd = _wp[1] - _wp[0]; _wl = np.linalg.norm(_wd); _wd /= _wl; _wn = np.array([-_wd[1], _wd[0]])
for s_ in (1.6, 4.6, 7.6, 10.6):
    for sg in (-1, 1):
        c_ = _wp[0] + _wd * s_ + _wn * sg * (PATHS["to_dropoff"][1] / 2 + 0.45)
        z0 = float(PATH_Z["to_dropoff"](s_)) - 0.02
        BO.add(c_, _wd, 0.12, 0.12, z0 + 0.8, 0.9)
        BG.add(c_ - _wn * sg * 0.061, _wd, 0.08, 0.004, z0 + 0.64, 0.05)
BO.obj("walk_bollards", steel); BG.obj("walk_bollard_slots", glow)


# ---------------------------------------------------------------- the heath (the ground), with the grove mound and the swale
def bump(x, y, cx, cy, rx, ry):
    q = ((x - cx) / rx) ** 2 + ((y - cy) / ry) ** 2
    return np.where(q < 1, (1 - q) ** 2, 0.0)


GROVE = (37.6, 21.6, 5.0, 3.0)                 # mound centre + radii
GROVE_S = (52.4, -5.8, 3.4, 2.6)               # the smaller south group, east of the bike shelter (Roman 2026-11-03: "the trees")
LOOP = (62.0, 13.0, 4.5, 10.5)                 # the drop-off loop: centre, island radius, outer radius (model site.surfaces)
BAYS = (49.5, 21.5, 57.5, 27.0)


import json as _json0  # noqa: E402
_RD0 = np.array([p_[:2] for p_ in _json0.loads((ROOT / "model" / "building.json").read_text())["site"]["features"]["road"]["points"] if p_[0] < 240])[::-1]


def near_road(x, y, half):
    """within half (m) of the road's centre line"""
    out = np.zeros(np.shape(x), bool)
    for a, b in zip(_RD0[:-1], _RD0[1:]):
        d = b - a; t = np.clip(((x - a[0]) * d[0] + (y - a[1]) * d[1]) / (d @ d), 0, 1)
        out |= np.hypot(x - a[0] - t * d[0], y - a[1] - t * d[1]) < half
    return out


def asphalt(x, y):
    r = np.hypot(x - LOOP[0], y - LOOP[1])
    return ((r > LOOP[2] - 0.06) & (r < LOOP[3] + 0.06)) | ((x > BAYS[0] - 0.05) & (x < BAYS[2] + 0.05) & (y > BAYS[1] - 0.05) & (y < BAYS[3] + 0.05)) | \
        (near_road(x, y, 3.0) & (x > LOOP[0] + 5.0))                     # (heath grew across the road: Roman "grass is leaking")
SWALE = (46.2, 6.4, 4.6, 2.3)


def paved(x, y):
    """inside the carpet or a path (+ a hair), as a boolean array"""
    inside = (x > CX0 - 0.5) & (x < CX1 + 0.02) & (y > CY0 - 0.02) & (y < CY1 + 0.02)
    inside |= (x > SHELTER[0] - 0.02) & (x < SHELTER[2] + 0.02) & (y > SHELTER[1] - 0.02) & (y < SHELTER[3] + 0.02)
    for pts, w in PATHS.values():
        P = np.array(pts)
        for a, b in zip(P[:-1], P[1:]):
            d = b - a; t = np.clip(((x - a[0]) * d[0] + (y - a[1]) * d[1]) / (d @ d), 0, 1)
            inside |= np.hypot(x - a[0] - t * d[0], y - a[1] - t * d[1]) < w / 2 + 0.02
    return inside


def paved_top(x, y):
    """the paving's top under (x, y): the carpet plane, or the nearest path's graded level"""
    z = np.where((x > CX0 - 0.6) & (x < CX1 + 1.0) & (y > CY0 - 1.0) & (y < CY1 + 1.0), fall(x), np.nan)   # the carpet + 1 m round it only
    z = np.where((x > SHELTER[0] - 1.0) & (x < SHELTER[2] + 1.0) & (y > SHELTER[1] - 1.0) & (y < SHELTER[3] + 1.0), SHELTER_Z, z)
    best = np.full(np.shape(x), 1e9)
    for name, (pts, w) in PATHS.items():
        P = np.array(pts); sacc = 0.0
        for a, b in zip(P[:-1], P[1:]):
            d = b - a; Ld = np.hypot(*d); t = np.clip(((x - a[0]) * d[0] + (y - a[1]) * d[1]) / (d @ d), 0, 1)
            dist = np.hypot(x - a[0] - t * d[0], y - a[1] - t * d[1])
            better = (dist < best) & (dist < w / 2 + 1.0) & ((x >= CX1) | (name == "to_bikes") | (name == "to_bays"))
            z = np.where(better, PATH_Z[name](sacc + t * Ld), z); best = np.where(better, dist, best); sacc += Ld
    return z


tb = bpy.data.objects.get("terrain_building")       # its base mesh: pushed down under the paving (+0.8 m round it)
if tb:
    co = np.array([v.co for v in tb.data.vertices]); wco = np.array([tb.matrix_world @ v.co for v in tb.data.vertices])
    near = np.zeros(len(co), bool)
    for dx in (-1.1, -0.55, 0, 0.55, 1.1):
        for dy in (-1.1, -0.55, 0, 0.55, 1.1):
            near |= paved(wco[:, 0] + dx, wco[:, 1] + dy) | asphalt(wco[:, 0] + dx, wco[:, 1] + dy)
    pt = paved_top(wco[:, 0], wco[:, 1])
    ga = np.mean([terrain(wco[:, 0] + dx, wco[:, 1] + dy) for dx in (-0.8, 0, 0.8) for dy in (-0.8, 0, 0.8)], axis=0)
    pt = np.where(np.isnan(pt) & asphalt(wco[:, 0], wco[:, 1]) | (np.isnan(pt) & near), ga, pt)
    lower = near & ~np.isnan(pt) & (wco[:, 2] > pt - 0.06)
    co[lower, 2] -= (wco[lower, 2] - (pt[lower] - 0.06))
    ri_ = np.hypot(wco[:, 0] - 62.0, wco[:, 1] - 13.0); isl = ri_ < 4.9
    co[isl, 2] -= np.clip(wco[isl, 2] - (ISLAND_TOP(ri_[isl]) - 0.05), 0, None)
    ing_ = (wco[:, 0] > 30.9) & (wco[:, 0] < 75.7) & (wco[:, 1] > -13.7) & (wco[:, 1] < 29.7)   # the heath grid (HX0.. below)
    co[ing_, 2] -= 0.1                          # (round 6: it poked through the heath wherever that dipped: tan patches)
    sw_ = bump(wco[:, 0], wco[:, 1], *SWALE); co[:, 2] -= np.where(sw_ > 0, 0.38 * sw_ + 0.08, 0)   # and under the swale (it lay over the bed: a brown oval from the air)
    tb.data.vertices.foreach_set("co", co.ravel().astype(np.float32)); tb.data.update()
    print("terrain_building: lowered", int(lower.sum()), "vertices under the paving")

HX0, HX1, HY0, HY1, HS = 30.6, 76.0, -14.0, 30.0, 0.25
gx, gy = np.meshgrid(np.arange(HX0, HX1 + 1e-6, HS), np.arange(HY0, HY1 + 1e-6, HS))
gz = terrain(gx, gy) + 0.02 + 0.45 * bump(gx, gy, *GROVE) + 0.4 * bump(gx, gy, *GROVE_S) - 0.38 * bump(gx, gy, *SWALE) + 0.03 * np.sin(gx * 1.3) * np.cos(gy * 1.7)
pv = paved(gx, gy)
ptop = paved_top(gx, gy)
gz = np.where(pv, np.minimum(gz, np.nan_to_num(ptop, nan=9) - 0.03), gz)              # tucked under the paving
am = asphalt(gx, gy)
gz = np.where(am, np.minimum(gz, np.mean([terrain(gx + dx, gy + dy) for dx in (-0.8, 0, 0.8) for dy in (-0.8, 0, 0.8)], axis=0) + 0.0), gz)   # and just under the asphalt
edge = ~pv & ~np.isnan(ptop)                                                         # the heath meets the paving's level at its edge
gz = np.where(edge, np.minimum(gz, ptop + 0.04 + 0.25 * np.clip(gz - ptop - 0.04, 0, None)), gz)
ny, nx = gx.shape
V = np.stack([gx.ravel(), gy.ravel(), gz.ravel()], 1)
idx = np.arange(nx * ny).reshape(ny, nx)
F = np.stack([idx[:-1, :-1].ravel(), idx[:-1, 1:].ravel(), idx[1:, 1:].ravel(), idx[1:, :-1].ravel()], 1)
heath = mesh_obj("heath_ground", V, F, heath_material(), smooth=True)
# the asphalt: the loop + the bays, on the ground's own grade (smoothed), clean black, no markings
def ground_smooth(x, y):
    """the ground averaged over ~1.6 m: asphalt lies on the grade, not on every bump"""
    return np.mean([terrain(x + dx, y + dy, raw=True) for dx in (-0.8, 0, 0.8) for dy in (-0.8, 0, 0.8)], axis=0)


RA, RB = [], []
NS, NR = 160, 8
for i in range(NS):
    a_ = 2 * math.pi * i / NS
    for j in range(NR + 1):
        r_ = LOOP[2] + (LOOP[3] - LOOP[2]) * j / NR
        RA.append((LOOP[0] + math.cos(a_) * r_, LOOP[1] + math.sin(a_) * r_))
RA = np.array(RA); VA = np.c_[RA, ground_smooth(RA[:, 0], RA[:, 1]) + 0.03]
FA = [[i * (NR + 1) + j, ((i + 1) % NS) * (NR + 1) + j, ((i + 1) % NS) * (NR + 1) + j + 1, i * (NR + 1) + j + 1] for i in range(NS) for j in range(NR)]
bx, by_ = np.meshgrid(np.linspace(BAYS[0], BAYS[2], 17), np.linspace(BAYS[1], BAYS[3], 12))
VB = np.c_[bx.ravel(), by_.ravel(), ground_smooth(bx.ravel(), by_.ravel()) + 0.03]
ib = np.arange(bx.size).reshape(bx.shape)
FB = np.stack([ib[:-1, :-1].ravel(), ib[:-1, 1:].ravel(), ib[1:, 1:].ravel(), ib[1:, :-1].ravel()], 1) + len(VA)
def asphalt_material(lanes=False):
    """a generated photo of dark Norwegian asphalt (landscape/maps/asphalt), 0.9 m a tile, rough, the aggregate in the bump.
    A new road after one season (round 14): a faint tone drift; lanes=True (the road ribbon, its 'lane' UV: u along, v
    across) adds two slightly polished wheel tracks with fine tyre streaks and a little dust at the edges"""
    m = bpy.data.materials.new("asphalt_photo" + ("_road" if lanes else "")); m.use_nodes = True
    N, L = m.node_tree.nodes, m.node_tree.links
    b = N["Principled BSDF"]; b.inputs["Roughness"].default_value = 0.9
    tc = N.new("ShaderNodeTexCoord")
    # anti-tiling (Roman: "road is just like a repeating texture"): the photo sampled three times (rotated, rescaled, offset),
    # blended by two low-frequency noises, so no 0.9 m repeat lines up along the road
    col_img = bpy.data.images.load(str(ROOT / "landscape" / "maps" / "asphalt_col.jpg"))
    h_img = bpy.data.images.load(str(ROOT / "landscape" / "maps" / "asphalt_h.png")); h_img.colorspace_settings.name = "Non-Color"
    samples = []
    for tile, rot, off in ((0.9, 0.0, 0.0), (1.13, 0.83, 0.37), (0.77, 2.1, 0.71)):
        mp = N.new("ShaderNodeMapping"); mp.inputs["Scale"].default_value = (1 / tile,) * 3
        mp.inputs["Rotation"].default_value = (0, 0, rot); mp.inputs["Location"].default_value = (off, off * 1.7, 0)
        L.new(tc.outputs["Object"], mp.inputs["Vector"])
        pair = []
        for img in (col_img, h_img):
            t = N.new("ShaderNodeTexImage"); t.image = img; L.new(mp.outputs[0], t.inputs["Vector"]); pair.append(t.outputs["Color"])
        samples.append(pair)
    def _mixmask(scale, w):
        nz = N.new("ShaderNodeTexNoise"); nz.inputs["Scale"].default_value = scale; nz.inputs["Detail"].default_value = 2.0
        nz.inputs["Vector"].default_value = (0, 0, 0); L.new(tc.outputs["Object"], nz.inputs["Vector"])
        mr = N.new("ShaderNodeMapRange"); mr.interpolation_type = "SMOOTHSTEP"; mr.inputs[1].default_value = 0.5 - w; mr.inputs[2].default_value = 0.5 + w
        L.new(nz.outputs["Fac"], mr.inputs[0]); return mr.outputs[0]
    masks = (_mixmask(0.31, 0.08), _mixmask(0.53, 0.08))
    blended = []
    for ch in (0, 1):
        cur = samples[0][ch]
        for k_ in (1, 2):
            mx = N.new("ShaderNodeMix"); mx.data_type = "RGBA"; L.new(masks[k_ - 1], mx.inputs["Factor"])
            L.new(cur, mx.inputs["A"]); L.new(samples[k_][ch], mx.inputs["B"]); cur = mx.outputs["Result"]
        blended.append(cur)
    hs = N.new("ShaderNodeHueSaturation"); hs.inputs["Value"].default_value = 0.58; L.new(blended[0], hs.inputs["Color"])   # (0.75 read pale grey in the high sun; v4's is dark)
    def math_(op, a, b_=None, v=None):
        n_ = N.new("ShaderNodeMath"); n_.operation = op
        for k_, x_ in enumerate((a, b_)):
            if x_ is None:
                continue
            if isinstance(x_, (int, float)):
                n_.inputs[k_].default_value = x_
            else:
                L.new(x_, n_.inputs[k_])
        return n_.outputs[0]
    def noise(scale, detail=3.0):
        nz = N.new("ShaderNodeTexNoise"); nz.inputs["Scale"].default_value = scale; nz.inputs["Detail"].default_value = detail
        L.new(tc.outputs["Object"], nz.inputs["Vector"]); return nz.outputs["Fac"]
    def ramp(fac, a, b_):  # smoothstep of fac from a to b_
        mr = N.new("ShaderNodeMapRange"); mr.interpolation_type = "SMOOTHSTEP"; mr.inputs[1].default_value = a; mr.inputs[2].default_value = b_
        L.new(fac, mr.inputs[0]); return mr.outputs[0]
    # round 14 (Roman: "make the road like recently built but worn from a season ... tire treads"): no repairs, no cracks;
    # only a faint broad tone drift, and on the road two slightly polished wheel tracks with fine dark tyre streaks along
    # them, a little dust + needles at the edges (the round 5-8 wear: repairs, sealed cracks, centre crack: an old road)
    tone = math_("ADD", math_("MULTIPLY", ramp(noise(0.12, 2.0), 0.3, 0.7), 0.1), 0.95)          # 0.95-1.05
    if lanes:
        uv = N.new("ShaderNodeUVMap"); uv.uv_map = "lane"; sep = N.new("ShaderNodeSeparateXYZ"); L.new(uv.outputs[0], sep.inputs[0])
        u_, v_ = sep.outputs["X"], sep.outputs["Y"]
        def bell(c_, w_):
            return math_("EXPONENT", math_("MULTIPLY", math_("POWER", math_("DIVIDE", math_("SUBTRACT", v_, c_), w_), 2.0), -1.0))
        tracks = math_("MINIMUM", math_("ADD", bell(0.27, 0.06), bell(0.73, 0.06)), 1.0)
        st = N.new("ShaderNodeTexNoise"); st.inputs["Scale"].default_value = 1.0; st.inputs["Detail"].default_value = 3.0
        sv = N.new("ShaderNodeCombineXYZ"); L.new(math_("MULTIPLY", u_, 0.08), sv.inputs[0]); L.new(math_("MULTIPLY", v_, 55.0), sv.inputs[1])
        L.new(sv.outputs[0], st.inputs["Vector"])                                       # streaks: long along the road, fine across
        streak = math_("MULTIPLY", ramp(st.outputs["Fac"], 0.52, 0.62), tracks)
        tone = math_("MULTIPLY", tone, math_("SUBTRACT", 1.0, math_("ADD", math_("MULTIPLY", tracks, 0.06), math_("MULTIPLY", streak, 0.12))))
        edge = math_("MAXIMUM", ramp(math_("SUBTRACT", 1.0, v_), 0.93, 0.995), ramp(v_, 0.93, 0.995))   # a little dust at the edges
        edge = math_("MULTIPLY", edge, math_("ADD", 0.1, math_("MULTIPLY", noise(1.5), 0.35)))
    rough = None
    if lanes:
        rough = math_("SUBTRACT", 0.9, math_("ADD", math_("MULTIPLY", tracks, 0.1), math_("MULTIPLY", streak, 0.08)))
    col = N.new("ShaderNodeMix"); col.data_type = "RGBA"; col.blend_type = "MULTIPLY"; col.inputs["Factor"].default_value = 1.0
    L.new(hs.outputs[0], col.inputs["A"]); cmb = N.new("ShaderNodeCombineXYZ")
    for k_ in range(3):
        L.new(tone, cmb.inputs[k_])
    L.new(cmb.outputs[0], col.inputs["B"])
    out = col.outputs["Result"]
    if lanes:
        nd = N.new("ShaderNodeMix"); nd.data_type = "RGBA"; L.new(ramp(noise(22.0, 1.0), 0.55, 0.62), nd.inputs["Factor"])
        nd.inputs["A"].default_value = (0.07, 0.065, 0.055, 1); nd.inputs["B"].default_value = (0.11, 0.06, 0.03, 1)   # grit, flecked with needles
        du = N.new("ShaderNodeMix"); du.data_type = "RGBA"; L.new(edge, du.inputs["Factor"]); L.new(out, du.inputs["A"]); L.new(nd.outputs["Result"], du.inputs["B"])
        out = du.outputs["Result"]
    L.new(out, b.inputs["Base Color"])
    if rough is not None:
        L.new(rough, b.inputs["Roughness"])
    bp = N.new("ShaderNodeBump"); bp.inputs["Strength"].default_value = 0.5; bp.inputs["Distance"].default_value = 0.004
    L.new(blended[1], bp.inputs["Height"]); L.new(bp.outputs[0], b.inputs["Normal"])
    return m


asph_m = asphalt_material()
mesh_obj("dropoff_asphalt", np.vstack([VA, VB]), FA + FB.tolist(), asph_m, smooth=True)
# granite kerbs: round the island (a 12 cm upstand) and the loop's outer edge (flush)
K = Boxes()
for rad, up in ((LOOP[2], 0.12), (LOOP[3], 0.01)):
    n_ = int(2 * math.pi * rad / 1.0)
    for i in range(n_):
        a0 = 2 * math.pi * i / n_; a1 = 2 * math.pi * (i + 1) / n_; am_ = (a0 + a1) / 2
        c_ = np.array([LOOP[0] + math.cos(am_) * rad, LOOP[1] + math.sin(am_) * rad])
        if rad == LOOP[3] and np.hypot(c_[0] - 51.6, c_[1] - 12.45) < 1.4:
            continue                                                       # (the path meets the loop here: no kerb)
        top = float(ground_smooth(c_[0], c_[1])) + 0.03 + up
        K.add(c_, (-math.sin(am_), math.cos(am_)), 2 * math.pi * rad / n_ - 0.006, 0.15, top, 0.3)
K.obj("kerbs", granite)
# the accessible bays (Roman: "more intentional", the dark pad read tacked on): a flush granite edge on their free sides
# (gap where the walk arrives) and granite sett lines between the two 3.6 m bays and their shared 0.8 m access strip
BK = Boxes()
def _edge(p0, p1, w=0.15):
    p0, p1 = np.array(p0, float), np.array(p1, float); d = p1 - p0; n_ = max(1, int(np.linalg.norm(d) / 1.0))
    for i in range(n_):
        a, b = p0 + d * i / n_, p0 + d * (i + 1) / n_; c_ = (a + b) / 2
        BK.add(c_, d, np.linalg.norm(b - a) - 0.006, w, float(ground_smooth(c_[0], c_[1])) + 0.04, 0.3)
ye = LOOP[1] + math.sqrt(LOOP[3] ** 2 - (BAYS[2] - LOOP[0]) ** 2)                 # where the loop leaves the bays' east side
xs_ = LOOP[0] - math.sqrt(LOOP[3] ** 2 - (BAYS[1] - LOOP[1]) ** 2)                # and their south side
for seg in (((BAYS[0], BAYS[1]), (xs_, BAYS[1])), ((BAYS[0], BAYS[3]), (BAYS[2], BAYS[3])), ((BAYS[2], ye), (BAYS[2], BAYS[3])),
            ((BAYS[0], 23.2), (BAYS[0], BAYS[3]))):                              # west: open where the walk comes in (y 21.5-23.2)
    _edge(*seg)
for xl in (BAYS[0] + 3.6, BAYS[0] + 4.4):
    _edge((xl, BAYS[3] - 5.0), (xl, BAYS[3] - 0.1), 0.1)
BK.obj("bay_edges", granite)
# the planting lives on the faces clear of the paving (a copy 1 mm down carries the scatter)
cell_free = ~(pv[:-1, :-1] | pv[:-1, 1:] | pv[1:, 1:] | pv[1:, :-1]).ravel()


def bed_y(x):
    t = (np.asarray(x) - SWALE[0]) / (SWALE[2] * 0.82)
    return SWALE[1] + 0.35 * np.sin(t * 2.4), np.abs(t) < 1


cxs, cys = (gx[:-1, :-1] + HS / 2).ravel(), (gy[:-1, :-1] + HS / 2).ravel()
by, bin_ = bed_y(cxs)
in_bed = bin_ & (np.abs(cys - by) < 0.38 + 0.12 * np.cos(cxs * 1.7))
cell_free &= ~in_bed
cell_free &= ~(am[:-1, :-1] | am[:-1, 1:] | am[1:, 1:] | am[1:, :-1]).ravel()
in_swale = (bump(gx, gy, *SWALE)[:-1, :-1] > 0.05).ravel()
V2 = V.copy(); V2[:, 2] -= 0.001


def proto_mat(name, rough, trans=0.25):
    m = bpy.data.materials.new(name); m.use_nodes = True
    N, L = m.node_tree.nodes, m.node_tree.links
    b = N["Principled BSDF"]; ca = N.new("ShaderNodeVertexColor"); ca.layer_name = "col"
    oi = N.new("ShaderNodeObjectInfo"); hs = N.new("ShaderNodeHueSaturation")
    mr = N.new("ShaderNodeMapRange"); mr.inputs[3].default_value = 0.8; mr.inputs[4].default_value = 1.2
    L.new(oi.outputs["Random"], mr.inputs[0]); L.new(mr.outputs[0], hs.inputs["Value"]); L.new(ca.outputs["Color"], hs.inputs["Color"])
    L.new(hs.outputs[0], b.inputs["Base Color"]); b.inputs["Roughness"].default_value = rough
    tr = N.new("ShaderNodeBsdfTranslucent"); L.new(hs.outputs[0], tr.inputs["Color"])
    mx = N.new("ShaderNodeMixShader"); mx.inputs[0].default_value = trans
    L.new(b.outputs[0], mx.inputs[1]); L.new(tr.outputs[0], mx.inputs[2]); L.new(mx.outputs[0], N["Material Output"].inputs["Surface"])
    return m


import json  # noqa: E402
from gen_greenwall import pothos_material  # noqa: E402
ATLAS_DIR = {"lingonberry": "lingon", "blueberry": "blueberry"}
ATLAS = {k: json.loads((ROOT / "plants" / "maps" / d / "atlas.json").read_text()) for k, d in ATLAS_DIR.items()}


_PAL = {}


def photo_palette(fname, n=4000, seed=0):
    """linear RGB colours sampled from the opaque pixels of a cut-out plant photo (landscape/maps/flora): the real plant's
    own colour spread (olive, dark, the odd grey dead twig) for per-leaf vertex colours"""
    if fname not in _PAL:
        im = bpy.data.images.load(str(ROOT / "landscape" / "maps" / "flora" / fname), check_existing=True)
        w_, h_ = im.size; px = np.empty(w_ * h_ * 4, np.float32); im.pixels.foreach_get(px); px = px.reshape(-1, 4)
        px = px[px[:, 3] > 0.9, :3]
        px = px[np.random.default_rng(seed).integers(0, len(px), n)]
        _PAL[fname] = np.where(px <= 0.04045, px / 12.92, ((px + 0.055) / 1.055) ** 2.4)
    return _PAL[fname]


def proto(name, kind, seed):
    """a dwarf-shrub clump along +Z: stems with leaves. heather: dense fine sprigs, mauve tips; lingonberry: low, small glossy
    dark leaves; blueberry: taller, bright green; fern: a few arching fronds (the swale)"""
    r = np.random.default_rng(seed)
    V, F, C, LF, UVmap = [], [], [], [], {}
    leaf_img = "leaf1" if kind == "blueberry" else f"leaf{1 + seed % 2}"      # (the second blueberry leaf read yellow)
    # (round 12, Roman: the bank plants vs the Lindsjøen photos: heather a fine dense olive mound, not 16 bare sprigs;
    # bilberry bushier: more stems, twice the leaves)
    spec = {"heather": (34, (0.1, 0.28), 0.005, 0, (0.07, 0.09, 0.04)), "lingonberry": (26, (0.06, 0.15), 0.0, 12, (0.025, 0.07, 0.018)),
            "blueberry": (26, (0.16, 0.32), 0.0, 20, (0.07, 0.15, 0.03)), "fern": (8, (0.35, 0.6), 0.0, 14, (0.06, 0.14, 0.03))}[kind]
    n, (h0, h1), sprig_w, leaves, col = spec
    col = np.array(col)
    pal = photo_palette("heather_mound.png", seed=seed) * np.array([0.62, 0.95, 0.7]) if kind == "heather" else None   # (the photo is olive-brown: R > G; nudged green, its spread kept)
    for _ in range(n):
        az = r.uniform(0, 2 * math.pi); lean = r.uniform(0.1, 0.5) if kind != "fern" else r.uniform(0.6, 1.1); h = r.uniform(h0, h1)
        base = np.array([r.normal(0, 0.03), r.normal(0, 0.03), 0]); d = np.array([math.cos(az), math.sin(az), 0]); side = np.array([-d[1], d[0], 0])
        if kind == "heather":                                          # a mound: wider base, the outer sprigs shorter + leaning out
            base = np.array([r.normal(0, 0.07), r.normal(0, 0.07), 0]); rr_ = min(1.0, np.hypot(*base[:2]) / 0.14)
            h *= 1.0 - 0.45 * rr_; lean = 0.15 + 0.6 * rr_ + r.uniform(0, 0.15)
            d = np.array([base[0], base[1], 0]) / (np.hypot(*base[:2]) + 1e-6) if rr_ > 0.2 else d; side = np.array([-d[1], d[0], 0])
        pts = [base + d * lean * h * t * t + np.array([0, 0, h * (t - (0.5 if kind == "fern" else 0.2) * lean * t * t)]) for t in np.linspace(0, 1, 5)]
        if kind == "heather":                                          # Calluna: a wiry twig + side shoots, clothed in tiny scale leaves
            twigs = [pts]
            for _ in range(int(r.integers(3, 7))):                     # side shoots from the lower 60 %, some branching again
                k0 = int(r.integers(1, 4)); a2 = az + r.normal(0, 0.9); d2 = np.array([math.cos(a2), math.sin(a2), 0]); h2 = h * r.uniform(0.35, 0.7)
                b0 = pts[k0]
                sh_ = [b0 + d2 * 0.35 * h2 * t * t + np.array([0, 0, h2 * t * 0.9]) for t in np.linspace(0, 1, 4)]
                twigs.append(sh_)
                if r.random() < 0.5:
                    a3_ = a2 + r.normal(0, 0.8); d3 = np.array([math.cos(a3_), math.sin(a3_), 0]); h3 = h2 * r.uniform(0.4, 0.7)
                    twigs.append([sh_[1] + d3 * 0.3 * h3 * t * t + np.array([0, 0, h3 * t * 0.9]) for t in np.linspace(0, 1, 3)])
            flower = r.random() < 0.1                                  # (0.3: the mauve tips are what you see from above: read purple)
            for tw in twigs:
                tw = np.array(tw)
                for k in range(len(tw) - 1):                           # the wood
                    o = len(V); w = 0.0012
                    V += [tw[k] - side * w, tw[k] + side * w, tw[k + 1] + side * w, tw[k + 1] - side * w]; F.append([o, o + 1, o + 2, o + 3])
                    C += [np.array([0.07, 0.05, 0.035])] * 4
                for q in range(int(26 * len(tw) / 5)):                 # the scale leaves, thick along the upper 75 %
                    t = r.uniform(0.25, 1.0); seg_ = min(int(t * (len(tw) - 1)), len(tw) - 2); f_ = t * (len(tw) - 1) - seg_
                    pp = tw[seg_] + (tw[seg_ + 1] - tw[seg_]) * f_
                    a3 = r.uniform(0, 2 * math.pi); ld = np.array([math.cos(a3), math.sin(a3), 1.4]); ld /= np.linalg.norm(ld)
                    nr = np.cross(ld, np.array([0, 0, 1.0])); nr /= (np.linalg.norm(nr) + 1e-9)
                    ll_ = 0.006; lw_ = 0.0016
                    o = len(V); V += [pp, pp + ld * ll_ * 0.5 + nr * lw_, pp + ld * ll_, pp + ld * ll_ * 0.5 - nr * lw_]; F.append([o, o + 1, o + 2, o + 3])
                    c = pal[int(r.integers(0, len(pal)))] if pal is not None else col * r.uniform(0.75, 1.2)
                    if flower and t > 0.7:
                        c = np.array([0.36, 0.2, 0.32]) * r.uniform(0.7, 1.1)
                    C += [c] * 4
            continue
        for k in range(4):                                             # the stem
            o = len(V); w = 0.0025 if kind != "fern" else 0.002
            V += [pts[k] - side * w, pts[k] + side * w, pts[k + 1] + side * w, pts[k + 1] - side * w]; F.append([o, o + 1, o + 2, o + 3]); C += [col * 0.6] * 4
        for k in range(leaves):                                        # the leaves (fern: pinnae both sides)
            t = (k + 1) / (leaves + 1) if kind == "fern" else r.uniform(0.25, 1)
            p = pts[0] + (pts[-1] - pts[0]) * t if kind != "fern" else pts[min(3, int(t * 4))] + (pts[min(4, int(t * 4) + 1)] - pts[min(3, int(t * 4))]) * (t * 4 % 1)
            if kind in ATLAS:                                          # a photo leaf card (plants/maps/lingon|blueberry), cupped
                info = ATLAS[kind][leaf_img]
                a_ = r.uniform(0, 2 * math.pi)
                ld = np.array([math.cos(a_), math.sin(a_), r.uniform(0.35, 0.9)]); ld /= np.linalg.norm(ld)
                ll = {"lingonberry": r.uniform(0.016, 0.026), "blueberry": r.uniform(0.02, 0.032)}[kind]; lw = ll * info["aspect"]
                bb = np.cross(ld, np.array([0, 0, 1.0])); bb /= (np.linalg.norm(bb) + 1e-9)
                nn = np.cross(bb, ld)
                o = len(V); G = 3
                for jv in range(G):
                    for ju in range(G):
                        u_, v_ = ju / (G - 1), jv / (G - 1)
                        x_ = (u_ - info["midrib_u"]) * lw; y_ = v_ * ll
                        UVmap[len(V)] = (u_, v_)
                        V.append(p + ld * y_ + bb * x_ + nn * (0.18 * (2 * x_ / lw) ** 2 * lw - 0.1 * v_ * v_ * ll))
                        C.append(col)
                for jv in range(G - 1):
                    for ju in range(G - 1):
                        LF.append([o + jv * G + ju, o + jv * G + ju + 1, o + (jv + 1) * G + ju + 1, o + (jv + 1) * G + ju])
                continue
            for sgn in ((-1, 1) if kind == "fern" else (1,)):
                ld = side * sgn if kind == "fern" else np.array([math.cos(r.uniform(0, 6.3)), math.sin(r.uniform(0, 6.3)), r.uniform(-0.1, 0.5)])
                ld = ld / np.linalg.norm(ld)
                ll = {"lingonberry": 0.016, "blueberry": 0.024, "fern": 0.07 * (1 - 0.6 * t)}[kind]; lw = ll * (0.55 if kind != "fern" else 0.18)
                nrm = np.cross(ld, np.array([0, 0, 1.0])); nrm = nrm / (np.linalg.norm(nrm) + 1e-9)
                o = len(V)
                V += [p, p + ld * ll * 0.5 + nrm * lw, p + ld * ll, p + ld * ll * 0.5 - nrm * lw]; F.append([o, o + 1, o + 2, o + 3])
                C += [col * r.uniform(0.8, 1.25)] * 4
    nF = len(F)
    me = bpy.data.meshes.new(name); me.from_pydata([tuple(v) for v in V], [], F + LF)
    ca = me.color_attributes.new("col", "FLOAT_COLOR", "POINT")
    for i, c in enumerate(C):
        ca.data[i].color = (*np.clip(c, 0, 1), 1)
    o = bpy.data.objects.new(name, me); coll.objects.link(o); o.location = (0, 0, -2000)
    me.materials.append(proto_mat(name + "_m", {"heather": 0.7, "lingonberry": 0.32, "blueberry": 0.5, "fern": 0.55}[kind]))
    if LF:
        uvl = me.uv_layers.new(name="UVMap"); uvv = np.zeros((len(me.loops), 2), np.float32)
        lv = np.array([l.vertex_index for l in me.loops])
        UVa = np.zeros((len(V), 2), np.float32)
        for vi, uvp in UVmap.items():
            UVa[vi] = uvp
        uvl.data.foreach_set("uv", UVa[lv].ravel())
        va = me.attributes.new("var", "FLOAT", "POINT"); va.data.foreach_set("value", r.uniform(-0.8, 0.8, len(V)).astype(np.float32))
        me.materials.append(pothos_material(leaf_img, ROOT / "plants" / "maps" / ATLAS_DIR[kind], rough=0.3 if kind == "lingonberry" else 0.45, val=0.85 if kind == "lingonberry" else 0.7, bump=0.0004))
        mi = np.zeros(len(me.polygons), np.int32); mi[nF:] = 1; me.polygons.foreach_set("material_index", mi)
    return o


heath_protos = [proto(f"heather_{i}", "heather", i) for i in range(3)] + [proto(f"lingon_{i}", "lingonberry", 10 + i) for i in range(3)] + \
               [proto(f"blueb_{i}", "blueberry", 20 + i) for i in range(2)]
swale_protos = [ground.grass_proto("tuft_meadow_e", "meadow", coll)] + heath_protos[3:8]     # sedge + lingonberry + blueberry (the dry hair grass read as straw)
bedg = mesh_obj("stream_bed", V + np.array([0, 0, 0.004]), F[in_bed], bc.pbr_material("river_gravel_grey", "river_small_rocks", 1.0, piece_var=0.0, val=0.72, sat=0.2))
core = ((cxs < 52.0) & (cys > -10.0) & (cys < 25.0))
# the island: one low lingonberry carpet under the spruce, inside a band of granite setts (no mixed heath: "more intentional")
r_isl = np.hypot(cxs - LOOP[0], cys - LOOP[1])
in_isl = r_isl < 3.97
cell_free &= ~(r_isl < LOOP[2] + 0.1) | in_isl
dcam = np.hypot(cxs - CAM_XY[0], cys - CAM_XY[1])
near_cam = dcam < NEAR_R
cell_free_all = cell_free.copy()
cell_free &= near_cam
if SHOT == "aerial":
    core &= False                                     # (from the air: one lighter density everywhere)
# drifts (round 2, "more intentional"): the forecourt heath in broad sweeps, not one even mix: low lingonberry carpets,
# heather drifts, the mixed heath between (a slow noise field, ~6-10 m across)
drift = np.sin(cxs * 0.55 + 1.3) * np.cos(cys * 0.48 - 0.7) + 0.6 * np.sin(cxs * 0.23 - cys * 0.31 + 2.0)
d_lin, d_hea = drift < -0.4, drift > 0.5
base_sel = cell_free & ~in_swale & ~in_isl & core
for nm, sel, protos, dens in (("heath_lingon", base_sel & d_lin, heath_protos[3:6], 70), ("heath_heather", base_sel & d_hea, heath_protos[0:3] + heath_protos[3:4] + heath_protos[6:7], 42),
                              ("heath_plants", base_sel & ~d_lin & ~d_hea, heath_protos, 34), ("heath_outer", cell_free & ~in_swale & ~in_isl & ~core, heath_protos, 26), ("heath_grass", cell_free & ~in_swale & ~in_isl, [ground.grass_proto("tuft_dry_e", "dry", coll)], 3),
                              ("swale_plants", cell_free & in_swale, swale_protos, 75), ("island_carpet", cell_free & in_isl & (not os.environ.get("ENT_ISLAND", "v4") == "v4"), heath_protos[3:6], 95)):
    o = mesh_obj(nm, V2, F[sel], heath.data.materials[0])
    md = o.modifiers.new("plants", "NODES"); md.node_group = ground.grass_nodes("GN_" + nm, protos, dens, seed=len(nm))
# beyond the near radius (round 11: the bare heath caught the low sun like snow in the door view): the same heath, lighter
far_sel = cell_free_all & ~near_cam & ~in_swale & ~in_isl & (dcam < 90.0)
if far_sel.any():
    o = mesh_obj("heath_far", V2, F[far_sel], heath.data.materials[0])
    md = o.modifiers.new("plants", "NODES"); md.node_group = ground.grass_nodes("GN_heath_far", heath_protos, 16, seed=31)

# ---------------------------------------------------------------- litter (round 8, Roman: "we need more foliage on the ground like
# debris ... to make it feel alive, it is way too dead"): generated top-down photos cut out (landscape/maps/litter, gpt-image-1.5
# transparent), laid flat as cards among the plants: spruce cones + twigs under the island spruce, birch leaves under the
# groves (and a few blown about), reindeer lichen + dry grass + pine litter through the heath, the odd fallen branch
LIT = ROOT / "landscape" / "maps" / "litter"


def litter_card(name, fname, size, lift=0.006):
    me = bpy.data.meshes.new(name); h = size / 2
    me.from_pydata([(-h, -h, lift), (h, -h, lift), (h, h, lift), (-h, h, lift)], [], [(0, 1, 2, 3)])
    uvl = me.uv_layers.new(name="UVMap"); uvl.data.foreach_set("uv", [0, 0, 1, 0, 1, 1, 0, 1])
    m = bpy.data.materials.get("litter_" + fname)
    if not m:
        m = bpy.data.materials.new("litter_" + fname); m.use_nodes = True
        N, L = m.node_tree.nodes, m.node_tree.links; bsdf = N["Principled BSDF"]
        t = N.new("ShaderNodeTexImage"); t.image = bpy.data.images.load(str(LIT / fname), check_existing=True)
        hs = N.new("ShaderNodeHueSaturation"); hs.inputs["Value"].default_value = 0.8; L.new(t.outputs["Color"], hs.inputs["Color"])
        L.new(hs.outputs[0], bsdf.inputs["Base Color"]); L.new(t.outputs["Alpha"], bsdf.inputs["Alpha"])
        bsdf.inputs["Roughness"].default_value = 0.75
    me.materials.append(m)
    o = bpy.data.objects.new(name, me); coll.objects.link(o); o.location = (0, 0, -2000)
    return o


lit_spruce = [litter_card("lit_spruce", "spruce_litter.png", 0.55)]
lit_birch = [litter_card("lit_birch", "birch_litter.png", 0.55)]
lit_heath = [litter_card("lit_heath", "heath_litter.png", 0.35), litter_card("lit_pine", "pine_litter.png", 0.45),
             litter_card("lit_heath_s", "heath_litter.png", 0.22)]
in_grove = ((bump(cxs, cys, *GROVE) > 0.02) | (bump(cxs, cys, *GROVE_S) > 0.02))
lit_sel = cell_free & ~in_bed
for nm, sel, protos, dens in (("litter_island", lit_sel & in_isl & (not os.environ.get("ENT_ISLAND", "v4") == "v4"), lit_spruce, 5.0), ("litter_grove", lit_sel & in_grove, lit_birch, 4.0),
                              ("litter_heath", lit_sel & ~in_isl & ~in_grove, lit_heath + lit_birch, 4.0)):
    o = mesh_obj(nm, V2, F[sel], heath.data.materials[0])
    md = o.modifiers.new("litter", "NODES"); md.node_group = ground.grass_nodes("GN_" + nm, protos, dens, seed=len(nm) + 40)
# strays on the paving where the planting meets it: a leaf drift, needles (small cards, few)
lit_stray = [litter_card("lit_birch_s", "birch_litter.png", 0.28), litter_card("lit_spruce_s", "spruce_litter.png", 0.3)]

gf = bpy.data.objects.get("granite_forecourt")
if gf:
    o = bpy.data.objects.new("litter_paving", gf.data); coll.objects.link(o)            # its own object: only the strays render from it
    md = o.modifiers.new("litter", "NODES"); ng_ = md.node_group = ground.grass_nodes("GN_litter_paving", lit_stray, 0.07, seed=91)
    jo_ = [n_ for n_ in ng_.nodes if n_.bl_idname == "GeometryNodeJoinGeometry"][0]
    for l_ in list(ng_.links):
        if l_.to_node == jo_ and l_.from_node.bl_idname == "NodeGroupInput":
            ng_.links.remove(l_)                                                          # (drop the stone: granite_forecourt renders it)
# fallen branches: on the heath edges and the bank tops, lying with the slope
for i, (bx, by, yaw) in enumerate(((47.5, 18.2, 0.4), (35.2, 24.5, 2.1), (54.5, -3.2, 1.2), (49.0, 1.8, 2.8), (43.0, 22.8, 0.9))):
    br_ = litter_card(f"branch_{i}", "dead_branch.png", rng.uniform(1.3, 1.8), lift=0.02)
    br_.location = (bx, by, float(terrain(bx, by)) + 0.45 * float(bump(bx, by, *GROVE)) + 0.4 * float(bump(bx, by, *GROVE_S)) + 0.02)
    br_.rotation_euler[2] = yaw
# ---------------------------------------------------------------- wildflowers + ferns (round 9, Roman: "go for it" on native colour):
# generated side-view photos cut out (landscape/maps/flora, gpt-image-1.5 transparent) as three crossed upright cards, a little
# translucent so the low sun glows through; each species where it grows here
FLO = ROOT / "landscape" / "maps" / "flora"
FLORA = {  # name: (file, height m, alpha bbox in px: x0, x1, y0 (top), y1 (base), image w, h)
    "harebell": ("harebell.png", 0.24, (222, 763, 228, 1282, 1024, 1536)),
    "heather_bloom": ("heather_bloom.png", 0.26, (25, 998, 199, 870, 1024, 1024)),
    "hairgrass": ("hairgrass.png", 0.4, (102, 915, 105, 1329, 1024, 1536)),
    "ladyfern": ("ladyfern.png", 0.7, (18, 1004, 155, 920, 1024, 1024)),
}


def flora_card(kind, var=0):
    """var 0 the whole clump, 1 mirrored, 2 a narrow slice of it (a stem or two), shorter (Roman: "why do they all look so
    uniform and so large")"""
    fname, H, (x0, x1, y0, y1, iw, ih) = FLORA[kind]
    if var == 2:
        w_ = x1 - x0; x0, x1 = x0 + 0.3 * w_, x0 + 0.68 * w_; H *= 0.8
    W = H * (x1 - x0) / (y1 - y0); u0, u1, v0, v1 = x0 / iw, x1 / iw, 1 - y1 / ih, 1 - y0 / ih
    if var == 1:
        u0, u1 = u1, u0
    V_, F_, UV_ = [], [], []
    for k_ in range(3):                                                   # three crossed planes, 60 degrees apart
        a_ = math.pi * k_ / 3; dx, dy = math.cos(a_) * W / 2, math.sin(a_) * W / 2; o_ = len(V_)
        V_ += [(-dx, -dy, -0.03), (dx, dy, -0.03), (dx, dy, H - 0.03), (-dx, -dy, H - 0.03)]
        F_.append((o_, o_ + 1, o_ + 2, o_ + 3)); UV_ += [u0, v0, u1, v0, u1, v1, u0, v1]
    me = bpy.data.meshes.new(f"flora_{kind}_{var}"); me.from_pydata(V_, [], F_)
    uvl = me.uv_layers.new(name="UVMap"); uvl.data.foreach_set("uv", UV_)
    m = bpy.data.materials.get("flora_" + kind)
    if not m:
        m = bpy.data.materials.new("flora_" + kind); m.use_nodes = True
        N, L = m.node_tree.nodes, m.node_tree.links; bsdf = N["Principled BSDF"]; out = N["Material Output"]
        t = N.new("ShaderNodeTexImage"); t.image = bpy.data.images.load(str(FLO / fname), check_existing=True)
        hs = N.new("ShaderNodeHueSaturation"); hs.inputs["Saturation"].default_value = 0.85; hs.inputs["Value"].default_value = {"hairgrass": 0.45, "fireweed": 0.7}.get(kind, 0.8)   # (the hair-grass heads read as white pom-poms)
        L.new(t.outputs["Color"], hs.inputs["Color"]); L.new(hs.outputs[0], bsdf.inputs["Base Color"]); bsdf.inputs["Roughness"].default_value = 0.6
        tr = N.new("ShaderNodeBsdfTranslucent"); L.new(hs.outputs[0], tr.inputs["Color"])
        mx = N.new("ShaderNodeMixShader"); mx.inputs[0].default_value = 0.3; L.new(bsdf.outputs[0], mx.inputs[1]); L.new(tr.outputs[0], mx.inputs[2])
        tp = N.new("ShaderNodeBsdfTransparent"); mx2 = N.new("ShaderNodeMixShader")
        L.new(t.outputs["Alpha"], mx2.inputs[0]); L.new(tp.outputs[0], mx2.inputs[1]); L.new(mx.outputs[0], mx2.inputs[2])
        L.new(mx2.outputs[0], out.inputs["Surface"])
    me.materials.append(m)
    o = bpy.data.objects.new(f"flora_{kind}_{var}", me); coll.objects.link(o); o.location = (0, 0, -2000)
    return o


FL = {k: [flora_card(k, v) for v in (0, 1, 2, 2)] for k in FLORA}     # (the slice twice: most plants are small ones)


def flora_nodes(name, protos, dens, seed, up_only=True):
    """the scatter, with a wide size spread (0.45-1.1, was 0.7-1.3)"""
    ng = ground.grass_nodes(name, protos, dens, seed=seed, up_only=up_only)
    for n_ in ng.nodes:
        if n_.bl_idname == "FunctionNodeRandomValue" and n_.data_type == "FLOAT" and abs(n_.inputs["Min"].default_value - 0.7) < 1e-6:
            n_.inputs["Min"].default_value, n_.inputs["Max"].default_value = 0.45, 1.1
    return ng


def clumps(fx, sd):
    """-1..1, patches ~1/fx m across: wildflowers come in drifts, not evenly"""
    return np.sin(cxs * fx + sd) * np.cos(cys * fx * 1.3 - sd * 0.7) + 0.35 * np.sin(cxs * fx * 2.7 - cys * fx * 1.9 + sd)


heath_all = cell_free & ~in_swale & ~in_isl & ~in_bed
for nm, sel, protos, dens in (("fl_heather", base_sel & d_hea, FL["heather_bloom"], 2.5),
                              ("fl_harebell", heath_all & ~in_grove & (clumps(0.9, 1.0) > 0.45), FL["harebell"], 1.2),
                              ("fl_hairgrass", heath_all & (clumps(0.6, 2.0) > 0.3), FL["hairgrass"], 0.6),
                              ("fl_hairgrass_swale", cell_free & in_swale & ~in_bed, FL["hairgrass"], 0.9),
                              ("fl_fern", cell_free & in_grove, FL["ladyfern"], 1.2),
                              ):          # (round 14: fireweed + goldenrod off: Roman "the wildflowers or that pink look so off")
    if sel.any():
        o = mesh_obj(nm, V2, F[sel], heath.data.materials[0])
        md = o.modifiers.new("plants", "NODES"); md.node_group = flora_nodes("GN_" + nm, protos, dens, seed=len(nm) + 70)
if SHOT == "build_only":
    print("protos", [(o.name, len(o.data.polygons), len(o.data.materials)) for o in heath_protos]); raise SystemExit
# ---------------------------------------------------------------- stones (Roman: "the stones look way too weird and bad": they were smooth eggs)
def stone_material(name, mapname, tile, tone=(0.85, 1.15), moss=0.0):
    """a generated close-up photo (landscape/maps/<mapname>_col/_h), box-projected at its real size; every stone its own tone;
    a darker, earthier band where it goes into the ground; moss on the up-facing tops if moss > 0"""
    m = bpy.data.materials.new(name); m.use_nodes = True
    N, L = m.node_tree.nodes, m.node_tree.links
    b = N["Principled BSDF"]; b.inputs["Roughness"].default_value = 0.88
    tc = N.new("ShaderNodeTexCoord"); oi = N.new("ShaderNodeObjectInfo")
    off = N.new("ShaderNodeVectorMath"); off.operation = "SCALE"; L.new(oi.outputs["Random"], off.inputs["Scale"]); off.inputs[0].default_value = (13.7, 7.3, 5.1)
    ad = N.new("ShaderNodeVectorMath"); ad.operation = "ADD"; L.new(tc.outputs["Object"], ad.inputs[0]); L.new(off.outputs[0], ad.inputs[1])
    mp = N.new("ShaderNodeMapping"); mp.inputs["Scale"].default_value = (1 / tile,) * 3; L.new(ad.outputs[0], mp.inputs["Vector"])
    ci = N.new("ShaderNodeTexImage"); ci.image = bpy.data.images.load(str(ROOT / "landscape" / "maps" / f"{mapname}_col.jpg")); ci.projection = "BOX"; ci.projection_blend = 0.3
    hi = N.new("ShaderNodeTexImage"); hi.image = bpy.data.images.load(str(ROOT / "landscape" / "maps" / f"{mapname}_h.png")); hi.projection = "BOX"; hi.projection_blend = 0.3
    hi.image.colorspace_settings.name = "Non-Color"
    for t in (ci, hi):
        L.new(mp.outputs[0], t.inputs["Vector"])
    tn = N.new("ShaderNodeMapRange"); tn.inputs[3].default_value, tn.inputs[4].default_value = tone; L.new(oi.outputs["Random"], tn.inputs[0])
    bc_ = N.new("ShaderNodeBrightContrast"); bc_.inputs["Contrast"].default_value = 0.35; L.new(ci.outputs["Color"], bc_.inputs["Color"])
    hs = N.new("ShaderNodeHueSaturation"); L.new(tn.outputs[0], hs.inputs["Value"]); L.new(bc_.outputs[0], hs.inputs["Color"])
    hu = N.new("ShaderNodeMapRange"); hu.inputs[3].default_value = 0.47; hu.inputs[4].default_value = 0.53; L.new(oi.outputs["Random"], hu.inputs[0]); L.new(hu.outputs[0], hs.inputs["Hue"])
    # weathering: big soft darker patches and streaks down the sides
    wn = N.new("ShaderNodeTexNoise"); wn.inputs["Scale"].default_value = 1.6; wn.inputs["Detail"].default_value = 6; wn.inputs["Roughness"].default_value = 0.6
    L.new(ad.outputs[0], wn.inputs["Vector"])
    wr = N.new("ShaderNodeMapRange"); wr.inputs[1].default_value = 0.35; wr.inputs[2].default_value = 0.65; wr.inputs[3].default_value = 0.55; wr.inputs[4].default_value = 1.0
    L.new(wn.outputs["Fac"], wr.inputs[0])
    wm = N.new("ShaderNodeMix"); wm.data_type = "RGBA"; wm.blend_type = "MULTIPLY"; wm.inputs["Factor"].default_value = 1.0
    L.new(hs.outputs[0], wm.inputs["A"]); L.new(wr.outputs[0], wm.inputs["B"])
    # the foot: earthier and darker over the bottom 12 cm above the ground line (object z: 0 = ground)
    sep = N.new("ShaderNodeSeparateXYZ"); L.new(tc.outputs["Object"], sep.inputs[0])
    ft = N.new("ShaderNodeMapRange"); ft.inputs[1].default_value = -0.02; ft.inputs[2].default_value = 0.12; ft.inputs[3].default_value = 1; ft.inputs[4].default_value = 0
    L.new(sep.outputs["Z"], ft.inputs[0])
    mx = N.new("ShaderNodeMix"); mx.data_type = "RGBA"; mx.blend_type = "MULTIPLY"; L.new(ft.outputs[0], mx.inputs["Factor"])
    L.new(wm.outputs["Result"], mx.inputs["A"]); mx.inputs["B"].default_value = (0.45, 0.38, 0.3, 1)
    col = mx.outputs["Result"]
    if moss:
        gm = N.new("ShaderNodeNewGeometry"); sn = N.new("ShaderNodeSeparateXYZ"); L.new(gm.outputs["Normal"], sn.inputs[0])
        nz = N.new("ShaderNodeTexNoise"); nz.inputs["Scale"].default_value = 3.0; nz.inputs["Detail"].default_value = 8; L.new(tc.outputs["Object"], nz.inputs["Vector"])
        up = N.new("ShaderNodeMath"); up.operation = "MULTIPLY"; L.new(sn.outputs["Z"], up.inputs[0]); L.new(nz.outputs["Fac"], up.inputs[1])
        mf = N.new("ShaderNodeMapRange"); mf.inputs[1].default_value = 0.34; mf.inputs[2].default_value = 0.46; mf.inputs[4].default_value = moss   # (round 11: more of the top mossed, 0.42-0.52)
        L.new(up.outputs[0], mf.inputs[0])
        mm = N.new("ShaderNodeMix"); mm.data_type = "RGBA"; L.new(mf.outputs[0], mm.inputs["Factor"]); L.new(col, mm.inputs["A"])
        # (round 11: the feather-moss photo, not a flat green)
        mmp = N.new("ShaderNodeMapping"); mmp.inputs["Scale"].default_value = (1 / 0.7,) * 3; L.new(ad.outputs[0], mmp.inputs["Vector"])
        mt = N.new("ShaderNodeTexImage"); mt.image = bpy.data.images.load(str(ROOT / "landscape" / "maps" / "moss_col.jpg"), check_existing=True)
        mt.projection = "BOX"; mt.projection_blend = 0.3; L.new(mmp.outputs[0], mt.inputs["Vector"])
        mhs = N.new("ShaderNodeHueSaturation"); mhs.inputs["Value"].default_value = 0.8; L.new(mt.outputs["Color"], mhs.inputs["Color"])
        L.new(mhs.outputs[0], mm.inputs["B"]); col = mm.outputs["Result"]
    L.new(col, b.inputs["Base Color"])
    bp = N.new("ShaderNodeBump"); bp.inputs["Strength"].default_value = 0.5; bp.inputs["Distance"].default_value = 0.01
    L.new(hi.outputs["Color"], bp.inputs["Height"]); L.new(bp.outputs[0], b.inputs["Normal"])
    return m


boulder_m = stone_material("boulder_granite", "boulder", 1.1, (0.42, 0.66), moss=0.95)
cobble_m = stone_material("river_cobble", "cobble", 0.35, (0.38, 0.9))


def stone_mesh(name, r, aspect, seed, cuts, smooth_it=3, noise=0.035, sub=5):
    """a glacial stone: an ellipsoid sheared by random planes (the flat, chipped faces of split granite), the edges worn round,
    a little lumpy; origin at the ground line"""
    rr = np.random.default_rng(seed)
    bm = bmesh.new(); bmesh.ops.create_icosphere(bm, subdivisions=sub, radius=1.0)
    vs = np.array([v.co for v in bm.verts]) * np.array(aspect)
    for _ in range(cuts):
        n = rr.normal(0, 1, 3); n[2] = abs(n[2]) * 0.6 if rr.random() < 0.7 else n[2]; n /= np.linalg.norm(n)
        sup = (vs @ n).max(); d = sup * rr.uniform(0.5, 0.8)
        over = np.clip(vs @ n - d, 0, None)
        vs -= np.outer(over * rr.uniform(0.92, 1.0), n)
    for v, c in zip(bm.verts, vs):
        v.co = c
    for _ in range(smooth_it):                                         # worn edges, not rounded lumps
        bmesh.ops.smooth_vert(bm, verts=bm.verts, factor=0.35, use_axis_x=True, use_axis_y=True, use_axis_z=True)
    k = rr.normal(0, 1, (4, 3)); P = np.array([v.co for v in bm.verts])
    P = P * (1 + sum(np.sin(P @ k[i] * (2.5 + 1.5 * i) + i) * noise / (1 + i) for i in range(4)))[:, None]
    for v, c in zip(bm.verts, P):
        v.co = c
    for f in bm.faces:
        f.smooth = True
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free()
    me.transform(__import__("mathutils").Matrix.Diagonal((r, r, r, 1)))
    return me


def place_stone(name, me, x, y, sink, mat, yaw):
    zs = me.vertices; zmin = min(v.co.z for v in zs); zmax = max(v.co.z for v in zs)
    zb = float(terrain(x, y)) + 0.45 * float(bump(x, y, *GROVE)) + 0.4 * float(bump(x, y, *GROVE_S)) - 0.38 * float(bump(x, y, *SWALE)) + 0.02 \
        + 0.03 * math.sin(x * 1.3) * math.cos(y * 1.7)          # (the ground's own ripple: without it the cobbles sank under the bed)
    me.transform(__import__("mathutils").Matrix.Translation((0, 0, -(zmin + (zmax - zmin) * sink))))
    o = bpy.data.objects.new(name, me); coll.objects.link(o); me.materials.append(mat)
    o.location = (x, y, zb); o.rotation_euler[2] = yaw
    return o


# boulders: glacial erratics in small clusters (one big one with smaller ones leaning on it), half buried in the heath
CLUSTERS = [((44.9, 16.4), 1.15, 3), ((42.3, 7.6), 0.8, 2), ((34.8, 1.4), 0.95, 2)]   # three groups: between the paths, the swale's head, the bike path (the lone stones read as scattered)
k_ = 0
for (cx, cy), R, n in CLUSTERS:
    for j in range(n):
        r = R if j == 0 else R * rng.uniform(0.3, 0.5)
        a = rng.uniform(0, 2 * math.pi); dd = 0 if j == 0 else R * rng.uniform(0.95, 1.3)
        me = stone_mesh(f"boulder_{k_}", r, (1.0, rng.uniform(0.7, 0.9), rng.uniform(0.5, 0.68)), 200 + k_, cuts=int(rng.integers(9, 14)), smooth_it=1, noise=0.045)
        place_stone(f"boulder_{k_}", me, cx + math.cos(a) * dd, cy + math.sin(a) * dd, rng.uniform(0.3, 0.42), boulder_m, rng.uniform(0, 6.3)); k_ += 1
# river stones: a dry stream bed down the middle of the swale, packed, bigger ones at the bends, smaller ones in between
for i in range(900):
    t = rng.uniform(-1, 1); x = SWALE[0] + t * SWALE[2] * 0.82; y = SWALE[1] + 0.35 * math.sin(t * 2.4) + float(np.clip(rng.normal(0, 0.17), -0.36, 0.36))
    r = float(rng.choice([rng.uniform(0.03, 0.08), rng.uniform(0.08, 0.16), rng.uniform(0.16, 0.3)], p=[0.6, 0.3, 0.1]))
    me = stone_mesh(f"cobble_{i}", r, (1.0, rng.uniform(0.55, 0.85), rng.uniform(0.3, 0.5)), 500 + i, cuts=int(rng.integers(1, 5)), smooth_it=3, noise=0.04, sub=3)
    place_stone(f"cobble_{i}", me, x, y, rng.uniform(0.25, 0.4), cobble_m, rng.uniform(0, 6.3))
tick("heath + rocks")
tick("before road")
# ---------------------------------------------------------------- the arrival road (VISION: a narrow Nordic forest road, clean black
# asphalt, no lines): from the loop east, 4.5 m + 0.75 gravel shoulders, on the ground (it was only a gravel texture on the terrain)
import json as _json  # noqa: E402
_site = _json.loads((ROOT / "model" / "building.json").read_text())["site"]["features"]
RD = np.array([p_[:2] for p_ in _site["road"]["points"] if p_[0] < 240])[::-1]           # from the loop outwards
RD = np.array([pp for pp in RD])


def ribbon(name, pts, w, mat, lift, zfun, step=0.8):
    P = np.array(pts, float); seg = np.diff(P, axis=0); L = np.hypot(*seg.T); cum = np.r_[0, np.cumsum(L)]
    ss = np.arange(0, cum[-1] + 1e-6, step); V_, F_ = [], []
    for k, t in enumerate(ss):
        i = min(np.searchsorted(cum, t, side="right") - 1, len(seg) - 1); f = (t - cum[i]) / L[i]
        c = P[i] + seg[i] * f; tg = seg[i] / L[i]; n = np.array([-tg[1], tg[0]])
        zc = zfun(c[0], c[1], t, tg)                                   # level across, like a real road (the banks lifted it)
        for sgn in (-1, 1):
            q = c + n * sgn * w / 2; V_.append((q[0], q[1], zc + lift))
        if k:
            o = 2 * k; F_.append([o - 2, o - 1, o + 1, o])
    o_ = mesh_obj(name, V_, F_, mat, smooth=True); o_["centre"] = 1
    RIB[name] = np.array(V_)
    return o_


RIB = {}


def zroad(x, y, t, tg):
    return float(np.mean([ground_far(x + tg[0] * d, y + tg[1] * d) for d in (-1.6, -0.8, 0, 0.8, 1.6)]))   # along the road only


gravel_m = bc.pbr_material("road_shoulder_grey_v4", "gravel_ground_01", 2.0, piece_var=0.0, val=0.56, sat=0.6)   # (round 10: val 0.3 read as a black rubber strip, 0.5 still blue-dark; round 14: 0.68 read pale)   # grey crushed rock (it read as a beige ribbon)
ribbon("road_shoulders", RD, 4.6 if WALLS else 5.6, gravel_m, 0.02, zroad)   # (walls: no gravel shoulder)
ra_ = ribbon("road_asphalt", RD, 4.5, asphalt_material(lanes=True), 0.045, zroad)
_uvl = ra_.data.uv_layers.new(name="lane"); _lv = np.array([l_.vertex_index for l_ in ra_.data.loops])   # u along (m), v across (0..1)
_uvv = np.stack([(_lv // 2) * 0.8, (_lv % 2).astype(float)], 1).astype(np.float32); _uvl.data.foreach_set("uv", _uvv.ravel())
tick("road ribbons")
td = bpy.data.objects.get("terrain_detail")
if td:                                   # the ground under the road + shoulders pushed 8 cm below them
    n_ = len(td.data.vertices); co = np.zeros(n_ * 3, np.float32); td.data.vertices.foreach_get("co", co); co = co.reshape(-1, 3)
    mw = np.array(td.matrix_world); wz = co @ mw[:3, :3].T + mw[:3, 3]
    sel = np.nonzero((wz[:, 0] > 68) & (wz[:, 0] < 245) & (wz[:, 1] > -30) & (wz[:, 1] < 40))[0]
    R_ = RIB["road_shoulders"]; Cn = (R_[0::2] + R_[1::2]) / 2                                   # centre points + their level
    lowered = 0
    for i0 in range(0, len(sel), 20000):
        ii = sel[i0:i0 + 20000]; P_ = wz[ii]
        d2 = (P_[:, None, 0] - Cn[None, :, 0]) ** 2 + (P_[:, None, 1] - Cn[None, :, 1]) ** 2
        j = np.argmin(d2, 1); dd = np.sqrt(d2[np.arange(len(ii)), j])
        m_ = (dd < 3.4) & (P_[:, 2] > Cn[j, 2] - 0.06)
        wz[ii[m_], 2] = Cn[j[m_], 2] - 0.06; lowered += int(m_.sum())
    inv = np.linalg.inv(mw); co = (wz - mw[:3, 3]) @ inv[:3, :3].T
    td.data.vertices.foreach_set("co", co.ravel().astype(np.float32)); td.data.update()
    print("terrain_detail: lowered", lowered, "vertices under the road")
tick("road ground lowered")
# the garage ramp's open cut: dry-laid granite walls (as the building's plinth), not white concrete; an asphalt floor
gp = bpy.data.materials.get("granite_plinth")
for o in bpy.data.objects:
    if o.name.startswith("FDN-ramp-wall") and gp:
        o.data.materials.clear(); o.data.materials.append(gp)
RP = _site["garage_ramp"]
ribbon("ramp_asphalt", [(128.0, 8.0), (100.0, 3.0), (78.5, -0.9)], RP["width"] - 0.3, asph_m, 0.03,   # the open cut only (from x 78 it is a tunnel)
       lambda x, y, t, tg: ground_far(x, y))
for n_ in ("FDN-ramp-wall-2L", "FDN-ramp-wall-2R", "FDN-ramp-tunnel-roof"):
    if n_ in bpy.data.objects:
        bpy.data.objects[n_].hide_render = True
# the road's banks (the cut + its clearance read as bare slopes): heath grown back over them, stones, pines on the tops
# REALISM_RULES 2 (Roman, picking imagegen v4: "those nice cobblestone things, which I think we should definitely add ... the
# side walls of the road"): low dry-stacked granite walls hold the banks back, the face 2.95 m off the centre, leaning back
WALL_RUN = []
WALL_FACE = 2.27                         # (Roman: "no gravel ... it literally is right up to the road": the asphalt edge is 2.25)


def wall_h(wr):
    c, n, tg, zc, t, side = wr
    g_ = ground_far(*(c + n * 3.6))
    return float(np.clip(g_ - zc + 0.25, 0.45, 0.85) + 0.06 * math.sin(t * 0.37 + side))   # (the cut's height, a slow wander)


VB_, FB_, FCOL_ = [], [], []
for side in (-1, 1):
    P = RD; seg = np.diff(P, axis=0); Lr = np.hypot(*seg.T); cum = np.r_[0, np.cumsum(Lr)]
    offs = np.arange(2.7, 15.0, 0.5); rz = []                                  # (from the shoulder's edge: a dark gap showed)
    rows = []
    for t in np.arange(0, cum[-1], 0.5):
        i = min(np.searchsorted(cum, t, side="right") - 1, len(seg) - 1); c = P[i] + seg[i] * (t - cum[i]) / Lr[i]
        tg = seg[i] / Lr[i]; n = np.array([-tg[1], tg[0]]) * side
        rows.append([(c + n * o_) for o_ in offs]); rz.append(zroad(c[0], c[1], t, tg) + 0.008)   # (just under the shoulder: no seam)
        WALL_RUN.append((c, n, tg, rz[-1], t, side))
    rows = np.array(rows); o0 = len(VB_)
    for r_, zc_, wr_ in zip(rows, rz, WALL_RUN[-len(rz):]):
        wh_ = wall_h(wr_)
        for q, o_ in zip(r_, offs):
            g_ = ground_far(q[0], q[1]) + 0.012
            if WALLS and o_ >= 3.6:         # (behind the cap the bank never dips below it: the trench read as a divot, Roman)
                VB_.append((q[0], q[1], max(g_, zc_ + wh_ + 0.09 - 0.3 * (o_ - 3.2)))); continue
            if WALLS and o_ < 3.6:          # (the bank sits on the wall's top, from behind its face: the plants spill over it)
                q = wr_[0] + wr_[1] * (WALL_FACE + 0.15 if o_ < 3.0 else o_)   # a rounded moss cushion over the top ("weed-whacked",
                VB_.append((q[0], q[1], max(g_ + 0.06, zc_ + wh_ + (-0.08 if o_ < 3.0 else 0.09)))); continue   # Roman), its lip tucked into the top course
            VB_.append((q[0], q[1], max(g_, zc_) if o_ < 3.6 else g_))   # (the bank starts level with the shoulder: a shadowed step showed)
    nr, no = rows.shape[0], rows.shape[1]
    for a_ in range(nr - 1):
        for b_ in range(no - 1):
            FB_.append([o0 + a_ * no + b_, o0 + a_ * no + b_ + 1, o0 + (a_ + 1) * no + b_ + 1, o0 + (a_ + 1) * no + b_]); FCOL_.append(b_)
VB_ = np.array(VB_)
keep_ = [f for f in FB_ if VB_[f[0], 0] > 73.5]                       # (the loop's own heath covers the rest)
wall_m = stone_material("wall_granite", "boulder", 0.8, (0.7, 0.95), moss=0.45)
if WALLS:                                # the stones: 24 split-granite shapes, laid in courses, merged into one mesh
    import mathutils as _mu
    rw_ = np.random.default_rng(77); PROTO_W = []
    for k_ in range(24):
        me_ = stone_mesh(f"_wst_{k_}", 1.0, (1.0, 0.75, 0.55), 1300 + k_, cuts=12, smooth_it=1, noise=0.03, sub=3)
        pv_ = np.array([v.co for v in me_.vertices]); lo_, hi_ = pv_.min(0), pv_.max(0)
        u_ = 2 * (pv_ - (lo_ + hi_) / 2) / (hi_ - lo_)
        u_ = np.sign(u_) * np.abs(u_) ** rw_.uniform(0.32, 0.55) * (1 + rw_.normal(0, 0.035, u_.shape))   # squared up but worn (round read as sandbags, 0.3 as new blocks)
        PROTO_W.append((u_ / 2, [list(p_.vertices) for p_ in me_.polygons])); bpy.data.meshes.remove(me_)
    WV_, WPF_, WB_ = [], [], []
    for side in (-1, 1):
        run_ = [w for w in WALL_RUN if w[5] == side and w[0][0] > 75.0]
        tt_ = np.array([w[4] for w in run_])
        for course_ in range(6):
            pos_ = rw_.uniform(0, 0.3)
            while pos_ < tt_[-1]:
                ln_ = rw_.choice([rw_.uniform(0.16, 0.3), rw_.uniform(0.3, 0.55), rw_.uniform(0.5, 0.8)], p=[0.35, 0.45, 0.2]); j_ = min(int(np.searchsorted(tt_, pos_)), len(run_) - 1)
                c, n, tg, zc, t, _s = run_[j_]; wh_ = wall_h(run_[j_])
                hc_ = wh_ / max(3, int(round(wh_ / 0.19)))                     # course height: 3-5 courses to the top
                z0_ = -0.06 + course_ * hc_
                if z0_ + hc_ * 0.5 > wh_:
                    pos_ += ln_; continue
                hs_ = hc_ * rw_.uniform(0.7, 1.15); dp_ = rw_.uniform(0.34, 0.5)   # (uneven courses: v4's rubble, not blocks)
                lean_ = 0.14 * (z0_ + hs_ / 2)                                  # the batter: 14 % back
                ctr_ = c + tg * (pos_ - t) + n * (WALL_FACE + lean_ + dp_ / 2 + rw_.normal(0, 0.02))
                pv_, pf_ = PROTO_W[int(rw_.integers(24))]; WPF_.append(pf_)
                sc_ = np.array([ln_ - 0.025, dp_, hs_ - 0.012])
                R_ = np.array(_mu.Euler((rw_.normal(0, 0.04), rw_.normal(0, 0.04), math.atan2(tg[1], tg[0]) + rw_.normal(0, 0.07))).to_matrix())
                v_ = (pv_ * sc_) @ R_.T + np.array([ctr_[0], ctr_[1], zc + z0_ + hs_ / 2 + rw_.normal(0, 0.012)])
                WV_.append(v_); WB_.append(int(rw_.integers(8)))
                pos_ += ln_
    for b_ in range(8):                  # 8 objects: the material's per-object random gives each its own tone (v4: no two alike)
        VS_, FS_, nv_ = [], [], 0
        for k_, (v_, bb_) in enumerate(zip(WV_, WB_)):
            if bb_ == b_:
                VS_.append(v_); FS_ += [[i_ + nv_ for i_ in f_] for f_ in WPF_[k_]]; nv_ += len(v_)
        mesh_obj(f"road_walls_{b_}", np.concatenate(VS_), FS_, wall_m, smooth=True)   # (v4: weathered grey granite, moss in the top joints)
    print("road walls:", len(WV_), "stones")
# REALISM_RULES 9 (Roman: "you don't have enough ferns ... just make it look like the actual AI generated reference"): ferns
# all over the banks and thick along the wall, the 3D fronds + the lady-fern photo cards (tall and airy: cards work)
FERNS = [proto(f"fern_bank_{i}", "fern", 40 + i) for i in range(3)]
for n_ in bpy.data.materials["flora_ladyfern"].node_tree.nodes:   # (the card read lime and swamped the banks: v4's ferns are a deeper green)
    if n_.bl_idname == "ShaderNodeHueSaturation":
        n_.inputs["Value"].default_value = 0.5; n_.inputs["Saturation"].default_value = 0.7
bank = mesh_obj("road_banks", VB_, keep_, heath.data.materials[0], smooth=True)
d_ = np.hypot(VB_[:, 0] - CAM_XY[0], VB_[:, 1] - CAM_XY[1])
near_f = [f for f, cn in zip(FB_, FCOL_) if VB_[f[0], 0] > 73.5 and d_[f[0]] < max(NEAR_R, 0) and NEAR_R > 0 and not (WALLS and cn <= 1)]   # (walls: the cap is bare moss)
far_f = [f for f in keep_ if NEAR_R <= d_[f[0]] < 130.0]
if far_f:                     # (round 11: beyond the near radius the banks were bare and caught the low sun like snow (door view))
    bpf = mesh_obj("road_banks_plants_far", VB_ - np.array([0, 0, 0.001]), far_f, heath.data.materials[0])
    md = bpf.modifiers.new("plants", "NODES"); md.node_group = ground.grass_nodes("GN_banks_far", heath_protos, 14, seed=8, up_only=False)
if near_f:
    bp = mesh_obj("road_banks_plants", VB_ - np.array([0, 0, 0.001]), near_f, heath.data.materials[0])
    md = bp.modifiers.new("plants", "NODES"); md.node_group = ground.grass_nodes("GN_banks", heath_protos[0:3] * 2 + heath_protos[3:8] * 2 + FERNS * 3 + FL["ladyfern"][:1] + [ground.grass_proto("tuft_dry_b", "dry", coll)] * 2, 46, seed=7, up_only=False)   # (steep banks too; round 10 tried lichen sand + leaner: Roman "the plants look dead"; round 12: heather-weighted, the references' dense dark mass)
    # (round 9 put fireweed, goldenrod + hair-grass cards here; removed in round 14: Roman "the wildflowers or that pink look so off")
for i in range(16):                                                    # boulders along the banks, as the cut would have turned up
    t = rng.uniform(0.1, 0.95); seg_i = min(int(t * (len(RD) - 1)), len(RD) - 2)
    c = RD[seg_i] + (RD[seg_i + 1] - RD[seg_i]) * rng.uniform(0, 1); tg = (RD[seg_i + 1] - RD[seg_i]); tg = tg / np.linalg.norm(tg)
    n = np.array([-tg[1], tg[0]]) * (1 if rng.random() < 0.5 else -1); q = c + n * rng.uniform(4.0, 9.0)
    if q[0] < 74:
        continue
    r = rng.uniform(0.35, 0.9); me = stone_mesh(f"bank_boulder_{i}", r, (1.0, rng.uniform(0.7, 0.9), rng.uniform(0.5, 0.68)), 900 + i, cuts=int(rng.integers(9, 14)), smooth_it=1, noise=0.045)
    zs_ = me.vertices; zmin = min(v.co.z for v in zs_); zmax = max(v.co.z for v in zs_)
    me.transform(__import__("mathutils").Matrix.Translation((0, 0, -(zmin + (zmax - zmin) * 0.35))))
    ob = bpy.data.objects.new(f"bank_boulder_{i}", me); coll.objects.link(ob); me.materials.append(boulder_m)
    ob.location = (q[0], q[1], ground_far(q[0], q[1])); ob.rotation_euler[2] = rng.uniform(0, 6.3)
# bedrock ledges (round 4: the banks read as an engineered berm): long low slabs of the granite the cut went through, half
# buried along the slope, their long axis with the road, in two runs per side
def road_at(x):
    """the road's centre + unit tangent at x (the stretch the views see: x 75-104)"""
    y = float(np.interp(x, RD[:, 0], RD[:, 1])); y2 = float(np.interp(x + 0.5, RD[:, 0], RD[:, 1]))
    tg = np.array([0.5, y2 - y]); return np.array([x, y]), tg / np.linalg.norm(tg)


for i, (x_, side, off, R_) in enumerate(((80.0, 1, 5.6, 1.9), (83.5, 1, 6.4, 1.3), (95.0, 1, 5.2, 2.2), (86.0, -1, 5.8, 1.7),
                                          (89.0, -1, 6.6, 1.2), (97.5, -1, 5.4, 2.0), (100.5, -1, 6.2, 1.4), (101.0, 1, 6.0, 1.6))):
    c, tg = road_at(x_)
    q = c + np.array([-tg[1], tg[0]]) * side * off
    if q[0] < 74 or R_ < 1.5:                                          # (round 14: the small ones dropped)
        continue
    # round 14 (Roman: "the gravel looks off", the grey slabs read as flat pads laid on the slope): chunkier outcrops, set
    # deeper, so a ridge of rock shows with the heather round it
    me = stone_mesh(f"bank_ledge_{i}", R_, (1.0, 0.55, 0.42), 960 + i, cuts=12, smooth_it=1, noise=0.05)
    zs_ = me.vertices; zmin = min(v.co.z for v in zs_); zmax = max(v.co.z for v in zs_)
    me.transform(__import__("mathutils").Matrix.Translation((0, 0, -(zmin + (zmax - zmin) * 0.66))))
    ob = bpy.data.objects.new(f"bank_ledge_{i}", me); coll.objects.link(ob); me.materials.append(boulder_m)
    ob.location = (q[0], q[1], ground_far(q[0], q[1])); ob.rotation_euler[2] = math.atan2(tg[1], tg[0]) + rng.uniform(-0.15, 0.15)
    ob.rotation_euler[0] = -side * 0.35                                   # leaning with the slope
print("road + ramp: done")

# the verge (round 12, Roman: "the grass ... around the entrance road looks flat"; Commons photos of Innlandet forest roads:
# the gravel stays gravel, single grass tufts + the odd lingonberry on it, then a dense knee-high heather mass): round 10's
# flat moss strip is gone (the scatter's own strip rendered as an opaque moss band over the whole shoulder)
def _no_base(ng_):
    """a scatter that renders only its instances, not the mesh it scatters on"""
    jo_ = [n_ for n_ in ng_.nodes if n_.bl_idname == "GeometryNodeJoinGeometry"][0]
    for l_ in list(ng_.links):
        if l_.to_node == jo_ and l_.from_node.bl_idname == "NodeGroupInput":
            ng_.links.remove(l_)
    return ng_


VV_, FV_ = [], []
for side in (-1, 1):
    P = RD; seg = np.diff(P, axis=0); Lr = np.hypot(*seg.T); cum = np.r_[0, np.cumsum(Lr)]
    for k, t in enumerate(np.arange(0, cum[-1], 0.5)):
        i = min(np.searchsorted(cum, t, side="right") - 1, len(seg) - 1); c = P[i] + seg[i] * (t - cum[i]) / Lr[i]
        tg = seg[i] / Lr[i]; n = np.array([-tg[1], tg[0]]) * side; zc_ = zroad(c[0], c[1], t, tg) + 0.02
        for o_ in (2.4, 2.85):
            q = c + n * o_; VV_.append((q[0], q[1], zc_))
        if k:
            o = len(VV_) - 4; FV_.append([o, o + 1, o + 3, o + 2] if side > 0 else [o, o + 2, o + 3, o + 1])
VV_ = np.array(VV_); FV_ = [f for f in FV_ if VV_[f[0], 0] > 73.5]
dv_ = np.hypot(VV_[:, 0] - CAM_XY[0], VV_[:, 1] - CAM_XY[1])
nv_ = [f for f in FV_ if dv_[f[0]] < NEAR_R]
if nv_ and not WALLS:
    o = mesh_obj("road_verge_plants", VV_, nv_, heath.data.materials[0])
    md = o.modifiers.new("plants", "NODES")
    md.node_group = _no_base(ground.grass_nodes("GN_verge", [ground.grass_proto("tuft_dry_v", "dry", coll)] + heath_protos[3:6] * 2, 3, seed=23, up_only=False))   # (up_only off: the strip faces wind down on one side)
    # pebbles + small stones on the gravel (the references' shoulders are visibly stony; the gravel photo alone read smooth)
    PEB = []
    for i_ in range(5):
        me_ = stone_mesh(f"pebble_{i_}", (0.008, 0.011, 0.014, 0.018, 0.04)[i_], (1.0, 0.75, 0.5), 1300 + i_, cuts=4, smooth_it=2, noise=0.04, sub=2)   # (mostly small, one bigger)
        zs_ = [v_.co.z for v_ in me_.vertices]; me_.transform(__import__("mathutils").Matrix.Translation((0, 0, -min(zs_) - 0.4 * (max(zs_) - min(zs_)))))
        po_ = bpy.data.objects.new(f"pebble_{i_}", me_); coll.objects.link(po_); me_.materials.append(cobble_m); po_.location = (0, 0, -2000); PEB.append(po_)
    VP_ = VV_.copy()
    for k_r in range(0, len(VP_), 2):                   # the pebble strip: the whole shoulder width (asphalt edge 2.25 -> 2.85)
        VP_[k_r, :2] = VV_[k_r, :2] + (VV_[k_r, :2] - VV_[k_r + 1, :2]) / 0.45 * 0.15
    o = mesh_obj("road_verge_pebbles", VP_, nv_, heath.data.materials[0])
    md = o.modifiers.new("pebbles", "NODES"); md.node_group = _no_base(ground.grass_nodes("GN_verge_pebbles", PEB[:4] * 6 + PEB[4:], 160, seed=37, up_only=False))
# the bank foot: its first 1.5 m a dense heather band (the reference's hard vegetated edge onto the gravel; hides the seam)
foot_f = [f for f, cn in zip(FB_, FCOL_) if (2 <= cn <= 3 if WALLS else cn <= 2) and VB_[f[0], 0] > 73.5 and d_[f[0]] < NEAR_R]
cap_f = [f for f, cn in zip(FB_, FCOL_) if cn <= 1 and VB_[f[0], 0] > 73.5 and d_[f[0]] < NEAR_R] if WALLS else []
if cap_f:                                  # the wall's moss cap: low lingonberry cushions in the moss, nothing tall
    o = mesh_obj("road_wall_cap", VB_ - np.array([0, 0, 0.001]), cap_f, heath.data.materials[0])
    md = o.modifiers.new("plants", "NODES"); md.node_group = _no_base(ground.grass_nodes("GN_wall_cap", heath_protos[3:8] * 2 + heath_protos[0:1], 50, seed=43, up_only=False))
if foot_f:
    o = mesh_obj("road_banks_foot", VB_ - np.array([0, 0, 0.001]), foot_f, heath.data.materials[0])
    md = o.modifiers.new("plants", "NODES"); md.node_group = _no_base(ground.grass_nodes("GN_banks_foot", heath_protos[3:5] * 2 + heath_protos[6:7] * 2 + FERNS * 2 + FL["ladyfern"][:1], 40, seed=41, up_only=False))   # (v4: ferns spilling over the wall)
tick("road banks")
# the island's old pine (a forest point, 21 m, crown out of every frame: read as a telephone pole) -> 13 m, a fuller variant
fo = bpy.data.objects.get("forest")
if fo:
    me_ = fo.data; n_ = len(me_.vertices)
    co_ = np.zeros(n_ * 3); me_.vertices.foreach_get("co", co_); co_ = co_.reshape(-1, 3)
    k_i = int(np.argmin((co_[:, 0] - LOOP[0]) ** 2 + (co_[:, 1] - LOOP[1]) ** 2))
    if np.hypot(co_[k_i, 0] - LOOP[0], co_[k_i, 1] - LOOP[1]) < 1.0:
        sc_ = np.zeros(n_); me_.attributes["scl"].data.foreach_get("value", sc_); sc_[k_i] = 0.0001                      # (the grand pine below replaces it)
        me_.attributes["scl"].data.foreach_set("value", sc_.astype(np.float32))
        ix_ = np.zeros(n_, np.int32); me_.attributes["idx"].data.foreach_get("value", ix_); ix_[k_i] = 6
        me_.attributes["idx"].data.foreach_set("value", ix_); me_.update()
        print("island pine: replaced")
# the island's big tree: a Norway spruce, 18 m (Roman: "a very big pine tree like 50ft tall ... native to that area", "a normal
# almost christmas tree looking one"; the crooked old Scots pine read as a bonsai): the forest's own norway_spruce, live to
# the bottom whorl at 2 m, the cone narrowed so the skirt stays inside the 4.5 m kerb (cars pass under nothing). Seed 12 from
# the studio check (landscape/test_gran.py).
# Round 15 (Roman: "the big tree in the middle needs to be more groomed almost and like very intentionally well maintained,
# but still grand and natural"): trees.specimen_spruce, an even full cone, tiers spun on the golden angle, the skirt held
# clean just off the bed (v1, the wild forest spruce, kept on disk)
GRAND_LIB = ROOT / "landscape" / "out" / "grand_spruce_v2.blend"
import trees  # noqa: E402
if os.environ.get("ENT_SPRUCE", "island") == "island":    # the island spruce element (landscape/elements/spruce, v015; Roman: "lets just see how it looks in the space")
    sys.path.insert(0, str(ROOT / "landscape" / "elements" / "spruce")); import spruce as _sp
    _kw = json.loads((ROOT / "landscape" / "elements" / "spruce" / os.environ.get("ENT_SPRUCE_KW", "tuned_005.json")).read_text()) if os.environ.get("ENT_SPRUCE_KW", "tuned_005.json") != "v015" else {}
    _sp.make(int(_kw.pop("seed", 12)), coll, (LOOP[0], LOOP[1], ISLAND_BASE + 0.12 + ISLAND_H - 0.05), **_kw)   # on the mound's top   # (tuned_003: Roman "wow looking good lets put it in the scene")
elif GRAND_LIB.exists():
    with bpy.data.libraries.load(str(GRAND_LIB), link=False) as (src, dst):
        dst.objects = [n for n in src.objects if n.startswith("spruce_12")]
    for o in dst.objects:
        coll.objects.link(o)
        if o.name.startswith("spruce_12_wood") and o.data.materials:   # round 14 (Roman: "the giant tree make actually
            gm_ = o.data.materials[0].copy(); gm_.name = "bark_spruce_grand"    # exceptional"): the branches inside the crown
            Ng_, Lg_ = gm_.node_tree.nodes, gm_.node_tree.links                 # caught the sun as golden streaks: its own,
            pb_ = next(n_ for n_ in Ng_ if n_.bl_idname == "ShaderNodeBsdfPrincipled")   # darker bark (the forest's untouched)
            if pb_.inputs["Base Color"].is_linked:
                src_ = pb_.inputs["Base Color"].links[0].from_socket
                hs_ = Ng_.new("ShaderNodeHueSaturation"); hs_.inputs["Value"].default_value = 0.75; hs_.inputs["Saturation"].default_value = 0.8
                Lg_.new(src_, hs_.inputs["Color"]); Lg_.new(hs_.outputs[0], pb_.inputs["Base Color"])
            o.data.materials[0] = gm_
else:
    gb = set(bpy.data.objects)
    trees.make_tree("specimen", 12, coll, at=(LOOP[0], LOOP[1], ISLAND_BASE + 0.3), H=18.0)
    grand = [o for o in set(bpy.data.objects) - gb]
    for o in grand:
        for c in list(o.users_collection):
            c.objects.unlink(o)
        coll.objects.link(o)
    if SHOT not in ("stones", "build_only"):
        bpy.data.libraries.write(str(GRAND_LIB), set(grand), compress=True)
if os.environ.get("ENT_ISLAND", "v4") == "v4":                     # the island's moss lawn (v4: bright yellow-green soft cushions over a low dome)
    sys.path.insert(0, str(ROOT / "landscape" / "elements")); import moss as _moss; import studio_common as _S
    _mm = _S.image_mat("island_moss", ROOT / "landscape" / "maps" / "moss_col.jpg", ROOT / "landscape" / "maps" / "moss_h.png", scale=1.2, tint=(0.62, 0.66, 0.3))
    _bed = lambda x_, y_: 0.12 * _moss.cushion(np.array([[x_, y_, 0.0]]), 0.55, 0.4)[0] + 0.03 * _moss.fbm(np.array([[x_, y_, 0.0]]), 0.15, 2, 9)[0]   # a bed of moss: soft cushions 5-12 cm (Roman on lamp v003)
    _rr = np.linspace(0, 4.42, 60); _aa = np.linspace(0, 2 * math.pi, 241)[:-1]; _V = [(LOOP[0], LOOP[1], float(ISLAND_TOP(0.0)) + 0.012)]
    for r_ in _rr[1:]:
        for a_ in _aa:
            _V.append((LOOP[0] + r_ * math.cos(a_), LOOP[1] + r_ * math.sin(a_), float(ISLAND_TOP(r_)) + 0.012 + _bed(r_ * math.cos(a_), r_ * math.sin(a_)) * min(1.0, (4.42 - r_) / 0.4)))
    _F = [(0, 1 + (j + 1) % 240, 1 + j) for j in range(240)]
    for i_ in range(len(_rr) - 2):
        for j in range(240):
            a0, a1 = 1 + i_ * 240 + j, 1 + i_ * 240 + (j + 1) % 240; _F.append((a0, a1, a1 + 240, a0 + 240))
    mesh_obj("island_moss", np.array(_V), _F, _mm, smooth=True)
    _rng = np.random.default_rng(31); _n = 160000; _r = 4.4 * np.sqrt(_rng.random(_n)); _a = _rng.uniform(0, 2 * math.pi, _n)
    _P = np.column_stack([LOOP[0] + _r * np.cos(_a), LOOP[1] + _r * np.sin(_a), ISLAND_TOP(_r) + 0.008 + np.array([_bed(x_, y_) for x_, y_ in zip(_r * np.cos(_a), _r * np.sin(_a))]) * np.minimum(1.0, (4.42 - _r) / 0.4)])
    _moss.fuzz(_rng, "island_moss_fuzz", coll, _P, np.tile([0.0, 0.0, 1.0], (_n, 1)), h=(0.02, 0.07), radius=0.0013, pal=_moss.OLIVE, clump=0.4)   # (40 m off: few, thicker strands)
if os.environ.get("ENT_NO_GRAND"):                    # (a clean plate for the imagegen landscaping studies: the island empty)
    for o in [o for o in bpy.data.objects if o.name.startswith("spruce_12")]:
        o.hide_render = True
# the island's edge: two rows of granite setts inside the kerb
ST = Boxes()
for rr in (4.06, 4.28):
    n_ = int(2 * math.pi * rr / 0.22)
    for i in range(n_):
        am_ = 2 * math.pi * (i + 0.5 * (rr > 4.1)) / n_
        c_ = (LOOP[0] + math.cos(am_) * rr, LOOP[1] + math.sin(am_) * rr)
        ST.add(c_, (-math.sin(am_), math.cos(am_)), 2 * math.pi * rr / n_ - 0.012, 0.2, float(ISLAND_TOP(rr)) + 0.01, 0.12)
if not os.environ.get("ENT_ISLAND", "v4") == "v4":                   # (v4: only the thin kerb, a moss lawn, no setts, no boulders; Roman: "island still sucks")
    ST.obj("island_setts", granite)
for i, (a_, r_, d_) in enumerate(((0.12, 0.85, 2.7), (-0.3, 0.42, 3.3), (0.55, 0.36, 3.2)) if not os.environ.get("ENT_ISLAND", "v4") == "v4" else ()):   # one group of erratics on the arrival side
    q = (LOOP[0] + math.cos(a_) * d_, LOOP[1] + math.sin(a_) * d_)
    me = stone_mesh(f"island_boulder_{i}", r_, (1.0, 0.8, 0.6), 950 + i, cuts=11, smooth_it=1, noise=0.045)
    place_stone(f"island_boulder_{i}", me, q[0], q[1], 0.35, boulder_m, a_ * 2)

tick("grand pine")
# ---------------------------------------------------------------- the covered bike shelter (VISION: ~30 bikes, e-bike charging, sod roof)
# open to the forecourt (north); a tarred board wall at the back (south) and half walls at the ends against the wind; posts and
# beams like the building (tarred timber, glulam), a CLT roof with a blackened-steel fascia and the same sod + meadow grass;
# the floor the forecourt's granite (no mud, plowable); Sheffield hoops in blackened steel, two bikes each; charging posts
x0_, y0_, x1_, y1_ = SHELTER; FZ = SHELTER_Z
tar = bpy.data.materials.get("tarred_timber") or bc.material("tar", (0.02, 0.018, 0.016), 0.7)
glu = bpy.data.materials.get("glulam_spruce") or bc.material("glulam", (0.6, 0.45, 0.3), 0.6)
cltm = bpy.data.materials.get("clt_natural") or glu
sodm = bpy.data.materials.get("sod") or bc.material("sod", (0.05, 0.08, 0.02), 0.9)
BF = Boxes()                                              # the floor: granite, 1200 x 600 running bond, level
for r in range(int(round((y1_ - y0_) / 0.6))):
    yc = y0_ + 0.3 + r * 0.6
    edges = np.arange(x0_ - (0.6 if r % 2 else 0.0), x1_ + 1.2, 1.2)
    for a, b in zip(edges[:-1], edges[1:]):
        a, b = max(a, x0_), min(b, x1_)
        if b - a > 0.05:
            BF.add(((a + b) / 2, yc), (1, 0), b - a - J, 0.6 - J, FZ + rng.normal(0, 0.0008), 0.25)
BF.obj("bike_floor", granite)
CLEAR, BEAM = 2.6, 0.36
TW, GL, RF, FA, ST = Boxes(), Boxes(), Boxes(), Boxes(), Boxes()
px_ = np.linspace(x0_ + 0.15, x1_ - 0.15, 5)
for px in px_:
    for py in (y0_ + 0.15, y1_ - 0.15):
        TW.add((px, py), (1, 0), 0.14, 0.14, FZ + CLEAR, CLEAR + 0.3)                       # posts (into the footing)
for py in (y0_ + 0.15, y1_ - 0.15):
    GL.add(((x0_ + x1_) / 2, py), (1, 0), x1_ - x0_ + 0.4, 0.115, FZ + CLEAR + BEAM, BEAM)    # beams
for rx in np.arange(x0_ + 0.2, x1_, 0.6):
    GL.add((rx, (y0_ + y1_) / 2), (0, 1), y1_ - y0_ + 1.2, 0.07, FZ + CLEAR + BEAM + 0.2, 0.2)  # rafters
RF.add(((x0_ + x1_) / 2, (y0_ + y1_) / 2), (1, 0), x1_ - x0_ + 1.2, y1_ - y0_ + 1.2, FZ + CLEAR + BEAM + 0.32, 0.12)   # CLT
for (cx_, cy_, u_, L_) in (((x0_ + x1_) / 2, y0_ - 0.6, (1, 0), x1_ - x0_ + 1.24), ((x0_ + x1_) / 2, y1_ + 0.6, (1, 0), x1_ - x0_ + 1.24),
                           (x0_ - 0.6, (y0_ + y1_) / 2, (0, 1), y1_ - y0_ + 1.24), (x1_ + 0.6, (y0_ + y1_) / 2, (0, 1), y1_ - y0_ + 1.24)):
    FA.add((cx_, cy_), u_, L_, 0.012, FZ + CLEAR + BEAM + 0.58, 0.3)                          # steel fascia round the sod
# the back wall (tarred vertical boards, 120 wide, gaps for air) + half end walls
for bx in np.arange(x0_ + 0.06, x1_, 0.135):
    TW.add((bx, y0_ + 0.04), (1, 0), 0.12, 0.025, FZ + CLEAR, CLEAR - 0.12)
for ex in (x0_ + 0.04, x1_ - 0.04):
    for by in np.arange(y0_ + 0.06, y0_ + 2.6, 0.135):
        TW.add((ex, by), (0, 1), 0.12, 0.025, FZ + CLEAR, CLEAR - 0.12)
# Sheffield hoops (48 mm, 750 high, 700 long) along the middle, a bike either side; two charging posts at the ends
hy = (y0_ + y1_) / 2 + 0.3
for hx in np.arange(x0_ + 1.3, x1_ - 1.0, 0.9):
    for dy in (-0.35, 0.35):
        ST.add((hx, hy + dy), (1, 0), 0.048, 0.048, FZ + 0.75, 0.95)
    ST.add((hx, hy), (0, 1), 0.748, 0.048, FZ + 0.75, 0.048)
for cxp in (x0_ + 0.6, x1_ - 0.6):
    ST.add((cxp, hy), (1, 0), 0.14, 0.1, FZ + 1.15, 1.35)
TW.obj("bike_shelter_tarred", tar); GL.obj("bike_shelter_glulam", glu); RF.obj("bike_shelter_roof", cltm)
FA.obj("bike_shelter_fascia", steel); ST.obj("bike_stands", steel)
sod_ = Boxes(); sod_.add(((x0_ + x1_) / 2, (y0_ + y1_) / 2), (1, 0), x1_ - x0_ + 1.18, y1_ - y0_ + 1.18, FZ + CLEAR + BEAM + 0.5, 0.18)
so = sod_.obj("bike_shelter_sod", sodm)
ng_roof = bpy.data.node_groups.get("GN_grass_roof")
if ng_roof:
    md_ = so.modifiers.new("grass", "NODES"); md_.node_group = ng_roof
led = bc.material("charge_led", (0.1, 0.9, 0.4), 0.4); led.node_tree.nodes["Principled BSDF"].inputs["Emission Color"].default_value = (0.2, 1.0, 0.5, 1)
led.node_tree.nodes["Principled BSDF"].inputs["Emission Strength"].default_value = 4.0
LD = Boxes()
for cxp in (x0_ + 0.6, x1_ - 0.6):
    LD.add((cxp, hy + 0.052), (1, 0), 0.03, 0.004, FZ + 1.05, 0.03)
LD.obj("charge_leds", led)
# parked bikes: city / gravel / e-bikes, a few colours, leaning on the hoops both sides, some hoops empty
from gen_bonsai import tube  # noqa: E402


def bike(name, base, yaw, frame_col, rr):
    """a bicycle along +x (front wheel +x), standing on base: 700c wheels (tyre + rim + hub + spokes), diamond frame,
    fork, bars, saddle, crank; in world space"""
    parts = {"tyre": ([], []), "frame": ([], []), "metal": ([], []), "saddle": ([], [])}

    def add(kind, pts, r, sides=8):
        V_, F_, _ = tube(np.array(pts, float), np.full(len(pts), r), sides=sides)
        Vl, Fl = parts[kind]; o = len(Vl); Vl.extend(V_); Fl.extend([[i + o for i in f] for f in F_])
    R_ = 0.34; wb = 1.04; e_ = rr.random() < 0.4                          # wheel radius, wheelbase, e-bike?
    rw, fw = np.array([0, 0, R_]), np.array([wb, 0, R_])
    for c in (rw, fw):
        ring = [c + np.array([math.cos(t) * R_, 0, math.sin(t) * R_]) for t in np.linspace(0, 2 * math.pi, 33)]
        add("tyre", ring, 0.018, 8)
        rim = [c + np.array([math.cos(t) * (R_ - 0.03), 0, math.sin(t) * (R_ - 0.03)]) for t in np.linspace(0, 2 * math.pi, 33)]
        add("metal", rim, 0.008, 6)
        for k in range(16):
            t = 2 * math.pi * k / 16; add("metal", [c + np.array([0, 0.02 * (1 if k % 2 else -1), 0]), c + np.array([math.cos(t) * (R_ - 0.03), 0, math.sin(t) * (R_ - 0.03)])], 0.0012, 3)
    bb = np.array([0.42, 0, 0.29]); st = np.array([0.32, 0, 0.86]); ht = np.array([0.93, 0, 0.84]); hb = np.array([0.96, 0, 0.7])
    for a_, b_, r_ in ((bb, st, 0.016), (st, ht, 0.015), (bb, hb, 0.02 if e_ else 0.018), (bb, rw, 0.011), (st, rw, 0.01), (ht, hb, 0.02)):
        add("frame", [a_, b_], r_)
    add("frame", [hb, fw], 0.012)                                                       # fork
    add("metal", [st, st + np.array([-0.04, 0, 0.12])], 0.012)                          # seatpost
    add("saddle", [st + np.array([-0.1, 0, 0.135]), st + np.array([0.08, 0, 0.13])], 0.035, 8)
    stem = ht + np.array([0.02, 0, 0.14]); add("metal", [ht, stem], 0.014)
    add("metal", [stem + np.array([0, -0.3, 0]), stem + np.array([0, 0.3, 0])], 0.011)    # bars
    for sgn in (-1, 1):
        add("saddle", [stem + np.array([0, sgn * 0.25, 0]), stem + np.array([0, sgn * 0.31, 0])], 0.017)   # grips
    add("metal", [bb + np.array([-0.08, 0.05, 0.1]), bb + np.array([0.08, 0.05, -0.1])], 0.007)            # crank
    if e_:
        add("saddle", [bb + np.array([-0.02, 0, 0.12]), bb + np.array([0.33, 0, 0.42])], 0.04, 10)        # down-tube battery
    rot = np.array([[math.cos(yaw), -math.sin(yaw), 0], [math.sin(yaw), math.cos(yaw), 0], [0, 0, 1]])
    lean = math.radians(rr.uniform(-4, 4)); rl = np.array([[1, 0, 0], [0, math.cos(lean), -math.sin(lean)], [0, math.sin(lean), math.cos(lean)]])
    mats = {"tyre": bc.material("bike_tyre", (0.02, 0.02, 0.02), 0.75), "metal": bc.material("bike_alu", (0.55, 0.56, 0.58), 0.35, metal=0.9),
            "saddle": bc.material("bike_black", (0.03, 0.028, 0.026), 0.55), "frame": frame_col}
    for kind, (Vl, Fl) in parts.items():
        if Fl:
            Vw = (np.array(Vl) @ rl.T) @ rot.T + base
            mesh_obj(f"{name}_{kind}", Vw, Fl, mats[kind], smooth=True)


FRAME = [bc.material(f"bike_paint_{i}", c, 0.35) for i, c in enumerate(((0.05, 0.06, 0.055), (0.32, 0.36, 0.3), (0.7, 0.68, 0.62), (0.28, 0.08, 0.05), (0.05, 0.1, 0.2), (0.45, 0.32, 0.12)))]
hx_all = list(np.arange(x0_ + 1.3, x1_ - 1.0, 0.9))
nb = 0
for k, hx in enumerate(hx_all):
    for side in (-1, 1):
        if rng.random() < 0.45:                                       # about half the places taken (a weekday morning)
            continue
        base = np.array([hx + side * 0.0 - 0.52, hy + side * 0.42, FZ])
        yaw = 0.0 if rng.random() < 0.5 else math.pi
        if yaw:
            base[0] += 1.04
        bike(f"bike_{k}_{side}", base, yaw, FRAME[int(rng.integers(len(FRAME)))], rng); nb += 1
print("bikes parked:", nb)
print("bike shelter: floor at %.2f, %d hoops" % (FZ, len(np.arange(x0_ + 1.3, x1_ - 1.0, 0.9))))

tick("bike shelter")
# ---------------------------------------------------------------- the birch grove (multi-stem silver birch on the mound)
import gen_birch  # noqa: E402
if SHOT != "stones":
    GROVE_LIB = ROOT / "landscape" / "out" / "grove_v7.blend"     # grown once, then appended (3 minutes of birch growing per shot)
    if GROVE_LIB.exists():
        with bpy.data.libraries.load(str(GROVE_LIB), link=False) as (src, dst):
            dst.objects = [n for n in src.objects if n.startswith("grove_birch_")]
        for o in dst.objects:
            coll.objects.link(o)
        print("grove: appended", len(dst.objects), "objects")
        # round 14 (Roman: "the birch trees look off"): chalk-white trunks + lime, glowing leaves -> a softer warm grey-white
        # bark, the leaves darker, less saturated, less light through them
        for m_ in {ms_.material for o in dst.objects for ms_ in o.material_slots if ms_.material}:
            nt_ = m_.node_tree
            if m_.name.startswith("birch_bark"):
                for n_ in nt_.nodes:
                    if n_.bl_idname == "ShaderNodeHueSaturation":
                        n_.inputs["Value"].default_value = 0.68; n_.inputs["Saturation"].default_value = 0.8
            elif any(n_.bl_idname == "ShaderNodeBsdfTranslucent" for n_ in nt_.nodes):
                for n_ in nt_.nodes:
                    if n_.bl_idname == "ShaderNodeMath" and n_.operation == "MULTIPLY_ADD" and abs(n_.inputs[1].default_value - 0.12) < 1e-6:
                        n_.inputs[2].default_value = 0.6                 # leaf value (was 0.85)
                    if n_.bl_idname == "ShaderNodeHueSaturation":
                        if n_.inputs["Value"].is_linked:
                            n_.inputs["Saturation"].default_value = 0.78
                        elif abs(n_.inputs["Value"].default_value - 1.5) < 1e-6:
                            n_.inputs["Value"].default_value = 0.9       # light through the leaves (was 1.5: lime glow)
    else:
        grove = []
        for k, (x, y, h) in enumerate(((36.0, 21.2, 7.2), (38.8, 22.7, 8.0), (40.2, 20.6, 6.4), (35.4, 23.4, 6.8),
                                        (51.2, -4.9, 6.6), (53.7, -6.3, 7.6), (51.9, -7.6, 5.8))):   # north grove + south group
            zb = float(terrain(x, y)) + 0.45 * float(bump(x, y, *GROVE)) + 0.4 * float(bump(x, y, *GROVE_S))
            objs = gen_birch.build(40 + k, (x, y, zb - 0.05), height=h, name=f"grove_birch_{k}", leaf_scale=1.5, leaf_grid=2)   # (real leaves on a 7 m birch: 4-6 cm)
            for o in objs:
                for c in o.users_collection:
                    c.objects.unlink(o)
                coll.objects.link(o); grove.append(o)
        if SHOT not in ("stones", "build_only"):                   # (the cache must sit on the real ground)
            GROVE_LIB.parent.mkdir(exist_ok=True)
            bpy.data.libraries.write(str(GROVE_LIB), set(grove), compress=True)
            print("grove: cached to", GROVE_LIB)

# ---------------------------------------------------------------- the shots
if SHOT == "stones":
    out = ROOT / "landscape" / "work"; out.mkdir(exist_ok=True)
    for i_, (c_, t_, l_) in enumerate((((47.6, 13.6, 1.3), (44.6, 16.6, 0.3), 30), ((47.0, 3.4, 1.4), (44.8, 6.6, 0.0), 30))):
        bc.camera(scene, f"cam_st{i_}", c_, t_, l_); scene.camera = bpy.data.objects[f"cam_st{i_}"]
        scene.render.filepath = str(out / f"stones_{i_}_v{len(list(out.glob(f'stones_{i_}_v*.png'))) + 2:03d}.png"); bpy.ops.render.render(write_still=True); print("wrote", scene.render.filepath)   # (versioned: never overwrite)
    raise SystemExit
(cx, cy), h, tgt, lens = CAMS[SHOT]
loc = (cx, cy, (float(terrain(cx, cy)) if cx < X1 - 1 else ground_far(cx, cy)) + h)
if os.environ.get("ENT_RES"):                         # e.g. 3200x1800 (Roman: "make higher res now please, we need to see the sharpness")
    scene.render.resolution_x, scene.render.resolution_y = map(int, os.environ["ENT_RES"].split("x")); scene.render.resolution_percentage = 100
if DRAFT:
    scene.cycles.samples = 32; scene.render.resolution_percentage = 60
tick("grove")
# ---------------------------------------------------------------- pines (the forest's own trees from construction/out/tree_lib.blend)
# Scots pines close the forecourt to the south and north, off the parking roof (x 30.5-60, y -9.5..24: 1.2 m of soil);
# young pines stand in the heath on low mounds, the way pines seed into a heath at a forest edge.
PINES = [  # (x, y, library variant, height m)
    (52.6, -11.6, 6, 15.5), (58.8, -10.4, 8, 13.0), (46.0, -12.2, 7, 12.0),        # south: the bike shelter side
    (45.4, 26.8, 9, 13.5), (56.8, 27.6, 6, 16.0), (34.2, 27.0, 8, 12.5),          # north: behind the grove + the bays
    (67.4, -6.0, 7, 14.0),                                                          # south-east of the loop
    (83.5, 21.0, 8, 14.5), (95.0, 21.6, 6, 16.0), (106.5, 19.8, 9, 12.5),          # the road's north bank
    (91.5, -6.5, 7, 13.5), (108.0, -4.2, 8, 15.0)]                                 # beyond the ramp, south
YOUNG = []                                                                       # (the library's young trees are spruces: wrong in an open heath)
# ... but right on the road cut's banks (round 4): young spruce seeding in at the forest edge, in loose groups on the tops,
# echoing the island spruce
for x_, side, off, v, h in ((81.0, 1, 11.0, 12, 4.2), (83.0, 1, 12.5, 10, 2.8), (87.0, -1, 10.5, 12, 4.6), (89.0, -1, 12.0, 11, 2.4),
                            (93.0, 1, 10.8, 10, 3.2), (96.0, -1, 11.4, 12, 3.9), (99.0, 1, 11.6, 12, 4.4), (100.5, 1, 13.0, 11, 2.6)):
    c, tg = road_at(x_)
    q = c + np.array([-tg[1], tg[0]]) * side * off
    if q[0] > 75:
        YOUNG.append((float(q[0]), float(q[1]), v, h))
VH = {6: 14, 7: 13, 8: 15, 9: 12, 10: 3.0, 11: 2.2, 12: 3.8}                    # tools/forest_scatter.py VAR heights
for k, (x, y, v, h) in enumerate(PINES + YOUNG):
    near_ = math.hypot(x - loc[0], y - loc[1]) < 18 if SHOT != "stones" else True
    cname = f"v{v:02d}_L1"                                           # (L1 always: full needles on 7 pines ran the 12 GB card out)                       # full needles only near the camera (the GPU ran out with 7 at L0)
    if cname not in bpy.data.collections:
        with bpy.data.libraries.load(str(ROOT / "construction" / "out" / "tree_lib.blend"), link=False) as (src, dst):
            dst.collections = [cname]
    e = bpy.data.objects.new(f"pine_{k}", None); e.instance_type = "COLLECTION"; e.instance_collection = bpy.data.collections[cname]
    zb = (float(terrain(x, y)) if x < X1 - 1 else ground_far(x, y)) - 0.15 + (0.25 * float(bump(x, y, x, y, 1.6, 1.6)) if v >= 10 else 0)
    e.location = (x, y, zb); s_ = h / VH[v]; e.scale = (s_, s_, s_); e.rotation_euler[2] = rng.uniform(0, 6.3)
    coll.objects.link(e)
print("pines:", len(PINES), "+", len(YOUNG), "young")

if os.environ.get("ENT_PROBE"):
    dg2 = bpy.context.evaluated_depsgraph_get()
    for (px, py) in ((104, 12), (104, 11), (95, 12.3), (80, 13)):
        h_, l_, n_, i_, o_, m_ = scene.ray_cast(dg2, Vector((px, py, 60)), Vector((0, 0, -1)))
        print("PROBE", px, py, o_.name if o_ else None, round(l_.z, 3) if h_ else None, "ground_far", round(ground_far(px, py), 3))
    ra = bpy.data.objects.get("road_asphalt"); print("PROBE road verts", len(ra.data.vertices) if ra else None, ra and [tuple(round(c, 2) for c in ra.data.vertices[i].co) for i in (0, 1, len(ra.data.vertices) // 2)])
    raise SystemExit
tick("pines + forest settings")
name = f"ent_{SHOT}" + (f"_{SKY}" if SKY else "")
bc.camera(scene, f"cam_{name}", loc, tgt, lens)
# the gym floors' equipment (west wing, F2-F4) is not visible from the entrance: out of these renders (the GPU ran out)
for c_ in bpy.data.collections:
    if c_.name == "5b · gym equipment" or c_.name.startswith("eq_"):
        c_.hide_render = True
ngf = bpy.data.node_groups.get("GN_forest")      # full needles within 15 m of the camera, not 30 (cameras in the forest ran out)
if ngf:
    for n_ in ngf.nodes:
        if n_.bl_idname == "ShaderNodeMath" and n_.operation == "GREATER_THAN" and abs(n_.inputs[1].default_value - 30.0) < 1e-3:
            n_.inputs[1].default_value = 9.0                     # (Roman: "it doesn't have to be full LOD")
        if n_.bl_idname == "ShaderNodeMath" and n_.operation == "GREATER_THAN" and abs(n_.inputs[1].default_value - 90.0) < 1e-3 \
                and SHOT not in ("aerial", "overview"):
            # round 14 (the impostors behind the building read as stacked blobs, Roman "ruining the whole vibe"; a 170 m circle
            # hit the 26 GB cap): real trees to 320 m, but only in the camera's view (+ margin); impostors stay outside it
            Ng, Lg = ngf.nodes, ngf.links
            dn_ = next(x_ for x_ in Ng if x_.bl_idname == "ShaderNodeVectorMath" and x_.operation == "DISTANCE")
            sub_ = Ng.new("ShaderNodeVectorMath"); sub_.operation = "SUBTRACT"
            Lg.new(dn_.inputs[0].links[0].from_socket, sub_.inputs[0]); Lg.new(dn_.inputs[1].links[0].from_socket, sub_.inputs[1])
            nrm_ = Ng.new("ShaderNodeVectorMath"); nrm_.operation = "NORMALIZE"; Lg.new(sub_.outputs[0], nrm_.inputs[0])
            fw_ = np.array(tgt) - np.array(loc); fw_ = fw_ / np.linalg.norm(fw_)
            dot_ = Ng.new("ShaderNodeVectorMath"); dot_.operation = "DOT_PRODUCT"; Lg.new(nrm_.outputs[0], dot_.inputs[0]); dot_.inputs[1].default_value = tuple(float(x_) for x_ in fw_)
            inv_ = Ng.new("ShaderNodeMath"); inv_.operation = "GREATER_THAN"; Lg.new(dot_.outputs["Value"], inv_.inputs[0])
            inv_.inputs[1].default_value = math.cos(math.radians(math.degrees(2 * math.atan(18.0 / lens)) * 0.5 + 10.0))   # half the horizontal view + 10 deg
            d2_ = Ng.new("ShaderNodeMath"); d2_.operation = "MULTIPLY_ADD"; Lg.new(inv_.outputs[0], d2_.inputs[0]); d2_.inputs[1].default_value = float(os.environ.get("ENT_FAR", 320)) - 90.0; d2_.inputs[2].default_value = 90.0   # ENT_FAR: lighter while Roman is on the machine
            Lg.new(d2_.outputs[0], n_.inputs[1])
ngr_ = bpy.data.node_groups.get("GN_grass_roof")         # the living roof lush, like v4's meadow over the eaves (Roman: "greenery on the living roof of the main building")
if ngr_ and os.environ.get("ENT_ROOF_LUSH", "1") == "1" and SHOT == "approach":
    for n_ in ngr_.nodes:
        if n_.bl_idname == "GeometryNodeDistributePointsOnFaces":
            n_.inputs["Density"].default_value *= float(os.environ.get("ENT_ROOF_DENS", 3.0))   # (random mode: "Density" only)
        if n_.name == "Random Value.002":                  # tuft scale 0.7-1.3 -> about twice
            k_ = float(os.environ.get("ENT_ROOF_TALL", 2.0))
            for i_ in n_.inputs:
                if i_.name in ("Min", "Max") and isinstance(getattr(i_, "default_value", None), float):
                    i_.default_value *= k_
lod = bpy.data.objects.get("lod_eye")
if SHOT in ("aerial", "overview") and lod:      # from the air the forest needs no needles: its LOD eye 60 m up (the GPU ran out with 7 birches)
    lod.location = (loc[0], loc[1], loc[2] + 60); bpy.context.view_layer.update(); lod = None
if os.environ.get("ENT_ELEMENTS") == "1" and SHOT == "approach":   # the approved element studios, in the real scene (landscape/elements/in_scene.py)
    sys.path.insert(0, str(ROOT / "landscape" / "elements")); import in_scene; in_scene.place(ground_far, RD); tick("elements")
tick("before render")
if os.environ.get("ENT_PIX"):                          # debug: what is at pixel u,v (0..1 from the top left)? then quit
    cam_ = bpy.data.objects[f"cam_{name}"]; bpy.context.view_layer.update(); dg_ = bpy.context.evaluated_depsgraph_get()
    fr_ = [cam_.matrix_world @ v_ for v_ in cam_.data.view_frame(scene=scene)]          # tr, br, bl, tl
    for uv_ in os.environ["ENT_PIX"].split(";"):
        u_, v_ = map(float, uv_.split(","))
        top_ = fr_[3].lerp(fr_[0], u_); bot_ = fr_[2].lerp(fr_[1], u_); tgt_ = top_.lerp(bot_, v_)
        o_ = cam_.matrix_world.translation; h_, l_, n_, i_, ob_, m_ = scene.ray_cast(dg_, o_, (tgt_ - o_).normalized())
        print("PIX", uv_, h_, ob_.name if ob_ else None, tuple(round(c_, 1) for c_ in l_), ob_ and [ms_.material.name for ms_ in ob_.material_slots if ms_.material][:3])
    sys.exit(0)
# Roman (v027): "the interior lights are like super harsh surgical lights ... in the cafe area even in the daycare ... toned
# down some to be a more warmer color": every lamp and glowing fitting to a warm 2700 K-ish white, 60 % of the power
# REALISM_RULES 3/8 (Roman: "the colour of the trees is not the right shade of green compared to the reference"): the spruce
# needles were a dark blue-green and glossy (roughness 0.45: they mirrored the blue sky): warmer, more matte, like v4's
# (colour-picked against v4: our crowns val 0.14 vs 0.20-0.28, the island spruce hue 119 sat 0.17 (a dark blue-grey, the odd one
# out): one cohesive warm green family, ~1.7x brighter)
for nm_, rgb_ in (("needles_spruce", (0.07, 0.115, 0.034)), ("needles_pine", (0.1, 0.14, 0.036))):
    m_ = bpy.data.materials.get(nm_)
    if m_:
        for n_ in m_.node_tree.nodes:
            if n_.bl_idname == "ShaderNodeValToRGB":
                n_.color_ramp.elements[0].color = (*[c * 0.75 for c in rgb_], 1); n_.color_ramp.elements[1].color = (*[min(1, c * 1.25) for c in rgb_], 1)
            if n_.bl_idname == "ShaderNodeBsdfPrincipled":
                n_.inputs["Roughness"].default_value = 0.62
for nm_ in ("bark_spruce", "bark_pine"):                 # (bark val 0.20 vs v4's 0.31: "the bark isn't shining enough")
    m_ = bpy.data.materials.get(nm_)
    if m_:
        b_ = next(n_ for n_ in m_.node_tree.nodes if n_.bl_idname == "ShaderNodeBsdfPrincipled")
        if b_.inputs["Base Color"].is_linked:
            src_ = b_.inputs["Base Color"].links[0].from_socket
            hb_ = m_.node_tree.nodes.new("ShaderNodeHueSaturation"); hb_.inputs["Value"].default_value = 1.55; hb_.inputs["Saturation"].default_value = float(os.environ.get("ENT_BARK_SAT", 0.5))   # (Roman on v008: "the bark on some of these trees a little bit more grayish")
            m_.node_tree.links.new(src_, hb_.inputs["Color"]); m_.node_tree.links.new(hb_.outputs[0], b_.inputs["Base Color"])
WARM_ = (1.0, 0.86, 0.7)            # (with grade 02's warm balance 0.76/0.52 read orange)
for l_ in bpy.data.lights:
    if l_.type != "SUN":
        l_.color = WARM_; l_.energy *= 0.6
for m_ in bpy.data.materials:
    if m_.node_tree and not m_.name.startswith(("sky", "glass")):
        for n_ in m_.node_tree.nodes:
            if n_.bl_idname == "ShaderNodeBsdfPrincipled" and n_.inputs["Emission Strength"].default_value > 0 and not n_.inputs["Emission Color"].is_linked:
                n_.inputs["Emission Color"].default_value = (*WARM_, 1); n_.inputs["Emission Strength"].default_value *= 0.6
            elif n_.bl_idname == "ShaderNodeEmission" and not n_.inputs["Color"].is_linked:
                n_.inputs["Color"].default_value = (*WARM_, 1); n_.inputs["Strength"].default_value *= 0.6
if os.environ.get("ENT_BORDER"):                      # only a rectangle (x0,y0,x1,y1 from the top left): landscape/patch.py pastes it into the last full frame
    _b = [float(v_) for v_ in os.environ["ENT_BORDER"].split(",")]   # (Roman: "is there a reason we can't just render the tree then composite it in")
    scene.render.use_border = True; scene.render.use_crop_to_border = False
    scene.render.border_min_x, scene.render.border_max_x, scene.render.border_min_y, scene.render.border_max_y = _b[0], _b[2], 1 - _b[3], 1 - _b[1]
    shoot.shoot(scene, name, name + "_patch", EXPO, 5, lod)
else:
    shoot.shoot(scene, name, name, EXPO, 5, lod)
rr_ = bpy.data.images.get("Render Result")                # the linear picture, for tuning the grade offline (landscape/grade_test.py)
if rr_:
    isf_ = scene.render.image_settings; ff_ = isf_.file_format; isf_.file_format = "OPEN_EXR"; isf_.color_depth = "16"
    rr_.save_render(str(ROOT / "landscape" / "work" / f"{name}_linear.exr"), scene=scene); isf_.file_format = ff_
tick("rendered")
