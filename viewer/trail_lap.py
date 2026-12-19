"""Build a two-minute, 60 Hz bridge-to-bridge lap from the live tread."""
import json

import numpy as np
from scipy.ndimage import gaussian_filter1d

from viewer.prepare import ROOT, site


def lap():
    features = json.loads((ROOT / "model/building.json").read_text())["site"]["features"]
    ground = np.load(ROOT / "construction/out/finished_1m.npy", mmap_mode="r")
    routes, bridges = site.paths(features, ground)
    path = np.vstack([bridges[1][:-1], routes[0][0][:-1], bridges[0][:-1], routes[1][0]])
    assert np.allclose(path[0], path[-1])
    distance = np.r_[0., np.linalg.norm(np.diff(path, axis=0), axis=1).cumsum()]
    start = np.argmin(np.linalg.norm(bridges[1][:, :2] - [.22, 32.51], axis=1))
    length = distance[-1]
    n = round(length / .2)
    ds = length / n
    s = (distance[start] + np.arange(n) * ds) % length
    xyz = np.column_stack([np.interp(s, distance, c) for c in path.T])

    # Keep the eye on the tread while looking through bends.
    eye = gaussian_filter1d(xyz, .65 / ds, axis=0, mode="wrap")
    eye[:, 2] += 1.86
    soft = gaussian_filter1d(xyz, 3.3 / ds, axis=0, mode="wrap")
    forward = np.roll(soft, -round(6 / ds), axis=0) - np.roll(soft, round(1 / ds), axis=0)
    x, y, z = forward.T
    yaw = np.unwrap(np.arctan2(y, x))
    pitch = np.arctan2(z, np.hypot(x, y)) - .157

    # Allocate extra frames to turns. Ease out of and back into the bridge shot.
    turn = np.abs(np.angle(np.exp(1j * (np.roll(yaw, -1) - yaw))))
    cost = ds + 22 * gaussian_filter1d(turn, .65 / ds, mode="wrap")
    clock = np.r_[0., cost.cumsum()]
    t = np.arange(7200) / 60
    travel = np.clip(np.minimum(t - 4, 117 - t) / 2.5, 0, 1).cumsum()
    at = travel / travel[-1] * clock[-1]
    blend = np.clip(np.minimum((t - 2.2) / 3.2, (119.5 - t) / 3.5), 0, 1)
    blend = blend**2 * (3 - 2 * blend)
    opening = np.array([.22, 33.82, 3.06])
    x, y, z = [-3.8, 36.95, -4.1] - opening
    pos = np.column_stack([np.interp(at, clock, np.r_[c, c[0]]) for c in eye.T])
    pos = opening + blend[:, None] * (pos - opening)
    yaw = np.interp(at, clock, np.unwrap(np.r_[yaw, yaw[0]]))
    yaw += (1 - blend) * np.angle(np.exp(1j * (np.arctan2(y, x) - yaw)))
    pitch = blend * np.interp(at, clock, np.r_[pitch, pitch[0]]) + (1 - blend) * np.arctan2(z, np.hypot(x, y))
    aim = pos + np.column_stack([np.cos(yaw)*np.cos(pitch), np.sin(yaw)*np.cos(pitch), np.sin(pitch)])
    print(f"{length:.2f} m, peak yaw {np.degrees(abs(np.diff(yaw))).max()*60:.1f} deg/s")
    return [[a, b, 18] for a, b in zip(pos.round(5).tolist(), aim.round(5).tolist())]


if __name__ == "__main__":
    poses = lap()
    for part in range(4):
        dest = ROOT / f"construction/out/live/lap-{part}.json"
        dest.write_text(json.dumps(poses[part*1800:(part+1)*1800]))
