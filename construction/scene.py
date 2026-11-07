"""Construction scene, built stage by stage from the model (see CONSTRUCTION_PLAN.md).

blender -b --factory-startup --python construction/scene.py -- <stage> [render]
  stage 0: site, the land before any works (no trees, no building)
  stage 1: + foundations (construction pit, cofferdam, anchors, footings, rafts, retaining walls, waterproofing, drainage)
  stage 3: + structure (PT concrete floors, glulam + CLT roofs with eaves, lounge girders, cores, stairs)
Writes construction/out/stage_<n>.blend (+ renders), one collection per phase.
"""
import json
import sys
from pathlib import Path

import math
import numpy as np
import bpy

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "construction"))
import bl_common as bc  # noqa: E402
import shoot  # noqa: E402

args = sys.argv[sys.argv.index("--") + 1:]
STAGE = int(args[0]) if args else 0
RENDER = "render" in args
DRAFT = "draft" in args  # quick looks: 48 samples (denoised) at 1280 x 720
NIGHT = "night" in args  # after dark: the sky near black, only the building's own lights; renders get a _night name
import time as _time
_T0 = _time.time()
def _tick(what):
    print(f"[time] {what}: {_time.time() - _T0:.0f} s", flush=True)
OUT = ROOT / "construction" / "out"; OUT.mkdir(parents=True, exist_ok=True)
RV, SITE = ROOT / "terrain" / "out" / "ravine", ROOT / "terrain" / "out" / "site"
model = json.loads((ROOT / "model" / "building.json").read_text())
DATUM = model["project"]["datum"]["masl"]
rng = np.random.default_rng(3)

bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
bc.world_and_render(scene)
if NIGHT:
    for o_ in [o_ for o_ in scene.objects if o_.type == "LIGHT" and o_.data.type == "SUN"]:
        bpy.data.objects.remove(o_)
    scene.world.node_tree.nodes["Background"].inputs["Strength"].default_value = 0.003
if STAGE >= 4:  # forest + glass: Cycles on the GPU, short tiles so the desktop stays responsive
    scene.render.engine = "CYCLES"; scene.cycles.device = "GPU"; scene.cycles.tile_size = 256
    scene.cycles.samples = 48 if DRAFT else 128 if STAGE >= 5 else 64; scene.cycles.use_denoising = True
    if DRAFT:
        scene.render.resolution_percentage = 80
    if RENDER:
        bc.gpu_or_stop()
ONLY = next((a_.split(":", 1)[1].split(",") for a_ in args if a_.startswith("only:")), None)  # e.g. only:style_gorge,style_aerial
if STAGE >= 4 and ONLY and all(n_.startswith("eq") for n_ in ONLY):  # layout check shots (Roman 2026-10-28: "720p is fine not a ton of samples")
    scene.render.resolution_x, scene.render.resolution_y, scene.render.resolution_percentage = 1280, 720, 100
    scene.cycles.samples = 24
EQUIP_FLOORS = ("gym_f1", "gym_f2", "gym_f3")  # the gym floors whose equipment layout (model/layouts/<name>.json) is placed in 3D
CAMS = {
    "site_aerial": ((150, -170, 110), (0, 0, -8), 30),
    "ravine_upstream": ((4, -95, -3.5), (-2, 25, -2), 20),
    "site_top": ((5, 0, 300), (5, 0.01, 0), ("ORTHO", 150)),
    "pit_overview": ((-70, -85, 45), (-5, 0, -10), 26),
    "pit_east": ((80, 40, 30), (5, 5, -8), 26),
    "cofferdam": ((14, -50, 4), (-6, -10, -12), 22),
    "pit_floor": ((-26, 8, -3), (-12, -20, -16), 18),
    "frame_overview": ((-85, -95, 42), (-2, -2, -4), 26),
    "frame_east": ((75, 45, 22), (2, -4, -3), 24),
    "frame_gorge": ((3, -62, -6), (1, -5, -2), 22),
    "roof_eaves": ((-48, -52, 9), (-28, -32, 4), 24),
    "lounge_deck": ((3, -24, 1.7), (3, 2, 3.2), 18),
    "hall_f1": ((-9, -32, 1.7), (-24, 8, 3.8), 16),
    # F1, the hall with its equipment (Roman 2026-10-26): at eye level (1.6 m) unless noted
    "eq1_gallery": ((-9.3, -9.9, 1.6), (-15.0, -22.0, 1.2), 22),          # in from the gallery: the hall opening up
    "eq1_spiral": ((-20.6, -10.6, 1.62), (-12.0, -25.0, 1.1), 22),       # off the spiral's top landing
    "eq1_treadmills": ((-9.55, -33.4, 1.6), (-9.0, -16.0, 1.35), 22),    # down the river aisle behind the treadmills
    "eq1_river": ((-14.4, -26.8, 1.65), (-6.5, -24.0, 1.2), 24),        # over the cardio to the river
    "eq1_rig": ((-25.0, -30.0, 1.6), (-17.0, -21.5, 1.7), 22),           # from the mats: the Monkey Rig + the pull-up bars
    "eq1_pull": ((-17.95, -18.6, 1.6), (-17.95, -24.0, 1.6), 24),         # standing at the pull-up bars, the rig behind
    "eq1_pwr": ((-27.0, -21.0, 1.6), (-23.5, -15.2, 1.3), 22),           # the garden-side PWR Play island
    "eq1_bikes": ((-12.2, -29.6, 1.55), (-24.0, -33.4, 0.95), 22),       # along the bikes on the south glass, toward the garden
    "eq1_top": ((-17.9, -21.7, 20.0), (-17.9, -21.69, 0.0), ("ORTHO", 45.0)),   # top-down (roof clipped): the overlay check
    # F2 (floor -4.91, eye -3.31; Roman 2026-10-27: "now do F2 and F3")
    "eq2_racks": ((-21.0, -33.6, -3.31), (-25.5, -10.0, -3.55), 20),     # up the mirror wall: the staggered racks + flat benches
    "eq2_olympic": ((-19.0, -7.0, -3.31), (-27.5, 6.0, -3.7), 20),       # the olympic platforms in their two staggered lines
    "eq2_legs": ((-15.2, -9.7, -3.31), (-13.5, 6.0, -3.6), 18),          # off the spiral north into the leg hub
    "eq2_legext": ((-22.2, 5.8, -3.31), (-12.0, 7.6, -3.7), 18),         # the leg extension island, down the aisle from the smiths
    "eq2_cardio": ((-15.5, -2.8, -3.31), (-8.5, 7.0, -3.5), 20),          # the cardio by the glass + the PWR Play module
    "eq2_river": ((-9.9, -33.2, -3.31), (-8.6, -8.0, -3.6), 20),        # the selectorized legs facing the river
    "eq2_spiral": ((-13.7, -16.6, -3.29), (-22.0, -27.5, -3.75), 20),    # off the spiral: the bench + dumbbell islands
    "eq2_pod": ((-16.5, -35.0, -3.31), (-13.0, -38.8, -3.9), 16),        # inside private pod 2
    "eq2_top": ((-18.0, -14.0, 15.09), (-17.99, -14.0, -4.91), ("ORTHO", 57.0)),   # top-down, the river up (roof clipped)
    # F3 (floor -9.77, eye -8.17)
    "eq3_den": ((-20.0, -33.6, -8.17), (-26.0, -12.0, -8.45), 20),       # the den: 18 benches in two staggered rows at the mirror
    "eq3_spiral": ((-16.3, -19.6, -8.15), (-27.0, -24.5, -8.6), 20),     # off the spiral at the bottom, toward the den
    "eq3_maze": ((-12.6, -5.8, -8.17), (-19.0, 3.0, -8.45), 20),          # the PWR Play maze
    "eq3_rig": ((-27.6, -9.6, -8.17), (-23.5, 1.0, -8.0), 20),            # from the open floor: the Monster Rig
    "eq3_strongman": ((-27.0, 1.5, -8.17), (-24.0, 10.0, -8.6), 20),      # north of the rig: the strongman corner
    "eq3_lane": ((-12.0, -12.4, -8.17), (-12.9, -33.0, -8.7), 20),        # down the sled lane
    "eq3_river": ((-11.2, -31.6, -8.17), (-8.9, -5.0, -8.5), 20),         # the conditioning + upper machines by the river
    "eq3_altitude": ((-15.3, -34.9, -8.17), (-26.0, -38.4, -8.6), 18),   # the altitude training room
    "eq3_top": ((-18.0, -14.0, 10.23), (-17.99, -14.0, -9.77), ("ORTHO", 57.0)),   # top-down, the river up (roof clipped)
    # the zoned floors (Roman 2026-10-28: "show me some shots first please of the new zones"): rooms behind partitions, the spines
    "eq1_z_cal": ((-18.0, -31.0, 1.6), (-23.5, -26.5, 1.4), 20),          # the calisthenics room: the Monkey Rig on its tall wall
    "eq1_z_pull": ((-16.5, -20.5, 1.6), (-23.0, -25.0, 1.5), 20),         # the pull-up stations off the wall's north face, the mats
    "eq1_z_south": ((-19.0, -21.5, 1.6), (-21.5, -32.5, 1.4), 20),        # the calisthenics along the south glass (no partitions), from the mats
    "eq1_z_rig": ((-13.6, -27.0, 1.6), (-23.5, -32.6, 1.5), 20),          # down the calisthenics line: the pull-up stations, the Monkey Rig
    "eq2_z_spine": ((-11.8, -32.5, -3.31), (-12.2, 0.0, -3.5), 20),       # up the spine from the pods
    "eq2_z_racks": ((-27.5, -13.0, -3.31), (-23.5, -31.0, -3.6), 20),     # the rack room: the racks on their tall wall, the mirror
    "eq2_z_bench": ((-12.5, -27.0, -3.31), (-22.0, -28.5, -3.7), 20),     # off the spine into the bench room
    "eq2_z_leghub": ((-12.0, -8.0, -3.31), (-21.5, -6.0, -3.6), 20),      # off the spine into the leg hub
    "eq2_z_legroom": ((-13.2, 0.0, -3.31), (-21.5, 6.0, -3.6), 20),       # the leg room north of its tall wall
    "eq2_z_olympic": ((-22.0, 10.8, -3.31), (-27.0, 0.0, -3.7), 20),      # olympic from its north opening
    "eq3_z_den": ((-22.2, -18.0, -8.17), (-24.5, -32.0, -8.5), 20),       # down the den: the racks on its wall, the benches at the mirror
    "eq3_z_post": ((-16.0, -19.5, -8.17), (-19.0, -31.0, -8.6), 20),      # the posterior chain room off the spiral
    "eq3_z_func": ((-27.6, -9.0, -8.17), (-23.0, -5.0, -8.2), 20),        # the functional room: the rig on its tall wall
    "eq3_z_lane": ((-15.9, -32.5, -8.17), (-13.0, -14.0, -8.5), 20),      # the south spine beside the sled lane + its low wall
    "eq3_z_spine": ((-13.2, -11.0, -8.17), (-13.0, 10.0, -8.4), 20),      # the north spine: the maze, the upper machines
    # (2026-10-31, the access relayout: Roman's walk-through points, one camera each)
    "eq1_z_mu": ((-16.1, -27.2, 1.6), (-16.1, -33.5, 2.1), 20),           # the two muscle-up bars, nothing over them
    "eq1_z_cardio": ((-14.2, -18.6, 1.6), (-10.5, -27.5, 1.2), 20),       # the stepmills + ellipticals behind the treadmills
    "eq2_z_fore": ((-16.6, -10.3, -3.31), (-26.5, -14.5, -3.6), 20),      # the forecourt by the spiral: the racks wall stopped short
    "eq2_z_bay": ((-13.6, -20.0, -3.31), (-22.3, -23.0, -3.7), 20),       # the dumbbell bay: the racks on the mirror
    "eq2_z_legs2": ((-12.0, -0.5, -3.31), (-20.5, 9.0, -3.7), 20),        # the leg room: the island, the leg extensions facing the room
    "eq2_z_oly2": ((-23.4, -1.8, -3.31), (-26.0, 10.5, -3.8), 20),        # olympic: one line on the mirror, the aisle behind
    "eq3_z_den2": ((-27.6, -19.5, -8.17), (-21.5, -29.5, -8.6), 20),      # the den turned: the benches facing the mirrored den wall
    "eq3_z_foot": ((-12.6, -25.5, -8.17), (-17.0, -15.5, -8.4), 20),      # the spiral's foot from the sled lane: the guard, the lane's end
    "eq3_z_river": ((-8.7, -9.5, -8.17), (-9.6, -30.0, -8.7), 20),        # down the walk by the river: the row faces the water
    "eq3_z_carry": ((-21.4, -2.2, -8.17), (-25.5, 10.0, -8.8), 20),       # the carry lane turf west of the maze, the strongman
    "eq3_z_n34": ((-18.4, 2.8, -8.17), (-18.4, 10.5, -9.6), 20),          # the stair down to F4: the spine wall + its guards
    "eq3_z_peg": ((-25.2, -6.4, -8.37), (-29.1, -4.2, -7.3), 20),         # the pegboard at its new height
    "eq2_z_legs3": ((-13.2, 9.6, -3.31), (-19.0, -2.2, -3.7), 20),        # the leg room from the north-east: the rows facing the mirror
    "eq3_z_foot2": ((-12.6, -10.6, -8.17), (-17.95, -15.6, -8.9), 20),    # the spiral's low first turn from the north-east: the bars under it
    "eq1_z_mu2": ((-11.8, -28.0, 1.55), (-16.6, -32.6, 1.75), 22),        # the double muscle-up bar, three-quarter
    # third walk (2026-11-01)
    "eq2_z_pull": ((-25.8, -10.4, -3.31), (-25.8, -3.0, -3.6), 20),       # the pulling corner: four half racks on two mirrors, the opening to olympic
    "eq2_z_racks2": ((-22.9, -16.6, -3.31), (-25.2, -27.0, -3.7), 20),    # the rack room turned to the racks wall's mirror, chalk between
    "eq2_z_hub": ((-13.4, -9.3, -3.31), (-21.0, -4.5, -3.8), 20),         # the leg hub: the leg presses face to face, the second row
    "eq2_z_bench2": ((-15.3, -27.3, -3.4), (-21.5, -28.6, -4.0), 22),     # the bench room: bars on the hooks
    "eq2_z_lift": ((-24.4, -11.0, -3.31), (-29.6, -10.8, -3.4), 24),      # the W1 lift: car + doors centred in the stone
    "eq3_z_arms": ((-13.0, -4.6, -8.17), (-9.0, 3.5, -8.9), 20),          # the arms corner by the curl bars
    "eq3_z_func2": ((-25.0, -5.2, -8.17), (-29.2, -7.0, -8.5), 20),        # the functional room's west wall: mirror + dumbbells, pegboard, belts
    "eq3_z_post2": ((-16.0, -18.2, -8.17), (-19.6, -23.8, -8.9), 20),      # the posterior chain room: the dumbbells on the den wall's back
    "eq1_z_bands": ((-25.2, -28.6, 1.55), (-28.7, -31.2, 1.3), 22),       # the bands + dip belts by the rig
    "eq2_z_pulltop": ((-25.83, -6.2, -1.3), (-25.83, -6.19, -4.91), ("ORTHO", 8.5)),     # the pulling corner from above (symmetry check)
    "eq3_z_arms2": ((-14.6, 0.0, -8.17), (-9.0, 6.0, -9.0), 20),          # the arms corner's north half: the preachers, the Manta Ray
    # the gym floors as they stand (Roman 2026-10-14: what the main machine spaces look like): F2 machines along the river glass,
    # the plate-loaded + cable zone, F2 across from the free weights, F1 hall at eye height, F3 functional + the sled lane
    "gym_f2_machines": ((-8.2, -12.0, -3.25), (-17.0, -33.0, -3.7), 16),
    "gym_f2_cable": ((-17.4, 0.2, -3.25), (-7.5, -10.5, -3.5), 16),
    "gym_f2_across": ((-28.6, -10.6, -2.9), (-7.0, -22.0, -3.6), 14),
    "gym_f1_hall": ((-7.6, -33.2, 1.65), (-22.0, -10.0, 1.4), 16),
    "gym_f3_floor": ((-13.2, -33.4, -8.1), (-16.5, 10.0, -8.5), 16),
    "gym_ring_f2": ((-11.2, -8.4, -3.05), (-17.95, -14.85, -4.6), 17),
    "gym_ring_f1": ((-10.8, -22.0, 1.75), (-17.95, -14.85, 0.2), 17),
    "gym_wipes": ((-11.9, -10.2, -3.55), (-13.4, -11.6, -4.35), 28),
    "gym_stair_step": ((-21.9, -9.6, -3.25), (-19.7, -13.5, -4.4), 22),
    "gym_stair_top": ((-11.9, -10.4, 1.65), (-16.4, -13.6, 0.15), 20),
    "gym_stair_down": ((-22.3, -19.2, 2.45), (-16.2, -12.9, -1.3), 18),
    "gym_stair_landing": ((-15.6, -12.5, 1.65), (-18.4, -12.4, 0.2), 18),
    "gym_f2_west": ((-13.5, -21.0, -3.3), (-29.2, -15.5, -3.7), 18),
    "gym_f2_south": ((-16.0, -22.5, -3.3), (-15.0, -34.0, -3.5), 16),
    "gym_f3_west": ((-13.6, -19.5, -8.15), (-29.2, -13.0, -8.6), 18),
    "gym_f1_cores": ((-18.5, -23.5, 1.6), (-28.7, -16.5, 1.1), 18),
    "gym_den_river": ((-8.4, 7.5, -8.2), (-7.0, -18.0, -8.85), 20),
    "gym_den_fall": ((-10.6, 2.6, -8.2), (-6.9, 9.0, -9.3), 22),
    "gym_den_slit": ((-8.9, 5.4, -8.55), (-6.8, 8.6, -8.95), 26),
    "gym_den_outfall": ((-10.2, -29.0, -8.25), (-7.3, -33.0, -9.75), 22),
    "gym_den_glass": ((-9.3, -5.0, -8.35), (-6.5, -7.6, -8.85), 24),
    "gym_lift_f3": ((-24.0, -6.8, -8.15), (-29.4, -10.8, -7.6), 18),
    "gym_lift_f3_close": ((-27.3, -9.2, -8.25), (-29.8, -11.0, -8.0), 22),
    "gym_lift_f1": ((-23.5, -14.5, 1.65), (-28.9, -10.8, 2.4), 18),
    "lk_lift_men": ((-25.2, -2.6, 1.55), (-28.9, -2.9, 1.5), 16),
    "rec_lift": ((29.2, 12.2, 1.65), (24.0, 14.7, 2.2), 18),
    "gym_cab_w1": ((-31.16, -11.65, -8.17), (-28.16, -10.5, -8.4), 12),      # inside the cabs, from a back corner, wide (Roman)
    "lk_cab_men": ((-30.86, -3.7, 1.6), (-28.16, -2.6, 1.37), 12),
    "lk_cab_women": ((-30.86, 5.1, -13.79), (-28.16, 6.2, -14.02), 12),
    "rec_cab_e": ((22.4, 13.88, 1.72), (25.4, 15.03, 1.49), 12),
    "pool_from_lobby": ((-27.6, -2.4, -13.75), (-10.0, -17.0, -14.7), 16),
    "pool_south": ((-15.2, -32.6, -13.8), (-10.6, -10.0, -14.9), 16),
    "pool_edge": ((-15.9, -1.9, -14.55), (-8.6, -27.0, -14.95), 18),
    "pool_windows": ((-19.6, -13.0, -13.8), (-6.65, -16.5, -14.3), 18),
    "pool_lobby": ((-25.4, -3.0, -13.75), (-28.0, 10.0, -14.4), 16),
    "pool_loungers": ((-16.0, 3.0, -13.8), (-20.5, -12.0, -14.9), 18),
    "pool_recovery": ((-27.8, -18.0, -13.6), (-25.5, -32.0, -14.7), 16),
    "pool_recovery_bay": ((-28.6, -21.6, -13.85), (-24.6, -26.2, -14.75), 16),
    "pool_boots_close": ((-27.3, -24.2, -14.35), (-25.4, -22.9, -14.95), 30),
    "pool_lounger_close": ((-17.4, -11.0, -14.6), (-18.95, -12.9, -15.1), 26),
    "pool_thermal": ((-11.8, 4.9, -13.75), (-7.5, 9.5, -14.6), 16),
    "pool_thermal_w": ((-13.0, 5.3, -13.8), (-24.0, 8.5, -14.5), 16),
    "pool_sauna": ((-22.3, 7.8, -13.85), (-23.3, 11.8, -14.3), 14),
    "pool_steam": ((-12.9, 8.3, -13.9), (-14.8, 11.5, -14.6), 14),
    "pool_plunge": ((-10.5, 10.9, -13.9), (-6.5, 6.5, -14.6), 16),
    # the gym WCs (rock annex behind the gym wall; men's north of the spine, women's south)
    "gwc_f2_men": ((-30.0, -21.2, -3.35), (-37.5, -19.4, -4.0), 16),
    "gwc_f2_men_back": ((-38.0, -21.35, -3.35), (-32.2, -18.6, -4.0), 16),
    "gwc_f2_urinals": ((-36.7, -19.4, -3.4), (-34.2, -21.5, -4.2), 18),
    "gwc_f2_vanity": ((-32.4, -21.45, -3.35), (-30.9, -19.2, -4.0), 18),
    "gwc_f2_entry": ((-34.6, -20.2, -3.35), (-29.7, -20.4, -3.95), 18),
    "gwc_f2_doors": ((-25.6, -21.8, -3.35), (-29.2, -21.8, -3.9), 22),
    "gwc_f3_women": ((-30.0, -22.45, -8.2), (-37.5, -24.25, -8.85), 16),
    "gwc_f3_women_acc": ((-36.6, -23.85, -8.2), (-37.5, -26.3, -9.0), 16),
    "gwc_f4_women": ((-30.0, -22.45, -13.8), (-37.5, -24.25, -14.45), 16),
    "gwc_f4_men_back": ((-38.0, -21.35, -13.8), (-32.2, -18.6, -14.45), 16),
    # the south annex rooms (posing + the pods on F2, altitude on F3)
    "ann_posing": ((-28.2, -34.8, -3.3), (-23.2, -38.5, -3.95), 16),
    "ann_posing_mirror": ((-28.3, -37.125, -3.25), (-22.7, -37.125, -3.6), 18),
    "ann_posing_back": ((-23.4, -34.9, -3.2), (-28.6, -38.6, -4.0), 16),
    "ann_pod1": ((-17.6, -34.75, -3.3), (-22.3, -39.0, -4.1), 16),
    "ann_pod1_wall": ((-17.6, -37.1, -3.4), (-22.5, -37.1, -3.6), 16),
    "ann_pods_gym": ((-14.45, -29.0, -3.35), (-14.45, -34.1, -3.75), 18),
    "ann_alt": ((-15.0, -34.8, -8.0), (-28.6, -38.0, -8.6), 16),
    "ann_alt_w": ((-28.2, -35.0, -8.0), (-15.0, -38.8, -8.4), 16),
    "ann_alt_airlock": ((-21.0, -39.4, -8.1), (-22.45, -34.4, -8.5), 16),
    "ann_alt_gym": ((-22.45, -29.5, -8.2), (-22.45, -34.5, -8.6), 18),
    "pool_breathwork": ((-26.3, -34.6, -13.9), (-21.0, -38.5, -15.0), 14),
    "gym_den_across": ((-23.0, -4.0, -8.1), (-7.0, -6.0, -9.0), 16),
    "gym_den_across_s": ((-21.0, -28.5, -8.15), (-7.0, -3.0, -9.1), 16),
    "gym_den_stair_low": ((-15.2, -16.2, -7.7), (-7.0, -8.0, -9.3), 16),
    # the F3 -> F4 stair, redone 2026-11-06 (Roman: "redesign it so it is an actual stair case")
    "n34_top": ((-22.1, 3.2, -8.17), (-22.3, 9.0, -9.6), 18),             # F3: walking up to the top of the stair from the south
    "n34_down": ((-22.1, 7.2, -8.77), (-22.1, 10.6, -11.6), 16),          # on the upper flight, looking down to the half landing
    "n34_landing": ((-22.9, 11.6, -10.98), (-23.8, 6.3, -14.6), 16),      # on the half landing, looking down the lower flight
    "n34_foot": ((-27.8, 5.0, -13.79), (-22.5, 6.6, -13.3), 18),          # F4: from the pool lobby into the vestibule + up the stair
    "n34_f3_side": ((-15.5, 8.6, -8.17), (-23.0, 8.6, -9.2), 20),         # F3: across the atlas stones to the opening
    "n34_vest": ((-23.75, 7.0, -13.3), (-22.6, 4.6, -14.9), 18),          # F4: from the bottom steps onto the vestibule: the bench, the shoe line
    # the exit stairs (2026-11-06, Roman: "where else can we improve like the emergency stairwells next")
    "ex_w2_f3": ((-29.95, -25.45, -8.17), (-31.2, -31.0, -9.6), 14),       # W2, from its F3 door: down the flight beside the wall
    "ex_w2_up": ((-31.4, -29.8, -6.0), (-30.3, -26.0, -4.2), 14),          # W2, on the F3 -> F2 flight looking up to the F2 landing
    "ex_w3_f4": ((-8.6, 14.9, -13.79), (-14.5, 13.2, -14.4), 14),          # W3, from its F4 door (thermal suite): the first flight
    "ex_w1_out": ((-29.85, -13.35, 1.6), (-32.0, -12.6, 1.1), 16),          # W1 at F1: its new door out through the west wall
    "ex_w3_f3": ((-8.7, 12.7, -8.17), (-14.0, 14.2, -8.6), 14),            # W3 at F3, from the gym's door: up + down
    "ex_w3_rail": ((-10.6, 14.2, -13.1), (-12.0, 12.4, -13.3), 18),        # W3 at F4: the wall rail up close
    "ex_w2_mark": ((-29.85, -26.3, -8.2), (-31.9, -25.95, -8.4), 18),       # W2 at F3: the floor mark you face coming in
    "ex_w2_turn": ((-30.8, -33.4, -5.6), (-30.8, -29.6, -6.9), 16),         # W2, the F3 -> F2 half landing: the rail round the well's end
    "gym_stair_pass": ((-14.0, -10.1, -3.7), (-16.6, -11.6, -4.95), 20),
    "spiral": ((-12.5, -22, -8.0), (-17.95, -14.85, -4.5), 16),
    "daycare_garden": ((46, 82, 24), (22, 38, -5), 26),
    "style_gorge": ((3, -88, -1.0), (-1, 0, -1.5), 24),      # compare docs/style/bdarksod_gorge.jpg
    "style_aerial": ((95, -120, 70), (2, 2, -6), 30),        # compare bdarksod_aerial.jpg
    "gorge_falls": ((3.0, 4.0, -7.2), (-2.5, 36.0, -5.0), 30),   # falls 1 close, from the plunge pool's edge (Roman: "waterfall closer too")
    "style_arrival": ((60, -24, 2.0), (22, 4, 2.8), 22),     # compare bdarksod_arrival.jpg
    "west_garden": ((-62, -40, 4), (-26, -10, 2), 22),
    "garden_close": ((26, 45, -4.4), (23, 33.3, -2.4), 22),
    "stair_f3_f4": ((-13.0, 1.5, -13.7), (-18.5, 10.5, -12.3), 18),
    "towers_west": ((-46, -14, 3), (-30, -14, 0.5), 30),
    "river_window_f3": ((-9.0, -32.5, -8.2), (-9.0, 8, -8.6), 16),
    # reception (E1 floor = 0.12, eye 1.62)
    "rec_entry": ((29.7, 13.6, 1.62), (24.0, 9.0, 2.2), 18),
    "rec_from_cafe": ((27.5, -5.0, 1.62), (25.5, 14.0, 2.4), 18),
    "rec_ceiling": ((29.0, 15.2, 1.62), (21.0, 2.0, 4.9), 16),
    "rec_desk_wall": ((28.6, 9.0, 1.62), (24.1, 12.5, 1.6), 24),
    "rec_detail": ((25.6, 13.4, 0.95), (24.1, 14.6, 0.35), 30),
    "rec_desk": ((29.3, 7.6, 1.62), (25.4, 11.6, 1.1), 20),
    "rec_vestibule": ((26.6, 11.3, 1.62), (30.5, 11.3, 1.6), 20),
    "cafe_bar": ((28.6, 4.6, 1.62), (21.25, -1.35, 1.4), 18),
    "cafe_bridge": ((12.6, 4.8, 1.62), (19.5, -4.0, 1.4), 18),
    "cafe_window": ((25.2, -6.2, 1.4), (17.5, -8.9, 1.0), 20),
    "rec_art": ((28.4, 11.3, 1.62), (24.2, 11.3, 2.6), 18),
    "rec_art_close": ((24.9, 12.6, 2.4), (24.22, 13.2, 2.35), 50),
    "rec_corner_n": ((27.6, 13.0, 1.62), (24.0, 16.2, 2.2), 24),
    "rec_corner_s": ((27.6, 9.4, 1.62), (24.0, 6.8, 2.2), 24),
    "rec_mat": ((26.6, 12.9, 1.62), (30.2, 11.1, 0.15), 22),
    "rec_scraper": ((29.4, 13.6, 1.62), (32.2, 11.3, 0.1), 22),
    # public WCs (E1)
    "wc_w_aisle": ((14.9, 8.3, 1.62), (13.9, 15.8, 1.5), 16),
    "wc_w_vanity": ((14.3, 8.4, 1.62), (16.3, 11.6, 1.3), 18),
    "wc_w_light": ((15.9, 8.4, 1.5), (12.3, 13.5, 4.2), 15),
    "wc_m_aisle": ((17.2, 8.4, 1.62), (20.4, 13.4, 1.3), 16),
    "wc_acc": ((14.1, 13.9, 1.62), (13.0, 16.1, 0.9), 14),
    # daycare upper floor (E1), at a child's eye height where it helps
    "dc_kids": ((20.6, 21.9, 1.5), (13.8, 31.0, 1.8), 15),
    "dc_loft": ((13.3, 26.4, 1.3), (18.9, 31.6, 2.2), 16),
    "dc_story": ((19.0, 26.9, 1.2), (21.2, 24.4, 1.3), 20),
    "dc_toddler": ((21.8, 22.0, 1.2), (28.0, 29.0, 1.0), 16),
    "dc_wardrobe": ((29.7, 20.7, 1.5), (24.1, 17.6, 1.0), 18),
    "dc_wc": ((19.6, 20.9, 1.3), (19.6, 16.3, 0.5), 15),
    "dc_low_play": ((29.2, 22.0, -4.6), (14.0, 31.0, -4.7), 15),
    "dc_low_climb": ((19.5, 26.8, -4.7), (12.3, 30.5, -4.9), 18),
    "dc_low_sleep": ((16.6, 20.9, -4.7), (12.3, 18.0, -4.6), 15),
    "dc_low_store": ((27.3, 20.9, -4.6), (27.5, 16.4, -5.4), 15),
    "dc_low_mudroom": ((24.0, 28.6, -4.7), (30.3, 28.6, -5.1), 17),
    "garden_from_door": ((24.2, 34.0, -4.6), (28.5, 44.0, -5.3), 16),
    "garden_from_top": ((38.5, 51.5, 5.0), (27.5, 40.5, -6.0), 20),
    "garden_slide": ((34.0, 45.5, -4.5), (27.0, 47.3, -4.8), 18),
    "dc_low_track": ((29.0, 26.0, -3.6), (22.5, 30.5, -6.0), 15),
    "dc_nest": ((21.9, 23.6, 1.0), (25.4, 27.4, 0.9), 16),
    "dc_crown": ((22.6, 24.4, 0.8), (25.2, 27.2, 3.1), 14),
    "dc_window_nest": ((26.8, 22.6, 1.0), (30.4, 26.4, 0.6), 18),
    "dc_mirror": ((26.4, 25.6, 0.9), (28.6, 29.2, 0.8), 20),
    "wc_w_sanit": ((14.6, 9.6, 1.5), (16.3, 9.5, 0.9), 22),
    "wc_cell_in": ((13.85, 12.05, 1.4), (12.25, 12.05, 0.5), 18),
    "dc_changing": ((21.6, 19.4, 1.5), (23.9, 20.1, 1.0), 20),
    "rec_desk_staff": ((25.0, 9.2, 1.55), (25.8, 11.6, 0.95), 20),
    "rec_nook": ((27.4, 12.6, 1.5), (29.8, 14.6, 1.0), 20),
    "cafe_tables": ((24.9, -2.8, 1.45), (28.2, -5.5, 0.75), 20),
    "cafe_station": ((21.5, 2.8, 1.5), (22.6, 6.6, 1.1), 20),
    "cafe_menu": ((19.6, 3.4, 1.5), (20.7, 1.9, 1.15), 26),
    "wc_signs": ((16.5, 1.6, 1.62), (16.5, 6.8, 2.4), 20),
    "wc_acc_cord": ((13.2, 14.3, 1.55), (13.6, 16.1, 1.2), 18),
    "cafe_ring": ((18.6, -6.9, 1.55), (15.2, -4.4, 0.55), 18),
    "cafe_elva": ((25.6, -5.4, 1.3), (17.5, -4.6, 3.6), 14),
    "cafe_elva_close": ((19.0, -3.2, 1.5), (16.6, -6.0, 3.2), 22),
    "cafe_boulder": ((16.0, -3.75, 1.35), (15.4, -4.6, 0.4), 26),
    "wc_w_open": ((15.3, 12.6, 1.6), (12.4, 15.4, 1.0), 16),
    "wc_m_open": ((17.2, 13.2, 1.6), (20.5, 15.6, 1.0), 16),
    "wc_cell_open": ((15.6, 12.0, 1.55), (12.25, 12.06, 0.7), 22),
    "wc_m_cell_open": ((17.2, 12.06, 1.55), (20.66, 12.06, 0.7), 22),
    "wc_acc_basin": ((13.25, 14.2, 1.45), (12.3, 14.0, 0.75), 22),
    "wc_acc_in": ((13.9, 15.5, 1.6), (12.3, 15.2, 0.8), 16),
    "wc_m_urinal": ((18.4, 9.2, 1.45), (20.6, 9.9, 0.8), 20),
    "wc_w_doors": ((15.6, 8.4, 1.5), (13.0, 12.0, 1.6), 18),
    "cafe_view": ((21.3, -5.6, 1.4), (21.3, -9.5, 0.9), 16),
    "cafe_east": ((24.2, -1.0, 1.5), (28.6, -1.0, 0.8), 16),
    "cafe_wcwall": ((17.0, 1.8, 1.55), (17.0, 6.8, 2.0), 16),
    "br_join": ((15.5, -2.0, 1.4), (8.0, -1.0, 0.0), 22),
    # the lounge bridge + decks (F1 0.00 -> 0.12, eye ~1.65)
    "br_from_cafe": ((15.4, 2.9, 1.72), (-6.0, -1.8, 2.3), 17),
    "br_gates": ((14.7, 2.1, 1.6), (12.0, -1.1, 0.85), 22),
    "br_axis": ((9.6, -1.35, 1.66), (-6.45, -1.35, 2.5), 16),
    "br_to_cafe": ((-5.7, -2.4, 1.64), (12.0, -0.9, 2.1), 16),
    "br_glass": ((3.7, -5.0, 1.62), (2.775, -6.785, -0.4), 20),
    "br_glass_down": ((3.1, -6.1, 1.65), (2.775, -6.9, -6.0), 26),
    "br_ladder": ((6.6, -4.3, 1.45), (2.6, -0.8, 3.95), 17),
    "br_to_deck": ((3.4, 0.6, 1.64), (6.4, 9.5, 1.3), 18),
    "deck_n": ((11.2, 10.7, 1.66), (-4.5, 8.4, 1.2), 18),
    "br_open": ((6.2, -6.6, 1.66), (-1.5, 9.5, 1.3), 17),
    "br_stack": ((8.6, 3.6, 1.6), (11.5, 6.3, 1.4), 22),
    "br_track_s": ((6.2, -7.2, 1.1), (4.0, -9.45, 0.5), 24),
    # the gallery: where the bridge becomes the gym
    "gal_from_bridge": ((-2.6, -1.35, 1.66), (-11.6, -1.35, 1.5), 20),
    "gal_kilden": ((-8.5, -0.5, 1.55), (-11.9, -1.35, 1.25), 24),
    "gal_entries": ((-7.0, -7.4, 1.62), (-11.6, -0.4, 1.5), 18),
    "gal_south": ((-8.9, 10.6, 1.66), (-9.6, -20.0, 1.3), 18),
    "gal_floor": ((-7.6, -5.6, 1.35), (-9.6, -8.6, 0.0), 24),
    # the F1 locker rooms (phase 1: the shell)
    "lk_m_entry": ((-10.3, -3.15, 1.62), (-17.5, -3.2, 1.3), 18),
    "lk_m_aisle": ((-14.9, -3.7, 1.62), (-28.5, -2.6, 1.6), 17),
    "lk_m_wash": ((-20.2, -4.9, 1.62), (-29.0, -7.6, 1.5), 17),
    "lk_m_wc": ((-13.4, -4.75, 1.62), (-19.0, -8.0, 1.2), 17),
    "lk_w_aisle": ((-14.9, 6.9, 1.62), (-28.5, 5.6, 1.6), 17),
    "lk_w_wash": ((-20.2, 8.1, 1.62), (-29.0, 10.6, 1.5), 17),
    "lk_lobby": ((-30.2, 3.6, 1.62), (-35.0, -0.8, 1.2), 18),
    "lk_m_open": ((-20.6, -2.7, 1.5), (-24.3, -4.6, 0.6), 20),
    "lk_m_open2": ((-24.3, -2.5, 1.6), (-24.3, -8.0, 0.8), 20),
    "lk_m_drum": ((-20.74, -1.55, 1.5), (-21.6, 0.4, 1.25), 15),
    "lk_m_locker_open": ((-20.45, -1.2, 1.55), (-19.45, -0.15, 1.15), 16),
    "lk_m_locker_use": ((-20.9, -1.05, 1.55), (-21.9, 0.22, 1.15), 16),
    "lk_m_water": ((-17.5, -2.5, 1.6), (-16.6, -4.1, 1.25), 20),
    "lk_m_mouth": ((-21.6, -3.85, 1.6), (-20.74, -2.3, 1.7), 17),
    "lk_m_seat": ((-20.2, -1.0, 2.2), (-20.74, -0.3, 0.3), 16),
    "lk_m_west": ((-25.6, -6.0, 1.6), (-29.2, -7.2, 1.4), 17),
    "lk_m_fossen": ((-27.4, -5.0, 1.6), (-28.3, -9.2, 1.25), 18),
    "lk_m_urinal": ((-17.95, -6.55, 1.62), (-19.4, -8.6, 0.9), 14),
    "lk_m_shower": ((-25.0, -6.0, 1.6), (-25.0, -9.2, 1.1), 18),
    "lk_w_wc": ((-13.4, 8.2, 1.62), (-18.5, 11.0, 1.1), 17),
    "lk_w_drum": ((-20.74, 4.0, 1.5), (-21.6, 2.1, 1.25), 15),
    "lk_m_falls": ((-23.93, -2.55, 1.45), (-23.93, -4.3, 1.4), 20),
    "lk_m_shoe": ((-12.1, -3.6, 1.6), (-14.4, -1.0, 0.8), 19),
    "lk_m_groom": ((-28.3, -3.0, 1.6), (-27.0, -0.4, 1.3), 18),
    "deck_n_falls": ((0.3, 7.08, 1.7), (-3.0, 32.0, -1.0), 20),
    # Kulpen, the outdoor sauna (stage 6): from the path, across the pool, from the north (the mound), on the deck, the porch, inside
    "ku_path": ((-27.5, 83.5, 2.0), (-22.6, 95.0, 2.3), 24),
    "ku_pool": ((1.5, 89.0, 0.6), (-20.0, 96.0, 1.4), 26),
    "ku_north": ((-31.5, 107.5, 3.6), (-23.0, 97.0, 3.0), 22),
    "ku_deck": ((-14.9, 92.6, 1.35), (-20.0, 97.6, 1.1), 18),
    "ku_porch": ((-21.0, 90.9, 2.1), (-24.6, 93.3, 1.3), 20),
    "ku_hot": ((-21.25, 96.45, 2.15), (-24.8, 99.4, 1.25), 15),
    "ku_hot_view": ((-24.95, 98.3, 2.35), (-20.5, 97.3, 1.65), 17),
    "ku_changing": ((-24.4, 93.9, 2.2), (-22.6, 96.05, 1.0), 15),
    "deck_s": ((11.4, -12.15, 1.66), (-4.5, -10.4, 1.1), 18),
    "dc_staff": ((16.3, 20.6, 1.62), (12.4, 18.0, 1.4), 16),
    "dc_staff_wc": ((15.9, 20.6, 1.62), (16.2, 17.2, 1.0), 18),
    "dc_gate": ((18.9, 23.2, 1.3), (21.25, 21.85, 0.6), 18),
    "dc_staff_door": ((15.2, 24.4, 1.62), (14.6, 21.2, 1.2), 18),
    "dc_low_banners": ((27.5, 22.4, -4.4), (17.0, 31.0, -2.6), 14),
    "dc_low_music": ((18.6, 28.4, -4.8), (15.2, 33.0, -5.2), 18),
    "dc_low_wc": ((19.6, 20.9, -4.75), (19.6, 16.3, -5.5), 15),
    "dc_low_tube": ((21.0, 23.4, -4.6), (16.6, 25.0, -3.2), 16),
    "dc_low_fort": ((24.6, 26.4, -4.6), (21.0, 30.4, -5.6), 18),
    "dc_low_wheels": ((26.5, 25.6, -4.75), (26.4, 21.3, -5.6), 17),
    "dc_tube_top": ((20.3, 22.3, 1.62), (16.6, 25.0, 0.2), 18),
    "dc_tube_down": ((19.8, 27.3, 1.75), (16.6, 25.0, -2.6), 16),
    "dc_story_close": ((19.6, 24.6, 1.3), (21.2, 24.6, 1.35), 24),
    "dc_lake_close": ((28.75, 27.2, 1.0), (28.75, 29.2, 0.95), 24),
}

# ---------------------------------------------------------------- terrain for this stage
DX0, DX1, DY0, DY1 = -320, 620, -320, 900
c = (slice(1000 + DY0, 1000 + DY1), slice(1000 + DX0, 1000 + DX1))
natural = np.load(RV / "natural_eroded_1m.npy")
rock = np.load(RV / "rock_natural_1m.npy")  # rock on the natural ravine walls (incl. where the building will go)
cut = np.zeros_like(natural)
H = natural.copy()
if STAGE >= 1:
    pit = np.load(ROOT / "construction" / "out" / "pit_1m.npy")  # written by tools/foundations.py
    ew = np.load(ROOT / "construction" / "out" / "earthworks_1m.npy")  # cut / fill: road, garden, ledge, sauna pad (tools/foundations.py)
    H = np.minimum(natural + ew, pit)
    cut = (H < natural - 0.05).astype(np.float32)
if STAGE >= 4:  # backfilled against the walls + final grading: the finished site terrain, river back in its bed
    H = np.load(RV / "eroded_1m.npy"); rock = np.load(RV / "rock_1m.npy"); cut = np.zeros_like(H)
    # backfilled terrain + the enclosed volumes cut out of it (written by tools/envelope.py)
    H = np.load(OUT / "finished_1m.npy")
    VOIDS = json.loads((OUT / "voids.json").read_text())
if STAGE >= 6:  # stage 6 earthworks: Kulpen's decks (the ground taken down clear of the joists)
    import sauna  # noqa: E402  (construction/sauna.py)
    H = sauna.grade(H)

site0 = bc.collection("0 · site")
if STAGE >= 4:  # a local patch round the building gets the volumes cut out exactly; the rest stays one plain grid
    import ground  # noqa: E402  (construction/ground.py)
    Hc, Rc, Cc = H[c], rock[c], cut[c]
    GM = ground.ground_masks(Hc.shape, c, ROOT / "model" / "forest_sr16.npz", np.load(RV / "features_1m.npy").astype(int), rock, np.load(RV / "water_1m.npy"))
    GM["cut"] = Cc
    r0, r1, c0, c1 = -50 - DY0, 50 - DY0, -50 - DX0, 70 - DX0  # patch rows / cols in the cropped grid
    keep = np.ones((Hc.shape[0] - 1, Hc.shape[1] - 1), bool); keep[r0:r1, c0:c1] = False
    if STAGE >= 6:  # Kulpen's ground: a fine patch with the mound grown out of it (construction/sauna.py)
        keep[sauna.patch_slices(DX0, DY0)] = False
    terr = bc.grid_mesh("terrain_detail", Hc, DX0 + 0.5, DY0 + 0.5, 1.0, GM, coll=site0, keep=keep)
    bc.terrain_material()  # still used by the far context ring
    TM = ground.terrain_material_v2()
    terr.data.materials.append(TM)
    patch = bc.grid_mesh("terrain_building", Hc[r0:r1 + 1, c0:c1 + 1], DX0 + 0.5 + c0, DY0 + 0.5 + r0, 1.0,
                         {k: v[r0:r1 + 1, c0:c1 + 1] for k, v in GM.items()}, coll=site0)
    patch.data.materials.append(TM)
    if STAGE >= 6:
        sauna.ground_patch(H, GM, DX0, DY0, TM, site0)
    vs, fs = [], []
    for (x0_, y0_, x1_, y1_), zb, zt in VOIDS:
        b = len(vs)
        vs += [(x0_, y0_, zb), (x1_, y0_, zb), (x1_, y1_, zb), (x0_, y1_, zb), (x0_, y0_, zt), (x1_, y0_, zt), (x1_, y1_, zt), (x0_, y1_, zt)]
        fs += [(b, b + 3, b + 2, b + 1), (b + 4, b + 5, b + 6, b + 7), (b, b + 1, b + 5, b + 4), (b + 1, b + 2, b + 6, b + 5), (b + 2, b + 3, b + 7, b + 6), (b + 3, b, b + 4, b + 7)]
    voids = bc.mesh_from("building_voids", vs, fs, smooth=False, coll=site0); voids.hide_render = True; voids.hide_viewport = True
    md = patch.modifiers.new("voids", "BOOLEAN"); md.operation = "DIFFERENCE"; md.object = voids; md.solver = "EXACT"
    for attr in ("use_hole_tolerant", "use_self"):  # open terrain patch, overlapping cutter boxes
        try:
            setattr(md, attr, True)
        except AttributeError:
            pass
else:
    terr = bc.grid_mesh("terrain_detail", H[c], DX0 + 0.5, DY0 + 0.5, 1.0, {"rock": rock[c], "cut": cut[c]}, coll=site0)
    terr.data.materials.append(bc.terrain_material())
ctx = np.load(SITE / "context_4m.npy") - DATUM
g4 = lambda w: (w + 4000) // 4
ctx[750:1250, 750:1250] = natural.reshape(500, 4, 500, 4).mean((1, 3))
ctx[g4(DY0) + 2:g4(DY1) - 2, g4(DX0) + 2:g4(DX1) - 2] -= 60
far = bc.grid_mesh("terrain_context", ctx[::2, ::2], -4000 + 2, -4000 + 2, 8.0, {"rock": np.zeros(ctx[::2, ::2].shape), "cut": np.zeros(ctx[::2, ::2].shape)}, coll=site0)
far.data.materials.append(bpy.data.materials["terrain"])

W = np.load(RV / "water_1m.npy")
if 1 <= STAGE < 4 and (OUT / "dewatered_1m.npy").exists():
    W = np.where(np.load(OUT / "dewatered_1m.npy") > 0, np.nan, W)  # inside the cofferdam the river is pumped dry
bc.water_mesh("river", W[c], DX0 + 0.5, DY0 + 0.5, 1.0, coll=site0)

# natural cliffs (only where the ravine was already rock, not on excavation faces)
busy = cut[c] > 0
if STAGE >= 4:  # keep natural rock blocks off the building, site works and graded ground
    fm_ = np.load(RV / "features_1m.npy")[c] > 0
    busy = fm_ | (np.abs(H - natural)[c] > 0.5)
for _ in range(5):  # keep natural rock blocks clear of the excavation and the new walls
    busy = busy | np.roll(busy, 1, 0) | np.roll(busy, -1, 0) | np.roll(busy, 1, 1) | np.roll(busy, -1, 1)
if STAGE >= 4:  # no natural rock inside or right against the building (enclosed volumes + 3 m)
    for (x0_, y0_, x1_, y1_), _zb, _zt in VOIDS:
        busy[max(0, int(y0_ - 3 - DY0)):max(0, int(y1_ + 3 - DY0)), max(0, int(x0_ - 3 - DX0)):max(0, int(x1_ + 3 - DX0))] = True
Hn_ = (H if STAGE >= 4 else natural)[c]
bc.cliff_face(Hn_, rock[c], DX0, DY0, exclude=busy, coll=site0)       # jointed granite skin on the ravine walls
bc.fallen_blocks(Hn_, rock[c], DX0, DY0, exclude=busy, rng=rng, coll=site0)  # a few big angular blocks at the toes

# falls: water curtains where the designed water level drops > 2 m between close stations
st = sorted(model["site"]["ravine"]["stations"], key=lambda s: -s["y"])
foam = bc.material("falls", (0.85, 0.9, 0.9), rough=0.5)
for a, b in zip(st, st[1:]):
    if a["water"] - b["water"] > 2 and a["y"] - b["y"] < 6:
        ym, hw, xc = (a["y"] + b["y"]) / 2, a["half_bed"] + 0.5, (a["x"] + b["x"]) / 2
        vs, fs = [], []
        for k in range(25):
            x = xc - hw + 2 * hw * k / 24; j = 0.4 * np.sin(k * 1.7)
            vs += [(x, ym + 0.6 + j * 0.3, a["water"]), (x, ym - 0.8 + j, b["water"] + 0.3)]
            if k:
                fs.append((2 * k - 2, 2 * k, 2 * k + 1, 2 * k - 1))
        bc.mesh_from(f"falls_{a['id']}", vs, fs, coll=site0).data.materials.append(foam)

# ---------------------------------------------------------------- built elements for this stage
MAT = {
    "concrete": bc.material("concrete", (0.48, 0.47, 0.44), 0.85),
    "lean": bc.material("lean_concrete", (0.36, 0.35, 0.33), 0.9),
    "steel": bc.material("steel_anchor", (0.25, 0.22, 0.2), 0.5, metal=0.8),
    "sheetpile": bc.material("sheet_pile", (0.22, 0.2, 0.18), 0.6, metal=0.6),
    "membrane": bc.material("membrane", (0.04, 0.04, 0.045), 0.6),
    "gravel": bc.material("drain_gravel", (0.33, 0.31, 0.28), 1.0),
    "pipe": bc.material("drain_pipe", (0.6, 0.45, 0.1), 0.5),
    "glulam": bc.material("glulam", (0.55, 0.36, 0.2), 0.6),
    "clt": bc.material("clt", (0.62, 0.45, 0.28), 0.65),
    "timber": bc.material("clt", (0.62, 0.45, 0.28), 0.65),
    "steel_dark": bc.blackened_steel(),
    "precast": bc.material("precast", (0.56, 0.55, 0.52), 0.8),
    "oak": bc.material("oak", (0.42, 0.28, 0.15), 0.5),
    "timber_clad": bc.stained_timber("tarred_timber"),
    "stone": bc.material("granite_plinth", (0.075, 0.073, 0.07), 0.9),
    "glass": bc.material("glass", (0.05, 0.07, 0.08), 0.05, alpha=0.28),
    "glass_obscured": bc.material("glass_obscured", (0.55, 0.58, 0.6), 0.35, alpha=0.75),
    "acrylic": bc.material("acrylic", (0.05, 0.08, 0.09), 0.03, alpha=0.2),
    "sod": bc.material("sod", (0.07, 0.11, 0.035), 0.95),
    "frame": bc.blackened_steel(),  # option D (Roman): blackened, waxed steel frames
}
PHASES = {1: "1 · foundations", 3: "3 · structure", 4: "4 · envelope", 5: "5 · interior shell"}
if STAGE >= 4:  # Cycles: real architectural glass (daylight comes through)
    MAT["glass"] = bc.arch_glass("arch_glass"); MAT["glass_obscured"] = bc.arch_glass("arch_glass_obscured", rough=0.25, frosted=True)
    MAT["acrylic"] = bc.arch_glass("arch_acrylic", tint=(0.9, 0.95, 0.94))
if STAGE >= 5:  # interiors are seen up close: scanned finishes, textured timber structure
    MAT.update(bc.interior_materials()); MAT["glass_partition"] = MAT["glass"]
    MAT["glulam"] = bc.pbr_material("glulam_spruce", "coated_pine_02", 1.05, box=True, piece_var=0.05, sat=0.45, val=1.45)  # pale spruce
    MAT["clt"] = MAT["clt_natural"]
    ROOF_BEAMS_E = sorted({e["from"][1] for e in model["elements"] if e["type"] == "beam" and e["id"].endswith("-RF-east")})
    prng = np.random.default_rng(55)
for ph in range(1, STAGE + 1):
    if ph not in PHASES:
        continue  # stage 2 (style) adds no elements
    coll = bc.collection(PHASES[ph])
    for e in sorted((e for e in model["elements"] if e.get("phase") == ph), key=lambda e: e.get("seq", 0)):
        if e.get("temporary") and STAGE >= 4:
            continue  # the cofferdam is pulled once the river wall is closed
        mat = MAT.get(e["material"], MAT["concrete"])
        if STAGE >= 4 and e.get("finish") == "black_stain":
            mat = MAT["timber_clad"]
        z0, z1 = e["z"]
        if "pattern" in e and e["type"] == "slab" and e["pattern"]["kind"] in ("boards", "slabs", "poured"):
            bc.floor_slab(e, mat, coll, prng)
        elif "pattern" in e and e["type"] == "slab" and e["pattern"]["kind"] == "wave":
            bc.pattern_wave_ceiling(e, mat, coll, ROOF_BEAMS_E)
        elif "pattern" in e and e["type"] == "slab" and e["pattern"]["kind"] == "slats":
            bc.pattern_ceiling(e, mat, coll, ROOF_BEAMS_E)
        elif e["type"] == "wall" and e.get("kind") == "lining":
            bc.pattern_lining(e, mat, coll, prng, backing_mat=MAT["felt_black"])
        elif e["type"] in ("slab", "footing", "blinding") and "rect" in e:
            bc.rect_slab(e, mat, coll)
        elif e["type"] in ("wall", "sheetpile", "membrane", "drain_layer", "strip_footing") and "mullions" not in e and e.get("kind") not in ("clad", "lining"):
            ob = bc.oriented_box(e["id"], e["from"], e["to"], e["size"][0], z0, z1, mat, coll)
            (wx0, wy0), (wx1, wy1) = e["from"], e["to"]
            WL = math.hypot(wx1 - wx0, wy1 - wy0); ux, uy = (wx1 - wx0) / WL, (wy1 - wy0) / WL
            for k, op in enumerate(e.get("openings", [])):  # formed openings (windows, doors) cut with booleans
                cut_ob = bc.oriented_box(f"{e['id']}_op{k}", (wx0 + ux * op["s"][0], wy0 + uy * op["s"][0]), (wx0 + ux * op["s"][1], wy0 + uy * op["s"][1]),
                                         e["size"][0] + 1.0, op["z"][0], op["z"][1], mat, coll)
                cut_ob.hide_render = True; cut_ob.hide_viewport = True
                md = ob.modifiers.new(f"op{k}", "BOOLEAN"); md.operation = "DIFFERENCE"; md.object = cut_ob
        elif e["type"] == "wall" and "mullions" in e:  # divided glazing: glass + dark frames, mullions, transoms
            (wx0, wy0), (wx1, wy1) = e["from"], e["to"]; WL = math.hypot(wx1 - wx0, wy1 - wy0); ux, uy = (wx1 - wx0) / WL, (wy1 - wy0) / WL
            P = lambda s_: (wx0 + ux * s_, wy0 + uy * s_)
            ops_ = [o for o in e.get("openings", []) if o["type"] in ("door", "opening")]
            cuts_ = sorted({0.0, WL, *[v for o in ops_ for v in o["s"]]})
            fw, fd = 0.07, max(0.12, e["size"][0])
            for k, (sa, sb) in enumerate(zip(cuts_, cuts_[1:])):  # glass, minus door openings (glass continues above them)
                o_ = next((o for o in ops_ if o["s"][0] <= (sa + sb) / 2 <= o["s"][1]), None)
                za = z0 if o_ is None else o_["z"][1]
                if z1 - za > 0.05:
                    bc.oriented_box(f"{e['id']}_g{k}", P(sa), P(sb), 0.03, za, z1, mat, coll)
                for zt in [z0, z1 - fw] + e.get("transoms", []):
                    if o_ is None or zt >= o_["z"][1] - 0.01:
                        bc.oriented_box(f"{e['id']}_t{k}_{zt:.2f}", P(sa), P(sb), fd, zt, zt + fw, MAT["frame"], coll)
                if o_ is not None:  # door head
                    bc.oriented_box(f"{e['id']}_head{k}", P(sa), P(sb), fd, o_["z"][1], o_["z"][1] + fw, MAT["frame"], coll)
            for k, s_ in enumerate([0.0] + e["mullions"] + [WL]):
                a_, b_ = max(0.0, s_ - fw / 2), min(WL, s_ + fw / 2)
                o_ = next((o for o in ops_ if o["s"][0] + 0.01 < s_ < o["s"][1] - 0.01), None)
                if o_ is not None:  # inside a door opening the mullion carries on above it only (the glass does too)
                    if z1 - o_["z"][1] > 0.05:
                        bc.oriented_box(f"{e['id']}_m{k}", P(a_), P(b_), fd, o_["z"][1], z1, MAT["frame"], coll)
                    continue
                bc.oriented_box(f"{e['id']}_m{k}", P(a_), P(b_), fd, z0, z1, MAT["frame"], coll)
        elif e["type"] == "wall" and e.get("kind") == "clad":  # black board-on-board: the wall + a top board every 0.3 m (real geometry, arrayed)
            ob = bc.oriented_box(e["id"], e["from"], e["to"], e["size"][0], z0, z1, mat, coll)
            (wx0, wy0), (wx1, wy1) = e["from"], e["to"]; WL = math.hypot(wx1 - wx0, wy1 - wy0); ux, uy = (wx1 - wx0) / WL, (wy1 - wy0) / WL
            mx_, my_ = (wx0 + wx1) / 2, (wy0 + wy1) / 2
            cx_, cy_ = min(((-17.95, -11.0), (21.25, 11.9)), key=lambda c_: math.hypot(c_[0] - mx_, c_[1] - my_))
            out_side = 1 if ((-uy) * (mx_ - cx_) + ux * (my_ - cy_)) > 0 else -1  # boards on the outside face only
            for side in (out_side,):
                nx_, ny_ = -uy * side * (e["size"][0] / 2 + 0.011), ux * side * (e["size"][0] / 2 + 0.011)
                bd = bc.oriented_box(f"{e['id']}_boards{side}", (wx0 + nx_, wy0 + ny_), (wx0 + nx_ + ux * 0.1, wy0 + ny_ + uy * 0.1), 0.022, z0, z1, mat, coll)
                arr = bd.modifiers.new("boards", "ARRAY"); arr.use_relative_offset = False; arr.use_constant_offset = True
                arr.constant_offset_displace = (ux * 0.3, uy * 0.3, 0); arr.count = max(1, int(WL / 0.3))
            if e.get("openings"):
                for k, op in enumerate(e["openings"]):
                    cut_ob = bc.oriented_box(f"{e['id']}_op{k}", (wx0 + ux * op["s"][0], wy0 + uy * op["s"][0]), (wx0 + ux * op["s"][1], wy0 + uy * op["s"][1]),
                                             e["size"][0] + 1.0, op["z"][0], op["z"][1], mat, coll)
                    cut_ob.hide_render = True; cut_ob.hide_viewport = True
                    md = ob.modifiers.new(f"op{k}", "BOOLEAN"); md.operation = "DIFFERENCE"; md.object = cut_ob
        elif e["type"] == "column":
            (x, y), (w, d) = e["at"], e["size"]; bc.box(e["id"], x - w / 2, y - d / 2, z0, x + w / 2, y + d / 2, z1, mat, coll)
        elif e["type"] == "beam":
            (bx0, by0), (bx1, by1) = e["from"], e["to"]; L = math.hypot(bx1 - bx0, by1 - by0); d = z1 - z0
            c0, c1 = e.get("cantilever", (0, 0)); tip = e.get("tip_depth", d)
            if "cantilever" in e:  # tapered tails past both supports, top stays flat
                prof = [(-c0, z1), (L + c1, z1), (L + c1, z1 - (tip if c1 else d)), (L, z0), (0, z0), (-c0, z1 - (tip if c0 else d))]
            else:  # tapers root -> tip (outriggers)
                prof = [(0, z1), (L, z1), (L, z1 - tip), (0, z0)]
            bc.extrude_profile(e["id"], e["from"], e["to"], e["size"][0], prof, mat, coll)
        elif e["type"] == "stair_flight":
            (fx0, fy0), (fx1, fy1) = e["from"], e["to"]; L = math.hypot(fx1 - fx0, fy1 - fy0)
            n = e["risers"]; r = (z1 - z0) / n; g = L / (n - 1); wv = e["size"][1] * 1.3
            prof = [(0, z0)]
            for k in range(n):
                prof += [(k * g, z0 + (k + 1) * r), ((k + 1) * g if k < n - 1 else L, z0 + (k + 1) * r)]
            prof = prof[:-1] + [(L, z1 - wv), (0, z0 + r - wv)]
            bc.extrude_profile(e["id"], e["from"], e["to"], e["size"][0], prof, mat, coll)
        elif e["type"] == "spiral_stair":  # open helix: inner + outer steel stringers, oak treads, no centre post
            (cx, cy), (ri, ro) = e["center"], e["r"]; n = e["risers"]; r = (z1 - z0) / n; da = e["step_deg"]; a0 = e["a0"]
            for k, rr in (("in", ri), ("out", ro)):
                bc.helix_plate(f"{e['id']}_stringer_{k}", (cx, cy), rr, 0.025, 0.36, a0, a0 + da * n, z0 + r - 0.06, z1 - 0.06, mat, coll)
            for k in range(n):
                aa, ab = math.radians(a0 + da * k - 1), math.radians(a0 + da * (k + 1) + 1)
                pts = [(cx + rad * math.cos(t), cy + rad * math.sin(t)) for rad, t in ((ri, aa), (ro, aa), (ro, (aa + ab) / 2), (ro, ab), (ri, ab))]
                bc.poly_slab(f"{e['id']}_t{k}", pts, z0 + r * (k + 1) - 0.06, z0 + r * (k + 1), MAT["oak"], coll)
        elif e["type"] == "pad_footing":
            (x, y), (w, d) = e["at"], e["size"]; bc.box(e["id"], x - w / 2, y - d / 2, z0, x + w / 2, y + d / 2, z1, mat, coll)
        elif e["type"] == "anchor_field":  # one instanced bar per grid point
            bpy.ops.mesh.primitive_cylinder_add(radius=e["dia"] / 2, depth=z1 - z0, vertices=8, location=(0, 0, -1000))
            proto = bpy.context.object; proto.name = e["id"] + "_bar"; proto.data.materials.append(mat)
            for o in list(proto.users_collection):
                o.objects.unlink(proto)
            coll.objects.link(proto)
            pts = np.array(e["points"], float)
            holder = bc.mesh_from(e["id"], np.column_stack([pts, np.full(len(pts), (z0 + z1) / 2)]), np.zeros((0, 4), int), coll=coll)
            proto.parent = holder; proto.location = (0, 0, 0); holder.instance_type = "VERTS"
        elif e["type"] == "drain_pipe":
            p0, p1 = np.array(e["from"] + [z0]), np.array(e["to"] + [z0]); L = float(np.linalg.norm(p1 - p0))
            bpy.ops.mesh.primitive_cylinder_add(radius=e["dia"] / 2, depth=L, vertices=12, location=tuple((p0 + p1) / 2))
            o = bpy.context.object; o.name = e["id"]
            o.rotation_euler = (0, math.pi / 2, math.atan2(p1[1] - p0[1], p1[0] - p0[0]))
            o.data.materials.append(mat)
            for cc in list(o.users_collection):
                cc.objects.unlink(o)
            coll.objects.link(o)

_tick("terrain + structure")
# ---------------------------------------------------------------- furniture, fixtures, doors (stage 5: reception + cafe first)
if STAGE >= 5 and model.get("furnishings"):
    import furniture  # noqa: E402  (construction/furniture.py)
    _fs = [f for f in model["furnishings"] if f.get("phase", 5) <= STAGE]
    if ONLY and RENDER:  # a chosen set of cameras: only what they can see (within 45 m of one) is built (Roman: renders took long)
        _cams = [CAMS[n_][0] for n_ in ONLY if n_ in CAMS]
        if _cams:
            _fs = [f for f in _fs if min(math.hypot(f["at"][0] - c_[0], f["at"][1] - c_[1]) for c_ in _cams) < 45.0]
    print("furnishings:", furniture.build_all({**model, "furnishings": _fs}, MAT,
                                              bc.collection("5b · furniture + fixtures")))
if STAGE >= 6:  # Kulpen, the outdoor sauna: foundation, frame, envelope, inside, decks (construction/sauna.py)
    print("Kulpen:", sauna.build(MAT, H, bc.collection("6 · Kulpen")), "parts")

if STAGE >= 5:  # the gym equipment from the 2D layouts (construction/equipment_place.py; Roman 2026-10-26: F1 first)
    import equipment_place  # noqa: E402
    _eqf = EQUIP_FLOORS
    if ONLY and RENDER and all(n_[:2] == "eq" and n_[3:4] == "_" for n_ in ONLY):  # eqN_ cameras: only floor N (memory)
        _eqf = tuple(f_ for f_ in EQUIP_FLOORS if any(f_ == f"gym_f{n_[2]}" for n_ in ONLY))
    print("gym equipment:", equipment_place.build(model, bc.collection("5b · gym equipment"), floors=_eqf), "pieces")
_tick("furniture")
# ---------------------------------------------------------------- grass (stage 4+): sod roofs, lawns, the meadow (reduced density for now)
if STAGE >= 4:
    gcoll = bc.collection("6 · grass")
    protos_meadow = [ground.grass_proto("tuft_meadow", "meadow", gcoll), ground.grass_proto("tuft_dry", "dry", gcoll)]
    protos_lawn = [ground.grass_proto("tuft_lawn", "lawn", gcoll), ground.grass_proto("tuft_meadow2", "meadow", gcoll)]
    ng_roof = ground.grass_nodes("GN_grass_roof", protos_meadow, density=45, seed=1)
    for o in [o for o in bpy.data.objects if o.name.startswith("EN-sod-") or o.name == "RF-W3-sod"]:
        md_ = o.modifiers.new("grass", "NODES"); md_.node_group = ng_roof
    # lawns + meadow + garden beds: a distribution surface from the terrain cells flagged lawn
    lm = GM["lawn"].copy()
    # no grass through the porch floor or the garden's hard pieces (sand, rubber, bark, floors): half sizes in each piece's own frame
    FOOT = {"porch_floor": None, "sandbox": (1.5, 1.2), "swing_frame": (2.1, 2.0), "gapahuk": (2.1, 1.4), "pram_shelter": (2.0, 1.3),
            "playhouse": (1.2, 1.2), "mud_kitchen": (0.9, 0.6), "fire_pit": (0.8, 0.8), "communal_table": (1.3, 1.1), "terrace_slide": (0.5, 4.3)}
    for f_ in model.get("furnishings", []):
        k_ = f_["kind"]
        if k_ == "trike_loop":  # the ring itself
            cx_, cy_ = f_["at"]; rx_, ry_ = f_.get("rx", 2.6), f_.get("ry", 2.3)
            for i_ in range(int(cy_ - ry_ - 2 - DY0), int(cy_ + ry_ + 2 - DY0)):
                for j_ in range(int(cx_ - rx_ - 2 - DX0), int(cx_ + rx_ + 2 - DX0)):
                    x_, y_ = DX0 + j_ + 0.5, DY0 + i_ + 0.5
                    q_ = math.hypot((x_ - cx_) / rx_, (y_ - cy_) / ry_)
                    if abs(q_ - 1.0) < 0.6 / min(rx_, ry_):
                        lm[i_, j_] = 0
            continue
        if k_ not in FOOT:
            continue
        if k_ == "porch_floor":
            hx_, hy_ = f_["size"][0] / 2, f_["size"][1] / 2
        else:
            hx_, hy_ = FOOT[k_]
        r_ = math.radians(f_.get("rot_deg", 0))
        ex_ = abs(hx_ * math.cos(r_)) + abs(hy_ * math.sin(r_)); ey_ = abs(hx_ * math.sin(r_)) + abs(hy_ * math.cos(r_))
        px_, py_ = f_["at"]
        if k_ == "terrace_slide":  # the slide runs out from its top point: centre the box on the run
            px_, py_ = px_ - math.sin(r_) * 2.3, py_ + math.cos(r_) * 2.3
        lm[max(0, int(py_ - ey_ - DY0)):int(py_ + ey_ + 1 - DY0), max(0, int(px_ - ex_ - DX0)):int(px_ + ex_ + 1 - DX0)] = 0
    ii, jj = np.nonzero(lm[:-1, :-1] * lm[1:, :-1] * lm[:-1, 1:] * lm[1:, 1:] > 0)
    if len(ii):
        vv, ff = [], []
        for k_, (i_, j_) in enumerate(zip(ii, jj)):
            x_, y_ = DX0 + 0.5 + j_, DY0 + 0.5 + i_
            vv += [(x_, y_, Hc[i_, j_]), (x_ + 1, y_, Hc[i_, j_ + 1]), (x_ + 1, y_ + 1, Hc[i_ + 1, j_ + 1]), (x_, y_ + 1, Hc[i_ + 1, j_])]
            ff.append((4 * k_, 4 * k_ + 1, 4 * k_ + 2, 4 * k_ + 3))
        lawn_ob = bc.mesh_from("lawn_ground", vv, ff, smooth=False, coll=gcoll)
        lawn_ob.data.materials.append(TM)
        md_ = lawn_ob.modifiers.new("grass", "NODES"); md_.node_group = ground.grass_nodes("GN_grass_lawn", protos_lawn, density=40, seed=2)
        if STAGE >= 6:
            sauna.add_grass(protos_meadow + protos_lawn)
        print("grass: lawn", len(ff), "m2; sod roofs", sum(1 for o in bpy.data.objects if o.name.startswith("EN-sod-")))

# ---------------------------------------------------------------- forest (stage 4+: the site is landscaped round the finished building)
LOD_EYE = None
if STAGE >= 4 and (OUT / "tree_lib.blend").exists() and (OUT / "forest_points.npz").exists():
    with bpy.data.libraries.load(str(OUT / "tree_lib.blend"), link=False) as (src, dst):
        dst.collections = ["tree_lib"]
    lib = dst.collections[0]
    fp = np.load(OUT / "forest_points.npz")
    if STAGE >= 6:  # no trunk or crown in Kulpen, its berm or its decks
        fp = {k_: v_[sauna.keep_trees(fp["x"], fp["y"])] for k_, v_ in fp.items()}
    forest_coll = bc.collection("6 · forest")
    pv = np.stack([fp["x"], fp["y"], fp["z"]], 1)
    me = bpy.data.meshes.new("forest_points"); me.vertices.add(len(pv)); me.vertices.foreach_set("co", pv.astype(np.float32).ravel())
    for nm, arr, typ in (("idx", fp["index"], "INT"), ("scl", fp["scale"], "FLOAT"), ("rot", fp["rot"], "FLOAT")):
        at = me.attributes.new(nm, typ, "POINT"); at.data.foreach_set("value", arr)
    forest = bpy.data.objects.new("forest", me); forest_coll.objects.link(forest)
    LOD_EYE = bpy.data.objects.new("lod_eye", None); scene.collection.objects.link(LOD_EYE)
    D1, D2 = 30.0, 90.0  # every needle within 30 m, reduced to 90 m, impostors beyond (see construction/lod_test.py)
    ng = bpy.data.node_groups.new("GN_forest", "GeometryNodeTree")
    ng.interface.new_socket("Geometry", in_out="INPUT", socket_type="NodeSocketGeometry")
    ng.interface.new_socket("Geometry", in_out="OUTPUT", socket_type="NodeSocketGeometry")
    N_, L_ = ng.nodes, ng.links
    gi, go = N_.new("NodeGroupInput"), N_.new("NodeGroupOutput")
    ci = N_.new("GeometryNodeCollectionInfo"); ci.inputs["Collection"].default_value = lib
    ci.inputs["Separate Children"].default_value = True; ci.inputs["Reset Children"].default_value = True; ci.transform_space = "ORIGINAL"
    eye = N_.new("GeometryNodeObjectInfo"); eye.inputs[0].default_value = LOD_EYE
    pos = N_.new("GeometryNodeInputPosition")
    dist = N_.new("ShaderNodeVectorMath"); dist.operation = "DISTANCE"; L_.new(pos.outputs[0], dist.inputs[0]); L_.new(eye.outputs["Location"], dist.inputs[1])
    def mnode(op, a, b_):
        n = N_.new("ShaderNodeMath"); n.operation = op
        for k, v in enumerate((a, b_)):
            (L_.new(v, n.inputs[k]) if not isinstance(v, (int, float)) else n.inputs[k].__setattr__("default_value", v))
        return n.outputs[0]
    lod = mnode("ADD", mnode("GREATER_THAN", dist.outputs["Value"], D1), mnode("GREATER_THAN", dist.outputs["Value"], D2))
    def attr(name, typ="FLOAT"):
        a_ = N_.new("GeometryNodeInputNamedAttribute"); a_.data_type = typ; a_.inputs["Name"].default_value = name
        return a_.outputs["Attribute"]
    index = mnode("ADD", mnode("MULTIPLY", attr("idx", "INT"), 3), lod)
    # no tree within 5 m of the rendering camera (a camera never starts inside a crown)
    near = mnode("LESS_THAN", dist.outputs["Value"], 5.0)
    dl = N_.new("GeometryNodeDeleteGeometry"); dl.domain = "POINT"; L_.new(gi.outputs[0], dl.inputs["Geometry"]); L_.new(near, dl.inputs["Selection"])
    ip = N_.new("GeometryNodeInstanceOnPoints"); ip.inputs["Pick Instance"].default_value = True
    L_.new(dl.outputs[0], ip.inputs["Points"]); L_.new(ci.outputs[0], ip.inputs["Instance"]); L_.new(index, ip.inputs["Instance Index"])
    rz = N_.new("ShaderNodeCombineXYZ"); L_.new(attr("rot"), rz.inputs["Z"])
    e2r = N_.new("FunctionNodeEulerToRotation"); L_.new(rz.outputs[0], e2r.inputs[0]); L_.new(e2r.outputs[0], ip.inputs["Rotation"])
    L_.new(attr("scl"), ip.inputs["Scale"])
    L_.new(ip.outputs[0], go.inputs[0])
    md = forest.modifiers.new("forest", "NODES"); md.node_group = ng
    print("forest:", len(pv), "trees, library", lib.get("src_hash"))

# ---------------------------------------------------------------- cameras + save
for n, (loc, tgt, lens) in CAMS.items():
    bc.camera(scene, f"cam_{n}", loc, tgt, lens)
if STAGE >= 4:  # frames, mullions, posts, girders, stained columns: small bevels so every edge catches a highlight (real profiles are never razor sharp)
    for o in bpy.data.objects:
        if o.type == "MESH" and o.data.materials and o.data.materials[0].name in ("blackened_steel_d", "tarred_timber") \
                and not any(md_.type == "BOOLEAN" for md_ in o.modifiers):
            bv = o.modifiers.new("edge", "BEVEL"); bv.width = 0.004; bv.segments = 2; bv.limit_method = "ANGLE"; bv.harden_normals = False
for o in bpy.data.objects:  # primitives + boolean results: flat shading for every hard-surface element
    organic = o.name.startswith(("terrain", "river", "falls", "tuft_", "shoot_", "lawn_ground")) or \
        any(c_.name.startswith("v") and "_L" in c_.name for c_ in o.users_collection) or \
        any(c_.name.startswith("eq_") for c_ in o.users_collection)  # library trees keep their smooth wood; the equipment its own shading
    if o.type == "MESH" and not organic:
        o.data.polygons.foreach_set("use_smooth", np.zeros(len(o.data.polygons), bool))
# Roman's rule: all foliage is hidden in the viewport in the saved file (opening it must not crash / crawl).
# Viewport only: renders (here and in the file) still include it; tick the monitor icon on "6 · forest" / "6 · grass" to show it.
for cn in ("6 · forest", "6 · grass"):
    c_ = bpy.data.collections.get(cn)
    if c_:
        c_.hide_viewport = True  # collection-level: not even evaluated in the viewport
for o in bpy.data.objects:  # grass on the sod roofs lives as modifiers on the roof slabs: off in the viewport
    for md_ in o.modifiers:
        if md_.type == "NODES" and md_.node_group and md_.node_group.name.startswith(("GN_grass", "GN_forest")):
            md_.show_viewport = False
_tick("grass + forest + bevels")
if not (ONLY and RENDER):  # a partial (camera-set) build never replaces the full saved scene
    bpy.data.texts.new("model_base.json").write(json.dumps(model))   # what this scene shows: construction/patch_saved.py diffs against it
    bpy.ops.wm.save_as_mainfile(filepath=str(OUT / f"stage_{STAGE}.blend"))
    _tick("saved .blend")
EXPO = scene.view_settings.exposure
if RENDER:
    shots = {0: ["site_aerial", "ravine_upstream", "site_top"], 1: ["pit_overview", "pit_east", "cofferdam", "pit_floor", "daycare_garden", "site_top"],
             3: ["frame_overview", "frame_east", "frame_gorge", "roof_eaves", "lounge_deck", "hall_f1", "spiral", "daycare_garden", "site_top"],
             5: ["rec_art", "rec_art_close", "rec_entry", "rec_desk", "rec_vestibule", "rec_from_cafe", "cafe_bar", "cafe_bridge", "cafe_window", "wc_w_aisle", "wc_w_vanity", "wc_m_aisle", "wc_acc", "dc_kids", "dc_loft", "dc_story", "dc_toddler", "dc_wardrobe", "dc_wc", "dc_story_close", "dc_lake_close", "dc_low_play", "dc_low_climb", "dc_low_sleep", "dc_low_store", "dc_low_mudroom", "garden_from_door", "garden_from_top", "garden_slide", "dc_low_wc", "dc_low_tube", "dc_low_fort", "dc_low_wheels", "dc_tube_top", "dc_low_track", "dc_low_music", "dc_low_banners", "dc_staff", "dc_staff_wc", "dc_staff_door", "dc_gate", "dc_nest", "dc_crown", "dc_window_nest", "dc_mirror", "wc_w_sanit", "wc_cell_in", "dc_changing", "rec_desk_staff", "rec_nook", "cafe_tables", "cafe_station", "cafe_menu", "wc_signs", "wc_acc_cord", "cafe_ring", "cafe_elva", "cafe_elva_close", "cafe_boulder", "cafe_view", "cafe_east", "cafe_wcwall", "wc_w_doors", "wc_m_urinal", "wc_w_open", "wc_m_open", "wc_cell_open", "wc_m_cell_open", "wc_acc_in", "wc_acc_basin", "br_join", "br_from_cafe", "br_gates", "br_axis", "br_to_cafe", "br_glass", "br_glass_down", "br_ladder", "br_to_deck", "deck_n", "deck_n_falls", "deck_s", "lounge_deck", "br_open", "br_stack", "br_track_s", "gal_from_bridge", "gal_kilden", "gal_entries", "gal_south", "gal_floor", "lk_m_entry", "lk_m_aisle", "lk_m_wash", "lk_m_wc", "lk_w_aisle", "lk_w_wash", "lk_lobby"],
             6: ["ku_path", "ku_pool", "ku_north", "ku_deck", "ku_porch", "ku_hot", "ku_hot_view", "ku_changing"],
             4: ["style_gorge", "style_aerial", "style_arrival", "west_garden", "frame_east", "roof_eaves", "lounge_deck", "daycare_garden", "garden_close", "hall_f1", "river_window_f3", "stair_f3_f4", "towers_west"]}
    for n in (ONLY or shots[max(k for k in shots if k <= STAGE)]):
        scene.camera = bpy.data.objects[f"cam_{n}"]
        cam_n = n
        n = n + "_night" if NIGHT else n
        shoot.shoot(scene, cam_n, n, EXPO, STAGE, LOD_EYE)
        _tick(f"rendered {n}")
print("stage", STAGE, "done")
