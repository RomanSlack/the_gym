"""Fern studio: the approach camera's view of the right bank, lit and graded like the approach shot, ferns only on a plain
moss bank; the dry-stone walls (landscape/elements/wall, from v019); the road (landscape/elements/road, from v034). Writes renders/ferns_full_vNNN.jpg (3200x1800, so the
v4 crops compare at full detail); landscape/elements/element_page.py ferns then cuts the crops and the flip page.
    systemd-run --user --scope -p MemoryMax=12G nice -n 19 /snap/blender/current/blender -b --factory-startup -t 12 \
        --python landscape/elements/ferns/studio.py
"""
import math
import sys
from pathlib import Path

import bmesh
import bpy
import numpy as np

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent), str(HERE.parent / "wall"), str(HERE.parent / "road")]
import fern  # noqa: E402
import studio_common as S  # noqa: E402
import wall  # noqa: E402
import road  # noqa: E402

import os  # noqa: E402
DRAFT = os.environ.get("STUDIO_DRAFT") == "1"                    # a quick look to /tmp, not a version
# IN_SCENE (landscape/elements/in_scene.py, Roman: "now the full thing please, both sides etc.. so we can compare to the full
# ref"): built into the real approach scene instead of the studio: no studio sky / camera / render, the banks run out onto
# the real ground (G(x, y): its height in these studio coordinates), and in_scene bends it all onto the real road after
import builtins  # noqa: E402
G = getattr(builtins, "ELEM_GROUND", None); IN_SCENE = G is not None
if IN_SCENE:
    sc = bpy.context.scene; coll = bpy.data.collections.new("elements"); sc.collection.children.link(coll)
else:
    sc = S.setup(res=(1200, 675) if DRAFT else (3200, 1800), samples=32 if DRAFT else 256)
    coll = sc.collection
_sd = sys.argv[sys.argv.index("--") + 1] if "--" in sys.argv and sys.argv.index("--") + 1 < len(sys.argv) else ""
rng = np.random.default_rng(int(_sd) if _sd.isdigit() and not IN_SCENE else 4)
ROAD_C, WALL_FACE, WALL_H = 12.2, 2.95, 0.6        # the road's centre line (y), the wall face off it, its height


TOPF = {}                                          # the walls' top line per side (wall.build)


def bank_z(x, y, side):
    """The bank behind the wall (side +1 right / north, -1 left): it starts inside the back of the top course, just under
    the stones' tops, and rolls up over a mossy shoulder (Roman on v022: "the ground plane needs to fold over or down onto
    the stones"; the bank's lip showed behind them), then rises at ~27 deg, gently lumpy."""
    o = (y - ROAD_C) * side - WALL_FACE; s = o - 0.4
    lump = 0.12 * math.sin(x * 0.9 + y * 0.4) + 0.08 * math.sin(x * 2.3 - y * 1.7 + side)
    far = WALL_H + max(s, 0) * 0.5 + lump * min(max(s, 0) / 0.6, 1)
    if IN_SCENE:                                   # out onto the real ground (the real cut's rule: never below a gentle fall from the top)
        w2 = min(max((s - 0.3) / 2.5, 0.0), 1.0); w2 = w2 * w2 * (3 - 2 * w2)
        far = far * (1 - w2) + max(G(x, y) + 0.05 + 0.5 * max(lump, 0), WALL_H + 0.09 - 0.3 * max(s, 0)) * w2   # (v008 G + 0.5 lump: where the lump dipped the real ground's lime moss poked through)
    w = min(max((o - 0.13) / 0.55, 0.0), 1.0); w = w * w * (3 - 2 * w)
    if side not in TOPF:
        return far
    t = TOPF[side](x); e = min(max((o - 0.13) / 0.12, 0.0), 1.0)        # the front edge tucked just under the stone tops (v028: a carpet edge)
    near = t - 0.025 + 0.055 * e * e * (3 - 2 * e)
    return near * (1 - w) + far * w   # (v027 inside the stones: their whole tops showed, "too thick")


def grid(name, side, mat):
    bm = bmesh.new(); xs = np.arange(68, 108.01, 0.25); ys = np.arange(0, 13.01 if IN_SCENE else 10.01, 0.2)
    vs = [[bm.verts.new((x, ROAD_C + side * (WALL_FACE + 0.13 + yy), bank_z(x, ROAD_C + side * (WALL_FACE + 0.13 + yy), side))) for yy in ys] for x in xs]
    for i in range(len(xs) - 1):
        for j in range(len(ys) - 1):
            q = (vs[i][j], vs[i + 1][j], vs[i + 1][j + 1], vs[i][j + 1]); bm.faces.new(q if side > 0 else q[::-1]).smooth = True
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free(); o = bpy.data.objects.new(name, me); coll.objects.link(o); me.materials.append(mat)


MAPS = S.ROOT / "landscape" / "maps"
moss = S.image_mat("moss", MAPS / "moss_col.jpg", MAPS / "moss_h.png", scale=1.5, tint=(0.3, 0.32, 0.2))
for side in (1, -1):
    _, TOPF[side] = wall.build(rng, coll, 68.0, 105.0, ROAD_C + side * WALL_FACE, side, top=WALL_H)
    grid(f"bank_{side}", side, moss)
# the road (landscape/elements/road, from v034), wider than the walls' feet so nothing shows under them
road.surface(coll, 66.0, 108.0, ROAD_C, 2 * WALL_FACE + 1.0, edge_y=(ROAD_C + WALL_FACE, ROAD_C - WALL_FACE))
SW_RNG = np.random.default_rng(91)                              # its own stream: the approved layout stays put
for side in (1, -1):
    road.debris(rng, coll, 68.0, 105.0, ROAD_C + side * WALL_FACE, side, WALL_FACE)
    road.sweepings(SW_RNG, coll, 68.0, 105.0, ROAD_C + side * WALL_FACE, side, WALL_FACE)
# v4's road lies mostly in dappled tree shade (its sunlit patches ~0.45, the shade ~0.25; ours was all sun): crowns of the
# forest toward the sun as shadow-casters only (unseen by the camera and in reflections), their shade on the road and the
# left bank; the right bank, its ferns and walls stay in the sun as approved
def canopy_shade(rng_):
    el = math.radians(sc.get("sun_elevation_deg", 48.0)); az = math.radians(210.0)
    to_sun = np.array([math.sin(az) * math.cos(el), math.cos(az) * math.cos(el), math.sin(el)])
    bm_ = bmesh.new()
    for cx_ in np.arange(64.0, 110.0, 4.2):
        for cy_ in (ROAD_C - 2.6, ROAD_C + 0.4):
            if rng_.random() < 0.25:
                continue                                                  # gaps between the crowns: sun patches
            h_ = rng_.uniform(14, 20); base = np.array([cx_ + rng_.normal(0, 1.2), cy_ + rng_.normal(0, 0.6), 0.0]) + to_sun * h_ / math.sin(el)
            for _ in range(70):                                           # a crown of branch clumps, light through the gaps
                o_ = base + rng_.normal(0, [1.6, 1.3, 1.2]); r_ = rng_.uniform(0.25, 0.6)
                g_ = bmesh.ops.create_icosphere(bm_, subdivisions=1, radius=r_)
                bmesh.ops.translate(bm_, verts=g_["verts"], vec=tuple(o_))
    me_ = bpy.data.meshes.new("canopy_shade"); bm_.to_mesh(me_); bm_.free()
    o_ = bpy.data.objects.new("canopy_shade", me_); coll.objects.link(o_)
    for k_ in ("visible_camera", "visible_diffuse", "visible_glossy", "visible_transmission", "visible_volume_scatter"):
        setattr(o_, k_, False)


canopy_shade(np.random.default_rng(77))                   # (in the real scene too: the shade Roman approved on the road)

fern.load()
import understory  # noqa: E402
import boulder  # noqa: E402
import moss  # noqa: E402
# Roman on v009: "missing that mossy ground under growth ... and add in that rock too": v4's boulder up the right bank
BX, BY, BYAW, BS = 95.4, ROAD_C + WALL_FACE + 1.6, 0.35, (1.7, 1.4, 1.55)   # (v016 1.2 high: a flat dome)   # (where v4 has it in frame)


def keep(x, y):                                                   # nothing grows inside the boulder (its foot is overgrown)
    dx, dy = x - BX, y - BY; u = dx * math.cos(BYAW) + dy * math.sin(BYAW); v_ = -dx * math.sin(BYAW) + dy * math.cos(BYAW)
    return (u / (BS[0] / 2 * 0.85)) ** 2 + (v_ / (BS[1] / 2 * 0.85)) ** 2 > 1.0


bo, BP, BN = boulder.make(rng, "boulder", coll, (BX, BY, bank_z(BX, BY, 1) - 0.25), size=BS, yaw=BYAW)
moss.fuzz(rng, "boulder_moss", coll, BP, BN, h=(0.01, 0.045), radius=0.0008, pal=moss.OLIVE, clump=0.12)
# v007 (Roman on v006: "a couple bigger ferns and smaller ones and then it's just a lot of that scraggle ... grass and
# plants material"): the ferns are accents, ~0.6 crowns per m2 (v006: 3.5), mostly small, a few big ones
X0, X1, Y0, Y1 = 84.0, 104.5, ROAD_C + WALL_FACE + 0.35, ROAD_C + WALL_FACE + 9.0   # (behind the top course)
cx, cy = [], []
for _ in range(20000):
    x, y = rng.uniform(X0, X1), rng.uniform(Y0, Y1)
    if not keep(x, y) or min((math.hypot(x - a, y - b) for a, b in zip(cx, cy)), default=9) < rng.uniform(0.55, 0.9):
        continue
    cx.append(x); cy.append(y)
for _ in range(20000):                                                                # v4: ferns crowd the wall top
    x, y = rng.uniform(X0, X1), rng.uniform(Y0, Y0 + 1.1)
    if not keep(x, y) or min((math.hypot(x - a, y - b) for a, b in zip(cx, cy)), default=9) < rng.uniform(0.4, 0.6):
        continue
    cx.append(x); cy.append(y)
for i, (x, y) in enumerate(zip(cx, cy)):
    f_ = math.sin(x * 0.31 + 2.0) + 0.6 * math.sin(y * 0.9 + x * 0.12)              # colonies: neighbours share a species
    sp = "male" if f_ > -0.45 else "lady" if f_ > -1.1 else "buckler"
    sp = sp if rng.random() > 0.12 else rng.choice(["male", "lady", "buckler"])
    r_ = rng.random(); size = rng.uniform(0.4, 0.6) if r_ < 0.55 else rng.uniform(0.6, 0.8) if r_ < 0.9 else rng.uniform(0.85, 1.0)   # (v007-8 0.25-0.85: lost under the grass)
    near = (y - ROAD_C) - WALL_FACE < 0.7                                              # at the wall top: lean out over it
    fern.clump(rng, sp, size, f"fern_{i}", coll, loc=(x, y, bank_z(x, y, 1) - 0.03), lean_az=-math.pi / 2 if near else None, lean=0.6 if near else 0.0)
gz = lambda x, y: bank_z(x, y, 1)
understory.grass(rng, "scraggle", coll, gz, X0, X1, Y0 - 0.05, Y1, keep=keep)
nb = 0
for _ in range(int((X1 - X0) * (Y1 - Y0) * 8.0)):                                     # bilberry in patches
    x, y = rng.uniform(X0, X1), rng.uniform(Y0, Y1)
    if math.sin(x * 0.7 + 1) * math.sin(y * 1.1) < -0.2 or not keep(x, y):
        continue
    understory.bilberry(rng, f"bil_{nb}", coll, (x, y, gz(x, y))); nb += 1
print("bilberry", nb)
# the moss floor under it all: fuzz strands on the bank, 5000 / m2 near the camera, 1500 further off
pts = []
for x0_, x1_, dens in ((92.0, X1, 5000), (X0, 92.0, 1500)):
    n_ = int((x1_ - x0_) * (Y1 - Y0 + 0.05) * dens)
    xy = np.column_stack([rng.uniform(x0_, x1_, n_), rng.uniform(Y0 - 0.05, Y1, n_)])
    pts.append(xy[[keep(x, y) for x, y in xy]])
xy = np.concatenate(pts); Z = np.array([gz(x, y) for x, y in xy])
e = 0.05; gx = (np.array([gz(x + e, y) for x, y in xy]) - Z) / e; gy = (np.array([gz(x, y + e) for x, y in xy]) - Z) / e
Nrm = np.column_stack([-gx, -gy, np.ones(len(xy))]); Nrm /= np.linalg.norm(Nrm, axis=1, keepdims=True)
moss.fuzz(rng, "ground_moss", coll, np.column_stack([xy, Z]), Nrm)
print("clumps", len(cx))
for side in (1, -1):                                                                  # cracks + lips
    wall.dress(rng, coll, 68.0, 105.0, ROAD_C + side * WALL_FACE, side, WALL_H)
# the moss over the shoulder where the bank folds onto the stones, both sides (the right bank's floor moss covers its own)
for side in (1, -1):
    n_ = int(37 * 0.9 * 4000); xy = np.column_stack([rng.uniform(68, 105, n_), ROAD_C + side * (WALL_FACE + rng.uniform(0.13, 1.1, n_))])
    Z = np.array([bank_z(x, y, side) for x, y in xy]); Nr = np.tile([0.0, -0.3 * side, 1.0], (n_, 1)); Nr /= np.linalg.norm(Nr, axis=1, keepdims=True)
    moss.fuzz(rng, f"shoulder_moss_{side}", coll, np.column_stack([xy, Z]), Nr)
    n_ = int(37 * 0.25 * 14000); xy = np.column_stack([rng.uniform(68, 105, n_), ROAD_C + side * (WALL_FACE + rng.uniform(0.1, 0.35, n_))])   # dense along the edge
    Z = np.array([bank_z(x, y, side) for x, y in xy]) + 0.005; Nr = np.tile([0.0, -0.6 * side, 1.0], (n_, 1)); Nr /= np.linalg.norm(Nr, axis=1, keepdims=True)
    moss.fuzz(rng, f"edge_moss_{side}", coll, np.column_stack([xy, Z]), Nr, h=(0.01, 0.04))
# the left bank (Roman on v043: "the full thing please, both sides"; v4: grass-led, the ferns fewer, moss under it all),
# and the right bank on toward the loop. Further from the camera it gets cheaper (Roman: "lod of the moss and such doesn't
# have to be as high fidelity as it'll be further back"): moss strands 5000 / m2 near, 1500 mid, 400 far; grass thinner.
# Its own random stream: the approved right bank stays as it is.
LR = np.random.default_rng(57); cam_x = S.CAM["loc"][0]
gl = lambda x, y: bank_z(x, y, -1)
LX0, LX1, LY0, LY1 = 74.0, 104.5, ROAD_C - WALL_FACE - 9.0, ROAD_C - WALL_FACE - 0.35
lx, ly = [], []
for _ in range(16000):
    x, y = LR.uniform(LX0, LX1), LR.uniform(LY0, LY1)
    if min((math.hypot(x - a, y - b) for a, b in zip(lx, ly)), default=9) < LR.uniform(1.1, 1.8):
        continue
    lx.append(x); ly.append(y)
for _ in range(8000):                                                                  # a looser row along the wall top
    x, y = LR.uniform(LX0, LX1), LR.uniform(LY1 - 1.1, LY1)
    if min((math.hypot(x - a, y - b) for a, b in zip(lx, ly)), default=9) < LR.uniform(0.8, 1.2):
        continue
    lx.append(x); ly.append(y)
for i, (x, y) in enumerate(zip(lx, ly)):
    sp = LR.choice(["male", "lady", "buckler"], p=[0.45, 0.4, 0.15]); size = LR.uniform(0.4, 0.75) if LR.random() < 0.8 else LR.uniform(0.75, 0.95)
    near = (ROAD_C - y) - WALL_FACE < 0.7
    fern.clump(LR, sp, size, f"fern_l_{i}", coll, loc=(x, y, gl(x, y) - 0.03), lean_az=math.pi / 2 if near else None, lean=0.6 if near else 0.0)
understory.grass(LR, "scraggle_l_near", coll, gl, 92.0, LX1, LY0, LY1 + 0.05, tussocks_m2=16.0, loose_m2=260.0)   # (v4's left: more grass)
understory.grass(LR, "scraggle_l_far", coll, gl, LX0, 92.0, LY0, LY1 + 0.05, tussocks_m2=12.0, loose_m2=90.0, seg=4)
if IN_SCENE:                                                                            # the right bank toward the loop (the studio stopped at 84)
    understory.grass(LR, "scraggle_r_far", coll, gz, 74.0, X0, Y0 - 0.05, Y1, tussocks_m2=10.0, loose_m2=80.0, seg=4)
    for i in range(int((X0 - 74.0) * (Y1 - Y0) * 0.35)):
        x, y = LR.uniform(74.0, X0), LR.uniform(Y0, Y1)
        fern.clump(LR, LR.choice(["male", "lady", "buckler"]), LR.uniform(0.4, 0.8), f"fern_rf_{i}", coll, loc=(x, y, gz(x, y) - 0.03))
nb = 0
for _ in range(int((LX1 - LX0) * (LY1 - LY0) * 3.0)):
    x, y = LR.uniform(LX0, LX1), LR.uniform(LY0, LY1)
    if math.sin(x * 0.6 + 2) * math.sin(y * 1.3) < 0.1:
        continue
    understory.bilberry(LR, f"bil_l_{nb}", coll, (x, y, gl(x, y))); nb += 1


def moss_floor(name, g, x0, x1, y0, y1):
    pts = []
    for a_, b_ in ((max(x0, cam_x - 12), x1), (max(x0, cam_x - 24), min(x1, cam_x - 12)), (x0, min(x1, cam_x - 24))):
        if b_ <= a_:
            continue
        dens = 5000 if a_ >= cam_x - 12 else 1500 if a_ >= cam_x - 24 else 400
        n_ = int((b_ - a_) * (y1 - y0) * dens); pts.append(np.column_stack([LR.uniform(a_, b_, n_), LR.uniform(y0, y1, n_)]))
    xy_ = np.concatenate(pts); Z_ = np.array([g(x, y) for x, y in xy_])
    gx_ = (np.array([g(x + e, y) for x, y in xy_]) - Z_) / e; gy_ = (np.array([g(x, y + e) for x, y in xy_]) - Z_) / e
    N_ = np.column_stack([-gx_, -gy_, np.ones(len(xy_))]); N_ /= np.linalg.norm(N_, axis=1, keepdims=True)
    moss.fuzz(LR, name, coll, np.column_stack([xy_, Z_]), N_)


moss_floor("ground_moss_l", gl, LX0, LX1, LY0, LY1 + 0.05)
if IN_SCENE:
    moss_floor("ground_moss_rf", gz, 74.0, X0, Y0 - 0.05, Y1)
print("left bank: ferns", len(lx), "bilberry", nb)
if not IN_SCENE:
    S.bc.camera(sc, "approach", S.CAM["loc"], S.CAM["tgt"], S.CAM["lens"])
    out = HERE / "renders"; v = S.next_version(out, "ferns_full")
    S.render(sc, "approach", Path("/tmp/studio_draft.jpg") if DRAFT else out / f"ferns_full_v{v:03d}.jpg")
