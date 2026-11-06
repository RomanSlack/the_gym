"""The gorge rims (river element 4; target gorge_0: a thick moss carpet right to the edge and spilling over it, ferns and
grass and bilberry along the lip, leaning out over the drop; no bare ground).

  ground  the site's forest-floor layers swapped for the moss carpet photo (as the entrance did: landscape/entrance_study)
  edge    every up-facing surface within 8 m of the gorge's drop, found by casting straight down (the rim ground, and the
          granite blocks' tops and ledges down the walls, above the splash); there: fern clumps (male, lady, buckler; the entrance's generated fronds) leaning out over the drop,
          hair-grass tussocks, bilberry
"""
import math
import sys
from pathlib import Path

import bpy
import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path[:0] = [str(HERE.parent), str(HERE.parent / "ferns")]
REGION = (-32.0, 32.0, -100.0, 48.0)                        # x0, x1, y0, y1: what the two river cameras see
FERNS, BILBERRY, CRACKS, CLUSTERS = 420, 300, 700, 70
GROUND = ("terrain_", "cliff_face", "granite_block_", "fallen_blocks")   # what plants root on (not the trees' canopies; a ray reports a block instance by its source block)


def moss_ground():
    tmat = bpy.data.materials.get("terrain_finished")
    if not tmat:
        return
    for n_ in tmat.node_tree.nodes:
        if n_.bl_idname == "ShaderNodeTexImage" and n_.image and n_.image.filepath.endswith("diff.jpg"):
            if any(f"/{o}/" in n_.image.filepath for o in ("forest_leaves_04", "withered_grass", "forest_floor", "gravel_ground_01")):
                n_.image = bpy.data.images.load(str(ROOT / "landscape" / "maps" / "moss_col.jpg"), check_existing=True)
            elif "/dark_rock/" in n_.image.filepath:                    # the terrain's own steep faces: the gorge's wet granite (bare, they read brown beside the falls)
                n_.image = bpy.data.images.load(str(HERE / "maps" / "rockwet_col.jpg"), check_existing=True)
        if n_.bl_idname == "ShaderNodeMix" and n_.blend_type == "MULTIPLY" and n_.data_type == "RGBA":
            b_ = tuple(n_.inputs["B"].default_value)[:3]
            if (abs(b_[0] - 0.45) < 1e-3 and abs(b_[1] - 0.55) < 1e-3) or (abs(b_[0] - 0.75) < 1e-3 and abs(b_[1] - 0.72) < 1e-3) or (abs(b_[0] - 0.7) < 1e-3 and abs(b_[1] - 0.68) < 1e-3):
                n_.inputs["B"].default_value = (0.92, 0.95, 0.9, 1)
        if n_.bl_idname == "ShaderNodeBsdfPrincipled":
            n_.inputs["Specular IOR Level"].default_value = 0.15


def rim_band():
    """The gorge zone on the 1 m terrain: cells within 8 m of a drop (the walls and their rims), with the azimuth toward the
    nearest drop (the way a plant on the edge leans) and the distance to it."""
    H = np.load(ROOT / "construction" / "out" / "finished_1m.npy")
    x0, x1, y0, y1 = REGION
    j0, i0 = int(1000 + x0), int(1000 + y0)
    h = H[i0:int(1000 + y1), j0:int(1000 + x1)]
    gy, gx = np.gradient(h); drop = np.hypot(gx, gy) > 3.0        # a > 3 m step within a cell: the gorge wall
    from scipy import ndimage
    d, (ni, nj) = ndimage.distance_transform_edt(~drop, return_indices=True)
    ii, jj = np.mgrid[0:h.shape[0], 0:h.shape[1]]
    az = np.arctan2(ni - ii, nj - jj)
    W = np.load(ROOT / "terrain" / "out" / "ravine" / "water_1m.npy")[i0:int(1000 + y1), j0:int(1000 + x1)]
    dw = ndimage.distance_transform_edt(np.isnan(W))              # metres to the river (the drops elsewhere: building edges, the garden)
    return dict(i0=i0, j0=j0, near=(d <= 8.0) & (dw <= 12.0), d=d, az=az), H


def surfaces(sc, Z, step=0.5):
    """Cast straight down over the gorge zone every `step` m: every up-facing surface the plants can root on (the rim
    ground, the block tops and ledges down the walls), above the water's splash."""
    import rocks
    dg = bpy.context.evaluated_depsgraph_get()
    x0, x1, y0, y1 = REGION; out = []
    from mathutils import Vector
    for y in np.arange(y0, y1, step):
        for x in np.arange(x0, x1, step):
            i, j = int(math.floor(y)) + 1000 - Z["i0"], int(math.floor(x)) + 1000 - Z["j0"]
            if not Z["near"][i, j]:
                continue
            o_ = Vector((x, y, 25.0))
            for _k in range(8):                                    # through tree canopies etc. down to rock or ground
                hit, loc, n, _i, ob, _m = sc.ray_cast(dg, o_, Vector((0, 0, -1)))
                if not hit or ob.name.startswith(GROUND):
                    break
                o_ = loc - Vector((0, 0, 0.02))
            if not hit or not ob.name.startswith(GROUND) or n.z < 0.7 or loc.z < rocks.water_at(y) + 0.9:
                continue
            out.append((loc.x, loc.y, loc.z, Z["az"][i, j], Z["d"][i, j]))
    return np.array(out)


def crack_points(sc, rng, n):
    """Where the wall faces show to the river (and so to a camera in the gorge): cast sideways from the river's centre line
    into both walls at random heights between the splash and the rim; a hit on rock = a crack a fern roots in, facing out."""
    import rocks
    from mathutils import Vector
    st = sorted(rocks.stations(), key=lambda s_: s_["y"])
    xc = lambda y: float(np.interp(y, [s_["y"] for s_ in st], [s_["x"] for s_ in st]))
    dg = bpy.context.evaluated_depsgraph_get(); out = []; x0, x1, y0, y1 = REGION
    # in clusters, as real ones grow: round a seep, along a joint, under the rim's overhang (not evenly sprinkled)
    seeps = [(rng.uniform(y0, y1), rng.choice([-1.0, 1.0]), rng.uniform(0.15, 1.0)) for _ in range(CLUSTERS)]
    for _ in range(n * 6):
        if len(out) >= n:
            break
        yc, side, zf = seeps[rng.integers(len(seeps))]
        y = yc + rng.normal(0, 1.8); w = rocks.water_at(y)
        z = w + 1.2 + (zf * 7.8) + rng.normal(0, 0.9)
        o_ = Vector((xc(y), y, z)); d_ = Vector((side, rng.normal(0, 0.25), 0)).normalized()
        hit, loc, nrm, _i, ob, _m = sc.ray_cast(dg, o_, d_, distance=30.0)
        if not hit or not ob.name.startswith(GROUND) or abs(nrm.z) > 0.6:
            continue
        out.append((loc.x - side * 0.08, loc.y, loc.z, math.atan2(-d_.y, -d_.x)))
    return out


def ground_fn(H):
    def g(x, y):
        j, i = x - 0.5 + 1000, y - 0.5 + 1000
        j0, i0 = int(math.floor(j)), int(math.floor(i)); fj, fi = j - j0, i - i0
        return float(H[i0, j0] * (1 - fj) * (1 - fi) + H[i0, j0 + 1] * fj * (1 - fi) + H[i0 + 1, j0] * (1 - fj) * fi + H[i0 + 1, j0 + 1] * fj * fi)
    return g


def apply(sc):
    import fern
    import understory
    rng = np.random.default_rng(31)
    moss_ground()
    Z, H = rim_band()
    bpy.context.view_layer.update()
    band = surfaces(sc, Z)
    # the grass's ground: the highest surface hit in each 0.5 m cell (falls back to the terrain)
    top = {(int(math.floor(x * 2)), int(math.floor(y * 2))): z for x, y, z, *_ in band}
    gt = ground_fn(H)
    g = lambda x, y: top.get((int(math.floor(x * 2)), int(math.floor(y * 2))), gt(x, y))
    coll = bpy.data.collections.new("gorge_rims"); sc.collection.children.link(coll)
    fern.load()
    # ferns: nearer the edge more often, leaning out over it
    w = np.clip(1.5 - band[:, 4] / 5.0, 0.2, 1.0); w /= w.sum()      # more toward the edges and down the walls
    for k, i in enumerate(rng.choice(len(band), min(FERNS, len(band)), replace=False, p=w)):
        x, y, z, az, dist = band[i]
        sp = rng.choice(["male", "lady", "buckler"], p=[0.5, 0.3, 0.2])
        fern.clump(rng, sp, rng.uniform(0.45, 1.05), f"rim_fern_{k:03d}", coll, loc=(x, y, z - 0.03),   # at its own hit (a jitter into the next cell fell back to the terrain, buried under the blocks)
                   lean_az=az, lean=rng.uniform(0.15, 0.4) if dist < 2.5 else 0.0)
    # crack ferns on the faces (the ledge tops hide behind the nearer blocks from a camera at rim height: Roman's gorge_0
    # has them growing out of the walls), leaning out over the river, a little smaller
    for k, (x, y, z, az) in enumerate(crack_points(sc, rng, CRACKS)):
        sp = rng.choice(["male", "lady", "buckler"], p=[0.4, 0.4, 0.2])
        fern.clump(rng, sp, rng.uniform(0.5, 1.15), f"crack_fern_{k:03d}", coll, loc=(x, y, z - 0.1), lean_az=az, lean=rng.uniform(0.35, 0.7))
    for k, i in enumerate(rng.choice(len(band), min(BILBERRY, len(band)), replace=False)):
        x, y, z, *_ = band[i]
        understory.bilberry(rng, f"rim_bilberry_{k:03d}", coll, (x, y, z - 0.02))
    cells = set(top)
    x0, x1, y0, y1 = REGION
    understory.grass(rng, "rim_grass", coll, g, x0, x1, y0, y1, tussocks_m2=3.0, loose_m2=25.0,
                     keep=lambda x, y: (int(math.floor(x * 2)), int(math.floor(y * 2))) in cells)
    print("rims:", len(band), "band cells", flush=True)
