"""Complete the clipped viewer export with the Gym's construction data.

Local metres, z up. Match construction/elements.py naming down to each mullion:
viewer_export.py clipped individual objects, sometimes halfway along a facade.
"""
import ast
import json
import math
from pathlib import Path
import struct
import subprocess
import tempfile

import numpy as np
import shapely as sh

from viewer.room_layout import DEN_SHELL, connector, room_item


def material(name):
    if isinstance(name, tuple):
        return name
    # Linear reflectance, roughness, metalness and shader family.
    if name == "wood_wool_charcoal":
        return (.0435, .042, .0415, .95, 0, 1)
    if name == "gym_rubber":
        return (.069, .06567, .0595, .88, 0, 14)
    if name == "turf_sled":
        return (.0916, .0793, .0516, .91, 0, 0)
    if name == "water_sheet":
        return (.93, .94, .94, .02, 0, 7)
    if name in ("granite_split", "stone_split", "slate_riven"):
        return (.054, .047, .046, .56, 0, 22)
    if name == "black_sand":
        return (.012, .012, .013, .7, 0, 2)
    if name.startswith("glass"):
        return (.69, .85, .86, .09, 0, 7)
    if name == "steel_dark":
        return (.036, .041, .045, .37, .76, 0)
    if name == "light":
        return (1., .68, .36, .25, 0, 8)
    if name == "sod":
        return (.095, .138, .032, .87, 0, 25)
    if name in ("felt_black", "impact_mat", "tile_ink", "paint_charcoal", "plaster_charcoal"):
        return (.035, .032, .029, .82, 0, 9)
    if name == "timber_clad":
        return (.038, .029, .023, .68, 0, 1)
    if "smoked" in name or name == "walnut":
        return (.165, .079, .037, .48, 0, 1)
    if name.startswith(("timber", "oak", "glulam", "clt", "ash")):
        return (.46, .273, .13, .57, 0, 1)
    if name == "stone":
        return (.075, .073, .07, .86, 0, 22)
    if name in ("stone_nero", "stone_blue"):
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
    names.difference_update(DEN_SHELL)
    mesh = Mesh()
    for e in model["elements"]:
        key, kind = e["id"], e["type"]
        # The viewer follows the ramp grade through the fork. Flat wall
        # segments from the construction stage would cross the surface drive.
        if key.startswith("FDN-ramp-wall-"):
            continue
        if e.get("temporary") or key in names or key+"_stringer_in" in names:
            continue
        if e.get("kind") == "lining" and any(n.startswith(key+"_") for n in names):
            continue
        if key == "S-E2-east":
            # The slab and the four daycare finishes share their top Z.
            # Recess concrete below the finishes, keeping the garage datum.
            floors = [f for f in model["elements"] if f["id"].startswith("IN-E2-dc") and f.get("kind") == "floor_finish"]
            x0,y0,x1,y1 = e["rect"]
            start = min(f["rect"][1] for f in floors)
            mesh.slab(dict(e, rect=[x0,y0,x1,start]))
            for f in floors:
                mesh.slab(dict(e, rect=f["rect"], z=[e["z"][0],f["z"][0]]))
        elif kind == "slab":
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
    rooms(root, model, names, emit)
    for f in model["furnishings"]:
        if f["kind"] == "den_stream" and f["id"] not in names:
            den_stream(mesh, root, f["z"], emit)
        if f["id"] not in names and f["zone"] == "deck" and not connector(f):
            furnish(mesh, f)
    mesh.flush(emit)


def furnish(mesh, f):
    """Simple seating and lights for the lower pool deck."""
    a = math.radians(f["rot_deg"])
    ux, uy = math.cos(a), math.sin(a)
    x, y = f["at"]
    z = f["z"]
    length = f.get("length", 0.)
    kind = f["kind"]
    steel = "steel_dark"

    def xy(u,v):
        return x + ux*u - uy*v, y + uy*u + ux*v

    def box(mat, u, v, bottom, w, d, h):
        mesh.prism(mat, [xy(u+i*w/2, v+j*d/2) for i,j in ((-1,-1),(1,-1),(1,1),(-1,1))],
                   z+bottom, z+bottom+h)

    def disc(mat, radius, bottom, height):
        mesh.prism(mat, [xy(radius*math.cos(t), radius*math.sin(t))
                         for t in np.arange(32)*math.tau/32], z+bottom, z+bottom+height)

    if kind in ("standing_table", "deck_table"):
        h = f.get("h", 1.08 if kind == "standing_table" else .38)
        d = f.get("d", .7)
        disc("stone" if kind == "deck_table" else "oak", d/2, h-.04, .04)
        disc(steel, .038, .025, h-.065)
        disc(steel, .24, 0, .025)
    elif kind in ("deck_sofa", "deck_chair"):
        w = length or .82
        d = min(.78,w)
        h = f.get("height", .45)
        for side in (-1,1):
            for end in (-1,1):
                box("oak", side*(w/2-.06), end*(d/2-.06), 0, .048, .048, h-.1)
            if w > .6:
                box("oak", side*(w/2-.04), 0, h, .055, d, .18)
        box("oak", 0, 0, h-.16, w, d, .06)
        count = max(1, round(w/.76))
        for i in range(count):
            u = (w-.14)*((i+.5)/count-.5)
            box("canvas", u, 0, h-.10, (w-.14)/count-.01, d, .10)
            box("canvas", u, -d/2+.05, h, (w-.14)/count-.01, .10, .37)
    elif kind == "downlight":
        disc(steel, .065, f["z_ceiling"]-z-.015, .015)
        disc("light", .055, f["z_ceiling"]-z-.017, .002)


def rod(mesh, mat, origin, a, b, radius):
    axis = np.subtract(b,a)
    axis /= np.linalg.norm(axis)
    u = np.cross(axis, (0,0,1) if abs(axis[2]) < .9 else (1,0,0))
    u /= np.linalg.norm(u)
    v = np.cross(axis,u)
    theta = np.arange(8)[:,None]*math.tau/8
    ring = np.array(origin) + radius*(np.cos(theta)*u + np.sin(theta)*v)
    p, q = ring + a, ring + b
    for i in range(len(p)):
        mesh.face(mat, [p[i-1], p[i], q[i], q[i-1]])


def den_stream(mesh, root, z, emit):
    """The den is modelled at (0,0,F3), outside the viewer export's selection.
    Read its dimensions directly without importing Blender's Python modules.
    """
    source = ast.parse((root / "construction/furniture.py").read_text())
    d = next(ast.literal_eval(n.value) for n in source.body if isinstance(n, ast.Assign)
             and any(isinstance(t, ast.Name) and t.id == "DEN" for t in n.targets))
    xs, xr, c = d["xs"], d["xr"], d["cope"]
    yn, ys, yw = d["y_n"], d["y_s"], d["y_w"]
    a, b = d["slit"]
    bottom = z + d["z_bot"]
    heights = d["courses"]
    front = xs - d["top_d"] - d["step"] * np.arange(len(heights)-1, -1, -1)
    rng = np.random.default_rng(17)

    def block(mat, x0, x1, y0, y1, z0, z1):
        mesh.prism(mat, [(x0,y0),(x1,y0),(x1,y1),(x0,y1)], z0, z1)

    south, north = z+d["zw_s"], z+d["zw_n"]
    def level(y):
        return south + (north-south)*(y-ys)/(yn-ys)

    # The glass pass reads course height and lip position from the otherwise
    # unused tint. Keep the film continuous around each rounded arris.
    low = bottom
    for k, height in enumerate(heights):
        y = yw
        high = low + height
        while y < yn-.01:
            end = y + rng.uniform(1.4, 3.2)
            if yn-end < .6:
                end = yn
            x = front[k] + rng.uniform(-.005, .005)
            block("granite_split", x, xs, y+.0025, end-.0025, low+.002, high-.002)
            y = end
        x = front[k]-.008
        back = xs if k == len(heights)-1 else front[k+1]-.008
        h = high+.005
        if h > south:
            mat = (h, x, height, .02, 0, 7)
            profile = [(back,h),(x+.008,h),(x+.003,h-.0015),(x,h-.008)]
            for (u,v),(r,t) in zip(profile,profile[1:]):
                mesh.face(mat, [(r,a,t),(u,a,v),(u,b,v),(r,b,t)])
            mesh.face(mat, [(x,b,max(low+.005,level(b))),(x,a,max(low+.005,level(a))),
                            (x,a,h-.008),(x,b,h-.008)])
        low = high
    block("felt_black", xs, d["xg"], yw, yn, low-.12, low)
    ex = front[0]
    for y in np.arange(ys, yn, 1.2):
        block("stone", xr-c, xr, y+.002, min(yn,y+1.2)-.002, bottom,z)
    block("stone", xr-c, ex, yw, ys-.096, bottom,z)
    block("stone", xr, ex, yn-.02, yn, bottom,z)
    block("black_sand", xr, ex, ys, yn, bottom, bottom+.02)
    block("light", xr+.002, xr+.010, ys+.05, yn-.05, z-.08, z-.07)
    # First course is submerged. Reach the next riser, not the toe,
    # then turn down over the weir into the recessed return.
    edge = front[1]-.008
    pool = (south,edge,0.,.02,0,7)
    mesh.face(pool, [(xr,ys,south),(edge,ys,south),(edge,yn,north),(xr,yn,north)])
    block("felt_black", xr, ex, ys-.096, ys, bottom-.10, bottom)
    block("steel_dark", xr, ex, ys, ys+.016, bottom, south-.012)
    mesh.face(pool, [(xr,ys-.012,south-.012),(ex,ys-.012,south-.012),(ex,ys,south),(xr,ys,south)])
    mesh.face(pool, [(xr,ys-.055,bottom),(ex,ys-.055,bottom),(ex,ys-.012,south-.012),(xr,ys-.012,south-.012)])

    # Match construction/furniture.py's 320 pebbles/m² using four instanced
    # ellipsoids. Bake the flattening into the normals as well as the vertices.
    count = int((ex-xr)*(yn-ys)*320)
    r = .015 + .06*rng.random(count)**1.8
    pos = np.column_stack((rng.uniform(xr+.02, ex-.01, count),
                           rng.uniform(ys+.02, yn-.02, count), bottom+.02+r*.3))
    yaw = rng.uniform(0, math.tau, count)
    which = rng.integers(0, 4, count)
    for j, value in enumerate((.022,.042,.014,.060)):
        shape = np.array([1.02+j*.15,1,.42+j*.05])
        angles = np.arange(8)*math.tau/8
        ring = np.column_stack((np.cos(angles), np.sin(angles), np.zeros(8)))
        points = np.vstack((ring, ring*.76+[0,0,.65], [0,0,1], [0,0,-1]))
        normal = points/shape
        normal /= np.linalg.norm(normal, axis=1, keepdims=True)
        vertices = np.column_stack((points*shape, normal, np.tile([value,value*.95,value*.93,.28,0,2],(18,1))))
        idx = []
        for i in range(8):
            k = (i+1)%8
            idx.extend((i,k,k+8, i,k+8,i+8, i+8,k+8,16, k,i,17))
        mask = which == j
        transforms = np.tile(np.eye(4,dtype=np.float32),(mask.sum(),1,1))
        cs, sn = r[mask]*np.cos(yaw[mask]), r[mask]*np.sin(yaw[mask])
        transforms[:,0,0], transforms[:,1,1] = cs, cs
        transforms[:,1,0], transforms[:,0,1] = sn, -sn
        transforms[:,2,2] = r[mask]
        transforms[:,:3,3] = pos[mask]
        emit(vertices.astype(np.float32), np.array(idx,np.uint32), transforms)


# Linear albedo, roughness, metalness and viewer material family.
ROOM_MATERIALS = {
    "oak": "oak", "walnut": "walnut", "glass": "glass", "stone": "stone_light",
    "bronze": "steel_dark", "steel": "steel_dark", "frame": "steel_dark",
    "rubber": "impact_mat", "felt": "felt_black", "granite_raw": "granite_split",
    "granite_tiled": "stone", "granite_split_dark": "stone_split",
    "granite_honed_dark": (.062,.058,.051,.28,0,2),
    "brass": (.55,.31,.1,.26,.88,0), "brushed": (.43,.44,.42,.28,.9,0),
    "polished_steel": (.77,.8,.81,.11,.97,0),
    "ceramic": (.76,.73,.64,.18,0,0), "pad": "canvas",
    "boucle": (.55,.47,.36,.89,0,33), "sheepskin": (.68,.59,.45,.94,0,33),
    "leather": (.29,.092,.034,.44,0,33), "rug": (.32,.27,.21,.97,0,33),
    "linen": (1.9,1.37,.72,.6,0,8), "opal": (4.,3.4,2.5,.4,0,8),
    "tealight": (7.,3.5,.96,.6,0,8), "burnt_text": (.024,.012,.007,.82,0,0),
    "exit_green": (.02,.7,.27,.5,0,8), "exit_white": (3.,3.,3.,.5,0,8),
    "lift_cab_opal": "light", "lift_shaft_line": "light", "lift_display": "light",
    "sign_green": (.04,.4,.18,.5,0,0), "sign_red": (.55,.05,.04,.5,0,0),
    "sign_white": "canvas", "lacquer_glacier": (.33,.52,.55,.22,0,0),
    "lacquer_fjord": (.07,.15,.26,.22,0,0), "lacquer_mist": (.62,.72,.72,.25,0,0),
    "tar": (.052,.038,.029,.74,0,56), "sod": "sod", "log": (.21,.122,.061,.89,0,54),
    "ash": (.08,.075,.07,.94,0,53), "granite": (.30,.29,.27,.82,0,22),
    "sand": (.415,.31,.18,.94,0,53), "bark": (.16,.10,.06,.95,0,54),
    "trike": (.30,.203,.113,.89,0,53), "rope": (.45,.36,.24,.88,0,33),
    "polycarbonate": (.79,.89,.91,.13,0,7), "mirror": (.92,.92,.9,.02,1,18),
    "rail_led": (3.,2.34,1.56,.5,0,8),
    "line_white": (.78,.74,.64,.48,0,52), "led_free": (3.,2.45,1.75,.5,0,8),
    "star": (9.,7.6,5.9,.5,0,8),
    "painting": (1.,1.,1.,.58,0,32),
    "glass_lowiron_ar": (.94,.98,.99,.055,0,7), "glass_satin_s": (.77,.8,.76,.59,0,7),
    "glass_amber": (.25,.09,.026,.21,0,0), "sensor_glass": (.009,.013,.016,.1,.35,0),
    "water_running": "water_sheet", "water_fall2": (.93,.94,.94,.018,0,7),
    "leaf_green": (.071,.154,.042,.49,0,61),
    "granite_honed": (.12,.116,.105,.31,0,2), "hewn_granite": "stone_split",
    "stone_earth": (.24,.195,.164,.71,0,2), "tile_chalk": (.55,.50,.43,.55,0,2),
    "riven_slate_v2": "slate_riven", "slate_riven_wf": "slate_riven",
    "slate_honed_dark2": (.046,.049,.052,.31,0,2), "pebble_wet2": (.070,.061,.052,.21,0,2),
    "painted_gypsum_box": "plaster", "plaster_warm": "plaster", "planter_soil": "black_sand",
    "bag_canvas": (.13,.11,.082,.89,0,33), "cotton": (.65,.63,.58,.91,0,33),
    "leather_cognac": (.19,.067,.022,.42,0,33), "locker_wool": (.17,.155,.13,.94,0,33),
    "canvas_oat": (.52,.44,.33,.85,0,33), "towel_oat": (.56,.48,.37,.96,0,33),
    "towel_white": (.76,.74,.69,.95,0,33), "wool_oat_seat": (.45,.39,.30,.95,0,33),
    "robe_terry": (.63,.60,.53,.97,0,33), "robe_band": (.19,.18,.155,.83,0,33),
    "shirt_merino": (.09,.108,.13,.93,0,33), "shoe_knit": (.2,.21,.18,.84,0,33),
    "bottle_0": (.5,.42,.3,.3,0,0), "bottle_1": (.85,.83,.78,.3,0,0),
    "paper_white": "canvas", "dryer_matte": "steel_dark", "birch_bark": "oak", "birch_end": "oak",
    "robot_face": "steel_dark", "robot_eye": (.23,.55,.64,.45,0,8),
    "uvc_glow": (.038,.032,.067,.5,0,8), "led_busy": (1.6,.09,.04,.5,0,8),
    "led_green": (.06,1.1,.24,.5,0,8), "opal_cool": (1.63,1.59,1.52,.4,0,8),
    "opal_oculus": (1.3,1.16,.91,.5,0,8), "opal_warm_floor": "light", "halo_warm": "light",
    "plinth_glow": (2.5,1.8,1.05,.5,0,8), "locker_led": (3.,2.22,1.38,.5,0,8),
    "counter_glow": (2.,1.48,.92,.5,0,8), "warm_glow": "light", "niche_glow": "light",
}


def garden_sod(emit, v, ix, transforms):
    """Seat short tussocks on the upward roof triangles of each garden hut."""
    from viewer.site import grasses
    rng = np.random.default_rng(3177)
    a,b,c = v[ix,:3].transpose(1,0,2)
    area = np.cross(b-a,c-a)[:,2]*.5
    triangles = np.repeat(np.arange(len(area)),np.rint(np.maximum(0,area)*125).astype(int))
    u,w = rng.random((2,len(triangles),1))
    t = np.sqrt(u)
    roots = (1-t)*a[triangles]+t*((1-w)*b[triangles]+w*c[triangles])
    for m in np.asarray(transforms):
        world = roots@m[:3,:3].T+m[:3,3]-[0,0,.009]
        scale = rng.uniform(.15,.46,(len(world),1))
        grasses(emit,rng,world,scale,[.115,.14,.041],.009)


def rooms(root, model, names, emit):
    """Reuse the original construction recipes once per architecture cache rebuild."""
    from PIL import Image
    items = {f["id"]: f for f in model["furnishings"]
             if room_item(f) and (connector(f) or f["id"] not in names)}
    if not items:
        return
    mirrors = []
    canvases = [f for f in items.values() if f["kind"] == "canvas_art"]
    image = Image.new("RGBA", (1024,2048))
    for row, canvas in enumerate(canvases):
        with Image.open(root / "docs/art" / Path(canvas["image"]).name) as art:
            image.paste(art.resize((1024,512),Image.Resampling.LANCZOS),(0,512*row))
    # Same +Y-facing local frame as construction.furniture.canvas_art.
    with tempfile.TemporaryDirectory() as tmp:
        archive = Path(tmp) / "rooms.npz"
        subprocess.run(["blender", "--background", "--factory-startup", "-t", "2",
                        "--python-exit-code", "1", "--python", str(root / "viewer/interiors.py"),
                        "--", str(archive)], check=True)
        with np.load(archive) as data:
            for proto in json.loads(str(data["manifest"])):
                transforms = []
                for key in proto["ids"]:
                    if key not in items:
                        continue
                    f = items.pop(key)
                    a = math.radians(f["rot_deg"])
                    c, s = math.cos(a), math.sin(a)
                    x, y = f["at"]
                    matrix = np.array([[c,-s,0,x],[s,c,0,y],[0,0,1,f["z"]],[0,0,0,1]])
                    # The two decks and the crossing share a 120 mm rise.
                    # Keep runners, furniture feet and flush glass on grade.
                    if f["zone"] in ("deck","bridge") and f["kind"] in (
                        "glass_floor","bridge_bench","deck_table","deck_sofa",
                        "deck_chair","standing_table","blanket_basket","table_setting","floor_strip"
                    ):
                        pitch = math.atan2(.12,18.45)
                        u,v = math.cos(pitch),math.sin(pitch)
                        matrix[:3,:3] = np.array([[u,0,-v],[0,1,0],[v,0,u]]) @ matrix[:3,:3]
                    transforms.append(matrix)
                if not transforms:
                    continue
                for a,b,n in proto.get("mirrors",[]):
                    for matrix in transforms:
                        m = np.array(matrix)[:3,:]
                        mirrors.append([(m @ [*q,w]).tolist() for q,w in ((a,1),(b,1),(n,0))])
                groups = {}
                for tag, name in proto["meshes"]:
                    v, ix = data[tag+"v"], data[tag+"i"]
                    if name.startswith("stained2_"):
                        _, colour, rank = name.split("_")
                        rgb = json.loads(str(data["drum_glass"]))[colour]
                        gain = (1., .72, .5)[int(rank)] * (.55-.12*int(rank))
                        values = (*(c*gain for c in rgb),.2,0,8)
                    elif name.startswith(("felt_", "lino_")) and name != "felt_black":
                        rgb = json.loads(str(data["palette"]))[name.split("_")[1]]
                        values = (*(c*.85 for c in rgb),.95,0,33) if name.startswith("felt_") else (*rgb,.45,0,52)
                    else:
                        values = material(ROOM_MATERIALS[name])
                    if name == "sod":
                        garden_sod(emit,v,ix,transforms)
                    if name == "oak" and (connector(f) or f["zone"] in ("daycare","garden")):
                        values = (.39,.238,.122,.54,0,55)
                    vertices = np.empty((len(v),12), np.float32)
                    vertices[:,:6] = v
                    vertices[:,6:] = values
                    if proto["kind"] == "fossen" and name == "slate_honed_dark2":
                        vertices[:,6:] = (.092,.087,.08,.32,0,59)
                    if proto["kind"] == "shower_cell" and name == "tile_chalk":
                        vertices[:,6:] = (.56,.503,.43,.39,0,60)
                    if proto["kind"] == "vanity" and name == "stone":
                        vertices[:,6:] = (.37,.34,.29,.32,0,58)
                    if name == "leaf_green":
                        h = np.clip((v[:,2]-.42)*3.1,0,1)
                        vertices[:,6:9] *= (.44+1.14*h[:,None])
                    if name == "sheepskin" and proto["kind"]=="bridge_bench":
                        vertices[:,6:9] *= (.73+.44*np.clip((v[:,2:3]-.478)*68.,0,1))
                        vertices[:,11] = 62
                    if name == "glass" and proto["kind"]=="speed_gates":
                        # Faces of the open wings run along local Y. A ray
                        # along the edge travels farther in the laminate.
                        face = np.where(v[:,1] < -.01, v[:,3], v[:,4])
                        vertices[:,10] = 1. + (1.-np.abs(face))
                    if name == "steel" and connector(f):
                        vertices[:,6:] = (.063,.067,.071,.33,.56,0)
                    if tag+"seed" in data:
                        vertices[:,6:] = (.51,.327,.191,.48,0,57)
                        vertices[:,10] = data[tag+"seed"]
                    if proto["kind"] == "kilden" and name in ("riven_slate_v2","slate_riven_wf","hewn_granite"):
                        vertices[:,6:] = (.37,.337,.29,.68,0,58)
                    if proto["kind"] == "foam_fortress" and name == "pad":
                        # Keep the receiver visible but out of the support depth map.
                        vertices[:,6:] = (.48,.43,.345,.95,0,33)
                        emit(vertices, ix, transforms, batch_kind=33)
                        continue
                    if tag+"ao" in data:
                        vertices[:,6:9] *= data[tag+"ao"][:,None]
                    if name == "painting":
                        canvas = f
                        row = canvases.index(canvas)
                        vertices[:,9] = .5-v[:,0]/canvas["width"]
                        vertices[:,10] = (row+np.clip(1-(v[:,2]-canvas.get("z0",1.45))/canvas["height"],.002,.998))/4
                    groups.setdefault(values[-1] == 7, []).append((vertices, ix))
                # Rugs receive contact shadows. Lights must not occlude their own emitters.
                support = proto["kind"] not in ("rug", "rug_round", "glass_lift", "downlight",
                                                "ring_pendant", "gallery_spot", "wall_light", "floor_lamp",
                                                "floor_track", "trike_loop", "swing_frame", "hopscotch", "star_ceiling", "cell_light",
                                                "glass_floor", "floor_strip", "floor_grazer", "uvc_plate",
                                                "floor_drain", "duckboard", "linear_light", "oculus", "slat_canopy")
                for glass, parts in groups.items():
                    first = 0
                    for v, ix in parts:
                        ix += first
                        first += len(v)
                    emit(np.concatenate([v for v,_ in parts]), np.concatenate([i for _,i in parts]),
                         transforms, batch_kind=7 if glass else (32 if support else 33))
    if items:
        raise ValueError(f"Unbuilt room fixtures: {list(items)}")
    art = root / "construction/out/live/reception.rgba"
    temp = art.with_suffix(".tmp")
    with temp.open("wb") as out:
        for level in range(11):
            size = (1024 >> level, 2048 >> level)
            out.write(image.resize(size, Image.Resampling.LANCZOS).tobytes())
    temp.replace(art)
    temp.write_text(json.dumps(mirrors))
    temp.replace(art.with_name("door_mirrors.json"))
