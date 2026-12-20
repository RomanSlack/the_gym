"""Locate single-frame light reversals after bidirectional motion compensation."""
import argparse
import csv

import cv2
import numpy as np


def check(path,begin,end):
    cv2.setNumThreads(1)
    cap = cv2.VideoCapture(path,cv2.CAP_FFMPEG,[cv2.CAP_PROP_N_THREADS,2])
    fps = cap.get(cv2.CAP_PROP_FPS)
    if not fps:
        raise ValueError(path)
    start = round(begin*fps)
    cap.set(cv2.CAP_PROP_POS_FRAMES,start)
    grid = np.indices((270,480),dtype='f')[::-1].transpose(1,2,0)
    motion = cv2.DISOpticalFlow_create(cv2.DISOPTICAL_FLOW_PRESET_ULTRAFAST)
    frames = []
    for frame in range(start,round(end*fps)):
        ok,image = cap.read()
        if not ok:
            break
        small = cv2.resize(image,(480,270),interpolation=cv2.INTER_AREA)
        frames.append(cv2.cvtColor(small,cv2.COLOR_BGR2GRAY))
        if len(frames)<3:
            continue
        prev,now,nxt = frames
        diffs = []
        for other in (prev,nxt):
            uv = grid+motion.calc(now,other,None)
            ref = cv2.remap(other,uv,None,cv2.INTER_LINEAR,borderMode=cv2.BORDER_REPLICATE)
            diffs.append(now.astype('f')-ref)
        # Only count changes against BOTH neighbours in the same direction.
        a,b = diffs
        spike = np.where(a*b>0,np.minimum(abs(a),abs(b)),0)
        # Reject thin silhouettes exposed by parallax or a walking camera.
        spike = cv2.erode(spike,np.ones((2,2),'B'))
        spike[:4] = spike[-4:] = spike[:,:4] = spike[:,-4:] = 0
        strength = cv2.blur(spike,(16,16))
        y,x = np.unravel_index(strength.argmax(),strength.shape)
        yield frame-1,round((frame-1)/fps,3),round(float(strength[y,x]),2),x,y,int((spike>12).sum())
        frames.pop(0)
    cap.release()


if __name__=="__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("video")
    cli.add_argument("report")
    cli.add_argument("--begin",type=float,default=0)
    cli.add_argument("--end",type=float,default=37)
    args = cli.parse_args()
    with open(args.report,"x",buffering=1) as dst:
        out = csv.writer(dst)
        out.writerow(("frame","second","score","x480","y270","area"))
        for row in check(args.video,args.begin,args.end):
            out.writerow(row)
