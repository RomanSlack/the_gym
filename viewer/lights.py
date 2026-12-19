"""Collect the actual luminaires and rank the nearest contributors in each room tile."""
import math
import numpy as np


def write(model, out, limit=304):
    fixtures = []
    east = []
    wash = []
    for f in model["furnishings"]:
        light = f.get("light")
        # The opal channel and grooming halo are emissive meshes in
        # furniture.py. Represent their spill with a line along the counter.
        counter = f.get("level") == "F1" and f["kind"] in ("vanity","grooming_bar")
        if not light and not counter:
            continue
        angle = math.radians(f.get("rot_deg", 0))
        c, s = math.cos(angle), math.sin(angle)
        if not light:
            height = f.get("top",.86)+1.34 if f["kind"]=="vanity" else 2.12
            light = dict(type="AREA",size=f["length"]-.04,size_y=.05,
                         energy=18 if f["zone"] in ("wash","lockers") else 58,
                         offset=(0,.075,height),color=(1.,.87,.72),
                         aim=(f["at"][0]-s*.31,f["at"][1]+c*.31,f["z"]+.81))
        x, y, z = light.get("offset", (0, 0, 0))
        pos = np.array([f["at"][0] + c*x-s*y, f["at"][1]+s*x+c*y, f["z"]+z])
        direction = np.array(light["aim"])-pos if light.get("aim") else np.array([s,-c,0])
        direction /= max(1.e-6, np.linalg.norm(direction))
        area = light["type"] == "AREA"
        half = .5*light.get("size", .1) if area else 0.
        cone = math.cos(math.radians(light.get("spot_deg", 45)/2)) if light["type"] == "SPOT" else (-2 if light["type"]=="POINT" else -1)
        rgb = light.get("color", [1.,1.,1.])
        east.append(f.get("zone") in ("reception", "cafe", "daycare") and f.get("kind") == "downlight")
        # Convert the offline fixture powers to the viewer's irradiance
        # scale. A negative blend identifies a circular area, never a cone.
        gain = 1.
        blend = light.get("blend",.6)
        wash.append(f.get("level")=="F1" and f.get("zone")=="wash")
        if f.get("level") == "F1":
            if f["kind"] == "oculus":
                blend = -1.
                gain = 42.
            elif f["zone"] == "lockers":
                gain = 9. if f["kind"] == "cell_light" else 3.
            elif f["zone"] == "wash":
                gain = 4.
                if f["kind"] == "shower_cell":
                    # Point lights have no beam blend. Carry the clear half
                    # width and the depth from the bulb to the doorway.
                    blend = f["w"]*.5-.03
                    cone = -2.-(f["d"]-y)
                    half = .001 if f.get("open_door") else 0.
            elif f["zone"] == "gallery" and f["kind"] == "light_only":
                gain = 5.
        fixtures.append([*pos,half, *direction,cone, *rgb,light["energy"]*gain, c,s,light.get("size_y",.1),blend])

    lights = np.array(fixtures, dtype="<f4")
    # Keep down-facing luminaires first for the cached shadow atlas. The sign of
    # the minor dimension marks entries outside the atlas while preserving scale.
    down = ((lights[:,0] < -6.) & (lights[:,0] > -35.) & (lights[:,1] < 16.) &
            (lights[:,2] > -9.76) & (lights[:,6] < -.75))
    # Preserve the west gym slots. Use remaining tiles for east hall downlights.
    east = np.asarray(east) & ~down
    order = np.concatenate([np.flatnonzero(m) for m in (down,east,~(down | east))])
    lights = lights[order]
    down |= east
    lights[min(limit, int(down.sum())):,14] = -1.
    # 2 m squares, four floors. Cull lamps in the rooms above and below.
    y,x = np.mgrid[-43:36:2,-39:40:2]
    grid = []
    for z, ceiling in [(-15.39,-9.77),(-9.77,-4.91),(-4.91,0.),(0.,7.)]:
        dx = x.reshape(-1,1) - lights[:,0]
        dy = y.reshape(-1,1) - lights[:,1]
        half = np.where(lights[:,15]<0,0.,lights[:,3])
        along = np.clip(dx*lights[:,12]+dy*lights[:,13], -half,half)
        d2 = (dx-along*lights[:,12])**2+(dy-along*lights[:,13])**2
        active = (lights[:,2] > z+.001) & (lights[:,2] <= ceiling+.001) & (d2<15**2)
        active &= (lights[:,15]>=0) | (d2<10.)
        score = np.where(active, lights[:,11]/(d2+2.)**1.5, 0.)
        ids = np.argsort(-score, axis=1, kind="stable")[:,:16]
        grid.append(np.where(np.take_along_axis(score, ids, axis=1)>0, ids, 0xffffffff))
    # Keep one complete list per wash room. A six-shower row spans
    # several cells and the bright lamps beyond the partition are irrelevant.
    if any(wash):
        for north in (False,True):
            ids = np.flatnonzero(np.asarray(wash)[order] & ((lights[:,1]>0)==north))
            assert len(ids)<=16
            grid.append(np.pad(ids,(0,16-len(ids)),constant_values=0xffffffff)[None,:])
    for name, a in [("lights",lights),("cells",np.concatenate(grid).astype("<u4"))]:
        tmp=out/(name+".tmp")
        a.tofile(tmp)
        tmp.replace(out/(name+".bin"))
    print(f"{len(lights)} light sources")
