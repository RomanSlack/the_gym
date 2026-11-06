"""Which object is under a pixel of a studio camera (debug): RIVER_EL=... blender -b work/base.blend --python probe.py -- falls x,y x,y ...
(pixels in the 1600x900 frame)."""
import importlib, os, sys
from pathlib import Path
import bpy
from mathutils import Vector
HERE = Path(__file__).resolve().parent; ROOT = HERE.parents[2]
sys.path[:0] = [str(HERE), str(ROOT / "construction")]
import bl_common as bc  # noqa: E402
CAMS = {"gorge": ((3, -88, -1.0), (-1, 0, -1.5), 24), "falls": ((3.0, 4.0, -7.2), (-2.5, 36.0, -5.0), 30)}
args = sys.argv[sys.argv.index("--") + 1:]
sc = bpy.context.scene; sc.render.resolution_x, sc.render.resolution_y = 1600, 900
for el in [e for e in os.environ.get("RIVER_EL", "").split(",") if e]:
    importlib.import_module(el).apply(sc)
loc, tgt, lens = CAMS[args[0]]; cam = bc.camera(sc, "probe_cam", loc, tgt, lens); sc.camera = cam
bpy.context.view_layer.update(); dg = bpy.context.evaluated_depsgraph_get()
fr = [cam.matrix_world @ v for v in cam.data.view_frame(scene=sc)]   # tr, br, bl, tl
for a in args[1:]:
    px, py = map(float, a.split(",")); u, v = px / 1600, py / 900
    top = fr[3].lerp(fr[0], u); bot = fr[2].lerp(fr[1], u); p = top.lerp(bot, v)
    o = cam.matrix_world.translation; d = (p - o).normalized(); hits = []
    for _ in range(4):
        h, l, n, i, ob, m = sc.ray_cast(dg, o, d)
        if not h:
            break
        hits.append(f"{ob.name}@({l.x:.1f},{l.y:.1f},{l.z:.1f})"); o = l + d * 0.01
    print("PROBE", a, " | ".join(hits), flush=True)
