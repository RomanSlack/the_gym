"""Daylit Kuala Lumpur health club study, in metres from the camera floor mark."""
import json
from math import pi,cos,sin
from pathlib import Path
import numpy as np
from prepare import OUT, SOURCE, bake, lights, shell, viewer_manifest, site, prototype

X,Y=-21.,-15.
ROOM=OUT/"daylight"
# Estimated from the cove and floor vanishing point (467,271) on a 980x611 grid.
FOCAL=530.
EYE=1.53


def platinum(name,surface):
    # Stock platinum paint in place of the Elverum charcoal finish.
    if name.endswith("_shroud") or name.endswith("_screen"):
        return [.041,.045,.05,.48,.05,0]
    if name.endswith(("_frame","_lever","_track")):
        return [.49,.515,.548,.35,.34,0]
    if name.endswith("_tower_frosted"):
        return [.45,.49,.52,.56,.03,0]
    if name.endswith("_pad"):
        return [.079,.078,.083,.63,0,9]
    return surface


def build(emit):
    m=shell.Mesh()
    white=(.69,.705,.739,.71,0,0)
    metal=(.42,.44,.46,.31,.76,0)
    soffit=(.257,.276,.298,.83,0,0)
    black=(.023,.022,.021,.49,.41,0)
    mirror=(.8,.83,.81,.04,0,7)
    warm=(3.5,2.76,1.7,.3,0,8)
    floor=(.048,.035,.027,.33,0,17)
    def box(mat,x,y,z,w,d,h):
        m.prism(mat,[(X+x+a*w/2,Y+y+b*d/2) for a,b in ((-1,-1),(1,-1),(1,1),(-1,1))],z,z+h)
    # Shell, recessed ceiling and light troughs.
    box(floor,-.5,12,-.16,12,35,.16)
    box(white,-.5,12,3.31,12,35,.23)
    box(white,-6.4,12,0,.16,35,3.5)
    box(white,-.5,29.,0,12,.12,3.5)
    box(white,-.5,-4.93,0,12,.12,3.5)
    for x in np.arange(-5.,4.9,1.6):
        box(metal,x,-4.84,.03,.055,.08,2.8)
        box((.47,.54,.41,.6,0,8),x+.77,-4.86,.34,1.47,.04,2.27)
    for x in (-4.,-1.,2.,4.):
        box((.75,.74,.59,.6,0,8),x,28.8,.3,2.31,.06,2.21)
    box((.51,.54,.58,.72,0,0),3.18,12,2.96,4.14,35,.36)
    box(soffit,-3.03,12,2.93,7.10,35,.16)
    box(warm,1.09,12,2.97,.05,35,.065)
    box(warm,5.04,12,2.87,.085,35,.068)
    for y in np.arange(2.,29.,4.):
        box(soffit,-3.,y,2.72,7.05,.81,.32)
        for x in [-4.15,-.61,1.64,3.23,4.58]:
            z=2.95 if x>0 else 2.705
            box(metal,x,y,z,.135,.14,.03)
            box(warm,x,y,z-.008,.105,.108,.01)
    for y in (5.7,12.6,20.5):
        box(black,-1.88,y+.91,2.92,1.11,.25,.02)
        for j in range(6):
            box(metal,-1.88,y+.91-.105+.042*j,2.914,1.08,.015,.009)
    # The main mirror is a genuine planar camera. The trim and lit base surround it.
    for x,y,w,d in [(-1.83,5.87,2.28,1.25),(-4.94,5.87,2.7,1.25)]:
        box(white,x,y,.02,w,d,2.7)
        box(black,x,y,0,w+.03,d+.035,.09)
        box(warm,x,y,.09,w+.04,d+.046,.187)
        box(mirror,x,5.226,.28,w,.009,1.96)
        box(metal,x+w/2,y,.28,.014,d+.02,1.96)
        box(warm,x,y,2.24,w+.025,d+.06,.28)
        box(white,x,y,2.52,w+.17,d+.21,.17)
        for a in [-.48,.47]:
            box(black,x+a,y-.76,2.32,.114,.103,.23)
    for y in (11.,17.,24.):
        for x in (-4.6,-1.8,1.21):
            box(white,x,y,0,.32,.45,2.97)
            box(metal,x,y,0,.337,.46,.13)
            box(metal,x,y-.23,.15,.32,.012,2.4)
    # Brushed slatted bench along the centre aisle.
    for j in range(14):
        x=-.27+.029*j
        box(metal,x,6.1,.411,.022,1.25,.03)
        for y in (5.481,6.719):
            box(metal,x,y,.035,.022,.022,.39)
    box(black,-.085,6.1,.014,.38,1.22,.057)
    # Slim bronze garden mullions, sill and exterior path.
    for y in np.arange(-4.,29.,2.01):
        box((.089,.074,.043,.29,.58,0),5.19,y,0,.078,.063,2.95)
    box(black,5.19,12,0,.094,35,.079)
    box((.44,.33,.13,.35,.5,0),5.18,12,2.43,.04,35,.048)
    box((.93,.72,.33,.31,0.,8),5.17,12,2.42,.01,35,.015)
    box(white,5.19,12,2.78,.23,35,.14)
    box((.14,.155,.15,.8,0,0),6.5,12,-.08,2.68,35,.075)
    box((.24,.35,.086,.83,0,6),11.4,12,-.12,7.2,35,.16)
    box((.8,.81,.764,.72,0,0),8.82,12,.05,1.17,35,.02)
    for x in (-5.1,-3.5,-1.9,-.3,1.3,2.9):
        box(warm,x,-4.73,2.67,1.53,.05,.117)
    for y in np.arange(-3.,29.,1.39):
        box((.17,.26,.06,.8,0,6),7.7,y,.012,.57,1.368,.037)
    for j in range(23):
        shell.rod(m,"walnut",(0,0,0),(X+10.94,Y+j*1.41,0.),(X+11.1,Y+j*1.41,4.),.089)
    box((.06,.11,.041,.81,0,6),13.,12,0,.16,35,6.)
    for y in np.arange(-4.,29.,2.01):
        box((.74,.88,.98,.08,0.,7),5.205,y+1.005,.078,.006,1.95,2.7)
    m.flush(emit)
    # Broadleaf screen beyond the windows. Arch the leaves away from the shoot.
    rng=np.random.default_rng(412)
    for k in range(4):
        leaves=[]
        for j in range(76):
            az=2.39996*j
            along=np.array([cos(az),sin(az),0.])
            side=np.array([-sin(az),cos(az),0.])
            h=rng.uniform(.19,2.05)
            root=np.array([0.,0.,h])
            tip=along*rng.uniform(.18,.66)+[0,0,rng.uniform(-.3,.34)]
            middle=root+.5*tip+[0,0,.23]
            colour=np.array([.13,.205,.045])*rng.uniform(.24,2.09)
            leaves.append(site.facets([root,middle-.058*side,root+tip,middle+.058*side,middle+[0,0,.045]],
                               [(0,1,4),(1,2,4),(2,3,4),(3,0,4)],colour,3))
        pos=np.c_[rng.uniform(10.58,13.52,80)+X,rng.uniform(-3.,30.,80)+Y,np.zeros(80)]
        site.scatter(emit,np.vstack(leaves),site.transforms(pos,rng.uniform(0,6.28,80),rng.uniform(.56,1.78,(80,1))))


def prepare():
    ROOM.mkdir(parents=True,exist_ok=True)
    base=json.loads((OUT/"scene.json").read_text())
    base["panels"]=[[[X+5.205,Y-4.,.078],[X+5.205,Y+30.,2.778],[0.,0.,0.]]]
    base.update(studio=True,plane=[0.,-1.,0.,Y+5.22],ambient=[.38,.395,.424],polished=True)
    eye=[X,Y,EYE]
    base["cameras"]={"shangri_la":[eye,[X+23/FOCAL,Y+1,EYE-34.5/FOCAL],36*FOCAL/980]}
    models={"room.bin":np.eye(4).reshape(1,16).tolist()}
    def place(name,x,y,angle=0):
        key="eq_"+name+".bin"
        if not (OUT/key).exists():
            raise FileNotFoundError(key)
        mat=viewer_manifest.mul(viewer_manifest.T(X+x,Y+y,0),viewer_manifest.Rz(angle))
        src=SOURCE/"eq"/("eq_"+name+".glb")
        bake("daylight/"+key,[Path(__file__),src],lambda emit:prototype(src,emit,finish=platinum))
        models.setdefault(key,[]).append(np.ravel(mat).tolist())
    for i in range(2):
        place("life-fitness-club-series-recumbent-lifecycle-bike",1.6+i*1.24,1.81,34.)
    place("hammer-strength-select-chest-press",-2.28,3.67,-26.)
    place("hammer-strength-select-pectoral-fly-rear-deltoid",-3.52,4.08,12.)
    place("life-fitness-smith-machine",1.39,6.93,-81.)
    for i in range(5):
        place("woodway-4front",3.85,12.8+1.32*i,90)
        place("life-fitness-insignia-series-leg-extension",-2.67,9.+3.1*i,90.)
        place("hammer-strength-select-hip-abduction",.91,13.6+3.1*i,0.)
        place("hammer-strength-select-chest-press",-4.29,9.8+3.1*i,0.)
    for x in [-4.8,-2.5,-.26,2.]:
        place("life-fitness-smith-machine",x,-1.75,180.)
    for x in [-4.9,-3.4,-1.55,.2,2.,3.7]:
        place("hammer-strength-select-leg-extension",x,-3.32,180.)
    for i in range(3):
        place("hammer-strength-select-chest-press",.78,9.27+i*5.44,0.)
        place("life-fitness-club-series-upright-lifecycle-bike",-.66,13.+i*3.,90.)
        place("hammer-strength-select-leg-extension",1.94,10.+i*3.12,-90.)
    base["models"]=models
    # Use the same mesh packing as the main project, keeping local instancing.
    bake("daylight/room.bin",[Path(__file__)],build)
    fixtures=[]
    def light(x,y,z,power,rgb,aim,size=.18,angle=0):
        fixtures.append(dict(at=[X+x,Y+y],z=z,rot_deg=angle,light=dict(type="AREA",energy=power,color=rgb,
                 size=size,aim=[X+aim[0],Y+aim[1],aim[2]])))
    for y in np.arange(-2.,29.,4.):
        for x in (-4.15,-.61,1.64,3.23):
            light(x,y,2.76,27,[1.,.92,.79],[x,y,0])
        light(5.18,y,1.58,625,[.79,.9,1.],[1.,y,1.08],3.95,90)
        light(1.06,y,3.,45,[1.,.82,.59],[.32,y,3.24],4.,90)
        light(9.,y,5.,776,[1.,.98,.91],[9.,y,0.],4.,90)
    for x in (-1.83,-4.94):
        for z in (.18,2.38):
            light(x,5.12,z,76,[1.,.83,.51],[x,4.5,z*1.15],2.21)
    for y in np.arange(-1.,29.,3.):
        light(6.,y,2.71,342,[.81,.93,1.],[9.,y,1.31],2.8,90)
    for y in (1.9,5.1,8.3,11.5):
        light(4.9,y,1.42,144,[.76,.88,1.],[2.6,y,.22],3.24,90)
    light(-2.56,1.92,2.52,76,[1.,.93,.81],[-2.13,3.55,1.3],1.92)
    light(-1.32,4.92,.78,34,[1.,.83,.62],[-2.21,3.3,1.2],1.4)
    light(2.3,-.23,2.1,65,[.85,.91,1.],[1.3,1.98,1.],2.39)
    for y in [7.,11.,15.,19.,23.]:
        light(-2.1,y,2.47,77,[1.,.91,.76],[0.,y+1.,.71],2.1,90)
    lights.write(dict(furnishings=fixtures),ROOM,64)
    (ROOM/"scene.json").write_text(json.dumps(base,allow_nan=False))


if __name__=="__main__":
    prepare()
