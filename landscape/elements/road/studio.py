"""Road-only studio (Roman: "for the road texture all we need to see is that ... we don't need all the other stuff around
it"): the approach camera, sky, grade and the canopy shade of the bank studio, but only the asphalt, its debris and plain
dark wall stand-ins at the feet (so the debris has its line). Seconds a version instead of minutes.
    ROAD_SRC=gen|bk:<id8>|asphalt_01 ... /snap/blender/current/blender -b --factory-startup -t 12 --python landscape/elements/road/studio.py
writes landscape/elements/road/renders/road_full_vNNN.jpg (+ ROAD_NOTE into renders/notes.json)"""
import json
import math
import os
import sys
from pathlib import Path

import bmesh
import bpy
import numpy as np

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent)]
import road  # noqa: E402
import studio_common as S  # noqa: E402

sc = S.setup(res=(3200, 1800), samples=256); coll = sc.collection
rng = np.random.default_rng(4)
ROAD_C, WALL_FACE, WALL_H = 12.2, 2.95, 0.6                     # as the bank studio
road.surface(coll, 66.0, 108.0, ROAD_C, 2 * WALL_FACE + 1.0, edge_y=(ROAD_C + WALL_FACE, ROAD_C - WALL_FACE))
SW_RNG = np.random.default_rng(91)                              # its own stream: the approved layout stays put
for side in (1, -1):
    road.debris(rng, coll, 68.0, 105.0, ROAD_C + side * WALL_FACE, side, WALL_FACE)
    if os.environ.get("ROAD_SWEEP", "1") == "1":
        road.sweepings(SW_RNG, coll, 68.0, 105.0, ROAD_C + side * WALL_FACE, side, WALL_FACE)
    bpy.ops.mesh.primitive_cube_add(size=1, location=(87, ROAD_C + side * (WALL_FACE + 0.2), WALL_H / 2))
    w = bpy.context.object; w.scale = (42, 0.4, WALL_H); w.data.materials.append(S.bc.material("wall_standin", (0.03, 0.03, 0.028), 0.9))


def canopy_shade(rng_):                                          # (the bank studio's, unchanged)
    el = math.radians(sc.get("sun_elevation_deg", 48.0)); az = math.radians(210.0)
    to_sun = np.array([math.sin(az) * math.cos(el), math.cos(az) * math.cos(el), math.sin(el)])
    bm_ = bmesh.new()
    for cx_ in np.arange(64.0, 110.0, 4.2):
        for cy_ in (ROAD_C - 2.6, ROAD_C + 0.4):
            if rng_.random() < 0.25:
                continue
            h_ = rng_.uniform(14, 20); base = np.array([cx_ + rng_.normal(0, 1.2), cy_ + rng_.normal(0, 0.6), 0.0]) + to_sun * h_ / math.sin(el)
            for _ in range(70):
                o_ = base + rng_.normal(0, [1.6, 1.3, 1.2]); r_ = rng_.uniform(0.25, 0.6)
                g_ = bmesh.ops.create_icosphere(bm_, subdivisions=1, radius=r_); bmesh.ops.translate(bm_, verts=g_["verts"], vec=tuple(o_))
    me_ = bpy.data.meshes.new("canopy_shade"); bm_.to_mesh(me_); bm_.free()
    o_ = bpy.data.objects.new("canopy_shade", me_); coll.objects.link(o_)
    for k_ in ("visible_camera", "visible_diffuse", "visible_glossy", "visible_transmission", "visible_volume_scatter"):
        setattr(o_, k_, False)


canopy_shade(np.random.default_rng(77))
S.bc.camera(sc, "approach", S.CAM["loc"], S.CAM["tgt"], S.CAM["lens"])
out = HERE / "renders"; out.mkdir(exist_ok=True); v = S.next_version(out, "road_full")
S.render(sc, "approach", out / f"road_full_v{v:03d}.jpg")
nf = out / "notes.json"; d = json.loads(nf.read_text()) if nf.exists() else {}
d[f"{v:03d}"] = os.environ.get("ROAD_NOTE", road.SRC); nf.write_text(json.dumps(d, indent=1))
