"""Debug element (rim ferns not showing): one fern clump by hand 6 m in front of the falls camera."""
import sys
from pathlib import Path

import bpy
import numpy as np

sys.path[:0] = [str(Path(__file__).resolve().parent.parent / "ferns")]


def apply(sc):
    import fern
    fern.load(); coll = bpy.data.collections.new("ferntest"); sc.collection.children.link(coll)
    fern.clump(np.random.default_rng(1), "male", 1.0, "fern_test", coll, loc=(3.0, 10.0, -8.0))
    o = bpy.data.objects["fern_test"]; print("FERNTEST", tuple(o.location), tuple(o.dimensions), [m.name for m in o.data.materials], flush=True)
