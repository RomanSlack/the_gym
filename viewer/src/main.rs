mod render;
mod scene;

use glam::Vec3;
use render::Renderer;
use scene::{Camera, Scene};
use serde_json::Value;
use std::{
    collections::HashSet,
    env, fs,
    path::{Path, PathBuf},
    rc::Rc,
    sync::Arc,
    time::Instant,
};
use stw_render_core::{ContextDesc, GpuContext, WindowSurface};
use winit::{
    application::ApplicationHandler,
    event::{MouseButton, WindowEvent},
    event_loop::{ActiveEventLoop, EventLoop},
    keyboard::{KeyCode, PhysicalKey},
    window::{Window, WindowId},
};

const VIEWS: [&str; 8] = [
    "style_gorge",
    "gym_den_river",
    "gym_f1_hall",
    "gym_f2_machines",
    "gym_f3_floor",
    "gym_stair_top",
    "gym_den_glass",
    "site_aerial",
];

struct Config {
    root: PathBuf,
    size: [u32; 2],
    camera: String,
    shot: Option<PathBuf>,
    frames: usize,
    minute: u32,
    time: f32,
    exposure: f32,
    smoke: usize,
}

fn parse() -> Config {
    let mut c = Config {
        root: Path::new(env!("CARGO_MANIFEST_DIR")).join("../construction/out/live"),
        size: [1600, 900],
        camera: VIEWS[0].into(),
        shot: None,
        frames: 0,
        minute: 870,
        time: 0.,
        exposure: 0.68,
        smoke: 0,
    };
    let mut args = env::args().skip(1);
    while let Some(arg) = args.next() {
        let mut val = || {
            args.next()
                .unwrap_or_else(|| panic!("value required for {arg}"))
        };
        match arg.as_str() {
            "--camera" => c.camera = val(),
            "--shot" => c.shot = Some(val().into()),
            "--bench" => c.frames = val().parse().unwrap(),
            "--smoke" => c.smoke = val().parse().unwrap(),
            "--time" => c.time = val().parse().unwrap(),
            "--exposure" => c.exposure = val().parse().unwrap(),
            "--utc" => {
                let v = val();
                let (h, m) = v.split_once(':').expect("HH:MM UTC");
                let h: u32 = h.parse().unwrap();
                let m: u32 = m.parse().unwrap();
                assert!(h < 24 && m < 60);
                c.minute = h * 60 + m;
            }
            "--size" => {
                let v = val();
                let (w, h) = v.split_once('x').expect("WIDTHxHEIGHT");
                c.size = [w.parse().unwrap(), h.parse().unwrap()];
                assert!(c.size.iter().all(|d| (1..=8192).contains(d)));
            }
            _ => panic!(
                "Usage: gym-live [--camera name] [--size 1920x1080] [--utc HH:MM] [--exposure factor] [--time seconds] [--shot file.png] [--bench frames]"
            ),
        }
    }
    c
}

fn load(config: &Config) -> Value {
    let path = config.root.join("scene.json");
    serde_json::from_slice(&fs::read(path).expect("Generate the scene with viewer/live first"))
        .unwrap()
}

fn capture(gpu: &GpuContext, tex: &wgpu::Texture, path: &Path) {
    let (w, h) = (tex.width(), tex.height());
    let stride = (w * 4).next_multiple_of(256);
    let buf = gpu.device.create_buffer(&wgpu::BufferDescriptor {
        label: Some("gym.readback"),
        size: (stride * h) as u64,
        usage: wgpu::BufferUsages::COPY_DST | wgpu::BufferUsages::MAP_READ,
        mapped_at_creation: false,
    });
    let mut encoder = gpu.device.create_command_encoder(&Default::default());
    encoder.copy_texture_to_buffer(
        tex.as_image_copy(),
        wgpu::TexelCopyBufferInfo {
            buffer: &buf,
            layout: wgpu::TexelCopyBufferLayout {
                offset: 0,
                bytes_per_row: Some(stride),
                rows_per_image: Some(h),
            },
        },
        tex.size(),
    );
    gpu.queue.submit([encoder.finish()]);
    buf.slice(..).map_async(wgpu::MapMode::Read, |r| r.unwrap());
    gpu.device
        .poll(wgpu::PollType::wait_indefinitely())
        .unwrap();
    let mapped = buf.slice(..).get_mapped_range().unwrap();
    let mut bytes = Vec::with_capacity((4 * w * h) as usize);
    for row in mapped.chunks_exact(stride as usize) {
        bytes.extend_from_slice(&row[..4 * w as usize]);
    }
    let mut png = png::Encoder::new(
        std::io::BufWriter::new(fs::File::create_new(path).unwrap()),
        w,
        h,
    );
    png.set_color(png::ColorType::Rgba);
    png.set_depth(png::BitDepth::Eight);
    png.set_compression(png::Compression::Fast);
    png.write_header()
        .unwrap()
        .write_image_data(&bytes)
        .unwrap();
}

fn headless(c: Config, data: &Value) {
    let started = Instant::now();
    let gpu = GpuContext::headless().expect("GPU");
    let scene = Rc::new(Scene::load(&gpu, &c.root, data));
    let sun = scene::sunlight(data, c.minute);
    let format = wgpu::TextureFormat::Rgba8UnormSrgb;
    let tex = render::texture(
        &gpu,
        c.size[0],
        c.size[1],
        format,
        wgpu::TextureUsages::COPY_SRC,
    );
    let camera = Camera::from_shot(data, &c.camera);
    let mut renderer = Renderer::new(
        &gpu,
        scene,
        c.size,
        format,
        sun,
        data["water"].as_f64().unwrap() as f32,
    );
    eprintln!(
        "{} {:?} {} sun {sun:.3}",
        gpu.adapter_info.name, c.size, c.camera
    );
    renderer.draw(&gpu, tex.clone(), camera, c.time, c.exposure);
    renderer.graph.finish(&gpu);
    render::check(&gpu);
    if let Some(path) = c.shot {
        capture(&gpu, &tex, &path);
    }
    if c.frames > 0 {
        eprintln!("First frame in {:.3}s", started.elapsed().as_secs_f64());
        for i in 0..90 {
            renderer.draw(
                &gpu,
                tex.clone(),
                camera,
                c.time + i as f32 / 60.,
                c.exposure,
            );
        }
        renderer.graph.finish(&gpu);
        let _ = renderer.graph.drain_timings();
        let mut frames = vec![];
        let start = Instant::now();
        for i in 0..c.frames {
            let mut pose = camera;
            let phase = i as f32 / c.frames as f32 * std::f32::consts::TAU;
            pose.yaw += phase.sin() * 0.27;
            pose.eye += camera.forward() * (1. - phase.cos()) * 0.55;
            renderer.draw(
                &gpu,
                tex.clone(),
                pose,
                c.time + (i + 90) as f32 / 60.,
                c.exposure,
            );
            frames.extend(renderer.graph.drain_timings());
        }
        renderer.graph.finish(&gpu);
        let fps = c.frames as f64 / start.elapsed().as_secs_f64();
        frames.extend(renderer.graph.drain_timings());
        render::check(&gpu);
        assert_eq!(frames.len(), c.frames);
        let stats = |mut t: Vec<f64>| {
            t.sort_by(f64::total_cmp);
            [0.5, 0.95, 0.99].map(|p| t[(p * t.len() as f64).ceil() as usize - 1])
        };
        println!(
            "{} {} frames, {:.2} fps wall, p50/p95/p99 ms GPU {:.3?}, CPU record {:.3?}, submit interval {:.3?}",
            c.camera,
            c.frames,
            fps,
            stats(frames.iter().map(|f| f.gpu_ms_total).collect()),
            stats(frames.iter().map(|f| f.cpu_ms_record).collect()),
            stats(frames.iter().map(|f| f.cpu_ms_frame).collect())
        );
        for (j, (pass, _)) in frames[0].passes.iter().enumerate() {
            println!(
                "{pass} {:.3?}",
                stats(frames.iter().map(|f| f.passes[j].1).collect())
            );
        }
    }
}

struct State {
    window: Arc<Window>,
    gpu: GpuContext,
    surface: WindowSurface<'static>,
    renderer: Renderer,
    scene: Rc<Scene>,
    camera: Camera,
    keys: HashSet<KeyCode>,
    drag: bool,
    mouse: Option<(f64, f64)>,
    last: Instant,
    elapsed: f32,
    paused: bool,
    frames: usize,
    tick: Instant,
    tick_count: usize,
}

struct App {
    c: Config,
    data: Value,
    state: Option<State>,
}

impl ApplicationHandler for App {
    fn resumed(&mut self, el: &ActiveEventLoop) {
        if self.state.is_some() {
            return;
        }
        let window = Arc::new(
            el.create_window(
                Window::default_attributes()
                    .with_title("The Gym · Elverum")
                    .with_inner_size(winit::dpi::PhysicalSize::new(
                        self.c.size[0],
                        self.c.size[1],
                    )),
            )
            .unwrap(),
        );
        let size = window.inner_size();
        let (gpu, mut surface) = GpuContext::windowed(
            window.clone(),
            size.width,
            size.height,
            &ContextDesc::reference(),
        )
        .unwrap();
        surface.config.present_mode = wgpu::PresentMode::Fifo;
        surface.surface.configure(&gpu.device, &surface.config);
        let scene = Rc::new(Scene::load(&gpu, &self.c.root, &self.data));
        let renderer = Renderer::new(
            &gpu,
            scene.clone(),
            size.into(),
            surface.config.format,
            scene::sunlight(&self.data, self.c.minute),
            self.data["water"].as_f64().unwrap() as f32,
        );
        let camera = Camera::from_shot(&self.data, &self.c.camera);
        window.request_redraw();
        self.state = Some(State {
            window,
            gpu,
            surface,
            renderer,
            scene,
            camera,
            keys: HashSet::new(),
            drag: false,
            mouse: None,
            last: Instant::now(),
            elapsed: self.c.time,
            paused: false,
            frames: 0,
            tick: Instant::now(),
            tick_count: 0,
        });
    }
    fn window_event(&mut self, el: &ActiveEventLoop, _id: WindowId, event: WindowEvent) {
        let Some(s) = self.state.as_mut() else { return };
        use KeyCode::*;
        match event {
            WindowEvent::CloseRequested => el.exit(),
            WindowEvent::Focused(false) => {
                s.keys.clear();
                s.drag = false;
            }
            WindowEvent::Resized(size) if size.width > 0 && size.height > 0 => {
                if (size.width, size.height) == (s.surface.config.width, s.surface.config.height) {
                    return;
                }
                s.surface.config.width = size.width;
                s.surface.config.height = size.height;
                s.surface
                    .surface
                    .configure(&s.gpu.device, &s.surface.config);
                s.renderer = Renderer::new(
                    &s.gpu,
                    s.scene.clone(),
                    size.into(),
                    s.surface.config.format,
                    scene::sunlight(&self.data, self.c.minute),
                    self.data["water"].as_f64().unwrap() as f32,
                );
            }
            WindowEvent::MouseInput {
                button: MouseButton::Left,
                state,
                ..
            } => {
                s.drag = state.is_pressed();
                s.mouse = None;
            }
            WindowEvent::CursorMoved { position, .. } if s.drag => {
                if let Some((x, y)) = s.mouse {
                    s.camera.yaw -= (position.x - x) as f32 * 0.003;
                    s.camera.pitch =
                        (s.camera.pitch - (position.y - y) as f32 * 0.003).clamp(-1.56, 1.56);
                }
                s.mouse = Some((position.x, position.y));
            }
            WindowEvent::KeyboardInput { event, .. } => {
                let PhysicalKey::Code(k) = event.physical_key else {
                    return;
                };
                if !event.state.is_pressed() {
                    s.keys.remove(&k);
                    return;
                }
                if !s.keys.insert(k) {
                    return;
                }
                if let Some(i) = [
                    Digit1, Digit2, Digit3, Digit4, Digit5, Digit6, Digit7, Digit8,
                ]
                .iter()
                .position(|a| *a == k)
                {
                    self.c.camera = VIEWS[i].into();
                    s.camera = Camera::from_shot(&self.data, &self.c.camera);
                }
                match k {
                    Escape => el.exit(),
                    Space => s.paused = !s.paused,
                    KeyT | KeyG => {
                        self.c.minute = (self.c.minute + if k == KeyT { 30 } else { 1410 }) % 1440;
                        s.renderer
                            .set_sun(scene::sunlight(&self.data, self.c.minute));
                    }
                    Equal => self.c.exposure = (self.c.exposure * 1.2).min(20.),
                    Minus => self.c.exposure = (self.c.exposure / 1.2).max(0.05),
                    KeyR => {
                        self.data = load(&self.c);
                        s.scene = Rc::new(Scene::load(&s.gpu, &self.c.root, &self.data));
                        s.renderer = Renderer::new(
                            &s.gpu,
                            s.scene.clone(),
                            [s.surface.config.width, s.surface.config.height],
                            s.surface.config.format,
                            scene::sunlight(&self.data, self.c.minute),
                            self.data["water"].as_f64().unwrap() as f32,
                        );
                    }
                    _ => {}
                }
            }
            WindowEvent::RedrawRequested => {
                let now = Instant::now();
                let dt = (now - s.last).as_secs_f32().min(0.05);
                s.last = now;
                if !s.paused {
                    s.elapsed += dt;
                }
                let key = |k| s.keys.contains(&k) as i32 as f32;
                let speed = if key(ShiftLeft) > 0. { 14. } else { 2.7 };
                let f = s.camera.forward();
                let right = f.cross(Vec3::Z).normalize();
                s.camera.eye += (f * (key(KeyW) - key(KeyS))
                    + right * (key(KeyD) - key(KeyA))
                    + Vec3::Z * (key(KeyE) - key(KeyQ)))
                .normalize_or_zero()
                    * speed
                    * dt;
                s.camera.yaw += (key(ArrowLeft) - key(ArrowRight)) * dt;
                s.camera.pitch =
                    (s.camera.pitch + (key(ArrowUp) - key(ArrowDown)) * dt).clamp(-1.56, 1.56);
                let frame = match s.surface.surface.get_current_texture() {
                    wgpu::CurrentSurfaceTexture::Success(t)
                    | wgpu::CurrentSurfaceTexture::Suboptimal(t) => t,
                    _ => {
                        s.surface
                            .surface
                            .configure(&s.gpu.device, &s.surface.config);
                        s.window.request_redraw();
                        return;
                    }
                };
                s.renderer.draw(
                    &s.gpu,
                    frame.texture.clone(),
                    s.camera,
                    s.elapsed,
                    self.c.exposure,
                );
                s.gpu.queue.present(frame);
                let _ = s.renderer.graph.drain_timings();
                s.frames += 1;
                s.tick_count += 1;
                if s.tick.elapsed().as_secs_f32() > 1. {
                    s.window.set_title(&format!(
                        "The Gym · Elverum   |   {}   |   {:02}:{:02} UTC   |   {:.0} fps",
                        self.c.camera,
                        self.c.minute / 60,
                        self.c.minute % 60,
                        s.tick_count as f32 / s.tick.elapsed().as_secs_f32()
                    ));
                    s.tick = now;
                    s.tick_count = 0;
                }
                if self.c.smoke == s.frames {
                    el.exit();
                } else {
                    s.window.request_redraw();
                }
            }
            _ => {}
        }
    }
}

fn main() {
    let c = parse();
    let data = load(&c);
    if c.shot.is_some() || c.frames > 0 {
        headless(c, &data);
    } else {
        EventLoop::new()
            .unwrap()
            .run_app(&mut App {
                c,
                data,
                state: None,
            })
            .unwrap();
    }
}
