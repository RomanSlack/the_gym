"""Measured perspective study. No image is loaded to build or render this room."""
import json
from math import cos, sin, pi
from pathlib import Path
import numpy as np

from prepare import OUT, bake, lights, shell, viewer_manifest

ROOM = OUT/"calibration"
X, Y = -21., -14.
# Midpoints of the two pad ends in GymNation's photograph, on a 980 x 552 grid.
LANDMARKS = np.array([[246,449,510,398], [171,375,366,352], [132,348,286,326],
                      [105,322,238,305], [89,301,200,293], [78,286,174,281],
                      [69,276,158,271], [62,268,141,264]])


def fit():
    from scipy.optimize import least_squares
    # Constrain scale with the nominal 45 cm pad height. Seat and back lengths
    # differ between the photographed Matrix benches and our Rogue substitutes.
    feet = np.array([[247,544],[169,435],[125,384],[99,351],[86,325],[74,306],[66,291],[61,281]])

    def residual(params):
        f, yaw, pitch, x, y, z, step, length = params
        points = np.array([[[u, i*step, h] for u,h in
                            [(-length/2,.45),(length/2,.45),(-length/2,0)]] for i in range(8)])
        d = points-[x,y,z]
        forward = d @ [cos(yaw),sin(yaw),0.]
        depth = forward*cos(pitch)+d[...,2]*sin(pitch)
        u = 490+f*(d @ [sin(yaw),-cos(yaw),0.])/depth
        v = 276+f*(sin(pitch)*forward-cos(pitch)*d[...,2])/depth
        error = np.stack((u,v),-1).reshape(-1,6)-np.c_[LANDMARKS,feet]
        return np.r_[(error*[1,1,1,1,.25,.7]).ravel(),(length-1.36)*90,(z-1.51)*14,(yaw-.85)*8]

    return least_squares(residual,[715,.85,-.105,-2,-2.55,1.5,1.6,1.36]).x


def make_room(emit):
    m = shell.Mesh()
    dark = (.022,.022,.024,.58,.42,0)
    black = (.007,.007,.009,.57,.46,0)
    floor = (.115,.113,.098,.82,0,14)
    lamp = (4.4,5.,6.,.4,0,8)
    blue = (.018,.094,2.1,.3,0,8)
    warm = (14.,6.4,2.58,.3,0,8)

    def box(mat,x,y,z,w,d,h):
        pts = [(X+x+u*w/2,Y+y+v*d/2) for u,v in ((-1,-1),(1,-1),(1,1),(-1,1))]
        m.prism(mat,pts,z,z+h)

    def disc(mat,x,y,z,r,h):
        m.prism(mat,[(X+x+r*cos(t),Y+y+r*sin(t)) for t in np.arange(24)*pi/12],z,z+h)

    box(floor,3,11,-.2,18,36,.2)
    box(black,3,11,4.74,18,36,.22)
    for x in (-5.8,11.8):
        box(dark,x,11,0,.22,36,4.78)
    for y in (-6.9,28.9):
        box(dark,3,y,0,18,.2,4.78)
    for x in (-4.,-.9,2.3,5.5,8.7):
        box((.039,.027,.019,.64,.31,0),x+.42,11,4.03,.63,36,.59)
        for y in np.arange(-4.,29.,2.2):
            box(black,x+.42,y,4.014,.66,.04,.61)
            disc(black,x+.42,y,3.83,.133,.2)
            disc(dark,x+.42,y,3.82,.143,.017)
            for j in range(-3,4):
                box(black,x+.42+j*.029,y,3.816,.009,.18,.006)
        box(black,x-.56,11,4.58,.14,36,.11)
        for y in np.arange(-6.,29.,3.12):
            disc(black,x,y,4.,.009,.76)
            disc(black,x,y,3.95,.142,.12)
            disc(lamp,x,y,3.941,.113,.009)
            disc(black,x,y,4.07,.078,.09)
    for y in range(-6,29,4):
        box((.037,.024,.019,.7,0.,0),3,y,4.27,18,.34,.47)
        box(black,3,y-.18,4.34,18,.036,.036)
    # A mirror wall, divided into bays. Leave a dark soffit above the sign.
    for y in np.arange(-6.,28.,1.4):
        box((.13,.14,.16,.04,0.,7),8.91,y+.7,.07,.015,1.38,3.69)
        box(black,8.90,y,0,.055,.03,3.95)
    box(dark,9.,11,3.57,.4,36,1.12)
    for y in (-3.,4.,13.,20.,26.):
        box((.138,.134,.155,.83,0.,0),8.68,y,0,.63,.97,4.31)
        box(blue,8.32,y,3.68,.05,.94,.021)
    box(blue,8.66,18,3.56,.032,19,.032)
    # Marquee channel letters built from strips with individual incandescent bulbs.
    glyphs = {"I":"00 04","T":"04 24/14 10","S":"24 04 02 22 20 00",
              "Y":"04 12 24/12 10","N":"00 04 20 24","O":"00 04 24 20 00",
              "G":"24 04 00 20 22 12","A":"00 14 20/01 21","M":"00 04 12 24 20",
              "E":"24 04 00 20/02 22","'":"04 03"}
    def lettering(text,origin,step,level,scale,tint):
        for j,ch in enumerate(text):
            if ch==" ":
                continue
            for path in glyphs[ch].split("/"):
                points = np.array([[int(p[0]),int(p[1])] for p in path.split()])*scale
                for a,b in zip(points,points[1:]):
                    delta=b-a
                    side=np.array([-delta[1],delta[0]])*scale*.282/np.linalg.norm(delta)
                    def at(q,x):
                        if tint==blue:
                            return (X+origin+j*step+q[0],Y+28.71,level+q[1])
                        pos = [0.,.31,.83,1.07,1.53,1.84,2.43,3.02,3.66,4.19,4.58,5.13,5.47,6.12][j]
                        return (X+x,Y+origin-pos*step/.476-q[0]+q[1]*.12,level+q[1])
                    m.face((1.7,.48,.107,.4,0.,8) if tint==warm else tint,
                           [at(q,8.17) for q in (a+side,a-side,b-side,b+side)])
                    if tint==warm:
                        for q in np.linspace(a,b,round(np.linalg.norm(delta)/.073)+1):
                            m.face(tint,[at(q+.023*np.array([cos(t),sin(t)]),8.16) for t in np.arange(8)*pi/4])
    box((.036,.012,.007,.78,0.,8),8.25,7.85,2.53,.12,8.,.885)
    lettering("IT'S GAME TIME",11.86,.568,2.61,.177,warm)
    box((.114,.12,.134,.7,0.,0),2.5,28.81,0,14,.1,4.5)
    lettering("GYMNATION",1.6,.98,1.24,.244,blue)
    for x in (-3.1,-2.82,-2.54):
        box(blue,x+2.8,25.,0,.045,.06,2.94)
    for x in (.44,5.5,8.):
        box(dark,x,24.,0,.39,.39,4.4)
        box(blue,x-.19,23.78,.2,.018,.02,2.5)
    for y in (6.,10.,15.,18.,22.):
        box(blue,8.47,y,2.93,.024,.46,.024)
        box(dark,8.56,y,1.1,.032,1.5,1.8)
    for y in np.arange(.1,28.,1.4):
        box(black,8.83,y,2.11,.13,1.4,.025)
        box(black,8.83,y,1.48,.13,1.4,.025)
    for i in range(9):
        x,y=3.56,3.04*i
        if i==0:
            # Leg restraint on the decline station.
            box(dark,x-.64,y,.42,.055,.055,.31)
            for z in (.57,.73):
                shell.rod(m,"felt_black",(0,0,0),(X+x-.64,Y+y-.32,z),(X+x-.64,Y+y+.32,z),.074)
        for side in (-1,1):
            for j in range(4):
                theta=pi*j*.5
                disc((.72,.46,.044,.41,.11,0),x+.83+.118*cos(theta),y+side*.69,.86+.118*sin(theta),.015,.026)
    for x in (5.8,7.8):
        box(black,x,9.5,3.45,.05,29.,.05)
        for y in range(1,24,3):
            box(black,x,y,3.45,.023,.023,1.31)
    # Plated storage posts beside the press uprights.
    for i in range(9):
        y=3.04*i
        for side in [-1,1]:
            x=4.39
            yp=y+side*.54
            if i<4:
                box(dark,x,yp,0,.093,.078,1.09)
                box(dark,x-.12,yp,.02,.36,.091,.09)
            for z in (.35,.86):
                def spindle(mat,r,start,end):
                    ring=np.array([[r*cos(t),r*sin(t)] for t in np.arange(32)*pi/16])
                    def point(q,k):
                        return X+x+q[0],Y+yp+side*k,z+q[1]
                    for j,q in enumerate(ring):
                        p=ring[j-1]
                        m.face(mat,[point(p,start),point(q,start),point(q,end),point(p,end)])
                    for k in (start,end):
                        m.face(mat,[point(p,k) for p in ring])
                spindle((.37,.38,.39,.21,.93,0),.024,.02,.32)
                for k in range(2+i%3):
                    spindle((.019,.019,.023,.48,.13,0),.21 if z<.6 else .163,.063+k*.043,.101+k*.043)
    m.flush(emit)


def prepare():
    ROOM.mkdir(parents=True,exist_ok=True)
    f,yaw,pitch,x,y,z,step,_=fit()
    eye=np.array([x+X,y+Y,z])
    aim=eye+np.array([cos(pitch)*cos(yaw),cos(pitch)*sin(yaw),sin(pitch)])
    base=json.loads((OUT/"scene.json").read_text())
    base["panels"]=[]
    base["cameras"]={"gymnation":[eye.tolist(),aim.tolist(),36*f/980]}
    models={"room.bin":[np.eye(4).ravel().tolist()]}
    def place(name,x,y,angle=0,z=0):
        key="eq_"+name+".bin"
        if not (OUT/key).exists():
            raise FileNotFoundError(key)
        mat=viewer_manifest.mul(viewer_manifest.T(X+x,Y+y,z),viewer_manifest.Rz(angle))
        models.setdefault("../"+key,[]).append(np.ravel(mat).tolist())

    for i in range(-1,14):
        place("rogue-manta-ray-adjustable-bench",.044,i*step, -6. if i==-1 else 0.)
    for i in range(9):
        y=.02+3.04*i
        if i<4:
            place("life-fitness-olympic-flat-bench",3.56,y)
            place("hammer-strength-olympic-weightlifting-bars",3.985,y,90,1.057)
        else:
            place("atlantis-olympic-incline-bench-press-with-pivot-p338",3.56,y)
            place("hammer-strength-olympic-weightlifting-bars",3.88,y,90,1.31)

        if i<3:
            place("life-fitness-smith-machine",6.83,y,-90)
        else:
            place("hammer-strength-plate-loaded-iso-lateral-shoulder-press",6.68,y,-90)
        place("hammer-strength-select-chest-press",7.42,y+1.48,-90)
        if i>=3:
            place("life-fitness-olympic-flat-bench",1.84,y+1.2)
        if i>2:
            place("life-fitness-olympic-weight-tree",4.95,y+1.32,90)
    for i in range(6):
        place("hammer-strength-plate-loaded-iso-lateral-front-lat-pulldown",1.7*i-2,26.8,180)
        place("hammer-strength-select-pectoral-fly-rear-deltoid",-3.15,10.+2.6*i,-90)
    base["models"]=models
    base["studio"]=True
    bake("calibration/room.bin",[Path(__file__)],make_room)
    fixtures=[]
    def light(x,y,z,energy,color,aim=None):
        fixtures.append(dict(at=[X+x,Y+y],z=z,light=dict(type="AREA",energy=energy,color=color,
            size=.27,aim=aim or [X+x,Y+y,0.])))
    for x in (-4.,-.9,2.3,5.5,8.7):
        for y in np.arange(-6.,29.,3.12):
            energy= (94 if x<0 else 176 if x<8. else 21)
            if y>23: energy*=.18
            light(x,y,3.94,energy,[.91,.94,1.])
    for y in (4.6,6.5,8.4,10.3):
        light(8.1,y,3.2,260,[1.,.34,.12],[X+5,Y+y,3.2])
        light(7.73,y,3.45,50,[1.,.36,.14],[X+6,Y+y,4.4])
    for y in (12.,16.,20.,24.,27.):
        light(7.74,y,3.32,430,[.012,.052,1.],[X+8.6,Y+y,1.4])
    for x in (-1,2,5,8):
        light(x,27.,2.63,52,[.034,.09,1.],[X+x,Y+29.,2.])
    for y in (12.8,17.,20.):
        light(7.6,y,1.8,105,[.014,.046,1.],[X+5,Y+y,1.8])
    for y in (1.,4.,7.,10.,13.):
        light(5.7,y,2.75,100,[.32,.48,1.],[X+6.7,Y+y,1.7])
    lights.write(dict(furnishings=fixtures),ROOM,64)
    (ROOM/"scene.json").write_text(json.dumps(base,allow_nan=False))
    print(f"GymNation study, fitted {36*f/980:.2f} mm lens, {z:.2f} m eye, {step:.2f} m bench row spacing")


if __name__=="__main__":
    prepare()
