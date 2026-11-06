"""The river flip page: each studio version beside the gpt-image target Roman picked for its camera (gorge_0 / falls_2),
same height, arrow keys flip versions.   python3 landscape/elements/river/page.py   ->  landscape/elements/river/compare.html"""
import json
import re
from pathlib import Path

HERE = Path(__file__).resolve().parent
TARGET = {"gorge": "../../imagegen/river_v1/gorge_0.png", "falls": "../../imagegen/river_v1/falls_2.png"}
notes = json.loads((HERE / "renders" / "notes.json").read_text()) if (HERE / "renders" / "notes.json").exists() else {}
items = {c: [dict(v=m.group(1), src=f"renders/{p.name}", note=notes.get(f"{c}_{m.group(1)}", ""))
             for p in sorted((HERE / "renders").glob(f"river_{c}_v*.jpg"), reverse=True) if (m := re.search(r"_v(\d+)", p.stem))]
         for c in TARGET}
html = """<!doctype html><meta charset=utf-8><title>river vs target</title><style>body{margin:0;background:#111;color:#ddd;font:14px system-ui}
#bar{padding:8px 14px;display:flex;gap:14px;align-items:center}b{font-size:18px;color:#fff}button,select{background:#333;color:#fff;border:0;padding:6px 12px;border-radius:4px}
.row{display:flex;gap:8px;padding:0 8px;justify-content:center}.lab{color:#999;padding:2px 0}img{display:block}</style>
<div id=bar><select id=cam onchange="i=0;show()"><option>gorge</option><option>falls</option></select><button onclick=go(-1)>&larr; newer</button><b id=num></b>
<button onclick=go(1)>older &rarr;</button><span style="margin-left:auto;color:#777">arrow keys flip, the target on the right</span></div>
<div class=row><div><div class=lab>ours</div><img id=a></div><div><div class=lab>target</div><img id=b></div></div>
<script>const IT=ITEMS,T=TGT;let i=0;function show(){const it=IT[cam.value];if(!it.length)return;a.src=it[i].src;b.src=T[cam.value];
num.textContent='v'+it[i].v+'  '+it[i].note+'  ('+(i+1)+'/'+it.length+')'}
function fit(){const w=(innerWidth-40)/2,h=Math.min(innerHeight-90,w*9/16);a.style.height=b.style.height=h+'px'}
a.onload=b.onload=fit;onresize=fit;function go(d){const n=IT[cam.value].length;i=(i+d+n)%n;show()}
document.onkeydown=e=>{if(e.key=='ArrowRight')go(1);if(e.key=='ArrowLeft')go(-1)};show()</script>"""
(HERE / "compare.html").write_text(html.replace("ITEMS", json.dumps(items)).replace("TGT", json.dumps(TARGET)))
print("wrote", HERE / "compare.html", {c: len(v) for c, v in items.items()})
