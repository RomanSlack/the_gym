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
        self.items = [f for f in model["furnishings"] if f["zone"] in ("reception", "cafe")]

    def test_placements(self):
        expected = []
        for f in self.items:
            if f["kind"] != "light_only":
                a = math.radians(f["rot_deg"])
                expected.append([*f["at"], f["z"], math.cos(a), math.sin(a)])
        actual = []
        with (OUT / "architecture.bin").open("rb") as stream:
            self.assertEqual(stream.read(4), b"GYM1")
            while header := stream.read(40):
                nv, ni, nm, kind = struct.unpack("<4I24x", header)
                stream.seek(nv * 48 + ni * 4, 1)
                matrices = np.fromfile(stream, "<f4", 16 * nm).reshape(nm, 4, 4)
                # Glass shares transforms with the opaque part of each design.
                if kind in (32, 33):
                    for m in matrices:
                        actual.append([*m[3,:3], *m[0,:2]])
        np.testing.assert_allclose(sorted(actual), sorted(np.array(expected, np.float32).tolist()), atol=1e-5)

    def test_ceiling_shadow_slots(self):
        lights = np.fromfile(OUT / "lights.bin", "<f4").reshape(-1, 16)
        slots = lights[lights[:,14] >= 0]
        self.assertLessEqual(len(slots), 256)
        for f in self.items:
            if f["kind"] == "downlight":
                position = [*f["at"], f["z"] + f["light"]["offset"][2]]
                self.assertTrue(np.any(np.linalg.norm(slots[:,:3] - position, axis=1) < 1e-4), f["id"])


if __name__ == "__main__":
    unittest.main()
