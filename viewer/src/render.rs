use crate::falls::{AERATION, CURRENT, VOLUME, WAVES, Water};
use crate::scene::{Camera, Scene, planes, visible};
use glam::{Mat4, Vec2, Vec3, Vec4};
use std::{cell::Cell, rc::Rc};
use stw_render_core::{
    ColorTarget, DepthTarget, FrameGraph, GpuContext, Pass, PassContext, PassDesc, PassKind,
    RasterTargets, ResourceId,
};
use wgpu::{TextureFormat as Format, TextureUsages as Usage};

const SUPPORT: ResourceId = ResourceId::Shared("gym.support");
const CONTACT: ResourceId = ResourceId::Shared("gym.contact");
const LAMPS: ResourceId = ResourceId::Shared("gym.lamps");
// Householder reflection including the plane offset. Door mirrors can
// swing freely, so the off-diagonal terms matter even for vertical glass.
pub(crate) fn reflection_matrix(plane: Vec4) -> Mat4 {
    let n = plane.truncate().extend(0.) * 2.;
    Mat4::from_cols(
        Vec4::X - n * plane.x,
        Vec4::Y - n * plane.y,
        Vec4::Z - n * plane.z,
        Vec4::W - n * plane.w,
    )
}

const HORIZON: ResourceId = ResourceId::Shared("gym.horizon");
const BANKS: ResourceId = ResourceId::Shared("gym.banks");
const BANKS_Z: ResourceId = ResourceId::Shared("gym.banks_z");
const CLOUDS: ResourceId = ResourceId::Shared("gym.clouds");
const SKY: ResourceId = ResourceId::Shared("gym.skylight");
const SHADOW: ResourceId = ResourceId::Shared("gym.sun");
const CLEARANCE: ResourceId = ResourceId::Shared("gym.river_clearance");
const REFLECTION: ResourceId = ResourceId::Shared("gym.reflection");
const MIRROR_Z: ResourceId = ResourceId::Shared("gym.reflection.z");
const FLOOR: ResourceId = ResourceId::Shared("gym.floor");
const FLOOR_Z: ResourceId = ResourceId::Shared("gym.floor.z");
const LAST_PANEL: ResourceId = ResourceId::Shared("gym.last_panel");
const PANEL: ResourceId = ResourceId::Shared("gym.panel");
const PANEL_Z: ResourceId = ResourceId::Shared("gym.panel.z");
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
    reprojection: Mat4,
    light: Mat4,
    mirror: Mat4,
    eye: Vec4,
    sun: Vec4,
    size: Vec4,
    plane: Vec4,
    ambient: Vec4,
    panel: Vec4,
    panel_view: Mat4,
    back: Vec4,
    back_view: Mat4,
    aperture: Vec4,
    rear_aperture: Vec4,
    hemisphere: [Mat4; 16],
    falls: [Vec4; 2],
    conditions: Vec4,
}

#[derive(Clone, Copy, PartialEq)]
enum Stage {
    Contact,
    Occlusion,
    Horizon,
    Skylight,
    Clouds,
    Banks,
    Sun,
    Fixtures,
    Mirror,
    Floor,
    Panel,
    Solid,
    Canopy,
    River,
    Lip,
    Spray,
    Glass,
    Post,
}

struct Draw {
    stage: Stage,
    scene: Rc<Scene>,
    uniform: Rc<Cell<Uniform>>,
    pipeline: wgpu::RenderPipeline,
    depth_only: Option<(wgpu::RenderPipeline, wgpu::BindGroup)>,
    bind: wgpu::BindGroup,
    alternate: Option<wgpu::BindGroup>,
    matrices: wgpu::Buffer,
    visible: Vec<Mat4>,
    calls: Vec<(usize, std::ops::Range<u32>)>,
}

// The homogeneous depth is the distance along the optical axis. A
// sideways pan must not thin plants at the margins of a wide frame.
fn planting_footprint(view: Mat4, pixel_angle: f32) -> Vec4 {
    view.row(3) * pixel_angle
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
                    id: SUPPORT,
                    clear: Some(0.),
                }),
                &[],
            ),
            Stage::Occlusion => (
                "gym.occlusion",
                &[ColorTarget {
                    id: CONTACT,
                    clear: Some(wgpu::Color::WHITE),
                }],
                None,
                &[SUPPORT],
            ),
            Stage::Canopy => (
                "gym.canopy",
                HDR_LOAD,
                LOAD_Z,
                &[CLOUDS, SKY, SHADOW, CONTACT, VOLUME, LAMPS],
            ),
            Stage::Fixtures => (
                "gym.fixture_shadows",
                &[],
                Some(DepthTarget {
                    id: LAMPS,
                    clear: Some(0.),
                }),
                &[],
            ),
            Stage::Horizon => (
                "gym.horizon",
                &[],
                Some(DepthTarget {
                    id: HORIZON,
                    clear: Some(0.),
                }),
                &[],
            ),
            Stage::Clouds => (
                "gym.clouds",
                &[ColorTarget {
                    id: CLOUDS,
                    clear: Some(wgpu::Color::WHITE),
                }],
                None,
                &[],
            ),
            Stage::Skylight => (
                "gym.skylight",
                &[ColorTarget {
                    id: SKY,
                    clear: Some(wgpu::Color::WHITE),
                }],
                None,
                &[HORIZON],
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
                &[CLOUDS, SKY, SHADOW, CONTACT, VOLUME, LAMPS, LAST_PANEL],
            ),
            Stage::Panel => (
                "gym.panel",
                &[ColorTarget {
                    id: PANEL,
                    clear: Some(wgpu::Color::TRANSPARENT),
                }],
                Some(DepthTarget {
                    id: PANEL_Z,
                    clear: Some(0.),
                }),
                &[CLOUDS, SKY, SHADOW, CONTACT, VOLUME, LAMPS, FLOOR],
            ),
            Stage::Mirror => (
                "gym.reflection",
                MIRROR,
                Some(DepthTarget {
                    id: MIRROR_Z,
                    clear: Some(0.),
                }),
                &[CLOUDS, SKY, SHADOW, CONTACT, VOLUME, LAMPS],
            ),
            Stage::Solid => (
                "gym.opaque",
                HDR_CLEAR,
                Some(DepthTarget {
                    id: Z,
                    clear: Some(0.),
                }),
                &[CLOUDS, SKY, SHADOW, CONTACT, VOLUME, LAMPS, PANEL, FLOOR],
            ),
            Stage::River | Stage::Lip => (
                if self.stage == Stage::River {
                    "gym.river"
                } else {
                    "gym.lip"
                },
                HDR_LOAD,
                LOAD_Z,
                &[
                    CLOUDS, SKY, SHADOW, REFLECTION, VOLUME, WAVES, AERATION, CURRENT, CLEARANCE,
                    BANKS,
                ],
            ),
            Stage::Spray => ("gym.spray", HDR_LOAD, LOAD_Z, &[VOLUME]),
            Stage::Banks => (
                "gym.banks",
                &[ColorTarget {
                    id: BANKS,
                    clear: Some(wgpu::Color::TRANSPARENT),
                }],
                Some(DepthTarget {
                    id: BANKS_Z,
                    clear: Some(0.),
                }),
                &[SHADOW],
            ),
            Stage::Glass => (
                "gym.glazing",
                HDR_LOAD,
                LOAD_Z,
                &[REFLECTION, PANEL, BANKS, FLOOR],
            ),
            Stage::Post => (
                "gym.camera",
                DISPLAY,
                None,
                &[COLOR, Z, PREVIOUS, VOLUME, AERATION, CLOUDS, SKY, SHADOW],
            ),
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
        if let Some(alt) = &mut self.alternate {
            std::mem::swap(&mut self.bind, alt);
        }
        if matches!(
            self.stage,
            Stage::Post | Stage::Occlusion | Stage::Skylight | Stage::Clouds
        ) {
            let mut p = ctx.raster();
            p.set_pipeline(&self.pipeline);
            p.set_bind_group(0, &self.bind, &[]);
            p.draw(0..3, 0..1);
            return;
        }
        let u = self.uniform.get();
        if self.stage == Stage::Mirror
            && !self.scene.studio
            && (u.eye.z > 65. || (u.eye.x.abs() >= 21. && u.eye.y.abs() <= 35. && u.eye.z >= 0.))
        {
            // Match the sky and distant bank fades in fs_water.
            return;
        }
        let wing = !self.scene.studio
            && (-29.2..-6.45).contains(&u.eye.x)
            && (-32.1..10.1).contains(&u.eye.y);
        let window = if (-4.46..-1.91).contains(&u.eye.z) {
            Some((-4.46, -1.91))
        } else if (-9.77..-7.17).contains(&u.eye.z) {
            Some((-9.77, -7.17))
        } else {
            None
        };
        // Intersect the view cone with the rays reaching the river glazing.
        // Both endpoints projected onto a closed partition must be behind it.
        let fraction = (u.panel.w - u.eye.x) / (-6.45 - u.eye.x);
        let south = u.eye.y + fraction * (-32.1 - u.eye.y);
        let north = u.eye.y + fraction * (10.1 - u.eye.y);
        let enclosed = wing
            && u.panel.x == -1.
            && u.back.x == 1.
            && u.eye.z <= u.aperture.w
            && window.is_some_and(|(_, head)| head <= u.aperture.w + 0.3)
            && [-1., 1.].into_iter().all(|x| {
                [-1., 1.].into_iter().all(|y| {
                    let ray = u.inv.project_point3(Vec3::new(x, y, 1.)) - u.eye.truncate();
                    let hit = u.eye.truncate() + ray * ((u.panel.w - u.eye.x) / ray.x);
                    ray.x > 0.
                        && hit.y.clamp(south, north) >= u.aperture.x
                        && hit.y.clamp(south, north) <= u.aperture.z
                })
            });
        if enclosed
            && matches!(
                self.stage,
                Stage::Mirror | Stage::River | Stage::Lip | Stage::Canopy
            )
        {
            return;
        }
        // The exterior river is above a low eye in the den. The stepped
        // base occludes its surface up to the slit under the glazing.
        let den = wing && (-9.77..-7.17).contains(&u.eye.z);
        if den && u.eye.z < u.sun.w - 0.10 && self.stage == Stage::Mirror {
            return;
        }
        // The far edge of the river projects below the F2 sill from the west racks.
        if matches!(self.stage, Stage::Mirror | Stage::River | Stage::Lip)
            && wing
            && (-4.46..-1.91).contains(&u.eye.z)
            && (u.eye.z + 4.46) * 20.45 < (-6.45 - u.eye.x) * (-4.46 - u.sun.w)
        {
            return;
        }
        if self.stage == Stage::Spray {
            if u.falls
                .iter()
                .any(|o| o.truncate().distance(u.eye.truncate()) < 55.)
            {
                let mut p = ctx.raster();
                p.set_pipeline(&self.pipeline);
                p.set_bind_group(0, &self.bind, &[]);
                p.draw(0..3, 0..crate::falls::PARTICLES);
            }
            return;
        }
        let matrix = match self.stage {
            Stage::Sun => u.light,
            Stage::Mirror => u.mirror,
            Stage::Floor if u.back == Vec4::ZERO => return,
            Stage::Floor => u.back_view,
            Stage::Panel if u.panel == Vec4::ZERO => return,
            Stage::Panel => u.panel_view,
            _ => u.view,
        };
        let frustum = planes(matrix);
        let pixel_angle = 2. * u.inv.x_axis.truncate().length() / u.size.x;
        let footprint = planting_footprint(matrix, pixel_angle);
        // In the sun pass the right tile spans 36 m at the east hall.
        let hall = u.light.transform_point3(Vec3::new(21., 4., 2.5));
        let reflected_eye =
            u.eye.truncate() - 2. * u.plane.truncate() * u.plane.dot(u.eye.truncate().extend(1.));
        // Only east-facing mirrors with a view past the partitions can see
        // the gorge. Use the virtual eye when clipping against the sill.
        let garden = if crate::scene::garden_glass(u.panel) {
            Some(Vec3::new(26., 45., 0.))
        } else if u.panel.x < 0. && (u.panel.w + 29.47).abs() < 0.01 {
            Some(Vec3::new(-41., -6., 0.))
        } else if u.panel.y > 0. && (u.panel.w + 12.12).abs() < 0.01 {
            Some(Vec3::new(-23., 25., 0.))
        } else {
            None
        };
        // The exported pane starts at slab level, but the granite and
        // inlet mask the bottom metre. Cull behind it from the virtual eye.
        let den_glass = den && u.panel.x == -1. && (u.panel.w + 6.47).abs() < 0.01;
        let mut opening = u.aperture;
        if den_glass {
            opening.y = u.sun.w - 0.10;
        }
        let east_glass = u.panel.x > 0. && ((u.panel.w + 30.52).abs() < 0.01 || u.panel.w == 20.55);
        let gorge = wing && window.is_some() && u.panel.x > 0. && u.back.x == 0.;
        let eye_x = if self.stage == Stage::Panel {
            -2. * u.panel.w - u.eye.x
        } else {
            u.eye.x
        };
        self.calls.clear();
        self.visible.clear();
        for (idx, b) in self.scene.batches.iter().enumerate() {
            if b.kind == 28 && self.stage != Stage::Lip {
                continue;
            }
            let use_batch = match self.stage {
                Stage::Post | Stage::Occlusion | Stage::Skylight | Stage::Clouds => unreachable!(),
                Stage::Contact => b.equipment || b.kind == 32,
                Stage::Canopy => matches!(b.kind, 11 | 15 | 16 | 40),
                Stage::Solid => {
                    !(matches!(b.kind, 4 | 7 | 11 | 15 | 16 | 40) || enclosed && b.landscape)
                }
                Stage::Floor if u.back.z > 0. && u.back.w < 0. => {
                    !b.landscape && !b.equipment && !matches!(b.kind, 4 | 7 | 16)
                }
                Stage::Floor if u.back.z > 0. && !self.scene.studio => {
                    b.kind == 36
                        || (!b.landscape && !b.equipment && !matches!(b.kind, 4 | 7 | 16 | 32 | 33))
                }
                Stage::Floor => !b.landscape && !matches!(b.kind, 4 | 7 | 16),
                Stage::Panel if garden.is_some() => {
                    !b.equipment && !matches!(b.kind, 4 | 7 | 16 | 37 | 40 | 49 | 48 | 38 | 39)
                }
                Stage::Panel if east_glass => {
                    if b.landscape {
                        matches!(b.kind, 2 | 6 | 11 | 15 | 36 | 37 | 40 | 49)
                    } else {
                        !b.equipment && !matches!(b.kind, 4 | 7 | 16 | 32 | 33)
                    }
                }
                Stage::Panel => (gorge || !b.landscape) && !matches!(b.kind, 4 | 7 | 15 | 16),
                Stage::Glass => b.kind == 7,
                Stage::River => b.kind == 4,
                Stage::Spray => unreachable!(),
                Stage::Lip => b.kind == 28,
                Stage::Mirror => {
                    !matches!(b.kind, 4 | 7 | 16) && (self.scene.studio || !b.equipment)
                }
                Stage::Fixtures => b.equipment || b.kind == 32,
                Stage::Banks => !self.scene.studio && b.landscape && blocks_sky(b),
                Stage::Horizon => !self.scene.studio && (blocks_sky(b) || b.kind == 32),
                Stage::Sun => !matches!(b.kind, 4 | 7 | 8),
            };
            let live_birch = matches!(self.stage, Stage::Solid | Stage::Mirror | Stage::Panel);
            if b.kind == 49 && !live_birch {
                continue;
            }
            // Only the coarser tufts cast into the cached sun map.
            if (b.kind == 24 && self.stage != Stage::Solid)
                || (b.kind == 23 && !matches!(self.stage, Stage::Solid | Stage::Sun))
            {
                continue;
            }
            if b.kind == 26 && self.stage != Stage::Solid {
                continue;
            }
            if !use_batch {
                continue;
            }
            if self.stage != Stage::Sun
                && let Some((center, extent)) = b.stand
                && !visible(&frustum, center, extent)
            {
                continue;
            }
            let first = self.visible.len() as u32;
            for &(mut m, center, extent) in b.instances.borrow().iter() {
                // Kulpen sits outside the gym crop. Use the free third
                // forest tile for its porch, decks and nearby shade trees.
                if self.stage == Stage::Sun && b.landscape && b.kind != 15 {
                    let gap = (center - Vec3::new(-23., 96., 1.)).abs() - extent;
                    if gap.x.max(gap.y) < 52. {
                        let mut caster = m;
                        caster.w_axis.w = 5.;
                        self.visible.push(caster);
                        // Cache the sauna's sky visibility in the last atlas tile.
                        if b.kind == 44 {
                            for direction in 0..16 {
                                caster.w_axis.w = (6 + direction) as f32;
                                self.visible.push(caster);
                            }
                        }
                    }
                }
                // Lower atlas row covers the forest outside the site shadow.
                // The middle crown mesh shares the detailed tree's transform.
                if self.stage == Stage::Sun && matches!(b.kind, 6 | 11 | 15 | 37 | 40) {
                    let mut caster = m;
                    if center.truncate().length() < 480. {
                        caster.w_axis.w = 3.;
                        self.visible.push(caster);
                    }
                    caster.w_axis.w = 4.;
                    self.visible.push(caster);
                    if matches!(b.kind, 15 | 40) {
                        continue;
                    }
                }
                if matches!(self.stage, Stage::Horizon | Stage::Banks) {
                    // Include the loft and garden shelters in diffuse cover.
                    if b.kind == 32
                        && (center.x < 10. || center.y < 16. || extent.max_element() < 0.8)
                    {
                        continue;
                    }
                    // Keep low groundcover out of the coarse sky volume.
                    // Its individual shoots still cast direct shadows.
                    if b.kind == 3 && extent.max_element() < 0.6 {
                        continue;
                    }
                    // The low-detail canopy and opaque envelope block diffuse light.
                    let banks = self.stage == Stage::Banks;
                    let gap = (center - Vec3::new(0., -23., 0.)).abs() - extent;
                    let east = (center - Vec3::new(77., 12., 0.)).abs() - extent;
                    let start = if gap.x < 52. && gap.y < 103. { 0 } else { 16 };
                    let end = if banks {
                        4
                    } else if east.x < 76. && east.y < 51. {
                        32
                    } else {
                        16
                    };
                    for id in start..end {
                        let mut caster = m;
                        caster.w_axis.w = id as f32;
                        self.visible.push(caster);
                    }
                    continue;
                }
                if matches!(self.stage, Stage::Solid | Stage::Mirror | Stage::Panel)
                    && b.landscape
                    && matches!(b.kind, 3 | 10 | 38 | 39)
                {
                    // The moss and twig batches use their root as the bounds
                    // centre. Cull after the vertex fade completes at 32 m.
                    let limit = if matches!(b.kind, 38 | 39) { 32. } else { 56. };
                    if center.distance_squared(u.eye.truncate()) > limit * limit {
                        continue;
                    }
                }
                if matches!(b.kind, 23 | 24 | 48) && self.stage != Stage::Sun {
                    // Keep these in sync with the footprint fades in local().
                    let limit = match b.kind {
                        24 => 0.012,
                        23 => 0.255,
                        _ => 0.135,
                    };
                    // Pass the same projected size to every vertex.
                    m.x_axis.w = footprint.dot(m.w_axis).max(0.);
                    if m.x_axis.w >= limit {
                        continue;
                    }
                }
                if b.kind == 26 && center.distance_squared(u.eye.truncate()) > 39. * 39. {
                    continue;
                }
                // Exterior detail must project through the river windows.
                if wing
                    && b.landscape
                    && matches!(self.stage, Stage::Solid | Stage::Canopy | Stage::Panel)
                    && let Some((sill, head)) = window
                {
                    let distance = -6.45 - eye_x;
                    let far = center.x + extent.x - eye_x;
                    // Only the river side of the facade can be visible through
                    // this opening. Project the full width as well as the sill.
                    if far < distance
                        || (center.y + extent.y - u.eye.y) * distance < (-34.1 - u.eye.y) * far
                        || (center.y - extent.y - u.eye.y) * distance > (12.1 - u.eye.y) * far
                        || (center.z - extent.z - u.eye.z) * distance > (head - u.eye.z) * far
                        || (center.z + extent.z - u.eye.z) * distance < (sill - u.eye.z) * far
                    {
                        continue;
                    }
                }
                if self.stage == Stage::Floor && u.back.z > 0. && u.back.w < 0. {
                    let gap = (center - Vec3::new(2.775, -1.35, 2.95)).abs() - extent;
                    if gap.x > 15. || gap.y > 13. || gap.z > 2.94 {
                        continue;
                    }
                } else if self.stage == Stage::Floor && !self.scene.studio && u.back.z > 0. {
                    if center.z + extent.z < -6.
                        || center.z - extent.z > -1.3
                        || center.x + extent.x < 12.
                    {
                        continue;
                    }
                } else if self.stage == Stage::Floor && !self.scene.studio {
                    let n = u.back.truncate();
                    let r = n.abs().dot(extent);
                    if n.dot(center) + u.back.w + r < 0.
                        || u.panel.dot(center.extend(1.)) + r < 0.
                        || (center.z - u.eye.z).abs() > extent.z + 3.
                        || (b.equipment && (center - u.eye.truncate()).length() > 13.)
                    {
                        continue;
                    }
                }
                if self.stage == Stage::Panel
                    && b.landscape
                    && let Some(target) = garden
                {
                    // The cut and the first row of trees enclose the garden.
                    let delta = (center - target).abs() - extent;
                    if delta.x.max(delta.y) > 40. {
                        continue;
                    }
                }
                if self.stage == Stage::Panel && east_glass && b.landscape {
                    // Bound the reflected frustum by the curtain wall. The
                    // virtual eye is inside the vertical and lateral spans.
                    let distance = u.eye.x + u.panel.w;
                    let reach = center.x + extent.x - eye_x;
                    if reach <= 0.
                        || (u.eye.y >= u.aperture.x
                            && u.eye.y <= u.aperture.z
                            && ((center.y - extent.y - u.eye.y) * distance
                                > (u.aperture.z + 0.08 - u.eye.y) * reach
                                || (center.y + extent.y - u.eye.y) * distance
                                    < (u.aperture.x - 0.08 - u.eye.y) * reach))
                        || (u.eye.z >= u.aperture.y
                            && u.eye.z <= u.aperture.w
                            && (center.z - extent.z - u.eye.z) * distance
                                > (u.aperture.w + 0.08 - u.eye.z) * reach)
                    {
                        continue;
                    }
                }
                if self.stage == Stage::Panel && !self.scene.studio {
                    let n = u.panel.truncate();
                    if n.dot(center) + u.panel.w + n.abs().dot(extent) < 0.
                        || ((den_glass
                            || (u.eye.z > 0.
                                && u.eye.z < 5.64
                                && u.eye.x < 14.
                                && u.eye.y.abs() < 14.))
                            && crate::scene::misses_panel(
                                u.panel,
                                opening,
                                u.eye.truncate(),
                                center,
                                extent,
                            ))
                        || (!b.landscape && (center.z - u.eye.z).abs() > extent.z + 3.5)
                        || (b.equipment
                            && ((center - u.eye.truncate()).abs() - extent).max_element() > 14.)
                    {
                        continue;
                    }
                }
                if self.stage == Stage::Mirror && !self.scene.studio {
                    let level = -u.plane.w;
                    if center.z + extent.z < level {
                        continue;
                    }
                    // Clip reflected objects to rays that can hit the flat reach.
                    let height = level - reflected_eye.z;
                    let near = (center.z - extent.z - level).max(0.);
                    let far = center.z + extent.z - level;
                    // An affine inequality at each side of the pool. Use the
                    // extremal height for that side, not a bound on all four.
                    let (min, max) = if u.eye.x > 160. {
                        (Vec3::new(284., 168., 0.), Vec3::new(318., 192., 0.))
                    } else if u.eye.y > 65. {
                        (Vec3::new(-26., 48., 0.), Vec3::new(22., 136., 0.))
                    } else {
                        // At F3 the room and tank fill the space west of
                        // the glazing. Only the open channel can reflect.
                        let west = if den { -6.85 } else { -9. };
                        (Vec3::new(west, -96., 0.), Vec3::new(14., 60., 0.))
                    };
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
                        let reach = if b.kind == 32 { 5.1 } else { 4.82 };
                        if d.x.max(d.y) < 5.6 && (0.12..reach).contains(&h) {
                            let mut caster = m;
                            caster.w_axis.w = id as f32;
                            self.visible.push(caster);
                        }
                    }
                } else if self.stage == Stage::Contact {
                    self.visible.push(m);
                    // Extra atlas tile for objects standing on F2 lifting decks.
                    if b.equipment && (-5.0..-4.7).contains(&m.w_axis.z) && !b.platform {
                        let mut raised = m;
                        raised.w_axis.w = 2.;
                        self.visible.push(raised);
                    }
                } else if visible(&frustum, center, extent) {
                    if !b.landscape
                        && (b.equipment || b.indices.len() > 6000)
                        && self.stage == Stage::Solid
                        && self
                            .scene
                            .screens
                            .iter()
                            .any(|s| s.hides(u.eye.truncate(), center, extent))
                    {
                        continue;
                    }
                    // Mark the birches in an unused affine component. They share
                    // leaf and branch materials with shrubs but keep their height.
                    let mut model = m;
                    if self.stage == Stage::Canopy && matches!(b.kind, 15 | 16) {
                        // Use the same point and scale for both versions. Sampling
                        // the mesh bounds instead would open gaps between them.
                        let axis = m.z_axis.truncate();
                        let crown = m.w_axis.truncate() + axis * 8.;
                        let pixel = crown.distance(u.eye.truncate()) * pixel_angle / axis.length();
                        let fade = ((pixel - 0.046) / 0.026).clamp(0., 1.);
                        if (b.kind == 15 && fade == 0.) || (b.kind == 16 && fade == 1.) {
                            continue;
                        }
                        if fade > 0. && fade < 1. {
                            model.y_axis.w = if b.kind == 15 { fade } else { -fade };
                        }
                    }
                    if matches!(b.kind, 37 | 49) {
                        // Retain each leaf and its axis. Below one pixel per
                        // 32 mm the smaller folds no longer resolve.
                        let depth = footprint.dot(m.w_axis);
                        let coarse = live_birch && depth > 0.032 * m.z_axis.truncate().length();
                        if coarse != (b.kind == 49) {
                            continue;
                        }
                        model.x_axis.w = 1.;
                    }
                    self.visible.push(model);
                    if self.stage == Stage::Sun && !self.scene.studio && !b.landscape {
                        let delta = (u.light.transform_point3(center) - hall).abs();
                        let radius = extent.length();
                        if delta.x.max(delta.y) * 93. <= 18. + radius {
                            let mut caster = m;
                            caster.w_axis.w = 2.;
                            self.visible.push(caster);
                        }
                    }
                }
            }
            let end = self.visible.len() as u32;
            if end > first {
                self.calls.push((idx, first..end));
            }
        }
        // The cache puts the most distant trees first. Reverse the canopy
        // tiers so nearby needles reject hidden shoots before shading.
        if self.stage == Stage::Canopy {
            self.calls
                .sort_by_key(|&(idx, _)| match self.scene.batches[idx].kind {
                    11 | 16 => 0,
                    15 => 1,
                    _ => 2,
                });
        }
        // Draw room boundaries before equipment and the landscape for early depth rejection.
        if !self.scene.studio
            && matches!(
                self.stage,
                Stage::Solid | Stage::Panel | Stage::Floor | Stage::Mirror
            )
        {
            self.calls.sort_by_key(|&(idx, _)| {
                let b = &self.scene.batches[idx];
                (
                    b.landscape,
                    b.equipment,
                    !matches!(b.kind, 6 | 12 | 25 | 44),
                )
            });
        }
        if self.calls.is_empty() {
            return;
        }
        ctx.gpu
            .queue
            .write_buffer(&self.matrices, 0, bytemuck::cast_slice(&self.visible));
        let mut p = ctx.raster();
        p.set_vertex_buffer(0, self.scene.vertices.slice(..));
        p.set_vertex_buffer(1, self.matrices.slice(..));
        p.set_index_buffer(self.scene.indices.slice(..), wgpu::IndexFormat::Uint32);
        if let Some((depth, bind)) = &self.depth_only {
            p.set_pipeline(depth);
            p.set_bind_group(0, bind, &[]);
            for (idx, r) in &self.calls {
                let b = &self.scene.batches[*idx];
                if !b.landscape && !b.equipment {
                    p.draw_indexed(b.indices.clone(), b.base, r.clone());
                }
            }
        }
        p.set_pipeline(&self.pipeline);
        p.set_bind_group(0, &self.bind, &[]);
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
    scene: Rc<Scene>,
    pub graph: FrameGraph,
    water: Water,
    shadows: FrameGraph,
    sunlight: FrameGraph,
    east: bool,
    uniforms: wgpu::Buffer,
    state: Rc<Cell<Uniform>>,
    size: [u32; 2],
    dirty: bool,
    history: [wgpu::Texture; 2],
    panels: [wgpu::Texture; 2],
    stable_view: Mat4,
    frame: usize,
}

// A periodic scalar field and its central differences in three axes.
// The gradient travels with the material even on edge-on ledges.
fn mineral_field(gpu: &GpuContext) -> wgpu::TextureView {
    use wgpu::util::DeviceExt;
    const N: u32 = 64;
    let sample = |x: u32, y: u32, z: u32| {
        let i = (x % N) + N * ((y % N) + N * (z % N));
        let a = i.wrapping_mul(747796405).wrapping_add(2891336453);
        let b = ((a >> ((a >> 28) + 4)) ^ a).wrapping_mul(277803737);
        (b >> 24) as i16
    };
    let mut bytes = Vec::with_capacity((4 * N * N * N) as usize);
    for z in 0..N {
        for y in 0..N {
            for x in 0..N {
                let dx = sample(x + 1, y, z) - sample(x + N - 1, y, z);
                let dy = sample(x, y + 1, z) - sample(x, y + N - 1, z);
                let dz = sample(x, y, z + 1) - sample(x, y, z + N - 1);
                bytes.push(sample(x, y, z) as u8);
                bytes.extend([dx, dy, dz].map(|d| (128 + d / 2) as u8));
            }
        }
    }
    gpu.device
        .create_texture_with_data(
            &gpu.queue,
            &wgpu::TextureDescriptor {
                label: Some("gym.mineral"),
                texture_binding_view_dimension: None,
                size: wgpu::Extent3d {
                    width: N,
                    height: N,
                    depth_or_array_layers: N,
                },
                mip_level_count: 1,
                sample_count: 1,
                dimension: wgpu::TextureDimension::D3,
                format: Format::Rgba8Unorm,
                usage: Usage::TEXTURE_BINDING,
                view_formats: &[],
            },
            wgpu::util::TextureDataOrder::LayerMajor,
            &bytes,
        )
        .create_view(&Default::default())
}

impl Renderer {
    pub fn new(
        gpu: &GpuContext,
        scene: Rc<Scene>,
        size: [u32; 2],
        format: Format,
        sun: Vec3,
        water: f32,
        conditions: Vec4,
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
            reprojection: Mat4::IDENTITY,
            light: light_matrix(sun),
            mirror: Mat4::IDENTITY,
            eye: Vec4::ZERO,
            sun: sun.extend(water),
            ambient: scene.ambient,
            panel: Vec4::ZERO,
            panel_view: Mat4::IDENTITY,
            back: Vec4::ZERO,
            back_view: Mat4::IDENTITY,
            aperture: Vec4::ZERO,
            rear_aperture: Vec4::ZERO,
            hemisphere: std::array::from_fn(sky_matrix),
            falls: scene.falls,
            conditions,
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
        // Ping-pong the eye response with the post-process history. A single
        // fragment stores it, and the next frame meters it entirely on GPU.
        let vision: [wgpu::Buffer; 2] = std::array::from_fn(|_| {
            device.create_buffer(&wgpu::BufferDescriptor {
                label: Some("gym.vision"),
                size: 8,
                usage: wgpu::BufferUsages::STORAGE,
                mapped_at_creation: false,
            })
        });
        // Filter the same centimetre depths used by the current solver.
        // Store low and high bytes separately so linear sampling keeps
        // sub-metre ledges distinct in a channel that is metres deep.
        let (cw, ch) = if scene.channel.is_empty() {
            (1, 1)
        } else {
            (crate::falls::WIDTH as u32, crate::falls::HEIGHT as u32)
        };
        let clearance = texture(
            gpu,
            cw,
            ch,
            Format::Rg8Unorm,
            Usage::TEXTURE_BINDING | Usage::COPY_DST,
        );
        if !scene.channel.is_empty() {
            let cm: Vec<_> = scene
                .channel
                .iter()
                .flat_map(|cell| ((cell >> 21) as u16).to_le_bytes())
                .collect();
            gpu.queue.write_texture(
                clearance.as_image_copy(),
                &cm,
                wgpu::TexelCopyBufferLayout {
                    offset: 0,
                    bytes_per_row: Some(2 * cw),
                    rows_per_image: None,
                },
                clearance.size(),
            );
        }
        let clearance_view = clearance.create_view(&Default::default());
        let capture = !scene.panels.is_empty();
        let secondary = scene.polished || !scene.studio;
        let mut graph = FrameGraph::new(gpu, 8 + u32::from(capture) + u32::from(secondary));
        graph.import_texture(CLEARANCE, clearance);
        let fluid = Water::new(gpu, &mut graph, &scene.jets, &scene.bed, &scene.channel);
        let (fw, fh) = if !scene.studio {
            (w, h)
        } else if secondary {
            (w.div_ceil(2), h.div_ceil(2))
        } else {
            (1, 1)
        };
        let floor = texture(gpu, fw, fh, HDR, Usage::TEXTURE_BINDING);
        let floor_view = floor.create_view(&Default::default());
        graph.import_texture(FLOOR, floor);
        graph.import_texture(FLOOR_Z, texture(gpu, fw, fh, DEPTH, Usage::empty()));
        let (fw, fh) = if capture { (w, h) } else { (1, 1) };
        let panels: [_; 2] =
            std::array::from_fn(|_| texture(gpu, fw, fh, HDR, Usage::TEXTURE_BINDING));
        graph.import_texture(PANEL_Z, texture(gpu, fw, fh, DEPTH, Usage::empty()));
        let mut shadows = FrameGraph::new(gpu, 6);
        let mut sunlight = FrameGraph::new(gpu, 1);
        let bank_side = if scene.studio { 1 } else { 512 };
        let banks = texture(gpu, bank_side * 4, bank_side, HDR, Usage::TEXTURE_BINDING);
        let bank_view = banks.create_view(&Default::default());
        shadows.import_texture(BANKS, banks.clone());
        shadows.import_texture(
            BANKS_Z,
            texture(gpu, bank_side * 4, bank_side, DEPTH, Usage::empty()),
        );
        graph.import_texture(BANKS, banks);
        let lamps = texture(
            gpu,
            4096,
            if scene.studio { 4096 } else { 4864 },
            DEPTH,
            Usage::TEXTURE_BINDING,
        );
        let lamps_view = lamps.create_view(&Default::default());
        shadows.import_texture(LAMPS, lamps.clone());
        graph.import_texture(LAMPS, lamps);
        let support = texture(gpu, 7168, 2048, DEPTH, Usage::TEXTURE_BINDING);
        let support_view = support.create_view(&Default::default());
        shadows.import_texture(SUPPORT, support);
        let contact = texture(gpu, 7168, 2048, Format::R8Unorm, Usage::TEXTURE_BINDING);
        let contact_view = contact.create_view(&Default::default());
        shadows.import_texture(CONTACT, contact.clone());
        graph.import_texture(CONTACT, contact);
        let side = if scene.studio { 1 } else { 3072 };
        let horizon = texture(gpu, side * 2, side, DEPTH, Usage::TEXTURE_BINDING);
        let horizon_view = horizon.create_view(&Default::default());
        shadows.import_texture(HORIZON, horizon);
        let sky = texture(
            gpu,
            (side * 5 / 6).max(1),
            side,
            Format::Rgba8Unorm,
            Usage::TEXTURE_BINDING,
        );
        let sky_view = sky.create_view(&Default::default());
        shadows.import_texture(SKY, sky.clone());
        graph.import_texture(SKY, sky);
        let side = if scene.studio { 1 } else { 128 };
        let clouds = texture(gpu, side, side, Format::R8Unorm, Usage::TEXTURE_BINDING);
        let cloud_view = clouds.create_view(&Default::default());
        graph.import_texture(CLOUDS, clouds);
        let sun_map = texture(gpu, 8192, 6144, DEPTH, Usage::TEXTURE_BINDING);
        let history = std::array::from_fn(|_| texture(gpu, w, h, HDR, Usage::TEXTURE_BINDING));
        let color = texture(gpu, w, h, HDR, Usage::TEXTURE_BINDING);
        let depth = texture(gpu, w, h, DEPTH, Usage::TEXTURE_BINDING);
        // Rough water integrates a wider reflection footprint. Preserve
        // the half-size capture on small targets and full studio mirrors.
        let (mw, mh) = if scene.studio {
            (w, h)
        } else {
            let side = |size: u32, floor| size.div_ceil(3).max(floor).min(size.div_ceil(2));
            (side(w, 640), side(h, 360))
        };
        let mirror = texture(gpu, mw, mh, HDR, Usage::TEXTURE_BINDING);
        let sun_view = sun_map.create_view(&Default::default());
        let color_view = color.create_view(&Default::default());
        let depth_view = depth.create_view(&Default::default());
        let mirror_view = mirror.create_view(&Default::default());
        sunlight.import_texture(SHADOW, sun_map.clone());
        graph.import_texture(SHADOW, sun_map);
        graph.import_texture(COLOR, color);
        graph.import_texture(Z, depth);
        graph.import_texture(REFLECTION, mirror);
        graph.import_texture(MIRROR_Z, texture(gpu, mw, mh, DEPTH, Usage::empty()));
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
        let mineral = mineral_field(gpu);
        let repeat = device.create_sampler(&wgpu::SamplerDescriptor {
            address_mode_u: wgpu::AddressMode::Repeat,
            address_mode_v: wgpu::AddressMode::Repeat,
            address_mode_w: wgpu::AddressMode::Repeat,
            mag_filter: wgpu::FilterMode::Linear,
            min_filter: wgpu::FilterMode::Linear,
            ..Default::default()
        });
        for (stage, vs, fs) in [
            (Stage::Contact, "vs_contact", None),
            (Stage::Occlusion, "vs_screen", Some("fs_occlusion")),
            (Stage::Fixtures, "vs_fixture", Some("fs_fixture")),
            (Stage::Horizon, "vs_horizon", Some("fs_horizon")),
            (Stage::Skylight, "vs_screen", Some("fs_skylight")),
            (Stage::Sun, "vs_sun", Some("fs_sun")),
            (Stage::Banks, "vs_banks", Some("fs_banks")),
            (Stage::Clouds, "vs_screen", Some("fs_clouds")),
            (Stage::Mirror, "vs_mirror", Some("fs_mirror")),
            (Stage::Floor, "vs_floor", Some("fs_floor")),
            (Stage::Panel, "vs_panel", Some("fs_panel")),
            (Stage::Solid, "vs_scene", Some("fs_opaque")),
            (Stage::Canopy, "vs_scene", Some("fs_canopy")),
            (Stage::River, "vs_river", Some("fs_water")),
            (Stage::Lip, "vs_river", Some("fs_water")),
            (Stage::Spray, "vs_spray", Some("fs_spray")),
            (Stage::Glass, "vs_scene", Some("fs_glass")),
            (Stage::Post, "vs_meter", Some("fs_post")),
        ] {
            if (stage == Stage::Spray && fluid.parcels.is_none())
                || (stage == Stage::Panel && !capture)
                || (stage == Stage::Floor && !secondary)
            {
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
            let blend = matches!(stage, Stage::Glass | Stage::Lip | Stage::Spray)
                .then_some(wgpu::BlendState::ALPHA_BLENDING);
            let mut targets = vec![Some(wgpu::ColorTargetState {
                format: match stage {
                    Stage::Post => format,
                    Stage::Occlusion | Stage::Clouds => Format::R8Unorm,
                    Stage::Skylight => Format::Rgba8Unorm,
                    _ => HDR,
                },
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
            let mut desc = wgpu::RenderPipelineDescriptor {
                label: Some(vs),
                layout: None,
                vertex: wgpu::VertexState {
                    module: &shader,
                    entry_point: Some(vs),
                    buffers: if stage == Stage::Spray
                        || matches!(
                            stage,
                            Stage::Post | Stage::Occlusion | Stage::Skylight | Stage::Clouds
                        ) {
                        &[]
                    } else {
                        &layouts
                    },
                    compilation_options: Default::default(),
                },
                primitive: Default::default(),
                depth_stencil: (!matches!(
                    stage,
                    Stage::Post | Stage::Occlusion | Stage::Skylight | Stage::Clouds
                ))
                .then_some(wgpu::DepthStencilState {
                    format: DEPTH,
                    depth_write_enabled: Some(!matches!(
                        stage,
                        Stage::Glass | Stage::Lip | Stage::Spray
                    )),
                    depth_compare: Some(wgpu::CompareFunction::GreaterEqual),
                    stencil: Default::default(),
                    bias: Default::default(),
                }),
                multisample: Default::default(),
                fragment: fs.map(|name| wgpu::FragmentState {
                    module: &shader,
                    entry_point: Some(name),
                    targets: if matches!(stage, Stage::Horizon | Stage::Sun | Stage::Fixtures) {
                        &[]
                    } else {
                        &targets
                    },
                    compilation_options: Default::default(),
                }),
                cache: None,
                multiview_mask: None,
            };
            let pipeline = device.create_render_pipeline(&desc);
            let depth_only = (stage == Stage::Solid && !scene.studio).then(|| {
                const DEPTH_TARGETS: [Option<wgpu::ColorTargetState>; 1] =
                    [Some(wgpu::ColorTargetState {
                        format: HDR,
                        blend: None,
                        write_mask: wgpu::ColorWrites::empty(),
                    })];
                let fs = desc.fragment.as_mut().unwrap();
                fs.entry_point = Some("fs_depth");
                fs.targets = &DEPTH_TARGETS;
                let depth = device.create_render_pipeline(&desc);
                let bind = device.create_bind_group(&wgpu::BindGroupDescriptor {
                    label: Some("gym.depth"),
                    layout: &depth.get_bind_group_layout(0),
                    entries: &[wgpu::BindGroupEntry {
                        binding: 0,
                        resource: uniforms.as_entire_binding(),
                    }],
                });
                (depth, bind)
            });
            check(gpu);
            use wgpu::{BindGroupEntry as Entry, BindingResource as Res};
            let mut entries = vec![Entry {
                binding: 0,
                resource: uniforms.as_entire_binding(),
            }];
            if matches!(
                stage,
                Stage::Mirror
                    | Stage::Solid
                    | Stage::Canopy
                    | Stage::Floor
                    | Stage::Panel
                    | Stage::River
                    | Stage::Lip
                    | Stage::Post
            ) {
                entries.push(Entry {
                    binding: 19,
                    resource: Res::TextureView(&cloud_view),
                });
                entries.push(Entry {
                    binding: 17,
                    resource: Res::TextureView(&sky_view),
                });
                entries.push(Entry {
                    binding: 1,
                    resource: Res::TextureView(&sun_view),
                });
                entries.push(Entry {
                    binding: 2,
                    resource: Res::Sampler(&compare),
                });
            }
            if stage == Stage::Banks {
                entries.push(Entry {
                    binding: 1,
                    resource: Res::TextureView(&sun_view),
                });
                entries.push(Entry {
                    binding: 2,
                    resource: Res::Sampler(&compare),
                });
            }
            if matches!(stage, Stage::Glass | Stage::River | Stage::Lip) {
                entries.push(Entry {
                    binding: 18,
                    resource: Res::TextureView(&bank_view),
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
                Stage::Solid | Stage::Mirror | Stage::Canopy | Stage::Floor | Stage::Panel
            ) {
                entries.push(Entry {
                    binding: 31,
                    resource: Res::TextureView(&scene.room_light),
                });
                entries.push(Entry {
                    binding: 28,
                    resource: Res::TextureView(&scene.painting),
                });
                entries.push(Entry {
                    binding: 22,
                    resource: Res::TextureView(&mineral),
                });
                entries.push(Entry {
                    binding: 23,
                    resource: Res::Sampler(&repeat),
                });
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
            if matches!(stage, Stage::Solid | Stage::Panel | Stage::Glass) {
                entries.push(Entry {
                    binding: 14,
                    resource: Res::TextureView(&floor_view),
                });
            }
            if matches!(stage, Stage::River | Stage::Lip | Stage::Glass) {
                entries.push(Entry {
                    binding: 3,
                    resource: Res::TextureView(&mirror_view),
                });
            }
            if matches!(
                stage,
                Stage::Post
                    | Stage::River
                    | Stage::Lip
                    | Stage::Solid
                    | Stage::Mirror
                    | Stage::Canopy
                    | Stage::Floor
                    | Stage::Panel
            ) {
                entries.push(Entry {
                    binding: 20,
                    resource: Res::TextureView(&fluid.volume),
                });
            }
            if stage == Stage::Spray {
                entries.push(Entry {
                    binding: 25,
                    resource: fluid.parcels.as_ref().unwrap().as_entire_binding(),
                });
            }
            if matches!(stage, Stage::River | Stage::Lip | Stage::Post) {
                entries.push(Entry {
                    binding: 24,
                    resource: Res::TextureView(&fluid.aeration),
                });
            }
            if matches!(stage, Stage::River | Stage::Lip) {
                entries.push(Entry {
                    binding: 27,
                    resource: Res::TextureView(&clearance_view),
                });
                entries.push(Entry {
                    binding: 26,
                    resource: Res::TextureView(&fluid.current),
                });
                entries.push(Entry {
                    binding: 21,
                    resource: Res::TextureView(&fluid.waves),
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
            if matches!(
                stage,
                Stage::Canopy
                    | Stage::Mirror
                    | Stage::Sun
                    | Stage::Horizon
                    | Stage::Banks
                    | Stage::Panel
            ) {
                entries.push(Entry {
                    binding: 11,
                    resource: Res::TextureView(&scene.needles),
                });
            }
            if matches!(
                stage,
                Stage::Post
                    | Stage::Solid
                    | Stage::Floor
                    | Stage::Panel
                    | Stage::River
                    | Stage::Lip
                    | Stage::Canopy
                    | Stage::Mirror
                    | Stage::Sun
                    | Stage::Horizon
                    | Stage::Banks
                    | Stage::Glass
            ) {
                entries.push(Entry {
                    binding: 6,
                    resource: Res::Sampler(&linear),
                });
            }
            if stage == Stage::Skylight {
                entries.push(Entry {
                    binding: 16,
                    resource: Res::TextureView(&horizon_view),
                });
                entries.push(Entry {
                    binding: 2,
                    resource: Res::Sampler(&compare),
                });
            }
            if stage == Stage::Occlusion {
                entries.clear();
                entries.push(Entry {
                    binding: 15,
                    resource: Res::TextureView(&support_view),
                });
            }
            if stage == Stage::Contact {
                entries.clear();
            }
            let make_bind = |index: usize| {
                let mut entries = entries.clone();
                let panel_view = panels[if stage == Stage::Floor {
                    index
                } else {
                    1 - index
                }]
                .create_view(&Default::default());
                if matches!(stage, Stage::Solid | Stage::Glass | Stage::Floor) {
                    entries.push(Entry {
                        binding: 13,
                        resource: Res::TextureView(&panel_view),
                    });
                }
                let view = history[index].create_view(&Default::default());
                if stage == Stage::Post {
                    entries.push(Entry {
                        binding: 29,
                        resource: vision[index].as_entire_binding(),
                    });
                    entries.push(Entry {
                        binding: 30,
                        resource: vision[1 - index].as_entire_binding(),
                    });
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
            let alternate = matches!(
                stage,
                Stage::Solid | Stage::Glass | Stage::Floor | Stage::Post
            )
            .then(|| make_bind(0));
            check(gpu);
            let capacity = if stage == Stage::Spray {
                0
            } else if stage == Stage::Lip {
                2
            } else if stage == Stage::Fixtures {
                scene
                    .batches
                    .iter()
                    .filter(|b| b.equipment || b.kind == 32)
                    .map(|b| b.instances.borrow().len())
                    .sum::<usize>()
                    * scene.downlights.len()
            } else if matches!(stage, Stage::Horizon | Stage::Banks) {
                (if stage == Stage::Horizon { 32 } else { 4 })
                    * scene
                        .batches
                        .iter()
                        .filter(|b| blocks_sky(b))
                        .map(|b| b.instances.borrow().len())
                        .sum::<usize>()
            } else if stage == Stage::Sun {
                3 * scene.count
                    + 16 * scene
                        .batches
                        .iter()
                        .filter(|b| b.kind == 44)
                        .map(|b| b.instances.borrow().len())
                        .sum::<usize>()
                    + scene
                        .batches
                        .iter()
                        .filter(|b| matches!(b.kind, 6 | 11 | 37))
                        .map(|b| b.instances.borrow().len())
                        .sum::<usize>()
            } else if stage == Stage::Contact {
                2 * scene.count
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
                depth_only,
                bind,
                alternate,
                matrices,
                visible: vec![],
                calls: vec![],
            });
            if stage == Stage::Sun {
                sunlight.add_pass(pass);
            } else if matches!(
                stage,
                Stage::Horizon
                    | Stage::Skylight
                    | Stage::Banks
                    | Stage::Contact
                    | Stage::Occlusion
                    | Stage::Fixtures
            ) {
                shadows.add_pass(pass);
            } else {
                graph.add_pass(pass);
            }
        }
        Self {
            scene,
            graph,
            water: fluid,
            shadows,
            sunlight,
            east: false,
            uniforms,
            state,
            size,
            dirty: true,
            history,
            panels,
            stable_view: Mat4::IDENTITY,
            frame: 0,
        }
    }

    pub fn set_sun(&mut self, sun: Vec3) {
        let mut u = self.state.get();
        u.sun = sun.extend(u.sun.w);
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
        self.water.tick.set((time * 120.).round() as i32);
        // Both crops cover the entrance and gym. Hysteresis prevents a
        // walking camera at the boundary from rebuilding the map repeatedly.
        let east = !self.scene.studio && camera.eye.x > if self.east { 35. } else { 48. };
        let refresh_sun = self.dirty || east != self.east;
        if refresh_sun {
            u.light = site_shadow(u.sun.truncate(), east);
            self.east = east;
        }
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
        u.size.w = if refresh_sun || u.size.z != exposure {
            0.
        } else {
            (self.frame % 8 + 1) as f32
        };
        let view = camera.matrix(self.size[0] as f32 / self.size[1] as f32);
        // Temporal history is resolved on the display grid, without sample jitter.
        u.reprojection = if self.stable_view == view {
            Mat4::IDENTITY
        } else {
            self.stable_view * view.inverse()
        };
        self.stable_view = view;
        u.view = Mat4::from_translation(Vec3::new(2. * x / u.size.x, 2. * y / u.size.y, 0.)) * view;
        u.inv = u.view.inverse();
        let old_panel = u.panel;
        u.panel = crate::scene::visible_panel(
            &self.scene.panels,
            &self.scene.screens,
            camera.eye,
            view.inverse(),
        );
        let bath_window = !self.scene.studio
            && camera.eye.x > -20.5
            && camera.eye.distance(Vec3::new(-20.55, 96.7, 1.8)) < 32.
            && camera.forward().x < 0.1;
        if bath_window {
            u.panel = Vec4::new(1., 0., 0., 20.55);
        }
        if old_panel != u.panel {
            u.size.w = 0.;
        }

        if !self.scene.studio {
            // Follow the two grades below the pool. Match the longitudinal
            // profile used by the wet mark on the banks in gym.wgsl.
            let down = -camera.eye.y;
            let drop = 0.223 * (down - 62.).clamp(0., 10.) + (down - 72.).clamp(0., 58.) / 29.;
            let crest = u.falls[0].y + 6.5;
            let upper = ((camera.eye.y - crest + 7.) / 2.5).clamp(0., 1.)
                * ((camera.eye.z - u.sun.w - 6.5) * 2.).clamp(0., 1.);
            // At the head of the falls the lower pool occupies the
            // downstream view. Select its plane when looking downriver.
            let upstream = ((camera.forward().y + 0.86) * 2.5).clamp(0., 1.);
            u.plane.w =
                drop - u.sun.w - upper * upstream * (6.5 + 0.0188 * (camera.eye.y - crest).max(0.));
        }
        // The sheltered pond is a separate reach of the terrain water grid.
        if !self.scene.studio && camera.eye.y > 65. {
            u.plane.w += (1.418 - u.plane.w) * ((camera.eye.y - 65.) / 15.).min(1.);
        }
        if !self.scene.studio && camera.eye.x > 160. {
            u.plane.w = 0.88; // East trail pond, in site.trail_pond.
        }
        u.mirror = u.view * reflection_matrix(u.plane);
        u.panel_view = u.view * reflection_matrix(u.panel);
        // Reuse the second-bounce target in the garage, away from the gym mirrors.
        let garage = !self.scene.studio
            && (24.0..69.).contains(&camera.eye.x)
            && (-9.5..24.).contains(&camera.eye.y)
            && (-6.01..-1.5).contains(&camera.eye.z);
        // Outside the opposing mirrors, reuse the second capture for the
        // walk-on glazing and low sheen of the sloping bridge floor.
        let bridge = !self.scene.studio
            && (-9.45..18.).contains(&camera.eye.x)
            && (-10.5..7.8).contains(&camera.eye.y)
            && (0.19..5.65).contains(&camera.eye.z);
        u.back = if bridge {
            let grade = 0.12_f32 / 18.45;
            Vec4::new(-grade, 0., 1., -6.45 * grade) / (1. + grade * grade).sqrt()
        } else if garage {
            Vec4::new(0., 0., 1., 6.01)
        } else if self.scene.polished {
            Vec4::Z
        } else {
            crate::scene::opposite_mirror(&self.scene.panels, camera.eye, u.panel)
        };
        u.back_view = if self.scene.polished || garage || bridge {
            u.view * reflection_matrix(u.back)
        } else {
            u.panel_view * reflection_matrix(u.back)
        };
        u.aperture = crate::scene::aperture(&self.scene.panels, u.panel, camera.eye.z);
        if bath_window {
            u.aperture = Vec4::new(94.36, 0.93, 99.1, 2.7);
        }
        u.rear_aperture = crate::scene::aperture(&self.scene.panels, u.back, camera.eye.z);
        u.size.z = exposure;
        self.state.set(u);
        gpu.queue
            .write_buffer(&self.uniforms, 0, bytemuck::bytes_of(&u));
        if refresh_sun {
            self.sunlight.run_frame(gpu).unwrap();
        }
        if self.dirty {
            self.shadows.run_frame(gpu).unwrap();
            self.dirty = false;
        }
        self.graph
            .import_texture(PREVIOUS, self.history[self.frame % 2].clone());
        self.graph
            .import_texture(RESOLVED, self.history[1 - self.frame % 2].clone());
        self.graph
            .import_texture(LAST_PANEL, self.panels[self.frame % 2].clone());
        self.graph
            .import_texture(PANEL, self.panels[1 - self.frame % 2].clone());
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

fn site_shadow(sun: Vec3, east: bool) -> Mat4 {
    let light = light_matrix(sun);
    if !east {
        return light;
    }
    // Translate only in the two axes of the shadow map, in whole texels.
    // Shared casters keep their sample positions and reversed depth.
    // Move only far enough to include the road and tree crowns.
    // Extra travel can expose the west wing through the east glass.
    let center = light.transform_point3(Vec3::new(75.5, 4., 8.5)).truncate();
    let radius = light.x_axis.truncate().abs() * 69.5
        + light.y_axis.truncate().abs() * 15.
        + light.z_axis.truncate().abs() * 14.5;
    let shift =
        center.signum() * (center.abs() + radius.truncate() - Vec2::splat(0.988)).max(Vec2::ZERO);
    // Preserve the 2x2 derivative quads used for filtered needle coverage.
    let delta = (shift * 1024.).round() / 1024.;
    Mat4::from_translation((-delta).extend(0.)) * light
}

pub fn check(gpu: &GpuContext) {
    let errors = gpu.take_errors();
    assert!(errors.is_empty(), "{}", errors.join("\n"));
}

fn blocks_sky(b: &crate::scene::Batch) -> bool {
    !b.equipment
        && !matches!(
            b.kind,
            4 | 7 | 8 | 10 | 16 | 23 | 24 | 26 | 32 | 33 | 38 | 39 | 40 | 48
        )
}

fn sky_matrix(i: usize) -> Mat4 {
    // Equal solid angles along a golden-angle spiral.
    let z = (i as f32 + 0.5) / 16.;
    let r = (1. - z * z).sqrt();
    let (s, c) = (i as f32 * 2.3999631).sin_cos();
    let dir = Vec3::new(r * c, r * s, z);
    Mat4::orthographic_rh(-84., 84., -84., 84., 320., 0.)
        * Mat4::look_to_rh(Vec3::new(0., -23., 0.) + dir * 160., -dir, Vec3::Z)
}

#[test]
fn sky_atlas_covers_gorge_with_reversed_depth() {
    for i in 0..16 {
        let m = sky_matrix(i);
        let dir = m.row(2).truncate() * 320.;
        assert!(dir.z > 0. && (dir.length() - 1.).abs() < 1e-5);
        for x in [-24., 24.] {
            for y in [-95., 49.] {
                for z in [-16., 8.] {
                    let p = Vec3::new(x, y, z);
                    let q = m.transform_point3(p);
                    assert!(q.x.abs() < 1. && q.y.abs() < 1. && (0.0..1.).contains(&q.z));
                    assert!(m.transform_point3(p + dir).z > q.z);
                }
            }
        }
    }
}

#[test]
fn east_sky_tiles_cover_the_drive_and_treetops() {
    for i in 0..16 {
        for x in [5., 149.] {
            for y in [-12., 36.] {
                for z in [-4., 20.] {
                    let p = Vec3::new(x, y, z) - Vec3::new(77., 35., 0.);
                    let q = sky_matrix(i).transform_point3(p);
                    assert!(q.x.abs() < 1. && q.y.abs() < 1. && (0.0..1.).contains(&q.z));
                }
            }
        }
    }
}

#[test]
fn approach_shadow_includes_the_fork_and_keeps_the_hall_on_grid() {
    for j in 0..32 {
        let angle = j as f32 * std::f32::consts::TAU / 32.;
        for h in [0.12, 0.45, 1.4] {
            let sun = Vec3::new(angle.cos(), angle.sin(), h).normalize();
            let east = site_shadow(sun, true);
            for x in [6., 145.] {
                for y in [-11., 19.] {
                    for z in [-6., 23.] {
                        let q = east.transform_point3(Vec3::new(x, y, z));
                        assert!(q.x.abs() < 0.995 && q.y.abs() < 0.995 && (0.0..1.).contains(&q.z));
                    }
                }
            }
            let hall = Vec3::new(21., 4., 2.5);
            let d = (east.transform_point3(hall) - site_shadow(sun, false).transform_point3(hall))
                * 1024.;
            assert_eq!(d.z, 0.);
            assert!((d - d.round()).length() < 0.0005);
        }
    }
}

#[test]
fn roof_footprint_tracks_lens_resolution_and_depth() {
    let mut cam = Camera {
        eye: Vec3::new(-12., -58., 21.),
        yaw: std::f32::consts::FRAC_PI_2,
        pitch: 0.,
        lens: 36.,
    };
    for (w, h, lens) in [(1280., 720., 36.), (390., 844., 36.), (1920., 1080., 72.)] {
        cam.lens = lens;
        let view = cam.matrix(w / h);
        let pixel = planting_footprint(view, 2. * view.inverse().x_axis.truncate().length() / w);
        for lateral in [0., 6., -6.] {
            let p = cam.eye + Vec3::new(lateral, 48., -10.);
            let width = pixel.dot(p.extend(1.));
            assert!((width - 48. * 36. / (lens * w.max(h))).abs() < 1e-6);
            let x = view.project_point3(p);
            let step = view.project_point3(p + width * Vec3::X);
            assert!(((step.x - x.x) * w * 0.5 - 1.).abs() < 1e-4);
        }
    }
}
