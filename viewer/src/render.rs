use crate::scene::{Camera, Scene, planes, visible};
use glam::{Mat4, Vec3, Vec4};
use std::{cell::Cell, rc::Rc};
use stw_render_core::{
    ColorTarget, DepthTarget, FrameGraph, GpuContext, Pass, PassContext, PassDesc, PassKind,
    RasterTargets, ResourceId,
};
use wgpu::{TextureFormat as Format, TextureUsages as Usage};

const CONTACT: ResourceId = ResourceId::Shared("gym.contact");
const LAMPS: ResourceId = ResourceId::Shared("gym.lamps");
const SHADOW: ResourceId = ResourceId::Shared("gym.sun");
const REFLECTION: ResourceId = ResourceId::Shared("gym.reflection");
const MIRROR_Z: ResourceId = ResourceId::Shared("gym.reflection.z");
const FLOOR: ResourceId = ResourceId::Shared("gym.floor");
const FLOOR_Z: ResourceId = ResourceId::Shared("gym.floor.z");
const COLOR: ResourceId = ResourceId::Shared("gym.color");
const Z: ResourceId = ResourceId::Shared("gym.z");
const PREVIOUS: ResourceId = ResourceId::Shared("gym.previous");
const RESOLVED: ResourceId = ResourceId::Shared("gym.resolved");
const PRESENT: ResourceId = ResourceId::Shared("gym.present");
const DEPTH: Format = Format::Depth32Float;
const HDR: Format = Format::Rgba16Float;

#[repr(C)]
#[derive(Clone, Copy, bytemuck::Pod, bytemuck::Zeroable)]
struct Uniform {
    view: Mat4,
    inv: Mat4,
    previous: Mat4,
    light: Mat4,
    mirror: Mat4,
    eye: Vec4,
    sun: Vec4,
    size: Vec4,
    plane: Vec4,
    ambient: Vec4,
}

#[derive(Clone, Copy, PartialEq)]
enum Stage {
    Contact,
    Sun,
    Fixtures,
    Mirror,
    Floor,
    Solid,
    Canopy,
    River,
    Glass,
    Post,
}

struct Draw {
    stage: Stage,
    scene: Rc<Scene>,
    uniform: Rc<Cell<Uniform>>,
    pipeline: wgpu::RenderPipeline,
    bind: wgpu::BindGroup,
    alternate: Option<wgpu::BindGroup>,
    matrices: wgpu::Buffer,
    visible: Vec<Mat4>,
    calls: Vec<(usize, std::ops::Range<u32>)>,
}

impl Pass for Draw {
    fn desc(&self) -> PassDesc {
        const HDR_CLEAR: &[ColorTarget] = &[ColorTarget {
            id: COLOR,
            clear: Some(wgpu::Color::TRANSPARENT),
        }];
        const HDR_LOAD: &[ColorTarget] = &[ColorTarget {
            id: COLOR,
            clear: None,
        }];
        const MIRROR: &[ColorTarget] = &[ColorTarget {
            id: REFLECTION,
            clear: Some(wgpu::Color::TRANSPARENT),
        }];
        const DISPLAY: &[ColorTarget] = &[
            ColorTarget {
                id: PRESENT,
                clear: Some(wgpu::Color::BLACK),
            },
            ColorTarget {
                id: RESOLVED,
                clear: Some(wgpu::Color::TRANSPARENT),
            },
        ];
        const LOAD_Z: Option<DepthTarget> = Some(DepthTarget { id: Z, clear: None });
        let (name, color, depth, reads): (_, &[_], _, &[_]) = match self.stage {
            Stage::Contact => (
                "gym.contact",
                &[],
                Some(DepthTarget {
                    id: CONTACT,
                    clear: Some(0.),
                }),
                &[],
            ),
            Stage::Canopy => ("gym.canopy", HDR_LOAD, LOAD_Z, &[SHADOW, CONTACT, LAMPS]),
            Stage::Fixtures => (
                "gym.fixture_shadows",
                &[],
                Some(DepthTarget {
                    id: LAMPS,
                    clear: Some(0.),
                }),
                &[],
            ),
            Stage::Sun => (
                "gym.sun",
                &[],
                Some(DepthTarget {
                    id: SHADOW,
                    clear: Some(0.),
                }),
                &[],
            ),
            Stage::Floor => (
                "gym.floor",
                &[ColorTarget {
                    id: FLOOR,
                    clear: Some(wgpu::Color::TRANSPARENT),
                }],
                Some(DepthTarget {
                    id: FLOOR_Z,
                    clear: Some(0.),
                }),
                &[SHADOW, CONTACT, LAMPS],
            ),
            Stage::Mirror => (
                "gym.reflection",
                MIRROR,
                Some(DepthTarget {
                    id: MIRROR_Z,
                    clear: Some(0.),
                }),
                &[SHADOW, CONTACT, LAMPS],
            ),
            Stage::Solid => (
                "gym.opaque",
                HDR_CLEAR,
                Some(DepthTarget {
                    id: Z,
                    clear: Some(0.),
                }),
                &[SHADOW, CONTACT, LAMPS, FLOOR],
            ),
            Stage::River => ("gym.river", HDR_LOAD, LOAD_Z, &[SHADOW, REFLECTION]),
            Stage::Glass => ("gym.glazing", HDR_LOAD, LOAD_Z, &[REFLECTION]),
            Stage::Post => ("gym.camera", DISPLAY, None, &[COLOR, Z, PREVIOUS]),
        };
        PassDesc {
            name,
            kind: PassKind::Raster(RasterTargets { color, depth }),
            reads,
            writes: &[],
            max_dispatches: 2048,
        }
    }

    fn record(&mut self, ctx: &mut PassContext) {
        if self.stage == Stage::Post {
            if let Some(alt) = &mut self.alternate {
                std::mem::swap(&mut self.bind, alt);
            }
            let mut p = ctx.raster();
            p.set_pipeline(&self.pipeline);
            p.set_bind_group(0, &self.bind, &[]);
            p.draw(0..3, 0..1);
            return;
        }
        let u = self.uniform.get();
        if self.stage == Stage::Mirror && !self.scene.studio && u.eye.z > 65. {
            // From altitude, blend fully to the sky term before dropping the pass.
            return;
        }
        let matrix = match self.stage {
            Stage::Sun => u.light,
            Stage::Mirror => u.mirror,
            Stage::Floor => u.view * Mat4::from_scale(Vec3::new(1., 1., -1.)),
            _ => u.view,
        };
        let frustum = planes(matrix);
        let reflected_eye =
            u.eye.truncate() - 2. * u.plane.truncate() * u.plane.dot(u.eye.truncate().extend(1.));
        self.calls.clear();
        self.visible.clear();
        for (idx, b) in self.scene.batches.iter().enumerate() {
            let use_batch = match self.stage {
                Stage::Post => unreachable!(),
                Stage::Contact => b.equipment,
                Stage::Canopy => matches!(b.kind, 11 | 16),
                Stage::Solid => !matches!(b.kind, 4 | 7 | 11 | 15 | 16),
                Stage::Floor => !matches!(b.kind, 4 | 7 | 16),
                Stage::Glass => b.kind == 7,
                Stage::River => b.kind == 4,
                Stage::Mirror => {
                    !matches!(b.kind, 4 | 7 | 16) && (self.scene.studio || !b.equipment)
                }
                Stage::Fixtures => b.equipment,
                Stage::Sun => !matches!(b.kind, 4 | 5 | 7 | 8 | 13 | 15),
            };
            if !use_batch {
                continue;
            }
            let first = self.visible.len() as u32;
            for &(m, center, extent) in b.instances.borrow().iter() {
                if self.stage == Stage::Mirror && !self.scene.studio {
                    if center.z + extent.z < u.sun.w {
                        continue;
                    }
                    // Clip reflected objects to rays that can hit the flat reach.
                    let height = u.sun.w - reflected_eye.z;
                    let near = (center.z - extent.z - u.sun.w).max(0.);
                    let far = center.z + extent.z - u.sun.w;
                    // An affine inequality at each side of the pool. Use the
                    // extremal height for that side, not a bound on all four.
                    let min = Vec3::new(-9., -96., 0.);
                    let max = Vec3::new(14., 43., 0.);
                    let left = reflected_eye - min;
                    let right = max - reflected_eye;
                    let lower = (center + extent - min) * height + (left * near).max(left * far);
                    let upper = (max - center + extent) * height + (right * near).max(right * far);
                    let margin = lower.min(upper);
                    if height > 0. && margin.x.min(margin.y) < 0. {
                        continue;
                    }
                }
                if self.stage == Stage::Fixtures {
                    // Store the atlas tile in the unused affine homogeneous component.
                    for (id, lamp) in self.scene.downlights.iter().enumerate() {
                        let d = (center - *lamp).abs() - extent;
                        let h = lamp.z - m.w_axis.z;
                        if d.x.max(d.y) < 5.6 && (0.12..4.82).contains(&h) {
                            let mut caster = m;
                            caster.w_axis.w = id as f32;
                            self.visible.push(caster);
                        }
                    }
                } else if self.stage == Stage::Contact || visible(&frustum, center, extent) {
                    self.visible.push(m);
                }
            }
            let end = self.visible.len() as u32;
            if end > first {
                self.calls.push((idx, first..end));
            }
        }
        if self.calls.is_empty() {
            return;
        }
        ctx.gpu
            .queue
            .write_buffer(&self.matrices, 0, bytemuck::cast_slice(&self.visible));
        let mut p = ctx.raster();
        p.set_pipeline(&self.pipeline);
        p.set_bind_group(0, &self.bind, &[]);
        p.set_vertex_buffer(0, self.scene.vertices.slice(..));
        p.set_vertex_buffer(1, self.matrices.slice(..));
        p.set_index_buffer(self.scene.indices.slice(..), wgpu::IndexFormat::Uint32);
        for (idx, r) in &self.calls {
            let b = &self.scene.batches[*idx];
            p.draw_indexed(b.indices.clone(), b.base, r.clone());
        }
    }
}

pub fn texture(gpu: &GpuContext, w: u32, h: u32, format: Format, usage: Usage) -> wgpu::Texture {
    gpu.device.create_texture(&wgpu::TextureDescriptor {
        label: Some("gym.target"),
        size: wgpu::Extent3d {
            width: w,
            height: h,
            depth_or_array_layers: 1,
        },
        mip_level_count: 1,
        sample_count: 1,
        dimension: wgpu::TextureDimension::D2,
        format,
        usage: usage | Usage::RENDER_ATTACHMENT,
        view_formats: &[],
        texture_binding_view_dimension: None,
    })
}

pub struct Renderer {
    pub graph: FrameGraph,
    shadows: FrameGraph,
    uniforms: wgpu::Buffer,
    state: Rc<Cell<Uniform>>,
    size: [u32; 2],
    dirty: bool,
    history: [wgpu::Texture; 2],
    frame: usize,
}

impl Renderer {
    pub fn new(
        gpu: &GpuContext,
        scene: Rc<Scene>,
        size: [u32; 2],
        format: Format,
        sun: Vec3,
        water: f32,
    ) -> Self {
        let [w, h] = size;
        let device = &gpu.device;
        let shader = device.create_shader_module(wgpu::include_wgsl!("gym.wgsl"));
        for message in pollster::block_on(shader.get_compilation_info()).messages {
            eprintln!("{message:?}");
        }
        check(gpu);
        let state = Rc::new(Cell::new(Uniform {
            view: Mat4::IDENTITY,
            inv: Mat4::IDENTITY,
            previous: Mat4::IDENTITY,
            light: light_matrix(sun),
            mirror: Mat4::IDENTITY,
            eye: Vec4::ZERO,
            sun: sun.extend(water),
            ambient: scene.ambient,
            plane: if scene.studio {
                scene.plane
            } else {
                Vec4::new(0., 0., 1., -water)
            },
            size: Vec4::new(w as f32, h as f32, 1., 0.),
        }));
        let uniforms = device.create_buffer(&wgpu::BufferDescriptor {
            label: Some("gym.camera"),
            size: std::mem::size_of::<Uniform>() as u64,
            usage: wgpu::BufferUsages::UNIFORM | wgpu::BufferUsages::COPY_DST,
            mapped_at_creation: false,
        });
        let mut graph = FrameGraph::new(gpu, if scene.polished { 7 } else { 6 });
        let (fw, fh) = if scene.polished {
            (w.div_ceil(2), h.div_ceil(2))
        } else {
            (1, 1)
        };
        let floor = texture(gpu, fw, fh, HDR, Usage::TEXTURE_BINDING);
        let floor_view = floor.create_view(&Default::default());
        graph.import_texture(FLOOR, floor);
        graph.import_texture(FLOOR_Z, texture(gpu, fw, fh, DEPTH, Usage::empty()));
        let mut shadows = FrameGraph::new(gpu, 3);
        let lamps = texture(gpu, 4096, 4096, DEPTH, Usage::TEXTURE_BINDING);
        let lamps_view = lamps.create_view(&Default::default());
        shadows.import_texture(LAMPS, lamps.clone());
        graph.import_texture(LAMPS, lamps);
        let contact = texture(gpu, 3072, 2048, DEPTH, Usage::TEXTURE_BINDING);
        let contact_view = contact.create_view(&Default::default());
        shadows.import_texture(CONTACT, contact.clone());
        graph.import_texture(CONTACT, contact);
        let sun_map = texture(gpu, 4096, 4096, DEPTH, Usage::TEXTURE_BINDING);
        let history = std::array::from_fn(|_| texture(gpu, w, h, HDR, Usage::TEXTURE_BINDING));
        let color = texture(gpu, w, h, HDR, Usage::TEXTURE_BINDING);
        let depth = texture(gpu, w, h, DEPTH, Usage::TEXTURE_BINDING);
        let mirror = texture(
            gpu,
            w.div_ceil(2),
            h.div_ceil(2),
            HDR,
            Usage::TEXTURE_BINDING,
        );
        let sun_view = sun_map.create_view(&Default::default());
        let color_view = color.create_view(&Default::default());
        let depth_view = depth.create_view(&Default::default());
        let mirror_view = mirror.create_view(&Default::default());
        shadows.import_texture(SHADOW, sun_map.clone());
        graph.import_texture(SHADOW, sun_map);
        graph.import_texture(COLOR, color);
        graph.import_texture(Z, depth);
        graph.import_texture(REFLECTION, mirror);
        graph.import_texture(
            MIRROR_Z,
            texture(gpu, w.div_ceil(2), h.div_ceil(2), DEPTH, Usage::empty()),
        );
        let compare = device.create_sampler(&wgpu::SamplerDescriptor {
            compare: Some(wgpu::CompareFunction::GreaterEqual),
            min_filter: wgpu::FilterMode::Linear,
            mag_filter: wgpu::FilterMode::Linear,
            ..Default::default()
        });
        let linear = device.create_sampler(&wgpu::SamplerDescriptor {
            mag_filter: wgpu::FilterMode::Linear,
            min_filter: wgpu::FilterMode::Linear,
            ..Default::default()
        });
        for (stage, vs, fs) in [
            (Stage::Contact, "vs_contact", None),
            (Stage::Fixtures, "vs_fixture", Some("fs_fixture")),
            (Stage::Sun, "vs_sun", Some("fs_sun")),
            (Stage::Mirror, "vs_mirror", Some("fs_mirror")),
            (Stage::Floor, "vs_floor", Some("fs_floor")),
            (Stage::Solid, "vs_scene", Some("fs_opaque")),
            (Stage::Canopy, "vs_scene", Some("fs_canopy")),
            (Stage::River, "vs_scene", Some("fs_water")),
            (Stage::Glass, "vs_scene", Some("fs_glass")),
            (Stage::Post, "vs_screen", Some("fs_post")),
        ] {
            if stage == Stage::Floor && !scene.polished {
                continue;
            }
            let layouts = [
                wgpu::VertexBufferLayout {
                    array_stride: 48,
                    step_mode: wgpu::VertexStepMode::Vertex,
                    attributes: &wgpu::vertex_attr_array![0=>Float32x3,1=>Float32x3,2=>Float32x3,3=>Float32x3],
                },
                wgpu::VertexBufferLayout {
                    array_stride: 64,
                    step_mode: wgpu::VertexStepMode::Instance,
                    attributes: &wgpu::vertex_attr_array![4=>Float32x4,5=>Float32x4,6=>Float32x4,7=>Float32x4],
                },
            ];
            let layouts = layouts.map(Some);
            let blend = matches!(stage, Stage::Glass | Stage::River)
                .then_some(wgpu::BlendState::ALPHA_BLENDING);
            let mut targets = vec![Some(wgpu::ColorTargetState {
                format: if stage == Stage::Post { format } else { HDR },
                blend,
                write_mask: wgpu::ColorWrites::ALL,
            })];
            if stage == Stage::Post {
                targets.push(Some(wgpu::ColorTargetState {
                    format: HDR,
                    blend: None,
                    write_mask: wgpu::ColorWrites::ALL,
                }));
            }
            let pipeline = device.create_render_pipeline(&wgpu::RenderPipelineDescriptor {
                label: Some(vs),
                layout: None,
                vertex: wgpu::VertexState {
                    module: &shader,
                    entry_point: Some(vs),
                    buffers: if stage == Stage::Post { &[] } else { &layouts },
                    compilation_options: Default::default(),
                },
                primitive: Default::default(),
                depth_stencil: (stage != Stage::Post).then_some(wgpu::DepthStencilState {
                    format: DEPTH,
                    depth_write_enabled: Some(stage != Stage::Glass),
                    depth_compare: Some(wgpu::CompareFunction::GreaterEqual),
                    stencil: Default::default(),
                    bias: Default::default(),
                }),
                multisample: Default::default(),
                fragment: fs.map(|name| wgpu::FragmentState {
                    module: &shader,
                    entry_point: Some(name),
                    targets: if matches!(stage, Stage::Sun | Stage::Fixtures) {
                        &[]
                    } else {
                        &targets
                    },
                    compilation_options: Default::default(),
                }),
                cache: None,
                multiview_mask: None,
            });
            check(gpu);
            use wgpu::{BindGroupEntry as Entry, BindingResource as Res};
            let mut entries = vec![Entry {
                binding: 0,
                resource: uniforms.as_entire_binding(),
            }];
            if matches!(
                stage,
                Stage::Mirror | Stage::Solid | Stage::Canopy | Stage::Floor | Stage::River
            ) {
                entries.push(Entry {
                    binding: 1,
                    resource: Res::TextureView(&sun_view),
                });
                entries.push(Entry {
                    binding: 2,
                    resource: Res::Sampler(&compare),
                });
            }
            if stage == Stage::Fixtures {
                entries.push(Entry {
                    binding: 7,
                    resource: scene.lights.as_entire_binding(),
                });
            }
            if matches!(
                stage,
                Stage::Solid | Stage::Mirror | Stage::Canopy | Stage::Floor
            ) {
                entries.push(Entry {
                    binding: 12,
                    resource: Res::TextureView(&lamps_view),
                });
                entries.push(Entry {
                    binding: 9,
                    resource: Res::TextureView(&contact_view),
                });
                entries.push(Entry {
                    binding: 7,
                    resource: scene.lights.as_entire_binding(),
                });
                entries.push(Entry {
                    binding: 8,
                    resource: scene.cells.as_entire_binding(),
                });
            }
            if stage == Stage::Solid {
                entries.push(Entry {
                    binding: 13,
                    resource: Res::TextureView(&floor_view),
                });
            }
            if matches!(stage, Stage::River | Stage::Glass) {
                entries.push(Entry {
                    binding: 3,
                    resource: Res::TextureView(&mirror_view),
                });
            }
            if stage == Stage::Post {
                entries.push(Entry {
                    binding: 4,
                    resource: Res::TextureView(&color_view),
                });
                entries.push(Entry {
                    binding: 5,
                    resource: Res::TextureView(&depth_view),
                });
            }
            if matches!(stage, Stage::Canopy | Stage::Mirror | Stage::Sun) {
                entries.push(Entry {
                    binding: 11,
                    resource: Res::TextureView(&scene.needles),
                });
            }
            if matches!(
                stage,
                Stage::Post
                    | Stage::Solid
                    | Stage::Glass
                    | Stage::River
                    | Stage::Canopy
                    | Stage::Mirror
                    | Stage::Sun
            ) {
                entries.push(Entry {
                    binding: 6,
                    resource: Res::Sampler(&linear),
                });
            }
            if stage == Stage::Contact {
                entries.clear();
            }
            let make_bind = |index: usize| {
                let mut entries = entries.clone();
                let view = history[index].create_view(&Default::default());
                if stage == Stage::Post {
                    entries.push(Entry {
                        binding: 10,
                        resource: Res::TextureView(&view),
                    });
                }
                device.create_bind_group(&wgpu::BindGroupDescriptor {
                    label: Some(vs),
                    layout: &pipeline.get_bind_group_layout(0),
                    entries: &entries,
                })
            };
            let bind = make_bind(1);
            let alternate = (stage == Stage::Post).then(|| make_bind(0));
            check(gpu);
            let capacity = if stage == Stage::Fixtures {
                scene
                    .batches
                    .iter()
                    .filter(|b| b.equipment)
                    .map(|b| b.instances.borrow().len())
                    .sum::<usize>()
                    * scene.downlights.len()
            } else {
                scene.count
            };
            let matrices = device.create_buffer(&wgpu::BufferDescriptor {
                label: Some("gym.transforms"),
                size: 64 * capacity.max(1) as u64,
                usage: wgpu::BufferUsages::VERTEX | wgpu::BufferUsages::COPY_DST,
                mapped_at_creation: false,
            });
            let pass = Box::new(Draw {
                stage,
                scene: scene.clone(),
                uniform: state.clone(),
                pipeline,
                bind,
                alternate,
                matrices,
                visible: vec![],
                calls: vec![],
            });
            if matches!(stage, Stage::Sun | Stage::Contact | Stage::Fixtures) {
                shadows.add_pass(pass);
            } else {
                graph.add_pass(pass);
            }
        }
        Self {
            graph,
            shadows,
            uniforms,
            state,
            size,
            dirty: true,
            history,
            frame: 0,
        }
    }

    pub fn set_sun(&mut self, sun: Vec3) {
        let mut u = self.state.get();
        u.sun = sun.extend(u.sun.w);
        u.light = light_matrix(sun);
        self.state.set(u);
        self.dirty = true;
    }

    pub fn draw(
        &mut self,
        gpu: &GpuContext,
        target: wgpu::Texture,
        camera: Camera,
        time: f32,
        exposure: f32,
    ) {
        let mut u = self.state.get();
        u.eye = camera.eye.extend(time);
        // Eight Halton samples spread across one display pixel.
        const JITTER: [[f32; 2]; 8] = [
            [0., -0.167],
            [-0.25, 0.167],
            [0.25, -0.389],
            [-0.375, -0.056],
            [0.125, 0.278],
            [-0.125, -0.278],
            [0.375, 0.056],
            [-0.4375, 0.389],
        ];
        let [x, y] = JITTER[self.frame % 8];
        u.previous = u.view;
        u.size.w = if self.dirty || u.size.z != exposure {
            0.
        } else {
            (self.frame % 8 + 1) as f32
        };
        u.view = Mat4::from_translation(Vec3::new(2. * x / u.size.x, 2. * y / u.size.y, 0.))
            * camera.matrix(self.size[0] as f32 / self.size[1] as f32);
        u.inv = u.view.inverse();
        let n = u.plane.truncate();
        u.mirror = u.view
            * Mat4::from_scale_rotation_translation(
                Vec3::ONE - 2. * n.abs(),
                glam::Quat::IDENTITY,
                -2. * n * u.plane.w,
            );
        u.size.z = exposure;
        self.state.set(u);
        gpu.queue
            .write_buffer(&self.uniforms, 0, bytemuck::bytes_of(&u));
        if self.dirty {
            self.shadows.run_frame(gpu).unwrap();
            self.dirty = false;
        }
        self.graph
            .import_texture(PREVIOUS, self.history[self.frame % 2].clone());
        self.graph
            .import_texture(RESOLVED, self.history[1 - self.frame % 2].clone());
        self.frame += 1;
        self.graph.import_texture(PRESENT, target);
        self.graph.run_frame(gpu).unwrap();
        check(gpu);
    }
}

fn light_matrix(sun: Vec3) -> Mat4 {
    let center = Vec3::new(0., -12., -3.);
    Mat4::orthographic_rh(-93., 93., -93., 93., 350., 0.)
        * Mat4::look_to_rh(center + sun * 175., -sun, Vec3::Z)
}

pub fn check(gpu: &GpuContext) {
    let errors = gpu.take_errors();
    assert!(errors.is_empty(), "{}", errors.join("\n"));
}
