"""Geometry checks against the prepared Elverum viewer cache."""
import json
from pathlib import Path
import struct
import unittest

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "construction/out"


def landscape():
    with (OUT / "live/landscape.bin").open("rb") as f:
        assert f.read(4) == b"GYM1"
        while header := f.read(40):
            nv, ni, nm, kind = struct.unpack_from("<4I", header)
            if kind in (4,6,41,50,51):
                yield kind, np.fromfile(f, "<f4", nv*12).reshape(-1, 12)
                f.seek(ni*4+nm*64, 1)
            else:
                f.seek(nv*48+ni*4, 1)
                yield kind, np.fromfile(f, "<f4", nm*16).reshape(-1, 16)


class SiteTests(unittest.TestCase):
    def test_trail_run_pace(self):
        scene = json.loads((OUT/"live/scene.json").read_text())
        track = scene["trail_run"]
        self.assertEqual(len(track),60*60)
        self.assertEqual(track[0],scene["cameras"]["trail_run"])
        eye = np.array([shot[0] for shot in track])
        speed = np.linalg.norm(np.diff(eye,axis=0),axis=1)*60
        np.testing.assert_allclose(speed,1000/300,atol=.05)
        aim = np.array([shot[1] for shot in track])-eye
        yaw = np.unwrap(np.arctan2(aim[:,1],aim[:,0]))
        self.assertLess(np.abs(np.diff(yaw)).max(),np.radians(.5))

    def test_trail_tread_and_crossings(self):
        features = json.loads((ROOT/"model/building.json").read_text())["site"]["features"]
        batches = [v.reshape(-1,7,12) for k,v in landscape() if k==50]
        length = 0.
        starts,ends = [],[]
        for rows in batches:
            centre = rows[:,3,:3]
            if not ends or not np.array_equal(centre[0],ends[-1]):
                starts.append(centre[0])
                ends.append(centre[-1])
            ends[-1] = centre[-1]
            self.assertTrue(np.isfinite(rows).all())
            np.testing.assert_allclose(rows[:,1,2],rows[:,5,2],atol=.0001)
            np.testing.assert_allclose(centre[:,2]-rows[:,1,2],.024,atol=.0001)
            delta = np.diff(centre,axis=0)
            distance = np.linalg.norm(delta[:,:2],axis=1)
            self.assertGreater(distance.min(),0.)
            if len(starts)<=2:
                length += distance.sum()
                self.assertLess((abs(delta[:,2])/distance).max(),.21)
                width = np.linalg.norm(rows[:,1,:2]-rows[:,5,:2],axis=1)
                self.assertAlmostEqual(float(width.mean()),features["trail"]["width"],delta=.16)
                self.assertFalse(np.any((centre[:,1]>=83.5)&(centre[:,1]<=110.5)&
                                        (centre[:,0]>-37.5)&(centre[:,0]<-7.5)))
        self.assertEqual(len(starts),2+len(features["paths"]))
        spans = [v for k,v in landscape() if k==51 and np.any(v[:,11]==46)]
        decks = [v[v[:,11]==46] for v in spans]
        self.assertEqual(len(decks),2)
        # Each two-metre plank samples a separate interval along the grain.
        along = decks[1][:,10].reshape(-1,36)
        np.testing.assert_allclose(np.ptp(along,axis=1),2.)
        self.assertTrue((along.min(1)[1:]>along.max(1)[:-1]).all())
        gorge = spans[1]
        self.assertTrue(np.isfinite(gorge).all())
        stones = gorge[gorge[:,11]==41,0]
        self.assertTrue(np.any((stones>5)&(stones<8)))
        self.assertTrue(np.any((stones>-12)&(stones<-9)))
        self.assertFalse(np.any((stones>-8)&(stones<5)))
        # Both banks' diagonal braces must have outward facing top surfaces.
        wood = gorge[gorge[:,11]==63].reshape(-1,3,12)
        long_faces = wood[np.ptp(wood[:,:,0],axis=1)>3]
        # Each brace has two triangles on its broad top and two on its underside.
        flat = long_faces[(np.abs(long_faces[:,:,5])>.85).all(axis=1)]
        self.assertEqual(len(flat),16)
        for brace in flat.reshape(4,4,3,12):
            upper = brace[:,0,5]>0
            self.assertEqual(upper.sum(),2)
            self.assertGreater(brace[upper,:,2].mean(),brace[~upper,:,2].mean())
        self.assertTrue((np.ptp(long_faces[:,:,9],axis=1)>3).all())
        for v,a,b in zip(decks,ends[:2],starts[1::-1]):
            boards = v.reshape(-1,36,12)[:,:6,:3]
            first = boards[:,[0,5]].mean(1)
            last = boards[:,[1,2]].mean(1)
            np.testing.assert_allclose(first[0],a,atol=.006)
            np.testing.assert_allclose(last[-1],b,atol=.006)
            length += np.linalg.norm(np.diff(first,axis=0),axis=1).sum()
        self.assertAlmostEqual(length,features["trail"]["length_m"],delta=70.)

    def test_canopy_pairs_and_outer_stands(self):
        batches = {k: [] for k in (15, 16, 40)}
        for k, matrices in landscape():
            if k in batches:
                batches[k].append(matrices)
        np.testing.assert_array_equal(np.vstack(batches[15]), np.vstack(batches[16]))
        with np.load(OUT / "forest_points.npz") as trees:
            expected = np.count_nonzero(np.hypot(trees["x"], trees["y"]) >= 485)
        self.assertEqual(len(np.vstack(batches[40])), expected)

    def test_deck_is_clear_of_vegetation(self):
        # Stage 6 has an open planting pocket between the two landings.
        for k,m in landscape():
            if k in (3,10,11,15,16,26):
                x,y,z = m[:,12:15].T
                for x0,y0,x1,y1 in [(-25.5,92.,-20.5,100.),(-20.5,92.,-14.4,95.6),
                                    (-18.,95.6,-14.4,98.6),(-14.4,93.4,-12.05,95.)]:
                    self.assertFalse(np.any((x>=x0)&(x<=x1)&(y>=y0)&(y<=y1)&(z<3.)),k)

    def test_east_trail_pond(self):
        surface, = [v for k,v in landscape() if k==4 and v[:,0].min()>160]
        np.testing.assert_allclose(surface[:,2],-.88)
        wet = surface[:,6]>0
        self.assertTrue(330 < wet.sum()*.2**2 < 390)
        self.assertTrue(1 < surface[:,6].max() < 1.6)
        from scipy.spatial import cKDTree
        bank = cKDTree(surface[wet,:2])
        for k,m in landscape():
            if k in (11,15,16):
                self.assertGreater(bank.query(m[:,12:14])[0].min(),.25)
            elif k==6 and m[:,0].min()>280 and m[:,0].max()<322:
                # Only the connected basin is wet. The path slopes
                # below pool level on the other side of the rim.
                from scipy.ndimage import label
                rows = len(np.unique(m[:,1]))
                labels,_ = label((m[:,2]<-.88).reshape(rows,-1))
                group = labels.ravel()
                submerged = m[group==group[m[:,2].argmin()]]
                self.assertGreater(len(submerged),8000)
                self.assertLess(bank.query(submerged[:,:2])[0].max(),.001)

    def test_pond_grass_coverage(self):
        roots = np.vstack([m[:,12:15] for k,m in landscape() if k==10])
        x,y,z = roots.T
        for x0,y0,x1,y1 in [(-20,96,-19,99),(-34,101,-24,108),(2,80,12,113),(-25,92,-20,100)]:
            inside = (x>=x0)&(x<x1)&(y>=y0)&(y<y1)
            if y0==92:
                inside &= z>3.
            occupied = np.unique(np.floor(roots[inside,:2]),axis=0)
            self.assertGreaterEqual(len(occupied),.9*(x1-x0)*(y1-y0),(x0,y0))

    def test_roof_plants_follow_sod(self):
        model = json.loads((ROOT/"model/building.json").read_text())
        plots = [e for e in model["elements"] if e.get("material")=="sod"]
        plants = np.vstack([m[:,12:15] for k,m in landscape() if k==48])
        x,y,z = plants.T
        sauna = (x>=-25.5)&(x<=-19.9)&(y>=91.6)&(y<=100.)&(z>3.)
        self.assertTrue(sauna.any())
        self.assertFalse(np.any(sauna&(abs(x+23.35)<.5)&(abs(y-96.6)<.5)))
        garden = (x>16.4)&(x<48.5)&(y>33.9)&(y<60.5)&(z<6.)
        self.assertTrue(garden.any())
        floor = model["site"]["features"]["daycare_garden"]["z"]
        # Only the bed at the granite return reaches the floor. Its roots
        # sit 26 mm below the mesh, clear of the glazing and central lawn.
        low = garden&(z<=floor)
        self.assertTrue(low.any())
        self.assertTrue(np.all((x[low]>31.05)&(y[low]<35.)))
        self.assertGreaterEqual(z[garden].min(),floor-.027)
        valid = sauna|garden
        for plot in plots:
            x0,y0,x1,y1 = plot["rect"]
            top = plot["z"][1]
            inside = (x>x0)&(x<x1)&(y>y0)&(y<y1)&(z>=top-.024)&(z<top+.31)
            for hole in plot.get("holes",[]):
                box = np.array(hole["rect"]).reshape(-1,2)
                a,b = box.min(0)
                c,d = box.max(0)
                inside &= ~((x>=a)&(x<=c)&(y>=b)&(y<=d))
            self.assertTrue(inside.any(),plot["id"])
            if top==6.39:
                self.assertGreater(np.ptp(z[inside]),.15)
            valid |= inside
        self.assertTrue(valid.all())

    def test_roof_layers_share_anchors(self):
        # The near sward should hand off to the same world-space tufts.
        layers = [np.vstack([m for kind,m in landscape() if kind==k]) for k in (23,24)]
        np.testing.assert_array_equal(*layers)
        x,y,z = layers[0][:,12:15].T
        patch = (x>=-23)&(x< -11)&(y>=-15)&(y< -5)
        _,counts = np.unique(np.floor(layers[0][patch,12:14]),axis=0,return_counts=True)
        self.assertEqual(len(counts),120)
        self.assertGreaterEqual(counts.min(),3)
        self.assertGreater(np.ptp(z[patch]),.25)

    def test_terrace_sill_has_a_clear_grade(self):
        ground = np.vstack([v for k,v in landscape() if k==6])
        x,y,z = ground[:,:3].T
        below = (x>=18)&(x<=30.5)&(y>=33.31)&(y<=34.11)
        self.assertGreater(below.sum(),200)
        np.testing.assert_allclose(z[below],-6.15,atol=.01)

    def test_garden_equipment_clearance(self):
        plants = np.vstack([m[:,12:15] for k,m in landscape() if k in (3,10,26,48)])
        x,y,z = plants.T
        garden = (z < -2.) & (y > 33.3) & (x > 18.)
        self.assertTrue(garden.any())
        r = np.hypot((x-28.6)/2.6,(y-41.)/2.3)
        self.assertFalse(np.any(garden & (abs(r-1.) < .18)))
        self.assertFalse(np.any(garden & (abs(x-33.7)<2.) & (abs(y-41.5)<2.1)))
        self.assertFalse(np.any(garden & (x>28.1) & (x<30.2) & (y>44.) & (y<49.3)))

    def test_foundation_grades(self):
        # Measure the emitted heights and normals, including boundary
        # samples whose centres used to be at foundation depth.
        ground = np.vstack([v for k,v in landscape() if k==6])
        for x,y,level in [(-29.5,7.5,0.),(30.5,-7.5,.088),(31.5,4.5,.12),(31.5,26.5,.085),
                          (-33.5,-34.5,-.862),(-27.5,16.5,.006),(25.5,40.5,-6.15)]:
            sample = ground[(ground[:,0]==x)&(ground[:,1]==y)]
            self.assertGreater(len(sample),0)
            np.testing.assert_allclose(sample[:,2],level,atol=.01)
            self.assertGreater(sample[:,5].min(),.92,(x,y))

    def test_kulpen_from_stage_six(self):
        with np.load(OUT/"live/kulpen.npz") as archive:
            names = archive["names"]
            for prefix in ("KU-sodroof","KU-frame","KU-inside","KU-decks","badestamp-",
                           "terrain_kulpen","firewood_stack-","sauna_heater-","sauna_tier-"):
                self.assertTrue(any(name.startswith(prefix) for name in names[:,0]),prefix)
            for j,(obj,mat) in enumerate(names):
                v = archive[f"v{j}"]
                self.assertTrue(np.isfinite(v).all(),obj)
                self.assertLess(archive[f"i{j}"].max(),len(v))
                if mat == "decking_kebony":
                    self.assertAlmostEqual(v[:,2].max(),.58,places=4)
                if mat == "sod_natural":
                    self.assertGreater(np.ptp(v[:,2]),1.9)

    def test_live_meshes_match_blender_export(self):
        # Compare all original triangle indices and world coordinates. Only
        # the ground under the paved approach is allowed to change elevation.
        with np.load(OUT/"live/kulpen.npz") as archive, (OUT/"live/landscape.bin").open("rb") as f:
            self.assertEqual(f.read(4),b"GYM1")
            count = 0
            while header := f.read(40):
                nv,ni,nm,kind = struct.unpack_from("<4I",header)
                if kind not in (44,7,8):
                    f.seek(nv*48+ni*4+nm*64,1)
                    continue
                v = np.fromfile(f,"<f4",nv*12).reshape(-1,12)
                ix = np.fromfile(f,"<u4",ni)
                matrix = np.fromfile(f,"<f4",nm*16).reshape(-1,4,4)
                np.testing.assert_array_equal(matrix,np.eye(4)[None,:,:])
                name = archive["names"][count,0]
                width = 2 if name=="terrain_kulpen" else 3
                np.testing.assert_array_equal(v[:,:width],archive[f"v{count}"][:,:width],err_msg=name)
                np.testing.assert_array_equal(ix,archive[f"i{count}"].ravel(),err_msg=name)
                if name.startswith("KU-inside_aspen") or name in ("KU-decks_decking_kebony","KU-envelope_granite_split"):
                    # UVs are derived from the source quad triangulation.
                    faces = ix.reshape(-1,6)
                    np.testing.assert_array_equal(faces[:,[0,2]],faces[:,[3,4]])
                    self.assertTrue(np.isfinite(v).all(),name)
                    if name == "KU-envelope_granite_split":
                        self.assertTrue(np.all(v[:,11]==47))
                        self.assertTrue(np.all(abs(v[:,9:11])==1))
                    else:
                        self.assertTrue(np.all(v[:,11]==(46 if name.startswith("KU-decks") else 45)))
                        self.assertTrue(np.all((v[:,9]>=0)&(v[:,9]<=v[:,10])))
                count += 1
            self.assertEqual(count,len(archive["names"]))

    def test_sauna_stone_courses(self):
        features = json.loads((ROOT / "model/building.json").read_text())["site"]["features"]
        path = features["sauna_path"]
        level = json.loads((ROOT / "model/layouts/sauna.json").read_text())["levels"]["landing"]
        mesh, = [v for kind, v in landscape() if kind == 41]
        self.assertTrue(np.isfinite(mesh).all())
        rows = mesh[mesh[:,11] == 42].reshape(-1, 2, 6, 12)
        self.assertTrue(np.all(rows[:,:,:,5] > .98))
        # Check both the trail junction and the landing using the actual
        # outside corners of the laid slabs, including their curved approach.
        for kind,mats in landscape():
            if kind in (10,11,15):
                x,y,z = mats[:,12:15].T
                west = np.interp(y,rows[:,0,0,1],rows[:,0,0,0])
                on_walk = (y>4.5)&(y<91.9)&(z<1.2)&(x>west)&(x<west+1.98)
                self.assertFalse(on_walk.any(),kind)
        with np.load(OUT/"live/kulpen.npz") as archive:
            idx = list(archive["names"][:,0]).index("KU-envelope_granite_split")
            wall = archive[f"v{idx}"]
            wall = wall[wall[:,1]<92.]
            # Include the preceding slab corner if the wall begins mid-slab.
            beside = rows[rows[:,0,2,1]>=wall[:,1].min()]
            self.assertGreater(beside[:,:,:,0].min()-wall[:,0].max(),.31)
        span = rows[:,1,1,0] - rows[:,0,0,0]
        np.testing.assert_allclose(span, path["width"]-.018, atol=.0001)
        gaps = rows[1:,0,0,1] - rows[:-1,0,2,1]
        np.testing.assert_allclose(gaps, .018, atol=.0001)
        np.testing.assert_allclose(rows[0,0,0,1], path["points"][0][1]+.009, atol=.0001)
        np.testing.assert_allclose(rows[-1,0,2,1:3],
                                   [92.-.009,level],
                                   atol=.0001)


if __name__ == "__main__":
    unittest.main()
