"""Shared studio for the entrance elements (Roman 2026-11-04: "focus on the plants specifically ... the stones too all
individually and then combine them into the end result based off the reference").

Every element studio is lit and graded like the approach shot, so a part that reads right here reads the same when it goes
back into the frame: the bright kloofendal sky with its sun at 210 deg (ENT_SKY=bright ENT_SUN=210), AgX High Contrast at
1.0 EV, and the compositor grade of entrance_study.aerial_haze minus the haze (shadow fill, sharpen, Roman's grade 02:
white balance (1.08, 1, 0.82) + saturation x1.3). The approach camera is CAM (world coordinates of the real site).
"""
import sys
from pathlib import Path

import bpy

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "construction"))
import bl_common as bc  # noqa: E402

CAM = dict(loc=(104.0, 12.4, 1.55), tgt=(60.0, 12.0, 2.4), lens=30)   # entrance_study CAMS["approach"]
V4 = ROOT / "landscape" / "imagegen" / "entrance_v1" / "v4grandspruce_0.png"


def setup(res=(1600, 900), samples=256):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    sc.render.engine = "CYCLES"; sc.cycles.device = "GPU"; bc.gpu_or_stop()
    sc.cycles.samples = samples; sc.cycles.adaptive_threshold = 0.004; sc.cycles.use_denoising = True
    sc.cycles.transparent_max_bounces = 64
    sc.render.resolution_x, sc.render.resolution_y, sc.render.resolution_percentage = *res, 100
    assert bc.hdri_world(sc, "kloofendal_48d_partly_cloudy_puresky_4k.hdr", sun_azimuth_deg=210.0), "run tools/assets.py"
    sc.view_settings.view_transform = "AgX"; sc.view_settings.look = "AgX - High Contrast"
    sc.view_settings.exposure = 1.0                                   # (bright: 1.2, then -0.2 for High Contrast)
    grade(sc)
    return sc


def grade(sc):
    ng = bpy.data.node_groups.new("studio_grade", "CompositorNodeTree"); sc.compositing_node_group = ng
    N, L = ng.nodes, ng.links
    ng.interface.new_socket("Image", in_out="OUTPUT", socket_type="NodeSocketColor")
    rl = N.new("CompositorNodeRLayers"); out = N.new("NodeGroupOutput")

    def vm(op, a, b):
        n_ = N.new("ShaderNodeVectorMath"); n_.operation = op
        for k_, x_ in enumerate((a, b)):
            if isinstance(x_, tuple):
                n_.inputs[k_].default_value = x_
            else:
                L.new(x_, n_.inputs[k_])
        return n_
    lt = vm("ADD", rl.outputs["Image"], (0.006,) * 3)                 # shadow fill: x * (1 + 0.03 / (x + 0.006))
    lr = vm("DIVIDE", (0.03,) * 3, lt.outputs[0])
    lm = N.new("ShaderNodeVectorMath"); lm.operation = "MULTIPLY_ADD"
    L.new(rl.outputs["Image"], lm.inputs[0]); L.new(lr.outputs[0], lm.inputs[1]); L.new(rl.outputs["Image"], lm.inputs[2])
    hs = N.new("CompositorNodeHueSat"); L.new(lm.outputs[0], hs.inputs["Image"]); hs.inputs["Saturation"].default_value = 1.05
    sh = N.new("CompositorNodeFilter"); sh.inputs["Type"].default_value = "Diamond Sharpen"; sh.inputs["Factor"].default_value = 0.2
    L.new(hs.outputs[0], sh.inputs["Image"])
    wb = vm("MULTIPLY", sh.outputs[0], (1.08, 1.0, 0.82))             # grade 02
    hs2 = N.new("CompositorNodeHueSat"); L.new(wb.outputs[0], hs2.inputs["Image"]); hs2.inputs["Saturation"].default_value = 1.3
    sa = N.new("CompositorNodeSetAlpha"); L.new(hs2.outputs[0], sa.inputs["Image"]); sa.inputs["Alpha"].default_value = 1.0
    L.new(sa.outputs[0], out.inputs[0])


def image_mat(name, col, h=None, scale=1.0, tint=(1, 1, 1), rough=0.9, bump=0.4):
    """A box-projected photo at `scale` m per tile (+ its height map as bump)."""
    m = bpy.data.materials.new(name); m.use_nodes = True
    N, L = m.node_tree.nodes, m.node_tree.links; b = N["Principled BSDF"]
    tc = N.new("ShaderNodeTexCoord"); mp = N.new("ShaderNodeMapping"); mp.inputs["Scale"].default_value = (1 / scale,) * 3
    L.new(tc.outputs["Object"], mp.inputs["Vector"])
    t = N.new("ShaderNodeTexImage"); t.image = bpy.data.images.load(str(col), check_existing=True); t.projection = "BOX"; t.projection_blend = 0.3
    L.new(mp.outputs[0], t.inputs["Vector"])
    mx = N.new("ShaderNodeMix"); mx.data_type = "RGBA"; mx.blend_type = "MULTIPLY"; mx.inputs["Factor"].default_value = 1.0
    L.new(t.outputs["Color"], mx.inputs["A"]); mx.inputs["B"].default_value = (*tint, 1)
    L.new(mx.outputs["Result"], b.inputs["Base Color"]); b.inputs["Roughness"].default_value = rough
    b.inputs["Specular IOR Level"].default_value = 0.15
    if h:
        th = N.new("ShaderNodeTexImage"); th.image = bpy.data.images.load(str(h), check_existing=True); th.projection = "BOX"
        th.image.colorspace_settings.name = "Non-Color"; L.new(mp.outputs[0], th.inputs["Vector"])
        bp = N.new("ShaderNodeBump"); bp.inputs["Strength"].default_value = bump; bp.inputs["Distance"].default_value = 0.02
        L.new(th.outputs["Color"], bp.inputs["Height"]); L.new(bp.outputs[0], b.inputs["Normal"])
    return m


def render(sc, cam_name, path):
    sc.camera = bpy.data.objects[cam_name]; sc.render.filepath = str(path)
    sc.render.image_settings.file_format = "JPEG"; sc.render.image_settings.quality = 93
    bpy.ops.render.render(write_still=True); print("wrote", path, flush=True)


def next_version(folder, stem):
    import re
    vs = [int(m.group(1)) for p in Path(folder).glob(f"{stem}_v*.jpg") if (m := re.search(r"_v(\d+)\.jpg$", p.name))]
    return max(vs, default=0) + 1
