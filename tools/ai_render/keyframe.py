"""AI render test, step 2: a geometry-locked photoreal keyframe from a base render (Seedream 5 Pro edit on fal).

    python3 tools/ai_render/keyframe.py <base.png> <name> <prompt.txt> [n=2] [w=2560] [h=1440]

Writes landscape/imagegen/ai_render_test/keyframes/<name>_vNNN.png (never overwrites) + a 50/50 overlay on the base
(<name>_vNNN_overlay.jpg) for the drift check. The request id goes to rids.jsonl the moment it is submitted, each image to
disk the moment it comes back.
"""
import json
import os
import sys
import time
from pathlib import Path

sys.path.insert(0, os.path.expanduser("~/.claude/skills/fal-video/scripts"))
os.environ.setdefault("FAL_KEY_FILE", os.path.expanduser("~/.config/fal/key_anishot"))  # the anishot key (Roman); the Design_Mockup one is out of balance
from fal_client import download, poll_and_fetch, submit, upload  # noqa: E402
from PIL import Image  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "landscape/imagegen/ai_render_test/keyframes"
OUT.mkdir(parents=True, exist_ok=True)
EP = "bytedance/seedream/v5/pro/edit"

base, name, ptxt = Path(sys.argv[1]), sys.argv[2], Path(sys.argv[3]).read_text()
opt = dict(a.split("=", 1) for a in sys.argv[4:])
W, H, N = int(opt.get("w", 2560)), int(opt.get("h", 1440)), int(opt.get("n", 2))
EP = opt.get("ep", EP)

url = upload(str(base))
payload = {"prompt": ptxt, "image_urls": [url], "image_size": {"width": W, "height": H}, "num_images": N}
rid = submit(EP, payload)
with open(OUT / "rids.jsonl", "a") as f:
    f.write(json.dumps({"t": time.strftime("%F %T"), "ep": EP, "rid": rid, "name": name, "base": str(base)}) + "\n")
print("submitted", rid, flush=True)
res = poll_and_fetch(EP, rid, interval=10, timeout=900)
if not res:
    sys.exit("no result")
src = Image.open(base).convert("RGB")
for im in res.get("images", []):
    v = 1 + max([int(p.stem.split("_v")[-1]) for p in OUT.glob(f"{name}_v*.png") if p.stem.split("_v")[-1].isdigit()] or [0])
    dst = OUT / f"{name}_v{v:03d}.png"
    download(im["url"], str(dst))
    gen = Image.open(dst).convert("RGB")
    Image.blend(src.resize(gen.size), gen, 0.5).save(OUT / f"{name}_v{v:03d}_overlay.jpg", quality=88)
    print("kept", dst.name, gen.size, flush=True)
