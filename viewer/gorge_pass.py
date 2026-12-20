"""Matched 60 Hz lighting checks along the river and across the sheltered ledge."""
import json
import math
from pathlib import Path


def passage(t):
    y = -19+27*t
    turn = math.sin(t*math.pi)
    return [1+1.4*turn,y,-6.75-.65*turn], [3+9*turn**2,y+11,-5.1], 23


def cross(t):
    x = 1.6-5.2*math.cos(t*math.tau)
    return [x,-4,-7.52], [11,0,-6.35], 25


if __name__ == "__main__":
    out = Path(__file__).resolve().parents[1]/"construction/out/live"
    out.mkdir(parents=True,exist_ok=True)
    tracks = {
        "pass": [passage(i/599) for i in range(600)],
        "cross": [cross(i/299) for i in range(300)],
        "near": [([7,-5,-7.3],[11,0,-6.9],25)]*90,
        "cut": [([-4,2,-7.6],[11,-4,-5.8],24)]*90,
        "mouth": [([1,-21,-6],[3,-4,-4],21)]*90,
    }
    for name, poses in tracks.items():
        (out/f"gorge-{name}.json").write_text(json.dumps(poses))
