"""Studio check of the island's big Norway spruce (Roman: "a very big pine tree like 50ft tall ... native to that area",
"a normal almost christmas tree looking one"): the forest's own norway_spruce, live to the bottom, skirt inside the kerb.
    /snap/blender/current/blender -b --factory-startup -t 12 --python landscape/test_gran.py -- HEIGHT SEED
writes landscape/work/gran_<seed>_full.png + _low.png"""
import sys
from pathlib import Path
import bpy
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "construction"))
import bl_common as bc  # noqa: E402
import trees  # noqa: E402
a = sys.argv[sys.argv.index("--") + 1:]; H = float(a[0]); SEED = int(a[1]); KIND = a[2] if len(a) > 2 else "spruce"   # "specimen": the groomed one
bpy.ops.wm.read_factory_settings(use_empty=True); sc = bpy.context.scene; bc.world_and_render(sc)
sc.render.engine = "CYCLES"; sc.cycles.device = "GPU"; bc.gpu_or_stop(); sc.cycles.samples = 64; sc.cycles.use_denoising = True
sc.render.resolution_x, sc.render.resolution_y = 1200, 1500
bpy.ops.mesh.primitive_plane_add(size=120); bpy.context.object.data.materials.append(bc.material("g", (0.11, 0.12, 0.07), 0.9))
bpy.ops.mesh.primitive_circle_add(radius=4.5, location=(0, 0, 0.02), fill_type="NGON")  # the island's kerb line
bpy.context.object.data.materials.append(bc.material("k", (0.35, 0.35, 0.33), 0.8))
bpy.ops.mesh.primitive_cylinder_add(radius=0.22, depth=1.8, location=(5.5, -2.0, 0.9))  # a 1.8 m figure on the road, for scale
bpy.context.object.data.materials.append(bc.material("f", (0.2, 0.2, 0.22), 0.6))
kw = dict(dead_frac=0.0, z0=2.0, max_L=4.2) if KIND == "spruce" else {}
root, Hr, n = trees.make_tree(KIND, SEED, sc.collection, H=H, wind=False, **kw)
print("gran", SEED, "H", Hr, "shoots", n)
for nm, loc, tgt, lens in (("full", (0, -H * 1.5, 1.7), (0, 0, H * 0.5), 22), ("low", (6.0, -9.0, 1.7), (0, 0, H * 0.45), 16)):
    bc.camera(sc, nm, loc, tgt, lens); sc.camera = bpy.data.objects[nm]
    sc.render.filepath = str(ROOT / "landscape" / "work" / f"gran_{SEED}{'' if KIND == 'spruce' else '_' + KIND}_{nm}.png"); bpy.ops.render.render(write_still=True)
