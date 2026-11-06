"""River studio: one camera from the gorge base scene, with the river elements swapped in, compared against the gpt-image
targets Roman picked (landscape/imagegen/river_v1: gorge_0 for the gorge camera, falls_2 for the falls camera).

The base (work/base.blend, from make_base.py) is the stage 5 site + building shell + forest, so the light, shade and framing
are the real scene's. Each element is a module here with apply(scene); RIVER_EL picks which are on (comma list, in order).
    RIVER_EL=walls RIVER_NOTE="..." systemd-run --user --scope -p MemoryMax=26G -p MemorySwapMax=0 nice -n 19 \
        /snap/blender/current/blender -b landscape/elements/river/work/base.blend -t 12 \
        --python landscape/elements/river/studio.py -- gorge|falls [draft]
writes landscape/elements/river/renders/river_<cam>_vNNN.jpg (+ the note into renders/notes.json)
"""
import importlib
import json
import os
import sys
from pathlib import Path

import bpy

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path[:0] = [str(HERE), str(ROOT / "construction")]
import bl_common as bc  # noqa: E402

CAMS = {   # construction/scene.py CAMS: style_gorge, gorge_falls
    "gorge": ((3, -88, -1.0), (-1, 0, -1.5), 24),
    "falls": ((3.0, 4.0, -7.2), (-2.5, 36.0, -5.0), 30),
}
args = sys.argv[sys.argv.index("--") + 1:]
CAM, DRAFT = args[0], "draft" in args
sc = bpy.context.scene
bc.gpu_or_stop()
sc.cycles.samples = 32 if DRAFT else 128
sc.render.resolution_x, sc.render.resolution_y, sc.render.resolution_percentage = 1600, 900, 50 if DRAFT else 100
for el in [e for e in os.environ.get("RIVER_EL", "").split(",") if e]:
    importlib.import_module(el).apply(sc)
    print("river element:", el, flush=True)
loc, tgt, lens = CAMS[CAM]
sc.camera = bc.camera(sc, f"cam_river_{CAM}", loc, tgt, lens)
lod = bpy.data.objects.get("lod_eye")
if lod:
    lod.location = sc.camera.location; bpy.context.view_layer.update()
out = HERE / "renders"; out.mkdir(exist_ok=True)
v = 1 + max([int(p.stem.rsplit("_v", 1)[1]) for p in out.glob(f"river_{CAM}_v*.jpg")] or [0])
png = HERE / "work" / f"river_{CAM}.png"
sc.render.filepath = str(png); bpy.ops.render.render(write_still=True)
img = bpy.data.images.load(str(png)); vs = sc.view_settings
vs.view_transform, vs.look, vs.exposure = "Standard", "None", 0.0          # the PNG is already graded: store it as is
sc.render.image_settings.file_format = "JPEG"; sc.render.image_settings.quality = 92
img.save_render(str(out / f"river_{CAM}_v{v:03d}.jpg"), scene=sc)
nf = out / "notes.json"; d = json.loads(nf.read_text()) if nf.exists() else {}
d[f"{CAM}_{v:03d}"] = os.environ.get("RIVER_NOTE", os.environ.get("RIVER_EL", "base"))
nf.write_text(json.dumps(d, indent=1))
print("kept", f"river_{CAM}_v{v:03d}.jpg", flush=True)
