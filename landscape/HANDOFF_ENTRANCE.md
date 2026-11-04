# Entrance landscape: handoff (2026-11-04)

For a fresh session picking up the entrance approach. Read `landscape/REALISM_RULES.md` first.

## Target

`landscape/imagegen/entrance_v1/v4grandspruce_0.png` (gpt-image-2 edit of our clean plate). Roman chose it. Match it.

## State

- Shot: `ENT_SKY=bright ENT_SUN=210 ENT_FAR=170 ENT_MEM=30 landscape/render.sh approach` (about 2.5 min, about 23 GB peak).
- Latest: `construction/renders/stage_5_ent_approach_bright_v005.jpg`.
- Flip page: `landscape/compare/approach_bright.html` (`python3 landscape/compare_page.py approach_bright <ref>`).
- Grade: Roman picked **02** (`landscape/grades/approach_v1/`). It's baked into the compositor.
- Tools:
  - `landscape/grade_test.py` and `landscape/grade_variants.py` grade the per-shot linear EXR in `landscape/work/`.
  - `/tmp/metrics.py`-style region colour picking against v4 worked well. Redo it per element.

## Roman's verdict on v005: "terrible ... embarrassing". Honest list of what is wrong

- **Ferns:** 3 procedural fern models + 1 lady-fern photo card, repeated thousands of times. They read as identical clones in rows. Not cohesive with the ground.
- **Stones:**
  - The road walls use 24 shapes of one box-projected texture.
  - They're blocky, evenly coursed and lit flat on top.
  - They clip into a flat bank plane, with no soil or moss transition.
- **Pavement:** smooth pale grey (brightness 0.55 vs v4's 0.31). No visible aggregate, no darker edges, no debris.
- **Ground:** banks and caps are flat planes with a moss photo, and you can see under their lips. There's no mossy mounding.
- **Wall-top planting:** reads as a clipped box hedge.
- **Island spruce:** the dense `specimen_spruce` is dark and self-shadowed. v4's is slim, open and shaggy.
- **Not done:** the reception birch replacement (a small rounded broadleaf), road-edge debris, the roof hills, the background trees, interior lights (warmed in code, verify they show).

## What went wrong in the method (don't repeat)

- Whole-frame tweak-and-render loops, then calling it progress. Judge **crops of one element next to the same crop of v4**, and say plainly when it's worse.
- Few prototypes scattered densely makes clones. Each plant type needs many distinct variants (generated photo cutouts, many seeds), mixed with grass, moss and litter so nothing repeats in rows.

## Suggested method

Do one element at a time in a small studio scene (like `landscape/test_gran.py`), side by side with the v4 crop:

1. **Asphalt:** a generated photo texture (dark, fine aggregate) plus edge grime and debris decals.
2. **Wall:** a generated dry-stone wall photo for colour and height; real rubble shapes, bedded in soil, with moss in the joints.
3. **Ferns and banks:** many generated fern cutouts in varied sizes, sparser, mixed with grass and moss mounds.
4. **Island spruce:** slim and open, like v4.

Only then return to the full frame.
