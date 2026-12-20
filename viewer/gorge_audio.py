"""Deterministic stereo render from the same XYZ and look vectors as gym-live.

All sources are synthesised at 48 kHz. Control curves are sampled at the
camera rate, with continuous per-ear delay and gain between frames.
"""
import argparse
import json
from pathlib import Path

import numpy as np
from scipy import signal
from scipy.io import wavfile

from waterfall_walk import FPS, OUT, RATE, SCAN, STRIDE, smooth


def band(x,lo,hi):
    sos = signal.butter(2,[lo,hi],btype="bandpass",fs=RATE,output="sos")
    return signal.sosfilt(sos.astype(np.float32),x.astype(np.float32,copy=False))


def rms(x):
    return np.sqrt(np.mean(x*x))


def noise(rng,n,lo,hi):
    x = band(rng.standard_normal(n,dtype=np.float32),lo,hi)
    return x/max(rms(x),1e-7)


def timebase(seconds):
    return np.arange(round(seconds*RATE))/RATE


def swell(rng,n,hz):
    # Aperiodic envelopes with continuous first derivatives at the knots.
    stride = int(RATE/hz)
    i = np.arange(n)
    knots = rng.uniform(-1.,1.,2+n//stride)
    return np.interp(i//stride+smooth((i%stride)/stride),np.arange(len(knots)),knots).astype('f')


def listener(track):
    eyes = np.array([pose[0] for pose in track],dtype=float)
    front = np.array([pose[1] for pose in track])-eyes
    front /= np.linalg.norm(front,axis=1)[:,None]
    right = np.cross(front,[0.,0.,1.])
    right /= np.linalg.norm(right,axis=1)[:,None]
    return eyes,front,right


class Soundfield:
    def __init__(self,track):
        self.eye,self.front,self.right = listener(track)
        x,y,z = self.eye.T
        # Open slide wall at y=6.69. The north rail masks direct treble
        # from below the balcony until the listener reaches its edge.
        self.outside = smooth((y-4.6)/3.7)
        self.hall = 1-self.outside
        self.cafe = smooth((x-10.8)/2.6)
        self.samples = np.arange(len(x))*RATE/FPS
        self.n = len(x)*RATE//FPS
        self.dry = np.zeros((self.n,2),dtype='f')
        self.send = np.zeros(self.n,dtype='f')

    def propagation(self,source,exterior):
        vec = np.asarray(source)-self.eye
        distance = np.linalg.norm(vec,axis=1)
        unit = vec/np.maximum(distance[:,None],.01)
        pan = np.sum(unit*self.right,axis=1)
        behind = np.maximum(0,-np.sum(unit*self.front,axis=1))
        x,y,z = self.eye.T
        if exterior is None:
            # Close listener sounds, such as shoes, stay on our side of the wall.
            gain = np.ones(len(x))
            brightness = gain.copy()
        elif exterior:
            # Intersect the ray to this emitter with the open bay and
            # the glass balustrade. Low frequencies diffract at the lip.
            bay = np.clip((6.69-y)/np.maximum(vec[:,1],.01),0,1)
            aperture = x+bay*vec[:,0]
            opening = smooth((aperture+6.2)/2)*smooth((11.9-aperture)/2)
            rail = np.clip((11.25-y)/np.maximum(vec[:,1],.01),0,1)
            clear = smooth((z+rail*vec[:,2]-.52)/.94)
            visible = self.outside+self.hall*opening*(1-self.cafe)
            gain = (.26+.74*visible)*(.57+.43*self.outside)*(.64+.36*clear)
            brightness = (.16+.84*visible)*(.28+.72*clear)*(.55+.45*self.outside)
        else:
            gain = 1-.87*self.outside
            brightness = 1-.82*self.outside
        return distance,pan,gain,brightness*(1-.53*behind)

    def add(self,source,x,level,at=0.,*,exterior=True,reference=1.,room=.25):
        # level is the linear scale at the reference distance. Smaller
        # sources fall off faster than the broad face of the falls.
        distance,pan,gain,brightness = self.propagation(source,exterior)
        gain *= level*reference/np.maximum(distance,reference*.68)
        lo = band(x,32,1050)
        hi = x-lo
        a = max(0,int(at*RATE))
        b = min(self.n,a+len(x)+int((distance.max()/343+.003)*RATE))
        clock = np.arange(a,b)
        indices = np.arange(len(x))
        arrival = self.samples+(distance/343)*RATE
        for ear,side in enumerate((-1,1)):
            pos = np.interp(clock,self.samples,arrival-self.samples-side*.00032*RATE*pan)
            pos = clock-pos-at*RATE
            low = np.interp(pos,indices,lo,left=0,right=0)
            high = np.interp(pos,indices,hi,left=0,right=0)
            # Head shadow increases with frequency. Preserve bass in both ears.
            direct = low*np.interp(clock,self.samples,gain*(1+.17*side*pan))
            shelf = brightness*(1+.54*side*pan)*np.exp(-.006*distance)
            direct += high*np.interp(clock,self.samples,gain*shelf)
            self.dry[a:b,ear] += direct
            self.send[a:b] += .5*room*direct

    def finish(self):
        # Early floor, glass and ceiling returns, then a diffuse decay.
        # A separate, later return travels across the gorge outside.
        rng = np.random.default_rng(6310)
        t = timebase(1.75)
        for wet,decay,predelay,cut in [(self.hall,.87,.012,6100),(self.outside,1.46,.056,2850)]:
            send = self.send*np.interp(np.arange(self.n),self.samples,wet).astype('f')
            for ear in range(2):
                ir = noise(rng,len(t),95,cut)*np.exp(-6.91*t/decay)*smooth((t-predelay)/.02)
                ir *= .72/np.linalg.norm(ir)
                for ms,g in [(0,.38),(8,.23),(21,-.21),(39,.14)]:
                    ir[int(RATE*(predelay+.001*ms+rng.uniform(0,.0013)))] += g
                self.dry[:,ear] += signal.oaconvolve(send,ir.astype('f'))[:self.n]
        fade = int(.6*RATE)
        self.dry[:fade] *= smooth(np.linspace(0,1,fade))[:,None]
        self.dry[-2*fade:] *= smooth(np.linspace(1,0,2*fade))[:,None]
        return self.dry


def water(field,fall):
    """The common discharge drives the lip, impacts, drifting spray and tailwater."""
    rng = np.random.default_rng(4703)
    n = field.n
    flow = swell(rng,n,.57)
    origin = np.asarray(fall["origin"])
    jets = np.asarray(fall["jets"])
    ticks = np.arange(0,n+RATE//120,RATE//120)
    inlet = np.zeros(len(ticks))
    # World locations are offsets from the live simulation's south pool.
    for group in np.array_split(jets,3):
        # Match the two surge terms in falls.wgsl emit at 120 Hz. Estimate
        # arrival time from the fall height, without a GPU readback.
        x,y,z,speed = group.mean(axis=0)
        t = ticks[:,None]/RATE
        variation = .18*np.sin(t*3.9+group[:,0]*1.8)+.083*np.sin(t*8.-group[:,0]*4.2)
        power = ((group[:,3]-variation)**2).mean(axis=1)
        power /= power.mean()
        inlet += power/3
        drop = np.sqrt(2*z/9.81)
        offset = [x,y-speed*drop,.25]
        wave = np.interp(np.arange(n)-drop*RATE,ticks,power).astype('f')
        surge = wave+.14*flow+.18*swell(rng,n,2.4)+.11*swell(rng,n,10.)
        impact = .51*noise(rng,n,43,125)+.83*noise(rng,n,110,410)
        roll = .61*noise(rng,n,320,1160)+.33*noise(rng,n,1050,3200)
        fizz = .20*noise(rng,n,2600,8800)*(1+.38*swell(rng,n,16))
        field.add(origin+offset,impact*surge+roll*(.35+.65*surge)+fizz,.031,
                  reference=27,room=.34)
    # Separate high curtain from the far louder pool, with a lead on its impact.
    lip = noise(rng,n,520,2000)+.56*noise(rng,n,2100,7500)
    upper = np.interp(np.arange(n),ticks,inlet).astype('f')
    field.add(origin+jets[:,:3].mean(axis=0),lip*(upper+.15*np.roll(flow,-RATE)),.018,
              reference=28,room=.31)
    # Broad lateral reflections off the rock shoulders. Long, uncorrelated
    # wash keeps the apparent width of the canyon even looking straight ahead.
    for side in (-1,1):
        wash = noise(rng,n,180,1450)+.44*noise(rng,n,780,4180)
        field.add([-2.6+side*14,27,-3.],wash*(1+.18*swell(rng,n,.85)),.021,
                  reference=22,room=.36)
        # Nearby river on each side below the deck. Overlapping short air
        # releases break up the continuous turbulence of the sill.
        bed = noise(rng,n,115,650)+.57*noise(rng,n,580,1800)
        bed *= 1+.22*swell(rng,n,1.65)
        for sec in rng.uniform(0,n/RATE-.52,round(n/RATE*5)):
            t = timebase(rng.uniform(.11,.48))
            i = round(sec*RATE)
            peak = rng.uniform(.013,.065)
            env = (t/peak)*np.exp(1-t/peak)*smooth((t[-1]-t)/.04)
            splash = noise(rng,len(t),rng.uniform(340,1800),rng.uniform(2750,7500))
            bed[i:i+len(t)] += rng.uniform(.35,1.75)*env*splash
            # Brief clusters of resonating air pockets, with a rising pitch
            # as each pocket contracts. The bed itself stays continuous.
            for _ in range(rng.integers(4,18)):
                j = i+int(rng.exponential(.043)*RATE)
                u = timebase(.042)
                if j+len(u)>n:
                    continue
                freq = rng.uniform(420,2680)
                bubble = np.sin(2*np.pi*freq*u*(1+1.9*u))*decay(u,0,.0003,6/freq)
                bed[j:j+len(u)] += rng.uniform(.26,1.14)*bubble
        field.add([-1+side*4,16.2,-8.4],bed,.022,reference=13,room=.26)


def decay(t,start,rise,tail):
    u = np.maximum(t-start,0)
    return (1-np.exp(-u/rise))*np.exp(-u/tail)


def passage(field):
    rng = np.random.default_rng(183)
    # Two ventilation outlets give the room an audible floor before the gate.
    for pos in ([15,3,4.7],[5,-4.8,4.9]):
        air = noise(rng,field.n,75,285)+.42*noise(rng,field.n,370,1400)
        field.add(pos,air,.009,exterior=False,reference=4.7,room=.56)
    reader = [12.59,1.465,1.10]
    t = timebase(.56)
    # The reader acknowledges the scan just before the green lights come on.
    chime = np.zeros_like(t)
    for freq,offset in [(1318.5,0.),(1975.5,.063)]:
        pulse = decay(t,offset,.005,.038)
        chime += pulse*(np.sin(2*np.pi*freq*t)+.11*np.sin(4*np.pi*freq*t))
    field.add(reader,chime,.066,SCAN,exterior=False,room=.33)
    # Damped gear motors track angular velocity through each eased rotation.
    for y in (.377,1.353):
        for start,duration in ((.095,.775),(3.65,.84)):
            t = timebase(duration+.19)
            u = np.minimum(1.,t/duration)
            velocity = 4*u*(1-u)
            phase = 2*np.pi*np.cumsum(75+velocity*rng.uniform(118,133))/RATE
            motor = velocity*(.010*np.sin(phase)+.004*np.sin(phase*3.))
            motor += .006*noise(rng,len(t),420,2350)*velocity
            catch = decay(t,duration-.035,.002,.019)
            motor += .023*catch*noise(rng,len(t),158,930)
            field.add([12.,y,.63],motor,1.,SCAN+start,exterior=False,reference=1.4,room=.32)

    # Contacts at camera-gait minima. Project a small lead along actual
    # travel, which can differ markedly from the gaze on the final sidestep.
    xy = field.eye[:,:2]
    path = np.r_[0,np.cumsum(np.linalg.norm(np.diff(xy,axis=0),axis=1))]
    for k,contact in enumerate(np.arange(.82*STRIDE,path[-1],STRIDE)):
        frame = np.interp(contact,path,np.arange(len(path)))
        idx = int(frame)
        forward = xy[idx+3]-xy[idx-3]
        forward /= np.linalg.norm(forward)
        side = (-1)**k
        foot = xy[idx]+.21*forward+side*.125*np.array([forward[1],-forward[0]])
        x,y = foot
        stone = y>6.99 or x>12.75
        glass = abs(y-4.085)<.54 and abs(x-1.175)<.51
        grate = abs(y-6.843)<.17
        t = timebase(.46)
        # Soft trainers. A weight transfer rolls from the heel into a wider
        # toe slap, followed by rubber rubbing on the surface at push-off.
        toe = rng.uniform(.043,.082)
        heel = decay(t,.026,.003,rng.uniform(.018,.029))
        pad = decay(t,.026+toe,.006,rng.uniform(.022,.036))
        rub = decay(t,.21+rng.uniform(-.035,.04),.018,.033)
        grit = noise(rng,len(t),1100,5700 if stone else 3700)
        body = noise(rng,len(t),62,155)
        tap = noise(rng,len(t),265,1250)
        sole = .032*body*(heel+.57*pad)+.018*tap*(heel+.51*pad)
        sole += grit*(.011*heel+.009*pad+rng.uniform(.009,.026)*rub)
        # Foam compresses rapidly on impact. The shoe's resonant pitch
        # drops into the floor modes as weight transfers onto the sole.
        u = np.maximum(t-.026,0)
        phase = (81+4*side)*u+1.52*(1-np.exp(-u/.019))
        sole += .064*np.sin(2*np.pi*phase)*decay(t,.026,.002,.026)
        # Tiny, individually timed catches of tread on the floor.
        for _ in range(9):
            hit = rng.uniform(.034,.13)
            sole += grit*decay(t,hit,.00055,.0035)*rng.uniform(.004,.015)
        modes = (613,1103,2176) if grate else (194,416,738) if glass else (
            (154,315,565) if stone else (91,173,284))
        for m,f in enumerate(modes):
            tone = np.sin(2*np.pi*f*rng.uniform(.97,1.03)*t)
            tail = .081 if grate else .053 if glass else .019 if stone else .031
            strength = .033 if grate else .024 if glass else .013
            sole += tone*decay(t,.026,.002,tail)*strength/(1+m*.63)
        level = rng.uniform(.74,1.13)*(1.43 if y>5.9 else .84)
        field.add([x,y,field.eye[idx,2]-1.62],sole,level,frame/FPS-.026+rng.uniform(-.013,.013),
                  exterior=None,reference=1.65,room=.28 if y<6.69 else .14)
        # Jacket brushes close to the ear, alternating with the arms.
        cloth = noise(rng,len(t),620,3400)*decay(t,.07,.058,.101)
        shoulder = field.eye[idx]-.27*side*field.right[idx]-[0,0,.45]
        field.add(shoulder,cloth,rng.uniform(.004,.012),frame/FPS-.16,
                  exterior=None,reference=.52,room=.035)


def whistle(rng,seconds,pitches,flutter):
    """A single breath with a changing pitch, attack and a little air."""
    t = timebase(seconds)
    u = t/seconds
    hz = np.interp(u,np.linspace(0,1,len(pitches)),pitches)
    hz *= 1+.012*np.sin(2*np.pi*flutter*t)+.004*swell(rng,len(t),67)
    phase = 2*np.pi*np.cumsum(hz)/RATE
    env = np.sin(np.pi*u)**.83*(1+.105*np.sin(2*np.pi*flutter*t))
    air = noise(rng,len(t),min(pitches)*.82,max(pitches)*1.18)
    return env*(np.sin(phase)+.14*np.sin(2*phase)+.036*air)


def forest(field,night):
    rng = np.random.default_rng(109 if night else 71)
    n = field.n
    breeze = swell(rng,n,.33)
    for j,pos in enumerate(([-12,18,7],[8.5,17.2,9],[-7,30,11])):
        # One breeze crosses the canopy, with different twig response per stand.
        gust = .88+.47*np.roll(breeze,j*RATE)+.31*swell(rng,n,1.5)
        wind = noise(rng,n,78,430)+.48*noise(rng,n,400,1540)
        leaves = noise(rng,n,1400,6800)*(1+.35*swell(rng,n,14))
        field.add(pos,wind*gust+.41*leaves*gust**2,.012 if night else .009,
                  reference=14,room=.33)
    if night:
        # A distant low call and a quieter reply through the trees.
        for at,duration,pitch,gain in [(11.6,.68,488,.033),(23.3,.82,466,.038),
                                       (25.5,.19,483,.019),(25.85,1.32,456,.029)]:
            call = whistle(rng,duration,pitch*np.array([.76,.98,1.04,1.,.98,.90]),14.)
            field.add([-25,32,11],call,gain*2.4,at,reference=26,room=.58)
        for pos in ([-8,16,1.5],[8,24,2]):
            t = timebase(.5)
            for at in rng.uniform(5,field.n/RATE,18):
                carrier = rng.uniform(3900,4500)
                pulse = np.maximum(0,np.sin(2*np.pi*rng.uniform(15,23)*t))**3
                insects = np.sin(2*np.pi*carrier*t)*pulse*np.sin(np.pi*t/.5)**2
                field.add(pos,insects,rng.uniform(.013,.023),at,reference=12,room=.22)
    else:
        # Different phrases and bearings. Shape short syllables independently
        # so a repeated call never replays the same waveform.
        phrase = [(.21,[1780,2150,2210,1960]),(.115,[2530,2130,1640]),
                  (.17,[1660,2130,2610,2540]),(.09,[2480,3140,2850])]
        for at,pos,key,count in [(5.1,[-10,19,7],1.,3),(10.1,[11,24,6],1.26,5),
                                 (15.4,[-12,19,8],.94,4),(20.7,[9,18,9],1.22,6),
                                 (27.3,[-16,26,6],.86,5),(33.8,[-9,18,8],1.,3)]:
            for i in range(count):
                length,curve = phrase[(i+(key>1))%len(phrase)]
                scale = key*rng.uniform(.96,1.04)
                note = whistle(rng,length/scale,np.array(curve)*scale,rng.uniform(17,32))
                field.add(pos,note,rng.uniform(.022,.041),at,reference=14,room=.57)
                at += length/scale+rng.uniform(.04,.16)


def render(track,fall,night):
    field = Soundfield(track)
    water(field,fall)
    passage(field)
    forest(field,night)
    return field.finish()


if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("wav",type=Path)
    parser.add_argument("--night",action="store_true")
    args = parser.parse_args()
    track = json.loads((OUT/"waterfall-walk.json").read_text())
    fall = json.loads((OUT/"scene.json").read_text())["falls"][0]
    stereo = render(track,fall,args.night)
    print("peak / RMS",np.max(abs(stereo)),rms(stereo))
    wavfile.write(args.wav,RATE,stereo)
