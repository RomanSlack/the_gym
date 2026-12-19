"""Collect the actual luminaires and rank the nearest contributors in each room tile."""
import math
import numpy as np


def write(model, out, limit=304):
    fixtures = []
    east = []
    for f in model["furnishings"]:
        light = f.get("light")
        if not light:
            continue
        # Same local offsets as construction/furniture.py build_all.
        angle = math.radians(f.get("rot_deg", 0))
        c, s = math.cos(angle), math.sin(angle)
        x, y, z = light.get("offset", (0, 0, 0))
        pos = np.array([f["at"][0] + c*x-s*y, f["at"][1]+s*x+c*y, f["z"]+z])
        direction = np.array(light["aim"])-pos if light.get("aim") else np.array([s,-c,0])
        direction /= max(1.e-6, np.linalg.norm(direction))
        area = light["type"] == "AREA"
        half = .5*light.get("size", .1) if area else 0.
        cone = math.cos(math.radians(light.get("spot_deg", 45)/2)) if light["type"] == "SPOT" else (-2 if light["type"]=="POINT" else -1)
        rgb = light.get("color", [1.,1.,1.])
        east.append(f.get("zone") in ("reception", "cafe", "daycare") and f.get("kind") == "downlight")
        fixtures.append([*pos,half, *direction,cone, *rgb,light["energy"], c,s,light.get("size_y",.1),light.get("blend",.6)])

    lights = np.array(fixtures, dtype="<f4")
    # Keep down-facing luminaires first for the cached shadow atlas. The sign of
    # the minor dimension marks entries outside the atlas while preserving scale.
    down = ((lights[:,0] < -6.) & (lights[:,0] > -35.) & (lights[:,1] < 16.) &
            (lights[:,2] > -9.76) & (lights[:,6] < -.75))
    # Preserve the west gym slots. Use remaining tiles for east hall downlights.
    east = np.asarray(east) & ~down
    lights = np.concatenate((lights[down], lights[east], lights[~(down | east)]))
    down |= east
    lights[min(limit, int(down.sum())):,14] = -1.
    # 2 m squares, four floors. Cull lamps in the rooms above and below.
    y,x = np.mgrid[-43:36:2,-39:40:2]
    grid = []
    for z, ceiling in [(-15.39,-9.77),(-9.77,-4.91),(-4.91,0.),(0.,7.)]:
        dx = x.reshape(-1,1) - lights[:,0]
        dy = y.reshape(-1,1) - lights[:,1]
        along = np.clip(dx*lights[:,12]+dy*lights[:,13], -lights[:,3],lights[:,3])
        d2 = (dx-along*lights[:,12])**2+(dy-along*lights[:,13])**2
        active = (lights[:,2] > z+.01) & (lights[:,2] <= ceiling+.01) & (d2<15**2)
        score = np.where(active, lights[:,11]/(d2+2.)**1.5, 0.)
        ids = np.argsort(-score, axis=1, kind="stable")[:,:16]
        grid.append(np.where(np.take_along_axis(score, ids, axis=1)>0, ids, 0xffffffff))
    for name, a in [("lights",lights),("cells",np.array(grid,dtype="<u4"))]:
        tmp=out/(name+".tmp")
        a.tofile(tmp)
        tmp.replace(out/(name+".bin"))
    print(f"{len(lights)} light sources")
