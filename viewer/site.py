"""Elverum site for the live viewer. Coordinates are metres relative to F1, Z up."""
import json

import numpy as np
from scipy import ndimage


def vertices(pos, normals, rgb, kind, rough=.84):
    v = np.zeros((*pos.shape[:-1], 12), np.float32)
    v[..., :3] = pos
    v[..., 3:6] = normals
    v[..., 3:6] /= np.linalg.norm(v[..., 3:6], axis=-1, keepdims=True)
    v[..., 6:9] = rgb
    v[..., 9] = rough
    v[..., 11] = kind
    return v.reshape(-1, 12)


def grid(emit, x, y, z, rgb, kind, keep, rough=.84):
    """One regular surface patch with holes between samples."""
    dy, dx = np.gradient(z, y[:, 0], x[0])
    n = np.stack((-dx, -dy, np.ones_like(z)), -1)
    p = np.stack((x, y, z), -1)
    stride = z.shape[1]
    j, i = np.nonzero(keep)
    ids = (j * stride + i)[:, None] + [0, 1, stride, stride, 1, stride + 1]
    if len(ids):
        # Compact strips along the river, so their bounds exclude unused cells.
        used, remap = np.unique(ids.ravel(), return_inverse=True)
        emit(vertices(p, n, rgb, kind, rough)[used], remap.astype(np.uint32), None)


def transforms(pos, angle, scale):
    matrices = np.tile(np.eye(4, dtype=np.float32), (len(pos), 1, 1))
    c, s = np.cos(angle), np.sin(angle)
    matrices[:, 0, 0], matrices[:, 0, 1] = c, -s
    matrices[:, 1, 0], matrices[:, 1, 1] = s, c
    matrices[:, :3, :3] *= np.broadcast_to(scale, pos.shape)[:, None, :]
    matrices[:, :3, 3] = pos
    return matrices


def facets(points, faces, rgb, kind, rough=.84):
    triangles = np.asarray(points)[np.asarray(faces)]
    normals = np.cross(triangles[:, 1] - triangles[:, 0], triangles[:, 2] - triangles[:, 0])
    return vertices(triangles, normals[:, None], rgb, kind, rough)


def scatter(emit, prototype, instances):
    if len(instances):
        emit(prototype, np.arange(len(prototype), dtype=np.uint32), instances)


def crown(index, detail):
    """Spruce droops toward a deep skirt. Scots pine branches lift into a shorter crown."""
    rng = np.random.default_rng(index + 101)
    h = [16, 15, 17, 14, 18, 13, 14, 13, 15, 12, 3, 2.2, 3.8][index]
    pine = 6 <= index < 10
    radius = (.16 if pine else .12) * h + .6
    base = rng.uniform(.48, .63) if pine else rng.uniform(.08, .22)
    tint = np.array([.068, .113, .053] if pine else [.039, .083, .048]) * rng.uniform(.74, 1.22)
    wood = np.array([.16, .073, .031] if pine else [.091, .061, .039])
    parts = []
    sides = [4, 6, 9][detail]
    angles = np.arange(sides) * 2 * np.pi / sides
    ring = np.stack((np.cos(angles), np.sin(angles), np.zeros(sides)), -1)
    stem = np.vstack((ring * h * .012 - [0, 0, .45], ring * h * .003 + [0, 0, h * .93]))
    faces = []
    for i in range(sides):
        j = (i + 1) % sides
        faces.extend(((i, j, i+sides), (j, j+sides, i+sides)))
    parts.append(facets(stem, faces, wood, 1))

    # A bough has a dark interior, a raised spine, and two uneven drooping fans.
    count = [14, 49, 118][detail]
    for i in range(count):
        t = i / count
        az = i * 2.39996 + rng.uniform(-.36, .36)
        d = np.array([np.cos(az), np.sin(az), 0])
        side = np.array([-d[1], d[0], 0])
        length = radius * rng.uniform(.75, 1.13) * (1 - t) ** (.32 if pine else .71)
        joint = np.array([0, 0, h * (base + (1 - base) * t)])
        lift = length * (rng.uniform(.15, .55) if pine else rng.uniform(-.36, .04))
        span = length * [.83, .52, .34][detail]
        tip = joint + d * length + [0, 0, lift]
        center = .45 * joint + .55 * tip
        peak = center + [0, 0, span * .84]
        a = center - span * side - [0, 0, .35 * span]
        b = center + span * side - [0, 0, .52 * span]
        colour = tint * (.57 + .72*t) * rng.uniform(.78, 1.3)
        parts.append(facets([joint, a, tip, b, peak], [(0,1,4),(1,2,4),(2,3,4),(3,0,4)], colour, 3))
        if detail == 2:
            for sign in (-1, 1):
                for f in (.34, .56, .78):
                    root = joint + (tip - joint) * f
                    end = root + length * (d * .34 + side * sign * rng.uniform(.19, .39))
                    end[2] += length * rng.uniform(-.27, .02)
                    wing = .17 * length * side
                    parts.append(facets([root, end - wing, end + wing, end + [0,0,length*.18]],
                                        [(0,1,3),(0,3,2)], colour * rng.uniform(.8,1.28), 3))
    parts.append(facets(np.vstack((ring * radius * .21 + [0,0,h*.85], [0,0,h])),
                        [(i,(i+1)%sides,sides) for i in range(sides)], tint * 1.28, 3))
    return np.vstack(parts)


def forest(emit, points):
    pos = np.stack((points["x"], points["y"], points["z"]), -1)
    distance = np.linalg.norm(pos[:, :2], axis=1)
    variants = points["index"]
    matrices = transforms(pos, points["rot"], points["scale"][:, None])
    # Static tiers relative to the site, so walking cannot switch silhouettes.
    for detail, (lo, hi) in enumerate([(210, 485), (112, 210), (0, 112)]):
        for index in np.unique(variants):
            chosen = (variants == index) & (lo <= distance) & (distance < hi)
            if chosen.any():
                tree = crown(index, detail)
                quadrant = (pos[:, 0] > 0).astype(int) + 2 * (pos[:, 1] > 0)
                for q in range(4):
                    scatter(emit, tree, matrices[chosen & (quadrant == q)])


def granite(emit, rng, xyz, size):
    # Truncated jointed blocks. Keep sloping fracture planes and varied cap silhouettes.
    for k in range(8):
        az = np.arange(7) * 2*np.pi/7
        ring = np.stack((np.cos(az), np.sin(az), np.zeros(7)), -1)
        rings = [ring * rng.uniform(.7, 1.22, (7,1)) * r + [0,0,h]
                 for r, h in [(.7,-1.), (1.,.34), (.71, .96)]]
        pts = np.vstack(rings)
        pts[:, 2] += pts[:, 1] * rng.uniform(-.38,.38) + rng.uniform(-.09,.09,len(pts))
        faces = []
        for i in range(7):
            j = (i + 1) % 7
            for a in (0, 7):
                faces.extend([(i+a,j+a,i+a+7),(j+a,j+a+7,i+a+7)])
        faces.extend((14,14+i,15+i) for i in range(1,6))
        faces.extend((0,i+1,i) for i in range(1,6))
        rgb = np.array([.194,.183,.159]) * rng.uniform(.60,1.16)
        if k == 3:
            rgb *= [.52,.72,.37]
        mesh = facets(pts, faces, rgb, 2)
        pick = slice(k, None, 8)
        scatter(emit, mesh, transforms(xyz[pick], rng.uniform(-.6,.6,len(xyz[pick])), size[pick]))


def grasses(emit, rng, roots):
    tufts = []
    for i in range(25):
        a = i*2.39996
        d = np.array([np.cos(a), np.sin(a), 0])
        side = np.array([-d[1], d[0], 0])
        base = d * rng.uniform(0,.09)
        tip = base + d * rng.uniform(.06,.21) + [0,0,rng.uniform(.13,.41)]
        rgb = np.array([.16,.21,.042]) * rng.uniform(.63,1.36)
        tufts.append(facets([base - .011*side, base + .011*side, tip], [(0,1,2)], rgb, 10))
    scatter(emit, np.vstack(tufts), transforms(roots, rng.uniform(0,6.28,len(roots)), rng.uniform(.55,1.3,(len(roots),1))))


def garden(emit, rng, surfaces, h):
    """Low lingonberry clumps around the two specified beds, plus garden stones."""
    stems, rocks = [], []
    for s in surfaces:
        if s["kind"] != "planting" or "circle" not in s:
            continue
        x, y, radius = s["circle"]
        for dest, count in [(rocks, 3), (stems, 85 if 'lingonberry' in s["note"] else 0)]:
            angle = rng.uniform(0, 2*np.pi, count)
            r = radius * rng.uniform(.18,.82,count)
            px, py = x+r*np.cos(angle), y+r*np.sin(angle)
            z = ndimage.map_coordinates(h, [py+999.5,px+999.5], order=1)
            dest.extend(zip(px,py,z))
    if rocks:
        granite(emit, rng, np.array(rocks), rng.uniform(.27,.60,(len(rocks),3)))
    if stems:
        leaves = []
        for i in range(20):
            angle = i*2.4
            d = np.array([np.cos(angle),np.sin(angle),0])
            side = np.array([-d[1],d[0],0]) * .012
            tip = rng.uniform(.015,.19)*d + [0,0,rng.uniform(.12,.23)]
            leaves.append(facets([-side*.16,side*.16,tip],[(0,1,2)],[.056,.041,.012],3))
            for j in range(5):
                base = (.4+j*.15)*tip
                end = base + .027*d + (-1)**j * 2.1*side + [0,0,rng.uniform(.01,.03)]
                mid = .5*(base+end)
                rgb = np.array([.061,.144,.022]) * rng.uniform(.76,1.31)
                leaves.append(facets([base,mid-side,end,mid+side],[(0,1,2),(2,3,0)],rgb,3,.45))
        scatter(emit, np.vstack(leaves), transforms(np.array(stems),rng.uniform(0,6.28,len(stems)),
                                                   rng.uniform(.72,1.3,(len(stems),1))))


def falls(emit, stations, rng):
    # The river runs south. Follow each lip across the width along its local tangent.
    for a, b in zip(stations, stations[1:]):
        drop = a["water"] - b["water"]
        if drop <= 2 or a["y"] - b["y"] >= 6:
            continue
        start = np.array([a["x"], a["y"]])
        displacement = np.array([b["x"], b["y"]]) - start
        tangent = np.array([-displacement[1], displacement[0]]) / np.linalg.norm(displacement)
        curtain = []
        for offset in np.linspace(-a["half_bed"], a["half_bed"], 84):
            if rng.random() < .13:
                continue
            width = rng.uniform(.034,.14)
            run = rng.uniform(1.06,1.43)
            center = start + tangent * offset
            strip = []
            for t in np.linspace(0,1,12):
                xy = center + displacement * run * t
                z = a["water"] + .012 - (drop + .1) * t*t
                for sign in (1,-1):
                    p = xy + tangent * width * sign * (1 + .55*t)
                    strip.append([*p, z])
            faces = [[i,i+1,i+2] for i in range(0,22,2)] + [[i+2,i+1,i+3] for i in range(0,22,2)]
            rgb = np.array([.64,.85,.86]) * rng.uniform(.48,.98)
            curtain.append(facets(strip, faces, rgb, 5, .36))
        scatter(emit, np.vstack(curtain), np.eye(4,dtype=np.float32)[None])


def build(root, emit):
    """Emit terrain, river, bank geometry and forest into the viewer's mesh writer."""
    rv = root / "terrain/out/ravine"
    out = root / "construction/out"
    h = np.load(out / "finished_1m.npy", mmap_mode="r")
    water = np.load(rv / "water_1m.npy", mmap_mode="r")
    rock = np.load(rv / "rock_1m.npy", mmap_mode="r")
    flags = np.load(rv / "features_1m.npy", mmap_mode="r")
    voids = json.loads((out / "voids.json").read_text())
    site_plan = json.loads((root / "model/building.json").read_text())["site"]
    stations = site_plan["ravine"]["stations"]
    rng = np.random.default_rng(1716)

    # Sample the backfill on its native 1 m grid near the building. Include exact
    # wall coordinates in both axes so triangles terminate at the enclosures.
    axis = np.r_[.5:156:1, 156.5:500:3, 500.5:999:12]
    bounds = np.array([box for box, _, _ in voids])
    xs = np.unique(np.r_[-axis, axis, bounds[:, [0,2]].ravel()])
    ys = np.unique(np.r_[-axis, axis, bounds[:, [1,3]].ravel()])
    x, y = np.meshgrid(xs, ys)
    z = ndimage.map_coordinates(h, [y+999.5,x+999.5], order=1)
    ij = ((y + 1000).astype(int), (x + 1000).astype(int))
    feature = flags[ij].astype(int)
    stone = np.clip(rock[ij] * 1.55, 0, 1)
    colour = (.08,.108,.034) * (1-stone[...,None]) + (.17,.157,.131) * stone[...,None]
    colour[(feature & (32|256|1024|2048)) != 0] = [.238,.20,.154]
    colour[(feature & (1|8)) != 0] = [.062,.060,.056]
    colour[np.isfinite(water[ij])] = [.092,.084,.061]
    colour *= rng.uniform(.74,1.19,z.shape)[...,None]
    keep = np.ones((len(ys)-1,len(xs)-1), bool)
    mid = (z[:-1,:-1] + z[1:,1:])*.5
    for (x0,y0,x1,y1), low, high in voids:
        remove = ((xs[:-1] >= x0) & (xs[1:] <= x1))[None,:] & ((ys[:-1] >= y0) & (ys[1:] <= y1))[:,None]
        keep &= ~(remove & (mid > low) & (mid < high))
    for i in range(0,len(ys)-1,128):
        for j in range(0,len(xs)-1,128):
            s = np.s_[i:i+129,j:j+129]
            grid(emit, x[s], y[s], z[s], colour[s], 6, keep[i:i+128,j:j+128])

    # Extend wet samples under the bank by one cell to seal shoreline seams.
    # At the gym wall the channel must stop exactly at the submerged windows.
    w = water[510:1490, 913:1087]
    dry = np.isnan(w)
    dist, nearest = ndimage.distance_transform_edt(dry, return_indices=True)
    surface = w[tuple(nearest)]
    wx, wy = np.meshgrid(np.arange(-86.5,87), np.arange(-489.5,490))
    _, y0, wall, y1 = next(box for box, low, high in voids
                           if box[0] < -10 < box[2] and box[1] < 0 < box[3] and low < site_plan["water_level"] < high)
    wx[:,np.argmin(abs(wx[0] - wall))] = wall
    wet = np.minimum.reduce([dist[:-1,:-1],dist[1:,1:],dist[:-1,1:],dist[1:,:-1]]) <= 1
    wet &= ~((wx[:-1,:-1] < wall) & (wy[1:,:-1] > y0) & (wy[:-1,:-1] < y1))
    for i in range(0,len(w)-1,64):
        s = np.s_[i:i+65,:]
        grid(emit, wx[s], wy[s], surface[s], [.019,.122,.109], 4, wet[i:i+64], .072)
    falls(emit, sorted(stations,key=lambda s: -s["y"]), rng)

    # Sample the steep walls vertically as well as horizontally, so granite
    # continues down the near-vertical rock faces at the plunge pool.
    strip = h[815:1185, 955:1045]
    slope = np.hypot(*np.gradient(strip))
    site = flags[815:1185,955:1045].astype(int)
    edge = rock[815:1185,955:1045]
    busy = site > 0
    for (x0,y0,x1,y1), _, _ in voids:
        busy[int(183+y0):int(188+y1),max(0,int(43+x0)):int(48+x1)] = True
    j,i = np.nonzero(((slope > 1.1) | (edge > .42)) & ~busy)
    count = np.minimum(12, 1 + slope[j,i].astype(int))
    j,i = np.repeat(j,count), np.repeat(i,count)
    row,col = j + rng.uniform(-.48,.48,len(j)), i + rng.uniform(-.48,.48,len(i))
    points = np.stack((col - 44.5, row - 184.5, ndimage.map_coordinates(strip,[row,col],order=1,mode="nearest")), -1)
    size = rng.uniform(.24,1.21,(len(j),1)) * rng.uniform([.65,.64,.48],[1.2,1.35,1.78],(len(j),3))
    granite(emit, rng, points, size)
    j,i = np.nonzero((slope < .46) & ((site & (16|512|4096)) != 0) & ((site & (32|8192)) == 0))
    j,i = np.repeat(j,5), np.repeat(i,5)
    row,col = j + rng.uniform(-.5,.5,len(j)), i + rng.uniform(-.5,.5,len(i))
    roots = np.stack((col-44.5,row-184.5,ndimage.map_coordinates(strip,[row,col],order=1,mode="nearest")-.02), -1)
    grasses(emit, rng, roots)
    garden(emit, rng, site_plan["features"]["surfaces"], h)
    with np.load(out / "forest_points.npz") as forest_points:
        forest(emit, forest_points)
