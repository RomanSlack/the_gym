# Where the gorge reads as a render

2026-12-18, comparison starting at d4a071b2. All viewer captures are from
the Gym executable using STW. The external references are observations
only. No photo or video data is used in generation.

## What to compare

The [realism perception study](https://www.microsoft.com/en-us/research/publication/measuring-the-perception-of-visual-realism-in-images/)
identifies shadow softness and variation in shapes among the useful cues.
For this scene I would look for errors that persist across views, then
check the temporal behavior. A high frequency noise match can still look
like a game when the cliff is equally chipped everywhere or the foam
does not travel with the flow.

- [Rjukandefossen](https://www.komoot.com/highlight/3595609) shows quiet faces between
  deep splits, an irregular divide between clear and aerated water, and
  sky gaps inside spruce crowns. It is a different location and sky.
- [Rovijokkfossen footage](https://commons.wikimedia.org/wiki/File:Storfjord_Rovijokkfossen_lub_2025-07-18.webm)
  shows how dense, shaded spray obscures its own internal motion. The
  [longer view](https://commons.wikimedia.org/wiki/File:Wasserfall_in_Norwegen..2H1A1261.webm)
  helps check which details survive at distance. Different discharge, shutter,
  compression and focal lengths rule out comparing pixels one to one.

## Stone and light

[NGU on the Vardal member](https://static.ngu.no/FileArchive/NGUPublikasjoner/NGUnr_380_Bulletin_70_Bjorlykke_143_158.pdf#page=4)
describes feldspar-bearing sandstone. The bed orientation and joints are
the site's design assumptions. They are not measurements of this cut.
Vary the density of broken edges within the same beds. Keep wetness
separate from bed colour. The [wet material study](https://graphics.ucsd.edu/~henrik/papers/rendering_wet_materials/)
distinguishes wetting the porous material from surface water. Here these
are approximate changes in albedo, roughness and reflection strength.

[Filament's occlusion discussion](https://google.github.io/filament/Filament.html#lighting/occlusion)
is a useful check against applying a single occlusion factor everywhere.
Separate the receiver plane used to query shadows and the sky from the
fine shading normal. The upward cosine integral is twice the vertical
first moment of the uniformly sampled upper hemisphere. Wall irradiance
and the return from the opposite bank are still approximations.

## Trees

[Hashed alpha testing](https://research.nvidia.com/labs/rtr/publication/wyman2017hashed/)
explains loss of coverage under minification. Here the distant sprays
had the opposite problem. A texel with alpha 0.277 passed the old
uniform threshold about 47% of the time. Full linear coverage exposed
too much sky in this asset, so check against both near and far views.
Use one bending phase per tree with a smaller branch component, following
the hierarchy in [GPU Gems 3, chapter 6](https://developer.nvidia.com/gpugems/gpugems3/part-i-geometry/chapter-6-gpu-generated-procedural-wind-animations-trees).
The fronds and conifers share a cutout. Check the understory as well.

## Falling water

[Free jet measurements](https://www.mdpi.com/2073-4441/12/6/1773)
and [follow-up measurements](https://www.mdpi.com/2073-4441/13/11/1593)
show why the free surfaces of the jet and its core should aerate at
different rates. A laboratory weir does not give a calibrated air
fraction for this rough sill. Use each parcel's exposure, velocity
difference and descent to evolve a bounded entrainment proxy. Deposit
it along with age and rebound fraction in the same cells as momentum.
[Guided bubbles and wet foam](https://alexey.stomakhin.com/research/siggraph2022_whitewater.pdf)
motivates separating spray from surface foam. The viewer transports
foam over the pool and tracks rebounding spray. It does not resolve
individual bubbles or a submerged air phase.

## Reproducing the checks

From the repository root with the current site cache and release binary,
use the shared GPU lock for a still or clip. Pick a fresh output path.
Use the exclusive lock provided by `viewer/bench` for timings. A clip
renders 300 simulation samples at a fixed 60 Hz. Its encode time says
nothing about how quickly the scene runs interactively.

```sh
../simulate_the_world/engine/tools/gpu-lock --shared viewer/target/release/gym-live --camera falls_crest --size 1920x1080 --shot /tmp/crest-test.png --time 120
viewer/bench falls_bank 240
```

### Motion, 1080p bank clip

The plume should accelerate downward without replacing every bright
feature between frames. Decode the first 60 frames as grayscale.
Crop 90 by 500 at (868,314) on the left stream. Apply a Gaussian with
sigma 2 pixels in space only. At offsets 18, 176 and 353 rows take an
80-row strip, subtract each pixel's temporal mean, then compare its first
55 rows with the next frame at integer displacements 0 through 24.
Take the minimum RMS difference across all frame pairs and pixels.

| Section | v97 shift px/frame | v124 shift | v97 RMS | v124 RMS | v97 RMS at zero | v124 RMS at zero |
|---|---:|---:|---:|---:|---:|---:|
| Upper | 3 | 4 | 2.22 | 1.48 | 3.80 | 2.00 |
| Middle | 9 | 9 | 3.88 | 2.93 | 10.30 | 7.68 |
| Lower | 13 | 13 | 5.45 | 3.39 | 14.82 | 10.08 |

Absolute residuals improved, partly because of lower contrast. Relative
to zero motion the lower stream improves from 63% to 66% error reduction,
the middle holds at 62%, and the upper stream regresses from 42% to 26%.
The upper window includes reflective liquid in v124. This statistic cannot
separate reflected scenery from water motion or distinguish blur from
accurate flow. Inspect the crest sequence next to these numbers.

### Material check

In the 1920 by 1080 downriver still, use RGB weights 0.21, 0.72, 0.07
on byte values. At x 1315..1459 and y 316..563 the rock's 5th, median,
95th percentiles went from 31/66/126 to 32/75/119. On the river at
x 766..1119 and y 783..869 they went from 65/117/158 to 58/126/166.
Cloud lighting does change reflections. In the main jet at x 858..896,
y 490..637, adjacent horizontal/vertical RMS went from 21.9/19.2 to
14.3/8.0. The lower vertical contrast is consistent with downward motion
during the shutter. These are diagnostics, not a realism score.

## Close views, v125 to v136

The dark wedge on the right foreground boulder survives weaker screen
occlusion and removal of extra material darkening. The sky receiver was
using a smoothed normal flipped toward the eye, which can point through
the surface at a silhouette. Orient the actual triangle first and keep
small-scale normals for the material. Under the same sun in forest_edge
at 1920 by 1080, pixel (1575,1000) changes from RGB (10,9,7) in v124 to
(61,77,45) in v127. Check neighbouring pixels too. This isolates one
artifact. A genuine crevice should still darken. Moss now changes normal
response and roughness independently of the rock grain.

[Forestry England](https://www.forestryengland.uk/tree-species/scots-pine)
distinguishes deeply split brown-grey lower bark from the orange upper
stem. The [identification photos](https://www.ontarioinvasiveplants.ca/wp-content/uploads/2016/07/OIPC_BMP_ScotsPine_FINAL_Mar292017_D4.pdf#page=6)
show the smaller scales inside each plate. Compare pine_bark at v131,
v132, v133 and v136. The first plate shader exaggerated orange and had
unusually regular borders. The final field wraps 26 coarse and 93 fine
cells around the stem, using undeformed elevation for the axial direction.
Fibres break up the edges. The nearby stem has 24 sides instead of 10.
Fine relief comes from normals and shading, so individual flakes do not
break the silhouette. The material is shared by conifers and does not yet
distinguish species or model bark age.

The plunge pool uses a stream function on the 125 mm wave grid. Nearby
corners share a flux. Sampled impact energy drives a faster central reach
and a reverse current at the rear. Steep gradients in impact pressure
push bubbles out of the core. The short waves and foam detail blend two
0.86 second backtraces through that field to avoid long-term stretching.
The GPU test checks opposite signs on the east side at rows 72 and 115
of both pools and zero response behind a blocked inlet. This is a local
circulation approximation. It does not solve the full submerged flow.
During rebound the raster pass projects each parcel's 3D velocity over
1/240 second and depth tests the resulting highlight. The first version
looked like bright pinpoints. Smaller, variable radii and lower opacity
reduce that effect. The volume still supplies the unresolved mist.

### Fixed trunk detail check

For the 1920 by 1080 pine_bark view take x 720..1199, y 240..839,
with the same RGB weights as above. Horizontal and vertical neighbour
RMS in byte levels went from 2.37/0.57 in v131 to 4.19/2.48 in v132,
9.41/5.43 in v133 and 13.35/8.49 in v136. The median changed from
53.3 to 76.6. This measures the added fine contrast, including noise.
Look for edge crawl during motion before increasing the contrast again.

### Spray and motion verification

At v136, the same upper, middle and lower windows in falls_bank travel
4, 9 and 13 pixels/frame. Their aligned RMS differences are 1.44, 2.87
and 4.29, versus 1.94, 7.55 and 11.11 without alignment. The acceleration
survives the additional spray pass.

| v136 view | Mean FPS | GPU p99 ms | Submit p99 ms |
|---|---:|---:|---:|
| pine_bark | 363.82 | 3.720 | 4.163 |
| falls_bank | 206.56 | 5.636 | 6.367 |
| plunge_pool | 188.45 | 6.022 | 6.261 |
| gorge_falls | 180.59 | 6.786 | 6.826 |
| style_gorge | 117.32 | 10.085 | 10.449 |

240 headless moving frames per run at 1920 by 1080 on an active RTX
4070 SUPER desktop. One CPU quota. GPU clocks sampled every 100 ms.
Late samples were at 2610 to 2760 MHz, so desktop load and clock
variation matter. The wide view crossed the 10 ms target. The v97
falls_bank run was faster at 223.96 FPS with GPU p99 4.834 ms.
These are viewer measurements only.

## From the fixed trunk to the river wall

[NVIDIA's procedural wind chapter](https://developer.nvidia.com/gpugems/gpugems3/part-i-geometry/chapter-6-gpu-generated-procedural-wind-animations-trees)
separates trunk and branch motion. The viewer keeps a clamped base and
a quadratic centreline above it. Where the view resolves centimetres it
also applies the small-angle tangent correction to the section and
adds twig flutter. The blend uses the projected size at the stem axis.
This approximates elastic bending without solving branch dynamics. In
v139 the branch metadata overwrote the U coordinate of each needle fan.
The mesh test reproduced -0.832 instead of 1.0 at the tip. Restricting
the write to wood restores the shoot UVs in both mesh tiers.

The [Søndre Tverrlie roof](https://www.tverrlie.no/blog) has greener
growth interspersed with dry stems. For a rough colour check, compare
x 180..609 and y 805..1099 in the 980 by 1307 reference with x 350..1569
and y 610..1019 in the 1080p roof_meadow render. The reference has
median RGB 110/124/40. v137 was 164/171/97, and v138 overcorrected the
red to green ratio to 0.70 versus 0.86. The reference has different
lighting, exposure and flowers. Use it to check the direction of the
change only.

The [IUGS Jutulhogget photograph](https://iugs-geoheritage.org/geoheritage_sites/jutulhogget-canyon/)
shows intersecting planar joints and shelves on the foreground rim. Its
scale and site differ from the Gym. v140 exposed the 48 mm sampling grid
as teeth. Continuous compression through the ledge and along the bed
produces stronger breaks without that staircase. The bank collision
map and shelf plants use the modified mesh. The new margin colonies
sample the upper terrain triangles with mixed rock and vegetation.
Neither the imported terrain cache nor the source layout changed.

Compare construction/out/stage_5_style_gorge.png with the style_gorge
camera. In Blender the west facade is largely in shadow. The live
view has more sky fill. At stone_bank the staggered stone courses,
roughness and chipped edges are procedural shading on the plinth.
These joints do not have individually modelled cavities.

## Final checks

v146 has roof median RGB 109/130/58 and median red to green ratio
0.83. The region still has less tonal range than the field photo.
The upper, middle and lower jet windows travel 4, 9 and 13 pixels per
frame with aligned differences 1.46, 2.79 and 4.28. In the pine_bark
clip take the 240 by 160 crop at (840,310) and discard the first second.
Adjacent-frame grayscale RMS falls from 1.58 in v136 to 0.19 in v146.
Horizontal spatial RMS rises from 8.84 to 11.64. Compression affects
both. This checks steadiness and blur, without assuming every change in
intensity comes from movement.

### 1920 by 1080, RTX 4070 SUPER

The original benchmark moves forward by as much as 1.1 m. This crosses
the near trunk. Disregard earlier pine_bark timings as evidence for
that particular view. v147 changes only benchmark motion. The two fixed
tree views advance simulation time in place. The walk covers the same
four metres in each direction as the clip. All rows use 240 frames,
a one-CPU quota and the active desktop. Each run used the exclusive
GPU lock and sampled clocks every 100 ms.

| View | Mean FPS | GPU p99 ms | Submission interval p99 ms |
|---|---:|---:|---:|
| v147 pine_bark | 358.24 | 3.637 | 3.758 |
| v147 forest_edge | 421.36 | 2.974 | 3.429 |
| v147 pine_walk | 370.66 | 3.718 | 4.021 |
| v146 roof_meadow | 250.55 | 4.920 | 5.143 |
| v146 stone_bank | 210.94 | 6.113 | 6.579 |
| v146 falls_bank | 207.92 | 5.980 | 6.393 |
| v146 plunge_pool | 196.41 | 5.871 | 6.100 |
| v146 gorge_falls | 187.19 | 6.497 | 6.799 |
| v146 style_gorge A | 116.99 | 9.893 | 10.366 |
| v146 style_gorge B | 120.23 | 9.570 | 10.253 |
| v146 style_gorge C | 116.62 | 9.895 | 10.657 |

The wide view misses 10 ms on submission in all three runs. The v97
bank baseline was 223.96 FPS, so this pass costs 7.2% in throughput at
that camera. The comparison includes concurrent desktop load and clock
variation. The complete STW Dive was not run.

The last five clock samples per final timing run span 2640 to 2850 MHz.
The underlying river outside the two pools still uses a prescribed
flow. Small-scale bark and plinth relief affects shading. It cannot
change their silhouettes. Check grazing angles before increasing the
apparent depth of either material.

## Upper fall rock study, 18 December

Use [Rogie Falls](https://forestryandland.gov.scot/visit/destinations/rogie-falls)
for inclined ribs at the waterline and [Trollfoss](https://www.visitoslofjorden.no/turer-i-oslo-og-ved-oslofjorden/2019/8/20/trollfoss)
for the taller planes and the abrupt transition between dry and wet rock.
These are visual targets. Dip, joint spacing and toe positions are design
parameters in metres, without a survey of the gym site.

The top row of the gallery comparison rock-study-166 isolates the issue.
Periodic vertex displacement made long straight breaks undulate. The
older landscape loader also distorted the cliff and lip. Both passes
were removed. Use half-space cuts for the primary shape, offset shorter
sections of each exposed face, then clip corners. Keep the same geometry
for the shadow and collision passes. The height grid cannot represent
open space below an overhang.

The material follows [Mark Foreman's selective cliff damage](https://80.lv/articles/building-materials-in-substance-designer-with-mark-foreman)
and [Lagarde and Harduin on wet surfaces](https://seblagarde.wordpress.com/wp-content/uploads/2013/08/gdce13_lagarde_harduin_light.pdf#page=61).
Sample the mineral field in stable world coordinates. Attenuate fine
grain with pixel footprint. Combine water level, distance to spray and
vertical runoff to darken diffuse colour and reduce roughness. Wetness
is an estimate and does not accumulate over time. The projected water
detail fades where the left shoulder redirects the flow away from the
free-fall trajectory.

### Final v169 check

The smaller reflected light source on wet faces approximates the solid
angle of the aerated sheet. It does not trace the individual droplets.
The low-view PNG is byte identical before and after skipping zero-weight
mineral fetches (v168 and v169). The v169 gallery comparison uses v158
as the old geometry. At 08:30 UTC the 300-frame low clip shows 0.109 px
p95 apparent displacement on the banks. Lucas-Kanade tracking used 180
corners from the left and right banks in frame zero against frames
30, 60, 90, 120, 150, 180, 210, 240, 270 and 299. This includes compression,
moving plants and lighting. It checks apparent motion in a fixed shot.

RTX 4070 SUPER, active desktop, 1920 x 1080, default daylight, 240
moving frames per run under the exclusive lock. Last five clock samples
per run range from 2700 to 2820 MHz at P0.

| Camera | FPS | GPU p99 ms | Submit p99 ms |
| --- | ---: | ---: | ---: |
| falls_low | 217.74 | 5.195 | 6.486 |
| falls_bank | 237.92 | 4.938 | 5.451 |
| gorge_falls | 210.32 | 5.557 | 6.316 |
| style_gorge | 125.39 | 8.951 | 9.375 |
| style_gorge repeat | 123.08 | 8.876 | 9.857 |

The earlier v166 wide run measured 10.039 ms GPU p99. Geometry, lighting
and desktop load also changed, so the difference cannot be attributed
solely to skipping filtered samples. These short Gym runs do not cover
the full engine Dive.

## Canopy and leaf study, 18 December

The synthetic reference is `gallery/2026-12-18/phone-169.png`, generated
from the v169 low view. It is a composition and light target. It does
not measure the real site. The viewer never reads the reference.
Reproduce the comparison from the repository root with NumPy and OpenCV.

```sh
day=gallery/2026-12-18
python3 viewer/compare_gorge.py "$day/phone-169.png" "$day/v169-falls_low.png" "$day/v190-falls_low.png"
```

Use the 1920 x 1080 low view at 08:30 UTC, time 0. The script downsamples
to 960 x 540 and measures tone percentiles, Lab colour, three contrast bands
and coarse spatial luminance in eight fixed regions. A smaller number
means closer agreement on those features. It is neither a percentage nor a
test of physical accuracy. We fitted to this frame, so use different views,
motion and pool tests to catch errors the feature comparison misses.
The search used temporary parameter overrides. Its selected values live
in the regular procedural generators and shaders.

The first pass moved from 28.92 at v169 to 17.54 at v175. We compared
91 shader and solver settings, 76 initial canopy layouts, 73 combinations
of bank parameters and 101 changes to tree sizes and crown shape.
The v181 bank fit improved the outline but hurt the brighter shelf.
We kept the changes to the left bank and restored the other outcrops.
The canopy trial retained every root. It moved whole limbs with their
needles and changed the heights of the surrounding spruce. With the new
leaf and forest floor treatment v190 scored 13.27.

The original canopy dither produced visible rows against the sky.
The HDR buffer holds transparent black until the sky pass, so a clamp
based on raw neighbouring colours could throw away the sky behind a
needle. On the 1920 x 1080 image, over x 420 to 979 and y 0 to 199,
compare each 8-bit grey pixel with its 3 x 3 median. The share more than
60 levels away was 2.21% at v182, 1.46% at v183 with stratified sampling
and a wider history clamp, and 1.19% at v185 with local coverage
reconstruction. The synthetic reference measured 0.06%. These are
single-frame diagnostics. A change in the number of twigs also changes
this number.

The near and medium tests use the same rooted geometry. The blade has a
shared centre row, curved sides and tapered ends. Smaller veins fade
as their projected spacing drops. The surface carries pigment, slope
and roughness variation. The 5 second v190 approach clip visits the
same range in both directions. Tracking up to 90 corners in the middle
40% of the frame width, from 30% to 80% of frame height, the largest
change in median flow magnitude between successive pairs was 0.282 px.
This includes camera travel, compression and wind. It is not an estimate
of attachment error on a particular leaf. Leaf margins now roll in
opposite directions, with zero displacement at the stalk.

### Motion and timing check

A stronger boil initially reversed the return flow behind the curtain.
The original two-pool test caught it. The turbulent term in the stream
function now follows the direction of the roller. Ledge impacts remove
inward velocity against a local bed normal. A limited rebound redirects
the same parcel. The 5 cm height field cannot represent a cavity underneath
an overhang. Spray still uses an approximate volume around the impacts.

We evaluated 76 combinations of spray, collision and aeration settings.
The chosen setting averaged 13.06 versus 14.26 for the unadjusted v191b
setting at 0, 1.75, 3.25 and 4.85 s. The slide response narrowed the
curtain compared with the target. The side view revealed plants growing
inside the flow. Clearing the central 7 m below the lip removed 86 new
rosette instances and 13 cached plants. Final frame comparison at time 0
with the synthetic target follows. Lower means closer.

| Build | Mean | Shade | Sun | Ledge | Pine | Sky | Fall | Spray | Pool |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| v169 | 28.92 | 23.30 | 24.76 | 23.88 | 54.00 | 26.08 | 29.90 | 15.61 | 33.85 |
| v195 | 12.79 | 6.92 | 10.71 | 10.72 | 24.58 | 12.61 | 8.78 | 15.89 | 12.13 |

Spray is slightly further from the reference than v169. The pine
region has the largest residual. The final canopy crop measured 1.43%
outliers after changing the tree layout. The narrow pale crest and
repeated faces on the left bank are still visible.

Matched five-second v177b and v195 clips use the same camera driver and
encoder. In each fixed view, compute mean absolute grey change between
successive frames, then take the median across all 299 pairs. The
near crop changed from 2.050 to 0.761 levels and the branch crop from
1.244 to 0.923. The forest canopy crop (middle 60% of width, top third)
changed from 4.587 to 0.962. Wind and changes in coverage contribute
to these numbers. They cannot isolate aliasing. On the moving approach
the peak change in median flow magnitude increased from 0.318 to
0.454 px and median grey change increased from 7.095 to 8.100.
In the low waterfall clip, 180 bank features tracked every 30 frames
and at the last frame had 0.028 px median and 0.432 px p95 displacement
from frame zero. This includes moving foliage.

Forcing an I-frame at frame 250 had made fine detail flash. Extending
the maximum group length to 300 reduced the near crop change at that
frame from 2.71 to 0.73 levels. All ten v195 desktop PNGs matched the
v194 build byte for byte. The only difference was the clip encoder.

On the active RTX 4070 SUPER desktop, exclusive GPU lock, 1920 x 1080,
default 14:30 UTC light, one CPU quota, v194. The timings cover the
Gym viewer. They exclude video encoding. The longer runs ended at P0
with graphics clocks between 2625 and 2775 MHz.

| Camera | Frames | FPS | GPU p99 ms | Submit p99 ms |
| --- | ---: | ---: | ---: | ---: |
| rim_leaf | 240 | 489.10 | 2.360 | 2.405 |
| rim_branch | 240 | 432.90 | 2.796 | 2.874 |
| rim_walk | 1200 | 476.43 | 2.686 | 2.990 |
| forest_edge | 1200 | 315.10 | 3.775 | 3.815 |
| falls_low | 240 | 200.44 | 5.640 | 5.710 |
| falls_low | 1200 | 201.75 | 5.760 | 5.718 |
| falls_bank | 240 | 212.56 | 5.633 | 5.919 |
| gorge_falls | 240 | 192.22 | 5.759 | 5.853 |
| style_gorge | 240 | 120.19 | 9.231 | 9.569 |
| style_gorge | 1200 | 121.68 | 9.106 | 9.217 |

The 240-frame low view lost 17.30 FPS from v169. Median opaque time
rose from 1.461 to 1.883 ms. The wide view lost 5.20 FPS from the first
v169 run. All of these short routes stayed below 10 ms GPU p99.
The full engine Dive was not run.

Final v195 checks over 1200 frames per view, same lock and desktop.
The dedicated morning run uses the same sun as the live comparison.
The foliage cameras and wide view retain the default afternoon sun.

| Camera | UTC | FPS | GPU p99 ms | Submit p99 ms |
| --- | --- | ---: | ---: | ---: |
| rim_leaf | 14:30 | 502.01 | 2.365 | 2.741 |
| rim_branch | 14:30 | 428.93 | 2.884 | 2.972 |
| rim_walk | 14:30 | 474.40 | 2.712 | 2.671 |
| falls_low | 08:30 | 198.64 | 5.690 | 5.809 |
| style_gorge | 14:30 | 120.19 | 9.192 | 9.355 |

The production v195 binary reproduced the comparison at 0, 1.75,
3.25 and 4.85 seconds with scores 12.79, 12.78, 13.01 and 13.68.
The most visible variation is in the sunlit wall and changing spray.
The source captures, matched foliage video and evaluation sheets are
in `gallery/2026-12-18/`. Use `leaf-motion-195.mp4` for the motion
comparison and `leaf-study-195.png` for the wider framing.

## Canyon currents, 2026-12-18

At v195 the lower water normal and foam had separate downstream scroll
speeds. They had no way to turn around a rock. The new surface solver
uses blocked lattice links at the same world coordinates as the visible
rock and river triangles. Both the local velocity and the pressure field
affect the reflection. The pool transfers momentum, bubbles and vertical
impulses. Foam transport uses wet neighbours only. A pair of staggered
midpoint traces carries the finer detail for 0.86 seconds per packet.

The [Bureau of Reclamation](https://www.usbr.gov/uc/envdocs/eis/gc/pdfs/Ch3/chap3-1.pdf#page=33)
describes separation, reattachment and reversed flow beyond a constriction.
[Flume work on boulder wakes](https://meetings-archive.aps.org/dfd/2024/r28/2/)
distinguishes the quiet lee of an emergent rock from the vertical roller
over a submerged one. These are qualitative checks. We do not have a
measured discharge, bed survey or velocity record for the gym site.

At v199 even the sheltered coves received the full longitudinal force.
At 30 s no wet cell exceeded 0.08 m/s upstream. In v208 the first 3 m
behind a blockage receive reduced forcing proportional to unobstructed
upstream distance. Water can still enter laterally and carry its own
momentum. The 3 m recovery distance is an estimate. The simulation starts
with downstream momentum and uses less drag and viscosity. At 30 s there
were 1,015 cells above that threshold, 48 between y=4 and 22 and 579
between y=-74 and -60. Peak upstream speeds in those bands were 0.17
and 0.86 m/s. In the same snapshot 567 cells exceeded 1.53 m/s total
speed, close to the numerical limit of 1.5375 m/s. The fast jets are
therefore speed limited. This comparison uses GPU field readbacks after
continuous 120 Hz steps, including 3.6 seconds of initial warmup.

Use the fixed river_wall and river_rocks clips for matched comparisons.
The current map is a diagnostic. Pink marks sampled upstream components
above 0.08 m/s. Colour encodes speed, arrows show direction. The solver
represents a horizontal layer and cannot resolve submerged vertical
rollers, undercut rock or individual droplets striking the walls.

## Submerged ledges, 2026-12-18

The v208 mask discarded the depth of every wet column. The rendered
terrain has about 7 m of clearance in the central reach and less than
20 cm in parts of the rapids. The GPU now receives centimetre clearance
and evolves a second D2Q9 distribution below the surface. It adds
13.5 MiB to the two state buffers. Each blocked fraction of a lower link
reflects the local incoming population. Pressure and drag exchanges have
opposite signs weighted by relative thickness. Only the surface layer
transports visible foam. Water below 75 cm acts as a reservoir.

[Relative submergence study](https://doi.org/10.1029/2024WR038282)
motivated checking vertical exchange near the upstream face. The solver
uses a pressure exchange proxy for upwelling. It has no vertically
resolved vortex cores, entrained air trajectories or measured site
discharge. The crest scale and rates are visual model parameters.

In the GPU test a 4 by 3 m shelf has 30 cm clearance in a 2 m channel.
The surface cells remain open and the shallow friction term is zero.
At warmup the surface turned outward by 0.127 m/s on either side and
crossed the centre at 0.612 m/s. The regression limits are 0.0625 m/s
outward and 0.25 m/s downstream. At 30 s the median speed over cells
with a lower layer between y=-74 and -60 was 0.504 m/s at the surface
and 0.101 m/s below. Between y=4 and 22 it was 0.659 and 0.616 m/s.
The map uses v210 velocity readbacks. v211 changes only the foam source
and displayed crest height, neither feeds back into velocity.

## Flow below 75 cm, 2026-12-18

The deep layer spans the remaining water down to the highest bed hit.
For each lattice link the shared depth limits how much water can pass.
The deep solver reconstructs its equilibrium distributions from stored
density and two velocity components. Full relaxation saves six planes
per buffer at the cost of stronger smoothing there. Pressure and drag
couple the deep current to the middle layer, which couples to the
surface. Two additional planes carry air. This adds 7.5 MiB across
the two buffers. No camera movement or distance threshold resets them.

A 90 cm submerged ridge in a 2 m channel affects only the third layer.
The GPU test checks for outward surface velocities on both sides above
the flat-bed control and above 0.0009765625 m/s (half float 0x1400).
The earlier 30 cm shelf test still checks for stronger deflection.
A missing bed hit behind the viewing window previously decoded to
20.47 m. The solver extends the nearest bed from the east across the gap.
This is an estimate. The maximum decoded depth in the scene is 7.93 m.

At 30 s, over cells with all three layers, GPU readbacks gave median
speeds of 0.582, 0.469 and 0.145 m/s from surface to bed. In the same
snapshot, the impact-weighted mean y was 34.40 m. Deep air, middle air
and returning flux had centroids at 33.12, 32.26 and 32.27 m.
This 2.13 m separation is between distributions, not an individual
bubble track. The gallery map normalizes each contour to its own peak.
Rates of injection, rise and dissolution are estimates. Vertical
trajectories and overturning within one layer remain unresolved.

## Sharp joints and shallow water, 18 December

The close references separate two processes. A large joint fixes the shape of a
slab. Transport wears exposed corners on loose material. Domokos et al. observed
that [the edges on their abraded pebbles changed before the principal dimensions](https://journals.plos.org/plosone/article?id=10.1371/journal.pone.0088657).
That experiment concerns transported clasts. The bedrock rule is a visual
hypothesis based on the [Øksna photographs](https://www.tripadvisor.com/Attraction_Review-g1006203-d23138545-Reviews-Oksna_Falls-Elverum_Elverum_Municipality_Hedmark_Eastern_Norway.html).
[Edge highlights](https://docs.blender.org/manual/en/4.5/modeling/meshes/editing/edge/bevel.html)
help judge the radius. Uniform bevels can still make the rock look machined.

- At the falls, an oblique cut retreats along a convex intersection of two planes.
  Existing shadow and collision generation use those faces too. Reject shrub
  sites smaller than 325 cm² so a chip does not generate another bush.
- For loose blocks, find oppositely wound shared edges. Move both sides of a
  selected ridge to the same two break points. Use the parent plane for most of
  the normal and the geometric normal for shadow bias. A narrow band around
  selected convex edges catches the light. The vertex roughness slot carries
  negative edge data on this material only. The metal slot marks the corner.
  Preserve both if rebuilding this cache.
- The cached stream has 1 m cells. Split the axes independently. At the rapids
  and upper pool, y spacing is 12.5 cm and typical x spacing is 25 cm. The
  underlying current still uses 12.5 cm cells. Pressure and returning air move
  the mesh. Slopes use the same height scale as displacement. Short gravity
  and capillary waves affect shading only. Fast bubbles lose detail according
  to their travel in a nominal 1/120 s exposure.
- Decode the solver's centimetre depth as two filtered bytes. Refract toward
  a procedural gravel bed and attenuate over the estimated optical path.
  Depth is approximate at overhangs. There is no individual pebble collision.
  The reflection plane tracks the downstream grade below the eye. It remains
  horizontal, so it cannot align with both ends of a sloping rapid at once.
  The HDR river alpha below -2 controls history retention. The translucent
  crest is a separate draw.

At 1080p the reflected river view uses 640 by 360. Small targets still use
half dimensions. Indoor studio mirrors retain the full target. At 1600 by
900, the v237 trial at one third dimensions changed mean absolute 8-bit
channel values by 0.321 over the falls image relative to the half-size v235.
In 1.28% of channels, the change exceeded five levels. This measures
sensitivity to resolution, not agreement with a photograph.

### Release v242, 1920x1080

Local RTX 4070 SUPER with the desktop active. Each view ran for 1200
frames after 90 warmup frames. The bench uses 14:30 UTC. The matched
gallery captures use 08:30 UTC. Busy P0 samples ranged from 2685 to
2865 MHz. The wide view alone sampled 2805 to 2865 MHz at >=90% load.

| View | FPS | GPU p99 ms | Submit interval p99 ms |
| --- | ---: | ---: | ---: |
| style_gorge | 111.44 | 9.869 | 10.240 |
| gorge_falls | 173.28 | 6.553 | 6.767 |
| river_skimming | 165.70 | 6.708 | 7.149 |
| river_break | 271.88 | 4.463 | 4.584 |
| rock_joint | 245.21 | 4.806 | 5.142 |
| plunge_pool | 180.39 | 6.342 | 6.815 |
| falls_crest | 215.56 | 5.240 | 5.675 |

The v213 wide measurements were 9.993 and 9.989 ms GPU p99, with
10.038 and 10.109 ms between submissions at p99. The wide frame interval
still misses the 10 ms target. The v213 falls run measured 178.57 FPS
and 6.680 ms GPU p99. The new falls run lost mean throughput even as GPU
p99 improved. These runs cover the Gym viewer only.

For comparisons, start with `v242-rock-water-pairs.png` and
`v242-current-comparison.mp4` in the December 18 gallery. v214 uses the
previous renderer with the new fixed cameras. v214ref adds rock_joint to
that same baseline. v243 tried two more oblique cuts and was reverted.

A second 1200-frame run measured 110.29 FPS wide (10.405 ms GPU p99,
10.873 ms submit interval p99). CPU record p99 rose from 3.779 to 7.461
ms. Busy P0 clocks were 2805 to 2835 MHz. No cause was isolated. The
repeat at gorge_falls gave 167.37 FPS, 7.215 ms GPU p99 and 7.304 ms
submit interval p99. River_rocks measured 261.99 FPS and 5.026 ms GPU
p99. River_shallows measured 289.30 FPS and 4.452 ms GPU p99.

### Above and below the spillway, v253

The original current grid stopped at y = 36 m and its visible weight
fell to zero at 34 m. The upper water starts at 38.5 m. Extend the grid
to 60 m. Keep rows 1024 through 1043 dry between the two elevations.
Clamp each reach's population and air lookups to its own open ends.
Reuse the actual bed, obstacles, depth layers, transport and surface
shading upstream. The upper weight fades from y = 54 to 60. The first
wet row had 31 cells with maximum clearance 11 cm. The vertex row is
pinned to the particle sheet. Surface advection approaches 3.12 m/s at
the brink. The jets still prescribe particle discharge, so this is not
a mass-conserving solver across the drop.

At the crest the mirror now follows the viewing direction as well as
the eye elevation. The secondary bank probe is an approximation when
both levels are visible. A distant surface retains the advected folds
as regular wave harmonics cease to resolve. At 1920x1080, 08:30 UTC,
take x = 993..1145 and y = 318..430 (end exclusive) of river_sill.
Subtract a Gaussian blur with sigma 4 px from 8-bit gray, multiply by
a separable Hann window and compute squared magnitudes with rfft2.
The largest bin at vertical frequency 1/12 through 1/4 cycles per pixel,
divided by the sum over all returned bins, fell from 3.44% in v246 to
0.77% in v253. This tracks a repeated pattern in one image. It does not
measure temporal stability.

Release, active local RTX 4070 SUPER, 1200 frames per view, 1920x1080.
All runs reached P0. Sill and wide remain outside the 10 ms gate.

| View | FPS | GPU p99 ms | Submit interval p99 ms |
| --- | ---: | ---: | ---: |
| river_sill | 93.35 | 11.930 | 12.201 |
| river_inlet | 240.77 | 5.120 | 5.490 |
| style_gorge | 107.21 | 10.623 | 10.806 |
| gorge_falls | 164.90 | 7.005 | 7.237 |

## Upper waterfall banks, v254 to v259

The east bank camera exposed a pale strip where the steep ground meets
the woodland mask. Scatter roots on the underlying triangles, including
upper shelves. Reject normals below 0.31 vertical and bury roots 12 mm
along the negative face normal. Blend moss, soil and footprint-filtered
needles over the transition so openings between plants still read as ground.

Quick runs on the active RTX 4070 SUPER desktop, 480 frames at 1920x1080.
Each entry gives wall FPS and GPU p99 in milliseconds.

| View | v254 control | v258 dense | v259 reduced |
| --- | --- | --- | --- |
| bank_east | 360.95 / 3.474 | 347.61 / 3.766 | 328.98 / 3.422 |
| bank_edge | 446.17 / 2.797 | 415.10 / 2.686 | 374.36 / 2.683 |
| gorge_falls | 171.81 / 6.670 | 163.57 / 7.055 | 168.78 / 6.802 |
| style_gorge | unmeasured | unmeasured | 113.73 / 10.136 |

The final pass removes 570,360 pre-cull triangles from v258. Close views
lost wall throughput despite comparable GPU p99. Check CPU submission
before increasing density. The wide view remains over the 10 ms target.

## West rim pines, v260 to v262

[Forestry England](https://www.forestryengland.uk/tree-species/scots-pine)
describes an open crown and lower branch loss in mature Scots pine. The
two adjacent trees in rim_pines shared the same variant and almost the
same scale. Preserve clear lower trunks but spread out the live limbs.
Vary the uphill silhouette in the main and mirror passes and give two
existing spruce more height. The uphill instance adjustment uses its
one-metre site cell. Recheck this if the forest points change.

480 frames, 1920x1080 on the active RTX 4070 SUPER desktop. Same triangle
count as v259. Wider crowns change coverage. Single runs do not isolate
that cost from desktop load.

| View | v259 GPU p99 ms | v262 GPU p99 ms | v262 wall FPS |
| --- | --- | --- | --- |
| rim_pines | unmeasured | 4.139 | 302.88 |
| gorge_falls | 6.802 | 7.073 | 164.87 |
| style_gorge | 10.136 | 10.206 | 108.88 |

### Under the connector, 2026-12-19

The bank probe lives at (0, -18, 1.5), above the slab. Its sky and
treetops are visible in the capture even for a pane below the deck.
Reflected rays on the two facing facades now check the deck, the far
wing and the water before using the capture. These are broad returns.
They do not resolve individual girders or mullions.

The deck edges follow tools/layout_v1.py. The nine walk-on panels in
each row are spaced 1.6 m about x=2.775 and centered between the outer
girder pairs in tools/structure_stage.py. At river height, approximate
each row as a continuous strip. The two low openings provide directional
fill on rock, with a separate return from the illuminated west glazing
after dusk. This is an irradiance approximation with fixed glazing
output, not a measurement of the room luminaires.

Run `python3 viewer/gorge_pass.py` to generate the tracks for gym-live
under construction/out/live. Use camera gorge_falls with --track and
--time 2. At 1280x720, 14:30 UTC, use gorge-cut.json to check the
sheltered ledge (x 40 to 744, y 408 to 494) against the exposed control
(x 1120 to 1249, y 252 to 455). At 22:00 compare the river below the
panels (x 10 to 479, y 580 to 699). Compare gorge-cross.json in both
directions and gorge-pass.json through the two deck edges. The anchors
and camera samples are independent of light level and resolution.
