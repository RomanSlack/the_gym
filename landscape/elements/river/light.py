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
WB, SAT, LIFT = (1.03, 1.0, 0.92), 1.12, 0.008   # LIFT: shadow fill x * (1 + LIFT / (x + 0.006)) (grade 02's 0.03: dusty; none: black)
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
    sc.view_settings.view_transform = "AgX"; sc.view_settings.look = "AgX - Medium High Contrast"
    sc.view_settings.exposure = float(os.environ.get("RIVER_EXPO", 1.4))
    grade(sc)


def grade(sc):
    """The river's own grade (studio_common's grade 02 lifts every shadow and warms blue x0.82: on the gorge that read
    dusty and yellow, Roman 2026-11-06, the entrance's issue too): no shadow lift, white balance near neutral, a touch
    of saturation and sharpening."""
    ng = bpy.data.node_groups.new("river_grade", "CompositorNodeTree"); sc.compositing_node_group = ng
    N, L = ng.nodes, ng.links
    ng.interface.new_socket("Image", in_out="OUTPUT", socket_type="NodeSocketColor")
    rl = N.new("CompositorNodeRLayers"); out = N.new("NodeGroupOutput")
    def vm(op, a, b, c=None):
        n_ = N.new("ShaderNodeVectorMath"); n_.operation = op
        for k_, x_ in enumerate((a, b, c)):
            if x_ is None:
                continue
            if isinstance(x_, tuple):
                n_.inputs[k_].default_value = x_
            else:
                L.new(x_, n_.inputs[k_])
        return n_.outputs[0]
    img = rl.outputs["Image"]
    lifted = vm("MULTIPLY_ADD", img, vm("DIVIDE", (LIFT,) * 3, vm("ADD", img, (0.006,) * 3)), img)
    sh = N.new("CompositorNodeFilter"); sh.inputs["Type"].default_value = "Diamond Sharpen"; sh.inputs["Factor"].default_value = 0.2
    L.new(lifted, sh.inputs["Image"])
    wb = N.new("ShaderNodeVectorMath"); wb.operation = "MULTIPLY"; L.new(sh.outputs[0], wb.inputs[0]); wb.inputs[1].default_value = WB
    hs = N.new("CompositorNodeHueSat"); L.new(wb.outputs[0], hs.inputs["Image"]); hs.inputs["Saturation"].default_value = SAT
    sa = N.new("CompositorNodeSetAlpha"); L.new(hs.outputs[0], sa.inputs["Image"]); sa.inputs["Alpha"].default_value = 1.0
    L.new(sa.outputs[0], out.inputs[0])
