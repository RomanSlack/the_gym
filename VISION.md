# Vision (ground truth)

This is the source of truth for what we're building. It's compiled from Roman's notes (Oct 10, 2026), his floor sketch, the Gym V2 blockout, the feature list and the reference images. Where they conflict, **this file wins**. Anything marked *(proposed)* is Claude's suggestion and isn't confirmed yet.

## The one-liner

A **luxury 24/7 gym**, "the most optimal, nicest gym with the coolest design", with a **Scandinavian / Nordic** feel. It's built into a **deep forested ravine with a river** at the bottom. The building terraces down one wall of the ravine to below the waterline, and a glass **bridge** crosses to the other bank.

## Non-negotiables

1. **Real-world scale.** Everything is sized to true dimensions.
   - The ref people in Gym V2 are 6 ft (1.83 m), and Gym V2's proportions are what Roman intended, so we carry them over as the starting point. They can change later.
2. **Build it like a real finished structure.**
   - Model every material and assembly, even ones you can't see: framing, structure, slab build-ups, wall layers, and so on.
   - Design with load-bearing logic, so structure works the way it really would.
   - Plumbing and electrical don't need to be modeled inside the walls, but the design must respect their constraints: wet rooms stacked and grouped, shafts, risers, mechanical space.
   - *(proposed)* A routing script could lay out the main runs to check that they fit.
3. **No faked geometry.**
   - Things shouldn't be "printed textures" unless that's genuinely what the real material is.
   - Texturing comes later. Geometry and structure come first.
4. **Built into the environment.**
   - The building is designed around the site, and the site is designed around it.
   - Getting the ravine/valley right is a priority. The Gym V2 terrain is roughly 50% of the way there.
5. **Design intent beats the old drawings** wherever this file says something different.

## Site: the ravine

- **Main reference:** `reference/gym_v2_original/Gym Design.jpg`. This is Roman's single AI-generated exterior reference.
- It's a **deep ravine**, not a gentle river valley. The walls are steep and rocky, granite-gray and mossy. The banks have mixed pine/spruce forest, ferns and boulders.
- A **waterfall** sits upstream of the bridge.
- The river is narrow, fast and deep enough to stand waist-deep at floor 3's rim, with a visible riverbed at floor 4's windows.
- Outdoor elements (feature list):
  - A 2-mile **running trail** through the forest, lit by low bollards (see the mockup sheet).
  - **Stone paths** lit by lights.
  - A **covered bike area**, which is a timber-framed pavilion in the mockups.
  - A **rustic footbridge** over the river, **north of (behind) the building**. It should feel like it's been there since the 1930s, not futuristic. It exists so people can stroll to the sauna or the trail, which loops around both banks.
  - A **sub-terrain tunnel** to a small **parking garage** under the building, with an elevator to reception. The sketch calls it "Area for nice Cars", with a window.
  - An **outdoor sauna area**, mixed-gender. It's a separate outbuilding to the north by the trail.
  - An **outdoor garden terrace** and an outdoor training terrace with weatherproof equipment.

### What the reference image shows (architecture language)

- **Top:** a long timber volume with floor-to-ceiling glazing, a deep flat roof overhang with recessed downlights, timber soffit and fascia, and a cantilevered terrace with a glass balustrade. Gym equipment is visible inside. A stone-clad chimney/mass sits on the roof.
- **Below:** a second glazed timber level, set back.
- **Base:** heavy **dry-stacked stone** walls rising straight out of the river, with narrow vertical windows down at water level.
- **Bridge (in the image):** a fully glazed enclosed bridge with a timber frame and a flat roof. It spans the ravine and lands against a **stone retaining wall** on the far bank, which continues as a long stone wall into the forest.
- **Palette:** light/warm timber (spruce/pine), dark gray stone, glass, and green roof edges. The interior mockups add oak floors, stone feature walls, and warm linear/cove lighting.

## Program by floor

Floors are numbered **top-down**. Floor 1 is the entry level at the top of the ravine, and floor 4 is the lowest, at the riverbed.

### Floor 1: entry / social (spans both banks)

- **West bank (gym side):** Mens Locker, Womens Locker, Gallery, Stretching, Cardio, Calisthenics (strip along the river edge), Outdoor Garden Terrace.
- **Bridge / Lounge** across the river: the only link between the gym and reception/daycare. It's wide, with a seating area for meeting people, sliding glass walls that open fully, and **outdoor decks cantilevered over the river** on both sides.
- **East bank:** Reception, entry WC, Elevator (down to the garage), Bike Area. Also a water filling station.
- **NEW: Cafe in the middle area.** It replaces the "Kitchen" from the sketch, because that area felt too empty. Cafe themes on record are "fitness themed" and a smoothie/juice bar with nutrition consultation.
- **NEW: Daycare** on the east bank, north of the WC/Reception block. It's clearer in the Gym V2 .blend than in the sketch. It has **two floors**: the garage foundation extends out north, and the daycare sits on it over two levels. It must meet **full regulatory daycare requirements**: child-height restrooms, sinks, storage, and so on. Those need to be researched for real.
- **Sauna**: a separate outbuilding to the north, by the trail.

### Floor 2

- **West bank:** Free Weights (with mirrors, and possibly a lower step-down area of about 3 platforms), Machines, Cardio, Steps.
- **East bank:** Game Room, Elevator, Garage ("nice cars", with a window), and the daycare's second floor.
- **Garage:** small. A couple of cars is fine, because most members bike, so it doubles as an **indoor bike garage**. It's reached by the sub-terrain tunnel, with an elevator up to reception. The outdoor covered bike area stays too.

### Floor 3: river rim level

- Calisthenics / Functional, Free Weights, Machines / Strongman / "whatever else", Transition Area, **River Door**.
- **Signature feature:**
  - The river surface is at roughly **adult waist height** relative to this floor. From the waist down you'd be "underwater" if you stood outside.
  - **Glazing at the rim**, so the river visibly flows past the window.
  - An **opening that lets river water in** as a small **indoor stream**. The inspiration is Japanese *nagashi-sōmen* (flowing-noodle waterfall) channels.
  - The stream must **not overflow**. It has to be realistic and physically plausible, and also look really cool.

### Floor 4: recovery / pool (riverbed level)

- Recovery Area, **Pool**, "special stuff", Transition Area, River Door.
- **Signature feature:** windows looking **directly into the river below the surface and at the riverbed**.

### Vertical circulation

- **One open spiral staircase** runs from **floor 1 down to floor 3**. It replaces the sketch's "transition area" stairs and should feel **really open**.
- **Floor 3 to floor 4** uses **normal stairs**, placed toward the **north edge**. The spiral doesn't continue down because of the pool.
  - **Redone 2026-11-06** (Roman: "redesign it so it is an actual stair case"; the first one had 17 cm treads and dead-ended in a closed box inside the thermal suite): a dogleg of two 1.34 m flights, 28 cm treads, oak handrails on both sides of both flights with a warm LED line under them, in the strongman corner against the north wall. F4 is a robe + bare-feet floor, so it lands in a **shoe-off vestibule** (a stone bench, shoe cubbies in the alcove under the upper flight) open onto the pool lobby; barefoot from there.
- There's an **elevator** on the east bank (garage to reception). The gym side presumably needs an elevator too, for accessibility. *(Open question.)*

## Gym zones (from the feature list)

Free Weight · Strength Machines · Functional / CrossFit · Cardio · Olympic Lifting Platforms · Calisthenics & Bodyweight · Stretching & Mobility · Small Group / Class Studio · Strongman · Recovery & Cooldown.

The full equipment list is in `reference/gym_v2_original/text_features_not_all_required.txt`. As the filename says, **not everything is required**. It's about 25 machines, a full free-weight setup, a CrossFit/strongman kit, Concept2/SkiErg/air bikes, and so on.

### Special features (wishlist, not all required)

> **Deferred.** Get the structure built first. The features get fitted into the structure's constraints later.


- Heated/cooled floors
- Posing room
- Robot cleaners
- Infrared sauna
- Cryo
- Hydrotherapy and hot/cold plunges
- Recovery lounge
- Altitude room
- 3D body scanning
- Virtual training walls
- Private training pods
- Smoothie bar
- Indoor turf track (sleds/sprints)
- Luxury lockers (towel service, rainfall showers, steam, grooming)
- Valet/concierge
- Sound-zoned areas
- Spa services
- Mobility/breathwork room
- Climbing/bouldering
- Outdoor training terrace
- Rooftop lounge

### Locker rooms (required detail)

- Washroom, locker and shower areas are kept separate.
- Floor-to-ceiling toilet stalls, urinals and sinks.
- Private showers.
- Modest locker space.
- Water bottle refill.

### Lighting

- Recessed into ceilings and floors, in natural tones.
- Optimal lighting for posing, plus lots of natural light.

### Stats (from the list)

- Open 24/7, autonomous.
- 50 to 75 active users.
- ~~1000 m²~~: Roman says this number was made up. **Size comes from the Gym V2 massing**, not from this stat.

## References in the repo

| File | What it is | How to use it |
|---|---|---|
| `Gym Design.jpg` | AI exterior concept of the ravine, building and bridge | **Main reference** for site and architecture |
| `Gym Design (1).jpg` | Grid of AI interior mockups per zone | Vibe only. Roman says these do **not** reflect the actual design |
| `00_floor_program_sketch.png` / `Gym_1_floor_program.psd` | 4-floor program sketch (Aug 2025) | Room adjacency, as updated by this file |
| `The_Gym_v2_snapshot_2026-09-18.blend` | Hand-made massing | **Scale and proportions** source |
| `text_features_not_all_required.txt` | Full features and equipment wishlist | Pick from it |
| `01..07_*.png` | Renders of the Gym V2 blockout | Quick visual of the massing |

## Engineering notes for the water features *(proposed, to discuss)*

- **Floor 3 river window:**
  - Use structural laminated glass or acrylic in a reinforced concrete frame, designed for hydrostatic load at that depth plus flood level.
  - The real constraint is the **flood level**. The design river level and the 100-year flood level must both be set, and the building's openings must sit above flood level or have closure provisions.
- **Indoor stream:**
  - Use a controlled intake: a screened inlet with a sluice gate and a fixed weir that limits flow.
  - The stream runs in a stone channel and returns to the river through an **overflow/return channel that sits lower than the intake**, so it physically can't flood the room.
  - A shut-off gate is needed for floods and maintenance.
- **Floor 4 underwater windows:**
  - Use thick acrylic aquarium-style panels set in a concrete tank wall.
  - The whole lower level is a waterproofed concrete box (tanked/"white tank"), designed for uplift and lateral water/earth pressure, and keyed into the ravine rock.
- **Structure strategy:**
  - Floors 3 and 4 (and the retaining side of floor 2): reinforced concrete clad in stone.
  - Upper floors: timber, either glulam frame + CLT or heavy timber, with steel where the spans and cantilevers need it.
  - Bridge: steel or glulam truss, possibly expressed.
  - This matches the reference image: stone base, timber top.

## Decisions (Oct 10, 2026)

- Floor area: the 1000 m² stat is meaningless. Gym V2's massing sets the size.
- Wishlist: deferred. Structure first, features later.
- Floor heights: keep Gym V2's tall ceilings (about 4.9 to 5.6 m floor to floor). They can change if structure demands it.
- Bridge: a rustic, 1930s-feeling footbridge north of the building, part of the trail loop to the sauna.
- Stairs: one open spiral from F1 to F3; normal stairs from F3 to F4 near the north edge.
- Garage: yes. Small (a couple of cars), and it doubles as indoor bike parking.
- Daycare: east bank, north of WC/Reception, two floors over an extension of the garage foundation, fully code-compliant.
- Lounge link: **yes, it stays.** It's the enclosed lounge over the river and the only way from reception/daycare to the main gym. It's now **wider**, with **decks extending outside over the river**. **Sliding glass walls** open fully on nice days, so people can relax in the open air above the water. The river runs under it, between the gym (west wing in Gym V2) and reception/daycare (east wing).
- Cafe: it's the round counter in Gym V2's east wing (about 7.5 m across), replacing the sketch's kitchen. Think of an **airport-style circular island bar, but a cafe**: staff inside the ring, seating all around it.
- Waterfall: **directly under the rustic footbridge**, north of the building (matching the reference image). The river flows from there south past the gym wing.
- Gym V2's river and terrain are a rough placeholder. The ravine gets designed for real (see the site approach in README / next steps).
- River flows **north to south**. The falls drop south, under the rustic footbridge, with the water lip **at least 1 to 2 m below the bridge deck**. The bridge sits right over the falls or slightly upstream of them.
- **Arrival road:** a narrow Nordic forest road (about 1.5 lanes), clean black asphalt, **no road lines, no clutter**, like the forest roads in Finland and Sweden. It arrives at reception (east bank) and the garage tunnel.
- **Landscape scale:** much bigger than Gym V2's plot. It needs room for the 2-mile (about 3.2 km) trail loop on both banks and for aerial shots.
- **Landscape terrain is generated procedurally outside Blender**, with real erosion, then imported into Blender.
- **Gate:** we don't move on to the building interiors until the ravine, river, waterfall, road and foundations look right **in 3D** and Roman is happy with them. Landscape and foundations drive everything else. The building itself is mostly simple boxes.
- **Site: Elverum, Norway** (around 60.957 N, 11.374 E). Kartverket 1 m terrain, CC BY 4.0. It's a forested plateau, not mega-hilly, so the horizon reads as forest rather than being walled in by hills.
- **Surroundings are real, the ravine is ours.** The real terrain is kept for everything around the site. The real gorge is erased and replaced by a **parametric ravine** (centerline, depths, falls, pools) that we reshape artistically. Its shape rules (depth to width, wall angles, step-pool rhythm, meander) are **measured from the real Elverum gorge**, so it stays believable.
- **Daycare lower floor = walk-out onto a sunken play garden** (option A). A sheltered courtyard is excavated on the north side of the east wing at E2 level (−6.0), with terraced planting stepping back up to the forest floor. It gives the lower daycare floor daylight, a direct exit and a safe enclosed outdoor play area. Roman: "amazing and magical".
- **Garage at E2 is reached by the sub-terrain tunnel ramp** from the road (about 45–50 m of ramp for the 6 m drop), designed together with the road.
- **Falls position confirmed:** lip just north of the rustic bridge, dropping south into the plunge pool along the gym.
- **Sauna (outdoor badstue):** replaces Gym V2's cube.
  - **Location:** moved **upstream to y ≈ 95 on the west bank**, by a new **calm, widened dipping pool** in the stream. It's about 55 m above the falls lip, with a rock weir between them. The walk from the gym's north side is about 85 m, roughly a minute.
  - **Small and integrated with nature:** under 15 people.
    - One hot room for 10–12, a small changing room and an outdoor shower. About 5 × 8 m.
    - **Sod roof (torvtak)** and dark tarred timber.
    - Set partly into the bank: a low mound from the trail, opening to the stream with a window and a small deck over the pool.
  - **Mixed, swimwear on** (the Norwegian norm).
  - **Kulpen ("the pool"), the design (Roman, 2026-10-14):**
    - **From the trail (west)** it barely reads as a building: set into the bank, the sod roof runs down into the forest floor on the berm side; a dry-stacked granite chimney comes out of the grassy hump.
    - **To the water (east)** it opens: dark tarred board-on-board (style B), one big divided window at bench height looking at the pool and down to the weir.
    - **Porch** under a deep eave at the entry: robe hooks, sandal rack, firewood stacked against the wall.
    - **Deck** over the pool in Kebony (like the bridge decks), about 0.9 m above the water; granite slab steps down into the pool (no ladder), one blackened-steel handrail.
    - **Cold shower:** a split-log timber flume brings stream water to a tipping bucket at the deck edge (an echo of F3's nagashi-sōmen).
    - **Badestamp:** a wood-fired hot tub on the deck by the pool (Roman: "sure add the wood fired hot tub why not"). Hybrid like the sauna: its own wood stove, plus an electric heater that keeps it warm in between.
    - **Sequence inside:** porch, a small changing room (bench, hooks, towel shelf), the hot room, out onto the deck and into the pool.
    - **Hot room for 10–12:** U-shaped benches on two tiers all facing the window, the upper tier at window height, so everyone looks at the water.
    - **Heater: wood-fired but hybrid (Roman).** A big soapstone (kleberstein) mass heater, fired from the changing-room side (no ash or smoke in the hot room), with a small fire window glowing into the hot room. Electric elements in the same stone mass keep it hot for the 24/7, unstaffed hours; the wood fire is the ritual when someone lights it.
    - **Materials:** thermo-aspen walls and benches (warm honey-brown, a step darker than the main building, the earthy Fossen direction); slate floor with a drain and oak duckboards; an oak bucket and ladle with a brass rim; a blackened-steel heater guard.
    - **Light:** almost none. A warm line under each bench tier, the fire window, the daylight off the water.
    - **Size:** 5 × 8 m holds it: hot room ~4.4 × 3.8 inside, changing ~4.4 × 2.4, the porch under the eave.
    - **Process:** 2D layout first (like the locker rooms), then built like a stage-6 outbuilding: foundation, frame, envelope, interior.
    - **As built (first pass, 2026-10-14; renders `stage_6_ku_*`):**
      - 2D: `model/layouts/sauna.json` (`tools/sauna_layout.py`, the layout page `?name=sauna`). Floor +0.60, landing +0.58, lower deck −0.25, pool −1.42.
      - The west and north walls are concrete retaining walls (the berm leans on them); the east and porch walls are timber.
      - Roof: 27° torvtak, a gable over the porch, a hip to the north; the west + north planes carry on into the berm (1:1.6 past the walls). A tarred fascia and a torvvol log at the east eave, oak sarking seen from below.
      - Two dry-laid granite wing walls hold the mound's open ends (south of the porch, north of the east wall), stepping down with it.
      - Hot room: 12 seats on the upper tier, 10 on the lower; low warm lines under the seat fronts.
      - The forest is kept off the building, berm and decks (`sauna.keep_trees`).
- **Locker room back door:** a shared **sauna lobby** between the men's and women's locker rooms (F1, north side of the west wing), with robe hooks, a towel warmer, sandal racks and a key-card door.
- **Sauna path:** a lit stone path, about 2 m wide, with low bollards. The first stretch has **snow-melt heating**, so robes and sandals work in winter.
- **Indoor saunas too:** a men's and a women's sauna inside the locker rooms (plus the steam rooms). That's the quick everyday sauna; the badstue is the social, ritual one.
- **Garage looks out across the ravine** (as in the original sketch: "Garage (area for nice cars), Window"). The rock ledge between the east wing and the canyon is cut down along the garage stretch, so the garage's west wall stands on a rock shelf above the plunge pool. **Floor-to-ceiling glazing** looks straight across the water at the gym. The garage floor (E2) is about 2.8 m above the water.
- **Daycare lower floor:** glazed toward the sunken garden (walk-out). It stays solid toward the ravine for safety.
- **Trail:** a ~3.2 km (2-mile) loop around the upstream valley. It crosses the river at the rustic bridge and at a small timber footbridge far upstream, and passes the sauna. About 1.5 m wide, gentle, with low lights.
- **Trail is for running and walking** (not a winter ski lysløype). It stays about 1.5 m wide, as laid out (2.06 mi loop). A later polish pass can add drainage dips and culverts, plus dark-sky bollard lighting.
- **As column-free as possible:** no interior columns on any floor. Floors and roofs span wall to wall (23.1 m in the gym, 18.5 m in the east wing) on post-tensioned concrete beams (floors) and glulam beams (roofs). The tall floor-to-floor heights absorb the deeper beams.
- **Flood regulations are ignored for this build.**
- **Daycare = drop-in childcare** while parents train (not a full-day barnehage), but luxury: it must handle anything (babies to 12-year-olds) and everyone must be comfortable. It has age zones: a baby & toddler room, a kids' room, a parent & nursing room, a rest/sleep room, and active play opening onto the sunken garden. The current garden size is fine for drop-in.
- **Arrival is landscape, not a parking lot.** The road ends in a small drop-off loop around a planted island (one big old pine, boulders, moss), with 3 accessible spaces. The main entrance is an **entry meadow: soft grass and natural stepping stones**, with moss and boulder beds and no hard paving.
- **Parking is hidden:**
  - an **underground parking (~30 cars) under the entry meadow** (about 1 m of soil on its roof), drive-through to the east-wing garage, reached by the ramp tunnel off the road
  - plus a small **forest trailhead lot** (8 spaces, gravel, between kept trees) about 100 m east along the road, linked by a lit forest path
- **Bikes:**
  - A **covered bike shelter** (~30 bikes, e-bike charging, timber with a sod roof) at the south edge of the entry meadow, with stepping stones to the door.
  - **Underground bike + motorcycle parking** along the south wall of the east-wing garage (~40 bikes on two-tier racks, 6 motorcycle bays, bike wash + repair stand), a short walk to the core E lift/stairs up to reception.
- **Trailhead:** the 8-space gravel lot moved closer (x 99–120 along the road, ~50 m from the entrance). A **connector trail** runs north to the loop, and a **park-style trailhead sign** (log posts, small gable roof, illustrated map panel `terrain/assets/trail_map_v1.png`, made with gpt-image-2) stands at the trail start.
- **Outdoor garden terrace on the west side** (from Roman's sketch): a lawn garden between the two stair towers with moss/boulder beds and a big pine. It has a **timber training deck** off stretching & mobility with an **outdoor calisthenics rig** (pull-up bars at 3 heights, parallel bars), and a **path north along the back of the building into the sauna path and the trail**.
- **F2:** cardio halved (north half, river views); the south half is more machines (plate-loaded + cable).
- **The gym floors' finishes + light (Roman, 2026-10-14: serious gyms, not commercial; renders `stage_5_gym_*`):**
  - **F2:** the F1 hall's impact tiles; wood-wool acoustic panels on the soffit between the 1.1 m PT beams (fair-faced concrete); a mirror band 0.15-2.6 m along the whole west wall on a blackened-steel skirting, oak slats above it to the soffit; oak slats on the north + south walls; warm lime plaster round the river windows.
  - **F3 (the den):** the same near-black tiles, a 2.4 m dark turf sled lane, 20 m from the south wall (Roman 2026-10-26: the standard length; it was the full 46 m), charcoal wood wool between beams painted out charcoal, floor-to-ceiling mirror on the west wall's free-weight 3/4 (smoked oak on the strongman quarter), smoked oak slats north + south, charcoal plaster round the river window.
  - **Light:** continuous linear lines (flush opal, blackened profile) on the soffit between the beams, three per 7.7 m bay (two in the den), in runs that stop short of the spiral; the beams shield them from a lifter on a bench. F2 4000 K, the F1 hall 3500 K (as the gallery), the den 3000 K and lower. Wall-washers down every long west wall so the rooms read lit and deep. Focused pools over racks, platforms, the rig and the sled lane come with the equipment.
- **Bekken i hulen, the den's river (Roman, 2026-10-14: "the river comes into the space", zen, not jarring, for the locked-in floor; reworked 2026-10-17: "much more minimalistic ... the rocks form the base under the glass, right beneath it, then a super long slow waterfall, the water level is where the slit is"):**
  - The pool outside sits flat at -8.77, about 1 m above the F3 floor. The river glass now stands on a **base of split near-black granite in eight thin strata, wall to wall** (110-200 mm, each stone its own length and a touch in or out, tight joints, true flat ledges), each set back ~50 mm from the one below, so the base leans out ~0.45 m from the glass like the ravine's sheeted cliffs (five tall courses read as bleachers). The pool is 0.3 m deep, so the F3 slab is dropped under the strip (a 150 mm tank slab, `ST3-F3-den-tank`).
  - Between the glass and the top course a **dark slit runs the length of the window (42 m), exactly at the river's surface outside**, in front of the pilasters: the river skims in over the top course and **steps down the ledges in long thin sheets, a bead of water on every lip** (Roman 2026-10-17: clean it up, the edges and finishes looked janky). It doesn't need to be physically literal (Roman), but it is plausible: the slit is at the waterline, so only the top of the river comes in.
  - At its foot a **pool sunk flush along the wall** (1.42 m of water, dark honed granite coping, water 40-60 mm below it) over **black sand covered in near-black, wet-looking river stones**, up to fist size and packed so the bed is all stone (Roman: little stones on the bottom, not a plain material; then darker, bigger, black sand beach vibes, no light beige on this feature). The water is clear and neutral, not tea tinted, and the line light under the coping is a soft white, so nothing in the pool reads beige. It drifts south and **slides over a steel lip into an open slit across the floor** at the south end, the return to the river below the rock sill; a granite slab runs on from the slit to the wall.
  - Light: a warm line in the coping's lip, concealed grazers in the soffit washing down the wet ledges, a soft spot on the outfall slit.
  - Tried and replaced: a waist-high granite flume on trestles along the glass with a slate step-down to a floor basin (2026-10-14, read as a counter, blocked the window); a slit in one bay only with a chute between jointed cliff blocks (2026-10-17 first pass, not minimal enough); one draped rock skin under a full-length slit (second pass: the idea right, but it read as veined marble, the bed as a plain cream slab, loose edges at the ends and pilasters).
- **The spiral's ring + guards, water + wipes (Roman, 2026-10-14):** every round opening is wrapped in a blackened-steel fascia band (the cut floor layers + raw slab hidden) with a frameless glass guard in a steel shoe and an oak cap, open only where you step on/off (F2 at the tread level with the floor, F1 at the top); the floor tiles are cut along the real curve to meet it. The helix gets slim blackened-steel bars both sides, an oak handrail outside and a steel one inside (the well drops the full height). Water: the slate tap stations on the F2 + F3 end walls (F1 has Kilden). **Wipes + bin** (Roman's reference: a round brushed-stainless stand): a 320 x 920 satin stainless drum in one seamless shell, a wipe pulled up through the lid's grommet, a soft opening into a black liner, a slim oak band under the lid; nine placed for scale, repositioned with the equipment.
- **Floor 3 is "the den"**: a darker, locked-in vibe with a black rubber floor, dark ceiling and low warm pools of light.
  - **Free weights take 3/4 of the west wall** (34.65 m), which is **floor-to-ceiling mirror**. The doors on that stretch are flush mirror-clad.
  - Rows of flat/incline/decline benches face the mirror, with dumbbell racks along it.
  - Strongman takes the north quarter; the sled lane moved east next to the river edge.
- **Extra rooms dug into the rock along the gym's south face** (6 m deep, below grade):
  - **F2:** posing room + 3 private training pods
  - **F3:** altitude training room
  - **F4:** breathwork & mobility room
- **Grip & hangboard wall** (hangboards, pinch blocks, rings, campus rungs; no bouldering) on the den's south wall.
- **Equipment = real products Roman picked (2026-10-17), modelled by us** (`equipment/README.md`): every product he linked goes in (four different leg extensions, two standing calf raises: all of them); Life Fitness / Hammer Strength by default; the upper body as **a maze of interconnected modular cable towers** (PWR Play style, pulldown + row + crossover stations, pull-up bars on top for supersets) on one or more floors instead of rows of standalone machines.
- **Equipment: double up popular machines and plan islands** (freestanding dumbbell/cable racks with stations around them). Target normal gym density (~65–85 %), per `docs/FIT_STUDY.md`. That's 220 items, with every strength zone between 66 and 81 %.
- **Less spa (Roman: went overboard on the wishlist):** no massage or treatment rooms, no spa services, no cryo or infrared. What stays is the classic training recovery: a simple thermal setup on F4 (sauna, steam, hot/cold plunge), a recovery lounge (compression boots, loungers), and the outdoor sauna by the stream. Some of that could later move back into the locker rooms.
- **Game room (E2)** opens onto the ravine glass. It has **table tennis parallel to the river right on the glass** (the 'floating over the river' shot for clips), a classic 9-ft pool table, and a lounge corner with chairs and a coffee table. Only one table-tennis table fits comfortably, so there's one.
- **Public WCs** (reception): open, airport-style baffled entry with no door, full-height stalls inside, and an accessible WC with its own door.
- **Daycare toilets:** glass wall + open doorway, so staff have line of sight from the play space (safeguarding best practice rather than a strict code line); low stall screens for the kids.

- **The glass lifts: natural stone columns + glass (Roman, 2026-10-17: "natural stone columns with glass elevators, even though it is subterranean I have always liked that aesthetic"; all the lifts there are, rough split granite; "do not add another elevator ... we don't want one going through the middle of the floors"):**
  - The four lifts that exist get it: core W1 in the gym's west wall (F4, F3, F2, F1), the two express lifts from the locker rooms (F1) to the pool lobby (F4), core E from the garage (E2) to reception (E1). No new lift.
  - Every stop is a stone portal: two columns of split near-black granite (the den river's stone) in tall stacked blocks, floor up to a split granite lintel, wrapping the reveal and standing 140 mm proud of the wall. Between them a glass front: low-iron glass in slim blackened steel, centre-opening glass landing doors under a steel operator head, a honed granite threshold, brass call buttons on the column.
  - Behind the glass the shaft is lined in split granite from the pit to the top, grazed by warm light lines in its front corners and a light at every stop. The cab is glass on three sides in a blackened steel sling (stiles + crosshead), a honed granite floor, an opal ceiling, a brass handrail, glass car doors; T-rails, the counterweight (steel filler plates in a frame) on one side, the ropes up to a gearless machine with a brass ring. You see the cab and the counterweight pass.
  - The express lifts stay solid where they pass the gym floors (people in robes): glass only where they stop.
  - **Reception stays minimal** (Roman: "really doesn't need to be that grand ... just the entry of the door to the elevator, not the whole thing spilling out"): there it is only the door: no stone at all (Roman: "just not have the big blocks around the entrance ... a clean minimal edge"), a door-sized opening (1.2 x 2.4 m) with blackened steel jamb + head linings and a slim steel outline on the slats, the glass doors, the cab behind them; the slat wall untouched around it. The painting behind the desk shrank to 4.8 m to clear it.

- **F4, the pool hall (Roman, 2026-10-17: "blueish dark marble or tile ... then black tile and marble, and white only as accent, so it is bright enough but a little moody"; then: "that marble is super fucked ... just normal materials"; the east wall keeps its underwater windows, "as large as possible ... we want this space to be beyond that"):**
  - No marble. The deck is honed dark stone 600 x 1200; the west, north + south walls and the partitions facing the hall are deep ink-blue glazed tile (65 x 260, vertical stack, each tile its own glaze); the ceiling is charcoal wood wool between beams painted out.
  - **The river wall:** one huge window per 7.7 m bay between the pilasters (six, 6.8 m wide), from the pool's water line / the floor to 0.35 m under the ceiling: 300 mm structural acrylic onto the river and its bed. Black glazed tile 300 x 600 round them, the reveals lined in it. The river outside has a body now (teal murk, the far bank fading), not just a surface.
  - **The pool:** a true 25 m between the finished end walls (25.02 m, short-course legal), four 2.4 m lanes, 1.25 m deep at the steps falling gently to 1.5 m at the south end (a club depth: you can stand anywhere, deep enough for turns), a deep ink-blue glass mosaic basin with black lane lines + T-ends and targets, honed near-black stone coping flush with the deck over a hidden overflow grate, wide corner steps (near-black treads, white nosings) with a blackened steel rail. The white accents: the step nosings and one thin white stone line set in the deck round the pool.
  - **Light:** the pool lit from underwater along its west wall (it carries the room), one dimmed warm line per bay, wall-washers on the tile; nothing aimed at the river glass.
  - **Realistic water + night (Roman: realistic; at night the river mostly pitch black, only the bottom lit a little):** the river's water mostly absorbs (daylight still comes down through it), so at night the windows go near black, mirrors of the lit hall; low lights on the riverbed at the wall's foot, one per bay, light only a patch of bed. Caustic light nets on the pool's floor + walls. (A ceiling shimmer was tried and taken out: it read as a decorative panel.)
  - **The deck floor** (Roman: "the floor looks weird and flat"): real flamed granite (Poly Haven granite_tile_03 with its baked tile grid taken out, tools/assets.py `derive_gridless`), cooled to blue-charcoal, satin, 600 x 1200 slabs with visible joints.
  - **Detail pass:** round "eclipse" wall lights (a plaster disc, a dark disc, a warm halo) on the lobby + deck walls; bird-of-paradise plants in near-black stone pots in the lobby, between the lounger pairs and in the recovery lounge.
  - **The rooms round it (Roman 2026-10-17: "finishing off F4"):**
    - **Pool lobby:** out of the express lifts in your robe: a towel shelf + a towel warmer on the west wall, the robe wall (hooks, fresh robes, sandals) on the thermal suite's wall, a stone bench and a water tap between the lifts, used-towel bins. Open onto the deck.
    - **West deck:** twelve loungers in pairs facing the pool (blackened steel sled, oiled oak slats, charcoal cushions, a rolled towel), a little granite table between each pair.
    - **Recovery lounge** (Roman: "look up actual reference images"; after Remedy Place LA's lounge beds, refs in `reference/f4_recovery/`): grey Venetian plaster walls, smoked oak boards; five bays along the plant room wall divided by floor-to-ceiling charcoal velvet curtains on ceiling tracks, in each a charcoal velvet daybed (channel-tufted back, a half-round foot, a recessed plinth with a warm glow under it) with the air-compression boots laid on it, a slim articulated reading light, an opal globe on a long cord, a thin black side table with a glass of water, a small plant, the boots' pump. No ceiling lines over it. The plant room's door moved to the south deck (staff don't cross the lounge).
    - **Thermal suite** (black glazed tile, the pool hall's ink going black where it is hot and wet), its door from the west deck, a few steps from the lobby (2026-11-06: the stair moved out of the suite, the sauna took its corner): the sauna in the north-west corner (thermo-aspen, bronze glass front, two tiers, an electric soapstone heater: no fire underground), the steam room beside it sharing a wall, rinse showers on the north wall, a stone bench (all ink mosaic, a ceiling falling to the back, L benches, clear glass front), and **the cold + hot plunge side by side on the river window**, sunk through the raft with a 0.45 m black stone kerb (the window's sill), the hot one misting. The W3 exit stair's door lands in the suite: its landing stays clear.
    - **Breathwork room** (south annex, off the recovery lounge): wool carpet, charcoal plaster, charcoal wood wool; eight mats in a ring, feet to the middle; a warm wash up the long walls from slots in the floor. Its door moved off the plant room wall.
    - **Pool store:** the rest of the south annex, off the south deck.

## Exterior style: LOCKED (2026-10-11, stage 2)

**Direction B: dark tarred timber + sod roofs.** Roman picked it ("really clean").
- **Walls:** black-stained / tarred timber cladding (vertical boards), with a stone plinth at the base.
- **Roofs:** flat **sod / green roofs** on every roof (main wings, lounge bridge, annexes, bike shelter, W3 exit), thin dark roof edges, eaves kept.
- **Windows:** **divided glazing, not giant single panes.** Big openings broken into a rhythm of narrower panes with dark mullions, deep-set in the timber. Roman likes this explicitly.
- **Details:** weathered oak accents (soffits, doors, benches), dark metal.
- **Reference images:** `docs/style/bdarksod_gorge.jpg`, `bdarksod_aerial.jpg`, `bdarksod_arrival.jpg` (+ the full sheet `docs/style/style_options_v1.jpg`).
- Fits the sauna (already tarred timber + sod roof): the whole site reads as one family.

## Structure decisions (2026-10-11, stage 3)

Roman: "do whatever will look the best and sleekest for the design language", and keep the roof overhang.
- **2.5 m roof overhang is part of the real structure now:** CLT roofs run past the facades on tapered glulam beam tails; the wings and the lounge share one thin roof plane.
- **Lounge bridge floor = dark steel girders under the deck, not trusses**, so the sliding glass walls open fully with only slim posts in the glass lines.
- **Spiral = open helix, no centre post** (steel stringers, oak treads).

## Envelope decisions (2026-10-11, stage 4)

Read off the style-B references and built for real (`tools/envelope.py`):
- **Glass where it's open, black timber where it's private.** Changing rooms, wet zones, WCs, staff and nursing rooms get solid black board-on-board walls with a high obscured clerestory band; everything else is divided glass.
- Facade glulam posts are black-stained (dark posts in the references); the roof beams, their tails and the oak soffits stay warm.
- Stone plinth on every concrete face that shows above ground, incl. the river wall from the riverbed up.
- Sunken garden stays as designed: at the east end of the daycare's lower floor the terraced bank rises in front of the last glass bays (Roman: fine as is).

## Interior direction: LOCKED (2026-10-11, stage 5, reception first)

Roman: light floors, light ceilings, light walls, wooden slat walls; "only dark should be the walls by the windows, the frames". Liked the result: "super clean".
- **Floor:** white-oiled oak boards, 220 mm wide, 1.8 to 2.4 m long, on screed with underfloor heating; light honed stone at the entrance (2.5 m deep).
- **Ceiling:** pale oak acoustic slats (45 x 20 mm at 65 mm, on black felt) between the exposed pale spruce glulam beams.
- **Feature walls:** vertical oak slats on black battens (the core walls behind the reception desk and towards the cafe).
- **Other walls:** smooth warm-white lime plaster.
- **Dark only at the windows:** black window frames and the black facade band above the glass, inside as outside.
- Palette lives in `tools/interior.py` (`PALETTES["L"]`); renders `construction/renders/stage_5_rec_*`.
- **Ceiling (updated):** undulating pale ash baffle ceiling (30 mm fins at 110 mm, depth waving 60 to 320 mm) between the glulam beams, replacing the flat slats.
- **Furniture:** oiled walnut frames (contrast to the oak floor), oat wool, cognac leather, sheepskin; cushions rake back; minimal Nordic mid-century. All designed in `construction/furniture.py`.
- **Art:** the reception painting is a gpt-image-2 oil (`docs/art/artvalleyoil_0.png`) on a stretched canvas with a procedural linen weave, in an oak float frame. Green comes from art and the forest views.
- **Lighting:** no pendants in front of art; slim blackened-steel wall lights, downlights, soft wall-washers; every fitting is a real light source.
- **Entrance:** the vestibule (vindfang) stands outside under the eave; the facade doors are its inner doors.
- **Primary metal: blackened, waxed steel (option D)** for window frames, posts, girders, lift doors, hardware: uneven blue-black and smoky grey, mill-scale streaks, satin wax. **Brass only as small accents** (pulls, call plates, thin inlays); no whole component in brass or bronze (Roman, 2026-10-11).

### Wet rooms: WCs, locker rooms, showers (2026-10-12, Roman: "do whatever is best")
The reception language carried into the wet rooms. Wood stays where it doesn't get wet; stone and glazed tile take over where it does.
- **Floor:** the light honed stone, in 600 x 600 slabs laid in stack bond (slip-rated finish R10, and R11 in showers), falling to linear drains in the showers.
- **Walls:** handmade-look glazed tile in a warm chalk white, 65 x 260 laid vertically in stack bond (it echoes the oak slats), to 2.6 m on every wall. Warm-white lime plaster above.
- **Cubicles:** oak boxes standing in the tall room: floor to 2.6 m, closed to the floor, with a lid, faced in vertical oak staves (the slat language) and flush doors with shadow gaps. They are "full height" by having their own lid, so the 5.5 m room above stays open to the clerestory light. Each one has its own light.
- **Vanities:** a long honed-stone trough on the wall, wall-mounted blackened-steel spouts, a full-length mirror in a slim oak frame, and a linear light above it.
- **Ceramics** are white, and grab rails, flush plates and roll holders are blackened steel. Brass is used only for the small door pulls.
- **Public WCs, reworked (Roman, 2026-10-12: they felt odd, with no way to tell if a cell was free):**
  - **Ceiling:** an oak slat ceiling at 2.75 m (the top of the solid facade wall) closes the 5.5 m void, with a plasterboard lid above for extract air. The cells now run floor to ceiling as true full-height cubicles, and the tile runs to the ceiling.
  - **Layout (Roman: no slivers, no doors at 90 deg, doors outward):** one continuous run of cells per room on the long wall, flush from the north wall, every door on the same face, all opening outward into the aisle. The accessible WC is the widest cell of the same run (2.4 x 1.8 m, its pan 0.5 m off the side wall with a fixed rail, a fold-up rail and 0.9 m of transfer space, a basin with knee space, a mirror, soap, towels, a bin, a fold-down changing table, a hook, and an emergency pull cord with a reset button). The cleaner's closet (slop sink, shelves, mops) sits flush in the opposite corner.
  - **Cells:** one flush fluted oak face, each door a 40 mm fluted leaf in a shadow-gap frame. The door's thumb-turn indicator alone shows green (ledig) or red (opptatt): no numbers and no extra lights. Inside each cell: wall-hung WC with flush plate, roll on its holder, spare roll + phone shelf, brush, sanitary bin, seat-cleaner dispenser and coat hook. The accessible door carries the wheelchair + baby-changing pictograms over it.
  - **Urinals:** splash-free "Nautilus" shells (U. Waterloo / PNAS Nexus research: a curved inner wall keeps the stream under the ~30 deg critical angle where splash-back almost disappears), with touch-free flush sensors. Tall oak privacy screens hang between them, and one urinal is at child height.
  - **Lighting:** recessed lights in the slat ceiling, plus a light in every cell.
- **Every public WC room** has its own accessible WC (2.5 x 2.4 m, its own door, fold-down changing table) and a cleaner's cupboard.
- **Locker rooms (F1, later):** the same floor and tile in the wet zones. The changing rooms get oak slat walls, oak lockers and walnut benches, as in the reception.

### Daycare: playful, still Nordic (2026-10-12, Roman: "more playful and colorful decorations and vibes")
The light shell stays: oak floor, ash ceiling, plaster. Play and colour come from things at child height:
- **Colour:** a soft Nordic set (lingonberry, cloudberry yellow, moss, fjord blue, heather), in wool felt, linoleum tops, cushions, cubbies and art. It's never the walls, and never primary plastic colours.
- **Rounded oak furniture** at child height, a play loft or "tree house" built from oak (the rooms are 5.5 m tall), felt cloud acoustic panels, and generated forest-animal art at a child's eye level.
- **Wardrobe** with named cubbies and drying cabinets, in oak with coloured felt backs.
- **Toddler zone (0-3), the high-effort one (Roman):** references were Råå day care (Dorte Mandrup), Kočevje kindergarten's built-in nooks, Kéré's Kinderoase, and Montessori + Pikler practice.
  - **Kronen**, the structural piece: an oval oak sunburst canopy (6 x 4.6 m, 72 radial fins deepening to the rim) hung at 2.75 m from the roof, with a glowing linen oculus. It gives the toddlers their own low sky in the 5.5 m room.
  - **The nest** under it: a stepped oak amphitheatre with felt-topped tiers and a soft felt pit full of cushions, with a gentle ramp in for crawlers.
  - a cushioned **window nest** along the forest glass with a low rail, for watching birds
  - a Pikler arch with a ramp
  - a low Montessori mirror with a pull-up barre under the moose painting
  - sensory panels (bead maze, spinners, textures, peekaboo flaps)
  - a low oval snack table with toddler chairs
- **Sanitation everywhere (Roman: that level of detail):**
  - every WC cell: a sanitary pedal bin and a toilet brush
  - every basin: a wall soap dispenser, with a paper-towel dispenser and a 60 l waste bin beside every vanity
  - changing units: a sealed nappy bin, glove boxes, a disposable liner roll, a wipes shelf and soap
  - children's WCs: low roll holders, with brushes kept out of reach
  - hand sanitiser at the entrances, the daycare door, the toddler zone and the garden doors
  - kildesortering (waste sorting) in the cafe and the staff room
- **Baseline detail everywhere (Roman, 2026-10-12: the daycare's level of detail is the bare minimum before the final styling):**
  - **Reception:** the desk is fitted out: two staff monitors on the worktop behind the desk front, keyboards, a phone, drawer pedestals, a card terminal angled to the customer, a check-in tablet and a member-card tray. There's also a coat stand with an umbrella stand, a reading lamp and magazines in the waiting nook.
  - **Safety:** a safety point with an AED (hjertestarter), an extinguisher and a first-aid kit (one on each floor of the daycare), and lit exit signs over every exit.
  - **Wayfinding:** oak signs with burnt-in Norwegian + English text (toilets, gym, daycare, lift).
  - **Public WCs:** an emergency pull cord in the accessible WCs, floor drains, amenity trays on the vanities (period products in the women's), and baffles slatted on both faces.
  - **Cafe:**
    - on the tables: a tealight, a carafe with glasses and a menu card on every table
    - a water, glasses and cutlery station with waste sorting in its base
    - menu boards and cups on the bar, bag hooks under it, and a card terminal
    - two high chairs, and downlights over the tables
  - **Services:** sprinklers and smoke detectors in every ceiling (109 points across E1 and E2).
  - **Furniture joints:** stretchers and footrests are joined to the legs at their real height (the cafe chairs had floating stretchers).
- **Cafe rethink (Roman, 2026-10-12: less "IKEA cafe", more meeting people and watching the view):**
  - **Removed:** the 11 m window counter with its 15 stools, six of the eight dining tables, the communal table, and the bar stools on the side facing the lounge.
  - **Steinringen, the centrepiece:** a built-in curved oak banquette with wool cushions (open in two places) around a flyttblokk, a glacial granite boulder with a sawn, gridded granite top.
  - **Elva:** a suspended sculpture of the river overhead, about 230 fins standing across the current like ripples.
    - The water runs glacier teal, mist and fjord blue, with oak glints at the bank.
    - Every fin has a polished brass tip, and nine mirror-steel trout and grayling swim upstream.
  - **View lounge along the south glass:** pairs of low lounge chairs with side tables on round rugs.
  - **East glass:** two conversation groups (a sofa, two lounge chairs and a coffee table on a rug).
  - **Kept:** two tables for four for people who want to eat at a table. (The north-west sofa corner went on 2026-10-12: the members' gates stand at the bridge mouth, see "Lounge bridge".)
  - **WC wall:** oak slats like the core, blackened-steel portal frames, and pictograms (steel plates with brass figures) instead of text signs. The gym, daycare and lift signs are pictograms too.
- **Sunken garden: no fence along the top** (Roman, 2026-10-12). The terraces run straight out into the forest.
- **Lower floor (E2):** the active-play room opens onto the garden through a pair of glass doors. It has a bouldering wall with a crash mat, ribbevegg (wall bars), two felt nest swings hung from the beam, soft play and a balance beam. By the garden door there's a mudroom with a boot-wash trough, cubbies and drying cabinets.
- **Sleep room (Roman: no bunks):** a wall-to-wall wool carpet with sleeping mats and blankets, so children sleep where they like. Spare mats live on a low shelf, and a fibre-optic star canopy hangs overhead.
- **Also in the lower play room (Roman):**
  - a foam fortress of felt-covered foam blocks to build, knock down and throw
  - a wheels corner with balance bikes, caster boards (RipStik), tricycles and a rack for them and the helmets. There are two more tricycles out on the garden loop
  - my pick: a lekebakke, a rounded felt ridge in contour-stripe bands with an arched crawl tunnel running straight through it
  - floor games inlaid in linoleum (Roman: the floor was bleak): a fjord-blue race track looping round the fortress and the hill, with oat edge lines, a dashed centre line, a checkered start line and chevrons; and a numbered hopscotch
  - on the north wall beside the climbing wall: a music wall (oak xylophone, chimes, felt drums, rain stick) and a low safety mirror with a barre; in front of it a balance trail (zig-zag beams, stepping pods, wobble board)
  - the upper walls carry tall wool-felt banners (sun, mountains, spruce, waves, moon + star appliqué, swallowtail hems, oak rods), and two strings of felt pennant bunting swag across the room over the race track
  - foam blocks have soft rounded edges and sit slightly off, as if stacked by hand
  - the nest swings have a woven rope net (not a solid disc), and the lower floor's downlights are soft-edged, so there are no hard dark spots on the floor
- **Tube slide down the round stair (Roman):**
  - a 660 mm tube spiralling inside the stair's eye from the upper floor to the play room (about 2 turns at roughly 24°)
  - the lower half is brushed stainless and the upper half clear polycarbonate
  - steel flanges, and hangers up to the stair's inner stringer
  - three rescue hatches on the stair side, each opposite a lockable gate in the inner balustrade, placed where an adult on the treads stands level with the tube
  - an oak bridge with guards from the floor to the entry hood, and a run-out with a landing mat
  - the stair's eye is widened to 1.45 m radius for it; the treads stay 1.1 m wide
- **Polish pass (Roman: things need to make sense and be intentional):**
  - The round stair moved 1 m north-east and turned. Its top step used to land on the staff-room door, with the floor guard almost touching that wall. Now the top step lands facing north into the play room and the bottom step faces the open lower floor. There's 1.9 m clear in front of the staff door, and the tube slide starts from a bridge on the west side and runs out north on the lower floor.
  - The staff room is not a privacy room: it gets divided glass to the west forest. Its toilet is a real walled, tiled room with a door (not a freestanding booth), and the room also has a kitchenette on the south wall, oak staff lockers, and the table by the window.
  - Upstairs line between the age zones: the tree house moved east of the stair and the craft tables west. The forest painting faces the open floor, the tree-house slide comes down beside a low shelf, and the toddler gate is at the south end by the children's WC.
- **Stair opening framed properly (Roman caught it):** beam B-9 now stops at a trimmer beam beside the round opening, and the lower ceiling is cut round the stairwell and the trimmer.
- **Children's WC on both floors:** the lower one sits directly under the upper one, opening off the play room.
- **Pram store:** pram parking, an outdoor-gear wall with rain suits and boots, and drying cabinets.
- **Garden (barnehage practice):**
  - by the door, for the youngest: a sandbox with a sit-on oak edge, and a vognskur where toddlers nap outdoors in their prams
  - a mud kitchen and a lekehus (the building in miniature: tarred boards and a sod roof)
  - a tricycle loop around a picnic table for lunch outdoors
  - swings (a nest swing and a seat swing)
  - a gapahuk facing the bålplass (fire pit) with log seats
  - a freestanding slide off the terrace edge with a stair beside it
  - stepping stumps along the west terrace

### Lounge bridge + decks (2026-10-12, Roman: "pretty minimal ... it should really be a passthrough space as you enter the grand gym"; "really high levels of thoughtfulness and detail")

- **Members' gates (Roman: yes, automatic; the phone is the key):** speed gates on the column line where the cafe meets the bridge (x 12.0).
  - Phone tap (NFC / BLE) on a brass-ringed reader in each cabinet's oak top: entry readers at the cafe end on the walker's right, exit readers at the gym end.
  - Column D12 is the spine of the bank. Each side has a 650 mm lane and a 1000 mm lane (wheelchairs, prams, kit), giving 4 lanes in all.
  - Cabinets: slim blackened steel with white-oiled oak tops and glass swing wings to 1.2 m. The lane lights glow green when a lane is open.
  - Frameless 1.2 m glass closes the rest of the line to the glass walls, set in a floor channel so only a 35 mm steel cover shows.
  - Fail-safe: the wings swing open on a fire alarm (the bridge is an escape route), and there's a green emergency release on the column on both sides.
  - Both decks are only reachable from the bridge, so they sit on the members' side. The cafe's north-west sofa corner was removed so people walk straight off the gates; Steinringen beside the gates is the meeting point.
- **Laksetrappa (the salmon ladder), the one feature inside:**
  - a flowing ladder of light hung down the middle of the bridge
  - two rails of steam-bent, white-oiled solid oak grow out of the slat ceiling at both ends, dip to 3.4 to 4.2 m (under the beams), sway in plan and roll round each other as they go
  - about 50 rungs of opal light (2700 K) with thin brass collars, one every 0.3 m
  - three mirror-steel trout leap up it towards the gym: Elva's fish swim upstream to the bridge, and the ladder carries them on
  - hung on 1.5 mm steel wires from the glulam beams and through the slats to the CLT
  - **Two side ladders (Roman: "draw you in", symmetric):** the same style, one shape mirrored either side. Each starts wide (1.2 m), high and flat over the outer bay at the cafe end, then sweeps in towards the middle one on the way to the gym, tapering to 0.3 m, dropping and rolling over (inner rail down). All three lines converge into the gym. A guard in `tools/furnish.py` checks that every ladder stays under the roof beams.
  - **No rugs:** åkle-pattern rugs down the middle were tried and rejected (Roman: out of place). The oak runs clear.
- **Glass in the floor:** two mirrored rows of nine 1.0 m walk-on glass panels running east-west, one each side of the walkway, at 1.6 m centres.
  - Each row sits mid-bay between two steel girders, so nothing structural crosses the view about 8.8 m down to the river.
  - The openings are cast into the deck slab. Each panel has a 20 mm blackened-steel rim flush with the oak and laminated low-iron glass (3 x 12 mm plus an 8 mm top ply), fully clear with an anti-reflective coating. Roman wants to see the river, so there's no anti-slip frit (code doesn't matter here), and the AR coating stops the bright ceiling from mirroring over the dark gorge.
  - Below the glass, a blackened-steel sleeve lines the opening down to the soffit.
- **Shell:**
  - **Floor:** white-oiled oak boards running east-west (they lead on to the gym), rising 1:150 from the gym (0.00) to the cafe (0.12). A blackened-steel threshold marks where the bridge oak meets the cafe oak.
  - **Ceiling:** oak acoustic slats along the bridge on black felt, stopping at each of the five glulam beams. No wave here, so the ladder reads.
  - **Header band** over the glass: dark inside, as in the cafe.
- **Inside, only two benches:** backless walnut planks on blackened-steel sleds in the outer bays, one facing the falls and one the gorge downstream.
- **The glass walls open fully (Roman: sliding, mechanically correct):** a frameless slide-and-turn system (as Sunflex SF25 / Solarlux SL 25).
  - 20 panels per side of 10 mm toughened low-iron glass, about 0.91 x 2.72 m (~65 kg) each.
  - Each panel rides on two stainless rollers in a drained floor track recessed flush in the oak, guided at the top by a blackened-steel beam.
  - The posts stand in the old glass line, so the track runs just inside them and the panels pass them. Only the fixed clerestory (3.0 to 4.0 m) stays in the post line.
  - The floor's 1:150 rise is followed by the track and the guide alike, parallel, so every panel is identical. The guide beam is level on top and tapers below.
  - Downhill pull on a panel is about 8 N against about 25 N to break it away, so panels stay where they're left. Floor bolts lock them shut.
  - To open, each panel slides to its end, swings 90° inward and parks: two stacks of ten in the corners, each about 0.45 m along the wall and 0.91 m into the room.
  - The end panel at each corner is hinged to its jamb as the everyday door.
  - Outside the track, a drained grating runs to the deck.
  - `model.interior.bridge_walls` sets the state; the renders show the north side open and the south side shut.
- **Decks:**
  - **Surface:** Kebony boards weathered silver, running east-west, on pedestals over a waterproofing membrane. The deck sits 15 mm below the bridge floor, with a slot drain along each threshold (level access).
  - **North deck (the falls view):** two outdoor versions of the cafe's sofa group, each with the sofa's back to the glass, a honed-granite low table (the boulder's stone) and two chairs. One group sits on the falls' axis. Three standing tables (oiled oak on steel, footrest ring, bag hook, tealight) stand at the balustrade between the groups.
  - **South deck (the sun deck, 2.7 m deep):** two sofas facing the sun and the downstream gorge, each with a granite side table, plus three standing tables at the balustrade.
  - **Outdoor furniture:** the cafe's forms in oiled oak with oat outdoor canvas. Sheepskins, a wool pledd on each sofa arm and a basket of wool blankets by each sofa.
  - **Under the eave:** infrared heaters over the sofas, and downlights in the oak soffit.
- **Services:** sprinklers and smoke detectors mid-bay in the slat ceiling, and lit exit signs hung from the end beams.

### The gallery: where the bridge becomes the gym (2026-10-12, Roman: "be thoughtful to how the locker rooms will work ... as the bridge transitions it then becomes the gym, so proper gym flooring, different lighting, different vibe")

- **Kilden (the spring) on the bridge axis:** walking off the bridge you used to look straight into the men's doorway. Now you look at Kilden.
  - **Natural, rough stone** (Roman: not the synthetic look): a 1.6 m niche whose back and sides are dry-stacked riven slate (Norwegian tørrmur in a dark Otta-like blue-grey). Every slab is its own cleft piece, a little proud or shy of the next, with open dark joints, under a split granite lintel.
  - The water comes out from under one projecting stone at 2.2 m and runs down the faces of the slabs into the trough. The trough is one hewn granite block with split faces outside; only its basin is honed.
  - A sensor bottle filler over a steel grate and a drinking spout (the locker list's water refill). "KILDEN" is inlaid in brass, and a hidden light under the lintel grazes the wet stone.
  - The story runs through the building: Elva (the river) in the cafe, the salmon ladder on the bridge, the spring where the gym begins.
  - The pump, filter and chiller sit in a box behind it, in the men's room.
- **Locker entries, re-planned (tools/layout_v1.py + partitions.py `PLACE`):** two 1.5 m entries flank Kilden, mirror-symmetric about the bridge axis, each in a blackened-steel portal with its pictogram on the outer side.
  - The women's entry falls on the men's frontage, so a 2.8 x 1.9 m vestibule taken from the men's room turns north into the women's room. It's private by its geometry.
  - The men's entry has an oak baffle 2 m in.
- **The gym begins at a blackened-steel threshold** on the facade line, where the bridge oak ends.
  - **Floor:** premium interlocking impact tiles, as luxury and commercial gyms use (Roman). They are 30 mm thick, 1.0 x 1.0 m, with a dense EPDM wear layer, near-black with about 8 % grey and oat fleck, over an SBR base on hidden connectors (cf. SPORTEC Style at Third Space). Each tile has eased edges and a tight dark seam, on an acoustic underlay. They run through the gallery and the whole F1 hall.
  - **Ceiling:** wood-wool acoustic panels (600 x 1200 x 35, natural) between the glulam beams.
  - **Light:** recessed 3500 K linear lines in the ceiling, crisper than the bridge's 2700 K, plus a floor-recessed grazer at the foot of the oak slat wall (VISION: light recessed in ceilings and floors).
  - **The wall:** the oak slats run to the beams' soffit (4.34), with warm plaster above.
- **Still to do in the gallery and lockers:** the locker rooms themselves, and the F1 hall's equipment and lighting.

### Locker rooms: hygiene zoning (2026-10-12, Roman: "my nightmare is for the washing areas to give off the vibe that the floor and space is mixing with the floor and germs of a bathroom, which so many gyms mess up")

- **Toilets never share a floor with the washing.** Each wet zone is split in two:
  - **The wash zone:** Fossen, showers, the onsen wash places, grooming and vanities. It is barefoot and clean, and entered only through its two openings from the changing room.
  - **A walled WC room:** its own floor, drain and extract (at negative pressure), and handwash inside so you wash before you leave.
- **The men's urinals** sit in their own enclosed urinal room with its own drain, inside the WC room.
- **The WC room's door** opens off the arrival nook, in the stone shoe zone before the shoes-off line. Gym users in shoes reach a toilet without entering the barefoot zone.
  - It's a hands-free automatic sliding door: hygiene is a reason a door is needed.
  - Toilet slippers wait at the door (the onsen habit), so bare feet never touch the WC floor.
- **Plumbing:** the WC rooms are stacked at the same position in both wings (x -19.4 .. -11.6), beside the wash zones' wet walls.
- **Hygiene tech (Roman, 2026-10-13: robots that keep cleaning, sanitise your shoes as you walk in, technology that keeps the floors clean):**
  - **Vaskebjørn (the raccoon, literally "wash bear"):** little cleaning robots, 420 mm cubes with oiled oak side panels, a blackened-steel chassis, a grey rubber bumper skirt and a smoked-glass face band with two soft round LED eyes (Wall-E, but realistic and natural).
    - One per zone, and they never cross zones: a lingon ring for the WC rooms, fjord blue for the wash zones (the hospital colour code).
    - Each lives in its own dock (WC rooms: a floor flap into the cleaner's cupboard, which auto-empties and refills it; wash zones: a garage under the vanity).
    - They clean when the zone is empty (occupancy sensors), keep to the walls, and go home when someone comes in.
  - **UV-C sole plates** (walk over them and the soles are sanitised) at both ways in from the gallery and outside each WC door.
  - **Toilet slippers** in a UV-C cabinet, sanitised between users.
  - **Far-UVC ceiling lamps** (222 nm, safe with people present) in the WC rooms, and self-cleaning photocatalytic tile laid to falls.
- **Plan:** the 2D layout is in `blueprint/layout.html` / `model/layouts/lockers.json`. (The floor stream described while planning was replaced by wall waterfalls, below.)

### Locker rooms: wall waterfalls + the changing rooms in 3D (2026-10-13)

- **No floor water** (Roman: it cut across the doorways). The stream, its spring basins, the pool and the bridge slabs are gone, and nothing is cut into the floors.
- **Wall waterfalls instead** (Roman: water flowing over the surface of the wall from the ceiling, plants at the bottom; static for now).
  - Three on each wall between a changing room and its wash zone, two flanking the openings and one between them: water - door - water - door - water. The openings were re-spaced for that.
  - Each is a face of cleft dark slate in a blackened-steel frame. Water sheets down it from a slot in a steel head at the ceiling into a catch channel, with a light under the head grazing the water.
  - At the foot, an empty honed-granite planter trough with its soil. **The plants come at the very end** (Roman wants to put real time into them).
  - 300 mm deep in all; the men's aisle stays 1.52 m clear in front of them.
- **The changing rooms (phase 2):**
  - **The oak block:** white-oiled oak flutes on black felt, floor to ceiling, with three full-height mouths into the round locker rooms.
  - **Inside each round room:** 18 full-height oak lockers on the curve. Each has a finger-pull groove, a phone reader (the phone is the key, as at the gates; it glows on your own door) and a small chip of the room's glass. An oak band runs above the lockers to the ceiling, the glowing oculus is overhead, and a walnut + wool round seat sits in the middle.
  - **Around the room:** towel-return slots in the block's aisle face; the oak screen on the shoes-off line, with the shoe bench and shoe cubbies beside the aisle mouth; fresh towels; the grooming bar (mirror, hair dryers, oak counter) on the block's west end.
  - **Floor and doors:** UV-C sole plates; the WC room's hands-free sliding oak door; the express-lift doors; the glass doors to the sauna lobby.
- **No numbers, colour** (Roman: numbers are lame; colour, stained glass at the top):
  - Each round room has its own colour: **Multe** (cloudberry amber, nearest the entry), **Mose** (moss), **Fjord** (blue). The app says "your locker is in Mose".
  - A band of hand-cut stained glass in blackened-steel cames across the top of each mouth, softly glowing: seen down the aisle, the colour leads you to your room. The same glass as a chip on every door.
- **Zen light** (Roman: not too bright, a zen vibe so you can lock in): low warm pools, the textures and water carry the room. The oculi are a soft glow, not a skylight; a warm line under every run of lockers and under each round seat (they float); the waterfalls are the brightest thing in a room.
- **The lockers inside:** a wedge (wider at the back), oak dividers, a wool-felt back with a vent slot, a hat shelf with a warm LED strip that comes on when the door opens, a Qi pad, a front-to-back rail with slim oak hangers, a slatted shoe shelf, hooks; a mirror and a hook inside the door.
- **Touches:**
  - **Grooming bar:** a mirror floating on a halo of warm light, dryers standing in steel holsters, a slate tray per place (amber bottles with brass pumps, an oak comb, cotton pads), walnut and leather stools.
  - **Onsen wash places:** low slatted oak screens (light and air pass), a slate splashback, a warm light under the shelf.
  - **Water stations:** a slate panel in a steel frame, a chilled tap (no cups: Roman 2026-10-18 found them low-brow; bring your own bottle). One in each changing room and one in the sauna lobby.
- **The wash zones' light** (Roman: tackle the flat wash zones):
  - An open oak slat canopy at 3.05 m over each wash zone, two-thirds open: the clerestory daylight still comes in, filtered and dappled (light through trees), and the tall wet room gets an intimate height.
  - A blackened-steel "eyelid" sconce over each onsen wash place, a warm pool on the shelf and the stool; general wall lights turned down.
  - A warm line at the foot of every shower front (the doors float, like the lockers).
  - Fossen: a narrow light grazing down the slate; the falling water is real water (clear, streaked, it bends the stone behind), and the floor is wet where it lands.
- **Fossen as a grotto** (Roman: more stylised and zen, darker, earthier):
  - The sides are lined in dark earthy stone stacked in rough horizontal courses, full height; the back stays vertical cleft slate, the face of the water.
  - A low lid of walnut slats at 2.6, the rain head set into it; a blackened-steel frame at the mouth.
  - Underfoot, dark honed slate with a flush band of wet river pebbles where the water lands; a hewn stone block to sit on.
  - Light only on the water, low.
  - **Built in, not an asset** (Roman: it felt stuck in there like an asset): no steel frame. The same stone wraps the whole west end wall of each wash zone up to the canopy line, Fossen's sides rise to that line with a stone lintel over its walnut lid, and it is its full 2.1 / 1.9 m deep (a short stone passage in). It reads as a niche carved into a stone end of the room.
  - **Sauna lobby:** fresh robes rolled on an oak shelf, hooks free for your own robe; a birch log store with a bucket and ladle; an oak duckboard at the door out.

### The gym WCs, F2-F4 (2026-10-18, Roman: "a little bit of a darker aesthetic ... more efficient but still really clean and private"; "fully separate men's and women's"; the pool one "so people don't slip"; "a robot on each"; then: "make more spacious ... those doors would hit people", the men's stall "like it was added in as a box after the fact")
- **Where:** the rock annex behind the gym's west wall, a T in plan: a 3 m neck between the W1 + W2 towers, opening behind them into a body 6 m deep and 10.15 m wide. A men's and a women's room, mirror images either side of a 200 mm concrete spine (sound); each has its own door off the gym (mirror-clad on F2/F3, steel on F4), pictograms beside it, the water station between the two doors. Stacked on all three floors.
- **Plan (one room):** the neck is the wash zone: a wall-hung vanity (a 2 m honed black stone top with a trough carved into it, two slim wall spouts with the soap beside each, a fluted fumed-oak cabinet floating over a glow, a waste slot in the top under a towel dispenser set flush in the tile, a long framed backlit mirror), a phone/bottle shelf, Vaskebjørn's dock behind the door. The body: **one run of cells along the outer wall, wall to wall, its fluted front in the plane of the neck's wall, so it reads as the wall itself** (women: 3 cells + the accessible WC; men: the cleaner's cupboard, 2 cells + the accessible WC), doors opening out into a 2.6 m aisle. On the spine wall: men 4 Nautilus splash-free urinals with a fumed-oak screen on both sides of every one, the end ones included (Roman: always, everywhere) (what nearly every man uses); women a grooming shelf under a long backlit mirror.
- **Dark, still clean:** black glazed tile to the ceiling, fumed oak, a smoked oak slat ceiling at 2.7 m, an unglazed charcoal grit porcelain floor (600 x 600), blackened steel (the doorway's reveal lined in it); the china stays white (it reads clean and gives low-vision contrast). Warm 2700 K: a cove grazing the cell fronts, the mirror halos, a glow under the vanity, a downlight per cell. Closed box at negative pressure, far-UVC.
- **F4 (wet bare feet):** the same floor as a 100 x 100 mosaic (barefoot class C / R11, the joints grip), a linear drain the room's length, a continuous grab rail along the spine (round the urinals), a drained foot grate inside the door, robe hooks in every cell and on the walls.
- **Rule (Roman: "this should almost be a new rule going forward"):** built-ins are flush with the walls they stand against, never a box set into a room after the fact.

### The south annex rooms: posing, the private pods, altitude (2026-10-18, Roman: "lets do those other rooms super high quality")
- **Where:** the rock annex dug 6 m south of the gym wing. F2: the posing room + three private training pods off the gym; F3: the altitude room off the den, its plant bay behind it. Dark, warm and quiet next to the bright gym floors; fumed oak + blackened steel as in the gym WCs; the joinery flush, wall to wall and floor to ceiling.
- **Posing room:** a charcoal-plaster room on smoked oak boards (barefoot). The east wall is one fumed-oak joinery wall with the **3-way mirror recessed into it** (a 1.8 m centre glass, two 0.75 m wings turned 37° in towards the stage: front + both sides at once), a camera in the header over it whose playback runs on a delay on the screen flush beside it, and a tall cabinet (trunks, tan, oil, bands, towels). In front of it a 1.8 m fumed-oak **stage** floating on a glow. Over the stage, the **light rig** after competition lighting: a square steel frame with a 1.2 m soft top light (the top light carves a physique) and four spots (two key from the front at 45°, two rim from behind), plus two floor-to-ceiling side-light booms. Warm 2700 K / cool 5000 K, switchable from the scene keypad. Behind the stage a charcoal velvet curtain wall to wall (the photo backdrop; it soaks up the sound).
- **Private training pods (×3):** glass doors from the gym in switchable privacy glass. A lifting platform set **flush** into the impact tiles (an oak centre, rubber drop zones). Smoked oak slats on three walls; the fourth a mirror from the floor to 2.6 m. The west wall is one fumed-oak joinery wall holding three things: cold water in a glass-front fridge with rolled towels over it and a phone shelf + charger; a 65-inch screen with a fabric speaker line and drawers; and an open lit kit wall (bands, belt, straps, ropes, rollers, mats). Two tunable lines (2700-5000 K) with a wall-washer behind the platform; a keypad for the light scenes, screen, sound and climate. The rack, bench and dumbbells come from the equipment library.
- **Altitude room (sealed, hypoxic):** in through a **glass airlock** (interlocked automatic doors, the set altitude on its post). The rock wall is riven slate courses, the rest charcoal plaster. Overhead, a 12 x 3.7 m **backlit sky coffer** (a windowless room under a clear sky, dimmable) with slot diffusers breathing in the thin air. The end wall carries the **altitude display** (2 800 m, O2, CO2, temperature, humidity, under a line of the Rondane peaks), read from every machine. By the airlock: the control screen, an O2 + CO2 sensor, a fresh-air purge button and fingertip pulse oximeters. The generators (compressors + nitrogen membranes) sit in their own plant bay east of the room, so the room stays quiet. Machines (from the equipment library): 4 bikes, 2 rowers and 2 treadmills along the slate, facing the display.

## Open questions

(Resolved: river depth vs floors. The ravine design puts the plunge pool at −8.77, about 1 m above F3, with the bed at −16.2, just below F4.)

(Resolved: daycare garden size. Drop-in childcare, so ~190 m² is fine.)
