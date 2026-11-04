"""Fetch free BlenderKit materials (Roman: "use blenderkit") into ~/.cache/the_gym/blenderkit/<id8>/ (outside git: the
repo is public; BlenderKit's free licence lets us render with them, not redistribute). Free assets download without a
login. Skips what is already there.   python3 landscape/elements/road/fetch_blenderkit.py"""
import json, sys, time, urllib.request, uuid
from pathlib import Path
ROOT = Path(__file__).resolve().parents[3]
CACHE = Path.home() / ".cache" / "the_gym" / "blenderkit"
UA = {"User-Agent": "the_gym-assets/1.0"}


def get(url):
    return urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=60).read()


man = json.loads((ROOT / "assets" / "manifest.json").read_text())
for a in man.get("blenderkit", []):
    out = CACHE / a["id"][:8]; f = out / "material.blend"
    if f.exists():
        print("have", a["name"]); continue
    r = json.loads(get(f"https://www.blenderkit.com/api/v1/search/?query=asset_base_id:{a['id']}"))["results"][0]
    files = {x["fileType"]: x["downloadUrl"] for x in r["files"]}
    url = files.get("resolution_" + a.get("res", "2K")) or files["blend"]
    fp = json.loads(get(url + "?scene_uuid=" + str(uuid.uuid4())))["filePath"]
    out.mkdir(parents=True, exist_ok=True); f.write_bytes(get(fp))
    (out / "asset.json").write_text(json.dumps(dict(name=r["name"], id=a["id"], license=r.get("license"), author=r.get("author", {}).get("fullName")), indent=1))
    print("got", a["name"], f.stat().st_size // 1024, "kB"); time.sleep(2)
