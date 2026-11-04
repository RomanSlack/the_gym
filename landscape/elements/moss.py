"""Moss as real fuzz (Roman on ferns v009: "it is just missing that mossy ground under growth"): short hair-curve strands
(1-3.5 cm) standing off a surface, leaning every way, in cushion clumps, coloured from deep green through yellow-green to a
little brown. Used on the bank floor under the plants and on the boulder's moss caps.
    moss.fuzz(rng, name, coll, P, Nrm)   P, Nrm: (n, 3) root points + surface normals
"""
import math

import bpy
import numpy as np

PAL = np.array([[0.05, 0.09, 0.02], [0.09, 0.14, 0.03], [0.15, 0.19, 0.04], [0.13, 0.11, 0.05]])   # deep, mid, yellow-green, brown
PW = np.array([0.35, 0.35, 0.22, 0.08])


def mat():
    m = bpy.data.materials.get("moss_fuzz")
    if m:
        return m
    m = bpy.data.materials.new("moss_fuzz"); m.use_nodes = True
    N, L = m.node_tree.nodes, m.node_tree.links; b = N["Principled BSDF"]
    at = N.new("ShaderNodeAttribute"); at.attribute_name = "col"; at.attribute_type = "GEOMETRY"
    L.new(at.outputs["Color"], b.inputs["Base Color"]); b.inputs["Roughness"].default_value = 0.7; b.inputs["Specular IOR Level"].default_value = 0.2
    tr = N.new("ShaderNodeBsdfTranslucent"); L.new(at.outputs["Color"], tr.inputs["Color"])
    mx = N.new("ShaderNodeMixShader"); mx.inputs[0].default_value = 0.3
    L.new(b.outputs[0], mx.inputs[1]); L.new(tr.outputs[0], mx.inputs[2]); L.new(mx.outputs[0], N["Material Output"].inputs["Surface"])
    return m


def fbm(P, scale, octaves=4, seed=0):
    """Smooth value noise (fractal, 0..1) at points P (n, 3): irregular, unlike sums of sines (v014's moss holes were blobs)."""
    P = np.asarray(P, np.float64) / scale; tot = np.zeros(len(P)); amp, norm = 1.0, 0.0
    for o in range(octaves):
        i = np.floor(P).astype(np.int64); f = P - i; f = f * f * (3 - 2 * f)
        def h(dx, dy, dz):
            k = (i[:, 0] + dx) * 73856093 ^ (i[:, 1] + dy) * 19349663 ^ (i[:, 2] + dz) * 83492791 ^ (seed + o) * 2654435761
            return ((k * 2246822519) % 1000003) / 1000003.0
        x0 = h(0, 0, 0) * (1 - f[:, 0]) + h(1, 0, 0) * f[:, 0]; x1 = h(0, 1, 0) * (1 - f[:, 0]) + h(1, 1, 0) * f[:, 0]
        x2 = h(0, 0, 1) * (1 - f[:, 0]) + h(1, 0, 1) * f[:, 0]; x3 = h(0, 1, 1) * (1 - f[:, 0]) + h(1, 1, 1) * f[:, 0]
        y0 = x0 * (1 - f[:, 1]) + x1 * f[:, 1]; y1 = x2 * (1 - f[:, 1]) + x3 * f[:, 1]
        tot += amp * (y0 * (1 - f[:, 2]) + y1 * f[:, 2]); norm += amp; amp *= 0.5; P = P * 2.03
    return tot / norm


def cushion(P, scale=0.35, seed=0.0):
    """0..1 clumpiness at points P: moss grows in cushions, taller in their middles."""
    return np.clip((fbm(P, scale, 4, int(seed * 1000)) - 0.3) / 0.4, 0, 1)


OLIVE = (np.array([[0.06, 0.08, 0.015], [0.12, 0.13, 0.025], [0.2, 0.2, 0.04], [0.14, 0.11, 0.04]]), np.array([0.3, 0.35, 0.27, 0.08]))   # rock moss (v4: olive, yellow tops)


def fuzz(rng, name, coll, P, Nrm, h=(0.01, 0.035), radius=0.0006, seg=3, pal=(PAL, PW), clump=0.35):
    n = len(P)
    c = cushion(P, clump, seed=rng.uniform(0, 6))
    H = rng.uniform(*h, n) * (0.15 + 1.0 * c ** 1.5)                    # clumps: nearly flat between the cushions
    lean = rng.normal(0, 0.45, (n, 3)); lean -= (lean * Nrm).sum(1, keepdims=True) * Nrm   # lean sideways off the normal
    d = Nrm + lean; d /= np.linalg.norm(d, axis=1, keepdims=True)
    t = np.linspace(0, 1, seg + 1)
    pos = P[:, None, :] - Nrm[:, None, :] * 0.004 + d[:, None, :] * (H[:, None, None] * t[None, :, None])
    pos[:, :, 2] -= (H[:, None] * 0.25 * t[None, :] ** 2)                # the tips droop a little
    cv = bpy.data.hair_curves.new(name); cv.add_curves([seg + 1] * n)
    cv.position_data.foreach_set("vector", pos.astype(np.float32).ravel())
    R = np.repeat((radius * (1 - 0.6 * t))[None, :], n, 0)
    ra = cv.attributes.get("radius") or cv.attributes.new("radius", "FLOAT", "POINT"); ra.data.foreach_set("value", R.astype(np.float32).ravel())
    k = rng.choice(len(pal[0]), n, p=pal[1])
    col = pal[0][k] * rng.uniform(0.75, 1.3, (n, 1)) * (0.8 + 0.4 * c[:, None])         # cushion tops lighter, their sides darker
    C = np.concatenate([np.clip(col, 0, 1), np.ones((n, 1))], 1).astype(np.float32)
    ca = cv.attributes.new("col", "FLOAT_COLOR", "CURVE"); ca.data.foreach_set("color", C.ravel())
    cv.materials.append(mat())
    o = bpy.data.objects.new(name, cv); coll.objects.link(o)
    print(name, "moss strands", n, flush=True)
    return o
