"""Fast Eevee base pass for the AI render test (Roman 2026-11-28: render cheap in Eevee, let image / video models do the
photoreal skin, above all the water). Opens the saved stage 5 scene, turns the grass off (forest kept or dropped), renders
one camera as a still, or a short camera move as frames for the clay clip.

    systemd-run --user --scope -p MemoryMax=12G -p MemorySwapMax=0 nice -n 19 /snap/blender/current/blender -b \
        construction/out/stage_5.blend --python tools/ai_render/fast_pass.py -- <cam> still|clip [forest=0] [out=<dir>]

Clip: the camera dollies `dolly` metres along its own view direction over `secs` seconds (24 fps).
"""
import sys
import time
from pathlib import Path

import bpy
from mathutils import Vector

ROOT = Path(__file__).resolve().parents[2]
args = sys.argv[sys.argv.index("--") + 1:]
cam_n, mode = args[0], args[1]
opt = dict(a.split("=", 1) for a in args[2:])
OUT = Path(opt.get("out", ROOT / "landscape/imagegen/ai_render_test/base"))
OUT.mkdir(parents=True, exist_ok=True)
scene = bpy.context.scene
vl = bpy.context.view_layer

# foliage off: grass always, the forest unless forest=1, the sod-roof grass modifiers
for lc in vl.layer_collection.children:
    if lc.name == "6 · grass" or (lc.name == "6 · forest" and opt.get("forest", "1") == "0"):
        lc.exclude = True
for o in bpy.data.objects:
    if "sod" in o.name:
        for m in o.modifiers:
            if m.type == "NODES":
                m.show_render = False

scene.render.engine = "BLENDER_EEVEE"
bpy.context.preferences.system.gl_texture_limit = opt.get("tex", "CLAMP_2048")  # Eevee holds every texture at full size
scene.render.use_simplify = True; scene.render.simplify_subdivision_render = int(opt.get("subd", 2))
w = scene.world  # the sun lives in the HDRI: let Eevee pull it out as a real shadow-casting sun
w.use_sun_shadow = True; w.sun_threshold = float(opt.get("sun_thr", 5.0)); w.sun_angle = 0.02
w.sun_shadow_maximum_resolution = 0.002
ee = scene.eevee
ee.taa_render_samples = int(opt.get("samples", 32))
for k, v in (("use_raytracing", True), ("use_shadows", True)):
    if hasattr(ee, k):
        setattr(ee, k, v)
scene.render.resolution_x, scene.render.resolution_y = (1600, 900) if mode == "still" else (1280, 720)
scene.render.resolution_percentage = 100
scene.render.image_settings.file_format = "PNG"

cam = bpy.data.objects[f"cam_{cam_n}"]
scene.camera = cam
lod = bpy.data.objects.get("lod_eye")
if lod is not None:
    lod.location = cam.location
scene.view_settings.exposure += float(opt.get("expo", 0.0))

print("FASTPASS setup done", flush=True)
t0 = time.time()
if mode == "still":
    scene.render.filepath = str(OUT / f"{cam_n}_eevee.png")
    bpy.ops.render.render(write_still=True)
else:
    secs, fps = float(opt.get("secs", 5)), 24
    fwd = cam.matrix_world.to_quaternion() @ Vector((0, 0, -1))
    side = cam.matrix_world.to_quaternion() @ Vector((1, 0, 0))
    move = fwd * float(opt.get("dolly", 3.0)) + side * float(opt.get("truck", 0.0))
    p0 = cam.location.copy()
    scene.frame_start, scene.frame_end, scene.render.fps = 1, int(secs * fps), fps
    cam.location = p0; cam.keyframe_insert("location", frame=1)
    cam.location = p0 + move; cam.keyframe_insert("location", frame=scene.frame_end)
    for fc in cam.animation_data.action.fcurves if hasattr(cam.animation_data.action, "fcurves") else []:
        for kp in fc.keyframe_points:
            kp.interpolation = "BEZIER"; kp.easing = "EASE_IN_OUT"
    fdir = OUT / f"{cam_n}_clip"; fdir.mkdir(exist_ok=True)
    scene.render.filepath = str(fdir / "f_")
    bpy.ops.render.render(animation=True)
print(f"FASTPASS {cam_n} {mode} {time.time() - t0:.1f}s", flush=True)
