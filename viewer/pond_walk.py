"""Fixed views and 60 Hz walk past the east pond along the existing running loop."""
import json

import numpy as np

from viewer.prepare import ROOT, OUT, site


def walk():
    features = json.loads((ROOT/"model/building.json").read_text())["site"]["features"]
    routes, _ = site.paths(features,np.load(ROOT/"construction/out/finished_1m.npy",mmap_mode="r"))
    p = np.vstack([r for r,_ in routes])
    p = p[(abs(p[:,0]-301)<18)&(abs(p[:,1]-165)<12)]
    p = p[p[:,0].argsort()]
    for x in np.linspace(311,293,720):
        y,z = [np.interp(x,p[:,0],q) for q in p[:,1:].T]
        yield [x,y,z+1.66],[.52*x+.48*301-3,180,-.65],27


if __name__ == "__main__":
    tracks = {
        "walk": list(walk()),
        "trail": [([303,165.85,1.55],[300,181,-.5],26)]*120,
        "shore": [([305,169,.24],[295,179,-.4],26)]*120,
        "high": [([313,148,24],[301,179,-.7],26)]*120,
    }
    for name, poses in tracks.items():
        (OUT/f"pond-{name}.json").write_text(json.dumps(poses))
