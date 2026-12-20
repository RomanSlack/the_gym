"""Continuous 60 Hz scanner-to-north-deck shot and its procedural stereo mix."""
import json
from pathlib import Path

import numpy as np
from scipy.interpolate import CubicSpline, PchipInterpolator

OUT = Path(__file__).resolve().parents[1]/"construction/out/live"
FPS, RATE = 60, 48000
WALK, HOLD = 19, 20
SCAN = 2.55
STRIDE = .715  # metres per footfall


def smooth(x):
    x = np.clip(x,0,1)
    return x*x*(3-2*x)


def poses():
    # Open scanner lane zero, west end of the bench, then behind the deck chair.
    controls = np.array([[16.45,.865],[13.5,.865],[11,.865],[8.2,.97],[5.5,1.37],
                         [3,2.18],[1.18,3.63],[.32,5.45],[.16,7.5],
                         [.13,8.95],[-.25,9.8],[-1.22,10.28],[-2.2,10.38]])
    arc = np.r_[0,np.cumsum(np.linalg.norm(np.diff(controls,axis=0),axis=1))]
    curve = CubicSpline(arc,controls,bc_type="natural")
    samples = curve(np.linspace(0,arc[-1],3001))
    length = np.r_[0,np.cumsum(np.linalg.norm(np.diff(samples,axis=0),axis=1))]
    clock = np.arange((WALK+HOLD)*FPS)/FPS
    # Slow at the reader. The final 13.3 seconds of walking are unchanged.
    t = PchipInterpolator([0,.93,1.45,2.32,2.8,3.35,3.95,4.60,5.70,19],
                          [0,.93,1.45,2.02,2.09,2.15,2.4,2.84,3.70,17])(np.minimum(clock,WALK))
    t = np.where(clock>=5.7,clock-2,t)
    # Ease through the reader, slow down at the chairs and plant both feet.
    walk_clock = np.arange(17*FPS+1)/FPS
    speed = PchipInterpolator([0,2,3,4,9,12,14,15.9,17],
                              [1.36,1.31,1.02,1.29,1.38,1.24,1.12,.81,0.])(walk_clock)
    travel = np.cumsum(speed)
    s = np.interp(t,walk_clock,(travel-travel[0])*length[-1]/(travel[-1]-travel[0]))
    speed = np.gradient(s)*FPS
    xy = np.column_stack([np.interp(s,length,c) for c in samples.T])
    # Gaze leads the turn through the open bay. Keep looking at the falls
    # through the last two lateral steps, rather than swinging left again.
    x,y = xy.T
    yaw = np.radians(PchipInterpolator([0,2.7,4.2,7.3,9.5,11.7,14,17],
                                       [180,181,179,156,121,101,96,90.479])(np.minimum(t,17)))
    pitch = np.radians(PchipInterpolator([0,2.6,4.4,7,8.4,9.6,10.22,11.6,12.8,14,17],
                                         [-5,-11,-4,-6,-34,-60,-76,-34,-6,-8,-10.833])(np.minimum(t,17)))
    glance = smooth((clock-1.05)/1.35)*(1-smooth((clock-2.57)/1.38))
    yaw -= np.radians(16)*glance
    pitch -= np.radians(17)*glance
    gait = 2*np.pi*(s/STRIDE+.18)
    weight = smooth(speed/.95)
    lateral = .023*np.sin(.5*gait)*weight
    z = 1.639+.12*np.clip((x+6.45)/18.45,0,1)-.012*weight*np.cos(gait-.65)
    eyes = np.c_[x+lateral*np.sin(yaw),y-lateral*np.cos(yaw),z]
    aim = eyes+np.c_[np.cos(yaw),np.sin(yaw),np.tan(pitch)]*12
    return [[eye.tolist(),target.tolist(),20] for eye,target in zip(eyes,aim)]


def write_track():
    track = poses()
    (OUT/"waterfall-walk.json").write_text(json.dumps(track))
    return track


if __name__=="__main__":
    write_track()
