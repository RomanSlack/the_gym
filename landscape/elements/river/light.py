"""River light (Roman, 2026-11-05: "keep it moving, getting more and more realistic, amazing lighting"): the approach's
approved light (the kloofendal sky's light with its own sun clipped + a warm Sun lamp we place, AgX High Contrast,
grade 02 of the element studios), the sun turned for the gorge. gorge_0's light read from its shadows: the east wall lit,
the west wall and the water under it in shade: a high-ish afternoon sun from the west-south-west.
    RIVER_SUN (azimuth, default 250)  RIVER_SUN_EL (default 38)  RIVER_SUN_W (default 4.4)  RIVER_SUN_K (warmth 0-1, 0.5)
"""
import math
import os
import sys
from pathlib import Path

import bpy
from mathutils import Vector

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))


def apply(sc):
    import studio_common as S
    az = float(os.environ.get("RIVER_SUN", 250.0)); el = math.radians(float(os.environ.get("RIVER_SUN_EL", 38.0)))
    assert S.bc.hdri_world(sc, "kloofendal_48d_partly_cloudy_puresky_4k.hdr", sun_azimuth_deg=az), "run tools/assets.py"
    N, L = sc.world.node_tree.nodes, sc.world.node_tree.links
    ev = next(n for n in N if n.bl_idname == "ShaderNodeTexEnvironment")
    cl = N.new("ShaderNodeVectorMath"); cl.operation = "MINIMUM"; cl.inputs[1].default_value = (6.0, 6.0, 6.0)   # its sun clipped
    for l_ in list(ev.outputs["Color"].links):
        to = l_.to_socket; L.remove(l_); L.new(cl.outputs[0], to)
    L.new(ev.outputs["Color"], cl.inputs[0])
    for o in [o for o in bpy.data.objects if o.type == "LIGHT" and o.data.type == "SUN"]:
        bpy.data.objects.remove(o, do_unlink=True)                      # the scene's own sun, if any
    a = math.radians(az); to_sun = Vector((math.sin(a) * math.cos(el), math.cos(a) * math.cos(el), math.sin(el)))
    sl = bpy.data.lights.new("sun_river", "SUN"); sl.energy = float(os.environ.get("RIVER_SUN_W", 4.4)); sl.angle = math.radians(0.8)
    k = float(os.environ.get("RIVER_SUN_K", 0.5)); sl.color = (1.0, 1.0 - 0.15 * k, 1.0 - 0.32 * k)
    so = bpy.data.objects.new("sun_river", sl); sc.collection.objects.link(so); so.rotation_euler = (-to_sun).to_track_quat("-Z", "Y").to_euler()
    sc.view_settings.view_transform = "AgX"; sc.view_settings.look = "AgX - High Contrast"
    sc.view_settings.exposure = float(os.environ.get("RIVER_EXPO", 1.0))
    S.grade(sc)
