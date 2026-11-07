# Structure: proposal v2 (no interior columns)

Source of truth: `model/building.json` → `structure` (generated into `grids` + `elements` by `tools/structure.py`).

Roman's brief: as column-free as possible, none on the top floor. Flood regulations ignored for this build.

## Concept: concrete below, timber above, stone outside, everything spans wall to wall

- **Zero interior columns on every floor.** Floors and roofs span between the two long walls of each wing.
- **Below grade / river side** (F2–F4, E2): reinforced concrete.
  - The long walls are solid concrete: a retaining wall against the rock on the west, and the river wall with its windows on the east.
  - The F4 floor slab is anchored into bedrock against uplift (6.6 m of water depth).
- **Above grade** (F1, E1): glulam columns along the facades, CLT (cross-laminated timber) roof panels.
- **Stone cladding** on the concrete base. Foundations bear on bedrock.

## Spans

| Where | Span | System | Beam depth | Clear height under beams |
|---|---|---|---|---|
| Gym floors F1, F2, F3 | 23.1 m | post-tensioned concrete beams 0.55 × 1.1 m @ 7.7 m + 250 mm slab | 1.1 m | F2 3.7 m, F3 3.7 m, F4 4.4 m |
| Gym roof (F1 hall) | 23.1 m | glulam GL30c ~0.3 × 1.3 m @ 7.7 m + CLT | 1.3 m | 4.3 m |
| East floor E1 (over garage/daycare) | 18.5 m | post-tensioned 0.5 × 0.9 m @ 8.56 m + 250 mm slab | 0.9 m | ~5 m |
| East roof | 18.5 m | glulam ~0.25 × 1.0 m @ 8.56 m + CLT | 1.0 m | ~4.1 m |
| Lounge link | 18.5 m | two trusses wing to wing; decks cantilever ~3 m | n/a | n/a |

Between beams (every 7.7 / 8.56 m) the full floor height is available. Services (ducts, sprinklers) run between the beams, or through the glulam roof beams.

## Grid

- Gym: A (−29.45) and C (−6.45) × 1–7 every 7.7 m.
- East: D (12.0) and F (30.5) × 8–13 every 8.56 m (parking module).
- 52 perimeter columns / wall pilasters, 40 spanning beams.

## Stage 3 (built, `tools/structure_stage.py`)

Design rule for this stage: as sleek as the frame allows, in the style-B language (thin dark edges, warm timber underneath).

- **Roofs: CLT 300 with 2.5 m eaves.** 7-layer CLT spans the 7.7 / 8.56 m between the glulam beams under the sod. Each roof slab carries `eaves` = overhang per side [W, S, E, N]; negative means the plate stops where the neighbouring roof's eave takes over (the lounge roof between the wings).
  - The glulam roof beams run on past the long facades as **tapered tails** (1.3 / 1.0 m deep at the facade, 0.3 m at the tip) that carry the long-side eaves. On the short ends the CLT cantilevers 2.5 m off the end beam (back-span 7.7 m).
  - Wings and lounge share one roof level, so from above it reads as one thin plane stepping across the river. The W1/W2 towers and the lift shafts punch through it.
  - The sauna-lobby annex gets a 0.6 m drip edge (it sits under the main eave).
- **Lounge bridge: girders, not trusses.** The sliding glass walls open fully, so nothing diagonal can go in the walls.
  - Floor: four dark steel box girders 0.45 × 1.0 m, 18.5 m wing to wing, under the 0.3 m deck. The west ends sit in pockets in the river wall; the east ends sit on a concrete ledge between columns D13–D11. Tapered steel outriggers carry the decks (3 m south, 4.5 m north). From the gorge it reads as a thin dark plate over the water.
  - Roof: five glulam beams 0.25 × 1.0 m span across the lounge (16.3 m) on slim 150 mm steel posts in the glass lines, with the same tapered tails over the decks. The sliding panels stack between the posts. The lounge reads as a small wing turned 90°.
- **Cores:** every wall between a core / lift and a room is 250 mm concrete (fire-rated shafts that brace the floors); core E got its concrete shaft (E2 → roof).
  - Core stairs: precast concrete doglegs (0.175 rise, 0.28 going). W1/W2 flights are 1.0 m (2.2 m clear inside the core), W3 1.2 m, E 1.2 m.
  - Core doors moved onto the floor landings (a door can't open onto a flight); lift doors added in W1 and E.
  - Every exit stair leads outside at F1: W2 west, W3 north, and (2026-11-06) W1 through its west wall; finished with rubber treads, glow nosings, oak rails both sides, floor marks.
- **Spiral F1 → F3:** an open helix with no centre post: inner + outer dark steel helical stringers, 56 solid oak treads. Same build for the daycare's round stair.
- **F3 → F4 north stair (redone 2026-11-06, Roman: "redesign it so it is an actual stair case"):** the first one, a dogleg squeezed into a 6 × 5 m opening, came out at 17.3 cm treads on 17.6 cm risers (a ladder) and landed in a closed box inside the thermal suite. Now a precast dogleg in a 3.0 × 5.8 m opening against the north wall between the strongman floor and the functional room (x −24.45..−21.45): two 1.34 m flights of 16 risers 0.176 on 0.28 goings (2R + G = 0.63), a 350 mm in-situ half landing (1.6 m) built into the north wall, a 300 mm precast spine wall between the flights up to 1.1 m over F3, the floors themselves the landings at both ends. On F4 it lands in a 1.9 m shoe-off vestibule open onto the pool lobby; the sauna moved into the old stair box. Clear of PT beam B-2 (y 4.4): 4.4 m headroom over the vestibule.
- Every phase-3 element has `phase: 3` and a `seq` that runs bottom-up by elevation, for the construction timelapse.
- **The den river's tank (2026-10-17):** S-F3-west has an opening over the strip along the river wall (x -8.25..-6.45, the den's full length) and a 150 mm dropped tank slab under it (`ST3-F3-den-tank`, a 100 mm downstand at the F4 ceiling), for the 0.3 m deep pool of Bekken i hulen (`tools/structure_stage.py`).
- **The glass lifts (2026-10-17):** every lift stop opens floor to beam line in its wall (`lift_front` in `tools/structure_stage.py`: W-west-A for W1 on F4/F3/F2 + the express lifts on F4, P-F1-30b/32b/33b on F1, P-E1-2 / P-E2-19 / ST3-core-E-E for core E). Grid columns A3 and A4 stood in the W1 and men's lift fronts (A3 even inside the men's shaft on F1): they are gone, and the concrete wall over each opening is the lintel beams B-3 / B-4 bear on (the glass stops at the beam line under it); on F1 the roof beams B-3-RF / B-4-RF bear 0.6 m further east on the core wall's lintel. Wall A's waterproofing membrane and drainage gravel are opened behind the shafts (there is no soil inside a core). Fire: the glass fronts would be EI-rated fire glazing in a real build.
- **F4 river windows (2026-10-17):** the eight 2.4 x 2.0 m underwater windows (three ran through the river wall's pilasters) became one per bay between the pilasters, six of 6.8 x 4.89 m (F4 to -10.5), 300 mm structural acrylic (`tools/layout_v1.py`). The F4 raft's blinding (FDN-blinding-0) ran across the pool basin; it now has the pool cut out.
