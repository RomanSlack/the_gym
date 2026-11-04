"""Tune the photo grade offline (REALISM_RULES 7) on a render's linear EXR -> landscape/work/grade/<tag>.png.
The grade: a shadow lift (y = x * (1 + a * t / (x + t)): the darks up to (1+a)x, the lights untouched), an exposure,
AgX + a look; the _sh1 files get an unsharp mask afterwards (system python, PIL: radius 1.2, 70 %, threshold 2).
    /snap/blender/current/blender -b --factory-startup --python landscape/grade_test.py -- EXR EXPO"""
import sys
from pathlib import Path
import bpy
import numpy as np
a_ = sys.argv[sys.argv.index("--") + 1:]; src, EXPO = a_[0], float(a_[1])
out = Path(__file__).resolve().parent / "work" / "grade"; out.mkdir(parents=True, exist_ok=True)
sc = bpy.context.scene; img = bpy.data.images.load(src); w, h = img.size
px = np.array(img.pixels[:], np.float32).reshape(h, w, 4)
tmp = bpy.data.images.new("g", w, h, float_buffer=True, alpha=True)
sc.render.image_settings.file_format = "PNG"; sc.render.image_settings.color_depth = "8"
vs = sc.view_settings; vs.view_transform = "AgX"
for look, lift, t, ex, sharp, sat in [("High Contrast", 4, 0.006, 0, 1, 1.0), ("High Contrast", 4, 0.006, -0.15, 1, 1.15), ("High Contrast", 6, 0.005, -0.15, 1, 1.15),
                                      ("Medium High Contrast", 5, 0.006, -0.1, 1, 1.2), ("High Contrast", 5, 0.006, -0.25, 1, 1.2)]:
    p = px.copy(); x = p[..., :3]; x = x * (1 + lift * t / (x + t)); y_ = x @ np.array([0.2126, 0.7152, 0.0722], np.float32); p[..., :3] = np.maximum(y_[..., None] + (x - y_[..., None]) * sat, 0)
    tmp.pixels.foreach_set(p.ravel()); vs.look = "AgX - " + look; vs.exposure = EXPO + ex
    tag = f"{look.replace(' ', '')}_lift{lift}_t{t}_ex{ex:+.1f}_sh{sharp}_sat{sat}"; f = out / f"{tag}.png"
    tmp.save_render(str(f), scene=sc)
