"""Write the F3 stream walk and fixed/round-trip comparison tracks at 60 Hz."""
import json
import math
from pathlib import Path


def walk():
    for i in range(840):
        t = i/839
        u = max(0,min(1,(t-.43)/.46))
        k = u*u*(3-2*u)
        y = -6.45+14*(t+.055*math.sin(math.tau*t))
        eye = [-9.+.5*k,y,-8.18-.86*k]
        target = [-8.3+1.35*k,y+5.4-4.5*k,-9.32-.15*k]
        yield eye,target,19+8*k


def probe(a):
    return [-8.5-3.1*a,-6.35-1.1*a,-9.03+.92*a],[-7.04,-5.4,-9.42],24


if __name__ == "__main__":
    out = Path(__file__).resolve().parents[1]/"construction/out/live"
    out.mkdir(parents=True,exist_ok=True)
    tracks = {"walk": list(walk()), "near": [probe(0)]*90, "far": [probe(1)]*90,
              "cross": [probe(.5-.5*math.cos(math.tau*i/239)) for i in range(240)]}
    for name, poses in tracks.items():
        (out/f"den-{name}.json").write_text(json.dumps(poses))
