"""Paste a border render (ENT_BORDER) into the last full frame, as the next version (never overwriting).
    python3 landscape/patch.py approach_bright x0,y0,x1,y1 [base_version]
The patch is the full scene with only that rectangle sampled, so its light is exact; only what falls outside the rectangle
(a shadow reaching past it) stays as the base had it."""
import re
import sys
from pathlib import Path
from PIL import Image
R = Path(__file__).resolve().parents[1] / "construction" / "renders"
shot, box = sys.argv[1], [float(v) for v in sys.argv[2].split(",")]
ver = lambda p: int(re.search(r"_v(\d+)\.jpg$", p.name).group(1))
fulls = sorted(R.glob(f"stage_5_ent_{shot}_v*.jpg"), key=ver); patch = sorted(R.glob(f"stage_5_ent_{shot}_patch_v*.jpg"), key=ver)[-1]
base = R / f"stage_5_ent_{shot}_v{int(sys.argv[3]):03d}.jpg" if len(sys.argv) > 3 else fulls[-1]
b = Image.open(base).convert("RGB"); p = Image.open(patch).convert("RGB"); W, H = b.size
x0, y0, x1, y1 = int(box[0] * W) + 1, int(box[1] * H) + 1, int(box[2] * W) - 1, int(box[3] * H) - 1
b.paste(p.crop((x0, y0, x1, y1)), (x0, y0))
out = R / f"stage_5_ent_{shot}_v{ver(fulls[-1]) + 1:03d}.jpg"; b.save(out, quality=92)
print("wrote", out.name, "=", base.name, "+", patch.name)
