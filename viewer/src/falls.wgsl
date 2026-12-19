// Two local 12 x 7 x 9 m boxes. Cells are 1/12 x 1/8 x 1/12 m. World +Z is up.
// A parcel is liquid until its first impact, then a fraction of its mass
// rebounds as spray. The remaining discharge exits into the river.
struct Parcel {
    p:vec3f, tick:u32,
    v:vec3f, air:f32, // 0..1 entrainment proxy, 2 after first impact
}
struct Cell {
    x:atomic<i32>, y:atomic<i32>, z:atomic<i32>,
    age:atomic<u32>, air:atomic<u32>, spray:atomic<u32>,
}
@group(0) @binding(0) var<storage,read_write> parcels:array<Parcel>;
@group(0) @binding(1) var<storage,read> jets:array<vec4f>;
// Resolve scans mass for every voxel. Keep momentum and aeration out
// of those cache lines, since most of the volume is empty.
struct Grid {
    mass:array<atomic<u32>,1741824>,
    cells:array<Cell>,
}
@group(0) @binding(2) var<storage,read_write> grid:Grid;
@group(0) @binding(3) var volume:texture_3d<f32>;
@group(0) @binding(4) var field:texture_storage_3d<rgba8unorm,write>;
@group(0) @binding(5) var<storage,read_write> impacts:array<atomic<u32>>;
@group(0) @binding(6) var<storage,read> last:array<vec4f>;
@group(0) @binding(7) var<storage,read_write> next:array<vec4f>;
@group(0) @binding(8) var waves:texture_storage_2d<rgba16float,write>;
@group(0) @binding(9) var<uniform> first_tick:u32;
@group(0) @binding(10) var<storage,read> rocks:array<f32>;
@group(0) @binding(11) var aeration:texture_storage_3d<rgba8unorm,write>;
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
    // Stratify through the depth of each notch. Scatter between
    // the upstream water row and the sill of the local jet.
    let depth=clamp(.28+.13*(j.w-3.)-.21*surge,.12,.41);
    let layer=fract(f32(tick%period)*.618034+f32(id>>8u)*.414214+.13*u.z);
    let p=vec3f(j.x+.039*u.x,min(6.49,j.y+.19+.38*u.y),j.z+.035+depth*layer);
    // Converge neighbouring streamlines over individual channels.
    // Inlet count and mass stay fixed as the cross-flow changes.
    let cross_flow=0.158*sin(5.7*j.x+.64*sin(1.9*t))+.155*sin(11.3*j.x-.74*t)+.087*sin(21.*j.x+3.4*t);
    let v=vec3f(cross_flow+0.324*u.x,-j.w+surge+0.49*u.y,.33*u.z);
    return Parcel(p,tick,v,0.);
}
@compute @workgroup_size(128)
fn init(@builtin(global_invocation_id) id:vec3u) {
    // Fill from the inlets so even the first frame has encountered the banks.
    if id.x<32768u {next[id.x]=vec4f(0.);}
    parcels[id.x]=Parcel(vec3f(0.,0.,-1.),first_tick+2u*period,vec3f(0.),0.);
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
        if a.air<=1. {
            // Weakly compressible particle-in-cell coupling. The previous
            // grid supplies a pressure gradient and local mean momentum.
            let top=108*i32(fall);
            let c=vec3i(a.p*scale)+vec3i(0,0,top);
            let h=textureLoad(volume,c,0);
            let dx=vec3i(1,0,0);
            let dy=vec3i(0,1,0);
            let dz=vec3i(0,0,1);
            // Neighbour differences must stay inside this fall's slab.
            let above=min(c+dz,vec3i(c.xy,top+107));
            let below=max(c-dz,vec3i(c.xy,top));
            let gradient=vec3f(mass(c+dx)-mass(c-dx),
                mass(c+dy)-mass(c-dy),mass(above)-mass(below));
            let mean=(h.yzw-.5)*32.;
            // Surface parcels entrain first. Fast extension and velocity
            // differences increase mixing. The coherent core stays clear.
            let expose=1.-smoothstep(.05,.78,h.x);
            let strain=smoothstep(1.15,5.,-a.v.z);
            let shear=min(2.,length(mean-a.v));
            let rate=strain*(2.84+4.6*expose+shear)+.32*shear;
            a.air+=(1.-a.air)*step_s*rate;
            a.v+=.047*h.x*(mean-a.v)-step_s*12.*gradient*smoothstep(.24,.80,h.x);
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
                // Follow a sloped ledge downstream. One-sided differences
                // reject drop-offs beyond the support of this parcel.
                let x=vec2f(.075,0.);
                let y=x.yx;
                let dl=vec4f(bed(a.p.xy-x,fall),bed(a.p.xy+x,fall),
                             bed(a.p.xy-y,fall),bed(a.p.xy+y,fall))-floor_z;
                let ok=1.-smoothstep(vec4f(.13),vec4f(.25),abs(dl));
                let rise=dl*ok;
                let normal=normalize(vec3f((rise.xz-rise.yw)/max(vec2f(1.),ok.xz+ok.yw),.075));
                let incoming=max(0.,-dot(normal,a.v));
                let slide=a.v+normal*incoming;
                // High-speed impacts aerate and shed a small fan of drops.
                // Never emit an extra parcel or change the inlet discharge.
                let smash=smoothstep(2.1,7.6,incoming);
                let key=hash32(id+tick*65537u);
                let eject=smash*rnd(key);
                let tangent=normalize(vec3f(normal.z,0.,-normal.x));
                a.v=slide*(.994-0.081*smash)+incoming*((.09+0.271*eject*eject)*normal+
                    0.518*smash*(rnd(key+1u)-.5)*tangent);
                if a.air<=1. {a.air+=smash*0.581*(1.-a.air);}

            }
        }
        if a.p.z<0. && a.air<=1. {
            let cell=vec2u(clamp(floor((a.p.xy+vec2f(2.,10.))*8.),vec2f(0.),vec2f(127.)));
            atomicAdd(&impacts[fall*16384u+cell.x+128u*cell.y],u32(max(0.,-a.v.z)*16.));
            let seed=hash32(id+tick*65537u);
            let speed=length(a.v);
            let angle=rnd(seed)*6.2831853;
            let radial=(.06+0.2*rnd(seed+1u))*speed;
            let kick=rnd(seed+2u);
            a.v=vec3f(vec2f(cos(angle),sin(angle))*radial+vec2f(0.,-.88),speed*(.08+0.517*kick*kick*kick));
            a.p.z=.01;
            a.air=2.;
        }
    }
    a.tick=tick+1u;
    parcels[id]=a;
    if a.p.z<0. {return;}
    // Integer trilinear scatter keeps sums independent of thread order.
    let q=a.p*scale-.5;
    let base=vec3i(floor(q));
    let f=fract(q);
    let weight=select(256.,62.394,a.air>1.);
    for(var i=0u;i<8u;i++){
        let off=vec3u(i,i>>1u,i>>2u)&vec3u(1);
        let loc=vec3u(base+vec3i(off));
        if any(loc>=dims) {continue;}
        let w=select(1.-f,f,off==vec3u(1));
        let m=i32(round(weight*w.x*w.y*w.z));
        if m==0 {continue;}
        let j=index_of(loc+vec3u(0,0,108u*fall));
        let mv=vec3i(round(a.v*f32(m)));
        atomicAdd(&grid.mass[j],u32(m));
        let age=(tick-id)%period;
        atomicAdd(&grid.cells[j].age,age*u32(m));
        atomicAdd(&grid.cells[j].air,u32(round(255.*min(1.,a.air)*f32(m))));
        if a.air>1. {atomicAdd(&grid.cells[j].spray,u32(m));}
        atomicAdd(&grid.cells[j].x,mv.x);
        atomicAdd(&grid.cells[j].y,mv.y);
        atomicAdd(&grid.cells[j].z,mv.z);
    }
}
@compute @workgroup_size(8,4,4)
fn resolve(@builtin(global_invocation_id) c:vec3u) {
    let j=index_of(c);
    let m=atomicExchange(&grid.mass[j],0u);
    var value=vec4f(0.,.5,.5,.5);
    // Empty solid voxels stop reflected rays behind the first rock.
    let center=(vec3f(vec3u(c.xy,c.z%108u))+.5)/scale;

    var bubbles=vec4f(0.);
    if m>0u {
        let mv=vec3f(f32(atomicExchange(&grid.cells[j].x,0)),f32(atomicExchange(&grid.cells[j].y,0)),f32(atomicExchange(&grid.cells[j].z,0)));
        let age=f32(atomicExchange(&grid.cells[j].age,0u))/255.;
        let air=f32(atomicExchange(&grid.cells[j].air,0u))/255.;
        let spray=f32(atomicExchange(&grid.cells[j].spray,0u));
        // Premultiply for trilinear interpolation beside empty cells.
        bubbles=vec4f(age,air,spray,f32(m))/max(256.,f32(m));
        value=vec4f(f32(m)/1365.,.5+mv/(32.*f32(m)));
    }
    if center.z<bed(center.xy,c.z/108u)+.035 { value=vec4f(0.); bubbles=vec4f(0.); }
    textureStore(field,c,value);
    textureStore(aeration,c,bubbles);
}
// Damped shallow-water waves. At 3.4 m/s, dt=1/120 s and dx=.125 m
// the Courant number is .227. The impact buffer contains vertical momentum.
// Upwind surface transport. A positive pressure difference pushes
// bubbles away from the aerated core. Adjacent cells share one flux.
fn foam_flux(c:vec4f,other:vec4f,drift:f32)->f32 {
    let outflow=clamp(.58*(c.w-other.w)+drift,-.19,.19);
    return outflow*select(other.z,c.z,outflow>=0.);
}
// Curl of a corner stream function gives a shared tangential flux on
// each edge. Opposite sides of the boil feed counter-rotating eddies.
fn circulation(j:u32,discharge:f32)->f32 {
    let boil=.25*(last[j].w+last[j+1u].w+last[j+128u].w+last[j+129u].w);
    let across=(f32(j%128u)-63.)*.125;
    // Impact pushes a pair of rollers back toward the sill. The
    // downstream discharge is strongest at the centre, slow at the sides.
    let y=(f32(j/128u%128u)-99.)*.125;
    let reach=clamp(across,-3.6,3.6);
    let return_flow=smoothstep(.35,1.65,y)*(1.-smoothstep(2.1,3.4,y));
    // Entrained air diffuses behind the curtain too. Local turbulence
    // drives the roller there in the direction of the returning water.
    let roller=0.70836*boil*clamp(across*.66,-1.,1.);
    return discharge*(.103-.17*return_flow)*reach+roller*(1.-1.65*return_flow);
}
@compute @workgroup_size(8,8)
fn ripple(@builtin(global_invocation_id) c:vec3u) {
    let j=c.y*128u+c.x;
    let impact=f32(atomicExchange(&impacts[j],0u))/384.;
    var value=vec4f(0.);
    var psi=0.;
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
        let boil=saturate(0.98133*old.w+.18*lap.w+.23*impact);
        // Drive the reach from accumulated impact energy across the
        // plunge line. A blocked sill must leave its pool motionless.
        let row=(c.y/128u)*16384u+100u*128u;
        let energy=last[row+37u].w+last[row+52u].w+last[row+67u].w+last[row+84u].w;
        let discharge=smoothstep(0.,.14,energy);
        let sw=circulation(j-129u,discharge);
        let se=circulation(j-128u,discharge);
        let nw=circulation(j-1u,discharge);
        let ne=circulation(j,discharge);
        psi=select(0.,.25*(sw+se+nw+ne),discharge>0. || boil>0.);
        let flux=foam_flux(old,a,sw-nw)+foam_flux(old,b,ne-se)+
                 foam_flux(old,d,.006+se-sw)+foam_flux(old,u,nw-ne-.006);
        let foam=(old.z-flux+0.02812*lap.z)*0.998;
        value=vec4f(height,v,saturate(foam+0.39923*impact),boil);
    }
    next[j]=value;
    // Keep vertical velocity in the simulation. The renderer needs
    // the stream function to advect short waves with the same flux.
    textureStore(waves,c.xy,vec4f(value.x,psi,value.zw));
}

// D2Q9 lattice, 12.5 cm cells at 60 Hz. Store populations in planes so
// adjacent invocations read contiguous memory. Plane 9 holds foam.
// Planes 10..18 evolve the current below the top 12.5 cm independently.
// Planes 19..21 store density and velocity from 75 cm to the bed.
// This layer relaxes to equilibrium every step, so reconstruct each
// incoming population from those three moments instead of storing nine.
// Planes 22 and 23 carry submerged air in the deep and middle layers.
fn clearance(mask:u32)->f32 {return .01*f32(mask>>21u);}
fn lower(mask:u32)->f32 {return saturate((clearance(mask)-.125)/.625);}
@group(0) @binding(12) var<storage,read> wet:array<u32>;
@group(0) @binding(13) var<storage,read> incoming:array<f32>;
@group(0) @binding(14) var<storage,read_write> outgoing:array<f32>;
@group(0) @binding(15) var current:texture_storage_2d<rgba16float,write>;
const cells=192u*1216u;
// Keep the two reaches hydraulically separate. At the brink, copy
// outgoing momentum across the open boundary instead of reflecting it.
fn channel_neighbor(p:vec2i,d:vec2i)->vec2i {
    let upper=p.y>=1044;
    return clamp(p-d,vec2i(0,select(0,1044,upper)),vec2i(191,select(1023,1215,upper)));
}
const dirs=array<vec2i,9>(vec2i(0),vec2i(1,0),vec2i(-1,0),vec2i(0,1),vec2i(0,-1),
    vec2i(1,1),vec2i(-1,-1),vec2i(-1,1),vec2i(1,-1));
const opposite=array<u32,9>(0,2,1,4,3,6,5,8,7);
const weights=array<f32,9>(4./9.,1./9.,1./9.,1./9.,1./9.,1./36.,1./36.,1./36.,1./36.);
fn bed_depth(mask:u32)->f32 {return max(0.,clearance(mask)-.75);}
fn bed_state(i:u32)->vec3f {
    return vec3f(incoming[19u*cells+i],incoming[20u*cells+i],incoming[21u*cells+i]);
}
fn equilibrium(state:vec3f,d:vec2f)->f32 {
    let du=dot(d,state.yz);
    return state.x*(1.+3.*du+4.5*du*du-1.5*dot(state.yz,state.yz));
}

@compute @workgroup_size(8,8)
fn fill_channel(@builtin(global_invocation_id) c:vec3u) {
    let i=c.x+c.y*192u;
    // Start with downstream momentum so the long reach does not
    // need a large driving force in sheltered coves during warmup.
    for(var k=0u;k<9u;k++){
        let du=-.10*f32(dirs[k].y);
        outgoing[k*cells+i]=weights[k]*(1.+3.*du+4.5*du*du-.015);
        let slow=.72*du;
        outgoing[(k+10u)*cells+i]=weights[k]*(1.+3.*slow+4.5*slow*slow-.007776);
    }
    outgoing[9u*cells+i]=0.;
    outgoing[19u*cells+i]=1.;
    outgoing[20u*cells+i]=0.;
    outgoing[21u*cells+i]=-.05;
    outgoing[22u*cells+i]=0.;
    outgoing[23u*cells+i]=0.;
}

@compute @workgroup_size(8,8)
fn stream_channel(@builtin(global_invocation_id) c:vec3u) {
    let i=c.x+c.y*192u;
    if wet[i]==0u {
        textureStore(current,c.xy,vec4f(0.));
        return;
    }
    let depth=clearance(wet[i]);
    let thickness=lower(wet[i]);
    let column=bed_depth(wet[i]);
    let old_bed=bed_state(i);
    var bed_mass=0.;
    var bed_flux=vec2f(0.);
    var bottom:array<f32,9>;
    var flux=vec2f(0.);
    var mass=0.;
    var population:array<f32,9>;
    var momentum=vec2f(0.);
    var rho=0.;
    var wall=0.;
    for(var k=0u;k<9u;k++){
        let d=dirs[k];
        let upstream=vec2i(c.xy)-d;
        let q=channel_neighbor(vec2i(c.xy),d);
        let j=u32(q.x+q.y*192);
        // Reflect each blocked link, including diagonals at tight corners.
        let across=wet[u32(q.x)+c.y*192u];
        let along=wet[c.x+u32(q.y)*192u];
        let solid=wet[j]==0u || upstream.x!=q.x || (k>4u && (across==0u || along==0u));
        // The overlapping part of each link transmits flow. The step
        // below that opening reflects the remaining populations.
        let opening=min(lower(wet[j]),min(lower(across),lower(along)));
        let fraction=select(min(1.,opening/max(.001,thickness)),0.,solid);
        if column>0. {
            let aperture=min(bed_depth(wet[j]),min(bed_depth(across),bed_depth(along)));
            let share=select(min(1.,aperture/column),0.,solid);
            let h=weights[k]*mix(equilibrium(old_bed,-vec2f(d)),equilibrium(bed_state(j),vec2f(d)),share);
            bed_mass+=h;
            bed_flux+=h*vec2f(d);
        }
        let back=incoming[(10u+opposite[k])*cells+i];
        let g=mix(back,incoming[(10u+k)*cells+j],fraction);
        bottom[k]=g;
        flux+=g*vec2f(d);
        mass+=g;
        let f=incoming[select(k*cells+j,opposite[k]*cells+i,solid)];
        population[k]=f;
        rho+=f;
        momentum+=f*vec2f(d);
        wall+=select(0.,weights[k],solid);
    }
    let u=momentum/max(.01,rho);
    let y=(f32(c.y)+.5)*.125-92.;
    let slope=smoothstep(60.,66.,-y)*(1.-smoothstep(70.,79.,-y));
    // A downhill body force balanced by bed drag. Leave transverse
    // momentum free to turn around spurs and recirculate in their wakes.
    let clear=f32((wet[i]>>16u)&31u)/24.;
    let inlet=smoothstep(38.5,39.,y)*(1.-smoothstep(39.,45.,y));
    let drive=vec2f(0.,-.00017-.00095*slope-.0016*inlet)*clear;
    let deep=flux/max(.01,mass);
    // Exchange horizontal momentum and pressure across the interface.
    // Convergence below a ledge pushes water into the surface layer.
    let ratio=5.*thickness;
    let lift=.012*(mass-rho)/(1.+ratio);
    let drag=.0025*(deep-u)/(1.+ratio);
    // Use the same exchange with opposite signs, scaled by the
    // thickness of each layer. A shoal redirects the bottom current
    // even if both upper layers are clear across the whole channel.
    let bed_u=bed_flux/max(.01,bed_mass);
    let scale=column/.625;
    let exchange=.012*(bed_mass-mass)/(1.+scale);
    let friction=.0011*(bed_u-deep)/(1.+scale);
    var near_bed=bed_u*(.9984-.003/(1.+column))+drive-friction;
    near_bed*=min(1.,.16/max(.001,length(near_bed)));
    let shallow=1.-smoothstep(.02,.21,depth);
    var velocity=u*(.9987-.003*shallow)+drive+ratio*drag;
    var under=deep*(.9985-.004*(1.-thickness))+drive-drag+scale*friction;
    under*=min(1.,.18/max(.001,length(under)));
    var impulse=0.;
    var entrained=0.;
    var plunge=0.;
    let link=wet[i]&65535u;
    if link>1u {
        let pool=last[link-2u];
        // Newly aerated impact cells push water downstream and supply
        // bubbles to the same lattice that flows between the banks.
        velocity.y-=.0024*pool.w;
        // Transfer transient pool displacement into travelling pressure waves.
        impulse=clamp(.55*pool.y,-.008,.008);
        plunge=pool.w*smoothstep(0.,1.,column);
        entrained=.024*pool.z*(1.-.6*plunge);
    }
    velocity*=min(1.,.205/max(.001,length(velocity)));
    // Relax surface pressure towards the deeper reservoir over ~3 s.
    // Without exchange, density drifts in the long constricted reach.
    let pressure=rho+impulse+ratio*lift;
    let boundary=c.y==0u || c.y==1023u || c.y==1044u || c.y==1215u;
    let density=select(mix(pressure,1.,.0026),1.,boundary);
    // Transfer part of the plunge impulse down through the interface.
    let down=.001*plunge;
    let bed_density=select(mix(mass-lift+scale*exchange-down,1.,.0026),1.,boundary || thickness==0.);
    outgoing[19u*cells+i]=select(mix(bed_mass-exchange+down/max(.01,scale),1.,.0026),1.,boundary || column==0.);
    outgoing[20u*cells+i]=near_bed.x;
    outgoing[21u*cells+i]=near_bed.y;
    let speed2=dot(velocity,velocity);
    var shear=0.;
    for(var k=0u;k<9u;k++){
        let dv=dot(vec2f(dirs[k]),under);
        let base=weights[k]*bed_density*(1.+3.*dv+4.5*dv*dv-1.5*dot(under,under));
        outgoing[(10u+k)*cells+i]=select(base+.88*(base-bottom[k]),base,boundary || thickness==0.);
        let du=dot(vec2f(dirs[k]),velocity);
        let eq=weights[k]*density*(1.+3.*du+4.5*du*du-1.5*speed2);
        let delta=eq-population[k];
        shear+=abs(delta);
        outgoing[k*cells+i]=eq+select(.922,0.,boundary)*delta;
    }
    // Upwind bubble transport never samples foam across a solid wall.
    let here=incoming[9u*cells+i];
    var bubbles=here;
    let air0=incoming[22u*cells+i];
    let air1=incoming[23u*cells+i];
    var deep_air=air0;
    var mid_air=air1;
    for(var k=1u;k<=4u;k++){
        let q=channel_neighbor(vec2i(c.xy),dirs[k]);
        let j=u32(q.x+q.y*192);
        let amount=max(0.,dot(velocity,vec2f(dirs[k])));
        if column>0. && bed_depth(wet[j])>0. {
            deep_air+=max(0.,dot(near_bed,vec2f(dirs[k])))*(incoming[22u*cells+j]-air0);
        }
        if thickness>0. && lower(wet[j])>0. {
            mid_air+=max(0.,dot(under,vec2f(dirs[k])))*(incoming[23u*cells+j]-air1);
        }
        bubbles+=select(0.,amount*(incoming[9u*cells+j]-here),wet[j]!=0u);
    }
    // Buoyant air rises in stages. Rise time depends on depth and
    // upwelling. The two currents can displace the plume independently.
    let rise=deep_air*(.004/max(.4,column)+max(0.,exchange));
    let vent=mid_air*(.004/.625+max(0.,lift));
    outgoing[22u*cells+i]=saturate(.999*(deep_air-rise)+.008*plunge*(1.-deep_air));
    outgoing[23u*cells+i]=saturate(.999*(mid_air-vent)+rise);
    let broken=smoothstep(.006,.054,shear)*smoothstep(.012,.078,length(velocity));
    // Only energetic upward exchange entrains new foam.
    let boil=smoothstep(.0004,.0015,ratio*lift)*smoothstep(.05,.17,length(u-deep));
    let source=broken*(.024+.24*wall)+entrained+3.*vent+.009*boil;
    bubbles=saturate(.992*bubbles+source*(1.-bubbles));
    outgoing[9u*cells+i]=bubbles;
    // Short crests at upwellings perturb both geometry and reflections.
    let crest=clamp(18.*ratio*lift,-.03,.03);
    textureStore(current,c.xy,vec4f(velocity*7.5,bubbles,.15*tanh((pressure-1.)/.15)+crest));
}
