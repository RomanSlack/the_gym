mod arrival;
mod path_lights;
mod rim;
use crate::falls::{HEIGHT, WIDTH};
use glam::{DMat3, Mat4, Vec2, Vec3, Vec4, Vec4Swizzles};
use rim::{Rim, plant_mesh, scrub_mesh};
use serde_json::Value;
use std::{fs, path::Path};
use stw_celestial::{EarthOrientation, SkyState, Tt};
use stw_planet_shape::{enu_basis, geodetic_to_ecef, normal_from_geodetic};
use stw_render_core::GpuContext;
use wgpu::util::DeviceExt;

#[derive(Clone, Copy)]
pub struct Camera {
    pub eye: Vec3,
    pub yaw: f32,
    pub pitch: f32,
    pub lens: f32,
}

fn point(v: &Value) -> Vec3 {
    Vec3::from_array(std::array::from_fn(|i| v[i].as_f64().unwrap() as f32))
}

impl Camera {
    // Straight drone passes with a fixed subject and focal length.
    pub fn aerial(name: &str, u: f32) -> Option<Self> {
        let (start, end, focus, lens) = match name {
            "air_sauna" => ([-77., 55., 79.], [-71., 46., 74.], [-27., 49., 0.], 25.),
            "air_lodge" => ([-29., 72., 19.], [-23., 79., 12.], [-22., 94., 1.8], 30.),
            "air_valley" => ([160., -190., 85.], [133., -166., 76.], [0., 0., 2.], 36.),
            "air_river" => ([-15., -123., 36.], [8., -96., 29.], [0., -8., 1.], 33.),
            "air_court" => ([108., 40., 38.], [96., 20., 31.], [18., 4., 3.], 34.),
            "air_meadow" => (
                [-12., -55.12, 22.816],
                [-12., -15.64, 8.452],
                [-12., -10., 6.4],
                36.,
            ),
            "air_roof" => ([47., -51., 37.], [26., -48., 31.], [5., -6., 6.], 30.),
            "air_falls" => ([-19., 95., 45.], [5., 76., 36.], [0., 5., 1.], 30.),
            "air_west" => ([-102., -55., 44.], [-92., -33., 36.], [-8., -7., 3.], 36.),
            "air_ridge" => ([-120., 158., 75.], [-144., 136., 82.], [0., 0., 3.], 43.),
            "air_plan" => ([0., -13., 196.], [0., -1., 179.], [0., 0., 0.], 30.),
            _ => return None,
        };
        let eye = Vec3::from_array(start).lerp(end.into(), u);
        let dir = (Vec3::from_array(focus) - eye).normalize();
        let (yaw, pitch) = if name == "air_plan" {
            (std::f32::consts::FRAC_PI_2, -1.569)
        } else {
            (dir.y.atan2(dir.x), dir.z.asin())
        };
        Some(Self {
            eye,
            yaw,
            pitch,
            lens,
        })
    }

    pub fn from_shot(scene: &Value, name: &str) -> Self {
        if let Some(camera) = Self::aerial(name, 0.) {
            return camera;
        }
        let probe;
        let pose = match name {
            "sauna_deck" => {
                probe = serde_json::json!([[-8., 90., 3.6], [-21., 96., 1.], 33]);
                &probe
            }
            "sauna_start" => {
                probe = serde_json::json!([[-34.4, 15., 1.59], [-33.7, 5., 1.], 27]);
                &probe
            }
            "sauna_walk" => {
                probe = serde_json::json!([[-34.2, 15., 1.55], [-33.6, 24., 0.24], 29]);
                &probe
            }
            "sauna_bend" => {
                probe = serde_json::json!([[-29.5, 57., 1.25], [-28., 67., -0.25], 31]);
                &probe
            }
            "sauna_door" => {
                probe = serde_json::json!([[-26., 82., 1.63], [-23., 94., 1.4], 30]);
                &probe
            }
            "pine_bark" | "pine_walk" => {
                probe = serde_json::json!([[-8.075, 38.97, 1.76], [-8.41, 39.315, 1.75], 45]);
                &probe
            }
            "stone_bank" => {
                probe = serde_json::json!([[-2.8, -25., -5.95], [-6.12, -21., -5.68], 31]);
                &probe
            }
            "rim_leaf" | "rim_branch" | "rim_walk" => {
                let from = if name != "rim_branch" {
                    [-7.16, 36.94, 1.09]
                } else {
                    [-6.35, 35.62, 1.4]
                };
                probe = serde_json::json!([from, [-7.53, 37.49, 0.87], 48]);
                &probe
            }
            "island_edge" => {
                probe = serde_json::json!([[66.92, 10.68, 1.28], [64.66, 11.97, 0.53], 31]);
                &probe
            }
            "woodland" => {
                probe = serde_json::json!([[128.5, 26.4, 4.34], [126.4, 32.7, 2.88], 30]);
                &probe
            }
            "woodland_close" => {
                probe = serde_json::json!([[128.5, 28.4, 3.38], [128., 29.2, 2.79], 34]);
                &probe
            }
            "forest_floor" => {
                probe = serde_json::json!([[-6.3, 36.4, 1.62], [-8.42, 39., 0.16], 30]);
                &probe
            }
            "forest_duff" => {
                probe = serde_json::json!([[-7.54, 38.42, 0.7], [-8.17, 38.99, 0.04], 34]);
                &probe
            }
            "forest_slope" => {
                probe = serde_json::json!([[131.2, 12.8, 3.18], [128.5, 21., 2.3], 34]);
                &probe
            }
            "forest_margin" => {
                probe = serde_json::json!([[125.5, 17.83, 2.12], [125.7, 19.67, 1.44], 32]);
                &probe
            }
            "walk_bed" => {
                probe = serde_json::json!([[48.9, 12.81, 1.22], [47.3, 14.42, 0.31], 31]);
                &probe
            }
            "approach" => {
                probe = serde_json::json!([[143., 8.55, 3.27], [109., 9.65, 1.26], 25]);
                &probe
            }
            "drive_bend" => {
                probe = serde_json::json!([[121., 16.25, 2.67], [100., 10.5, 1.23], 26]);
                &probe
            }
            "drive_return" => {
                probe = serde_json::json!([[88., 13.4, 2.01], [125., 15.15, 2.09], 26]);
                &probe
            }
            "verge" => {
                probe = serde_json::json!([[131., 8.8, 2.94], [118., 11.2, 1.86], 25]);
                &probe
            }
            "parking_fork" => {
                probe = serde_json::json!([[143, 8.3, 2.88], [113, 8, 1.4], 28]);
                &probe
            }
            "parking_ramp" => {
                probe = serde_json::json!([[104, 3.58, 0.05], [78, -1, -2.32], 27]);
                &probe
            }
            "parking_portal" => {
                probe = serde_json::json!([[88, 1, -1.76], [75, -1, -2.9], 22]);
                &probe
            }
            "parking_tunnel" => {
                probe = serde_json::json!([[75, -1, -3.12], [54, -2, -4.12], 21]);
                &probe
            }
            "parking_hall" => {
                probe = serde_json::json!([[58, -3.7, -4.51], [39, 4, -4.22], 20]);
                &probe
            }
            "parking_aisle" => {
                probe = serde_json::json!([[54, 7.7, -4.45], [31, 7.8, -4.4], 22]);
                &probe
            }
            "parking_lift" => {
                probe = serde_json::json!([[34, -3.7, -4.4], [26.8, 0.1, -4.5], 20]);
                &probe
            }
            "forecourt" => {
                probe = serde_json::json!([[40, 14, 1.58], [31.2, 10, 1.63], 25]);
                &probe
            }
            "driveway" => {
                probe = serde_json::json!([[104., 13., 2.27], [60., 12., 2.4], 30]);
                &probe
            }
            "arrival_loop" => {
                probe = serde_json::json!([[71., 9.2, 1.68], [30., 9., 2.7], 24]);
                &probe
            }
            "entry_walk" => {
                probe = serde_json::json!([[52.8, 13.8, 1.69], [30., 11.3, 2.45], 25]);
                &probe
            }
            "entry_door" => {
                probe = serde_json::json!([[39.5, 8., 1.74], [30., 11.25, 2.05], 22]);
                &probe
            }
            "rim_pines" => {
                probe = serde_json::json!([[0.3, 30.5, 1.7], [-9.3, 42., 6.5], 26]);
                &probe
            }
            "forest_edge" => {
                probe = serde_json::json!([[-5.7, 36.3, 1.35], [-8.47, 39.28, 2.35], 32]);
                &probe
            }
            "river_shallows" => {
                probe = serde_json::json!([[2., -74.6, -9.76], [2.9, -72.4, -11.1], 35]);
                &probe
            }
            "rock_joint" => {
                probe = serde_json::json!([[0.8, 30.1, -4.65], [3.85, 32.5, -4.45], 29]);
                &probe
            }
            "river_break" => {
                probe = serde_json::json!([[1.85, -68.45, -9.36], [3.6, -66.68, -9.92], 35]);
                &probe
            }
            "river_skimming" => {
                probe = serde_json::json!([[-1.65, 21.3, -8.19], [-2.65, 33.2, -7.3], 32]);
                &probe
            }
            "river_rocks" => {
                probe = serde_json::json!([[2., -61., -6.1], [2., -67., -10.], 27]);
                &probe
            }
            "river_bend" => {
                probe = serde_json::json!([[1., 16., -6.4], [5.3, 21., -8.7], 30]);
                &probe
            }
            "river_spur" => {
                probe = serde_json::json!([[2.5, -69.4, -7.2], [4.3, -65.7, -9.7], 30]);
                &probe
            }
            "river_eddy" => {
                probe = serde_json::json!([[6.6, 1.2, -6.65], [8.4, 5.4, -8.9], 30]);
                &probe
            }
            "river_wall" => {
                probe = serde_json::json!([[2., 13.1, -6.7], [6.3, 9.8, -8.7], 32]);
                &probe
            }
            "falls_low" | "falls_bank" => {
                let z = if name == "falls_low" { -7.14 } else { -3.0 };
                probe = serde_json::json!([[1.95, 17.2, z], [-2.85, 35., -5.07], 27]);
                &probe
            }
            "plunge_pool" => {
                probe = serde_json::json!([[-0.1, 24.7, -1.55], [-2.7, 33.7, -7.06], 24]);
                &probe
            }
            "bank_edge" => {
                probe = serde_json::json!([[-6.1, 41.8, 1.42], [-8.9, 44.1, 0.03], 34]);
                &probe
            }
            "bank_top" => {
                probe = serde_json::json!([[-7.4, 34.6, 1.63], [-8.85, 31., -0.15], 30]);
                &probe
            }
            "bank_east" => {
                probe = serde_json::json!([[-2.4, 42., 1.82], [1.2, 46., 0.25], 32]);
                &probe
            }
            "bank_look" => {
                probe = serde_json::json!([[-3.2, 34.1, 4.2], [-8.8, 39., -0.35], 30]);
                &probe
            }
            "river_inlet" => {
                probe = serde_json::json!([[-3.9, 39.1, -0.63], [-5.4, 46., -2.1], 28]);
                &probe
            }
            "river_sill" => {
                probe = serde_json::json!([[-4.7, 43.8, -0.48], [-3.1, 38.45, -2.14], 29]);
                &probe
            }
            "falls_crest" => {
                probe = serde_json::json!([[0.18, 34.4, -0.86], [-3.55, 37.7, -2.72], 30]);
                &probe
            }
            "falls_side" => {
                probe = serde_json::json!([[1.4, 30.0, -5.1], [-3.3, 36.0, -5.5], 21]);
                &probe
            }
            _ => &scene["cameras"][name],
        };
        assert!(pose.is_array(), "Unknown perspective camera {name}");
        Self::from_pose(pose)
    }
    pub fn from_pose(pose: &Value) -> Self {
        let eye = point(&pose[0]);
        let dir = (point(&pose[1]) - eye).normalize();
        Self {
            eye,
            yaw: dir.y.atan2(dir.x),
            pitch: dir.z.asin().clamp(-1.569, 1.569),
            lens: pose[2].as_f64().unwrap() as f32,
        }
    }
    pub fn forward(&self) -> Vec3 {
        let (s, c) = self.pitch.sin_cos();
        Vec3::new(self.yaw.cos() * c, self.yaw.sin() * c, s)
    }
    pub fn matrix(&self, aspect: f32) -> Mat4 {
        let fov = 2. * (18. / (self.lens * aspect.max(1.))).atan();
        Mat4::perspective_infinite_reverse_rh(fov, aspect, 0.035)
            * Mat4::look_to_rh(self.eye, self.forward(), Vec3::Z)
    }
}

// The model's x axis is rotated relative to true east, including UTM convergence.
// All geometry is relative to the F1 benchmark, never absolute f32 ECEF.
pub fn sunlight(scene: &Value, minute: u32) -> Vec3 {
    let lat = scene["lat"].as_f64().unwrap().to_radians();
    let lon = scene["lon"].as_f64().unwrap().to_radians();
    let height = scene["masl"].as_f64().unwrap();
    let undulation = stw_planet_shape::geoid::global_grid()
        .map(|g| g.n_bicubic(lat.to_degrees(), lon.to_degrees()))
        .unwrap_or_else(|| {
            eprintln!("EGM2008 missing, using the site datum without geoid correction");
            0.
        });
    let anchor = geodetic_to_ecef(lat, lon, height + undulation);
    let basis = enu_basis(normal_from_geodetic(lat, lon))
        * DMat3::from_rotation_z(scene["angle"].as_f64().unwrap().to_radians());
    let t = Tt::from_utc(2026, 6, 21, minute / 60, minute % 60, 0.);
    let sky = SkyState::compute(t, EarthOrientation::assume_ut1_eq_utc(t)).unwrap();
    (basis.transpose() * (sky.sun.pos_ecef - anchor).normalize()).as_vec3()
}

fn placements(values: &Value) -> impl Iterator<Item = Mat4> + '_ {
    values.as_array().unwrap().iter().map(|m| {
        Mat4::from_cols_array(&std::array::from_fn(|i| m[i].as_f64().unwrap() as f32)).transpose()
    })
}

fn instance(m: Mat4, mid: Vec3, half: Vec3) -> (Mat4, Vec3, Vec3) {
    let extent = m.x_axis.truncate().abs() * half.x
        + m.y_axis.truncate().abs() * half.y
        + m.z_axis.truncate().abs() * half.z;
    (m, m.transform_point3(mid), extent + Vec3::splat(0.16))
}

// Highest solid surface in each 5 cm column of a waterfall domain.
const BED: usize = 240 * 140;
fn rasterize(bed: &mut [f32], points: [Vec3; 3]) {
    raster_grid(bed, 240, points.map(|p| p * Vec3::new(20., 20., 1.)));
}

fn raster_grid(bed: &mut [f32], width: usize, [a, b, c]: [Vec3; 3]) {
    let height = bed.len() / width;
    let lo = a.min(b).min(c);
    let hi = a.max(b).max(c);
    if hi.x < 0. || hi.y < 0. || lo.x >= width as f32 || lo.y >= height as f32 {
        return;
    }
    let u = b - a;
    let v = c - a;
    let det = u.truncate().perp_dot(v.truncate());
    if det.abs() < 1e-7 {
        return;
    }
    for y in lo.y as usize..(hi.y.ceil() as usize).min(height) {
        for x in lo.x as usize..(hi.x.ceil() as usize).min(width) {
            let d = glam::Vec2::new(x as f32 + 0.5, y as f32 + 0.5) - a.truncate();
            let s = d.perp_dot(v.truncate()) / det;
            let t = u.truncate().perp_dot(d) / det;
            if s >= -1e-5 && t >= -1e-5 && s + t <= 1.00001 {
                let h = &mut bed[x + width * y];
                *h = h.max(a.z + s * u.z + t * v.z);
            }
        }
    }
}

// Sample the rendered water mesh first, then the transformed terrain,
// jointed banks and loose blocks. Missing water includes the window wall
// cutout. Keep the channel fixed in world space when the camera moves.
fn river_mask(verts: &[u8], indices: &[u8], batches: &[Batch], origin: Vec3) -> Vec<u32> {
    let mut surface = vec![f32::NEG_INFINITY; WIDTH * HEIGHT];
    let mut bed = surface.clone();
    for b in batches
        .iter()
        .filter(|b| b.landscape && matches!(b.kind, 4 | 6 | 12))
    {
        let dst = if b.kind == 4 { &mut surface } else { &mut bed };
        for &(m, mid, half) in b.instances.borrow().iter() {
            let lo = mid - half;
            let hi = mid + half;
            if lo.x > 13. || hi.x < -11. || lo.y > 60. || hi.y < -92. {
                continue;
            }
            let faces = &indices[b.indices.start as usize * 4..b.indices.end as usize * 4];
            for tri in faces.chunks_exact(12) {
                let ids: [u32; 3] = bytemuck::pod_read_unaligned(tri);
                let points = ids.map(|id| {
                    let i = (b.base as usize + id as usize) * 48;
                    let p: [f32; 3] = bytemuck::pod_read_unaligned(&verts[i..i + 12]);
                    let p = m.transform_point3(Vec3::from_array(p));
                    Vec3::new((p.x + 11.) * 8., (p.y + 92.) * 8., p.z)
                });
                raster_grid(dst, WIDTH, points);
            }
        }
    }
    // The window cutout leaves a strip of water without a terrain
    // triangle. Extend the adjacent bed west instead of treating a
    // missing hit as a 20.47 m trench.
    for row in bed.chunks_exact_mut(WIDTH) {
        for x in (0..WIDTH - 1).rev() {
            if !row[x].is_finite() {
                row[x] = row[x + 1];
            }
        }
    }
    surface
        .iter()
        .zip(bed)
        .enumerate()
        .map(|(i, (&water, solid))| {
            // 0 is land, 1 is open water. Higher values also index the
            // upper pool at the same world position and resolution.
            // Preserve the lower reach's open boundary at y = 36.
            // The particle domain spans the drop to the inlet at y = 38.5.
            if (1024..1044).contains(&(i / WIDTH))
                || !solid.is_finite()
                || i % WIDTH == 0
                || i % WIDTH == WIDTH - 1
                || !water.is_finite()
                || water <= solid
            {
                return 0;
            }
            let x = (i % WIDTH) as i32 - ((origin.x - 2. + 11.) * 8.).round() as i32;
            let y = (i / WIDTH) as i32 - ((origin.y - 10. + 92.) * 8.).round() as i32;
            let link = if (0..128).contains(&x) && (0..128).contains(&y) {
                (2 + x + 128 * y) as u32
            } else {
                1
            };
            // Bits 0..15 hold the pool link and 16..20 are reserved for
            // upstream fetch. Store water clearance in centimetres above.
            let cm = ((water - solid) * 100.).round().clamp(1., 2047.) as u32;
            link | (cm << 21)
        })
        .collect()
}

#[test]
fn outcrops_intercept_the_left_sheet_but_clear_the_central_channel() {
    let mut bed = vec![0.; BED];
    crate::strata::banks(Vec3::ZERO, |face, _, _| {
        for tri in face[1..].windows(2) {
            rasterize(&mut bed, [face[0], tri[0], tri[1]]);
        }
    });
    assert!(
        bed.chunks_exact(240)
            .all(|row| row[110..130].iter().all(|&z| z < 0.5))
    );
    assert!(
        bed.chunks_exact(240)
            .take(100)
            .any(|row| row[60..90].iter().any(|&z| z > 3.))
    );
}

#[test]
fn sloping_rock_occludes_only_its_footprint() {
    let mut bed = vec![0.; BED];
    for z in [2., 1.] {
        rasterize(
            &mut bed,
            [Vec3::Z * z, Vec3::new(1., 0., z + 1.), Vec3::new(0., 1., z)],
        );
    }
    assert!((bed[10] - 2.525).abs() < 1e-5);
    assert_eq!(bed[240 * 15 + 15], 0.);
}

// site.crown writes a block of quads for each part of a whorl,
// always in limb order. Move the entire branch, wood and needles together.
// Keep the terminal leader and the root position of the tree unchanged.
fn shape_crown(verts: &mut [u8], indices: &[u8], height: f32, pine: bool) {
    let limbs = match indices.len() / 24 {
        n if n == 62 * 6 + 2 => 62,
        n if n == 115 * 22 + 2 => 115,
        n if n == 97 * 148 + 2 => 97,
        _ => return,
    };
    let mut seen = vec![false; verts.len() / 48];
    for (i, quad) in indices[..indices.len() - 48].chunks_exact(24).enumerate() {
        let j = i % limbs;
        let t = j as f32 / limbs as f32;
        let key = (j as u32).wrapping_mul(0x9e3779b9) ^ height.to_bits().rotate_left(13);
        let variation = ((key ^ (key >> 15)).wrapping_mul(0x85ebca6b) >> 24) as f32 / 255.;
        let lower = (1. - t).powi(2);
        let (descent, span, sag) = if pine {
            (
                // Separate the lower whorls without pruning them back to
                // the trunk. Keep a mix of short and long lateral limbs.
                height * lower * (0.095 + 0.18 * variation),
                0.69 + 0.34 * variation - 0.08 * lower,
                0.23 * lower,
            )
        } else {
            (
                height * (0.5 - variation) * 0.033,
                0.95 + 0.47 * variation,
                0.071 * (1. - t),
            )
        };
        let ids: [u32; 6] = bytemuck::pod_read_unaligned(quad);
        for id in ids {
            let id = id as usize;
            if seen[id] {
                continue;
            }
            seen[id] = true;
            let v = &mut verts[48 * id..][..12];
            let [x, y, z]: [f32; 3] = bytemuck::pod_read_unaligned(v);
            let new_z = z - descent - sag * x.hypot(y);
            v.copy_from_slice(bytemuck::bytes_of(&[x * span, y * span, new_z]));
        }
    }
}

#[test]
fn canopy_parts_follow_their_limb_and_leave_the_leader_in_place() {
    for (limbs, parts) in [(62, 6), (115, 22), (97, 148)] {
        let mut vertices = [[0_f32; 12]; 3];
        for v in &mut vertices {
            v[..3].copy_from_slice(&[1., 0., 8.]);
        }
        let original = vertices[2];
        let mut indices = vec![[0_u32; 6]; limbs * parts];
        // An independently indexed spray at the same position as the
        // first limb must receive exactly the same transform, once.
        indices[limbs] = [1; 6];
        indices.extend([[2; 6]; 2]);
        shape_crown(
            bytemuck::cast_slice_mut(&mut vertices),
            bytemuck::cast_slice(&indices),
            13.,
            true,
        );
        assert_eq!(vertices[0], vertices[1]);
        assert!(vertices[0][0] < 1.);
        assert_eq!(vertices[2], original);
    }
}

fn refine_stem(
    verts: &mut Vec<u8>,
    indices: &mut Vec<u8>,
    base: usize,
    start: usize,
    reflection: bool,
) -> Option<(Vec3, Vec3)> {
    let first: [f32; 12] = bytemuck::pod_read_unaligned(&verts[base..base + 48]);
    let radius = first[0];
    let mut skip = 0;
    let mut height = 0f32;
    for face in indices[start..].chunks_exact(24) {
        let ids: [u32; 6] = bytemuck::pod_read_unaligned(face);
        let z = ids.map(|id| {
            let pos = base + id as usize * 48 + 8;
            f32::from_le_bytes(verts[pos..pos + 4].try_into().unwrap())
        });
        if z[0] >= 0. || z[1] >= 0. || z[2] <= 0. {
            break;
        }
        height = z[2];
        skip += 24;
    }
    if skip == 0 || height < 4. {
        return None;
    }
    indices.drain(start..start + skip);
    let pine = first[6] > 0.12;
    shape_crown(&mut verts[base..], &indices[start..], height, pine);
    let mut ring = |center: Vec3, x: Vec3, y: Vec3, r: f32, sides: u32, connect: bool| {
        let root = ((verts.len() - base) / 48) as u32;
        for j in 0..sides {
            let a = std::f32::consts::TAU * j as f32 / sides as f32;
            let n = x * a.cos() + y * a.sin();
            let bark =
                1. + 0.047 * (a * 5. + center.z).sin() + 0.029 * (a * 3. - center.z * 3.).cos();
            let p = center + n * r * bark;
            let mut v = first;
            v[..3].copy_from_slice(&p.to_array());
            v[3..6].copy_from_slice(&n.to_array());
            verts.extend_from_slice(bytemuck::bytes_of(&v));
            if connect {
                let a = root + j;
                let b = root + (j + 1) % sides;
                indices.extend_from_slice(bytemuck::cast_slice(&[
                    a - sides,
                    b - sides,
                    a,
                    b - sides,
                    b,
                    a,
                ]));
            }
        }
    };
    let steps = if reflection { 6 } else { 16 };
    for j in 0..=steps {
        let t = (j as f32 / steps as f32).powi(2);
        let z = first[2] + t * (height - first[2]);
        let flare = 0.61 * (-z.max(0.) * 2.6).exp();
        ring(
            Vec3::Z * z,
            Vec3::X,
            Vec3::Y,
            radius * (1. - 0.75 * t + flare),
            if reflection { 6 } else { 24 },
            j != 0,
        );
    }
    // Pines often retain a few forked limbs immediately below the
    // live canopy. The low stubs stay short and clear of the trail.
    for j in 0..if reflection { 0 } else { 13 } {
        let k = j as f32;
        let angle = 2.4 * k + height;
        let dir = Vec3::new(angle.cos(), angle.sin(), 0.);
        let side = Vec3::Z.cross(dir);
        let h = height * (0.098 + 0.034 * k + 0.013 * angle.sin());
        let r = radius * (1. - 0.75 * h / height);
        let fork = pine && j >= 6 && j % 3 != 0;
        let span =
            r * (1.36 + 2.7 * (k * 5.1).sin().powi(4)) + if fork { 0.11 * height } else { 0. };
        let root = Vec3::Z * h;
        let bend = root + dir * (span * 0.54) + Vec3::Z * (span * 0.17);
        let tip =
            root + dir * span + Vec3::Z * (0.32 * span * (k * 7.).cos()) + side * (0.12 * span);
        ring(root + dir * r * 0.62, side, Vec3::Z, r * 0.25, 4, false);
        if fork {
            ring(bend, side, Vec3::Z, r * 0.14, 4, true);
        }
        ring(tip, side, Vec3::Z, r * 0.064, 4, true);
        if fork {
            ring(bend, dir, Vec3::Z, r * 0.094, 4, false);
            ring(
                bend + (side * 0.28 + dir * 0.23 - Vec3::Z * 0.12) * span,
                dir,
                Vec3::Z,
                r * 0.018,
                4,
                true,
            );
        }
    }
    // Recompute culling bounds while bending limbs, needles and trunk.
    let mut lo = Vec3::splat(f32::INFINITY);
    let mut hi = Vec3::splat(f32::NEG_INFINITY);
    for v in verts[base..].chunks_exact_mut(48) {
        let mut p: [f32; 3] = bytemuck::pod_read_unaligned(&v[..12]);
        let t = p[2].max(0.) / height;
        // Open uneven gaps between whorls. Apply the same deformation to
        // wood and shoots, tapering to zero at the stem.
        let [x, y, z] = p;
        let reach = (x.hypot(y) - radius * 1.4).max(0.);
        // Store branch distance before adding the permanent trunk lean.
        // Bark derives roughness separately. Shoots use this slot for
        // the needle mask U coordinate and must keep both UVs intact.
        if v[44..48] == 27f32.to_le_bytes() {
            v[36..40].copy_from_slice(&(-reach).to_le_bytes());
        }
        let lobe = (1.7 * x + 0.6 * z).sin() + 0.7 * (2.1 * y - 0.43 * z).sin();

        let spread = 1. + reach.min(1.) * lobe * if pine { 0.13 } else { 0.11 };
        p[0] *= spread;
        p[1] *= spread;
        p[2] += reach
            * (0.12 * (y * 1.7 + x * 0.5 + z * 0.66).sin()
                + if pine {
                    -0.34 * (1. - t)
                } else {
                    -0.21 * (1. - t)
                });
        p[0] += t * height * 0.035 + radius * 0.42 * (t * 9.).sin();
        p[1] += radius * 0.31 * (t * 13.).sin();
        v[..12].copy_from_slice(bytemuck::bytes_of(&p));
        lo = lo.min(Vec3::from_array(p));
        hi = hi.max(Vec3::from_array(p));
    }
    Some((lo, hi))
}

// The cached tussocks have one wide triangle per blade. Give each
// blade a shaded base, a waist and a curling tapered tip.
fn bend_grass(
    verts: &mut Vec<u8>,
    indices: &mut Vec<u8>,
    base: usize,
    start: usize,
) -> (Vec3, Vec3) {
    let old = verts.split_off(base);
    indices.truncate(start);
    let mut lo = Vec3::splat(f32::INFINITY);
    let mut hi = Vec3::splat(f32::NEG_INFINITY);
    for (j, tri) in old.chunks_exact(144).enumerate() {
        let [a, b, c]: [[f32; 12]; 3] = bytemuck::pod_read_unaligned(tri);
        let pos = |v: [f32; 12]| Vec3::new(v[0], v[1], v[2]);
        let foot = (pos(a) + pos(b)) * 0.5;
        let side = (pos(b) - pos(a)) * (0.245 + 0.061 * (j as f32 * 3.8).cos());
        let lean = pos(c) - foot;
        let bend = (j as f32 * 4.31).sin();
        let mid = foot + lean * Vec3::new(0.39, 0.39, 0.63) + side * bend;
        let waist = side * 0.51 + Vec3::Z * (bend * side.length() * 0.54);
        let tip = foot + lean * Vec3::new(1.34, 1.34, 0.79 + 0.22 * bend) + side * 3. * bend;
        let lower = side.cross(mid - foot).normalize();
        let upper = side.cross(tip - mid).normalize();
        let tint = if j % 7 == 0 {
            Vec3::new(1.14, 0.74, 1.1)
        } else {
            Vec3::new(0.77, 0.93, 1.12)
        };
        let mut add = |p: Vec3, n: Vec3, gain: f32, u: f32, t: f32| {
            let mut v = a;
            v[..3].copy_from_slice(&p.to_array());
            v[3..6].copy_from_slice(&n.to_array());
            let color = Vec3::new(a[6], a[7], a[8]) * tint * gain;
            v[6..9].copy_from_slice(&color.to_array());
            v[9] = u;
            v[10] = t;
            verts.extend_from_slice(bytemuck::bytes_of(&v));
            lo = lo.min(p);
            hi = hi.max(p);
        };
        let i = 5 * j as u32;
        let curve = side.normalize() * 0.44;
        let normal = lower.lerp(upper, 0.5);
        add(foot - side, (lower + curve).normalize(), 0.34, -1., 0.);
        add(foot + side, (lower - curve).normalize(), 0.34, 1., 0.);
        add(mid - waist, (normal + curve).normalize(), 0.84, -0.58, 0.61);
        add(mid + waist, (normal - curve).normalize(), 0.84, 0.58, 0.61);
        add(tip, upper, 1.19, 0., 1.);
        indices.extend_from_slice(bytemuck::cast_slice(&[
            i,
            i + 1,
            i + 2,
            i + 2,
            i + 1,
            i + 3,
            i + 2,
            i + 3,
            i + 4,
        ]));
    }
    (lo, hi)
}

// Sample projected area on the actual ground and upper rock shelves.
// The normal tips the fan out over the drop without lifting its roots.
fn bank_grass([a, b, c]: [Vec3; 3], origin: Vec3, grass: &mut Vec<(Mat4, Vec3, Vec3)>) {
    let centre = (a + b + c) / 3.;
    let q = centre - origin;
    if !(7.25..11.).contains(&q.z) || !(-12.0..32.).contains(&q.y) || (q.x - 6.).abs() > 9.5 {
        return;
    }
    let area = (b - a).cross(c - a);
    let n = area.normalize_or_zero();
    if n.z < 0.31 {
        return;
    }
    let mut h =
        a.x.to_bits().wrapping_mul(0x7feb352d) ^ b.y.to_bits().rotate_left(13) ^ c.x.to_bits();
    let mut sample = || {
        h = h.wrapping_mul(1664525).wrapping_add(1013904223);
        (h >> 8) as f32 / 16777216.
    };
    let tilt = glam::Quat::from_rotation_arc(Vec3::Z, n.lerp(Vec3::Z, 0.24).normalize());
    let count = (area.z * 21. + sample()) as usize;
    for _ in 0..count {
        let root = a.lerp(b, sample()).lerp(c, 1. - sample().sqrt());
        if root.z < origin.z + 6.95 {
            continue;
        }
        let patch = 0.5
            + 0.26 * (root.x * 2.7 + root.y * 1.5).sin()
            + 0.24 * (root.y * 3.4 - root.x * 1.2).cos();
        if sample() > 0.22 + 0.95 * patch {
            continue;
        }
        let size = (0.56 + 0.73 * patch) * (0.46 + 0.82 * sample());
        let rot = tilt * glam::Quat::from_rotation_z(sample() * std::f32::consts::TAU);
        let m = Mat4::from_scale_rotation_translation(
            Vec3::new(size, size, size * (0.54 + 0.68 * sample())),
            rot,
            root - n * 0.012,
        );
        grass.push(instance(m, Vec3::Z * 0.16, Vec3::new(0.4, 0.4, 0.18)));
    }
}

// The exporter masks out a metre of understory around steep terrain.
// Continue the understory through the full woodland strip just
// behind the mixed triangles so there is no bare ring at the edge.
// Anchor roots on the indexed ground, including the extra grid lines
// inserted by the building cuts. Bare breaks separate the colonies.
fn bank_margin(
    ground: &[u8],
    faces: &[u8],
    origin: Vec3,
    plants: &mut Vec<(Mat4, Vec3, Vec3)>,
    grass: &mut Vec<(Mat4, Vec3, Vec3)>,
) {
    let centre = origin + Vec3::new(6., 5., 0.);
    for (i, face) in faces.chunks_exact(12).enumerate() {
        let ids: [u32; 3] = bytemuck::pod_read_unaligned(face);
        let [a, b, c] = ids.map(|id| {
            let j = id as usize * 48;
            let v: [f32; 12] = bytemuck::pod_read_unaligned(&ground[j..j + 48]);
            Vec4::new(v[0], v[1], v[2], v[10])
        });
        let mid = (a + b + c) / 3.;
        let local = mid.truncate() - centre;
        if mid.w < 0.99 && (mid.w > 0. || (a.z - b.z).abs().max((c.z - b.z).abs()) > 0.1) {
            bank_grass([a.truncate(), b.truncate(), c.truncate()], origin, grass);
        }
        if local.x.abs() > 15.
            || local.y.abs() > 18.
            || local.z < 4.
            || mid.w < 0.08
            || (mid.w >= 0.98 && local.x.abs() > 8.5)
        {
            continue;
        }
        let normal = (b - a).truncate().cross((c - a).truncate());
        if normal.z < 0.2 || normal.z < 0.48 * normal.length() {
            continue;
        }
        let n = normal.normalize();
        let tilt = glam::Quat::from_rotation_arc(Vec3::Z, n.lerp(Vec3::Z, 0.28).normalize());
        let mut h = (i as u32).wrapping_mul(0x9e3779b9);
        let count = h >> 29;
        for _ in 0..count {
            h = h.wrapping_mul(1664525).wrapping_add(1013904223);
            let u = ((h >> 8) & 255) as f32 / 256.;
            let v = ((h >> 16) & 255) as f32 / 256.;
            let root = a.lerp(b, u).lerp(c, 1. - v.sqrt());
            let size = (0.78 + 1.12 * root.w) * (0.31 + (h & 255) as f32 * 0.0032);
            let rot = tilt * glam::Quat::from_rotation_z((h >> 24) as f32 * 0.02454);
            let m = Mat4::from_scale_rotation_translation(
                Vec3::splat(size),
                rot,
                root.truncate() - 0.008 * n,
            );
            plants.push(instance(m, Vec3::ZERO, Vec3::splat(0.16)));
        }
    }
}

fn shelf_plants(wall: &[u8], water_level: f32, plants: &mut Vec<(Mat4, Vec3, Vec3)>) {
    // Root small colonies at actual shelf vertices carrying
    // site.py's moss tint, above the high-water line.
    for v in wall.chunks_exact(48) {
        let [x, y, z, nx, ny, nz, r, g, ..]: [f32; 12] = bytemuck::pod_read_unaligned(v);
        if nz < 0.39 || g <= r || z < water_level + 0.23 {
            continue;
        }
        let key = x.to_bits() ^ y.to_bits().rotate_left(11) ^ z.to_bits().rotate_left(19);
        let h = key.wrapping_mul(0x9e3779b9);
        if h >> 30 != 0 {
            continue;
        }
        let n = Vec3::new(nx, ny, nz).normalize();
        let axis = n.lerp(Vec3::Z, 0.38).normalize();
        let rot = glam::Quat::from_rotation_arc(Vec3::Z, axis)
            * glam::Quat::from_rotation_z((h & 255) as f32 * 0.02454);
        let size = 0.48 + ((h >> 8) & 255) as f32 * 0.0038;
        let p = Vec3::new(x, y, z) - 0.009 * n;
        let m = Mat4::from_scale_rotation_translation(Vec3::splat(size), rot, p);
        plants.push(instance(m, Vec3::ZERO, Vec3::splat(0.16)));
    }
}

fn lip_mesh(verts: &mut Vec<u8>, indices: &mut Vec<u8>, origin: Vec3, level: f32) {
    for row in 0..=32 {
        for col in 0..=144 {
            let x = origin.x + col as f32 / 12.;
            let y = origin.y + 6.5 - row as f32 / 16.;
            let v = [x, y, level, 0., 0., 1., 0.019, 0.122, 0.109, 0., 0., 28.];
            verts.extend_from_slice(bytemuck::bytes_of(&v));
            if row < 32 && col < 144 {
                let a: u32 = 145 * row + col;
                indices.extend_from_slice(bytemuck::cast_slice(&[
                    a,
                    a + 145,
                    a + 1,
                    a + 1,
                    a + 145,
                    a + 146,
                ]));
            }
        }
    }
}

#[test]
fn lip_covers_the_inlet_row_in_both_domains() {
    for (origin, level) in [
        (Vec3::new(-8.75, 32., -8.77), -2.27),
        (Vec3::new(4., -156., -21.6), -13.6),
    ] {
        let mut vertices = Vec::new();
        let mut indices = Vec::new();
        lip_mesh(&mut vertices, &mut indices, origin, level);
        let n = vertices.len() / 48;
        assert_eq!(n, 145 * 33);
        assert_eq!(indices.len(), 144 * 32 * 6 * 4);
        for (i, v) in vertices.chunks_exact(48).take(145).enumerate() {
            let [x, y, z]: [f32; 3] = bytemuck::pod_read_unaligned(&v[..12]);
            assert_eq!(x, origin.x + i as f32 / 12.);
            assert_eq!(y, origin.y + 6.5);
            assert_eq!(z, level);
        }
        assert!(
            indices
                .chunks_exact(4)
                .all(|bytes| u32::from_le_bytes(bytes.try_into().unwrap()) < n as u32)
        );
    }
}

// Loose rock prototypes from site.granite have unshared triangle corners.
// Midpoints on either side of a joint must move by exactly the same amount.
fn spall_blocks(
    verts: &mut Vec<u8>,
    indices: &mut Vec<u8>,
    base: usize,
    start: usize,
) -> (Vec3, Vec3) {
    let midpoint =
        |a: [f32; 12], b: [f32; 12]| -> [f32; 12] { std::array::from_fn(|i| (a[i] + b[i]) * 0.5) };
    {
        let old = verts.split_off(base);
        for face in old.chunks_exact(144) {
            let [a, b, c]: [[f32; 12]; 3] = bytemuck::pod_read_unaligned(face);
            let ab = midpoint(a, b);
            let bc = midpoint(b, c);
            let ac = midpoint(a, c);
            verts.extend_from_slice(bytemuck::cast_slice(&[
                a, ab, ac, ab, b, bc, ac, bc, c, ab, bc, ac,
            ]));
        }
    }
    let mut lo = Vec3::splat(f32::INFINITY);
    let mut hi = Vec3::splat(f32::NEG_INFINITY);
    for v in verts[base..].chunks_exact_mut(48) {
        let [x, y, z]: [f32; 3] = bytemuck::pod_read_unaligned(&v[..12]);
        let q = Vec3::new(x, y, z);
        // Intersect oblique joint sets instead of inflating the
        // midpoints. Opposing cuts leave broad, sloping fracture faces.
        let mut p = q;
        for (axis, limit) in [
            (Vec3::new(1., 0.28, -0.13), 0.72),
            (Vec3::new(-0.24, 1., 0.21), 0.74),
            (Vec3::new(0.12, -0.23, 1.), 0.8),
            (Vec3::new(0.68, 0.44, 0.64), 0.85),
        ] {
            let cut = axis.normalize();
            let d = p.dot(cut);
            p -= cut * (d - d.clamp(-limit, limit)) * 0.97;
        }
        v[..12].copy_from_slice(bytemuck::bytes_of(&p.to_array()));
        lo = lo.min(p);
        hi = hi.max(p);
    }
    chip_edges(verts, indices, base, start);
    (lo, hi)
}

// Loose blocks have unshared triangle corners. Match both sides by
// position so new spalls meet along the same line, even in shadow.
fn chip_edges(verts: &mut Vec<u8>, indices: &mut Vec<u8>, base: usize, start: usize) {
    let old = verts.split_off(base);
    indices.truncate(start);
    let mut edges = std::collections::BTreeMap::<_, (usize, usize, Vec3)>::new();
    let mut joins = vec![[None; 3]; old.len() / 144];
    for (face, raw) in old.chunks_exact(144).enumerate() {
        let tri: [[f32; 12]; 3] = bytemuck::pod_read_unaligned(raw);
        let p = tri.map(|v| Vec3::new(v[0], v[1], v[2]));
        let n = (p[1] - p[0]).cross(p[2] - p[0]).normalize_or_zero();
        if n == Vec3::ZERO {
            continue;
        }
        for j in 0..3 {
            let a = p[j];
            let b = p[(j + 1) % 3];
            let key = |v: Vec3| v.to_array().map(f32::to_bits);
            if let Some((other, k, normal)) = edges.remove(&(key(b), key(a))) {
                let cos = n.dot(normal);
                let length = a.distance(b);
                if cos < 0.77 && n.cross(normal).dot(b - a) > 0. && length > 0.31 {
                    let angle = (cos.clamp(-1., 1.).acos() * 20.).round() as u32;
                    let seed =
                        key(a)[0].wrapping_mul(0x7feb352d) ^ key(b)[2].wrapping_mul(0x846ca68b);
                    let r = |shift: u32| ((seed >> shift) & 255) as f32 / 255.;
                    let inward = (n + normal).normalize_or_zero();
                    let loss = length.min(0.58) * (0.014 + 0.055 * r(0)) * (1. - cos).sqrt();
                    let l = a.lerp(b, 0.12 + 0.32 * r(8)) - inward * loss;
                    let h = a.lerp(b, 0.62 + 0.29 * r(16)) - inward * loss * (0.22 + 0.95 * r(24));
                    joins[face][j] = Some((l, h, angle));
                    joins[other][k] = Some((h, l, angle));
                }
            } else {
                edges.insert((key(a), key(b)), (face, j, n));
            }
        }
    }
    for (raw, join) in old.chunks_exact(144).zip(joins) {
        let tri: [[f32; 12]; 3] = bytemuck::pod_read_unaligned(raw);
        let p = tri.map(|v| Vec3::new(v[0], v[1], v[2]));
        // Preserve the parent fracture plane across the fan. The shader
        // adds a small component of each new facet's geometric normal.
        let parent = (p[1] - p[0]).cross(p[2] - p[0]).normalize_or_zero();
        let mut emit = |points: [Vec3; 3], angle: u32| {
            let [a, b, c] = points;
            let n = (b - a).cross(c - a).normalize_or_zero();
            if n == Vec3::ZERO {
                return;
            }
            for (j, pos) in points.into_iter().enumerate() {
                let mut v = tri[0];
                v[..3].copy_from_slice(&pos.to_array());
                v[3..6].copy_from_slice(&parent.to_array());
                v[9] = -((angle + 1) as f32);
                v[10] = if j == 0 { 1. } else { 0. };
                let index = ((verts.len() - base) / 48) as u32;
                indices.extend_from_slice(&index.to_le_bytes());
                verts.extend_from_slice(bytemuck::bytes_of(&v));
            }
        };
        if join.iter().all(Option::is_none) {
            emit(p, 0);
            continue;
        }
        if join.iter().flatten().count() == 1 {
            let j = join.iter().position(Option::is_some).unwrap();
            let (l, h, angle) = join[j].unwrap();
            let other = p[(j + 2) % 3];
            emit([other, p[j], l], angle);
            emit([other, l, h], angle);
            emit([other, h, p[(j + 1) % 3]], angle);
            continue;
        }
        let center = (p[0] + p[1] + p[2]) / 3.;
        for j in 0..3 {
            let a = p[j];
            let b = p[(j + 1) % 3];
            if let Some((l, h, angle)) = join[j] {
                emit([center, a, l], angle);
                emit([center, l, h], angle);
                emit([center, h, b], angle);
            } else {
                emit([center, a, b], 0);
            }
        }
    }
}

// site.py writes two triangles per one-metre river cell. Refine each
// axis independently so adjacent patches share the same edge samples,
// including the seam between cache batches. Preserve the window cutout.
fn refine_river(verts: &mut Vec<u8>, indices: &mut Vec<u8>, base: usize, start: usize) {
    let cells = indices.split_off(start);
    let mut samples = std::collections::BTreeMap::new();
    for raw in cells.chunks_exact(24) {
        let [a, b, c, _, _, d]: [u32; 6] = bytemuck::pod_read_unaligned(raw);
        let [sw, se, nw, ne]: [[f32; 12]; 4] = [a, b, c, d].map(|id| {
            let offset = base + 48 * id as usize;
            bytemuck::pod_read_unaligned(&verts[offset..offset + 48])
        });
        let nx = if (-12.0..13.).contains(&sw[0]) { 4 } else { 1 };
        let ny = if (-79.0..-58.).contains(&sw[1]) || (19.0..60.).contains(&sw[1]) {
            8
        } else if (-93.0..19.).contains(&sw[1]) {
            2
        } else {
            1
        };
        if nx == 1 && ny == 1 {
            indices.extend_from_slice(raw);
            continue;
        }
        let mut row = [0u32; 5];
        for j in 0..=ny {
            let mut left = 0;
            for i in 0..=nx {
                let corner = match (i == nx, j == ny) {
                    (false, false) => a,
                    (true, false) => b,
                    (false, true) => c,
                    (true, true) => d,
                };
                let key = (corner, i % nx, j % ny);
                let id = if key.1 == 0 && key.2 == 0 {
                    corner
                } else {
                    *samples.entry(key).or_insert_with(|| {
                        let u = i as f32 / nx as f32;
                        let v = j as f32 / ny as f32;
                        let value: [f32; 12] = std::array::from_fn(|k| {
                            let lo = sw[k] * (1. - u) + se[k] * u;
                            let hi = nw[k] * (1. - u) + ne[k] * u;
                            lo * (1. - v) + hi * v
                        });
                        let index = ((verts.len() - base) / 48) as u32;
                        verts.extend_from_slice(bytemuck::bytes_of(&value));
                        index
                    })
                };
                if i > 0 && j > 0 {
                    let (l, r, t) = (left, row[i], row[i - 1]);
                    indices.extend_from_slice(bytemuck::cast_slice(&[l, r, t, t, r, id]));
                }
                left = row[i];
                row[i] = id;
            }
        }
    }
}

pub struct Batch {
    pub indices: std::ops::Range<u32>,
    pub base: i32,
    pub kind: u32,
    pub equipment: bool,
    pub platform: bool,
    pub landscape: bool,
    pub instances: std::cell::RefCell<Vec<(Mat4, Vec3, Vec3)>>,
    pub stand: Option<(Vec3, Vec3)>,
    layout: Option<(String, Vec3, Vec3)>,
}

pub struct Screen {
    axis: usize,
    position: f32,
    bounds: Vec4,
    openings: Vec<Vec4>,
}

impl Screen {
    // Project both faces of the equipment box onto this section. A
    // silhouette touching an edge, doorway or stair opening stays visible.
    pub fn hides(&self, eye: Vec3, center: Vec3, extent: Vec3) -> bool {
        let a = self.axis;
        let depth = self.position - eye[a];
        let delta = center - eye;
        if depth.abs() < 0.03 || depth.signum() * delta[a] - extent[a] <= depth.abs() {
            return false;
        }
        let plane = |p: Vec3| match a {
            0 => Vec2::new(p.y, p.z),
            1 => Vec2::new(p.x, p.z),
            _ => p.truncate(),
        };
        let near = depth.abs() / (delta[a].abs() - extent[a]);
        let far = depth.abs() / (delta[a].abs() + extent[a]);
        let lo = plane(delta - extent);
        let hi = plane(delta + extent);
        let lower = plane(eye) + (lo * near).min(lo * far) - Vec2::splat(0.03);
        let upper = plane(eye) + (hi * near).max(hi * far) + Vec2::splat(0.03);
        lower.cmpgt(self.bounds.xy()).all()
            && upper.cmplt(self.bounds.zw()).all()
            && !self
                .openings
                .iter()
                .any(|o| lower.cmple(o.zw()).all() && upper.cmpge(o.xy()).all())
    }
}

pub struct Scene {
    pub screens: Vec<Screen>,
    pub falls: [Vec4; 2],
    pub bed: Vec<f32>,
    pub channel: Vec<u32>,
    pub jets: Vec<[f32; 4]>,
    pub panels: Vec<[Vec3; 3]>,
    pub studio: bool,
    pub polished: bool,
    pub plane: Vec4,
    pub ambient: Vec4,
    pub downlights: Vec<Vec3>,
    pub painting: wgpu::TextureView,
    pub room_light: wgpu::TextureView,
    pub needles: wgpu::TextureView,
    pub lights: wgpu::Buffer,
    pub cells: wgpu::Buffer,
    pub vertices: wgpu::Buffer,
    pub indices: wgpu::Buffer,
    pub batches: Vec<Batch>,
    pub count: usize,
}

fn take<'a>(data: &mut &'a [u8], n: usize) -> &'a [u8] {
    let (chunk, rest) = data.split_at(n);
    *data = rest;
    chunk
}

impl Scene {
    // The exporter packs each movable prototype once with an identity transform.
    pub fn reposition(&self, old: &Value, new: &Value) -> bool {
        let before = old["models"].as_object().unwrap();
        let after = new["models"].as_object().unwrap();
        if !before.keys().eq(after.keys())
            || before
                .iter()
                .any(|(k, v)| v.as_array().unwrap().len() != after[k].as_array().unwrap().len())
        {
            return false;
        }
        for batch in &self.batches {
            if let Some((name, mid, half)) = &batch.layout {
                let mut instances = batch.instances.borrow_mut();
                for (item, m) in instances.iter_mut().zip(placements(&after[name])) {
                    *item = instance(m, *mid, *half);
                }
            }
        }
        true
    }

    pub fn load(gpu: &GpuContext, root: &Path, data: &Value) -> Self {
        let origins: Vec<_> = data["falls"]
            .as_array()
            .into_iter()
            .flatten()
            .map(|f| point(&f["origin"]))
            .collect();
        let mut bed = vec![0.; BED * origins.len()];
        let mut lips = vec![None; origins.len()];
        let mut plants = Vec::new();
        let mut granite_index = 0;
        let mut grass = Vec::new();
        let mut ferns = Vec::new();
        let mut scrub = Vec::new();
        let mut meadow = arrival::meadow::Meadow::default();
        let water_level = data["water"].as_f64().unwrap_or_default() as f32;
        let mut verts = Vec::new();
        let mut indices = Vec::new();
        let mut batches = Vec::new();
        let mut rim = Rim::default();
        let mut path_lights = path_lights::Lights::default();
        let mut count = 0;
        let mut triangles = 0;
        for (name, placements) in data["models"].as_object().unwrap() {
            let bytes = fs::read(root.join(name)).unwrap();
            let mut buf = bytes.as_slice();
            assert_eq!(take(&mut buf, 4), b"GYM1");
            let transforms: Vec<_> = self::placements(placements).collect();
            let movable = !matches!(
                name.as_str(),
                "room.bin" | "shell.bin" | "architecture.bin" | "landscape.bin"
            );
            while !buf.is_empty() {
                let [nv, ni, nm, kind]: [u32; 4] = bytemuck::pod_read_unaligned(take(&mut buf, 16));
                let [x, y, z, a, b, c]: [f32; 6] = bytemuck::pod_read_unaligned(take(&mut buf, 24));
                let mut bounds = (Vec3::new(x, y, z), Vec3::new(a, b, c));
                let base = (verts.len() / 48) as i32;
                let start = (indices.len() / 4) as u32;
                verts.extend_from_slice(take(&mut buf, nv as usize * 48));
                if name == "landscape.bin" && matches!(kind, 41 | 51) {
                    path_lights.collect(&verts[base as usize * 48..], kind);
                }
                if name == "landscape.bin" && kind == 4 {
                    for (lip, &origin) in lips.iter_mut().zip(&origins) {
                        for v in verts[base as usize * 48..].chunks_exact(48) {
                            let [x, y, z]: [f32; 3] = bytemuck::pod_read_unaligned(&v[..12]);
                            if (x - origin.x - 6.).abs() < 0.51 && (y - origin.y - 6.5).abs() < 0.01
                            {
                                *lip = Some(z);
                                break;
                            }
                        }
                    }
                }
                if name == "landscape.bin" && kind == 12 && nm == 1 && c - z > 4. {
                    let wall = &mut verts[base as usize * 48..];
                    shelf_plants(wall, water_level, &mut plants);
                }
                // Forest batches mix needles and wood. Separate their bark from
                // material 1 used on indoor timber in the existing site cache.
                if name == "landscape.bin" && matches!(kind, 1 | 11 | 15 | 16) {
                    for v in verts[base as usize * 48..].chunks_exact_mut(48) {
                        if v[44..48] == 1f32.to_le_bytes() {
                            v[44..48].copy_from_slice(&27f32.to_le_bytes());
                        }
                    }
                }
                indices.extend_from_slice(take(&mut buf, ni as usize * 4));
                if name == "landscape.bin" && kind == 4 {
                    refine_river(
                        &mut verts,
                        &mut indices,
                        base as usize * 48,
                        start as usize * 4,
                    );
                    bounds.0.z -= 0.25;
                    bounds.1.z += 0.25;
                }
                if name == "landscape.bin"
                    && kind == 12
                    && nm == 1
                    && c - z > 4.
                    && b - y < 2.
                    && let Some(&origin) = origins.first()
                    && (y - origin.y - 6.).abs() < 2.
                {
                    let bank_start = verts.len();
                    crate::strata::banks(origin, |face, n, gain| {
                        let p = face.iter().copied().sum::<Vec3>() / face.len() as f32;
                        let h = p.z - water_level;
                        let seed =
                            p.x.to_bits().wrapping_mul(0x9e3779b9) ^ p.y.to_bits().rotate_left(13);
                        let high = h > 6.3;
                        if h > 6.9 && n.z > 0.31 {
                            for j in 2..face.len() {
                                bank_grass([face[0], face[j - 1], face[j]], origin, &mut grass);
                            }
                        }
                        if n.z > 0.38
                            && h > 0.63
                            // A narrow chipped edge cannot support a shrub.
                            && face.windows(2).map(|e| (e[0]-face[0]).cross(e[1]-face[0]).length()).sum::<f32>() > 0.065
                            && (p.y < origin.y || (p.x - origin.x - 6.).abs() > 3.5)
                            && (seed & 255) < if high { 81 } else { 11 }
                        {
                            let size = (0.6 + ((seed >> 10) & 255) as f32 * 0.0039)
                                * if high { 1.72 } else { 0.87 };
                            let rot = glam::Quat::from_rotation_arc(
                                Vec3::Z,
                                n.lerp(Vec3::Z, 0.4).normalize(),
                            ) * glam::Quat::from_rotation_z((seed >> 24) as f32 * 0.025);
                            let m = Mat4::from_scale_rotation_translation(
                                Vec3::splat(size),
                                rot,
                                p - 0.016 * n,
                            );
                            scrub.push(instance(m, Vec3::ZERO, Vec3::splat(0.86)));
                        }
                        let first = (verts.len() / 48) as u32 - base as u32;
                        for &p in face {
                            bounds.0 = bounds.0.min(p);
                            bounds.1 = bounds.1.max(p);
                            let vertex = [
                                p.x,
                                p.y,
                                p.z,
                                n.x,
                                n.y,
                                n.z,
                                0.088 * gain,
                                if n.z > 0.72 && gain > 0.98 {
                                    0.093
                                } else {
                                    0.083
                                } * gain,
                                0.079 * gain,
                                0.82,
                                0.,
                                12.,
                            ];
                            verts.extend_from_slice(bytemuck::bytes_of(&vertex));
                        }
                        for j in 2..face.len() as u32 {
                            indices.extend_from_slice(bytemuck::cast_slice(&[
                                first,
                                first + j - 1,
                                first + j,
                            ]));
                        }
                    });
                    shelf_plants(&verts[bank_start..], water_level + 1., &mut plants);
                }
                if name == "landscape.bin"
                    && kind == 6
                    && let Some(&origin) = origins.first()
                {
                    if a > 30. && x < 169. && y < 63. && b > -35. {
                        arrival::grade(&mut verts[base as usize * 48..]);
                        rim.entrance.sample(&verts[base as usize * 48..]);
                        arrival::borders(
                            &verts[base as usize * 48..],
                            &indices[start as usize * 4..],
                            &mut grass,
                            &mut ferns,
                            &mut scrub,
                            &mut meadow,
                        );
                    }
                    if y < 137. && b > 27. && x < 7. && a > -21. {
                        rim.sample(&verts[base as usize * 48..]);
                    }
                    let local = origin + Vec3::new(6., 5., 0.);
                    if a >= local.x - 15.
                        && x <= local.x + 15.
                        && b >= local.y - 18.
                        && y <= local.y + 28.
                    {
                        bank_margin(
                            &verts[base as usize * 48..],
                            &indices[start as usize * 4..],
                            origin,
                            &mut plants,
                            &mut grass,
                        );
                    }
                }
                let talus = name == "landscape.bin"
                    && kind == 12
                    && ni == nv
                    && indices[start as usize * 4..]
                        .chunks_exact(4)
                        .enumerate()
                        .all(|(j, raw)| raw == (j as u32).to_le_bytes());
                if talus {
                    bounds = spall_blocks(
                        &mut verts,
                        &mut indices,
                        base as usize * 48,
                        start as usize * 4,
                    );
                }
                if name == "landscape.bin" && kind == 10 && nv == ni {
                    bounds = bend_grass(
                        &mut verts,
                        &mut indices,
                        base as usize * 48,
                        start as usize * 4,
                    );
                }
                if name == "landscape.bin" && matches!(kind, 15 | 16) {
                    bounds = refine_stem(
                        &mut verts,
                        &mut indices,
                        base as usize * 48,
                        start as usize * 4,
                        kind == 15,
                    )
                    .unwrap_or(bounds);
                }
                let mid = (bounds.0 + bounds.1) * 0.5;
                let half = (bounds.1 - bounds.0) * 0.5;
                let ni = (indices.len() / 4) as u32 - start;
                let mut instances = Vec::new();
                for _ in 0..nm {
                    let mut local =
                        Mat4::from_cols_array(&bytemuck::pod_read_unaligned(take(&mut buf, 64)));
                    if name == "landscape.bin"
                        && matches!(kind, 15 | 16)
                        && local.w_axis.x == 62.
                        && local.w_axis.y == 13.
                    {
                        continue;
                    }
                    if name == "landscape.bin" && kind == 23 && local.w_axis.x > 29. {
                        local.z_axis *= 1.54;
                    }
                    // The uphill pine shares the exposed rim pine's mesh.
                    // Give it a taller, narrower habit in both tree passes.
                    if name == "landscape.bin"
                        && matches!(kind, 15 | 16)
                        && local.w_axis.x.floor() == -11.
                        && local.w_axis.y.floor() == 47.
                    {
                        local *= Mat4::from_scale(Vec3::new(0.91, 0.91, 1.19));
                    }
                    if talus
                        && (arrival::paved(local.w_axis.truncate())
                            || (local.w_axis.x - 62.).hypot(local.w_axis.y - 13.) < 4.5)
                    {
                        continue;
                    }
                    if talus {
                        // Loose blocks tend to rest on their broad faces.
                        // Retain their buried centres and avoid upright spires.
                        let width = local.x_axis.length().max(local.y_axis.length());
                        let height = local.z_axis.length();
                        let settled = (0.78 * width / height).min(1.);
                        local.z_axis *= settled;
                        local.z_axis.x += 0.18 * height * (1. - settled);
                    }
                    if movable {
                        assert_eq!(nm, 1);
                        assert_eq!(local, Mat4::IDENTITY);
                    }
                    instances.extend(
                        transforms
                            .iter()
                            .map(|world| instance(*world * local, mid, half)),
                    );
                }
                if name == "landscape.bin" && matches!(kind, 15 | 16) {
                    let p = base as usize * 48;
                    rim.extend(
                        kind,
                        bytemuck::pod_read_unaligned(&verts[p..p + 48]),
                        mid,
                        half,
                        &mut instances,
                    );
                }
                if talus && granite_index < 8 {
                    instances
                        .extend(arrival::outcrops(granite_index).map(|m| instance(m, mid, half)));
                    granite_index += 1;
                }
                if name == "landscape.bin" && matches!(kind, 6 | 12) {
                    for (&origin, surface) in origins.iter().zip(bed.chunks_exact_mut(BED)) {
                        for &(m, center, extent) in &instances {
                            let mid = center - origin;
                            if (mid + extent).min_element() < 0.
                                || (mid - extent).cmpgt(Vec3::new(12., 7., 9.)).any()
                            {
                                continue;
                            }
                            for tri in indices[start as usize * 4..].chunks_exact(12) {
                                let ids: [u32; 3] = bytemuck::pod_read_unaligned(tri);
                                rasterize(
                                    surface,
                                    ids.map(|i| {
                                        let pos = 48 * (base as usize + i as usize);
                                        let xyz =
                                            bytemuck::pod_read_unaligned(&verts[pos..pos + 12]);
                                        m.transform_point3(Vec3::from_array(xyz)) - origin
                                    }),
                                );
                            }
                        }
                    }
                }
                count += instances.len();
                triangles += instances.len() * ni as usize / 3;
                batches.push(Batch {
                    indices: start..start + ni,
                    base,
                    kind,
                    landscape: name == "landscape.bin",
                    platform: name.ends_with("platform.bin"),
                    equipment: name.trim_start_matches("../").starts_with("eq_"),
                    stand: (kind == 40
                        || (name == "landscape.bin"
                            && matches!(kind, 10 | 11 | 23 | 24 | 26 | 48)))
                    .then(|| {
                        let mut lo = Vec3::splat(f32::INFINITY);
                        let mut hi = -lo;
                        for &(_, center, extent) in &instances {
                            lo = lo.min(center - extent);
                            hi = hi.max(center + extent);
                        }
                        ((lo + hi) * 0.5, (hi - lo) * 0.5)
                    }),
                    instances: instances.into(),
                    layout: movable.then(|| (name.clone(), mid, half)),
                });
            }
        }
        // The lip and submerged outcrops can carry a moss tint too.
        // Keep the same channel clear of rosettes and cached grasses.
        let above_channel = |(m, _, _): &(Mat4, Vec3, Vec3)| {
            let p = m.w_axis.truncate();
            !origins.iter().zip(&lips).any(|(origin, lip)| {
                let q = p - *origin;
                (q.x - 6.).abs() < 3.5
                    && (0.0..7.).contains(&q.y)
                    && lip.is_some_and(|level| p.z < level + 0.15)
            })
        };
        grass.retain(above_channel);
        plants.retain(above_channel);
        for batch in &mut batches {
            if batch.landscape && matches!(batch.kind, 10 | 11 | 26) {
                let patch = batch.instances.get_mut();
                let before = patch.len();
                patch.retain(|it| {
                    let p = it.0.w_axis.truncate();
                    // The original meadow tufts keep their baked elevation.
                    // On the graded approach, borders() supplies the new roots.
                    if batch.kind == 26 {
                        return !(p.x > 96. && arrival::paved(p));
                    }
                    above_channel(it) && !arrival::paved(p)
                });
                let removed = before - patch.len();
                count -= removed;
                triangles -= removed * batch.indices.len() / 3;
            }
        }
        scrub.extend(
            rim.shrubs
                .into_iter()
                .flatten()
                .map(|m| instance(m, Vec3::ZERO, Vec3::splat(0.86))),
        );
        if !data["studio"].as_bool().unwrap_or(false) {
            arrival::verge(&mut ferns, &mut meadow, &mut grass);
        }
        let saplings = rim
            .saplings
            .into_iter()
            .flatten()
            .map(|m| instance(m, Vec3::Z * 1.9, Vec3::new(2.6, 2.6, 2.6)))
            .collect();
        let birches: Vec<_> = rim
            .entrance
            .grove()
            .filter(|_| !data["studio"].as_bool().unwrap_or(false))
            .map(|m| instance(m, Vec3::Z * 2., Vec3::new(2.2, 2.2, 2.6)))
            .collect();
        for (kind, plants, mesh) in [
            (3, plants, plant_mesh as fn(&mut Vec<u8>, &mut Vec<u8>)),
            (10, grass, rim::tussock),
            (10, meadow.hairgrass, arrival::meadow::hairgrass),
            (3, meadow.heath, arrival::meadow::heath),
            (3, meadow.cover, rim::groundcover),
            (38, meadow.hummocks, arrival::meadow::hummocks),
            (39, meadow.litter, arrival::meadow::litter),
            (3, ferns, arrival::fern),
            (3, scrub, scrub_mesh::<false, false, 8>),
            (3, saplings, scrub_mesh::<true, false, 8>),
            (37, birches.clone(), scrub_mesh::<true, true, 8>),
            (49, birches, scrub_mesh::<true, true, 4>),
        ] {
            if plants.is_empty() {
                continue;
            }
            let base = (verts.len() / 48) as i32;
            let start = (indices.len() / 4) as u32;
            mesh(&mut verts, &mut indices);
            let end = (indices.len() / 4) as u32;
            count += plants.len();
            triangles += plants.len() * (end - start) as usize / 3;
            batches.push(Batch {
                indices: start..end,
                base,
                kind,
                landscape: true,
                platform: false,
                equipment: false,
                instances: plants.into(),
                stand: None,
                layout: None,
            });
        }
        if data["models"].get("landscape.bin").is_some() {
            let base = (verts.len() / 48) as i32;
            let start = (indices.len() / 4) as u32;
            arrival::build(&mut verts, &mut indices, &mut path_lights);
            let end = (indices.len() / 4) as u32;
            triangles += (end - start) as usize / 3;
            count += 1;
            batches.push(Batch {
                indices: start..end,
                base,
                kind: 36, // East approach and E2 finishes also appear in the floor pass.
                landscape: true,
                platform: false,
                equipment: false,
                instances: vec![instance(
                    Mat4::IDENTITY,
                    Vec3::new(86., 7., -1.),
                    Vec3::new(65., 18., 8.),
                )]
                .into(),
                stand: None,
                layout: None,
            });
        }
        // Sample the simulated free surface at the lip in the river vertex
        // pass. Anchor the upstream row to the actual river elevation.
        for (&origin, level) in origins.iter().zip(lips) {
            let level = level.expect("missing upstream water row");
            let base = (verts.len() / 48) as i32;
            let start = (indices.len() / 4) as u32;
            lip_mesh(&mut verts, &mut indices, origin, level);
            let end = (indices.len() / 4) as u32;
            triangles += (end - start) as usize / 3;
            count += 1;
            batches.push(Batch {
                indices: start..end,
                base,
                kind: 28,
                landscape: true,
                platform: false,
                equipment: false,
                instances: vec![instance(
                    Mat4::IDENTITY,
                    origin + Vec3::new(6., 5.5, level - origin.z - 1.),
                    Vec3::new(6., 1., 1.6),
                )]
                .into(),
                stand: None,
                layout: None,
            });
        }
        eprintln!(
            "{count} draw instances, {} batches, {triangles} triangles before culling, {} MiB geometry",
            batches.len(),
            (verts.len() + indices.len()) >> 20
        );
        let upload = |contents, usage| {
            gpu.device
                .create_buffer_init(&wgpu::util::BufferInitDescriptor {
                    label: Some("gym.geometry"),
                    contents,
                    usage,
                })
        };
        let channel = if origins.is_empty() {
            vec![]
        } else {
            river_mask(&verts, &indices, &batches, origins[0])
        };
        let vertices = upload(&verts, wgpu::BufferUsages::VERTEX);
        let indices = upload(&indices, wgpu::BufferUsages::INDEX);
        let assets = if data["studio"] == true {
            root.join("..")
        } else {
            root.to_owned()
        };
        let texture = |file: &str, width, height, format| {
            gpu.device
                .create_texture_with_data(
                    &gpu.queue,
                    &wgpu::TextureDescriptor {
                        label: Some(file),
                        size: wgpu::Extent3d {
                            width,
                            height,
                            depth_or_array_layers: 1,
                        },
                        mip_level_count: 11,
                        sample_count: 1,
                        dimension: wgpu::TextureDimension::D2,
                        format,
                        usage: wgpu::TextureUsages::TEXTURE_BINDING,
                        view_formats: &[],
                        texture_binding_view_dimension: None,
                    },
                    wgpu::util::TextureDataOrder::LayerMajor,
                    &fs::read(assets.join(file)).unwrap(),
                )
                .create_view(&Default::default())
        };
        // Two stacked 24-slice fields, generated from the structural and
        // furnishing meshes by room_light.py. Static across camera moves.
        let room_light = gpu
            .device
            .create_texture_with_data(
                &gpu.queue,
                &wgpu::TextureDescriptor {
                    label: Some("connector diffuse transport"),
                    size: wgpu::Extent3d {
                        width: 192,
                        height: 104,
                        depth_or_array_layers: 48,
                    },
                    mip_level_count: 1,
                    sample_count: 1,
                    dimension: wgpu::TextureDimension::D3,
                    format: wgpu::TextureFormat::Rgba16Float,
                    usage: wgpu::TextureUsages::TEXTURE_BINDING,
                    view_formats: &[],
                    texture_binding_view_dimension: None,
                },
                wgpu::util::TextureDataOrder::LayerMajor,
                &fs::read(assets.join("connector.rgba16")).expect("Run viewer/live --prepare"),
            )
            .create_view(&Default::default());
        let mut cells = fs::read(root.join("cells.bin")).unwrap();
        // Keep the outdoor offset table at its published address. The
        // two wash-room lists follow the variable-length outdoor data.
        let room_lists = cells.split_off(4 * 40 * 40 * 16 * 4);
        path_lights.append(&mut cells);
        cells.extend_from_slice(&room_lists);
        let lights = fs::read(root.join("lights.bin")).unwrap();
        let downlights = lights
            .chunks_exact(64)
            .take(304)
            .take_while(|raw| f32::from_le_bytes(raw[56..60].try_into().unwrap()) >= 0.)
            .map(|raw| Vec3::from_array(bytemuck::pod_read_unaligned(&raw[..12])))
            .collect();
        Self {
            bed,
            channel,
            falls: std::array::from_fn(|i| {
                let origin = &data["falls"][i]["origin"];
                if origin.is_array() {
                    let jets = data["falls"][i]["jets"].as_array().unwrap();
                    let head = jets.iter().map(|v| v[2].as_f64().unwrap()).sum::<f64>()
                        / jets.len() as f64;
                    point(origin).extend(head as f32)
                } else {
                    Vec4::ZERO
                }
            }),
            jets: data["falls"]
                .as_array()
                .into_iter()
                .flatten()
                .flat_map(|fall| fall["jets"].as_array().unwrap())
                .map(|v| std::array::from_fn(|i| v[i].as_f64().unwrap() as f32))
                .collect(),
            downlights,
            screens: data["screens"]
                .as_array()
                .into_iter()
                .flatten()
                .map(|s| {
                    let rect = |p: &Value| {
                        Vec4::from_array(std::array::from_fn(|i| p[i].as_f64().unwrap() as f32))
                    };
                    Screen {
                        axis: s[0].as_u64().unwrap() as usize,
                        position: s[1].as_f64().unwrap() as f32,
                        bounds: rect(&s[2]),
                        openings: s[3].as_array().unwrap().iter().map(rect).collect(),
                    }
                })
                .collect(),
            panels: data["panels"]
                .as_array()
                .into_iter()
                .flatten()
                .map(|p| std::array::from_fn(|i| point(&p[i])))
                .collect(),
            studio: data["studio"] == true,
            polished: data["polished"] == true,
            plane: if data["plane"].is_array() {
                point(&data["plane"]).extend(data["plane"][3].as_f64().unwrap() as f32)
            } else {
                Vec4::new(-1., 0., 0., -12.10)
            },
            ambient: if data["ambient"].is_array() {
                point(&data["ambient"]).extend(1.)
            } else {
                Vec4::new(0.085, 0.077, 0.081, 0.)
            },
            needles: texture("needles.bin", 512, 1024, wgpu::TextureFormat::R8Unorm),
            room_light,
            painting: texture(
                "reception.rgba",
                1024,
                2048,
                wgpu::TextureFormat::Rgba8UnormSrgb,
            ),
            lights: upload(&lights, wgpu::BufferUsages::STORAGE),
            cells: upload(&cells, wgpu::BufferUsages::STORAGE),
            vertices,
            indices,
            batches,
            count,
        }
    }
}

pub fn planes(m: Mat4) -> [Vec4; 6] {
    let [x, y, z, w] = m.transpose().to_cols_array_2d().map(Vec4::from_array);
    [w + x, w - x, w + y, w - y, z, w - z]
}

pub fn visible(planes: &[Vec4; 6], center: Vec3, extent: Vec3) -> bool {
    planes
        .iter()
        .all(|p| p.dot(center.extend(1.0)) + p.truncate().abs().dot(extent) >= 0.)
}

// Estimate screen coverage before committing the single planar capture.
#[cfg(test)]
fn dominant_panel(panels: &[[Vec3; 3]], eye: Vec3, inv: Mat4) -> Vec4 {
    visible_panel(panels, &[], eye, inv)
}

pub fn visible_panel(panels: &[[Vec3; 3]], screens: &[Screen], eye: Vec3, inv: Mat4) -> Vec4 {
    let rays: [Vec3; 99] = std::array::from_fn(|i| {
        inv.project_point3(Vec3::new(
            (i % 11) as f32 / 5.5 - 0.90909,
            (i / 11) as f32 / 4.5 - 0.88889,
            1.,
        )) - eye
    });
    let mut hits = [(f32::INFINITY, 0); 99];
    let mut candidates = Vec::new();
    for &[a, b, face] in panels {
        let lo = a.min(b);
        let hi = a.max(b);
        let distance = eye.distance(eye.clamp(lo, hi));
        // The east curtain wall spans the whole approach. Retain its
        // reflection as the walk crosses the usual 20 m capture limit.
        let drive = face == Vec3::ZERO && a.x == 30.5 && b.x == a.x && eye.x > a.x;
        // Both rows face the same terrace, including from above the sill.
        let garden = face == Vec3::ZERO && a.y == 33.3 && b.y == a.y && eye.y > a.y;
        // A standing eye is above the 1.10 m rail. Head movement must not
        // retire its reflection while looking down through the glass.
        let rail = a.y == 11.25 && b.y == a.y && face == Vec3::ZERO;
        // The west pane is visible all the way back to the scanner queue.
        let west = face == Vec3::ZERO && a.x == -6.45 && b.x == a.x && a.y == 6.8;
        if distance
            > if drive {
                96.
            } else if garden || west {
                32.
            } else {
                20.
            }
            || (!garden && !rail && (eye.z < lo.z - 0.6 || eye.z > hi.z + 0.6))
        {
            continue;
        }
        if eye.z > 0.
            && eye.z < 5.64
            && eye.x < 14.
            && eye.y.abs() < 14.
            && screens
                .iter()
                .any(|s| s.hides(eye, (a + b) * 0.5, (hi - lo) * 0.5))
        {
            continue;
        }
        let glass = face == Vec3::ZERO;
        let axis = if a.x == b.x { Vec3::X } else { Vec3::Y };
        let n = if glass {
            axis * axis.dot(eye - a).signum()
        } else {
            face
        };
        let d = n.dot(eye - a);
        if d < 0.04 {
            continue;
        }
        let plane = n.extend(-n.dot(a) - if glass { 0.02 } else { 0.006 });
        // Keep low child-height mirrors legible beside full-height glazing.
        let weight = if glass {
            1.
        } else if hi.z - lo.z < 1.5 && distance < 8. {
            18.
        } else {
            2.
        } / (1. + distance * 0.1);
        for (&ray, hit) in rays.iter().zip(&mut hits) {
            let denom = -ray.dot(n);
            if denom <= 0. {
                continue;
            }
            let t = d / denom;
            let p = eye + ray * t;
            if t < hit.0 && p.cmpge(lo - 0.001).all() && p.cmple(hi + 0.001).all() {
                *hit = (t, candidates.len());
            }
        }
        // Small oblique door mirrors can fall between the 11 x 9 rays.
        // Include the projected centre to keep them stable during a walk.
        let mut score = 0.;
        // Keep one capture while the tall west pane and the much lower
        // guard trade a handful of ray hits during a turn on the crossing.
        if west
            && (-6.45..18.).contains(&eye.x)
            && (0.0..11.25).contains(&eye.y)
            && rays[49].normalize().x < -0.35
        {
            score = 99.;
        }
        if !glass && face.x.abs().min(face.y.abs()) > 0.001 && distance < 6. {
            let q = inv.inverse() * ((a + b) * 0.5).extend(1.);
            if q.w > 0. && q.x.abs().max(q.y.abs()) < q.w {
                score = weight * 2.;
            }
        }
        candidates.push((plane, weight, score));
    }
    for (i, (t, index)) in hits.into_iter().enumerate() {
        if t.is_finite() {
            let (_, weight, score) = &mut candidates[index];
            *score += *weight * if i == 49 { 4. } else { 1. };
        }
    }
    candidates
        .into_iter()
        .filter(|c| c.2 > 0.)
        .max_by(|a, b| a.2.total_cmp(&b.2))
        .map_or(Vec4::ZERO, |c| c.0)
}

pub fn garden_glass(plane: Vec4) -> bool {
    plane.y > 0. && (plane.w + 33.32).abs() < 0.01
}

fn panel_tangent(plane: Vec4) -> Vec3 {
    let tangent = Vec3::new(-plane.y, plane.x, 0.);
    if plane.x * plane.y == 0. {
        tangent.abs()
    } else {
        tangent
    }
}

// Bound the projection of a box from the virtual eye onto a vertical
// mirror. Crossing an aperture edge always keeps the reflected geometry.
pub fn misses_panel(plane: Vec4, aperture: Vec4, eye: Vec3, center: Vec3, extent: Vec3) -> bool {
    let n = plane.truncate();
    let d = plane.dot(eye.extend(1.));
    if d <= 0. || aperture.x >= aperture.z {
        return false;
    }
    let depth = plane.dot(center.extend(1.));
    let r = n.abs().dot(extent);
    let near = d / (d + (depth - r).max(0.));
    let far = d / (d + (depth + r).max(0.));
    let t = panel_tangent(plane);
    let origin = Vec2::new(t.dot(eye), eye.z);
    let delta = Vec2::new(t.dot(center), center.z) - origin;
    let span = Vec2::new(t.abs().dot(extent), extent.z);
    let lo = origin + ((delta - span) * near).min((delta - span) * far);
    let hi = origin + ((delta + span) * near).max((delta + span) * far);
    hi.cmplt(aperture.xy() - 0.09).any() || lo.cmpgt(aperture.zw() + 0.09).any()
}

// Horizontal and vertical bounds of coplanar panes on this storey.
pub fn aperture(panels: &[[Vec3; 3]], plane: Vec4, z: f32) -> Vec4 {
    let tangent = panel_tangent(plane);
    let mut bounds = Vec4::new(1e5, 1e5, -1e5, -1e5);
    for &[a, b, _] in panels {
        if plane.dot(a.extend(1.)).abs() > 0.05
            || plane.dot(b.extend(1.)).abs() > 0.05
            || (!garden_glass(plane) && a.y != 11.25 && (z < a.z - 0.6 || z > b.z + 0.6))
        {
            continue;
        }
        let (u, v) = (tangent.dot(a), tangent.dot(b));
        bounds.x = bounds.x.min(u.min(v));
        bounds.y = bounds.y.min(a.z);
        bounds.z = bounds.z.max(u.max(v));
        bounds.w = bounds.w.max(b.z);
    }
    // Mirrored door leaves continue below the west wall lining.
    if plane.x > 0. && plane.w > 28. {
        bounds.y -= 0.52;
    }
    bounds
}

pub fn opposite_mirror(panels: &[[Vec3; 3]], eye: Vec3, plane: Vec4) -> Vec4 {
    let n = plane.truncate();
    if n == Vec3::ZERO
        || !panels
            .iter()
            .any(|&[a, _, face]| face == n && (n.dot(a) + plane.w).abs() < 0.01)
    {
        return Vec4::ZERO;
    }
    let mut best = 12.;
    let mut back = Vec4::ZERO;
    for &[a, b, face] in panels {
        let d = face.dot(eye - a);
        if face != -n || d <= 0. || eye.z < a.z - 0.5 || eye.z > b.z + 0.5 {
            continue;
        }
        let distance = eye.distance(eye.clamp(a.min(b), a.max(b)));
        if distance < best {
            best = distance;
            back = face.extend(-face.dot(a) - 0.006);
        }
    }
    // A mirror can also meet a perpendicular return at either end.
    if back == Vec4::ZERO {
        for &[a, b, face] in panels {
            if face == Vec3::ZERO
                || face.dot(n) != 0.
                || face.dot(eye - a) <= 0.
                || eye.z < a.z
                || eye.z > b.z
            {
                continue;
            }
            let ends = [plane.dot(a.extend(1.)), plane.dot(b.extend(1.))];
            let distance = eye.distance(eye.clamp(a.min(b), a.max(b)));
            if ends[0].abs().min(ends[1].abs()) < 0.12
                && ends[0].max(ends[1]) > 0.
                && distance < best
            {
                back = face.extend(-face.dot(a) - 0.006);
                best = distance;
            }
        }
    }
    back
}

#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn aerial_passes_keep_a_level_horizon_and_a_constant_lens() {
        for name in [
            "air_valley",
            "air_ridge",
            "air_west",
            "air_court",
            "air_river",
            "air_falls",
            "air_sauna",
            "air_roof",
            "air_meadow",
            "air_plan",
            "air_lodge",
        ] {
            let start = Camera::from_shot(&Value::Null, name);
            let mut last = start;
            for i in 1..300 {
                let cam = Camera::aerial(name, i as f32 / 299.).unwrap();
                assert_eq!(cam.lens, start.lens);
                assert!(cam.matrix(16. / 9.).is_finite());
                assert!(cam.forward().dot(last.forward()) > 0.9999);
                assert!(cam.eye.distance(last.eye) < 0.15);
                assert!(cam.forward().z < 0.);
                last = cam;
            }
        }
    }

    #[test]
    fn occlusion_keeps_all_potential_sightlines() {
        for axis in 0..3 {
            let screen = Screen {
                axis,
                position: 2.,
                bounds: Vec4::new(-4., -4., 4., 4.),
                openings: vec![Vec4::new(-0.4, -0.4, 0.4, 0.4)],
            };
            let plane = 2. * Vec3::AXES[axis];
            let side = Vec3::AXES[(axis + 1) % 3];
            for dir in [-1., 1.] {
                let eye = plane * (1. - dir);
                let center = plane * (1. + dir);
                let half = Vec3::splat(0.2);
                assert!(screen.hides(eye, center + side * 3., half));
                assert!(!screen.hides(eye, center, half));
                // The far corner peeks through even if the centre misses.
                assert!(!screen.hides(eye, center + side, half));
                assert!(!screen.hides(eye, center + side * 8., half));
                assert!(!screen.hides(eye, 0.5 * (eye + center), half));
                assert!(!screen.hides(eye, eye + side * 3., half));
            }
        }
    }

    #[test]
    fn tuft_roots_follow_supported_bank_faces() {
        let a = Vec3::new(2., 3., 8.);
        let b = a + Vec3::X;
        let c = a + Vec3::Y + 0.5 * Vec3::Z;
        let mut roots = vec![];
        bank_grass([a, b, a + Vec3::Z], Vec3::ZERO, &mut roots);
        assert!(roots.is_empty());
        bank_grass([a, b, c], Vec3::ZERO, &mut roots);
        assert!(!roots.is_empty());
        let normal = (b - a).cross(c - a).normalize();
        for (m, _, _) in roots {
            let anchor = m.w_axis.truncate() - a + 0.012 * normal;
            assert!(normal.dot(anchor).abs() < 1e-5);
            assert!(anchor.x >= -1e-5 && anchor.y >= -1e-5 && anchor.x + anchor.y <= 1.00001);
        }
    }

    #[test]
    fn river_grid_shares_the_transition_row_and_keeps_grade() {
        let mut verts = vec![];
        for y in [-79.5f32, -78.5, -77.5] {
            for x in [0., 1.] {
                let mut v = [0f32; 12];
                v[..3].copy_from_slice(&[x, y, x + y * 0.25]);
                verts.extend_from_slice(bytemuck::bytes_of(&v));
            }
        }
        let mut ids = bytemuck::cast_slice(&[0u32, 1, 2, 2, 1, 3, 2, 3, 4, 4, 3, 5]).to_vec();
        refine_river(&mut verts, &mut ids, 0, 0);
        assert_eq!(verts.len() / 48, 5 * (2 + 8 + 1));
        assert_eq!(ids.len() / 24, 4 * (2 + 8));
        for face in ids.chunks_exact(12) {
            let vertices: [u32; 3] = bytemuck::pod_read_unaligned(face);
            let [a, b, c] = vertices.map(|i| {
                let off = i as usize * 48;
                let [x, y, z]: [f32; 3] = bytemuck::pod_read_unaligned(&verts[off..off + 12]);
                assert_eq!(x + 0.25 * y, z);
                Vec3::new(x, y, z)
            });
            assert!((b - a).cross(c - a).z > 0.);
        }
    }

    #[test]
    fn only_convex_edges_have_shared_chips() {
        for (tip, count) in [(Vec3::NEG_Y, 2), (Vec3::Z, 2), (Vec3::NEG_Z, 6)] {
            let mut verts = Vec::new();
            for p in [Vec3::ZERO, Vec3::X, Vec3::Y, Vec3::X, Vec3::ZERO, tip] {
                let mut v = [0f32; 12];
                v[..3].copy_from_slice(&p.to_array());
                verts.extend_from_slice(bytemuck::bytes_of(&v));
            }
            let mut indices = vec![];
            chip_edges(&mut verts, &mut indices, 0, 0);
            assert_eq!(indices.len() / 12, count);
            if count == 2 {
                continue;
            }
            let edges: Vec<_> = verts
                .chunks_exact(144)
                .map(|tri| (&tri[48..60], &tri[96..108]))
                .collect();
            for j in 0..count / 2 {
                let (a, b) = edges[j];
                assert_eq!(edges[count - 1 - j], (b, a));
            }
        }
    }

    #[test]
    fn bent_stems_keep_shoots_and_update_bounds() {
        let mut sizes = vec![];
        for reflection in [false, true] {
            // A stem panel followed by a shoot in a nonzero mesh range.
            let mut verts = vec![0u8; 48];
            for (x, z) in [
                (0.12, -0.45),
                (-0.12, -0.45),
                (0.03, 10.),
                (-0.03, 10.),
                (1., 9.),
            ] {
                let mut v = [0f32; 12];
                v[0] = x;
                v[2] = z;
                v[9..].copy_from_slice(if x == 1. {
                    &[1., 0., 11.]
                } else {
                    &[0., 0., 27.]
                });
                verts.extend_from_slice(bytemuck::bytes_of(&v));
            }
            let mut indices =
                bytemuck::cast_slice(&[10u32, 11, 12, 0, 1, 2, 1, 3, 2, 2, 3, 4]).to_vec();
            let (lo, hi) = refine_stem(&mut verts, &mut indices, 48, 12, reflection).unwrap();
            assert!(hi.x > 1.);
            let shoot: [f32; 12] = bytemuck::pod_read_unaligned(&verts[240..288]);
            assert_eq!(shoot[9..], [1., 0., 11.], "needle UV and material");
            assert_eq!(
                &indices[..24],
                bytemuck::cast_slice::<u32, u8>(&[10u32, 11, 12, 2, 3, 4])
            );
            for id in indices[12..].chunks_exact(4) {
                let pos = 48 + 48 * u32::from_le_bytes(id.try_into().unwrap()) as usize;
                let p = Vec3::from_array(bytemuck::pod_read_unaligned(&verts[pos..pos + 12]));
                assert!(p.is_finite() && p.cmpge(lo).all() && p.cmple(hi).all());
            }
            sizes.push(indices.len());
        }
        assert!(sizes[1] < sizes[0]);
    }

    #[test]
    fn crossing_turn_keeps_the_side_window() {
        let panels = [
            [
                Vec3::new(-6.45, 6.8, 0.),
                Vec3::new(-6.45, 12.1, 4.34),
                Vec3::ZERO,
            ],
            [
                Vec3::new(-6.45, 11.25, 0.),
                Vec3::new(12., 11.25, 1.1),
                Vec3::ZERO,
            ],
        ];
        // The scanner queue starts beyond the default capture distance.
        // Looking down at the reader used to swap the plane twice.
        for (eye, target) in [
            ([16.45, 0.877, 1.748], [4.45, 0.877, 0.698]),
            ([13.714, 0.866, 1.749], [1.817, 2.431, -2.506]),
            ([13.023, 0.864, 1.758], [1.117, 2.365, -2.511]),
        ] {
            let camera = Camera::from_pose(&serde_json::json!([eye, target, 20]));
            let plane = visible_panel(&panels, &[], camera.eye, camera.matrix(1.78).inverse());
            assert_eq!(plane.x, 1.);
        }
        // The guard previously displaced the window for a single frame.
        for i in -2..=2 {
            let t = i as f32;
            let camera = Camera::from_pose(&serde_json::json!([
                [4.329 - 0.027 * t, 1.647 + 0.006 * t, 1.7 + 0.002 * t],
                [-5.906, 7.912 + 0.054 * t, -2.768 - 0.10 * t],
                20
            ]));
            let plane = visible_panel(&panels, &[], camera.eye, camera.matrix(1.78).inverse());
            assert_eq!(plane.x, 1.);
        }
    }

    #[test]
    fn north_rail_survives_head_motion() {
        let panels = [[
            Vec3::new(-6.45, 11.25, 0.),
            Vec3::new(12., 11.25, 1.1),
            Vec3::ZERO,
        ]];
        for height in [1.68, 1.72] {
            let camera = Camera::from_pose(&serde_json::json!([
                [0., 8., height],
                [-1., 11.25, 0.7],
                20
            ]));
            let plane = visible_panel(&panels, &[], camera.eye, camera.matrix(1.78).inverse());
            assert_eq!(plane.y, -1.);
            assert_eq!(aperture(&panels, plane, height).w, 1.1);
        }
    }

    #[test]
    fn angled_locker_door() {
        let n = Vec3::new(0.8, 0.6, 0.);
        let across = Vec3::new(-0.6, 0.8, 0.);
        let center = Vec3::new(-21., -1., 1.45);
        let edge = across * 0.11 + Vec3::Z * 0.21;
        let panels = [[center - edge, center + edge, n]];
        let plane = n.extend(-n.dot(center));
        let reflect = crate::render::reflection_matrix(plane);
        let hit = center + across * 0.07;
        assert!(reflect.transform_point3(hit + n).distance(hit - n) < 1e-5);
        let bounds = aperture(&panels, plane, 1.5);
        assert!(!misses_panel(
            plane,
            bounds,
            center + n,
            center + n,
            Vec3::splat(0.1)
        ));
        assert!(misses_panel(
            plane,
            bounds,
            center + n,
            center + n + across,
            Vec3::splat(0.1)
        ));
        assert!((bounds.z - bounds.x - 0.22).abs() < 1e-5);
        assert!((bounds.w - bounds.y - 0.42).abs() < 1e-5);
    }

    #[test]
    fn mirror_behind_changing_partition() {
        let camera =
            Camera::from_pose(&serde_json::json!([[-18., -3., 1.5], [-18., -1., 1.5], 24]));
        let inv = camera.matrix(16. / 9.).inverse();
        let panels = [[Vec3::new(-18.5, 0., 1.), Vec3::new(-17.5, 0., 2.), -Vec3::Y]];
        let mut wall = Screen {
            axis: 1,
            position: -1.,
            bounds: Vec4::new(-21., 0., -15., 3.2),
            openings: vec![],
        };
        assert_eq!(
            visible_panel(&panels, std::slice::from_ref(&wall), camera.eye, inv),
            Vec4::ZERO
        );
        wall.openings.push(Vec4::new(-18.6, 0., -17.4, 2.2));
        assert_ne!(visible_panel(&panels, &[wall], camera.eye, inv), Vec4::ZERO);
    }

    #[test]
    fn low_mirror_beside_full_height_glass() {
        let camera = Camera::from_pose(&serde_json::json!([
            [26.4, 25.6, 0.9],
            [28.6, 29.2, 0.8],
            20
        ]));
        let panels = [
            [
                Vec3::new(29.45, 29.196, 0.27),
                Vec3::new(27.25, 29.196, 0.87),
                Vec3::NEG_Y,
            ],
            [
                Vec3::new(30.5, -9.5, 0.12),
                Vec3::new(30.5, 29.3, 4.34),
                Vec3::ZERO,
            ],
        ];
        let plane = dominant_panel(&panels, camera.eye, camera.matrix(16. / 9.).inverse());
        assert_eq!(plane.truncate(), Vec3::NEG_Y);
    }

    #[test]
    fn panel_faces_the_eye_and_rejects_backed_mirrors() {
        let eye = Vec3::ZERO;
        let inv = Camera {
            eye,
            yaw: 0.,
            pitch: 0.,
            lens: 24.,
        }
        .matrix(1.)
        .inverse();
        let a = Vec3::new(3., -2., -1.);
        let b = Vec3::new(3., 2., 1.);
        assert_eq!(dominant_panel(&[[a, b, Vec3::X]], eye, inv), Vec4::ZERO);
        assert_eq!(
            dominant_panel(&[[a, b, -Vec3::X]], eye, inv),
            Vec4::new(-1., 0., 0., 2.994)
        );
        assert_eq!(
            dominant_panel(&[[a, b, Vec3::ZERO]], eye, inv),
            Vec4::new(-1., 0., 0., 2.98)
        );
        assert_eq!(
            dominant_panel(&[[-a, -b, Vec3::ZERO]], eye, inv),
            Vec4::ZERO
        );
    }

    #[test]
    fn opposing_mirrors_require_the_eye_between_the_faces() {
        let a = Vec3::new(3., -2., -1.);
        let b = Vec3::new(3., 2., 1.);
        let panels = [[a, b, -Vec3::X], [-b, -a, Vec3::X]];
        let front = Vec4::new(-1., 0., 0., 2.994);
        assert_eq!(aperture(&panels, front, 0.), Vec4::new(-2., -1., 2., 1.));
        assert_eq!(
            opposite_mirror(&panels, Vec3::ZERO, front),
            Vec4::new(1., 0., 0., 2.994)
        );
        assert_eq!(opposite_mirror(&panels, -4. * Vec3::X, front), Vec4::ZERO);
        assert_eq!(opposite_mirror(&panels, Vec3::Z * 4., front), Vec4::ZERO);
    }

    #[test]
    fn east_glass_survives_the_whole_approach() {
        let glass = [
            Vec3::new(30.5, -9.5, 0.12),
            Vec3::new(30.5, 29.3, 4.34),
            Vec3::ZERO,
        ];
        for name in ["driveway", "arrival_loop", "entry_walk", "entry_door"] {
            let camera = Camera::from_shot(&Value::Null, name);
            for aspect in [0.46, 1.78] {
                let panel = dominant_panel(&[glass], camera.eye, camera.matrix(aspect).inverse());
                assert_eq!(panel, Vec4::new(1., 0., 0., -30.52));
            }
        }
    }

    #[test]
    fn portrait_camera_selects_nearer_rack_partition() {
        let camera = Camera {
            eye: Vec3::new(-13.5, -21., -3.3),
            yaw: 5.5_f32.atan2(-15.7),
            pitch: -0.024,
            lens: 18.,
        };
        let wall = [
            Vec3::new(-29.194, -34.1, -4.4),
            Vec3::new(-29.194, 12.1, -2.31),
            Vec3::X,
        ];
        let rack = [
            Vec3::new(-22.334, -31.95, -4.4),
            Vec3::new(-22.334, -17.4, -2.31),
            Vec3::X,
        ];
        for aspect in [390. / 844., 1., 16. / 9.] {
            let plane = dominant_panel(&[rack, wall], camera.eye, camera.matrix(aspect).inverse());
            assert!((plane.w - 22.328).abs() < 0.001);
        }
    }

    #[test]
    fn perpendicular_return_must_meet_the_first_mirror() {
        let main = [Vec3::new(3., -2., -1.), Vec3::new(3., 2., 1.), -Vec3::X];
        let mut side = [Vec3::new(0., 2., -1.), Vec3::new(3., 2., 1.), -Vec3::Y];
        let front = Vec4::new(-1., 0., 0., 2.994);
        assert_eq!(
            opposite_mirror(&[main, side], Vec3::ZERO, front),
            Vec4::new(0., -1., 0., 1.994)
        );
        side[1].x = 2.;
        assert_eq!(
            opposite_mirror(&[main, side], Vec3::ZERO, front),
            Vec4::ZERO
        );
    }

    #[test]
    fn reversed_depth_culls_behind_but_keeps_crossing_bounds() {
        let c = Camera {
            eye: Vec3::ZERO,
            yaw: 0.,
            pitch: 0.,
            lens: 24.,
        };
        let p = planes(c.matrix(16. / 9.));
        assert!(visible(&p, Vec3::X * 200., Vec3::ONE));
        assert!(!visible(&p, -Vec3::X * 2., Vec3::ONE));
        assert!(!visible(&p, Vec3::Y * 4., Vec3::ONE));
        assert!(visible(&p, Vec3::ZERO, Vec3::ONE));
    }
}
