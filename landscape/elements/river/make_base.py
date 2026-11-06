"""The gorge base scene for the river studios (Roman 2026-11-05: "now we focus more on the water and rocks ... moss on the
rocks, the sides"; targets landscape/imagegen/river_v1/gorge_0.png + falls_2.png).

Cuts construction/out/stage_5.blend down to what the two river cameras see: the site (terrain, river, cliff skin, fallen
blocks, falls sheets), the building's foundations / structure / envelope (its west wall is the gorge's left side) and the
forest (its shade on the walls). Interiors, furniture, equipment and grass go. Saved once as landscape/elements/river/work/base.blend
(gitignored, ~GBs); the element studios open that instead of the 24 GB stage scene.
    systemd-run --user --scope -p MemoryMax=26G -p MemorySwapMax=0 nice -n 19 /snap/blender/current/blender \
        -b construction/out/stage_5.blend --python landscape/elements/river/make_base.py
Rebuild it after the stage 5 scene is rebuilt.
"""
from pathlib import Path

import bpy

ROOT = Path(__file__).resolve().parents[3]
DROP = ("5 · interior shell", "5b · furniture + fixtures", "5b · gym equipment", "6 · grass")
sc = bpy.context.scene
for c in list(bpy.data.collections):
    if c.name in DROP or c.name.startswith("eq_prototypes"):
        for o in list(c.all_objects):
            bpy.data.objects.remove(o, do_unlink=True)
        bpy.data.collections.remove(c)
for o in list(sc.collection.objects):          # loose objects: keep the cameras + lights, drop the rest
    if o.type not in ("CAMERA", "LIGHT"):
        bpy.data.objects.remove(o, do_unlink=True)
bpy.data.orphans_purge(do_recursive=True)
out = Path(__file__).resolve().parent / "work"; out.mkdir(parents=True, exist_ok=True)
bpy.ops.file.make_paths_absolute()                    # (saved elsewhere, the relative texture paths came out one folder short: magenta)
bpy.ops.wm.save_as_mainfile(filepath=str(out / "base.blend"), compress=True, relative_remap=False)
print("base:", len(bpy.data.objects), "objects ->", out / "base.blend")
