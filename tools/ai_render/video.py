"""AI render test, step 3: a short video from an approved keyframe (Seedance on fal, the anishot key).

    python3 tools/ai_render/video.py <keyframe.png> <name> <prompt.txt> [secs=5] [res=720p] [ep=...] [clip=<clay.mp4>]

Writes landscape/imagegen/ai_render_test/videos/<name>_vNNN.mp4 (never overwrites); the request id goes to rids.jsonl
the moment it is submitted.
"""
import json
import os
import sys
import time
import urllib.error
from pathlib import Path

sys.path.insert(0, os.path.expanduser("~/.claude/skills/fal-video/scripts"))
os.environ.setdefault("FAL_KEY_FILE", os.path.expanduser("~/.config/fal/key_anishot"))
from fal_client import download, poll_and_fetch, submit, upload  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "landscape/imagegen/ai_render_test/videos"
OUT.mkdir(parents=True, exist_ok=True)

kf, name, ptxt = Path(sys.argv[1]), sys.argv[2], Path(sys.argv[3]).read_text()
opt = dict(a.split("=", 1) for a in sys.argv[4:])
EP = opt.get("ep", "bytedance/seedance-2.5/reference-to-video")
payload = {"prompt": ptxt, "image_urls": [upload(str(kf))], "duration": opt.get("secs", "5"),
           "aspect_ratio": "16:9", "resolution": opt.get("res", "720p"), "generate_audio": False}
if "clip" in opt:
    payload["video_urls"] = [upload(opt["clip"])]
try:
    rid = submit(EP, payload)
except urllib.error.HTTPError as e:
    sys.exit(f"submit {e.code}: {e.read().decode()[:600]}")
with open(OUT / "rids.jsonl", "a") as f:
    f.write(json.dumps({"t": time.strftime("%F %T"), "ep": EP, "rid": rid, "name": name, "kf": str(kf)}) + "\n")
print("submitted", rid, flush=True)
res = poll_and_fetch(EP, rid, interval=20, timeout=1800)
if not res:
    sys.exit("no result")
v = 1 + max([int(p.stem.split("_v")[-1]) for p in OUT.glob(f"{name}_v*.mp4") if p.stem.split("_v")[-1].isdigit()] or [0])
dst = OUT / f"{name}_v{v:03d}.mp4"
download(res["video"]["url"], str(dst))
print("kept", dst.name, flush=True)
