struct Camera {
    view: mat4x4f,
    inv: mat4x4f,
    previous: mat4x4f,
    reprojection: mat4x4f,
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
    hemisphere: array<mat4x4f,16>,
    falls: array<vec4f,2>,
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
    if k==23u || k==24u || k==26u {
        let h=max(0.,v.p.z);
        let t=cam.eye.w;
        let gust=sin(p.x*.83+p.y*.51-t*2.)+.54*sin(p.y*2.9+p.x*1.7-t*3.4);
        p+=vec3f(.12+.26*gust,.10*gust,0.)*h*h;
        if k==26u {
            p.z-=h*v.z.z*smoothstep(25.,37.,distance(cam.eye.xyz,v.origin.xyz));
        } else if k==24u {
            p.z-=h*v.z.z*smoothstep(10.,17.,distance(cam.eye.xyz,v.origin.xyz));
        }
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
// Match diffuse daylight and electric light in the same linear space.
fn daylight_gain()->f32 {
    return 1.+2.6*smoothstep(-.02,.36,cam.sun.z);
}
// The sky and ground use the same wind and cloud plane. Cache a 384 m
// square of transmittance every frame at 3 m spacing.
@group(0) @binding(19) var clouds:texture_2d<f32>;
const weather_center=vec2f(0.,-24.);
fn slope(d:vec3f)->vec2f {
    return d.xy/max(.045,d.z+.13);
}
fn cloud_uv(p:vec3f,d:vec3f)->vec2f {
    return 1.65*(p.xy+(950.-p.z)*slope(d))/950.+vec2f(cam.eye.w*.005,0.);
}
fn cloud_layer(q:vec2f,z:f32)->vec4f {
    let warp=fbm(q*1.75);
    let wisps=fbm(q*5.+warp*1.7);
    let fray=fbm(q*18.+wisps*3.);
    let cloud=fbm(q+warp*.38+wisps*.12)*.77+.23*wisps+.16*(fray-.5);
    return vec4f(warp,wisps,fray,smoothstep(.35,.595,cloud)*smoothstep(.016,.14,z));
}
@fragment fn fs_clouds(@builtin(position) frag:vec4f)->@location(0) f32 {
    let xy=weather_center+(frag.xy-64.)*3.;
    let q=cloud_uv(vec3f(xy,0.),cam.sun.xyz);
    return 1.-.73*cloud_layer(q,cam.sun.z).w;
}
fn transmission(p:vec3f)->f32 {
    let uv=.5+(p.xy-p.z*slope(cam.sun.xyz)-weather_center)/384.;
    return textureSampleLevel(clouds,linear_sampler,uv,0.).r;
}
fn sky(d:vec3f)->vec3f{
    let horizon=pow(1.-saturate(d.z),4.2);
    let evening=1.-smoothstep(-.02,.38,cam.sun.z);
    let a=max(dot(cam.sun.xyz,d),0.);
    let front=vec3f(.76,.89,1.05)+vec3f(1.1,.39,.08)*evening;
    let clear=mix(vec3f(.126,.239,.40),front,horizon);
    let beam=vec3f(1.,.82,.57)*(pow(a,8.)*.34+pow(a,400.)*4.+smoothstep(.99996,.99999,a)*60.);
    // A broken cumulus layer. Trace across its depth so the same bank
    // has both shaded undersides and bright rims toward the sun.
    let q=cloud_uv(cam.eye.xyz,d);
    let layer=cloud_layer(q,d.z);
    let warp=layer.x;
    let wisps=layer.y;
    let fray=layer.z;
    let cover=layer.w;
    // A cooler cloud base beneath a bright, sunward scattering rim.
    let above=fbm(q*2.7+cam.sun.xy*.19+warp*.5);
    let lighting=fbm(q*1.1+cam.sun.xy*.26+wisps*.25)+.42*(fray-.5)+.5*(.5-above);
    let cotton=mix(vec3f(.43,.50,.61),vec3f(1.34,1.43,1.56),smoothstep(.35,.67,lighting+.21*(wisps-.5)));
    return (.012+daylight())*(mix(clear*vec3f(.83,.93,1.23),cotton,cover)+beam*(1.-.73*cover));
}
@group(0) @binding(16) var horizon:texture_depth_2d;
@group(0) @binding(17) var skylight:texture_2d<f32>;

fn sky_tile(id:u32)->vec2f {
    return vec2f(f32(id%4u),f32(id/4u));
}
@vertex fn vs_horizon(v:Vertex)->Varying {
    let id=u32(v.origin.w);
    var i=local(v,cam.hemisphere[id]);
    let tile=sky_tile(id);
    i.clip=vec4f(i.clip.xy*.25+(tile-1.5)*vec2f(.5,-.5),i.clip.z,1.);
    i.model_xy=tile;
    return i;
}
@fragment fn fs_horizon(i:Varying) {
    if any(floor(i.clip.xy/768.)!=round(i.model_xy)) {discard;}
    cutout(i);
}

// Store the first directional moment and visible fraction of the sky in
// 64 horizontal slices. Each voxel spans 37.5 cm in all three directions.
const sky_origin=vec3f(-24.,-95.,-16.);
@fragment fn fs_skylight(@builtin(position) px:vec4f)->@location(0) vec4f {
    let tile=floor(px.xy/vec2f(128,384));
    let p=sky_origin+.375*vec3f(px.xy-tile*vec2f(128,384),tile.x+8.*tile.y+.5);
    var sum=vec4f(0.);
    for(var id=0u;id<16u;id++){
        let m=cam.hemisphere[id];
        let dir=vec3f(m[0].z,m[1].z,m[2].z)*320.;
        let q=(m*vec4f(p,1.)).xyz;
        let uv=(q.xy*vec2f(.5,-.5)+.5+sky_tile(id))*.25;
        let access=textureSampleCompareLevel(horizon,compare_sun,uv,q.z+.00032);
        sum+=vec4f(dir,1.)*access;
    }
    return vec4f(.5+sum.xyz/32.,sum.w/16.);
}
fn sky_slice(xy:vec2f,z:f32)->vec4f {
    let tile=vec2f(z%8.,floor(z/8.));
    let uv=(xy/vec2f(128,384)+tile)*.125;
    return textureSampleLevel(skylight,linear_sampler,uv,0.);
}
fn openness(p:vec3f,n:vec3f)->f32 {
    let q=(p+n*.34-sky_origin)/.375;
    let edge=min(q,vec3f(128,384,64)-q);
    let fade=smoothstep(1.,12.,min(edge.x,min(edge.y,edge.z)));
    if fade<=0. {return 1.;}
    let z=floor(q.z-.5);
    let m=mix(sky_slice(q.xy,z),sky_slice(q.xy,z+1.),q.z-.5-z);
    let light=(m.w+2.*dot(n,m.xyz*2.-1.))/max(.55,1.+n.z);
    return mix(1.,saturate(light),fade);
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
// The apparent solar radius is about 0.00465 radians. Estimate blocker
// separation in metres so needles cast softer shadows than touching ledges.
fn sun_disk(p:vec3f,n:vec3f)->f32{
    let q=(cam.light*vec4f(p+n*.036,1.)).xyz;
    let uv=q.xy*vec2f(.5,-.5)+.5;
    if any(abs(q.xy)>vec2f(.995)) || q.z<0. || q.z>1. {return 1.;}
    var separation=0.;
    var blockers=0.;
    for(var j=0;j<5;j++){
        let a=2.4*f32(j);
        let offset=vec2f(cos(a),sin(a))*sqrt(f32(j))*1.42;
        let dz=(textureLoad(shadow,vec2i(uv*4096.+offset),0)-q.z)*350.;
        if dz>.07 {
            separation+=dz;
            blockers+=1.;
        }
    }
    let radius=clamp(.00465*separation/max(1.,blockers),.028,.28);
    // Project the sloping receiver onto the depth map at each sample.
    let slope=(cam.light*vec4f(n,0.)).xy*vec2f(93.,-93.)/max(.35,dot(cam.sun.xyz,n));
    var sum=0.;
    for(var j=0;j<12;j++){
        let a=f32(j)*2.4;
        let d=radius*sqrt((f32(j)+.5)/12.)*vec2f(cos(a),sin(a));
        let z=q.z+(.022-dot(d,slope))/350.;
        sum+=textureSampleCompareLevel(shadow,compare_sun,uv+d/186.,z);
    }
    return sum/12.;
}
fn haze(c:vec3f,d:vec3f,r:f32)->vec3f {
    let fog=(1.-exp(-max(0.,r-9.)*.00125));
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
@group(0) @binding(22) var mineral:texture_3d<f32>;
@group(0) @binding(23) var rock_sampler:sampler;
fn stone(p:vec3f)->vec4f {
    return textureSampleLevel(mineral,rock_sampler,p/64.,0.);
}
// Integrate the sunward column of moving water at a rock or droplet.
// The box test prevents the two stacked volumes sampling one another.
fn water_light(local:vec3f,id:u32)->f32 {
    let step=cam.sun.xyz*.21;
    var thickness=0.;
    var q=local+step*.5;
    for(var j=0;j<16;j++){
        if any(q<=vec3f(0.,0.,.05)) || any(q>=vec3f(12.,7.,8.95)) {break;}
        let uvw=vec3f(q.x/12.,q.y/7.,(q.z+9.*f32(id))/18.);
        thickness+=textureSampleLevel(density_map,linear_sampler,uvw,0.).r;
        q+=step;
    }
    return exp(-1.36*thickness);
}
fn light_surface(i:Varying,eye:vec3f,budget:u32)->vec3f{
    let p=i.p;
    let v=normalize(eye-p);
    let r=distance(eye,p);
    var n=normalize(i.n);
    if dot(n,v)<0. {n=-n;}
    var k=u32(i.surface.z+.5);
    // Exposed terrain between the banks and sill is the same wet stone.
    if k==6u && cam.plane.z>0. {
        let origin=cam.falls[u32(p.y< -110.)].xyz;
        let bank=p-origin;
        if all(abs(bank.xy-vec2f(6.,5.))<vec2f(7.,5.)) && bank.z<12. && i.surface.y<.1 {k=12u;}
    }
    let metal=select(i.surface.y,0.,k==11u || k==6u);
    var rough=select(max(.065,i.surface.x),.88,k==9u);
    var base=i.albedo;
    var specular=1.;
    if cam.plane.z==0. && base.r>.3 && base.g<.026 && k!=8u {
        base=vec3f(.027,.028,.034);
    }
    // Integrate narrow highlights over the normal variation within a pixel.
    let dx=dpdx(n);
    let dy=dpdy(n);
    let variance=min(.07,.16*(dot(dx,dx)+dot(dy,dy)));
    let axis=abs(n);
    let uv=select(select(p.yz,p.xz,axis.y>axis.x),p.xy,axis.z>max(axis.x,axis.y));
    let px=dpdx(p);
    let py=dpdy(p);
    let footprint=max(length(px),length(py));
    let detail=1.-smoothstep(.016,.11,footprint);
    if k==23u || k==24u || k==26u {
        let dry=smoothstep(.25,.88,fbm(p.xy*.26)+.39*(noise(p.xy*2.6)-.5));
        let tint=mix(vec3f(.58,.72,.86),vec3f(1.52,1.03,1.48),dry);
        let sun=visibility(p,vec3f(0.,0.,1.))*daylight()*transmission(p);
        let light=vec3f(.36,.45,.52)*daylight()+light_color()*sun*(.44+1.08*abs(dot(n,cam.sun.xyz)));
        return base*tint*(light+.012)*daylight_gain();
    }
    if k==11u {
        let along=i.surface.y;
        rough=.86;
        base*=vec3f(1.,.91,.69)*(.36+.84*along);
        base*=mix(.44,1.24,noise(p.xy*.5+p.z*.38));
    }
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
    } else if k==27u {
        // Offset long fissures with shorter plates of exfoliating bark.
        let warp=fbm(p.xy*4.+vec2f(.28,-.43)*p.z);
        let q=p.xy*47.+vec2f(2.7*warp,-2.2*warp)+p.z*vec2f(1.01,1.38);
        let ridges=noise(q);
        let scales=fbm(q*1.5+vec2f(p.z*12.,-p.z*9.));
        let flakes=noise(q*3.2+p.z*24.);
        let fine=1.-smoothstep(.006,.045,footprint);
        let groove=smoothstep(.16,.44,ridges+.46*(scales-.5));
        let ash=smoothstep(.35,.72,warp+.28*(scales-.5));
        let bark=mix(base*vec3f(.84,1.,1.19),vec3f(.132,.119,.099),ash);
        base=bark*max(.13,.68+.51*(warp-.5)+fine*(1.09*(scales-.5)+.61*(groove-.74)+.45*(flakes-.5)));
        let tangent=vec3f(-n.y,n.x,0.);
        n=normalize(n+fine*tangent*((ridges-.5)*.83+.55*(scales-.5)));
        specular=.19;
        rough=.93;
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
        // The designed cut exposes Vardal sandstone. Use the same modelled
        // dip as the ledge geometry, continuous across separate fractures.
        let bed=p.z+.065*p.x-.26*p.y-.18*sin(.19*p.y);
        let along=p.y+.37*p.x;
        let rock_uv=vec2f(p.x+.31*p.y,p.y+.58*p.z);
        let weather=.61*fbm(rock_uv*.48)+.39*stone(p*.68).r;
        let seep=fbm(vec2f(along*1.9,p.z*.54)+weather*.6);
        let warp=bed+.084*(weather-.5)+.031*(seep-.5);
        let band=noise(vec2f(warp*3.8,along*.17));
        let lamina=noise(vec2f(warp*28.,along*1.3));
        let grain_scale=sqrt(max(1.e-8,length(cross(px,py))));
        let worn=p+vec3f(.21*weather,.17*seep,.08*weather);
        let coarse=stone(worn*vec3f(7.3,8.5,11.));
        let small=stone(p*27.3+1.35*coarse.r);
        let grit=stone(p*83.+small.r).r;
        let grain=.58*coarse.r+.42*small.r;
        let layers=stone(vec3f(p.xy*.84,warp*5.8)).r;
        let erosion=stone(p*1.97+coarse.r*.14).r;
        let inclusions=stone(p*43.6+.72*coarse.r).r;
        let split=abs(fract(along*.44+.27*p.z+.41*weather+.08*erosion+.018*grain)-.5);
        let crack=abs(fract(warp*.93+.29*weather+.052*erosion+.015*grain)-.5);
        let joint=(1.-smoothstep(.001,.016+.65*footprint,min(crack,split)))*smoothstep(.39,.60,seep)*detail;
        let water=cam.sun.w+6.5*smoothstep(35.5,38.,p.y)-.223*clamp(-p.y-62.,0.,10.)
                  -2.*saturate((-p.y-72.)/58.)-.6*saturate((-p.y-130.)/20.)
                  -8.*smoothstep(150.,152.5,-p.y);
        let wash=.11+.47*(seep-.5)+.14*(grain-.5);
        let wet=1.-smoothstep(-.045,.33+.56*seep,p.z-water-wash);
        let runoff=smoothstep(.53,.74,seep)*smoothstep(.32,.64,weather);
        let shelf=smoothstep(.14,.88,n.z);
        // Moist shelves and seepage lines support colonies above the wash.
        let tuft=stone(p*37.6+grain).r;
        let colony=stone(worn*1.4+.42*seep).r;
        let mat=weather+.145*shelf+.29*(seep-.5)+.16*(tuft-.5)+.23*(grain-.5)+.66*(colony-.5);
        let moss=smoothstep(.541,.71,mat)*(1.-wet)*smoothstep(-.28,.17,n.z);
        let fiber=(tuft-.5)+detail*.38*(grit-.5);
        let patina=stone(worn*3.6+.31*grain).r+.26*(coarse.r-.5);
        // Chalky lichen catches sky light on dry faces. Integrate the edge
        // across the pixel footprint rather than aliasing distant flecks.
        let bandpass=1.-smoothstep(.04,.18,footprint);
        let grit_filter=1.-smoothstep(.004,.016,grain_scale);
        let chip_filter=1.-smoothstep(.013,.043,grain_scale);
        let chips=chip_filter*(inclusions-.5);
        let fleck=patina+.29*(grain-.5)+.56*(tuft-.5)*bandpass+.15*(colony-.5)+.34*chips;
        let lichen=mix(.039,smoothstep(.762,.981,fleck),bandpass)*(1.-wet)*(1.-runoff);
        let tone=mix(vec3f(.88,.92,.98),vec3f(1.08,1.02,.94),smoothstep(.14,.86,band));
        let chalk=smoothstep(.37,.71,erosion);
        let bedding=.42*(layers-.5)+.32*(band-.5)+.15*(lamina-.5)*bandpass;
        base*=tone*(.56+.76*weather+bedding+.76*(grain-.5)*bandpass
            +grit_filter*.52*(grit-.5)-.55*joint);
        base=max(base,vec3f(.006));
        base=mix(base,vec3f(.194,.189,.164)*(.53+.88*tuft),lichen*.61);
        let cushion=mix(vec3f(.012,.019,.008),vec3f(.078,.101,.036),saturate(.41+1.85*fiber+.48*(shelf-.5)));
        base*=max(.14,1.+(.82+.83*chalk)*chips+.42*(tuft-.5)*bandpass);
        base+=vec3f(.101,.094,.085)*smoothstep(.71,.88,inclusions)*chip_filter*chalk;
        base=mix(base,cushion,moss*.95);
        base*=1.-.24*moss*(1.-moss)*4.;
        base*=(1.-.55*wet-.26*runoff)*(.54+.46*smoothstep(.13,.38,patina));
        rough=mix(.91-.45*wet-.18*runoff+.12*(grain-.5)+.15*chips,.97,moss);
        specular=mix(.23,.55,max(wet,runoff))*(1.-.82*moss);
        let plane=normalize(cross(px,py));
        n=normalize(n+.92*plane*sign(dot(plane,n)));
        // Project the mineral gradient onto the tangent plane.
        let g=(.72*(coarse.gba-.5)*bandpass+1.01*(small.gba-.5)*chip_filter)*(.72+.86*chalk);
        n=normalize(n-(g-n*dot(n,g))*(1.-.52*moss));
    } else if k==22u {
        // Split stone on the plinth and den. Keep the grain within each
        // masonry course, with finer fractures across the cleavage planes.
        let q=uv+p.z*.013;
        if i.surface.x>.85 && n.z<.7 {
            let row=floor(uv.y*4.);
            let course=vec2f(uv.x*1.22+hash(vec2f(row,3.)),uv.y*4.);
            let inset=(.5-abs(fract(course)-.5))/vec2f(1.22,4.);
            let seam=1.-smoothstep(.001,.009+footprint,min(inset.x,inset.y));
            base*=.91+.18*hash(floor(course))-.49*seam*min(1.,.012/max(.001,footprint));
        }
        let cloud=fbm(q*1.46);
        let cut=fbm(q*vec2f(5.,16.)+.68*cloud);
        let chip=noise(q*vec2f(39.,61.)+cut*3.);
        let vein=1.-smoothstep(.0,.045+footprint,abs(cut-.58));
        let fine=1.-smoothstep(.003,.026,footprint);
        let crystal=noise(q*165.);
        base*=.98+.43*(cloud-.5)+.47*(cut-.5)+.28*(chip-.5)*detail
            +.42*(crystal-.5)*fine+.11*vein;
        rough=clamp(rough+.19*(cut-.5)+.12*detail*(chip-.5),.32,.94);
        n=normalize(n+vec3f(cut-.5,cloud-.5,chip-.5)*(.14+.22*detail));
    } else if k==2u || k==6u || k==25u {
        let q=uv+p.z*.17;
        let cloud=fbm(q*1.7);
        let grit=noise(q*46.);
        let coarse=fbm(q*.28);
        let relief=vec3f(cloud-.5,coarse-.5,grit-.5)*select(1.,.1,k==2u && base.r>.3);
        let variation=.48+cloud*.58+coarse*.52+(grit-.5)*detail*.32;
        base*=mix(variation,1.,.68*step(.3,base.r)*step(abs(p.x+18.),12.));
        n=normalize(n+relief*select(.19,.37,k==6u));
        if k==25u {
            let dry=smoothstep(.25,.88,fbm(p.xy*.26)+.39*(noise(p.xy*2.6)-.5));
            base=mix(vec3f(.05,.081,.021),vec3f(.122,.11,.036),dry)*(.84+.32*grit);
        }
        if k==6u && i.surface.y>0. {
            let clump=fbm(p.xy*5.7+cloud);
            let litter=smoothstep(.48,.71,clump+.22*(grit-.5)+.32*(coarse-.5));
            let mulch=vec3f(.076,.044,.019)*(.43+.83*grit);
            base=mix(base,base*(.36+1.13*clump)+litter*(mulch-.65*base),i.surface.y);
            rough=.94;
            specular=1.-.82*i.surface.y;
        }
        if k==6u && n.z<.7 {
            base=mix(base,vec3f(.15,.147,.138)*(.36+cloud),1.-smoothstep(.25,.7,n.z));
        }
    } else if k==3u || k==10u || k==11u {
        let fine=noise(uv*32.);
        base*=.76+.42*noise(uv*4.)+detail*(fine-.5)*.42;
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
    var sun_visibility=0.;
    if cam.plane.z>0. {
        if k==12u || k==6u || k==22u {
            sun_visibility=sun_disk(p,n);
        } else {
            sun_visibility=visibility(p,n);
        }
    }
    if k==12u && sun_visibility>.01 && cam.plane.z>0. {
        let id=u32(p.y< -110.);
        sun_visibility*=water_light(p-cam.falls[id].xyz,id);
    }
    let sunlit=sun_visibility*smoothstep(-.015,.10,sun.z)*transmission(p);
    let direct=light_color()*sunlit*select(2.27,1.66,cam.plane.z>0. && (k==12u || k==6u || k==27u || k==11u))*daylight_gain();
    let nv=clamp(dot(n,v),.02,1.);
    let diffuse=max(dot(n,sun),0.);
    let wing=smoothstep(-36.,-32.,p.x)*(1.-smoothstep(-7.,-6.38,p.x))*smoothstep(-46.,-43.,p.y)*(1.-smoothstep(13.,17.,p.y))*(1.-smoothstep(4.,5.9,p.z));
    let up=n.z*.5+.5;
    var access=1.;
    var indirect=vec3f(0.);
    if cam.plane.z>0. && (wing<.1) {
        access=openness(p,n);
        // Broad, diffuse return from the opposite wall and the pool. Keep
        // occluded recesses dark as the available hemisphere closes.
        let pool=(1.-smoothstep(0.,6.,abs(p.z-cam.sun.w)))*(1.-up);
        let opposite=max(0.,-dot(n.xy,sun.xy));
        indirect=(vec3f(.14,.143,.132)*(.27+1.03*opposite)+vec3f(.043,.099,.118)*pool)
            *daylight()*smoothstep(.0,.45,access);
        access=1.-(1.-access)*.94;
    }
    let outside=(mix(vec3f(.16,.14,.105),vec3f(.58,.70,.85),up)*(.02+.61*daylight())*(.11+.89*access)+indirect)*daylight_gain();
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
    var result=base*(1.-metal)*(ambient+direct*(diffuse+leaf)) + specular*f*(env*mix(daylight_gain(),1.,wing)*(.28+.72*access)*(1.-.68*rough)+direct*min(d,8.)*diffuse*.32);
    if k!=27u && k!=25u && k!=12u && k!=3u && k!=6u && k!=10u && k!=11u {
        result+=lamps(p,n,v,rough,base*(1.-metal),f0,budget);
    }
    if p.z<cam.sun.w && p.x>=-6.44 && p.x<9. && abs(p.y+12.)<30. {
        result=mix(result,vec3f(.012,.062,.046)*(.08+daylight()),1.-exp((p.z-cam.sun.w)*.29));
    }
    result*=pow(grounding(p,n,k>=19u && k<=21u),select(1.,.69,cam.plane.z==0.));
    // The exterior is exposed for daylight, with electric fixtures several
    // stops below skylight. Ease the exposure transition through the glazing.
    result*=1.-.93*wing*smoothstep(-6.5,-3.5,cam.eye.x)*daylight();
    if k==11u {
        // Diffuse light falls off inside a spray. Sunlit needle tips
        // transmit some light even when the fan faces away from the sun.
        result*=mix(.62,1.,sunlit);
        result+=base*vec3f(.215,.224,.156)*daylight_gain()*sunlit*(.32+i.surface.y);
        result*=vec3f(.96,.98,1.06);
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
// Keep discards in the cutout passes so opaque stone, turf and equipment
// can reject hidden fragments before lighting.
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
@fragment fn fs_depth()->@location(0) vec4f { return vec4f(0.); }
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
// Four horizontal faces from the middle of the reach. Capture only the
// landscape so the facade doesn't reflect itself. Empty pixels see the sky.
@group(0) @binding(18) var banks:texture_2d<f32>;
const bank_eye=vec3f(0.,-18.,1.5);
fn bank_axis(face:u32)->vec2f {
    return array<vec2f,4>(vec2f(1,0),vec2f(0,1),vec2f(-1,0),vec2f(0,-1))[face];
}
@vertex fn vs_banks(v:Vertex)->Varying {
    var i=local(v,cam.view);
    let d=i.p-bank_eye;
    let f=bank_axis(u32(v.origin.w));
    let z=dot(d.xy,f);
    let x=dot(d.xy,vec2f(f.y,-f.x));
    i.clip=vec4f(x*.25+(v.origin.w-1.5)*.5*z,d.z,.1,z);
    i.model_xy=vec2f(v.origin.w,0.);
    return i;
}
@fragment fn fs_banks(i:Varying)->@location(0) vec4f {
    if floor(i.clip.x/512.)!=round(i.model_xy.x) { discard; }
    cutout(i);
    let n=normalize(i.n);
    let beam=visibility(i.p,n)*max(0.,dot(n,cam.sun.xyz));
    let c=i.albedo*(vec3f(.31,.37,.43)+light_color()*1.72*beam);
    return vec4f(c*daylight_gain()*daylight(),1.);
}
fn bank_light(p:vec3f,dir:vec3f)->vec3f {
    let ray=p+dir*34.-bank_eye;
    let face=select(select(3u,1u,ray.y>0.),select(2u,0u,ray.x>0.),abs(ray.x)>abs(ray.y));
    let f=bank_axis(face);
    let q=vec2f(dot(ray.xy,vec2f(f.y,-f.x)),-ray.z)/max(.01,dot(ray.xy,f));
    let uv=clamp(.5+.5*q,vec2f(.001),vec2f(.999));
    let land=textureSampleLevel(banks,linear_sampler,vec2f((f32(face)+uv.x)*.25,uv.y),0.);
    let env=sky(dir);
    return mix(land.rgb+env*(1.-land.a),env,smoothstep(.9,1.,abs(q.y)));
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
    if cam.plane.z>0. {
        let env=bank_light(i.p,reflect(dir,n));
        return vec4f(env*vec3f(.93,1.,.99),.077+.38*grazing);
    }
    let env=mix(vec3f(.033,.048,.051),sky(reflect(dir,n)),.16)*(.04+daylight());
    return vec4f(env,.045+.27*grazing);
}
@group(0) @binding(20) var density_map:texture_3d<f32>;
@group(0) @binding(21) var pool_waves:texture_2d<f32>;

// Integrate the simulated density in metres along a camera or reflection
// ray, stopping at the first opaque surface. Each fall occupies 72 slices.
fn cascade(bg:vec3f,eye:vec3f,ray:vec3f,far:f32,id:u32)->vec3f {
    let source=cam.falls[id].xyz;
    let size=vec3f(12.,7.,9.);
    let start=eye-source;
    let inv=1./select(ray,vec3f(.000001),abs(ray)<vec3f(.000001));
    let a=-start*inv;
    let b=(size-start)*inv;
    let lo=min(a,b);
    let hi=max(a,b);
    let first=max(0.,max(lo.x,max(lo.y,lo.z)));
    let end=min(far,min(hi.x,min(hi.y,hi.z)));
    if end<=first {return bg;}
    let step_m=clamp((end-first)/112.,.061,.16);
    var dist=first+.5*step_m;
    var front=0.;
    var spray_light=0.;
    var remaining=1.;
    var light=vec3f(0.);
    let head=cam.falls[id].w;
    // The apparent size of an aerated clump changes with the lens.
    let metre_per_pixel=2.*length(cam.inv[0].xyz)*first/cam.size.x;
    let fine=1.-smoothstep(.018,.043,metre_per_pixel);
    let breakup=1.-smoothstep(.043,.091,metre_per_pixel);
    for(var j=0;j<113;j++){
        if dist>=end || remaining<.015 {break;}
        let p=start+ray*dist;
        let uvw=vec3f(p.xy/size.xy,(clamp(p.z,.063,8.937)+9.*f32(id))/18.);
        let cell=textureSampleLevel(density_map,linear_sampler,uvw,0.);
        if cell.g+cell.b+cell.a<.48 {break;}
        if cell.r>.008 {
            // Advect unresolved air pockets with the accelerating flow.
            // Positive vertical momentum is spray rebounding from the pool.
            let vel=(cell.gba-.5)*32.;
            let age=sqrt(max(0.,2.*(head+.12-p.z)/9.81));
            let phase=cam.eye.w-age;
            let churn=noise(vec2f(p.x*3.3+p.y,phase*5.));
            let filament=noise(vec2f(p.x*14.+p.y*1.7,phase*18.)+2.1*churn);
            let spray=smoothstep(-2.,1.,vel.z)*(1.-smoothstep(1.,2.4,p.z));
            // Acceleration draws air into the sheet as it rolls off the sill.
            let air=smoothstep(.01,.55,age)*smoothstep(.28,3.6,-vel.z);
            let white=max(air,spray);
            // Integrate the parcel path over a short shutter interval. This
            // preserves gaps between jets without freezing voxel-sized beads.
            let offset=vel*vec3f(.010/12.,.010/7.,.010/18.);
            let before=textureSampleLevel(density_map,linear_sampler,uvw-offset,0.).r;
            let after=textureSampleLevel(density_map,linear_sampler,uvw+offset,0.).r;
            let far0=textureSampleLevel(density_map,linear_sampler,uvw-2.*offset,0.).r;
            let far1=textureSampleLevel(density_map,linear_sampler,uvw+2.*offset,0.).r;
            let mass=.30*cell.r+.22*(before+after)+.13*(far0+far1);
            let density=mass*(.40+.92*filament);
            let falloff=smoothstep(.0,.8,p.z);
            let edge=smoothstep(.001,.065,density+.10*spray);
            let extinction=1.-exp(-density*edge*step_m*(1.75+(1.-falloff)*18.+17.*white));
            let scatter=mix(vec3f(.05,.112,.121),vec3f(.78,.825,.838),
                saturate(.15+.71*white+.28*(filament-.5)));
            let up=textureSampleLevel(density_map,linear_sampler,uvw+vec3f(0.,0.,.011),0.).r;
            let rim=1.-.27*mass-.25*up+.45*(churn-.5);
            light+=remaining*extinction*scatter*rim;
            front+=dist*remaining*extinction;
            spray_light+=white*remaining*extinction;
            remaining*=1.-extinction;
        }
        dist+=step_m;
    }
    // Resolve subcell bubbles once at the optical centre of the ray.
    // Gravity advects the breaking surface. Fine drops fade with footprint.
    let opacity=1.-remaining;
    if opacity<.002 {return bg;}
    let p=start+ray*(front/opacity);
    let drop=head+.16-p.z;
    let age=mix((6.17-p.y)/3.1,sqrt(max(.0,2.*drop/9.81)),smoothstep(.03,.46,drop));
    let advected=vec2f(p.x,(cam.eye.w-age)*8.);
    let foam=noise(advected*vec2f(16.,13.)+p.y*6.);
    let bead=noise(advected*vec2f(56.,58.)+vec2f(13.,-19.)*p.y+foam);
    let air=saturate(.23+.82*spray_light/opacity);
    let variation=(.53*breakup*(foam-.5)+.91*fine*(bead-.5))*air;
    let cover=saturate(opacity+1.42*variation*opacity*remaining);
    let position=source+p;
    let up=vec3f(0.,0.,1.);
    let sky_access=openness(position,up);
    let beam=transmission(position)*sun_disk(position,up)*water_light(p,id);
    let lighting=.02+daylight()*(.68+1.31*sky_access+.86*beam);
    let radiance=lighting*light/opacity*max(.12,1.+1.03*variation);
    return mix(bg,radiance,cover);
}

fn pool_uv(p:vec2f,id:u32)->vec2f {
    let local_point=p-cam.falls[id].xy;
    let uv=clamp((local_point+vec2f(2.,10.))/16.,vec2f(.012),vec2f(.988));
    return vec2f(uv.x,(uv.y+f32(id))*.5);
}
@vertex fn vs_river(v:Vertex)->Varying {
    var i=local(v,cam.view);
    let id=u32(i.p.y< -110.);
    let uv=pool_uv(i.p.xy,id);
    let height=textureSampleLevel(pool_waves,linear_sampler,uv,0.).x;
    let pool=1.-smoothstep(.1,.5,abs(i.p.z-cam.falls[id].z));
    let q=i.p.y+.38*cam.eye.w;
    i.p.z+=.012*sin(1.83*q+.83*i.p.x)+.009*sin(2.21*i.p.x-q)+pool*height;
    i.clip=cam.view*vec4f(i.p,1.);
    return i;
}
@fragment fn fs_water(i:Varying)->@location(0) vec4f{
    let p=i.p;
    let v=normalize(cam.eye.xyz-p);
    let t=cam.eye.w;
    let lower=p.y< -110.;
    let footprint=min(1.,max(length(dpdx(p.xy)),length(dpdy(p.xy))));
    // The same surface grid drives displacement, aeration and wave slopes.
    let id=u32(lower);
    let pool=cam.falls[id].xyz+vec3f(6.,2.6,0.);
    let waves_uv=pool_uv(p.xy,id);
    let base=1.-smoothstep(.25,.75,abs(p.z-pool.z));
    let wave=textureSampleLevel(pool_waves,linear_sampler,waves_uv,0.)*base;
    let grad=vec2f(textureSampleLevel(pool_waves,linear_sampler,waves_uv,0.,vec2i(1,0)).x-
        textureSampleLevel(pool_waves,linear_sampler,waves_uv,0.,vec2i(-1,0)).x,
        textureSampleLevel(pool_waves,linear_sampler,waves_uv,0.,vec2i(0,1)).x-
        textureSampleLevel(pool_waves,linear_sampler,waves_uv,0.,vec2i(0,-1)).x)*4.*base;
    let down=pool.y-p.y;
    let across=p.x-pool.x-clamp(down,0.,16.)*select(.16,-.18,lower);
    let plume=saturate(wave.w*1.5+.42*wave.z);
    let near_pool=base*(1.-smoothstep(5.,17.,abs(down)));
    let rapid=smoothstep(61.,66.,-p.y)*(1.-smoothstep(70.,79.,-p.y));
    let channel=smoothstep(.22,.74,noise(p.xy*vec2f(.72,.31)));
    let fast=max(rapid*(.21+.79*channel),plume);

    // Separate advected layers keep shear bounded even on long walks. The pool
    // drifts south slowly while entrained bubbles and ripples pass over it.
    let q=vec2f(p.x,p.y+.38*t);
    let stream=vec2f(across,p.y+1.56*t);
    let a=fbm(q*vec2f(1.4,2.8)+vec2f(.22*t,0));
    let b=fbm(q*vec2f(4.,7.)-vec2f(.6*t,t));
    let eddy=fbm(stream*vec2f(1.3,.65)+vec2f(a,b)*1.1);
    let curl=fbm(q*vec2f(1.3,2.8)+vec2f(.5*b,a+eddy*fast));
    let detail=1.-smoothstep(.045,.30,footprint);
    let ripple=sin(19.*q.y+9.*a+3.*sin(q.x*.8+t*.64))*detail;
    // Match the length of wavelets across and along the current. The finer
    // train travels obliquely, breaking up long bands of reflected sky.
    let capillary=detail*(noise(q*vec2f(12.,18.)+vec2f(t*2.,a*4.))-.5);
    let slopes=vec2f((a-.5)*.47+.29*(mix(b,eddy,fast)-.5)+.17*capillary,
                     (curl-.5)*.54+.33*(b-.5)+.062*ripple+.33*capillary);
    // Short, oblique capillary waves are unresolved along grazing rays.
    // Keep their cross-stream variation until the near pixel footprint grows.
    let dx=length(dpdx(p.xy));
    let short=1.-smoothstep(.018,.064,dx);
    let fine_slope=vec2f(noise(vec2f(q.x*27.+a,q.y*8.-t*.62)),
                          noise(vec2f(q.x*31.-.43*t,q.y*12.+b)))-.5;
    // Short waves break up the return current around impact sites.
    let n=normalize(vec3f(slopes*(.66+.46*fast+.27*near_pool)*(.56+.44*detail)
        +fine_slope*short*(.15+.18*fast+.14*near_pool)-grad*(1.+near_pool),1.));
    let dir=reflect(-v,n);
    let fresnel=.023+.958*pow(1.-saturate(dot(v,n)),5.);
    // Project a point along the reflected ray into the planar capture.
    // Near a bank, reflected features move less than the distant canopy.
    let reach=min(60.,max(1.,9.-sign(dir.x)*p.x)/max(.06,abs(dir.x)));
    let hit=cam.mirror*vec4f(p+dir*reach,1.);
    let uv=hit.xy/max(.01,hit.w)*vec2f(.5,-.5)+.5;
    let border=1.-smoothstep(.485,.51,max(abs(uv.x-.5),abs(uv.y-.5)));
    let s=textureSampleLevel(reflection,linear_sampler,uv,0.);
    let sky_light=sky(dir);
    let coverage=border*(1.-smoothstep(.2,3.,abs(p.z-cam.sun.w)))*(1.-smoothstep(36.,65.,cam.eye.z));
    // A ray that hits the back of another ripple sees the pool, not
    // unoccluded sky. Blend over the unresolved distribution of slopes.
    let horizon=smoothstep(-.085,.084,dir.z);
    let sky_return=mix(vec3f(.076,.099,.083)*daylight(),sky_light,horizon);
    let reflected=cascade(mix(sky_return,s.rgb+sky_return*(1.-s.a),coverage),p,dir,100.,id);
    let sunlit=sun_disk(p,vec3f(0,0,1))*daylight()*transmission(p);
    let sparkle=pow(saturate(dot(dir,cam.sun.xyz)),520.)*sunlit;
    let access=openness(p,vec3f(0,0,1));
    let body=i.albedo*vec3f(1.48,.304,.209)*(.31+.38*sunlit+.39*a)*(.09+daylight());
    let streak=fbm(stream*vec2f(3.7,1.22)+vec2f(eddy*2.3,a*.85));
    // Turbulence produced at impact outlasts the entrained bubbles.
    let lace=noise(stream*vec2f(14.,11.)+vec2f(b,streak)*3.);
    let fizz=noise(stream*vec2f(49.,42.)+b*3.);
    let folds=.5*(streak+eddy)+.42*(lace-.5)+.46*detail*(fizz-.5);
    let concentration=saturate(wave.z+1.25*wave.z*(1.-wave.z)*(folds-.5));
    let trail=concentration*(.29+.92*folds);
    let cap=rapid*smoothstep(.35,.72,mix(eddy,streak,.58))*(.38+.54*b);
    let foam=saturate(cap+trail+wave.w*(.13+.31*folds));
    let swell=vec3f(.079,.119,.084)*(.16+.74*curl*curl)*(.19+.81*fast)*daylight();
    let clear=mix((body+swell)*daylight_gain()*(.37+.81*access),reflected,.95*fresnel)
        +light_color()*sparkle*4.;
    let bubbles=vec3f(.75,.84,.82)*daylight_gain()*daylight()*(.17+.46*access+.31*sunlit);
    let c=mix(clear,bubbles*(.92+detail*.78*(fizz-.5)),foam);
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
fn spray(col:vec3f,ray:vec3f,pool:vec3f)->vec3f {
    // Clip an ellipsoidal plume to the visible ray segment so the banks
    // and bridge can hide it. Drift and thinning are in world metres.
    let scale=vec3f(6.4,4.7,2.25);
    let center=pool+vec3f(.25,-.83,.44);
    let origin=(cam.eye.xyz-center)/scale;
    let dir=ray/scale;
    let a=max(dot(dir,dir),1.e-7);
    let mid=-dot(dir,origin)/a;
    let off=origin+dir*mid;
    let d2=dot(off,off);
    if d2>=1. {return col;}
    let half_span=sqrt((1.-d2)/a);
    let lo=max(0.,mid-half_span);
    let hi=min(1.,mid+half_span);
    if hi<=lo {return col;}
    let p=cam.eye.xyz+ray*((hi+lo)*.5)-pool;
    let t=cam.eye.w;
    let billow=fbm(vec2f(p.x+.38*p.y-.42*t,p.z-.53*p.y-.74*t)*1.6);
    let volume_z=select(0.,9.,pool.y< -110.);
    let impact=textureSampleLevel(density_map,linear_sampler,
        vec3f(clamp((p.x+6.)/12.,.01,.99),.37,(volume_z+.35)/18.),0.).x;
    let density=pow(1.-d2,1.65)*(.013+.074*billow+.12*impact);
    let opacity=1.-exp(-density*(hi-lo)*length(ray));
    let tint=vec3f(.36,.43,.52)*daylight()*(.67+.49*billow);
    return mix(col,tint,opacity);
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
    let clip=vec4f(uv*vec2f(2,-2)+vec2f(-1,1),textureLoad(depth,px,0),1.);
    let world=cam.inv*clip;
    var flow_change=0.;
    if cam.plane.z>0. {
        let delta=world.xyz-world.w*cam.eye.xyz;
        let ray=normalize(delta);
        let far=z*length(delta);
        for(var i=0u;i<2u;i++){
            let behind=col;
            col=cascade(col,cam.eye.xyz,ray,far,i);
            flow_change=max(flow_change,smoothstep(.015,.14,length(col-behind)));
            col=spray(col,ray*far,cam.falls[i].xyz+vec3f(6.,2.6,0.));
        }
    }
    let lens=uv-.5;
    let exposure=cam.size.z*(1.-.38*dot(lens,lens));
    var result=film(col*exposure);
    let prev=cam.reprojection*clip;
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
        result=mix(result,clamp(old.rgb,lo-.018,hi+.018),weight*(1.-.74*flow_change));
    }
    return Resolve(vec4f(result,1.),vec4f(result,z));
}
