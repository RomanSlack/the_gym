//! Fixed-step, local plunge-pool simulation. Both falls share dispatches.
use std::{cell::Cell, rc::Rc};
use stw_render_core::{FrameGraph, GpuContext, Pass, PassContext, PassDesc, PassKind, ResourceId};
use wgpu::{BindingResource as Res, BufferUsages as U, util::DeviceExt};

pub const VOLUME: ResourceId = ResourceId::Shared("gym.water_density");
pub const AERATION: ResourceId = ResourceId::Shared("gym.aeration");
pub const WAVES: ResourceId = ResourceId::Shared("gym.plunge_pool");
pub const CURRENT: ResourceId = ResourceId::Shared("gym.river_current");
pub const WIDTH: usize = 192;
// 12.5 cm cells from y = -92 to +60 m. The spillway begins at row 1044.
pub const HEIGHT: usize = 1216;
pub const PARTICLES: u32 = 131072;
// Fill the channel through impact and roughly three foam decay times.
const WARMUP: u32 = 432;

pub struct Water {
    pub parcels: Option<wgpu::Buffer>,
    pub volume: wgpu::TextureView,
    pub aeration: wgpu::TextureView,
    pub waves: wgpu::TextureView,
    pub current: wgpu::TextureView,
    pub tick: Rc<Cell<i32>>,
}
struct Flow {
    tick: Rc<Cell<i32>>,
    previous: Option<i32>,
    start: wgpu::Buffer,
    init: Kernel,
    advance: Kernel,
    resolve: Kernel,
    ripple: wgpu::ComputePipeline,
    pools: [wgpu::BindGroup; 2],
    side: usize,
    fill: Kernel,
    stream: wgpu::ComputePipeline,
    reaches: [wgpu::BindGroup; 2],
    reach_side: usize,
}
type Kernel = (wgpu::ComputePipeline, wgpu::BindGroup);
impl Water {
    pub fn new(
        gpu: &GpuContext,
        graph: &mut FrameGraph,
        jets: &[[f32; 4]],
        bed: &[f32],
        channel: &[u32],
    ) -> Self {
        let device = &gpu.device;
        let tick = Rc::new(Cell::new(0));
        let active = !jets.is_empty();
        let texture = |label, dimension, format, width, height, depth| {
            let t = device.create_texture(&wgpu::TextureDescriptor {
                label: Some(label),
                size: if active {
                    wgpu::Extent3d {
                        width,
                        height,
                        depth_or_array_layers: depth,
                    }
                } else {
                    wgpu::Extent3d::default()
                },
                dimension,
                format,
                mip_level_count: 1,
                sample_count: 1,
                usage: wgpu::TextureUsages::STORAGE_BINDING
                    | wgpu::TextureUsages::TEXTURE_BINDING
                    | wgpu::TextureUsages::COPY_SRC,
                view_formats: &[],
                texture_binding_view_dimension: None,
            });
            let view = t.create_view(&Default::default());
            (t, view)
        };
        let (t, volume) = texture(
            "falls.density",
            wgpu::TextureDimension::D3,
            wgpu::TextureFormat::Rgba8Unorm,
            144,
            56,
            216,
        );
        graph.import_texture(VOLUME, t);
        let (t, aeration) = texture(
            "falls.aeration",
            wgpu::TextureDimension::D3,
            wgpu::TextureFormat::Rgba8Unorm,
            144,
            56,
            216,
        );
        graph.import_texture(AERATION, t);
        let (t, waves) = texture(
            "falls.pool",
            wgpu::TextureDimension::D2,
            wgpu::TextureFormat::Rgba16Float,
            128,
            256,
            1,
        );
        graph.import_texture(WAVES, t);
        let (t, current) = texture(
            "river.current",
            wgpu::TextureDimension::D2,
            wgpu::TextureFormat::Rgba16Float,
            WIDTH as u32,
            HEIGHT as u32,
            1,
        );
        graph.import_texture(CURRENT, t);
        if !active {
            return Self {
                parcels: None,
                volume,
                aeration,
                waves,
                current,
                tick,
            };
        }
        assert_eq!(jets.len(), 512);
        let buffer = |label, size, usage| {
            device.create_buffer(&wgpu::BufferDescriptor {
                label: Some(label),
                size,
                usage,
                mapped_at_creation: false,
            })
        };
        let start = buffer("falls.tick", 16, U::UNIFORM | U::COPY_DST);
        let parcels = buffer("falls.parcels", u64::from(PARTICLES) * 32, U::STORAGE);
        let sources = device.create_buffer_init(&wgpu::util::BufferInitDescriptor {
            label: Some("falls.inlets"),
            contents: bytemuck::cast_slice(jets),
            usage: U::STORAGE,
        });
        assert_eq!(bed.len(), 2 * 240 * 140);
        let rocks = device.create_buffer_init(&wgpu::util::BufferInitDescriptor {
            label: Some("falls.rocks"),
            contents: bytemuck::cast_slice(bed),
            usage: U::STORAGE,
        });
        let grid = buffer("falls.momentum", 144 * 56 * 216 * 28, U::STORAGE);
        let impacts = buffer("falls.impacts", 128 * 256 * 4, U::STORAGE);
        let pool: [_; 2] =
            std::array::from_fn(|_| buffer("falls.waves", 128 * 256 * 16, U::STORAGE));
        let shader = device.create_shader_module(wgpu::include_wgsl!("falls.wgsl"));
        let pipeline = |name| {
            device.create_compute_pipeline(&wgpu::ComputePipelineDescriptor {
                label: Some(name),
                layout: None,
                module: &shader,
                entry_point: Some(name),
                compilation_options: Default::default(),
                cache: None,
            })
        };
        let bind = |p: &wgpu::ComputePipeline, entries: &[(u32, Res)]| {
            device.create_bind_group(&wgpu::BindGroupDescriptor {
                label: Some("falls"),
                layout: &p.get_bind_group_layout(0),
                entries: &entries
                    .iter()
                    .map(|(binding, resource)| wgpu::BindGroupEntry {
                        binding: *binding,
                        resource: resource.clone(),
                    })
                    .collect::<Vec<_>>(),
            })
        };
        let kernel = |name, entries: &[(u32, Res)]| {
            let p = pipeline(name);
            let bg = bind(&p, entries);
            (p, bg)
        };
        let init = kernel(
            "init",
            &[
                (0, parcels.as_entire_binding()),
                (7, pool[0].as_entire_binding()),
                (9, start.as_entire_binding()),
            ],
        );
        let advance = kernel(
            "advance",
            &[
                (0, parcels.as_entire_binding()),
                (1, sources.as_entire_binding()),
                (2, grid.as_entire_binding()),
                (3, Res::TextureView(&volume)),
                (10, rocks.as_entire_binding()),
                (5, impacts.as_entire_binding()),
            ],
        );
        let resolve = kernel(
            "resolve",
            &[
                (2, grid.as_entire_binding()),
                (4, Res::TextureView(&volume)),
                (11, Res::TextureView(&aeration)),
                (10, rocks.as_entire_binding()),
            ],
        );
        let ripple = pipeline("ripple");
        let pools = std::array::from_fn(|i| {
            bind(
                &ripple,
                &[
                    (5, impacts.as_entire_binding()),
                    (6, pool[i].as_entire_binding()),
                    (7, pool[1 - i].as_entire_binding()),
                    (8, Res::TextureView(&waves)),
                    (10, rocks.as_entire_binding()),
                ],
            )
        });
        assert_eq!(channel.len(), WIDTH * HEIGHT);
        // Pack the unobstructed upstream fetch in the high bits once.
        // A ledge shelters the surface from downstream forcing for 3 m.
        let mut wet_cells = channel.to_vec();
        for i in (0..channel.len()).rev() {
            if channel[i] != 0 {
                let fetch = match wet_cells.get(i + WIDTH) {
                    None => 24,
                    Some(0) => 0,
                    Some(upstream) => (((upstream >> 16) & 31) + 1).min(24),
                };
                wet_cells[i] |= fetch << 16;
            }
        }
        let wet = device.create_buffer_init(&wgpu::util::BufferInitDescriptor {
            label: Some("river.wet"),
            contents: bytemuck::cast_slice(&wet_cells),
            usage: U::STORAGE,
        });
        let reach: [_; 2] = std::array::from_fn(|_| {
            buffer(
                "river.lattice",
                (WIDTH * HEIGHT * 24 * 4) as u64,
                U::STORAGE,
            )
        });
        let fill = kernel("fill_channel", &[(14, reach[0].as_entire_binding())]);
        let stream = pipeline("stream_channel");
        let reaches = std::array::from_fn(|i| {
            bind(
                &stream,
                &[
                    // Channel dispatch always follows an even number
                    // of pool steps, so the latest state is in pool 0.
                    (6, pool[0].as_entire_binding()),
                    (12, wet.as_entire_binding()),
                    (13, reach[i].as_entire_binding()),
                    (14, reach[1 - i].as_entire_binding()),
                    (15, Res::TextureView(&current)),
                ],
            )
        });
        graph.add_pass(Box::new(Flow {
            fill,
            stream,
            reaches,
            reach_side: 0,
            tick: tick.clone(),
            previous: None,
            start,
            init,
            advance,
            resolve,
            ripple,
            pools,
            side: 0,
        }));
        Self {
            parcels: Some(parcels),
            volume,
            aeration,
            waves,
            current,
            tick,
        }
    }
}

impl Pass for Flow {
    fn desc(&self) -> PassDesc {
        PassDesc {
            name: "gym.fluid",
            kind: PassKind::Compute,
            reads: &[],
            writes: &[VOLUME, WAVES, AERATION, CURRENT],
            max_dispatches: 3 + 3 * WARMUP + WARMUP / 2,
        }
    }
    fn record(&mut self, ctx: &mut PassContext) {
        let now = self.tick.get();
        let elapsed = self
            .previous
            .replace(now)
            .and_then(|old| now.checked_sub(old));
        let reset = !matches!(elapsed, Some(n) if (0..=24).contains(&n));
        let count = if reset {
            WARMUP
        } else {
            elapsed.unwrap() as u32
        };
        if count == 0 {
            return;
        }
        if reset {
            ctx.gpu.queue.write_buffer(
                &self.start,
                0,
                bytemuck::bytes_of(&((now.max(0) as u32).wrapping_sub(WARMUP))),
            );
        }
        let mut pass = ctx.compute();
        if reset {
            self.side = 0;
            self.reach_side = 0;
            pass.set_pipeline(&self.fill.0);
            pass.set_bind_group(0, &self.fill.1, &[]);
            pass.dispatch_workgroups(WIDTH as u32 / 8, HEIGHT as u32 / 8, 1);
            // Rewind without retaining the previous density or wave history.
            pass.set_pipeline(&self.resolve.0);
            pass.set_bind_group(0, &self.resolve.1, &[]);
            pass.dispatch_workgroups(18, 14, 54);
            pass.set_pipeline(&self.init.0);
            pass.set_bind_group(0, &self.init.1, &[]);
            pass.dispatch_workgroups(PARTICLES / 128, 1, 1);
        }
        for _ in 0..count {
            pass.set_pipeline(&self.advance.0);
            pass.set_bind_group(0, &self.advance.1, &[]);
            pass.dispatch_workgroups(PARTICLES / 128, 1, 1);
            pass.set_pipeline(&self.resolve.0);
            pass.set_bind_group(0, &self.resolve.1, &[]);
            pass.dispatch_workgroups(18, 14, 54);
            pass.set_pipeline(&self.ripple);
            pass.set_bind_group(0, &self.pools[self.side], &[]);
            pass.dispatch_workgroups(16, 32, 1);
            self.side ^= 1;
            // One river step per pair of 120 Hz waterfall steps.
            if self.side == 0 {
                pass.set_pipeline(&self.stream);
                pass.set_bind_group(0, &self.reaches[self.reach_side], &[]);
                pass.dispatch_workgroups(WIDTH as u32 / 8, HEIGHT as u32 / 8, 1);
                self.reach_side ^= 1;
            }
        }
    }
}

#[test]
fn both_pools_respond_pause_and_replay() {
    let gpu = GpuContext::headless().expect("GPU");
    let mut graph = FrameGraph::new(&gpu, 1);
    let jets: Vec<_> = (0..512)
        .map(|i| {
            [
                3. + (i % 256) as f32 / 50.,
                6.,
                if i < 256 { 6.5 } else { 8. },
                3.,
            ]
        })
        .collect();
    let mut channel = vec![1u32 | (200 << 21); WIDTH * HEIGHT];
    // Submerged shelf, 30 cm of water over the crest. Only the lower
    // layer sees this obstacle. The surface is unobstructed.
    for y in 735..759 {
        channel[y * WIDTH + 80..y * WIDTH + 112].fill(1 | (30 << 21));
    }
    // Only the deep current sees this second ridge, 90 cm below water.
    for y in 280..308 {
        channel[y * WIDTH + 80..y * WIDTH + 112].fill(1 | (90 << 21));
    }
    for y in 490..525 {
        channel[y * WIDTH + 80..y * WIDTH + 112].fill(0);
    }
    // The upper inlet drains into the sheet across an open edge.
    // A rock above it should split the flow without closing the outlet.
    channel[1024 * WIDTH..1044 * WIDTH].fill(0);
    for row in 1110..1130 {
        channel[row * WIDTH + 80..row * WIDTH + 112].fill(0);
    }
    let water = Water::new(&gpu, &mut graph, &jets, &vec![0.; 2 * 240 * 140], &channel);
    let mut sample = |tick| {
        water.tick.set(tick);
        graph.run_frame(&gpu).unwrap();
        graph.finish(&gpu);
        crate::render::check(&gpu);
        crate::readback(&gpu, water.waves.texture())
    };
    let first = sample(0);
    let reach = crate::readback(&gpu, water.current.texture());

    let cell = |x: usize, y: usize, component: usize| {
        let i = 8 * (x + y * WIDTH) + 2 * component;
        i16::from_le_bytes([reach[i], reach[i + 1]])
    };
    assert!(reach.chunks_exact(2).all(|p| p[1] & 0x7c != 0x7c));
    for y in 490..525 {
        let offset = 8 * (WIDTH * y + 80);
        assert!(reach[offset..offset + 32 * 8].iter().all(|&v| v == 0));
    }
    assert!(cell(82, 1130, 0) < 0 && cell(109, 1130, 0) > 0);
    assert!(cell(96, 1044, 1) < 0 && (cell(96, 1044, 1) & 0x7fff) > 0x3400);
    assert_eq!(cell(96, 1043, 1), 0);
    // Signed half floats. Split on the upstream face, turn inward
    // again behind the obstruction, slow in its lee.
    // At the shelf the surface splits laterally by at least 0.0625 m/s
    // (half float 0x2c00) but still crosses the centre downstream.
    assert!(cell(82, 760, 0) < 0 && (cell(82, 760, 0) & 0x7fff) > 0x2c00);
    assert!(cell(109, 760, 0) > 0x2c00);
    assert!(cell(96, 745, 1) < 0 && (cell(96, 745, 1) & 0x7fff) > 0x3400);
    assert!(cell(82, 483, 0) > 0 && cell(109, 483, 0) < 0);
    assert!(cell(82, 483, 2) > 0 && cell(109, 483, 2) > 0);
    assert!(cell(82, 525, 0) < 0 && cell(109, 525, 0) > 0);
    assert!(cell(72, 505, 1) < 0 && cell(119, 505, 1) < 0);
    assert!((cell(96, 486, 1) & 0x7fff) < (cell(72, 505, 1) & 0x7fff));
    assert!(first == sample(0));
    assert!(reach == crate::readback(&gpu, water.current.texture()));
    let air = crate::readback(&gpu, water.aeration.texture());
    // Each channel contains a mass-weighted fraction. The clear crown
    // should be younger and less aerated than the falling stream below it.
    for domain in air.chunks_exact(144 * 56 * 108 * 4) {
        let mut young = [0u64; 4];
        let mut old = [0u64; 4];
        for (i, cell) in domain.chunks_exact(4).enumerate() {
            assert!(cell[..3].iter().all(|&v| v <= cell[3]));
            let z = i / (144 * 56);
            let bin = match z {
                75.. => &mut young,
                28..=46 => &mut old,
                _ => continue,
            };
            for (sum, &v) in bin.iter_mut().zip(cell) {
                *sum += u64::from(v);
            }
        }
        assert!(young[3] > 0 && old[3] > 0);
        for i in [0, 1] {
            assert!(young[i] * old[3] < old[i] * young[3]);
        }
        assert!(old[1] * 2 > old[3]);
        assert!(young[1] * 2 < young[3]);
    }
    let moved = sample(3);
    for (before, after) in first
        .chunks_exact(128 * 128 * 8)
        .zip(moved.chunks_exact(128 * 128 * 8))
    {
        assert!(before != after);
        // Positive half floats are ordered like unsigned integers. Both
        // surface foam and turbulence are fractions, with 1.0 at 0x3c00.
        for offset in [4, 6] {
            let mut peak = 0;
            for p in after.chunks_exact(8) {
                peak = peak.max(u16::from_le_bytes([p[offset], p[offset + 1]]));
            }
            assert!((1..=0x3c00).contains(&peak));
        }
        // Half float exponent 31 denotes infinity or NaN.
        assert!(after.chunks_exact(2).all(|p| p[1] & 0x7c != 0x7c));
    }
    // A plume must move into the downstream reach, outside the jets.
    let downstream = |waves: &[u8]| {
        waves[64 * 128 * 8..78 * 128 * 8]
            .chunks_exact(8)
            .filter(|p| u16::from_le_bytes([p[4], p[5]]) > 0x2400)
            .count()
    };
    let mut settled = moved;
    for i in 1..=8 {
        settled = sample(3 + i * 20);
    }
    assert!(downstream(&settled) > downstream(&first));
    // On the east half, positive stream function drives the downstream
    // core and negative values indicate return flow behind the fall.
    for pool in 0..2 {
        let psi = |y: usize| {
            let i = ((pool * 128 + y) * 128 + 70) * 8 + 2;
            i16::from_le_bytes([settled[i], settled[i + 1]])
        };
        assert!(psi(72) > 0 && psi(115) < 0);
    }
    assert!(first == sample(0));
    assert!(reach == crate::readback(&gpu, water.current.texture()));

    assert!(air == crate::readback(&gpu, water.aeration.texture()));

    // A solid bank across one domain must stop every impact in that pool.
    let mut bed = vec![0.; 2 * 240 * 140];
    // Inlets sit at y=6..6.42. The obstructing crest lies downstream,
    // so testing only the initial particle position would miss this wall.
    for row in 104..114 {
        bed[row * 240..(row + 1) * 240].fill(9.);
    }
    // Flatten only the deep ridge for a matched control. This channel
    // is independent of both pools (all wet links have index 1).
    for y in 280..308 {
        channel[y * WIDTH + 80..y * WIDTH + 112].fill(1 | (200 << 21));
    }
    let mut blocked = FrameGraph::new(&gpu, 1);
    let masked = Water::new(&gpu, &mut blocked, &jets, &bed, &channel);
    blocked.run_frame(&gpu).unwrap();
    blocked.finish(&gpu);
    crate::render::check(&gpu);
    let flat = crate::readback(&gpu, masked.current.texture());
    for x in [82, 109] {
        let i = 8 * (x + WIDTH * 309);
        let control = i16::from_le_bytes([flat[i], flat[i + 1]]);
        let lateral = cell(x, 309, 0);
        assert_eq!(lateral < 0, x == 82);
        assert!((lateral & 0x7fff) > (control & 0x7fff).max(0x1400));
    }
    let waves = crate::readback(&gpu, masked.waves.texture());
    let half = waves.len() / 2;
    assert!(waves[..half].iter().all(|&b| b == 0));
    assert!(waves[half..] == first[half..]);
}
