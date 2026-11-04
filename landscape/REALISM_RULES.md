# Realism rules for the landscape renders

Written 2026-11-04, from Roman comparing our Blender approach render (`construction/renders/stage_5_ent_approach_golden_v021.jpg`)
with five gpt-image-2 photo edits of the same frame (`landscape/imagegen/entrance_v1/`). **v4 (`v4grandspruce_0.png`) is
the chosen direction** (v5, the forest brought into the island, was the runner-up). These rules apply to every exterior
render from now on: check each new render against them, and against v4, before showing it.

Roman: "you can obviously see the realism ... the ground is almost so alive and the pavement looks so good and you got
those clouds and the lighting looks so realistic ... these are all solvable things."

## 1. The island: v4's spruce, on moss

- One Norway spruce, **the size in v4**: big and grand, but **not a massive Christmas tree**. It has a natural
  **shagginess**: uneven tiers, hanging shoots, light coming through. It's well kept but not sheared.
  (Round 15's `specimen_spruce` went too far towards a dense, even cone: loosen it toward v4.)
- The island floor is **deep, living cushion moss** (v4's "ring of moss"). Not lingonberry, not bare ground.

## 2. The road edge: dry-stacked granite walls

- Low **dry-stacked granite walls** (stones laid without mortar) line both sides of the road and hold back the banks.
  Irregular stones, tight joints, moss and soil in the joints, the top course uneven.
- The planting is **let grow toward the walls**: ferns, blueberry and grass spill over the top and soften the line.

## 3. The banks: a wild, living forest edge

- The forest on either side **looks alive and wild**, as if left to grow right down to the walls.
- **Mixed, layered planting**, not one even mix: several kinds of **ferns**, blueberry, grasses, young spruce, and
  **moss filling the ground** between them.
- **Mossy rocks**: boulders half-sunk, with moss on their tops and lichen on their faces.
- **Tree bark that looks alive**: real texture that lights up where the sun hits the trunks.
- **Depth and darkness inside the forest**: the left side's deep shadow under the canopy, real depth with shapes still
  readable in it (not flat black), and tree shadows thrown across the ground and the road.

## 4. Debris at the edges (very important)

- **Swept-aside debris along the wall foot and the road edges**: needles, small leaves, twigs, soil and grit, gathered
  in the gutter as if the road had been brushed and it all ended up at the sides.
- The road itself stays clean; the dirt concentrates in a narrow band against the walls, thicker in the corners.

## 5. The sod roof

- The living roof is **taller and fuller**: a thicker, higher growth that reads as a hill at a distance, catching the sun.
- **Moss, ferns and grasses** up there, uneven, natural: it reads as a piece of the forest floor lifted onto the roof.

## 6. Background trees

- Distant trees can be **lower detail**, but they keep **the same randomness**: different heights, shapes, lean and
  density, gaps between them. No repeated silhouettes, no evenly spaced row.

## 7. The image itself (the "photo" look)

Roman: "the shadows look so dark, the sky looks, everything looks washed out ... the focus or something of the building
is completely weird, whereas everything's super sharp and good in the AI one ... this is the type of digital editing
someone would do on a photo shoot for a building like this."

Measured (v021 vs v4):

| | ours | v4 | the rule |
|---|---|---|---|
| pixels near black (< 0.08) | 19% | 9% | open the shadows: detail stays visible in the dark forest |
| median brightness | 0.31 | 0.26 | lower, richer midtones: not lifted, not grey |
| 98th-percentile brightness | 0.79 | 0.90 | let the highlights reach near-white: sunlit bark, cloud tops, the glass |
| edge sharpness (mean edge strength) | 19.7 | 39.1 | about twice the fine detail: no denoiser smear, sharp edges |
| sky | pale grey-blue | clear blue, crisp clouds | a deeper sky with crisp white clouds |

- **Grade it like an architecture photo shoot**: an S-curve (deep but open shadows, rich mids, bright clean
  highlights), a clean sky, a little local contrast/clarity.
- **Everything sharp**: no soft or smeared building. Denoise gently (or render more samples), add a light final
  sharpen, render at a higher resolution.
- Check the numbers above on every new render (`landscape/imagegen/entrance_v1/` holds the targets).

## 8. How to use these rules (extrapolated)

- **Life comes from variety and layering**: several species, sizes and ages together, never one plant repeated evenly.
- **Edges tell the story of care and time**: debris, moss in the joints, plants spilling over. Clean geometry with
  nothing at the edges reads as CGI.
- **Light needs texture to land on**: sunlit bark, moss, stone and roof growth are where realism shows; flat materials
  waste the sun.
- **Darkness is depth, not black**: shadows carry colour and shape.
- **Groomed means cared for, not perfect**: the feature tree and the walls look maintained; the forest is allowed to be
  wild right up to them.

## 9. Round 2 notes (Roman, v027 next to v4)

- **Light:** still washed out; the sun direction matters most. Our approach had the sun behind the camera (flat front
  light). Light the scene from the side or ahead, high enough to clear the forest by the road (a 19 deg sun left the
  whole cut in shade; the 48 deg kloofendal sun, `ENT_SKY=bright`, lights it).
- **Walls right at the asphalt:** no gravel shoulder. Stones of mixed sizes, weathered, not uniform blocks.
- **No divot behind the wall:** the bank must not dip behind the wall top.
- **The cap over the wall: rounded, mossy, "weed-whacked"**, low and soft, not a clipped hedge and not a flat strip.
- **Debris on the asphalt edges:** small brown leaves, dirt, sticks.
- **Mossy rocks: much more moss on the tops, rounded**, catching the light.
- **Many more ferns on the banks**: bend the truth for beauty.
- **Tree greens** match v4's warm green (ours read dark blue-grey).
- **Sky:** bright and glowing is good.
- **Living roof:** rounded hill shapes rising over the building.
- **Interior lights warmer and softer** (they read like harsh surgical light, cafe and daycare too).
- **Background trees** still read badly (style or colour): fix them.
- **Replace the birch by reception** with a smaller, rounded broadleaf tree (oak-like), not reaching the roof, no bright white spots.
- Study the reference closely for each change, and never use overlays to compare: put images side by side.
