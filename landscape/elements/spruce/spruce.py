"""The island's Norway spruce, element 4 (Roman on approach v009: "good begin on the island tree, singularly focused on that").

v4 (landscape/imagegen/entrance_v1/v4grandspruce_0.png): a tall, slim, open spruce of the comb form, its whole crown in the
frame with sky above the point; you see the trunk and the sky between the tiers; each branch dips, then sweeps its tip up,
with curtains of hanging branchlets under it; warm yellow-green, sunlit tips. Ours (trees.specimen_spruce, round 15: "more
groomed"): a dense, solid, dark cone, 18 m, its point out of the frame, nothing seen through it.

    H, wood, dead, shoots = island_spruce(seed, H=15.0, z0=0.9, R=2.9)   (trees.Wood / trees.Shoots, built by make())
"""
import math
import random
import sys
from pathlib import Path

import bpy
from mathutils import Vector

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "construction"))
import trees  # noqa: E402


# every shape control, defaults = v015 (Roman approved it as the base: "go back to v15"); the tuner (tuner.py) drives these
P0 = dict(H=16.0, z0=1.7, R=4.2, cone=0.9, whorl_min=0.36, whorl_max=0.55, tier_air=0.6, limbs_min=4, limbs_max=6, miss=0.06,
          sym=0.45, len_jit=0.125, elev0=-0.12, elev_k=0.62, droop=0.1, end_up=0.15, lateral=0.45, sprays=5, shoot=1.0,
          curtain=0.5, low_curtain=0.45, low_reach=0.55, bottom=1.0, inner=0.0, spread=1.0)


def island_spruce(seed, **kw):
    P = dict(P0, **kw); H, z0, R = P["H"], P["z0"], P["R"]
    rng = random.Random(seed)
    wood, shoots, dead = trees.Wood(), trees.Shoots(), trees.Wood()
    r0 = 0.014 * H + 0.05
    trunk = trees.curve_path(Vector((0, 0, -0.3)), Vector((0, 0, 1)), H, 0.4, rng, wander=0.006)
    tr = [r0 * (1 - 0.95 * (i / (len(trunk) - 1))) + 0.003 for i in range(len(trunk))]
    wood.tube(trunk, tr, 12, H)
    z = z0; ss = P["shoot"]
    while z < H - 0.5:
        h = z / H; u = (H - z) / (H - z0)
        k = min(int(h * (len(trunk) - 1)), len(trunk) - 2)
        n_w = rng.randint(int(P["limbs_min"]), int(P["limbs_max"])) if h < 0.8 else rng.randint(max(1, int(P["limbs_min"]) - 1), max(1, int(P["limbs_max"]) - 1))
        az0 = rng.random() * 2 * math.pi
        thin = 1 - (1 - P["bottom"]) * max(0.0, 1 - h / 0.45)          # bottom < 1: the lower crown lighter (Roman on v010: "somehow thinner, and there's more light getting to it")
        for w in range(n_w):
            if rng.random() < P["miss"] * (1 - 0.6 * h):                # a missing limb: a gap you see the trunk through
                continue
            az = az0 + 2 * math.pi * w / n_w + rng.gauss(0, P["sym"])
            L = (R * u ** P["cone"] + 0.1) * rng.uniform(0.975 - P["len_jit"], 0.975 + P["len_jit"])
            elev = P["elev0"] + P["elev_k"] * h + rng.gauss(0, 0.06)
            d = Vector((math.cos(az), math.sin(az), elev))
            br = trees.curve_path(trunk[k], d, L, 0.18, rng, wander=0.04, droop=P["droop"] * (1 - h) + 0.05 * max(0.0, 1 - h / 0.4), end_up=P["end_up"] + 0.05 * (1 - h))
            brad = [tr[k] * 0.17 * (1 - 0.85 * i / (len(br) - 1)) + 0.003 for i in range(len(br))]
            wood.tube(br, brad, 6, H, 0.0, 1.0)
            limbs = [(br, 1.0)]
            for i in range(2, len(br) - 1):                             # laterals: flat side sprays off the limb
                dl = (br[i] - br[i - 1]).normalized(); side = dl.cross(Vector((0, 0, 1))).normalized()
                for sgn in (-1, 1):
                    if rng.random() < P["lateral"] * thin:
                        d3 = (dl * 0.6 + side * sgn * 0.8 + Vector((0, 0, 0.05))).normalized()
                        lat = trees.curve_path(br[i], d3, (L - (br[i] - br[0]).length) * rng.uniform(0.3, 0.6) + 0.2, 0.15, rng, wander=0.06, droop=0.15, end_up=0.2)
                        wood.tube(lat, [0.008 * (1 - 0.7 * q / (len(lat) - 1)) + 0.002 for q in range(len(lat))], 4, H, i / len(br), 1.0)
                        limbs.append((lat, 0.75))
            for lb, sc_ in limbs:
                for i in range(1, len(lb)):
                    f = i / (len(lb) - 1); dl = (lb[i] - lb[i - 1]).normalized(); side = dl.cross(Vector((0, 0, 1))).normalized()
                    for sgn in (-1, 1):                                 # the comb: branchlets hanging in curtains under the limb
                        low = max(0.0, 1 - h / P["low_reach"]) ** 1.5
                        if rng.random() > (P["curtain"] * (0.5 + f) * (1 - 0.4 * low) + 0.15 * low * f) * thin:
                            continue
                        d2 = (side * sgn * (0.6 - 0.4 * low) + dl * 0.3 + Vector((0, 0, -0.6 - 0.6 * low))).normalized()
                        L2 = (0.15 + 0.4 * f * (1 - h) ** 0.6 + P["low_curtain"] * low * f) * rng.uniform(0.7, 1.15) * sc_
                        tw = trees.curve_path(lb[i], d2, L2, 0.08, rng, wander=0.08, end_up=0.12)
                        wood.tube(tw, [0.004 * (1 - 0.6 * q / (len(tw) - 1)) + 0.002 for q in range(len(tw))], 3, H, f, min(1.0, f + 0.25))
                        for q in range(1, len(tw)):
                            dd = ((tw[q] - tw[q - 1]).normalized() + Vector((rng.gauss(0, 0.2), rng.gauss(0, 0.2), 0.15))).normalized()
                            for _ in range(2):
                                shoots.add(tw[q] + Vector((rng.gauss(0, 0.04), rng.gauss(0, 0.04), 0)), dd, rng.uniform(0.55, 0.75) * ss, H, min(1.0, f + 0.25), rng)
                    for _ in range(max(1, round(P["sprays"] * thin * (1 + P["inner"] * h * (1 - f) * 2)))):  # flat sprays along the limb; inner > 0: fuller near the trunk toward the top (Roman on tuned_001)
                        dd = (dl + side * (rng.gauss(0, 0.45) * P["spread"]) + Vector((0, 0, 0.1 + (rng.gauss(0.1, 0.12) - 0.1) * P["spread"]))).normalized()
                        shoots.add(lb[i] + side * (rng.gauss(0, 0.08) * P["spread"]) + Vector((0, 0, 0.02)), dd, rng.uniform(0.55, 0.75) * ss, H, f, rng)
            for _ in range(3):                                          # the upturned tip
                shoots.add(br[-1], (dl + Vector((0, 0, 0.9))).normalized(), 0.8 * ss, H, 1.0, rng)
        z += rng.uniform(P["whorl_min"], P["whorl_max"]) * (1 + P["tier_air"] / 2 - P["tier_air"] * h)   # (air between the low tiers)
    for q in range(int(len(trunk) * 0.86), len(trunk)):                  # the leader clothed to its point
        for _ in range(6):
            shoots.add(trunk[q] + Vector((rng.gauss(0, 0.04), rng.gauss(0, 0.04), 0)), (Vector((0, 0, 0.6)) + Vector((rng.gauss(0, 0.5), rng.gauss(0, 0.5), 0))).normalized(), 0.75 * ss, H, 0.5, rng)
    return H, wood, dead, shoots


def needles(val=1.0, warm=0.0):
    """val: brightness x; warm 0..1: toward v4's sunlit yellow-green"""
    m = bpy.data.materials.get("needles_island") or trees.needle_material("needles_island", (0.05, 0.09, 0.03))   # (v003 0.07/0.115/0.034: pale, yellowish against v4)
    rgb = [c * val for c in (0.05 + 0.04 * warm, 0.09 + 0.02 * warm, 0.03 - 0.008 * warm)]
    for n_ in m.node_tree.nodes:
        if n_.bl_idname == "ShaderNodeBsdfPrincipled":
            n_.inputs["Roughness"].default_value = 0.62
        if n_.bl_idname == "ShaderNodeValToRGB":
            n_.color_ramp.elements[0].color = (*[c * 0.75 for c in rgb], 1); n_.color_ramp.elements[1].color = (*[min(1, c * 1.25) for c in rgb], 1)
    return m


def make(seed, coll, at, **kw):
    nv, nw = kw.pop("needle_val", 1.0), kw.pop("needle_warm", 0.0); kw.pop("sharpen", None)
    H, wood, dead, shoots = island_spruce(seed, **kw)
    needles(nv, nw)
    bark = bpy.data.materials.get("bark_island") or trees.tex_material("bark_island", "tree_bark_03", tint=(0.42, 0.38, 0.35))   # (v003: a pale pole)
    proto = bpy.data.objects.get("shoot_island") or trees.shoot_proto("shoot_island", "spruce", needles(), coll, 0)   # (its own: the forest's shoot_spruce carries another needle material)
    root = bpy.data.objects.new(f"island_spruce_{seed}", None); coll.objects.link(root); root.location = at
    for ob in (wood.build(f"island_spruce_{seed}_wood", bark, coll), shoots.build(f"island_spruce_{seed}_needles", proto, coll)):
        ob.parent = root
    print("island spruce", seed, "H", H, "shoots", len(shoots.p), flush=True)
    return root
