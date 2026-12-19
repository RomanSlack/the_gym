"""Bake diffuse transport in the F1 connector and locker suite from prepared meshes.

A quarter-metre lattice stores electric bounce and daylight separately, so the
viewer can vary the sun without rebaking. Blender supplies the CPU triangle
tree only. No cameras, render settings or authored lightmaps are involved.
"""
import struct
import sys
from pathlib import Path

import numpy as np
from mathutils.bvhtree import BVHTree

ORIGIN = np.array([-34., -13., 0.], np.float32)
SIZE = np.array([192, 104, 24])
STEP = .25


def batches(folder):
    for filename in ("architecture.bin", "shell.bin"):
        with (folder/filename).open("rb") as stream:
            assert stream.read(4)==b"GYM1"
            while header:=stream.read(40):
                nv,ni,nm,kind=struct.unpack("<4I24x",header)
                if kind==7:
                    stream.seek(nv*48+ni*4+nm*64,1)
                    continue
                vertices=np.fromfile(stream,"<f4",nv*12).reshape(nv,12)
                indices=np.fromfile(stream,"<u4",ni).reshape(-1,3)
                matrices=np.fromfile(stream,"<f4",nm*16).reshape(-1,4,4)
                for matrix in matrices:
                    p=vertices[:,:3]@matrix[:3,:3]+matrix[3,:3]
                    if np.any(p.min(axis=0)>ORIGIN+STEP*SIZE) or np.any(p.max(axis=0)<ORIGIN):
                        continue
                    for start in range(0,len(indices),32768):
                        ix=indices[start:start+32768]
                        tri=p[ix]
                        mask=np.all((tri.min(1)<=ORIGIN+STEP*SIZE) & (tri.max(1)>=ORIGIN),axis=1)
                        if mask.any():
                            yield tri[mask],vertices[ix[mask,0],6:]


def surfaces(root):
    # Drop tiny bevels and perforations below the transport grid scale.
    facets, colours = [], []
    for tri, props in batches(root):
        a,b,c = tri.transpose(1,0,2)
        keep = (np.linalg.norm(np.cross(b-a,c-a),axis=1) > .003) & (props[:,5] != 8)
        facets.append(tri[keep])
        colours.append(props[keep,:3])
    points = np.concatenate(facets).reshape(-1,3)
    albedo = np.clip(np.concatenate(colours), .025, .83)
    indices = np.arange(len(points)).reshape(-1,3)
    return BVHTree.FromPolygons(points.tolist(), indices.tolist(), all_triangles=True), albedo


def electric(root, tree, pts):
    # The live light grid already ranks fittings by flux and reach.
    lights = np.fromfile(root/"lights.bin","<f4").reshape(-1,16)
    cells = np.fromfile(root/"cells.bin","<i4").reshape(-1,16)
    x,y = ((pts[:,:2]+[40,44])*.5).astype(int).T
    result = np.zeros_like(pts)
    moment = np.zeros_like(pts)
    west = (pts[:,0]>-29.45)&(pts[:,0]<-19.4)
    wash = west & (((pts[:,1]>-9.3)&(pts[:,1]<-4.2)) | ((pts[:,1]>7.65)&(pts[:,1]<12.1)))
    cell = np.where(wash,6400+(pts[:,1]>0),4800+y*40+x)
    for rank in range(16):
        ids = cells[cell,rank]
        if rank>=8:
            ids = np.where(wash,ids,-1)
        lamp = lights[ids]
        delta = lamp[:,:3]-pts
        axis = lamp[:,12:14]
        half = np.where(lamp[:,15]<0,0,lamp[:,3])
        delta[:,:2] -= axis*np.clip((delta[:,:2]*axis).sum(1),-half,half)[:,None]
        distance = np.linalg.norm(delta,axis=1)
        direction = delta/np.maximum(distance[:,None],.001)
        angle = -(direction*lamp[:,4:7]).sum(1)
        cone = lamp[:,7]
        power = np.where(cone>0, 2*np.clip((angle-cone)/np.maximum(.001,(1-cone)*lamp[:,15]),0,1),
                         np.where(cone < -1.5,.37,np.maximum(0,angle)))
        energy = .031*lamp[:,11]*power/(.16+distance**2+.63*distance*half)
        # Round diffusers illuminate the drum below, bounded by its reveal.
        disk = lamp[:,15]<0
        energy[disk] *= np.clip((1.74-np.linalg.norm(delta[disk,:2],axis=1))/.42,0,1)
        energy[(ids<0)|(energy<.003)|(distance>9)] = 0
        for j in np.flatnonzero(energy):
            if tree.ray_cast(pts[j],direction[j],max(.001,distance[j]-.065))[0] is not None:
                energy[j] = 0
        result += lamp[:,8:11]*energy[:,None]
        moment += direction*energy[:,None]
    return np.minimum(result,4.), moment / np.maximum(.001,np.linalg.norm(moment,axis=1,keepdims=True))


def bake(root):
    tree, albedo = surfaces(root)
    print("Diffuse transport triangles",len(albedo),flush=True)
    z,y,x = np.indices(tuple(SIZE[::-1]),dtype=np.float32)
    pts = (np.stack((x,y,z),-1).reshape(-1,3)+.5)*STEP+ORIGIN
    light, key = electric(root,tree,pts)
    print("Direct field",np.percentile(light,[25,50,90,99]),flush=True)
    count = 40
    k = np.arange(count)+.5
    h = 2*k/count-1
    r = np.sqrt(1-h*h)
    directions = np.column_stack((r*np.cos(k*2.39996323),r*np.sin(k*2.39996323),h)).astype(np.float32)
    # Store the transfer once. Subsequent diffuse bounces are gathers.
    targets = np.empty((count,len(pts)),np.int32)
    faces = np.empty_like(targets)
    sky = np.zeros(len(pts),np.float32)
    openness = np.zeros_like(sky)
    moment = np.zeros_like(pts)
    indirect = np.zeros_like(pts)
    for j,ray in enumerate(directions):
        hit = [tree.ray_cast(p,ray,32.)[2:] for p in pts]
        face, dist = np.array([(-1,32.) if i is None else (i,t) for i,t in hit],np.float32).T
        del hit
        faces[j] = face
        address = np.floor((pts-ORIGIN+np.maximum(dist-.13,0)[:,None]*ray)/STEP).astype(np.int32)
        targets[j] = np.ravel_multi_index(address.T[::-1],tuple(SIZE[::-1]),mode="clip")
        q = targets[j]
        # A missed ray sees sky or reflected ground through the curtain wall.
        visible = (face<0)*(.32+.68*max(0,ray[2]))
        sky += visible
        openness += 1-np.exp(-dist/.52)
        energy = light[q]*albedo[faces[j]]*np.maximum(.04,-key[q]@ray)[:,None]
        energy[face<0] = 0
        indirect += energy
        moment += (energy.mean(1)+visible)[:,None]*ray
        if j%8 == 7:
            print("Transport directions",j+1,flush=True)
    sky /= count
    openness /= count
    indirect /= count
    moment /= count
    first = np.column_stack((indirect,sky))
    total = first.copy()
    for _ in range(2):
        bounce = np.zeros_like(total)
        for q,face in zip(targets,faces):
            surface = albedo[face]
            surface[face<0] = 0
            bounce[:,:3] += first[q,:3]*surface
            bounce[:,3] += first[q,3]*surface.mean(1)
        first = bounce/count
        total += first
    moment /= np.maximum(.008,total[:,:3].mean(1)+total[:,3])[:,None]
    volume = np.stack((total,np.column_stack((moment,openness)))).astype("<f2")
    assert np.isfinite(volume).all()
    path = root/"connector.rgba16"
    tmp = path.with_suffix(".tmp")
    volume.tofile(tmp)
    tmp.replace(path)
    print("Room transport", np.percentile(total,[25,50,90,99],axis=0),flush=True)


if __name__ == "__main__":
    bake(Path(sys.argv[-1]))
