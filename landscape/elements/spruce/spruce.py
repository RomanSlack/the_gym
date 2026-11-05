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

CLEAR = 1.1                                                             # m of clear trunk above the bed, at the trunk


def clr(p):
    """the clearance under the crown at p: 1.1 m at the trunk, ~0.35 m at the skirt's edge (v017 one flat height: a cut hem)"""
    return max(0.08, CLEAR - 0.26 * math.hypot(p[0], p[1]))   # (v018 0.18: Roman "almost touching the ground but you can still see the trunk")


def island_spruce(seed, H=16.0, z0=1.7, R=4.2, whorl=(0.36, 0.55),   # (v012 0.48-0.75: Roman "a larger quantity of the limbs on the reference")
                  miss=0.06, curtain=0.5):   # (v001 R 2.9, curtain 0.55: a skeleton; v006 curtain 0.8: Roman "too much shagginess")
    rng = random.Random(seed)
    wood, shoots, dead = trees.Wood(), trees.Shoots(), trees.Wood()
    r0 = 0.014 * H + 0.05
    trunk = trees.curve_path(Vector((0, 0, -0.3)), Vector((0, 0, 1)), H, 0.4, rng, wander=0.006)
    tr = [r0 * (1 - 0.95 * (i / (len(trunk) - 1))) + 0.003 for i in range(len(trunk))]
    wood.tube(trunk, tr, 12, H)
    z = z0
    while z < H - 0.5:
        h = z / H; u = (H - z) / (H - z0)
        k = min(int(h * (len(trunk) - 1)), len(trunk) - 2)
        n_w = rng.randint(4, 6) if h < 0.8 else rng.randint(3, 5)
        az0 = rng.random() * 2 * math.pi
        for w in range(n_w):
            if rng.random() < miss * (1 - 0.6 * h):                     # a missing limb: a gap you see the trunk through
                continue
            az = az0 + 2 * math.pi * w / n_w + rng.gauss(0, 0.45)
            L = (R * u ** 0.9 + 0.1) * rng.uniform(0.85, 1.1)   # (v011 R 4.1 u^1: Roman "the branches don't seem long enough")   # a clean cone (v002 u^0.85, 0.7-1.15: bulging tiers)
            elev = -0.12 + 0.62 * h + rng.gauss(0, 0.06)   # (v016-18 -0.3 + swoop: Roman "revert the branches thing")   # (v010 -0.22: the skirt pulled in to a column)                 # the low ones reach out near level, the high ones rise (v004 -0.28: a narrow hanging skirt)
            d = Vector((math.cos(az), math.sin(az), elev))
            for _try in range(6):                                       # a low limb dips no lower than the clear trunk (v016: bare spider legs)
                br = trees.curve_path(trunk[k], d, L, 0.18, rng, wander=0.04, droop=0.1 * (1 - h) + 0.05 * max(0.0, 1 - h / 0.4) + 0.3 * max(0.0, 1 - h / 0.22), end_up=0.15 + 0.05 * (1 - h))   # (the lowest tiers droop toward the ground, Roman on v018)   # dips, then lifts its tip a little (v001 0.55+: candelabra smiles; v003 0.3: still arcs)
                if all(p_.z > clr(p_) + 0.2 for p_ in br):
                    break
                d = Vector((d.x, d.y, d.z + 0.12))
            brad = [tr[k] * 0.17 * (1 - 0.85 * i / (len(br) - 1)) + 0.003 for i in range(len(br))]
            wood.tube(br, brad, 6, H, 0.0, 1.0)
            limbs = [(br, 1.0)]
            for i in range(2, len(br) - 1):                             # laterals: flat side sprays off the limb (v001: bare limbs)
                dl = (br[i] - br[i - 1]).normalized(); side = dl.cross(Vector((0, 0, 1))).normalized()
                for sgn in (-1, 1):
                    if rng.random() < 0.45:                             # (v014 0.3: bare limb lines; v013 0.6 with the extra limbs: a solid mass)
                        d3 = (dl * 0.6 + side * sgn * 0.8 + Vector((0, 0, 0.05))).normalized()
                        lat = trees.curve_path(br[i], d3, (L - (br[i] - br[0]).length) * rng.uniform(0.3, 0.6) + 0.2, 0.15, rng, wander=0.06, droop=0.15, end_up=0.2)
                        if all(p_.z > clr(p_) + 0.15 for p_ in lat):      # (none dipping into the clear trunk)
                            wood.tube(lat, [0.008 * (1 - 0.7 * q / (len(lat) - 1)) + 0.002 for q in range(len(lat))], 4, H, i / len(br), 1.0)
                            limbs.append((lat, 0.75))
            for lb, sc_ in limbs:
                for i in range(1, len(lb)):
                    f = i / (len(lb) - 1); dl = (lb[i] - lb[i - 1]).normalized(); side = dl.cross(Vector((0, 0, 1))).normalized()
                    for sgn in (-1, 1):                                 # the comb: branchlets hanging in curtains under the limb
                        low = max(0.0, 1 - h / 0.55) ** 1.5             # the lower crown's hanging curtains (Roman on v009: v4's bottom "dropping ... from the branches"), fading out above
                        if rng.random() > curtain * (0.5 + f) * (1 - 0.4 * low) + 0.15 * low * f:   # (v011 + 0.5 low: "the bottom is now a giant mass")
                            continue
                        d2 = (side * sgn * (0.6 - 0.4 * low) + dl * 0.3 + Vector((0, 0, -0.6 - 0.6 * low))).normalized()
                        L2 = (0.15 + 0.4 * f * (1 - h) ** 0.6 + 0.45 * low * f) * rng.uniform(0.7, 1.15) * sc_   # short up top (v006 0.3 + 0.9 everywhere: a shaggy fringe)
                        L2 = min(L2, lb[i].z - clr(lb[i]) - 0.05)                # the bottom stays clear (Roman: "up about 3 - 4 feet ... there are no limbs")
                        if L2 < 0.1:
                            continue
                        tw = trees.curve_path(lb[i], d2, L2, 0.08, rng, wander=0.08, end_up=0.12)
                        wood.tube(tw, [0.004 * (1 - 0.6 * q / (len(tw) - 1)) + 0.002 for q in range(len(tw))], 3, H, f, min(1.0, f + 0.25))
                        for q in range(1, len(tw)):
                            dd = ((tw[q] - tw[q - 1]).normalized() + Vector((rng.gauss(0, 0.2), rng.gauss(0, 0.2), 0.15))).normalized()
                            for _ in range(2):                          # (v002 2 x 0.85-1.15: fluffy blobs; v003 1 x 0.5-0.7: stringy, larch-like)
                                shoots.add(tw[q] + Vector((rng.gauss(0, 0.04), rng.gauss(0, 0.04), 0)), dd, rng.uniform(0.55, 0.75), H, min(1.0, f + 0.25), rng)
                    for _ in range(5):                                  # the limb clothed all along in flat sprays (v003: bare arcs; v006 0.6 jitter: shaggy)
                        dd = (dl + side * rng.gauss(0, 0.45) + Vector((0, 0, rng.gauss(0.1, 0.12)))).normalized()
                        shoots.add(lb[i] + side * rng.gauss(0, 0.08) + Vector((0, 0, 0.02)), dd, rng.uniform(0.55, 0.75), H, f, rng)   # (v008 0.7-0.9: coarse puffs)
            for _ in range(3):                                          # the upturned tip
                shoots.add(br[-1], (dl + Vector((0, 0, 0.9))).normalized(), 0.8, H, 1.0, rng)
        z += rng.uniform(*whorl) * (1.3 - 0.6 * h)                  # (air between the low tiers)
    for q in range(int(len(trunk) * 0.86), len(trunk)):                  # the leader clothed to its point (v005: a bare spike)
        for _ in range(6):
            shoots.add(trunk[q] + Vector((rng.gauss(0, 0.04), rng.gauss(0, 0.04), 0)), (Vector((0, 0, 0.6)) + Vector((rng.gauss(0, 0.5), rng.gauss(0, 0.5), 0))).normalized(), 0.75, H, 0.5, rng)
    keep = [i for i, p_ in enumerate(shoots.p) if p_[2] > clr(p_)]        # nothing hangs into the clear trunk
    for k_ in ("p", "r", "s", "wt", "wb"):
        setattr(shoots, k_, [getattr(shoots, k_)[i] for i in keep])
    return H, wood, dead, shoots


def needles():
    m = bpy.data.materials.get("needles_island") or trees.needle_material("needles_island", (0.05, 0.09, 0.03))   # (v003 0.07/0.115/0.034: pale, yellowish against v4)
    for n_ in m.node_tree.nodes:
        if n_.bl_idname == "ShaderNodeBsdfPrincipled":
            n_.inputs["Roughness"].default_value = 0.62
    return m


def make(seed, coll, at, **kw):
    H, wood, dead, shoots = island_spruce(seed, **kw)
    bark = bpy.data.materials.get("bark_island") or trees.tex_material("bark_island", "tree_bark_03", tint=(0.42, 0.38, 0.35))   # (v003: a pale pole)
    proto = bpy.data.objects.get("shoot_spruce") or trees.shoot_proto("shoot_spruce", "spruce", needles(), coll, 0)
    root = bpy.data.objects.new(f"island_spruce_{seed}", None); coll.objects.link(root); root.location = at
    for ob in (wood.build(f"island_spruce_{seed}_wood", bark, coll), shoots.build(f"island_spruce_{seed}_needles", proto, coll)):
        ob.parent = root
    print("island spruce", seed, "H", H, "shoots", len(shoots.p), flush=True)
    return root
