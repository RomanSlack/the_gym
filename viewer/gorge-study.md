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
