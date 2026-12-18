"""Complete the clipped viewer export with the Gym's construction data.

Local metres, z up. Match construction/elements.py naming down to each mullion:
viewer_export.py clipped individual objects, sometimes halfway along a facade.
"""
import json
import math
import struct

import numpy as np
import shapely as sh


def material(name):
    # Linear reflectance, roughness, metalness and shader family.
    if name.startswith("glass"):
        return (.69, .85, .86, .09, 0, 7)
    if name == "steel_dark":
        return (.036, .041, .045, .37, .76, 0)
    if name == "light":
        return (1., .68, .36, .25, 0, 8)
    if name == "sod":
        return (.095, .138, .032, .87, 0, 6)
    if name in ("felt_black", "impact_mat", "tile_ink", "paint_charcoal", "plaster_charcoal"):
        return (.035, .032, .029, .82, 0, 9)
    if name == "timber_clad":
        return (.038, .029, .023, .68, 0, 1)
    if "smoked" in name or name == "walnut":
        return (.165, .079, .037, .48, 0, 1)
    if name.startswith(("timber", "oak", "glulam", "clt", "ash")):
        return (.46, .273, .13, .57, 0, 1)
    if name in ("stone_nero", "stone_blue", "stone"):
        return (.086, .084, .08, .46, 0, 2)
    if name.startswith(("lime", "plaster", "tile", "stone_light", "porcelain", "canvas")):
        return (.68, .604, .48, .71, 0, 0)
    return (.28, .26, .23, .76, 0, 2)


class Mesh:
    def __init__(self):
        self.points, self.values, self.indices = [], [], []

    def face(self, mat, points):
        first = len(self.points)
        self.points.extend(points)
        self.values.extend([material(mat)] * len(points))
        for i in range(2, len(points)):
            self.indices.extend((first, first + i - 1, first + i))

    def flush(self, emit):
        pos = np.array(self.points, np.float32)
        if not len(pos):
            return
        vals = np.array(self.values, np.float32)
        idx = np.array(self.indices, np.uint32).reshape(-1, 3)
        a, b, c = pos[idx].transpose(1, 0, 2)
        n = np.cross(b - a, c - a)
        length = np.linalg.norm(n, axis=1)
        valid = length > 1e-9
        idx = idx[valid]
        normal = np.zeros_like(pos)
        normal[idx] = (n[valid] / length[valid, None])[:, None, :]
        v = np.column_stack((pos, normal, vals))
        for glass in (False, True):
            faces = idx[(vals[idx[:, 0], -1] == 7) == glass]
            if len(faces):
                used, remap = np.unique(faces.ravel(), return_inverse=True)
                emit(v[used], remap.astype(np.uint32), None)

    def prism(self, mat, corners, low, high):
        """CCW footprint and either a scalar or per-corner base elevation."""
        if np.isscalar(low):
            low = [low] * len(corners)
        bottom = [(x, y, z) for (x, y), z in zip(corners, low)]
        top = [(x, y, high) for x, y in corners]
        self.face(mat, bottom[::-1])
        self.face(mat, top)
        for i in range(len(top)):
            self.face(mat, [bottom[i-1], bottom[i], top[i], top[i-1]])

    def slab(self, e):
        z0, z1 = e["z"]
        mat = e["material"]
        region = sh.box(*e["rect"])
        if not e.get("holes"):
            self.prism(mat, list(region.exterior.coords)[:-1], z0, z1)
            return
        for h in e["holes"]:
            if "circle" in h:
                x, y, r = h["circle"]
                cut = sh.Point(x, y).buffer(r, quad_segs=20)
            else:
                rect = h["rect"]
                cut = sh.Polygon(rect) if isinstance(rect[0], list) else sh.box(*rect)
            region = region.difference(cut)
        for polygon in sh.get_parts(sh.orient_polygons(region)):
            for tri in sh.constrained_delaunay_triangles(polygon).geoms:
                top = list(sh.orient_polygons(tri).exterior.coords)[:-1]
                self.face(mat, [(x, y, z1) for x, y in top])
                self.face(mat, [(x, y, z0) for x, y in top[::-1]])
            for ring in sh.get_rings(polygon):
                for a, b in zip(ring.coords, ring.coords[1:]):
                    self.face(mat, [(*a, z0), (*b, z0), (*b, z1), (*a, z1)])


def run(mesh, e, cached):
    x, y = e["from"]
    u, v = e["to"][0] - x, e["to"][1] - y
    length = math.hypot(u, v)
    u, v = u / length, v / length
    width = e["size"][0]
    low, high = e["z"]
    mat = "timber_clad" if e.get("finish") == "black_stain" else e["material"]

    def section(start, end, z0, z1, m=mat, w=width, offset=0, tip=None):
        if end <= start or z0 >= z1:
            return
        l, r = offset - w/2, offset + w/2
        points = [(x + u*t - v*d, y + v*t + u*d)
                  for t, d in ((start, l), (end, l), (end, r), (start, r))]
        mesh.prism(m, points, z0 if tip is None else [z0, tip, tip, z0], z1)

    if e["type"] == "beam":
        a, b = e.get("cantilever", (0, 0))
        tip = high - e.get("tip_depth", high - low)
        section(-a, 0, tip, high, tip=low)
        section(0, length, low, high, tip=low if a or b else tip)
        section(length, length+b, low, high, tip=tip)
        return
    if e["type"] == "stair_flight":
        n = e["risers"]
        step = (high-low)/n
        for i in range(1, n):
            top = low + i*step
            section(length*(i-1)/(n-1), length*i/(n-1), top - e["size"][1]*1.3, top)
        return

    key = e["id"]
    ops = e.get("openings", [])
    if "mullions" in e:
        ops = [o for o in ops if o["type"] in ("door", "opening")]
    cuts = sorted({0, length, *(max(0,min(length,t)) for op in ops for t in op["s"])})
    for i, (a, b) in enumerate(zip(cuts, cuts[1:])):
        openings = [o for o in ops if o["s"][0] < (a+b)/2 < o["s"][1]]
        if "mullions" in e:
            sill = openings[0]["z"][1] if openings else low
            if f"{key}_g{i}" not in cached:
                section(a, b, sill, high, mat, .03)
            for z in [low, high-.07] + e.get("transoms", []):
                if z >= sill-.01 and f"{key}_t{i}_{z:.2f}" not in cached:
                    section(a, b, z, z+.07, "steel_dark", max(width,.12))
            if openings and f"{key}_head{i}" not in cached:
                section(a, b, sill, sill+.07, "steel_dark", max(width,.12))
            continue
        zs = sorted({low, high, *(z for op in openings for z in op["z"] if low < z < high)})
        for bottom, top in zip(zs, zs[1:]):
            if any(o["z"][0] < (bottom+top)/2 < o["z"][1] for o in openings):
                continue
            section(a, b, bottom, top)
            if e.get("kind") == "clad":
                mx, my = x + u*length/2, y + v*length/2
                cx, cy = min(((-17.95,-11), (21.25,11.9)), key=lambda c: math.dist(c,(mx,my)))
                offset = math.copysign(width/2+.011, u*(my-cy)-v*(mx-cx))
                for j in range(int(a/.3), int(b/.3)+1):
                    section(max(a,.3*j), min(b,.3*j+.1), bottom, top, mat, .022, offset)
    if "mullions" in e:
        for j, t in enumerate([0, *e["mullions"], length]):
            if f"{key}_m{j}" in cached:
                continue
            z = next((o["z"][1] for o in ops if o["s"][0]+.01 < t < o["s"][1]-.01), low)
            section(max(0,t-.035), min(t+.035,length), z, high, "steel_dark", max(width,.12))


def build(root, emit):
    model = json.loads((root / "model/building.json").read_text())
    with (root / "construction/out/viewer/shell.glb").open("rb") as stream:
        stream.seek(12)
        size, _ = struct.unpack("<II", stream.read(8))
        names = {n.get("name", "") for n in json.loads(stream.read(size))["nodes"]}
    mesh = Mesh()
    for e in model["elements"]:
        key, kind = e["id"], e["type"]
        if e.get("temporary") or key in names or key+"_stringer_in" in names:
            continue
        if e.get("kind") == "lining" and any(n.startswith(key+"_") for n in names):
            continue
        if kind == "slab":
            mesh.slab(e)
        elif kind == "column":
            x, y = e["at"]
            w, d = (n/2 for n in e["size"])
            mesh.prism(e["material"], [(x-w,y-d),(x+w,y-d),(x+w,y+d),(x-w,y+d)], *e["z"])
        elif kind in ("wall", "beam", "stair_flight"):
            run(mesh, e, names)
        elif kind == "spiral_stair":
            x, y = e["center"]
            for i in range(e["risers"]):
                a, b = (math.radians(e["a0"] + j * e["step_deg"]) for j in (i,i+1))
                z = e["z"][0] + (i+1)*(e["z"][1] - e["z"][0])/e["risers"]
                ri, ro = e["r"]
                mesh.prism("oak", [(x+r*math.cos(t),y+r*math.sin(t)) for r,t in
                                   ((ri,a),(ro,a),(ro,(a+b)/2),(ro,b),(ri,b))], z-.06, z)
    mesh.flush(emit)
