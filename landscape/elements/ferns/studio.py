"""Fern studio: the approach camera's view of the right bank, lit and graded like the approach shot, ferns only on a plain
moss bank (the wall is a grey placeholder: it is a later element). Writes renders/ferns_full_vNNN.jpg (3200x1800, so the
v4 crops compare at full detail); landscape/elements/element_page.py ferns then cuts the crops and the flip page.
    systemd-run --user --scope -p MemoryMax=12G nice -n 19 /snap/blender/current/blender -b --factory-startup -t 12 \
        --python landscape/elements/ferns/studio.py
"""
import math
import sys
from pathlib import Path

import bmesh
import bpy
import numpy as np

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent)]
import fern  # noqa: E402
import studio_common as S  # noqa: E402

sc = S.setup(res=(3200, 1800), samples=256)
coll = sc.collection
rng = np.random.default_rng(int(sys.argv[sys.argv.index("--") + 1]) if "--" in sys.argv else 4)
ROAD_C, WALL_FACE, WALL_H = 12.2, 2.95, 0.6        # the road's centre line (y), the wall face off it, its height


def bank_z(x, y, side):
    """The bank behind the wall (side +1 right / north, -1 left): from the wall top up at ~27 deg, gently lumpy."""
    s = (y - ROAD_C) * side - WALL_FACE - 0.4
    lump = 0.12 * math.sin(x * 0.9 + y * 0.4) + 0.08 * math.sin(x * 2.3 - y * 1.7 + side)
    return WALL_H + max(s, 0) * 0.5 + lump * min(max(s, 0) / 0.6, 1)


def grid(name, side, mat):
    bm = bmesh.new(); xs = np.arange(68, 108.01, 0.25); ys = np.arange(0, 10.01, 0.2)
    vs = [[bm.verts.new((x, ROAD_C + side * (WALL_FACE + 0.15 + yy), bank_z(x, ROAD_C + side * (WALL_FACE + 0.15 + yy), side))) for yy in ys] for x in xs]
    for i in range(len(xs) - 1):
        for j in range(len(ys) - 1):
            q = (vs[i][j], vs[i + 1][j], vs[i + 1][j + 1], vs[i][j + 1]); bm.faces.new(q if side > 0 else q[::-1]).smooth = True
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free(); o = bpy.data.objects.new(name, me); coll.objects.link(o); me.materials.append(mat)


MAPS = S.ROOT / "landscape" / "maps"
moss = S.image_mat("moss", MAPS / "moss_col.jpg", MAPS / "moss_h.png", scale=1.5, tint=(0.45, 0.5, 0.35))
for side in (1, -1):
    grid(f"bank_{side}", side, moss)
    bpy.ops.mesh.primitive_cube_add(size=1, location=(88, ROAD_C + side * (WALL_FACE + 0.2), WALL_H / 2))   # placeholder wall
    w = bpy.context.object; w.scale = (40, 0.4, WALL_H); w.data.materials.append(S.bc.material("wall_placeholder", (0.05, 0.05, 0.048), 0.85))
bpy.ops.mesh.primitive_plane_add(size=1, location=(88, ROAD_C, 0)); r = bpy.context.object; r.scale = (40, 2 * WALL_FACE, 1)
r.data.materials.append(S.bc.material("road_placeholder", (0.035, 0.035, 0.035), 0.8))

fern.load()
# clump centres: Poisson-ish (min spacing 0.55-0.8 m) over the right bank in view, a few bare gaps; species in colonies
cx, cy, n_ = [], [], 0
for _ in range(20000):
    x, y = rng.uniform(85, 104), ROAD_C + WALL_FACE + rng.uniform(0.3, 6.5)
    if 0.5 + 0.5 * math.sin(x * 0.55) * math.sin(y * 0.8 + 1.3) < 0.18:           # the bare gaps (moss shows)
        continue
    d = min((math.hypot(x - a, y - b) for a, b in zip(cx, cy)), default=9)
    if d < rng.uniform(0.38, 0.55):   # (v001 0.55-0.8: separate clumps; v4 is one mass)
        continue
    cx.append(x); cy.append(y)
for i, (x, y) in enumerate(zip(cx, cy)):
    f_ = math.sin(x * 0.31 + 2.0) + 0.6 * math.sin(y * 0.9 + x * 0.12)              # colonies: neighbours share a species
    sp = "male" if f_ > -0.45 else "lady" if f_ > -1.1 else "buckler"
    sp = sp if rng.random() > 0.12 else rng.choice(["male", "lady", "buckler"])
    s_ = (y - ROAD_C) - WALL_FACE
    size = rng.uniform(0.55, 0.9) * (1.1 if s_ < 1.2 else 1.0)   # (v001 0.55-0.95, v002 0.45-0.8: twice v4's fronds)
    near = s_ < 0.9                                                                   # at the wall top: lean out over it
    fern.clump(rng, sp, size, f"fern_{i}", coll, loc=(x, y, bank_z(x, y, 1) - 0.03), lean_az=-math.pi / 2 if near else None, lean=0.5 if near else 0.0)
print("clumps", len(cx))
S.bc.camera(sc, "approach", S.CAM["loc"], S.CAM["tgt"], S.CAM["lens"])
out = HERE / "renders"; v = S.next_version(out, "ferns_full")
S.render(sc, "approach", out / f"ferns_full_v{v:03d}.jpg")
