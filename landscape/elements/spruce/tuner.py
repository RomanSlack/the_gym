"""Live spruce tuner (Roman on approach v010: "can we make a slider system where in under 20 seconds I can see the rendering
and really tweak it with these sliders"): one Blender stays up with the spruce studio loaded; a page of sliders on
http://127.0.0.1:8770 posts the shape to it, it regrows only the tree and renders only the tree's crop (border render), next
to v4's crop. "save" writes tuned_NNN.json (studio.py renders it full: SPRUCE_KW="$(cat tuned_NNN.json)").
    systemd-run --user --scope -p MemoryMax=12G nice -n 19 /snap/blender/current/blender -b --factory-startup -t 12 --python landscape/elements/spruce/tuner.py
"""
import http.server
import json
import sys
import time
from pathlib import Path

import bpy

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent)]
import studio_common as S  # noqa: E402
import spruce  # noqa: E402

sc = S.setup(res=(3200, 1800), samples=24); coll = sc.collection
sc.render.resolution_percentage = 70
bpy.ops.mesh.primitive_plane_add(size=400, location=(0, 0, -0.55)); bpy.context.object.data.materials.append(S.bc.material("ground", (0.06, 0.07, 0.04), 0.95))
bpy.ops.mesh.primitive_cylinder_add(radius=4.5, depth=0.3, location=(62, 13, -0.55)); bpy.context.object.data.materials.append(S.bc.material("isle_moss", (0.09, 0.13, 0.03), 0.9))
S.bc.camera(sc, "approach", S.CAM["loc"], S.CAM["tgt"], S.CAM["lens"]); sc.camera = bpy.data.objects["approach"]
B = (0.39, 0.0, 0.63, 0.76)                                            # element_page's "tree" crop (x0, y0 top, x1, y1)
sc.render.use_border = True; sc.render.use_crop_to_border = True
sc.render.border_min_x, sc.render.border_max_x = B[0], B[2]; sc.render.border_min_y, sc.render.border_max_y = 1 - B[3], 1 - B[1]
sharp = next(n for n in sc.compositing_node_group.nodes if n.bl_idname == "CompositorNodeFilter")
OUT = Path.home() / ".cache" / "the_gym" / "spruce_tune"; OUT.mkdir(parents=True, exist_ok=True); N = [0]   # (not in the repo; snap Blender sees its own /tmp)
sc.render.image_settings.file_format = "JPEG"; sc.render.image_settings.quality = 92


def grow(p):
    for o in [o for o in bpy.data.objects if o.name.startswith("island_spruce_")]:
        d = o.data; bpy.data.objects.remove(o, do_unlink=True)
        if d is not None and d.users == 0:
            bpy.data.meshes.remove(d)
    p = dict(p); seed = int(p.pop("seed", 12)); sharp.inputs["Factor"].default_value = float(p.get("sharpen", 0.2))
    t0 = time.time(); spruce.make(seed, coll, (62.0, 13.0, -0.45), **p); t1 = time.time()
    N[0] += 1; stem = f"t_{int(time.time())}_{N[0]:03d}"; sc.render.filepath = str(OUT / f"{stem}.jpg"); bpy.ops.render.render(write_still=True)
    return dict(img=f"/img/{stem}.jpg", grow=round(t1 - t0, 1), render=round(time.time() - t1, 1))


SL = [("seed", 1, 60, 1, "seed (a different tree, same rules)"), ("H", 10, 20, 0.5, "height m"), ("R", 2, 6, 0.1, "skirt radius m"),
      ("cone", 0.6, 1.4, 0.05, "taper: 1 straight cone, <1 fuller middle, >1 slimmer middle"), ("z0", 0.3, 3, 0.1, "lowest limb m"),
      ("whorl_min", 0.2, 1.0, 0.02, "tier spacing min m"), ("whorl_max", 0.3, 1.4, 0.02, "tier spacing max m"), ("tier_air", 0, 1.2, 0.05, "extra air between the low tiers"),
      ("limbs_min", 2, 8, 1, "limbs per tier min"), ("limbs_max", 3, 9, 1, "limbs per tier max"), ("miss", 0, 0.5, 0.02, "missing limbs (gaps)"),
      ("sym", 0, 0.8, 0.05, "irregular spacing round the trunk (0 = symmetric)"), ("len_jit", 0, 0.4, 0.01, "limb length jitter (0 = even)"),
      ("elev0", -0.6, 0.3, 0.02, "limb angle at the bottom (- down)"), ("elev_k", 0, 1.2, 0.02, "limbs rise more toward the top"),
      ("droop", 0, 0.6, 0.02, "limb sag along its length"), ("end_up", 0, 0.8, 0.02, "tip swoop up"), ("lateral", 0, 1, 0.05, "side sprays off each limb"),
      ("sprays", 1, 10, 1, "foliage clumps per limb node (fullness)"), ("shoot", 0.4, 1.6, 0.05, "foliage clump size"), ("curtain", 0, 1, 0.05, "hanging branchlets"),
      ("low_curtain", 0, 1.2, 0.05, "extra hang on the lower crown"), ("low_reach", 0.1, 0.9, 0.05, "how high the lower hang reaches"),
      ("bottom", 0.2, 1, 0.05, "lower crown density (1 = as the rest)"), ("inner", 0, 1.5, 0.05, "fuller near the trunk toward the top"), ("spread", 0.1, 1.5, 0.05, "foliage scatter round each limb (low = crisp, distinct branches)"), ("needle_val", 0.5, 2.5, 0.05, "needle brightness"),
      ("needle_warm", 0, 1, 0.05, "needles toward sunlit yellow-green"), ("sharpen", 0, 1.5, 0.05, "post sharpen (compositor)")]
DEF = dict(spruce.P0, seed=12, needle_val=1.0, needle_warm=0.0, sharpen=0.2)
PAGE = """<!doctype html><meta charset=utf-8><title>spruce tuner</title><style>body{margin:0;background:#111;color:#ddd;font:13px system-ui;display:flex;height:100vh}
#s{width:360px;overflow:auto;padding:10px;background:#1a1a1a}label{display:block;margin:6px 0 0}input[type=range]{width:100%}.v{float:right;color:#fff}
#imgs{flex:1;display:flex;gap:8px;padding:8px;align-items:flex-start;justify-content:center}#imgs img{height:calc(100vh - 50px)}#st{padding:6px 10px;color:#9c9}
button{background:#333;color:#fff;border:0;padding:6px 10px;margin:4px 4px 0 0;border-radius:4px}</style>
<div id=s><div id=st>ready</div><button onclick=reset()>reset to v015</button><button onclick=save()>save</button><div id=sl></div></div>
<div id=imgs><div><div>ours (live)</div><img id=a></div><div><div>v4</div><img src=/v4.jpg></div></div>
<script>const SL=SLIDERS,DEF=DEFS;let P=Object.assign({},DEF),busy=false,again=false;
function build(){sl.innerHTML=SL.map(([k,a,b,s,t])=>`<label>${t}<span class=v id=v_${k}></span><input type=range id=r_${k} min=${a} max=${b} step=${s}></label>`).join('');
for(const [k] of SL){const r=document.getElementById('r_'+k);r.value=P[k];document.getElementById('v_'+k).textContent=P[k];
r.oninput=()=>{document.getElementById('v_'+k).textContent=r.value};r.onchange=()=>{P[k]=parseFloat(r.value);go()}}}
async function go(){if(busy){again=true;return}busy=true;st.textContent='growing + rendering...';const t=Date.now();
const r=await fetch('/render',{method:'POST',body:JSON.stringify(P)});const j=await r.json();a.src=j.img;
st.textContent=`done in ${((Date.now()-t)/1000).toFixed(1)} s (grow ${j.grow} s, render ${j.render} s)`;busy=false;if(again){again=false;go()}}
function reset(){P=Object.assign({},DEF);build();go()}
async function save(){const r=await fetch('/save',{method:'POST',body:JSON.stringify(P)});st.textContent='saved '+(await r.json()).file}
(async()=>{const q=new URLSearchParams(location.search).get('p');if(q){const r=await fetch('/preset/'+q);if(r.ok)Object.assign(P,await r.json())}build();go()})()</script>"""
PAGE = PAGE.replace("SLIDERS", json.dumps(SL)).replace("DEFS", json.dumps(DEF))


class H(http.server.BaseHTTPRequestHandler):
    def _send(self, code, body, ctype):
        self.send_response(code); self.send_header("Content-Type", ctype); self.send_header("Cache-Control", "no-store"); self.end_headers(); self.wfile.write(body)

    def do_GET(self):
        if self.path.split("?")[0] == "/":
            return self._send(200, PAGE.encode(), "text/html")
        if self.path == "/v4.jpg":
            return self._send(200, (HERE / "crops" / "v4_tree.jpg").read_bytes(), "image/jpeg")
        if self.path.startswith("/preset/"):                           # ?p=tuned_002 on the page loads it
            f = HERE / (Path(self.path).name + ".json")
            return self._send(200, f.read_bytes(), "application/json") if f.exists() else self._send(404, b"{}", "application/json")
        if self.path.startswith("/img/"):
            f = OUT / Path(self.path).name
            return self._send(200, f.read_bytes(), "image/jpeg") if f.exists() else self._send(404, b"", "text/plain")
        self._send(404, b"", "text/plain")

    def do_POST(self):
        p = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        if self.path == "/render":
            return self._send(200, json.dumps(grow(p)).encode(), "application/json")
        if self.path == "/save":
            n = len(list(HERE.glob("tuned_*.json"))) + 1; f = HERE / f"tuned_{n:03d}.json"; f.write_text(json.dumps(p, indent=1))
            return self._send(200, json.dumps(dict(file=f.name)).encode(), "application/json")

    def log_message(self, *a):
        pass


print("spruce tuner on http://127.0.0.1:8770", flush=True)
http.server.HTTPServer(("127.0.0.1", 8770), H).serve_forever()
