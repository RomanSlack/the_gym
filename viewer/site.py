"""Elverum site for the live viewer. Coordinates are metres relative to F1, Z up."""
import json

import numpy as np
from scipy import ndimage
from scipy.spatial import cKDTree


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

    # Spire silhouettes come from many small shoots rather than opaque branch envelopes.
    # The leaf shader interprets the last two material channels as lateral/axial UV.
    count = [20, 62, 115][detail]
    t = np.arange(count)[:, None] / count
    az = np.arange(count)[:, None] * 2.39996 + rng.uniform(-.41, .41, t.shape)
    up = np.array([0., 0., 1.])
    ray = np.hstack((np.cos(az), np.sin(az), 0*t))
    side = np.cross(up, ray)
    length = radius * rng.uniform(.74, 1.13, t.shape) * (1 - t) ** (.36 if pine else .68)
    root = h * (base + (1 - base) * t) * up
    # More light on the tips than underneath the crown. Low spruce branches droop.
    lift = (.35 if pine else -.25) + .35*t + rng.uniform(-.17,.17,t.shape)
    limb = length * (ray + lift * up)
    rgb = tint * (.47 + .65*t) * rng.uniform(.75, 1.26, t.shape)
    corners = [0,1,2,2,1,3]

    def spray(start, shoot, width, brightness):
        tip = start + shoot
        points = np.stack((start-width, start+width, tip-width*.64, tip+width*.64), 1)
        # Approximate the normal distribution of needles across the fan, independent of
        # viewing angle. Shading each supporting plane flat makes artificial hard edges.
        axis = .62*ray + .39*shoot / np.linalg.norm(shoot,axis=1)[:,None] + .43*up
        delta = .58*width / np.linalg.norm(width,axis=1)[:,None]
        normals = np.stack((axis-delta, axis+delta, axis-delta+.13*up, axis+delta+.13*up), 1)
        shade = np.array([.63,.63,1.16,1.16])[None,:,None] * (rgb*brightness)[:,None,:]
        v = vertices(points[:,corners], normals[:,corners], shade[:,corners], 11)
        v[:,9:11] = np.tile([[0,0],[1,0],[0,1],[0,1],[1,0],[1,1]], (count,1))
        parts.append(v)

    span = length * [.86,.46,.23][detail]
    spray(root, limb, span*side, .84)
    spray(root, limb, .78*span*up, .79)
    if detail == 2:
        # Bark along the branch axis, visible through the gaps between sprays.
        tip = root + .92*limb
        for w in (side,up):
            w = .012*length*w
            p = np.stack((root-w,root+w,tip-w*.2,tip+w*.2),1)
            parts.append(vertices(p[:,corners],ray[:,None,:],wood*.61,1))
    for sign in (-1, 1):
        for f in np.linspace(.16,.84,[0,2,8][detail]):
            a = f + rng.uniform(-.044,.044,t.shape)
            joint = root + a * limb - .28 * length * a * (1.-a) * up
            lateral = sign * side
            drop = rng.uniform(-.62,.24,t.shape) + (.26 if pine else .0)
            extent = length * (1.-.58*a) * rng.uniform(.78,1.14,t.shape)
            shoot = extent * (.51*ray + .43*lateral + drop*up)
            width = [.0,.39,.22][detail] * extent
            twist = rng.uniform(-.88,.88,t.shape)
            # Finer, uneven tips on the outer shoots avoid a comb-like silhouette.
            brightness = rng.uniform(.88,1.35,t.shape)
            if detail == 2 and f > .80:
                spray(joint+.53*shoot, .56*shoot+.121*extent*up, width*.45*(lateral+.6*up), brightness*1.12)
                width *= .78
            spray(joint, shoot, width*(up+twist*lateral), brightness)
    # Terminal leaders fill the narrow gap above the last side branch.
    leader = .12*h*up
    for w in ([.15*radius,0.,0.],[0.,.15*radius,0.]):
        w = np.array(w)
        p = np.array([h*up-leader-w,h*up-leader+w,h*up-w*.3,h*up+w*.3])
        v = vertices(p[corners],up,tint*1.2,11)
        v[:,9:11] = [[0,0],[1,0],[0,1],[0,1],[1,0],[1,1]]
        parts.append(v)
    return np.vstack(parts)


def forest(emit, points):
    pos = np.stack((points["x"], points["y"], points["z"]), -1)
    distance = np.linalg.norm(pos[:, :2], axis=1)
    # The downstream gorge has eye-level forest in the foreground as well.
    gorge = np.hypot(pos[:,0]-3, pos[:,1]+88)
    distance = np.where(gorge < 60, np.minimum(distance, gorge*1.45), distance)
    variants = points["index"]
    matrices = transforms(pos, points["rot"], points["scale"][:, None])
    # Static tiers relative to the site, so walking cannot switch silhouettes.
    for detail, (lo, hi) in enumerate([(180, 485), (95, 180), (0, 95)]):
        for index in np.unique(variants):
            chosen = (variants == index) & (lo <= distance) & (distance < hi)
            if chosen.any():
                tree = crown(index, detail)
                # Share spray corners within each indexed draw. Preserve first-use
                # ordering for locality and the leading bark material in the header.
                _, first, remap = np.unique(tree, axis=0, return_index=True, return_inverse=True)
                order = first.argsort()
                tree = tree[first[order]]
                indices = order.argsort()[remap.ravel()].astype(np.uint32)
                quadrant = (pos[:, 0] > 0).astype(int) + 2 * (pos[:, 1] > 0)
                for q in range(4):
                    group = matrices[chosen & (quadrant == q)]
                    if len(group):
                        emit(tree, indices, group)


def cliffs(emit, h, water, voids):
    """Trace each exposed bank on horizontal contours, then fracture the continuous face."""
    yy = np.arange(-94., 39., .075)
    zz = np.arange(-16.5, 3., .085)
    rng = np.random.default_rng(387)
    # The stream meanders. Find the two sides starting from the local wet midpoint.
    wet = np.isfinite(water[(yy+1000).astype(int),966:1034])
    west = wet.argmax(axis=1) - 33.5
    east = 33.5 - wet[:,::-1].argmax(axis=1)
    centre = (west + east) * .5
    for sign in (-1,1):
        # Each row uses the first outward crossing of each elevation. A steep
        # 1 m DEM cell can span an entire floor vertically at the river windows.
        xx = centre[:,None] + sign * np.arange(22)
        section = ndimage.map_coordinates(h, [np.broadcast_to(yy[:,None], xx.shape)+999.5, xx+999.5], order=1)
        x = np.zeros((len(yy),len(zz)))
        active = np.zeros_like(x, bool)
        for i, row in enumerate(section):
            j = np.searchsorted(np.maximum.accumulate(row), zz)
            k = np.clip(j,1,len(row)-1)
            rise = row[k]-row[k-1]
            active[i] = (j > 0) & (j < len(row)) & (rise > .54)
            x[i] = xx[i,k-1] + sign*np.clip((zz-row[k-1])/np.maximum(.001,rise),0,1)
        for (x0,y0,x1,y1),low,high in voids:
            active &= ~((x>=x0-.33) & (x<=x1+.33) & (yy[:,None] >= y0-.33) & (yy[:,None] <= y1+.33)
                        & (zz[None,:] >= low-.12) & (zz[None,:] <= high+.12))
        # A contour at the lip can jump to a distant hillside. Terminate there,
        # extending the last bank sample into the ground to hide the seam.
        active &= (np.abs(x-centre[:,None]) < 12.8)
        distance, nearest = ndimage.distance_transform_edt(~active,return_indices=True)
        x = x[tuple(nearest)]
        y,z = np.meshgrid(yy,zz,indexing="ij")

        def field(scale):
            points = rng.normal(size=(int(136/scale)+5,int(22/scale)+5))
            return ndimage.map_coordinates(points,[(y+94)/scale,(z+17)/scale],order=1)

        # Intersect irregular fracture cells with independently inclined planes.
        # Stretch the joint field along the dipping beds, then break the edges.
        coarse = field(3.4)
        chips = field(.23)
        u = y+.24*z+.31*coarse+.03*chips
        v = z-.31*y+.17*field(1.18)
        nodes = rng.uniform([-100,-35],[46,41],(840,2))
        distance2, indices = cKDTree(nodes).query(np.stack((u,1.14*v),-1),k=2)
        cell = indices[:,:,0]
        crack = np.maximum(0.,1.-(distance2[:,:,1]-distance2[:,:,0])*4.1)
        face = rng.uniform([-.22,-.18,-.12],[.22,.18,.14],(len(nodes),3))[cell]
        relief = face[:,:,0]+(u-nodes[cell,0])*face[:,:,1]+(1.14*v-nodes[cell,1])*face[:,:,2]
        veins = np.abs(np.sin(v*4.6+.76*coarse+.34*chips))
        depth = np.clip(.57+.15*coarse+.025*chips+.04*veins+relief-.17*crack,.06,1.4)
        # Blend the step between adjacent fracture planes over ~10 cm. At the
        # native contour spacing, a hard jump turns into striped edge triangles.
        depth = ndimage.gaussian_filter(depth,1.25)
        # Embed the perimeter under the existing terrain, raising an uneven rim
        # where the wall crests so the rock does not terminate in a straight line.
        taper = ndimage.gaussian_filter(np.minimum(1.,ndimage.distance_transform_edt(active)*.19),1.15)
        top = ndimage.gaussian_filter1d(np.max(np.where(active,z,-17.),axis=1),2.4)[:,None]
        crest = np.clip(1.-(top-z)*.52,0.,1.)*taper
        p = np.stack((x-sign*((depth+.12)*taper-.12), y,
                      z+crest*np.clip(.34+.24*coarse+.07*chips,0.,.9)), -1)
        dy,dz = np.gradient(p,axis=(0,1))
        n = -sign * np.cross(dy,dz)
        n /= np.maximum(1e-7,np.linalg.norm(n,axis=-1,keepdims=True))
        light = (1.-.67*crack)*np.clip(.79+.11*coarse+.11*chips+.14*veins+.51*relief,.31,1.24)
        moss = np.clip(.62*field(.75)+.15*chips + .53*n[...,2]+.45*crest-.39,0.,1.)
        # Wet rock and crevices below the pool receive less light.
        surface = water[(yy+1000).astype(int),(centre+1000).astype(int)][:,None]
        damp = np.clip((surface+.31-z+.13*chips)*1.7,0,1)
        rgb = np.array([.177,.155,.137]) * light[...,None]
        rgb *= 1. - damp[...,None]*.48
        rgb += (np.array([.056,.074,.021])-rgb) * (moss*(1.-damp))[...,None]
        v = vertices(p,n,rgb,2)
        keep = distance <= 1.5
        j,i = np.nonzero(keep[:-1,:-1])
        ids = (j*len(zz)+i)[:,None] + [0,1,len(zz),len(zz),1,len(zz)+1]
        ids = ids[np.ptp(x.ravel()[ids],axis=1) < .85]
        j = ids[:,0] // len(zz)
        if sign == -1:
            ids = ids[:,::-1]
        for start in range(0,len(yy),320):
            ix = ids[(j>=start) & (j<start+320)]
            if ix.size:
                used, remap = np.unique(ix.ravel(),return_inverse=True)
                emit(v[used],remap.astype(np.uint32),None)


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


def habitat(sr, x, y):
    """Nearest mapped SR16 stand attributes. Height < 4 m indicates regrowth."""
    step, origin = float(sr["step"]), float(sr["origin"])
    cell = (((y-origin)/step).astype(int), ((x-origin)/step).astype(int))
    return sr["species"][cell], sr["cover"][cell]*.01, sr["dom_height_m"][cell]


def fronds(rng, fern):
    """Arched streamside fern or a low branching bilberry clump."""
    parts = []
    for i in range(7 if fern else 5):
        angle = i * 2.39996 + rng.uniform(-.31,.31)
        d = np.array([np.cos(angle),np.sin(angle),0])
        cross = np.cross([0,0,1],d)
        h = rng.uniform(.35,.61) if fern else rng.uniform(.17,.37)
        reach = h * rng.uniform(.65,1.36)
        rgb = np.array([.128,.216,.038] if fern else [.058,.116,.024])*rng.uniform(.68,1.13)
        count = 4 if fern else 3
        t = np.linspace(0,1,count+1)
        length = t ** 1.12
        z = h*t*(1.89-1.28*t) if fern else h*t
        mid = length[:,None]*reach*d + z[:,None]*[0,0,1]
        # The same cutout as spruce shoots, following the frond's curved axis.
        width = (.21 if fern else .30) * h * np.array([.14,.84,1.,.83,.24] if fern else [.3,1.,1.,.56])
        blade = np.stack((mid - cross*width[:,None],mid + cross*width[:,None]),1)
        normals = np.gradient(z)[:,None]*(-d) + np.gradient(length)[:,None]*reach*[0,0,1]
        v = vertices(blade,normals[:,None,:],rgb*(.41+.78*t[:,None,None]),11)
        v[:,9] = np.tile([0,1],len(t))
        v[:,10] = np.repeat(t,2)
        ix = 2*np.arange(count)[:,None]+[0,1,2,2,1,3]
        parts.append(v[ix.ravel()])
    return np.vstack(parts)


def understory(emit, h, flags, water, rock, voids, site, sr):
    """Forest-floor plants follow the local shade, wet margins and model clearances."""
    rng = np.random.default_rng(713)
    area = np.s_[880:1100,912:1125]
    yy,xx = np.mgrid[880:1100,912:1125] - 999.5
    ground = h[area]
    slope = np.hypot(*np.gradient(ground))
    stream = ndimage.distance_transform_edt(np.isnan(water[area]))
    avoid = (flags[area] != 0) | (stream <= 1.) | (rock[area] > .3) | (slope > .67)
    for rect in [box for box,_,_ in voids] + [[-6.45,-12.5,12.,11.3]]:
        x0,y0,x1,y1 = rect
        avoid |= (x0 < xx) & (xx < x1) & (y0 < yy) & (yy < y1)
    for pad in site["pads"]:
        x0,y0 = np.min(pad["poly"],axis=0)
        x1,y1 = np.max(pad["poly"],axis=0)
        avoid |= (x0 < xx) & (xx < x1) & (y0 < yy) & (yy < y1)
    species, cover, _ = habitat(sr,xx,yy)
    pine = species == 2
    # Correlated patches leave bare moss and dry litter visible between clumps.
    patches = ndimage.gaussian_filter(rng.normal(size=ground.shape),1.7) * 5.8
    available = ~ndimage.binary_dilation(avoid,structure=np.ones((3,3)))
    fern = np.clip(.14+.49*(stream < 15)+.22*cover-.19*pine+.20*patches,0,.86)
    berry = np.clip(.21+.29*cover-.17*patches,0,.79)
    hair = np.clip(.65+.21*pine-.55*cover+.16*patches,0,.92)
    # Emphasize wet banks and the margins of human clearings. Keep open woodland
    # cheaper beyond the approach, where individual fronds fall below a pixel.
    margin = ndimage.distance_transform_edt(flags[area] == 0)
    density = .29+.79*np.exp(-np.minimum(stream, margin)*.093)
    for group, chance in enumerate([fern,berry,hair]):
        j,i = np.nonzero(available & (rng.random(ground.shape)<chance*density))
        row,col = j+rng.uniform(-.42,.42,len(j)), i+rng.uniform(-.42,.42,len(i))
        z = ndimage.map_coordinates(ground,[row,col],order=1,mode="nearest")-.035
        pos = np.stack((col-87.5,row-119.5,z),-1)
        if group != 2:
            mesh = fronds(rng,group==0)
        tiles = (j // 56) * 4 + i // 56
        for key in np.unique(tiles):
            patch = pos[tiles==key]
            if group == 2:
                grasses(emit,rng,patch)
            else:
                scatter(emit,mesh,transforms(patch,rng.uniform(0,6.28,len(patch)), rng.uniform(.68,1.41,(len(patch),1))))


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
    with np.load(root / "model/forest_sr16.npz") as sr:
        species, cover, height = habitat(sr,x,y)
        # Feather moss, litter and lichen by inferred forest type (docs/ECOLOGY.md).
        pine = ndimage.gaussian_filter((species==2).astype(float),2.)
        clear = ndimage.gaussian_filter((height<4).astype(float),2.)
        tint = np.array([.066,.083,.027]) + pine[...,None]*[.048,.021,.014] + clear[...,None]*[.039,.033,.007]
        tint *= (1.-.61*ndimage.gaussian_filter(cover,2.))[...,None]
        tint *= (1.+.13*np.sin(x*.81+y*.42)+.09*np.sin(y*2.39-x*.68))[...,None]
        woodland = ((feature==0)*(1.-stone))[...,None]
        colour += woodland*(tint-colour)
        understory(emit,h,flags,water,rock,voids,site_plan,sr)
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

    cliffs(emit, h, water, voids)
    # Sparse detached talus remains along the foot of the gorge.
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
    near = (points[:,1]>-93) & (points[:,1]<39) & (np.abs(points[:,0])<20)
    keep = ~near | (rng.random(len(points)) < .16)
    size[near] *= [.54,.80,.41]
    granite(emit, rng, points[keep], size[keep])
    lawn = (slope < .46) & ((site & (16|512|4096)) != 0)
    lawn &= (site & ~(16|512|4096)) == 0
    lawn &= np.isnan(water[815:1185,955:1045])
    for (x0,y0,x1,y1), _, _ in voids:
        lawn[int(184+y0):int(187+y1),max(0,int(44+x0)):int(47+x1)] = False
    j,i = np.nonzero(lawn)
    j,i = np.repeat(j,5), np.repeat(i,5)
    row,col = j + rng.uniform(-.5,.5,len(j)), i + rng.uniform(-.5,.5,len(i))
    roots = np.stack((col-44.5,row-184.5,ndimage.map_coordinates(strip,[row,col],order=1,mode="nearest")-.02), -1)
    grasses(emit, rng, roots)
    garden(emit, rng, site_plan["features"]["surfaces"], h)
    with np.load(out / "forest_points.npz") as forest_points:
        forest(emit, forest_points)
