"""Island spruce studio: the approach camera, sky and grade of the element studios, the tree alone where the island is
(the loop centre, 62 / 13, its base ~0.8 below the road at the camera), a moss disc under it, a plain ground beyond.
    SPRUCE_SEED=12 SPRUCE_NOTE=... /snap/blender/current/blender -b --factory-startup -t 12 --python landscape/elements/spruce/studio.py
writes landscape/elements/spruce/renders/spruce_full_vNNN.jpg"""
import json
import os
import sys
from pathlib import Path

import bpy

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent)]
import studio_common as S  # noqa: E402
import spruce  # noqa: E402

sc = S.setup(res=(3200, 1800), samples=128); coll = sc.collection
bpy.ops.mesh.primitive_plane_add(size=400, location=(0, 0, -0.55)); bpy.context.object.data.materials.append(S.bc.material("ground", (0.06, 0.07, 0.04), 0.95))
bpy.ops.mesh.primitive_cylinder_add(radius=4.5, depth=0.3, location=(62, 13, -0.55)); bpy.context.object.data.materials.append(S.bc.material("isle_moss", (0.09, 0.13, 0.03), 0.9))
kw = json.loads(os.environ.get("SPRUCE_KW", "{}"))
spruce.make(int(os.environ.get("SPRUCE_SEED", 12)), coll, (62.0, 13.0, -0.45), **kw)
S.bc.camera(sc, "approach", S.CAM["loc"], S.CAM["tgt"], S.CAM["lens"])
out = HERE / "renders"; v = S.next_version(out, "spruce_full")
S.render(sc, "approach", out / f"spruce_full_v{v:03d}.jpg")
nf = out / "notes.json"; d = json.loads(nf.read_text()) if nf.exists() else {}
d[f"{v:03d}"] = os.environ.get("SPRUCE_NOTE", ""); nf.write_text(json.dumps(d, indent=1))
