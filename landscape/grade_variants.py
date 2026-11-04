"""Grade variations of one render (its linear EXR) for Roman to pick by eye (REALISM_RULES 7): white balance, saturation,
exposure, AgX look, shadow lift. Writes landscape/grades/<set>/NN.png (+ the recipe in recipes.txt).
    /snap/blender/current/blender -b --factory-startup --python landscape/grade_variants.py -- EXR SET"""
import sys
from pathlib import Path
import bpy
import numpy as np
a_ = sys.argv[sys.argv.index("--") + 1:]; src, SET = a_[0], a_[1]
out = Path(__file__).resolve().parent / "grades" / SET; out.mkdir(parents=True, exist_ok=True)
sc = bpy.context.scene; img = bpy.data.images.load(src); w, h = img.size
px = np.array(img.pixels[:], np.float32).reshape(h, w, 4)
tmp = bpy.data.images.new("g", w, h, float_buffer=True, alpha=True)
sc.render.image_settings.file_format = "PNG"; sc.render.image_settings.color_depth = "8"
vs = sc.view_settings; vs.view_transform = "AgX"
EXPO = 1.0   # the bright sky's 1.2 - 0.2
# (look, exposure offset, white balance rgb multiply, saturation, extra shadow lift)
V = [("High Contrast", 0.0, (1, 1, 1), 1.0, 0),            # 01: as rendered now
     ("High Contrast", 0.0, (1.08, 1.0, 0.82), 1.3, 0),    # 02: warm WB + sat
     ("High Contrast", 0.3, (1.1, 1.0, 0.78), 1.35, 0),
     ("High Contrast", -0.2, (1.1, 1.0, 0.78), 1.4, 0),
     ("Medium High Contrast", 0.2, (1.12, 1.0, 0.75), 1.45, 0),
     ("Punchy", 0.6, (1.08, 1.0, 0.8), 1.2, 0),
     ("Punchy", 0.9, (1.12, 1.0, 0.75), 1.3, 1.0),
     ("Base Contrast", 0.3, (1.1, 1.0, 0.78), 1.6, 0),
     ("High Contrast", 0.1, (1.15, 1.0, 0.7), 1.5, 1.0),    # 09: golden
     ("High Contrast", 0.1, (1.04, 1.0, 0.9), 1.25, 0),     # 10: subtle
     ("Medium High Contrast", 0.5, (1.08, 1.0, 0.8), 1.35, 2.0),
     ("High Contrast", -0.1, (1.12, 1.02, 0.72), 1.55, 0.5)]
rec = []
for i, (look, ex, wb, sat, lift) in enumerate(V, 1):
    p = px.copy(); x = p[..., :3] * np.array(wb, np.float32)
    if lift:
        x = x * (1 + lift * 0.005 / (x + 0.005))
    y_ = x @ np.array([0.2126, 0.7152, 0.0722], np.float32); x = np.maximum(y_[..., None] + (x - y_[..., None]) * sat, 0)
    p[..., :3] = x; tmp.pixels.foreach_set(p.ravel()); vs.look = "AgX - " + look; vs.exposure = EXPO + ex
    tmp.save_render(str(out / f"{i:02d}.png"), scene=sc)
    rec.append(f"{i:02d}: look {look}, exposure {ex:+.1f} EV, white balance {wb}, saturation {sat}, shadow lift {lift}")
(out / "recipes.txt").write_text("\n".join(rec) + "\n")
