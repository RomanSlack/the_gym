# The Gym live viewer

Run from the Gym checkout. The Rust package links the sibling
`../simulate_the_world/engine/layers` crates for render-core, planet-shape and
celestial. The window, scene adapter and shaders belong to this repo. This is a
standalone viewer, separate from the planetary Dive application.

```sh
viewer/live
viewer/live --camera gym_den_river --utc 14:30
viewer/live --camera shangri_la --size 1444x900
viewer/live --camera gymnation --size 1600x900
viewer/live --list
```

Drag or use arrow keys to look. WASD moves, Q/E change height, left Shift moves
faster. Space pauses motion, +/- changes exposure, T/G changes solar time by
30 minutes, Escape exits. In Elverum, keys 1 through 8 jump to gorge, river
den, F1, F2, F3, stair, glass and aerial. R prepares and reloads the main scene.
Saving a gym_f1, gym_f2 or gym_f3 layout starts an automatic background refresh.
Moves reuse GPU geometry. Changed counts or prototypes trigger a full reload.
The two studies are separate sets and do not write to the real layouts.

## Local dependencies

Rust 1.92.0, Vulkan, the STW build dependencies and the Gym's terrain Python
environment (numpy, scipy, Pillow, shapely, pyproj). FFmpeg is needed for clips.
Use viewer/live --prepare for a cache refresh without a window. The original
generated shell and equipment in construction/out/viewer must already exist.
A fresh project lacking them needs construction/viewer_export.py on stage 5.
The site needs the finished terrain, voids, forest points, ravine data and SR16.
Generated viewer buffers stay under construction/out/live. Rebuilding the
architecture cache needs Blender on PATH (tested with 5.3.1). A background
process evaluates the reception, café, daycare, garden, bridge and locker recipes once
per unique design. The viewer renders the resulting indexed instances directly.
Moving machines or changing solar time does not require Blender.

Inspect `rec_entry`, `rec_art`, `cafe_bar` and `cafe_tables` at 05:30 and 14:30 UTC.
Run `terrain/.venv/bin/python viewer/test_interiors.py` after preparation to
check the physical placements, mirror faces and ceiling light shadow slots.
The native shaders approximate the original offline materials. The three
paintings share a mipmapped atlas.

### Crossing and changing rooms

Use `br_gates`, `br_axis`, `br_bench`, `br_glass` and `gal_from_bridge`
to check the route. The site uses 21 June, in UTC. The sun runs along
the bridge at 12:30, so include a morning or afternoon check for side light.
Continue with `gal_kilden`, `gal_basin`, `lk_m_aisle`, `lk_m_mouth`,
`lk_m_locker_use`, `lk_m_groom`, `lk_m_wash` and `lk_m_fossen`.
Check `lk_w_aisle`, `lk_w_drum`, `lk_w_wash` and `lk_w_wc` on the other side.

The numbered shell instances predate the current plan. The importer matches
superseded roots by kind and position, then instances the current construction
recipes. Deck seating and flush glazing follow the 120 mm rise over 18.45 m.
The four swung door mirrors come from the actual plate faces before bevelling.
They share the viewer's single dominant planar capture with other mirrors
and glass. A small mirror may lose its reflection to a larger surface.
Only a closed sliding wall competes for this capture below its transom.
The north stack is parked, so the open bay looks straight out at the deck.
The second target carries the reflection on the graded deck and floor glass.

To repeat the 54.5 second inspection after preparation, run from the Gym root

```sh
terrain/.venv/bin/python viewer/connector_tour.py
viewer/live --camera br_gates --size 1920x1080 --utc 05:30 --time 0 \
    --track construction/out/live/connector-tour.json --nvenc --clip /tmp/connector-tour.mp4
```

The track uses 3,270 poses at 60 Hz. Check the crossing, north deck,
walk-on panes, Kilden, the open locker mirror, shower doors, Fossen and
the route back toward the cafe. The wet rooms use all 16 fixtures on
their own side of the partition to avoid changes at light grid boundaries.

On a geometry or lighting change, `viewer/room_light.py` builds a triangle
tree from the prepared opaque meshes. It samples 40 directions per 250 mm
cell for diffuse transport, with two further gathers. The two fields in
`connector.rgba16` store electric return, sky access, direction and openness.
This adds 7.31 MiB to the GPU and takes several minutes to prepare on one core.
Sun and cloud shadows remain dynamic. Coarse bounce can cross thin walls.
The viewer does not load the photographic studies in the gallery.

### Daycare

Inspect the daycare at 12:30 UTC with `dc_nest`, `dc_mirror`, `dc_active`
and `dc_court`. For child-height details use `dc_wheels`, `dc_ramp`,
`dc_fort` and `dc_prams`. Only one planar reflection is captured at once.
After editing furniture, check the evaluated meshes before rendering.

```sh
tmp=$(mktemp -d)
blender -b --factory-startup -t 1 --python-exit-code 1 -P viewer/interiors.py -- "$tmp/rooms.npz"
blender -b --factory-startup -t 1 --python-exit-code 1 -P viewer/check_daycare.py -- "$tmp/rooms.npz"
rm "$tmp/rooms.npz"
rmdir "$tmp"
```

The check tests triangle intersections between different furnishings with
at least 2 mm of bounding box overlap, except the joins listed in the script.
It checks selected feet and wheels against their support elevations.
Inspect internal joins, wall openings and sloped ground visually.

Use `dc_wool` and `dc_steps` for the nest upholstery and `dc_fort` for
the foam arch. The exporter samples 40 fixed directions per vertex for
contacts within the two assemblies. This static shading moves with the
assembly. Changing individual parts requires another preparation pass.
The fort mat receives the floor contact map in a separate draw so it
cannot cast a shadow on itself.

The site uses EPSG 25833, origin 303729 E / 6763432 N, rotation 59 degrees,
F1 at 496.30 m. The sun uses 21 June 2026 at 14:30 UTC by default, with
meridian convergence accounted for. Camera positions use local metres. The
hotel and weight-room studies use local luminaires, estimated camera parameters
and substitute equipment. Neither photograph is a texture or backdrop.

## Repeatable checks

```sh
viewer/live --camera shangri_la --size 1444x900 --shot /tmp/day.png
viewer/live --camera gymnation --size 1600x900 --shot /tmp/dark.png
terrain/.venv/bin/python viewer/compare.py --hotel /tmp/day.png
terrain/.venv/bin/python viewer/compare.py /tmp/dark.png
viewer/bench shangri_la 620
viewer/bench gymnation 620
viewer/bench gym_f3_floor 620
```

Choose unused filenames for shots or --clip file.mp4. PNGs settle temporal
history over 12 frames. Clips from `gorge_falls`, `frame_gorge`,
`forest_edge`, `falls_side`, `falls_bank` and `plunge_pool` keep the camera
fixed. History reprojection uses unjittered camera matrices. Benchmark
the built binary with no open viewer sharing the GPU lock. The bench saves pass statistics and 100 ms clock samples.
Short headless runs exclude scene upload, initial shadow maps, vsync and encoding.

Open gallery/2026-12-17/Hotel.html or Compare.html locally. Reference photographs
and full captures stay on this desktop. Attribution and original links are in
the gallery. The score is mean absolute difference of 8-bit RGB channels after
resizing to 980 pixels wide and applying a six-pixel Gaussian. Lower is closer
in broad tone and arrangement. It cannot establish realism or geometry accuracy.

## Boundaries

Main campus geometry extends the clipped export programmatically. Some furniture
and rooms are simplified. The old maze's wall bars move only for the known E-to-F
layout change after triangle membership verification. Material maps, labels,
indirect lighting, reflections, canopy tiers and distant water are approximations.
The hotel enables a second planar reflection for the floor. The studies use
different finishes, room light parameters and analytic reflection terms in the
same shader. Compare both rooms after changes. This is not an unseen-scene test.

## Mirrors and glazing

Use `viewer/live --camera gym_racks_mirror` for the F2 rack partition.
On F3 try `gym_west_mirror` for the staircase reflection and
`gym_den_mirror` for the dumbbell wall. Compare `gym_river_glass` on F2
and `gym_acrylic` at the river surface on F3.

The viewer reads wall endpoints, heights and mirror face normals from the
building model. The 14 mirror linings and glazing compete for one native-resolution
planar capture. An unjittered 11 by 9 ray grid estimates screen coverage,
weighted toward nearby mirrors. Each ray counts its first panel. Other occluders are ignored. Competing planes
can switch abruptly and the other panels use approximate material lighting.
The capture omits distant equipment. East-facing mirrors include the gorge
where the window is visible past the partition. Paired mirrors use two native
resolution passes. Further bounces approximate depth using the preceding HDR
reflection and can drift in motion. The mirror on a recessed door uses the
adjacent wall plane, so its offset is approximate.
The hotel study retains separate mirror and polished floor passes.

Exposure follows the observer, including when the virtual camera is outdoors.
A strip's specular highlight uses the closest point to the reflected ray.
Normal variation widens narrow highlights on subpixel machine parts.

Inspect the three F2 platforms with `gym_tiles`, `gym_half` and `gym_impact`.
The preview export smooths some boxes across sharp corners. Preparation splits
the affected triangles and assigns their geometric normals. The source meshes
are unchanged.

The lifting decks use material families 19 (rubber), 20 (laminated blocks)
and 21 (crosswise veneer). The grain follows equipment-local coordinates.
The contact atlas has three floor tiles and one extra tile for F2 equipment
without the platforms. That fourth tile approximates deck height at 44 mm.
It lets the rack and bench feet shade the raised surface independently of
the platform shadow on the floor. Each shadow cache refresh filters 144 taps
per texel into R8 at 32 texels per metre. The main view and reflections then
read the same filtered contact value with one bilinear sample.

A fifth tile receives the east hall at 0.12 m. Opaque batch 32 casts contact
and fixture shadows. Batch 33 excludes rugs, luminaires and the lift from
those passes. The 240 west downlights keep their slots. Ten east downlights
share the remaining space. The sun atlas pairs the original 186 m site with
a 36 m building-only projection over reception and the café. Each has 4096
samples across. Distant tree shadows use the wider site filter. From the
wings the river reflection fades to the cached banks between 15 and 21 m
from the centreline. The water simulation keeps running.

## Sod roofs and river cut

Use `viewer/live --camera roof_meadow` for wind and seed heads,
`roof_edge` for the bridge opening and `roof_eaves` for the approach.
All eight sod slab footprints come from building.json. Subtract their holes
before sampling. The hummocks follow the planted sections, taper at all
openings and rise up to 32 cm. Rosettes, sprays, flower stems, low woody
plants and grass share the same growth field. The west garden lawn meets
the annex roof. The older outdoor rig footprint overlaps that sod section
and is omitted in the viewer pending a coordinated layout.

The two grass layers use 17,728 identical transforms. The fine layer has
142 blades per tuft. Three splayed groups represent each ordinary stem
in the medium layer. A lateral offset widens the groups as the fine stems
recede. Compute the footprint from depth along the camera axis, the lens
and the render size. Keep the metre-per-pixel culls in render.rs aligned
with the end of the fades in gym.wgsl. Fine blades fade at 5 to 12 mm,
flowers at 65 to 135 mm and coarse sprays at 125 to 255 mm. The sun map
uses the resting pose of the sprays at a fixed 42 mm footprint. The
river reflection uses the underlying hummocks in place of individual
grass blades. Far forest ground keeps its diffuse litter response.

Use the `sod_12`, `sod_24`, `sod_48`, `sod_72`, `sod_96` and `sod_144` cameras for
matched 36 mm checks. Their clips hold position for wind inspection.
Use `air_meadow` for the 48 to 6 m crossing, `roof_canopy` and `roof_plan` for
direct overhead checks and `air_roof` for a cross-site flight.

Use `frame_gorge` for the building stone, `gorge_falls` for the plunge pool
and `gym_den_fall` for the view through the glass. The model specifies a
granite plinth. The cut follows the local bedrock map. The [NGU query](https://geo.ngu.no/mapserver/BerggrunnWMS3?SERVICE=WMS&VERSION=1.1.1&REQUEST=GetFeatureInfo&SRS=EPSG:25833&BBOX=303628,6763331,303830,6763533&WIDTH=101&HEIGHT=101&X=50&Y=50&FORMAT=image/png&INFO_FORMAT=text/plain&LAYERS=Berggrunn_lokal_bergartsenheter_fullzoom&QUERY_LAYERS=Berggrunn_lokal_bergartsenheter_fullzoom)
at 60.957027 N, 11.374736 E returned feature 49613, Vardalsandstein,
Vangsås formation. See also [Fageråsen](https://geogleblog.com/vardalsandstein-fagerasen/)
and [the regional section at Galåa](https://static.ngu.no/filearchive/NGUPublikasjoner/NGUnr_380_Bulletin_70_Bjorlykke_143_158.pdf#page=5).
The channel is designed. Bed orientation, individual exposures and weathering
are procedural estimates. Do not infer a surveyed rock face from this view.

The bank contour grid is 48 mm. Discontinuous bed and joint offsets displace
the surface. Smaller splits perturb shading with a surface gradient.
The viewer chips vertical faces before the collision pass, subdivides
loose bank stones once and samples a periodic 64 cubed mineral field
with stored spatial derivatives. The scalar and derivatives occupy 1 MiB.
The water density field attenuates direct sunlight on rock and spray.
The river mesh terminates at each sill. The two drops use 6.5 and 8 metres
from the station elevations. Each spillway has 256 inlets weighted by notch
depth. Each inlet attempts one parcel every step. The solver checks the
first metre of the chute and skips blocked inlets. The GPU advances 65,536
parcels per fall at 120 Hz. Gravity, a
pressure gradient and local velocity exchange drive the flow. The density
and momentum grid has 144 x 56 x 108 cells per fall, 8.33 cm across
and vertically and 12.5 cm along the river. The viewer rasterizes local
terrain, rock and sill triangles into a 5 cm height field. This represents
overhangs as solid down to the pool. It can close small passages under
ledges and miss features narrower than one cell. The camera and water reflections
integrate this volume along their rays. Small droplet shading follows the
fall time at the optical centre of each ray. Impacts feed a 128 x 128
grid with wave height, vertical velocity, foam coverage and agitation.
Neighbouring cells exchange foam down the agitation gradient and toward
the outlet. Use Space to pause.

Use `falls_bank` for the elevated view. Inspect `falls_side` for bank intersections and `plunge_pool` for impact
locations. Compare the distribution of droplets and foam to
[Rjukandefossen](https://www.komoot.com/highlight/3595609). This is a
different site and the photograph serves only as a visual reference.
The `forest_edge` camera shows the bankside pines. At load time the
viewer refines the two stem rings of each nearby tree into a tapered
trunk with a wider root collar. Its crown shares the sweep of the trunk.
Reflections omit branch stubs and use fewer rings.

Use `river_bend`, `river_wall`, `river_eddy`, `river_spur` or `river_rocks`
with `--utc 08:30`
for fixed views downstream. A 60 Hz D2Q9 surface current covers x from
-11 to 13 m and y from -92 to 36 m. Each 12.5 cm cell uses the highest
terrain or rock triangle relative to the river mesh. Blocked links reflect
momentum. The upper plunge pool supplies agitation and bubbles. Foam
moves between wet neighbours and surface detail follows the local velocity.

The surface layer is 12.5 cm thick. The middle layer extends down to
75 cm and the deep layer extends to the bed. Layers end at the first
solid surface. At submerged steps the open fraction of each link
transmits flow. Neighbouring layers exchange momentum and pressure.
The waterfall drives air down into the deep current. A buoyant tracer
then rises through the middle current and contributes to surface foam.
See [the gorge study](gorge-study.md) for the flow and air readbacks.

These are three horizontal velocity fields with vertical exchange.
The model averages over depth within each layer, relaxes pressure to
limit drift and does not enforce full-column discharge conservation.
Overhangs can block open water below them.
Inlet speeds, spray fraction, mist and flow outside the simulation grids
are estimates. Startup and
time jumps over 0.2 s fill from empty with 432 inlet steps (3.6 s of simulated time).
Seeking to a timestamp can differ from continuous playback. The earlier
ribbon version is available locally via
`construction/out/water-v66/launch --camera gorge_falls`. That launcher
and its separate landscape cache are generated files outside git.

The [Sjoa photograph](https://commons.wikimedia.org/wiki/File:Sjoa,_Riderspranget_-_panoramio_%282%29.jpg)
is a visual comparison for exposed faces and wet ledges.
[Glomma in Elverum](https://commons.wikimedia.org/wiki/File:Glomma_Elverum.jpg)
is the local river colour reference. No reference pixels feed the renderer.
The v51 cut resolves each slip over 14 cm on the 48 mm mesh. Keep that
transition wider than two samples to avoid stair steps on diagonal ledges.

## Forest floor and moss

Use `viewer/live --camera forest_floor` for the near grass, `west_garden`
for the wider understory and `frame_gorge` for the rock surface.
The woodland mask in terrain material 6 uses surface.y for litter coverage.
Grass material 26 follows local slope, stand cover and the existing plant
exclusions. Four instanced meshes put 288 blades on each of 32,985 occupied
cells. The main view fades them from 25 to 37 m before culling at 39 m.
Secondary views use the ground material and existing understory. The new
blades receive shadows but do not cast individual shadows.

Moss is a shading layer over the original rock mesh. It follows slope,
seepage and wash height, with extra grass and ferns on suitable ledges.
Dry stone and moss have less specular reflection than wet stone.

### Gorge shadows

The shadow graph renders 16 views of the opaque envelope and coarse
canopy into a depth atlas. A 128 x 384 x 64 grid stores visible sky
fraction and direction every 37.5 cm. The two textures cost 48 MiB
in the outdoor scene. They refresh with the shadow maps, so wind does
not move individual leaf shadows. Rock faces get an estimated diffuse
return from the opposite bank and water. The river, foam and falls
also sample the grid. Direct sunlight uses blocker depth to vary the
filter radius from 2.8 to 28 cm on the banks and water.

On the active RTX 4070 SUPER desktop at 1080p, v53 to v57 GPU p99
changed from 8.347 to 9.883 ms for style_gorge and 7.501 to 8.209 ms
for frame_gorge. These are moving-camera measurements after warmup.
They exclude rebuilding the shadow cache.

### December 18 performance check

On the local RTX 4070 SUPER with the desktop active, v71 recorded 118.86
FPS in style_gorge and 241.89 in gorge_falls. Each short run used 240
moving frames at 1920x1080. GPU p99 was 9.287 and 4.746 ms respectively,
including 0.359 and 0.371 ms p99 for the compute pass. Submit interval
p99 was 10.922 and 6.691 ms. See experiments.jsonl for clock ranges.
This is a viewer check, separate from the full Dive.

For v75 under the same short test, style_gorge averaged 111.57 FPS and
gorge_falls 212.60 FPS. GPU p99 rose to 9.581 and 5.197 ms respectively.
Submit interval p99 reached 10.862 and 6.792 ms. Both GPU times remain
under 10 ms, but the wide view still misses that target for submission.

For v97, two 240-frame headless runs at 1920x1080 used the same
`falls_bank` camera on the active RTX 4070 SUPER desktop. The 65% CPU
quota run averaged 190.01 FPS with 4.624 ms GPU p99, but the submission
interval reached 35.816 ms p99. At one CPU the same build averaged
223.96 FPS with 4.834 ms GPU p99 and 8.942 ms submission interval p99.
Desktop load varied. Neither run establishes full Dive performance.

## Gorge detail, 2026-12-18

Use `viewer/live --camera pine_bark` for a fixed close view of the lower
trunk, then `forest_edge` for its trail view. Use `falls_crest`,
`falls_bank`, `plunge_pool` and `gorge_falls` to check the inlet, rebound,
return current and distant fall. The site cache is unchanged. The viewer
refines nearby geometry on load and generates material detail in the
shader. The two 120 Hz particle domains feed an aeration volume, lip
surface, spray pass and pool wave grids. See the [gorge study](gorge-study.md)
for references, measurements and limits.

For a repeatable approach and retreat, use the clip camera `pine_walk`.
It starts four metres behind `pine_bark`, reaches that pose at mid-clip
and returns to its starting position. Check the bottom of the trunk
against the ground as well as the twig motion. `stone_bank` faces the
river-side granite between the windows. `frame_gorge` shows the facade
and bank together. See [the viewer rules](AGENTS.md) for simulation
detail checks.

The vertex material fields depend on material ID. On refined wood (27)
the first field encodes negative branch reach. On shoots (11) the first
two fields are the needle mask UVs. Preserve these when bending stems.

For the lower waterfall viewpoint use `viewer/live --camera falls_low --utc 08:30`.
It keeps the 27 mm lens and aim of falls_bank, with the eye 4.14 m lower,
1.63 m above the pool. On the simulated June 21 this is 10:30 in Norway.
The moving cloud field affects how much light reaches each bank.

The upper gorge rock generator lives in `src/strata.rs`. Check
`--camera falls_low --utc 08:30` for dry faces and wet pool ribs, then
`falls_side` for water contact. See the [rock study](gorge-study.md#upper-fall-rock-study-18-december)
before changing joint spacing, displacement or material sampling.

For the same shrub at two scales, compare `rim_leaf` and `rim_branch`
with the default 14:30 UTC light. Both use a 48 mm lens. Record
`--camera rim_walk --clip path.mp4` for a 1.6 m approach and retreat
along the near camera's axis. The fixed cameras hold still during clips
and benchmarks. The wind and the simulation keep advancing.

Broadleaves use material 29. Across-blade distance is signed, with zero
on the midrib. The second channel runs from zero at the stalk to one at
the tip. Keep both coordinates attached to the original mesh. Wind roll
and extension vanish at the stalk. Material 10 uses similar coordinates
for grass. Neither pair encodes metalness. The cutout pass reserves
lighting alpha from 2 to 3 for needles, storing the ambient share plus
two so the resolve can identify coverage samples next to clear sky.

For close river inspection use `viewer/live --camera river_break --utc 08:30`.
Check the wet edge from `river_break`, the bed at `river_shallows`, the water
surface at `river_skimming` and the cliff at `rock_joint`. Repeat at 14:30
UTC to check highlights. These four cameras hold still during five-second
clips and benchmarks. [Sharp joints and shallow water](gorge-study.md#sharp-joints-and-shallow-water-18-december)
describes the geometry, surface grid and remaining optical approximations.

Use `river_inlet` to look upstream and `river_sill` to look back across
the drop at the lower reach. Compare with `falls_crest` at 08:30 UTC.
The first two hold still for clips and timing.

Use `bank_east` and `bank_edge` for opposing close views of the upper
waterfall banks, `bank_top` for the forest floor and `bank_look` for the
crest silhouette. All four stay fixed for clips and benchmarks. The rim
grasses grow on supported ground and upper rock shelves near the falls.

Use `rim_pines` to see the paired west-bank pines against the skyline.
Compare with `forest_edge` below the canopy and `gorge_falls` from the pool.

### East entrance

Use `viewer/live --camera approach --utc 15:35` for the fork in afternoon
sun. Follow with `verge`, `drive_bend`, `driveway`, `arrival_loop`, `entry_walk`
and `entry_door`. Use 05:30 UTC to see early light on the east glass.
The five-second clips travel 12.5 m toward the bend, 20 m down the drive,
7.1 m along the walk or 29 m into E2 with `parking_ramp`. For a continuous
ten-second descent use `--camera parking_fork --utc 15:35 --clip e2.mp4`.
The loop and threshold clips hold position.

The upper drive arcs up to 1.55 m farther north to make room for the
planted bank between the roads. The retaining wall and road each define
one edge of that bank from x=78 to 126 m. Use the surface in
`arrival::median` for roots here. The terrain mesh beneath it is backfill.
Check `drive_return` for open edges and `parking_ramp` for buried branches
showing through the wall. The E2 centreline stays in place.

The viewer grades the cached landscape at load time. The loop follows
the 4.5 m and 10.5 m radii in `model/building.json`. The spruce replaces
the older pine in both tree passes to match the selected entrance study
in `landscape/REALISM_RULES.md`. The timber surround, seats and path lights
are procedural design studies specific to the viewer. Light strips are
emissive surfaces. The second sky volume follows
the entrance road from x=5 to 149 m with the same 37.5 cm spacing as
the gorge. The volumes overlap in the east wing. The glass uses a planar
capture of the surroundings with coarse terrain and canopy detail out
to a viewing distance of 96 m. It omits small plants and gym equipment.
The live and benchmark launchers default the NVIDIA shader cache to the
viewer build directory unless the caller already selected a directory.

### Checking entrance shadows

Every planting or lighting pass should include `walk_bed`, `island_edge`,
`driveway`, `approach` and `entry_walk` in morning and afternoon light.
Inspect both sides of the drive, the leaves against the windows and
moving grass close to the camera. Large black patches that move with
the camera or change on a reload are a regression. Check glass from
`entry_door` and `forecourt` when changing the sun projection.

The 4096-pixel site tile shifts toward the fork past x=48 m and returns
past x=35 m. Only the sun pass refreshes on a crossing. Each move is
an even number of texels so the needle coverage derivatives and the
stochastic mask stay registered. Both crops use the same depth scale.
The first frame of a crossing pays for the update. Wind animates the
visible vegetation while cached shadow casters use their resting pose.
There is no per-frame wind simulation in the cached maps. Keep eye
distance and wind phase out of those projections.

### Forecourt and E2 parking

From the Gym checkout, try `viewer/live --camera parking_fork --utc 05:30`.
Follow with `parking_ramp`, `parking_portal`, `parking_tunnel`, `parking_hall`,
`parking_aisle` and `parking_lift`. The last view faces the connection into
the east wing. For the pedestrian approach use `entry_walk` and `forecourt`.

This is a viewer design study. The building model and Blender construction
drawings are unchanged. The approach bends north to separate the two roads.
The viewer replaces the six constant-height construction walls with retaining
faces following the ramp. The road follows the four points in
`site.features.garage_ramp` and eases into the E2 slab at −6.01 m. The portal
cut in `site.py` removes the terrain triangles across the tunnel mouth.
Rebuild with `viewer/live --prepare` after a change to those inputs.

The 28 proposed spaces use three rows of eight and four parallel bays along
the south wall. The stone path returns through the existing opening next
to C-F12 toward core E. Follow VISION.md for the arrival palette. Use warm
battens, recessed lighting, dark stone and a small inlaid stair pictogram.
Keep the sightline from the vehicle clear of freestanding signs, oversized
letters, chevrons and high-contrast bands.

The hall estimates light from the nearest strip and contact around column
bases and granite stops. Skylight decays with squared distance past the
portal. Daytime exposure of covered finishes ramps from 19% outdoors
to full strength inside as the eye moves from x=94 to 67 m. This is a
spatial approximation of adaptation. Use the gallery's
`v321-approach-lighting.png` to check the view into the tunnel.
The garage uses the existing second-bounce target
for a filtered reflection at the E2 floor elevation. The reflection uses
simplified shading and omits the outdoor landscape. The route has not been
checked for vehicle swept paths, accessibility or construction compliance.

The E2 ramp and portal have individual slate faces over a recessed backing.
The mesh sets the course heights, edge breaks and joint depth. Material 35
adds footprint-filtered mineral detail without drawing a second joint grid.
The clearance test limits projection to under 30 mm at the light rail.
The v289 mesh adds 70,920 pre-cull triangles and about 7 MiB to v286.

The tunnel slab starts at the E2 drain (x = 79.2 m). Use `parking_portal`
to see the asphalt transition and `parking_tunnel` to check the concrete
under cover. Keep `approach` as a separate check for daylight leaking
into the back aisle.

Use `woodland` and `woodland_close` for the east drive forest floor,
`forest_slope` and `forest_margin` for the edges, and `forest_floor` and
`forest_duff` for the gorge. The site cache stops placing understory
near x = 125 m. The viewer fills woodland triangles around this boundary
in the east drive area. Raised moss and woody litter fade from 19 to 32 m.
Keep the draw cutoff in render.rs aligned with that fade in gym.wgsl.
The terrain material filters finer soil, needles and leaves by pixel size.

## Flights and west walk

Run `viewer/live --camera air_river --utc 15:35` for the opening frame.
Add `--size 1280x720 --clip /tmp/river-pass.mp4` for the five-second
moving take at 60 fps. Use a new filename for each recording. The
aerial benchmark traverses the same path forward and back. Camera names
below are direct viewer presets, separate from the exported camera list.

* Establish the valley from `air_valley` or `air_ridge`.
* Check both ends of the bridge from `air_river` and `air_falls`.
* Use `air_court`, `air_roof`, `air_west` and `air_plan` for the building.
* Trace the west path in `air_sauna`, then use `sauna_start`, `sauna_walk`,
  `sauna_bend`, `sauna_door`, `air_lodge` and `sauna_deck`.

The site cache includes the outer forest points in 250 m tiles. The two
meshes for detailed trees share transforms. Across 46 to 72 mm per pixel
at the crown, complementary masks blend the fine and middle meshes. Trees
outside the detailed area still have a fixed maximum detail. The shadow
atlas keeps the local and hall tiles and adds two 2048-square forest
tiles covering 600 and 2400 m. The source terrain extends about 1 km
in each cardinal direction. Test high views for the edge of the survey.

Kulpen uses the original `construction/out/stage_6.blend`. Keep this
generated file available when preparing the site. The generic pad in
building.json predates the sauna. Its levels do not match the built
landing at 0.58 m or lower deck at -0.25 m. Use model/layouts/sauna.json
and construction/sauna.py for these. Never substitute a pad extrusion.

viewer/kulpen.py reads just the KU meshes, placed furniture and the 25 cm
terrain patch from the saved file. It disables Blender grass modifiers
in memory and uses live blades on the original hip roof and mound. The
viewer shades the source meshes procedurally and approximates lighting.
Only the bed where the new stone walk meets the porch is regraded.
For direct comparison with construction/out/stage_6_ku_*.png use
`ku_path`, `ku_pool`, `ku_north`, `ku_deck`, `ku_porch`, `ku_hot`,
`ku_hot_view` and `ku_changing` from construction/scene.py.
Run `terrain/.venv/bin/python viewer/test_site.py` after preparation.

Kulpen lighting (v350) uses the last 2048 px square in the shadow
atlas. Sixteen 512 px orthographic depth views of the Stage 6 opaque
meshes approximate sky access around the porch and decks. The pond
mirror follows the terrain grid at z = -1.418 m. Its visibility bounds
must include the sauna and the banks. The east window and door share
the panel capture near x = -20.55 m. The hot room uses an approximate
line light at each bench lip. Materials 45 to 47 store face coordinates
in the two surface channels. Run test_site.py after any re-export to
check the split quads and the match with the original geometry.
The generated phone study in the gallery is only a visual reference.

## Site checks, 19 December

The viewer reads the finished terrain privately. Extend the dry grade
past the excavation boundary before computing normals. Otherwise a sample
on the boundary can retain a basement elevation or use its neighbour
inside the pit for a normal. Inspect `grade_south`, `grade_west`,
`grade_north`, `grade_east` and `grade_terraces`. For the garden use
`garden_glass` and `garden_sill` from outside. The main window aperture
spans both levels when viewing the garden from above. Its capture covers
the terrace and the nearby forest. Only one dominant plane can receive a
live reflection. Other panes still use a filtered sky and bank estimate.

The viewer retains the source rooflight openings. Dark rails and six
bays on each wide light are visualization details. Inspect `roof_light`
from above and `roof_stair` from below. The window response includes a
sky return without a second live capture.

The generated scene manifest carries opaque sections from building.json.
Before drawing large building and equipment batches, project both sides
of their bounds onto each candidate wall and floor. Reject only a complete
silhouette inside one section with 3 cm to spare, clear of every opening.
Circular and polygonal holes keep their enclosing rectangles. The sun,
mirrors and indoor light caches keep their own visibility. The original
equipment layout is unchanged. A cache without screens draws all batches.

On 19 December the medium grass geometry alone covered 81% of a level
120 square metre control patch in plan, up from 21% with upright blades.
The journal records the projection method. Check the paired views in
the gallery for actual lighting, wind and relief. At ground level the
largest petals still show straight edges.

The v386 live probe on the shared RTX 4070 SUPER desktop used 400 frames
at 1920 by 1080 and the bench sun. GPU p99 was 7.593 ms on the round
trip over the meadow and 9.132 ms on the roof flyover. Eaves submission
p99 reached 10.399 ms. The later v391 window run at 300 frames gave
9.297 ms GPU p99 at the terrace. These local viewer checks do not
establish the full Dive performance gate.

Final v401 repeat under the same lock and resolution, 400 frames per
view with the desktop in use. The eaves missed on both CPU and GPU.

| Camera | Wall fps | GPU p99 ms | CPU record p99 ms | Submit p99 ms |
| --- | ---: | ---: | ---: | ---: |
| air_meadow | 155.95 | 7.875 | 6.047 | 8.192 |
| air_roof | 120.57 | 9.372 | 5.969 | 9.943 |
| sod_48 | 147.80 | 7.623 | 5.647 | 7.685 |
| roof_eaves | 106.96 | 10.101 | 11.982 | 12.469 |

## Sauna walk and running trail

Use `viewer/live --camera walk_plan --utc 05:30` to inspect the stone from
9 m. Compare `walk_high` at 25 m, `walk_above` at an angle and `walk_detail`
for mineral grain. Signed slab coordinates measure from the middle joint
to each verge. Filter the two axes separately. A single isotropic bevel
width made every joint fuzzy whenever the lens pointed down the walk.

Follow `sauna_walk`, `sauna_bend` and `sauna_door` to the original porch.
The 2 m stone route has staggered split faces. The first 30 m are designated
for winter heating in the plans. Heat transfer is outside this summer scene.

The running trail uses the sampled route in model/building.json. Its
nominal 1.5 m gravel bed rises 24 mm from shoulder to crown. The garden
connection, parking path and trailhead link use their own plan widths.
Ground triangles are lowered under the tread in the viewer cache. Trees
inside the clear corridor move to the verge and nearby spruces get more
headroom. Lamp strips are emissive. They do not simulate photometric
lighting of the trail at night.

The source polyline is 3,394 m. The viewer centreline including both timber
decks measures 3,351 m. These are visualization decisions, not changes to
the surveyed site or construction drawings.

* At `run_west` the route crosses the stone walk ahead of the retaining wall
  to pass outside the newer sauna mound. Use `run_return` for the west bank.
* The northern crossing uses the explicit bridge endpoints at 6.3 m
  elevation. Use `run_north` and `run_forest`. The hairpin beyond the bridge
  is rounded to avoid a double-back across the tread.
* The east return follows the berm outside the sunken garden. The original
  deck at -0.15 m entered the finished bank. The viewer raises the crossing
  to meet that bank and the return approach. Inspect `run_deck` from eye
  level and `run_crossing` from the gorge. The waterfall crossing has stone
  seats on the two rock shoulders and four diagonal timber braces. If the
  bank moves, check the seat coordinates in `footbridge` against the new
  terrain. The v490 north deck view uses a 20 mm lens at [-2.2, 10.38, 1.666]
  facing [-2.43, 37.9, -3.6] at 05:30 UTC. The v493 repeat uses the
  same track. For the waterfall rails, posts and beams, material 63 reads
  distances along and across each timber in metres from the two surface
  channels. The top planks retain material 46 for the path light anchors.
  Their first channel runs across the plank, the second along the grain.
  Values above 1 m in the second channel select independent cuts for
  the gorge. The northern deck still carries its 0.143 m plank width.
  Check v496 views 3 to 5 for post grain, plank ends and walking boards.
* The loop has steep pitches. The largest sampled rise over horizontal
  distance is 19.5%. The geometry tests check the joins, width, crown,
  route length and clear walk. They do not certify a buildable structure.

See the 19 December gallery for the photographic comparisons and credits.
The procedural materials never load those photos.

Viewer v412, 300 frames each at 1920 by 1080 on the shared RTX 4070
SUPER desktop, default bench sun. P0 in the final ten samples per camera.
These numbers cover the selected views only.

| Camera | Wall fps | GPU p99 ms | Submit p99 ms |
| --- | ---: | ---: | ---: |
| sauna_walk | 172.27 | 6.623 | 7.683 |
| walk_high | 284.39 | 2.843 | 4.765 |
| run_west | 152.21 | 6.776 | 8.362 |
| run_forest | 247.57 | 4.064 | 5.673 |
| run_north | 381.31 | 2.935 | 3.972 |
| run_deck | 135.52 | 8.297 | 9.958 |

For a continuous one-minute run, use
`viewer/live --camera trail_run --utc 05:30 --size 1280x720 --clip run.mp4`
with a fresh output filename. The camera follows the timber crossing and
west trail for 200 m at 5 min/km. It uses distance along the actual deck
and gravel centreline, a 1.63 m eye height and a level horizon. The gaze
leads by about 7.3 m. The clip is silent and uses a steady running view.

### Full trail lap

With the live scene prepared and the release viewer built, run from the
gym root. Use a fresh output directory. The four sections follow one
continuous camera track at 60 Hz, beginning and ending above the falls.
The camera moves faster on straights and eases into sharp bends.
Animation advances at normal speed with the sun fixed at 05:30 UTC.

```sh
terrain/.venv/bin/python -m viewer.trail_lap
mkdir lap-output
for i in 0 1 2 3; do
    ../simulate_the_world/engine/tools/gpu-lock nice -n 19 viewer/target/release/gym-live \
        --camera trail_run --track construction/out/live/lap-$i.json \
        --time $((30*i)) --utc 05:30 --size 1920x1080 --nvenc \
        --clip lap-output/part-$i.mp4 || exit 1
    echo "file 'part-$i.mp4'" >> lap-output/list.txt
done
ffmpeg -n -f concat -i lap-output/list.txt -c copy -movflags +faststart lap-output/lap.mp4
```

Each track file is a JSON array of [eye XYZ, target XYZ, lens mm] poses.
A still uses the first pose. NVENC needs an NVIDIA GPU and FFmpeg with
h264_nvenc. Omit that flag for the existing software encoder.
For export timing, time each viewer invocation inside the GPU lock, then
add the final stream copy. This includes scene startup, warmup, rendering,
readback and encoding. It excludes compilation, track generation and queues.

### Night lighting

Run the live scene at 22:00 UTC for local midnight on June 21. Keep the
default exposure of 0.68. Use run_forest, sauna_walk, entry_walk,
gorge_falls and eq2_racks to check mixed outdoor and indoor views.
The solar elevation at midnight here is about -4.2 degrees, so the
sky retains twilight. Studio calibration scenes bypass the night response.

The post pass samples the HDR view on a 16 by 16 grid before applying
a luminance-dependent gain. Bright coverage reduces the lift. Two GPU buffers
carry the response and simulation time across frames. The first frame,
a backwards seek or a gap of at least 0.5 s initializes from the current
image. A change of reflection plane does not invalidate the eye state.
Exponential adaptation uses 1.72 s into darkness and 0.154 s into light
as artistic time constants. These approximate short-term perception
and do not model full biological dark adaptation.

Dim surfaces pool detail over a nominal 0.0038 radian radius, limited
to 0.65 to 6 pixels. Projected size controls the effect of distance.
Dim colours approach a cooler grey, and near-threshold signals lose
contrast. Grain varies at 24 Hz after temporal resolve, so it cannot
accumulate in the history buffer. The sky and shaded ground shift
cooler as the sun sets. The effect fades out completely at
a solar elevation of about 6.9 degrees.

Outdoor lights occupy 8 m tiles appended after the indoor light grid at
load time. The 6 m cutoff and one-tile overlap keep contributions
continuous across boundaries. The cached loop bollards and sauna boxes
supply emitter positions. Hidden deck lights follow alternating railing
posts every 14 planks. The entrance strips and directional posts share
coordinates with the generated fittings. Keep the vertex layout in
site.py and scene/path_lights.rs in sync when changing the box or deck
generators. These lamps have analytic shields, attenuation and surface
response. They do not have individual occlusion maps or indirect bounce.

### Scanner to waterfall walk

From the Gym root, use the prepared site and a release build of the
viewer. This shot uses a single 20 mm, 60 Hz camera track. It crosses
the reader lane after the glass wings open, looks through the panel at (1.175, 4.085), passes
the west end of the bench and holds the north deck view from 19 to 39 s.
The two movies use 05:30 UTC and 22:00 UTC. The optional
`--overcast-night` flag closes the cloud gaps at twilight and reduces
skylight. It does not change the time of day. Low cloud integrates eight
layers with wind shear against a slower upper deck. The optional
`--gate-scan 2.55` cue uses simulation time. Lane zero waits closed until
the reader acknowledges access, opens in 775 ms after a 95 ms delay, and
begins closing 3.65 seconds after the scan. Omit the cue to preserve the
model's parked open configuration. Keep the cue in sync with SCAN in
waterfall_walk.py and the two motor envelopes in gorge_audio.py.

```sh
out=construction/out/live
terrain/.venv/bin/python viewer/waterfall_walk.py
for take in morning night; do
    light=(--utc 05:30)
    audio=()
    if [ "$take" = night ]; then
        light=(--utc 22:00 --overcast-night)
        audio=(--night)
    fi
    ../simulate_the_world/engine/tools/gpu-lock --shared viewer/target/release/gym-live \
        --camera br_gates --size 1920x1080 --gate-scan 2.55 --time 0 "${light[@]}" --nvenc \
        --track "$out/waterfall-walk.json" --clip "$out/$take-silent.mp4"
    terrain/.venv/bin/python viewer/gorge_audio.py "$out/$take.wav" "${audio[@]}"
    ffmpeg -n -i "$out/$take-silent.mp4" -i "$out/$take.wav" \
        -map 0:v -map 1:a -c:v copy -c:a aac -b:a 320k -af volume=3dB \
        -movflags +faststart "$out/$take-walk.mp4"
done
```

The soundtrack is generated offline. It follows each eye and target vector
with stereo delays, frequency-dependent head shadow, a glass guard and
opening model, room and gorge tails. The waterfall uses the south jets and
the two inlet surge frequencies in falls.wgsl. Flight time is estimated from
jet height. Foam, forest sounds and footsteps are synthesised, with a
separate night canopy and calls. No recorded samples or live audio device
are required. The spatial model assumes this route and open wall.

For flicker review use system Python with OpenCV and NumPy. Write to a new
report for each run. For example, run
`python3 viewer/check_flicker.py "$out/night-walk.mp4" /tmp/night-walk.csv --begin 9 --end 19`.
It aligns both neighbours to each frame on a 480 by 270 grid. The score
is the strongest local 16 by 16 mean luma reversal after erosion. Area
counts pixels above 12 code values. Inspect the reported coordinates
in the actual video, especially around rail occlusions and turbulent water.
Fast motion and compression can also register as reversals.

### F3 stream

Run `python3 viewer/den_walk.py` to recreate the five camera tracks.
Use `--camera gym_den_river --utc 14:30 --track construction/out/live/den-walk.json --time 2`
with the clip options. Use `den-pickup.json` for the 12 second view
from the north aisle across the curl benches toward the waterfall.
For the 240-frame speed check use den-near.json,
den-far.json or den-cross.json with `--bench 240 --time .5` under the exclusive
GPU lock. Bench mode loops an explicit track after warmup.

The bottom of the eight courses in construction/furniture.py is submerged.
The lip heights and positions travel in the glass vertex tint. The shader
uses the six upstream riser heights for travel time. Keep them in sync
with DEN if the section changes. This is an analytic film with a prescribed
feed and a gravity-capillary pool. It does not exchange mass with the
outdoor solver. The gorge probe approximates the reflected view above
the sill, so close reflections lack exact parallax. See runs 529 to 536.

For the F3 pickup walk use `--track construction/out/live/den-pickup.json`
at 14:30 UTC. Use 720 frames to time the complete route. In this part
of the room the river pane uses the equipment triangles with a cheaper
lighting model for near-normal reflections. The original shading blends
back toward grazing angles. The reflected oak integrates the nearest
west wall washer. The complete lighting path still runs on the directly
visible equipment. When checking the glass compare both the reflected
pools on the oak and the handles at the 22:00 UTC setting.

### East trail pond and night water

The running loop passes a forest pond near local (301, 180) on the way
back to the gym. The basin is a viewer landscape intervention. The
survey, original trail alignment and sauna pool remain independent.
After preparing the scene, run `terrain/.venv/bin/python -m viewer.pond_walk`
from the repository root. Use the following tracks with gym-live.

| Track under construction/out/live | View |
| --- | --- |
| pond-walk.json | 12 seconds at 60 Hz, looking north from the moving trail |
| pond-trail.json | Eye height at the bend |
| pond-shore.json | Low bank among the sedges |
| pond-high.json | Overhead check of trail clearance and terrain seams |

The 20 cm bed grid also provides depth for absorption and suppression of
wind waves near the shore. Wind drives a filtered gravity-capillary
spectrum. The water level stays at -0.88 m. No inflow or seasonal level
change is modelled. The terrain east of the rim drops below this height
again. Keep the water mask local to the basin and test both tree buffers.
The renderer shares one planar capture between reaches. It selects the
east pool beyond x=160 m, so simultaneous distant views of multiple
reaches do not get independent reflections.

For the river, use the gorge pass at 22:00 UTC. Check the reflection
beneath the link, especially the dark troughs beside the bright window
returns. Compare v561 and v571 at 1280x720, x340:880 y388:591.
