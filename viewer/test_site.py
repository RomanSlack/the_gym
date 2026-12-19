"""Geometry checks against the prepared Elverum viewer cache."""
import json
from pathlib import Path
import struct
import unittest

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "construction/out"


def landscape():
    with (OUT / "live/landscape.bin").open("rb") as f:
        assert f.read(4) == b"GYM1"
        while header := f.read(40):
            nv, ni, nm, kind = struct.unpack_from("<4I", header)
            if kind == 41:
                yield kind, np.fromfile(f, "<f4", nv*12).reshape(-1, 12)
                f.seek(ni*4+nm*64, 1)
            else:
                f.seek(nv*48+ni*4, 1)
                yield kind, np.fromfile(f, "<f4", nm*16).reshape(-1, 16)


class SiteTests(unittest.TestCase):
    def test_canopy_pairs_and_outer_stands(self):
        batches = {k: [] for k in (15, 16, 40)}
        for k, matrices in landscape():
            if k in batches:
                batches[k].append(matrices)
        np.testing.assert_array_equal(np.vstack(batches[15]), np.vstack(batches[16]))
        with np.load(OUT / "forest_points.npz") as trees:
            expected = np.count_nonzero(np.hypot(trees["x"], trees["y"]) >= 485)
        self.assertEqual(len(np.vstack(batches[40])), expected)

    def test_deck_is_clear_of_vegetation(self):
        x0,y0,x1,y1 = -25.25,92.,-14.4,98.6
        for k, m in landscape():
            if k in (10,11,15,16,26):
                self.assertFalse(np.any((m[:,12]>=x0)&(m[:,12]<=x1)&(m[:,13]>=y0)&(m[:,13]<=y1)&(m[:,14]<3.)), k)

    def test_kulpen_from_stage_six(self):
        with np.load(OUT/"live/kulpen.npz") as archive:
            names = archive["names"]
            for prefix in ("KU-sodroof","KU-frame","KU-inside","KU-decks","badestamp-",
                           "terrain_kulpen","firewood_stack-","sauna_heater-","sauna_tier-"):
                self.assertTrue(any(name.startswith(prefix) for name in names[:,0]),prefix)
            for j,(obj,mat) in enumerate(names):
                v = archive[f"v{j}"]
                self.assertTrue(np.isfinite(v).all(),obj)
                self.assertLess(archive[f"i{j}"].max(),len(v))
                if mat == "decking_kebony":
                    self.assertAlmostEqual(v[:,2].max(),.58,places=4)
                if mat == "sod_natural":
                    self.assertGreater(np.ptp(v[:,2]),1.9)

    def test_live_meshes_match_blender_export(self):
        # Compare all original triangle indices and world coordinates. Only
        # the ground under the paved approach is allowed to change elevation.
        with np.load(OUT/"live/kulpen.npz") as archive, (OUT/"live/landscape.bin").open("rb") as f:
            self.assertEqual(f.read(4),b"GYM1")
            count = 0
            while header := f.read(40):
                nv,ni,nm,kind = struct.unpack_from("<4I",header)
                if kind not in (44,7,8):
                    f.seek(nv*48+ni*4+nm*64,1)
                    continue
                v = np.fromfile(f,"<f4",nv*12).reshape(-1,12)
                ix = np.fromfile(f,"<u4",ni)
                matrix = np.fromfile(f,"<f4",nm*16).reshape(-1,4,4)
                np.testing.assert_array_equal(matrix,np.eye(4)[None,:,:])
                name = archive["names"][count,0]
                width = 2 if name=="terrain_kulpen" else 3
                np.testing.assert_array_equal(v[:,:width],archive[f"v{count}"][:,:width],err_msg=name)
                np.testing.assert_array_equal(ix,archive[f"i{count}"].ravel(),err_msg=name)
                if name.startswith("KU-inside_aspen") or name in ("KU-decks_decking_kebony","KU-envelope_granite_split"):
                    # UVs are derived from the source quad triangulation.
                    faces = ix.reshape(-1,6)
                    np.testing.assert_array_equal(faces[:,[0,2]],faces[:,[3,4]])
                    self.assertTrue(np.isfinite(v).all(),name)
                    if name == "KU-envelope_granite_split":
                        self.assertTrue(np.all(v[:,11]==47))
                        self.assertTrue(np.all(abs(v[:,9:11])==1))
                    else:
                        self.assertTrue(np.all(v[:,11]==(46 if name.startswith("KU-decks") else 45)))
                        self.assertTrue(np.all((v[:,9]>=0)&(v[:,9]<=v[:,10])))
                count += 1
            self.assertEqual(count,len(archive["names"]))

    def test_sauna_stone_courses(self):
        features = json.loads((ROOT / "model/building.json").read_text())["site"]["features"]
        path = features["sauna_path"]
        level = json.loads((ROOT / "model/layouts/sauna.json").read_text())["levels"]["landing"]
        mesh, = [v for kind, v in landscape() if kind == 41]
        self.assertTrue(np.isfinite(mesh).all())
        rows = mesh[mesh[:,11] == 42].reshape(-1, 2, 6, 12)
        self.assertTrue(np.all(rows[:,:,:,5] > .98))
        span = rows[:,1,1,0] - rows[:,0,0,0]
        np.testing.assert_allclose(span, path["width"]-.018, atol=.0001)
        gaps = rows[1:,0,0,1] - rows[:-1,0,2,1]
        np.testing.assert_allclose(gaps, .018, atol=.0001)
        np.testing.assert_allclose(rows[0,0,0,1], path["points"][0][1]+.009, atol=.0001)
        np.testing.assert_allclose(rows[-1,0,2,1:3],
                                   [92.-.009,level],
                                   atol=.0001)


if __name__ == "__main__":
    unittest.main()
