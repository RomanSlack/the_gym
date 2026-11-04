"""Ferns for the entrance banks, element 1 (Roman 2026-11-04: "ferns first"; v4's right bank is the target:
landscape/elements/ferns/ref/).

What v005 got wrong (HANDOFF_ENTRANCE): 3 procedural fern models + 1 photo card, cloned thousands of times in rows.
Here: 12 generated frond photos (male fern, lady fern, broad buckler, a young unfurling one, an aged one; src/ -> maps/
by the photoreal skill's leaf_cutout.py), and every frond is its own bent card: no two fronds or clumps alike.

A clump is one crown (a shuttlecock): 5-13 fronds of one species round the crown on the golden angle, the outer ones
long, low and arching, the inner ones shorter and upright (younger). Each frond rises from the crown, bends over toward
its tip (most of the bend in the outer half), rolls a little, and its two halves fold up from the rachis in a shallow V.
    import fern; fern.load(); o = fern.clump(rng, "male", size=0.8, name="f0", coll=coll)
"""
import json
import math
from pathlib import Path

import bmesh
import bpy
import numpy as np

HERE = Path(__file__).resolve().parent
MAPS = HERE / "maps"
SPECIES = {   # frond photos per species, with weights
    "male": [("maleferna", 1), ("malefernb", 1), ("malefernc", 1), ("malefernd", 0.35), ("maleferne", 0.5), ("uncurling", 0.05), ("oldfrond", 0.03)],
    "lady": [("ladyferna", 1), ("ladyfernb", 1), ("ladyfernc", 0.15)],
    "buckler": [("bucklera", 1), ("bucklerb", 1)],
}
ATLAS = {}
SX = (-1.0, -0.5, 0.0, 0.5, 1.0)          # across the card: left edge, mid-pinna, rachis, mid-pinna, right edge
MATS = {}


def _mat(card):
    m = bpy.data.materials.new("fern_" + card); m.use_nodes = True
    N, L = m.node_tree.nodes, m.node_tree.links; b = N["Principled BSDF"]; out = N["Material Output"]
    t = N.new("ShaderNodeTexImage"); t.image = bpy.data.images.load(str(MAPS / f"{card}_col.png"), check_existing=True)
    t.interpolation = "Cubic"
    tb = N.new("ShaderNodeTexImage"); tb.image = bpy.data.images.load(str(MAPS / f"{card}_bump.png"), check_existing=True)
    tb.image.colorspace_settings.name = "Non-Color"
    oi = N.new("ShaderNodeObjectInfo")                        # per clump: a little hue + value drift, no two the same
    hs = N.new("ShaderNodeHueSaturation"); L.new(t.outputs["Color"], hs.inputs["Color"])
    hr = N.new("ShaderNodeMapRange"); L.new(oi.outputs["Random"], hr.inputs[0]); hr.inputs[3].default_value, hr.inputs[4].default_value = 0.5, 0.52
    vr = N.new("ShaderNodeMapRange"); L.new(oi.outputs["Random"], vr.inputs[0]); vr.inputs[3].default_value, vr.inputs[4].default_value = 0.3, 0.48   # (v001 0.62-0.9, v002-5 0.4-0.6: lime and bright vs v4)
    L.new(hr.outputs[0], hs.inputs["Hue"]); L.new(vr.outputs[0], hs.inputs["Value"]); hs.inputs["Saturation"].default_value = 0.85
    L.new(hs.outputs[0], b.inputs["Base Color"]); b.inputs["Roughness"].default_value = 0.5
    b.inputs["Specular IOR Level"].default_value = 0.3
    bp = N.new("ShaderNodeBump"); bp.inputs["Strength"].default_value = 0.25; bp.inputs["Distance"].default_value = 0.002
    L.new(tb.outputs["Color"], bp.inputs["Height"]); L.new(bp.outputs[0], b.inputs["Normal"])
    tr = N.new("ShaderNodeBsdfTranslucent"); L.new(hs.outputs[0], tr.inputs["Color"])  # the low sun glows through
    mx = N.new("ShaderNodeMixShader"); mx.inputs[0].default_value = 0.3; L.new(b.outputs[0], mx.inputs[1]); L.new(tr.outputs[0], mx.inputs[2])
    tp = N.new("ShaderNodeBsdfTransparent"); mx2 = N.new("ShaderNodeMixShader")
    L.new(t.outputs["Alpha"], mx2.inputs[0]); L.new(tp.outputs[0], mx2.inputs[1]); L.new(mx.outputs[0], mx2.inputs[2])
    L.new(mx2.outputs[0], out.inputs["Surface"])
    return m


def load():
    ATLAS.update(json.loads((MAPS / "atlas.json").read_text()))
    for sp in SPECIES.values():
        for card, _ in sp:
            if card not in MATS:
                MATS[card] = _mat(card)


def _rot(v, axis, ang):
    axis = axis / np.linalg.norm(axis)
    return v * math.cos(ang) + np.cross(axis, v) * math.sin(ang) + axis * np.dot(axis, v) * (1 - math.cos(ang))


def frond(bm, uv, mat_i, base, az, length, aspect, elev, bend, roll, fold, droop=0.3, sway=0.0, seg=14):
    """One frond card: rachis from `base` at azimuth `az` (rad), rising at `elev`, bending down by `bend` toward the tip."""
    d = np.array([math.cos(elev) * math.cos(az), math.cos(elev) * math.sin(az), math.sin(elev)])
    side0 = np.array([-math.sin(az), math.cos(az), 0.0])
    w = length * aspect * 0.9                                   # (v004-6 x0.7: Roman "too pointy and spiky ... not opening wide enough")
    p = np.array(base, float); rows = []
    for i in range(seg + 1):
        t = i / seg
        d_i = _rot(_rot(d, side0, bend * t ** 1.6), np.array([0.0, 0, 1]), sway * t)   # bends over toward the tip, curves aside
        side = _rot(_rot(side0, np.array([0.0, 0, 1]), sway * t), d_i, roll * t)          # rolls a little along its length
        nrm = np.cross(side, d_i); nrm = nrm / np.linalg.norm(nrm)
        if nrm[2] < 0:
            nrm = -nrm
        half = w * 0.5
        # across the frond (v001-2 were flat cards): the pinnae rise from the rachis in a V, then droop at their tips
        row = [p + side * sx * half * math.cos(fold) + nrm * half * (abs(sx) * math.sin(fold) - sx * sx * droop) for sx in SX]
        rows.append((row, t))
        p = p + d_i * (length / seg)
    vs = [[bm.verts.new(v) for v in r[0]] for r in rows]
    us = [(sx + 1) / 2 for sx in SX]
    for i in range(seg):
        for j in range(len(SX) - 1):
            f = bm.faces.new((vs[i][j], vs[i][j + 1], vs[i + 1][j + 1], vs[i + 1][j])); f.material_index = mat_i; f.smooth = True
            for lp, (ii, jj) in zip(f.loops, ((i, j), (i, j + 1), (i + 1, j + 1), (i + 1, j))):
                lp[uv].uv = (us[jj], rows[ii][1])


def clump(rng, species, size, name, coll, loc=(0, 0, 0), lean_az=None, lean=0.0):
    """One crown. `size` = the longest frond (m). `lean_az`/`lean`: the crown tips toward a side (over a wall top)."""
    cards = SPECIES[species]; ws = np.array([w for _, w in cards]); ws = ws / ws.sum()
    n = int(np.clip(round(rng.normal(8 + 9 * min(size, 1.0), 1.5)), 6, 18))
    me = bpy.data.meshes.new(name); o = bpy.data.objects.new(name, me); coll.objects.link(o); o.location = loc
    used = []
    bm = bmesh.new(); uv = bm.loops.layers.uv.new("UVMap")
    a0 = rng.uniform(0, 2 * math.pi)
    for k in range(n):
        card = cards[rng.choice(len(cards), p=ws)][0]
        if card not in used:
            used.append(card)
        inner = k / max(n - 1, 1)                                # 0 = the first, outer fronds; 1 = the young inner ones
        az = a0 + k * 2.39996 + rng.normal(0, 0.25)
        length = size * rng.uniform(0.75, 1.05) * (1 - 0.35 * inner)
        elev = math.radians(rng.uniform(38, 55) + 20 * inner)   # (v001 32-50 straight: stiff; v003 18-38: a low carpet; v4: a vase that arches over)
        bend = math.radians(rng.uniform(55, 100) * (1 - 0.45 * inner))
        if lean_az is not None:                                  # the fronds facing the lean go lower and longer
            c_ = math.cos(az - lean_az)
            elev -= lean * 0.35 * max(c_, 0); length *= 1 + 0.2 * lean * max(c_, 0)
        if card == "uncurling":
            length *= 0.6; elev = math.radians(70); bend = math.radians(20)
        base = (rng.normal(0, 0.03 * size), rng.normal(0, 0.03 * size), -0.06)   # (the stipe in the ground: v001 showed bare sticks)
        frond(bm, uv, used.index(card), base, az, length, ATLAS[card]["aspect"], elev, bend,
              roll=rng.normal(0, 0.5), fold=math.radians(rng.uniform(10, 28)), droop=rng.uniform(0.12, 0.45), sway=rng.normal(0, 0.4))
    bm.to_mesh(me); bm.free()
    for c in used:
        me.materials.append(MATS[c])
    return o
