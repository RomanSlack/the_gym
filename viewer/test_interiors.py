"""Check the prepared viewer buffers after viewer/live --prepare."""
import json
import math
from pathlib import Path
import struct
import unittest

import numpy as np
if __package__:
    from .room_layout import room_item, replaced, shell_replacements
else:
    from room_layout import room_item, replaced, shell_replacements

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "construction/out/live"


class InteriorTests(unittest.TestCase):
    def setUp(self):
        model = json.loads((ROOT / "model/building.json").read_text())
        self.walls = {e["id"]:e for e in model["elements"] if e["type"] == "wall"}
        self.items = [f for f in model["furnishings"] if room_item(f)]

    def test_den_access(self):
        plan = json.loads((ROOT / "model/layouts/gym_f3.json").read_text())
        from shapely.geometry import LineString, box
        route = next(i for i in plan["items"] if i["id"] == "r-spine-n")
        spine = LineString(route["pts"]).buffer(route["width"]/2)
        river = next(i for i in plan["items"] if i["kind"] == "den_river")
        edge = min(x for x,y in river["pts"])
        benches, racks = [], []
        for item in plan["items"]:
            if item["room"] not in ("arms corner","upper by the river"):
                continue
            w,d = item["w"],item["d"]
            if item["rot"] % 180:
                w,d = d,w
            left,right = item["x"]-w/2,item["x"]+w/2
            self.assertGreaterEqual(edge-right,1.24,item["id"])
            if item["y"] < -3.5:
                continue
            # Leave the 1.8 m north spine and a separate pickup aisle.
            if item["rot"] == 0:
                front,back,l,r = plan["kinds"][item["kind"]]["use"]
                use = box(left-l,item["y"]-d/2-back,right+r,item["y"]+d/2+front)
                self.assertTrue(spine.disjoint(use),item["id"])
            if item["kind"].startswith("rogue-"):
                benches.append((right,item["y"]-d/2,item["y"]+d/2))
            else:
                racks.append((left,item["y"]-d/2,item["y"]+d/2))
        self.assertEqual((len(benches),len(racks)),(4,6))
        for right,a,b in benches:
            for left,c,d in racks:
                self.assertGreaterEqual(math.hypot(max(0,left-right),max(0,a-d,c-b)),.90)

    def test_cached_roots(self):
        positions = shell_replacements(self.items)
        # Sloping glass panels have sub-millimetre translations. Numeric
        # suffixes in older exports are not reliable identity keys.
        self.assertTrue(replaced(dict(name="glass_floor-495",translation=[-3.625,.0184,6.785]),positions))
        self.assertTrue(replaced(dict(name="locker_hall-661",translation=[-20.738,0,.45]),positions))
        self.assertTrue(replaced(dict(name="grooming_bar-669",translation=[-27.,0,.45]),positions))
        self.assertTrue(replaced(dict(name="shoe_cubbies-667",translation=[-13.38,0,.625]),positions))
        self.assertFalse(replaced(dict(name="glass_floor-495",translation=[-3.625,-4.91,6.785]),positions))

    def test_placements(self):
        expected = []
        for f in self.items:
            if f["kind"] != "light_only":
                a = math.radians(f["rot_deg"])
                pitch = 0.
                if f["zone"] in ("deck","bridge") and f["kind"] in (
                    "glass_floor","bridge_bench","deck_table","deck_sofa",
                    "deck_chair","standing_table","blanket_basket","table_setting","floor_strip"
                ):
                    pitch = math.atan(.12/18.45)
                expected.append([*f["at"], f["z"], math.cos(a)*math.cos(pitch),
                                 math.sin(a), -math.sin(pitch)])
        blocks = next(f for f in self.items if f["kind"] == "foam_fortress")
        fort = [*blocks["at"],blocks["z"]]
        mats = 0
        actual = []
        with (OUT / "architecture.bin").open("rb") as stream:
            self.assertEqual(stream.read(4), b"GYM1")
            while header := stream.read(40):
                nv, ni, nm, kind = struct.unpack("<4I24x", header)
                stream.seek(nv * 48 + ni * 4, 1)
                matrices = np.fromfile(stream, "<f4", 16 * nm).reshape(nm, 4, 4)
                # Glass shares transforms with the opaque part of each design.
                if kind in (32, 33):
                    # The thin fall mat is drawn separately from the foam blocks.
                    if kind == 33 and nm == 1 and np.allclose(matrices[0,3,:3],fort):
                        mats += 1
                        continue
                    for m in matrices:
                        actual.append([*m[3,:3], *m[0,:2], m[2,0]])
        self.assertEqual(mats, 1)
        np.testing.assert_allclose(sorted(actual), sorted(np.array(expected, np.float32).tolist()), atol=1e-5)

    def test_den_floor_follows_north_stair(self):
        # The old export left a landing and an open flight under the
        # Atlas stones. Check the finished triangles, not just the plan.
        from shapely.geometry import Point, Polygon
        probes = [Point(-20.096,7.413), Point(-19.45,9.15), Point(-22.15,7.53)]
        covers = [0,0,0]
        with (OUT / "architecture.bin").open("rb") as stream:
            self.assertEqual(stream.read(4), b"GYM1")
            while header := stream.read(40):
                nv,ni,nm,kind = struct.unpack("<4I24x",header)
                if nm != 1 or kind in (7,32,33):
                    stream.seek(nv*48+ni*4+nm*64,1)
                    continue
                vertices = np.fromfile(stream,"<f4",nv*12).reshape(-1,12)
                indices = np.fromfile(stream,"<u4",ni).reshape(-1,3)
                stream.seek(64,1)
                floor = (vertices[:,11]==14) & np.isclose(vertices[:,2],-9.77)
                for face in indices[floor[indices].all(axis=1)]:
                    tile = Polygon(vertices[face,:2])
                    for j,point in enumerate(probes):
                        covers[j] += int(tile.covers(point))
        self.assertEqual(covers,[1,1,0])
        self.assertTrue(replaced(dict(name="glass_fence-939",translation=[-20.025,-9.77,-8.28]),set()))

    def test_playroom_has_one_floor_surface(self):
        # The under-slab must not compete with the oak at the finished level.
        area = 0.
        with (OUT / "architecture.bin").open("rb") as stream:
            self.assertEqual(stream.read(4), b"GYM1")
            while header := stream.read(40):
                nv, ni, nm, kind = struct.unpack("<4I24x", header)
                if kind != 2:
                    stream.seek(nv*48 + ni*4 + nm*64, 1)
                    continue
                vertices = np.fromfile(stream, "<f4", nv*12).reshape(-1,12)
                indices = np.fromfile(stream, "<u4", ni).reshape(-1,3)
                stream.seek(nm*64, 1)
                faces = vertices[indices,:3]
                x,y,_ = faces.mean(axis=1).T
                inside = (x>12) & (x<30.5) & (y>21.2) & (y<33.3)
                a,b,c = faces[inside & np.all(abs(faces[:,:,2]+6.01)<1e-5,axis=1)].transpose(1,0,2)
                area += np.maximum(np.cross(b-a,c-a)[:,2],0).sum()/2
        self.assertAlmostEqual(float(area), 18.5*12.1, places=2)

    def test_daycare_safety_points_clear_doors(self):
        walls = {"E1": "P-E1-11", "E2": "P-E2-29"}
        points = [f for f in self.items if f["zone"] == "daycare" and f["kind"] == "safety_point"]
        self.assertEqual(len(points), 2)
        for f in points:
            wall = self.walls[walls[f["level"]]]
            x, y = f["at"]
            self.assertAlmostEqual(abs(y-wall["from"][1]), wall["size"][0]/2)
            along = abs(x-wall["from"][0])
            for opening in wall["openings"]:
                start, end = opening["s"]
                self.assertTrue(along+.2 <= start or along-.2 >= end, f["id"])

    def test_daycare_mirror_faces(self):
        panels = json.loads((OUT/"scene.json").read_text())["panels"]
        mirrors = [f for f in self.items if f["kind"] == "dance_mirror"]
        self.assertEqual(len(mirrors), 2)
        for f in mirrors:
            x,y = f["at"]
            candidates = [(a,b) for a,b,n in panels if n == [0,-1,0] and abs(a[1]-y+.029)<1e-5]
            self.assertEqual(len(candidates),1)
            a,b = candidates[0]
            self.assertAlmostEqual((a[0]+b[0])/2,x)
            self.assertAlmostEqual(abs(a[0]-b[0]),f["length"])
            self.assertAlmostEqual(a[2],f["z"]+.15)
            self.assertAlmostEqual(b[2]-a[2],f.get("h",1.3))

    def test_vanity_reflections(self):
        panels = json.loads((OUT/"scene.json").read_text())["panels"]
        mirrors = [f for f in self.items if f["kind"] in ("grooming_bar","wash_place","vanity") and f["level"] == "F1"]
        self.assertEqual(len(mirrors),14)
        for f in mirrors:
            angle = math.radians(f["rot_deg"])
            normal = np.array([-math.sin(angle), math.cos(angle),0])
            offset = {"grooming_bar":.045, "wash_place":.026, "vanity":.028}[f["kind"]]
            center = f["at"] + normal[:2]*offset
            matches = [a for a,b,n in panels if np.allclose(n,normal)
                       and np.allclose((np.array(a[:2])+b[:2])/2,center)]
            self.assertEqual(len(matches),1,f["id"])

    def test_prepared_mirror_faces_clear_backing(self):
        # Test actual mesh heights, not just the capture plane registry.
        locations = {tuple(np.round(f["at"],3)): f for f in self.items
                     if f["kind"] in ("wash_place","vanity","grooming_bar")}
        checked = set()
        with (OUT/"architecture.bin").open("rb") as stream:
            self.assertEqual(stream.read(4), b"GYM1")
            while header := stream.read(40):
                nv,ni,nm,kind = struct.unpack("<4I24x",header)
                start = stream.tell()
                stream.seek(nv*48+ni*4,1)
                matrices = np.fromfile(stream,"<f4",16*nm).reshape(-1,4,4)
                end = stream.tell()
                if kind != 32:
                    continue
                for matrix in matrices:
                    f = locations.get(tuple(np.round(matrix[3,:2].astype(float),3)))
                    if f is None:
                        continue
                    stream.seek(start)
                    mesh = np.fromfile(stream,"<f4",nv*12).reshape(-1,12)
                    stream.seek(end)
                    glass = mesh[mesh[:,11]==18]
                    if not len(glass):
                        continue
                    if f["kind"]=="wash_place":
                        back = mesh[(mesh[:,11]==22) & (mesh[:,2]>.90)]
                        self.assertGreaterEqual(glass[:,1].min()+1e-6,back[:,1].max())
                    self.assertAlmostEqual(glass[:,1].max(), {
                        "wash_place":.026, "grooming_bar":.045, "vanity":.028
                    }[f["kind"]],places=5)
                    checked.add(f["id"])
        self.assertEqual(checked,{f["id"] for f in locations.values()})

    def test_sliding_wall_capture(self):
        panels = json.loads((OUT/"scene.json").read_text())["panels"]
        crossing = [a[1] for a,b,n in panels if a[1]==b[1] and a[2]<1.55<b[2]
                    and min(a[0],b[0])<0<max(a[0],b[0]) and abs(a[1])<10]
        closed = [f["at"][1] for f in self.items if f["kind"]=="slide_wall" and f["state"]=="closed"]
        self.assertEqual(sorted(crossing),sorted(closed))

    def test_gate_clearances(self):
        gates, = [f for f in self.items if f["kind"]=="speed_gates"]
        with (OUT/"architecture.bin").open("rb") as stream:
            self.assertEqual(stream.read(4), b"GYM1")
            while header := stream.read(40):
                nv,ni,nm,kind = struct.unpack("<4I24x",header)
                if kind!=7:
                    stream.seek(48*nv+4*ni+64*nm,1)
                    continue
                glass = np.fromfile(stream,"<f4",12*nv).reshape(-1,12)
                stream.seek(4*ni,1)
                matrices = np.fromfile(stream,"<f4",16*nm).reshape(nm,4,4)
                if any(np.allclose(m[3,:2],gates["at"]) for m in matrices):
                    break
            else:
                self.fail("Missing gate glass")
        for index,(left,right) in enumerate(gates["lanes"]):
            middle = (left+right)/2
            x = glass[(glass[:,0]>left)&(glass[:,0]<right),0]
            # Positive and negative halves are separate leaves, including
            # the end faces of both panels at the closed position.
            if index in gates["open_"]:
                self.assertGreater(np.min(abs(x-middle)),(right-left)/2-.04)
            else:
                self.assertAlmostEqual(x[x<middle].max(),middle-.008,places=5)
                self.assertAlmostEqual(x[x>middle].min(),middle+.008,places=5)

    def test_locker_door_reflections(self):
        panels = json.loads((OUT/"scene.json").read_text())["panels"]
        doors = json.loads((OUT/"door_mirrors.json").read_text())
        self.assertEqual(len(doors),4)
        for door in doors:
            self.assertIn(door,panels)
            a,b,n = np.array(door)
            self.assertAlmostEqual(np.linalg.norm(n),1.,places=5)
            self.assertAlmostEqual((a-b)@n,0.,places=5)
            self.assertAlmostEqual(abs(a[2]-b[2]),.42,places=5)
            self.assertAlmostEqual(np.linalg.norm(a[:2]-b[:2]),.22,places=5)

    def test_connector_fixture_grid(self):
        lights = np.fromfile(OUT/"lights.bin","<f4").reshape(-1,16)
        grid = np.fromfile(OUT/"cells.bin","<i4").reshape(-1,16)
        cells = grid[:6400].reshape(4,40,40,16)
        self.assertEqual(len(grid),6402)
        for side,row in enumerate(grid[6400:]):
            lamps = lights[row[row>=0]]
            self.assertEqual(len(lamps),16)
            self.assertTrue(((lamps[:,1]>0)==side).all())
            self.assertEqual((lamps[:,7]<-2.).sum(),6)
        disks = np.flatnonzero(lights[:,15]<0)
        grazers = np.flatnonzero(np.isclose(lights[:,2],.01) & (lights[:,6]>0))
        self.assertEqual(len(disks),6)
        self.assertEqual(len(grazers),7)
        for index in np.r_[disks,grazers]:
            x,y = lights[index,:2]
            self.assertIn(index,cells[3,int((y+44)/2),int((x+40)/2),:8])
            self.assertFalse((cells[:3]==index).any())

    def test_locker_sight_lines(self):
        screens = json.loads((OUT/"scene.json").read_text())["screens"]
        openings, = [holes for axis,position,box,holes in screens if axis==2 and position==-.25]
        centres = [f["at"] for f in self.items if f["kind"]=="glass_floor"]
        self.assertEqual(len(openings),18)
        np.testing.assert_allclose(sorted(centres), sorted([[(x+u)/2,(y+v)/2] for x,y,u,v in openings]))
        # P-F1-41 runs west. Keep the original two wash openings when
        # projecting its geometry into the east-positive screen coordinate.
        wall, = [holes for axis,position,box,holes in screens
                 if axis==1 and position==-4.2 and box[0]==-29.45]
        np.testing.assert_allclose(sorted(wall),[[-26.83,0,-25.03,2.4],[-22.83,0,-21.03,2.4]])

    def test_connector_transport(self):
        field = np.fromfile(OUT/"connector.rgba16","<f2").reshape(2,24,104,192,4)
        self.assertTrue(np.isfinite(field).all())
        self.assertGreaterEqual(field[0].min(),0)
        self.assertTrue(np.logical_and(field[1,:,:,:,3]>=0,field[1,:,:,:,3]<=1).all())
        def sample(x,y):
            return field[0,6,int((y+13)*4),int((x+34)*4)]
        # Diffusers bring electric bounce into windowless rooms. A missing
        # floor at z=0 would also admit daylight from below.
        bridge = sample(2.77,-1.35)
        for f in self.items:
            if f["kind"] == "oculus":
                room = sample(*f["at"])
                self.assertGreater(room[0],.002,f["id"])
                self.assertLess(room[3],.025,f["id"])
                self.assertGreater(bridge[3],room[3]+.035,f["id"])

    def test_counter_lights(self):
        lamps = np.fromfile(OUT/"lights.bin","<f4").reshape(-1,16)
        for f in self.items:
            if f["kind"] not in ("vanity","grooming_bar") or f["level"]!="F1":
                continue
            a = math.radians(f["rot_deg"])
            height = f.get("top",.86)+1.34 if f["kind"]=="vanity" else 2.12
            x,y = f["at"]
            position = [x-.075*math.sin(a),y+.075*math.cos(a),f["z"]+height]
            light, = lamps[np.linalg.norm(lamps[:,:3]-position,axis=1)<.001]
            self.assertAlmostEqual(2*light[3],f["length"]-.04,places=5)
            self.assertGreater(light[11],0.)
            self.assertLess(light[6],-.95)

    def test_ceiling_shadow_slots(self):
        lights = np.fromfile(OUT / "lights.bin", "<f4").reshape(-1, 16)
        slots = lights[lights[:,14] >= 0]
        self.assertLessEqual(len(slots), 304)
        for f in self.items:
            if f["kind"] == "downlight" and f["zone"] != "deck":
                position = [*f["at"], f["z"] + f["light"]["offset"][2]]
                self.assertTrue(np.any(np.linalg.norm(slots[:,:3] - position, axis=1) < 1e-4), f["id"])


if __name__ == "__main__":
    unittest.main()
