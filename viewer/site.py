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
    cabin = (x>-25.6)&(x<-20.25)&(y>91.7)&(y<100.2)
    landing = (x>=-20.25)&(x<-13.99)&(y>91.7)&(y<95.88)
    tub = (x>-18.26)&(x<-14.12)&(y>=95.88)&(y<98.86)
    steps = (x>=-13.99)&(x<-11.8)&(y>93.)&(y<95.4)
    return ~(cabin|landing|tub|steps)


def forest(emit, points, features, clearance):
    pos = np.stack((points["x"], points["y"], points["z"]), -1)
    distance = np.linalg.norm(pos[:, :2], axis=1)
    # The downstream gorge has eye-level forest in the foreground as well.
    gorge = np.hypot(pos[:,0]-3, pos[:,1]+88)
    distance = np.where(gorge < 60, np.minimum(distance, gorge*1.45), distance)
    distance = np.where(gorge<37.,gorge,distance)
    # Give the pool the same near and middle crown meshes as the gorge.
    pond = np.hypot(pos[:,0]+17,pos[:,1]-96)
    distance = np.minimum(distance, pond*1.45)
    margin = pond_margin(*pos[:,:2].T)
    nearby = margin<68.
    distance[nearby] = np.minimum(distance[nearby], (margin[nearby]+14)*1.3)
    distance[margin<3.2] = -1.
    # Same crown exclusion around the mound as construction/sauna.keep_trees.
    distance[(pos[:,0]>-31)&(pos[:,0]<-12)&(pos[:,1]>89)&(pos[:,1]<105)] = -1.
    # Only survey trees that obstruct the new alignments need moving.
    d,k = clearance.query(pos[:,:2],distance_upper_bound=5.)
    inside = d<1.44
    direction = pos[inside,:2]-clearance.data[k[inside]]
    pos[inside,:2] += direction*((1.62-d[inside])/np.maximum(d[inside],.001))[:,None]
    variants = points["index"]
    matrices = transforms(pos, points["rot"], points["scale"][:, None])
    # Keep the survey beyond the near field. Tile it so a narrow view can
    # reject whole stands before visiting the individual trees.
    tile = np.floor((pos[:, :2] + 1000.) / 250.).astype(int)
    cell = tile[:, 0] + 8 * tile[:, 1]
    for index in np.unique(variants):
        chosen = (variants == index) & (distance >= 485)
        for trimmed in (True,False):
            group = chosen & ((d<4.6)==trimmed)
            if not group.any():
                continue
            tree, remap = np.unique(crown(index,0,5.4 if trimmed and index<6 else 0.),axis=0,return_inverse=True)
            for key in np.unique(cell[group]):
                emit(tree,remap.ravel(),matrices[group & (cell==key)],batch_kind=40)

    # Keep the stem and leader, but allow headroom for walkers under
    # drooping spruce sprays. Use the same crown base for both meshes.
    path = features["sauna_path"]
    x,y = np.array(path["points"]).T
    beside = (pos[:,1]>y[0]-1)&(pos[:,1]<y[-1]+1)&(variants<6)
    beside &= np.abs(pos[:,0]-np.interp(pos[:,1],y,x)) < path["width"]/2+3.2
    beside |= (d<4.6)&(variants<6)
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


def grasses(emit, rng, roots, scale=1., tint=(.16,.21,.042), width=.011):
    tufts = []
    for i in range(25):
        a = i*2.39996
        d = np.array([np.cos(a), np.sin(a), 0])
        side = np.array([-d[1], d[0], 0])
        base = d * rng.uniform(0,.09)
        tip = base + d * rng.uniform(.06,.21) + [0,0,rng.uniform(.13,.41)]
        rgb = np.array(tint) * rng.uniform(.63,1.36)
        tufts.append(facets([base - width*side, base + width*side, tip], [(0,1,2)], rgb, 10))
    scatter(emit, np.vstack(tufts), transforms(roots, rng.uniform(0,6.28,len(roots)), scale*rng.uniform(.55,1.3,(len(roots),1))))


def triangle_height(z,row,col):
    """Match grid()'s diagonal so stems meet the visible triangle."""
    i,j = col.astype(int),row.astype(int)
    high = (col-i)+(row-j)>1.
    i,j = i+high,j+high
    step = np.where(high,-1,1)
    return (z[j,i]+np.abs(col-i)*(z[j,i+step]-z[j,i])
            +np.abs(row-j)*(z[j+step,i]-z[j,i]))


def roof_growth(x,y):
    # Long banks of wind-scoured turf broken up by individual cushions.
    field = np.random.default_rng(3837).normal(size=(96,96))
    def band(scale):
        return ndimage.map_coordinates(field,[x*scale,y*scale],order=3,mode="grid-wrap")
    swale = ndimage.map_coordinates(field,[.092*x+.13*y,.21*x-.16*y],order=3,mode="grid-wrap")
    return np.clip(.51+.16*swale+.226*band(.31)+.105*band(1.2)+.049*band(3.4),0,1)


def roof_plants(emit,roots,seed):
    """Low rosettes, heather-like sprays and loose groups of flower stems."""
    rng = np.random.default_rng(seed)
    growth = roof_growth(*roots[:,:2].T)
    for habit in range(3):
        patch = (.24,.59,.8)[habit]
        chance = (.52,.31,.17)[habit]*np.exp(-((growth-patch)/.165)**2)
        pick = rng.random(len(roots))<chance
        stems = []
        for i in range((11,7,4)[habit]):
            a = i*2.4
            d = np.array([np.cos(a),np.sin(a),0])
            side = np.array([-d[1],d[0],0])
            length = rng.uniform(.62,1.08)
            tip = length*(d*(.25,.19,.135)[habit]+[0,0,(.132,.31,.53)[habit]])
            if habit:
                for cross in [side,d]:
                    stems.append(facets([-.003*cross,.003*cross,tip-.0016*cross,tip+.0016*cross],
                                        [(0,1,2),(1,3,2)],[.085,.095,.018],48))
            for j in range(1 if habit==0 else 4):
                base = (.19+.17*j)*tip if habit else np.zeros(3)
                leaf = (.059*d+(-1)**j*.06*side+[0,0,rng.uniform(.01,.076)]) if habit else tip
                edge = (.022 if habit else .052)*np.cross(leaf,[0,0,1])/np.linalg.norm(leaf[:2])
                arch = np.array([0,0,.024 if habit else .041])
                lower = base+.32*leaf+.83*arch
                upper = base+.71*leaf+.71*arch
                mid = base+.5*leaf+1.2*arch
                color = np.array([.048,.104,.024] if habit else [.064,.119,.037])*rng.uniform(.62,1.24)
                blade = facets([base,lower-edge,upper-.75*edge,base+leaf,
                                upper+.75*edge,lower+edge,mid],
                               [(6,k,(k+1)%6) for k in range(6)],color,48)
                blade[:,9] = (blade[:,:3]-base)@edge/np.dot(edge,edge)
                blade[:,10] = (blade[:,:3]-base)@leaf/np.dot(leaf,leaf)
                stems.append(blade)
            if habit:
                # Radial florets surround a raised centre on each stalk.
                color = [.37,.125,.148] if habit==1 else [.59,.54,.386]
                rim = np.arange(12)*np.pi/6
                radius = np.tile([1.,.44],6)*(.012 if habit==1 else .021)
                petals = tip+radius[:,None]*(np.cos(rim[:,None])*d+np.sin(rim[:,None])*side+[0,0,.29])
                flower = facets(np.vstack([petals,tip]),[(12,k,(k+1)%12) for k in range(12)],color,48)
                flower[::3,6:9] = [.41,.202,.029]
                stems.append(flower)
        scale = rng.uniform(.73,1.25,pick.sum())*(.68+.69*growth[pick])
        scatter(emit,np.vstack(stems),transforms(roots[pick],rng.uniform(0,6.28,pick.sum()),scale[:,None]))


def roof_flowers(emit,pos,growth):
    # Umbels gather in drifts across the transition between exposed
    # ground and lush pockets. Each flower stem joins its own head.
    flowers = np.random.default_rng(3863)
    drift = roof_growth(-.76*pos[:,1],.92*pos[:,0]+32.)
    mixed = np.clip(1.-abs(growth-.53)*3.5,0,1)
    for pale in (False,True):
        stems = []
        for j in range(6):
            a = 2.4*j
            run = np.array([np.cos(a),np.sin(a),0])
            side = np.cross(run,[0,0,1])
            tip = run*flowers.uniform(.065,.193)+[0,0,flowers.uniform(.31,.48)]
            for axis in (side,run):
                w = .0027*axis
                stems.append(facets([-w,w,tip-.6*w,tip+.6*w],[(0,1,2),(1,3,2)],[.081,.114,.025],48))
            # An irregular rim of small florets rather than a flat disc.
            theta = np.arange(14)*np.pi/7
            r = flowers.uniform(.02,.039,14)*np.tile([1.,.66],7)
            rim = tip+r[:,None]*(np.cos(theta[:,None])*run+np.sin(theta[:,None])*side+[0,0,.28])
            tint = [.53,.474,.265] if pale else [.35,.077,.118]
            head = facets(np.vstack([rim,tip]),[(i,(i+1)%14,14) for i in range(14)],
                          np.array(tint)*flowers.uniform(.65,1.1),48)
            head[:,9:11] = (head[:,:3]-tip)[:,:2]/.039
            stems.append(head)
        chance = np.clip(((drift if pale else 1.-drift)-.69)*3.,0,1)*mixed
        roots = pos[flowers.random(len(pos))<chance]
        scatter(emit,np.vstack(stems),transforms(roots,flowers.uniform(0,6.28,len(roots)),
                                                flowers.uniform(.7,1.26,(len(roots),1))))


def rooflights(emit,elements):
    """Cap the two wide stairwell lights without changing the openings."""
    from viewer.shell import Mesh
    frame = Mesh()
    for e in elements:
        if e["id"] not in ("SKY-W1","SKY-W2"):
            continue
        x,y,u,v = e["rect"]
        z,top = e["z"]
        for a,b in [(x-.027,x+.044),(u-.044,u+.027)]:
            frame.prism("steel_dark",[(a,y),(b,y),(b,v),(a,v)],z-.066,top+.028)
        for m in np.linspace(y,v,7):
            frame.prism("steel_dark",[(x,m-.022),(u,m-.022),(u,m+.022),(x,m+.022)],
                        z-.028,top+.021)
    frame.flush(emit)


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
        lattice = np.mgrid[x0+.21:x1:.41,y0+.21:y1:.41].reshape(2,-1)
        x,y = lattice+rng.uniform(-.166,.166,lattice.shape)
        keep = sh.contains_xy(plot.buffer(-.16),x,y)
        # A shallow continuous layer on top of the structural sod. Taper to
        # the original elevation at the perimeter and every opening.
        xx,yy = np.meshgrid(np.linspace(x0,x1,int((x1-x0)/.22)+2),
                            np.linspace(y0,y1,int((y1-y0)/.22)+2))
        inside = sh.intersects_xy(plot,xx,yy)
        inset = sh.distance(sh.points(xx,yy),plot.boundary)
        growth = roof_growth(xx,yy)
        lift = (.015+.31*growth**1.7)*np.clip(inset/.86,0,1)*inside
        zz = e["z"][1]+lift-.004
        cells = inside[:-1,:-1]&inside[1:,:-1]&inside[:-1,1:]&inside[1:,1:]
        color = [.046,.061,.013]+growth[...,None]*[.082,.091,.024]
        grid(emit,xx,yy,zz,color,25,cells)
        row = (y[keep]-y0)/(yy[1,0]-y0)
        col = (x[keep]-x0)/(xx[0,1]-x0)
        top = triangle_height(zz,row,col)
        roots.append(np.c_[x[keep],y[keep],top-.019])
    pos = np.vstack(roots)
    roof_plants(emit,pos,3812)
    growth = roof_growth(*pos[:,:2].T)
    roof_flowers(emit,pos,growth)
    spray = np.random.default_rng(3839)
    patch = (growth-.5)*3.6
    # Woody low cover gathers on deeper pockets. Leave openings and
    # thinner, drier sod to the lower-growing rosettes.
    scrub = np.clip((patch-.49)*1.3,0,1)*roof_growth(pos[:,1]+18.,pos[:,0]-12.)
    for j in range(3):
        clump = fronds(spray,False)
        clump[:,6:9] *= [[1.08,.87,.77],[.72,.79,.94],[1.45,.94,.85]][j]
        where = pos[j::3][spray.random(len(pos[j::3]))<scrub[j::3]]
        scatter(emit,clump,transforms(where,spray.uniform(0,6.28,len(where)),
                                      spray.uniform(1.12,2.06,(len(where),1))))
    scale = np.ones_like(pos)
    scale[:,2] = np.clip(1.0+.55*patch+rng.normal(0,.22,len(pos)),.54,2.1)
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
                    # Use three splayed groups, rooted independently around
                    # the tuft. Store the lateral offset for the shader.
                    fans = []
                    for sign in (-1,0,1):
                        heading = a+sign*1.81+spray.uniform(-.63,.63)
                        run = np.array([np.cos(heading),np.sin(heading),0])
                        root = .78*base-.099*run
                        half = np.array([-run[1],run[0],0])*spray.uniform(.0038,.0069)
                        peak = root+run*spray.uniform(.175,.339)+[0,0,h*spray.uniform(.61,1.14)]
                        fan = facets([root-half,root+half,peak],[(0,1,2)],
                                     color*spray.uniform(.59,.94),kind)
                        fan[:,9:11] = [-half[:2],half[:2],np.zeros(2)]
                        fans.append(fan)
                    blade = np.vstack(fans)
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


def pond_meadow(emit, p, seed, roof=False):
    """Shared root sites for the short sward and taller, patchy margin."""
    rng = np.random.default_rng(seed)
    x,y,z = p.T
    # Two scales of correlated moisture on both sides of the DEM seam.
    field = ndimage.gaussian_filter(np.random.default_rng(16103).standard_normal((192,192)),2.4,mode="wrap")
    def patch(step):
        return ndimage.map_coordinates(field,[y/step,x/step],order=1,mode="grid-wrap")
    cover = np.clip(.51+2.7*patch(.63)+1.9*patch(.14),0,1)
    water = np.clip((-z-.37)*1.2,0,1)
    height = (.92+.42*cover+.5*water)*rng.uniform(.69,1.22,len(p))
    if roof:
        height *= .47+.68*roof_growth(x,y)
        clear = (np.abs(x+23.35)>.53)|(np.abs(y-96.6)>.53)
        roof_plants(emit,p[clear][::5]-[0,0,.018],seed+1)
    # The viewer bends each triangular blade and shades it from root to tip.
    straw = rng.random(len(p)) < (.064+.42*(1-cover)**2)*(1-water)
    for dry,tint in [(False,(.148,.218,.047)),(True,(.255,.218,.062))]:
        use = straw==dry
        grasses(emit,rng,p[use]-[0,0,.023],height[use,None],tint,.016)
    # Small, uneven islands of seed heads and flowers in the open grass.
    bloom = (z>-.67)&(cover>.59)&(rng.random(len(p))<(.18 if roof else .067))
    for golden in (False,True):
        roots = p[bloom & ((cover>.79)==golden)]
        tops = []
        for j in range(5):
            d = np.array([np.cos(2.4*j),np.sin(2.4*j),0])
            side = np.array([-d[1],d[0],0])
            tip = d*rng.uniform(.046,.185)+[0,0,rng.uniform(.24,.44)]
            tops.append(facets([-.003*side,.003*side,tip],[(0,1,2)],[.17,.22,.038],3))
            rgb = [.83,.51,.029] if golden else [.74,.72,.54]
            rim = [.021*d,.017*side,-.018*d,-.02*side]
            tops.append(facets(tip+np.vstack(([0,0,-.01],rim)),
                               [(0,1,2),(0,2,3),(0,3,4),(0,4,1)],rgb,3))
        scatter(emit,np.vstack(tops),transforms(roots,rng.uniform(0,6.28,len(roots)),rng.uniform(.67,1.26,(len(roots),1))))
    if roof:
        return
    # Keep arching leaves off the steps and the tub rim.
    near_deck = (x>-21)&(x<-13)&(y>91)&(y<99.5)
    # Taller fern patches and low bilberry follow different parts of the slope.
    for fern in (False,True):
        chance = (.037+.17*cover**2+.14*water) if fern else (.135-.09*cover)
        roots = p[(z>-1.36)&~near_deck&(rng.random(len(p))<chance)]
        mats = transforms(roots-[0,0,.016],rng.uniform(0,6.28,len(roots)),rng.uniform(.81,1.64,(len(roots),1)))
        scatter(emit,fronds(rng,fern),mats)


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
            v[:,10] = np.where(y<92.,np.clip((d-half)/.47,0,1),1.)
        if k in (6,25):
            # Sample the actual roof planes and berm, including the hip.
            tri = v[ix,:3]
            cross = np.cross(tri[:,1]-tri[:,0],tri[:,2]-tri[:,0])
            area = np.maximum(0.,cross[:,2])*.5
            ids = rng.choice(len(area),size=int(area.sum()*(59 if k==25 else 18)),p=area/area.sum())
            a,b,c = tri[ids].transpose(1,0,2)
            t = rng.random((len(a),2))
            t[t.sum(1)>1] = 1-t[t.sum(1)>1]
            p = a+(b-a)*t[:,:1]+(c-a)*t[:,1:]
            if k==6:
                x,y,z = p.T
                walk = (y<92.1)&(np.abs(x-axis(y.clip(83.5,91.5)))<half+.24)
                p = p[(z>-1.46)&~walk&clear_of_deck(p)]
            pond_meadow(emit,p,16099+j,roof=k==25)
        # Keep original board materials out of the forest bark remap.
        emit(v,ix,None,batch_kind=k if k in (7,8) else 44)


def walk_axis(route):
    from scipy.interpolate import PchipInterpolator
    x,y = np.array(route["points"], float).T
    # Turn before the wing wall at y 86.5, clear of its granite toe.
    return PchipInterpolator(np.r_[y[:-2],85.9,y[-1]],
                             np.r_[x[:-2],-25.5+route["width"]/2+.42,x[-1]])


def path_samples(points, spacing=.24):
    from scipy.interpolate import CubicHermiteSpline
    p = np.asarray(points)
    s = np.r_[0.,np.cumsum(np.linalg.norm(np.diff(p[:,:2],axis=0),axis=1))]
    curve = CubicHermiteSpline(s,p,np.gradient(p,s,axis=0))
    return curve(np.linspace(0,s[-1],round(s[-1]/spacing)+1))


def paths(features,h):
    """Keep the routed trail, except where later structures occupy the centreline."""
    trail = features["trail"]
    p = np.array(trail["points"])[:,:3]
    # The short hairpin north of the stream doubles back within one
    # tread width. Allow a 4 m turning radius on the outside of the hill.
    bend = np.argmin(np.linalg.norm(p[:,:2]-[-263,837.7],axis=1))
    p[bend-1:bend+2,:2] = [[-264,834],[-261,838],[-257.5,837]]
    north = next(b for b in trail["bridges"] if b["deck_z"]>0)
    a,b = (np.argmin(np.linalg.norm(p[:,:2]-north[k],axis=1)) for k in ("from","to"))
    # The old line crosses the Stage 6 porch. Pass outside the terrain
    # insert, across the walk before the first retaining wall.
    west = np.array([[-24,68],[-31,75],[-37.2,80],[-39.4,86],[-40,99],[-38,110]])
    def ground(xy):
        return np.c_[xy,ndimage.map_coordinates(h,np.array(xy)[:,::-1].T+999.5,order=1)]
    span = np.array([[*north[k],north["deck_z"]] for k in ("from","to")])
    start = np.argmax(p[:,1]>45)
    turn = np.argmax(p[:,1]>65)
    join = np.argmax(p[:,1]>116)
    end = np.where(p[:,1]>63)[0][-1]
    # The east approach doubles back through the garden wall in the old
    # samples. Follow the narrow berm outside the garden to the abutment.
    # The old level is buried in the finished east bank. Rise to meet
    # the new bank over the span, leaving the waterfall channel open.
    landing = 1.68
    runs = [np.vstack([p[start:turn],ground(west),p[join:a],span[0]]),
            np.vstack([span[1],p[b+1:end+1],[13.3,57,1.25],[13.4,51,1.53],[13.2,46.6,landing]])]
    routes = [(path_samples(r),trail["width"]/2) for r in runs]
    # Keep the gravel below the stone walk at both junctions.
    for link in features["paths"]:
        routes.append((path_samples(ground(link["points"])),link["width"]/2))
    from scipy.interpolate import PchipInterpolator
    walk = ground(features["sauna_path"]["points"])
    axis = walk_axis(features["sauna_path"])
    grade = PchipInterpolator(walk[:,1],walk[:,2])
    for r,_ in routes:
        y = np.clip(r[:,1],walk[0,1],walk[-1,1])
        meet = np.clip((4.-np.hypot(r[:,0]-axis(y),r[:,1]-y))/2.,0,1)
        r[:,2] += (grade(y)-.047-r[:,2])*meet
    crossing = [[13.2,46.6],[14.6,39],[13.1,35.6],[10,33.3],[6,33],[-8,33],[-13,35],[-18,40]]
    south = np.vstack([np.c_[crossing,[landing,1.88,1.93,1.91,1.84,.94,.60,.12]],p[start]])
    # Round the tight turn at the far end of the surveyed loop.
    for r,_ in routes:
        taper = np.minimum(np.arange(len(r)),np.arange(len(r))[::-1])
        r += (ndimage.gaussian_filter1d(r,5,axis=0,mode="nearest")-r)*np.clip(taper/12,0,1)[:,None]
    return routes,[path_samples(span,.15),path_samples(south,.15)]


def path_normals(p):
    tangent = np.gradient(p[:,:2],axis=0)
    return np.c_[-tangent[:,1],tangent[:,0]]/np.linalg.norm(tangent,axis=1)[:,None]


def footbridge(emit,p,*,gorge=False):
    """Kebony boards across two longitudinal beams with a continuous handrail."""
    normal = path_normals(p)
    rng = np.random.default_rng(16801)
    boards = []
    distance = np.r_[0.,np.cumsum(np.linalg.norm(np.diff(p,axis=0),axis=1))]
    # Octagonal end sections. Adjacent rail segments share the same cut.
    sides = [(k,(k+1)%8,(k+1)%8+8) for k in range(8)]
    sides += [(a,c,a+8) for a,_,c in sides]
    caps = [(0,k+1,k) for k in range(1,7)]+[(8,k+8,k+9) for k in range(1,7)]

    def eased(box,i,j,offset,width,height,gap,rise,shade):
        post = gap>0
        crossbeam = width>2.
        if post:
            ends = box.reshape(2,4,3)
            w,h = .7*(distance[j]-distance[i]),width
            start,length = box[0,2],height
        elif crossbeam:
            ends = box[[0,4,5,1,3,7,6,2]].reshape(2,4,3)
            w,h = height,distance[j]-distance[i]
            start,length = distance[i],width
        else:
            ends = box[[0,3,7,4,1,2,6,5]].reshape(2,4,3)
            w,h = width,height
            start = distance[min(i,j)]
            length = np.hypot(distance[j]-distance[i],rise)
        radius = min(.012,.115*min(w,h))
        u,v = radius/w,radius/h
        a,b = np.array([(u,0),(1-u,0),(1,v),(1,1-v),(1-u,1),(u,1),(0,1-v),(0,v)]).T
        ring = (ends[:,0:1]+a[:,None]*(ends[:,1:2]-ends[:,0:1])
                +b[:,None]*(ends[:,3:4]-ends[:,0:1]))
        faces = sides+caps if post or crossbeam or rise or i==0 or j==len(p)-1 else sides
        # Keep end grain darker where it takes up moisture.
        shade *= .73 if crossbeam else 1.
        rgb = np.array([.119,.095,.073])*shade
        vertices = facets(ring.reshape(-1,3),faces,rgb,63)
        if len(faces)>len(sides):
            vertices[3*len(sides):,6:9] *= .62
        # Smooth only the bevel strips into the adjacent broad faces.
        normals = vertices[:48,3:6].reshape(2,8,3,3)
        for k in (1,3,5,7):
            left,right = normals[0,k-1,0],normals[0,(k+1)%8,0]
            normals[0,k] = [left,right,right]
            normals[1,k] = [left,right,left]
        uv = np.c_[np.repeat([start,start+length],8),np.tile(a*w+b*h,2)+offset+height*7]
        vertices[:,9:11] = uv[np.ravel(faces)]
        boards.append(vertices)

    def timber(i,j,offset,width,base,top,gap=0.,kind=1,rise=0.):
        edge = p[[i,j]].copy()
        edge += np.array([[gap],[-gap]])*(edge[1]-edge[0])
        corners = edge[[0,1,1,0]]
        corners[:,:2] += normal[[i,j,j,i]]*(offset+width*np.array([-.5,-.5,.5,.5]))[:,None]
        corners[1:3,2] += rise
        if j<i:
            corners = corners[[1,0,3,2]]
        box = np.vstack([corners+[0,0,base],corners+[0,0,top]])
        faces = [(4,5,6),(4,6,7),(0,2,1),(0,3,2)]
        for k in range(4):
            l = (k+1)%4
            faces.extend([(k,l,l+4),(k,l+4,k+4)])
        rgb = np.array([.125,.091,.059] if kind in (1,46) else [.068,.066,.06])*rng.uniform(.81,1.14)
        if gorge and kind==1:
            shade = .31 if top<=-.48 else (.42 if base<-.24 else .69)
            eased(box,i,j,offset,width,top-base,gap,rise,shade)
            return
        if kind==0:
            rgb *= .32
        boards.append(facets(box,faces,rgb,kind))
        if kind==0:
            boards[-1][:,9:11] = [.48,.68]
        if kind==46:
            boards[-1][:,9] = np.tile([0,.143,.143,0],2)[np.ravel(faces)]
            boards[-1][:,10] = .143
            if gorge:
                # Store distance across the walk and offset each plank along the log.
                boards[-1][:,10] = 2.+3*i+np.tile([0,0,2.,2.],2)[np.ravel(faces)]
    for i in range(len(p)-1):
        timber(i,i+1,0,2.,-.075,0,.023,46)
        for side in (-1,1):
            timber(i,i+1,side*.76,.21,-.48,-.075)
            timber(i,i+1,side*.943,.107,1.,1.08)
            timber(i,i+1,side*.943,.054,.43,.49)
            if i%14==0 or i==len(p)-2:
                timber(i,i+1,side*.943,.098,-.24,1.,.15)
    for i in (0,len(p)-9):
        timber(i,i+8,0,2.28,-3.8,-.48,kind=41)
    if gorge:
        # Seats on the two rock shoulders, independent of the long approach decks.
        seats = [int(np.argmin(np.linalg.norm(p[:,:2]-xy,axis=1)))
                 for xy in ((6.65,33.),(-10.3,33.69))]
        for i,d in zip(seats,(1,-1)):
            for row in range(7):
                top = -.48-.38*row
                half = 4+row//3
                width = 2.46+.065*row
                count = 1 if row==0 else 2+row%2
                for k in range(count):
                    timber(i-half,i+half,width*((k+.5)/count-.5),width/count-.012,
                           top-.375,top,kind=41)
            # Raking shores carry a second pair of stringers under the main span.
            j = i+d*32
            for side in (-1,1):
                timber(i+d*3,j,side*.76,.26,-2.42,-2.04,rise=1.62)
                timber(j-1,j,side*.76,.29,-.79,-.075,.08,kind=0)
                for z in (-.62,-.22):
                    timber(j-1,j,side*.76,.33,z-.024,z+.024,.34,kind=0)
            timber(j-1,j+1,0,2.18,-.94,-.73)
        for i in range(seats[0]+30,seats[1]-30):
            for side in (-1,1):
                timber(i,i+1,side*.76,.18,-.78,-.48)
        for i in range(0,len(p)-1,14):
            timber(i,i+1,0,2.09,-.43,-.23)
            for side in (-1,1):
                timber(i,i+1,side*.943,.128,-.215,-.113,.18,kind=0)
    v = np.vstack(boards)
    emit(v,np.arange(len(v)),None,batch_kind=51)


def forest_paths(emit,routes,bridges,xs,ys,z,walk):
    """A crowned mineral tread, irregular shoulders and planted verges."""
    from scipy.spatial import cKDTree
    rng = np.random.default_rng(16802)
    for i,bridge in enumerate(bridges):
        footbridge(emit,bridge,gorge=i==1)
    def height(q):
        col = np.interp(q[...,0],xs,np.arange(len(xs)))
        row = np.interp(q[...,1],ys,np.arange(len(ys)))
        return triangle_height(z,row,col)

    # Keep the metre grid under the path. Blend lateral cuts into the
    # hillside, leaving the already bedded sauna walk untouched.
    for p,half in routes:
        q = p[::2]
        base = np.c_[np.searchsorted(ys,q[:,1]),np.searchsorted(xs,q[:,0])]
        cells = base[:,None,:]+np.mgrid[-4:4,-4:4].reshape(2,-1).T
        j,i = np.unique(cells.reshape(-1,2),axis=0).T
        d,k = cKDTree(p[:,:2]).query(np.c_[xs[i],ys[j]])
        radius = np.maximum(half+.78,1.18*np.maximum(xs[i+1]-xs[i],ys[j+1]-ys[j]))
        fade = 1.-np.clip((d-radius)/1.85,0,1)
        fade *= (np.abs(xs[i]-walk(ys[j]))>1.9)|(ys[j]>92)|(ys[j]<4.5)
        z[j,i] += (p[k,2]-.066-z[j,i])*fade
    # The nearest centreline sample alone can leave the uphill corner
    # of a large terrain triangle protruding at a switchback. Lower only
    # the supporting vertices by the worst measured interference.
    cut = np.zeros_like(z)
    for p,half in routes:
        normal = path_normals(p)
        for across in (-1.14,-.55,0,.55,1.14):
            q = p[:,:2]+normal*(half*across)
            depth = height(q)-p[:,2]+.037
            i = np.searchsorted(xs,q[:,0])
            j = np.searchsorted(ys,q[:,1])
            for dx,dy in [(0,0),(-1,0),(0,-1),(-1,-1)]:
                np.maximum.at(cut,(j+dy,i+dx),depth)
    z -= cut
    for bridge in bridges:
        # Remove earth above the timber, without raising the stream bed.
        q = bridge[::2]
        base = np.c_[np.searchsorted(ys,q[:,1]),np.searchsorted(xs,q[:,0])]
        cells = base[:,None,:]+np.mgrid[-3:3,-3:3].reshape(2,-1).T
        j,i = np.unique(cells.reshape(-1,2),axis=0).T
        d,k = cKDTree(bridge[:,:2]).query(np.c_[xs[i],ys[j]])
        z[j,i] -= np.maximum(z[j,i]-bridge[k,2]+.13,0.)*np.clip(3.4-d,0,1)
    for p,half in routes:
        normal = path_normals(p)
        t = np.arange(len(p))
        edge = ndimage.gaussian_filter1d(rng.normal(size=len(p)),3)*.108
        widths = np.array([-1.82,-1.02,-.74,0,.74,1.02,1.82])
        off = widths*(half+edge[:,None])
        # Independent washouts on each side, with gravel spilling into the bank.
        shoulder = ndimage.gaussian_filter1d(rng.uniform(-1,1,(len(p),2)),2,axis=0)
        off[:,[0,-1]] += shoulder*.62
        off[:,[1,-2]] += shoulder*.36
        xy = p[:,None,:2]+normal[:,None,:]*off[:,:,None]
        top = p[:,2,None]+np.array([-.13,-.024,-.011,0.,-.011,-.024,-.13])
        top[:,[0,-1]] = height(xy[:,[0,-1]])-.019
        xyz = np.dstack([xy,top])
        n = np.cross(np.gradient(xyz,axis=0),np.gradient(xyz,axis=1))
        for a in range(0,len(p)-1,300):
            s = slice(a,a+301)
            v = vertices(xyz[s],n[s],[.136,.106,.074],50)
            v[:,9] = np.tile(widths,len(t[s]))
            j,i = np.indices((len(t[s])-1,6))
            ix = (j*7+i)[...,None]+[0,7,1,1,7,8]
            emit(v,ix,None)
        # Small clusters of fractured stones share the ground-detail fade.
        chips = []
        for _ in range(13):
            shape = np.array([[-1,0,0],[0,-.7,.12],[.8,0,.05],[0,.91,0],[.12,.18,.72]])
            size = rng.uniform(.008,.036)
            colour = np.array([.145,.121,.092])*rng.uniform(.39,1.77)
            chips.append(facets(shape*size+[rng.uniform(-.09,.09),rng.uniform(-.21,.21),-.005],
                                 [(k,(k+1)%4,4) for k in range(4)],colour,38))
        j = np.arange(1,len(p)-1,2)
        side = rng.choice([1,5],len(j))
        mat = transforms(xyz[j,side],np.arctan2(normal[j,1],normal[j,0]),
                         rng.uniform(.67,1.38,(len(j),1)))
        mat[:,2,1] = -np.gradient(p[:,2],.24)[j]*mat[:,2,2]
        batch = np.vstack(chips)
        emit(batch,np.arange(len(batch)),mat,batch_kind=38)
        # Low hooded path lights on the outer verge.
        lamps = []
        for j in range(25,len(p)-8,73):
            x,y = p[j,:2]+normal[j]*(half+.32)
            if -38<x<-24 and y<90:
                continue
            floor = height(np.array([[x,y]]))[0]
            for lo,hi,r,rgb,kind in [(-.19,.39,.061,[.025,.022,.018],2),
                                        (.39,.425,.046,[.86,.44,.17],8),(.425,.46,.07,[.022,.019,.016],2)]:
                box = np.array([[x-r,y-r],[x+r,y-r],[x+r,y+r],[x-r,y+r]])
                points = np.vstack([np.c_[box,np.full(4,floor+h)] for h in (lo,hi)])
                faces = [(4,5,6),(4,6,7)]
                for k in range(4):
                    l = (k+1)%4
                    faces.extend([(k,l,l+4),(k,l+4,k+4)])
                lamps.append(facets(points,faces,rgb,kind))
        if lamps:
            v = np.vstack(lamps)
            emit(v,np.arange(len(v)),None,batch_kind=51)
        j = rng.integers(0,len(p),int(len(p)*2.6))
        side = rng.choice([-1.,1.],len(j))
        width = .14+4.6*rng.random(len(j))**2
        q = p[j,:2]+normal[j]*(side*(half+width))[:,None]
        root = np.c_[q,height(q)-.025]
        root = root[clear_of_deck(root)&~((q[:,0]>16.4)&(q[:,1]>33)&(q[:,1]<60)&(q[:,0]<48.5))]
        grasses(emit,rng,root,np.c_[np.ones((len(root),2)),rng.uniform(.31,.95,len(root))],(.124,.146,.037))
        for k in range(2):
            plants = root[k::6]
            scatter(emit,fronds(rng,k==0),transforms(plants,rng.uniform(0,6.28,len(plants)),
                                                      rng.uniform(.49,1.12,(len(plants),1))))

        # Outside the site planting crop, regenerate the shrub layer in
        # pockets along the route. Keep a clear strip beside the shoulders.
        if p[:,1].max()>120.:
            brush = np.random.default_rng(16806+len(p))
            j = np.flatnonzero(p[:,1]>120.)[::3]
            reach = brush.uniform(2.,10.,len(j))*brush.choice([-1.,1.],len(j))
            bank = p[j,:2]+normal[j]*reach[:,None]
            cover = roof_growth(*bank.T)
            for habit in range(3):
                pick = (cover>.29)&(np.arange(len(j))%3==habit)
                grove = bank[pick]
                if habit==2:
                    # Young spruce in sheltered stands.
                    grove = grove[cover[pick]>.57]
                    v = crown(10,1)
                    scale = brush.uniform(.32,.83,(len(grove),1))
                else:
                    grove = grove.repeat(4,axis=0)+brush.normal(0,.58,(len(grove)*4,2))
                    v = fronds(brush,habit==1)
                    scale = brush.uniform(1.22,2.36,(len(grove),1))
                roots = np.c_[grove,height(grove)-.043]
                mats = transforms(roots,brush.uniform(0,6.28,len(roots)),scale)
                # Cull distant stands as units, as for mature trees.
                cells = np.floor(grove/128.).astype(int)
                keys = cells[:,0]+16*cells[:,1]
                for key in np.unique(keys):
                    scatter(emit,v,mats[keys==key])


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
    axis = walk_axis(route)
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
            if left == -half:
                pieces[-1][:,9] -= 1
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
    stops[1:-1] += rng.uniform(-.085,.085,len(stops)-2)
    for j,(a,b) in enumerate(zip(stops, stops[1:])):
        split = (-1)**j*rng.uniform(.08,.39)*half
        for left,right in [(-half,split),(split,half)]:
            rgb = np.array([.123,.123,.119])*rng.uniform(.78,1.14)
            rgb += rng.uniform(-.006,.006)*np.array([1.,.3,-.59])
            def corners(gap, lift):
                return np.array([point(t,s,lift) for t,s in [
                    (a+gap,left+gap),(a+gap,right-gap),(b-gap,right-gap),(b-gap,left+gap)]])
            edge = corners(.004,-.005)
            block(edge-[0,0,.13],edge,rgb*.66,41)
            block(edge,corners(.009,0.),rgb,42)

    # Recessed path lights and a rough margin of small split stones.
    metal = [.025,.024,.021]
    for t in np.arange(py[0]+3.,front-2.,8.6):
        if 14<t<22 or 67<t<76:
            continue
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
        for t in rng.uniform(py[0],py[-1],4800):
            root = point(t,side*(half+rng.uniform(.015,.3)),-.061)
            scale = rng.uniform(.008,.046)
            stone = np.array([[-1,0,0],[0,-.7,.12],[.8,0,.05],[0,.91,0],[.12,.18,.7]])
            pieces.append(facets(root+stone*scale,[(j,(j+1)%4,4) for j in range(4)],
                                  np.array([.076,.07,.059])*rng.uniform(.5,1.6),41))
    t = rng.uniform(py[0],py[-1]-.6,1750)
    side = rng.choice([-1.,1.],len(t))
    toes = np.c_[axis(t)+side*(half+rng.uniform(.07,.49,len(t))),t,grade(t)-.075]
    grasses(emit,rng,toes,.53,(.105,.125,.031))
    for j in range(3):
        pos = np.array(roots[j::3])
        scatter(emit,fronds(rng, j==1),transforms(pos,rng.uniform(0,6.28,len(pos)),
                                                   rng.uniform(.51,1.06,(len(pos),1))))

    mesh = np.vstack(pieces)
    emit(mesh, np.arange(len(mesh)), None, batch_kind=41)
    # Extend the same vegetation past the 25 cm patch. Sample the two
    # actual mesh triangles per cell, including the steep opposite bank.
    j,i = np.nonzero((x[:-1,:-1]>-44)&(x[:-1,:-1]<15)&(y[:-1,:-1]>20)&(y[:-1,:-1]<123)
                     &((y[:-1,:-1]>68)|(np.abs(x[:-1,:-1]-axis(y[:-1,:-1].clip(py[0],py[-1])))<4.))
                     &~((x[:-1,:-1]>=-37.5)&(x[:-1,:-1]<-7.5)&(y[:-1,:-1]>=83.5)&(y[:-1,:-1]<110.5)))
    rng = np.random.default_rng(16101)
    area = (x[j,i+1]-x[j,i])*(y[j+1,i]-y[j,i])
    dist = np.abs(x[j,i]-axis(y[j,i].clip(py[0],py[-1])))
    edge = np.minimum(123-y[j,i],15-x[j,i])
    density = np.where((x[j,i]>-9)|(dist<4.),7,3)*np.clip(edge/7.,0,1)
    count = np.floor(area*density+rng.random(len(i))).astype(int)
    j,i = np.repeat(j,count),np.repeat(i,count)
    u,v = rng.random((2,len(i)))
    east = x[j,i]+u*(x[j,i+1]-x[j,i])
    north = y[j,i]+v*(y[j+1,i]-y[j,i])
    height = triangle_height(z,j+v,i+u)
    path = (north<92.1)&(np.abs(east-axis(north.clip(py[0],py[-1])))<half+.31)
    roots = np.column_stack((east,north,height))
    pond_meadow(emit,roots[(height>-1.45)&~path],16102)
    with np.load(project/"construction/out/live/kulpen.npz") as archive:
        kulpen(emit,archive,grade,axis,half)


def wing_backfill(h,rv,pads,flags,water):
    """Restore the designed dry grade beside the two excavations."""
    region = np.s_[950:1050,950:1050]
    y,x = np.mgrid[950:1050,950:1050]-999.5
    original = np.load(rv/"terrain_1m.npy",mmap_mode="r")[region]
    # The excavation includes samples exactly on the outer wall. The
    # construction void cut uses strict inequalities and can leave those
    # samples at basement depth. Extend the outside grade up to the cut.
    excavation = np.zeros(x.shape,bool)
    for pad in pads:
        if pad["id"] in ("west_wing","east_wing"):
            a,b = np.min(pad["poly"],axis=0)
            c,d = np.max(pad["poly"],axis=0)
            excavation |= (x>=a)&(x<=c)&(y>=b)&(y<=d)
    distance = ndimage.distance_transform_edt(~excavation)
    ground = h[region]
    dry = (flags[region]==0)&np.isnan(water[region])&((x< -6.4)|(x>=12.))
    # Erosion ran against an open pit. Blend back to the measured relief
    # outside its perimeter, retaining the ravine, garage ledge and garden.
    weight = np.clip((9.-distance)/4.,0,1)*dry*~excavation
    ground += weight*np.maximum(original-ground,0.)
    nearest = ndimage.distance_transform_edt(excavation,return_distances=False,return_indices=True)
    # Where the forecourt meets the east threshold the original path
    # flag survives beneath the excavation. Carry its surface to the sill.
    rim = excavation&((x< -6.4)|(x>=12.))&((flags[region]&16)==0)&np.isnan(water[region])
    ground[rim] = ground[tuple(nearest)][rim]
    # A child's eye at the window was below the backfill. Carry the sill
    # out to the first full metre, then rise into the existing forest.
    rise = np.clip((x-31.5)/4.,0,1)
    bank = (x>=30.5)&(x<35.5)&(y>=21.5)&(y<=32.5)
    grade = .085+(ground-.085)*rise*rise*(3.-2.*rise)
    ground[bank] = np.minimum(ground,grade)[bank]


def garden_terraces(emit, xs, ys, ground, keep, design, furnishings):
    """Refine the three existing terrace rings and keep the play floor level."""
    import shapely as sh
    wall,front = design["west_wall_x"],design["building_edge_y"]
    floor = design["z"]
    # Match the metre grid along all four boundaries. Keep the original
    # corner under the stone wall and the sill against the daycare glass.
    left,right = wall-.3,48.5
    north = 60.5
    keep &= ~(((xs[:-1]>=left)&(xs[1:]<=right))[None,:]
              &((ys[:-1]>=front)&(ys[1:]<=north))[:,None])
    x,y = np.meshgrid(np.linspace(left,right,166),np.linspace(front,north,137))
    ii = np.interp(x,xs,np.arange(len(xs)))
    jj = np.interp(y,ys,np.arange(len(ys)))
    old = ndimage.map_coordinates(ground,[jj,ii],order=1)
    # Measure from the actual curved outline instead of rounding each
    # terrace to the nearest raster cell. Retain the surveyed crest.
    tr = design["terraces"]
    outline = sh.distance(sh.points(x,y),sh.Polygon(design["curve"]))
    dist = ndimage.gaussian_filter(outline,2.6)
    outside = dist>=tr["run"]*tr["count"]
    nearest = ndimage.distance_transform_edt(~outside,return_distances=False,return_indices=True)
    crest = ndimage.gaussian_filter(old[tuple(nearest)],11.)
    level = dist/tr["run"]
    step = np.floor(level)
    t = np.clip((level-step)*tr["run"]/1.65,0,1)
    rise = np.minimum(1.,(step+t*t*(3-2*t))/tr["count"])
    bed = floor+(crest-floor)*rise
    # Do not disturb retained trees at the outer edge or the west wall.
    # Let the side slope meet the return directly. Blending with the old
    # excavation here produced a narrow ridge against the masonry.
    south = y-front+np.clip(x-30.5,0,1.6)
    blend = np.clip(np.minimum.reduce([x-left,right-x,north-y,south])/1.6,0,1)
    blend *= np.clip((tr["run"]*tr["count"]-dist)/2.,0,1)
    z = old+(bed-old)*blend
    # Preserve the footprint right up to the glazing. Slight surface
    # relief breaks up the planting between the three surveyed shelves.
    rng = np.random.default_rng(16522)
    cushions = ndimage.gaussian_filter(rng.normal(size=z.shape),2.3)
    z += .52*cushions*blend*np.clip(dist,0,1)
    z[outline==0] = floor
    # The glazing starts west of the drawn lawn. Reserve a level strip
    # below the full sill and round the bank into its west jamb.
    sill = np.hypot(x-np.clip(x,18.,30.5),y-front)
    ease = np.clip((sill-.92)/2.12,0,1)
    z = floor+(z-floor)*ease**2*(3.-2.*ease)
    # Seat the west stepping logs in one narrow shelf and leave a level
    # landing at the head of the slide. Keep the surrounding forest grade.
    play = [f for f in furnishings if f["zone"] == "garden"]
    logs = [f for f in play if f["kind"] == "stump" and f["z"] > floor]
    slide = next(f for f in play if f["kind"] == "terrace_slide")
    sx,sy = slide["at"]
    shelf = sh.LineString([f["at"] for f in logs])
    landing = sh.box(sx-1.5,sy,sx+.6,sy+.95)
    for edge,height in [(shelf.buffer(.36),logs[0]["z"]), (landing,slide["z"]-.1)]:
        t = np.clip(sh.distance(sh.points(x,y),edge)/.86,0,1)
        z = height+(z-height)*t*t*(3-2*t)
    slope = np.hypot(*np.gradient(z,.2))
    bank = np.clip((z-floor)/.42,0,1)
    rgb = [.064,.094,.027]+bank[...,None]*[-.028,-.045,-.016]
    grid(emit,x,y,z,rgb,6,np.ones((len(y)-1,x.shape[1]-1),bool),woodland=.28+.65*bank)

    # The 8 m cut east of the glazing is part of the built edge. Face it
    # with the same split granite as the plinth, without loose scree.
    face = []
    for a,b in zip(np.arange(30.5,43.5),np.arange(31.5,44.5)):
        def edge(u):
            top = ground[np.searchsorted(ys,front)-1,np.searchsorted(xs,max(31.5,u))]
            return [[u,front-.8,top+.015],[u,front+.33,top+.015],[u,front+.33,floor-.2]]
        face.append(facets(edge(a)+edge(b),[(0,3,1),(1,3,4),(1,4,2),(2,4,5)],
                           [.097,.088,.077],22,.92))
    scatter(emit,np.vstack(face),np.eye(4)[None])

    # Keep the embedded track and play surfaces clear. Filter after
    # scattering so distant planting retains its original sequence.
    barriers = [shelf.buffer(.42),landing,sh.box(sx-1.55,sy-4.55,sx+.65,sy)]
    for f in play:
        a,b = f["at"]
        if f["kind"] == "trike_loop":
            angle = np.arange(96)*np.pi/48
            ring = sh.LinearRing(np.c_[a+f["rx"]*np.cos(angle),b+f["ry"]*np.sin(angle)])
            barriers.append(ring.buffer(f.get("w",.9)/2))
        sizes = {"swing_frame":(2.,2.1),"sandbox":(1.63,1.33),"pram_shelter":(1.24,1.94),
                 "playhouse":(.89,1.08),"gapahuk":(1.87,1.16)}
        if f["kind"] in sizes:
            w,h = sizes[f["kind"]]
            barriers.append(sh.box(a-w,b-h,a+w,b+h))
    clearance = sh.union_all(barriers).buffer(.22)
    output = emit
    def emit(v,ix,mats,batch_kind=None):
        if mats is not None and batch_kind is None and v[0,11]==1:
            pos = mats[:,:3,3]
            mats = mats[pond_margin(*pos[:,:2].T)>3.2]
        if mats is not None:
            mats = mats[~sh.contains_xy(clearance,mats[:,0,3],mats[:,1,3])]
        output(v,ix,mats,batch_kind=batch_kind)

    # On the slopes use short grass, leafy sprays and low flowers. The
    # middle stays as short turf and there are no tall stems at the doors.
    j,i = np.nonzero((dist<8.6)&(x>wall+.65)&(y>front+.63)&(slope<5.2))
    row,col = j+rng.uniform(-.48,.48,len(j)),i+rng.uniform(-.48,.48,len(i))
    pos = np.c_[left+.2*col,front+.2*row,triangle_height(z,row,col)]
    # Shade-tolerant bed in the lee of the return. The glass stops
    # at the corner and the planting must not spread across the sill.
    shade = (pos[:,0]>31.05)&(pos[:,1]<front+1.3+.36*np.sin(pos[:,0]*3.3))
    planted = (bank[j,i]>.15)|shade
    lawn = pos[~planted]-[0,0,.013]
    short = rng.uniform(.105,.17,(len(lawn),1))
    grasses(emit,rng,lawn,np.c_[np.full((len(lawn),2),1.21),short],(.114,.162,.033),.014)
    roots = pos[planted]-[0,0,.026]
    lush = np.clip(.63+2.8*cushions[j[planted],i[planted]],.22,1.1)
    grasses(emit,rng,roots,(.71+.77*lush[:,None]),(.147,.202,.038),.018)
    roof_plants(emit,roots[::4],16523)
    # Root the exposed blocks in the terrace itself. World-space height
    # is taken from the same triangles as the roots, even on steep faces.
    rocky = roof_growth(roots[:,0]+13.,roots[:,1]-7.)
    rock = roots[(slope[j[planted],i[planted]]>1.25)&(rocky<.16)&(lush<.65)][::4]
    size = rng.uniform(.31,.64,(len(rock),1))*rng.uniform([1.15,.83,.48],[1.78,1.24,.83],(len(rock),3))
    garden_blocks = (rock-[0,0,.142],size)
    # Arch fern tips out of the seams over the base of the stonework.
    pockets = pos[shade]-[0,0,.026]
    scatter(emit,fronds(rng,True),transforms(pockets,rng.uniform(0,6.28,len(pockets)),
                                             rng.uniform(1.31,2.03,(len(pockets),1))))
    for fern,sites in [(True,roots[::6]),(False,roots[3::8])]:
        scatter(emit,fronds(rng,fern),transforms(sites,rng.uniform(0,6.28,len(sites)),
                                                rng.uniform(.89,1.7,(len(sites),1))))
    return garden_blocks


def pond_margin(x,y):
    """Approximate metres out from the two lobes of the east trail pond."""
    u,v = x-301,y-180
    a = np.hypot(.72*(u+3),v-.22*u)-8.4
    b = np.hypot(.94*(u-7),v+1.7)-6.25
    return np.minimum(a,b)+.58*np.sin(.64*u+.45*v)+.32*np.sin(1.42*v-.21*u)+.14*np.cos(3*u+v)


def trail_pond(emit,xs,ys,z,keep,clearance,colour,woodland):
    # Subdivide just the clearing. Retain the original triangles' heights
    # on every boundary, including the crowned trail at the south edge.
    i,l = np.searchsorted(xs,[282.,321.])
    j,h = np.searchsorted(ys,[165.,195.])
    keep[j:h,i:l] = False
    x,y = np.meshgrid(np.linspace(xs[i],xs[l],(l-i)*15+1),np.linspace(ys[j],ys[h],(h-j)*15+1))
    row = np.interp(y,ys,np.arange(len(ys)))
    col = np.interp(x,xs,np.arange(len(xs)))
    old = triangle_height(z,row,col)
    d = pond_margin(x,y)
    level = -.88
    ripple = .052*np.sin(1.7*x+.4*y)*np.sin(2.2*y)+.024*np.cos(4.1*x-1.2*y)
    edge = np.minimum.reduce([x-xs[i],xs[l]-x,y-ys[j],ys[h]-y])
    fade = np.maximum(np.clip((d-.45)/2.6,0,1),np.clip(1.-edge/1.4,0,1))
    bed = level+1.42*np.tanh(.18*d)+ripple
    bed += (old-bed)*fade*fade*(3-2*fade)
    hummock = np.sin(x*.77+.38*y)+.61*np.sin(y*1.37-.55*x)+.45*np.cos(.82*y)
    bed += .19*hummock*np.clip((d-.3)/1.8,0,1)*np.clip(edge/2,0,1)*np.clip((y-170)/4,0,1)
    mud = np.clip((d+.18)/1.32+.22*hummock,0,1)[...,None]
    tint = [.04,.03,.019]+mud*[.013,.043,.005]
    cells = np.ones_like(d[:-1,:-1],bool)
    blend = np.clip(edge/2.7,0,1)
    for channel in range(3):
        tint[...,channel] += (1-blend)*(triangle_height(colour[...,channel],row,col)-tint[...,channel])
    cover = mud[...,0]*.87*blend+(1-blend)*triangle_height(woodland[...,0],row,col)
    grid(emit,x,y,bed,tint,6,cells,woodland=cover)
    # The trail drops below the pool further east, beyond the enclosing rim.
    depth = np.where(d<.65,np.maximum(0.,level-bed),0.)
    # Transmit bed depth to the still-water shader. Extend one cell
    # beneath dry ground so wet triangles always end inside the bank.
    wet = ndimage.maximum_filter(depth,3)[:-1,:-1]>0
    grid(emit,x,y,np.full_like(x,level),np.stack((depth,depth,depth),-1),4,wet,.072)

    rng = np.random.default_rng(301180)
    row,col = rng.random((2,25000))*np.array(cells.shape)[:,None]
    roots = np.c_[xs[i]+col*.2,ys[j]+row*.2,triangle_height(bed,row,col)-.012]
    u,v,w = roots.T
    margin = pond_margin(u,v)
    clump = np.sin(u*1.26+v*.51)+np.cos(v*1.91-u*.31)+.6*np.sin(u*4-v)
    free = clearance.query(roots[:,:2])[0]>1.42
    reed = free&(abs(margin)<1.35)&(w>level-.16)&(w<level+.22)&(clump>.15)
    grasses(emit,rng,roots[reed],np.c_[np.ones((reed.sum(),2)),1.2+.66*clump[reed]],(.125,.151,.039),.008)
    bank = free&(margin>.6)&(clump>-.65)&(w>level+.05)
    grasses(emit,rng,roots[bank],np.c_[np.ones((bank.sum(),2)),.68+.2*clump[bank]],(.095,.13,.033))
    stones = roots[free&(abs(margin)<1.15)&(clump<-.7)][::3]
    radii = .035+.39*rng.random((len(stones),1))**4
    granite(emit,rng,stones,radii*[1.3,.93,.67])
    # Isolated young spruce groups at the back of the pool leave the
    # south bank open to the running trail. Root them on the refined bed.
    cover = np.sin(.47*u+.33*v)+np.cos(.56*v-.32*u)+.24*clump
    copses = free&(margin>1.2)&(cover>.54)&(v>174)&(w>level+.12)
    for kind, sites in [(10,roots[copses][::76]),(3,roots[copses&(margin>3)][::233])]:
        scale = rng.uniform(.54,1.23 if kind==10 else .84,(len(sites),1))
        scatter(emit,crown(kind,2),transforms(sites,rng.uniform(0,6.28,len(sites)),scale))
    for fern in (False,True):
        sites = roots[free&(cover>.06)&(margin>.6)&(v>169)][int(fern)::9]
        scatter(emit,fronds(rng,fern),transforms(sites,rng.uniform(0,6.28,len(sites)),
                                                 rng.uniform(.68,1.65,(len(sites),1))))


def build(root, emit):
    """Emit terrain, river, bank geometry and forest into the viewer's mesh writer."""
    rv = root / "terrain/out/ravine"
    out = root / "construction/out"
    h = np.load(out / "finished_1m.npy", mmap_mode="c")
    water = np.load(rv / "water_1m.npy", mmap_mode="r")
    rock = np.load(rv / "rock_1m.npy", mmap_mode="r")
    flags = np.load(rv / "features_1m.npy", mmap_mode="r")
    voids = json.loads((out / "voids.json").read_text())
    model = json.loads((root / "model/building.json").read_text())
    site_plan = model["site"]
    from scipy.spatial import cKDTree
    routes,bridges = paths(site_plan["features"],h)
    walk = walk_axis(site_plan["features"]["sauna_path"])
    clearance = cKDTree(np.vstack([p[:,:2] for p,_ in routes]+[p[:,:2] for p in bridges]))

    # The forest and the Stage 6 meadow were planted before the bypass.
    output = emit
    def emit(v,ix,mats,batch_kind=None):
        if mats is not None and batch_kind is None and v[0,11]==1:
            pos = mats[:,:3,3]
            mats = mats[pond_margin(*pos[:,:2].T)>3.2]
        if mats is not None and batch_kind is None and v[0,11] in (3,10,11,26,38,39):
            pos = mats[:,:3,3]
            near = (pos[:,1]>-10)&((pos[:,2]<4.)|(pos[:,1]>63))
            clear = np.ones(len(pos),bool)
            # A rotated metre-square grass patch can reach 71 cm past its root.
            radius = 1.65 if v[0,11]==26 else .97
            clear[near] = clearance.query(pos[near,:2],distance_upper_bound=radius)[0]>=radius
            x,y,z = pos.T
            beside = (y>4.3)&(y<92.)&(z<1.2)
            clear[beside] &= abs(x[beside]-walk(y[beside]))>radius+.11
            local = (abs(x-301)<19)&(abs(y-180)<15)
            clear[local] &= pond_margin(x[local],y[local])>3.2
            mats = mats[clear]
        output(v,ix,mats,batch_kind=batch_kind)
    wing_backfill(h,rv,site_plan["pads"],flags,water)
    turf(emit,model["elements"])
    rooflights(emit,model["elements"])
    stations = site_plan["ravine"]["stations"]
    rng = np.random.default_rng(1716)

    # Sample the backfill on its native 1 m grid near the building. Include exact
    # wall coordinates in both axes so triangles terminate at the enclosures.
    axis = np.r_[.5:156:1, 156.5:500:3, 500.5:999:12]
    bounds = np.array([box for box, _, _ in voids])
    xs = np.unique(np.r_[-axis, axis, bounds[:, [0,2]].ravel()])
    ys = np.unique(np.r_[-axis, axis, bounds[:, [1,3]].ravel()])
    # The north stream needs the same three metre support as the plateau.
    ys = np.unique(np.r_[ys,500.5:858:3])
    xs = np.unique(np.r_[xs,500.5:599:3])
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
        woodland = (((feature & ~(32|256))==0)*(1.-stone))[...,None]
        # West lawn and beds. The coarse landscape mask still labels
        # part of the planted annex as the earlier training deck.
        meadow = (x< -29)&((feature&(4096|8192|512))!=0)
        woodland[meadow] = .81
        colour += woodland*(tint-colour)
        # Filter after sampling so the planting elsewhere keeps its original seed sequence.
        def plant(verts, indices, mats):
            emit(verts, indices, mats[clear_of_deck(mats[:,:3,3])])
        understory(plant,h,flags,water,rock,voids,site_plan,sr)
    colour[(feature & (1024|2048)) != 0] = [.138,.12,.094]
    sauna_walk(emit,root,site_plan["features"],h,x,y,z,colour,woodland)
    forest_paths(emit,routes,bridges,xs,ys,z,walk)
    colour[(feature & (1|8)) != 0] = [.062,.060,.056]
    colour[np.isfinite(water[ij])] = [.092,.084,.061]
    colour *= rng.uniform(.74,1.19,z.shape)[...,None]
    # Original 25 cm stage 6 ground replaces this patch of the metre grid.
    keep = ~(((xs[:-1]>=-37.5)&(xs[1:]<=-7.5))[None,:]
             &((ys[:-1]>=83.5)&(ys[1:]<=110.5))[:,None])
    trail_pond(output,xs,ys,z,keep,clearance,colour,woodland)
    mid = (z[:-1,:-1] + z[1:,1:])*.5
    for (x0,y0,x1,y1), low, high in voids:
        remove = ((xs[:-1] >= x0) & (xs[1:] <= x1))[None,:] & ((ys[:-1] >= y0) & (ys[1:] <= y1))[:,None]
        keep &= ~(remove & (mid > low) & (mid < high))
    # The trench meets a buried roof here. Never triangulate from the
    # roof down across the portal. The headwall covers this one-cell break.
    portal = site_plan["features"]["garage_ramp"]["tunnel_from_x"]
    keep &= ~(((xs[:-1] < portal) & (xs[1:] >= portal))[None,:]
              & ((ys[:-1] < 2.3) & (ys[1:] > -4.3))[:,None])
    # The west lawn extends beyond the narrow gorge strip. Follow the
    # actual triangles, including the nonuniform grid at the annex cut.
    beds = garden_terraces(emit,xs,ys,z,keep,site_plan["features"]["daycare_garden"],model["furnishings"])
    west = np.random.default_rng(16711)
    j,i = np.nonzero(keep&meadow[:-1,:-1]&(y[:-1,:-1]>-34)&(y[:-1,:-1]< -3))
    j,i = np.repeat(j,24),np.repeat(i,24)
    dx,dy = west.random((2,len(i)))
    lawn = np.c_[xs[i]+dx*(xs[i+1]-xs[i]),ys[j]+dy*(ys[j+1]-ys[j]),
                 triangle_height(z,j+dy,i+dx)-.012]
    short = .18+.20*roof_growth(*lawn[:,:2].T)
    grasses(emit,west,lawn,np.c_[np.ones((len(lawn),2)),short],(.114,.166,.028),.012)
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
    # Exclude scree along both exposed retaining faces.
    keep &= ~((points[:,0]>13)&(points[:,0]<44)&(points[:,1]>30.)&(points[:,1]<49.))
    size[near] *= [.54,.80,.41]
    granite(emit, rng, points[keep], size[keep])
    lawn = (slope < .46) & ((site & (16|512|4096)) != 0)
    lawn &= (site & ~(16|512|4096)) == 0
    lawn &= np.isnan(water[815:1185,955:1045])
    lawn[(site&4096!=0)&(np.arange(site.shape[1])[None,:]<16)] = False
    for (x0,y0,x1,y1), _, _ in voids:
        lawn[int(184+y0):int(187+y1),max(0,int(44+x0)):int(47+x1)] = False
    j,i = np.nonzero(lawn)
    j,i = np.repeat(j,12), np.repeat(i,12)
    row,col = j + rng.uniform(-.5,.5,len(j)), i + rng.uniform(-.5,.5,len(i))
    roots = np.stack((col-44.5,row-184.5,ndimage.map_coordinates(strip,[row,col],order=1,mode="nearest")-.02), -1)
    grasses(emit, rng, roots[(site[j,i]&16)==0])
    garden(emit, rng, site_plan["features"]["surfaces"], h)
    granite(emit,np.random.default_rng(16608),*beds)
    with np.load(out / "forest_points.npz") as forest_points:
        forest(emit, forest_points, site_plan["features"],clearance)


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
