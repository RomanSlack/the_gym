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


def grid(emit, x, y, z, rgb, kind, keep, rough=.84, woodland=None):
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
        v = vertices(p, n, rgb, kind, rough)[used]
        if woodland is not None:
            v[:,10] = woodland.ravel()[used]
        emit(v, remap.astype(np.uint32), None)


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


def crown(index, detail, clearance=0.):
    """Spruce droops toward a deep skirt. Scots pine branches lift into a shorter crown."""
    rng = np.random.default_rng(index + 101)
    h = [16, 15, 17, 14, 18, 13, 14, 13, 15, 12, 3, 2.2, 3.8][index]
    pine = 6 <= index < 10
    radius = (.16 if pine else .12) * h + .6
    base = rng.uniform(.48, .63) if pine else rng.uniform(.08, .22)
    base = max(base, clearance / h)
    tint = np.array([.074, .113, .042] if pine else [.067, .097, .038]) * rng.uniform(.74, 1.22)
    wood = np.array([.16, .073, .031] if pine else [.091, .061, .039])
    parts = []
    sides = [4, 6, 9, 12][detail]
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
    count = [20, 62, 115, 97][detail]
    t = np.arange(count)[:, None] / count
    az = np.arange(count)[:, None] * 2.39996 + rng.uniform(-.41, .41, t.shape)
    up = np.array([0., 0., 1.])
    ray = np.hstack((np.cos(az), np.sin(az), 0*t))
    side = np.cross(up, ray)
    length = radius * rng.uniform(.57, 1.38, t.shape) * (1 - t) ** (.36 if pine else .68)
    root = h * (base + (1 - base) * t) * up
    # More light on the tips than underneath the crown. Low spruce branches droop.
    lift = (.35 if pine else -.19) + .27*t + rng.uniform(-.29,.24,t.shape)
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

    span = length * [.86,.46,.107,.059][detail]
    spray(root, limb, span*side, .84)
    spray(root, limb, .78*span*up, .79)
    if detail >= 2:
        # Bark along the branch axis, visible through the gaps between sprays.
        tip = root + .92*limb
        for w in (side,up):
            w = .008*length*w
            p = np.stack((root-w,root+w,tip-w*.2,tip+w*.2),1)
            parts.append(vertices(p[:,corners],ray[:,None,:],wood*.61,1))
    for sign in (-1, 1):
        for f in np.linspace(.16,.84,[0,2,8,9][detail]):
            a = f + rng.uniform(-.044,.044,t.shape)
            joint = root + a * limb - .28 * length * a * (1.-a) * up
            lateral = sign * side
            drop = rng.uniform(-.62,.29,t.shape) + (.26 if pine else .0)
            extent = length * (1.-.58*a) * rng.uniform(.78,1.14,t.shape)
            shoot = extent * (.51*ray + .43*lateral + drop*up)
            width = [.0,.39,.135,.065][detail] * extent
            twist = rng.uniform(-.88,.88,t.shape)
            # Finer, uneven tips on the outer shoots avoid a comb-like silhouette.
            brightness = rng.uniform(.88,1.35,t.shape)
            if detail == 2 and f > .80:
                spray(joint+.53*shoot, .56*shoot+.121*extent*up, width*.45*(lateral+.6*up), brightness*1.12)
                width *= .78
            spray(joint, shoot, width*(up+twist*lateral), brightness)
            if detail==3:
                # On nearby trees, each side shoot carries 7 thinner hanging twigs.
                # Space the tufts along a visible axis, with a sparse trailing tip.
                for j in range(7):
                    u = (j + rng.uniform(.17,.87,t.shape))/7.
                    V = rng.uniform(-.83,.37,t.shape)*up
                    L = rng.uniform(.45,1.15,t.shape)*extent*(1.-u*.58)
                    twig = L*(.24*(ray+lateral)+.22*(-1)**j*(lateral-ray)+V*.51)
                    width3 = rng.uniform(.036,.091,t.shape)*L
                    spray(joint+u*shoot,twig,width3*(up+.74*twist*lateral),
                          brightness*rng.uniform(.62,1.74,t.shape))

    # Terminal leaders fill the narrow gap above the last side branch.
    leader = .12*h*up
    for w in ([.15*radius,0.,0.],[0.,.15*radius,0.]):
        w = np.array(w)
        p = np.array([h*up-leader-w,h*up-leader+w,h*up-w*.3,h*up+w*.3])
        v = vertices(p[corners],up,tint*1.2,11)
        v[:,9:11] = [[0,0],[1,0],[0,1],[0,1],[1,0],[1,1]]
        parts.append(v)
    return np.vstack(parts)


def clear_of_deck(pos):
    # Stage 6 porch, both landings and the pool steps (construction/sauna.py).
    x,y = pos[:,:2].T
    return ~((x>-25.6)&(x<-13.9)&(y>91.7)&(y<100.2))


def forest(emit, points, features):
    pos = np.stack((points["x"], points["y"], points["z"]), -1)
    distance = np.linalg.norm(pos[:, :2], axis=1)
    # The downstream gorge has eye-level forest in the foreground as well.
    gorge = np.hypot(pos[:,0]-3, pos[:,1]+88)
    distance = np.where(gorge < 60, np.minimum(distance, gorge*1.45), distance)
    distance = np.where(gorge<37.,gorge,distance)
    # Give the pool the same near and middle crown meshes as the gorge.
    pond = np.hypot(pos[:,0]+17,pos[:,1]-96)
    distance = np.minimum(distance, pond*1.45)
    # Same crown exclusion around the mound as construction/sauna.keep_trees.
    distance[(pos[:,0]>-31)&(pos[:,0]<-12)&(pos[:,1]>89)&(pos[:,1]<105)] = -1.
    variants = points["index"]
    matrices = transforms(pos, points["rot"], points["scale"][:, None])
    # Keep the survey beyond the near field. Tile it so a narrow view can
    # reject whole stands before visiting the individual trees.
    tile = np.floor((pos[:, :2] + 1000.) / 250.).astype(int)
    cell = tile[:, 0] + 8 * tile[:, 1]
    for index in np.unique(variants):
        chosen = (variants == index) & (distance >= 485)
        tree, remap = np.unique(crown(index, 0), axis=0, return_inverse=True)
        for key in np.unique(cell[chosen]):
            emit(tree, remap.ravel(), matrices[chosen & (cell == key)], batch_kind=40)

    # Keep the stem and leader, but allow headroom for walkers under
    # drooping spruce sprays. Use the same crown base for both meshes.
    path = features["sauna_path"]
    x,y = np.array(path["points"]).T
    beside = (pos[:,1]>y[0]-1)&(pos[:,1]<y[-1]+1)&(variants<6)
    beside &= np.abs(pos[:,0]-np.interp(pos[:,1],y,x)) < path["width"]/2+3.2
    # Encode the trimmed variants separately without moving any tree.
    groups = [(i, False) for i in np.unique(variants)] + [(i, True) for i in np.unique(variants[beside])]
    # The cache defines the finest available mesh. The renderer blends the pair.
    for detail, (lo, hi) in enumerate([(180, 485), (95, 180), (37, 95), (0,37)]):
        for index, trimmed in groups:
            chosen = (variants == index) & (beside == trimmed) & (lo <= distance) & (distance < hi)
            if chosen.any():
                clearance = 4.65 if trimmed else 0.
                tree = crown(index, detail, clearance)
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
                        if detail>=2:
                            # Detailed branches only contribute to the main camera and
                            # shadows. The rippled half-size mirror uses the same trees
                            # and transforms with the middle tier of shoots.
                            emit(tree,indices,group,batch_kind=16)
                            mirror = crown(index,1,clearance)
                            emit(mirror,np.arange(len(mirror),dtype=np.uint32),group,batch_kind=15)
                        else:
                            emit(tree,indices,group)


def cliffs(emit, h, water, voids):
    """Trace each exposed bank on horizontal contours, then fracture the continuous face."""
    yy = np.arange(-94., 39., .048)
    zz = np.arange(-16.5, 3., .048)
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

        # Stepped cross joints truncate shallow beds. Each exposed face
        # follows a plane between fractures, with offsets on several scales.
        coarse = field(3.4)
        chips = field(.135)
        bed = z+.065*x-.26*y-.18*np.sin(.19*y)
        def fault(u,spacing,wear):
            # One side of each split is recessed. The narrow gap weathers
            # faster than the face and carries a shadow even under skylight.
            edges = np.cumsum(rng.uniform(.35,1.7,int(260/spacing)))*spacing-130.
            k = np.searchsorted(edges,u)
            t = (u-edges[k-1])/(edges[k]-edges[k-1])
            # Resolve the step in metres on both sides of the split. Sampling
            # a discontinuous height here makes diagonal shelves look like stairs.
            d = (t-(t>.5))*(edges[k]-edges[k-1])
            ramp = np.clip(.5+d/.14,0,1)
            return t-.5+(d>=0)-ramp-wear*np.maximum(0.,1.-abs(d)/.17)
        u = y+.67*z+.36*coarse+.042*field(.65)+.009*chips
        v = bed+.17*field(2.3)+.026*field(.45)+.007*chips
        shear = .35*field(2.1)+.15*field(.8)
        strata = fault(v+.23*shear,2.88,.17)
        joints = fault(u+.13*shear,3.23,.17)
        ledge = fault(v-.19*shear,1.23,.21)
        split = fault(.67*z+.52*y+.22*field(2.15)+.04*field(.46),1.64,.22)
        relief = (.35+.28*shear)*strata+(.32-.27*shear)*joints
        # Secondary splits die out across the more intact faces.
        relief += .23*np.clip(field(1.6)+.12,0,1)*ledge+.21*np.clip(field(1.1)+.09,0,1)*split
        # Resolve the split over a few centimetres to suppress grid stairs.
        # Edges spall in patches, leaving the interior planes intact.
        broken = np.clip(3.*np.abs(relief)-.18,0.,1.)
        depth = np.clip(.95+.34*coarse+ndimage.gaussian_filter(relief,.48)
                        +(.009+.035*broken)*chips,.095,1.9)
        recess = np.maximum(0.,ndimage.gaussian_filter(depth,7.)-depth)
        # Embed the perimeter under the existing terrain, raising an uneven rim
        # where the wall crests so the rock does not terminate in a straight line.
        taper = ndimage.gaussian_filter(np.minimum(1.,ndimage.distance_transform_edt(active)*.19),1.15)
        top = ndimage.gaussian_filter1d(np.max(np.where(active,z,-17.),axis=1),2.4)[:,None]
        crest = np.clip(1.-(top-z)*.52,0.,1.)*taper
        p = np.stack((x-sign*((depth+.12)*taper-.12), y,
                      z+crest*np.clip(.34+.24*coarse+.07*chips,0.,.9)), -1)
        dy,dz = np.gradient(ndimage.gaussian_filter(p,(.51,.51,0)),axis=(0,1))
        n = -sign * np.cross(dy,dz)
        n /= np.maximum(1e-7,np.linalg.norm(n,axis=-1,keepdims=True))
        light = np.clip(.81+.048*coarse+.023*chips+.14*strata-1.15*recess,.39,1.12)
        moss = np.clip(.39*field(.75)+.12*chips + .31*n[...,2]+.45*crest-.39,0.,1.)
        # Wet rock and crevices below the pool receive less light.
        surface = water[(yy+1000).astype(int),(centre+1000).astype(int)][:,None]
        damp = np.clip((surface+.31-z+.13*chips)*1.7,0,1)
        rgb = np.array([.107,.104,.103]) * light[...,None]
        rgb *= 1. - damp[...,None]*.48
        rgb += (np.array([.056,.074,.021])-rgb) * (moss*(1.-damp))[...,None]
        rim = p[active & (crest>.43) & (n[...,2]>.42) & (z>surface+1.)]
        if len(rim):
            grasses(emit,np.random.default_rng(744+sign),rim[::14])
        ledges = p[active & (n[...,2]>.57) & (z>surface+.48) & (moss>.31)]
        plants = np.random.default_rng(101+sign)
        if len(ledges):
            roots = ledges[plants.choice(len(ledges),len(ledges)//46,replace=False)]
            scatter(emit,fronds(plants,True),transforms(roots,plants.uniform(0,6.28,len(roots)),plants.uniform(.3,1.,(len(roots),1))))
            grasses(emit,plants,roots)
            grass = p[active & (n[...,2]>.61) & (z>surface+.29) & (moss>.10)]
            grasses(emit,plants,grass[::19])
        # Short, dense tussocks live in the damp seam above the splash line.
        pockets = p[active & (n[...,2]>.46) & (z>surface+.35) & (moss>.22)]
        if len(pockets):
            grasses(emit,plants,pockets[::7],.39)
        # Rockfall collects in pockets at the foot of the cut. Place chips
        # on the wet contour and leave the designed spillway and voids open.
        toe = np.argmin(abs(z-surface),axis=1)
        row = np.arange(len(yy))
        exposed = active[row,toe] & (yy<31.) & (np.sin(.63*yy+sign)+.55*np.sin(2.3*yy)>.5)
        foot = p[row,toe][exposed]
        debris = np.random.default_rng(492+sign)
        if len(foot):
            blocks = foot[debris.random(len(foot))<.61].copy()
            size = debris.uniform(.11,.66,(len(blocks),1))**1.25
            blocks[:,0] -= sign*debris.uniform(.35,1.63,len(blocks))
            blocks[:,1] += debris.normal(0,.12,len(blocks))
            blocks[:,2] -= debris.uniform(.15,.59,len(blocks))*size[:,0]
            keep = np.ones(len(blocks),bool)
            for (x0,y0,x1,y1),low,high in voids:
                keep &= ~((blocks[:,0]>x0-.8)&(blocks[:,0]<x1+.8)&(blocks[:,1]>y0-.8)&(blocks[:,1]<y1+.8)
                          &(blocks[:,2]>low-.8)&(blocks[:,2]<high+.8))
            granite(emit,debris,blocks[keep],size[keep]*[.91,1.31,.76])
        v = vertices(p,n,rgb*.81,12)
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
        mesh = facets(pts, faces, rgb*.57, 12)
        # Round off the cut edges of loose talus.
        normals = np.zeros_like(pts)
        ids = np.ravel(faces)
        np.add.at(normals,ids,mesh[:,3:6])
        normals /= np.linalg.norm(normals,axis=1,keepdims=True)
        mesh[:,3:6] += 1.6*normals[ids]
        pick = slice(k, None, 8)
        scatter(emit, mesh, transforms(xyz[pick], rng.uniform(-.6,.6,len(xyz[pick])), size[pick]))


def grasses(emit, rng, roots, scale=1.):
    tufts = []
    for i in range(25):
        a = i*2.39996
        d = np.array([np.cos(a), np.sin(a), 0])
        side = np.array([-d[1], d[0], 0])
        base = d * rng.uniform(0,.09)
        tip = base + d * rng.uniform(.06,.21) + [0,0,rng.uniform(.13,.41)]
        rgb = np.array([.16,.21,.042]) * rng.uniform(.63,1.36)
        tufts.append(facets([base - .011*side, base + .011*side, tip], [(0,1,2)], rgb, 10))
    scatter(emit, np.vstack(tufts), transforms(roots, rng.uniform(0,6.28,len(roots)), scale*rng.uniform(.55,1.3,(len(roots),1))))


def turf(emit, elements):
    """Clumps on actual planted footprints, including recessed core cutouts."""
    import shapely as sh
    rng = np.random.default_rng(3819)
    roots = []
    for e in elements:
        if e.get("material") != "sod":
            continue
        plot = sh.box(*e["rect"])
        for hole in e.get("holes",[]):
            r = hole["rect"]
            plot = plot.difference(sh.Polygon(r) if isinstance(r[0],list) else sh.box(*r))
        # Jitter a grid so random gaps never expose a bald centre.
        x0,y0,x1,y1 = plot.bounds
        grid = np.mgrid[x0+.21:x1:.41,y0+.21:y1:.41].reshape(2,-1)
        x,y = grid+rng.uniform(-.068,.068,grid.shape)
        keep = sh.contains_xy(plot.buffer(-.16),x,y)
        roots.append(np.c_[x[keep],y[keep],np.full(keep.sum(),e["z"][1]-.012)])
    pos = np.vstack(roots)
    x,y = pos[:,:2].T
    patch = ndimage.map_coordinates(rng.normal(size=(63,63)),[(x+46)*.62,(y+46)*.62],order=3)
    scale = np.ones_like(pos)
    scale[:,2] = np.clip(.92+.26*patch+rng.normal(0,.15,len(pos)),.43,1.58)
    mats = transforms(pos,rng.uniform(0,2*np.pi,len(pos)),scale)
    for j in range(5):
        # Tall blades define the skyline. Finer blades fill the gaps up close.
        for kind,count in [(23,21),(24,142)]:
            blades = []
            for i in range(count):
                a = i*2.39996
                d = np.array([np.cos(a),np.sin(a),0])
                seed = i==0 and kind==23 and j%2==0
                h = rng.uniform(.28,.45) if seed else rng.uniform(.09,.30 if kind==23 else .21)
                base = d*np.sqrt(rng.random())*.294
                side = np.array([-d[1],d[0],0])*(.005 if seed else rng.uniform(.003,.009))
                bend = d*rng.uniform(.03,.17)
                mid = base+.23*bend+[0,0,.64*h]
                tip = base+bend+[0,0,h]
                color = np.array([.16,.209,.043])*rng.uniform(.69,1.14)
                if kind==23 and not seed:
                    blade = facets([base-1.55*side,base+1.55*side,tip],[(0,1,2)],color,kind)
                else:
                    blade = facets([base-side,base+side,mid-.62*side,mid+.62*side,tip],
                                   [(0,1,2),(1,3,2),(2,3,4)],color,kind)
                blade[:,6:9] *= (.23+blade[:,2:3]/h)
                blades.append(blade)
                if seed:
                    # Narrow oat-like spikelets alternate along the stalk.
                    for k in range(7):
                        start = tip-(.38-.058*k)*(tip-mid)
                        end = start+.18*(tip-mid)+(-1)**k*(2.3-.22*k)*side
                        blades.append(facets([start-.46*side,start+.46*side,end],
                                             [(0,1,2)],[.36,.285,.12],kind))
            scatter(emit,np.vstack(blades),mats[j::5])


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


def forest_grass(emit, ground, available, patches, cover):
    """One square metre of tufted grass follows the local ground tangent."""
    rng = np.random.default_rng(764)
    gy,gx = np.gradient(ground)
    j,i = np.nonzero(available)
    pos = np.c_[i-87.5,j-119.5,ground[j,i]-.025]
    height = np.clip(1.04+.31*patches[j,i]-.51*cover[j,i],.38,1.45)
    scale = np.ones_like(pos)
    scale[:,2] = height
    mats = transforms(pos,rng.uniform(0,2*np.pi,len(pos)),scale)
    mats[:,2,:2] = gx[j,i,None]*mats[:,0,:2]+gy[j,i,None]*mats[:,1,:2]
    for variant in range(4):
        blades = []
        for tuft in range(18):
            root = np.r_[rng.uniform(-.49,.49,2),0.]
            h = rng.uniform(.105,.34)
            color = np.array([.121,.162,.034])*rng.uniform(.64,1.14)
            if tuft%6==0:
                color = np.array([.183,.127,.046])
            for k in range(16):
                a = k*2.39996
                d = np.array([np.cos(a),np.sin(a),0])
                side = np.array([-d[1],d[0],0])*rng.uniform(.004,.011)
                base = root+d*rng.uniform(0,.11)
                tip = base+d*rng.uniform(.055,.205)+[0,0,h*rng.uniform(.58,1.28)]
                if k%4 == 0:
                    mid = .5*(base+tip)+[0,0,.28*h]-.026*d
                    blade = facets([base-side,base+side,mid-.67*side,mid+.67*side,tip],
                                   [(0,1,2),(1,3,2),(2,3,4)],color,26)
                else:
                    blade = facets([base-side,base+side,tip],[(0,1,2)],color,26)
                blade[:,6:9] *= .21+.84*np.clip(blade[:,2:3]/h,0,1.)
                blades.append(blade)
        scatter(emit,np.vstack(blades),mats[variant::4])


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
    forest_grass(emit,ground,available,patches,cover)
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
                bank = patch[abs(patch[:,0])<17]
                grasses(emit,rng,np.repeat(bank,4,axis=0)+rng.uniform([-.22,-.22,0],[.22,.22,0],(4*len(bank),3)))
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


def spillways(stations):
    """Use the same sill profile for the rock mesh and the GPU water inlets."""
    rng = np.random.default_rng(1716)
    stations = sorted(stations, key=lambda row: -row["y"])
    for a, b in zip(stations, stations[1:]):
        drop = a["water"] - b["water"]
        if drop <= 2 or a["y"] - b["y"] >= 6:
            continue
        center = .5*(a["x"]+b["x"])
        hw = a["half_bed"]
        lobes = hw*np.array([-.72,-.25,.16,.66])
        knots = np.linspace(-hw-1,hw+1,29)
        notches = rng.uniform(-.22,.24,len(knots))
        flow = np.exp(-((knots[:,None]-lobes)/[.74,.94,.34,.72])**2).max(1)
        crest = a["water"]+.18-.35*flow+.72*notches
        lip = a["y"]+.09+notches
        yield center, hw, a, b, knots, lip, crest, flow


def inlets(stations):
    sources = []
    for center, hw, a, b, knots, lip, crest, flow in spillways(stations):
        # Equal-volume parcels. Allocate more of them to the deeper notches.
        x = np.linspace(-hw, hw, 1024)
        cdf = np.cumsum(np.interp(x, knots, flow)**1.5 + .002)
        u = np.interp((np.arange(256)+.5)*cdf[-1]/256, cdf, x)
        flux = np.interp(u, knots, flow)
        z = np.interp(u, knots, crest)
        y = np.interp(u, knots, lip)
        speed = 2.08 + 1.28*flux + .24*np.sin(5.*u)
        sources.append(dict(origin=[center-6, a["y"]-6, b["water"]],
                            jets=np.stack((6+u, y-a["y"]+6, z-b["water"], speed), axis=1).tolist()))
    return sources


def falls(emit, stations):
    rng = np.random.default_rng(34782)
    for center, hw, a, b, knots, lip, crest, _ in spillways(stations):
        # A jagged wet rock sill closes the gap to the last flat upstream row.
        xx,tt = np.meshgrid(np.linspace(-hw-1,hw+1,141),np.linspace(0.,1.,96))
        rock = ndimage.gaussian_filter(rng.normal(0,1,xx.shape),(5,3))
        top = np.interp(xx,knots,crest)
        zz = top+tt*(b["water"]-.35-top)
        yy = np.interp(xx,knots,lip)-.47*tt+rock*1.8
        wall = np.stack((xx+center,yy,zz),-1)
        upstream = wall[:1].copy()
        upstream[:,:,1] = a["y"]+.68
        upstream[:,:,2] = a["water"]-.08
        wall = np.vstack((upstream,wall))
        dz,dx = np.gradient(wall,axis=(0,1))
        v = vertices(wall,np.cross(dz,dx),[.084,.079,.069],12,.34)
        j,i = np.indices(wall[:-1,:-1,0].shape)
        stride = xx.shape[1]
        emit(v,(j*stride+i)[...,None]+[0,stride,1,1,stride,stride+1],None)


def kulpen(emit, archive, grade, axis, half):
    """Stage 6 surfaces in project coordinates, with live viewer materials."""
    finishes = {
        "tarred_timber": (43,[.022,.018,.015]), "stamp_wood": (43,[.105,.068,.046]),
        "glulam_spruce": (1,[.38,.24,.136]), "clt_natural": (1,[.26,.16,.087]),
        "oak_slat": (1,[.28,.162,.081]), "log_pine": (1,[.22,.135,.07]),
        "decking_kebony": (1,[.144,.119,.094]), "birch_endgrain": (1,[.38,.224,.108]),
        "birch_split": (1,[.28,.18,.089]), "birch_bark_real": (1,[.246,.217,.182]),
        "aspen_light": (1,[.374,.25,.147]), "aspen_thermo": (1,[.195,.095,.043]),
        "soapstone": (41,[.037,.035,.033]), "sauna_stones": (41,[.029,.028,.027]),
        "granite_split": (41,[.098,.089,.077]), "concrete": (41,[.139,.129,.114]),
        "slate_floor": (41,[.049,.042,.034]), "pool_boulders": (41,[.093,.081,.066]),
        "terrain_finished": (6,[.05,.068,.022]), "sod_natural": (25,[.058,.089,.021]),
        "blackened_steel_d": (2,[.018,.017,.017]), "felt_black": (2,[.014,.012,.011]),
        "membrane": (2,[.019,.018,.017]), "brass_accent": (2,[.32,.19,.076]),
        "arch_glass": (7,[.85,.88,.89]), "glass_bronze": (7,[.63,.41,.25]),
        "tub_water": (2,[.028,.06,.057]), "water_running": (2,[.12,.17,.175]),
        "robe_terry": (2,[.52,.49,.45]), "towel_white": (2,[.57,.54,.49]),
        "fire_glow": (8,[2.,.44,.045]), "opal_glass": (8,[1.1,.69,.33]),
        "bench_line": (8,[.86,.46,.21]), "step_line": (8,[.8,.45,.19]),
    }
    rng = np.random.default_rng(16098)
    for j,(name,material) in enumerate(archive["names"]):
        points, ix = archive[f"v{j}"],archive[f"i{j}"]
        k,rgb = finishes.get(material,(2,[.088,.067,.047]))
        v = vertices(points[:,:3],points[:,3:],rgb,k,.06 if k==7 else .81)
        # Stage 6 exports the lining and deck as split-normal box faces.
        # Measure each quad so the grain and edge profile follow the real cut.
        if name.startswith("KU-inside_aspen") or material == "decking_kebony":
            faces = ix.reshape(-1,6)
            xyz = v[faces,:3]
            lo,hi = xyz.min(1),xyz.max(1)
            size = hi-lo
            axes = size.argsort(axis=1)
            across = axes[:,1]
            rows = np.arange(len(size))
            width = size[rows,across]
            v[faces,9] = (xyz-lo[:,None,:])[rows[:,None],np.arange(6),across[:,None]]
            v[faces,10] = width[:,None]
            v[:,11] = 46 if material=="decking_kebony" else 45
            tint = np.random.default_rng(j).uniform(.88,1.11,len(faces))*np.where(width<.04,.38,1.)
            v[faces,6:9] *= tint[:,None,None]
        if name == "KU-envelope_granite_split":
            # Courses are split-normal prisms with coplanar triangle pairs.
            faces = ix.reshape(-1,6)
            v[faces,9:11] = np.array([[-1,-1],[1,-1],[1,1],[-1,-1],[1,1],[-1,1]])
            tint = np.random.default_rng(j).uniform(.69,1.19,len(faces))
            v[faces,6:9] *= tint[:,None,None]
            v[:,11] = 47
        if name == "terrain_kulpen":
            x,y,z = v[:,:3].T
            u = y.clip(83.5,91.5)
            d = np.abs(x-axis(u))
            # Bed only the approach. Preserve the original mound and deck cut.
            weight = np.clip((half+.52-d)/.31,0,1)*(y<92.)
            z[:] += weight*(grade(u)-.068-z)
            v[:,10] = np.clip((d-half)/.47,0,1)
        if k in (6,25):
            # Sample the actual roof planes and berm, including the hip.
            tri = v[ix,:3]
            cross = np.cross(tri[:,1]-tri[:,0],tri[:,2]-tri[:,0])
            area = np.maximum(0.,cross[:,2])*.5
            ids = rng.choice(len(area),size=int(area.sum()*(62 if k==25 else 13)),p=area/area.sum())
            a,b,c = tri[ids].transpose(1,0,2)
            t = rng.random((len(a),2))
            t[t.sum(1)>1] = 1-t[t.sum(1)>1]
            p = a+(b-a)*t[:,:1]+(c-a)*t[:,1:]
            if k==6:
                x,y,z = p.T
                walk = (y<92.1)&(np.abs(x-axis(y.clip(83.5,91.5)))<half+.24)
                p = p[(z>-1.46)&~walk&clear_of_deck(p)]
                # The bank continues to the submerged root line. Keep the
                # planted edge clear of the flume and the stone swimming steps.
                shore = p[(p[:,2]<.4)&(p[:,0]>-23.)]
                shore = shore[(shore[:,1]<93.)|(shore[:,1]>95.4)]
                grasses(emit,rng,shore-[0,0,.014],1.48)
                # Patchy ferns and bilberry interrupt the continuous grass.
                x,y,z = shore.T
                cover = np.sin(3*x+np.sin(6*y))+np.cos(2*y-.7*x)
                plants = shore[(z>-1.26)&(cover>-.35)][::3]
                for fern,roots in [(True,plants[::2]),(False,plants[1::2])]:
                    mats = transforms(roots,rng.uniform(0,6.28,len(roots)),rng.uniform(.86,1.8,(len(roots),1)))
                    scatter(emit,fronds(rng,fern),mats)
            grasses(emit,rng,p-[0,0,.028],.8 if k==25 else 1.)
        # Keep original board materials out of the forest bark remap.
        emit(v,ix,None,batch_kind=k if k in (7,8) else 44)


def sauna_walk(emit, project, features, h, x, y, z, colour, woodland):
    """Grade the stone walk on the model alignment and meet both thresholds."""
    from scipy.interpolate import PchipInterpolator

    route = features["sauna_path"]
    layout = json.loads((project/"model/layouts/sauna.json").read_text())
    front = 92.
    half = route["width"]/2
    px, py = np.array(route["points"], float).T
    height = ndimage.map_coordinates(h, [py+999.5,px+999.5], order=1)
    height[0], height[-1] = .015, layout["levels"]["landing"]
    axis = PchipInterpolator(py, px)
    grade = PchipInterpolator(py, height)
    u = np.clip(y,py[0],py[-1])
    d = np.abs(x-axis(u))
    active = (y>=py[0]) & (y<=front+.5) & (d<half+1.7)
    # Leave the subgrade just under the stone, with a gravel drain on each side.
    blend = np.clip((half+1.7-d)/.9,0,1)*active
    z += (grade(u)-.068-z)*blend
    toe = np.clip((d-half-.09)/.59,0,1)
    colour[active] = np.array([.048,.043,.034])+toe[active,None]*[-.012,.009,-.016]
    woodland[active] = toe[active,None]
    rng = np.random.default_rng(16097)
    pieces = []

    def face(points, rgb, kind):
        pieces.append(facets(points,[(0,1,2),(0,2,3)],rgb,kind))

    def block(bottom, top, rgb, kind):
        face(top,rgb,kind)
        if kind == 42:
            pieces[-1][:,9:11] = [[0,0],[1,0],[1,1],[0,0],[1,1],[0,1]]
        for j in range(4):
            i = (j+1)%4
            face([bottom[j],bottom[i],top[i],top[j]],rgb,41 if kind == 42 else kind)

    def box(x0,y0,z0,x1,y1,z1,rgb,kind):
        base = np.array([[x0,y0,z0],[x1,y0,z0],[x1,y1,z0],[x0,y1,z0]])
        block(base,base+[0,0,z1-z0],rgb,kind)
        face(base[::-1],rgb,kind)

    def point(t, offset, lift=0.):
        a = min(t,py[-1])
        return np.array([axis(a)+offset,t,grade(a)+lift])

    # Stagger the longitudinal joints. Each quarried slab has a small arris,
    # a recessed bed and a different mineral grain.
    stops = np.linspace(py[0],front,round((front-py[0])/.57)+1)
    for j,(a,b) in enumerate(zip(stops, stops[1:])):
        split = (-.31,.18,-.09,.36)[j%4]*half
        for left,right in [(-half,split),(split,half)]:
            rgb = np.array([.084,.079,.068])*rng.uniform(.72,1.24)
            def corners(gap, lift):
                return np.array([point(t,s,lift) for t,s in [
                    (a+gap,left+gap),(a+gap,right-gap),(b-gap,right-gap),(b-gap,left+gap)]])
            edge = corners(.004,-.005)
            block(edge-[0,0,.13],edge,rgb*.66,41)
            block(edge,corners(.009,0.),rgb,42)

    # Recessed path lights and a rough margin of small split stones.
    metal = [.025,.024,.021]
    for t in np.arange(py[0]+3.,front-2.,8.6):
        a,b,c = point(t,-half-.22)
        box(a-.05,b-.075,c-.18,a+.05,b+.075,c+.39,metal,2)
        box(a+.05,b-.05,c+.245,a+.053,b+.05,c+.282,[1.1,.62,.27],8)
        box(a+.05,b-.075,c+.282,a+.082,b+.075,c+.303,metal,2)

    roots = []
    for side in [-1,1]:
        for t in rng.uniform(py[0]+.4,py[-1]-1.,790):
            root = point(t,side*(half+rng.uniform(.17,.81)),-.085)
            if rng.random() < .58+.34*np.sin(t*1.31+side):
                roots.append(root)
        for t in rng.uniform(py[0],py[-1],1450):
            root = point(t,side*(half+rng.uniform(.04,.27)),-.068)
            scale = rng.uniform(.008,.046)
            stone = np.array([[-1,0,0],[0,-.7,.12],[.8,0,.05],[0,.91,0],[.12,.18,.7]])
            pieces.append(facets(root+stone*scale,[(j,(j+1)%4,4) for j in range(4)],
                                  np.array([.076,.07,.059])*rng.uniform(.5,1.6),41))
    for j in range(3):
        pos = np.array(roots[j::3])
        scatter(emit,fronds(rng, j==1),transforms(pos,rng.uniform(0,6.28,len(pos)),
                                                   rng.uniform(.51,1.06,(len(pos),1))))

    mesh = np.vstack(pieces)
    emit(mesh, np.arange(len(mesh)), None, batch_kind=41)
    with np.load(project/"construction/out/live/kulpen.npz") as archive:
        kulpen(emit,archive,grade,axis,half)


def build(root, emit):
    """Emit terrain, river, bank geometry and forest into the viewer's mesh writer."""
    rv = root / "terrain/out/ravine"
    out = root / "construction/out"
    h = np.load(out / "finished_1m.npy", mmap_mode="r")
    water = np.load(rv / "water_1m.npy", mmap_mode="r")
    rock = np.load(rv / "rock_1m.npy", mmap_mode="r")
    flags = np.load(rv / "features_1m.npy", mmap_mode="r")
    voids = json.loads((out / "voids.json").read_text())
    model = json.loads((root / "model/building.json").read_text())
    site_plan = model["site"]
    turf(emit,model["elements"])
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
        # Filter after sampling so the planting elsewhere keeps its original seed sequence.
        def plant(verts, indices, mats):
            emit(verts, indices, mats[clear_of_deck(mats[:,:3,3])])
        understory(plant,h,flags,water,rock,voids,site_plan,sr)
    colour[(feature & (32|256)) != 0] = [.085,.064,.042]
    colour[(feature & (1024|2048)) != 0] = [.138,.12,.094]
    sauna_walk(emit,root,site_plan["features"],h,x,y,z,colour,woodland)
    colour[(feature & (1|8)) != 0] = [.062,.060,.056]
    colour[np.isfinite(water[ij])] = [.092,.084,.061]
    colour *= rng.uniform(.74,1.19,z.shape)[...,None]
    # Original 25 cm stage 6 ground replaces this patch of the metre grid.
    keep = ~(((xs[:-1]>=-37.5)&(xs[1:]<=-7.5))[None,:]
             &((ys[:-1]>=83.5)&(ys[1:]<=110.5))[:,None])
    mid = (z[:-1,:-1] + z[1:,1:])*.5
    for (x0,y0,x1,y1), low, high in voids:
        remove = ((xs[:-1] >= x0) & (xs[1:] <= x1))[None,:] & ((ys[:-1] >= y0) & (ys[1:] <= y1))[:,None]
        keep &= ~(remove & (mid > low) & (mid < high))
    # The trench meets a buried roof here. Never triangulate from the
    # roof down across the portal. The headwall covers this one-cell break.
    portal = site_plan["features"]["garage_ramp"]["tunnel_from_x"]
    keep &= ~(((xs[:-1] < portal) & (xs[1:] >= portal))[None,:]
              & ((ys[:-1] < 2.3) & (ys[1:] > -4.3))[:,None])
    for i in range(0,len(ys)-1,128):
        for j in range(0,len(xs)-1,128):
            s = np.s_[i:i+129,j:j+129]
            grid(emit, x[s], y[s], z[s], colour[s], 6, keep[i:i+128,j:j+128], woodland=woodland[s])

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
    # Replace the terrain raster's steep ramps with the explicit spillways.
    # Carry the pool to the rock face and end the upper reach behind its lip.
    stations = sorted(stations,key=lambda s: -s["y"])
    for a,b in zip(stations,stations[1:]):
        if a["water"]-b["water"] <= 2 or a["y"]-b["y"] >= 6:
            continue
        row = np.searchsorted(wy[:,0],a["y"])
        surface[(wy[:,0]>=b["y"]-1) & (wy[:,0]<a["y"])] = b["water"]
        surface[row] = a["water"]
        wet[row-1] = False
    for i in range(0,len(w)-1,64):
        s = np.s_[i:i+65,:]
        grid(emit, wx[s], wy[s], surface[s], [.019,.122,.109], 4, wet[i:i+64], .072)
    # Exposed boulders at the lower cascade. Match local river elevation.
    brng = np.random.default_rng(23)
    bx = brng.uniform(-3.8,8.5,27)
    by = brng.normal(-67.,2.65,len(bx))
    bz = water[(by+1000).astype(int),(bx+1000).astype(int)]
    valid = np.isfinite(bz)
    sz = brng.uniform(.28,1.19,(len(bx),1))*brng.uniform([.8,.6,.48],[1.4,1.1,.92],(len(bx),3))
    granite(emit,brng,np.c_[bx,by,bz-.63*sz[:,2]][valid],sz[valid])
    falls(emit, stations)
    # Preserve the existing talus and ground cover sequence after retiring
    # the baked ribbons and spray that used this part of the site RNG.
    rng.bit_generator.advance(197450)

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
    near = (points[:,1]>-93) & (points[:,1]<44) & (np.abs(points[:,0])<20)
    keep = ~near | (rng.random(len(points)) < .16)
    size[near] *= [.54,.80,.41]
    granite(emit, rng, points[keep], size[keep])
    lawn = (slope < .46) & ((site & (16|512|4096)) != 0)
    lawn &= (site & ~(16|512|4096)) == 0
    lawn &= np.isnan(water[815:1185,955:1045])
    for (x0,y0,x1,y1), _, _ in voids:
        lawn[int(184+y0):int(187+y1),max(0,int(44+x0)):int(47+x1)] = False
    j,i = np.nonzero(lawn)
    j,i = np.repeat(j,12), np.repeat(i,12)
    row,col = j + rng.uniform(-.5,.5,len(j)), i + rng.uniform(-.5,.5,len(i))
    roots = np.stack((col-44.5,row-184.5,ndimage.map_coordinates(strip,[row,col],order=1,mode="nearest")-.02), -1)
    grasses(emit, rng, roots)
    garden(emit, rng, site_plan["features"]["surfaces"], h)
    with np.load(out / "forest_points.npz") as forest_points:
        forest(emit, forest_points, site_plan["features"])


def needles():
    """One recursively branching spray, with subpixel coverage at each mip level."""
    from PIL import Image, ImageDraw
    rng = np.random.default_rng(274)
    field = Image.new("L", (512, 1024))
    draw = ImageDraw.Draw(field)

    def twig(p, direction, width, depth):
        end = p+direction
        draw.line([tuple(p),tuple(end)],fill=255,width=width)
        if depth==0:
            return
        count = (0,10,8,15)[depth]
        for sign in (-1,1):
            for i in range(count):
                t = (i + rng.uniform(.05,.98))/count
                a = sign*rng.uniform(.38,1.24)
                rotation = np.array([[np.cos(a),-np.sin(a)],[np.sin(a),np.cos(a)]])
                ratio = (.32 if depth==3 else .42)*rng.uniform(.72,1.11)*(1.-.65*t)
                twig(p+t*direction,rotation@direction*ratio,max(1,width//2),depth-1)
    twig(np.array([256.,-2.]),np.array([0.,1020.]),11,3)
    levels = []
    while True:
        levels.append(field.tobytes())
        if field.height==1:
            return b"".join(levels)
        field = field.resize((max(1,field.width//2),field.height//2),Image.Resampling.BOX)
