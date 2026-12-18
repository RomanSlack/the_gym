// Two local 12 x 7 x 9 m boxes. Cells are 1/12 x 1/8 x 1/12 m. World +Z is up.
// A parcel is liquid until its first impact, then a fraction of its mass
// rebounds as spray. The remaining discharge exits into the river.
struct Parcel {
    p:vec3f, tick:u32,
    v:vec3f, spray:u32,
}
struct Cell {
    mass:atomic<u32>, x:atomic<i32>, y:atomic<i32>, z:atomic<i32>,
}
@group(0) @binding(0) var<storage,read_write> parcels:array<Parcel>;
@group(0) @binding(1) var<storage,read> jets:array<vec4f>;
@group(0) @binding(2) var<storage,read_write> grid:array<Cell>;
@group(0) @binding(3) var volume:texture_3d<f32>;
@group(0) @binding(4) var field:texture_storage_3d<rgba8unorm,write>;
@group(0) @binding(5) var<storage,read_write> impacts:array<atomic<u32>>;
@group(0) @binding(6) var<storage,read> last:array<vec4f>;
@group(0) @binding(7) var<storage,read_write> next:array<vec4f>;
@group(0) @binding(8) var waves:texture_storage_2d<rgba16float,write>;
@group(0) @binding(9) var<uniform> first_tick:u32;
@group(0) @binding(10) var<storage,read> rocks:array<f32>;
const scale=vec3f(12.,8.,12.);
fn bed(p:vec2f,fall:u32)->f32 {
    let c=vec2i(floor(p*20.));
    if any(c<vec2i(0)) || c.x>=240 || c.y>=140 {return 0.;}
    return rocks[fall*33600u+u32(c.y*240+c.x)];
}
const step_s=1./120.;
const period=256u;
const dims=vec3u(144,56,108);
fn hash32(a:u32)->u32 {
    var x=a*747796405u+2891336453u;
    x=((x>>((x>>28u)+4u))^x)*277803737u;
    return (x>>22u)^x;
}
fn rnd(k:u32)->f32 {return f32(hash32(k)>>8u)/16777216.;}
fn index_of(c:vec3u)->u32 {return (c.z*56u+c.y)*144u+c.x;}
fn emit(id:u32,tick:u32)->Parcel {
    let seed=hash32(id+tick*65537u);
    let fall=id/65536u;
    // A 256 tick cycle releases one parcel per inlet per tick.
    let j=jets[256u*fall+((id>>8u)&255u)];
    let u=vec3f(rnd(seed+1u),rnd(seed+2u),rnd(seed+3u))-.5;
    // Coherent surges cross adjacent notches. Jitter the inlet depth and
    // turbulence independently for each equal-volume parcel.
    let t=f32(tick)*step_s;
    let surge=.18*sin(t*3.9+j.x*1.8)+.083*sin(t*8.-j.x*4.2);
    let p=j.xyz+vec3f(.048*u.x,.21+.42*u.y,.16+.28*u.z);
    let v=vec3f(.106*sin(j.x*4.+t*2.)+.48*u.x,-j.w+surge+.48*u.y,.25*u.z);
    return Parcel(p,tick,v,0u);
}
@compute @workgroup_size(128)
fn init(@builtin(global_invocation_id) id:vec3u) {
    // Fill from the inlets so even the first frame has encountered the banks.
    if id.x<32768u {next[id.x]=vec4f(0.);}
    parcels[id.x]=Parcel(vec3f(0.,0.,-1.),first_tick+2u*period,vec3f(0.),0u);
}
fn mass(c:vec3i)->f32 {return textureLoad(volume,c,0).x;}
@compute @workgroup_size(128)
fn advance(@builtin(global_invocation_id) gid:vec3u) {
    let id=gid.x;
    let fall=id/65536u;
    var a=parcels[id];
    let tick=a.tick;
    if tick%period==id%period {
        a=emit(id,tick);
        let h=bed(a.p.xy,fall);
        // Do not seed disconnected jets behind a protruding bank. Check
        // the width of the inlet through the first metre of the chute.
        var crest=h;
        for(var j=0;j<=10;j++){
            let q=a.p.xy-vec2f(0.,.1*f32(j));
            crest=max(crest,max(bed(q-vec2f(.14,0.),fall),bed(q+vec2f(.14,0.),fall)));
        }
        if crest>a.p.z+.10 {a.p.z=-1.;}
        else {a.p.z=max(a.p.z,h+.035);}
    } else if a.p.z>=0. {
        if a.spray==0u {
            // Weakly compressible particle-in-cell coupling. The previous
            // grid supplies a pressure gradient and local mean momentum.
            let c=vec3i(a.p*scale)+vec3i(0,0,i32(fall)*108);
            let h=textureLoad(volume,c,0);
            let dx=vec3i(1,0,0);
            let dy=vec3i(0,1,0);
            let dz=vec3i(0,0,1);
            let gradient=vec3f(mass(c+dx)-mass(c-dx),mass(c+dy)-mass(c-dy),mass(c+dz)-mass(c-dz));
            let mean=(h.yzw-.5)*32.;
            a.v+=.065*h.x*(mean-a.v)-step_s*14.*gradient*smoothstep(.27,.85,h.x);
        } else {
            a.v*=.993;
        }
        a.v.z-=9.81*step_s;
        let old=a.p;
        a.p+=a.v*step_s;
        let h=bed(a.p.xy,fall);
        if h>0. && a.p.z<h+.025 {
            // Stay on the wet lip. At a bank reject the uphill part of the step.
            if h>old.z+.12 {
                a.p.x=old.x;
                a.v.x*=-.28;
                if bed(a.p.xy,fall)>old.z+.12 {
                    a.p.y=old.y;
                    a.v.y*=-.28;
                }
            }
            let floor_z=bed(a.p.xy,fall);
            if floor_z>0. && a.p.z<floor_z+.025 {
                a.p.z=floor_z+.025;
                a.v.z=abs(a.v.z)*.16;
            }
        }
        if a.p.z<0. && a.spray==0u {
            let cell=vec2u(clamp(floor((a.p.xy+vec2f(2.,10.))*8.),vec2f(0.),vec2f(127.)));
            atomicAdd(&impacts[fall*16384u+cell.x+128u*cell.y],u32(max(0.,-a.v.z)*16.));
            let seed=hash32(id+tick*65537u);
            let speed=length(a.v);
            let angle=rnd(seed)*6.2831853;
            let radial=(.04+.23*rnd(seed+1u))*speed;
            let kick=rnd(seed+2u);
            a.v=vec3f(vec2f(cos(angle),sin(angle))*radial+vec2f(0.,-.88),speed*(.07+.49*kick*kick));
            a.p.z=.01;
            a.spray=1u;
        }
    }
    a.tick=tick+1u;
    parcels[id]=a;
    if a.p.z<0. {return;}
    // Integer trilinear scatter keeps sums independent of thread order.
    let q=a.p*scale-.5;
    let base=vec3i(floor(q));
    let f=fract(q);
    let weight=select(256.,33.,a.spray==1u);
    for(var i=0u;i<8u;i++){
        let off=vec3u(i,i>>1u,i>>2u)&vec3u(1);
        let loc=vec3u(base+vec3i(off));
        if any(loc>=dims) {continue;}
        let w=select(1.-f,f,off==vec3u(1));
        let m=i32(round(weight*w.x*w.y*w.z));
        if m==0 {continue;}
        let j=index_of(loc+vec3u(0,0,108u*fall));
        let mv=vec3i(round(a.v*f32(m)));
        atomicAdd(&grid[j].mass,u32(m));
        atomicAdd(&grid[j].x,mv.x);
        atomicAdd(&grid[j].y,mv.y);
        atomicAdd(&grid[j].z,mv.z);
    }
}
@compute @workgroup_size(8,4,4)
fn resolve(@builtin(global_invocation_id) c:vec3u) {
    let j=index_of(c);
    let m=atomicExchange(&grid[j].mass,0u);
    var value=vec4f(0.,.5,.5,.5);
    // Empty solid voxels stop reflected rays behind the first rock.
    let center=(vec3f(vec3u(c.xy,c.z%108u))+.5)/scale;

    if m>0u {
        let mv=vec3f(f32(atomicExchange(&grid[j].x,0)),f32(atomicExchange(&grid[j].y,0)),f32(atomicExchange(&grid[j].z,0)));
        value=vec4f(f32(m)/1365.,.5+mv/(32.*f32(m)));
    }
    if center.z<bed(center.xy,c.z/108u)+.035 { value=vec4f(0.); }
    textureStore(field,c,value);
}
// Damped shallow-water waves. At 3.4 m/s, dt=1/120 s and dx=.125 m
// the Courant number is .227. The impact buffer contains vertical momentum.
// Upwind surface transport. A positive pressure difference pushes
// bubbles away from the aerated core. Adjacent cells share one flux.
fn foam_flux(c:vec4f,other:vec4f,drift:f32)->f32 {
    let outflow=clamp(.58*(c.w-other.w)+drift,-.19,.19);
    return outflow*select(other.z,c.z,outflow>=0.);
}
@compute @workgroup_size(8,8)
fn ripple(@builtin(global_invocation_id) c:vec3u) {
    let j=c.y*128u+c.x;
    let impact=f32(atomicExchange(&impacts[j],0u))/384.;
    var value=vec4f(0.);
    let y=c.y%128u;
    let local=(vec2f(f32(c.x),f32(y))+.5)/8.-vec2f(2.,10.);
    if c.x>0u && c.x<127u && y>0u && y<127u && bed(local,c.y/128u)<=0. {
        let old=last[j];
        let a=last[j-1u];
        let b=last[j+1u];
        let d=last[j-128u];
        let u=last[j+128u];
        let lap=a+b+d+u-4.*old;
        let edge=f32(min(min(c.x,127u-c.x),min(y,127u-y)));
        let damping=mix(.65,.987,smoothstep(0.,12.,edge));
        // Displace the pool once per impulse. Sustained inflow must not
        // continuously accelerate the whole pool downward.
        let v=(old.y+.05138*lap.x)*damping;
        let height=(old.x+v-.006*min(impact,6.))*.998;
        let boil=saturate(.966*old.w+.17*lap.w+.18*impact);
        let flux=foam_flux(old,a,0.)+foam_flux(old,b,0.)+
                 foam_flux(old,d,.104)+foam_flux(old,u,-.104);
        let foam=(old.z-flux+.043*lap.z)*.988;
        value=vec4f(height,v,saturate(foam+.21*impact),boil);
    }
    next[j]=value;
    textureStore(waves,c.xy,value);
}
