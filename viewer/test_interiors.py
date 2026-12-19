"""Check the prepared viewer buffers after viewer/live --prepare."""
import json
import math
from pathlib import Path
import struct
import unittest

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "construction/out/live"


class InteriorTests(unittest.TestCase):
    def setUp(self):
        model = json.loads((ROOT / "model/building.json").read_text())
        self.walls = {e["id"]:e for e in model["elements"] if e["type"] == "wall"}
        self.items = [f for f in model["furnishings"] if f["zone"] in ("reception", "cafe", "daycare", "garden")]

    def test_placements(self):
        expected = []
        for f in self.items:
            if f["kind"] != "light_only":
                a = math.radians(f["rot_deg"])
                expected.append([*f["at"], f["z"], math.cos(a), math.sin(a)])
        blocks = next(f for f in self.items if f["kind"] == "foam_fortress")
        fort = [*blocks["at"],blocks["z"]]
        mats = 0
        actual = []
        with (OUT / "architecture.bin").open("rb") as stream:
            self.assertEqual(stream.read(4), b"GYM1")
            while header := stream.read(40):
                nv, ni, nm, kind = struct.unpack("<4I24x", header)
                stream.seek(nv * 48 + ni * 4, 1)
                matrices = np.fromfile(stream, "<f4", 16 * nm).reshape(nm, 4, 4)
                # Glass shares transforms with the opaque part of each design.
                if kind in (32, 33):
                    # The thin fall mat is drawn separately from the foam blocks.
                    if kind == 33 and nm == 1 and np.allclose(matrices[0,3,:3],fort):
                        mats += 1
                        continue
                    for m in matrices:
                        actual.append([*m[3,:3], *m[0,:2]])
        self.assertEqual(mats, 1)
        np.testing.assert_allclose(sorted(actual), sorted(np.array(expected, np.float32).tolist()), atol=1e-5)

    def test_playroom_has_one_floor_surface(self):
        # The under-slab must not compete with the oak at the finished level.
        area = 0.
        with (OUT / "architecture.bin").open("rb") as stream:
            self.assertEqual(stream.read(4), b"GYM1")
            while header := stream.read(40):
                nv, ni, nm, kind = struct.unpack("<4I24x", header)
                if kind != 2:
                    stream.seek(nv*48 + ni*4 + nm*64, 1)
                    continue
                vertices = np.fromfile(stream, "<f4", nv*12).reshape(-1,12)
                indices = np.fromfile(stream, "<u4", ni).reshape(-1,3)
                stream.seek(nm*64, 1)
                faces = vertices[indices,:3]
                x,y,_ = faces.mean(axis=1).T
                inside = (x>12) & (x<30.5) & (y>21.2) & (y<33.3)
                a,b,c = faces[inside & np.all(abs(faces[:,:,2]+6.01)<1e-5,axis=1)].transpose(1,0,2)
                area += np.maximum(np.cross(b-a,c-a)[:,2],0).sum()/2
        self.assertAlmostEqual(float(area), 18.5*12.1, places=2)

    def test_daycare_safety_points_clear_doors(self):
        walls = {"E1": "P-E1-11", "E2": "P-E2-29"}
        points = [f for f in self.items if f["zone"] == "daycare" and f["kind"] == "safety_point"]
        self.assertEqual(len(points), 2)
        for f in points:
            wall = self.walls[walls[f["level"]]]
            x, y = f["at"]
            self.assertAlmostEqual(abs(y-wall["from"][1]), wall["size"][0]/2)
            along = abs(x-wall["from"][0])
            for opening in wall["openings"]:
                start, end = opening["s"]
                self.assertTrue(along+.2 <= start or along-.2 >= end, f["id"])

    def test_daycare_mirror_faces(self):
        panels = json.loads((OUT/"scene.json").read_text())["panels"]
        mirrors = [f for f in self.items if f["kind"] == "dance_mirror"]
        self.assertEqual(len(mirrors), 2)
        for f in mirrors:
            x,y = f["at"]
            candidates = [(a,b) for a,b,n in panels if n == [0,-1,0] and abs(a[1]-y+.029)<1e-5]
            self.assertEqual(len(candidates),1)
            a,b = candidates[0]
            self.assertAlmostEqual((a[0]+b[0])/2,x)
            self.assertAlmostEqual(abs(a[0]-b[0]),f["length"])
            self.assertAlmostEqual(a[2],f["z"]+.15)
            self.assertAlmostEqual(b[2]-a[2],f.get("h",1.3))

    def test_ceiling_shadow_slots(self):
        lights = np.fromfile(OUT / "lights.bin", "<f4").reshape(-1, 16)
        slots = lights[lights[:,14] >= 0]
        self.assertLessEqual(len(slots), 304)
        for f in self.items:
            if f["kind"] == "downlight":
                position = [*f["at"], f["z"] + f["light"]["offset"][2]]
                self.assertTrue(np.any(np.linalg.norm(slots[:,:3] - position, axis=1) < 1e-4), f["id"])


if __name__ == "__main__":
    unittest.main()
