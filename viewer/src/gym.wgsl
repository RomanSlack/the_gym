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
    conditions: vec4f, // cloudy night, lane zero scan time (negative disables), reserved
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
    @location(5) @interpolate(flat) crown_fade: f32,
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
fn forest_phase(xy:vec2f,t:f32)->f32 {
    return dot(xy,vec2f(.33,.2))-t*1.6;
}
// Cached depth must be independent of the camera that populated it.
// Project the resting pose for sun, sky and reflected bank geometry.
fn local(v:Vertex, view:mat4x4f,cached:bool)->Varying{
    let mat=mat3x3f(v.x.xyz,v.y.xyz,v.z.xyz);
    var p=mat*v.p+v.origin.xyz;
    let k=u32(v.surface.z+.5);
    var pivot=mat2x2f(1.,0.,0.,1.);
    var tint=v.albedo;
    if cam.conditions.y>=0. && abs(v.origin.x-12.)<.001 && abs(v.origin.y+.94)<.001 && v.p.x< -1.30 {
        let age=cam.eye.w-cam.conditions.y;
        let opened=smoothstep(.095,.87,age)*(1.-smoothstep(3.65,4.49,age));
        if k==7u {
            // Lane zero is modelled open. Swing both leaves back around
            // the hinge, retaining the 16 mm meeting clearance.
            let side=sign(p.y-.865);
            let pin=vec2f(11.98,.865+side*.488);
            let theta=side*1.57079633*(1.-opened);
            let c=cos(theta);
            let s=sin(theta);
            pivot=mat2x2f(c,s,-s,c);
            p=vec3f(pin+pivot*(p.xy-pin),p.z);
        }
        if k==8u && (v.albedo.g>v.albedo.r || v.p.y>.54) {
            let read=smoothstep(-.02,.045,age)*(1.-smoothstep(3.6,4.4,age));
            tint=mix(vec3f(.34,.31,.26),vec3f(.04,.86,.32),read);
        }
    }
    if k==23u || k==24u || k==26u || k==48u {
        let h=max(0.,v.p.z);
        let pixel=select(v.x.w,.042,cached);
        if k==23u && v.surface.x<.5 {
            // A blade represents its neighbours once they become subpixel.
            // Widen across the tuft, never along it. Preserve tip and root.
            p+=mat*vec3f(v.surface.xy,0.)*(3.2*smoothstep(.004,.014,pixel)+4.7*smoothstep(.014,.053,pixel));
        }
        if !cached {
            let t=cam.eye.w;
            let gust=sin(p.x*.83+p.y*.51-t*2.)+.54*sin(p.y*2.9+p.x*1.7-t*3.4);
            p+=vec3f(.12+.26*gust,.10*gust,0.)*h*h;
            if k==23u {
                p.z-=h*v.z.z*smoothstep(.125,.255,pixel);
            } else if k==48u {
                p.z-=h*v.z.z*smoothstep(.065,.135,pixel);
            } else if k==26u {
                p.z-=h*v.z.z*smoothstep(25.,37.,distance(cam.eye.xyz,v.origin.xyz));
            } else {
                p.z-=h*v.z.z*smoothstep(.005,.012,pixel);
            }
        }
    }
    if !cached && (k==11u || k==27u) {
        // A clamped stem bends in the wind plane. Keep the same root,
        // curvature and phase in all views, including reflected geometry.
        let axis=normalize(v.z.xyz);
        let wind=vec3f(1.,.33,0.);
        let dir=normalize(wind-axis*dot(axis,wind));
        let h=max(0.,v.p.z*length(v.z.xyz)-2.);
        let phase=forest_phase(v.origin.xy,cam.eye.w);
        let gust=sin(phase)+.29*sin(1.91*phase);
        let curve=.00036*gust;
        let bend=curve*h*h;
        p+=dir*bend;
        // Once centimetres resolve, rotate each cross-section onto
        // the tangent and allow outer twigs to flex relative to it.
        let eye=cam.eye.xyz-v.origin.xyz;
        let range=length(eye-axis*max(0.,dot(eye,axis)));
        let metres=2.*length(cam.inv[0].xyz)*range/cam.size.x;
        let near=1.-smoothstep(.009,.042,metres);
        if near>0. {
            let radial=mat*vec3f(v.p.xy,0.);
            let slope=2.*curve*h;
            let reach=clamp(select(-v.surface.x,length(v.p.xy)-.18,k==11u),0.,3.);
            let flutter=.009*reach*sin(phase*2.6+p.z*1.4+p.y);
            p+=near*(dir*flutter-axis*(slope*(dot(radial,dir)+bend/3.)-.58*flutter));
        }
    }
    if !cached && (k==38u || k==39u) {
        p=mix(p,v.origin.xyz,smoothstep(19.,32.,distance(cam.eye.xyz,v.origin.xyz)));
    }
    if !cached && (k==3u || k==10u || k==29u) {
        let t=cam.eye.w;
        let wind=sin(p.x*.33+p.y*.2-t*1.6)+.46*sin(p.y*.86+p.z*2.-t*3.5);
        let birch=v.x.w>.5;
        let height=max(0.,v.p.z);
        let sway=select(height*select(.007,.16,k==10u),.0015*height*height,birch);
        p.x+=wind*min(.128,sway);
        if k==29u {
            let twist=sin(6.1*t+dot(p,vec3f(2.3,3.1,1.6)));
            // Roll the free margins in opposite directions. Both terms
            // vanish at the petiole, regardless of distance and instance size.
            let roll=sin(t*8.1+dot(p,vec3f(6.3,5.4,2.1)));
            let displacement=v.surface.y*(.0026*twist+.004*wind)+v.surface.x*.0019*roll;
            p.z+=displacement*length(v.z.xyz);
        }
        if !birch && cam.plane.z>0. {
            p=mix(p,v.origin.xyz,smoothstep(44.,55.,distance(cam.eye.xyz,v.origin.xyz)));
        }
    }
    let n=normalize(mat*(v.n/vec3f(dot(v.x.xyz,v.x.xyz),dot(v.y.xyz,v.y.xyz),dot(v.z.xyz,v.z.xyz))));
    // Bark derives roughness from each plate. Reuse its roughness slot
    // for the undeformed elevation so flakes stay attached during wind.
    var surface=v.surface;
    if k==27u {surface.x=(mat*v.p).z+v.origin.z;}
    var coordinates=v.p.xy+select(vec2f(0.),v.origin.xy,k==29u || k==3u || k==11u);
    if k==12u && surface.x<0. {
        coordinates=vec2f(surface.y,0.);
        surface.y=0.;
    }
    return Varying(view*vec4f(p,1),p,vec3f(pivot*n.xy,n.z),tint,surface,coordinates,v.y.w);
}
// Project each storey from below. Reversed depth gives the closest support to the floor.
@group(0) @binding(9) var contacts: texture_2d<f32>;
@group(0) @binding(15) var support: texture_depth_2d;
fn storey(z:f32)->u32 {return u32(z< -2.)+u32(z< -7.);}
fn elevation(level:u32)->f32 {return array<f32,3>(0.,-4.91,-9.77)[level];}
fn contact_uv(p:vec2f,level:u32)->vec2f {
    // East floors have their own elevations and independent support maps.
    let offset=select(vec2f(35.+32.*f32(level),44.),select(vec2f(120.,27.),vec2f(152.,6.),level==5u),level>=4u);
    return (p+select(offset,vec2f(205.,32.),level==6u))/vec2f(224.,64.);
}
fn bridge_height(p:vec2f)->f32 {
    let z=.12*saturate((p.x+6.45)/18.45);
    return z-select(.015,0.,p.y>=-9.5 && p.y<=6.8);
}
// Signed distances inside the north and south deck edges.
fn deck_ends(y:f32)->vec2f {
    return vec2f(11.3-y,y+12.5);
}
fn deck_cover(p:vec3f)->f32 {
    let ends=deck_ends(p.y);
    return smoothstep(-3.,6.,min(ends.x,ends.y))*(1.-smoothstep(-2.,0.,p.z))
        *(1.-smoothstep(9.,13.,abs(p.x-2.775)));
}
// The two walk-on glazing rows sit midway between the outer girder
// pairs. At river level their individual cones overlap along the span.
fn panel_spill(p:vec3f,n:vec3f)->vec3f {
    let h=max(.1,-p.z);
    let dx=clamp(p.x-2.775,-6.4,6.4)+2.775-p.x;
    let dy=vec2f(4.083,-6.783)-p.y;
    let r2=h*h+dx*dx+dy*dy;
    let facing=saturate((n.z*h+n.x*dx+n.y*dy)*inverseSqrt(r2));
    let energy=dot(facing*h/(r2*sqrt(r2)),exp(-2.*(r2-h*h)/(h*h)));
    return vec3f(.39,.34,.265)*twilight()*energy*smoothstep(1.,4.,h);
}
fn on_bridge(p:vec2f)->bool {
    return p.x>=-6.45 && p.x<=12.25 && p.y>=-13. && p.y<=11.5;
}
@vertex fn vs_contact(v:Vertex)->@builtin(position) vec4f{
    let p=mat4x4f(v.x,v.y,v.z,v.origin)*vec4f(v.p,1.);
    // The Fossen slate base is a receiver. Its large bottom face
    // otherwise occupies the near depth across the entire shower floor.
    if v.surface.z==59. {
        return vec4f(0.,0.,-1.,1.);
    }
    let level=storey(v.origin.z);
    let east=v.origin.x>8.;
    let lower=v.origin.z< -2.;
    let east_floor=select(.12,select(-6.01,-6.15,v.origin.y>33.3),lower);
    let bridge=on_bridge(v.origin.xy) && !lower;
    let layer=select(select(level,3u,v.origin.w>1.5),select(4u,5u,lower),east);
    let uv=contact_uv(p.xy,select(layer,6u,bridge));
    let floor_z=select(select(elevation(level),east_floor,east),bridge_height(p.xy),bridge);
    return vec4f(uv*vec2f(2.,-2.)+vec2f(-1.,1.),.99-(p.z-floor_z)*.32,1.);
}
fn grounding(p:vec3f,n:vec3f,deck:bool)->f32 {
    let level=storey(p.z);
    if on_bridge(p.xy) && abs(p.z-bridge_height(p.xy))<.025 && n.z>.88 {
        return textureSampleLevel(contacts,linear_sampler,contact_uv(p.xy,6u),0.).r;
    }
    if p.x>9. && p.x<39. && p.y>16. && p.y<54. && abs(p.z-select(-6.01,-6.15,p.y>33.3))<.055 && n.z>.88 {
        return textureSampleLevel(contacts,linear_sampler,contact_uv(p.xy,5u),0.).r;
    }
    if p.x>9. && p.x<39. && p.y> -26. && p.y<36. && abs(p.z-.12)<.034 && n.z>.88 {
        return textureSampleLevel(contacts,linear_sampler,contact_uv(p.xy,4u),0.).r;
    }
    let height=abs(p.z-elevation(level));
    if height>select(.035,.075,deck) || n.z<.88 || p.x< -34. || p.x> -4. || p.y< -43. || p.y>19. {return 1.;}
    let uv=contact_uv(p.xy,select(level,3u,deck));
    return textureSampleLevel(contacts,linear_sampler,uv,0.).r;
}
// Filter the cached support heights once per layout instead of once per view.
@fragment fn fs_occlusion(@builtin(position) px:vec4f)->@location(0) f32 {
    let deck=px.x>=3072. && px.x<4096.;
    let height=select(0.,.044,deck);
    var occlusion=0.;
    for(var j=0;j<144;j++){
        let u=(f32(j)+.5)/144.;
        let angle=f32(j)*2.399963;
        let r=.004+.78*u*u;
        let tap=vec2i(px.xy+vec2f(cos(angle),sin(angle))*32.*r);
        if tap.x/1024!=i32(px.x)/1024 {continue;}
        let z=textureLoad(support,tap,0);
        let h=max(0.,(.99-z)/.32-height);
        occlusion+=exp(-h/(.055+1.2*r))*smoothstep(.05,.32,z);
    }
    // Give the foot itself a narrow core even if it spans just one texel.
    var core=0.;
    for(var y=-1;y<=1;y++){
        for(var x=-1;x<=1;x++){
            let foot=textureLoad(support,vec2i(px.xy)+vec2i(x,y),0);
            core+=smoothstep(.945,.987,foot+.32*height)/(1.+f32(x*x+y*y));
        }
    }
    return exp(-occlusion*(2.52/144.)-.48*min(2.,core));
}
fn hall_clip(q:vec2f)->vec2f {
    let center=(cam.light*vec4f(21.,4.,2.5,1.)).xy;
    return (q-center)*(93./18.);
}
// Equal solid angles over the sky. Orthographic depth increases toward the sky.
fn bath_basis(j:f32)->mat3x3f {
    let z=(j+.5)/16.;
    let a=j*2.399963;
    let x=vec3f(cos(a),sin(a),0.);
    let d=vec3f(-x.y,x.x,0.)*sqrt(1.-z*z)+vec3f(0.,0.,z);
    return mat3x3f(x,cross(d,x),d);
}
fn bath_uv(j:f32)->vec2f {
    return vec2f(6144.,4096.)+512.*(vec2f(j%4.,floor(j*.25))+.5);
}
@vertex fn vs_sun(v:Vertex)->Varying{
    var i=local(v,cam.light,true);
    let tile_id=v.origin.w;
    if tile_id>5.5 {
        let j=tile_id-6.;
        let q=(i.p-vec3f(-20.,96.,1.))*bath_basis(j);
        let pixel=bath_uv(j)+q.xy*vec2f(32.,-32.);
        i.clip=vec4f(pixel*vec2f(1./4096.,-1./3072.)+vec2f(-1.,1.),.5+q.z/48.,1.);
    } else if tile_id>4.5 {
        let q=(cam.light*vec4f(i.p-vec3f(-23.,96.,1.),0.)).xyz;
        i.clip=vec4f(q.x*93./96.+.25,q.y*93./72.-2./3.,.5+q.z,1.);
    } else if tile_id>2.5 {
        // Remove the local shadow crop so flying east never moves the forest.
        let origin=(cam.light*vec4f(0.,-12.,-3.,1.)).xyz;
        let radius=select(300.,1200.,tile_id>3.5);
        let q=(i.clip.xyz-origin)*vec3f(93.,93.,175.)/radius;
        i.clip=vec4f(q.x*.25-.75+.5*(tile_id-3.),q.y/3.-2./3.,.5+.5*q.z,1.);
    } else {
        let hall=tile_id>1.5;
        let q=select(i.clip.xy,hall_clip(i.clip.xy),hall);
        i.clip=vec4f(q.x*.5+select(-.5,.5,hall),(2.*q.y+1.)/3.,i.clip.z,1.);
    }
    i.model_xy.x=tile_id;
    return i;
}
@fragment fn fs_sun(i:Varying){
    var tile_id=select(1.+floor(i.clip.x/4096.),3.+floor(i.clip.x/2048.),i.clip.y>=4096.);
    if tile_id==6. {
        let cell=floor((i.clip.xy-vec2f(6144.,4096.))/512.);
        tile_id+=cell.x+4.*cell.y;
    }
    if abs(tile_id-i.model_xy.x)>.5 {discard;}
    var caster=i;
    if tile_id<2.5 {
        let origin=(cam.light*vec4f(0.,-12.,-3.,1.)).xy;
        caster.clip=i.clip-vec4f(round(origin*vec2f(2048.,-2048.)),0.,0.);
    }
    cutout(caster);
}

@group(0) @binding(12) var fixture_map:texture_depth_2d;
fn tiles()->u32 {return select(16u,8u,cam.plane.z==0.);}
fn atlas_tiles()->vec2f {return select(vec2f(16.,19.),vec2f(8.),cam.plane.z==0.);}
fn tile(id:u32)->vec2f {return vec2f(f32(id%tiles()),f32(id/tiles()))+.5;}
@vertex fn vs_fixture(v:Vertex)->Varying{
    var i=local(v,cam.light,true);
    let id=u32(v.origin.w);
    let delta=i.p-fixtures[id].center.xyz;
    let w=-delta.z;
    i.clip=vec4f(((tile(id)*w+delta.xy/3.)*(2./atlas_tiles())-w)*vec2f(1.,-1.),.08,w);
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
    let uv=(tile(id)+delta.xy/(3.*w))/atlas_tiles();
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
@vertex fn vs_mirror(v:Vertex)->Varying{return local(v,cam.mirror,false);}
@vertex fn vs_scene(v:Vertex)->Varying{return local(v,cam.view,false);}
fn twilight()->f32 {
    return select(0.,1.-smoothstep(-.07,.12,cam.sun.z),cam.plane.z>0.);
}
fn overcast_night()->f32{return cam.conditions.x*twilight();}
fn daylight()->f32{return smoothstep(-.10,.25,cam.sun.z)*(1.-.44*overcast_night());}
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
    return vec4f(warp,wisps,fray,smoothstep(.296,.539,cloud)*smoothstep(.016,.14,z));
}
@fragment fn fs_clouds(@builtin(position) frag:vec4f)->@location(0) f32 {
    let xy=weather_center+(frag.xy-64.)*3.;
    let q=cloud_uv(vec3f(xy,0.),cam.sun.xyz);
    return 1.-.939*cloud_layer(q,cam.sun.z).w;
}
fn transmission(p:vec3f)->f32 {
    let uv=.5+(p.xy-p.z*slope(cam.sun.xyz)-weather_center)/384.;
    return textureSampleLevel(clouds,linear_sampler,uv,0.).r;
}
// Low stratus drifts faster across the view than the high cloud behind it.
// Integrate optical depth from the shadowed base toward the brighter top.
fn night_clouds(d:vec3f,upper:vec3f)->vec3f {
    let slope=d.xy/sqrt(d.z*d.z+.016);
    var trans=1.;
    var scattered=vec3f(0.);
    for(var j=0;j<8;j++){
        let h=(f32(j)+.5)/8.;
        let xy=cam.eye.xy+(410.+h*118.-cam.eye.z)*slope;
        let wind=cam.eye.w*vec2f(9.+3.*h,2.5-2.*h);
        let q=(xy-wind)/480.;
        let mass=noise(q+vec2f(.14*h,-.21*h));
        let fray=fbm(q*3.2+vec2f(h*.39,mass*1.6+cam.eye.w*.012));
        let density=smoothstep(.32,.71,.68*mass+.32*fray+.16*(h-.5));
        let shadow=noise(q+vec2f(.19,.06));
        let edge=mix(vec3f(.045,.063,.086),vec3f(.33,.39,.47),h)
            *(.45+.82*(1.-shadow)+.48*(fray-.5));
        let opacity=1.-exp(-density*.31/max(.33,d.z));
        scattered+=trans*opacity*edge;
        trans*=1.-opacity;
    }
    let haze=1.-smoothstep(.0,.19,d.z);
    return mix(scattered+trans*upper,vec3f(.225,.261,.304),haze*.76);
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
    let cover=smoothstep(0.54,1.,layer.w);
    // A cooler cloud base beneath a bright, sunward scattering rim.
    let above=fbm(q*2.7+cam.sun.xy*.19+warp*.5);
    let lighting=fbm(q*1.1+cam.sun.xy*.26+wisps*.25)+.42*(fray-.5)+.5*(.5-above);
    let cotton=mix(vec3f(.48,.58,0.80978),vec3f(1.52873,1.41,1.59),smoothstep(.35,.67,lighting+.21*(wisps-.5)));
    let dusk=mix(vec3f(.066,.142,.32),vec3f(.59,.71,.88)+vec3f(.76,.23,.045)*pow(a,6.),horizon);
    let clouds=dusk*(.34+.44*lighting)+vec3f(.046,.056,.08);
    var night=mix(dusk,clouds,cover);
    if overcast_night()>0. && d.z>0. {
        let upper=vec3f(.43,.53,.65)*(.56+.64*lighting);
        night=mix(night,night_clouds(d,upper),overcast_night());
    }
    night*=.003+daylight();
    let day=(.012+daylight())*(mix(clear*vec3f(.83,.93,1.23),cotton,cover)+beam*(1.-.939*cover));
    return mix(day,night,twilight());
}
@group(0) @binding(16) var horizon:texture_depth_2d;
@group(0) @binding(17) var skylight:texture_2d<f32>;

fn sky_tile(id:u32)->vec2f {
    return vec2f(f32(id%4u),f32(id/4u));
}
@vertex fn vs_horizon(v:Vertex)->Varying {
    let id=u32(v.origin.w);
    let east=f32(id/16u);
    let m=cam.hemisphere[id%16u];
    var i=local(v,m,true);
    i.clip-=m*vec4f(77.,35.,0.,0.)*east;
    let tile=sky_tile(id%16u)+vec2f(4.*east,0.);
    i.clip=vec4f(i.clip.xy*vec2f(.125,.25)+(tile-vec2f(3.5,1.5))*vec2f(.25,-.5),i.clip.z,1.);
    i.model_xy=tile;
    return i;
}
@fragment fn fs_horizon(i:Varying) {
    if any(floor(i.clip.xy/768.)!=round(i.model_xy)) {discard;}
    cutout(i);
}

// Store the first directional moment and visible fraction of the sky in
// 64 horizontal slices. Each voxel spans 37.5 cm in all three directions.
const garden_origin=vec3f(4.,9.,-10.);
const sky_origin=vec3f(-24.,-95.,-16.);
@fragment fn fs_skylight(@builtin(position) px:vec4f)->@location(0) vec4f {
    // The east half runs lengthwise along the road. Transform to
    // the same centred light space used for its 16 depth maps.
    let east=px.x>=1024.;
    let at=px.xy-vec2f(1024.*f32(east),0.);
    let tile=floor(at/vec2f(128,384));
    let q=.375*vec3f(at-tile*vec2f(128,384),tile.x+8.*tile.y+.5);
    var p=select(sky_origin+q,vec3f(5.,-12.,-4.)+q.yxz-vec3f(77.,35.,0.),east);
    // The compact third volume extends below the east road grid, through
    // the sunken play garden. Share the east hemisphere depth maps.
    if px.x>=2048. {
        if px.y>=2048. {return vec4f(0.);}
        let xy=px.xy-vec2f(2048.,0.);
        let cell=floor(xy/128.);
        let local=vec3f(xy-128.*cell,cell.x+4.*cell.y+.5);
        p=garden_origin+.375*local-vec3f(77.,35.,0.);
    }
    var sum=vec4f(0.);
    for(var id=0u;id<16u;id++){
        let m=cam.hemisphere[id];
        let dir=vec3f(m[0].z,m[1].z,m[2].z)*320.;
        let q=(m*vec4f(p,1.)).xyz;
        let uv=(q.xy*vec2f(.5,-.5)+.5+sky_tile(id))*.25;
        let access=textureSampleCompareLevel(horizon,compare_sun,vec2f((uv.x+f32(east))*.5,uv.y),q.z+.00032);
        sum+=vec4f(dir,1.)*access;
    }
    return vec4f(.5+sum.xyz/32.,sum.w/16.);
}
fn sky_slice(xy:vec2f,z:f32,east:bool,garden:bool)->vec4f {
    if garden {
        let at=vec2f(2048.,0.)+128.*vec2f(z%4.,floor(z/4.))+xy;
        return textureSampleLevel(skylight,linear_sampler,at/vec2f(2560.,3072.),0.);
    }
    let tile=vec2f(z%8.,floor(z/8.));
    let uv=(xy/vec2f(128,384)+tile)*.125;
    return textureSampleLevel(skylight,linear_sampler,vec2f((uv.x+f32(east))*.4,uv.y),0.);
}
fn sky_access(p:vec3f,n:vec3f,east:bool,garden:bool)->f32 {
    let pos=p+n*.34;
    var q=select(pos-sky_origin,(pos-vec3f(5.,-12.,-4.)).yxz,east)/.375;
    if garden {q=(pos-garden_origin)/.375;}
    let edge=min(q,vec3f(128.,select(384.,128.,garden),64.)-q);
    let fade=smoothstep(1.,12.,min(edge.x,min(edge.y,edge.z)));
    if fade<=0. {return 1.;}
    let z=floor(q.z-.5);
    let m=mix(sky_slice(q.xy,z,east,garden),sky_slice(q.xy,z+1.,east,garden),q.z-.5-z);
    // For a level receiver, 2 * mean(visible * cos(theta)) is
    // the irradiance fraction. Interpolate to a lateral lobe on walls.
    let moment=m.xyz*2.-1.;
    let wall=m.w+1.6*dot(n.xy,moment.xy);
    let light=mix(wall,2.*moment.z,max(0.,n.z));
    return mix(1.,saturate(light),fade);
}

fn site_access(p:vec3f,n:vec3f)->f32 {
    let east=smoothstep(13.,20.,p.x)*smoothstep(-11.,-6.,p.y)*(1.-smoothstep(30.,35.,p.y));
    if east<=0. {return sky_access(p,n,false,false);}
    let light=sky_access(p,n,true,false);
    if east>=1. {return light;}
    return mix(sky_access(p,n,false,false),light,east);
}

fn openness(p:vec3f,n:vec3f)->f32 {
    let margin=min(p-vec3f(9.,14.,-8.),vec3f(47.,52.,10.)-p);
    let garden=smoothstep(0.,2.,min(margin.x,min(margin.y,margin.z)));
    if garden<=0. {return site_access(p,n);}
    let local=sky_access(p,n,true,true);
    if garden>=1. {return local;}
    return mix(site_access(p,n),local,garden);
}
fn site_uv(uv:vec2f)->vec2f {return uv*vec2f(.5,2./3.);}
fn stand_sun(pos:vec3f,outer:bool)->f32 {
    let radius=select(300.,1200.,outer);
    let q=pos/radius;
    let uv=vec2f(select(.125,.375,outer),5./6.)+q.xy*vec2f(.125,-1./6.);
    return textureSampleCompareLevel(shadow,compare_sun,uv,.5+.5*q.z+.00013);
}
fn forest_sun(p:vec3f,n:vec3f)->f32 {
    let pos=(cam.light*vec4f(p-vec3f(0.,-12.,-3.),0.)).xyz*vec3f(93.,93.,175.);
    let r=max(max(abs(pos.x),abs(pos.y)),abs(pos.z));
    let outer=stand_sun(pos+n*.72,true);
    if r>=298. {return mix(outer,1.,smoothstep(1140.,1198.,r));}
    return mix(stand_sun(pos+n*.18,false),outer,smoothstep(250.,298.,r));
}
fn edge_weight(q:vec3f)->f32 {
    return smoothstep(.86,.99,max(max(abs(q.x),abs(q.y)),abs(2.*q.z-1.)));
}
fn visibility(p:vec3f,n:vec3f)->f32{
    let q=(cam.light*vec4f(p+n*.043,1)).xyz;
    let uv=q.xy*vec2f(.5,-.5)+.5;
    let edge=edge_weight(q);
    if edge>=1. {return forest_sun(p,n);}
    let o=vec2f(.69,.32)/4096.;
    let t=vec2f(-o.y,o.x);
    let z=q.z+.000051;
    let local_sun=.25*(textureSampleCompareLevel(shadow,compare_sun,site_uv(uv+o),z)
              + textureSampleCompareLevel(shadow,compare_sun,site_uv(uv-o),z)
              + textureSampleCompareLevel(shadow,compare_sun,site_uv(uv+t),z)
              + textureSampleCompareLevel(shadow,compare_sun,site_uv(uv-t),z));
    if edge>0. {return mix(local_sun,forest_sun(p,n),edge);}
    return local_sun;
}
// 8.8 mm texels resolve legs and mullions. Spread the kernel with
// blocker distance and correct the receiver depth at each tap.
fn hall_sun(p:vec3f,n:vec3f)->f32 {
    let cosine=dot(n,cam.sun.xyz);
    if cosine<=0. {return 0.;}
    let q=(cam.light*vec4f(p+n*.009,1.)).xyz;
    let uv=hall_clip(q.xy)*vec2f(.25,-.5)+vec2f(.75,.5);
    let slope=(cam.light*vec4f(n,0.)).xy*vec2f(93.,-93.)/max(.12,cosine);
    // Only building geometry casts in the fine tile. Distant crowns
    // contribute through the wider site filter, without a per-pixel LOD switch.
    let gap=(textureLoad(shadow,vec2i(uv*vec2f(8192.,4096.)),0)-q.z)*350.;
    let radius=clamp(.00465*gap,.011,.042);
    let site=site_uv(q.xy*vec2f(.5,-.5)+.5);
    var sky=0.;
    var sum=0.;
    for(var j=0;j<8;j++){
        let a=2.4*f32(j);
        let d=radius*sqrt((f32(j)+.5)/8.)*vec2f(cos(a),sin(a));
        sum+=textureSampleCompareLevel(shadow,compare_sun,(uv+d/vec2f(72.,36.))*vec2f(1.,2./3.),q.z+(.003-dot(d,slope))/350.);
    }
    if sum<.001 {return 0.;}
    for(var j=0;j<8;j++){
        let a=2.4*f32(j);
        let d=.095*sqrt((f32(j)+.5)/8.)*vec2f(cos(a),sin(a));
        sky+=textureSampleCompareLevel(shadow,compare_sun,site+d/vec2f(372.,279.),q.z+6./350.);
    }
    return min(sky,sum)*.125;
}
// The apparent solar radius is about 0.00465 radians. Estimate blocker
// separation in metres so needles cast softer shadows than touching ledges.
fn sun_disk(p:vec3f,n:vec3f)->f32{
    // Increase the normal offset at grazing incidence. The direct test
    // and blocker search use the same receiver plane in light space.
    let cosine=saturate(dot(n,cam.sun.xyz));
    let offset_n=.008+.033*sqrt(1.-cosine*cosine);
    let q=(cam.light*vec4f(p+n*offset_n,1.)).xyz;
    let uv=q.xy*vec2f(.5,-.5)+.5;
    let edge=edge_weight(q);
    if edge>=1. {return forest_sun(p,n);}
    let slope=(cam.light*vec4f(n,0.)).xy*vec2f(93.,-93.)/max(.20,cosine);
    var separation=0.;
    var blockers=0.;
    for(var j=0;j<5;j++){
        let a=2.4*f32(j);
        let offset=vec2f(cos(a),sin(a))*sqrt(f32(j))*1.42;
        let texel=vec2i(uv*4096.+offset);
        let delta=(vec2f(texel)+.5-uv*4096.)*(186./4096.);
        let dz=(textureLoad(shadow,texel,0)-q.z)*350.+dot(slope,delta);
        if dz>.035 {
            separation+=dz;
            blockers+=1.;
        }
    }
    let radius=clamp(.00465*separation/max(1.,blockers),.028,.28);
    // Project the sloping receiver onto the depth map at each sample.
    var sum=0.;
    for(var j=0;j<12;j++){
        let a=f32(j)*2.4;
        let d=radius*sqrt((f32(j)+.5)/12.)*vec2f(cos(a),sin(a));
        let z=q.z+(.012-dot(d,slope))/350.;
        sum+=textureSampleCompareLevel(shadow,compare_sun,site_uv(uv+d/186.),z);
    }
    if edge>0. {return mix(sum/12.,forest_sun(p,n),edge);}
    return sum/12.;
}
fn haze(c:vec3f,d:vec3f,r:f32)->vec3f {
    // Thin local mist below the canopy, then a clearer column of air.
    let path=max(0.,r-9.);
    let fog=1.-exp(-path*.00019-.00042*min(path,36.));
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

// Packed outdoor lists follow the indoor 4 x 40 x 40 x 16 light indices.
// Shielded cross-light from two recessed heads on the upstream fascia.
// Coordinates are relative to the plunge simulation, metres above the pool.
fn falls_spots(p:vec3f,n:vec3f)->vec3f {
    let q=p-cam.falls[0].xyz;
    if twilight()<=0. || any(abs(q-vec3f(6.,4.,4.))>vec3f(10.,8.,7.)) {return vec3f(0.);}
    var sum=0.;
    for(var i=0;i<2;i++){
        let lamp=select(vec3f(2.1,1.8,9.18),vec3f(10.2,1.67,9.92),i==1);
        let aim=select(vec3f(6.85,4.5,3.9),vec3f(4.4,4.,1.8),i==1);
        let delta=q-lamp;
        let d2=max(.01,dot(delta,delta));
        let ray=delta*inverseSqrt(d2);
        let alignment=dot(ray,normalize(aim-lamp));
        let cone=.78*smoothstep(.81,.99,alignment)+.22*smoothstep(.45,.95,alignment);
        let incidence=select(max(0.,-dot(n,ray)),1.,all(n==vec3f(0.)));
        sum+=cone*incidence*(1.-smoothstep(78.,170.,d2))/(1.+d2);
    }
    // The aerated pool is a broad secondary source for the wet banks.
    let offset=q-vec3f(6.,3.6,2.3);
    let bounce=.43*max(0.,dot(n,-normalize(offset)))/(4.+dot(offset,offset));
    return vec3f(.83,.74,.61)*(sum+bounce)*twilight();
}
fn path_light(p:vec3f,n:vec3f)->vec3f {
    let start=102400u;
    if twilight()<=0. || arrayLength(&grid)<=start {return vec3f(0.);}
    let origin=bitcast<vec2i>(vec2u(grid[start],grid[start+1u]));
    let size=vec2i(i32(grid[start+2u]),i32(grid[start+3u]));
    let cell=vec2i(floor(p.xy/8.))-origin;
    if any(cell<vec2i(0)) || any(cell>=size) {return vec3f(0.);}
    let addr=start+4u+u32(cell.y*size.x+cell.x);
    var sum=0.;
    for(var j=grid[addr];j<grid[addr+1u];j+=4u){
        let lamp=bitcast<vec4f>(vec4u(grid[j],grid[j+1u],grid[j+2u],grid[j+3u]));
        let d=lamp.xyz-p;
        let r2=dot(d,d);
        if r2>=36. || d.z< -.06 {continue;}
        let l=d*inverseSqrt(r2+.025);
        // Recessed walk lights face east. Rail fittings only shine down.
        var beam=smoothstep(-.035,.16,l.z);
        if lamp.w==1. {beam*=smoothstep(.0,.48,-l.x);}
        if abs(lamp.w)==3. {beam*=smoothstep(.0,.52,l.y*sign(lamp.w));}
        if lamp.w==4. {beam*=1.6*smoothstep(.26,.82,l.z)*smoothstep(-.05,.3,p.z);}
        if lamp.w==2. {beam*=.36*smoothstep(.42,.81,l.z)*(1.-smoothstep(1.08,1.35,d.z));}
        if lamp.w==5. {
            if r2>3. {continue;}
            beam*=.162*smoothstep(.04,.47,l.z)*(1.-smoothstep(1.1,1.55,d.z));
        }
        let facing=max(0.,dot(n,l));
        sum+=beam*(.055+.945*facing)*(1.-smoothstep(10.,36.,r2))/(.29+r2);
    }
    return vec3f(.88,.456,.19)*sum*twilight();
}

fn in_wash(p:vec2f)->bool {
    return p.x> -29.45 && p.x< -19.4 && ((p.y> -9.3 && p.y< -4.2)||(p.y>7.65 && p.y<12.1));
}
fn lamps(p:vec3f,n:vec3f,v:vec3f,rough:f32,albedo:vec3f,f0:vec3f,budget:u32)->vec3f{
    let cell=vec2i(floor((p.xy+vec2f(40.,44.))*.5));
    if any(cell<vec2i(0))||any(cell>=vec2i(40))||p.z>7.||p.z< -15.5 {return vec3f(0);}
    let lower_play=p.x>=11. && p.y>=16. && p.z>=-6.04 && p.z< -.02;
    let level=select(u32(p.z>=-9.79)+u32(p.z>=-4.93)+u32(p.z>=-.02),2u,lower_play);
    let wet=level==3u && in_wash(p.xy) && cam.plane.z>0.;
    var first=16u*(level*1600u+u32(cell.y)*40u+u32(cell.x));
    if wet {first=arrayLength(&grid)-32u+16u*u32(p.y>0.);}
    var sum=vec3f(0.);
    let ray=reflect(-v,n);
    let area=rough*rough;
    for(var j=0u;j<select(budget,16u,wet);j++){
        let index=grid[first+j];
        if index==0xffffffffu {break;}
        let l=fixtures[index];
        let delta=l.center.xyz-p;
        if l.axis.w<0. {
            // Circular diffuser in a deep reveal. The projected disk area
            // softens the near field and vanishes beyond the outer radius.
            let rho=length(delta.xy);
            if rho<1.74 && delta.z>0. {
                let d2=dot(delta,delta);
                let dir=delta*inverseSqrt(d2+.0001);
                let falloff=(1.-smoothstep(1.32,1.74,rho))*dir.z/(d2+l.center.w*l.center.w);
                // Recessed LED rings below the locker plinth and stool.
                if p.z>=0. && p.z<.14 {
                    let rim=abs(rho-1.294);
                    let below=select(-delta.y,delta.y,l.center.y>1.5);
                    let mouth=smoothstep(.57,.65,abs(delta.x))+step(.0,below);
                    let glow=min(mouth,1.)*exp(-rim*12.)+exp(-abs(rho-.22)*20.);
                    sum+=albedo*vec3f(2.7,1.59,.77)*glow*exp(-p.z*18.)*max(.18,n.z);
                }
                let incidence=saturate(dot(dir,n)+.09);
                let spread=.5*l.center.w*l.center.w/(d2+.001)+rough*rough*.22;
                let gloss=1.-smoothstep(.0,spread,1.-dot(ray,dir));
                sum+=l.tint.rgb*(l.tint.w*.031*falloff)*incidence*(albedo+gloss*f0);
            }
            continue;
        }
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
        } else if l.aim.w< -2. {
            // Point source in a shower. Project onto the two cheeks
            // and the door. Only the open leaves spill into the aisle.
            let forward=dot(delta,l.aim.xyz);
            let depth=-2.-l.aim.w;
            let width=l.axis.w;
            let side=abs(dot(delta,axis));
            let edge=side*min(1.,depth/max(.01,forward));
            let blur=.025+.13*max(0.,forward-depth);
            let through=1.-smoothstep(width-blur,width+blur,edge);
            let spill=select(.04,.52,l.center.w>0.);
            let shade=1.-smoothstep(depth-.04,depth+.28,forward)*(1.-spill);
            power=.85*through*shade*(1.-smoothstep(-.09,.03,-delta.z));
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
        let intensity=select(1.,1.65,wet && n.z>.94 && rough<.33);
        sum+=irr*(albedo*(lambert+.075)+f0*gloss*lambert*intensity);
    }
    return sum;
}
@group(0) @binding(28) var painting:texture_2d<f32>;
@group(0) @binding(22) var mineral:texture_3d<f32>;
@group(0) @binding(23) var rock_sampler:sampler;
fn stone(p:vec3f)->vec4f {
    return textureSampleLevel(mineral,rock_sampler,p/64.,0.);
}
// Each finer octave reaches zero before we skip its volume fetch.
fn mineral_band(p:vec3f, span:f32, lo:f32, hi:f32)->vec4f {
    if span>=hi {return vec4f(0.);}
    return (stone(p)-.5)*(1.-smoothstep(lo,hi,span));
}
// Fallen needles in a patch of humus. Fit each curved segment
// inside its cell and fade its width by the projected ground footprint.
fn pine_litter(at:vec2f,span:f32)->vec2f {
    let id=floor(at);
    let key=hash(id);
    let direction=vec2f(cos(key*6.283),sin(key*6.283));
    let offset=fract(at)-.5;
    let x=dot(direction,offset);
    let y=dot(vec2f(-direction.y,direction.x),offset)+.29*x*x-.05;
    let edge=max(abs(y)-.013,abs(x)-(.17+.23*hash(id+.91)));
    let mask=(1.-smoothstep(-span,span,edge))*min(1.,.026/span);
    return vec2f(mask,mask*key);
}
// A small windrow just against the kerb, with occasional leaves on the
// traffic surface. Project the footprint onto each leaf rather than
// letting the long axis of the road pixel erase all the fine detail.
fn leaf_fall(road:vec3f,p:vec2f,edge:f32,dx:vec2f,dy:vec2f)->vec3f {
    let cell=floor(p*8.);
    let key=hash(cell);
    let cluster=noise(cell*.26);
    let density=.008+(.18+.49*cluster)*exp(min(0.,edge)*2.15);
    if key>density {return road;}
    let delta=(fract(p*8.)-.5-.46*(vec2f(hash(cell+9.),hash(cell+13.))-.5))*.125;
    let angle=hash(cell+2.7)*6.283;
    let axis=vec2f(cos(angle),sin(angle));
    let crosswise=vec2f(-axis.y,axis.x);
    let reach=.013+.015*hash(cell+6.);
    let q=vec2f(dot(axis,delta),dot(crosswise,delta));
    let span=.5*(abs(vec2f(dot(axis,dx),dot(crosswise,dx)))+abs(vec2f(dot(axis,dy),dot(crosswise,dy))));
    let size=reach*vec2f(1.,.58);
    let uv=q/max(size,span);
    let filter_width=clamp(length(span/size),.025,1.);
    let fine=1.-smoothstep(.04,.36,filter_width);
    let bite=.18*(noise(uv*6.+key)-.5)*fine;
    let d=length(uv*vec2f(1.,1.+.31*uv.x+.35*uv.x*uv.x))+bite;
    let coverage=min(vec2f(1.),size/max(span,vec2f(.00001)));
    let mask=(1.-smoothstep(1.-filter_width,1.+filter_width,d))*coverage.x*coverage.y;
    let rib=1.-smoothstep(.013,.063+span.y/size.y,abs(uv.y));
    let colour=mix(vec3f(.078,.029,.01),vec3f(.37,.196,.061),hash(cell+5.1))
        *(1.+fine*(.34*rib+.59*(noise(uv*4.+key)-.5)));
    return mix(road,colour*select(.69,1.,q.y>0.),mask);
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
// Opaque scene alpha carries the indirect fraction for contact shading.
// Mirror targets still reserve alpha for coverage.
var<private> ambient_share:f32=1.;
// Two closest centres on a cylinder. Wrap the seed at the angle seam.
fn bark_plate(uv:vec2f,count:f32)->vec4f {
    var d=vec2f(10.);
    var a=vec2f(0.);
    var b=a;
    var tint=0.;
    for(var y=-1;y<=1;y++){
        for(var x=-1;x<=1;x++){
            let cell=floor(uv)+vec2f(f32(x),f32(y));
            let key=vec2f(cell.x-count*floor(cell.x/count),cell.y);
            let delta=cell+.09+.82*vec2f(hash(key),hash(key+39.))-uv;
            let l=dot(delta,delta);
            if l<d.x {
                d=vec2f(l,d.x);
                b=a;
                a=delta;
                tint=hash(key-13.);
            } else if l<d.y {
                d.y=l;
                b=delta;
            }
        }
    }
    let slope=(b-a)/max(.001,length(b-a));
    return vec4f((d.y-d.x)*.5/max(.001,length(b-a)),slope,tint);
}
fn bath_sky(p:vec3f,n:vec3f)->f32 {
    let rel=p-vec3f(-20.,96.,1.);
    var open=0.;
    var total=0.;
    for(var j=0.;j<16.;j+=1.){
        let basis=bath_basis(j);
        let w=max(0.,dot(n,basis[2]))+.075;
        let q=(rel+n*.036)*basis;
        let pixel=bath_uv(j)+clamp(q.xy*vec2f(32.,-32.),vec2f(-255.),vec2f(255.));
        open+=w*textureSampleCompareLevel(shadow,compare_sun,pixel/vec2f(8192.,6144.),.5+(q.z+.012)/48.);
        total+=w;
    }
    return mix(.085+.915*open/total,1.,smoothstep(6.7,8.,length(rel)));
}
fn pond_sun(p:vec3f,offset:vec3f,wide:f32)->f32 {
    var visible=wide;
    if cam.plane.z>0. && abs(p.y-96.)<22. && abs(p.x+23.)<22. {
        let rel=p-vec3f(-23.,96.,1.);
        let weight=1.-smoothstep(14.,22.,length(rel));
        if weight>0. {
            let q=(cam.light*vec4f(rel+offset*.024,0.)).xyz;
            let uv=vec2f(.625,5./6.)+q.xy*vec2f(93./192.,-93./144.);
            let d=vec2f(.81/8192.,.46/6144.);
            let e=vec2f(-.46/8192.,.81/6144.);
            let depth=.5+q.z+.000065;
            let light=textureSampleCompareLevel(shadow,compare_sun,uv+d,depth)
                     +textureSampleCompareLevel(shadow,compare_sun,uv-d,depth)
                     +textureSampleCompareLevel(shadow,compare_sun,uv+e,depth)
                     +textureSampleCompareLevel(shadow,compare_sun,uv-e,depth);
            visible=mix(visible,.25*light,weight);
        }
    }
    return visible;
}
@group(0) @binding(31) var room_transport:texture_3d<f32>;

// Blend through the bridge and locker thresholds, including views in
// mirrors. Keep the gym proper and lower storeys on their own lighting.
fn suite_weight(p:vec3f)->f32 {
    let edge=min(p-vec3f(-34.,-9.55,-.16),vec3f(13.,12.35,5.94)-p);
    let room=min(edge.x,min(edge.y,6.9-p.y+6.*(1.-smoothstep(-7.,-6.4,p.x))));
    return smoothstep(0.,.36,room)*smoothstep(0.,.15,edge.z);
}

fn light_surface(i:Varying,eye:vec3f,budget:u32)->vec3f{
    let p=i.p;
    let v=normalize(eye-p);
    let r=distance(eye,p);
    var n=normalize(i.n);
    var k=u32(i.surface.z+.5);
    if k!=11u && dot(n,v)<0. {n=-n;}
    // Exposed terrain between the banks and sill is the same wet stone.
    if k==6u && cam.plane.z>0. {
        let origin=cam.falls[u32(p.y< -110.)].xyz;
        let bank=p-origin;
        if all(abs(bank.xy-vec2f(6.,5.))<vec2f(12.,9.)) && bank.z<13.
                && (i.surface.y<.1 || n.z<.64) {k=12u;}
    }
    // Exposed north face of the garage ramp beside the drop-off.
    let retaining=k==2u && p.x>=59.99 && p.x<75.1 && abs(p.y-2.2)<.18 && p.z<=1.91;
    if retaining { k=22u; }
    let metal=select(i.surface.y,0.,k>=45u || k==42u || k==6u || k==29u || k==10u || k==32u);
    var rough=select(max(.065,i.surface.x),.88,k==9u);
    var base=i.albedo;
    var specular=1.;
    var receiver=n;
    // The gallery wall has 45 mm oak faces on a 65 mm pitch. Once a
    // pixel covers the gap, filter oak and backing to the same mean.
    let northOak=abs(p.y-11.817)<.036 && p.x> -29.45 && p.x< -6.45 && p.z> -9.77 && p.z< -5.295;
    if (northOak || (p.x> -11.526 && p.x< -11.459 && p.y> -9.31 && p.y<12.11 && p.z>0. && p.z<4.34)) &&
       (k==1u || (k==0u && base.r<.02 && rough>.9)) {
        let pixel=2.*r*length(cam.inv[0].xyz)/cam.size.x;
        let blend=smoothstep(.014,.038,pixel);
        base=mix(base,vec3f(.367,.253,.157),blend);
        rough=mix(rough,.72,blend);
        n=normalize(mix(n,select(vec3f(1.,0.,0.),vec3f(0.,-1.,0.),northOak),blend)+vec3f(.0,.00001,.0));
        receiver=n;
    }
    if cam.plane.z==0. && base.r>.3 && base.g<.026 && k!=8u {
        base=vec3f(.027,.028,.034);
    }
    // Integrate narrow highlights over the normal variation within a pixel.
    let dx=dpdx(n);
    let dy=dpdy(n);
    let variance=min(.07,.16*(dot(dx,dx)+dot(dy,dy)));
    let suite=select(0.,suite_weight(p),cam.plane.z>0.);
    let axis=abs(n);
    let uv=select(select(p.yz,p.xz,axis.y>axis.x),p.xy,axis.z>max(axis.x,axis.y));
    let px=dpdx(p);
    let py=dpdy(p);
    let footprint=max(length(px),length(py));
    let timberPlank=k==46u && i.surface.y>1.;
    let stWood=select(i.surface.xy,i.surface.yx,timberPlank);
    let wx=dpdx(stWood);
    let wy=dpdy(stWood);
    let bx=dpdx(i.model_xy);
    let by=dpdy(i.model_xy);
    let stx=dpdx(i.surface.xy);
    let sty=dpdy(i.surface.xy);
    let uv_span=max(length(stx),length(sty));
    let detail=1.-smoothstep(.016,.11,footprint);
    if k==23u || k==24u || k==26u || k==48u {
        let dry=smoothstep(.25,.88,fbm(p.xy*.26)+.39*(noise(p.xy*2.6)-.5));
        // Keep dead culms distinct from blades. Their warm colour
        // previously spread across entire tussocks including new leaves.
        let tuft=noise(p.xy*7.);
        let straw=smoothstep(.63,.92,dry+.37*(tuft-.5));
        let tint=mix(vec3f(.55,.59,.53),vec3f(1.08,.68,.89),straw);
        let sky=openness(p,vec3f(0.,0.,1.));
        let sun=visibility(p,vec3f(0.,0.,1.))*daylight()*transmission(p);
        let light=path_light(p,normalize(n+vec3f(0.,0.,1.12)))+vec3f(.35,.43,.52)*daylight()*(.23+.77*sky)
            +light_color()*sun*(.21+.94*abs(dot(n,cam.sun.xyz)));
        if k==48u {
            let rib=1.-smoothstep(.015,.096+uv_span,abs(i.surface.x));
            let grain=noise(p.xy*138.+p.z*86.);
            let pattern=(.71+.40*noise(p.xy*2.8))*(.79+.39*tuft)
                *(1.+detail*(.34*(grain-.5)+.22*rib));
            let leaf=base.g>base.r;
            if !leaf && uv_span<.46 {
                let r=length(i.surface.xy);
                let center=1.-smoothstep(.08,.22+uv_span,r);
                let pollen=noise(i.surface.xy*29.);
                let tint=mix(base,vec3f(.53,.23,.021),center);
                base=mix(tint*(.81+.22*r+.25*(pollen-.5)),base,smoothstep(.05,.46,uv_span));
            }
            let tone=select(1.,.61+.22*saturate(i.surface.y),leaf);
            return haze(base*light*pattern*tone*daylight_gain(),-v,r);
        }
        let shade=(.63+.37*tuft+.19*smoothstep(.04,.21,base.g))
            *select(1.,.69+.4*noise(p.xy*.93),k==23u || k==24u);
        let radiance=base*select(tint,vec3f(.84,.85,.92),base.r>base.g)*(light+.012)*shade*daylight_gain();
        return haze(radiance,-v,r);
    }
    if k==10u && p.y>19. && p.y<124. && p.x<16. && p.x> -45. {
        let sun=cam.sun.xyz;
        var wide=1.;
        if distance(p,vec3f(-23.,96.,1.))>14. {wide=visibility(p,sun);}
        let lit=pond_sun(p,sun,wide)*transmission(p)*smoothstep(-.015,.10,sun.z);
        let sky=openness(p,vec3f(0.,0.,1.));
        let facing=dot(n,sun);
        let light=light_color()*lit*1.62*(.12+max(facing,-.51*facing));
        let fill=vec3f(.31,.39,.47)*daylight()*(.24+.76*sky)*(.88+.26*n.z);
        let tuft=noise(p.xy*1.4);
        let rib=1.-smoothstep(.03,.17+uv_span,abs(i.surface.x));
        let tint=mix(vec3f(.67,.81,.55),vec3f(.99,.82,.63),tuft);
        return base*tint*(.85+.22*i.surface.y+.17*rib)*(light+fill)*daylight_gain();
    }
    if k==11u {
        // Needle clusters have a broad diffuse response and a narrow
        // forward lobe. Use the shoot normal for both sides of each fan.
        let sun=cam.sun.xyz;
        // Needle clusters see sky through gaps on both sides. An upward
        // probe keeps their indirect light continuous across fan normals.
        let sky=openness(p,normalize(vec3f(n.xy*.55,1.)));
        let light=transmission(p)*visibility(p,sun)*smoothstep(-.015,.10,sun.z);
        let diffuse=saturate((dot(n,sun)+.35)/1.35);
        let forward=pow(saturate(dot(-v,sun)),6.);
        let transmit=vec3f(.82,1.,.52)*(.045+.24*forward);
        let direct=light_color()*light*1.66*(diffuse+transmit);
        // The coarse sky field treats a crown as opaque. Return part of
        // the blocked diffuse light through gaps in the surrounding shoots.
        // Shoot clusters inside the stand see less sky near the forest floor.
        let stand=1.-smoothstep(26.,48.,distance(p.xy,vec2f(-17.,96.)));
        let canopy=(sky+.12*(1.-sky))*(1.-stand*.52*(1.-smoothstep(2.,17.,p.z)));
        let indirect=vec3f(.47,.55,.69)*canopy*(.56+.19*n.z)*daylight();
        ambient_share=indirect.g/max(.0001,indirect.g+direct.g);
        let tint=mix(vec3f(1.),vec3f(.96,1.02,.72),stand)*vec3f(1.08367,0.88767,0.97)*(.67+.33*i.surface.y);
        base*=tint*mix(.59,1.17,noise(p.xy*.5+p.z*.38));
        // Follow the live material coordinates down to individual
        // secondary shoots. Keep a neutral mean when they stop resolving.
        let shoots=1.-smoothstep(.028,.18,uv_span);
        if shoots>.001 {
            let st=i.surface.xy-vec2f(.5,0.);
            let row=st.y-.48*abs(st.x);
            let cluster=noise(vec2f(st.x*5.,row*13.)+i.model_xy*.42);
            let needle=noise(vec2f(st.x*19.,row*72.));
            let fine=1.-smoothstep(.003,.026,uv_span);
            let young=smoothstep(.4,.89,cluster+.28*st.y+.23*(needle-.5)*fine);
            let new_growth=mix(vec3f(.68,.78,.83),vec3f(1.38,1.24,.84),young);
            base*=mix(vec3f(1.),new_growth*(1.+.64*(needle-.5)*fine),shoots);
        }
        let lit=base*(indirect*1.03935+direct*.93)*daylight_gain();
        return haze(lit,-v,r);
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
        let wood=vec3f(i.model_xy,i.surface.x);
        let drift=stone(wood*vec3f(12.,12.,4.));
        let ash=stone(wood*vec3f(54.,54.,27.)+drift.rgb);
        let tangent=vec3f(-n.y,n.x,0.);
        let close=1.-smoothstep(.003,.012,footprint);
        base=mix(base*vec3f(.88,.98,1.11),vec3f(.155,.144,.127),.74*drift.r)*(.52+.43*ash.r);
        rough=.91;
        specular=.16;
        if close>0. {
            let rib=stone(wood*vec3f(196.,196.,74.)+ash.rgb);
            let fleck=stone(wood*vec3f(760.,760.,457.)+rib.rgb);
            let grain=1.-smoothstep(.0006,.0035,footprint);
            let angle=atan2(i.n.y,i.n.x+.000001)*.15915494;
            let warp=.74*(drift.rg-.5)+.28*(ash.gb-.5)+.095*(rib.rg-.5);
            let plate=bark_plate(vec2f(angle*26.,wood.z*7.2)+warp*1.32,26.);
            let chips=bark_plate(vec2f(angle*93.,wood.z*35.)+2.9*warp+.34*fleck.rg,93.);
            let fibre=stone(wood*vec3f(1200.,1200.,224.)+3.*rib.rgb+ash.rgb);
            let cut=plate.x+.135*(rib.b-.5)+.092*(fibre.r-.5)*grain;
            let open=smoothstep(.003,.058+.07*rib.g,cut);
            let split=smoothstep(.0,.084,chips.x);
            let lift=4.*open*(1.-open);
            let curl=4.*split*(1.-split);
            let dust=stone(wood*vec3f(3480.,3480.,2630.));
            let tone=mix(vec3f(1.04,.9,.81),vec3f(1.23,1.37,1.56),smoothstep(.15,.77,.34*plate.w+.42*ash.r+.32*chips.w+.25*(rib.g-.5)));
            let peel=grain*smoothstep(.46,.59,fibre.g+.35*(fleck.r-.5));
            let value=(.30+.81*open)*(.56+.42*split+.45*(chips.w-.5))+.12*lift+.22*peel;
            base*=mix(vec3f(1.),tone*value*max(.3,1.+.91*(rib.r-.5)+grain*(1.3*(fibre.r-.5)+.6*(fleck.g-.5)+1.12*(dust.b-.5))),close);
            // Short torn edges expose dark underbark on one side and
            // catch sky light on the other. Lichen favours intact scales.
            let flake=fibre.r+.43*(fleck.r-.5)+.16*(dust.r-.5);
            let rim=grain*(1.-smoothstep(.0,.093,abs(flake-.48)));
            let colony=.51*ash.r+.31*rib.r+.18*fleck.r+.13*(dust.r-.5);
            let lichen=grain*open*smoothstep(.685,.759,colony);
            base=mix(base*(1.+rim*select(-.49,.46,flake>.48)),vec3f(.24,.258,.17)*(.58+.84*dust.r),lichen);
            let tilt=lift*plate.yz+.55*curl*chips.yz+rim*fibre.ga;
            n=normalize(n+close*(tangent*tilt.x+vec3f(0.,0.,.68*tilt.y)+.65*(rib.gba-.5)
                    +grain*(.7*(fleck.gba-.5)+.53*(dust.gba-.5)+.78*(fibre.gba-.5))));
            rough+=close*(.07-.17*chips.w);
        }
    } else if k==61u {
        // Short straps in the indoor planters. Their folded blades
        // remain still under cover, even at arm's length.
        let blade=mineral_band(p*vec3f(127.,143.,29.),footprint,.001,.013);
        base*=1.+.38*blade.x+.16*noise(p.xy*14.);
        rough=clamp(.42+.14*blade.y,.26,.58);
        n=normalize(n+.14*blade.yzw);
    } else if k==62u {
        let fleece=mineral_band(p*vec3f(55.,46.,43.),footprint,.003,.029);
        let pile=mineral_band(p*226.,footprint,.0008,.009);
        base*=.94+.31*fleece.x+.41*pile.w;
        rough=.94;
        n=normalize(n+.56*fleece.yzw+.64*pile.xyz);
    } else if k==60u {
        // Chalk ceramic with a narrow cement joint, subtly irregular glaze
        // and a rolled edge. Filter the grout at the projected footprint.
        let grid=uv/vec2f(.30,.15);
        let edge=(.5-abs(fract(grid)-.5))*vec2f(.30,.15);
        let span=min(edge.x,edge.y);
        let joint=(1.-smoothstep(.0007,.0018+footprint,span))*min(1.,.003/max(.0001,footprint));
        let roll=(1.-smoothstep(.001,.004+footprint,span))*(1.-joint)*detail;
        let rim=select(vec3f(1.,0.,0.),vec3f(0.,1.,0.),axis.x>axis.y);
        let sign_uv=sign(fract(grid)-.5);
        let side=select(rim*sign_uv.x,vec3f(0.,0.,sign_uv.y),edge.x>edge.y);
        let glaze=mineral_band(p*69.,footprint,.002,.026);
        base*=(.94+.10*hash(floor(grid))+.063*glaze.x)*(1.-.44*joint);
        rough=clamp(.28+.125*glaze.y+.39*joint,.15,.8);
        n=normalize(n+roll*.38*side+.04*glaze.yzw);
    } else if k==58u || k==59u || (suite>.01 && k==2u && receiver.z>.95 && abs(p.z)<.006 &&
                         in_wash(p.xy)) {
        // Cleft wall stone or honed wet-room pavers. Bound the grout
        // line by the projected pixel width to avoid moire in long views.
        let tile=k==2u || k==59u;
        let grid=p.xy/.60;
        let edge=.60*min(.5-abs(fract(grid.x)-.5),.5-abs(fract(grid.y)-.5));
        let gap=(1.-smoothstep(.0007,.002+footprint,edge))*min(1.,.003/max(.0001,footprint));
        let coarse=mineral_band(p*vec3f(3.,4.,11.),footprint,.03,.17);
        let chips=mineral_band(p*44.,footprint,.004,.042);
        let grit=mineral_band(p*217.,footprint,.0009,.011);
        if tile {
            base=select(vec3f(.134,.121,.104),vec3f(.086,.081,.074),k==59u)*(.81+.35*hash(floor(grid)))*(1.-.58*gap);
            // Water gathers near shower thresholds, breaking up the
            // reflection of a sconce in the honed floor finish.
            let wash=fbm(p.xy*2.45+chips.xy*.16);
            let specks=noise(p.xy*79.);
            let threshold=select(-7.125,10.,p.y>0.);
            let near=1.-smoothstep(.20,1.46,abs(p.y-threshold));
            let film=near*smoothstep(.49,.74,wash+.21*chips.x+.12*(specks-.5)*detail)*(1.-gap);
            rough=mix(.43+.18*coarse.y,.32,film)+.21*gap;
            base*=1.-.19*film;
            specular+=.23*film;
        }
        base*=1.+.54*coarse.x+.69*chips.w+.27*grit.x;
        rough=clamp(rough+.12*chips.y+.08*grit.x,.135,.84);
        n=normalize(n+(.29*chips.xyz+.15*grit.yzw+.18*coarse.yzw)*select(1.,.31,tile));
    } else if k==57u {
        // The construction recipe assigns one seed per connected board.
        // Use the face tangent on radial doors so the grain has constant
        // width through the full circumference of a changing room.
        let seed=i.surface.y;
        let lateral=dot(p.xy,normalize(vec2f(-n.y,n.x)+vec2f(.000001)));
        let st=select(vec2f(lateral,p.z),uv,axis.z>.65)+vec2f(8.2,3.4)*seed;
        let bend=noise(st*vec2f(2.1,1.7))-.5;
        let wood=vec2f(st.x+.016*bend,st.y);
        let wave=fbm(wood*vec2f(17.,1.74));
        // Flat-sawn boards expose nested arches where the cut grazes
        // a growth ring. A shallow taper keeps the crowns asymmetric.
        let x=sin(4.71*wood.x)/4.71;
        let taper=.011+.033*seed;
        let radius=length(vec2f(x,.089+taper*wood.y+.012*bend));
        let ring=radius+.003*wave;
        let phase=ring*718.+4.*noise(vec2f(ring*83.,seed));
        let latewood=pow(.5+.5*cos(phase),4.)*(1.-smoothstep(.0015,.006,footprint));
        let rays=noise(wood*vec2f(282.,21.))-.5;
        let growth=noise(vec2f(ring*79.,wood.y*2.))-.5;
        let fine=1.-smoothstep(.001,.007,footprint);
        // Open pores follow the earlywood. Short medullary rays run
        // across the fibres and disappear below the screen footprint.
        let fleck=noise(wood*vec2f(36.,403.));
        let pore=noise(wood*vec2f(743.,94.));
        let close=1.-smoothstep(.0006,.0025,footprint);
        let vessel=close*smoothstep(.58,.85,pore)*(.4+.6*latewood);
        let ray=smoothstep(.74,.95,fleck)*fine;
        let value=.25*(wave-.5)+.18*growth+.23*rays*fine-.13*latewood+.18*ray-.31*vessel;
        base*=vec3f(1.,1.095,1.21)*(.90+.21*seed)*(1.+value*detail);
        rough=clamp(rough+.16*growth+.16*rays*fine+.17*vessel-.08*ray,.28,.8);
        n=normalize(n+vec3f(-n.y,n.x,0.)*(.04*latewood+.08*rays*fine+.14*vessel));
    } else if k==55u || k==56u || (k==1u && suite>.01) || (k==1u && p.x>12. && p.x<30.55 && p.y>16. && p.y<33.31 && p.z<5.7) {
        // Quarter-sawn oak and tarred cladding. Keep growth lines along
        // the boards and fade the pores before they alias.
        let board=k==56u;
        let beam=k==1u && on_bridge(p.xy) && p.z>4.58 && p.z<5.53;
        let st=select(select(uv,uv.yx,axis.z<.62),vec2f(p.y,select(p.z,p.x,axis.z>.62)),beam);
        if beam {
            // Glulam laminations run along the span, including the soffit.
            let plank=vec2f(st.x*.83,st.y/.047);
            let layer=floor(plank.y);
            let row=hash(vec2f(layer,floor(p.x)));
            let lamina=abs(fract(plank.y+.5)-.5)*.047;
            let seam=(1.-smoothstep(.0003,.001+footprint,lamina))*min(1.,.002/max(footprint,.0001));
            let knot=length((fract(plank)-vec2f(.15+.63*row,.48))*vec2f(26.,2.4));
            let whorl=exp(-2.3*knot)*(.9+.26*cos(knot*17.)*detail)*smoothstep(.56,.87,row);
            let band=noise(st*vec2f(1.2,28.))-.5;
            base=vec3f(.57,.356,.181)*(.91+.16*row+.17*band-.26*seam-.69*whorl);
        }
        if k==1u && n.z>.9 && (suite<.01 || abs(p.z-bridge_height(p.xy))<.03) {
            let plank=vec2f(st.x/2.27+hash(vec2f(floor(st.y/.18),1.)),st.y/.18);
            let edge=abs(fract(plank+.5)-.5)*vec2f(2.27,.18);
            let gap=(1.-smoothstep(.0005,.002+footprint,min(edge.x,edge.y)))*min(1.,.003/max(.0001,footprint));
            let wood=hash(floor(plank));
            let knot=(fract(plank)-vec2f(.24+.52*wood,.48))*vec2f(32.,7.);
            let radius=length(knot);
            let burl=exp(-2.8*radius)*(1.+.35*sin(25.*radius)*detail);
            base*=(.83+.27*wood)*(1.-.76*gap)*(1.-.85*burl*smoothstep(.49,.89,wood));
            if on_bridge(p.xy) {
                base*=vec3f(.73,.59,.44)*(.96+.36*(fbm(st*vec2f(5.,32.))-.5));
                rough=.39+.09*wood;
            }
        }
        let bend=noise(st*vec2f(1.4,5.7))-.5;
        if suite>.01 && k==1u && axis.z>.9 && on_bridge(p.xy) &&
           abs(p.z-bridge_height(p.xy)-.45)<.012 {
            // A single slab of walnut with dark earlywood along its edge.
            let figure=st.y*31.+.83*noise(st*vec2f(.91,4.))+.29*bend;
            let vein=pow(.5+.5*cos(6.28*figure),4.);
            base*=1.14+.53*bend-.32*vein*detail;
            rough=.42+.14*vein*detail;
        }
        let grain=vec2f(st.x*3.,st.y*64.+bend*1.8);
        let ring=fbm(grain)-.5;
        let pores=mineral_band(p*131.,footprint,.001,.012);
        let joint=abs(fract(st.y/.115)-.5)*.115;
        let seam=select(0.,1.-smoothstep(.0006,.003+footprint,joint),board);
        base*=1.+(.38*ring+.12*pores.x-.43*seam)*(1.-smoothstep(.008,.06,footprint));
        rough=clamp(rough+.12*ring+.07*pores.y,.29,.92);
        n=normalize(n+.063*pores.yzw);
    } else if k==52u || k==53u || k==54u {
        // Calendered linoleum, granular surfacing and fibrous pine.
        let lino=k==52u;
        let bark=k==54u;
        let scale=select(vec3f(18.),vec3f(17.,17.,4.),bark);
        let body=mineral_band(p*scale,footprint,.012,.12);
        let tooth=mineral_band(p*173.,footprint,.0014,.019);
        let relief=select(select(.24,.48,bark),.075,lino);
        let fleck=body.x+.72*tooth.y;
        base*=1.+relief*fleck;
        rough=clamp(rough+relief*(tooth.x+.4*body.z),.25,.98);
        n=normalize(n+relief*(body.yzw*.46+tooth.yzw));
    } else if k==32u {
        base=textureSampleGrad(painting,rock_sampler,clamp(i.surface.xy,vec2f(.001),vec2f(.999)),stx,sty).rgb;
        rough=.58;
        specular=.42;
    } else if k==33u {
        let nap=mineral_band(p*96.,footprint,.004,.026);
        let fibre=mineral_band(p*420.,footprint,.001,.006);
        let pile=select(.42,1.,rough>.72);
        // Loose wool fibres scatter toward grazing views. Filter the
        // millimetre-scale pile separately from broad brushed patches.
        let wool=rough>.9 && p.x>12. && p.x<30.55 && p.y>16. && p.y<33.3;
        if wool {
            let brushed=mineral_band(p*vec3f(9.,19.,14.),footprint,.012,.10);
            let fuzz=pow(1.-saturate(dot(n,v)),3.);
            base*=1.+.15*brushed.x+.15*fibre.y;
            base+=sqrt(base)*(.28+.13*brushed.z)*fuzz;
            specular=.42;
            n=normalize(n+.055*brushed.yzw);
        }
        base*=1.+pile*(.27*nap.x+.46*fibre.x);
        n=normalize(n+pile*(.19*nap.yzw+.33*fibre.yzw));
        rough=clamp(rough+.06*nap.x,.065,1.);
    } else if k==63u || timberPlank {
        // Saw cuts along a tapered log. Bend the fibres around branch collars.
        let st=stWood;
        let span=length(vec2f(wx.y,wy.y))+.045*footprint;
        let wash=fbm(st*vec2f(.94,7.));
        let drift=noise(st*vec2f(1.2,3.8))-.5;
        let pitch=vec2f(.76,.187);
        let cell=floor(st/pitch);
        let seed=hash(cell);
        let centre=(cell+.5+vec2f(seed-.5,hash(cell+7.)-.5)*vec2f(.53,.39))*pitch;
        let d=st-centre;
        let delta=vec2f(d.x*.55,d.y+.09*d.x);
        let radius=.004+.013*hash(cell+17.);
        let r=length(delta)/radius*(.87+.26*noise(st*46.));
        let collar=(1.-smoothstep(1.,3.,r))*smoothstep(.46,.82,hash(cell-13.));
        let core=collar*(1.-smoothstep(.55,1.05+span/radius,r));
        let scuff=fbm(st*vec2f(19.,34.))-.5;
        let t=st.y+.011*drift+.006*(wash-.5)+.0026*scuff-.64*collar*delta.y;
        let cut=.071*sin(t*13.+.21*st.x+drift*.12);
        let ring=length(vec2f(cut,.065+.009*drift+.013*sin(st.x*.71)));
        let fine=1.-smoothstep(.001,.005,span);
        let medium=1.-smoothstep(.006,.04,span);
        let phase=ring*968.+3.*noise(vec2f(ring*96.,st.x*.64))+collar*3.;
        let late=pow(.5+.5*cos(phase),4.)-.273;
        let streak=noise(vec2f(st.x*2.3,t*59.))-.5;
        let fibre=noise(vec2f(st.x*13.,t*455.))-.5;
        let split=smoothstep(.70,.94,noise(vec2f(st.x*5.,t*321.)));
        let wear=smoothstep(.31,.71,wash+.09*n.z+.17*streak*medium);
        let stain=mix(vec3f(.84,.69,.54),vec3f(.98,1.06,1.19),wear);
        let figure=(.27*streak-.42*core-.10*collar+.34*scuff)*medium;
        base*=stain*max(.14,.93+.25*drift+figure+fine*(.33*fibre-.19*late-.49*split));
        // Reconstruct the cross-grain direction even on sloping braces.
        let crossGrain=wy.x*px-wx.x*py;
        let dir=crossGrain*inverseSqrt(max(1e-22,dot(crossGrain,crossGrain)));
        n=normalize(n+dir*sign(wx.y*wy.x-wy.y*wx.x)*
            (.08*streak*medium+fine*(.16*fibre+.055*sin(phase)+.12*split)));
        rough=.70+.14*wear+.10*streak*medium+.12*fibre*fine;
        // On a cut end the length coordinate is constant. Expose growth
        // rings in the cut plane rather than stretching fibres across it.
        if abs(wx.x)+abs(wy.x)<.00001 {
            let key=hash(vec2f(floor(st.x),2.));
            let radial=length(vec2f(st.y-.04-.14*key,.155*sin(p.z*4.+key)));
            let speck=mineral_band(p*206.,footprint,.001,.012);
            let arcs=cos(735.*radial+2.*noise(uv*31.));
            base=i.albedo*vec3f(.78,.73,.65)*(.85+.19*key+.16*arcs*fine+.46*speck.r);
            rough=.89;
        }
        if timberPlank {
            let edge=min(st.y,.143-st.y);
            let bevel=(1.-smoothstep(.0005,.003+span*.47,edge))*medium;
            base*=1.-.48*bevel;
        }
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
        // Orient against the visible triangle, never the interpolated
        // normal. At silhouettes the latter can point away from the eye
        // even on a front-facing triangle. Flipping both probes sampled
        // illumination from inside the rock.
        let plane=normalize(cross(px,py));
        receiver=plane*select(-1.,1.,dot(plane,v)>=0.);
        let smooth_n=normalize(i.n);
        n=smooth_n*select(-1.,1.,dot(smooth_n,receiver)>=0.);
        // Metric sampling in world space. The volume stores a scalar and
        // its central differences. Keep the coordinates of each octave
        // unwarped so the gradient is in the same frame as the height.
        let span=max(.22*footprint,sqrt(length(cross(px,py))));
        let block=stone(p*.53);
        let patina=stone(p*1.89);
        let flake=stone(p*7.4);
        let chip=mineral_band(p*21.3,span,.024,.073);
        let crystal=mineral_band(p*59.,span,.008,.028);
        let sand=mineral_band(p*156.,span,.003,.011);
        let grit=mineral_band(p*414.,span,.001,.004);
        let dust=mineral_band(p*1037.,span,.00038,.00154);
        let grain=chip*.51+crystal*.91+sand*1.06+grit*.89+dust*.86;
        // Discontinuous tensile fractures on two sets of planes. Split
        // locations vary per plane, with natural terminations and two
        // opposing bevels on each cut. No horizontal colour courses.
        let dip=normalize(select(vec3f(.065,-.26,1.),vec3f(.62,-.21,1.),p.y>18.5));
        let crosscut=normalize(vec3f(.33,1.,-.145));
        let q=vec2f(dot(p,dip),dot(p,crosscut))*vec2f(1.64,.86);
        let offset=vec2f(hash(vec2f(floor(q.x),2.)),hash(vec2f(floor(q.y),7.)));
        let offsets=(fract(q)-.18-.64*offset)*vec2f(.61,1.163)
            +.011*(flake.rg-.5)+.004*chip.rg;
        let across=abs(offsets.y)<abs(offsets.x);
        let edge=select(offsets.x,offsets.y,across);
        let cut=select(dip,crosscut,across);
        let damage=smoothstep(0.,1.2,abs(p.y-18.5))*smoothstep(.32,.72,patina.r+.43*(flake.r-.5)+.16*grain.r);
        let radius=.0015+.003*damage;
        let aa=.5*max(abs(dot(px,cut))+abs(dot(py,cut)),.0003);
        let joint=damage*(1.-smoothstep(radius-aa,radius+aa,abs(edge)))*min(1.,radius/aa);
        let bevel=sign(edge)*damage*(1.-smoothstep(radius,.016,abs(edge)))*detail;

        // Gravity streaks remain vertical on both banks. Mist marks the
        // walls beside the falls, strongest under the spray and at the toe.
        // The sunken garden is dry behind the east wing. A low
        // elevation there is not a continuation of the upstream pool.
        let garden=p.x>15.8 && p.x<49. && p.y>33.3 && p.y<61.;
        let water=cam.sun.w+6.5*smoothstep(35.5,38.,p.y)-.223*clamp(-p.y-62.,0.,10.)
                  -2.*saturate((-p.y-72.)/58.)-.6*saturate((-p.y-130.)/20.)
                  -8.*smoothstep(150.,152.5,-p.y);
        let local=p-cam.falls[u32(p.y< -110.)].xyz;
        let spray=1.-smoothstep(3.6,8.4,length((local-vec3f(6.,3.,1.4))*vec3f(1.,1.07,.89)));
        let stain=stone(p*vec3f(2.7,2.7,.35)).r+.35*(stone(p*vec3f(12.,12.,.9)).r-.5);
        let runoff=smoothstep(.42,.66,stain+.17*grain.r)*smoothstep(.37,.72,block.r);
        let tide=select(1.-smoothstep(.08,.84,p.z-water-.64*(stain-.5)-.21*grain.r),0.,garden);
        let wet=max(tide,saturate(spray*(.6+stain+.21*grain.r)+0.98649*runoff));
        let film=select(1.-smoothstep(.018,.225,p.z-water-.19*(stain-.5)-.034*grain.r),0.,garden);
        let scoured=film*(1.-smoothstep(.033,.10,span));

        // Resolve the hard perimeter of each lichen patch while retaining
        // the mean cover of its flecks at distance. Moss prefers shelves.
        let shelf=smoothstep(.18,.86,n.z);
        let field=stone(p*3.15).r+.41*(patina.r-.5);
        let spores=field+.54*(flake.r-.5);
        let dry=1.-smoothstep(.13,.88,wet);
        // The light crust grows in patches. At close range break its
        // boundary into small lobes without turning each grain white.
        let close=1.-smoothstep(.002,.012,span);
        let colony=spores+.51*chip.r+.36*crystal.r+.19*sand.r;
        // The overhang shelters the ledge from rain. Keep mineral streaks
        // and sparse crusts near the mouths, with bare stone deeper in.
        let shelter=deck_cover(p);
        let lichen=dry*(1.-.87*shelter)*mix(.1,smoothstep(0.62,.837,mix(spores+1.3*grain.r,colony,close)),
                           1.-smoothstep(.031,.15,span));
        let moss=dry*smoothstep(0.55474,.73,.53*block.r+.47*patina.r+0.35175*shelf
                       +.21*runoff+.35*(flake.r-.5)+.49*mix(grain.r,chip.r+.69*crystal.r+.34*sand.r,close))*smoothstep(-.22,.16,n.z);
        let rust=smoothstep(0.2,.74,block.r+.33*(patina.r-.5));
        // Thin mineral inclusions follow the bed, continuing through chips.
        let cleave=stone(vec3f(dot(p,dip)*32.,p.y*4.2,p.x*5.3));
        let seam=smoothstep(.61,.79,cleave.r+.31*grain.r+.22*(patina.r-.5))
            *(1.-smoothstep(.013,.054,span));
        let ledge=mix(vec3f(.046,.042,.039),vec3f(.144,.093,.052),rust);
        let granite=mix(vec3f(.085,.087,.084),vec3f(.221,.208,.184),rust);
        let matrix=select(ledge,granite,p.x>31. && p.y> -5. && p.y<27.)*(1.-0.5004*seam);
        let quartz=smoothstep(.17,.43,grain.r)*smoothstep(.29,.72,field);
        base=mix(matrix,base,.24)*(.98+.27*(flake.r-.5)+.44*grain.r)+vec3f(.047,.045,.043)*quartz;
        let crust=mix(vec3f(.41,.386,.33),vec3f(.28,.293,.196),close*.79);
        base=mix(base,crust*(.86+.49*grain.r),lichen);
        base=mix(base,mix(vec3f(.013,.018,.005),vec3f(.087,.112,.019),
                 saturate(.44+1.49*grain.r+.32*(field-.5))),moss);
        let tuft=sand.r+.88*grit.r+.61*dust.r;
        base*=1.+close*(.14*tuft+.56*tuft*moss+.18*(patina.r-.5));
        // Water fills the smaller pores first. A thin dark film catches
        // the sky on upward-facing flints along the splash line.
        let layer=dot(p,dip)+.026*(patina.r-.5)+.012*(flake.r-.5)+.003*chip.r;
        // Sparse partings along the sedimentary bed. Vary exposure
        // independently from their strike so they taper out in patches.
        let strata=(layer+.004*crystal.r)*7.4;
        let vein=(fract(strata)-.24-.52*hash(vec2f(floor(strata),51.)))/7.4;
        let exposed=smoothstep(.47,.79,patina.r+.61*(flake.r-.5)+.37*chip.r)*close;
        let part=exposed*(1.-smoothstep(.0007,.004+span,abs(vein)));
        let lip=exposed*sign(vein)*(1.-smoothstep(.001,.009+span,abs(vein)));
        base*=1.-.58*part;
        let lens=stone(vec3f(layer*75.,p.y*3.,p.x*5.));
        let pale=smoothstep(.66,.84,lens.r+.12*grain.r+.14*(patina.r-.5))*close;
        let band=smoothstep(.38,.73,lens.r+.21*(cleave.r-.5));
        let stripe=1.-smoothstep(.0,.095+span*17.,abs(lens.r-.60));
        let ridge=(band-.5)*.16+.17*stripe;
        base=mix(base,vec3f(.25,.24,.212),.31*pale);
        base*=1.+(ridge-.05)*.55*close;
        base*=vec3f(1.045,.993,.947)*(.97+.29*(cleave.r-.5));
        base=max(vec3f(.003),base*(1.-(.86-.18*shelter)*wet)*(1.-.48*joint));
        rough=clamp(.78-.49*wet+0.34329*grain.r-.08*quartz+.09*lichen+.15*moss,.23,.97);
        rough=mix(rough,clamp(.26+.26*chip.r+.13*(patina.r-.5),.145,.4),scoured);
        specular=.64+.12*wet-.31*moss+.16*scoured;
        let relief=.24*(flake.gba-.5)+grain.gba*(1.03+.47*damage+.66*moss)
            +close*(.42*sand.gba+.74*grit.gba+.28*dust.gba);
        let g=relief*(1.-.40*wet)*(1.-.63*scoured)+cut*bevel*.79
            +dip*((lens.g-.5)*close*.115+.46*lip)
            +.40*scoured*(chip.gba+.41*crystal.gba);
        n=normalize(n*select(.58,3.5,i.surface.x<0.)+receiver);
        if i.surface.x<0. && span<.065 {
            // Reconstruct the gradient of the opposite corner weight
            // in metres. Only convex, non-coplanar edges catch a glint.
            let inv_area=1./max(1e-12,dot(cross(px,py),plane));
            let x=cross(py,plane)*inv_area;
            let y=cross(plane,px)*inv_area;
            let a=bx.x*x+by.x*y;
            let d=max(.0001,length(a));
            let angle=.020*(-i.surface.x-1.);
            let width=mix(.012,.036,wet)*clamp(.4+1.26*patina.r+.54*(flake.r-.5)+.55*grain.r,.17,1.64);
            let band=1.-smoothstep(0.,width+.5*span,i.model_xy.x/d);
            n=normalize(n-a/d*min(1.3,angle)*band*(1.-smoothstep(.009,.065,span)));
        }
        n=normalize(n-(g-n*dot(n,g)));
    } else if k==22u {
        if retaining {base=vec3f(.072,.065,.056);}
        // Split stone on the plinth and den. Keep the grain within each
        // masonry course, with finer fractures across the cleavage planes.
        if (retaining || i.surface.x>.85) && axis.z<.7 {
            // Dry-laid plinth. Split each metre-scale span into two
            // unequal stones, with independent offsets in each course.
            let grain=stone(p*52.);
            let joint_uv=uv+.014*(grain.rg-.5)*detail;
            let strip=floor(joint_uv.y/.58);
            let height=.21+.16*hash(vec2f(strip,5.));
            let y=joint_uv.y-.58*strip;
            let upper=y>height;
            let row=strip*2.+f32(upper);
            let span=1.48+.46*hash(vec2f(row,8.));
            let x=joint_uv.x+1.8*hash(vec2f(row,17.));
            let col=floor(x/span);
            let u=x-span*col;
            let split=span*(.31+.38*hash(vec2f(col,row)));
            let right=u>split;
            let key=vec2f(2.*col+f32(right),row);
            let shade=hash(key+19.);
            let extent=vec2f(select(split,span-split,right),select(height,.58-height,upper));
            let inside=vec2f(u-select(0.,split,right),y-select(0.,height,upper));
            let edge=min(inside,extent-inside);
            let d=min(edge.x,edge.y);
            let gap=(1.-smoothstep(.002,.007+footprint,d))*min(1.,.011/footprint);
            let bevel=(1.-smoothstep(.003,.016+.016*grain.r+footprint,d))*detail;
            let outward=sign(inside-.5*extent);
            let along=select(vec3f(1.,0.,0.),vec3f(0.,1.,0.),axis.x>axis.y);
            let lip=select(vec3f(0.,0.,outward.y),along*outward.x,edge.x<edge.y);
            let offset=shade*31.;
            let rift=stone(p*vec3f(6.,6.,14.)+offset);
            let grit=stone(p*221.+rift.r);
            let fine=1.-smoothstep(.0015,.009,footprint);
            let tone=mix(vec3f(.78,.86,.95),vec3f(1.32,1.21,1.10),shade);
            let fleck=.66*(grain.r-.5)*detail+1.34*(grit.r-.5)*fine;
            base*=tone*(1.-.73*gap)*max(.24,1.+.55*(rift.r-.5)+fleck);
            let tilt=.32*(rift.gba-.5)+.46*detail*(grain.gba-.5)+.64*fine*(grit.gba-.5);
            n=normalize(n+.72*bevel*lip+tilt-n*dot(n,tilt));
            rough=.82+.13*(rift.r-.5)+.11*(grain.r-.5)*detail;
        } else {
            let q=uv+p.z*.013;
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
        }
    } else if k==34u {
        let grit=mineral_band(p*114.,footprint,.003,.025);
        let stone=mineral_band(p*38.,footprint,.009,.065);
        let center=select(-1.+.16*max(0.,p.x-75.),3.+min(28.,p.x-100.)*5./28.,p.x>=100.);
        let tyre=exp(-4.*pow(abs(abs(p.y-center)-1.24),2.));
        // The drain at the portal separates the asphalt from the poured ramp.
        if p.x<79.2 {
            let pour=fbm(p.xy*1.37);
            let broom=mineral_band(p*vec3f(195.,14.,32.),footprint,.002,.011);
            let joint=abs(fract((p.x-60.)/4.8+.5)-.5)*4.8;
            let seam=1.-smoothstep(.002,.004+footprint,joint);
            let wear=1.-.17*tyre-.51*seam*(1.-smoothstep(.01,.065,footprint));
            base=vec3f(.162,.161,.155)*wear*(1.-.68*exp(-3.2*max(0.,2.9-abs(p.y-center))))*(.87+.26*pour+.45*stone.r+.69*grit.r+.47*broom.r);
            n=normalize(n+.29*broom.gba);
        } else {
            base*=max(.28,1.+.56*stone.r+1.67*grit.r-.17*tyre+.21*(fbm(p.xy*1.8)-.5));
        }
        n=normalize(n+.21*grit.gba+.14*stone.gba);
        rough=.78-.19*tyre;
    } else if k==45u || k==46u {
        let along=select(vec3f(0.,0.,1.),vec3f(1.,0.,0.),axis.z>.5 || k==46u);
        let across=cross(along,n);
        let q=vec2f(dot(p,across),dot(p,along));
        let curl=noise(q*vec2f(11.,1.7));
        let grain=fbm(q*vec2f(43.,2.6)+curl*.76);
        let fibre=mineral_band(vec3f(q.x*375.+grain*7.,q.y*6.,3.),footprint,.001,.009);
        let edge=min(i.surface.x,i.surface.y-i.surface.x);
        let bevel=(1.-smoothstep(.0005,.003+footprint*.47,edge))*(1.-smoothstep(.006,.035,footprint));
        base*=max(.25,.78+.44*grain+.68*fibre.r)*(1.-.58*bevel);
        let pitch=select(1.,-1.,dot(across,vec3f(1.))<0.);
        n=normalize(n+across*(.15*fibre.g+.39*pitch*bevel*sign(i.surface.x-.5*i.surface.y)));
        rough=.65+.09*fibre.r+.12*grain;
    } else if k==43u {
        let q=vec2f(select(p.x,p.y,axis.x>.5),p.z);
        let warp=noise(q*vec2f(6.,.93));
        let rings=fbm(q*vec2f(27.,1.3)+.91*warp);
        let grain=mineral_band(vec3f(q.x*514.+rings*8.,q.y*9.,4.),footprint,.001,.007);
        let fibre=mineral_band(vec3f(q.x*164.,q.y*4.,1.),footprint,.003,.029);
        let light=.54+.84*rings+.93*fibre.r+.91*grain.r;
        let foot=smoothstep(.90,1.39,p.z);
        base*=max(.22,light)*(.58+.42*foot);
        n=normalize(n+vec3f(n.y,-n.x,0.)*(.31*fibre.g+.23*grain.g));
        rough=.79+.12*fibre.r;
    } else if k==50u {
        // Compacted fines in the centre, angular wash gravel and duff on the shoulders.
        let soil=fbm(p.xy*.85);
        let drift=noise(p.xy*5.3);
        let margin=smoothstep(.61,1.29,abs(i.surface.x)+.52*(drift-.5)+.79*(soil-.5));
        let major=select(py,px,length(px)>length(py));
        let minor=max(.25*footprint,length(cross(px,py))/max(footprint,.00001));
        var grain=vec4f(0.);
        if minor<.022 {
            for(var tap=0;tap<3;tap++){
                grain+=mineral_band((p+major*((f32(tap)-1.)*.33))*118.,minor,.002,.022)/3.;
            }
        }
        let bed=mineral_band(p*28.,footprint,.007,.067);
        let chips=mineral_band(p*314.,footprint,.001,.009);
        let colour=mix(i.albedo,vec3f(.06,.032,.014),margin);
        base=colour*max(.32,.53+.78*soil+.26*drift+.7*bed.r+1.54*grain.r+1.26*chips.r);
        if footprint<.018 {
            let stone=cobble(p.xy*62.+bed.gb);
            let mask=smoothstep(.17,.64,drift+grain.r*.53);
            base=mix(base,stone,(.49+.31*margin)*mask*(1.-smoothstep(.004,.018,footprint)));
            let straw=pine_litter(p.xy*12.,12.*footprint);
            base=mix(base,vec3f(.206,.112,.04),straw.x*(.23+.75*margin));
        }
        if footprint<.09 {
            let grit=mineral_band(p*53.,footprint,.009,.053);
            base*=max(.43,1.+.78*grit.r);
            base=leaf_fall(base,p.xy,(margin-1.)*.86,px.xy,py.xy);
            base=leaf_fall(base,p.xy+45.2,(margin-1.)*1.7,px.xy,py.xy);
        }
        let tilt=.14*bed.gba+.45*grain.gba+.31*chips.gba;
        n=normalize(n+tilt-n*dot(tilt,n));
        rough=.84+.1*grain.r-.07*soil;
        specular=.41;
    } else if k==41u || k==42u || k==47u {
        let bed=stone(p*vec3f(3.,6.,9.));
        let layer=mineral_band(p*vec3f(8.,24.,14.)+bed.rgb,footprint,.012,.11);
        let grain=mineral_band(p*92.,footprint,.003,.028);
        let crystal=mineral_band(p*410.,footprint,.0007,.006);
        let seam=smoothstep(.68,.91,bed.g+.36*layer.r);
        base*=max(.32,.67+.60*bed.r+.47*layer.r+.91*grain.r+1.4*crystal.r+.42*seam);
        let tilt=.135*layer.gba+.31*grain.gba+.46*crystal.gba;
        n=normalize(n+tilt-n*dot(n,tilt));
        rough=.76+.10*grain.r+.08*bed.g;
        specular=.52;
        if k==47u {
            // Signed face coordinates give each block its own split and joint.
            let section=1.-abs(i.surface.xy);
            let joint=1.-smoothstep(.005,.075+.18*uv_span,min(section.x,section.y)+.13*layer.r);
            base*=(.86+.67*layer.r+.16*grain.r)*(1.-.48*joint);
            n=normalize(n+vec3f(0.,i.surface.x,i.surface.y)*joint*.19);
            rough=.85;
        }
        if k==42u {
            // Signed U runs outwards from the centre joint on either slab.
            // Filter each joint across its own width, even at grazing incidence.
            let slab=abs(i.surface.xy);
            let dist=min(slab,1.-slab);
            let span=max(abs(stx)+abs(sty),vec2f(.00001));
            let bite=(.003+.007*smoothstep(.08,.26,grain.r+layer.r));
            let lip=vec2f(bite,bite*1.75);
            let line=clamp((lip-dist)/span+.5,vec2f(0.),vec2f(1.));
            let bevel=max(line.x,line.y);
            let seed=hash(i.albedo.rg*397.);
            let q=vec2f(p.x+seed*16.,p.y+mix(-.32,.32,seed)*p.x);
            let split=mineral_band(vec3f(q*vec2f(3.,19.),seed*53.)+1.6*bed.rgb,footprint,.008,.062);
            let fleck=mineral_band(p*59.+split.rgb,footprint,.006,.029);
            let mica=smoothstep(.045,.085,split.r+.4*fleck.r);
            let rain=fbm(p.xy*.62+.43*bed.gb);
            let verge=smoothstep(.68,1.,slab.x+.24*(rain-.5));
            let wet=smoothstep(.52,.86,rain+.11*verge+.24*bevel);
            let tilt=.26*split.gba+.33*fleck.gba;
            n=normalize(n+tilt-n*dot(n,tilt));
            // Split quartzite carries broad bedding and fine mica. Keep
            // the contrasts of the crushed aggregate out of the cut face.
            base=i.albedo*max(.51,.97+.082*mica+.28*split.r+.33*fleck.r+.4*grain.r+1.16*crystal.r);
            n=normalize(mix(i.n,n,.52));
            base*=(1.-.59*bevel-.18*wet)*(1.-.14*verge*rain);
            rough-=.14*wet+.07*mica;
            if footprint<.075 {
                base=leaf_fall(base,p.xy,verge-1.6,px.xy,py.xy);
            }
            if footprint<.014 {
                let litter=pine_litter(p.xy*16.,footprint*16.);
                base=mix(base,vec3f(.146,.078,.026),litter.x*(.1+.7*wet)*(1.-smoothstep(.004,.014,footprint)));
            }
        }
    } else if k==35u {
        // Split slate. Bedding follows the long edge, with shallow steps
        // where the face breaks along a different mineral layer.
        let bed=stone(p*vec3f(2.,2.,7.));
        let q=p*vec3f(9.,9.,26.)+2.4*bed.rgb;
        let rift=mineral_band(q,footprint,.01,.072);
        let flake=mineral_band(p*vec3f(54.,54.,86.)+1.3*rift.rgb,footprint,.004,.031);
        let grit=mineral_band(p*218.,footprint,.001,.012);
        let layer=smoothstep(.06,.14,rift.r+.38*flake.r);
        base*=max(.32,.97+.29*(bed.r-.5)+.09*layer+.24*rift.r+.6*flake.r+1.2*grit.r);
        let slope=.26*rift.gba+.52*flake.gba+.59*grit.gba;
        n=normalize(n+slope-n*dot(n,slope));
        rough=.78-.14*layer+.13*flake.r;
    } else if k==39u {
        let grain=mineral_band(p*338.,footprint,.001,.006);
        base*=max(.32,.94+1.73*grain.r);
        n=normalize(n+.64*grain.gba);
        rough=.84+.21*grain.r;
    } else if k==38u {
        let leaf=mineral_band(p*264.,footprint,.001,.009);
        let tuft=mineral_band(p*71.,footprint,.004,.031);
        let tip=smoothstep(.12,.59,n.z+tuft.r-.38);
        base*=max(.21,.57+.48*tip+.69*tuft.r+1.34*leaf.r);
        n=normalize(n+.74*tuft.gba+leaf.gba);
        rough=.92+.16*tuft.r;
        specular=.24;
    } else if k==31u {
        let fault=stone(p*vec3f(9.,9.,21.));
        let chip=mineral_band(p*70.,footprint,.004,.028);
        let flake=mineral_band(p*210.,footprint,.001,.009);
        let moss=smoothstep(.53,.79,fault.r+.23*chip.r+.11*n.z);
        base=mix(base,vec3f(.024,.032,.008),moss*.79)*max(.19,.47+.92*fault.r+1.11*chip.r+1.23*flake.r);
        n=normalize(n+.47*(fault.gba-.5)+.81*chip.gba+.6*flake.gba);
        rough=.92;
        specular=.31;
    } else if k==30u {
        let flake=mineral_band(p*97.,footprint,.004,.023);
        let grain=mineral_band(p*262.,footprint,.001,.008);
        let split=stone(p*6.5);
        base*=max(.35,.73+.54*split.r+.83*flake.r+1.1*grain.r);
        n=normalize(n+.35*flake.gba+.54*grain.gba);
        rough=.74+.14*flake.r;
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
            let growth=clamp((base.g/max(variation,.1)-.061)/.091,0.,1.);
            let dry=smoothstep(.25,.88,fbm(p.xy*.26)+.39*(noise(p.xy*2.6)-.5));
            let sward=fbm(.086*p.xy+.44*coarse);
            let straw=smoothstep(.46,.98,.58*dry+.42*sward);
            let field=mix(vec3f(.052,.062,.012),vec3f(.014,.032,.008),growth);
            base=mix(field,vec3f(.085,.071,.019),.58*straw)
                *(.41+.48*sward+.51*cloud+.48*(grit-.5)*detail);
            specular=.21;
            rough=.94;
        }
        if k==6u && n.z<.7 && i.surface.y<.5 {
            base=mix(base,vec3f(.15,.147,.138)*(.36+cloud),1.-smoothstep(.25,.7,n.z));
        }
        var forest_weight=i.surface.y;
        if k==6u && p.x>30. && p.x<154. && p.y> -1. && p.y<30. {
            let before=base;
            let radius=distance(p.xy,vec2f(62.,13.));
            let fork=sin(3.14159265*saturate((p.x-96.)/48.));
            let across=abs(p.y-13.+.101*max(0.,p.x-88.5)-6.55*fork*fork);
            let branch=3.+min(28.,p.x-100.)*5./28.;
            let throat=max(max(126.-p.x,p.x-144.),max(branch-3.15-p.y,p.y-(13.-.101*(p.x-88.5)+6.55*fork*fork+3.16)));
            let shoulder=min(max(across-3.16,69.-p.x),throat);
            let rim=min(max(radius-10.5,4.45-radius),shoulder);
            forest_weight*=smoothstep(.02,.24,rim);
            let grit_band=mineral_band(p*126.,footprint,.002,.019);
            let stone_band=mineral_band(p*38.,footprint,.009,.048);
            let dapple=fbm(p.xy*1.3);
            let cover=smoothstep(.29,.83,dapple+.51*stone_band.r+.21*(cloud-.5));
            let moss=mix(vec3f(.017,.014,.008),vec3f(.061,.072,.014),cover);
            let cushion=stone(p*9.);
            n=normalize(n+.41*(cushion.gba-.5)+.48*stone_band.gba);
            specular=.29;
            base=mix(base,moss*(.29+.63*cloud+.62*cushion.r+.85*grit_band.r),max(1.-smoothstep(3.,6.,rim),smoothstep(31.,34.,p.x)*(1.-smoothstep(17.,21.,abs(p.y-11.)))));
            if rim<.18 {
                let grime=smoothstep(-.4,-.11,rim+.36*(cloud-.5)+.18*stone_band.r);
                // The foreshortened axis can span many stones while the cross
                // axis still resolves grit. Integrate four taps along the long axis.
                let major=select(py,px,dot(px,px)>dot(py,py));
                let minor=max(length(cross(px,py))/max(.00001,footprint),footprint*.25);
                var gravel=vec4f(0.);
                if minor<.022 {
                    for(var j=0;j<4;j++){
                        gravel+=.25*mineral_band((p+major*(.25*f32(j)-.375))*112.,minor,.003,.022);
                    }
                }
                let aggregate=.35*stone_band+1.02*gravel;
                let filler=mineral_band(p*16.,footprint,.02,.11);
                let rut=exp(-3.*pow(abs(across-1.01),2.))*smoothstep(72.,78.,p.x);
                let wear=fbm(p.xy*vec2f(.27,1.6)+.48*cloud);
                let binder=vec3f(.044,.041,.037)*(.72+.26*dapple+.28*wear+.19*(coarse-.5)-.105*rut);
                var road=binder*max(.34,1.+.18*filler.r+.86*aggregate.r+1.85*max(0.,aggregate.r-.15));
                road=mix(road,vec3f(.062,.041,.023)*(.23+1.65*grit),grime*.85);
                if grime>.03 && footprint<.022 {
                    let litter=pine_litter(p.xy*13.,footprint*13.);
                    road=mix(road,vec3f(.18,.092,.033),grime*litter.x);
                }
                let margin=rim+select(0.,.125,radius<6.);
                if footprint<.22 {
                    let flecks=leaf_fall(road,p.xy,margin,px.xy,py.xy);
                    road=mix(flecks,road,smoothstep(.092,.22,footprint));
                }
                road*=1.-.46*exp(-abs(margin)*14.);
                base=mix(road,base,smoothstep(-.04,.12,rim+.12*(dapple-.5)));
                n=normalize(vec3f(0.,0.,1.)+.49*aggregate.gba);
                rough=.81+.12*aggregate.r-.1*rut;
                specular=.45;
            }
            let inside=smoothstep(30.,32.,p.x)*(1.-smoothstep(145.,154.,p.x))
                *smoothstep(-1.,2.,p.y)*(1.-smoothstep(26.,30.,p.y));
            base=mix(before,base,inside);
        }
        // At the upper bank the site mask intentionally stops short
        // of the drop. Thin humus and moss remain in protected pockets.
        let bank=p-cam.falls[0].xyz;
        if k==6u && bank.z>6.35 && bank.z<11.5 && abs(bank.x-6.)<12. && abs(bank.y-10.)<24. {
            let rim=smoothstep(6.35,7.46,bank.z)*(1.-smoothstep(10.5,11.5,bank.z))
                *(1.-smoothstep(9.,12.,abs(bank.x-6.)))*(1.-smoothstep(20.,24.,abs(bank.y-10.)));
            let slope=saturate(abs(i.n.z));
            let margin=1.-smoothstep(.70,1.,i.surface.y);
            let cover=rim*max(margin,1.-smoothstep(.61,.92,slope));
            let pockets=stone(p*3.6);
            let crumb=mineral_band(p*43.,footprint,.009,.036);
            let fibre=mineral_band(p*167.,footprint,.002,.009);
            let relief=crumb+.86*fibre;
            let pattern=pockets.r+.32*(cloud-.5)+.39*relief.r;
            let moss=smoothstep(.40,.78,pattern+.19*(slope-.42));
            let dirt=mix(vec3f(.043,.026,.013),vec3f(.119,.081,.041),cloud);
            let soil=mix(dirt,vec3f(.052,.070,.020),moss);
            let bed=mix(vec3f(.071,.058,.045),soil,smoothstep(.13,.51,slope+.39*(pattern-.5)));
            base=mix(base,bed*max(.21,.95+1.06*relief.r+.49*(pockets.r-.5)),cover);
            if footprint<.008 {
                let litter=pine_litter(p.xy*19.,footprint*19.);
                let straw=mix(vec3f(.05,.028,.012),vec3f(.21,.114,.038),litter.y/max(.001,litter.x));
                base=mix(base,straw,saturate(litter.x)*cover*slope*(1.-smoothstep(.003,.008,footprint)));
            }
            n=normalize(n+cover*(.21*(pockets.gba-.5)+.87*relief.gba));
            rough=mix(rough,.93,cover);
            specular=mix(specular,.21,cover);
        }
        // When needles and leaves no longer resolve, retain the diffuse
        // soil and moss response. The generic base used to pick up a
        // bright sky reflection as the litter faded out.
        if k==6u && forest_weight>0. && footprint>.075 {
            let wood=forest_weight*smoothstep(.43,.84,abs(i.n.z))*smoothstep(.075,.19,footprint);
            let moss=smoothstep(.26,.7,coarse+.67*(cloud-.5));
            let soil=mix(vec3f(.056,.032,.012),vec3f(.044,.064,.012),moss);
            base=mix(base,soil*clamp(.36+1.26*cloud,.62,1.42),.91*wood);
            specular=mix(specular,.17,wood);
            rough=mix(rough,.95,wood);
        }
        // Layer forest litter last so the verge tint cannot erase it.
        if k==6u && forest_weight>0. && footprint<.19 {
            let span=max(footprint*.3,length(cross(px,py))/max(.00001,footprint));
            let wood=forest_weight*smoothstep(.43,.84,abs(i.n.z))*(1.-smoothstep(.09,.19,footprint));
            let roots=stone(p*3.3);
            let mat=mineral_band(p*15.+2.6*roots.gba,span,.021,.11);
            let clods=mineral_band(p*48.+1.9*mat.gba,span,.006,.035);
            let fibre=mineral_band(p*vec3f(126.,189.,103.),span,.002,.011);
            let speck=mineral_band(p*390.,span,.0007,.004);
            let tuft=.39*mat.r+.43*clods.r+.61*fibre.r+.66*speck.r;
            let growth=smoothstep(.34,.67,.67*roots.r+.33*coarse+.33*(cloud-.5)+.51*tuft);
            let loam=mix(vec3f(.033,.017,.008),vec3f(.109,.069,.032),saturate(.4+.85*mat.r+.7*clods.r));
            let cushion=mix(vec3f(.021,.034,.009),vec3f(.092,.108,.024),saturate(.34+1.8*tuft+.43*(coarse-.5)));
            let soil=mix(loam,cushion,growth)*clamp(1.+1.63*tuft,.26,1.94);
            base=mix(base,soil,wood*.88);
            n=normalize(n+wood*(.32*mat.gba+.76*clods.gba+.96*fibre.gba+.8*speck.gba));
            if span<.015 {
                let width=max(.00032,.55*span);
                let rot=mat2x2f(.8,.6,-.6,.8);
                let needles=pine_litter(p.xy*13.,width*13.)+pine_litter(p.xy*31.+.49,width*31.)+pine_litter(rot*p.xy*22.,width*22.)
                    +pine_litter(p.yx*29.+.18,width*29.);
                let straw=mix(vec3f(.066,.029,.009),vec3f(.32,.158,.042),needles.y/max(.001,needles.x));
                let weight=wood*(1.-smoothstep(.005,.015,span));
                base=mix(base,straw,saturate(needles.x)*weight*(1.-.66*growth));
                base=mix(base,leaf_fall(base,p.xy,0.,px.xy,py.xy),weight*.65);
            }
            rough=mix(rough,.91+.13*tuft,wood);
            specular=mix(specular,.24,wood);
        }
        if k==6u && p.x>15.5 && p.x<48.5 && p.y>33.29 && p.y<60.5 {
            let cushion=stone(p*4.3);
            let fleck=mineral_band(p*75.,footprint,.003,.032);
            let mat=clamp(.38+.78*cloud+.38*(cushion.r-.5)+.95*fleck.r,0.,1.4);
            let turf=mix(vec3f(.074,.083,.021),vec3f(.035,.055,.016),coarse);
            let soil=mix(vec3f(.048,.029,.012),vec3f(.034,.051,.009),smoothstep(.3,.65,cushion.r));
            let bed=smoothstep(-6.11,-5.63,p.z);
            base=mix(turf,soil,bed)*mat;
            specular=.11;
            rough=.94;
            n=normalize(n+.41*fleck.gba+.27*(cushion.gba-.5));
        }
        if (k==6u || k==25u) && abs(p.y-96.)<28. && abs(p.x+14.)<32. {
            // A porous mat of moss and thatch masks grazing sky glints.
            let growth=fbm(p.xy*1.76);
            let moss=mix(vec3f(.047,.056,.012),vec3f(.136,.168,.037),growth);
            let margin=min(28.-abs(p.y-96.),32.-abs(p.x+14.));
            let cover=smoothstep(0.,5.,margin)*smoothstep(-1.5,-1.23,p.z)
                *select(forest_weight,1.,k==25u);
            base=mix(base,moss*(.42+.97*cloud+.32*(grit-.5)),cover*.59);
            specular*=1.-.92*cover;
            rough=mix(rough,.96,cover);
        }
    } else if k==29u {
        // Local across-blade and stem-to-tip coordinates travel with the
        // shoot. Fade venation by its actual spacing, including foreshortening.
        let st=i.surface.xy;
        let u=abs(st.x);
        let h=st.y;
        let phase=i.model_xy*3.17;
        let back=dot(i.n,v)<0.;
        let age=noise(phase+vec2f(.37,7.7));
        let mottling=noise(st*vec2f(2.9,5.7)+phase);
        let span=max(abs(stx),abs(sty));
        let detail_leaf=1.-smoothstep(.15,.59,dot(span,vec2f(2.6,6.9)));
        let pore=1.-smoothstep(.27,1.14,dot(span,vec2f(19.,38.)));
        let cells=noise(st*vec2f(19.,38.)+9.*phase);
        let skin=(noise(st*vec2f(48.,92.)+phase)-.5)
            *(1.-smoothstep(.35,1.28,dot(span,vec2f(48.,92.))));
        let chord=(5.9+age)*h-1.17*u-.74*u*u+.105*sign(st.x)+.22*mottling;
        let r=fract(chord)-.5;
        // A thin midrib can remain visible on a foreshortened blade
        // after the smaller veins have filtered out.
        let width=.047-.025*h;
        let rib=(1.-smoothstep(.0,width+.59*span.x,u))*width/max(width,.57*span.x);
        let taper=1.-smoothstep(.08,.30,span.x);
        let side=(1.-smoothstep(.006,.066,abs(r)))*(1.-.56*u)*detail_leaf;
        // Small connecting veins run between adjacent secondary ribs.
        let net=(8.5+1.9*age)*u+1.6*h+.42*cells+.48*mottling-.64*abs(r)+.23*noise(vec2f(6.*u,floor(chord)));
        let lace=(1.-smoothstep(.014,.15,abs(fract(net)-.5)))*pore;
        let pigment=smoothstep(.26,.84,.49*age+.32*mottling+.19*h+.12*(cells-.5)*pore);
        let tint=mix(vec3f(.30,.56,.56),vec3f(1.33,1.15,.71),pigment);
        let fleck=smoothstep(.86,.98,cells+.12*(mottling-.5))*pore;
        base*=tint*(.79+.42*mottling+.28*(cells-.5)*pore);
        base=mix(base,vec3f(.23,.154,.033),fleck*.26);
        let furrow=cos(6.283*r)*detail_leaf;
        base*=1.+.48*side+.14*lace-.060*furrow+.37*skin;
        base*=select(vec3f(.92,.95,.93),vec3f(.88,1.02,1.43),back);
        base=mix(base,vec3f(.31,.344,.079),.41*rib*taper);
        // Differentiate the rib across the leaf in the deformed frame.
        let lateral=px*sty.y-py*stx.y;
        let across=lateral*sign(stx.x*sty.y-sty.x*stx.y)*inverseSqrt(max(1e-15,dot(lateral,lateral)));
        let roll=sin(cam.eye.w*8.1+dot(p,vec3f(6.3,5.4,2.1)));
        n=normalize(n+across*(-.071*n.z*roll+sign(st.x)*rib*taper*.24+sign(r)*side*.16+(.5-cells)*.33*pore+.28*skin+.091*sin(6.283*r)*detail_leaf));
        rough=select(.39,.57,back)+.14*age+.11*fleck-.07*rib+.14*(cells-.5)*pore+.14*skin;
        specular=.40+.12*pigment;
    } else if k==3u || k==10u {
        if k==10u || (base.g>base.r && cam.plane.z>0.) {
            base*=mix(vec3f(.68,.79,.77),vec3f(.94,.79,.95),smoothstep(.47,.91,noise(p.xy*1.1)));
        }
        if k==3u && base.r>base.g {
            // The small branch moves with the shoot. Keep its fibres
            // attached to the original cross-section while it sways.
            let bark=i.model_xy;
            let grain=noise(bark*239.);
            let near=1.-smoothstep(.001,.004,footprint);
            base*=.62+.69*noise(bark*38.)+.61*(grain-.5)*near;
            if p.x>31. && p.x<148. && p.y> -5. && p.y<27. && i.albedo.r>.14 && i.albedo.g>i.albedo.b {
                // Silver birch lenticels and old scars on the main stem.
                let marks=noise(vec2f((bark.x+bark.y)*13.,p.z*85.));
                let plate=stone(p*vec3f(14.,14.,6.));
                let scar=smoothstep(.69,.83,plate.r+.23*(marks-.5));
                let stripe=smoothstep(.69,.85,marks)*(1.-smoothstep(.009,.038,footprint));
                base=vec3f(.49,.46,.397)*(.76+.46*plate.r)*(1.-.91*scar)*(1.-.8*stripe);
                n=normalize(n+.27*(plate.gba-.5));
            }
            rough=.78;
            specular=.29;
        }
        if k==10u {
            let blade=i.surface.xy;
            let ribs=1.-smoothstep(.12,.72,max(abs(stx.x),abs(sty.x)));
            let flank=noise(blade*vec2f(5.8,2.)+i.model_xy);
            let stripe=1.-smoothstep(.025,.19,abs(blade.x));
            base*=.87+.22*blade.y+ribs*(.29*stripe+.36*(flank-.5));
            rough=.61+.13*flank;
        } else {
            let fine=noise(uv*32.);
            base*=.76+.42*noise(uv*4.)+detail*(fine-.5)*.42;
        }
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
    let inDen=cam.plane.z>0. && p.z>=-9.79 && p.z< -5.14 &&
        p.x> -29.45 && p.x< -6.62 && p.y> -33.85 && p.y<11.91;
    let apparatus=inDen && p.z> -9.765 && p.z< -7.35 && p.x< -8.25;
    if apparatus && k==0u && metal>.92 && rough<.15 {
        // Fine grip cut on the bright chrome bars. Fold subpixel
        // grooves into roughness as soon as the pitch is unresolved.
        let resolved=1.-smoothstep(.00042,.0012,footprint);
        let teeth=cos(3200.*(uv.x+uv.y))*cos(3200.*(uv.x-uv.y));
        rough=.24+.065*resolved*teeth;
        base*=.92+.08*resolved*teeth;
    }
    if apparatus && k==0u && metal<.2 && base.r<.06 {
        let fine=1.-smoothstep(.001,.006,footprint);
        let grain=noise(uv*410.);
        let worn=noise(uv*5.1);
        base*=.96+.16*worn+.15*fine*(grain-.5);
        rough=mix(rough,.53+.10*worn+.08*fine*(grain-.5),.46);
    }
    if apparatus && k==9u && i.albedo.r>.4 && i.albedo.g<.05 {
        // Dyed upholstery has a smooth top coat over a fine embossed grain.
        let grain=1.-smoothstep(.001,.005,footprint);
        let pore=vec2f(noise(uv*470.),noise(uv*513.+3.))-.5;
        base=i.albedo*vec3f(.61,.65,.69)*(.91+.18*noise(uv*6.)+.10*grain*pore.y);
        rough=.54+.12*pore.x*grain;
        n=normalize(n+.105*grain*select(vec3f(0.,pore),vec3f(pore,0.),axis.z>.7));
    }
    let sun=cam.sun.xyz;
    if k==0u || k==9u {
        rough=sqrt(sqrt(min(1.,rough*rough*rough*rough+variance)));
    }
    // A thin leaf is lit on both sides. A camera-facing normal can
    // push a backlit leaf behind its own shadow and into the soil.
    let foliage=k==10u || k==29u || (k==3u && i.albedo.g>i.albedo.r);
    var sun_visibility=0.;
    if cam.plane.z>0. {
        if all(abs(p-vec3f(21.,4.,2.5))<vec3f(10.,14.,3.)) && k!=3u && k!=10u && k!=11u && k!=29u {
            sun_visibility=hall_sun(p,receiver);
        } else if foliage || k==38u || k==39u {
            sun_visibility=visibility(p,sun);
        } else if k==6u && footprint>.085 {
            let wide=visibility(p,receiver);
            sun_visibility=wide;
            if footprint<.14 {
                sun_visibility=mix(sun_disk(p,n),wide,smoothstep(.085,.14,footprint));
            }
        } else if k==1u && on_bridge(p.xy) && receiver.z>.95 && abs(p.z-bridge_height(p.xy))<.02 {
            sun_visibility=sun_disk(p,receiver);
        } else if k==12u || k==6u || k==22u {
            sun_visibility=sun_disk(p,select(n,receiver,k==12u || k==27u));
        } else {
            sun_visibility=visibility(p,select(n,receiver,k==27u));
        }
    }
    sun_visibility=pond_sun(p,select(receiver,sun,foliage),sun_visibility);
    if k==12u && sun_visibility>.01 && cam.plane.z>0. {
        let id=u32(p.y< -110.);
        sun_visibility*=water_light(p-cam.falls[id].xyz,id);
    }
    let solar=transmission(p);
    let sunlit=sun_visibility*smoothstep(-.015,.10,sun.z)*solar;
    let direct=light_color()*sunlit*select(2.27,1.66,cam.plane.z>0. && (k==12u || k==6u || k==27u || k==10u))*daylight_gain();
    let nv=clamp(dot(n,v),.02,1.);
    let diffuse=max(dot(n,sun),0.);
    let wing=smoothstep(-36.,-32.,p.x)*(1.-smoothstep(-7.,-6.38,p.x))*smoothstep(-46.,-43.,p.y)*(1.-smoothstep(13.,17.,p.y))*(1.-smoothstep(4.,5.9,p.z));
    let up=n.z*.5+.5;
    var access=1.;
    var indirect=vec3f(0.);
    if cam.plane.z>0. && (wing<.1) {
        let probe=select(n,receiver,k==12u || k==27u);
        access=openness(p,select(probe,vec3f(0.,0.,1.),foliage || k==38u || k==39u));
        if distance(p,vec3f(-20.,96.,1.))<8. && !foliage {
            access=bath_sky(p,receiver);
        }
        let pool=(1.-smoothstep(0.,6.,abs(p.z-cam.sun.w)))*(1.-up);
        let opposite=max(0.,-dot(n.xy,sun.xy));
        indirect=(vec3f(.117,.104,.086)*(.25+opposite*solar)+vec3f(.031,.082,.096)*pool)
            *daylight()*smoothstep(.0,.54,access);
    }
    // Contact falloff around supports below the 37.5 cm voxel spacing.
    if k==30u {
        let dy=abs(p.y-11.29);
        let pier=length(max(abs(vec2f(p.x-31.98,dy-2.16))-vec2f(1.44,.16),vec2f(0.)));
        let seat=length(max(abs(vec2f(p.x-37.,dy-4.76))-vec2f(1.34,.295),vec2f(0.)));
        access*=1.-.72*exp(-8.*min(pier,seat));
    }
    // Diffuse light from the cloud deck replaces a portion of the
    // solar beam, with a more neutral spectrum than open blue sky.
    let cloud_fill=mix(vec3f(.89,.994,1.15),vec3f(.46,.67,1.),solar);
    let sky_fill=cloud_fill*up*access;
    let ground_fill=vec3f(.18,.175,.15)*(1.-up)*(.17+.83*access);
    let dusk_fill=mix(vec3f(1.),vec3f(.56,.72,1.),twilight());
    let outside=((sky_fill+ground_fill)*(.02+.71*daylight())+indirect)*daylight_gain()*dusk_fill
        +path_light(p,n)+falls_spots(p,n);
    let spill=exp(-abs(p.x+6.45)*.30)*daylight();
    let bounce=vec3f(.41,.36,.32)*(.76+.48*up)+vec3f(.68,.70,.71)*spill*(.43+max(n.x,0.));
    var ambient=select(cam.ambient.rgb,mix(outside,bounce,wing),cam.plane.z>0.);
    if inDen {
        // Integrate the visible river opening from sill to head. The
        // apparent height contracts with distance from the glazing.
        let depth=max(.32,-6.45-p.x);
        let upper=normalize(vec2f(depth,-7.17-p.z));
        let lower=normalize(vec2f(depth,-8.82-p.z));
        let extent=max(.0,upper.y-lower.y);
        let aperture=normalize(vec3f(upper.x+lower.x,0.,upper.y+lower.y));
        let facing=max(0.,dot(n,aperture));
        let oak=exp(-.39*max(0.,11.8-p.y))*saturate(n.y+.15);
        let returnLight=vec3f(.32,.278,.236)*(.54+.68*up)
            +vec3f(.29,.187,.099)*oak*(.5+.5*daylight());
        let sky=vec3f(1.15,1.42,1.64)*daylight()*extent*(.21+1.45*facing);
        let corner=1.-.42*exp(-max(0.,11.77-p.y)*4.)*(1.-axis.y);
        let wall=smoothstep(-23.,-13.,p.x);
        ambient=mix(ambient,(returnLight+sky)*corner,wall);
    }
    if suite>0. {
        // Sample on the receiver side of the wall. Keep both lookups
        // inside their own half of the packed volume at floor and roof.
        let pos=p+.135*receiver;
        let probe=clamp((pos+vec3f(34.,13.,0.))/vec3f(48.,26.,12.),
                        vec3f(.003,.005,.01042),vec3f(.997,.995,.48958));
        let field=textureSampleLevel(room_transport,linear_sampler,probe,0.);
        let moment=textureSampleLevel(room_transport,linear_sampler,probe+vec3f(0.,0.,.5),0.);
        let room_sky=field.a*daylight()*vec3f(1.36,1.63,1.94);
        let directional=clamp(1.+1.46*dot(moment.xyz,n),.32,1.88);
        let electric=field.rgb*vec3f(2.77,2.56,2.29)*select(1.,1.24,in_wash(p.xy));
        let indirect_room=(electric+room_sky)*directional;
        let cavity=smoothstep(.1,.83,moment.a);
        var diffuse_room=vec3f(.158,.137,.119)*(.25+.75*cavity)+indirect_room;
        if on_bridge(p.xy) {
            // Diffuse light returning from the oak deck and the open
            // window bays. Recesses should retain their contact contrast.
            let oak=vec3f(.33,.221,.133)*(.42+.58*max(.0,-receiver.z));
            let high=smoothstep(2.8,5.24,p.z);
            diffuse_room+=oak*high*cavity*daylight()*(.32+solar);
        }
        ambient=mix(ambient,diffuse_room,suite);
        access=mix(access,cavity,suite);
    }
    // Light returning from the oak floor and the garden aperture.
    if cam.plane.z>0. && p.x>11. && p.x<30.6 && p.y>16. && p.y<33.3 && p.z>=-6.05 && p.z<5.15 {
        let low=p.z<0.;
        let window=exp(-.24*(33.3-p.y));
        let edge=min(min(p.x-11.,30.6-p.x),min(p.y-16.,33.3-p.y));
        let weight=smoothstep(0.,.45,edge);
        let return_light=vec3f(.176,.131,.085)*(.65+.35*(1.-up))*(.55+.8*daylight());
        // The upper room has east and north glazing. The lower room
        // receives only north light. Fade the contribution in the service rooms.
        let east=select(exp(-.23*(30.5-p.x)),0.,low);
        let aperture=window*(.32+.68*max(n.y,0.))+east*(.32+.68*max(n.x,0.));
        let portal=vec3f(.33,.37,.44)*daylight()*aperture*smoothstep(20.,22.,p.y);
        ambient+=weight*(return_light*(1.-.58*daylight())+portal);
    }
    // Kulpen. The hot room has two tiers of L-shaped light strips.
    // Integrate the near field below each lip, with warm wall bounce above.
    if cam.plane.z>0. && all(abs(p-vec3f(-23.,96.,1.8))<vec3f(2.49,3.99,1.83)) {
        let inside=smoothstep(93.4,93.65,p.y)*(1.-smoothstep(-20.76,-20.51,p.x))
            *smoothstep(-25.5,-25.25,p.x)*(1.-smoothstep(99.75,100.,p.y));
        let hot=smoothstep(96.05,96.2,p.y);
        var strip=0.;
        for(var j=0;j<2;j++){
            let edge=vec2f(-24.23,98.72)+vec2f(-.50,.50)*f32(j);
            let delta=vec2f(max(edge.x-p.x,p.y-edge.y),p.z-1.05-.45*f32(j));
            // A recessed strip washes the slatted skirt, then the seat
            // below. The front rail masks the upward hemisphere.
            let face=max(max(n.x,-n.y),0.)*smoothstep(.004,.04,delta.x)
                *(1.-smoothstep(.06,.18,delta.x));
            let seat=max(0.,n.z)*(1.-smoothstep(.05,.15,delta.x));
            strip+=exp(-4.1*abs(delta.x)-2.35*abs(delta.y))*(face+seat)
                *(1.-smoothstep(-.022,.008,delta.y));
        }
        let fire=distance(p,vec3f(-23.35,95.90,1.13));
        let hearth=1./(.31+fire*fire);
        let bounce_hot=vec3f(1.06,.61,.245)*(.55+.45*up);
        let lamps=mix(vec3f(1.,.57,.30)*(.63+.43*up),bounce_hot+vec3f(14.,9.,6.)*strip,hot)
            +vec3f(.45,.16,.042)*hearth;
        let portal=exp(-1.2*abs(p.x+20.54))*daylight();
        let corner=min(min(p.x+25.25,-20.75-p.x),min(99.75-p.y,abs(p.y-96.2)));
        let ceiling=1.-.48*exp(-7.*max(0.,corner))*(1.-up)*hot;
        let lantern=vec3f(-23.45,93.218,1.19)-p;
        ambient+=vec3f(.32,.22,.136)*max(0.,dot(n,normalize(lantern)))/(.05+dot(lantern,lantern));
        ambient=mix(ambient*.72,lamps*ceiling+vec3f(.34,.41,.5)*portal,inside);
    }
    // Diffuse return from the oak floor under the east glazing.
    if cam.plane.z>0. && p.x>11. && p.x<31. && p.y> -10. && p.y<18. && p.z>=.08 && p.z<5.2 {
        let window=max(exp(-.19*abs(p.x-30.5)),exp(-.19*abs(p.y+9.5)));
        let edge=min(p-vec3f(11.,-10.,.08),vec3f(31.,18.,5.2)-p);
        let weight=smoothstep(0.,1.,min(min(edge.x,edge.y),min(edge.z*30.,5.2-p.z)));
        ambient+=vec3f(.23,.185,.135)*daylight()*(.46+window)*(.68+.32*up)*weight;
    }
    let reflected=reflect(-v,n);
    if k==12u && cam.plane.z>0. {
        // A vertical sky probe misses both low openings below the deck.
        // Approximate each opening by a projected area at mid-height.
        if p.z<0. && abs(p.y)<20. && abs(p.x-2.775)<13. {
            let ends=deck_ends(p.y);
            let inside=deck_cover(p);
            let dx=2.775-p.x;
            let dz=-4.45-p.z;
            let inv=inverseSqrt(32.+dx*dx+dz*dz+ends*ends);
            let facing=saturate(.16+inv*(n.x*dx+n.z*dz+n.y*ends*vec2f(1.,-1.)));
            let sky=dot(32.*inv*inv,facing);
            let river=(1.-up)*exp(-.36*max(0.,p.z-cam.sun.w));
            let fill=vec3f(.64,.76,.89)*sky+vec3f(.12,.21,.23)*river;
            let bounce=daylight()*daylight_gain()*fill*(.38+.62*access);
            // Low grazing reflections of the two entrances in damp beds.
            let view=inv*(reflected.x*dx+reflected.z*dz+reflected.y*ends*vec2f(1.,-1.));
            let sheen=dot(smoothstep(vec2f(.58),vec2f(.96),view),facing);
            let gloss=1.-smoothstep(.26,.68,rough);
            ambient+=inside*bounce;
            if twilight()>0. {
                // The long west window lights the opposite ledge from
                // across the channel, including the lower den ribbon.
                let west=-6.45-p.x;
                let heights=vec2f(-3.1,-7.98)-p.z;
                let invDist=inverseSqrt(west*west+heights*heights+1.);
                let aperture=vec2f(2.5,1.65)*invDist;
                let incidence=saturate((west*n.x+heights*n.z)*invDist);
                let spillLight=vec3f(.056,.046,.036)*dot(aperture,incidence)*(.48+.52*access);
                ambient+=inside*(panel_spill(p,n)+spillLight*twilight()*smoothstep(1.,6.,p.x));
            }
            specular*=1.+inside*gloss*sheen*2.;
        }
        // Diffuse return off the opposite mineral wall.
        ambient+=vec3f(0.17079,0.16054,0.0815)*daylight()*daylight_gain()*
            (1.-abs(receiver.z))*smoothstep(.0,.24,access)*(.38+max(0.,-dot(receiver.xy,sun.xy)));
    }
    if p.x>31. && p.x<148. && p.y> -4. && p.y<27. && (k==10u || k==3u || k==29u) && i.albedo.r<.14 {
        let shade=fbm(p.xy*.73);
        base*=mix(vec3f(.58,.55,.51),vec3f(1.,.89,.76),smoothstep(.19,.81,shade));
        specular*=.54;
    }
    let h=normalize(sun+v);
    let a2=pow(max(.08,rough),4.);
    let den=pow(saturate(dot(n,h)),2.)*(a2-1.)+1.;
    let d=a2/max(.00001,3.14159*den*den);
    let f0=mix(vec3f(.04),base,metal);
    let f=(f0+(1.-f0)*pow(1.-nv,5.)*(1.-rough))*select(1.,.17,k==10u);
    let ceiling_fill=.35*pow(saturate(reflected.z),3.);
    var env=select(vec3f(.036,.038,.048),mix(mix(vec3f(.075,.078,.066),vec3f(.55,.72,.91),smoothstep(-.1,.55,reflected.z))*(.01+daylight()),
                vec3f(.25,.22,.19)+vec3f(1.,.83,.67)*ceiling_fill+vec3f(1.1,1.17,1.2)*spill*max(0.,reflected.x),wing),cam.plane.z>0.);
    if inDen {
        // Reflect the opening and the black window posts in polished
        // handles. Broaden both according to the finish and travel distance.
        let t=(-6.45-p.x)/max(.001,reflected.x);
        let hit=p+reflected*t;
        let blur=.024+min(12.,t)*rough*rough*.67;
        let pane=min(min(hit.z+8.82,-7.17-hit.z),min(hit.y+32.1,10.1-hit.y));
        let post=abs(fract((hit.y-4.4)/7.7+.5)-.5)*7.7;
        let window=smoothstep(-blur,blur,pane)*smoothstep(.0,.18,reflected.x)*
            (1.-.86*(1.-smoothstep(.0,.42+blur,post))/(1.+blur));
        let stripHeight=(-5.355-p.z)/max(.001,reflected.z);
        let q=p+stripHeight*reflected;
        // The last two strips step off the normal 7.7 m bay centres.
        let regular=clamp(round((q.y+7.15)/7.7),-3.,0.)*7.7-7.15;
        let bar=min(abs(q.y-regular),min(abs(q.y-.15),abs(q.y-8.85)));
        let spread=.078+rough*rough*stripHeight*.35;
        let line=saturate(reflected.z*5.)*exp(-bar*bar/(spread*spread))*
            smoothstep(-14.5,-14.,q.x)*(1.-smoothstep(-7.3,-7.,q.x))*.08/spread;
        let fill=vec3f(.126,.117,.108)+vec3f(.34,.29,.23)*ceiling_fill;
        let portal=daylight()*vec3f(1.42,1.72,1.92)*window;
        env=mix(env,fill+portal+vec3f(2.9,2.25,1.62)*line,smoothstep(-21.,-14.,p.x));
    }
    let thin=k==29u || (k==3u && base.g>base.r);
    let leaf=select(select(0.,.11*abs(dot(n,sun)),k==3u||k==10u),
        .39*max(0.,-dot(n,sun))+.066,thin);
    if cam.plane.z>0. && (k==12u || k==6u || k==10u || k==27u) {
        ambient_share=ambient.g/max(.0001,ambient.g+direct.g*(diffuse+leaf));
    }
    var result=base*(1.-metal)*(ambient+direct*(diffuse+leaf)) + specular*f*(env*mix(daylight_gain(),1.,wing)*(.12+.88*access)*(1.-.68*rough)+direct*min(d,8.)*diffuse*.32);
    if apparatus && (k==0u || k==9u) {
        // At grazing incidence the satin coat catches the diffuse ceiling
        // and window even on the unlit faces of the black rubber heads.
        let rim=pow(1.-nv,3.)*(.29+.71*up);
        let coat=(.006+.068*rim)*(1.-metal);
        result+=vec3f(.87,.91,.96)*coat*(.55+.45*daylight());
    }
    if suite>.01 && (metal>.1 || k==18u) {
        // The two long glazed walls form bright, wide softboxes on
        // blackened steel. Keep their projection fixed as the eye moves.
        let side=select(-9.5,6.8,reflected.y>0.);
        let t=(side-p.y)/select(-1.,1.,reflected.y>0.)/max(.001,abs(reflected.y));
        let q=p+reflected*t;
        let edge=min(min(q.x+6.45,12.-q.x),min(q.z-.07,3.01-q.z));
        let blur=.035+max(t,.0)*rough*rough*.6;
        let glass=smoothstep(-blur,blur,edge)*step(.0,t)*daylight()*smoothstep(-7.,-6.,p.x);
        let floor=vec3f(.36,.24,.154)*smoothstep(.18,.88,-reflected.z);
        let ceiling=vec3f(.55,.413,.26)*smoothstep(.17,.91,reflected.z);
        let polish=(.44+.56*metal)*(1.-rough*.61);
        result+=suite*f*polish*(floor+ceiling+vec3f(.88,1.,1.24)*glass);
    }
    if foliage && cam.plane.z>0. {
        // Thin, backlit laminae also receive diffuse skylight on the far side.
        let diffuse_sky=access+.10*(1.-access);
        result+=base*vec3f(.96,1.,.49)*(.105+.185*(1.-up))*diffuse_sky*daylight()*daylight_gain();
    }
    if k==12u && rough<.34 && cam.plane.z>0. {
        let wet_reflection=smoothstep(.12,.79,reflected.z)*smoothstep(.015,.5,access);
        let glint=pow(1.-nv,4.)*.21+.006;
        result+=daylight()*daylight_gain()*wet_reflection*glint*
            (1.-smoothstep(.20,.34,rough))*vec3f(.72,.84,1.);
    }
    if k==12u && rough<.59 && p.y>20. {
        // A broad source of white reflected light beside the plunge.
        // Approximate the aerated sheet by a disc. Broaden
        // its angular extent by the width of the surface reflection.
        let delta=cam.falls[0].xyz+vec3f(6.,4.2,3.1)-p;
        let dist2=max(.1,dot(delta,delta));
        let dir=delta*inverseSqrt(dist2);
        let radius=9./(dist2+9.);
        let blur=radius+.52*rough*rough;
        let lobe=smoothstep(1.-blur,1.,dot(dir,reflected))*radius/blur;
        let facing=saturate(dot(dir,receiver)*2.);
        result+=vec3f(.74,.83,.9)*daylight()*daylight_gain()*f*facing*
            (1.-smoothstep(.32,.59,rough))*(0.42286*lobe+.075*radius);
    }
    if k!=27u && k!=25u && k!=12u && k!=3u && k!=29u && k!=6u && k!=10u {
        result+=lamps(p,n,v,rough,base*(1.-metal),f0,budget);
    }
    if p.z<cam.sun.w && p.x>=-6.44 && p.x<9. && abs(p.y+12.)<30. {
        result=mix(result,vec3f(.012,.062,.046)*(.08+daylight()),1.-exp((p.z-cam.sun.w)*.29));
    }
    if cam.plane.z>0. && p.z< -1.35 && p.x>24.1 && p.x<88. && p.y> -10. && p.y<24.5 && (p.y<16.2 || p.x>30.5) {
        // Integrate the nearest light strip and its diffuse return off the slab.
        let tunnel=p.x>60.;
        let y=select(clamp(round((p.y+6.)/5.4),0.,5.)*5.4-6.,select(-3.,1.,p.y> -1.),tunnel);
        let x=clamp(p.x,30.85,59.65);
        let source=select(vec3f(x,y,-1.76),vec3f(clamp(p.x,60.,78.95),y,-1.69),tunnel);
        let delta=source-p;
        let light=normalize(delta);
        let beam=max(dot(n,light),0.)*saturate(light.z*2.);
        let surface=vec3f(1.,.87,.72)*beam*select(9.,10.,tunnel)/(dot(delta,delta)+2.);
        let reflection=pow(saturate(dot(reflect(-v,n),light)),28.)*.22;
        let edge=min(min((p.x-24.1)*.06,(88.-p.x)*.035),-1.35-p.z);
        // Skylight through the rectangular portal loses solid angle with
        // depth. Keep electric lighting at the same level inside the hall.
        let depth=max(0.,79.-p.x);
        let spill=vec3f(.22,.235,.25)*daylight()/(1.+.136*depth*depth);
        let wash=select(0.,exp(-2.7*abs(p.z-(-6.01+.111*(p.x-62.)+.5)))*.62,tunnel);
        let reveal=exp(-.8*abs(p.x-31.))*exp(-.25*abs(p.y-2.));
        let cool=vec3f(.32,.44,.55)*exp(-.105*max(0.,p.x-26.))*exp(-.22*abs(p.y+3.))*daylight();
        let fill=vec3f(.135,.151,.17)+cool+vec3f(1.,.69,.37)*reveal;
        let lit=base*(fill+surface+spill+vec3f(1.,.64,.38)*wash)+reflection*vec3f(.42,.34,.25);
        var finish=lit;
        if !tunnel {
            // Soft return from the perimeter reveals and timber fins.
            let side=abs(abs(p.y-7.25)-16.39);
            let edge_light=exp(-1.64*side-1.1*abs(p.z+5.86));
            let uplight=exp(-2.5*abs(p.z+1.72));
            finish+=base*vec3f(1.,.65,.34)*(edge_light*2.6+.22*uplight);
            let pillar=vec2f(38.7+8.2*clamp(round((p.x-38.7)/8.2),0.,2.),select(-1.,11.,p.y>5.));
            let gap=length(max(abs(p.xy-pillar)-.30,vec2f(0.)));
            // Grazing light from the exposed ends of the recessed lines.
            let reach=exp(-1.5*abs(p.x-30.96));
            let taper=max(0.,-1.74-p.z);
            let wash_width=.24+.34*taper;
            let pool=exp(-pow(abs(p.y-y)/wash_width,2.))/(1.+.58*taper);
            finish+=base*vec3f(1.,.78,.54)*(pool*reach*2.6+.27*exp(-3.*gap));
            let perim=min(min(60.-p.x,p.x-30.5),min(p.y+9.5,24.-p.y));
            let stall=clamp(round((p.x-32.56-1.28)/2.56),0.,7.);
            let dx=abs(p.x-33.84-stall*2.56);
            let dy=min(abs(p.y-.30),min(abs(p.y-9.74),abs(p.y-12.32)));
            let curb=length(max(vec2f(dx-.83,dy-.093),vec2f(0.)));
            let wall=min(min(gap,abs(perim)),curb+abs(p.z+6.01));
            let floor_d=abs(p.z+6.01);
            let occ=select(floor_d,wall,abs(n.z)>.65);
            finish*=1.-.7*exp(-5.2*occ);
            if floor_d<.004 {
                let fleck=mineral_band(p*142.,footprint,.004,.023);
                let mottling=stone(p*2.5);
                let concrete=vec3f(.235,.232,.221)*(.89+.22*mottling.x+.32*fleck.x);
                finish=concrete*(fill+surface+vec3f(1.6,1.18,.74)*edge_light);
                finish*=(1.-.74*exp(-4.*wall))*(1.-.52*exp(-10.*curb)-.44*exp(-1.8*gap));
            }
            if floor_d<.004 && n.z>.7 {
                let slab=abs(fract((p.xy-vec2f(38.7,-1.))/vec2f(4.1,6.)+.5)-.5)*vec2f(4.1,6.);
                let seam=smoothstep(.001,.006+footprint,min(slab.x,slab.y));
                let tyre=abs(abs(p.y-select(-3.72,7.5,p.y>1.))-1.01);
                finish*=1.-.45*(1.-seam)*(1.-smoothstep(.01,.07,footprint))-.16*exp(-7.*tyre*tyre);
                finish+=vec3f(.042,.034,.027)*pow(saturate(dot(reflect(-v,n),light)),28.);
            }
        }
        // The driver adapts under the canopy. In daylight the covered
        // interior is several stops dimmer than the approach pavement.
        let outside=smoothstep(67.,94.,eye.x)*daylight();
        let covered=1.-smoothstep(77.,82.,p.x);
        let exposure=mix(1.,.19,covered*outside);
        // The diffuse entrance wash penetrates the first few metres.
        // Let the recessed soffit strip pick up the stone nearest the lip.
        let portal=exp(-.44*abs(p.x-78.95));
        let grazing=exp(-1.12*abs(p.z+1.62));
        let lamp=vec3f(1.,.64,.35)*portal*(.16+.84*grazing);
        let return_light=vec3f(.21,.22,.235)*portal*outside;
        finish+=base*(lamp+return_light);
        result=mix(result,finish*exposure,smoothstep(.0,.35,edge));
        // Count the outdoor segment of the ray for aerial perspective.
        if p.x<79. && eye.x>79. {
            let distance_outside=r*(eye.x-79.)/(eye.x-p.x);
            return haze(result,-v,distance_outside);
        }
    }
    // Project the reflected floor ray onto the two windows. The rough
    // finish spreads the sill and frame edges with distance.
    if cam.plane.z>0. && p.x>12. && p.x<30.5 && p.y>21.2 && p.y<33.3 && receiver.z>.95 && abs(p.z-.12)<.025 {
        let ray=reflect(-v,normalize(mix(vec3f(0.,0.,1.),n,.38)));
        let t=min((30.5-p.x)/max(.001,ray.x),(33.3-p.y)/max(.001,ray.y));
        let hit=p+ray*t;
        let blur=.11+.13*t;
        let opening=smoothstep(-blur,blur,min(min(hit.x-12.,hit.y-21.2),5.12-hit.z));
        let frame=abs(fract((hit.x+hit.y-63.8)/2.445+.5)-.5)*2.445;
        let pane=1.-.48*exp(-frame/blur)*min(1.,.28/blur);
        let finish=noise(p.xy*vec2f(9.,32.));
        // The nursing room occupies the corner between the two apertures.
        let corner=max((27.-p.x)/max(.001,ray.x),(29.3-p.y)/max(.001,ray.y));
        let clear=smoothstep(-blur,blur,corner-t);
        let sheen=(.006+.56*pow(1.-nv,4.))*(.82+.36*finish)*clear;
        result*=mix(vec3f(1.),vec3f(.79,.65,.56),daylight()*(1.-sunlit));
        result+=vec3f(.81,.94,1.12)*daylight()*opening*pane*sheen*(.52+.48*access);
    }
    let support=grounding(p,receiver,k>=19u && k<=21u);
    if inDen && k==14u {
        // Suppress the broad daylight lobe under low frames.
        let uv=contact_uv(p.xy,2u);
        let offset=vec2f(.19/224.,.051/64.);
        let castShade=.44*textureSampleLevel(contacts,linear_sampler,uv+vec2f(offset.x,0.),0.).r
                 +.28*textureSampleLevel(contacts,linear_sampler,uv+offset*1.9,0.).r
                 +.28*textureSampleLevel(contacts,linear_sampler,uv+offset*vec2f(1.9,-1.9),0.).r;
        result*=mix(.74,1.,support)*mix(1.,castShade,.62*daylight());
    }
    result*=mix(pow(support,select(1.,.69,cam.plane.z==0.)),1.,.85*sunlit*diffuse);
    // The exterior is exposed for daylight, with electric fixtures several
    // stops below skylight. Ease the exposure transition through the glazing.
    // The bridge opens directly into the gallery. Let the eye adapt
    // over the crossing instead of dimming the west wing by four stops.
    let wing_cut=mix(.93,.42,suite);
    result*=1.-wing_cut*wing*smoothstep(-6.5,-3.5,cam.eye.x)*daylight();
    if p.x>=12. && p.x<=30.5 && p.y>=16.2 && p.y<33.28 && p.z< -.18 {
        // The lower play room is lit through only one side of the cut.
        let exterior=smoothstep(32.5,34.5,cam.eye.y)*daylight();
        let opening=exp(-.25*(33.3-p.y));
        result*=mix(1.,.115+.22*opening,exterior);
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
        // Stochastic subpixel coverage keeps narrow shoots from merging into slabs.
        // Visit each eighth of the coverage interval once per jitter cycle.
        // Scramble the start phase per shoot and pixel to avoid screen stripes.
        let phase=hash(floor(i.clip.xy)+floor(i.p.xy*7.)+floor(i.p.z*13.));
        let dither=fract(phase+cam.size.w*.375);
        if alpha<.013+.805*dither {discard;}
    }
}
@fragment fn fs_canopy(i:Varying)->@location(0) vec4f{
    // Complementary coverage through the transition, including the stem.
    if i.crown_fade!=0. {
        let coarse=fract(hash(floor(i.clip.xy))+cam.size.w*.375)<abs(i.crown_fade);
        if coarse!=(i.crown_fade>0.) {discard;}
    }
    cutout(i);
    let lit=shade(i,cam.eye.xyz);
    // Reserve a separate interval for coverage-tested foliage in the
    // floating-point lighting buffer. Preserve its ambient fraction.
    return vec4f(lit,ambient_share+select(0.,2.,u32(i.surface.z+.5)==11u));
}
@group(0) @binding(14) var floor_map:texture_2d<f32>;
fn virtual_eye(eye:vec3f,plane:vec4f)->vec3f {
    return eye-2.*plane.xyz*dot(plane,vec4f(eye,1.));
}
fn through(eye:vec3f,p:vec3f,plane:vec4f,bounds:vec4f)->bool {
    let ray=p-eye;
    let hit=eye-ray*dot(plane,vec4f(eye,1.))/dot(ray,plane.xyz);
    let tangent=select(vec2f(-plane.y,plane.x),abs(plane.yx),plane.x*plane.y==0.);
    let uv=vec2f(dot(hit.xy,tangent),hit.z);
    return all(uv>=bounds.xy-.08) && all(uv<=bounds.zw+.08);
}
@vertex fn vs_floor(v:Vertex)->Varying{
    return local(v,cam.back_view,false);
}
@fragment fn fs_floor(i:Varying)->@location(0) vec4f{
    if dot(cam.back,vec4f(i.p,1.))<select(.003,.22,cam.back.w>28. && cam.back.x>0.) {discard;}
    if cam.back.z>0. && cam.back.w<0. {
        // Only the bridge uses a tilted floor plane. Reflected detail
        // stays in register with both the glass and the oak around it.
        let k=u32(i.surface.z+.5);
        if k==8u {return vec4f(i.albedo*1.28,1.);}
        let n=normalize(i.n);
        let key=vec3f(.43,.345,.25)*(.69+.31*abs(n.z));
        let fill=vec3f(.38,.46,.57)*daylight()*(.21+.79*abs(n.y));
        return vec4f(i.albedo*(key+fill),1.);
    }
    if cam.back.z>0. && cam.back.w>6. {
        if i.p.x<12. || i.p.x>64. || i.p.z> -1.35 || i.p.z< -5.996 {discard;}
        // Low-frequency reflection filtered by the honed floor in fs_opaque.
        let warm=vec3f(.54,.405,.28);
        let reflected=select(i.albedo*warm*(.74+.26*abs(i.n.z)),i.albedo*1.4,i.surface.z==8.);
        return vec4f(reflected,1.);
    }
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
    return local(v,cam.panel_view,false);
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
    var filtered=vec4f(0.);
    // In the den only the upper part of the glazing is exposed. Resolve
    // full geometry but integrate the room light over the glass reflection
    // lobe. Keep the full material pass for grazing angles and mirrors.
    if cam.panel.x<0. && abs(cam.panel.w+6.47)<.01 && cam.eye.z> -9.77 && cam.eye.z< -7.17 {
        let ray=normalize(i.p-eye);
        let blur=smoothstep(.31,.51,abs(ray.x));
        if blur>0. {
            let n=normalize(i.n)*select(1.,-1.,dot(i.n,ray)>0.);
            let window=exp(-.22*abs(i.p.x+6.45))*daylight();
            let sky=vec3f(.48,.62,.78)*window*(.24+max(0.,n.x));
            let fill=vec3f(.31,.26,.20)*(.84+.50*n.z);
            let mat=u32(i.surface.z+.5);
            let albedo=select(i.albedo,i.albedo*.61,mat==9u && i.albedo.r>.4);
            if mat==8u {return vec4f(i.albedo*1.28,1.);}
            let metal=select(0.,saturate(i.surface.y),mat==0u);
            let gloss=vec3f(.135,.126,.118)+window*.32*max(0.,reflect(ray,n).x);
            var response=albedo*mix(fill+sky,gloss,metal);
            if i.p.x< -28.98 && i.p.z> -9.77 && i.p.z< -5.355 {
                // Project the nearest 2700 K west wall washer onto the
                // lining. The other five contribute to the diffuse fill.
                let y=clamp(round((i.p.y-.55)/7.7),-4.,1.)*7.7+.55;
                let delta=vec3f(-28.85,y,-5.355)-i.p;
                let d2=dot(delta,delta)+.08;
                let dir=delta*inverseSqrt(d2);
                let cone=max(0.,dot(dir,vec3f(.183,0.,.983)));
                response+=albedo*vec3f(1.,.8,.6)*(176.*.031*cone*(max(0.,dot(n,dir))+.075)/d2);
            }
            filtered=vec4f(response,blur);
            if blur>=1. {return vec4f(filtered.rgb,1.);}
        }
    }
    // The distant terrain contributes through two weak glass interfaces.
    // Resolve its lighting without tracing the sub-centimetre aggregate.
    if cam.panel.x>0. && abs(cam.panel.w+30.52)<.01 && u32(i.surface.z+.5)==6u {
        let n=normalize(i.n);
        let beam=transmission(i.p)*visibility(i.p,n)*max(0.,dot(n,cam.sun.xyz));
        let ambient=vec3f(.4,.5,.66)*openness(i.p,n)*daylight();
        return vec4f(i.albedo*(ambient+light_color()*1.66*beam)*daylight_gain(),1.);
    }
    return vec4f(mix(light_surface(i,eye,6u),filtered.rgb,filtered.a),1.);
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
        let seam=(1.-smoothstep(.001,.001+fwidth(along),joint))*select(1.,0.,suite_weight(i.p)>.01);
        if sample.a>.5 {
            return vec4f(sample.rgb*vec3f(.90,.94,.93)*(1.-.38*seam),-1.);
        }
    }
    var c=shade(i,cam.eye.xyz);
    if cam.back.z>0. && cam.back.w<0. && abs(dot(cam.back,vec4f(i.p,1.)))<.008 &&
        u32(i.surface.z+.5)==1u && on_bridge(i.p.xy) && i.n.z>.9 {
        // The low-sheen oil spreads bright mullion and lamp reflections.
        let uv=i.clip.xy/cam.size.xy;
        let view=normalize(cam.eye.xyz-i.p);
        let pore=noise(i.p.xy*vec2f(3.,31.));
        let span=vec2f(.007,.023)*(.72+.56*pore);
        var reflected=vec3f(0.);
        for(var j=0;j<12;j++){
            let a=f32(j)*2.4;
            let o=span*vec2f(cos(a),sin(a))*sqrt((f32(j)+.5)/12.);
            let hit=textureSampleLevel(floor_map,linear_sampler,uv+o,0.);
            reflected+=mix(vec3f(.82,.94,1.1)*daylight(),hit.rgb,hit.a);
        }
        let gain=.035+.21*pow(1.-saturate(dot(view,cam.back.xyz)),4.);
        c+=min(reflected/12.,vec3f(1.4))*gain;
    }
    if cam.back.z>0. && cam.back.w>6. && abs(i.p.z+6.01)<.004 && i.p.x>30.4 && i.p.x<60. && abs(i.n.z)>.9 {
        let view=normalize(cam.eye.xyz-i.p);
        let polish=stone(i.p*1.7);
        let uv=i.clip.xy/cam.size.xy+.0025*(polish.yz-.5);
        var reflection=vec3f(0.);
        let angle=hash(floor(i.clip.xy)*.05+cam.size.w)*6.283;
        for(var j=0;j<16;j++){
            let a=angle+f32(j)*2.4;
            let d=vec2f(.014*cos(a),.042*sin(a))*sqrt((f32(j)+.5)/16.);
            reflection+=textureSampleLevel(floor_map,linear_sampler,uv+d*(.6+.59*polish.x),0.).rgb;
        }
        let edge=min(min(cam.eye.x-24.,69.-cam.eye.x),min(cam.eye.z+6.01,-1.5-cam.eye.z));
        let fresnel=(.045+.235*pow(1.-abs(view.z),4.))*smoothstep(0.,1.,edge);
        c=mix(c,reflection/16.,fresnel);
    }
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
    return vec4f(c,ambient_share);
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
    var i=local(v,cam.view,true);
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
// Bekken i hulen. The ledges carry a thin flow, not an open river.
// Same feed across all courses. A ripple crosses the shelf at the
// spill speed and accelerates down each riser before losing head.
fn den_stream(i:Varying,dir:vec3f,span:f32)->vec4f {
    let p=i.p;
    let t=cam.eye.w;
    let lip=i.albedo.y;
    let across=lip-p.x;
    let fine=1.-smoothstep(.003,.023,span);
    let day=daylight();
    let lamp=vec3f(1.,.93,.81);
    let cold=vec3f(.66,.82,.94);
    let feed=noise(vec2f(p.y*4.1,1.7));
    let lane=p.y+.006*noise(p.yz*vec2f(9.,5.));
    let strand=noise(vec2f(lane*43.,1.3));
    let supply=.39+.32*feed+.29*strand;
    if i.albedo.z>0. {
        let drop=max(0.,i.albedo.x-p.z);
        let ledge=max(0.,-across);
        let tier=round((-6.823-lip)*20.);
        let speed=.32+.15*feed;
        let g=9.81;
        let fall=sqrt(speed*speed+2.*g*drop);
        let elapsed=(fall-speed)/g-ledge/speed;
        // Accumulate the upstream flight times, including each shelf.
        // An incoming pulse leaves the next lip without a phase reset.
        var phase=elapsed-t;
        let rises=array<f32,6>(.17,.16,.11,.14,.18,.12);
        for(var j=0;j<i32(tier);j++){
            phase+=(sqrt(speed*speed+2.*g*rises[j])-speed)/g+.05/speed;
        }
        let waves=noise(vec2f(lane*21.,phase*6.));
        let ripple=noise(vec2f(lane*64.,phase*12.+waves*1.5));
        let crest=.62*waves+.38*ripple;
        let film=mix(.5,noise(vec2f(lane*127.,phase*16.+strand)),fine);
        let cap=noise(vec2f(lane*148.+1.8*ripple,phase*30.+strand*2.));
        // Small standing folds form where the film strikes stone. Their
        // locations stay tied to the face while flow pulses pass through.
        let wet=vec2f(lane,drop-ledge);
        let riffle=noise(wet*vec2f(76.,53.)+vec2f(.62*ripple,.83*waves));
        let bead=fine*(cap+riffle-1.);
        let breakup=noise(wet*vec2f(158.,170.)+vec2f(film,crest)*1.35);
        let sheet=fine*(breakup-.5)+.65*(riffle-.5);
        let n=normalize(i.n+vec3f(0.,.43*(film-strand)+.28*bead,0.)+
            vec3f(i.n.z,0.,-i.n.x)*(.79*(crest-.5)+.42*(film-.5)+.61*bead+.52*sheet));
        let ray=reflect(dir,n);
        let fresnel=pow(1.-saturate(abs(dot(dir,n))),5.);
        let glint=pow(saturate(.5+.5*ray.z),12.);
        let lipLight=exp(-80.*(drop+ledge));
        let scatter=smoothstep(.50,.93,crest+.16*(film-.5));
        let toe=min(i.albedo.z,max(.01,i.albedo.x+9.815));
        let strike=smoothstep(.63,.98,drop/toe);
        let spray=smoothstep(.26,.81,breakup+.37*(waves-.5));
        let whiten=(.16+.84*spray)*(.15+scatter)*strike;
        let energy=(.16+.84*supply)*(.23+.77*day);
        let skyReturn=cold*(.06+.28*glint+.11*fresnel)*(.23+.77*day);
        // The strip grazer is long in Y. Break it into specular
        // filaments as crests turn, then broaden at the landing.
        let line=pow(saturate(1.-abs(ray.x-.16)),14.);
        let fleck=pow(saturate(.5+.5*ray.z),34.);
        let highlights=lamp*(.05+.50*scatter+1.2*glint)*(.18+.7*lipLight+.55*strike)
            +(cold*.86*line+lamp*1.9*fleck)*(.18+.82*crest);
        let trans=.33+.27*crest+.16*supply+.13*fresnel+.08*strike;
        let rim=pow(saturate(ray.z*.8+.22),9.)*lamp;
        let glints=pow(saturate(1.-abs(ray.z-.35)),24.)*cold;
        let waterLight=mix(lamp,cold,day);
        let lit=skyReturn+highlights+rim+.39*glints+.75*waterLight*whiten;
        return vec4f(lit*energy,trans);
    }

    // Ripples leave the foot of the fall and return from the coping.
    // The longitudinal drift accelerates as it draws into the south slot.
    let end=max(0.,p.y+32.95);
    let distanceToFall=max(0.,across);
    let current=.084+.09*max(0.,1.-distanceToFall)+.33*exp(-end*3.);
    let q=vec2f(across,p.y);
    let v=vec2f(.086,-current);
    let source=smoothstep(-32.2,-32.,p.y)*(1.-smoothstep(10.,10.2,p.y));
    let wake=exp(-distanceToFall*5.)*source;
    let chop=noise(q*vec2f(26.,14.)+vec2f(-5.1,1.65)*t);
    let slopes=.032*wave_train(q,vec2f(32.,4.),t,span,v)
        +.016*wave_train(q,vec2f(-48.,-11.),t,span,v)
        +.024*wave_train(q,vec2f(76.,-9.),t,span,v)
        +(.025+.085*wake)*wave_train(q,vec2f(125.,31.),t,span,v);
    let n=normalize(vec3f(slopes+vec2f(chop-.5,feed-.5)*(.055+.19*wake),1.));
    let ray=reflect(dir,n);
    let fresnel=pow(1.-saturate(abs(dot(dir,n))),5.);
    let frame=p+ray*((-6.665-p.x)/max(.001,ray.x));
    let skyMask=smoothstep(-8.86,-8.7,frame.z)*smoothstep(.03,.13,ray.x)*
        smoothstep(-33.8,-33.4,frame.y)*(1.-smoothstep(11.4,11.8,frame.y));
    // Trace the stepped base in the reflection. Above the sill the
    // same ray sees the gorge probe through the river window.
    let height=p.z+ray.z*(across/max(.01,ray.x+ray.z*.32));
    let row=min(abs(fract((height+9.83)*6.35)-.5),.5);
    let returnLight=exp(-row*14.)*(.07+.29*chop);
    var env=vec3f(.045,.057,.066)+cold*returnLight;
    if skyMask>0. {
        env=mix(env,bank_light(p,ray)*.75+cold*.12*day,skyMask);
    }
    let runout=smoothstep(.0,.28,end);
    let bubbles=smoothstep(.44,.89,chop+.24*(strand-.5));
    let contact=exp(-distanceToFall*11.)*source;
    let drift=vec2f(across-.085*t,p.y+.16*t);
    let air=noise(drift*vec2f(74.,112.)+2.*chop);
    let foam=(contact+.38*(1.-runout))*(.21+.79*bubbles)*
        max(0.,.58+fine*(air-.5)+bubble_film(drift,span));
    let caustic=pow(chop,6.)*(.3+.7*day);
    let tint=vec3f(.012,.036,.039)+cold*(1.1*foam+.16*caustic);
    let lampEdge=exp(-max(0.,p.x+8.13)*17.)*(.15+.25*chop);
    return vec4f((mix(tint,env,.32+.65*fresnel)+cold*.65*foam)*(.32+.68*day)+lamp*lampEdge,
                 .38+.4*fresnel+.21*foam);
}

@fragment fn fs_glass(i:Varying)->@location(0) vec4f{
    let footprint=max(length(dpdx(i.p)),length(dpdy(i.p)));
    if i.albedo.x< -8. && i.albedo.y< -6. {
        return den_stream(i,normalize(i.p-cam.eye.xyz),footprint);
    }
    if cam.plane.z==0. && i.surface.x<.05 {
        let reflected=textureLoad(reflection,vec2i(i.clip.xy),0);
        return vec4f(reflected.rgb*vec3f(.76,.79,.78),1.);
    }
    let dir=normalize(i.p-cam.eye.xyz);
    let n=normalize(i.n);
    let grazing=pow(1.-saturate(abs(dot(n,dir))),5.);
    if cam.back.z>0. && cam.back.w<0. && abs(dot(cam.back,vec4f(i.p,1.)))<.06 &&
        abs(n.z)>.92 && on_bridge(i.p.xy) {
        // Both faces of the laminated, anti-reflective walk-on panel.
        let uv=i.clip.xy/cam.size.xy;
        var hit=vec4f(0.);
        for(var j=0;j<4;j++){
            let off=vec2f(f32(j%2)-.5,f32(j/2)-.5);
            hit+=.25*textureSampleLevel(floor_map,linear_sampler,uv+off*1.3/cam.size.xy,0.);
        }
        let env=mix(vec3f(.74,.84,.98)*daylight(),hit.rgb,hit.a);
        let path=1.-saturate(abs(dot(cam.back.xyz,dir)));
        return vec4f(env*vec3f(.88,.98,.96),.012+.20*pow(path,4.));
    }
    if i.surface.y>=.99 && i.surface.x>.05 && i.surface.x<.12 {
        // Gate laminate. Include the bright attic light along the
        // polished bevel and cool absorption on the exposed 12 mm edge.
        let edge=saturate(i.surface.y-1.);
        let ray=reflect(dir,n);
        let glass=mix(vec3f(.045,.082,.087),vec3f(.44,.53,.61)*daylight(),saturate(.64+ray.z));
        let rim=vec3f(.055,.134,.12)+vec3f(.71,.79,.76)*max(0.,ray.z);
        return vec4f(mix(glass,rim,edge),.095+.35*grazing+.51*edge);
    }
    if i.p.z>=6.399 && i.p.x< -28.8 && i.p.x> -32.1 && abs(n.z)>.98 {
        // Two interfaces of the west stairwell rooflights. Account for
        // diffuse sky reflection from above and keep daylight from below.
        let above=dir.z<0.;
        let env=sky(reflect(dir,n))*vec3f(.27,.35,.39);
        return vec4f(env,select(.055,.44,above)+.48*grazing);
    }
    if i.surface.x<.03 {
        if i.p.x< -8. && suite_weight(i.p)>.01 {
            // Thin films on stacked stone. Water follows the vertical
            // joints. Use travel time under gravity for falling highlights.
            let t=cam.eye.w;
            let z=i.p.z;
            let across=select(i.p.x,i.p.y,abs(n.x)>abs(n.y));
            let ripple=noise(i.p.xy*vec2f(37.,19.)+vec2f(3.2,-.8)*t);
            if abs(n.z)>.8 {
                let glint=pow(ripple,6.);
                return vec4f(vec3f(.17,.163,.143)+glint,.26+.45*grazing);
            }
            let free=i.surface.x<.019;
            let head=select(select(3.07,2.23,i.p.x> -13.),2.30,free);
            let height=max(0.,head-z);
            let bend=noise(vec2f(across*19.,z*4.))-.5;
            let path=across+select(.012,.003,free)*bend;
            // A film on cleft stone is friction limited. Only the spout
            // over the pebbles accelerates freely through the full drop.
            let strand=noise(vec2f(path*82.,z*2.));
            let travel=select(height*(1.27-.31*strand),sqrt(.018+height*.204),free);
            let wave=noise(vec2f(path*104.,(travel-t)*13.));
            let drops=noise(vec2f(path*43.,(travel-t)*8.));
            let lobe=smoothstep(.57,.91,.47*wave+.32*drops+.21*strand);
            let lamp=vec3f(1.,.86,.69)*(.33+1.15*exp(-1.7*height));
            let impact=select(0.,(1.-smoothstep(.01,.092,z))*(.3+.7*wave),free);
            let glint=select(.41,.94,free)*lobe+.13*strand+.75*impact;
            return vec4f(vec3f(.042,.044,.046)+lamp*glint,.11+.27*lobe+.31*grazing+.24*impact);
        }
        let flow=vec2f(i.p.y*47.,i.p.z*8.+cam.eye.w*6.);
        let streak=noise(flow)*.6+.4*noise(flow*2.31);
        return vec4f(mix(vec3f(.027,.065,.058),vec3f(.69,.82,.82),pow(streak,9.)),.19+.23*grazing);
    }
    if abs(i.p.y-11.25)<.05 && i.p.z<1.32 && on_bridge(i.p.xy) && abs(n.y)>.93 {
        // Low-iron guard glass. Avoid the bright outdoor probe when the
        // rail leaves the dominant slot, and retain a weak interior return.
        var env=vec3f(.034,.031,.027)*(.1+daylight());
        if on_panel(i) {
            let uv=i.clip.xy/cam.size.xy;
            var hit=vec4f(0.);
            for(var j=0;j<4;j++){
                let off=vec2f(f32(j%2)-.5,f32(j/2)-.5);
                hit+=.25*textureSampleLevel(panel_map,linear_sampler,uv+off*1.4/cam.size.xy,0.);
            }
            env=mix(env,hit.rgb,hit.a);
        }
        // Both interfaces are drawn. Suppress the second image of the
        // illuminated floor in the anti-reflective laminate.
        let coating=mix(.023,.0075,twilight());
        return vec4f(env*vec3f(.91,.98,.97),coating+.26*grazing);
    }
    if on_panel(i) {
        let sample=textureLoad(panel_map,vec2i(i.clip.xy),0);
        let garden=cam.panel.y>0. && abs(cam.panel.w+33.32)<.01;
        let lawn=(cam.panel.x<0. && abs(cam.panel.w+29.47)<.01)
            || (cam.panel.y>0. && abs(cam.panel.w+12.12)<.01);
        if garden || lawn {
            let outside=mix(sky(reflect(dir,n)),sample.rgb,sample.a);
            return vec4f(outside*vec3f(.74,.86,.82),.32+.54*grazing);
        }
        if cam.panel.w==20.55 {
            let env=mix(sky(reflect(dir,n)),sample.rgb,sample.a);
            return vec4f(env*vec3f(.82,.89,.86),.34+.53*grazing);
        }
        if cam.panel.x>0. && abs(cam.panel.w+30.52)<.01 {
            let environment=mix(sky(reflect(dir,n)),sample.rgb,sample.a);
            return vec4f(environment*vec3f(.79,.90,.86),.137+.58*grazing);
        }
        // Both interfaces contribute. Slightly cool absorption along oblique paths.
        let path=1.-saturate(abs(dot(n,dir)));
        let env=mix(vec3f(.04,.06,.06),sample.rgb,sample.a);
        let haze=noise(vec2f(dot(i.p.xy,abs(n.yx)),i.p.z)*3.);
        let film=vec3f(.016,.031,.032)*(.5+haze)*(.2+path);
        return vec4f(env*vec3f(.93,1.,.99)+film,.068+.12*path*path+.69*grazing);
    }
    if cam.plane.z>0. {
        // Non-dominant panes viewed from inside reflect the room,
        // not the outdoor riverbank probe.
        if cam.eye.x>12. && cam.eye.x<30.5 && cam.eye.y>16. && cam.eye.y<33.3 && i.p.y>16. && i.p.x>12. {
            let room=mix(vec3f(.044,.035,.028),vec3f(.15,.11,.075),saturate(.5-dir.z));
            return vec4f(room*(.2+daylight()),.073+.45*grazing);
        }
        let lobby=cam.eye.x>12. && cam.eye.x<30.5 && abs(cam.eye.y)<9. && cam.eye.z>0. && cam.eye.z<5.9;
        if suite_weight(i.p)>.01 && (suite_weight(cam.eye.xyz)>.01 || lobby) {
            let ray=reflect(dir,n);
            let warm=mix(vec3f(.085,.061,.046),vec3f(.38,.31,.24),saturate(.45+ray.z));
            let satin=smoothstep(.32,.57,i.surface.x);
            return vec4f(mix(warm,vec3f(.54,.50,.43),satin),.063+.43*grazing+.31*satin);
        }
        if i.p.x< -21. && i.p.x> -25. && i.p.z< -8.5 && i.p.z> -10. && i.p.y>6. && i.p.y<12. {
            let ray=reflect(dir,n);
            let opening=saturate(ray.x)*daylight();
            return vec4f(vec3f(.062,.054,.045)+vec3f(.19,.25,.3)*opening,.06+.48*grazing);
        }
        let ray=reflect(dir,n);
        var env=bank_light(i.p,ray);
        // The distant bank capture is above the deck. Stop reflected
        // rays at the soffit or the facing wing before sampling open sky.
        if i.p.z< -.35 && abs(n.x)>.98 && abs(abs(i.p.x-2.775)-9.225)<.45 && abs(i.p.y)<33. && ray.x*(2.775-i.p.x)>0. {
            let soffit=(-.35-i.p.z)/max(.001,ray.z);
            let wing=18.45/max(.001,abs(ray.x));
            let hit=i.p+ray*min(soffit,wing);
            let ends=deck_ends(hit.y);
            let mask=smoothstep(-1.,1.,min(ends.x,ends.y))*smoothstep(.0,.3,-i.p.z-.35);
            let shade=mix(vec3f(.045,.054,.061),vec3f(.112,.108,.096),smoothstep(-.6,.6,wing-soffit));
            let surface=mix(vec3f(.024,.04,.042),shade,smoothstep(cam.sun.w-.4,cam.sun.w+.4,hit.z));
            env=mix(env,surface*(.06+daylight()*daylight_gain()),mask);
        }
        return vec4f(env*vec3f(.93,1.,.99),.077+.38*grazing);
    }
    let env=mix(vec3f(.033,.048,.051),sky(reflect(dir,n)),.16)*(.04+daylight());
    return vec4f(env,.045+.27*grazing);
}
@group(0) @binding(20) var density_map:texture_3d<f32>;
@group(0) @binding(24) var aeration_map:texture_3d<f32>;
@group(0) @binding(21) var pool_waves:texture_2d<f32>;
@group(0) @binding(26) var river_current:texture_2d<f32>;
@group(0) @binding(27) var river_depth:texture_2d<f32>;
fn reach_uv(p:vec2f)->vec2f {
    // Carry the last wet row onto the head of the particle sheet.
    let y=select(p.y,max(p.y,38.5625),p.y>37.5);
    return (vec2f(p.x,y)+vec2f(11.,92.))/vec2f(24.,152.);
}
fn bed_depth(p:vec2f)->f32 {
    return dot(textureSampleLevel(river_depth,linear_sampler,reach_uv(p),0.).rg,vec2f(2.55,652.8));
}
fn reach_weight(p:vec2f)->f32 {
    let pool=smoothstep(-92.,-86.,p.y)*(1.-smoothstep(28.,34.,p.y));
    let inlet=smoothstep(37.87,38.5,p.y)*(1.-smoothstep(54.,60.,p.y));
    return (pool+inlet)*
        smoothstep(-11.,-10.,p.x)*(1.-smoothstep(12.,13.,p.x));
}

// Integrate the simulated density in metres along a camera or reflection
// ray, stopping at the first opaque surface. Each fall occupies 108 slices.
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
    var travel=0.;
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
            let mix_cell=textureSampleLevel(aeration_map,linear_sampler,uvw,0.);
            let state=saturate(mix_cell.rgb/max(.004,mix_cell.a));
            let age=state.r*(255./120.);
            let phase=cam.eye.w-age;
            let churn=noise(vec2f(p.x*3.3+p.y*.34,phase*6.));
            let filament=noise(vec2f(p.x*9.+p.y*.8,phase*26.)+1.8*churn);
            let spray=state.b;
            let white=state.g;
            // Integrate the parcel path over a short shutter interval. This
            // preserves gaps between jets without freezing voxel-sized beads.
            let reach=min(p.z,9.-p.z);
            let offset=vel*vec3f(.0065/12.,.0065/7.,.0065/18.)*smoothstep(.06,.40,reach);
            let before=textureSampleLevel(density_map,linear_sampler,uvw-offset,0.).r;
            let after=textureSampleLevel(density_map,linear_sampler,uvw+offset,0.).r;
            let far0=textureSampleLevel(density_map,linear_sampler,uvw-2.*offset,0.).r;
            let far1=textureSampleLevel(density_map,linear_sampler,uvw+2.*offset,0.).r;
            let mass=.30*cell.r+.22*(before+after)+.13*(far0+far1);
            let drop=noise(vec2f(p.x*37.+p.y*6.,(p.z-vel.z*.013)*28.-phase*19.));
            let density=mass*(.81+1.33382*(filament-.5)*white)*mix(1.,.23+2.63*drop*drop,spray);
            let falloff=smoothstep(.0,.8,p.z);
            let edge=smoothstep(.001,.034,density+.10*spray);
            let extinction=1.-exp(-density*edge*step_m*(1.2664+(1.-falloff)*23.+6.41581*white));
            let scatter=mix(vec3f(.023,.047,.049),vec3f(.80,.825,.86),
                saturate(.03+.91*white+.18*(filament-.5)*white));
            let up=textureSampleLevel(density_map,linear_sampler,uvw+vec3f(0.,0.,min(.011,(8.937-p.z)/18.)),0.).r;
            let rim=1.-.27*mass-.25*up+0.30157*(churn-.5);
            light+=remaining*extinction*scatter*rim;
            travel+=age*remaining*extinction;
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
    let age=travel/opacity;
    let drop=max(0.,cam.falls[id].w+.16-p.z);
    // Project only subcell detail onto a mean ballistic streamline.
    // The nearest root of z = head - g/2 * ((lip-y)/speed)^2 stays
    // continuous when separate jets overlap in an oblique view.
    let run=6.23-start.y;
    let accel=4.905/(3.18*3.18);
    let qa=accel*ray.y*ray.y;
    let qb=ray.z-2.*accel*run*ray.y;
    let qc=start.z-cam.falls[id].w-.16+accel*run*run;
    let det=qb*qb-4.*qa*qc;
    let hit=2.*qc/max(.001,sqrt(max(0.,det))-qb);
    let plane=start+hit*ray;
    let aligned=det>0. && hit>0. && abs(plane.y-p.y)<1.6 && plane.y<6.23;
    let phase=cam.eye.w-select(sqrt(2.*drop/9.81),(6.23-plane.y)/3.18,aligned);
    let uv=vec2f(select(p.x,plane.x,aligned),phase);
    // The same advected streamline is sampled at decreasing widths.
    // Fold fine bubbles around slower coherent strands. Their apparent
    // length grows with the water speed near the bottom of the drop.
    let rope=noise(uv*vec2f(4.369,7.06)+age*.21);
    let twist=noise(uv*vec2f(7.2,16.)+vec2f(rope,rope*.38));
    let line=uv+vec2f(.18*(twist-.5)+0.195*(rope-.5),.016*(rope-.5));
    let foam=noise(line*vec2f(6.,23.)+age*.37);
    let strand=noise(line*vec2f(14.483,43.687)+vec2f(1.49,.64)*foam);
    let coord=line*vec2f(64.,190.)+vec2f(1.6,.68)*strand;
    let shutter=vec2f(0.,190./720.);
    let bead=(noise(coord-shutter)+noise(coord)+noise(coord+shutter))/3.;
    let air=saturate(spray_light/opacity);
    let variation=(0.432*breakup*(rope-.5)+.33*breakup*(foam-.5)+0.654*(strand-.5)+
        0.87*fine*(bead-.5))*air*smoothstep(.05,.57,drop);
    // A rebounding sheet has left the ballistic trajectory. Use the
    // integrated droplet breakup there, without stretching the projected
    // fine detail across the collision surface.
    let coherence=select(0.,1.-smoothstep(.45,1.32,abs(plane.y-p.y)),aligned);
    let impact=vec2f(p.x+.39*p.y,p.z)*vec2f(56.,34.);
    let mist=noise(impact+vec2f(-3.,24.)*cam.eye.w);
    let modulation=mix(.31*(mist-.5)*air*fine,variation,coherence);
    let cover=saturate(opacity+5.108*modulation*opacity*remaining);
    let position=source+p;
    let up=vec3f(0.,0.,1.);
    let sky_access=openness(position,up);
    let beam=transmission(position)*sun_disk(position,up)*water_light(p,id);
    let lighting=vec3f(daylight()*(.21+1.551*sky_access+.86*beam)+.02*(1.-twilight()))
        +.54*falls_spots(position,vec3f(0.));
    let radiance=lighting*light/opacity*max(.12,1.+1.216*modulation);
    return mix(bg,radiance,cover);
}

fn pool_uv(p:vec2f,id:u32)->vec2f {
    let local_point=p-cam.falls[id].xy;
    let uv=clamp((local_point+vec2f(2.,10.))/16.,vec2f(.012),vec2f(.988));
    return vec2f(uv.x,(uv.y+f32(id))*.5);
}
@vertex fn vs_river(v:Vertex)->Varying {
    var i=local(v,cam.view,false);
    if i.p.x>160. {return i;}
    let id=u32(i.p.y< -110.);
    if v.surface.z==28. {
        // Find the upper density contour in each column. Integrating
        // coverage from above damps the effect of isolated droplets.
        let q=i.p-cam.falls[id].xyz;
        let run=6.5-q.y;
        let top=min(8.86,q.z+.50-.36*run*run);
        let xy=q.xy/vec2f(12.,7.);
        var h=0.;
        var sum=0.;
        for(var j=0;j<20;j++){
            let z=top-f32(j)/12.;
            let uvw=vec3f(xy,(z+9.*f32(id))/18.);
            let m=textureSampleLevel(density_map,linear_sampler,uvw,0.).r;
            let w=smoothstep(.022,.34,m)*(1.-sum);
            sum+=w;
            h+=w*z;
        }
        let attach=smoothstep(.0,.48,run);
        let level=h/max(.001,sum)+.042;
        let slope=max(0.,run-.37);
        let path=.024-.51*slope*slope;
        let surface=mix(path,clamp(level-q.z,path-.27,path+.25),.69*smoothstep(.09,.68,sum));
        i.p.z+=attach*surface;
        // Sample lateral density at the surface. Interpolating these
        // normals removes mirror-like triangles along narrow notches.
        let center=vec3f(xy,(i.p.z-cam.falls[id].z+9.*f32(id))/18.);
        let left=textureSampleLevel(density_map,linear_sampler,center,0.,vec3i(-1,0,0)).r;
        let right=textureSampleLevel(density_map,linear_sampler,center,0.,vec3i(1,0,0)).r;
        let front=textureSampleLevel(density_map,linear_sampler,center,0.,vec3i(0,-1,0)).r;
        let back=textureSampleLevel(density_map,linear_sampler,center,0.,vec3i(0,1,0)).r;
        i.n=normalize(vec3f(.54*attach*(left-right),-1.02*slope+.30*attach*(front-back),1.));
        i.surface=vec3f(run,sum,28.);
    }
    let uv=pool_uv(i.p.xy,id);
    let height=textureSampleLevel(pool_waves,linear_sampler,uv,0.).x;
    let pool=1.-smoothstep(.1,.5,abs(i.p.z-cam.falls[id].z));
    let q=i.p.y+.38*cam.eye.w;
    let river=textureSampleLevel(river_current,linear_sampler,reach_uv(i.p.xy),0.);
    let swell=.012*sin(1.83*q+.83*i.p.x)+.009*sin(2.21*i.p.x-q);
    // The shared row is pinned to the particle sheet's inlet.
    let attach=smoothstep(0.,.48,abs(i.p.y-cam.falls[id].y-6.5));
    i.p.z+=attach*mix(swell,.64*river.w,reach_weight(i.p.xy))+pool*height;
    i.clip=cam.view*vec4f(i.p,1.);
    return i;
}
// Wet bubbles have a bright rim and a translucent centre. Evaluate
// only cells large enough to be resolved at this footprint.
fn bubble_film(q:vec2f,span:f32)->f32 {
    let grain=1.-smoothstep(.0018,.009,span);
    if grain<=0. {return 0.;}
    let scaled=q*103.+1.3*vec2f(noise(q*17.),noise(q*19.+6.));
    let id=floor(scaled);
    let key=hash(id);
    let d=fract(scaled)-.5+.26*(vec2f(hash(id+1.35),hash(id-3.1))-.5);
    let radius=.045+.29*key;
    let r=length(d);
    let width=max(.039,span*42.);
    let ring=1.-smoothstep(.015,.015+width,abs(r-radius));
    let inside=1.-smoothstep(radius-width,radius+width,r);
    return grain*(.32*ring-.27*inside+.22*(key-.5));
}
// Wave vectors are radians per metre. Use the gravity-capillary
// dispersion relation and integrate out unresolved short crests.
fn wave_train(q:vec2f,k:vec2f,t:f32,span:f32,v:vec2f)->vec2f {
    let w=length(k);
    let omega=sqrt(w*(9.81+.000073*w*w));
    let area=1.-smoothstep(1.2,3.5,span*w);
    let shutter=1.-smoothstep(96.,222.,abs(omega+dot(k,v)));
    let phi=dot(q,k)-omega*t;
    let c=cos(phi);
    return k/w*(c+.19*(2.*c*c-1.))*area*shutter;
}
fn wave_slopes(q:vec2f,t:f32,span:f32,v:vec2f)->vec2f {
    let large=.061*wave_train(q,vec2f(5.1,-9.3),t,span,v)
        +.044*wave_train(q,vec2f(-11.6,-12.7),t,span,v)
        +.052*wave_train(q,vec2f(2.1,20.9),t,span,v)
        +.047*wave_train(q,vec2f(-22.5,14.9),t,span,v);
    let medium=.035*wave_train(q,vec2f(36.8,18.4),t,span,v)
        +.034*wave_train(q,vec2f(-33.4,-42.1),t,span,v)
        +.031*wave_train(q,vec2f(9.8,-69.9),t,span,v)
        +.027*wave_train(q,vec2f(-84.2,28.6),t,span,v);
    let fine=.025*wave_train(q,vec2f(61.,98.9),t,span,v)
        +.021*wave_train(q,vec2f(135.,-102.),t,span,v)
        +.016*wave_train(q,vec2f(-48.,203.),t,span,v)
        +.012*wave_train(q,vec2f(-255.,-113.),t,span,v);
    return large+medium+fine;
}

fn flow_surface(p:vec2f,v:vec2f,phase:f32,t:f32,span:f32)->vec4f {
    // Trace the midpoint as well as the origin. A streamline can turn
    // sharply within the lifetime of one packet of surface detail.
    let dt=(phase-.5)*.86;
    let mid=textureSampleLevel(river_current,linear_sampler,reach_uv(p-v*.5*dt),0.);
    // Give each packet its own origin. Reusing the same texture patch
    // every half cycle made streaks rock back and forth in fast water.
    let birth=round(2.*(t/.86-phase));
    let offset=vec2f(13.41,7.37)*(birth%127.);
    let q=p-mix(v,mid.xy,reach_weight(p)*(1.-smoothstep(22.,28.,p.y)+smoothstep(38.5,40.,p.y)))*dt+offset;
    let curl=noise(q*2.4+vec2f(.21*t,0.));
    let fold=vec2f(noise(q*vec2f(5.,7.)+curl),noise(q*vec2f(8.,4.)-curl));
    let cap=vec2f(noise(q*19.+fold),noise(q*27.-fold));
    // Three taps along the local current stretch the film without
    // coupling its phase to the distance from the world origin.
    let filaments=q*vec2f(16.,18.)+.91*fold+.33*cap;
    let line=v*.31;
    let lace=.5*noise(filaments)+.25*(noise(filaments+line)+noise(filaments-line));
    // During a 1/120 s exposure the flow sweeps tiny bubbles over
    // several pixels. Integrate the unresolved film along its travel.
    let smear=length(v)/120.;
    let footprint=max(span,smear);
    let micro=1.-smoothstep(.006,.028,footprint);
    let pores=(noise(q*49.+cap+.4*fold)-.5)*micro;
    let fine=bubble_film(q+.008*cap,footprint);
    let slopes=wave_slopes(q+.035*(fold-.5)+.008*(cap-.5),t,span,v);
    // Once a wave packet spans only a few pixels, its coherent
    // harmonics alias into parallel rows. Keep the larger advected
    // folds and integrate the smaller slopes over the pixel.
    let distant=smoothstep(.027,.121,span);
    let broad=vec2f(noise(q*vec2f(2.18,1.46)+curl),noise(q*vec2f(1.59,2.47)-curl));
    let coarse=.121*(broad-.5)+.089*(fold-.5)*(1.-smoothstep(.096,.29,span));
    return vec4f(mix(slopes+.091*(fold-.5)+.052*(cap-.5),coarse,distant),
        .38*curl+.28*fold.x+.12*fold.y+.22*lace+.24*(cap.y-.5)+.24*pores,
        .36*pores+.28*(lace-.5)+fine);
}
// Distorted cellular gravel. Distance to the second centre controls
// how much of each embedded stone is visible above its neighbours.
fn cobble(at:vec2f)->vec3f {
    let tile=floor(at);
    let f=fract(at);
    var first=10.;
    var second=10.;
    var edge=vec2f(0.);
    var shade=0.;
    for(var y=-1;y<=1;y++) {
        for(var x=-1;x<=1;x++) {
            let offset=vec2f(f32(x),f32(y));
            let id=tile+offset;
            let key=hash(id+13.5);
            let d=f-offset-.14-.72*vec2f(hash(id),hash(id+4.17));
            let r=dot(d,d)*(.78+.45*key);
            if r<first {
                second=first;
                first=r;
                edge=d;
                shade=key;
            } else {second=min(second,r);}
        }
    }
    let rim=smoothstep(.0,.14,second-first);
    let light=clamp(1.+dot(cam.sun.xy,edge)*1.3,.4,1.5);
    let tint=mix(vec3f(.052,.057,.056),vec3f(.216,.172,.126),shade);
    return tint*(.42+.58*rim*light);
}

// A refracted ray samples a fixed gravel bed. Shorten the ray if a
// sloping bank rises before the first depth estimate.
fn through_water(p:vec2f,v:vec3f,n:vec3f,span:f32,light:f32,ambient:f32,deep:vec3f)->vec3f {
    let h=bed_depth(p);
    if h>3. {return deep;}
    let ray=refract(-v,n,.7502);
    let slope=ray.xy/max(.45,-ray.z);
    let path=min(h,min(.5*h+bed_depth(p+slope*.5*h),bed_depth(p+slope*h)+.12));
    let at=p+slope*path;
    let silt=noise(at*1.7);
    let gravel=noise(at*14.+silt);
    let grit=noise(at*89.);
    let warp=vec2f(gravel,noise(at*23.))-.5;
    let sand=mix(vec3f(.062,.062,.055),vec3f(.135,.105,.078),silt);
    var stone=vec3f(.098,.088,.075);
    let resolved=1.-smoothstep(.014,.063,span);
    if resolved>0. {
        let coarse=cobble(at*vec2f(8.2,10.9)+.35*warp);
        let fine=cobble(at*vec2f(26.,33.)+.47*warp);
        stone=mix(stone,mix(coarse,fine,.45*smoothstep(.32,.63,silt)),resolved);
    }
    let dry=mix(stone,sand,.25)*(.66+.65*gravel+.44*(grit-.5)*(1.-smoothstep(.004,.02,span)));
    let contact=mix(.27,1.,smoothstep(.0,.14,path));
    let bed=dry*(.14*ambient+.39*light)*daylight_gain()*daylight()*contact;
    let distance=path*(1./max(.45,-ray.z)+1.25);
    let visible=exp(-distance*vec3f(1.38,.78,.68))*(1.-smoothstep(2.,3.,h));
    return mix(deep,bed,visible);
}

// The forest pool has no through-current. Wind packets cross the
// clearing, dying out where sedges shelter the shallow margins.
fn trail_pool(p:vec3f,v:vec3f,depth:f32,span:f32)->vec4f {
    let t=cam.eye.w;
    let q=p.xy-vec2f(301.,180.);
    // Only strong patches of the canopy breeze reach the surface.
    // Let the wave phase run continuously even when a patch dies away.
    let wind=noise(q*.29-vec2f(.37,.12)*t)+.31*sin(forest_phase(p.xy,t));
    let gust=smoothstep(.95,1.21,wind)*smoothstep(.14,.62,depth);
    var slope=vec2f(0.);
    if gust>0. {
        let fetch=q+.12*vec2f(noise(q*.77),noise(q*.58));
        slope=gust*(.008*wave_train(fetch,vec2f(16.3,5.7),t,span,vec2f(0.))
            +.005*wave_train(fetch,vec2f(28.7,-4.8),t,span,vec2f(0.))
            +.003*wave_train(fetch,vec2f(42.1,24.5),t,span,vec2f(0.)));
    }
    let n=normalize(vec3f(slope,1.));
    let ray=reflect(-v,n);
    let hit=cam.mirror*vec4f(p+ray*17.,1.);
    let uv=hit.xy/max(.01,hit.w)*vec2f(.5,-.5)+.5;
    // Keep the last valid tree silhouette when a short wave moves
    // the reflected ray a few pixels past the capture edge.
    let bank=textureSampleLevel(reflection,linear_sampler,clamp(uv,vec2f(.002),vec2f(.998)),0.);
    let env=bank.rgb+sky(ray)*(1.-bank.a);
    let f=.021+.979*pow(1.-saturate(dot(n,v)),5.);
    let path=depth*inverseSqrt(.44+.56*v.z*v.z);
    let grit=fbm((q-slope*depth*.15)*6.);
    let bed=vec3f(.092,.066,.034)*(.4+grit);
    let liquid=mix(vec3f(.007,.019,.016),bed,exp(-vec3f(3.7,2.6,2.8)*path));
    let sun=sun_disk(p,vec3f(0.,0.,1.))*transmission(p)*daylight();
    let glint=pow(saturate(dot(ray,cam.sun.xyz)),850.)*sun;
    let water=mix(liquid*(.018+daylight()+.83*sun),env,f)+light_color()*glint*3.;
    return vec4f(haze(water,-v,distance(p,cam.eye.xyz)),-2.08);
}

@fragment fn fs_water(i:Varying)->@location(0) vec4f{
    let p=i.p;
    let v=normalize(cam.eye.xyz-p);
    let t=cam.eye.w;
    let lower=p.y< -110.;
    let footprint=min(1.,max(length(dpdx(p.xy)),length(dpdy(p.xy))));
    if p.x>160. {return trail_pool(p,v,i.albedo.x,footprint);}
    // The same surface grid drives displacement, aeration and wave slopes.
    let id=u32(lower);
    let pool=cam.falls[id].xyz+vec3f(6.,2.6,0.);
    let waves_uv=pool_uv(p.xy,id);
    let base=1.-smoothstep(.25,.75,abs(p.z-pool.z));
    let weight=reach_weight(p.xy);
    let river=textureSampleLevel(river_current,linear_sampler,reach_uv(p.xy),0.);
    let wave=textureSampleLevel(pool_waves,linear_sampler,waves_uv,0.)*base*
             smoothstep(-10.,-7.,p.y-cam.falls[id].y);
    let dx_wave=textureSampleLevel(pool_waves,linear_sampler,waves_uv,0.,vec2i(1,0))-
                textureSampleLevel(pool_waves,linear_sampler,waves_uv,0.,vec2i(-1,0));
    let dy_wave=textureSampleLevel(pool_waves,linear_sampler,waves_uv,0.,vec2i(0,1))-
                textureSampleLevel(pool_waves,linear_sampler,waves_uv,0.,vec2i(0,-1));
    let grad=vec2f(dx_wave.x,dy_wave.x)*4.*base;
    // Velocity in metres per second, from the solver's circulation
    // and pressure differences at cell faces (0.125 m at 120 Hz).
    let velocity=clamp(7.5*(vec2f(dy_wave.y,-dx_wave.y)-.58*vec2f(dx_wave.w,dy_wave.w))
        -vec2f(0.,.09),vec2f(-2.6),vec2f(2.6));
    let down=pool.y-p.y;
    let across=p.x-pool.x-clamp(down,0.,16.)*select(.16,-.18,lower);
    let plume=saturate(wave.w*1.5+.42*wave.z);
    let near_pool=base*(1.-smoothstep(5.,17.,abs(down)));
    let rapid=smoothstep(61.,66.,-p.y)*(1.-smoothstep(70.,79.,-p.y));
    let channel=smoothstep(.48,1.37,length(river.xy));
    let fast=max(rapid*(.21+.79*channel),plume);

    // Separate advected layers keep shear bounded even on long walks. The pool
    // drifts south slowly while entrained bubbles and ripples pass over it.
    let lip=smoothstep(1.8,4.,p.z-pool.z)*(1.-smoothstep(6.5,9.8,p.y-cam.falls[id].y));
    let q=vec2f(p.x,p.y+.38*t);
    let stream=vec2f(across,p.y+1.56*t);
    let detail=1.-smoothstep(.045,.30,footprint);
    let dx=length(dpdx(p.xy));
    var a=.5;
    var b=.5;
    var eddy=.5;
    var curl=.5;
    var n=vec3f(0.,0.,1.);
    if weight<1. {
        a=fbm(q*vec2f(1.4,2.8)+vec2f(.22*t,0));
        b=fbm(q*vec2f(4.,7.)-vec2f(.6*t,t));
        eddy=fbm(stream*vec2f(1.3,.65)+vec2f(a,b)*1.1);
        curl=fbm(q*vec2f(1.3,2.8)+vec2f(.5*b,a+eddy*fast));
        let ripple=sin(19.*q.y+9.*a+3.*sin(q.x*.8+t*.64))*detail;
        // Match the length of wavelets across and along the current. The finer
        // train travels obliquely, breaking up long bands of reflected sky.
        let capillary=detail*(noise(q*vec2f(12.,18.)+vec2f(t*2.,a*4.))-.5);
        let slopes=vec2f((a-.5)*.47+.29*(mix(b,eddy,fast)-.5)+.17*capillary,
                         (curl-.5)*.54+.33*(b-.5)+.062*ripple+.33*capillary);
        // Short, oblique capillary waves are unresolved along grazing rays.
        // Keep their cross-stream variation until the near pixel footprint grows.
        let short=1.-smoothstep(.018,.064,dx);
        let fine_slope=vec2f(noise(vec2f(q.x*27.+a,q.y*8.-t*.62)),
                              noise(vec2f(q.x*31.-.43*t,q.y*12.+b)))-.5;
        // Short waves break up the return current around impact sites.
        n=normalize(vec3f(slopes*(.66+.46*fast+0.28501*near_pool)*(.56+.44*detail)
            +fine_slope*short*(.15+.18*fast+0.07932*near_pool)-grad*(1.+near_pool),1.));
    }
    // Blend independent moving normals. Interpolating velocities in the
    // phase instead would stretch the upstream ripples more every second.
    if lip>0. {
        let jet=vec2f(p.x,p.y+3.12*t);
        let fold=fbm(jet*vec2f(3.8,2.1));
        let edge=noise(jet*vec2f(13.,6.7)+fold*2.);
        let wavelet=noise(jet*vec2f(32.,23.)+edge);
        let slope=vec2f(.39*(fold-.5)+.18*(wavelet-.5),.35*(edge-.5)+.15*(wavelet-.5));
        n=normalize(mix(n,vec3f(slope,1.),.86*lip));
    }
    let local_pool=p.xy-pool.xy;
    let plunge=base*(1.-smoothstep(5.,7.,abs(local_pool.x)))*
        smoothstep(-11.,-6.,local_pool.y)*(1.-smoothstep(3.,4.2,local_pool.y));
    let active_flow=max(plunge,weight);
    // Converge towards the particle launch speed only in the last
    // metre. Preserve lateral currents from the bank upstream.
    let approach=lip*(1.-smoothstep(6.5,7.65,p.y-cam.falls[id].y))*weight;
    let current=mix(river.xy,velocity,plunge)-vec2f(0.,approach*(3.12+river.y));
    let east=textureSampleLevel(river_current,linear_sampler,reach_uv(p.xy),0.,vec2i(1,0));
    let west=textureSampleLevel(river_current,linear_sampler,reach_uv(p.xy),0.,vec2i(-1,0));
    let north=textureSampleLevel(river_current,linear_sampler,reach_uv(p.xy),0.,vec2i(0,1));
    let south=textureSampleLevel(river_current,linear_sampler,reach_uv(p.xy),0.,vec2i(0,-1));
    // A dry cell has no water level. Mirror the adjacent wet height
    // instead of introducing a jump to zero along the rock edge.
    let bend=vec2f(select(east.w,river.w,all(east==vec4f(0.)))-select(west.w,river.w,all(west==vec4f(0.))),
                   select(north.w,river.w,all(north==vec4f(0.)))-select(south.w,river.w,all(south==vec4f(0.))));
    let turbulence=weight*smoothstep(.16,.97,length(east.xy-west.xy)+length(north.xy-south.xy));
    var moving_foam=.5;
    var membrane=0.;
    if active_flow>.001 {
        // Crossfade two short-lived backtraces. Each coordinate resets
        // at zero weight so the field never stretches with elapsed time.
        let phase=fract(t/.86);
        let phase2=fract(phase+.5);
        let m=flow_surface(p.xy,current,phase,t,footprint);
        let l=flow_surface(p.xy,current,phase2,t,footprint);
        // Preserve variance through the crossfade so the normal field
        // and foam do not fade in and out twice per packet lifetime.
        let blend=1.-abs(phase*2.-1.);
        let mean=vec4f(0.,0.,.5,0.);
        let advected=mean+(mix(l,m,blend)-mean)*inverseSqrt(blend*blend+(1.-blend)*(1.-blend));
        moving_foam=advected.z;
        membrane=advected.w;
        a=mix(a,moving_foam,weight);
        curl=mix(curl,moving_foam,weight);
        // Centred differences across two 12.5 cm current cells.
        let standing=weight*bend*(.64/.25);
        // The DEM normal at the last sample spans the 6.5 m drop.
        let bed_slope=i.n.xy/max(i.n.z,.25)*(1.-lip);
        n=normalize(mix(n,vec3f(advected.xy*(.42+.54*length(current)+.97*plume+.79*river.z*weight+.76*turbulence)-grad*plunge-standing+bed_slope,1.),active_flow));
    }
    let sheet=i.surface.z>27.;
    let run=i.surface.x;
    if sheet {
        n=normalize(i.n+n-vec3f(0.,0.,1.));
    }
    let pond=smoothstep(75.,90.,p.y)*(1.-smoothstep(105.,122.,p.y));
    if pond>0. {
        // Short wind crests break up the distant treeline independently
        // of the slow broad swell. Filter each band at its projected width.
        let a=p.xy+vec2f(.16,-.08)*t;
        let b=p.xy-vec2f(.12,.09)*t;
        let train=sin(39.*a.x+5.*a.y+4.*noise(a*2.1))*(1.-smoothstep(.041,.106,footprint));
        let crossing=sin(74.*b.x-9.*b.y+6.*noise(b*3.2))*(1.-smoothstep(.022,.061,footprint));
        let breeze=.42+.58*noise(p.xy*.61-.19*t);
        let ripple=breeze*(vec2f(.014,.002)*train+vec2f(.009,-.002)*crossing);
        n=normalize(vec3f(mix(n.xy,n.xy*.19+ripple,pond),n.z));
    }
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
    // The angular error of an offset reflection plane shrinks
    // with distance. Keep the far reach in the same reflection.
    let miss=abs(p.z+cam.plane.w)/max(1.,distance(cam.eye.xyz,p)*.050);
    let coverage=border*(1.-smoothstep(.2,3.,miss))*(1.-smoothstep(36.,65.,cam.eye.z));
    // A ray that hits the back of another ripple sees the pool, not
    // unoccluded sky. Blend over the unresolved distribution of slopes.
    let horizon=smoothstep(-.085,.084,dir.z);
    let sky_return=mix(vec3f(.047,.048,.035)*daylight(),sky_light,horizon);
    var reflected=mix(sky_return,s.rgb+sky_return*(1.-s.a),coverage);
    // Grazing facets can point into the water. At night the contrast
    // of the lit windows makes even single back-facing samples flash.
    let night=twilight();
    if night>0. {
        let trough=vec3f(.0012,.0021,.0024);
        let visible=smoothstep(-.012,.065,dir.z);
        reflected=mix(reflected,mix(trough,reflected,visible),night);
    }
    // When the mirror follows the upper ledge the lower river still
    // sees the gorge. Use the existing horizon capture for that reach.
    let below=smoothstep(.3,2.8,-cam.plane.w-cam.sun.w)*(1.-smoothstep(.3,3.,p.z-cam.sun.w));
    // From the wings, transition to the cached gorge before retiring the planar pass.
    let distant=smoothstep(15.,21.,abs(cam.eye.x))*(1.-smoothstep(35.,41.,abs(cam.eye.y)))*smoothstep(-2.,0.,cam.eye.z);
    if max(below,distant)>0. {
        let bank=bank_light(p,dir);
        reflected=mix(reflected,bank,below*horizon);
        reflected=mix(reflected,mix(sky_return,bank,horizon),distant);
    }
    // Only the lower reach faces the falling volume.
    if base>.0 {reflected=cascade(reflected,p,dir,100.,id);}
    let sunlit=sun_disk(p,vec3f(0,0,1))*daylight()*transmission(p);
    let sparkle=pow(saturate(dot(dir,cam.sun.xyz)),520.)*sunlit;
    let access=openness(p,vec3f(0,0,1));
    let body=i.albedo*vec3f(1.03,.303,.298)*(.29+.38*sunlit+.24*a)*(.025+.065*(1.-night)+daylight());
    var lace=moving_foam;
    var fizz=.5+membrane;
    var folds=moving_foam;
    if weight<1. {
        let streak=fbm(stream*vec2f(3.7,1.22)+vec2f(eddy*2.3,a*.85));
        // Turbulence produced at impact outlasts the entrained bubbles.
        lace=noise(stream*vec2f(14.,11.)+vec2f(b,streak)*3.);
        fizz=noise(stream*vec2f(49.,42.)+b*3.);
        let roil=fbm(stream*vec2f(1.74,1.1)+vec2f(eddy,streak)*1.48);
        folds=mix(.53*roil+.31*streak+.16*eddy+.27*(lace-.5)+.25*detail*(fizz-.5),moving_foam,active_flow);
    }
    let concentration=saturate(wave.z+5.9*wave.z*(1.-wave.z)*(folds-.5));
    let trail=concentration*(.47+.68*folds)+.68*near_pool*smoothstep(.006,.108,wave.z)*smoothstep(.43,.64,folds);
    // Concentrate breaking crests at abrupt changes in flow. Fast
    // transport alone does not turn an entire reach into whitewater.
    let collision=smoothstep(.13,.93,length(bend)*4.+turbulence);
    let cap=rapid*smoothstep(.68,1.36,length(current))*(.18+.82*collision)
        *smoothstep(.48,.78,moving_foam);
    let boil=smoothstep(.012,.27,wave.w);
    // Film ruptures along the locally stretched bubble fronts.
    let holes=smoothstep(.22,.74,folds+.24*(fizz-.5)+.28*(lace-.5));
    // Carry returning air through the overlap with the impact pool.
    let bubbles_in_wake=max(weight,.52*plunge*select(1.,0.,lower))*smoothstep(.016,.38,river.z);
    let film=moving_foam+.32*membrane;
    let cell=1.-smoothstep(.019,.124,abs(film-.63));
    let wake=(.49*bubbles_in_wake+.39*turbulence)*(.57*smoothstep(.54,.82,film)+.28*cell);
    let coverage_foam=saturate(cap+wake+(1.-0.40874*(1.-holes))*(trail*1.06731+boil*(0.33636+.93*holes)));
    let foam=saturate(coverage_foam+membrane*min(.83,coverage_foam*2.));
    let swell=vec3f(.045,.092,.095)*(.16+.74*curl*curl)*(.19+.81*fast)*daylight();
    let deep=(body+swell)*daylight_gain()*(.37+.81*access)*(1.-0.78061*near_pool);
    var liquid=deep;
    if weight>0. && !sheet {
        liquid=mix(deep,through_water(p.xy,v,n,footprint,sunlit,access,deep),weight*(1.-approach));
    }
    liquid=mix(liquid,vec3f(.038,.031,.019)*daylight(),pond);
    let clear=mix(liquid,reflected*mix(vec3f(1.),vec3f(0.53942,0.45942,0.40442),near_pool),.95*fresnel)
        +light_color()*sparkle*4.;
    let spots=falls_spots(p,n);
    let bubbles=vec3f(.84,.88,.89)*(daylight_gain()*daylight()*(0.2535+.52*access+.35*sunlit)+.48*spots);
    let scatter=clamp(.44+.38*(folds-.5)+detail*.66*(fizz-.5),.055,1.3);
    // Interior spill through the walk-on panels catches moving facets below.
    var spill=vec3f(0.);
    if abs(p.y)<26. && abs(p.x-2.775)<15. && twilight()>0. {
        let diffusion=.19+.65*abs(n.x)+.52*abs(n.y);
        spill=panel_spill(p,n)*diffusion*(1.-fresnel);
    }
    let c=mix(clear+.04*spots+spill,bubbles*scatter,foam*mix(1.,.49+.51*foam,weight*(1.-plunge)));
    if sheet {
        if run>1.49 {discard;}
        let local=p-cam.falls[id].xyz;
        let uvw=vec3f(local.xy/vec2f(12.,7.),(local.z-.09+9.*f32(id))/18.);
        let m=textureSampleLevel(aeration_map,linear_sampler,uvw,0.);
        let air=saturate(m.g/max(m.a,.004));
        // The interface contributes reflected light. Leave depth intact
        // so the volume pass can still see the bed through clear liquid.
        let amount=mix(1.,smoothstep(.12,.89,i.surface.y),smoothstep(.0,.40,run));
        let foam=smoothstep(.08,.78,air+.41*(lace-.5)+.42*(fizz-.5));
        let cover=amount*(1.-smoothstep(.36,1.49,run))*(1.-.54*air);
        let sky=mix(vec3f(.035,.062,.051)*daylight(),sky_light,smoothstep(.03,.52,dir.z));
        let surface=mix(clear,sky,.20*run*access);
        let white=mix(surface*vec3f(.44,.41,.39),bubbles,foam);
        // The mesh and particle sheet share the same first row.
        // Match the river illumination until the sheet rolls over.
        let roll=smoothstep(0.,.52,run);
        return vec4f(mix(haze(c,-v,distance(p,cam.eye.xyz)),white,roll),cover);
    }
    // Transmittance is integrated above. Store a temporal response in
    // the unused negative range of the HDR coverage channel.
    let pixels=length(current)/max(.001,footprint*60.);
    let response=active_flow*smoothstep(.42,4.,pixels)*(.19+.31*foam);
    return vec4f(haze(c,-v,distance(p,cam.eye.xyz)),-2.-response);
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
    let scale=vec3f(6.216,6.524,2.694);
    let center=pool+vec3f(.25,-1.105,0.451);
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
    let density=pow(1.-d2,1.916)*(.024+0.12*billow+0.178*impact);
    let opacity=1.-exp(-density*(hi-lo)*length(ray));
    let tint=(vec3f(0.424,0.472,0.54)*daylight()+.16*falls_spots(pool+p,vec3f(0.)))*(.887+.49*billow);
    return mix(col,tint,opacity);
}
@group(0) @binding(29) var<storage,read> last_eye:vec2f;
@group(0) @binding(30) var<storage,read_write> next_eye:vec2f;
struct Meter {
    @builtin(position) pos:vec4f,
    @location(0) @interpolate(flat) adaptation:f32,
}
// Meter the linear HDR image once per fullscreen triangle vertex. Count
// bright coverage so a tiny filament cannot push the forest into black.
@vertex fn vs_meter(@builtin(vertex_index) id:u32)->Meter {
    let p=vec2f(f32((id<<1u)&2u),f32(id&2u));
    var response=twilight();
    if response>0. {
        var lit=0.;
        for(var j=0;j<256;j++){
            let at=(vec2f(f32(j%16),f32(j/16))+.5)/16.;
            let rgb=textureSampleLevel(color,linear_sampler,at,0.).rgb;
            lit+=smoothstep(.008,.11,dot(rgb,vec3f(.2126,.7152,.0722)));
        }
        response*=1.-smoothstep(.03,.51,lit/256.);
        // In the den, dark equipment fills most of the image even under
        // the ceiling strips. The surrounding electric light still enters
        // the eye when the camera faces the river or a rack of weights.
        let margin=min(cam.eye.xyz-vec3f(-29.45,-34.1,-9.77),
                       vec3f(-6.45,12.1,-5.29)-cam.eye.xyz);
        let den=smoothstep(0.,.65,min(margin.x,min(margin.y,margin.z)));
        response*=1.-.96*den;
        // Simulation seconds, not frame counts. Recover more slowly after
        // leaving the light. Initialize stills and discontinuous seeks locally.
        let dt=cam.eye.w-last_eye.y;
        // A zeroed buffer means no previous eye sample. Reflection plane
        // changes invalidate TAA, but must never reset eye adaptation.
        let prior=last_eye.x-1.;
        if prior>=0. && dt>=0. && dt<.5 {
            let rate=select(.58,6.5,response<prior);
            response=mix(prior,response,1.-exp(-rate*dt));
        }
    }
    return Meter(vec4f(p*2.-1.,0,1),response);
}
fn film(col:vec3f,adaptation:f32)->vec3f {
    // Adapt to low skylight without multiplying bright electric sources.
    let lum=max(0.,dot(col,vec3f(.2126,.7152,.0722)));
    let gain=1.+adaptation*23./(1.+lum*88.);
    let x=max(vec3f(0),col*gain);
    let y=saturate(x*(2.51*x+.06)/(x*(2.43*x+.59)+.14));
    return mix(y,vec3f(dot(y,vec3f(.2126,.7152,.0722))),.09);
}
@fragment fn fs_post(meter:Meter)->Resolve{
    let frag=meter.pos;
    if all(frag.xy<vec2f(1.)) {
        next_eye=vec2f(1.+meter.adaptation,cam.eye.w);
    }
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
        col*=mix(1.,exp(-occ*select(.108,0.01478,cam.plane.z>0.)),saturate(abs(select(scene.a,scene.a-2.,scene.a>=2.))));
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
    // Filter the small projected gaps between the 65 mm oak battens
    // across their width, preserving the vertical edges of the lining.
    let point=world.xyz/max(world.w,.00001);
    let northOak=abs(point.y-11.817)<.04 && point.x> -29.45 && point.x< -6.45 && point.z> -9.77 && point.z< -5.295;
    if (northOak || (abs(point.x+11.492)<.09 && point.y> -9.3 && point.y<12.1 &&
       point.z>0. && point.z<4.34)) && cam.plane.z>0. {
        let prev_clip=cam.reprojection*clip;
        let drift=(prev_clip.x/prev_clip.w-clip.x)*.5*cam.size.x;
        // Bound the integration interval to one slat pitch. At rest only
        // the pixel footprint matters, during a pan the felt gaps strobe.
        let width=max(.001,z*length(cam.inv[0].xyz)*2./cam.size.x);
        let radius=clamp(abs(drift)*.44,.85,max(.9,.033/width));
        var sides=vec3f(0.);
        for(var j=0;j<6;j++){
            let step=(f32(j)-2.5)/3.;
            sides+=textureSampleLevel(color,linear_sampler,uv+vec2f(step*radius/cam.size.x,0.),0.).rgb;
        }
        col=mix(col,sides/6.,smoothstep(.002,.008,width+.002*abs(drift)));
    }
    var flow_change=saturate(-scene.a-2.);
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
    // Meter for the playrooms as the eye crosses the facade. Preserve
    // the exterior exposure on the garden side and under electric light.
    let edge=min(cam.eye.xyz-vec3f(12.,16.2,-6.05),vec3f(30.5,33.3,5.64)-cam.eye.xyz);
    let indoor=daylight()*smoothstep(0.,1.25,min(min(edge.x,edge.y),edge.z))*select(0.,1.,cam.plane.z>0.);
    // Window transmission compresses the contrast of backlit foliage.
    // Use reconstructed depth so frames and furniture keep their blacks.
    let beyond=max(world.x-30.5*world.w,world.y-33.3*world.w);
    let exterior=indoor*smoothstep(0.,.9,beyond/max(world.w,.00001));
    col+=exterior*(.38*col+vec3f(.016,.018,.021));
    let exposure=cam.size.z*(1.-.38*dot(lens,lens))*(1.+1.24*indoor);
    col*=mix(vec3f(1.),vec3f(.99,.95,.98),indoor);
    // Resolve dim detail over a visual angle. A distant branch spans fewer
    // samples than a nearby trunk, even at the same surface luminance.
    let luma=vec3f(.2126,.7152,.0722);
    let luminance=max(0.,dot(col,luma));
    let dim=twilight()*(1.-smoothstep(.0008,.014,luminance));
    if dim>0. && z<=5000. {
        let projection=length(vec3f(cam.view[0].y,cam.view[1].y,cam.view[2].y));
        let radius=clamp(.5*cam.size.y*projection*.0038,.65,6.);
        var surround=col;
        var weight=1.;
        for(var j=0;j<8;j++){
            let angle=f32(j)*2.4;
            let offset=vec2f(cos(angle),sin(angle))*radius*sqrt((f32(j)+.5)/8.);
            let tap=textureSampleLevel(color,linear_sampler,uv+offset/cam.size.xy,0.);
            // Skip sky holes and downweight bright sources at silhouettes.
            let w=select(1.,0.,all(tap==vec4f(0.)))/(1.+180.*abs(dot(tap.rgb,luma)-luminance));
            surround+=w*tap.rgb;
            weight+=w;
        }
        let pooled=mix(col,surround/weight,.68*dim);
        let rod=dot(pooled,vec3f(.09,.68,.23));
        let neutral=rod*vec3f(.78,.96,1.18);
        col=mix(pooled,neutral,.64*dim);
        // Near threshold, low contrast shapes merge with their background.
        let threshold=1.-smoothstep(.00015,.003,rod);
        col=mix(col,vec3f(.00038,.00046,.00056),.36*threshold*dim);
    }
    var result=film(col*exposure,meter.adaptation);
    let prev=cam.reprojection*clip;
    let at=prev.xy/prev.w*vec2f(.5,-.5)+.5;
    if cam.size.w>0. && prev.w>0. && all(abs(at-.5)<vec2f(.5)) {
        let old=sample_history(at);
        var lo=result;
        var hi=result;
        // Reconstruct subpixel canopy coverage from the same taps as
        // the history clamp. Opaque neighbours never enter this filter.
        var shoots=vec4f(0.);
        var gaps=0.;
        for(var j=0;j<9;j++){
            let offset=vec2i(j%3-1,j/3-1);
            let tap=textureLoad(color,px+offset,0);
            let sample=film(tap.rgb*exposure,meter.adaptation);
            lo=min(lo,sample);
            hi=max(hi,sample);
            let kernel=select(1.,2.,offset.x==0)*select(1.,2.,offset.y==0);
            shoots+=select(vec4f(0.),vec4f(sample,1.)*kernel,tap.a>=2.);
            gaps+=select(0.,kernel,all(tap==vec4f(0.)));
        }
        let motion=length((uv-at)*cam.size.xy);
        let confidence=1.-smoothstep(.01,.065,abs(old.a-prev.w*z)/max(.25,z));
        let moving=smoothstep(1.,5.,motion);
        // The lighting buffer stores transparent black for open sky.
        // Allow the resolved sky to survive a needle crossing this pixel.
        let coverage=shoots.w>0. && (scene.a>=2. || z>5000.);
        if coverage && gaps>0. && flow_change<.01 {
            var hole=result;
            if z<=5000. {
                hole=film(sky(normalize(world.xyz-world.w*cam.eye.xyz))*exposure,meter.adaptation);
            }
            hi=max(hi,hole);
            let integrated=(shoots.rgb+gaps*hole)/(shoots.w+gaps);
            result=mix(result,integrated,.68);
        }
        let weight=mix(select(.81,.918,coverage),select(.68,.15,scene.a<0.),moving)*mix(1.,confidence,moving);
        result=mix(result,clamp(old.rgb,lo-.018,hi+.018),weight*(1.-.74*flow_change));
    }
    // Keep threshold noise out of history and out of illuminated regions.
    var display=result;
    if dim>0. {
        let phase=floor(cam.eye.w*24.);
        let grain=hash(frag.xy+vec2f(17.,43.)*(phase%251.))-.5;
        display=max(vec3f(0.),result+grain*.016*dim*sqrt(max(0.,dot(result,luma))));
    }
    return Resolve(vec4f(display,1.),vec4f(result,z));
}

// Same layout as the compute pass. Only droplets that have left the
// surface after a collision can resolve as separate moving highlights.
struct Drop { p:vec3f, tick:u32, v:vec3f, air:f32 }
@group(0) @binding(25) var<storage,read> drops:array<Drop>;
struct Spray { @builtin(position) clip:vec4f, @location(0) uv:vec3f }
@vertex fn vs_spray(@builtin(vertex_index) j:u32,@builtin(instance_index) id:u32)->Spray {
    let a=drops[id];
    let p=cam.falls[id/65536u].xyz+a.p;
    let clip=cam.view*vec4f(p,1.);
    if a.air<=1. || a.p.z<=.01 || clip.w<.05 || clip.w>45. {
        return Spray(vec4f(0.,0.,-1.,1.),vec3f(0.));
    }
    let motion=cam.view*vec4f(a.v,0.);
    let trail=(motion.xy-motion.w*clip.xy/clip.w)*cam.size.xy/(480.*clip.w);
    let axis=select(vec2f(1.,0.),trail/max(.001,length(trail)),length(trail)>.001);
    let radius=(.0013+.0027*hash(vec2f(f32(id%256u),f32(id/256u))))*cam.size.x/(2.*length(cam.inv[0].xyz)*clip.w);
    let width=max(.82,radius);
    let uv=array(vec2f(-1.,-1.),vec2f(3.,-1.),vec2f(-1.,3.))[j];
    let offset=axis*uv.x*(width+.5*length(trail))+vec2f(-axis.y,axis.x)*uv.y*width;
    let opacity=min(1.,radius/width)*smoothstep(.01,.18,a.p.z)*(1.-smoothstep(22.,45.,clip.w));
    return Spray(clip+vec4f(2.*offset*clip.w/cam.size.xy,0.,0.),vec3f(uv,opacity));
}
@fragment fn fs_spray(i:Spray)->@location(0) vec4f {
    let alpha=.44*i.uv.z*(1.-smoothstep(.08,1.,dot(i.uv.xy,i.uv.xy)));
    return vec4f(vec3f(.58,.65,.69)*daylight()*daylight_gain(),alpha);
}
