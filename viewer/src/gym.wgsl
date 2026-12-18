struct Camera {
    view: mat4x4f,
    inv: mat4x4f,
    previous: mat4x4f,
    light: mat4x4f,
    mirror: mat4x4f,
    eye: vec4f, // xyz position, simulation seconds
    sun: vec4f, // unit local direction, pool elevation
    size: vec4f,
    plane: vec4f,
    ambient: vec4f,
    panel: vec4f,
    panel_view: mat4x4f,
    back: vec4f,
    back_view: mat4x4f,
    aperture: vec4f,
    rear_aperture: vec4f,
}
@group(0) @binding(0) var<uniform> cam: Camera;
@group(0) @binding(1) var shadow: texture_depth_2d;
@group(0) @binding(2) var compare_sun: sampler_comparison;
@group(0) @binding(3) var reflection: texture_2d<f32>;
@group(0) @binding(4) var color: texture_2d<f32>;
@group(0) @binding(5) var depth: texture_depth_2d;
@group(0) @binding(6) var linear_sampler: sampler;

struct Vertex {
    @location(0) p: vec3f,
    @location(1) n: vec3f,
    @location(2) albedo: vec3f,
    @location(3) surface: vec3f,
    @location(4) x: vec4f,
    @location(5) y: vec4f,
    @location(6) z: vec4f,
    @location(7) origin: vec4f,
}
struct Varying {
    @builtin(position) clip: vec4f,
    @location(0) p: vec3f,
    @location(1) n: vec3f,
    @location(2) albedo: vec3f,
    @location(3) surface: vec3f,
    @location(4) model_xy: vec2f,
}
fn hash(p:vec2f)->f32{
    var q = fract(p.xyx * vec3f(.1031,.103,.0973));
    q += dot(q,q.yzx + 33.33);
    return fract((q.x + q.y)*q.z);
}
fn noise(p:vec2f)->f32{
    let i=floor(p);
    let f=fract(p);
    let t=f*f*(3.-2.*f);
    return mix(mix(hash(i),hash(i+vec2f(1,0)),t.x),mix(hash(i+vec2f(0,1)),hash(i+1.),t.x),t.y);
}
fn fbm(q:vec2f)->f32{
    let r=mat2x2f(1.64,1.26,-1.26,1.64);
    return .53*noise(q)+.27*noise(r*q)+.13*noise(r*r*q)+.07*noise(r*r*r*q);
}
fn local(v:Vertex, view:mat4x4f)->Varying{
    let mat=mat3x3f(v.x.xyz,v.y.xyz,v.z.xyz);
    var p=mat*v.p+v.origin.xyz;
    let k=u32(v.surface.z+.5);
    if k==13u {
        let lifetime=2.*v.n.z/9.81;
        let t=fract(cam.eye.w/lifetime+v.albedo.x)*lifetime;
        p+=v.n*t-vec3f(0.,0.,4.905*t*t);
        let right=normalize(cross(vec3f(0,0,1),cam.eye.xyz-p));
        p+=v.albedo.y*(right*v.surface.x+vec3f(0.,0.,v.surface.y));
    }
    if k==3u || k==10u || k==11u {
        let t=cam.eye.w;
        let wind=sin(p.x*.33+p.y*.2-t*1.6)+.46*sin(p.y*.86+p.z*2.-t*3.5);
        p.x+=wind*min(.128,max(0.,v.p.z)*select(.007,.16,k==10u));
    }
    let n=normalize(mat*(v.n/vec3f(dot(v.x.xyz,v.x.xyz),dot(v.y.xyz,v.y.xyz),dot(v.z.xyz,v.z.xyz))));
    return Varying(view*vec4f(p,1),p,n,v.albedo,v.surface,v.p.xy);
}
// Project each storey from below. Reversed depth gives the closest support to the floor.
@group(0) @binding(9) var contacts: texture_2d<f32>;
@group(0) @binding(15) var support: texture_depth_2d;
fn storey(z:f32)->u32 {return u32(z< -2.)+u32(z< -7.);}
fn elevation(level:u32)->f32 {return array<f32,3>(0.,-4.91,-9.77)[level];}
fn contact_uv(p:vec2f,level:u32)->vec2f {
    return (p+vec2f(35.+32.*f32(level),44.))/vec2f(128.,64.);
}
@vertex fn vs_contact(v:Vertex)->@builtin(position) vec4f{
    let p=mat4x4f(v.x,v.y,v.z,v.origin)*vec4f(v.p,1.);
    let level=storey(v.origin.z);
    let uv=contact_uv(p.xy,select(level,3u,v.origin.w>1.5));
    return vec4f(uv*vec2f(2.,-2.)+vec2f(-1.,1.),.99-(p.z-elevation(level))*.32,1.);
}
fn grounding(p:vec3f,n:vec3f,deck:bool)->f32 {
    let level=storey(p.z);
    let height=abs(p.z-elevation(level));
    if height>select(.035,.075,deck) || n.z<.88 || p.x< -34. || p.x> -4. || p.y< -43. || p.y>19. {return 1.;}
    let uv=contact_uv(p.xy,select(level,3u,deck));
    return textureSampleLevel(contacts,linear_sampler,uv,0.).r;
}
// Filter the cached support heights once per layout instead of once per view.
@fragment fn fs_occlusion(@builtin(position) px:vec4f)->@location(0) f32 {
    let deck=px.x>=3072.;
    let height=select(0.,.044,deck);
    var occlusion=0.;
    for(var j=0;j<144;j++){
        let u=(f32(j)+.5)/144.;
        let angle=f32(j)*2.399963;
        let r=.024+.76*u*u;
        let tap=vec2i(px.xy+vec2f(cos(angle),sin(angle))*32.*r);
        if tap.x/1024!=i32(px.x)/1024 {continue;}
        let z=textureLoad(support,tap,0);
        let h=max(0.,(.99-z)/.32-height);
        occlusion+=exp(-h/(.055+1.2*r))*smoothstep(.05,.32,z);
    }
    return exp(-occlusion*(2.52/144.));
}
@vertex fn vs_sun(v:Vertex)->Varying{return local(v,cam.light);}
@fragment fn fs_sun(i:Varying){cutout(i);}

@group(0) @binding(12) var fixture_map:texture_depth_2d;
fn tiles()->u32 {return select(16u,8u,cam.plane.z==0.);}
fn tile(id:u32)->vec2f {return vec2f(f32(id%tiles()),f32(id/tiles()))+.5;}
@vertex fn vs_fixture(v:Vertex)->Varying{
    var i=local(v,cam.light);
    let id=u32(v.origin.w);
    let delta=i.p-fixtures[id].center.xyz;
    let w=-delta.z;
    i.clip=vec4f(((tile(id)*w+delta.xy/3.)*(2./f32(tiles()))-w)*vec2f(1.,-1.),.08,w);
    i.surface=vec3f(f32(id),0.,0.);
    return i;
}
@fragment fn fs_fixture(i:Varying){
    if any(abs(i.clip.xy*(f32(tiles())/4096.)-tile(u32(round(i.surface.x))))>vec2f(.5)) {discard;}
}
fn lamp_shadow(id:u32,p:vec3f,n:vec3f,soft:bool)->f32 {
    let delta=p+.012*n-fixtures[id].center.xyz;
    let w=-delta.z;
    let edge=max(abs(delta.x),abs(delta.y))/max(w,.1);
    if w<.1 || edge>1.45 {return 1.;}
    let uv=(tile(id)+delta.xy/(3.*w))/f32(tiles());
    let z=.08/(w-.023);
    if !soft {return .06+.94*textureSampleCompareLevel(fixture_map,compare_sun,uv,z);}
    let a=hash(floor(p.xy*190.)+cam.size.w)*6.283;
    let axis=vec2f(cos(a),sin(a))*.00048;
    let perp=vec2f(-axis.y,axis.x);
    let shadowed=.06+.235*(textureSampleCompareLevel(fixture_map,compare_sun,uv+axis,z)
           +textureSampleCompareLevel(fixture_map,compare_sun,uv-axis,z)
           +textureSampleCompareLevel(fixture_map,compare_sun,uv+perp,z)
           +textureSampleCompareLevel(fixture_map,compare_sun,uv-perp,z));
    return mix(shadowed,1.,smoothstep(1.24,1.45,edge));
}
@vertex fn vs_mirror(v:Vertex)->Varying{return local(v,cam.mirror);}
@vertex fn vs_scene(v:Vertex)->Varying{return local(v,cam.view);}
fn daylight()->f32{return smoothstep(-.10,.25,cam.sun.z);}
fn sky(d:vec3f)->vec3f{
    let horizon=pow(1.-saturate(d.z),3.);
    let evening=1.-smoothstep(-.02,.38,cam.sun.z);
    let a=max(dot(cam.sun.xyz,d),0.);
    let front=vec3f(.76,.89,1.05)+vec3f(1.1,.39,.08)*evening;
    let clear=mix(vec3f(.098,.23,.53),front,horizon);
    let beam=vec3f(1.,.82,.57)*(pow(a,8.)*.34+pow(a,400.)*4.+smoothstep(.99996,.99999,a)*60.);
    // A broken cumulus layer. Trace across its depth so the same bank
    // has both shaded undersides and bright rims toward the sun.
    let q=d.xy*1.65/max(.045,d.z+.13)+vec2f(cam.eye.w*.005,0.);
    let warp=fbm(q*1.75);
    let wisps=fbm(q*5.+warp*1.7);
    let cloud=fbm(q+warp*.38+wisps*.12)*.83+.17*wisps;
    let cover=smoothstep(.36,.60,cloud)*smoothstep(.016,.14,d.z);
    let lighting=fbm(q*1.1+cam.sun.xy*.26+wisps*.25);
    let cotton=mix(vec3f(.47,.52,.62),vec3f(2.3,2.13,2.06),smoothstep(.28,.64,lighting+.21*(wisps-.5)));
    return (.012+daylight())*(mix(clear*vec3f(.83,.93,1.23),cotton,cover)+beam);
}
fn visibility(p:vec3f,n:vec3f)->f32{
    let q=(cam.light*vec4f(p+n*.043,1)).xyz;
    let uv=q.xy*vec2f(.5,-.5)+.5;
    if any(abs(q.xy)>vec2f(.999)) || q.z<0. || q.z>1. {return 1.;}
    let o=vec2f(.69,.32)/4096.;
    let t=vec2f(-o.y,o.x);
    let z=q.z+.000051;
    return .25*(textureSampleCompareLevel(shadow,compare_sun,uv+o,z)
              + textureSampleCompareLevel(shadow,compare_sun,uv-o,z)
              + textureSampleCompareLevel(shadow,compare_sun,uv+t,z)
              + textureSampleCompareLevel(shadow,compare_sun,uv-t,z));
}
fn haze(c:vec3f,d:vec3f,r:f32)->vec3f {
    let fog=(1.-exp(-max(0.,r-9.)*.00035));
    return mix(c,vec3f(.62,.75,.84)*(.03+daylight())+vec3f(.25,.17,.085)*pow(max(0.,dot(d,cam.sun.xyz)),5.)*daylight(),fog);
}
fn light_color()->vec3f {
    return mix(vec3f(1.,.48,.19),vec3f(1.,.88,.72),smoothstep(.02,.65,cam.sun.z));
}
struct Fixture {
    center: vec4f,
    aim: vec4f,
    tint: vec4f,
    axis: vec4f,
}
@group(0) @binding(7) var<storage,read> fixtures:array<Fixture>;
@group(0) @binding(8) var<storage,read> grid:array<u32>;

fn lamps(p:vec3f,n:vec3f,v:vec3f,rough:f32,albedo:vec3f,f0:vec3f,budget:u32)->vec3f{
    let cell=vec2i(floor((p.xy+vec2f(40.,44.))*.5));
    if any(cell<vec2i(0))||any(cell>=vec2i(40))||p.z>7.||p.z< -15.5 {return vec3f(0);}
    let level=u32(p.z>=-9.79)+u32(p.z>=-4.93)+u32(p.z>=-.02);
    let first=16u*(level*1600u+u32(cell.y)*40u+u32(cell.x));
    var sum=vec3f(0.);
    let ray=reflect(-v,n);
    let area=rough*rough;
    for(var j=0u;j<budget;j++){
        let index=grid[first+j];
        if index==0xffffffffu {break;}
        let l=fixtures[index];
        let delta=l.center.xyz-p;
        let axis=vec3f(l.axis.xy,0);
        let len=l.center.w;
        let along=clamp(-dot(delta,axis),-len,len);
        let span=delta+along*axis;
        let d2=dot(span,span)+.08;
        let dir=span*inverseSqrt(d2);
        let cone=dot(-dir,l.aim.xyz);
        var power=max(cone,0.);
        if l.aim.w>0. {
            power=smoothstep(l.aim.w,mix(l.aim.w,1.,max(.01,l.axis.w)),cone)*2.;
        } else if l.aim.w< -1.5 {power=.37;}
        if power<=.0001 || d2>=160. {continue;}
        if l.axis.z>=0. && power>.01 {
            power*=lamp_shadow(index,p,n,budget>6u);
        }
        let irr=l.tint.xyz*(l.tint.w*power*.031)*(1.-smoothstep(42.,160.,d2))/(d2+len*sqrt(d2)*.63);
        let lambert=max(0.,dot(dir,n));
        // Closest point on a finite strip to the reflected view ray.
        let parallel=dot(ray,axis);
        let t=max(0.,dot(delta,ray-axis*parallel)/max(.0001,1.-parallel*parallel));
        let spec_pos=clamp(t*parallel-dot(delta,axis),-len,len);
        let w=normalize(delta+axis*spec_pos+vec3f(.0001));
        let falloff=1.-saturate(dot(w,ray));
        let spread=.006+.32*area*area+min(.024,.025*len*len/d2);
        let highlight=spread/(spread+falloff);
        let gloss=highlight*highlight*(1.-.85*rough)/(.06+spread)*(.006+.32*area*area)/spread;
        sum+=irr*(albedo*(lambert+.075)+f0*gloss*lambert);
    }
    return sum;
}
fn light_surface(i:Varying,eye:vec3f,budget:u32)->vec3f{
    let p=i.p;
    let v=normalize(eye-p);
    let r=distance(eye,p);
    var n=normalize(i.n);
    if dot(n,v)<0. {n=-n;}
    let k=u32(i.surface.z+.5);
    let metal=select(i.surface.y,0.,k==11u);
    var rough=select(max(.065,i.surface.x),.88,k==9u);
    var base=i.albedo;
    if cam.plane.z==0. && base.r>.3 && base.g<.026 && k!=8u {
        base=vec3f(.027,.028,.034);
    }
    // Integrate narrow highlights over the normal variation within a pixel.
    let dx=dpdx(n);
    let dy=dpdy(n);
    let variance=min(.07,.16*(dot(dx,dx)+dot(dy,dy)));
    let axis=abs(n);
    let uv=select(select(p.yz,p.xz,axis.y>axis.x),p.xy,axis.z>max(axis.x,axis.y));
    let footprint=max(length(dpdx(p)),length(dpdy(p)));
    let detail=1.-smoothstep(.016,.11,footprint);
    if k==11u {
        let along=i.surface.y;
        rough=.86;
        base*=vec3f(1.,.91,.69)*(.36+.84*along);
        base*=mix(.44,1.24,noise(p.xy*.5+p.z*.38));
    }
    if k==13u {return vec3f(.71,.78,.85)*base.z*(.02+daylight());}
    if k==8u {return base*1.28;}
    if k==17u {
        let plank=floor(p.x*6.);
        let coord=vec2f(p.x*6.,p.y*.58+hash(vec2f(plank,9.)));
        let joints=min(fract(coord),1.-fract(coord));
        let grain=fbm(uv*vec2f(84.,1.55)+noise(uv*vec2f(5.,.8)));
        let seam=1.-smoothstep(.0,.002+footprint,min(joints.x/6.,joints.y/.58));
        base*=.54+.39*grain+.32*hash(floor(coord))-.32*seam;
        n=normalize(n+vec3f(.06*(grain-.5),.012*(noise(uv*18.)-.5),0.));
        rough+=.08*(grain-.5);
    } else if k==20u || k==21u {
        // Staggered rubberwood blocks and continuous cross-grain veneer.
        let q=select(i.model_xy.yx,i.model_xy,k==20u);
        let row=floor(q.x*22.);
        let offset=hash(vec2f(row,17.));
        let strip=vec2f(row,select(0.,floor(q.y*3.1+offset),k==20u));
        let tint=hash(strip);
        let grain=q.x*110.+1.5*noise(q*vec2f(8.,2.))+tint*9.;
        let fibers=noise(vec2f(grain,q.y*4.));
        let pores=noise(vec2f(grain*3.,q.y*18.));
        let fade=1.-smoothstep(.003,.026,footprint);
        base*=vec3f(.84,.86,.94)*(.84+.30*tint+fade*(.26*(fibers-.5)+.16*(pores-.5)));
        rough+=fade*(pores-.5)*.12;
        n=normalize(n+vec3f(.025*fade*(fibers-.5),.012*fade*(pores-.5),0.));
    } else if k==19u {
        let grit=noise(i.model_xy*355.);
        let wear=fbm(i.model_xy*7.);
        let fine=1.-smoothstep(.001,.008,footprint);
        base*=.56+.34*wear+fine*.34*(grit-.5);
        rough=.89-.14*wear+fine*.06*(grit-.5);
        n=normalize(n+.08*fine*vec3f(grit-.5,noise(i.model_xy*310.)-.5,0.));
    } else if k==1u {
        let beam=base.r>.57;
        let grain=uv*select(vec2f(8.,1.25),vec2f(1.2,8.),axis.z>.65 || beam);
        if beam {
            let strip=uv.y*19.;
            let ring=fbm(uv*vec2f(1.,29.)+floor(strip));
            let seam=1.-smoothstep(0.,.05,min(fract(strip),1.-fract(strip)));
            base*=vec3f(.71,.80,1.09)*(.65+.60*ring+.145*hash(vec2f(floor(strip),4.))-.21*seam*detail);
        }
        let vein=fbm(grain+noise(uv*.33)*3.);
        let fiber=sin(vein*58.)*detail;
        base*=.58+.64*vein+.11*fiber;
        rough+=.055*fiber;
    } else if k==12u {
        // Inclined gneiss bands cut by pale lichen and dark wet seams.
        let slope=p.z+.24*p.x-.19*p.y;
        let xy=select(select(vec2f(p.x,slope),vec2f(p.y,slope),axis.x>axis.y),
                      p.xy,axis.z>max(axis.x,axis.y));
        let weather=fbm(xy*1.3);
        let stain=fbm(xy*vec2f(3.1,1.4)+weather*1.7);
        let grain=fbm(xy*vec2f(16.,37.)+weather*3.1);
        let vein=abs(sin(17.*slope+weather*9.+grain*1.6));
        let crack=(1.-smoothstep(.02,.19,vein))*smoothstep(.39,.68,stain);
        let spray=cam.sun.w-.225*clamp(-p.y-62.,0.,10.)+6.5*smoothstep(35.5,38.,p.y);
        let wet=1.-smoothstep(-.25,1.46,p.z-spray+stain*.25);
        let moss=smoothstep(.64,.96,stain+.61*max(0.,n.z)+.27*(grain-.5))*(1.-wet);
        let lichen=smoothstep(.61,.73,grain+.36*(weather-.5));
        let grit=noise(xy*102.);
        base*=clamp(.08+.65*weather+.85*stain+1.37*(grain-.5)+detail*.68*(grit-.5)-.49*crack,.12,1.76);
        base=mix(base,vec3f(.36,.347,.288)*(.4+grain),lichen*.68);
        base=mix(base,vec3f(.126,.118,.027)*(.12+1.64*grain*grain+detail*.32*grit),moss);
        base*=1.-.67*wet;
        rough=.83-.58*wet;
        n=normalize(n+vec3f(stain-.5,grain-.5,noise(xy*23.)-.5)*(.54+.29*detail));
    } else if k==2u || k==6u {
        let q=uv+p.z*.17;
        let cloud=fbm(q*1.7);
        let grit=noise(q*46.);
        let coarse=fbm(q*.28);
        let relief=vec3f(cloud-.5,coarse-.5,grit-.5)*select(1.,.1,k==2u && base.r>.3);
        let variation=.48+cloud*.58+coarse*.52+(grit-.5)*detail*.32;
        base*=mix(variation,1.,.68*step(.3,base.r)*step(abs(p.x+18.),12.));
        n=normalize(n+relief*select(.19,.37,k==6u));
        if k==6u && n.z<.7 {
            base=mix(base,vec3f(.15,.147,.138)*(.36+cloud),1.-smoothstep(.25,.7,n.z));
        }
    } else if k==3u || k==10u || k==11u {
        let fine=noise(uv*32.);
        base*=.76+.42*noise(uv*4.)+detail*(fine-.5)*.42;
    } else if k==5u {
        let t=i.surface.y;
        let flow=cam.eye.w-1.16*t;
        let streak=fbm(vec2f(p.x*12.+p.y*2.,flow*7.));
        let bubbles=fbm(vec2f(p.x*31.,flow*14.));
        let air=smoothstep(.09,.79,t+streak*.45);
        return mix(vec3f(.021,.048,.054),base,air)*(.18+streak+.75*bubbles)*(.02+daylight());
    } else {
        let micro=detail*(noise(uv*120.)-.5);
        base*=1.+micro*select(.08,.38,k==9u);
        if k==14u && n.z>.96 && cam.plane.z>0. {
            let tile=fract(uv);
            let dist=min(tile,1.-tile);
            let joint=1.-smoothstep(0.,max(.002,footprint),min(dist.x,dist.y));
            let fleck=step(.85,micro+.5);
            base*=vec3f(.79,.88,.98)*(1.-joint*.52*min(1.,.004/max(.0001,footprint))
                   +.05*(hash(floor(uv))-.5)+.42*fleck);
        }
        rough=clamp(rough+.04*micro,.05,1.);
    }
    if k==9u && i.albedo.r>.024 && i.albedo.r<.039 && i.surface.x<.835 {
        rough=.54;
        let wear=fbm(uv*7.);
        base*=.81+.32*wear;
        n=normalize(n+.033*detail*vec3f(noise(uv*376.)-.5,noise(uv*320.)-.5,0.));
    }
    if k==14u && cam.plane.z>0. {
        // Fade subpixel granules toward their average coverage.
        let mottle=noise(p.xy*2.8);
        let chip=hash(floor(p.xy*242.));
        let fine=1.-smoothstep(.001,.012,footprint);
        let granules=mix(.085,smoothstep(.89,.94,chip),fine);
        base*=.86+.21*mottle+.33*granules;
        rough=.81+.075*(mottle-.5)+fine*.07*(chip-.5);
        n=normalize(n+.08*fine*vec3f(chip-.5,hash(floor(p.xy*212.))-.5,0.));
    } else if k==14u {
        let chip=hash(floor(p.xy*268.));
        let amount=select(.61,2.49,chip>.83);
        base*=mix(1.,amount,1.-smoothstep(.003,.058,footprint));
        base*=.8+.32*fbm(p.xy*3.);
        base+=vec3f(.045,.038,.03)*step(.915,hash(floor(p.xy*125.)));
        n=normalize(n+.15*vec3f(chip-.5,hash(floor(p.xy*284.))-.5,0.));
    }
    let sun=cam.sun.xyz;
    if k==0u || k==9u {
        rough=sqrt(sqrt(min(1.,rough*rough*rough*rough+variance)));
    }
    let sunlit=cam.plane.z*visibility(p,n)*smoothstep(-.015,.10,sun.z);
    let direct=light_color()*sunlit*3.45;
    let nv=clamp(dot(n,v),.02,1.);
    let diffuse=max(dot(n,sun),0.);
    let wing=smoothstep(-36.,-32.,p.x)*(1.-smoothstep(-7.,-6.38,p.x))*smoothstep(-46.,-43.,p.y)*(1.-smoothstep(13.,17.,p.y))*(1.-smoothstep(4.,5.9,p.z));
    let up=n.z*.5+.5;
    let outside=mix(vec3f(.16,.14,.105),vec3f(.58,.70,.85),up)*(.02+.61*daylight());
    let spill=exp(-abs(p.x+6.45)*.30)*daylight();
    let bounce=vec3f(.41,.36,.32)*(.76+.48*up)+vec3f(.68,.70,.71)*spill*(.43+max(n.x,0.));
    let ambient=select(cam.ambient.rgb,mix(outside,bounce,wing),cam.plane.z>0.);
    let h=normalize(sun+v);
    let a2=pow(max(.08,rough),4.);
    let den=pow(saturate(dot(n,h)),2.)*(a2-1.)+1.;
    let d=a2/max(.00001,3.14159*den*den);
    let f0=mix(vec3f(.04),base,metal);
    let f=(f0+(1.-f0)*pow(1.-nv,5.)*(1.-rough))*select(1.,.17,k==11u||k==10u);
    let reflected=reflect(-v,n);
    let ceiling_fill=.35*pow(saturate(reflected.z),3.);
    let env=select(vec3f(.036,.038,.048),mix(mix(vec3f(.075,.078,.066),vec3f(.55,.72,.91),smoothstep(-.1,.55,reflected.z))*(.01+daylight()),
                vec3f(.25,.22,.19)+vec3f(1.,.83,.67)*ceiling_fill+vec3f(1.1,1.17,1.2)*spill*max(0.,reflected.x),wing),cam.plane.z>0.);
    let leaf=select(0.,.11*abs(dot(n,sun)),k==3u||k==10u||k==11u);
    var result=base*(1.-metal)*(ambient+direct*(diffuse+leaf)) + f*(env*(1.-.68*rough)+direct*min(d,8.)*diffuse*.32);
    if k!=12u && k!=3u && k!=6u && k!=10u && k!=11u {
        result+=lamps(p,n,v,rough,base*(1.-metal),f0,budget);
    }
    if p.z<cam.sun.w && p.x>=-6.44 && p.x<9. && abs(p.y+12.)<30. {
        result=mix(result,vec3f(.012,.062,.046)*(.08+daylight()),1.-exp((p.z-cam.sun.w)*.29));
    }
    result*=pow(grounding(p,n,k>=19u && k<=21u),select(1.,.69,cam.plane.z==0.));
    if k==12u || k==6u {
        let sky_access=smoothstep(-10.,2.,p.z);
        result*=mix(.82,1.06,sky_access);
    }
    // The exterior is exposed for daylight, with electric fixtures several
    // stops below skylight. Ease the exposure transition through the glazing.
    result*=1.-.93*wing*smoothstep(-6.5,-3.5,cam.eye.x)*daylight();
    if k==11u {
        result+=base*vec3f(.19,.158,.086)*daylight()*(.32+i.surface.y);
        result*=vec3f(1.07,.93,.84);
    }
    if cam.plane.z==0. && cam.ambient.w>0. {
        if k==3u || k==6u {
            let light=fbm(p.xy*.71+p.z*.29);
            result+=base*vec3f(1.32,1.22,.9)*(.37+2.2*diffuse)*light;
        }
        let reflection=cam.ambient.rgb*(.55+.65*reflected.z)+vec3f(.83,.91,1.)*pow(max(0.,reflected.x),5.)*1.65;
        return result+f*reflection*(1.-.75*rough);
    }
    if cam.plane.z==0. {
        // Solid angle of the marquee and blue cove in the room reflection.
        let hit=p+reflected*((-12.84-p.x)/max(.001,reflected.x));
        let dist=length(max(abs(hit.yz-vec2f(-6.3,3.1))-vec2f(3.95,.38),vec2f(0.)));
        let footprint_sign=.15+rough*rough*length(hit-p);
        let light=vec3f(1.93,.68,.33)*exp(-dist/footprint_sign)/(1.+footprint_sign*.63);
        let rim=vec3f(.16,.24,.41)*smoothstep(.02,.67,reflected.z);
        let sheen=vec3f(.032,.035,.045)*pow(1.-nv,3.)*smoothstep(.34,.9,n.z);
        let polished=(.21+.79*metal)*(1.-smoothstep(.29,.73,rough));
        let edge=pow(1.-nv,2.)*(.014+.036*polished);
        let ceiling=pow(saturate(reflected.z),.6);
        let lightbar=pow(max(0.,cos((p.y+reflected.y*3.)*2.)),21.)*ceiling;
        let chrome=mix(vec3f(.093,.087,.083),vec3f(.24,.29,.41),ceiling)+vec3f(1.4,1.5,1.7)*lightbar;
        let matte=select(vec3f(0.),sheen,k==9u);
        return result+matte+f*(light+rim*.47+chrome*polished)*(1.-.65*rough)+edge*polished;
    }
    return haze(result,-v,r);
}
@group(0) @binding(11) var needles:texture_2d<f32>;
fn shade(i:Varying,eye:vec3f)->vec3f{
    return light_surface(i,eye,select(9u,16u,cam.plane.z==0.));
}
fn cutout(i:Varying) {
    let dx=dpdx(i.surface.xy);
    let dy=dpdy(i.surface.xy);
    if u32(i.surface.z+.5)==11u {
        let alpha=textureSampleGrad(needles,linear_sampler,i.surface.xy,dx,dy).r;
        let mip=smoothstep(.001,.06,max(length(dx),length(dy)));
        // Stochastic subpixel coverage keeps narrow shoots from merging into slabs.
        let dither=fract(52.982*fract(dot(floor(i.clip.xy),vec2f(.06711056,.00583715))+cam.size.w*.618+dot(floor(i.p*11.),vec3f(.391,.527,.279))));
        if alpha<.08+dither*(.64-.22*mip) {discard;}
    }
}
@fragment fn fs_canopy(i:Varying)->@location(0) vec4f{
    cutout(i);
    return vec4f(shade(i,cam.eye.xyz),1);
}
@group(0) @binding(14) var floor_map:texture_2d<f32>;
fn virtual_eye(eye:vec3f,plane:vec4f)->vec3f {
    return eye-2.*plane.xyz*dot(plane,vec4f(eye,1.));
}
fn through(eye:vec3f,p:vec3f,plane:vec4f,bounds:vec4f)->bool {
    let ray=p-eye;
    let hit=eye-ray*dot(plane,vec4f(eye,1.))/dot(ray,plane.xyz);
    let uv=vec2f(dot(hit.xy,abs(plane.yx)),hit.z);
    return all(uv>=bounds.xy-.08) && all(uv<=bounds.zw+.08);
}
@vertex fn vs_floor(v:Vertex)->Varying{
    return local(v,cam.back_view);
}
@fragment fn fs_floor(i:Varying)->@location(0) vec4f{
    if dot(cam.back,vec4f(i.p,1.))<select(.003,.22,cam.back.w>28. && cam.back.x>0.) {discard;}
    let eye=virtual_eye(virtual_eye(cam.eye.xyz,cam.panel),cam.back);
    if cam.back.z==0. && !through(eye,i.p,cam.back,cam.rear_aperture) {discard;}
    // Beyond two bounces approximate parallax at mid-room depth using
    // the previous HDR reflection. Never sample the main camera's foreground.
    if dot(cam.panel.xyz,cam.back.xyz)< -.99 && cam.size.w>0. && u32(i.surface.z+.5)==18u && on_panel(i) {
        let ray=reflect(normalize(i.p-eye),cam.panel.xyz);
        let depth=abs(cam.panel.w+cam.back.w)*.5;
        let hit=i.p+ray*depth/max(.05,dot(ray,cam.panel.xyz));
        let q=cam.previous*vec4f(virtual_eye(hit,cam.panel),1.);
        let uv=q.xy/q.w*vec2f(.5,-.5)+.5;
        if q.w>0. && all(abs(uv-.5)<vec2f(.499)) {
            let old=textureSampleLevel(panel_map,linear_sampler,uv,0.);
            if old.a>.5 {return vec4f(old.rgb*vec3f(.81,.86,.84),1.);}
        }
    }
    return vec4f(light_surface(i,select(eye,cam.eye.xyz*vec3f(1.,1.,-1.),cam.back.z>0.),select(4u,16u,cam.back.z>0.)),1.);
}
@group(0) @binding(13) var panel_map:texture_2d<f32>;
@vertex fn vs_panel(v:Vertex)->Varying{
    return local(v,cam.panel_view);
}
@fragment fn fs_panel(i:Varying)->@location(0) vec4f{
    cutout(i);
    if dot(cam.panel,vec4f(i.p,1.))<select(.003,.22,cam.panel.w>28. && cam.panel.x>0.) {discard;}
    let eye=virtual_eye(cam.eye.xyz,cam.panel);
    if !through(eye,i.p,cam.panel,cam.aperture) {discard;}
    if u32(i.surface.z+.5)==18u && abs(dot(cam.back.xyz,i.n))>.98 && abs(dot(cam.back,vec4f(i.p,1.)))<.42 {
        let reflected=textureLoad(floor_map,vec2i(i.clip.xy),0);
        if reflected.a>.5 {return vec4f(reflected.rgb*vec3f(.87,.91,.90),1.);}
    }
    return vec4f(light_surface(i,eye,6u),1.);
}
fn on_panel(i:Varying)->bool{
    return abs(dot(cam.panel.xyz,i.n))>.98 && abs(dot(cam.panel,vec4f(i.p,1.)))<select(.055,.42,i.surface.z>17.5);
}
@fragment fn fs_opaque(i:Varying)->@location(0) vec4f{
    if u32(i.surface.z+.5)==18u && on_panel(i) {
        let sample=textureLoad(panel_map,vec2i(i.clip.xy),0);
        let along=dot(i.p.xy,abs(cam.panel.yx));
        let joint=abs(fract(along/1.5+.5)-.5)*1.5;
        let seam=1.-smoothstep(.001,.001+fwidth(along),joint);
        if sample.a>.5 {
            return vec4f(sample.rgb*vec3f(.90,.94,.93)*(1.-.38*seam),-1.);
        }
    }
    var c=shade(i,cam.eye.xyz);
    if u32(i.surface.z+.5)==17u {
        let uv=i.clip.xy/cam.size.xy;
        let view=normalize(cam.eye.xyz-i.p);
        let a=hash(floor(i.clip.xy)+cam.size.w)*6.28;
        var sum=vec3f(0.);
        for(var j=0;j<16;j++){
            let t=a+f32(j)*2.4;
            let r=sqrt((f32(j)+.5)/16.);
            let offset=vec2f(cos(t)*.019,sin(t)*.046)*r*i.surface.x*2.;
            sum+=textureSampleLevel(floor_map,linear_sampler,uv+offset,0.).rgb;
        }
        let fresnel=.061+.34*pow(1.-abs(view.z),4.);
        c=mix(c,sum/16.,fresnel);
    }
    return vec4f(c,1.);
}
@fragment fn fs_mirror(i:Varying)->@location(0) vec4f{
    cutout(i);
    if dot(cam.plane,vec4f(i.p,1.))<0. {discard;}
    let eye=cam.eye.xyz-2.*cam.plane.xyz*dot(cam.plane,vec4f(cam.eye.xyz,1.));
    return vec4f(shade(i,eye),1);
}
@fragment fn fs_glass(i:Varying)->@location(0) vec4f{
    if cam.plane.z==0. && i.surface.x<.05 {
        let reflected=textureLoad(reflection,vec2i(i.clip.xy),0);
        return vec4f(reflected.rgb*vec3f(.76,.79,.78),1.);
    }
    let dir=normalize(i.p-cam.eye.xyz);
    let n=normalize(i.n);
    let grazing=pow(1.-saturate(abs(dot(n,dir))),5.);
    if i.surface.x<.03 {
        let flow=vec2f(i.p.y*47.,i.p.z*8.+cam.eye.w*6.);
        let streak=noise(flow)*.6+.4*noise(flow*2.31);
        return vec4f(mix(vec3f(.027,.065,.058),vec3f(.69,.82,.82),pow(streak,9.)),.19+.23*grazing);
    }
    if on_panel(i) {
        let sample=textureLoad(panel_map,vec2i(i.clip.xy),0);
        // Both interfaces contribute. Slightly cool absorption along oblique paths.
        let path=1.-saturate(abs(dot(n,dir)));
        let env=mix(vec3f(.04,.06,.06),sample.rgb,sample.a);
        let haze=noise(vec2f(dot(i.p.xy,abs(n.yx)),i.p.z)*3.);
        let film=vec3f(.016,.031,.032)*(.5+haze)*(.2+path);
        return vec4f(env*vec3f(.93,1.,.99)+film,.068+.12*path*path+.69*grazing);
    }
    let env=mix(vec3f(.033,.048,.051),sky(reflect(dir,n)),.16)*(.04+daylight());
    return vec4f(env,.045+.27*grazing);
}
@fragment fn fs_water(i:Varying)->@location(0) vec4f{
    let p=i.p;
    let v=normalize(cam.eye.xyz-p);
    let t=cam.eye.w;
    let q=vec2f(p.x,p.y+t*.68);
    let a=fbm(q*vec2f(1.4,2.8)+vec2f(.43*t,0));
    let b=fbm(q*vec2f(4.,7.)-vec2f(.6*t,t));
    let ripple=sin(19.*q.y+9.*a+3.*sin(q.x*.8+t*.64));
    let eddy=fbm(q*.75+vec2f(a,b)*1.4);
    let curl=fbm(q*vec2f(1.3,2.8)+vec2f(0.,eddy*3.4));
    let n=normalize(vec3f((a-.5)*.36+.19*(eddy-.5),(curl-.5)*.64+.057*ripple,1.));
    let dir=reflect(-v,n);
    let fresnel=.023+.958*pow(1.-saturate(dot(v,n)),5.);
    let uv=i.clip.xy/cam.size.xy+n.xy*.23;
    if abs(i.n.z)<.58 && p.y>30. {discard;}
    let s=textureSampleLevel(reflection,linear_sampler,uv,0.);
    let reflected=mix(sky(dir),s.rgb,s.a*(1.-smoothstep(.2,3.,abs(p.z-cam.sun.w)))*(1.-smoothstep(36.,65.,cam.eye.z)));
    let sunlit=visibility(p,n)*daylight();
    let sparkle=pow(saturate(dot(dir,cam.sun.xyz)),520.)*sunlit;
    let body=i.albedo*vec3f(.79,.24,.26)*(.31+.34*sunlit+.51*a)*(.09+daylight());
    let cascade=1.-smoothstep(.35,4.8,abs(p.y+68.));
    let turbulence=fbm(vec2f(q.x*2.6,q.y*.94)+a*2.);
    let plunge=1.-smoothstep(0.,9.,distance(p.xy,vec2f(-2.,34.)));
    let foam=(.54*cascade+plunge)*smoothstep(.42,.77,turbulence)*(.23+.6*b)
        +smoothstep(.69,.77,eddy)*(.04+.19*b);
    let swell=vec3f(.088,.125,.179)*(.17+1.34*curl*curl)*daylight();
    let c=mix(body+swell,reflected*.69,.76*fresnel)+light_color()*sparkle*4.+vec3f(.68,.79,.79)*foam*daylight();
    return vec4f(haze(c,-v,distance(p,cam.eye.xyz)),.93+.07*fresnel);
}
@vertex fn vs_screen(@builtin(vertex_index) id:u32)->@builtin(position) vec4f{
    let p=vec2f(f32((id<<1u)&2u),f32(id&2u));
    return vec4f(p*2.-1.,0,1);
}
fn eye_distance(p:vec2i)->f32{
    return .035/max(.000001,textureLoad(depth,p,0));
}
struct Resolve {
    @location(0) output:vec4f,
    @location(1) history:vec4f,
}
@group(0) @binding(10) var history:texture_2d<f32>;
// Reproject with cubic weights. Merge the two middle taps on each axis.
fn sample_history(uv:vec2f)->vec4f{
    let px=uv*cam.size.xy;
    let center=floor(px-.5)+.5;
    let f=px-center;
    let w0= -.5*f*(1.-f)*(1.-f);
    let w3= -.5*f*f*(1.-f);
    let w2=f*(.5+f*(2.-1.5*f));
    let mid=1.-w0-w3;
    let p=(center+w2/mid)/cam.size.xy;
    let lo=(center-1.)/cam.size.xy;
    let hi=(center+2.)/cam.size.xy;
    let c=textureSampleLevel(history,linear_sampler,p,0.);
    let x=w0.x*textureSampleLevel(history,linear_sampler,vec2f(lo.x,p.y),0.)
        +w3.x*textureSampleLevel(history,linear_sampler,vec2f(hi.x,p.y),0.);
    let y=w0.y*textureSampleLevel(history,linear_sampler,vec2f(p.x,lo.y),0.)
        +w3.y*textureSampleLevel(history,linear_sampler,vec2f(p.x,hi.y),0.);
    return (c*mid.x*mid.y+x*mid.y+y*mid.x)/(1.-(1.-mid.x)*(1.-mid.y));
}
fn film(col:vec3f)->vec3f {
    let x=max(vec3f(0),col);
    let y=saturate(x*(2.51*x+.06)/(x*(2.43*x+.59)+.14));
    return mix(y,vec3f(dot(y,vec3f(.2126,.7152,.0722))),.09);
}
@fragment fn fs_post(@builtin(position) frag:vec4f)->Resolve{
    let px=vec2i(frag.xy);
    let uv=frag.xy/cam.size.xy;
    let scene=textureLoad(color,px,0);
    var col=scene.rgb;
    let z=eye_distance(px);
    if z>5000. {
        let ray=cam.inv*vec4f(uv*vec2f(2,-2)+vec2f(-1,1),0.,1.);
        col=sky(normalize(ray.xyz));
    } else {
        // Paired depth taps cancel the slope of a continuous plane.
        let radius=clamp(cam.size.y*.14/z,2.,48.);
        var occ=0.;
        for(var j=0;j<8;j++){
            let a=f32(j)*2.4;
            let off=vec2i(round(vec2f(cos(a),sin(a))*radius*(f32(j)+1.)/8.));
            let diff=vec2f(z-eye_distance(px+off),z-eye_distance(px-off));
            let falloff=1.-smoothstep(vec2f(.12),vec2f(1.3),abs(diff));
            let sample=clamp(diff*9.,vec2f(-1),vec2f(1))*falloff;
            occ+=max(0.,sample.x+sample.y);
        }
        col*=exp(-occ*.108);
        var glow=vec3f(0);
        for(var j=0;j<8;j++){
            let a=f32(j)*2.4;
            let off=vec2f(cos(a),sin(a))*(f32(j)+1.)*1.3/cam.size.xy;
            glow+=max(vec3f(0.),textureSampleLevel(color,linear_sampler,uv+off,0.).rgb-1.2);
        }
        col+=glow*select(.008,.022,cam.plane.z==0.);
    }
    let lens=uv-.5;
    let exposure=cam.size.z*(1.-.38*dot(lens,lens));
    var result=film(col*exposure);
    let world=cam.inv*vec4f(uv*vec2f(2,-2)+vec2f(-1,1),textureLoad(depth,px,0),1.);
    let prev=cam.previous*world;
    let at=prev.xy/prev.w*vec2f(.5,-.5)+.5;
    if cam.size.w>0. && prev.w>0. && all(abs(at-.5)<vec2f(.5)) {
        let old=sample_history(at);
        var lo=result;
        var hi=result;
        for(var j=0;j<9;j++){
            let tap=textureLoad(color,px+vec2i(j%3-1,j/3-1),0);
            let sample=film(tap.rgb*exposure);
            lo=min(lo,sample);
            hi=max(hi,sample);
        }
        let motion=length((uv-at)*cam.size.xy);
        let confidence=1.-smoothstep(.01,.065,abs(old.a-prev.w*z)/max(.25,z));
        let moving=smoothstep(1.,5.,motion);
        let weight=mix(.81,select(.68,.15,scene.a<0.),moving)*mix(1.,confidence,moving);
        result=mix(result,clamp(old.rgb,lo-.018,hi+.018),weight);
    }
    return Resolve(vec4f(result,1.),vec4f(result,z));
}
