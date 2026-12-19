"""Run in background Blender against the archive produced by interiors.py."""
import itertools
import json
from pathlib import Path
import sys

from mathutils.bvhtree import BVHTree
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
# Mounted assemblies and the one millimetre track inlay touch by design.
JOINS = {("art_labels", "canvas_art"), ("canvas_art", "story_wall"),
         ("bunting", "felt_banner"), ("stair_guard", "tube_slide"),
         ("balance_trail", "floor_track"), ("floor_track", "foam_fortress")}


def check(data):
    model = json.loads((ROOT / "model/building.json").read_text())
    levels = {level["id"]: level["elevation"] for level in model["levels"]}
    items = {f["id"]: f for f in model["furnishings"]
             if f["zone"] in ("daycare", "garden") and f["kind"] != "light_only"}
    bounds = {}
    for proto in json.loads(str(data["manifest"])):
        for key in proto["ids"]:
            if key not in items:
                continue
            f = items[key]
            angle = np.deg2rad(f["rot_deg"])
            s, c = np.sin(angle), np.cos(angle)
            points, faces = [], []
            for tag, material in proto["meshes"]:
                v = data[tag+"v"][:,:3] @ np.array([[c,s,0],[-s,c,0],[0,0,1]])
                if f["kind"] in ("nest", "foam_fortress") and material != "pad":
                    visibility = data[tag+"ao"]
                    assert visibility.shape == (len(v),), key
                    assert np.all((visibility > 0) & (visibility <= 1)), key
                    assert visibility.min() < .9 and visibility.max() > .95, key
                ix = data[tag+"i"].reshape(-1,3)
                # Test the side slats and posts separately from wheel support.
                if f["kind"] == "pram_shelter":
                    ix = ix[v[ix,2].max(axis=1) > .081]
                faces.extend((ix + len(points)).tolist())
                points.extend((v + [*f["at"], f["z"]]).tolist())
            lo, hi = np.min(points,0), np.max(points,0)
            bounds[key] = lo, hi, BVHTree.FromPolygons(points, faces, all_triangles=True)
    assert bounds.keys() == items.keys()
    deck = next(f["z"] for f in items.values() if f["kind"] == "pram_shelter") + .08
    track = next(f["z"] for f in items.values() if f["kind"] == "trike_loop") + .03
    for key, f in items.items():
        kind = f["kind"]
        if kind in ("pram", "tricycle", "kid_chair", "strider", "foam_fortress",
                    "mat_shelf", "pikler_arch", "balance_trail", "sleep_mat", "ripstick"):
            support = deck if kind == "pram" else track
            if f["zone"] == "daycare":
                support = levels[f["level"]]
            assert abs(bounds[key][0][2] - support) < .002, key
    collisions = []
    for a, b in itertools.combinations(bounds, 2):
        lo, hi, mesh = bounds[a]
        lower, upper, other = bounds[b]
        if np.min(np.minimum(hi,upper) - np.maximum(lo,lower)) < .002:
            continue
        kinds = tuple(sorted((items[a]["kind"],items[b]["kind"])))
        if kinds not in JOINS and mesh.overlap(other):
            collisions.append((a,b))
    assert not collisions, collisions
    print(len(bounds), "daycare and garden placements checked")


if __name__ == "__main__":
    with np.load(sys.argv[-1]) as archive:
        check(archive)
