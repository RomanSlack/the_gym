"""Prepare the Gym's generated geometry for the STW viewer, with cached procedural furnishings."""
import ast
from collections import defaultdict
import json
from pathlib import Path
import sys
import struct
import subprocess


import numpy as np
from scipy.spatial.transform import Rotation
from pyproj import Transformer, Geod

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from tools import viewer_manifest
from viewer import shell, site, lights, room_layout

OUT = ROOT / "construction/out/live"
SOURCE = ROOT / "construction/out/viewer"


def material(mat):
    name = mat.get("name", "").lower()
    p = mat.get("pbrMetallicRoughness", {})
    rgb = p.get("baseColorFactor", [1, 1, 1])[:3]
    metal = p.get("metallicFactor", 1.)
    rough = p.get("roughnessFactor", .62)
    kind = 0
    if "emissiveFactor" in mat:
        strength = mat.get("extensions", {}).get("KHR_materials_emissive_strength", {}).get("emissiveStrength", 1.)
        rgb = np.multiply(mat["emissiveFactor"], strength)
        kind = 8
    elif name.endswith("platform_rubber"):
        kind = 19
    elif name.endswith("platform_wood"):
        kind = 20 if name.startswith("titan-") else 21
    elif name in ("mirror", "mirror_wall"):
        kind = 18
    elif name in ("arch_glass", "arch_glass_obscured", "glass_lowiron_ar", "arch_acrylic", "glass_privacy"):
        kind = 7
    elif any(x in name for x in ("wood", "oak", "spruce", "timber", "walnut", "birch", "decking", "clt_", "kebony")):
        kind = 1
        if "oak" in name and rgb[0] > .75:
            rgb = np.multiply(rgb,[.53,.43,.33])
    elif name in ("granite_plinth", "hewn_granite", "slate_riven_wall", "slate_riven_wf", "riven_slate_v2"):
        kind = 22
    elif any(x in name for x in ("granite", "slate", "concrete", "stone", "precast", "plaster")):
        kind = 2
    elif name == "sod":
        kind = 25
    elif name == "preserved_moss":
        rgb, kind = [.085, .115, .037], 6
    elif name == "gym_rubber":
        kind, rough = 14, .88
    elif "rubber" in name or "pad" in name:
        kind = 9
    return [*rgb, rough, metal, kind]


def relocate_bars(v, indices):
    """The cached PWR Play assembly predates the E,N -> F,N station move.

    Compare the two identical core faces. Move only the extra geometry in
    front of E, including the placard, keeping both cores' feet and posts.
    """
    from scipy.spatial import cKDTree
    spacing = 3.273
    north = v[:, 1] >= 2 * spacing + .398 - .00001
    e = np.flatnonzero(north & (abs(v[:, 0]) < .43))
    f = np.flatnonzero(north & (abs(v[:, 0] - spacing) < .43))
    delta = np.zeros(12)
    delta[0] = spacing
    distance, _ = cKDTree(v[f]).query(v[e] + delta)
    bars = e[distance > .001]
    selected = np.zeros(len(v), dtype=bool)
    selected[bars] = True
    mask = selected[indices.reshape(-1, 3)]
    if len(bars) != 1456 or mask.all(1).sum() != 2790 or mask.any(1).sum() != 2790:
        raise ValueError("Unknown maze mesh. Refresh eq_maze-den in viewer_export.")
    v[bars, 0] += spacing


def prototype(path, emit, move_bars=False, finish=None):
    """The local export uses tightly packed float attributes and indexed triangles."""
    with path.open("rb") as f:
        magic, version, _, length, tag = struct.unpack("<4sIIII", f.read(20))
        if (magic, version, tag) != (b"glTF", 2, 0x4e4f534a):
            raise ValueError(path)
        g = json.loads(f.read(length))
        length, tag = struct.unpack("<II", f.read(8))
        data = f.read(length)

    def array(i):
        a = g["accessors"][i]
        view = g["bufferViews"][a["bufferView"]]
        dtype = {5126: "<f4", 5123: "<u2", 5125: "<u4", 5121: "u1"}[a["componentType"]]
        width = {"SCALAR": 1, "VEC3": 3}[a["type"]]
        offset = view.get("byteOffset", 0) + a.get("byteOffset", 0)
        if "byteStride" in view and view["byteStride"] != width * np.dtype(dtype).itemsize:
            raise ValueError(f"Unexpected interleaved export in {path}")
        return np.frombuffer(data, dtype, a["count"] * width, offset).reshape(-1, width)

    groups = defaultdict(list)
    mats = [finish(m["name"],material(m)) if finish else material(m) for m in g["materials"]]
    # The frozen shell predates an insertion into the numbered furniture
    # list. Match top-level instances in glTF Y-up coordinates by location.
    replaced = set()
    if path.name == "shell.glb":
        plan = json.loads((ROOT/"model/building.json").read_text())
        replaced = room_layout.shell_replacements(plan["furnishings"])
    def visit(i, parent):
        node = g["nodes"][i]
        if replaced and room_layout.replaced(node, replaced):
            return
        m = np.eye(4)
        if "rotation" in node:
            m[:3,:3] = Rotation.from_quat(node["rotation"]).as_matrix()
        m[:3,:3] *= node.get("scale", 1.)
        m[:3,3] = node.get("translation", 0.)
        m = parent @ m
        for child in node.get("children", []):
            visit(child, m)
        if "mesh" not in node:
            return
        for prim in g["meshes"][node["mesh"]]["primitives"]:
            attr = prim["attributes"]
            pos = array(attr["POSITION"])
            vert = np.empty((len(pos), 12), np.float32)
            vert[:,:3] = pos @ m[:3,:3].T + m[:3,3]
            vert[:,3:6] = array(attr["NORMAL"]) @ np.linalg.inv(m[:3,:3])
            mat = mats[prim["material"]]
            vert[:,6:] = mat
            # Cull building cells independently, preserve each equipment prototype as a batch.
            cell = tuple(np.floor(vert[:,:3].mean(axis=0) / [9., 9., 4.91])) if path.name == "shell.glb" else ()
            groups[(mat[-1] == 7, cell)].append((vert, array(prim["indices"]).ravel().astype(np.uint32)))

    # Undo the Blender export's glTF Y-up conversion exactly once.
    for i in g["scenes"][g.get("scene", 0)]["nodes"]:
        visit(i, np.array([[1,0,0,0],[0,0,-1,0],[0,1,0,0],[0,0,0,1]]))
    for parts in groups.values():
        offset = 0
        for vert, ix in parts:
            ix += offset
            offset += len(vert)
        vertices = np.concatenate([v for v,_ in parts])
        indices = np.concatenate([i for _,i in parts])
        if move_bars:
            relocate_bars(vertices, indices)
        if path.parent.name == "eq":
            # Preview boxes share corner normals across perpendicular faces.
            # Split the affected triangles so planar tops stay planar.
            tri = indices.reshape(-1,3)
            pos = vertices[tri,:3]
            face = np.cross(pos[:,1]-pos[:,0],pos[:,2]-pos[:,0])
            area = np.linalg.norm(face,axis=1)
            face /= np.maximum(area[:,None],1.e-10)
            alignment = (vertices[tri,3:6]*face[:,None,:]).sum(axis=2)
            fix = (area>1.e-5) & (abs(alignment-.57735)<.001).all(axis=1)
            if "platform" in path.name:
                fix |= (area>1.e-6) & (face[:,2]>.99999)
            if fix.any():
                split = vertices[tri[fix]].copy()
                split[:,:,3:6] = face[fix,None,:]
                tri[fix] = len(vertices)+np.arange(split.shape[0]*3).reshape(-1,3)
                vertices = np.concatenate([vertices,split.reshape(-1,12)])
        emit(vertices, indices, None)


def bake(filename, inputs, generate):
    path = OUT / filename
    outputs = [path]
    if filename == "architecture.bin":
        outputs.extend((OUT/"reception.rgba", OUT/"door_mirrors.json"))
    if all(x.exists() for x in outputs) and path.stat().st_mtime_ns > max(i.stat().st_mtime_ns for i in [*inputs, Path(__file__)]):
        return
    temp = path.with_suffix(".tmp")
    with temp.open("wb") as f:
        f.write(b"GYM1")
        def emit(vert, ix, transforms, batch_kind=None):
            v = np.ascontiguousarray(vert, dtype="<f4")
            indices = np.ascontiguousarray(ix, dtype="<u4").reshape(-1)
            matrices = np.asarray(np.eye(4) if transforms is None else transforms, dtype="<f4").reshape(-1, 4, 4)
            if not len(matrices) or not len(indices):
                return
            if v.shape[1] != 12 or indices.max() >= len(v) or len(indices) % 3:
                raise ValueError(f"Bad triangles in {path}")
            if not (np.isfinite(v).all() and np.isfinite(matrices).all()):
                raise ValueError(f"Non-finite data in {path}")
            kind = batch_kind or (11 if np.any(v[:,11]==11) else int(v[0,11]))
            if any(np.any(v[:,11] == k) and not np.all(v[:,11] == k) for k in (4,7)):
                raise ValueError(f"Split water and glass batches in {path}")
            bounds = np.r_[v[:,:3].min(axis=0), v[:,:3].max(axis=0)]
            if kind in (23,24,26):
                bounds += [-.12,-.12,0,.12,.12,0]
            if kind == 13:
                bounds += [-7.,-7.,-.1,7.,7.,1.4]
            f.write(struct.pack("<4I6f",len(v),len(indices),len(matrices),kind,*bounds))
            v.tofile(f)
            indices.tofile(f)
            matrices.transpose(0,2,1).copy().tofile(f)
        generate(emit)
    temp.replace(path)


def solid_screens(elements):
    """Concrete basement walls and slab sections, with every opening kept clear."""
    for e in elements:
        # S-F1-link rises 120 mm over a 300 mm slab. Its nominal
        # midplane stays in concrete across the full span, except at
        # the cast openings for the walk-on glazing.
        if e["id"] in ("S-F1-west","S-F1-link","S-F2-west","S-RF-west","S-RF-east","S-RF-link",
                       "S-SA-roof","S-WA-roof","S-E1-east"):
            holes = []
            for hole in e.get("holes",[]):
                if "circle" in hole:
                    x,y,r = hole["circle"]
                    holes.append([x-r,y-r,x+r,y+r])
                else:
                    points = np.array(hole["rect"]).reshape(-1,2)
                    holes.append([*points.min(0),*points.max(0)])
            yield [2,sum(e["z"])/2,e["rect"],holes]
        elif e["id"].startswith("P-F1-") and e.get("material") == "timber_stud":
            x,y = e["from"]
            u,v = e["to"]
            if x != u and y != v:
                continue
            axis = int(y==v)
            a,b = (y,v) if axis==0 else (x,u)
            holes = []
            for o in e.get("openings",[]):
                left,right = sorted(a+np.sign(b-a)*s for s in o["s"])
                holes.append([left,o["z"][0],right,o["z"][1]])
            yield [axis,(x,y)[axis],[min(a,b),e["z"][0],max(a,b),e["z"][1]],holes]
        elif e["id"] in ("W-west-A","W-west-C","W-west-N","W-west-S","SA-S",
                         "CS-W1-W","CS-W2-W","FDN-garden-wall-W","W-east-W","W-east-E2"):
            x,y = e["from"]
            u,v = e["to"]
            axis = 0 if x==u else 1
            a,b = (y,v) if axis==0 else (x,u)
            assert a<b and (x,y)[axis]==(u,v)[axis]
            holes = [[a+o["s"][0],o["z"][0],a+o["s"][1],o["z"][1]] for o in e.get("openings",[])]
            yield [axis,(x,y)[axis],[a,e["z"][0],b,e["z"][1]],holes]


def trail_run(features):
    """One minute at 5 min/km, across the gorge and north past Kulpen."""
    from scipy.ndimage import gaussian_filter1d
    ground = np.load(ROOT/"construction/out/finished_1m.npy",mmap_mode="r")
    routes,bridges = site.paths(features,ground)
    path = np.vstack([bridges[1][:-1],routes[0][0]])
    distance = np.r_[0.,np.cumsum(np.linalg.norm(np.diff(path,axis=0),axis=1))]
    # Carry extra samples through the filters so the camera never brakes
    # at the ends. Look into bends while keeping the eye on the tread.
    s = 14.+np.arange(-120,3600+360)/18.
    line = np.stack([np.interp(s,distance,c) for c in path.T],axis=1)
    eye = gaussian_filter1d(line,12,axis=0)[120:3720]
    eye[:,2] += 1.63
    aim = gaussian_filter1d(line,36,axis=0)[252:3852]
    aim[:,2] += .47
    return [[a,b,22] for a,b in zip(eye.round(5).tolist(),aim.round(5).tolist())]


def scene_info():
    model = json.loads((ROOT / "model/building.json").read_text())
    geo = model["site"]["georef"]
    x,y = geo["origin_utm"]
    project = Transformer.from_crs(geo["epsg"], 4326, always_xy=True)
    lon,lat = project.transform(x,y)
    ang = np.deg2rad(geo["rotation_deg"])
    along_x = project.transform(x+np.cos(ang), y+np.sin(ang))
    azimuth,_,_ = Geod(ellps="WGS84").inv(lon, lat, *along_x)
    # Read the camera literals without importing bpy or running scene.py.
    module = ast.parse((ROOT/"construction/scene.py").read_text())
    cameras = next(n.value for n in module.body if isinstance(n, ast.Assign)
                   and any(getattr(t, "id", "") == "CAMS" for t in n.targets))
    shots = {name:cam for name,cam in ast.literal_eval(cameras).items() if isinstance(cam[2], (int,float))}
    shots["walk_plan"] = [[-30.,53.9,9.],[-30.,54.,-.15],36]
    shots["walk_high"] = [[-30.,53.9,25.],[-30.,54.,-.15],36]
    shots["walk_above"] = [[-26.5,45.,7.5],[-30.,54.,-.17],42]
    shots["walk_detail"] = [[-30.1,53.95,1.25],[-30.,54.15,-.15],36]
    shots["run_return"] = [[-39.6,96.,1.9],[-39.,108.,.83],30]
    shots["run_deck"] = [[-5.,33.,1.52],[8.,33.,.96],30]
    shots["run_west"] = [[-22.1,53.,1.54],[-21.9,65.,.55],29]
    shots["run_gravel"] = [[-22.,62.,.83],[-22.3,64.25,.21],36]
    shots["run_east"] = [[71.5,73.6,8.87],[58.,74.,7.58],30]
    shots["run_north"] = [[-155.2,675.4,7.91],[-149.,704.,6.3],32]
    shots["run_forest"] = [[-45.,126.5,3.2],[-61.,143.,2.65],31]
    shots["run_crossing"] = [[-8.,25.,12.],[0.,34.,-.15],26]
    shots["run_fork"] = [[-25.,76.,9.],[-29.,85.,0.],26]
    shots["run_link"] = [[-33.7,22.,1.56],[-39.,11.,.5],29]
    shots["sauna_stone"] = [[-30.,54.,.66],[-29.7,56.6,-.22],37]
    shots["west_annex"] = [[-44.,-28.,1.67],[-35.,-22.8,1.12],30]
    shots["west_lawn"] = [[-48.,-17.,4.7],[-35.,-18.,.7],28]
    shots["west_apron"] = [[-36.,-29.5,1.76],[-32.5,-25.5,.71],26]
    shots["grade_west"] = [[-37.,9.7,2.45],[-29.6,8.3,-.35],25]
    shots["grade_south"] = [[-39.,-40.,3.1],[-31.,-33.,-1.2],23]
    shots["grade_north"] = [[-34.,22.,3.3],[-26.5,14.,-.32],24]
    shots["grade_east"] = [[39.,-14.,3.6],[30.,-6.,-.23],26]
    shots["lk_m_rinse"] = [[-25.34,-8.10,1.52],[-25.12,-9.16,1.4],15]
    shots["lk_m_bucket"] = [[-27.97,-7.33,1.68],[-27.3,-8.62,2.14],24]
    shots["lk_m_trough"] = [[-24.75,-2.58,1.12],[-24.05,-4.02,.88],25]
    shots["lk_m_screen"] = [[-23.23,-5.25,1.62],[-22.89,-8.65,1.24],23]
    shots["lk_m_vanity"] = [[-20.69,-6.05,1.49],[-20.21,-4.27,1.16],25]
    shots["br_reader"] = [[13.55,.49,1.49],[12.58,.216,1.04],26]
    shots["br_fleece"] = [[2.83,4.96,1.26],[3.74,5.78,.5],29]
    shots["lk_m_onsen"] = [[-24.08,-5.75,1.28],[-24.34,-4.27,.94],22]
    shots["lk_m_hinge"] = [[-20.30,-1.15,1.54],[-19.72,.0,1.37],29]
    shots["lk_m_millwork"] = [[-20.5,-.65,1.3],[-20.48,.84,1.48],32]
    shots["gal_basin"] = [[-10.78,-1.88,1.66],[-11.78,-1.35,1.08],26]
    shots["br_bench"] = [[5.6,4.35,1.22],[2.45,5.92,.84],25]
    shots["br_arrival"] = [[7.1,-2.,1.57],[-11.5,-1.35,2.07],25]
    shots["garden_floor"] = [[25.8,35.2,-4.58],[34.,43.,-4.25],22]
    shots["garden_corner"] = [[30.,44.,-.5],[32.,33.3,-2.25],24]
    shots["garden_glass"] = [[27.,44.,-4.48],[25.5,33.3,-3.1],26]
    shots["garden_sill"] = [[23.5,36.5,-4.55],[28.,33.3,-4.62],27]
    shots["garden_wall"] = [[31.,39.,-3.],[18.,42.,-1.3],26]
    shots["garden_high"] = [[23.,62.,18.],[29.,37.,-1.],27]
    shots["grade_terraces"] = [[42.,48.,12.],[27.,37.,-2.],23]
    shots["forest_floor"] = [[-62.,-40.,2.39],[-55.,-35.,1.98],29]
    shots["roof_meadow"] = [[-8.,-28.,7.03],[-14.,-14.,6.55],32]
    # Hold pitch, target and lens to compare planting at successive scales.
    for distance in (12,24,48,72,96,144):
        shots[f"sod_{distance}"] = [[-12.,-10.-.94*distance,6.4+.342*distance],
                                   [-12.,-10.,6.4],36]
    shots["roof_light"] = [[-25.8,-21.,9.75],[-30.5,-15.,6.1],34]
    shots["roof_stair"] = [[-30.35,-10.,4.2],[-30.35,-13.,6.7],19]
    shots["roof_plan"] = [[-17.,-10.1,52.],[-17.,-10.,6.4],42]
    shots["roof_canopy"] = [[-17.,-10.1,23.],[-17.,-10.,6.4],42]
    shots["roof_edge"] = [[-3.,-20.,7.84],[-6.,-8.,6.45],28]
    shots["gym_tiles"] = [[-23.85,-21.9,-3.6],[-25.5,-22.8,-4.87],21]
    shots["gym_impact"] = [[-24.4,2,-3.45],[-27,2.4,-4.9],20]
    shots["gym_half"] = [[-25.95,-6.33,-3.4],[-24.4,-4.9,-4.9],19]
    shots["gym_river_glass"] = [[-8.7,-15,-3.25],[-6.45,-21,-3.45],23]
    shots["gym_acrylic"] = [[-8.35,3,-8.13],[-6.45,-1.7,-8.21],25]
    shots["gym_den_mirror"] = [[-24.5,-24,-8.16],[-20.66,-25,-8.58],19]
    shots["gym_west_mirror"] = [[-24.5,-23,-8.16],[-29.2,-20,-8.55],20]
    shots["gym_racks_mirror"] = [[-25.5,-23,-3.26],[-22.46,-20,-3.55],19]
    shots["dc_wool"] = [[24.,25.65,1.04],[25.35,27.,.29],32]
    shots["dc_steps"] = [[22.15,26.1,.72],[24.6,27.75,.35],27]
    shots["dc_wheels"] = [[27.15,24.25,-5.28],[27.3,21.7,-5.58],16]
    shots["dc_prams"] = [[30.05,35.8,-4.85],[32.45,37.,-5.41],19]
    shots["dc_ramp"] = [[27.3,25.45,.85],[28.95,24.4,.52],24]
    shots["dc_fort"] = [[23.6,32.6,-4.85],[21.65,29.8,-5.58],21]
    shots["dc_reading"] = [[16.2,30.3,1.32],[20.8,25.4,1.15],23]
    shots["dc_table"] = [[20.,30.9,1.05],[15.,28.,.72],25]
    shots["dc_active"] = [[27.6,31.9,-4.68],[20.5,25.5,-4.28],20]
    shots["dc_barre"] = [[18.,30.2,-4.93],[16.95,33.,-5.11],28]
    shots["dc_terrace"] = [[31.8,45.,-2.5],[26.4,39.,-5.1],20]
    shots["dc_lawn"] = [[29.4,36.9,-4.98],[27.4,42.,-5.18],21]
    shots["dc_court"] = [[24.,49.3,1.7],[28.4,38.4,-4.7],23]
    panels = []
    for wall in model["elements"]:
        if wall["type"] != "wall" or wall.get("material") not in ("glass","acrylic","mirror"):
            continue
        a, b = wall["from"], wall["to"]
        if a[0] != b[0] and a[1] != b[1]:
            continue
        normal = wall.get("face_normal", [0,0]) if wall["material"] == "mirror" else [0,0]
        # The infill below each clerestory is a separate sliding wall.
        # An open stack at the jambs must not win the full-span capture.
        sill = wall["z"][0]
        if wall["id"] in ("EN-G-link-S-0", "EN-G-link-N-0"):
            sill = wall["transoms"][0]
        panels.append([[*a,sill], [*b,wall["z"][1]], [*normal,0]])
    # dance_mirror() sets the face 29 mm from the local back plane.
    for f in model["furnishings"]:
        if f["kind"]=="slide_wall" and f.get("state","closed")=="closed":
            x,y = f["at"]
            end = x+f["length"]*np.cos(np.radians(f["rot_deg"]))
            bottom = f["z"]+min(f["rise"],0)
            panels.append([[min(x,end),y,bottom], [max(x,end),y,f["z"]+f["head"]], [0,0,0]])
            continue
        if f["zone"] == "daycare" and f["kind"] == "dance_mirror":
            offset, width, bottom, height = .029, f["length"], .15, f.get("h",1.3)
        elif room_layout.connector(f) and f["kind"] == "grooming_bar":
            offset, width, bottom, height = .045, f["length"]-.06, .98, 1.14
        elif room_layout.connector(f) and f["kind"] == "vanity":
            offset, width, bottom, height = .028, f["length"]-.02, f.get("top",.86)+.27, 1.
        elif room_layout.connector(f) and f["kind"] == "wash_place":
            offset, width, bottom, height = .026, .36, .94, .42
        else:
            continue
        angle = np.radians(f["rot_deg"])
        axis = np.round([np.cos(angle),np.sin(angle)],8)
        normal = np.array([-axis[1],axis[0]])
        center = f["at"]+offset*normal
        half = .5*width*axis
        bottom += f["z"]
        panels.append([[*(center-half),bottom],[*(center+half),bottom+height],[*normal,0]])
    run = trail_run(model["site"]["features"])
    shots["trail_run"] = run[0]
    return dict(screens=list(solid_screens(model["elements"])),trail_run=run,
                panels=panels, lat=lat, lon=lon, angle=90-azimuth, masl=model["project"]["datum"]["masl"],
                water=model["site"]["water_level"], cameras=shots,
                falls=site.inlets(model["site"]["ravine"]["stations"]))


def prepare_kulpen():
    # Only link the stage 6 sauna, terrain patch and placed furnishings.
    source = ROOT/"construction/out/stage_6.blend"
    script = ROOT/"viewer/kulpen.py"
    cache = OUT/"kulpen.npz"
    inputs = [source,script,ROOT/"viewer/interiors.py",ROOT/"model/building.json"]
    if not cache.exists() or any(i.stat().st_mtime_ns>cache.stat().st_mtime_ns for i in inputs):
        tmp = cache.with_suffix(".tmp.npz")
        subprocess.run(["blender","-b","--factory-startup","--disable-autoexec","-t","2",
                        "--python-exit-code","1","-P",str(script),"--",str(tmp)],check=True)
        tmp.replace(cache)
    return cache


def prepare():
    OUT.mkdir(exist_ok=True, parents=True)
    manifest, missing = viewer_manifest.layout()
    models = manifest["models"]
    move_from = None
    if missing == {"eq_maze-den (changed: re-export)"}:
        # Restrict the correction to this exact layout change.
        layout = json.loads((ROOT/"model/layouts/gym_f3.json").read_text())
        maze = next(i for i in layout["items"] if i["kind"] == "pwr_meta" and i["group"] == "maze-den")
        cache = json.loads((SOURCE/"index.json").read_text())["protos"]["eq_maze-den"]
        signature = json.loads(cache["sig"])
        original = (signature["faces"]["E,N"], signature["faces"]["F,N"])
        signature["faces"].update({"E,N":None, "F,N":"stallbars"})
        if original == ("stallbars", None) and signature["spacing"] == 3.273 and all(maze[k] == v for k,v in signature.items()):
            move_from = cache["file"]
            z = json.loads((ROOT/"model/building.json").read_text())["levels"]
            matrix = viewer_manifest.T(*maze["origin"], next(l["elevation"] for l in z if l["id"] == "F3"))
            models.append({"src":cache["file"],"instances":[{"m":np.ravel(matrix).tolist()}]})
            missing.clear()
    if missing or manifest["boxes"]:
        raise ValueError(f"Refresh equipment export before loading: {missing}")
    info = scene_info()
    lights.write(json.loads((ROOT/"model/building.json").read_text()),OUT)
    info["models"] = {}
    for entry in models:
        src = SOURCE / entry["src"]
        move = entry["src"] == move_from
        name = src.stem + ("-bars-f.bin" if move else ".bin")
        inputs = [src]
        if src.name == "shell.glb":
            inputs.extend([ROOT/"model/building.json",Path(room_layout.__file__)])
        bake(name,inputs,lambda emit: prototype(src, emit, move))
        info["models"][name] = [i["m"] for i in entry["instances"]]
    building = ROOT/"model/building.json"
    bake("architecture.bin",[building,SOURCE/"shell.glb",ROOT/"construction/furniture.py",ROOT/"viewer/interiors.py",ROOT/"docs/art/artvalleyoil_0.png",ROOT/"docs/art/artdcforest_0.png",ROOT/"docs/art/artdclake_0.png",Path(shell.__file__),Path(room_layout.__file__)],lambda emit:shell.build(ROOT,emit))
    info["panels"].extend(json.loads((OUT/"door_mirrors.json").read_text()))
    bake("landscape.bin",[building,prepare_kulpen(),ROOT/"model/layouts/sauna.json",ROOT/"model/forest_sr16.npz",Path(site.__file__),*(ROOT/"terrain/out/ravine").glob("*.npy"),
           *(ROOT/"construction/out").glob("*1m.npy"),ROOT/"construction/out/forest_points.npz",
           ROOT/"construction/out/voids.json"],lambda emit:site.build(ROOT,emit))
    script = ROOT/"viewer/room_light.py"
    field = OUT/"connector.rgba16"
    sources = [script, OUT/"architecture.bin", OUT/"shell.bin", Path(lights.__file__)]
    if not field.exists() or any(i.stat().st_mtime_ns > field.stat().st_mtime_ns for i in sources):
        subprocess.run(["blender","-b","--factory-startup","--disable-autoexec","-t","1",
                        "--python-exit-code","1","-P",str(script),"--",str(OUT)],check=True)
    spray = OUT/"needles.bin"
    if not spray.exists() or spray.stat().st_mtime_ns < Path(site.__file__).stat().st_mtime_ns:
        tmp = spray.with_suffix(".tmp")
        tmp.write_bytes(site.needles())
        tmp.replace(spray)
    for key in ("architecture.bin","landscape.bin"):
        info["models"][key] = [np.eye(4).ravel().tolist()]
    dest = OUT/"scene.json"
    text = json.dumps(info, allow_nan=False)
    if not dest.exists() or dest.read_text()!=text:
        tmp = dest.with_suffix(".tmp")
        tmp.write_text(text)
        tmp.replace(dest)
    print(f"{len(models)} prototypes, {sum(len(m['instances']) for m in models)} instances, "
          f"{len(info['cameras'])} perspective views at {info['lat']:.6f}, {info['lon']:.6f}")

if __name__ == "__main__":
    prepare()
