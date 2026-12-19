"""Write a 60 Hz walk through F1 for gym-live --track."""
import json
from pathlib import Path

import numpy as np


def ease(t):
    u = np.clip(t, 0, 1)
    return u*u*(3-2*u)


def move(a, b, t):
    return np.asarray(a)*(1-t)+np.asarray(b)*t


def poses():
    # Clear the open lane before drifting toward the centre of the span.
    for t in np.linspace(0, 1, 540):
        x = 15.6-14*(.6*t+.4*ease(t))
        y = .865-2.215*ease((10.75-x)/9)
        z = 1.57+.12*np.clip((x+6.45)/18.45, 0, 1)
        yield [x,y,z], move([7,.51,1.45], [-10,-1.35,2.13], ease(t)), 22

    # North deck, then one of the south floor panels.
    for t in np.linspace(0, 1, 240):
        u = .6*t+.4*ease(t)
        yield [5.12-1.75*u,.74+3.14*u,1.55], [3.45,10.1,1.36], 20
    for t in np.linspace(0, 1, 240):
        u = .55*t+.45*ease(t)
        yield [4.32-1.86*u,-5.19-.78*u,1.55], move([2.91,-6.8,-.98], [2.72,-6.78,-2.32], ease(t)), 26

    # Kilden, aisle and one open leaf. Keep the lens clear of the seat.
    for t in np.linspace(0, 1, 360):
        x = -2.8-7.28*(.54*t+.46*ease(t))
        yield [x,-1.35+.22*ease(t),1.61], [-11.75,-1.35,1.59-.26*ease(t)], 23
    for t in np.linspace(0, 1, 360):
        u = .5*t+.5*ease(t)
        yield [-15.05-5.58*u,-3.28-.19*u,1.53], move([-23,-2.73,1.55], [-20.74,-.25,1.74], ease(t)), 21
    for t in np.linspace(0, 1, 270):
        u = .49*t+.51*ease(t)
        yield [-21.3+.57*ease(2*u),-3.49+2.29*u,1.56], move([-20.44,.42,1.95], [-21.74,.35,1.4], ease(t)), 20
    for t in np.linspace(0, 1, 210):
        u = .52*t+.48*ease(t)
        yield [-20.61+.38*u,-1.02+.18*u,1.55], [-19.7,0,1.47-.17*u], 28

    # Stay on the wash side of the outward-opening shower doors.
    for t in np.linspace(0, 1, 300):
        u = .55*t+.45*ease(t)
        yield [-20.8-4.16*u,-5.65+.14*ease(t),1.51], [-28.3,-6.32,1.4], 21
    for t in np.linspace(0, 1, 240):
        u = .35*t+.65*ease(t)
        yield [-27.42-.38*u,-5.12-1.45*u,1.57], [-28.18,-9.21,1.47-.16*ease(t)], 22

    # Return along the other wing and look back to the cafe.
    for t in np.linspace(0, 1, 270):
        u = .5*t+.5*ease(t)
        yield [-15.10-5.47*u,6.82-.16*u,1.57], move([-25,6.1,1.55], [-20.7,3.3,1.79], ease(t)), 20
    for t in np.linspace(0, 1, 240):
        u = .36*t+.64*ease(t)
        yield [-5.7+2.25*u,-2.4+u,1.64], [11.6,-.9,2.1], 19


if __name__ == "__main__":
    path = Path(__file__).resolve().parents[1]/"construction/out/live/connector-tour.json"
    track = [[list(eye),list(target),lens] for eye,target,lens in poses()]
    path.write_text(json.dumps(track))
    print(path, len(track), "frames")
