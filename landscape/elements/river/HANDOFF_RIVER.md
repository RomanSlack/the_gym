# River / gorge: handoff (2026-11-05, night)

Roman, after the approach was done: "now we focus more on the water and rocks ... moss on the rocks, the sides". Then
"keep it moving, getting more and more realistic, amazing lighting" (overnight, stop at midnight).

## Targets (Roman picked)

- `landscape/imagegen/river_v1/gorge_0.png`: the hero gorge view (camera `style_gorge`, from the downstream rim)
- `landscape/imagegen/river_v1/falls_2.png`: falls 1 close up (camera `gorge_falls`, new, in construction/scene.py CAMS)

Both are gpt-image-2 edits of our clean plates (`plate_*.png` beside them, 3 versions each).

## How it's built: a studio, not the scene yet

Nothing here is in `construction/scene.py` yet. Everything lives in `landscape/elements/river/` as elements applied on top
of a cut-down copy of the stage 5 scene:

- `make_base.py` -> `work/base.blend` (gitignored, 95 MB): site + building shell + forest (no interiors). Rebuild after the
  stage 5 scene is rebuilt.
- `studio.py -- gorge|falls [draft]` with `RIVER_EL=walls,rocks,water,falls,rims,light` (order matters: rocks needs walls'
  material; rims needs rocks for its ray casts). Run under `systemd-run --user --scope -p MemoryMax=26G -p MemorySwapMax=0
  nice -n 19 /snap/blender/current/blender -b landscape/elements/river/work/base.blend -t 12 --python ...` (see its docstring).
  ~45 s and 6-9 GB a render, ~5 min and 14 GB with `rims` (its ray casting is slow in Python).
- `renders/river_<cam>_vNNN.jpg` + `renders/notes.json`; `page.py` -> `compare.html` (ours | target, arrow keys);
  `renders/side_*.jpg` = before / after / target strips.

The elements:

| file | what |
| --- | --- |
| `walls.py` | rock material (generated photos `maps/rockdry` from gorge_0, `maps/rockwet` from falls_2, wet band by water level + falls spray, moss on up faces, toned) and the old cliff skin remeshed solid through a volume + displaced by two Poly Haven scans (aerial_rocks_02, rock_face_03; `assets/manifest.json`) |
| `rocks.py` | THE WALLS (Roman: "rock brushes ... bigger rocks ... through actual geology"): 16 granite blocks cut by planes along the joint sets, fused, scan chips; ~870 stacked along the cliff skin and the ground patch's steep faces, flat face to the gorge; the skin pushed 1 m back as the gaps |
| `water.py` | a closed water body (absorption + teal in-scatter), flow ripples, ~40 wet boulders in the T1-T2 cascade with foam streaks |
| `falls.py` | both falls as ~60 ballistic strands in 3 layers (glassy lip, white streaks, torn bottom, thinner to the sides) + a mist volume; the old flat sheets hidden |
| `rims.py` | moss carpet on the forest floor; ferns / bilberry / grass on up-facing rock + ground within 12 m of the river (ray cast) |
| `light.py` | the approach's approved light for the gorge: sky with its sun clipped + warm Sun lamp 250 / 38 deg, AgX High Contrast, grade 02 |

Latest: `river_gorge_v027.jpg`, `river_falls_v039.jpg` (falls v9, backlit: `RIVER_SUN=300 RIVER_SUN_EL=22`; strip `side_falls_morning.jpg`) (all elements + light); strips `renders/side_*_night.jpg`
(where we were when Roman went to sleep | now | target). Roman hasn't seen anything after the falls v1 / blocks v1 strips.

## Open (honest list)

- **Ferns: solved by crack ferns** (rims v4-v5): the ledge-top ferns render (ferntest.py) but from a camera at rim height
  319 of 351 hide behind nearer blocks; 700 ferns now grow out of the wall faces (sideways casts from the river). They're
  clustered round ~70 seeps/joints (rims v6); next: grass tufts and moss mats hanging over the edges among them.
- A tiny square card shows at ~(1450, 805) in the gorge frame (a rim object; find which).
- The blocks rise above the old rim ground in places (a parapet of block tops); the target has ledges and moss mats on top.
- Falls 2 and the cascade below the gorge camera are untouched by the falls pass except the strands.
- Falls (2026-11-06 morning, Roman: "make the waterfall look amazing ... keep grinding till perfect"): notched lip, 5 layers, glassy tongue, splash droplets, plunge foam mound, real waves + drifting foam. Next: dark rock showing through gaps at the lip (falls_2), a spray plume that catches light, foam rafts more visible from the low camera.
- Then: put the elements into the real scene (`construction/scene.py` stage 5 site, or an `entrance_study`-style shot
  script), and re-render the real `style_gorge` + `gorge_falls` cameras.
