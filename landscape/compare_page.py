"""A flip page: every render of one shot (newest first) on the left, the reference on the right, arrow keys flip.
    python3 landscape/compare_page.py approach_bright landscape/imagegen/entrance_v1/v4grandspruce_0.png
writes landscape/compare/<shot>.html (Roman: "an html where I can just flip through them with the actual reference on the right")"""
import json, os, re, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
shot, ref = sys.argv[1], ROOT / sys.argv[2]
out = ROOT / "landscape" / "compare"; out.mkdir(exist_ok=True)
fs = sorted((ROOT / "construction" / "renders").glob(f"stage_5_ent_{shot}_v*.jpg"), key=lambda p: int(re.search(r"_v(\d+)", p.stem).group(1)), reverse=True)
items = [[os.path.relpath(f, out), f.stem.replace("stage_5_ent_", "")] for f in fs]
html = """<!doctype html><html><head><meta charset="utf-8"><title>SHOT vs reference</title>
<style>body{margin:0;background:#111;color:#ddd;font:14px system-ui;height:100vh;display:flex;flex-direction:column}
#bar{padding:8px 14px;display:flex;gap:14px;align-items:center}#bar b{font-size:20px;color:#fff}
.row{flex:1;display:flex;gap:8px;padding:0 8px 8px;min-height:0}.pane{flex:1;display:flex;flex-direction:column;min-width:0}
.pane img{width:100%;height:100%;object-fit:contain;min-height:0}.lab{padding:4px 0;color:#aaa}
button{background:#333;color:#fff;border:0;padding:6px 12px;border-radius:4px;cursor:pointer;font-size:14px}</style></head><body>
<div id="bar"><button onclick="go(-1)">&larr; newer</button><b id="num"></b><button onclick="go(1)">older &rarr;</button>
<span style="margin-left:auto;color:#777">arrow keys flip</span></div>
<div class="row"><div class="pane"><div class="lab">Blender</div><img id="a"></div>
<div class="pane"><div class="lab">Reference</div><img src="REF"></div></div>
<script>const it=ITEMS;let i=0;function show(){a.src=it[i][0];num.textContent=it[i][1]+'  ('+(i+1)+'/'+it.length+')';}
function go(d){i=(i+d+it.length)%it.length;show();}
document.addEventListener('keydown',e=>{if(e.key==='ArrowRight')go(1);if(e.key==='ArrowLeft')go(-1);});show();</script></body></html>"""
html = html.replace("SHOT", shot).replace("REF", os.path.relpath(ref, out)).replace("ITEMS", json.dumps(items))
(out / f"{shot}.html").write_text(html); print("wrote", out / f"{shot}.html", len(items), "renders")
