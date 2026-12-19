"""Stage 5b: furniture, fixtures and doors for the reception + the cafe south of it (Roman, 2026-10-11). Every piece is designed
here (construction/furniture.py builds the geometry); nothing is downloaded but textures.

Design: Nordic mid-century, regional, minimal. Light oak, cream boucle, cognac leather, sheepskin, light honed stone, dark
bronze / blackened steel only for small hardware. Sizes are real (seat 0.45, bar 1.05, counter 0.90, tables 0.74, desk 1.05 / 0.76).
Layout (E1 = 0.12):
  - entrance: a glass vestibule (vindfang, needed for heat in a Norwegian winter): outer sliding doors in the east facade
    between two mullions, inner sliding doors 2.5 m in, glass sides, an oak slat lid at 3.0 m; a boot bench inside it (shoes off)
  - reception desk backed onto the slatted core wall, facing the doors: 4.6 m, slatted oak front, light stone ledge at 1.05,
    accessible low end at 0.76, staff side 1.1 m deep; three opal pendants over it
  - a two-chair waiting nook by the window, north of the vestibule
  - core E: hidden slatted stair door (the slats run over it), bronze lift doors with a call plate
  - public WCs: privacy baffle screens inside the open entries (VISION: airport-style, no door)
  - daycare: framed glass secure door in the glass wall
  - cafe: the round island bar (outer bar 1.05 with stools, staff ring, inner back counter 0.90 with espresso machine + grinder),
    a big oak + linen ring pendant over it; tables for four by the east glass; a long communal table + benches and a
    sofa corner on a wool rug by the lounge-bridge entrance; a window counter with stools along the south glass
python3 tools/furnish.py
"""
import math
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "terrain"))
import modelio  # noqa: E402
if len(sys.argv) > 2 and sys.argv[1] == '--art':
    _m = modelio.load(); _m.setdefault('interior', {})['reception_art'] = sys.argv[2]; modelio.save(_m)

m = modelio.load()
lv = {l["id"]: l["elevation"] for l in m["levels"]}
E1 = lv["E1"]
F = []


def put(kind, x, y, rot=0.0, zone="reception", **kw):
    F.append({"id": f"{kind}-{len(F):03d}", "kind": kind, "level": "E1", "at": [round(x, 3), round(y, 3)], "z": E1, "rot_deg": rot, "zone": zone, **kw})


# ---- entrance: facade opening + vestibule (front of every piece = +y in its own frame; rot turns it)
by_id = {e["id"]: e for e in m["elements"]}
fac = by_id["EN-G-E1-E-0"]  # facade glass x = 30.5 from y -9.5; mullions at s 19.566 / 22.011 frame the doors
fac["openings"] = [{"s": [19.60, 21.976], "z": [E1, round(E1 + 2.6, 2)], "type": "door", "note": "main entrance: automatic sliding doors"}]
put("sliding_doors", 30.5, -9.5 + (19.60 + 21.976) / 2, rot=90, zone="entrance", width=2.376, height=2.6, note="outer automatic sliding doors (vestibule)")
# the vestibule (vindfang) stands OUTSIDE, under the 2.5 m eave: the facade doors are its inner doors (Roman: keep the hall free)
VY0, VY1, VX0, VX1 = 9.3, 13.3, 30.5, 32.9
put("porch_floor", (VX0 + VX1) / 2, (VY0 + VY1) / 2, zone="entrance", size=[VX1 - VX0 + 0.1, VY1 - VY0 + 0.1], note="honed stone porch floor on a concrete plinth")
put("glass_screen", VX1, (VY0 + VY1) / 2, rot=90, zone="entrance", width=VY1 - VY0, height=3.0, door=2.2, note="outer glass screen with automatic sliding doors")
put("glass_screen", (VX0 + VX1) / 2, VY0, rot=0, zone="entrance", width=VX1 - VX0, height=3.0, door=0.0, note="vestibule side glass")
put("glass_screen", (VX0 + VX1) / 2, VY1, rot=0, zone="entrance", width=VX1 - VX0, height=3.0, door=0.0, note="vestibule side glass")
put("vestibule_lid", (VX0 + VX1) / 2, (VY0 + VY1) / 2, zone="entrance", size=[VX1 - VX0, VY1 - VY0], height=3.0, note="oak slat lid at 3.0 m, under the eave")
# entrance matting in two zones (Roman: the stone stays, but grit and snow need a mat): an open steel scraper grate in the
# vestibule floor at the outer doors, then a textile wiper mat in a flush well inside the facade doors (well cut in tools/interior.py)
put("entrance_mat", 32.05, (VY0 + VY1) / 2, zone="entrance", size=[1.5, 2.6], style="scraper", note="scraper grate over a drained pit, blackened steel")
put("entrance_mat", (28.3 + 30.45) / 2, (9.85 + 12.75) / 2, zone="entrance", size=[2.15, 2.9], style="wiper",
    note="recessed wiper mat: charcoal textile ribs with rubber scraper strips in a blackened-steel frame, flush with the stone")
put("boot_bench", (VX0 + VX1) / 2, VY0 + 0.32, rot=0, zone="entrance", length=1.8, note="boot bench: shoes off, as at home in Norway")

# ---- reception
put("reception_desk", 25.7, 11.3, rot=-90, length=4.6, note="desk faces the doors (east); staff side to the slatted core wall")
ART = {"valley": "docs/art/artvalleyoil_0.png", "abstract": "docs/art/artabstracthills_0.png", "mist": "docs/art/artmistforest_0.png"}
art_pick = m.get("interior", {}).get("reception_art", "valley")
put("canvas_art", 24.22, 11.0, rot=-90, width=4.8, height=2.32,  # 4.8 m, clear of the lift portal (it was 6 m)
    image=str(ROOT / ART[art_pick]),
    note=f"painting behind the desk ({art_pick}), generated with gpt-image-2, stretched canvas in an oak float frame")
# desk + painting lighting (Roman: the pendants blocked the painting): slim wall lights either side of the canvas,
# downlights in the ceiling over the desk, two gallery spots washing the painting. All in blackened steel.
for y in (8.45, 13.49):  # either side of the canvas (8.6-13.4), clear of the stair door + the lift portal
    put("wall_light", 24.22, y, rot=-90, light={"type": "AREA", "energy": 35, "size": 0.05, "size_y": 0.8, "offset": [0, 0.06, 2.75], "aim": None, "color": [1.0, 0.82, 0.62]},
        note="slim vertical wall light, 60 x 900, glows up and down along the slats")
for y in (9.9, 11.3, 12.7):
    put("downlight", 25.75, y, z_ceiling=5.02, light={"type": "SPOT", "energy": 220, "spot_deg": 50, "offset": [0, 0, 4.85], "aim": [25.75, y, 0.12], "color": [1.0, 0.86, 0.7]},
        note="recessed-look downlight over the desk, 2700 K")
for y in (8.9, 10.5, 12.1, 13.7):  # four soft wall-washers, each on its own quarter of the canvas: an even wash, no hotspot
    put("gallery_spot", 26.9, y, z_ceiling=5.02, light={"type": "SPOT", "energy": 70, "spot_deg": 75, "blend": 1.0, "radius": 0.15, "offset": [0, 0, 4.85],
        "aim": [24.25, y, 2.6], "color": [1.0, 0.9, 0.78]}, note="soft wall-washer on the painting")
put("lounge_chair", 28.7, 14.55, rot=-60, zone="reception")
put("lounge_chair", 28.7, 15.65, rot=-120, zone="reception")
put("side_table", 29.45, 15.1, zone="reception")
put("door_slatted", 24.19, 7.55, rot=-90, width=1.0, height=2.3, note="hidden stair door: the oak slats run over the leaf")
put("glass_door", 27.4, 16.2, rot=0, width=1.6, height=2.3, note="daycare secure door (glass, staff / parent release)")
by_id["G-E1-daycare"]["mullions"] = [1.3, 2.6, 4.2, 5.35]  # mullions clear the door

# ---- WC baffles (open entries, VISION: no doors on the public WCs); 2.2 wide leaves 0.9-1.0 m to walk round either end
put("baffle_screen", 14.2, 7.9, rot=0, zone="wc", width=2.2, height=2.4, note="women's WC privacy baffle")
put("baffle_screen", 18.6, 7.9, rot=0, zone="wc", width=2.2, height=2.4, note="men's WC privacy baffle")

# ---- public WCs (VISION "Wet rooms"): tile faces (interior.py) women x 12.22 / 16.305, men x 16.495 / 20.655, north y 16.105
WARM = [1.0, 0.86, 0.7]
COL = ["lingon", "cloud", "moss", "fjord", "heather"]
def wc_room(run_x, run_rot, cells, pan_side, open_, occupied, store_x, store_rot, van_x, van_rot, aisle_x, urinal_y=None, tag=""):
    """One continuous run of cells on the long wall, flush from the north wall (Roman: no slivers, no doors at 90 deg, doors
    open outward); the accessible WC is the widest cell of the same run; the cleaner's closet sits flush in the opposite corner."""
    W = sum(c[0] for c in cells); cy = 16.105 - W / 2
    put("wc_run", run_x, cy, rot=run_rot, zone="wc", cells=cells, depth=1.8, open_=open_, occupied=occupied, pan_side=pan_side,
        note=f"{tag} WC run: fluted oak cells, outward doors, the accessible WC the last + widest cell")
    out = 1 if run_rot == -90 else -1
    edge = cy + W / 2 if run_rot == -90 else cy - W / 2   # where the first cell starts
    for w, st in cells:
        c = edge - out * w / 2
        put("cell_light", run_x + out * 0.9, c, zone="wc", z_ceiling=2.73,
            light={"type": "POINT", "energy": 35 if st == "accessible" else 18, "radius": 0.05, "offset": [0, 0, 2.6], "color": WARM})
        edge -= out * w
    put("wc_run", store_x, 16.105 - 0.7, rot=store_rot, zone="wc", cells=[[1.4, "store"]], depth=0.6, note="cleaner's closet, flush in the corner")
    put("vanity", van_x, 10.7, rot=van_rot, zone="wc", length=3.0, n=3, note=f"{tag} stone trough vanity, mirror, light")
    vin = 1 if van_rot == -90 else -1
    put("light_only", van_x + vin * 0.06, 10.7, zone="wc",
        light={"type": "AREA", "energy": 60, "size": 2.9, "size_y": 0.04, "offset": [0, 0, 2.2], "aim": [van_x + vin * 1.2, 10.7, 0.9], "color": WARM},
        note="linear light above the mirror (the fitting is part of the vanity)")
    for y in (8.2, 9.9, 11.6, 13.2, 14.8):  # recessed in the 2.75 m slat ceiling
        put("cell_light", aisle_x, y, zone="wc", z_ceiling=2.77,
            light={"type": "SPOT", "energy": 70, "spot_deg": 80, "blend": 1.0, "radius": 0.05, "offset": [0, 0, 2.7], "aim": [aisle_x, y, 0.12], "color": WARM})
    if urinal_y is not None:
        put("urinals", 20.655, urinal_y, rot=90, zone="wc", n=3, pitch=0.85, note="splash-free Nautilus urinals with oak screens, one at child height")

WCS = [1.1, "wc"]
wc_room(12.22, -90, [[2.4, "accessible"], WCS, WCS, WCS, WCS], -1, [0, 2], [3], 16.305, 90, 16.305, 90, 14.9, tag="women's")
wc_room(20.655, 90, [WCS, WCS, [2.4, "accessible"]], 1, [0, 2], [1], 16.495, -90, 16.495, -90, 17.9, urinal_y=9.9, tag="men's")

# ---- daycare upper floor (VISION "Daycare: playful, still Nordic"): play and colour from the furniture, light shell
DCART = {"forest": "docs/art/artdcforest_0.png", "lake": "docs/art/artdclake_0.png"}
def dl(x, y, energy=200, zone="daycare"):
    put("downlight", x, y, zone=zone, z_ceiling=5.02, light={"type": "SPOT", "energy": energy, "spot_deg": 60, "offset": [0, 0, 4.85], "aim": [x, y, 0.12], "color": WARM})

# round stair down to the lower daycare: guards round the opening + up both edges of the helix (the way on stays open)
# tube slide inside the stair's eye (Roman): find where the stair runs alongside the tube at an adult's reach -> rescue hatches
# in the tube + lockable gates in the stair's inner balustrade opposite them. Stair turned (Roman): bottom step at a0, top step
# 525 deg on; the tube starts at a bridge on the west side and ends heading north into the lower play room.
DS = next(st for st in m["stairs"] if st["id"] == "daycare_round"); SCX, SCY = DS["center"]; SA0 = DS.get("a0", 90.0)
T_TOP, T_TURN, TZ0, TZ1 = 200.0, 520.0, 0.36, -5.39
tz = lambda th: TZ0 + (TZ1 - TZ0) * (th - T_TOP) / T_TURN
sz = lambda al: -6.13 + (int((al - SA0) / 15) + 1) * 6.13 / 35
HATCH, GATES = [], []
for th in range(int(T_TOP) + 20, int(T_TOP + T_TURN) - 20, 2):
    for al in (th - 360 * j for j in range(-2, 4)):
        if SA0 + 5 <= al <= SA0 + 510 and 0.45 <= tz(th) - sz(al) <= 0.95 and all(abs(th - h) >= 150 for h in HATCH):
            HATCH.append(th); GATES.append(al)
top_c = (SA0 + 517.5) % 360  # the top tread: step off radially there
put("stair_guard", SCX, SCY, zone="daycare", gaps=[[top_c - 15, top_c + 15], [T_TOP - 10, T_TOP + 10]], gates=GATES, r_in=1.45, a0=SA0,
    note="child-safe guards: 1.2 m oak staves round the opening, balustrades on the helix, rescue gates by the tube's hatches")
put("tube_slide", SCX, SCY, zone="daycare", hatches=HATCH, a_top=T_TOP, turns_deg=T_TURN, run=2.4, stair_a0=SA0,
    note="tube slide down the stair's eye: stainless below, clear polycarbonate above, rescue hatches, oak bridge at the top")
# the 'tree house' play loft against the north glass (forest view from the deck), den underneath
put("play_loft", 18.9, 30.55, rot=180, zone="daycare", length=4.0, D=2.6, deck=1.6, note="oak play loft: deck 1.6 m, gable frame, stair, slide, den")
# craft tables at child height
for (tx, ty, tc) in ((14.7, 28.7, "cloud"), (13.9, 31.5, "moss")):
    put("kid_table", tx, ty, zone="daycare", colour=tc)
    for k in range(5):
        a = 90 + 72 * k
        put("kid_chair", tx + 0.78 * math.cos(math.radians(a)), ty + 0.78 * math.sin(math.radians(a)), rot=a + 90, zone="daycare", colour=COL[(k + 2) % 5])
# reading: the den under the loft is the reading nook (cushions + a felt curtain); a low face-out bookshelf beside it
put("low_shelf", 15.6, 33.0, rot=180, zone="daycare", length=1.6, h=0.8, note="face-out picture books by the den")
# the line between the kids' (3-12) and toddlers' (0-3) zones at x 21.25: low shelves, a gate, the story wall with the forest painting
put("low_shelf", 21.25, 28.8, rot=90, zone="daycare", length=3.8, h=0.8)
put("gate", 21.25, 21.85, rot=90, zone="daycare", width=0.9)  # at the south end, by the children's WC, well away from where the tree-house slide lands
put("story_wall", 21.25, 24.6, rot=90, zone="daycare", length=4.4, note="freestanding: the forest painting to the kids, books + pin board to the toddlers")
put("canvas_art", 21.25 - 0.06, 24.6, rot=90, zone="daycare", width=4.0, height=2.0, image=str(ROOT / DCART["forest"]),
    note="'forest friends', gpt-image-2 gouache, at children's eye level (0.45-2.45)", )
F[-1]["z0"] = 0.45
# name plaques under each animal (Roman: English, a little educational); positions in image fractions (u from left, v from top)
put("art_labels", 21.25 - 0.06, 24.6, rot=90, zone="daycare", width=4.0, height=2.0, z0=0.45, size=0.034,
    labels=[[0.075, 0.725, "Red squirrel"], [0.35, 0.745, "Moose calf"], [0.235, 0.85, "Hedgehog"], [0.46, 0.82, "Red fox"],
            [0.665, 0.335, "Tawny owl"], [0.83, 0.88, "Mountain hare"], [0.195, 0.29, "Willow tit"], [0.93, 0.44, "Bullfinch"]],
    note="educational name plaques on the forest painting")
put("low_shelf", 21.25, 31.95, rot=90, zone="daycare", length=2.2, h=0.8)
# the toddler zone, 0-3 (Roman: high effort, something structural; references: Råå day care's gables, Kočevje's built-in nooks,
# Montessori + Pikler practice): 'Kronen', an oval oak sunburst canopy hung at 2.75 m that gives the toddlers their own low sky,
# over the nest, a stepped oak amphitheatre with a soft felt pit; a Pikler arch; a cushioned window nest along the forest glass;
# a low mirror with a pull-up barre under the lake painting; sensory panels on the nursing-room wall; a low snack table
KX, KY = 25.2, 27.0
put("canopy_crown", KX, KY, zone="daycare", note="Kronen: oval oak sunburst canopy at 2.75 m with a glowing linen oculus, hung from the roof",
    light={"type": "AREA", "energy": 80, "size": 1.0, "size_y": 0.8, "offset": [0, 0, 2.7], "aim": [KX, KY, E1], "color": [1.0, 0.82, 0.6]})
put("light_only", KX, KY, zone="daycare", light={"type": "POINT", "energy": 120, "radius": 0.4, "offset": [0, 0, 3.4], "color": [1.0, 0.85, 0.65]},
    note="glow over the crown onto the ceiling")
put("nest", KX, KY, zone="daycare", note="the nest: stepped oak amphitheatre, felt-topped tiers, soft felt pit with cushions, a ramp in from the south")
put("pikler_arch", 28.9, 24.0, zone="daycare", note="Pikler climbing arch with a ramp")
put("window_nest", 30.44, 25.2, rot=90, zone="daycare", length=7.0, note="cushioned window nest with a low rail along the forest glass")
put("canvas_art", 28.75, 29.225, rot=180, zone="daycare", width=3.0, height=1.5, image=str(ROOT / DCART["lake"]), note="'moose by the lake', at toddler eye level over the mirror")
F[-1]["z0"] = 0.85
put("art_labels", 28.75, 29.225, rot=180, zone="daycare", width=3.0, height=1.5, z0=0.85, size=0.03,
    labels=[[0.19, 0.64, "Moose"], [0.31, 0.82, "Moose calf"], [0.69, 0.865, "Mallard ducks"]], note="name plaques on the lake painting")
put("dance_mirror", 28.35, 29.225, rot=180, zone="daycare", length=2.2, h=0.6, barre=0.4, note="low Montessori mirror with a pull-up barre at 0.40")
put("sensory_panel", 26.925, 30.05, rot=90, zone="daycare", style="maze", note="sensory panel: bead maze, spinners, felt textures")
put("sensory_panel", 26.925, 32.55, rot=90, zone="daycare", style="peek", note="sensory panel: peekaboo flaps, mirrors, pockets")
put("toddler_table", 23.4, 22.6, zone="daycare", note="low oval snack table")
for k, (dx, dy, r) in enumerate(((-0.45, -0.62, 0), (0.45, -0.62, 0), (-0.45, 0.62, 180), (0.45, 0.62, 180), (-1.05, 0, -90), (1.05, 0, 90))):
    put("kid_chair", 23.4 + dx, 22.6 + dy, rot=r, zone="daycare", colour=COL[k % 5], seat=0.22)
put("low_shelf", 24.0, 32.9, rot=180, zone="daycare", length=3.0, h=0.6)
# felt clouds over both zones (acoustics + colour from above), offset from the downlight grid
for (cx, cy, c, sc) in ((14.6, 30.0, "oat", 1.1), (19.6, 23.4, "cloud", 0.9), (13.6, 22.6, "fjord", 0.8), (23.2, 22.7, "heather", 1.0),
                        (23.4, 30.4, "oat", 1.0), (29.2, 22.4, "moss", 0.8), (13.4, 32.6, "lingon", 0.7)):
    put("felt_cloud", cx, cy, zone="daycare", colour=c, s=sc, hang=round(3.4 + (cx * 7 % 5) / 10, 2))
for x in (13.6, 17.4, 21.2, 25.0, 28.6):
    for y in (22.7, 26.0, 29.2, 32.3):
        if not (27.0 < x and y > 29.3) and ((x - 25.2) / 3.4) ** 2 + ((y - 27.0) / 2.7) ** 2 > 1:  # none over the nursing room or the crown
            dl(x, y)
# wardrobe (check-in): cubbies on the west wall, drying cabinets, a parents' bench on the glass, a check-in stand by the door
put("cubbies", 24.095, 18.1, rot=-90, zone="daycare", length=3.4, n=8, note="a cubby per child, felt backs, pegs, boot slots")
for y in (20.2, 20.82):
    put("drying_cabinet", 24.095, y, rot=-90, zone="daycare", note="drying cabinet for wet outdoor clothes")
put("boot_bench", 30.18, 18.7, rot=90, zone="daycare", length=2.0, note="parents' bench along the glass")
put("side_table", 28.95, 17.0, zone="daycare", note="check-in stand (tablet)")
for y in (17.6, 19.8):
    dl(27.2, y, 160)
# children's WC (safeguarding glass to the play zone): low cells, a child-height trough, changing unit, accessible WC
put("kid_wc_cells", 18.9, 16.295, rot=0, zone="daycare", n=4, w=0.85, depth=1.2, note="children's WCs: low screens, coloured half doors")
put("vanity", 17.095, 19.0, rot=-90, zone="daycare", length=2.4, n=3, top=0.55, note="children's trough basin at 0.55, low mirror")
put("light_only", 17.16, 19.0, zone="daycare", light={"type": "AREA", "energy": 45, "size": 2.3, "size_y": 0.04, "offset": [0, 0, 1.9], "aim": [18.3, 19.0, 0.7], "color": WARM})
put("changing_unit", 23.905, 20.04, rot=90, zone="daycare", length=1.8, note="changing unit with steps + hand shower")
put("wc_cells", 22.65, 16.345, rot=0, zone="daycare", n=1, w=2.5, depth=2.4, style="accessible", door_at=-0.6, pan_at=0.7, note="accessible adult WC")
put("cell_light", 22.65, 17.55, zone="daycare", z_ceiling=2.6, light={"type": "POINT", "energy": 35, "radius": 0.05, "offset": [0, 0, 2.5], "color": WARM})
for x in (18.6, 21.2):
    dl(x, 19.6, 160)
# staff room (Roman: it had no windows and a booth): it now looks west at the forest through divided glass; a kitchenette on the
# south wall, a walled + tiled staff toilet in the south-east corner (tools/interior.py), oak staff lockers on the east wall, the
# table for four by the window
put("kitchenette", 13.7, 16.275, rot=0, zone="daycare", length=2.4)
put("door_slatted", 15.95, 18.5, rot=0, zone="daycare", width=0.9, height=2.1, note="staff toilet door")
put("staff_wc_fit", 16.905, 17.35, rot=90, zone="daycare", note="staff toilet: WC, roll holder, hook")
put("vanity", 15.85, 16.295, rot=0, zone="daycare", length=0.6, n=1, note="staff toilet basin + mirror")
put("cell_light", 16.1, 17.4, zone="daycare", z_ceiling=2.7, light={"type": "POINT", "energy": 35, "radius": 0.05, "offset": [0, 0, 2.6], "color": WARM})
put("staff_lockers", 16.925, 19.75, rot=90, zone="daycare", n=6, note="staff lockers")
put("cafe_table", 13.4, 19.2, zone="daycare")
for d in (0, 90, 180, 270):
    put("dining_chair", 13.4 + 0.62 * math.cos(math.radians(d)), 19.2 + 0.62 * math.sin(math.radians(d)), rot=d + 90, zone="daycare")
dl(13.4, 19.2, 160)
dl(14.2, 17.4, 140)
# the two private daycare rooms get real doors (oak-slatted leaves, like the reception's stair door)
put("door_slatted", 26.905, 31.3, rot=90, zone="daycare", width=1.0, height=2.1, note="nursing room door")
put("door_slatted", 14.5, 21.295, rot=0, zone="daycare", width=1.0, height=2.1, note="staff room door (1.9 m clear in front of it now)")
# nursing room: a lounge chair, side table, a small bottle-prep basin, a soft wall light
put("lounge_chair", 29.5, 32.3, z=round(E1 + 0.012, 3), rot=135, zone="daycare")
put("side_table", 28.7, 32.75, zone="daycare")
put("vanity", 29.6, 29.395, rot=0, zone="daycare", length=1.2, n=1, note="bottle prep: small stone basin")
put("rug_round", 29.0, 31.6, zone="daycare", d=1.8, colour="heather")
put("wall_light", 30.425, 31.0, rot=90, zone="daycare", light={"type": "AREA", "energy": 30, "size": 0.05, "size_y": 0.8, "offset": [0, 0.06, 2.75], "aim": None, "color": [1.0, 0.8, 0.6]})

# ---- daycare lower floor (E2): active play walking out to the garden, sleep room, children's WC, pram store
E2 = lv["E2"]
def put2(kind, x, y, rot=0.0, **kw):
    put(kind, x, y, rot=rot, zone=kw.pop("zone", "daycare"), level="E2", z=E2, **kw)
def dl2(x, y, energy=300):
    put2("downlight", x, y, z_ceiling=5.0, light={"type": "SPOT", "energy": energy, "spot_deg": 75, "blend": 1.0, "radius": 0.25, "offset": [0, 0, 4.82], "aim": [x, y, E2], "color": WARM})

# the garden door: a pair of glass doors in the north glazing between two mullions, straight onto the garden floor
gn = by_id["EN-G-E2-N-0"]
gn["openings"] = [{"s": [5.03, 7.47], "z": [E2, round(E2 + 2.4, 2)], "type": "door", "note": "daycare garden doors"}]
put2("glass_door", 24.25, 33.3, width=2.4, height=2.4, note="garden doors (pair)")
# active play: bouldering wall + crash mat on the west wall, wall bars, two nest swings from the beam, soft play, a balance beam
put2("climbing_wall", 12.215, 30.25, rot=-90, length=5.5, note="children's bouldering wall, 2.7 m, crash mat")
put2("wall_bars", 30.285, 22.95, rot=90, length=2.7, note="ribbevegg")
for x in (22.8, 26.6):
    put2("nest_swing", x, 24.74, top=round(-0.88 - E2, 2), note="nest swing hung from the E1 beam")
put2("foam_fortress", 21.6, 29.6, note="foam fortress: felt-covered foam blocks to build, knock down and throw")
put2("rolling_hill", 26.5, 29.6, note="lekebakke: a carpeted rolling hill with a crawl tunnel")
# floor games inlaid in linoleum (Roman: the floor was bleak): a race track looping round the fortress and the hill, a hopscotch
put2("floor_track", 24.0, 29.6, note="race track inlaid in the floor: a loop for trikes + balance bikes, start line, chevrons")
put2("hopscotch", 20.0, 22.35, note="hopscotch, numbered squares inlaid in the floor")
# wheels corner (Roman): caster boards, balance bikes and tricycles, a rack on the store wall
put2("wheel_rack", 25.45, 21.275, length=2.3, note="rack for balance bikes, caster boards, helmets")
for k, x in enumerate((24.7, 25.4, 26.1)):
    put2("strider", x, 22.18, rot=0, colour=COL[k + 1], note="balance bike")
for k, (x, y, r) in enumerate(((24.9, 23.0, 80), (25.4, 23.25, 95), (25.9, 22.95, 70))):
    put2("ripstick", x, y, rot=r, colour=COL[k * 2 % 5], note="caster board")
for k, x in enumerate((27.85, 28.69, 29.53)):
    put2("tricycle", x, 22.2, rot=-15 + 10 * k, colour=COL[(k + 3) % 5], note="tricycle")
# the north wall beside the climbing wall (Roman: a lame corner): a music wall + a low dance mirror with a barre; and a balance
# trail in front of the mirror instead of a single beam
NW = 33.3 - 0.2 - 0.015  # plaster face of the north wall
put2("music_wall", 15.1, NW, rot=180, length=1.9, note="music wall: xylophone, chimes, drums, rain stick")
put2("dance_mirror", 16.95, NW, rot=180, length=1.5, note="low safety mirror + barre at 0.55 (stays on the wall: it ends 0.25 m before the glass)")
# the upper walls (Roman: fill them out, fun for the kids): tall felt banners with appliqué motifs, and pennant bunting across
MOTIFS = ["sun", "mountains", "spruce", "waves", "moon"]
BAN = [(12.215, y, -90, 1.9) for y in (22.6, 25.9, 27.9, 29.4, 30.9, 32.4)] + \
      [(30.285, y, 90, 2.0) for y in (22.5, 24.6, 26.7, 28.8, 30.9)] + \
      [(x, NW, 180, 1.8) for x in (14.2, 16.5)] + [(x, 21.275, 0, 1.9) for x in (25.0, 28.9)]
for k, (x, y, r, h) in enumerate(BAN):
    put2("felt_banner", x, y, rot=r, motif=MOTIFS[k % 5], colour=COL[(k * 2 + 1) % 5], h=h, note="felt wall banner with an appliqué motif")
for y, z in ((27.6, 4.6), (31.2, 4.4)):  # bunting from the west wall to the east wall, high over the race track
    put("bunting", 12.25, y, zone="daycare", level="E2", z=round(E2 + z, 2), length=18.0, sag=0.7, note="felt pennant bunting")
put2("balance_trail", 16.19, 31.1, note="balance trail: zig-zag beams, stepping pods, a wobble board")
# mudroom by the garden door (grovgarderobe): boot-wash trough, cubbies, drying cabinets on the east wall
put2("vanity", 30.285, 25.6, rot=90, length=1.6, n=2, top=0.5, note="boot + hand wash trough at child height")
put2("cubbies", 30.285, 28.5, rot=90, length=3.4, n=8, note="outdoor-clothes cubbies by the garden door")
for y in (30.6, 31.25):
    put2("drying_cabinet", 30.285, y, rot=90)
for x in (14.5, 18.5, 22.5, 26.5):
    for y in (22.8, 27.0, 31.0):
        dl2(x, y)
# sleep room (Roman: no bunks; a soft carpeted floor with mats + blankets, they sleep where they like): wall-to-wall wool
# carpet (tools/interior.py), mats laid out loosely, the rest on a low shelf, a star canopy, a soft wall light
put2("star_ceiling", 14.56, 18.69, size=[4.6, 4.7], hang=3.2, note="fibre-optic star canopy")
for k, (x, y, r) in enumerate(((13.1, 17.3, 8), (13.9, 17.5, -6), (14.9, 17.2, 15), (13.2, 19.0, -4), (14.3, 19.4, 22), (15.6, 19.1, -12),
                              (13.6, 20.5, 80), (15.4, 20.6, 95))):
    put2("sleep_mat", x, y, rot=r, colour=COL[k % 5], note="sleeping mat + blanket")
put2("mat_shelf", 16.925, 17.2, rot=90, length=1.6, note="mats + blankets between naps")
put2("wall_light", 16.925, 19.2, rot=90, light={"type": "AREA", "energy": 30, "size": 0.05, "size_y": 0.8, "offset": [0, 0.06, 2.75], "aim": None, "color": [1.0, 0.75, 0.5]})
for y in (17.6, 19.8):
    dl2(14.6, y, 140)
# children's WC (stacked under the upper one, same layout)
put2("kid_wc_cells", 18.9, 16.275, n=4, w=0.85, depth=1.2)
put2("vanity", 17.095, 19.0, rot=-90, length=2.4, n=3, top=0.55)
put2("light_only", 17.16, 19.0, light={"type": "AREA", "energy": 45, "size": 2.3, "size_y": 0.04, "offset": [0, 0, 1.9], "aim": [18.3, 19.0, E2 + 0.7], "color": WARM})
put2("changing_unit", 23.905, 20.04, rot=90, length=1.8)
put2("wc_cells", 22.65, 16.345, n=1, w=2.5, depth=2.4, style="accessible", door_at=-0.6, pan_at=0.7)
put2("cell_light", 22.65, 17.55, z_ceiling=2.6, light={"type": "POINT", "energy": 35, "radius": 0.05, "offset": [0, 0, 2.5], "color": WARM})
for x in (18.6, 21.2):
    dl2(x, 19.6, 320)
# pram + outdoor-gear store
for k, (x, c) in enumerate(((25.0, "fjord"), (26.2, "moss"), (28.6, "oat"), (29.6, "heather"))):
    put2("pram", x, 17.55, colour=c, note="pram parking")
put2("gear_rack", 30.285, 18.7, rot=90, length=4.0)
for y in (19.6, 20.25):
    put2("drying_cabinet", 24.075, y, rot=-90)
for x in (25.6, 28.8):
    for y in (17.6, 19.9):
        dl2(x, y, 300)

# ---- the sunken garden (outdoors, floor -6.15; Norwegian barnehage practice: gapahuk + fire, sand, swings, a playhouse,
# a trike loop, an embankment slide, outdoor napping in prams under a shelter, loose natural things; no fence along the top)
GZ = -6.15
def putg(kind, x, y, rot=0.0, z=GZ, **kw):
    put(kind, x, y, rot=rot, zone="garden", level="garden", z=z, **kw)
putg("sandbox", 27.3, 35.6, note="sandbox with a sit-on oak edge, by the door (the youngest play close to the building)")
putg("pram_shelter", 32.4, 37.0, rot=90, note="vognskur: the toddlers nap outdoors in their prams")
for y in (36.2, 37.8):
    putg("pram", 32.4, y, z=round(GZ + 0.08, 3), rot=90, colour="fjord" if y < 37 else "moss")
putg("mud_kitchen", 22.5, 36.3, rot=-90, note="gjørmekjøkken")
putg("playhouse", 24.3, 40.2, rot=-90, note="lekehus: the building in miniature, tarred boards + sod roof")
putg("trike_loop", 28.6, 41.0, rx=2.6, ry=2.3, note="tricycle loop, poured rubber")
for (x, y, r, c) in ((31.2, 41.4, 0, "cloud"), (28.2, 38.7, 90, "lingon")):
    putg("tricycle", x, y, z=round(GZ + 0.03, 3), rot=r, colour=c)
putg("communal_table", 28.6, 41.0, length=2.0, note="picnic table inside the loop: lunch outdoors")
for y, r in ((40.32, 0), (41.68, 180)):
    putg("bench", 28.6, y, rot=r, length=1.8)
putg("swing_frame", 33.7, 41.5, rot=90, note="nest swing + seat swing on a bark fall surface")
putg("gapahuk", 25.0, 45.7, rot=180, note="gapahuk facing the fire")
putg("fire_pit", 25.2, 42.9, note="bålplass")
putg("log_bench", 23.7, 43.0, rot=90, length=1.6)
for (x, y) in ((26.3, 43.6), (25.35, 41.95)):
    putg("stump", x, y, r=0.2, h=0.4)
putg("terrace_slide", 29.6, 48.4, rot=180, z=-3.45, drop=2.7, note="freestanding slide off the terrace edge, stair beside it")
for k, y in enumerate((36.5, 37.3, 38.2, 39.0, 40.0, 41.1, 42.0)):  # stepping stumps along the west terrace
    putg("stump", 20.3 + (0.25 if k % 2 else -0.15), y, z=-3.6, r=0.17, h=0.25 + 0.1 * (k % 3))

# ---- sanitation everywhere it belongs (Roman: the level of detail): a towel dispenser + waste bin beside every vanity, nappy bins,
# gloves + liners at the changing units (in their builders), sanitiser at the entrances, waste sorting (kildesortering)
for (x, y, r, z) in ((16.305, 8.95, 90, None), (16.495, 8.95, -90, None),            # public WCs, south of each vanity
                     (17.095, 20.65, -90, "E1"), (17.095, 20.65, -90, "E2"),         # children's WCs (towels at child height)
                     (30.285, 24.55, 90, "E2"),                                      # garden mudroom trough
                     (28.6, 29.395, 0, "E1")):                                      # nursing room bottle prep
    kw = {"level": "E2", "z": E2} if z == "E2" else {}
    put("towel_station", x, y, rot=r, zone="wc" if z is None else "daycare", **kw)
put("sanitiser", 29.6, 9.6, zone="entrance", note="hand sanitiser inside the main doors")
put("sanitiser", 26.4, 16.6, zone="daycare", note="hand sanitiser by the daycare door")
put("sanitiser", 24.6, 21.6, zone="daycare", note="hand sanitiser at the toddler zone")
put2("sanitiser", 22.9, 32.9, note="hand sanitiser at the garden doors")
put("recycling", 13.0, 21.125, rot=180, zone="daycare", length=1.2, note="staff room waste sorting")
put("recycling", 28.2, -9.25, rot=0, zone="cafe", length=1.2, note="cafe waste sorting (kildesortering) by the dining tables")

# ---- detail pass (Roman: the daycare's level of detail is the bare minimum everywhere): reception, public WCs, cafe, services
def putz(kind, x, y, dz, rot=0.0, zone="cafe", **kw):  # a piece standing on a surface dz above the floor
    put(kind, x, y, rot=rot, zone=zone, **kw); F[-1]["z"] = round(E1 + dz, 3)
# reception: coat stand + umbrellas inside the doors, a reading lamp and magazines in the waiting nook
put("coat_rack", 29.9, 13.5, rot=90, zone="reception", note="coat stand + umbrella stand inside the doors")
put("floor_lamp", 29.95, 15.85, zone="reception", light={"type": "POINT", "energy": 25, "radius": 0.15, "offset": [0, 0, 1.4], "color": [1.0, 0.8, 0.58]},
    note="reading lamp in the waiting nook")
putz("magazines", 29.45, 15.1, 0.525, zone="reception")
# safety: AED + extinguisher + first aid on core E's cafe face; a second point in the daycare wardrobe, a third downstairs
put("safety_point", 23.45, 6.61, rot=180, zone="cafe", note="hjertestarter (AED), 6 kg extinguisher, first-aid kit")
put("safety_point", 25.25, 21.125, rot=180, zone="daycare", aed=False, note="extinguisher + first aid at the daycare entrance")
put2("safety_point", 28.24, 21.275, rot=0, aed=False, note="extinguisher + first aid on the lower floor")
# exit signs over the exits
put("exit_sign", 30.44, 11.29, rot=90, zone="entrance", mount=2.85, note="nødutgang over the main doors")
put("exit_sign", 27.4, 16.13, rot=180, zone="reception", mount=2.5, note="over the daycare door")
put("exit_sign", 24.19 + 0.07, 7.55, rot=-90, zone="reception", mount=2.5, note="over the core E stair door")
put2("exit_sign", 24.25, 33.24, rot=180, mount=2.6, note="over the garden doors")
# wayfinding, Norwegian + English, burnt into oak
# pictograms (Roman: the text signs were lame): blackened-steel plates with brass figures beside each entrance, and steel portals
WCF = 6.8 - 0.075 - 0.065  # face of the oak slats on the WC block
for (px, kinds) in ((15.45, ("woman", "accessible", "baby")), (19.85, ("man", "accessible", "baby"))):
    for j, kd in enumerate(kinds):
        put("pictogram", px, WCF, rot=180, zone="cafe", figure=kd, size=0.36 if j == 0 else 0.17, mount=1.62 if j == 0 else 1.29, note=f"WC pictogram: {kd}")
        if j:
            F[-1]["at"][0] = round(px + (0.08 if j == 1 else -0.08), 3)
for x in (14.2, 18.6):
    put("portal_frame", x, 6.8 + 0.075 + 0.02, rot=180, zone="cafe", width=1.6, height=2.4, depth=0.25, note="blackened-steel portal")
put("pictogram", 12.95, WCF, rot=180, zone="cafe", figure="gym", size=0.3, mount=1.62, note="to the gym (west, over the bridge)")
put("pictogram", 26.6, 16.17, rot=180, zone="reception", figure="child", size=0.3, mount=1.62, note="daycare")
# public WCs: a floor drain in each, an amenity tray on every vanity (period products in the women's)
for x in (14.75, 18.05):
    put("floor_drain", x, 12.4, zone="wc")
for y in (10.2, 11.2):
    putz("amenity_tray", 16.305, y, 0.86, rot=90, zone="wc", products=True)
    putz("amenity_tray", 16.495, y, 0.86, rot=-90, zone="wc", products=False)
# cafe settings: tealights on every table, carafes on the dining tables; water station; bar menus; high chairs parked by the
# water station; downlights over each seating group
for x in (27.0, 29.4):
    putz("table_setting", x, -7.0, 0.74, rot=30)
for (x, y) in ((28.2, -3.3), (28.2, 1.6)):
    putz("table_setting", x, y, 0.395, carafe=False)
for x in (17.9, 21.3, 24.7):
    putz("table_setting", x, -8.45, 0.525, carafe=False)
for (dx, dy) in ((-0.25, 0.1), (0.2, -0.15), (0.05, 0.25)):
    putz("table_setting", 15.4 + dx, -4.6 + dy, 0.421, carafe=False)
put("water_station", 22.0, 6.61, rot=180, zone="cafe", note="water, glasses, cutlery, napkins, trays; waste sorting in the base")
putz("menu_board", 21.25 + 3.3 * math.cos(math.radians(100)), -1.35 + 3.3 * math.sin(math.radians(100)), 1.05, rot=10)
putz("menu_board", 21.25 + 3.3 * math.cos(math.radians(330)), -1.35 + 3.3 * math.sin(math.radians(330)), 1.05, rot=240)
put("high_chair", 20.3, 6.2, rot=180, zone="cafe")
put("high_chair", 19.85, 6.25, rot=170, zone="cafe")
for (x, y) in ((27.0, -7.0), (29.4, -7.0), (28.2, -3.3), (28.2, 1.6), (17.9, -8.2), (21.3, -8.2), (24.7, -8.2)):
    dl(x, y, 160, zone="cafe")
# building services in every ceiling (TEK17): sprinklers on a ~3 m grid, smoke detectors one per ~7 m, dropped below the fins
def services(x0, x1, y0, y1, level, z, ceil, avoid=()):
    k = 0; floor = lv[level]
    nx, ny = int((x1 - x0) / 3.1) + 1, int((y1 - y0) / 3.1) + 1
    for i in range(nx):
        for j in range(ny):
            x, y = x0 + i * 3.1, y0 + j * 3.1
            if any(math.hypot(x - ax, y - ay) < ar for ax, ay, ar in avoid):
                continue
            put("ceiling_services", round(x, 2), round(y, 2), zone="services", level=level, device="smoke" if k % 4 == 0 else "sprinkler",
                z_local=round(z - floor, 3), ceiling=round(ceil - floor, 3))
            F[-1]["z"] = floor
            k += 1
services(13.3, 30.4, -8.7, 6.7, "E1", 5.05, 5.62, avoid=((21.25, -1.35, 3.6), (15.4, -4.6, 2.0)))
services(24.2, 30.4, 6.9, 16.0, "E1", 5.05, 5.62)                                                    # reception
services(13.0, 20.6, 8.4, 16.0, "E1", 2.74, 2.8)                                                     # WCs: in their 2.75 ceiling                  # cafe, reception, WCs
services(13.1, 30.4, 17.0, 33.0, "E1", 5.05, 5.62, avoid=((25.2, 27.0, 3.2), (16.6, 25.0, 2.7)))   # daycare upper (crown has its own)
services(13.1, 30.4, 17.0, 33.0, "E2", -0.6, -0.24, avoid=((16.6, 25.0, 2.7),))                    # daycare lower

# ---- cafe: island bar + ring pendant
cx, cy = 21.25, -1.35
put("cafe_island", cx, cy, zone="cafe", r_out=3.5, gap_deg=225, note="round island bar: outer bar, staff ring, back counter")
put("ring_pendant", cx, cy, zone="cafe", r=3.15, hang=3.35, note="oak + linen ring light over the bar")
R = 3.5 + 0.38
n = int(2 * math.pi * R / 0.66)
for k in range(n):  # stools only on the arc facing the reception + the east lounges (Roman: fewer stools, fewer plain chairs)
    a = 360 * k / n
    if 140 < a < 300:
        continue
    ar = math.radians(a)
    put("bar_stool", cx + R * math.cos(ar), cy + R * math.sin(ar), rot=a + 90, zone="cafe", height=0.76)  # seat faces the bar
# the centrepiece: Steinringen, a built-in conversation ring round a glacial granite boulder, under 'Elva', the oak river
put("conversation_ring", 15.4, -4.6, zone="cafe", note="Steinringen: built-in curved oak + wool banquette, open twice")
put("boulder_table", 15.4, -4.6, rot=20, zone="cafe", note="flyttblokk: glacial granite boulder, top sawn + honed")
put("elva", 12.9, -0.6, zone="cafe", note="Elva: ~210 suspended oak fins tracing a river through the room")
# view lounge along the south glass (Roman: low, looking out, not a stool counter): pairs of lounge chairs + low side tables
for x in (17.9, 21.3, 24.7):
    put("lounge_chair", x - 0.6, -8.35, rot=200, zone="cafe")
    put("lounge_chair", x + 0.6, -8.35, rot=160, zone="cafe")
    put("side_table", x, -8.45, zone="cafe")
    put("rug_round", x, -8.3, zone="cafe", d=2.4, colour="oat")
# two conversation groups along the east glass: a sofa facing the forest, two lounge chairs, a coffee table, on a rug
for y in (-3.3, 1.6):
    put("rug", 28.2, y, zone="cafe", size=[3.4, 2.8])
    put("sofa", 26.85, y, rot=-90, zone="cafe", length=2.2)
    put("coffee_table", 28.2, y, zone="cafe")
    put("lounge_chair", 29.55, y - 0.85, rot=110, zone="cafe")
    put("lounge_chair", 29.55, y + 0.85, rot=70, zone="cafe")
# (the north-west sofa corner by the bridge is gone (2026-10-12): the members' gates stand at the bridge mouth and people walk off
# them right there; Steinringen beside the gates is the meeting point)
# two tables for four in the south-east corner, for those who want to eat at a table
for x in (27.0, 29.4):
    put("cafe_table", x, -7.0, zone="cafe")
    for d in (0, 90, 180, 270):
        put("dining_chair", x + 0.62 * math.cos(math.radians(d)), -7.0 + 0.62 * math.sin(math.radians(d)), rot=d + 90, zone="cafe")

# ---- the lounge bridge + its decks (Roman, 2026-10-12): a minimal pass-through as you enter the gym. Members' gates at the cafe
# mouth (the phone is the key), 'Laksetrappa', a flowing ladder of light down the middle, two mirrored rows of walk-on glass in the
# floor looking down to the river, two benches and nothing else inside; standing tables + outdoor versions of the cafe sofas on the
# decks. The bridge floor rises 0.00 -> 0.12 over its 18.45 m: everything on it stands at zf(x).
F1 = lv["F1"]
zf = lambda x: round(F1 + (E1 - F1) * min(1.0, max(0.0, (x + 6.45) / 18.45)), 4)
def putb(kind, x, y, rot=0.0, zone="bridge", z=None, **kw):
    put(kind, x, y, rot=rot, zone=zone, level="F1", z=zf(x) if z is None else z, **kw)
BAX, BAY = 2.775, -1.35   # the bridge's centre (x mid-span, y on the axis between the glass walls)
BEAMS = sorted(e["from"][0] for e in m["elements"] if e["id"].startswith("ST3-link-roofbeam-"))
SLATS, CLT_ = 5.54, 5.62  # underside of the bridge's slat ceiling; the CLT behind it
BEAM_BOT = next(e["z"][0] for e in m["elements"] if e["id"] == "ST3-link-roofbeam-0")

# members' gates on the column line at the cafe mouth (x 12.0): column D12 stands in the middle of the bank as its spine; each side
# a 650 lane + a 1000 lane (wheelchairs, prams, kit); 200 cabinets. Frameless 1.2 m glass closes the line to the glass walls.
GX, GY = 12.0, -0.94      # column D12
CABS_W = [-0.585, 0.265, 1.465, -1.295, -2.145, -3.345]           # cabinet centres (world y)
LANES_W = [[0.365, 1.365], [-0.485, 0.165], [-2.045, -1.395], [-3.245, -2.245]]
loc = lambda y: round(-(y - GY), 3)                                # local x of the bank (rot -90: local +y faces the cafe)
put("speed_gates", GX, GY, rot=-90, zone="bridge", cabs=[[loc(y), 0.2] for y in CABS_W], lanes=sorted([sorted([loc(a), loc(b)]) for a, b in LANES_W]),
    open_=[0], note="members' speed gates: tap the phone (NFC / BLE), glass wings, fail-safe open on fire alarm")
put("glass_fence", GX, (1.565 + 6.65) / 2, rot=90, zone="bridge", length=round(6.65 - 1.565, 3), note="frameless 1.2 m glass to the WC wall")
put("glass_fence", GX, (-9.275 - 3.445) / 2, rot=90, zone="bridge", length=round(9.275 - 3.445, 3), note="frameless 1.2 m glass to column D13")
put("floor_strip", GX, (-3.445 + 1.565) / 2, rot=90, zone="bridge", length=5.01, w=0.04, note="blackened-steel threshold where the bridge oak meets the cafe oak")
put("gate_release", GX + 0.175, GY, rot=-90, zone="bridge", note="nødåpning: emergency release for the gates (cafe side)")
put("gate_release", GX - 0.175, GY, rot=90, zone="bridge", note="nødåpning (bridge side)")
# the walk-on glass (openings cast in tools/structure_stage.py): each panel's sleeve runs from the floor down to the deck soffit
for h in next(e for e in m["elements"] if e["id"] == "S-F1-link")["holes"]:
    if h.get("glass_floor"):
        x, y = h["glass_floor"]
        putb("glass_floor", x, y, depth=round(zf(x) + 0.40, 2), note="1.0 m walk-on glass, frit top ply, steel sleeve to the soffit")
# Laksetrappa: two oak rails grow out of the ceiling at x -5.2 and 10.6 (clear of the end beams), dip to ~3.4-4.2 m along the
# middle (under the three inner beams, bottoms at 4.64), swaying in plan and rolling round each other; rungs of light every 0.3 m.
# Roman: two more in the same style, one either side, symmetric, drawing you in: they start wide, high and flat over the outer bays
# at the cafe end and sweep in towards the middle one as they run to the gym, tapering, dropping and rolling over as they go, so all
# three lines converge on the way into the gym (the side pair is one shape, mirrored about the axis).
XA, XB = -5.2, 10.6
def lad_mid(u):
    e_ = max(0.0, 1 - min(u, 1 - u) / 0.17); bl = e_ * e_          # e^2: leaves the ceiling steeply, levels out smoothly
    zc = (3.72 + 0.28 * math.sin(2 * math.pi * 1.5 * u + 0.4)) * (1 - bl) + SLATS * bl
    yc = 0.5 * math.sin(2 * math.pi * 1.1 * u + 0.5) * (1 - 0.5 * bl)
    w = (0.40 + 0.16 * math.sin(2 * math.pi * 2.2 * u + 1.1)) * (1 - bl) + 0.2 * bl
    th = 0.45 * math.sin(2 * math.pi * 0.85 * u + 0.7) * (1 - bl)
    return XA + (XB - XA) * u, yc, zc, w, th
def lad_side(sg):  # u = 0 at the gym end (west), 1 at the cafe end; sg = +1 north, -1 south (mirror)
    def f(u):
        e_ = max(0.0, 1 - min(u, 1 - u) / 0.15); bl = e_ * e_
        g = u ** 1.35
        zc = (3.7 + 0.5 * g) * (1 - bl) + SLATS * bl                  # low near the gym, high + flat at the cafe
        yc = sg * (1.85 + 2.75 * g + 0.12 * math.sin(2 * math.pi * 1.2 * u))  # sweeps in to the middle towards the gym
        w = (0.16 + 0.44 * g) * (1 - bl) + 0.15 * bl                  # tapers towards the gym
        th = -sg * 1.15 * (1 - g) * (1 - bl)                          # rolls over (inner rail down) as it goes in
        return XA + (XB - XA) * u, yc, zc, w, th
    return f
def ladder(lad):
    def rails_at(u):
        x, yc, zc, w, th = lad(u); x2, yc2 = lad(min(1, u + 1e-3))[:2]; x1, yc1 = lad(max(0, u - 1e-3))[:2]
        tx, ty = x2 - x1, yc2 - yc1; n_ = math.hypot(tx, ty); nx, ny = -ty / n_, tx / n_
        return [[round(x - BAX + s_ * w * math.cos(th) * nx, 4), round(yc + s_ * w * math.cos(th) * ny, 4), round(zc + s_ * w * math.sin(th), 4)] for s_ in (1, -1)]
    R2 = [rails_at(k / 400) for k in range(401)]
    rails = [[r[0] for r in R2], [r[1] for r in R2]]
    for rl in rails:  # the rail ends stop at the slats, whatever their offset
        for i in (0, -1):
            rl[i][2] = SLATS
    rungs = []
    for k in range(60):
        d = 0.25 + 0.3 * k
        if d > XB - XA - 0.25:
            break
        a_, b_ = rails_at(d / (XB - XA))
        if max(a_[2], b_[2]) < SLATS - 0.25:
            rungs.append([a_, b_])
    cables = []
    for xc in (-3.6, BEAMS[1], (BEAMS[1] + BEAMS[2]) / 2, BEAMS[2], (BEAMS[2] + BEAMS[3]) / 2, BEAMS[3], 8.9):
        for p_ in rails_at((xc - XA) / (XB - XA)):
            on_beam = any(abs(xc - b) < 0.13 for b in BEAMS)
            cables.append([p_[0], p_[1], round(p_[2] + 0.03, 3), BEAM_BOT if on_beam else CLT_])
    return rails, rungs, cables
for u in [k / 200 for k in range(201)]:  # the beams cross every ladder: stay under them (bottoms at 4.64) where they do
    for lad in (lad_mid, lad_side(1), lad_side(-1)):
        x, yc, zc, w, th = lad(u)
        if any(abs(x - b) < 0.3 for b in BEAMS) and zc + w * abs(math.sin(th)) + 0.032 > BEAM_BOT - 0.1:
            raise SystemExit(f"ladder hits a roof beam at x {x:.2f}")
fish = []
for k, (xf, Lf) in enumerate(((8.15, 0.42), (6.3, 0.34), (4.0, 0.3))):  # leaping west, up the ladder, towards the gym
    _, yc, zc, _, _ = lad_mid((xf - XA) / (XB - XA))
    fish.append([round(xf - BAX, 3), round(yc + 0.08 * (-1) ** k, 3), round(zc + 0.2 + 0.06 * k, 3), math.pi, Lf, 0.32, CLT_])
rails, rungs, cables = ladder(lad_mid)
putb("laksetrappa", BAX, BAY, z=F1, rails=rails, rungs=rungs, cables=cables, fish=fish,
     note="Laksetrappa: a flowing oak ladder of light down the bridge, opal rungs, three steel trout leaping up it")
for sg in (1, -1):
    rails, rungs, cables = ladder(lad_side(sg))
    putb("laksetrappa", BAX, BAY, z=F1, rails=rails, rungs=rungs, cables=cables, fish=[],
         note="side ladder: sweeps in from the outer bay at the cafe towards the middle at the gym, tapering + rolling over")
for lad, n_, e_ in ((lad_mid, 10, 45), (lad_side(1), 7, 30), (lad_side(-1), 7, 30)):  # the rungs are the light: real sources along each ladder, 2700 K
    for k in range(n_):
        x, yc, zc, _, _ = lad(0.12 + 0.76 * k / (n_ - 1))
        putb("light_only", x, BAY + yc, z=F1, light={"type": "AREA", "energy": e_, "size": 1.2, "size_y": 0.3, "offset": [0, 0, round(zc - 0.06, 3)],
             "aim": [x, BAY + yc, 0.0], "color": [1.0, 0.82, 0.6]}, note="light from the Laksetrappa rungs")
# (rugs tried down the middle, 2026-10-12; Roman: out of place, removed. The oak runs clear from the cafe to the gym.)
# two benches and nothing else: backless walnut planks in the outer bays, facing the view (falls north, the gorge south)
putb("bridge_bench", BAX, -8.45, rot=180, length=3.2, note="bench facing the gorge downstream")
putb("bridge_bench", BAX, 5.75, rot=0, length=3.2, note="bench facing the falls")
# the glass walls open fully (Roman: sliding, mechanically correct): a frameless slide-and-turn system on a track just inside the
# posts (construction/furniture.py slide_wall). The old glass line keeps only its fixed clerestory (3.0-4.0) and the posts.
# Shown: the north wall (the falls) open and parked in the corners, the south wall shut. model.interior.bridge_walls sets it.
BW = m.setdefault("interior", {}).setdefault("bridge_walls", {"N": "open", "S": "closed"})
for gid, yt, x0_, x1_, sd in (("EN-G-link-N-0", 6.69, -6.39, 11.95, "N"), ("EN-G-link-S-0", -9.39, -6.39, 11.825, "S")):
    g_ = by_id[gid]
    g_["openings"] = [{"s": [0.0, 18.45], "z": [F1, 3.0], "type": "door", "note": "slide-and-turn glass wall: the panels run inside the posts"}]
    Lw = round(x1_ - x0_, 3)
    if sd == "N":  # local x east, +y outside (north)
        putb("slide_wall", x0_, yt, rot=0, z=zf(x0_), length=Lw, rise=round(zf(x1_) - zf(x0_), 4), n=20, state=BW["N"], head=round(3.07 - zf(x0_), 4),
             note="slide-and-turn glass wall (north): 20 frameless panels, parked in two stacks when open")
    else:          # rot 180: local x runs west from the east end, +y outside (south)
        putb("slide_wall", x1_, yt, rot=180, z=zf(x1_), length=Lw, rise=round(zf(x0_) - zf(x1_), 4), n=20, state=BW["S"], head=round(3.07 - zf(x1_), 4),
             note="slide-and-turn glass wall (south)")
# services: sprinklers + smoke detectors in the slat ceiling, mid-bay between the beams, clear of the ladder; exit signs at both ends
k = 0
for i in range(4):
    for y in (-8.0, -4.9, 2.1, 5.2):
        putb("ceiling_services", round((BEAMS[i] + BEAMS[i + 1]) / 2, 3), y, zone="services", z=F1, device="smoke" if (k % 4 == 1 and abs(y) < 5) else "sprinkler",
             z_local=5.48, ceiling=CLT_)
        k += 1
putb("exit_sign", BEAMS[-1], BAY + 0.9, rot=90, z=F1, mount=2.75, hang_to=BEAM_BOT, note="nødutgang: towards the cafe + the main doors")
putb("exit_sign", BEAMS[0], BAY + 0.9, rot=-90, z=F1, mount=2.75, hang_to=BEAM_BOT, note="nødutgang: towards the gym's exit stairs")

# decks: boards 15 mm under the bridge floor (tools/interior.py), a slot drain along each threshold
zd = lambda x: round(zf(x) - 0.015, 4)
def putd(kind, x, y, rot=0.0, z=None, **kw):
    putb(kind, x, y, rot=rot, zone="deck", z=zd(x) if z is None else z, **kw)
for yd, x1 in ((6.8425, 11.95), (-9.5425, 11.825)):  # outside the glass walls' track to the deck boards: a drained grating (posts stand in it)
    xs_ = [-6.39 + 2.0 * i for i in range(int((x1 + 6.39) / 2.0) + 1)] + [x1]
    for xa, xb in zip(xs_, xs_[1:]):
        putd("floor_strip", (xa + xb) / 2, yd, length=round(xb - xa, 3), w=0.275, style="grate", note="drained grating at the threshold")
def group(xg, yb, face):  # the cafe's sofa group made for the deck: sofa with its back to the glass, a granite table, two chairs
    s_ = 1 if face == "N" else -1; r0 = 0 if face == "N" else 180
    putd("deck_sofa", xg, yb + s_ * 0.4, rot=r0, length=2.2, note="outdoor sofa (the cafe's, in oiled oak + canvas)")
    putd("deck_table", xg, yb + s_ * 1.5, d=0.9, h=0.38, note="low table, honed granite")
    putd("deck_chair", xg - 1.45, yb + s_ * 1.6, rot=r0 - s_ * 60)
    putd("deck_chair", xg + 1.45, yb + s_ * 1.6, rot=r0 + s_ * 60)
    putd("blanket_basket", xg + 1.47, yb + s_ * 0.2, note="wool blankets")
    putb("ir_heater", xg, yb + s_ * 0.9, zone="deck", z=F1, z_top=5.615, note="infrared heater under the eave (cold evenings)")
NB, SB = 7.35, -10.06   # sofa backs: 0.4 m off the glass (the slot drain + room for the sliding leaves)
for xg in (-2.4, 8.6):    # north deck, the falls view: one group on the falls' axis (x ~ -3), one at the east end
    group(xg, NB, "N")
for xt in (1.2, 2.9, 4.6):  # standing tables at the balustrade between the groups: stand facing the falls
    putd("standing_table", xt, 10.75, note="standing table, oiled oak on steel")
    putd("table_setting", xt + 0.12, 10.75, z=round(zd(xt + 0.12) + 1.08, 4), carafe=False)
# south deck (the sun deck, downstream view; 2.7 m deep): two sofas facing south with a side table + blankets, standing tables between
for xs in (-0.6, 9.2):
    putd("deck_sofa", xs, SB - 0.4, rot=180, length=2.2, note="outdoor sofa facing the sun")
    putd("deck_table", xs + 1.45, SB - 0.45, d=0.5, h=0.5, note="side table, honed granite")
    putd("blanket_basket", xs - 1.47, SB - 0.3)
    putb("ir_heater", xs, SB - 0.6, zone="deck", z=F1, z_top=5.615)
for xt in (-4.0, 2.0, 3.7):
    putd("standing_table", xt, -11.95)
    putd("table_setting", xt - 0.12, -11.95, z=round(zd(xt - 0.12) + 1.08, 4), carafe=False)
for (x, y) in ((-2.4, 8.9), (2.9, 8.9), (8.6, 8.9), (-0.6, -11.0), (2.85, -11.0), (9.2, -11.0)):  # in the oak eave soffit
    putb("downlight", x, y, zone="deck", z=F1, z_ceiling=5.6, light={"type": "SPOT", "energy": 120, "spot_deg": 70, "blend": 1.0, "radius": 0.05,
         "offset": [0, 0, 5.42], "aim": [x, y, 0.0], "color": WARM})

# ---- the gallery: where the bridge becomes the gym (Roman, 2026-10-12). Across from the bridge, on its axis: Kilden, the spring,
# flanked mirror-symmetric by the two locker entries (tools/layout_v1.py), each in a blackened-steel portal with its pictogram on the
# outer side; an oak baffle inside the men's entry (the women's turns through its own vestibule). The floor is the gym's rubber from a
# steel threshold on the facade line; recessed 3500 K linear lights in the wood-wool ceiling, and a light slot in the floor grazing
# the oak wall.
WF = -11.6 + 0.075 + 0.065   # gallery face of the oak slats
putb("kilden", WF, BAY, rot=-90, zone="gallery", z=F1, note="Kilden: the spring on the bridge axis, dry-stacked riven slate, water over the stones, a hewn granite trough")
putb("light_only", WF - 0.3, BAY, rot=-90, zone="gallery", z=F1, light={"type": "AREA", "energy": 20, "size": 1.3, "size_y": 0.04, "offset": [0, 0, 2.34],
     "aim": [WF - 0.56, BAY, 1.2], "color": [1.0, 0.86, 0.7]}, note="light washing Kilden's water wall")
for yc, fig, yp in ((-3.145, "man", -4.55), (0.45, "woman", 1.85)):
    putb("portal_frame", -11.6 + 0.075 + 0.065, yc, rot=-90, zone="gallery", z=F1, width=1.5, height=2.4, depth=0.215, note=f"{fig}'s locker entry, blackened steel")
    putb("pictogram", WF, yp, rot=-90, zone="gallery", z=F1, figure=fig, size=0.36, mount=1.62, note=f"{fig}'s changing")
putb("floor_strip", -6.45, BAY, rot=90, zone="gallery", z=F1, length=16.3, w=0.04, note="blackened-steel threshold: the bridge oak ends, the gym begins")
for ya, yb in ((-9.2, -4.0), (1.35, 12.0)):  # light slot at the foot of the oak wall, skipping the entries + Kilden
    for k in range(int((yb - ya) / 2.6 + 0.999)):
        a_, b_ = ya + (yb - ya) * k / int((yb - ya) / 2.6 + 0.999), ya + (yb - ya) * (k + 1) / int((yb - ya) / 2.6 + 0.999)
        putb("floor_grazer", WF + 0.06, (a_ + b_) / 2, rot=90, zone="gallery", z=F1, length=round(b_ - a_ - 0.02, 3),
             light={"type": "AREA", "energy": 30, "size": round(b_ - a_, 2), "size_y": 0.04, "offset": [0, 0, 0.01], "aim": [WF - 0.3, (a_ + b_) / 2, 3.5],
                    "color": [1.0, 0.85, 0.68]}, note="floor-recessed grazer up the oak wall")
WB = sorted(e["from"][1] for e in m["elements"] if e["type"] == "beam" and e["id"].endswith("-RF-west"))
for xl in (-10.1, -7.95):  # two recessed linear lines along the gallery, one run per bay between the beams
    for ya, yb in ((-9.3, -3.3), (-3.3, 4.4), (4.4, 12.1)):
        a_, b_ = ya + 0.45, yb - 0.45
        putb("linear_light", xl, (a_ + b_) / 2, rot=90, zone="gallery", z=F1, length=round(b_ - a_, 3), z_ceiling=5.58,
             light={"type": "AREA", "energy": round(18 * (b_ - a_)), "size": round(b_ - a_, 2), "size_y": 0.05, "offset": [0, 0, 5.5],
                    "aim": [xl, (a_ + b_) / 2, 0.0], "color": [1.0, 0.92, 0.82]}, note="recessed linear light, 3500 K")
put("exit_sign", -9.15, 12.35 - 0.125, rot=180, zone="gallery", level="F1", z=F1, mount=2.45, note="nødutgang: core W3 (north exit stair)")
put("core_door", -9.15, 12.35 - 0.125, rot=180, zone="gallery", level="F1", z=F1, width=1.2, height=2.3, finish="oak", exit_=True, note="core W3: the gallery door (push bar)")
services(-10.9, -7.0, -8.6, 11.9, "F1", 5.48, 5.6)

# ---- the F1 locker rooms, phase 1: the shell's own pieces (the stream channels, the oculi) + the basic light; the facilities come
# next (model/layouts/lockers.json)
import json as _json
LK = _json.loads((ROOT / "model" / "layouts" / "lockers.json").read_text())
def putl(kind, x, y, rot=0.0, zone="lockers", **kw):
    put(kind, x, y, rot=rot, zone=zone, level="F1", z=F1, **kw)
# every doorway framed (Roman: the doorways were floating raw holes): blackened-steel portals through the wall + its linings,
# on the changing-room side of the wash openings and the WC room doors (as the gallery entries)
for e in [e for e in m["elements"] if e["id"].startswith("P-F1-") and set(e.get("between", [])) in
          ({"men-lockers", "men-wet"}, {"women-lockers", "women-wet"}, {"men-lockers", "men-wc"}, {"women-lockers", "women-wc"})]:
    men = "men-lockers" in e["between"]
    x0, sg = e["from"][0], (1 if e["to"][0] > e["from"][0] else -1)
    yf = e["from"][1] + (0.105 if men else -0.105)        # the changing-room face (partition 75 + slate 30)
    for o in e["openings"]:
        xa, xb = sorted([x0 + sg * o["s"][0], x0 + sg * o["s"][1]])
        putl("portal_frame", (xa + xb) / 2, yf, rot=0 if men else 180, zone="lockers", width=round(xb - xa, 3), height=round(o["z"][1] - F1, 2), depth=0.2,
             note="blackened-steel portal: " + ("the WC room door" if o["type"] == "door" else "the way into the wash zone"))
# ---- phase 2, the changing rooms (Roman, 2026-10-13): the oak blocks with their round locker rooms, round seats, the screens, the
# shoes-off benches + cubbies, towels, the grooming bars, the wall waterfalls, UV-C plates, the WC room doors, lift + sauna doors
def LKs(room, kind):
    return [i for i in LK["items"] if i["room"] == room and i["kind"] == kind]
for room in ("men-lockers", "women-lockers"):
    blk = LKs(room, "oak_block")[0]; men = room.startswith("men")
    rot = 180 if men else 0; sg = -1 if men else 1                     # local +y = the aisle side; rot 180 also flips local x
    rings = LKs(room, "locker_ring")
    putl("locker_hall", blk["x"], blk["y"], rot=rot, length=blk["w"], D=blk["d"], drums=[round(sg * (r_["x"] - blk["x"]), 3) for r_ in rings],
         r_in=rings[0]["r_in"], r_out=rings[0]["r_out"], mouth=rings[0]["mouth"], n=rings[0]["n"],
         slots=[round(sg * (t["x"] - blk["x"]), 3) for t in LKs(room, "towel_return")], note="the oak block: three round locker rooms carved out")
    for r_ in rings:
        putl("round_seat", r_["x"], r_["y"], d=0.6, note="round seat: walnut + wool")
    for it in LKs(room, "screen"):
        putl("baffle_screen", it["x"], it["y"], rot=it["rot"], width=it["w"], height=3.18, note="oak screen on the shoes-off line")
    for it in LKs(room, "shoe_bench"):
        putl("boot_bench", it["x"], it["y"], rot=it["rot"], length=it["w"], note="shoes off here")
    for it in LKs(room, "shoe_cubbies"):
        putl("shoe_cubbies", it["x"], it["y"], rot=it["rot"], length=it["w"])
    for it in LKs(room, "towels"):
        putl("towel_shelf", it["x"], it["y"], rot=it["rot"], length=it["w"])
    for it in LKs(room, "grooming"):
        # Install against the 25 mm flutes on the end of the locker block.
        putl("grooming_bar", it["x"] + 0.224, it["y"], rot=it["rot"], length=it["w"])
    for it in LKs(room, "uvc_plate"):
        putl("uvc_plate", it["x"], it["y"], rot=it["rot"], length=it["w"], D=it["d"])
    for it in LKs(room, "wall_waterfall"):
        yw = it["y"] - (it["d"] / 2 if men else -it["d"] / 2)          # the wall face
        putl("wall_waterfall", it["x"], it["y"], rot=it["rot"], length=it["w"], d=it["d"],
             light={"type": "AREA", "energy": 22, "size": round(it["w"] - 0.2, 2), "size_y": 0.04, "offset": [0, -0.03, 3.02],
                    "aim": [it["x"], yw + (0.05 if men else -0.05), 0.4], "color": [1.0, 0.88, 0.74]}, note=it["label"])
    putl("glass_door", -29.45, 0.0 if men else 3.0, rot=90, width=1.0, height=2.1, note="to the sauna lobby")
for room, y, r in (("men-lockers", -4.095, 0), ("women-lockers", 7.545, 180)):
    putl("auto_door", -13.5, y, rot=r, w=1.0, h=2.1, note="the WC room door: hands-free automatic sliding")
# ---- phase 2: the wash zones, the WC rooms, the robots, the sauna lobby
ZEN = [1.0, 0.76, 0.5]
for room in ("men-wet", "women-wet"):
    men = room.startswith("men"); back = -9.225 if men else 11.9; front = -4.275 if men else 7.725; r0 = 0 if men else 180; rv = 180 if men else 0
    fd = LKs(room, "fossen")[0]["d"]
    y0, y1 = (back + fd, front) if men else (front, back - fd)  # the west end wall, from Fossen's mouth to the changing-room wall
    putl("stone_lining", -29.25, (y0 + y1) / 2, rot=-90, zone="wash", length=round(abs(y1 - y0), 3), note="the west end in Fossen's stone")
    for it in LKs(room, "fossen"):
        putl("light_only", it["x"] + (0.35 if men else -0.35), back + (0.25 if men else -0.25), zone="wash", note="Fossen: a narrow light grazing down the slate",
             light={"type": "SPOT", "energy": 22, "spot_deg": 22, "blend": 0.7, "radius": 0.02, "offset": [0, 0, 2.55],
                    "aim": [it["x"] + (0.35 if men else -0.35), back + (0.04 if men else -0.04), 0.0], "color": ZEN})
        putl("fossen", it["x"], back, rot=r0, zone="wash", w=it["w"], d=it["d"], note="Fossen: the experience shower",
             light={"type": "AREA", "energy": 28, "size": 0.9, "size_y": 0.05, "offset": [-0.35, 0.25, 2.28], "aim": [it["x"] + (-0.35 if men else 0.35), back + (0.15 if men else -0.15), 0.3], "color": ZEN})
    showers = LKs(room, "shower") + LKs(room, "shower_acc")
    for k, it in enumerate(sorted(showers, key=lambda i: i["x"])):
        acc = it["kind"] == "shower_acc"
        putl("shower_cell", it["x"], back, rot=r0, zone="wash", w=round(it["w"], 3), d=it["d"], open_door=(k in (1, 3)), accessible=acc,
             light={"type": "POINT", "energy": 10, "radius": 0.05, "offset": [0, it["d"] * 0.45, 2.5], "color": ZEN}, note="private shower" + (", accessible" if acc else ""))
    for it in LKs(room, "wash_station"):
        putl("wash_place", it["x"], front, rot=rv, zone="wash", w=it["w"], d=it["d"], note="onsen wash place")
        sg = -1 if men else 1  # into the room
        putl("eyelid_sconce", it["x"], front, rot=rv, zone="wash", note="a pool of warm light on the wash place",
             light={"type": "SPOT", "energy": 14, "spot_deg": 60, "blend": 0.8, "radius": 0.03, "offset": [0, 0.1, 1.9],
                    "aim": [it["x"], front + sg * 0.45, 0.4], "color": ZEN})
    cy = (back + front) / 2
    putl("slat_canopy", -24.3625, cy, zone="wash", L=9.7, W=round(abs(back - front) - 0.06, 3), note="open oak canopy: filtered daylight")
    for it in LKs(room, "vanity"):
        putl("vanity", it["x"], front, rot=rv, zone="wash", length=it["w"], n=1, note="vanity: a stone trough + mirror")
        putl("robot_dock", it["x"], front, rot=rv, zone="wash", note="Vaskebjørn's garage under the vanity")
    for it in LKs(room, "stone_bench"):
        putl("stone_bench", it["x"], it["y"], rot=it["rot"], zone="wash", length=it["w"])
    for it in LKs(room, "robot"):
        putl("vaskebjorn", it["x"], it["y"], rot=it["rot"], zone="wash", ring="fjord", note="Vaskebjørn (wash zone)")
for room in ("men-wc", "women-wc"):
    men = room.startswith("men"); back = -9.225 if men else 11.9; front = -4.275 if men else 7.725; r0 = 0 if men else 180; rf = 180 if men else 0
    wcs = sorted(LKs(room, "wc"), key=lambda i: i["x"])
    acc = LKs(room, "wc_acc")[0]
    x0 = min(i["x"] - i["w"] / 2 for i in wcs); x1 = acc["x"] + acc["w"] / 2
    cells = ([[round(i["w"], 4), "wc"] for i in wcs] + [[acc["w"], "accessible"]]) if men else ([[acc["w"], "accessible"]] + [[round(i["w"], 4), "wc"] for i in reversed(wcs)])
    putl("wc_run", (x0 + x1) / 2, back, rot=r0, zone="wc", cells=cells, depth=1.8, open_=[1], occupied=[2], note="WC cells: fluted oak, outward doors, the accessible WC")
    for it in LKs(room, "cleaner"):
        putl("wc_run", it["x"], front, rot=rf, zone="wc", cells=[[1.0, "store"]], depth=0.6, note="cleaner's cupboard")
    for it in LKs(room, "robot_dock"):
        putl("robot_dock", it["x"], it["y"], rot=rf, zone="wc", note="Vaskebjørn's dock: a floor flap into the cleaner's cupboard")
    for it in LKs(room, "vanity"):
        if men:
            putl("vanity", -11.675, it["y"], rot=90, zone="wc", length=it["w"], n=it["n"], note="handwash, before you leave")
            putl("towel_station", -11.675, it["y"] - it["w"] / 2 - 0.35, rot=90, zone="wc")
        else:
            putl("vanity", it["x"], front, rot=0, zone="wc", length=it["w"], n=it["n"], note="handwash, before you leave")
            putl("towel_station", it["x"] + it["w"] / 2 + 0.35, front, rot=0, zone="wc")
    for it in LKs(room, "slipper_rack"):
        putl("slipper_cabinet", it["x"], front, rot=rf, zone="wc", length=it["w"], note="toilet slippers in a UV-C cabinet")
    for it in LKs(room, "far_uvc"):
        putl("far_uvc", it["x"], it["y"], zone="wc")
    for it in LKs(room, "robot"):
        putl("vaskebjorn", it["x"], it["y"], rot=it["rot"], zone="wc", ring="lingon", note="Vaskebjørn (WC room)")
    if men:
        us = LKs(room, "urinal")
        putl("urinals", -19.325, sum(u["y"] for u in us) / len(us), rot=-90, zone="wc", n=len(us), pitch=0.8, note="the urinal room: Nautilus urinals + oak screens")
        for x, y in ((-18.5, -8.0), (-15.8, -6.4)):
            putl("floor_drain", x, y, zone="wc")
    else:
        putl("floor_drain", -15.8, 9.0, zone="wc")
# the sauna lobby
for it in LKs("sauna-lobby", "robe_hooks"):
    putl("robe_wall", -35.325, it["y"], rot=-90, zone="lobby", length=it["w"], note="robes + sandals",
         light={"type": "AREA", "energy": 25, "size": 0.05, "size_y": round(it["w"], 2), "offset": [0, 0.35, 2.85], "aim": [-35.2, it["y"], 1.0], "color": ZEN})
for it in LKs("sauna-lobby", "towel_warmer"):
    putl("towel_warmer", it["x"], 4.375, rot=180, zone="lobby", length=it["w"])
for it in LKs("sauna-lobby", "bench"):
    putl("bench", it["x"], it["y"], rot=it["rot"], zone="lobby", length=it["w"])
putl("glass_door", -33.65, 4.5, rot=0, zone="lobby", width=1.0, height=2.2, note="out to the sauna path")
putl("duckboard", -33.65, 3.85, zone="lobby", note="oak duckboard at the sauna door")
putl("log_store", -30.35, -1.375, zone="lobby", note="birch for the sauna stove, ladle + bucket",
     light={"type": "AREA", "energy": 15, "size": 1.0, "size_y": 0.05, "offset": [0, 0.4, 2.8], "aim": [-30.35, -1.2, 1.0], "color": ZEN})
putl("tap_station", -32.4, 4.375, rot=180, zone="lobby", note="water after the sauna")
putl("tap_station", -16.6, -4.095, zone="lockers", note="water in the men's changing room")
putl("tap_station", -16.6, 7.545, rot=180, zone="lockers", note="water in the women's changing room")
for r_ in [i for i in LK["items"] if i["kind"] == "locker_ring"]:
    putl("oculus", r_["x"], r_["y"], r=1.0, z_ceiling=3.2, light={"type": "AREA", "energy": 6, "size": 1.6, "size_y": 1.6, "offset": [0, 0, 3.85],
         "aim": [r_["x"], r_["y"], 0.0], "color": [1.0, 0.78, 0.55]}, note="oculus over a round locker room (zen: a soft warm glow)")
for room, ya in (("men", -3.5), ("women", 6.3)):  # downlights along each changing room's aisle + the west lobby + the shoe zone
    for x in (-28.0, -25.4, -22.8, -20.2, -17.6, -15.0, -12.9):
        putl("cell_light", x, ya, z_ceiling=3.18, light={"type": "SPOT", "energy": 5, "spot_deg": 45, "blend": 0.9, "radius": 0.05, "offset": [0, 0, 3.1],
             "aim": [x, ya, 0.0], "color": WARM})
    for y in ((-1.0, 0.3) if room == "men" else (2.6, 3.9)):
        putl("cell_light", -28.0, y, z_ceiling=3.18, light={"type": "SPOT", "energy": 9, "spot_deg": 50, "blend": 0.9, "radius": 0.05, "offset": [0, 0, 3.1],
             "aim": [-28.0, y, 0.0], "color": WARM})
for room, ys in (("men-wc", (-5.4, -7.6)), ("women-wc", (8.6, 10.6))):  # WC rooms: recessed in the 2.75 slat ceiling
    for x in (-18.4, -15.8, -13.2):
        for y in ys:
            putl("cell_light", x, y, zone="wc", z_ceiling=2.73, light={"type": "SPOT", "energy": 30, "spot_deg": 70, "blend": 1.0, "radius": 0.05,
                 "offset": [0, 0, 2.68], "aim": [x, y, 0.0], "color": WARM})
for room, yw, rw in (("men-wet", -4.275 - 0.022, 180), ("women-wet", 7.725 + 0.022, 0)):  # wash zones: tall + daylit; slim wall lights on the tile
    for x in (-28.6, -25.3, -20.3):
        putl("wall_light", x, yw, rot=rw, zone="wash", light={"type": "AREA", "energy": 7, "size": 0.05, "size_y": 0.8, "offset": [0, 0.06, 2.75], "aim": None,
             "color": WARM})
for x, y in ((-33.5, 0.0), (-31.3, 3.0)):
    putl("cell_light", x, y, zone="lobby", z_ceiling=2.88, light={"type": "SPOT", "energy": 45, "spot_deg": 65, "blend": 1.0, "radius": 0.05, "offset": [0, 0, 2.8],
         "aim": [x, y, 0.0], "color": WARM})

# ---- the gym floors' light (Roman 2026-10-14: "the gym style perfect lighting that everyone loves ... serious gyms not commercial").
# Continuous linear lines on the soffit between the 1.1 m PT beams (the beams shield them: no glare for a lifter on a bench), three per
# 7.7 m bay, in runs that stop short of the spiral's opening; wall-washers down the long west walls (mirrors / free weights) so the
# room reads lit and deep. F2 (machines, free weights, olympic, cardio): 4000 K, ~450 lux. F1 hall (stretching, cardio,
# calisthenics): 3500 K like the gallery, under the wood wool. F3, the den: 3000 K, a low ambient, one line a bay (Roman 2026-10-17: two a bay was too bright, not aesthetic) (the pools over the rig, racks and
# sled lane come with the equipment).
GYM_C = {"4000": [1.0, 0.95, 0.88], "3500": [1.0, 0.92, 0.82], "3000": [1.0, 0.85, 0.68], "2700": [1.0, 0.8, 0.6]}
# (Roman 2026-10-30: "make all the gym lights a little less surgical": each floor a step warmer, F2 4000 -> 3500, F1 3500 -> 3000,
# the den 3000 -> 2700, and wider, softer lines: the same light from a broader, dimmer opal)
SPX, SPY, SPR = -17.95, -14.85, 3.5 + 0.6
def gym_runs(y):
    """x runs of a line at y (east-west, wall to wall less 0.55), split in three, minus the spiral's opening."""
    out = []
    for xa, xb in ((-28.9, -21.6), (-21.3, -14.6), (-14.3, -7.0)):
        if abs(y - SPY) < SPR and xa < SPX + SPR and xb > SPX - SPR:
            dx = math.sqrt(max(0.0, SPR ** 2 - (y - SPY) ** 2))
            for a_, b_ in ((xa, min(xb, SPX - dx)), (max(xa, SPX + dx), xb)):
                if b_ - a_ > 1.2:
                    out.append((a_, b_))
        else:
            out.append((xa, xb))
    return out
BAYS = [-34.1, -26.4, -18.7, -11.0, -3.3, 4.4, 12.1]
# no line over a bench (2026-10-30, the glare principle: a lifter on their back looks straight up): a run that would pass within
# 0.5 m of a bench's body slides along y to the nearest clear spot (off the beams); two runs landing together merge, brighter
BENCHES = {}
for _lf in sorted((ROOT / "model" / "layouts").glob("gym_f*.json")):
    _d = _json.loads(_lf.read_text())
    for _it in _d["items"]:
        if "bench" in (_d["kinds"].get(_it["kind"], {}).get("tag") or "") and "x" in _it:
            _w, _dd = (_it["d"], _it["w"]) if _it.get("rot", 0) in (90, -90, 270) else (_it["w"], _it["d"])
            BENCHES.setdefault(_lf.stem.split("_")[1].upper(), []).append((_it["x"] - _w / 2, _it["x"] + _w / 2, _it["y"] - _dd / 2, _it["y"] + _dd / 2))
def deglare(lvl, xa, xb, y):
    bs = [b for b in BENCHES.get(lvl, []) if b[0] < xb and b[1] > xa]
    clear = lambda yy: min([max(b[2] - yy, yy - b[3]) for b in bs] or [9.0])   # the gap to the nearest bench body (< 0: over it)
    cand = [y + i * 0.05 for i in sorted(range(-30, 31), key=abs) if all(abs(y + i * 0.05 - yb_) > 0.6 for yb_ in BAYS)]
    ok = [yy for yy in cand if clear(yy) >= 0.5]
    return round(ok[0] if ok else max(cand, key=clear), 2)   # the nearest clear spot, else the one farthest from the benches
for lvl, zc, temp, wpm, y0, y1, zone in (("F2", round(-0.385 - lv["F2"], 3), "3500", 75, -34.1, 12.1, "gym-f2"),
                                         ("F1", 5.58, "3000", 60, -34.1, -11.0, "gym-f1"),
                                         ("F3", round(-5.295 - lv["F3"], 3), "2700", 30, -34.1, 12.1, "gym-f3")):
    zl = lv[lvl]
    runs = {}
    for ya, yb in zip(BAYS, BAYS[1:]):
        if ya < y0 - 0.01 or yb > y1 + 0.01:
            continue
        for y0_ in (((ya + yb) / 2 - 2.4, (ya + yb) / 2, (ya + yb) / 2 + 2.4) if lvl != "F3" else ((ya + yb) / 2,)):  # F3: one line a bay (Roman: half of them, more aesthetic)
            for xa, xb in gym_runs(y0_):
                y = deglare(lvl, xa, xb, y0_)
                k_ = next((k for k in runs if k[0] == xa and abs(k[1] - y) < 0.3), (xa, y))
                runs[k_] = (xb, runs.get(k_, (xb, 0))[1] + 1)
    for (xa, y), (xb, n_) in runs.items():
        L_ = round(xb - xa, 2)
        put("gym_line", (xa + xb) / 2, y, rot=0, zone=zone, level=lvl, z=zl, L=L_, z_ceiling=zc, temp=temp,
            light={"type": "AREA", "energy": round(wpm * L_ * (1 + 0.6 * (n_ - 1))), "size": L_, "size_y": 0.14, "offset": [0, 0, zc - 0.06],
                   "aim": [(xa + xb) / 2, y, zl - 1.0], "color": GYM_C[temp]}, note=f"linear line {temp} K between the beams")
    for ya, yb in zip(BAYS, BAYS[1:]):  # wall-washers down the west wall (mirrors, free weights, the den's grip wall), one per bay
        if ya < y0 - 0.01 or yb > y1 + 0.01:
            continue
        a_, b_ = ya + 0.6, yb - 0.6; L_ = round(b_ - a_, 2)
        put("wall_washer", -29.45 + 0.6, (a_ + b_) / 2, rot=90, zone=zone, level=lvl, z=zl, L=L_, z_ceiling=zc, temp=temp,
            light={"type": "AREA", "energy": round(wpm * 0.9 * L_), "size": 0.06, "size_y": L_, "offset": [0, 0, zc - 0.06],
                   "aim": [-29.45, (a_ + b_) / 2, zl + 1.2], "color": GYM_C[temp]}, note="wall-washer down the west wall")

# ---- the F3 partitions' own light (Roman 2026-10-30: "some areas are a little too dark on f3 ... wall lights ... on those walls"):
# round eclipse lights at 1.6 m on both faces of the tall walls (the den, the functional room), every 2.6 m, not behind tall kit;
# a light slot in the floor along the foot of the low ones, washing up the smoked oak
_F3K = _json.loads((ROOT / "model" / "layouts" / "gym_f3.json").read_text())["items"]
_tall_kit = [(it["x"], it["y"], *((it["d"], it["w"]) if it.get("rot", 0) in (90, -90, 270) else (it["w"], it["d"])), it.get("h", 0))
             for it in _F3K if "x" in it and "w" in it and it.get("h", 0) > 1.3]                  # centre + footprint in plan
for e in [e for e in m["elements"] if e.get("kind") == "partition" and e.get("level") == "F3"]:
    (ax, ay), (bx, by) = e["from"], e["to"]; L_ = math.hypot(bx - ax, by - ay); ux, uy = (bx - ax) / L_, (by - ay) / L_
    tall = e["z"][1] - e["z"][0] > 2.0; zl = lv["F3"]; o = e["size"][0] / 2 + 0.065
    for sg in (1, -1):
        nx, ny = -uy * sg, ux * sg
        mir = any(x_["id"] == f"IN-lining-{e['id']}-{'a' if sg > 0 else 'b'}-mirror" for x_ in m["elements"])
        zs_ = 2.8 if mir else 1.6        # (2026-10-31) a mirror face: the lights go up in the oak band over the glass, not on it
        if tall:
            n_ = int((L_ - 1.6) / 2.6) + 1; s0 = (L_ - 2.6 * (n_ - 1)) / 2
            for k in range(n_):
                px, py = ax + ux * (s0 + 2.6 * k) + nx * o, ay + uy * (s0 + 2.6 * k) + ny * o
                if any(abs(px - tx) < tw / 2 + 0.5 and abs(py - ty) < td / 2 + 0.5 and (not mir or th > zs_ - 0.4) for tx, ty, tw, td, th in _tall_kit):   # not behind tall kit
                    continue
                put("eclipse_sconce", px, py, rot=round(math.degrees(math.atan2(ny, nx)) - 90, 1), zone="gym-f3", level="F3", z=zl,
                    mount=zs_, light={"type": "AREA", "energy": 14, "size": 0.3, "size_y": 0.3, "offset": [0, 0.08, zs_], "aim": [px + nx, py + ny, zl + zs_ - 0.6],
                           "color": GYM_C["2700"]}, note="eclipse wall light on the zone wall")
        else:
            px, py = (ax + bx) / 2 + nx * (o + 0.05), (ay + by) / 2 + ny * (o + 0.05)
            put("floor_grazer", px, py, rot=round(math.degrees(math.atan2(uy, ux)), 1), zone="gym-f3", level="F3", z=zl, length=round(L_ - 0.2, 2),
                light={"type": "AREA", "energy": round(10 * L_), "size": round(L_ - 0.2, 2), "size_y": 0.04, "offset": [0, 0, 0.01],
                       "aim": [px - nx * 0.3, py - ny * 0.3, zl + 2.0], "color": GYM_C["2700"]}, note="floor slot washing up the low zone wall")

# ---- the spiral's ring + guards, the water stations, the wipes stations (Roman 2026-10-14: clean round the ring of the stairs, add the
# railing, the water stations, the round wipes dispenser + bin in brushed stainless; a few at scale, repositioned with the equipment)
_spe = next(e for e in m["elements"] if e["id"] == "ST3-spiral_west")
_sri, _sro = _spe["r"]; _sz0, _sz1 = _spe["z"]; _srs = _spe["risers"]; _sst = _spe["step_deg"]; _sa0 = _spe["a0"]
_rr = (_sz1 - _sz0) / _srs
_kF2 = round((lv["F2"] - _sz0) / _rr) - 1                      # the tread level with F2 (you step off there)
_gaps = []                                                    # the floor guards' openings, also in treads from the foot
for lvl, k in (("F2", _kF2), ("F1", _srs - 1)):
    _gaps.append([round(k - 10 / _sst, 2), round(min(_srs, k + 1 + 10 / _sst), 2)])
put("spiral_balustrade", *_spe["center"], zone="gym-stair", level="F3", z=_sz0, ri=_sri, ro=_sro, rise=round(_sz1 - _sz0, 3), risers=_srs,
    step_deg=_sst, a0=_sa0, gaps=_gaps, note="the spiral's guards: steel bars, oak handrail outside, steel inside; open where the floor guards open")
_R_open = next(st_["diameter"] / 2 for st_ in m["stairs"] if st_["id"] == "spiral_west")
_land = (_sa0 + _sst * _srs, _sa0 + _sst * _srs + 45.0)      # the top landing: the top tread carried on 45 deg, level with F1
put("stair_landing", *_spe["center"], zone="gym-stair", level="F1", z=lv["F1"], r_in=_sri, r_out=_R_open, a_from=round(_land[0] % 360, 2),
    a_to=round(_land[0] % 360 + 45.0, 2), h=1.1, t=0.25, note="the spiral's top landing: oak, level with the floor, glass guards on its open edges")
for lvl, k in (("F2", _kF2), ("F1", _srs - 1)):
    ga, gb = _sa0 + _sst * k - 10, (_sa0 + _sst * (k + 1) + 10) if lvl == "F2" else _land[1]   # at F1 the ring opens across the landing
    ga, gb = ga % 360, (ga % 360) + (gb - ga)
    put("ring_guard", *_spe["center"], zone="gym-stair", level=lvl, z=lv[lvl], r=next(st_["diameter"] / 2 for st_ in m["stairs"] if st_["id"] == "spiral_west"), gap_a=round(ga, 1), gap_b=round(gb, 1), h=1.1, band=0.39,
        note="the opening's edge: steel fascia band, glass guard, oak cap; open where you step on/off")
# (F2's south one stood in pod 3's door at -9.0 (Roman 2026-10-31: "a water fountain machine inside of a door"); now on the wall
# between pods 1 and 2's doors; G.check flags any water / safety point in a door's landing)
# the spiral's foot on F3 (Roman 2026-10-31: "a huge hazard to have the stairs like this ... someone could hit their head"): its first
# turn is under 2.1 m, so the space under it is a planted bed (a glass ring round it first: "the railing is clipping"; then bars
# down from the stringers: "looks like a jail prison cell ... think of a much better solution")
put("spiral_planter", *_spe["center"], zone="gym-stair", level="F3", z=_sz0, ri=_sri, ro=_sro, rise=round(_sz1 - _sz0, 3), risers=_srs,
    step_deg=_sst, a0=_sa0, head=2.1, note="under the spiral's low first turn: a raised bed, smoked oak staves 0.45 high, moss, stones, shrubs + grass-like clumps")
# the stair F3 -> F4's open edges on F3 (the spine wall between its flights: tools/interior.py; redone 2026-11-06, tools/structure_stage.py
# N34): across the lower flight's well at the top, and down both long sides to the north wall's slats (you step on from the south)
# (pass 2: the spiral ring's family, not a plain glass fence: steel fascia + shoe, glass, an oak cap rail meeting the spine's oak cap)
for x, y, rot, L, pe in ((-23.785, 6.3, 180, 1.33, 0), (-24.45, 9.02, 90, 5.44, 0), (-21.45, 9.02, -90, 5.44, 1)):
    put("edge_guard", x, y, rot=rot, zone="gym-f3", level="F3", z=lv["F3"], L=L, h=1.1, band=0.39, post_end=pe,
        note="the stair to F4: the opening's edge (steel fascia, glass in a steel shoe, oak cap)")
put("floor_strip", -22.115, 6.3 + 0.015, zone="gym-f3", level="F3", z=lv["F3"], length=1.33, w=0.03, style="plain",
    note="the top step's edge in the rubber floor: a flush blackened-steel line")
# its sign: a brass pictogram on the spine's end at the top (the pool + sauna, down), seen as you walk up to it
put("pictogram", -22.95, 6.3 - 0.02, rot=180, zone="gym-f3", level="F3", z=lv["F3"], figure="pool", size=0.3, mount=0.72, note="the pool + sauna, down the stair")
# its light (Roman 2026-11-06 on the renders: "on f3 it seems dark too"): the den stays dark, the stair gets its own warm pool. A grazer
# down the north wall's oak slats over the opening (from across the den it reads as a lit wall: the way down is there) and a spot
# down each flight from the F2 soffit, 10 m over the F4 vestibule
_zs3 = -5.26 - lv["F3"]                                                                    # the F2 slab's soffit over F3
put("light_only", -22.95, 11.35, zone="gym-f3", level="F3", z=lv["F3"], note="grazer on the oak slats over the stair",
    light={"type": "AREA", "energy": 160, "size": 2.9, "size_y": 0.06, "offset": [0, 0, round(_zs3 - 0.05, 2)], "aim": [-22.95, 11.8, lv["F3"] - 1.0], "color": [1.0, 0.76, 0.5]})
for x_, y_, ay in ((-23.78, 8.0, 8.6), (-22.12, 8.6, 9.2)):
    put("light_only", x_, y_, zone="gym-f3", level="F3", z=lv["F3"], note="spot down the flight",
        light={"type": "SPOT", "energy": 220, "spot_deg": 38, "blend": 0.7, "radius": 0.04, "offset": [0, 0, round(_zs3 - 0.05, 2)],
               "aim": [x_, ay, lv["F4"] + 1.4], "color": [1.0, 0.78, 0.55]})
for lvl, x, wall in (("F2", -24.0, "N"), ("F2", -17.15, "S"), ("F3", -11.0, "N"), ("F3", -26.0, "S")):
    y, rot = (12.1 - 0.25 - 0.065, 180) if wall == "N" else (-34.1 + 0.25 + 0.065, 0)
    put("tap_station", x, y, rot=rot, zone=f"gym-{lvl.lower()}", level=lvl, z=lv[lvl], note="water station: chilled tap (bring your own bottle)")
# the wipes stations come from the equipment layouts (model/layouts/gym_f*.json, tools/gym_layout.py: Roman 2026-10-26, three times
# as many, every piece within 5 m of one, up against things)
for _lf in sorted((ROOT / "model" / "layouts").glob("gym_f*.json")):
    _ld = _json.loads(_lf.read_text())
    for _it in _ld["items"]:
        if _it["kind"] == "wipe_station":
            lvl = _ld["level"]
            put("wipe_station", _it["x"], _it["y"], rot=_it.get("rot", 0), zone=f"gym-{lvl.lower()}", level=lvl, z=lv[lvl],
                note="wipes + spray + bin (from the equipment layout)")

# ---- the gym floors' doors + baseline fixtures (Roman 2026-10-14: proper doors where needed and the other fixtures, every area):
# flush doors faced to their wall (mirror on the mirror walls, oak / smoked oak on the slat walls) with push bars on the exits,
# framed glass for the pods + the altitude airlock, the lift doors, exit signs over every exit, a safety point (AED, extinguisher,
# first aid) a floor, sprinklers + smoke detectors between the beams
XW, YS, YN = -29.45 + 0.25 + 0.025, -34.1 + 0.25 + 0.025, 12.1 - 0.25 - 0.025
# the gym WCs' doors in the gym wall (the rooms: 'the gym WCs' below), their pictograms beside them, the water station between them
WC_DOORS = ((-23.25, 1.0, False, "the women's WC"), (-20.4, 1.0, False, "the men's WC"))
def wc_signs(pz):
    for y, figs in ((-22.5, ("woman", "accessible")), (-21.15, ("man", "accessible"))):
        for k_, fig in enumerate(figs):
            pz("pictogram", XW - 0.015, y, rot=-90, figure=fig, size=0.17, mount=1.85 - k_ * 0.21, note=f"gym WC: {fig}")
    pz("tap_station", XW - 0.01, -21.825, rot=-90, note="water station between the WC doors: chilled tap (bring your own bottle)")
for lvl, slat in (("F2", "oak"), ("F3", "smoked")):
    z_ = lv[lvl]; zn_ = f"gym-{lvl.lower()}"
    for y, w, ex, note in ((-12.9, 1.2, True, "core W1 stair (exit)"), (-25.95, 1.2, True, "core W2 stair (exit)")) + WC_DOORS:
        put("core_door", XW, y, rot=-90, zone=zn_, level=lvl, z=z_, width=w, height=2.3, finish="mirror", exit_=ex, note=f"{note}: mirror-clad in the mirror wall")
        if ex:
            put("exit_sign", XW - 0.02, y, rot=-90, zone=zn_, level=lvl, z=z_, mount=2.55, note=f"nødutgang: {note}")
    wc_signs(lambda *a, **k: put(*a, zone=zn_, level=lvl, z=z_, **k))
    put("core_door", -9.05, YN, rot=180, zone=zn_, level=lvl, z=z_, width=1.2, height=2.3, finish=slat, exit_=True, note="core W3, the north exit stair")
    put("exit_sign", -9.05, YN + 0.02, rot=180, zone=zn_, level=lvl, z=z_, mount=2.55, note="nødutgang: core W3")
    put("safety_point", XW - 0.01, -16.2, rot=-90, zone=zn_, level=lvl, z=z_, note="AED, extinguisher, first aid")
put("core_door", -26.35, YS, rot=0, zone="gym-f2", level="F2", z=lv["F2"], width=1.2, height=2.3, finish="oak", note="the posing room")
for x in (-19.85, -14.45, -9.05):
    put("glass_door", x, YS, rot=0, zone="gym-f2", level="F2", z=lv["F2"], width=1.2, height=2.3, privacy=True, note="a private training pod (switchable privacy glass)")
# (third walk, 2026-11-01: "a little tablet that's embedded in the wall that shows when they're reserved ... reserve them on that screen
# too", the posing room as well): a booking screen east of each door, on the gym side
for x, room, state in ((-26.35, "POSING ROOM", "free"), (-19.85, "POD 1", "busy"), (-14.45, "POD 2", "free"), (-9.05, "POD 3", "free")):
    put("booking_panel", x + 0.6 + 0.3, YS - 0.025, rot=0, zone="gym-f2", level="F2", z=lv["F2"], room=room, state=state, mount=1.4,
        note=f"{room.lower()}: booking screen (now / the day's slots, book on it with the member card)")
put("glass_door", -22.45, YS, rot=0, zone="gym-f3", level="F3", z=lv["F3"], width=2.0, height=2.3, note="the altitude room's airlock")
XF1 = -28.85 + 0.125 + 0.025
for y, w, ex, note in ((-12.9, 1.2, True, "core W1 stair (exit)"), (-25.95, 1.2, True, "core W2 stair (exit)")):
    put("core_door", XF1, y, rot=-90, zone="gym-f1", level="F1", z=lv["F1"], width=w, height=2.3, finish="oak", exit_=ex, note=note)
    put("exit_sign", XF1 - 0.02, y, rot=-90, zone="gym-f1", level="F1", z=lv["F1"], mount=2.55, note=f"nødutgang: {note}")
put("safety_point", XF1 - 0.01, -29.6, rot=-90, zone="gym-f1", level="F1", z=lv["F1"], note="AED, extinguisher, first aid")
for lvl, zc in (("F1", 5.58), ("F2", round(-0.385 - lv["F2"], 3)), ("F3", round(-5.295 - lv["F3"], 3))):
    yb0, yb1 = (-34.1, -11.0) if lvl == "F1" else (-34.1, 12.1)
    k_ = 0
    for ya, yb in zip(BAYS, BAYS[1:]):
        if ya < yb0 - 0.01 or yb > yb1 + 0.01:
            continue
        for y in ((ya + yb) / 2 - 1.2, (ya + yb) / 2 + 1.2):           # between the light lines, clear of the beams
            for x in [-27.6 + i * 3.1 for i in range(7)]:
                if math.hypot(x - SPX, y - SPY) < SPR + 0.3:
                    continue
                put("ceiling_services", round(x, 2), round(y, 2), zone="services", level=lvl, z=lv[lvl], device="smoke" if k_ % 4 == 0 else "sprinkler",
                    z_local=round(zc - 0.12, 3), ceiling=zc)
                k_ += 1

# ---- Bekken i hulen, the den's river (VISION; construction/furniture.py den_stream + DEN): the piece is built in the den's own
# coordinates; its light: a warm line in the coping's lip across the pool (in the piece), a concealed grazer in each bay of the
# soffit washing down the wet rock face (in runs), a soft spot on the outfall slit
put("den_stream", 0.0, 0.0, zone="gym-f3", level="F3", z=lv["F3"], note="the den's river: the rock base under the glass, the slit its whole length, the slow fall, the pool, the outfall slit")
for ya in range(-33, 12, 4):
    yb = min(ya + 4, 12.0)
    put("light_only", -7.25, (ya + yb) / 2, zone="gym-f3", level="F3", z=lv["F3"], note="the grazer on the wet rock",
        light={"type": "AREA", "energy": 30, "size": 0.04, "size_y": round(yb - ya, 2), "offset": [0, 0, 4.1], "aim": [-6.9, (ya + yb) / 2, lv["F3"] + 0.35],
               "color": [1.0, 0.8, 0.55]})
put("light_only", -7.8, -32.6, zone="gym-f3", level="F3", z=lv["F3"], note="a soft spot on the outfall slit",
    light={"type": "SPOT", "energy": 45, "spot_deg": 40, "blend": 1.0, "radius": 0.05, "offset": [0, 0, 4.2], "aim": [-7.3, -32.95, lv["F3"]],
           "color": [1.0, 0.82, 0.6]})

# ---- Kulpen, the outdoor sauna (stage 6; VISION "Kulpen", Roman 2026-10-14): placed from model/layouts/sauna.json; the shell is
# construction/sauna.py. phase 6: built only from stage 6 on.
KU = _json.loads((ROOT / "model" / "layouts" / "sauna.json").read_text())
KFL, KDECK = KU["levels"]["floor"], KU["levels"]["deck"]
FIRE = [1.0, 0.5, 0.2]
def putk(kind, x, y, rot=0.0, z=None, **kw):
    put(kind, x, y, rot=rot, zone="sauna", level="KULPEN", z=KFL if z is None else z, phase=6, **kw)
def KUs(kind):
    return [i for i in KU["items"] if i["kind"] == kind]
def _w(x, y, rot, u, v):  # a piece's local (u, v) in the world
    r = math.radians(rot); return [round(x + u * math.cos(r) - v * math.sin(r), 3), round(y + u * math.sin(r) + v * math.cos(r), 3)]
for it in KUs("bench_upper") + KUs("bench_lower"):
    up = it["kind"] == "bench_upper"; seat = 1.0 if up else 0.55
    ax, ay = _w(it["x"], it["y"], it["rot"], 0, it["d"] / 2 - 0.1)
    putk("sauna_tier", it["x"], it["y"], rot=it["rot"], L=it["w"], d=it["d"], seat=seat, back=up, note="thermo-aspen tier, " + ("upper (the hot one)" if up else "lower"),
         light={"type": "AREA", "energy": round(0.8 * it["w"], 1), "size": round(it["w"] - 0.1, 2), "size_y": 0.03, "offset": [0, it["d"] / 2 - 0.08, seat - 0.11],
                "aim": [ax, ay, KFL - 1.0], "color": ZEN})
for it in KUs("heater"):
    putk("sauna_heater", it["x"], it["y"], rot=it["rot"], note="soapstone mass heater, hybrid (wood from the changing room + electric)",
         light={"type": "POINT", "energy": 18, "radius": 0.1, "offset": [0, 0.55, 0.55], "color": FIRE})
    putk("light_only", it["x"], it["y"] - 1.25, note="the firebox glow in the changing room", light={"type": "POINT", "energy": 10, "radius": 0.08, "offset": [0, 0, 0.5], "color": FIRE})
for it in KUs("water_bucket"):
    putk("sauna_bucket", it["x"], it["y"], note="löyly bucket + ladle")
for it in KUs("duckboard"):
    putk("duckboard", it["x"], it["y"], w=round(it["w"], 2), d=round(it["d"], 2), note="oak duckboards in the hot room")
for it in KUs("kindling"):
    putk("kindling_basket", it["x"], it["y"], note="kindling by the firebox")
for it in KUs("bench"):
    putk("bench", it["x"], it["y"], rot=it["rot"], length=it["w"], note="changing-room bench")
for it in KUs("peg_rail"):
    putk("peg_rail", -25.25 + 0.016, it["y"], rot=-90, L=it["w"], note="pegs over the bench")
for it in KUs("towels"):
    putk("towel_shelf", it["x"], 93.65 + 0.016, rot=0, length=it["w"], note="fresh towels")
for it in KUs("tap_station"):
    putk("tap_station", it["x"], 93.65 + 0.016, rot=0, note="water after the heat")
for it in KUs("firewood"):
    putk("firewood_stack", -25.25 + 0.1, it["y"], rot=-90, L=round(it["w"], 2), h=1.8, d=0.42, note="birch under the porch eave")
for it in KUs("sandals"):
    putk("robe_wall", it["x"], 93.4 - 0.022, rot=180, length=it["w"], note="robes + sandals on the porch")
for it in KUs("porch_bench"):
    putk("split_log_bench", it["x"], it["y"], rot=180, L=it["w"], note="split-log bench on the porch")
putk("porch_lantern", -23.45, 93.4 - 0.022, rot=180, z=KFL, note="porch lantern",
     light={"type": "POINT", "energy": 14, "radius": 0.05, "offset": [0, 0.16, 1.92], "color": ZEN})
putk("plank_door", -24.15, 93.45, rot=180, width=0.9, height=2.05, note="the front door")
putk("deck_door", -20.58, 94.75, rot=-90, width=0.9, height=2.05, note="out to the deck")
putk("sauna_glass_door", -21.375, 96.125, rot=180, width=0.75, height=1.9, note="the hot-room door, opens out")
putk("sauna_gauges", -20.75 + 0.016, 96.4, rot=90, note="thermometer, hygrometer, sand timer")
for x in (-23.6, -21.9):
    putk("cell_light", x, 94.85, z_ceiling=2.4, light={"type": "SPOT", "energy": 10, "spot_deg": 60, "blend": 1.0, "radius": 0.05, "offset": [0, 0, 2.35],
         "aim": [x, 94.85, KFL - 1.0], "color": WARM}, note="changing-room downlight")
for it in KUs("badestamp"):
    putk("badestamp", it["x"], it["y"], z=KDECK, d=it["w"], h=1.0, note="badestamp: wood-fired hot tub, hybrid")
    t = math.radians(25); rr = it["w"] / 2 + 0.55
    sx, sy = it["x"] + rr * math.cos(t), it["y"] + rr * math.sin(t)
    putk("stamp_stove", sx, sy, rot=round(math.degrees(t) + 90, 1), z=KDECK, note="the tub's stove",
         light={"type": "POINT", "energy": 8, "radius": 0.05, "offset": [0.4, 0, 0.45], "color": FIRE})
for it in KUs("stamp_steps"):
    putk("stamp_steps", it["x"], it["y"], rot=it["rot"], z=KDECK, w=it["w"], note="steps up to the tub")
for it in KUs("tip_bucket"):
    putk("tip_bucket", it["x"], it["y"], rot=it["rot"], z=KDECK, note="tipping bucket, cold pool water")

# ---- the glass lifts (Roman 2026-10-17: natural stone columns with glass lifts; only the lifts there are: core W1 in the gym's west
# wall, the two express lifts from the locker rooms to the pool lobby, core E from the garage to reception). Each shaft is one piece
# (construction/furniture.py glass_lift) in its own frame: +y = the room (east), y = 0 the glass plane, z from the lowest stop;
# a stop = (z, glass height, reveal, stone lintel over the glass[, how proud the stone stands of the wall, 0.14][, 'frame']). Reception
# is just the door in a slim steel outline, no stone (Roman: not that grand; no big blocks, a clean minimal edge round the entrance).
# The express lifts stay solid where they pass the gym floors (robes, privacy): glass only where they stop.
LIFT_WARM = [1.0, 0.86, 0.7]
for nm, ox, oy, lvl, z0, shaft, front, stops, top, cab, zone in (
        ("W1", -29.66, -10.8, "F4", lv["F4"], (-1.1, 1.1, -2.24), (-1.1, 1.1),
         ((0.0, 3.0, 0.46, 0.5), (lv["F3"] - lv["F4"], -6.11 - lv["F3"], 0.5, 0.815), (lv["F2"] - lv["F4"], -1.2 - lv["F2"], 0.5, 0.815),
          (lv["F1"] - lv["F4"], 4.34, 0.94, 1.24)),
         5.6 - lv["F4"], lv["F3"] - lv["F4"], "gym-f3"),
        ("men", -29.66, -2.9, "F4", lv["F4"], (-1.075, 1.075, -1.465), (-1.075, 1.075), ((0.0, 3.0, 0.46, 0.5), (lv["F1"] - lv["F4"], 3.18, 0.94, 0.0)),
         6.2 - lv["F4"], lv["F1"] - lv["F4"], "lockers"),
        ("women", -29.66, 5.9, "F4", lv["F4"], (-1.075, 1.075, -1.465), (-1.075, 1.075), ((0.0, 3.0, 0.46, 0.5), (lv["F1"] - lv["F4"], 3.18, 0.94, 0.0)),
         6.2 - lv["F4"], 0.0, "lockers"),
        ("E", 23.9, 14.6325, "E2", lv["E2"], (-1.4425, 1.0325, -2.975), (-0.85, 0.85), ((0.0, 3.0, 0.225, 0.5), (lv["E1"] - lv["E2"], 2.4, 0.29, 0.0, 0.0, "frame")),
         5.6 - lv["E2"], lv["E1"] - lv["E2"], "reception")):
    put("glass_lift", ox, oy, rot=-90, zone=zone, level=lvl, z=z0, shaft=list(shaft), front=list(front), stops=[list(s_) for s_ in stops],
        pit=-1.2, top=round(top, 3), cab=round(cab, 3), name=f"lift_{nm}", note=f"glass lift {nm}: split granite shaft + columns, glass cab")
    xb = ox + shaft[2]                                                       # the shaft's back wall (world x)
    for zs, h, rv, *_ in stops:                                               # each stop: the stone back wall grazed from the front head
        put("light_only", ox - 0.15, oy, zone=zone, level=lvl, z=z0 + zs,
            light={"type": "AREA", "energy": 160, "size": round(front[1] - front[0] - 0.5, 2), "size_y": 0.05, "offset": [0, 0, round(min(h, 3.4) - 0.1, 3)],
                   "aim": [round(xb + 0.1, 3), oy, round(z0 + zs + 0.3, 3)], "color": LIFT_WARM}, note=f"lift {nm}: grazes the shaft's stone")
    put("light_only", ox + (shaft[2] + 0.0) / 2, oy, zone=zone, level=lvl, z=z0 + cab,
        light={"type": "AREA", "energy": 60, "size": 0.9, "size_y": 0.7, "offset": [0, 0, 2.3], "aim": [ox + shaft[2] / 2, oy, z0 + cab - 1.0],
               "color": [1.0, 0.93, 0.84]}, note=f"lift {nm}: the cab's opal ceiling")

# ---- F4, the pool hall (Roman 2026-10-17: blueish dark tile + stone, black stone, white only as accent, no marble; bright but moody).
# The shell is tools/interior.py ("F4, the pool hall"). Light: the pool lit from underwater (it carries the room), one dim warm line
# per bay between the beams, wall-washers on the ink tile (nothing aimed at the river glass: at night the river stays black).
F4 = lv["F4"]; ZC4 = round(by_id["S-F3-west"]["z"][0] - 0.035 - F4, 3)
_RW = by_id["W-west-C"]
put("lap_pool", 0.0, 0.0, zone="pool", level="F4", z=F4, note="the 25 m lap pool: ink mosaic basin, black stone coping, white stone accents")
put("river_volume", 0.0, 0.0, zone="pool", level="F4", z=F4, note="the river outside the windows: its body of water (murk, fall-off)",
    lamps=[round((a + b) / 2, 2) for a, b in zip(BAYS, BAYS[1:])], lamp_z=-0.85)
for ya, yb in zip(BAYS, BAYS[1:]):  # low lights on the riverbed at the wall's foot (Roman: only the bottom lit; at night nearly pitch black)
    put("light_only", -6.0, (ya + yb) / 2, zone="pool", level="F4", z=F4,
        light={"type": "SPOT", "energy": 25, "spot_deg": 110, "blend": 0.9, "radius": 0.05, "offset": [0, 0, -0.72],
               "aim": [-3.0, (ya + yb) / 2, F4 - 1.2], "color": [0.85, 0.95, 1.0]}, note="riverbed light, aimed down across the bed")
put("river_wall_f4", 0.0, 0.0, zone="pool", level="F4", z=F4, top=ZC4, note="the river wall: near-black stone round the underwater windows",
    pilasters=[e["at"][1] for e in m["elements"] if e["type"] == "column" and e["id"].startswith("C-C") and e["id"].endswith("-F4")],
    windows=[[round(_RW["from"][1] + o_["s"][0], 3), round(_RW["from"][1] + o_["s"][1], 3), round(o_["z"][0] - F4, 3), round(o_["z"][1] - F4, 3)]
             for o_ in _RW["openings"] if o_["type"] == "underwater"])
for yy in [-25.9 + 3.0 * k for k in range(8)]:                                     # underwater lights along the west wall, aimed across
    put("light_only", -16.1, float(yy), zone="pool", level="F4", z=F4,
        light={"type": "AREA", "energy": 35, "size": 0.3, "size_y": 0.1, "offset": [0, 0, -0.6], "aim": [-7.0, float(yy), F4 - 1.2],
               "color": [0.8, 0.93, 1.0]}, note="underwater light")
for ya, yb in zip(BAYS, BAYS[1:]):
    y = (ya + yb) / 2
    for xa, xb in ((-28.9, -16.95), (-16.2, -7.2)):
        if xa < -24.45 + 0.1 and 4.4 < y:                                    # (the thermal suite has its own light, later)
            continue
        if 4.4 < y and xa > -16.5:
            continue
        if y < -18.7 and xa < -24.45:                                       # the recovery lounge has its own light; the plant room none
            continue
        L_ = round(xb - xa, 2)
        put("gym_line", (xa + xb) / 2, y, rot=0, zone="pool", level="F4", z=F4, L=L_, z_ceiling=ZC4, temp="3000",
            light={"type": "AREA", "energy": round(14 * L_), "size": L_, "size_y": 0.06, "offset": [0, 0, ZC4 - 0.06],
                   "aim": [(xa + xb) / 2, y, F4 - 1.0], "color": GYM_C["3000"]}, note="linear line 3000 K between the beams, dimmed (the pool hall)")
    a_, b_ = ya + 0.6, yb - 0.6; L_ = round(b_ - a_, 2)
    put("wall_washer", -29.45 + 0.6, (a_ + b_) / 2, rot=90, zone="pool", level="F4", z=F4, L=L_, z_ceiling=ZC4, temp="3000",
        light={"type": "AREA", "energy": round((6 if yb <= -18.7 else 16) * L_), "size": 0.06, "size_y": L_, "offset": [0, 0, ZC4 - 0.06],
               "aim": [-29.45, (a_ + b_) / 2, F4 + 1.2], "color": GYM_C["3000"]}, note="wall-washer on the ink tile")

# ---- F4, the rooms (Roman 2026-10-17: "lets keep going ... finishing off F4"). The shell finishes are tools/interior.py ("F4, the
# rooms off the pool hall"). Light stays the pool hall's: warm 3000 K, dim, low pools; the sauna's aspen glows through its bronze glass.
def p4(kind, x, y, rot=0.0, zone="pool", **kw):
    put(kind, x, y, rot=rot, zone=zone, level="F4", z=F4, **kw)


def l4(x, y, energy, size, size_y, z, aim_z=0.0, color=(1.0, 0.85, 0.68), zone="pool", note="", aim=None):
    p4("light_only", x, y, zone=zone, light={"type": "AREA", "energy": energy, "size": size, "size_y": size_y, "offset": [0, 0, z],
                                              "aim": aim or [x, y, F4 + aim_z], "color": list(color)}, note=note)


TL = 0.02                                                                                  # the tile lining's depth
# the doors: the stair cores + the WC annex (blackened steel in the ink tile), the thermal suite (glass), breathwork, the pool store
for y, w, ex, note in ((-12.9, 1.2, True, "core W1 stair (exit)"), (-25.95, 1.2, True, "core W2 stair (exit)")) + WC_DOORS:
    p4("core_door", XW, y, rot=-90, width=w, height=2.3, finish="steel", exit_=ex, note=note)
    if ex:
        p4("exit_sign", XW - 0.02, y, rot=-90, mount=2.55, note=f"nødutgang: {note}")
wc_signs(p4)
p4("core_door", -9.05, YN, rot=180, zone="thermal", width=1.2, height=2.3, finish="steel", exit_=True, note="core W3, the north exit stair (from the thermal suite)")
p4("exit_sign", -9.05, YN + 0.02, rot=180, zone="thermal", mount=2.55, note="nødutgang: core W3")
p4("glass_door", -11.45, 4.4, rot=0, zone="thermal", width=1.0, height=2.1, note="the thermal suite, from the pool deck")
p4("glass_door", -19.9, 4.4, rot=0, zone="thermal", width=1.0, height=2.1, note="the thermal suite, from the west deck (a few steps from the pool lobby)")
p4("core_door", -26.25, YS, rot=0, zone="breathwork", width=1.0, height=2.3, finish="smoked", note="the breathwork room (off the recovery lounge)")
p4("core_door", -12.45, YS, rot=0, width=1.2, height=2.3, finish="steel", note="the pool store")
p4("core_door", -16.45, -31.1, rot=-90, width=1.0, height=2.1, finish="steel", note="the plant room (staff, off the south deck)")
p4("safety_point", XW - 0.01, -16.2, rot=-90, note="AED, extinguisher, first aid, pool rescue")

# -- the pool lobby: out of the express lifts in your robe, a towel, the deck
XL = -29.45 + 0.25 + TL                                                                    # the west wall's tile face (wall A is 0.5 thick on its line)
p4("towel_shelf", XL, 8.9, rot=-90, zone="lobby", length=1.6, note="fresh towels")
p4("towel_warmer", XL, 10.7, rot=-90, zone="lobby", length=1.2, note="warm towels")
p4("robe_wall", -24.525 - TL, 9.0, rot=90, zone="lobby", length=4.2, note="robe hooks, fresh robes rolled, sandals")
p4("stone_bench", XL + 0.21, 0.4, rot=-90, zone="lobby", length=2.2, note="sit, sandals off")
p4("tap_station", XL, 3.0, rot=-90, zone="lobby", note="water")
p4("towel_bin", XL + 0.25, 4.0, rot=-90, zone="lobby", note="used towels")
p4("gym_line", -26.75, 8.25, rot=0, zone="lobby", L=4.3, z_ceiling=ZC4, temp="3000",
   light={"type": "AREA", "energy": 60, "size": 4.3, "size_y": 0.06, "offset": [0, 0, ZC4 - 0.06], "aim": [-26.75, 8.25, F4 - 1.0], "color": GYM_C["3000"]},
   note="linear line 3000 K (the pool lobby)")

for x, y, kind, h, r in ((-28.7, 11.3, "strelitzia", 2.2, 0.34), (-25.2, -3.9, "strelitzia", 2.0, 0.32), (-28.9, -6.0, "sansevieria", 1.1, 0.24)):
    p4("plant_pot", x, y, zone="lobby", species=kind, h=h, r=r, note="greenery (under the warm lines)")
for y in (0.4, 2.2):                                                                         # round wall lights on the lobby's ink tile
    p4("eclipse_sconce", XL, y, rot=-90, zone="lobby", note="eclipse wall light",
       light={"type": "AREA", "energy": 8, "size": 0.3, "size_y": 0.3, "offset": [0, 0.08, 1.6], "aim": [XL + 1.0, y, F4 + 1.6], "color": [1.0, 0.76, 0.5]})
for y in (-17.6, -6.4):                                                                    # and along the deck's west wall
    p4("eclipse_sconce", XL, y, rot=-90, zone="deck", note="eclipse wall light",
       light={"type": "AREA", "energy": 8, "size": 0.3, "size_y": 0.3, "offset": [0, 0.08, 1.6], "aim": [XL + 1.0, y, F4 + 1.6], "color": [1.0, 0.76, 0.5]})
# -- the west deck: loungers in pairs facing the pool, a little table between each pair
for c in (-16.2, -12.6, -9.0, -5.4, -1.8, 1.8):
    for dy in (-0.6, 0.6):
        p4("pool_lounger", -18.95, c + dy, rot=-90, zone="deck", note="pool lounger")
    p4("deck_table", -18.3, c, zone="deck", d=0.42, h=0.4, note="a little granite table between the loungers")
for y in (-17.6, 3.6):
    p4("towel_bin", -21.6, y, rot=-90, zone="deck", note="used towels")
for c in (-14.4, -7.2, 0.0):                                                               # tall planters between the lounger pairs
    p4("plant_pot", -20.9, c, zone="deck", species="strelitzia", h=2.1, r=0.32, note="bird of paradise between the loungers")

# -- the recovery lounge (Roman 2026-10-17: look up real references; after Remedy Place LA's lounge beds): five bays along the
# plant room wall between charcoal velvet curtains, a velvet daybed in each with the compression boots on it, a reading light, a low
# opal globe; plaster walls + smoked oak (tools/interior.py). No ceiling lines over it: the globes, the beds' glow, a soft wash.
XR = -24.535 - 0.015
for k, y in enumerate((-20.6, -23.0, -25.4, -27.8, -30.2)):
    p4("recovery_bay", XR, y, rot=90, zone="recovery", w=2.4, d=2.5, ceiling=ZC4, end=(k == 4), note="recovery bay: velvet daybed, curtains, boots, reading light, globe")
    p4("light_only", XR - 0.47, y + 0.82, zone="recovery", light={"type": "POINT", "energy": 9, "radius": 0.12, "offset": [0, 0, 1.5], "color": [1.0, 0.78, 0.55]},
       note="the bay's opal globe")
    p4("light_only", XR - 0.34, y + 0.45, zone="recovery", light={"type": "SPOT", "energy": 6, "spot_deg": 70, "blend": 0.8, "radius": 0.02, "offset": [0, 0, 1.28],
       "aim": [XR - 0.6, y, F4 + 0.45], "color": [1.0, 0.8, 0.58]}, note="the bay's reading light")
p4("tap_station", XL, -24.4, rot=-90, zone="recovery", note="water")
p4("plant_pot", -28.6, -32.6, zone="recovery", species="strelitzia", h=1.9, r=0.3, note="bird of paradise")
p4("plant_pot", -25.2, -32.9, zone="recovery", species="sansevieria", h=1.0, r=0.2, note="sansevieria")
p4("towel_bin", -28.9, -19.6, rot=-90, zone="recovery", note="used towels")
p4("blanket_basket", -28.85, -20.3, zone="recovery", note="wool blankets")

# -- the thermal suite: sauna (west), steam room beside it, the rinse showers on the north wall, the cold + hot plunges on the river
# window (2026-11-06: the stair moved west out of the suite; the sauna took the old stair box's corner, the two cabins share a wall)
XS0, XS1, YT = -21.375 + TL, -18.525 - TL, 11.85 - TL                                     # the sauna's corner (tile faces)
SW, SY = round(XS1 - XS0, 3), 7.4
p4("sauna_cabin", (XS0 + XS1) / 2, SY, rot=180, zone="thermal", w=SW, d=round(YT - SY, 3), h=2.3, door=-0.65, note="the sauna: thermo-aspen, bronze glass front")
for seat, y, back in ((1.0, YT - 0.3, True), (0.5, YT - 0.9, False)):
    p4("sauna_tier", (XS0 + XS1) / 2, y, rot=180, zone="thermal", L=round(SW - 0.04, 3), d=0.6, seat=seat, back=back, note="sauna tier")
p4("sauna_heater_el", XS1 - 0.55, SY + 0.7, rot=0, zone="thermal", note="electric sauna heater, soapstone")
p4("sauna_bucket", XS0 + 0.4, YT - 1.6, zone="thermal", note="löyly bucket + ladle")
p4("sauna_gauges", XS1, SY + 1.8, rot=90, zone="thermal", note="thermometer, hygrometer, sand timer")
l4((XS0 + XS1) / 2, YT - 0.25, 30, 2.4, 0.15, 2.2, aim_z=0.8, color=(1.0, 0.68, 0.42), zone="thermal", note="sauna: warm light behind the backrest")
p4("stone_bench", -17.6, 4.495 + 0.21, zone="thermal", length=1.6, note="rest")
p4("peg_rail", -21.375 + TL, 5.6, rot=-90, zone="thermal", L=1.2, note="robe hooks by the sauna")
p4("rinse_shower", -13.9, YT, rot=180, zone="thermal", n=3, pitch=0.95, note="rinse showers (before the sauna)")
p4("tap_station", -15.6, 4.495, zone="thermal", note="water")
ST0, ST1, STY = -18.375 + TL, -15.4, 8.0
p4("steam_room", (ST0 + ST1) / 2, STY, rot=180, zone="thermal", w=round(ST1 - ST0, 3), d=round(YT - STY, 3), h=2.5, door=-0.95, note="the steam room: ink mosaic, clear glass front")
p4("rinse_shower", -13.9, 4.495, zone="thermal", n=2, pitch=1.1, note="rinse showers (after the steam, before the plunge)")
XP = (-9.9 + (-6.65 - 0.065)) / 2; DP = round(-6.65 - 0.065 - (-9.9), 3)                 # the plunges: to the river wall's tile face
p4("plunge", XP, (4.6 + 7.15) / 2, rot=90, zone="thermal", w=2.55, d=DP, hot=False, note="cold plunge (6 °C), on the river window")
p4("plunge", XP, (7.25 + 9.8) / 2, rot=90, zone="thermal", w=2.55, d=DP, hot=True, note="hot plunge (40 °C), on the river window")
for x, y, L_, rot_ in ((-18.45, 5.6, 5.4, 0), (-11.15, 8.0, 6.0, 90), (-8.3, 7.2, 4.6, 90)):
    p4("gym_line", x, y, rot=rot_, zone="thermal", L=L_, z_ceiling=ZC4, temp="3000",
       light={"type": "AREA", "energy": round(10 * L_), "size": L_ if rot_ == 0 else 0.06, "size_y": 0.06 if rot_ == 0 else L_, "offset": [0, 0, ZC4 - 0.06],
              "aim": [x, y, F4 - 1.0], "color": GYM_C["3000"]}, note="linear line 3000 K, dim (the thermal suite)")
for x0_, x1_ in ((-15.3, -12.5), (-9.9, -6.8)):                                           # warm grazers on the black tile north wall
    L_ = round(x1_ - x0_, 2)
    p4("wall_washer", (x0_ + x1_) / 2, YT - 0.6, rot=0, zone="thermal", L=L_, z_ceiling=ZC4, temp="3000",
       light={"type": "AREA", "energy": round(10 * L_), "size": L_, "size_y": 0.06, "offset": [0, 0, ZC4 - 0.06], "aim": [(x0_ + x1_) / 2, YT, F4 + 1.2], "color": GYM_C["3000"]},
       note="wall-washer on the black tile")
for x0_, x1_ in ((-21.2, -16.6), (-15.3, -12.2), (-10.7, -6.8)):                          # and on the south wall
    L_ = round(x1_ - x0_, 2)
    p4("wall_washer", (x0_ + x1_) / 2, 4.495 + 0.6, rot=180, zone="thermal", L=L_, z_ceiling=ZC4, temp="3000",
       light={"type": "AREA", "energy": round(24 * L_), "size": L_, "size_y": 0.06, "offset": [0, 0, ZC4 - 0.06], "aim": [(x0_ + x1_) / 2, 4.495, F4 + 1.2], "color": GYM_C["3000"]},
       note="wall-washer on the black tile")
l4((ST0 + ST1) / 2, (STY + YT) / 2, 18, 1.6, 1.6, 2.38, color=(1.0, 0.8, 0.55), zone="thermal", note="steam room: a soft warm glow under the ceiling")

# -- the stair from F3 (redone 2026-11-06, Roman: "redesign it so it is an actual stair case"; tools/structure_stage.py N34): you come
# down from the den in your shoes and land in a small vestibule open onto the pool lobby: a bench to sit on, the cubbies tucked under
# the upper flight; barefoot from there (F4 is a robe + bare-feet floor). Oak handrails on both sides of both flights + the landing.
NS_R, NS_N, NS_MID = 0.176, 6.3, round(F4 + 2.81, 2)                                       # one riser, the flights' foot line, the half landing
p4("pictogram", -24.45 - 0.075 - TL, 6.45, rot=90, zone="lobby", figure="gym_up", size=0.3, mount=1.62, note="the gym, up the stair")
p4("stone_bench", -22.3, 4.495 + 0.21, zone="stair", length=1.6, note="sit, shoes off: barefoot from here into the pool lobby")
# (pass 4: the shoe line made visible, as the locker rooms': a flush blackened-steel threshold across the opening onto the lobby,
# and the bench floats on a warm glow that lights the floor where the shoes come off)
p4("floor_strip", -24.45, 5.35, rot=90, zone="stair", length=1.5, w=0.04, style="plain", note="the shoe line: shoes off on the stair side")
p4("light_only", -22.3, 4.495 + 0.3, zone="stair", note="the bench's glow (a warm LED line under its seat)",
   light={"type": "AREA", "energy": 14, "size": 1.4, "size_y": 0.05, "offset": [0, 0, 0.36], "aim": [-22.3, 4.495 + 0.55, F4], "color": [1.0, 0.72, 0.45]})
p4("shoe_cubbies", -22.17, 7.85, rot=180, zone="stair", length=1.2, note="shoes, in the alcove under the upper flight")
p4("gym_line", -22.95, 5.35, rot=0, zone="stair", L=2.4, z_ceiling=ZC4, temp="3000",
   light={"type": "AREA", "energy": 90, "size": 2.4, "size_y": 0.06, "offset": [0, 0, ZC4 - 0.06], "aim": [-22.95, 5.35, F4 - 1.0], "color": GYM_C["3000"]},
   note="linear line 3000 K (the stair's vestibule)")
p4("wall_washer", -21.545 - 0.6, 5.35, rot=-90, zone="stair", L=1.8, z_ceiling=ZC4, temp="3000",
   light={"type": "AREA", "energy": 110, "size": 0.06, "size_y": 1.8, "offset": [0, 0, ZC4 - 0.06], "aim": [-21.545, 5.35, F4 + 1.0], "color": GYM_C["3000"]},
   note="wall-washer on the vestibule's east wall: the wall you face coming in from the lobby (it read dark)")
WF, SPW, SPE, EF = -24.375 + TL, -23.1 - TL, -22.8 + TL, -21.525 - TL                                # the wall + spine faces either side of the flights
for x, rot, L_, z_, e0, e1, note in ((WF, -90, -4.2, F4, 0.3, 0.3, "lower flight, the wall side"), (SPW, 90, 4.2, F4, 0.0, 0.0, "lower flight, the spine side"),
                                     (SPE, -90, 4.2, NS_MID, 0.0, 0.0, "upper flight, the spine side"), (EF, 90, -4.2, NS_MID, 0.3, 0.0, "upper flight, the wall side")):
    y0 = NS_N if z_ == F4 else round(NS_N + 4.2, 2)
    put("stair_rail", x, y0, rot=rot, zone="stair", level="F4", z=z_, L=L_, rise=round(2.81 - NS_R, 3), z0=NS_R, ext0=e0, ext1=e1, note=f"oak handrail: {note}")
# the treads (Roman 2026-11-06: "the stairs shouldn't just be white"): oak treads + blackened-steel risers on the precast, the half
# landing boarded in oak (lower flight: climbs north, rot 90 -> its local y is world -x; upper flight climbs south, rot -90)
_cw = round(SPW - WF, 3)                                                                     # the clear width between the tile faces
put("stair_finish", round((WF + SPW) / 2, 4), NS_N, rot=90, zone="stair", level="F4", z=F4, n=16, r=round(2.81 / 16, 4), g=0.28, w=_cw,
    landing=round(11.85 - TL - (NS_N + 4.2), 3), landing_w=round(EF - WF, 3), landing_y=round(-((WF + EF) / 2 - (WF + SPW) / 2), 4),
    note="oak treads, steel risers + the oak half landing (lower flight)")
put("stair_finish", round((SPE + EF) / 2, 4), round(NS_N + 4.2, 2), rot=-90, zone="stair", level="F4", z=NS_MID, n=16, r=round(2.81 / 16, 4), g=0.28,
    w=round(EF - SPE, 3), note="oak treads + steel risers (upper flight)")
put("stair_rail", EF, 11.85 - 0.065, rot=180, zone="stair", level="F4", z=NS_MID, L=round(EF - WF, 3), rise=0.0, z0=0.0, ext0=0.0, ext1=0.0,
    note="oak handrail round the half landing (the north wall)")
for x_, y_, dz in ((-23.78, 7.4, 2.74), (-23.78, 9.5, 4.15), (-22.12, 9.5, 5.48), (-22.12, 7.4, 6.89)):    # ~2 m over each flight's treads
    p4("light_only", x_, y_, zone="stair", light={"type": "POINT", "energy": 12, "radius": 0.15, "offset": [0, 0, dz], "color": [1.0, 0.8, 0.58]},
       note="the handrails' LED lines (their light)")

# -- the breathwork room: soft, dark, quiet; mats in a ring, feet to the middle; a warm wash up the plaster from the floor
BC = (-23.2, -37.15)
for k in range(8):
    a = 2 * math.pi * k / 8 + math.pi / 8
    p4("breath_mat", BC[0] + 1.85 * math.cos(a), BC[1] + 1.85 * math.sin(a), rot=round(math.degrees(a) + 90, 1), zone="breathwork",
       colour=("oat", "moss", "fjord", "heather")[k % 4], note="breathwork mat, bolster, blanket, eye pillow")
p4("mat_shelf", -28.85 + 0.015, -37.1, rot=-90, zone="breathwork", length=2.4, note="spare mats + bolsters")
for y_, rot_ in ((-34.35 - 0.015, 180), (-39.9 + 0.015, 0)):
    p4("floor_grazer", -23.2, y_ + (0.05 if rot_ == 0 else -0.05), rot=0, zone="breathwork", length=10.4,
       light={"type": "AREA", "energy": 60, "size": 10.4, "size_y": 0.04, "offset": [0, 0, 0.03], "aim": [-23.2, y_, F4 + 2.0], "color": [1.0, 0.72, 0.48]},
       note="a warm wash up the plaster from a slot in the floor")

# ---- the gym WCs (Roman 2026-10-18: darker, more efficient, still really clean + private; men's and women's fully separate; the same
# on F2, F3 + F4, the pool floor's made for wet bare feet; a robot in each). Two mirror-image rooms in the rock annex either side of
# its concrete spine (construction/furniture.py gym_wc): wash zone, cells along the outer wall, the accessible WC across the far end.
# Origin of each = the finished corner of the gym wall (x -29.72) and the spine; u runs west into the rock, v from the spine outwards.
# A T in plan (Roman: more spacious, doors that don't hit people walking past, the cells flush): the neck between the towers, the body behind.
GWC_WN, GWC_W, GWC_UB, GWC_L, GWC_H = 2.635, 4.785, 2.9, 8.6, 2.7    # neck width, body width, where the body starts, length, ceiling
WC_WARM = [1.0, 0.8, 0.6]
for lvl in ("F2", "F3", "F4"):
    zl = lv[lvl] + (0.01 if lvl == "F4" else 0.0)                                        # F4: on the mosaic laid on the raft
    for men, oy, hand in ((True, -21.705, 1), (False, -21.945, -1)):
        zn_ = "gym-wc"; tag = "men's" if men else "women's"
        at = lambda u, v: (-29.72 - u, oy + hand * v)
        F.append({"id": f"gym_wc-{len(F):03d}", "kind": "gym_wc", "level": lvl, "at": list(at(0, 0)), "z": zl, "rot_deg": 90, "zone": zn_,
                  "men": men, "pool": lvl == "F4", "hand": hand, "note": f"{lvl} {tag} WC" + (" (the pool floor: grip, rail, drains)" if lvl == "F4" else "")})
        def lo(u, v, z, energy, size, aim_uvz, typ="AREA", note="", **kw):
            x, y = at(u, v); ax, ay = at(*aim_uvz[:2])
            L_ = {"type": typ, "energy": energy, "offset": [0, 0, z], "aim": [ax, ay, zl + aim_uvz[2]], "color": WC_WARM, **kw}
            if typ == "AREA":
                L_.update(size=size, size_y=size)
            F.append({"id": f"light_only-{len(F):03d}", "kind": "light_only", "level": lvl, "at": [round(x, 3), round(y, 3)], "z": zl, "rot_deg": 0,
                      "zone": zn_, "light": L_, "note": f"{lvl} {tag} WC: {note}"})
        sp = dict(typ="SPOT", spot_deg=70, blend=1.0, radius=0.05)
        lo(1.075, GWC_WN - 0.06, 2.0, 18, 0.3, (1.075, 0.5, 1.2), note="the mirror's halo")
        lo(1.3, GWC_WN - 0.3, 0.2, 3, 0.3, (1.3, GWC_WN - 0.3, 0.0), note="the glow under the vanity")
        for u, v in ((1.0, 1.2), (3.4, 1.3), (7.2, 1.3)):
            lo(u, v, GWC_H - 0.03, 20, 0, (u, v, 0.0), note="a downlight (neck, aisle)", **sp)
        for u in (3.85, 5.75, 7.65):
            lo(u, GWC_WN - 0.32, GWC_H - 0.03, 9, 0.5, (u, GWC_WN, 0.6), note="the cove grazing the cell fronts")
        U0 = GWC_UB; cells = (["store", "wc", "wc"] if men else ["wc", "wc", "wc"])
        for k, kind in enumerate(cells):
            u = U0 + 1.1335 * (k + 0.5)
            lo(u, GWC_W - 1.0, GWC_H - 0.03, 16, 0, (u, GWC_W - 1.0, 0.0), note=f"the {'cupboard' if kind == 'store' else 'cell'}'s downlight", **sp)
        ua = U0 + 3.4 + (GWC_L - U0 - 3.4) / 2                                                  # the accessible WC's centre (u)
        for du, dv in ((-0.3, 1.2), (0.55, 1.45)):
            lo(ua + du, GWC_W - dv, GWC_H - 0.03, 20, 0, (ua + du, GWC_W - dv, 0.0), note="the accessible WC's downlight", **sp)
        lo(ua - 1.1, GWC_W - 1.25, 1.9, 6, 0.25, (ua - 0.3, GWC_W - 1.25, 1.3), note="the accessible mirror's halo")
        if men:
            for u in (4.0, 5.6):
                lo(u, 0.12, GWC_H - 0.04, 12, 0.4, (u, 0.02, 0.5), note="grazing the tile over the urinals")
        else:
            lo(4.6, 0.06, 2.0, 18, 0.4, (4.6, 1.0, 1.2), note="the grooming mirror's halo")
        F.append({"id": f"ceiling_services-{len(F):03d}", "kind": "ceiling_services", "level": lvl, "at": list(at(4.8, 1.3)), "z": zl, "rot_deg": 0,
                  "zone": zn_, "z_local": GWC_H - 0.04, "ceiling": GWC_H, "note": f"{lvl} {tag} WC: sprinkler + smoke detector"})
        F.append({"id": f"far_uvc-{len(F):03d}", "kind": "far_uvc", "level": lvl, "at": list(at(6.0, 1.3)), "z": zl, "rot_deg": 0, "zone": zn_,
                  "z_ceiling": GWC_H, "note": f"{lvl} {tag} WC: far-UVC (222 nm)"})

# ---- the south annex rooms (Roman 2026-10-18: "lets do those other rooms super high quality"): the posing room + three private training
# pods off the F2 gym, the altitude room off the F3 den. The shells: tools/interior.py ('the south rock annex on F2 + F3'); the pieces:
# construction/furniture.py ('the south annex rooms'). The machines in them come from the equipment library (equipment/), placed when
# they're modelled: each pod's rack on its platform, a bench + a dumbbell set on the open floor north of it; the altitude room's
# 4 bikes, 2 rowers + 2 treadmills in a row along the slate wall facing the display.
def pa(kind, x, y, rot=0.0, lvl="F2", zone="annex", **kw):
    put(kind, x, y, rot=rot, zone=zone, level=lvl, z=lv[lvl], **kw)


def la(x, y, z, energy, aim, lvl="F2", zone="annex", note="", color=(1.0, 0.86, 0.72), typ="AREA", size=0.3, size_y=None, **kw):
    L_ = {"type": typ, "energy": energy, "offset": [0, 0, z], "aim": [aim[0], aim[1], lv[lvl] + aim[2]], "color": list(color), **kw}
    if typ == "AREA":
        L_.update(size=size, size_y=size if size_y is None else size_y)
    pa("light_only", x, y, lvl=lvl, zone=zone, light=L_, note=note)


def aim_rot(x, y, tx, ty):
    """rot_deg turning a piece's front (+y) from (x, y) towards (tx, ty)."""
    return round(math.degrees(math.atan2(-(tx - x), ty - y)), 1)


HP = round(by_id["S-SA-roof"]["z"][0] - 0.035 - lv["F2"], 3)            # the F2 rooms' ceiling height (3.375)
YN_A, YS_A = -34.35, -39.9                                               # the annex's inner wall faces (north, south)
COOL, WARM = (0.92, 0.95, 1.0), (1.0, 0.82, 0.62)
# -- the posing room: the mirror wall east, the stage before it, the black velvet behind; top light + side light, warm or cool
PX0, PX1 = -28.65 + 0.015, -22.675 - 0.015                               # plaster faces west, east
PYN, PYS = YN_A - 0.015, YS_A + 0.015
PYC = round((PYN + PYS) / 2, 3)
pa("posing_wall", PX1, PYC, rot=90, zone="posing", L=round(PYN - PYS, 3), D=0.47, H=HP, note="the mirror wall: 3-way mirror, camera + playback screen, cabinet")
SX, SY = round(PX1 - 0.47 - 1.3 - 0.9, 3), PYC                           # the stage's centre: 1.3 m in front of the mirror niche
pa("posing_stage", SX, SY, zone="posing", w=1.8, d=1.8, h=0.2, note="the posing stage: fumed oak, floating on a glow")
pa("stage_rig", SX, SY, rot=-90, zone="posing", w=2.6, z_ceiling=HP, hang=0.55, note="the light rig: top light + 4 spots (2700 / 5000 K)")
pa("velvet_backdrop", PX0, PYC, rot=-90, zone="posing", L=round(PYN - PYS, 3), H=HP, note="charcoal velvet backdrop, wall to wall")
pa("bench", -27.85, PYN - 0.2, zone="posing", length=1.2, note="the coach's bench")
pa("scene_keypad", -25.45, PYN, rot=180, zone="posing", note="scenes: stage warm / stage cool / photo / house")
for bx, by in ((SX + 0.35, PYN - 0.45), (SX + 0.35, PYS + 0.45)):         # the side-light booms, square on to the poser
    pa("light_boom", bx, by, rot=aim_rot(bx, by, SX, SY), zone="posing", H=HP, note="side light: a tall LED bar behind a honeycomb")
    for z in (0.9, 1.6, 2.3):
        la(bx + (SX - bx) * 0.03, by + (SY - by) * 0.03, z, 7, (SX, SY, 1.25), zone="posing", size=0.09, color=(1.0, 0.92, 0.84), note="side light")
la(SX, SY, HP - 0.63, 60, (SX, SY, 0.0), zone="posing", size=1.15, color=(1.0, 0.93, 0.86), note="the top light over the stage")
for s in (-1, 1):
    for t in (-1, 1):                                                    # +s = the mirror side (key), -s = behind (rim)
        cx_, cy_ = SX + s * 1.3, SY + t * 1.3
        la(cx_, cy_, HP - 0.65, 35 if s > 0 else 20, (SX, SY, 1.3), zone="posing", typ="SPOT", spot_deg=28, blend=0.5, radius=0.05,
           color=(1.0, 0.91, 0.8), note="key spot" if s > 0 else "rim spot")
la(PX1 - 0.4, PYC, 2.58, 6, (SX, SY, 1.3), zone="posing", size=2.6, size_y=0.05, color=(1.0, 0.86, 0.72), note="the mirror niche's front fill")
la(PX0 + 0.5, PYC, HP - 0.05, 20, (PX0, PYC, 1.4), zone="posing", size=0.06, size_y=5.2, color=WARM, note="a dim warm wash down the velvet")
for x, y in ((-27.6, -35.4), (-27.6, -38.85), (-23.8, -35.15), (-23.8, -39.1)):
    pa("ceiling_speaker", x, y, zone="posing", z_ceiling=HP, note="ceiling speaker")
pa("ceiling_services", -27.6, PYC, zone="services", z_local=HP - 0.04, ceiling=HP, device="smoke", note="smoke detector")
pa("ceiling_services", -23.6, PYC, zone="services", z_local=HP - 0.04, ceiling=HP, device="sprinkler", note="sprinkler")
# -- the private training pods: the joinery wall west, the mirror east, the platform flush in the floor, the lines over it
for k, (a_, b_) in enumerate([(-22.6, -17.2), (-17.2, -11.8), (-11.8, -6.45)]):
    zn_ = f"pod-{k + 1}"
    xa, xb = a_ + 0.075, (b_ - 0.075 if k < 2 else b_ - 0.2)              # the walls' faces
    xj, xm = xa + 0.065, xb - 0.012                                        # the slats' face (behind the joinery), the mirror's face
    yn, ys = YN_A - 0.065, YS_A + 0.065
    yc = round((yn + ys) / 2, 3); xd = (-19.85, -14.45, -9.05)[k]
    pa("pod_wall", xj, yc, rot=-90, zone=zn_, L=round(yn - ys, 3), D=0.5, H=HP, note="the joinery wall: water + towels, the screen, the kit wall")
    cx = (xa + 0.5 + xb) / 2; py = YS_A + 0.35 + 1.22
    pa("platform_inlay", cx, py, zone=zn_, s=2.44, note="the lifting platform, flush (oak centre, rubber drop zones); the rack goes on it")
    for dx in (-1.8, 1.05):   # the west line clear of the bench (2026-10-30: no line over a lifter's face)
        L_ = 4.6
        pa("gym_line", cx + dx, yc, rot=90, zone=zn_, L=L_, z_ceiling=HP, temp="3500",
           light={"type": "AREA", "energy": round(20 * L_), "size": 0.06, "size_y": L_, "offset": [0, 0, HP - 0.095], "aim": [cx + dx, yc, lv["F2"] - 1.0],
                  "color": [1.0, 0.92, 0.82]}, note="linear line, tunable 2700-5000 K (the pod)")
    L_ = round(xm - (xj + 0.5) - 0.6, 2)
    pa("wall_washer", (xj + 0.5 + xm) / 2, ys + 0.6, rot=180, zone=zn_, L=L_, z_ceiling=HP, temp="3000",
       light={"type": "AREA", "energy": round(10 * L_), "size": L_, "size_y": 0.06, "offset": [0, 0, HP - 0.09], "aim": [(xj + 0.5 + xm) / 2, ys, lv["F2"] + 1.2],
              "color": [1.0, 0.85, 0.68]}, note="wall-washer on the smoked oak behind the platform")
    la(xj + 0.3, yn - 0.8, 2.0, 5, (xj + 0.3, yn - 0.8, 0.9), zone=zn_, size=0.2, size_y=1.3, color=WARM, note="the towel niche's light")
    la(xj + 0.3, ys + 0.95, 2.4, 7, (xj + 0.3, ys + 0.95, 0.5), zone=zn_, size=0.2, size_y=1.7, color=WARM, note="the kit wall's light")
    pa("scene_keypad", xd + 0.85, yn, rot=180, zone=zn_, note="scenes: train / focus / cool-down; the screen + sound; climate")
    for y in (yc + 1.6, yc - 1.6):
        pa("ceiling_speaker", cx, y, zone=zn_, z_ceiling=HP, note="ceiling speaker")
    pa("ceiling_services", cx, yc, zone="services", z_local=HP - 0.04, ceiling=HP, device="smoke" if k % 2 == 0 else "sprinkler", note="sprinkler / smoke detector")
# -- the altitude room: in through the airlock, under the sky, the slate wall, the display at the end
HA = 4.1                                                                  # the suspended ceiling
AYN, AYS = YN_A - 0.015, YS_A + 0.03
AX0, AX1 = -28.65 + 0.015, -14.55 - 0.015
AYC = round((AYN + AYS) / 2, 3)
pa("airlock", -22.45, AYN, rot=180, lvl="F3", zone="altitude", w=3.0, d=2.0, h=2.7, door=1.4, note="the airlock: glass lobby, interlocked sliding doors")
pa("sky_coffer", -21.55, -37.125, lvl="F3", zone="altitude", w=11.7, d=3.65, depth=0.36, z_ceiling=HA, note="the sky: a backlit ceiling coffer + the slot diffusers")
pa("altitude_display", AX0, AYC, rot=-90, lvl="F3", zone="altitude", mount=1.9, note="the altitude display: 2 800 m, O2, CO2")
pa("altitude_station", -20.3, AYN, rot=180, lvl="F3", zone="altitude", note="control screen, O2 + CO2 sensor, fresh-air purge, pulse oximeters")
pa("vent_grille", AX1, -36.6, rot=90, lvl="F3", zone="altitude", w=1.6, note="return air to the generators")
pa("tap_station", -27.6, AYN, rot=180, lvl="F3", zone="altitude", note="water (bring your own bottle); clear of the bikes")
pa("exit_sign", -22.45, AYN - 2.07, rot=180, lvl="F3", zone="altitude", mount=2.5, note="nødutgang: through the airlock")
pa("core_door", AX1, -38.9, rot=90, lvl="F3", zone="altitude", width=1.0, height=2.1, finish="steel", note="the altitude plant (staff)")
pa("hypoxic_plant", -10.5, -37.125, lvl="F3", zone="services", note="hypoxic generators, buffer tank, control cabinet, ducts")
la(-21.55, -37.125, HA + 0.3, 90, (-21.55, -37.125, 0.0), lvl="F3", zone="altitude", size=11.6, size_y=3.6, color=(0.78, 0.87, 1.0), note="the sky's light")
L_ = 12.6
pa("wall_washer", -21.6, AYS + 0.6, rot=180, lvl="F3", zone="altitude", L=L_, z_ceiling=HA, temp="3000",
   light={"type": "AREA", "energy": round(12 * L_), "size": L_, "size_y": 0.06, "offset": [0, 0, HA - 0.09], "aim": [-21.6, AYS, lv["F3"] + 1.2], "color": [1.0, 0.82, 0.62]},
   note="warm grazing light down the slate")
for x in (-27.0, -22.0, -17.0):
    pa("ceiling_speaker", x, -39.4, lvl="F3", zone="altitude", z_ceiling=HA, note="ceiling speaker")
for x, dev in ((-26.0, "sprinkler"), (-21.0, "smoke"), (-16.0, "sprinkler")):
    pa("ceiling_services", x, -34.85, lvl="F3", zone="services", z_local=HA - 0.04, ceiling=HA, device=dev, note="sprinkler / smoke detector")

# ---- the exit stairs W1, W2, W3 (2026-11-06, Roman: "where else can we improve like the emergency stairwells next" / "bro do it"):
# they were bare precast in the dark. Every flight: charcoal rubber treads, steel nosings with a photoluminescent insert, oak
# handrails on the wall and along the well (LED lines under both: the running light, battery-backed); rubber on every landing;
# on each floor landing the floor's number in brass and "up to the exit" (underground, the way out is up); an exit sign over the
# door out at F1 (W1 got its own door out through its west wall: it used to top out back inside the gym)
EX_GAP = {"W1": 0.02, "W2": 0.02, "W3": 0.15}                                                 # flight edge -> wall face
EX_NAME = {"F2": "TRENING · GYM", "F3": "TRENING · GYM", "F4": "BASSENG · POOL"}
EX_NAME_W3 = {"F4": "SPA · THERMAL"}
for cid in ("W1", "W2", "W3"):
    fl_ = [e for e in m["elements"] if e["id"].startswith(f"ST3-stair-{cid}-")]
    for e in fl_:
        (x0_, y0_), (x1_, y1_) = e["from"], e["to"]
        Lf = math.hypot(x1_ - x0_, y1_ - y0_); dx_, dy_ = (x1_ - x0_) / Lf, (y1_ - y0_) / Lf
        lo_, j_ = e["id"].split("-")[-2:]
        other = next(o for o in fl_ if o["id"] == e["id"][:-1] + ("1" if j_ == "0" else "0"))
        ox, oy = other["from"]
        side = 1 if (-dy_) * (x0_ - ox) + dx_ * (y0_ - oy) > 0 else -1                        # the wall is on the side away from the other lane
        n_ = e["risers"]; r_ = (e["z"][1] - e["z"][0]) / n_
        put("exit_flight", x0_, y0_, rot=round(math.degrees(math.atan2(dy_, dx_)), 3), zone="exit_stair", level=lo_, z=e["z"][0],
            n=n_, r=round(r_, 4), g=round(Lf / (n_ - 1), 4), w=e["size"][0], wall=side, gap=EX_GAP[cid],
            note=f"core {cid}: rubber treads, glow nosings, the wall rail's brackets, the well's posts + bars")
        zm = (e["z"][0] + e["z"][1]) / 2
        put("light_only", (x0_ + x1_) / 2, (y0_ + y1_) / 2, zone="exit_stair", level=lo_, z=zm,
            light={"type": "POINT", "energy": 14, "radius": 0.15, "offset": [0, 0, 2.2], "color": [1.0, 0.8, 0.58]},
            note=f"core {cid}: the rails' LED lines (their light)")
    # safety on every floor landing (Roman 2026-11-06: "a fire extinguisher in each too and aed stuff like that"): AED, 6 kg
    # extinguisher + first aid on W2's north wall and W3's east wall (free of rails + doors); W1's landing is tight (the lift one
    # side, the doors the other): extinguisher + first aid beside its floor mark, the gym's AED is ~3 m outside its door
    for L_ in ("F1", "F2", "F3", "F4"):
        if cid == "W2":
            put("safety_point", -30.88, -25.25, rot=180, zone="exit_stair", level=L_, z=lv[L_], note=f"core {cid}: AED, extinguisher, first aid")
        elif cid == "W3":
            put("safety_point", -8.35, 13.955, rot=90, zone="exit_stair", level=L_, z=lv[L_], note=f"core {cid}: AED, extinguisher, first aid")
        elif L_ != "F1":
            put("safety_point", -31.9, -12.25, rot=-90, zone="exit_stair", level=L_, z=lv[L_], aed=False, note=f"core {cid}: extinguisher + first aid")
    # the rails, one continuous piece each (Roman 2026-11-06: "have them nicely curved so like they connect perfectly", with two
    # reference photos: a dark rail bending round the well): the well rail runs F4 -> F1 without a break, a half circle round the
    # well's end at every turn rising one riser; each storey's wall rail runs up its flight, round the half landing's end wall
    # (rounded corners) and on up the next flight
    FL = []
    for e in sorted(fl_, key=lambda e: e["z"][0]):
        (x0_, y0_), (x1_, y1_) = e["from"], e["to"]
        Lf = math.hypot(x1_ - x0_, y1_ - y0_); d_ = ((x1_ - x0_) / Lf, (y1_ - y0_) / Lf); lf_ = (-d_[1], d_[0])
        other = next(o for o in fl_ if o["id"][:-1] == e["id"][:-1] and o["id"] != e["id"])
        side = 1 if lf_[0] * (x0_ - other["from"][0]) + lf_[1] * (y0_ - other["from"][1]) > 0 else -1
        n_ = e["risers"]; r_ = (e["z"][1] - e["z"][0]) / n_; w_ = e["size"][0]
        FL.append(dict(o=(x0_, y0_), d=d_, lf=lf_, L=Lf, za=e["z"][0] + 0.9 + r_, zb=e["z"][0] + 0.9 + n_ * r_, r=r_,
                       yg=-side * (w_ / 2 - 0.035), yr=side * (w_ / 2 + EX_GAP[cid] - 0.07), side=side, j=e["id"][-1], lvl=e["id"].split("-")[-2]))
    Wp = lambda f, x, t, z: [f["o"][0] + f["d"][0] * x + f["lf"][0] * t, f["o"][1] + f["d"][1] * x + f["lf"][1] * t, z]
    f0 = FL[0]
    pts = [Wp(f0, -0.3, f0["yg"], f0["za"]), Wp(f0, 0, f0["yg"], f0["za"])]; rad = [0, 0.08]
    for fa, fb in zip(FL, FL[1:] + [None]):
        PA = Wp(fa, fa["L"], fa["yg"], fa["zb"]); pts.append(PA); rad.append(0.04)
        if fb is None:
            pts.append(Wp(fa, fa["L"] + 0.3, fa["yg"], fa["zb"])); rad.append(0); break
        PB = Wp(fb, 0, fb["yg"], fb["za"])
        mx_, my_ = (PA[0] + PB[0]) / 2, (PA[1] + PB[1]) / 2; R_ = math.hypot(PA[0] - PB[0], PA[1] - PB[1]) / 2
        ux, uy = (PA[0] - mx_) / R_, (PA[1] - my_) / R_; dx_, dy_ = fa["d"]
        cx_, cy_ = mx_ + dx_ * 0.08, my_ + dy_ * 0.08
        for k in range(17):                                                                    # the half circle round the well's end
            th = math.pi * k / 16
            pts.append([cx_ + R_ * (ux * math.cos(th) + dx_ * math.sin(th)), cy_ + R_ * (uy * math.cos(th) + dy_ * math.sin(th)),
                        PA[2] + (PB[2] - PA[2]) * (1 - math.cos(th)) / 2]); rad.append(0)
        pts.append(PB); rad.append(0.04)
    o_ = pts[0]
    put("rail_path", o_[0], o_[1], zone="exit_stair", level="F4", z=o_[2], pts=[[round(p[0] - o_[0], 4), round(p[1] - o_[1], 4), round(p[2] - o_[2], 4)] for p in pts],
        rad=rad, brk=[], note=f"core {cid}: the well's handrail, one piece F4 -> F1, round every turn")
    FAR = {"W1": -18.4, "W2": -33.95, "W3": -17.05}[cid]
    for fa, fb in zip(FL[0::2], FL[1::2]):                                                     # each storey: lane 0 up, round the landing, lane 1 up
        A0, A1 = Wp(fa, 0, fa["yr"], fa["za"]), Wp(fa, fa["L"], fa["yr"], fa["zb"])
        s1 = A1[1] if abs(fa["d"][1]) > 0.5 else A1[0]
        D_ = abs(FAR - s1) - 0.07
        Ca, Cb = Wp(fa, fa["L"] + D_, fa["yr"], fa["zb"]), Wp(fb, -D_, fb["yr"], fb["za"])
        B0, B1 = Wp(fb, 0, fb["yr"], fb["za"]), Wp(fb, fb["L"], fb["yr"], fb["zb"])
        pts = [A0, A1, Ca, Cb, B0, B1]; rad = [0, 0.1, 0.18, 0.18, 0.1, 0]
        aw = lambda f: (f["lf"][0] * f["side"] * 0.066, f["lf"][1] * f["side"] * 0.066)       # arm to the side wall
        mid = lambda P_, Q_: [(P_[i] + Q_[i]) / 2 for i in range(3)]
        brk = [mid(A1, Ca) + list(aw(fa)), mid(Ca, Cb) + [fa["d"][0] * 0.066, fa["d"][1] * 0.066], mid(Cb, B0) + list(aw(fb))]
        brk = [b_ for b_, (P_, Q_) in zip(brk, ((A1, Ca), (Ca, Cb), (Cb, B0))) if math.dist(P_[:2], Q_[:2]) > 0.5]
        o_ = A0
        put("rail_path", o_[0], o_[1], zone="exit_stair", level=fa["lvl"], z=o_[2],
            pts=[[round(p[0] - o_[0], 4), round(p[1] - o_[1], 4), round(p[2] - o_[2], 4)] for p in pts], rad=rad,
            brk=[[round(b_[0] - o_[0], 4), round(b_[1] - o_[1], 4), round(b_[2] - o_[2], 4), round(b_[3], 4), round(b_[4], 4)] for b_ in brk],
            note=f"core {cid}: the wall handrail, {fa['lvl']} storey, round the half landing")
    for e in [e for e in m["elements"] if e["id"].startswith(f"ST3-landing-{cid}-")]:
        x0_, y0_, x1_, y1_ = e["rect"]; floor_ = e["id"].endswith("-floor"); L_ = e["id"].split("-")[3]
        put("rubber_pad", (x0_ + x1_) / 2, (y0_ + y1_) / 2, zone="exit_stair", level=L_, z=e["z"][1], size=[round(x1_ - x0_, 3), round(y1_ - y0_, 3)],
            note=f"core {cid}: rubber on the {'floor' if floor_ else 'half'} landing")
        if floor_:                                                                             # the floor landings were left dark
            put("light_only", (x0_ + x1_) / 2, (y0_ + y1_) / 2, zone="exit_stair", level=L_, z=e["z"][1],
                light={"type": "POINT", "energy": 12, "radius": 0.2, "offset": [0, 0, 2.4], "color": [1.0, 0.8, 0.58]}, note=f"core {cid}: floor landing light")
        if not floor_:
            put("light_only", (x0_ + x1_) / 2, (y0_ + y1_) / 2, zone="exit_stair", level=L_, z=e["z"][1],
                light={"type": "POINT", "energy": 10, "radius": 0.2, "offset": [0, 0, 2.3], "color": [1.0, 0.8, 0.58]}, note=f"core {cid}: half landing light")
            continue
        if cid == "W3":                                                                        # the gym's door south, the wall you face north
            xs_, ys_, rot_ = (x0_ + x1_) / 2, 15.4, 180
        else:                                                                                  # the gym's door east, the wall you face west
            xs_, ys_, rot_ = -31.9, (y0_ + y1_) / 2, -90
        if L_ == "F1":                                                                          # outside the door out: a steel portal, a lantern, a stone apron
            ox_, oy_, orot_, ux_, uy_ = {"W1": (-32.405, -12.85, 90, -1, 0), "W2": (-32.405, -26.1, 90, -1, 0), "W3": (-9.05, 15.905, 0, 0, 1)}[cid]
            ax_, ay_ = (uy_, -ux_) if cid != "W3" else (-1, 0)                                   # along the wall, to the lantern's side
            put("portal_frame", ox_, oy_, rot=orot_, zone="exit_stair", level="F1", z=lv["F1"], width=1.24, height=2.32, depth=0.505,
                note=f"core {cid}: blackened-steel portal round the door out")
            put("porch_lantern", ox_ + ax_ * 0.95, oy_ + ay_ * 0.95, rot=orot_, zone="exit_stair", level="F1", z=lv["F1"], note=f"core {cid}: lantern by the door out")
            put("light_only", ox_ + ax_ * 0.95 + ux_ * 0.16, oy_ + ay_ * 0.95 + uy_ * 0.16, zone="exit_stair", level="F1", z=lv["F1"],
                light={"type": "POINT", "energy": 25, "radius": 0.05, "offset": [0, 0, 1.9], "color": [1.0, 0.78, 0.5]}, note=f"core {cid}: the lantern's light")
            put("porch_floor", ox_ + ux_ * 0.8, oy_ + uy_ * 0.8, rot=orot_, zone="exit_stair", level="F1", z=lv["F1"], size=[2.2, 1.6],
                note=f"core {cid}: honed stone apron outside the door out (no grass through it)")
        if L_ == "F1":                                                                          # the door out: a steel leaf with a push bar
            dx_, dy_, dr_ = {"W1": (-32.05, -12.85, -90), "W2": (-32.05, -26.1, -90), "W3": (-9.05, 15.55, 180)}[cid]
            put("core_door", dx_, dy_, rot=dr_, zone="exit_stair", level="F1", z=lv["F1"], width=1.2, height=2.3, finish="steel", exit_=True,
                note=f"core {cid}: the door out (push bar)")
            put("exit_sign", xs_, ys_, rot=rot_, zone="exit_stair", level="F1", z=lv["F1"], mount=2.45, note=f"nødutgang: core {cid}, the door out")
        else:
            if cid == "W1":                                                                    # (the extinguisher beside it)
                ys_ = -13.15
            put("level_mark", xs_, ys_, rot=rot_, zone="exit_stair", level=L_, z=lv[L_], num=L_[1], label=(EX_NAME_W3 if cid == "W3" else {}).get(L_, EX_NAME[L_]),
                note=f"core {cid}: floor {L_}, up to the exit")

m["furnishings"] = F
# the old schematic fixtures for E1 are replaced by real pieces (drawings keep them as symbols)
for f in m.get("fixtures", []):
    if f["id"] == "reception_desk":
        f["rect"] = [25.3, 9.0, 26.1, 13.6]
modelio.save(m)
print("furnishings:", len(F), {k: sum(1 for f in F if f["kind"] == k) for k in sorted({f["kind"] for f in F})})
