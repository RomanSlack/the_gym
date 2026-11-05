"""The approved elements in the real approach scene (Roman on v043: "now the full thing please, both sides etc.. so we can
compare to the full ref"). Called by landscape/entrance_study.py (ENT_ELEMENTS=1, the approach shot) just before it renders:
  1. takes out the scene's own road walls, cut banks, their plants, boulders and ledges, and the road ribbon east of x 67
  2. builds the bank studio (ferns/studio.py: walls, road, sweepings, both banks, boulder) in its own straight-road frame,
     its banks running out onto the real ground
  3. bends all of it onto the real road: each point x keeps its x, moves sideways by the road's offset there and up by
     the road's height (the road wanders ~1.6 m and climbs ~0.6 m over the stretch; the stones turn with it)
"""
import builtins
import math
import os
import runpy
from pathlib import Path

import bpy
import numpy as np
from mathutils import Matrix

HERE = Path(__file__).resolve().parent
ROAD_C = 12.2
CACHE = HERE.parents[1] / "landscape" / "work" / "elements_approach.blend"   # ENT_ELEMENTS_REBUILD=1 after an element changes
GONE = ("road_walls_", "road_banks", "road_wall_cap", "bank_boulder_", "bank_ledge_", "road_verge_")


def place(ground_far, RD):
    ra = bpy.data.objects["road_asphalt"]; mw = ra.matrix_world
    V = np.array([(mw @ v.co)[:] for v in ra.data.vertices])
    xs = np.arange(60.0, 112.01, 0.5)
    zs = np.array([V[np.abs(V[:, 0] - x) < 0.7, 2].mean() if (np.abs(V[:, 0] - x) < 0.7).any() else np.nan for x in xs])
    ok = ~np.isnan(zs); zs = np.interp(xs, xs[ok], zs[ok])
    dy = lambda x: np.interp(x, RD[:, 0], RD[:, 1]) - ROAD_C
    zr = lambda x: np.interp(x, xs, zs)
    ang = lambda x: math.atan2(dy(x + 0.5) - dy(x - 0.5), 1.0)
    for o in list(bpy.data.objects):
        if o.name.startswith(GONE):
            bpy.data.objects.remove(o, do_unlink=True)
    for nm in ("road_asphalt", "road_shoulders"):                      # east of the loop: ours
        o = bpy.data.objects.get(nm)
        if o:
            import bmesh
            bm = bmesh.new(); bm.from_mesh(o.data); mw_ = o.matrix_world
            bmesh.ops.delete(bm, geom=[v for v in bm.verts if (mw_ @ v.co).x > 67.0], context="VERTS"); bm.to_mesh(o.data); bm.free()
    # the real ground under our road, walls and the banks' first 3 m pushed below them (draft v007: terrain_detail, its moss
    # texture, poked up through the asphalt along both wall feet; Roman: "the moss is ... spilling into the road and clipping")
    for nm in ("terrain_detail", "terrain"):
        o = bpy.data.objects.get(nm)
        if not o or o.type != "MESH":
            continue
        me = o.data; mw_ = np.array(o.matrix_world); P = np.empty(len(me.vertices) * 3); me.vertices.foreach_get("co", P); P = P.reshape(-1, 3)
        W = (mw_ @ np.c_[P, np.ones(len(P))].T).T[:, :3]
        sel = (W[:, 0] > 66.5) & (W[:, 0] < 109) & (np.abs(W[:, 1] - (ROAD_C + dy(W[:, 0]))) < 2.95 + 3.0)
        W[sel, 2] = np.minimum(W[sel, 2], zr(W[sel, 0]) - 0.15)
        far_ = (W[:, 0] > 66.5) & (W[:, 0] < 109) & ~sel & (np.abs(W[:, 1] - (ROAD_C + dy(W[:, 0]))) < 2.95 + 13.5)
        W[far_, 2] -= 0.08                                              # (and under the rest of the banks, just below ours)
        P = (np.linalg.inv(mw_) @ np.c_[W, np.ones(len(W))].T).T[:, :3]; me.vertices.foreach_set("co", P.ravel()); me.update()
        print("ground lowered under the elements:", nm, int(sel.sum()), "verts", flush=True)
    if CACHE.exists() and os.environ.get("ENT_ELEMENTS_REBUILD") != "1":     # built before: just load it (seconds)
        with bpy.data.libraries.load(str(CACHE), link=False) as (src, dst):
            dst.collections = ["elements"]
        bpy.context.scene.collection.children.link(dst.collections[0]); print("elements: from the cache", CACHE, flush=True)
        bend(dy, zr, ang); return
    # the real ground's height, sampled once on a 25 cm grid in studio coordinates (asking the terrain per moss strand, millions
    # of times, took 25 min+), then read bilinearly
    gx_, gy_ = np.arange(64.0, 112.01, 0.25), np.arange(-6.0, 30.01, 0.25)
    GH = np.array([[ground_far(x, y + dy(x)) - zr(x) for y in gy_] for x in gx_])
    def gi_(x, y):
        fx = min(max((x - gx_[0]) / 0.25, 0), len(gx_) - 1.001); fy = min(max((y - gy_[0]) / 0.25, 0), len(gy_) - 1.001)
        i, j = int(fx), int(fy); u, v = fx - i, fy - j
        return float(GH[i, j] * (1 - u) * (1 - v) + GH[i + 1, j] * u * (1 - v) + GH[i, j + 1] * (1 - u) * v + GH[i + 1, j + 1] * u * v)
    builtins.ELEM_GROUND = gi_
    print("ground grid", GH.shape, flush=True)
    runpy.run_path(str(HERE / "ferns" / "studio.py"), run_name="elements")
    del builtins.ELEM_GROUND
    CACHE.parent.mkdir(exist_ok=True); bpy.data.libraries.write(str(CACHE), {bpy.data.collections["elements"]}, fake_user=True)   # (unbent; landscape/work: not committed)
    print("elements: cached to", CACHE, flush=True)
    bend(dy, zr, ang)


def bend(dy, zr, ang):
    import bmesh
    coll = bpy.data.collections["elements"]; n_big = n_small = 0
    for o in coll.all_objects:
        if o.type == "MESH":
            me = o.data; P = np.empty(len(me.vertices) * 3); me.vertices.foreach_get("co", P); P = P.reshape(-1, 3)
            Pw = (np.array(o.matrix_basis) @ np.c_[P, np.ones(len(P))].T).T[:, :3]
            big = np.ptp(Pw[:, 0]) > 1.5
        elif o.type == "CURVES":
            big = True
        else:
            big = False
        if big:
            if o.type == "MESH":
                bm = bmesh.new(); bm.from_mesh(me); bm.transform(o.matrix_basis)
                for _k in range(6):
                    long_ = [e for e in bm.edges if abs(e.verts[0].co.x - e.verts[1].co.x) > 0.6]
                    if not long_:
                        break
                    bmesh.ops.subdivide_edges(bm, edges=long_, cuts=1, use_grid_fill=True)
                bm.to_mesh(me); bm.free(); o.matrix_basis = Matrix.Identity(4)
                P = np.empty(len(me.vertices) * 3); me.vertices.foreach_get("co", P); Pw = P.reshape(-1, 3)
                Pw[:, 1] += dy(Pw[:, 0]); Pw[:, 2] += zr(Pw[:, 0])
                me.vertices.foreach_set("co", Pw.ravel()); o.matrix_basis = Matrix.Identity(4); me.update()
            else:
                cv = o.data; P = np.empty(len(cv.points) * 3, np.float32); cv.position_data.foreach_get("vector", P); P = P.reshape(-1, 3)
                P = (np.array(o.matrix_basis) @ np.c_[P, np.ones(len(P))].T).T[:, :3]
                P[:, 1] += dy(P[:, 0]); P[:, 2] += zr(P[:, 0])
                cv.position_data.foreach_set("vector", P.astype(np.float32).ravel()); o.matrix_basis = Matrix.Identity(4)
            n_big += 1
        else:
            x = o.location.x; o.location.y += float(dy(x)); o.location.z += float(zr(x)); o.rotation_euler.z += ang(x); n_small += 1
    print("elements placed:", n_big, "bent", n_small, "moved", flush=True)
