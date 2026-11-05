"""Cut the v4-matching crops from an element's studio renders and write its flip page (ours left, v4 right, arrow keys).
    python3 landscape/elements/element_page.py ferns
Crops are in normalised frame coordinates (v4 is the 16:9 plate reshaped to 3:2, so the same fractions frame the same ground)."""
import json, os, re, sys
from pathlib import Path
from PIL import Image
HERE = Path(__file__).resolve().parent
el = sys.argv[1]; D = HERE / el
CROPS = {"road": {"road": (0.31, 0.76, 0.72, 1.0), "foot_r": (0.75, 0.74, 0.95, 1.0), "foot_l": (0.08, 0.8, 0.46, 1.0)}, "ferns": {"bank": (0.749, 0.547, 1.0, 1.0), "close": (0.814, 0.625, 1.0, 0.898), "rock": (0.833, 0.488, 1.0, 0.645), "wall_l": (0.0, 0.664, 0.404, 0.9375), "wall_r": (0.716, 0.635, 1.0, 1.0), "road": (0.31, 0.76, 0.72, 1.0), "foot_r": (0.75, 0.74, 0.95, 1.0)}, "spruce": {"tree": (0.39, 0.0, 0.63, 0.76), "crown": (0.44, 0.04, 0.6, 0.36), "skirt": (0.39, 0.45, 0.63, 0.76)}}[el]
v4 = Image.open(HERE.parents[1] / "landscape" / "imagegen" / "entrance_v1" / "v4grandspruce_0.png").convert("RGB")
def cut(im, b, h=900):
    W, H = im.size; c = im.crop((int(b[0] * W), int(b[1] * H), int(b[2] * W), int(b[3] * H))); return c.resize((round(c.width * h / c.height), h), Image.LANCZOS)
(D / "crops").mkdir(exist_ok=True)
for k, b in CROPS.items():
    p = D / "crops" / f"v4_{k}.jpg"
    if not p.exists():
        cut(v4, b).save(p, quality=92)
items = []
NOTES = json.loads((D / "renders" / "notes.json").read_text()) if (D / "renders" / "notes.json").exists() else {}   # version -> label
for f in sorted((D / "renders").glob(f"{el}_full_v*.jpg"), key=lambda p: -int(re.search(r"_v(\d+)", p.stem).group(1))):
    v = re.search(r"_v(\d+)", f.stem).group(1); im = None
    for k, b in CROPS.items():
        p = D / "crops" / f"{el}_{k}_v{v}.jpg"
        if not p.exists():
            im = im or Image.open(f).convert("RGB"); cut(im, b).save(p, quality=92)
    items.append(dict(v=v, full=f"renders/{f.name}", note=NOTES.get(v, ""), **{k: f"crops/{el}_{k}_v{v}.jpg" for k in CROPS}))
html = """<!doctype html><meta charset=utf-8><title>EL vs v4</title><style>body{margin:0;background:#111;color:#ddd;font:14px system-ui}
#bar{padding:8px 14px;display:flex;gap:14px;align-items:center}b{font-size:20px;color:#fff}button{background:#333;color:#fff;border:0;padding:6px 12px;border-radius:4px}
.row{display:flex;gap:8px;padding:0 8px 8px;justify-content:center;height:calc(100vh - 80px)}.row>div{display:flex;flex-direction:column;min-width:0}.row img{display:block;width:auto}.lab{color:#999;padding:2px 0}</style>
<div id=bar><button onclick=go(-1)>&larr; newer</button><b id=num></b><button onclick=go(1)>older &rarr;</button>
<select id=view onchange=show()>OPTS<option value=full>full frame</option></select><span style="margin-left:auto;color:#777">arrow keys flip, v4 on the right</span></div>
<div class=row><div><div class=lab>ours</div><img id=a></div><div><div class=lab>v4</div><img id=b></div></div>
<script>const it=ITEMS,V4=V4S;let i=0;function show(){const k=view.value;a.src=it[i][k];b.src=V4[k];num.textContent='v'+it[i].v+'  '+it[i].note+'  ('+(i+1)+'/'+it.length+')'}
function fit(){const A=a.naturalWidth/a.naturalHeight||1.5,B=b.naturalWidth/b.naturalHeight||1.5;
const h=Math.min(innerHeight-110,(innerWidth-40)/(A+B));a.style.height=b.style.height=h+'px'}
a.onload=b.onload=fit;onresize=fit;function go(d){i=(i+d+it.length)%it.length;show()}document.onkeydown=e=>{if(e.key=='ArrowRight')go(1);if(e.key=='ArrowLeft')go(-1)};show()</script>"""
v4s = {k: f"crops/v4_{k}.jpg" for k in CROPS}; v4s["full"] = os.path.relpath(HERE.parents[1] / "landscape" / "imagegen" / "entrance_v1" / "v4grandspruce_0.png", D)
html = html.replace("EL", el).replace("ITEMS", json.dumps(items)).replace("V4S", json.dumps(v4s)).replace("OPTS", "".join(f"<option>{k}</option>" for k in CROPS))
(D / "compare.html").write_text(html); print("wrote", D / "compare.html", len(items), "versions")
