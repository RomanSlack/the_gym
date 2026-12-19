// East entrance coordinates follow model/building.json and the entrance study.
use super::instance;
pub(super) mod meadow;
mod parking;
use glam::{Mat4, Quat, Vec2, Vec3};
use meadow::Meadow;

// Existing spruce prototypes in the two tree passes. Sample after grading
// so a terrain change moves the roots and their reflections together.
const SPRUCE: [(usize, f32, f32, f32); 10] = [
    (14, 86.5, 6.5, 0.72),
    (16, 89.5, 5.5, 0.34),
    (15, 84.5, 5.5, 0.55),
    (14, 93.5, 6.5, 0.61),
    (16, 91.5, 19.5, 0.77),
    (15, 80.5, 20.5, 0.61),
    (16, 73.5, 5.5, 0.32),
    (14, 44.5, 17.5, 0.21),
    (16, 47.5, 6.5, 0.33),
    (15, 62., 13., 0.90),
];
#[derive(Default)]
pub(super) struct Trees {
    spruce: [Option<Mat4>; SPRUCE.len()],
    birch: [Option<Mat4>; BIRCH.len()],
}
impl Trees {
    pub(super) fn sample(&mut self, terrain: &[u8]) {
        for v in terrain.chunks_exact(48) {
            let [x, y, z]: [f32; 3] = bytemuck::pod_read_unaligned(&v[..12]);
            // The raster is backfill beneath the raised median. Roots on
            // this strip must follow the planted surface above it.
            let z = if (78.0..126.).contains(&x) {
                let left = parking::ramp(x).0 + 3.28;
                let right = road(x).0 - 3.15;
                if (left..right).contains(&y) {
                    median(x, (y - left) / (right - left)).z
                } else {
                    z
                }
            } else {
                z
            };
            if (40.0..145.).contains(&x) && (-3.0..27.).contains(&y) {
                for (j, &(a, b, size)) in BIRCH.iter().enumerate() {
                    if x == a && y == b {
                        self.birch[j] = Some(birch(Vec3::new(a, b, z), size, j as f32 * 2.4));
                    }
                }
            }
            if !(44.0..94.).contains(&x) || !(5.0..21.).contains(&y) {
                continue;
            }
            for (slot, &(_, a, b, size)) in self.spruce.iter_mut().zip(&SPRUCE) {
                if a.ceil() - 0.5 == x && b.ceil() - 0.5 == y {
                    let (scale, yaw) = if a == 62. {
                        (Vec3::new(0.94, 0.94, size), 1.26)
                    } else {
                        (Vec3::splat(size), a)
                    };
                    *slot = Some(Mat4::from_scale_rotation_translation(
                        scale,
                        Quat::from_rotation_z(yaw),
                        Vec3::new(a, b, z - 0.04),
                    ));
                }
            }
        }
    }
    pub(super) fn for_height(&self, h: usize) -> impl Iterator<Item = Mat4> + '_ {
        self.spruce
            .iter()
            .zip(SPRUCE)
            .filter_map(move |(&tree, (id, ..))| if id == h { tree } else { None })
    }
}

fn road(x: f32) -> (f32, f32) {
    let turn = (x - 88.5).max(0.);
    (
        13. - 0.101 * turn
            + 6.55
                * (std::f32::consts::PI * ((x - 96.) / 48.).clamp(0., 1.))
                    .sin()
                    .powi(2),
        0.05 + 0.0175 * (x - 72.5).max(0.) + 0.007 * turn,
    )
}

fn path(x: f32) -> f32 {
    11.79 + (x - 40.5) * 0.0564
}

pub(super) fn grade(terrain: &mut [u8]) {
    for v in terrain.chunks_exact_mut(48) {
        let [x, y, z]: [f32; 3] = bytemuck::pod_read_unaligned(&v[..12]);
        if !(30.5..154.).contains(&x) || !(-10.0..30.).contains(&y) {
            continue;
        }
        let r = (x - 62.).hypot(y - 13.);
        let (cy, h) = road(x);
        let d = (cy - y).abs();
        let (center, level) = parking::ramp(x);
        let side = (y - center).abs();
        let (top, blend) = if (126.0..145.).contains(&x) && y < center - 3.1 {
            // Feather the south cut up into the forest beyond the fork.
            let bank = center - 3.1 - y;
            (level + 0.36 * bank, (5.2 - bank) / 2.1)
        } else if (126.0..145.).contains(&x) && y < cy + 3.4 {
            let blend = ((side - 2.8) / 0.9).clamp(0., 1.);
            (level + (h - level) * blend, 1.)
        } else if (78.0..126.).contains(&x) && y > center + 3. && y < cy - 2.9 {
            // At the top of the divide, continue the road grade under
            // the kerb. Keep the downhill vertices inside the ramp cut.
            let u = ((side - 4.18) / 0.66).clamp(0., 1.);
            let top = level.min(h) - 0.11;
            (top + (h - top) * u, 1.)
        } else if (100.0..126.).contains(&x) && y < center - 4.18 {
            let bank = side - 4.18;
            (
                parking::crest(x, level, -1.) - 0.095 + 0.32 * bank,
                (5.1 - bank) / 2.7,
            )
        } else if (78.0..126.).contains(&x) && side < 4.0 && (d > 3.25 || side < 3.2) {
            // Keep raster backfill under the road deck all the way to the retaining wall.
            (level - 0.09, 1.)
        } else if (78.0..126.).contains(&x) && side < 6.6 && d > 3.4 {
            let t = ((side - 4.25) / 2.35).clamp(0., 1.);
            (
                parking::crest(x, level, (y - center).signum()) - 0.18,
                1. - t,
            )
        } else if r < 12. {
            let dome = (1. - (r / 4.45).powi(3)).max(0.).powf(1.2);
            (0.05 + 0.82 * dome, (12. - r) / 1.3)
        } else if x > 70. && d < 6. {
            let shoulder = (d - 3.42).max(0.);
            (
                h + shoulder * (0.37 + 0.09 * (x * 0.68).sin()),
                ((6. - d) / 1.6).min((154. - x) / 9.),
            )
        } else if x < 52. && (y - path(x)).abs() < 2.7 || x < 42. && (2.5..20.).contains(&y) {
            let apron = (x - 40.5).max(4. - y).max(y - 18.5);
            let walk = (y - path(x)).abs() - 1.25;
            (0.065, (2.1 - apron.min(walk)) / 1.16)
        } else {
            continue;
        };
        let t = blend.clamp(0., 1.);
        v[8..12].copy_from_slice(&(z + (top - z) * t).to_le_bytes());
        if t == 1. && (x >= 126. || r > 4.5 && r < 10.65 || x > 70. && d < 3.25) {
            v[12..24].copy_from_slice(bytemuck::bytes_of(&[0f32, 0., 1.]));
        }
    }
}

pub(super) fn paved(p: Vec3) -> bool {
    let r = (p.x - 62.).hypot(p.y - 13.);
    (r < 10.75 && r > 4.24)
        || (p.x > 69. && p.x < 153. && (road(p.x).0 - p.y).abs() < 3.48)
        || ((77.5..126.).contains(&p.x) && (p.y - parking::ramp(p.x).0).abs() < 4.15)
        || ((126.0..145.).contains(&p.x) && p.y > 4.56 && p.y < road(p.x).0)
        || (p.x >= 30.5 && p.x < 40.8 && (3.8..18.7).contains(&p.y))
        || (p.x >= 40. && p.x < 52. && (p.y - path(p.x)).abs() < 1.43)
}

// Scatter in projected area on the final grade, including the curved verges.
pub(super) fn borders(
    ground: &[u8],
    faces: &[u8],
    grass: &mut Vec<(Mat4, Vec3, Vec3)>,
    ferns: &mut Vec<(Mat4, Vec3, Vec3)>,
    scrub: &mut Vec<(Mat4, Vec3, Vec3)>,
    meadow: &mut Meadow,
) {
    for face in faces.chunks_exact(12) {
        let ids: [u32; 3] = bytemuck::pod_read_unaligned(face);
        let [a, b, c] = ids.map(|i| {
            let off = i as usize * 48;
            Vec3::from_array(bytemuck::pod_read_unaligned(&ground[off..off + 12]))
        });
        let mid = (a + b + c) / 3.;
        let garden = (31.0..148.).contains(&mid.x) && (-9.0..26.).contains(&mid.y);
        // The cached understory ends at x=125. Continue across its seam,
        // using the terrain's woodland mask to exclude clearings and paths.
        let forest = (118.0..169.).contains(&mid.x) && (-35.0..63.).contains(&mid.y);
        if !garden && !forest {
            continue;
        }
        let mut key =
            a.x.to_bits().rotate_left(13) ^ b.y.to_bits() ^ ids[2].wrapping_mul(0x9e3779b9);
        let mut sample = || {
            key = key.wrapping_mul(1664525).wrapping_add(1013904223);
            (key >> 8) as f32 / 16777216.
        };
        let area = (b - a).cross(c - a).z.abs() * 0.5;
        if forest && (!garden || mid.y > 22. && mid.x > 123.) {
            let wooded = ids.iter().all(|&id| {
                let j = id as usize * 48;
                bytemuck::pod_read_unaligned::<f32>(&ground[j + 40..j + 44]) > 0.45
            });
            if !wooded || area < 0.001 {
                continue;
            }
            let normal = (b - a).cross(c - a).normalize();
            if normal.z < 0.75 {
                continue;
            }
            let tilt = Quat::from_rotation_arc(Vec3::Z, normal);
            for _ in 0..(area * 5. + sample()) as usize {
                let p = a.lerp(b, sample()).lerp(c, 1. - sample().sqrt());
                if paved(p) {
                    continue;
                }
                let patch = 0.5
                    + 0.27 * (p.x * 1.7 + p.y * 0.6).sin()
                    + 0.23 * (p.y * 2.8 - p.x * 0.4).cos();
                let edge = ((p.x - 118.) / 7.).clamp(0., 1.)
                    * ((169. - p.x) / 13.).min(1.)
                    * ((63. - p.y) / 12.).min(1.)
                    * ((p.y + 35.) / 10.).min(1.);
                if sample() > edge * (0.24 + 1.38 * patch) {
                    continue;
                }
                let angle = Quat::from_rotation_z(sample() * std::f32::consts::TAU);
                let size = 0.57 + sample() * 0.92;
                let species = sample();
                if species < 0.48 {
                    let m = Mat4::from_scale_rotation_translation(
                        Vec3::new(size, 1.63 - size * 0.54, size),
                        tilt * angle,
                        p - normal * 0.004,
                    );
                    meadow
                        .litter
                        .push(instance(m, Vec3::ZERO, Vec3::splat(0.36)));
                }
                let (batch, scale, radius) = if species < 0.31 {
                    (&mut meadow.hummocks, size * 1.17, 0.38)
                } else if species < 0.41 {
                    (&mut *ferns, size * 0.63, 0.56)
                } else if species < 0.55 {
                    (&mut meadow.cover, size * 1.33, 0.32)
                } else {
                    (&mut *grass, size * (0.86 + patch), 0.34)
                };
                let m = Mat4::from_scale_rotation_translation(
                    Vec3::new(scale, scale * (0.67 + species * 0.53), scale),
                    tilt * angle,
                    p - normal * 0.012,
                );
                batch.push(instance(m, Vec3::ZERO, Vec3::splat(radius)));
            }
            continue;
        }
        for _ in 0..(area * 18. + sample()) as usize {
            let p = a.lerp(b, sample()).lerp(c, 1. - sample().sqrt());
            if paved(p)
                || p.z < 0.
                || p.x < 31.
                || (76.0..126.).contains(&p.x) && (p.y - parking::ramp(p.x).0).abs() < 4.9
                || (78.0..126.).contains(&p.x) && p.y > parking::ramp(p.x).0 && p.y < road(p.x).0
            {
                continue;
            }
            let r = (p.x - 62.).hypot(p.y - 13.);
            let verge = if p.x > 71. {
                if p.x >= 100. && p.y < parking::ramp(p.x).0 {
                    parking::ramp(p.x).0 - 3.15 - p.y
                } else {
                    (p.y - road(p.x).0).abs() - 3.2
                }
            } else if p.x > 51. {
                r - 10.5
            } else {
                (p.y - path(p.x)).abs() - 1.25
            };
            let patch =
                0.5 + 0.24 * (p.x * 1.8 + p.y * 2.1).sin() + 0.26 * (p.x * 3.3 - p.y * 1.7).cos();
            let island = r < 4.3;
            let edge = if island { 4.3 - r } else { verge };
            let garden = island || p.x < 52.;
            // Short grass follows the granite edge in broken patches.
            if p.x > 72. && (0.09..0.74).contains(&edge) && patch > 0.28 {
                let mat = Mat4::from_scale_rotation_translation(
                    Vec3::splat(0.54 + 0.78 * patch),
                    Quat::from_rotation_z(21. * patch),
                    p - Vec3::Z * 0.012,
                );
                grass.push(instance(mat, Vec3::ZERO, Vec3::splat(0.34)));
            }
            if (0.17..3.6).contains(&edge)
                && p.x > 40.8
                && sample() < if garden { 0.78 } else { 0.29 }
            {
                let size = (0.69 + 0.79 * sample()) * (0.67 + 0.33 * edge.min(1.));
                meadow.plant(p, edge, size, sample() * std::f32::consts::TAU);
            }
            if sample()
                > if island {
                    0.39 + 0.83 * patch
                } else {
                    (1.15 - 0.148 * verge).clamp(0., 1.) * (0.16 + 1.38 * patch)
                }
            {
                continue;
            }
            let size =
                (0.64 + 1.56 * sample()) * (0.49 + 0.91 * patch) * if island { 0.67 } else { 1. };
            let mut scale = Vec3::splat(size);
            let species = sample();
            if p.x < 51. && p.x > 40. && verge < 1.4 {
                scale *= 0.59 + 0.28 * verge;
            }
            let pos = p - Vec3::Z * 0.018;
            let (out, radius) = if species < 0.009 && !island && verge > 0.56 {
                scale *= 0.51;
                (&mut *scrub, 0.85)
            } else if species < 0.105 && !island {
                scale *= 0.69;
                (&mut *ferns, 0.56)
            } else {
                (&mut *grass, 0.34)
            };
            let mat = Mat4::from_scale_rotation_translation(
                scale,
                Quat::from_rotation_z(sample() * std::f32::consts::TAU),
                pos,
            );
            out.push(instance(mat, Vec3::ZERO, Vec3::splat(radius)));
        }
    }
}

// The fork narrows from a raised bank to a small rounded nose. Use the
// same cross section for the soil, edging and roots on the sloping bed.
fn median(x: f32, t: f32) -> Vec3 {
    let (ramp, floor) = parking::ramp(x);
    let (lane, h) = road(x);
    let left = ramp + 3.28;
    let right = lane - 3.15;
    let width = right - left;
    let roll = 4. * t * (1. - t);
    let end = ((x - 124.) / 2.).clamp(0., 1.);
    let z = parking::crest(x, floor, 1.) - 0.027;
    let rise = (0.19 * width).min(0.68) * (0.91 + 0.12 * (x * 1.4).sin());
    Vec3::new(
        x + 0.32 * roll * end,
        left + width * t,
        z + (h + 0.065 - z) * t + roll * rise * (1. - end),
    )
}

fn median_bed(m: &mut Mesh<'_>) {
    let moss = Vec3::new(0.052, 0.061, 0.018);
    let edge = Vec3::new(0.126, 0.12, 0.108);
    for j in 0..96 {
        let x = 78. + 0.5 * j as f32;
        for k in 0..12 {
            let t = k as f32 / 12.;
            let u = (k + 1) as f32 / 12.;
            m.face(
                [
                    median(x, t),
                    median(x + 0.5, t),
                    median(x + 0.5, u),
                    median(x, u),
                ],
                moss,
                31.,
            );
            if j == 95 {
                let a = median(126., t);
                let b = median(126., u);
                let lip = |t: f32| {
                    let angle = std::f32::consts::PI * t;
                    median(126., t)
                        + Vec3::new(angle.sin(), -angle.cos(), 0.) * 0.145
                        + Vec3::Z * 0.026
                };
                let u0 = lip(t);
                let u1 = lip(u);
                m.face(
                    [a + Vec3::Z * 0.026, b + Vec3::Z * 0.026, u1, u0],
                    edge,
                    30.,
                );
                m.face([u0, u1, u1 - Vec3::Z, u0 - Vec3::Z], edge, 30.);
            }
        }
        for side in [-1., 1.] {
            if side < 0. && x < 123. {
                continue;
            }
            let t = if side < 0. { 0. } else { 1. };
            let a = median(x, t);
            let b = median(x + 0.5, t);
            let offset = Vec3::Y * side * 0.145;
            let cap = Vec3::Z * 0.026;
            m.face([a, b, b - Vec3::Z, a - Vec3::Z], moss, 31.);
            m.face(
                [a + cap, b + cap, b + offset + cap, a + offset + cap],
                edge,
                30.,
            );
            m.face(
                [
                    a + offset + cap,
                    b + offset + cap,
                    b + offset - Vec3::Z,
                    a + offset - Vec3::Z,
                ],
                edge,
                30.,
            );
        }
    }
}

// Root low ferns in the strips of soil retained behind the trench coping.
pub(super) fn verge(
    ferns: &mut Vec<(Mat4, Vec3, Vec3)>,
    meadow: &mut Meadow,
    grass: &mut Vec<(Mat4, Vec3, Vec3)>,
) {
    for j in 0..2048 {
        let a = j as f32 * 2.399963;
        let x = 104.1 + if j < 1024 { 21.8 } else { -25.9 } * ((j % 1024) as f32 / 1024.);
        let t = 0.066 + 0.868 * (a / std::f32::consts::TAU).fract();
        let pos = median(x, t);
        let s = 1. - 0.58 * ((x - 123.) / 3.).clamp(0., 1.);
        let scale = s * (1.32 + 0.62 * (a * 1.7).cos());
        let m = Mat4::from_scale_rotation_translation(
            Vec3::splat(scale),
            Quat::from_rotation_z(a),
            pos - Vec3::Z * 0.022,
        );
        grass.push(instance(m, Vec3::ZERO, Vec3::splat(0.34)));
        if j % 2 == 0 || x > 123. {
            meadow.plant(pos, t * 2., s * (1.13 + 0.42 * (a * 2.1).cos()), a);
        }
    }
    for j in 0..184 {
        let x = 104.1 + if j < 92 { 21.5 } else { -25.9 } * ((j % 92) as f32 / 92.);
        let t = 0.5 + 0.41 * (j as f32 * 2.4).sin();
        let scale = 0.54 + 0.42 * (j as f32 * 1.82).cos().abs();
        let m = Mat4::from_scale_rotation_translation(
            Vec3::splat(scale),
            Quat::from_rotation_z(j as f32 * 2.4),
            median(x, t) - Vec3::Z * 0.022,
        );
        ferns.push(instance(m, Vec3::ZERO, Vec3::splat(0.56)));
    }
    for j in 0..242 {
        let x = 77.8 + 0.198 * j as f32;
        let (y, z) = parking::ramp(x);
        let top = parking::crest(x, z, -1.);
        let t = 0.5 + 0.5 * (j as f32 * 2.4 - 1.).sin();
        let lip = ((126. - x) / 6.).clamp(0., 1.);
        let pos = Vec3::new(x, y - (3.36 + 0.69 * t * lip), top - 0.047);
        if x > 100. {
            meadow.plant(pos, t, 0.68 + 0.58 * t, j as f32 * 2.4);
            let m = Mat4::from_scale_rotation_translation(
                Vec3::splat(1.18 + 0.69 * t),
                Quat::from_rotation_z(j as f32 * 1.6),
                pos,
            );
            grass.push(instance(m, Vec3::ZERO, Vec3::splat(0.34)));
        }
        let m = Mat4::from_scale_rotation_translation(
            Vec3::splat(0.74 + 0.67 * t),
            Quat::from_rotation_z(j as f32 * 1.6 - 1.),
            pos,
        );
        ferns.push(instance(m, Vec3::ZERO, Vec3::splat(0.56)));
    }
}

// Reuse the gorge granite meshes, set down into the island and heath.
pub(super) fn outcrops(index: usize) -> impl Iterator<Item = Mat4> {
    [
        (42.1, 9.25, 0.18, 0.91, 0.55, 0.53),
        (42.95, 9.42, 0.12, 0.51, 0.36, 0.29),
        (43.2, 8.69, 0.17, 0.72, 0.52, 0.41),
        (49.15, 15.1, 0.18, 0.89, 0.51, 0.54),
        (48.3, 15.17, 0.13, 0.67, 0.46, 0.36),
        (49.74, 14.82, 0.13, 0.51, 0.31, 0.24),
        (46.4, 9.7, 0.12, 0.64, 0.39, 0.25),
        (46.05, 9.12, 0.12, 0.35, 0.32, 0.29),
        (64.64, 12.4, 0.63, 1.1, 0.62, 0.73),
        (64.62, 13.4, 0.62, 0.66, 0.57, 0.46),
        (63.87, 11.46, 0.65, 0.89, 0.42, 0.58),
        (59.12, 14.24, 0.44, 0.63, 0.53, 0.47),
        (124.39, 11.52, 1.62, 1.06, 0.76, 0.72),
        (125.16, 11.39, 1.45, 0.51, 0.43, 0.39),
        (123.36, 12.14, 1.76, 0.72, 0.49, 0.49),
        (121.42, 11.79, 1.52, 0.61, 0.48, 0.34),
        (129.7, 2.89, 1.87, 1.19, 0.88, 0.87),
        (130.35, 3.64, 1.56, 0.52, 0.43, 0.37),
        (128.52, 2.94, 1.68, 0.82, 0.46, 0.61),
        (122.6, 1.63, 1.96, 1.03, 0.75, 0.78),
        (124.8, 20.27, 1.72, 1.41, 0.82, 1.01),
        (126.26, 19.11, 1.46, 0.83, 0.64, 0.48),
        (123.35, 20.15, 1.63, 0.91, 0.76, 0.42),
        (132.6, 17.1, 1.92, 0.82, 0.68, 0.56),
        (133.1, 16.64, 1.65, 0.52, 0.37, 0.32),
        (113.8, 21.34, 1.83, 1.12, 0.84, 0.78),
        (110.54, 9.12, 1.92, 0.78, 0.57, 0.61),
        (98.13, 17.02, 1.25, 1.22, 0.83, 0.74),
        (97.2, 16.44, 0.96, 0.81, 0.57, 0.37),
        (91.4, 8.26, 0.72, 0.8, 0.52, 0.49),
        (77.34, 8.36, 0.59, 1.12, 0.72, 0.57),
        (76.2, 8.11, 0.66, 0.66, 0.54, 0.32),
        (71.1, 19.92, 0.54, 1.27, 0.87, 0.79),
        (56.25, 3.26, 0.57, 0.97, 0.87, 0.65),
        (51.13, 9.53, 0.08, 0.78, 0.48, 0.49),
        (44.28, 15.24, 0.19, 0.86, 0.68, 0.57),
        (126.2, 2.94, 1.84, 0.87, 0.72, 0.62),
        (125.35, 3.13, 1.6, 0.58, 0.41, 0.38),
        (117.2, 1.12, 1.91, 0.7, 0.67, 0.44),
        (136.2, 3.48, 1.78, 0.88, 0.63, 0.51),
        (134.3, 15.82, 1.92, 1.08, 0.72, 0.65),
    ]
    .into_iter()
    .skip(index)
    .step_by(8)
    .map(|(x, y, z, w, d, h)| {
        Mat4::from_scale_rotation_translation(
            Vec3::new(w, d, h),
            Quat::from_rotation_z(x * 2.73)
                * Quat::from_rotation_x(0.46 * (y * 2.7_f32).sin())
                * Quat::from_rotation_y(0.32 * x.cos()),
            Vec3::new(x, y, z),
        )
    })
}

// Rooted on the same one metre terrain grid as the spruce layer.
const BIRCH: &[(f32, f32, f32)] = &[
    (42.5, 7.5, 0.77),
    (43.5, 6.5, 0.6),
    (41.5, 15.5, 0.91),
    (42.5, 16.5, 0.67),
    (48.5, 15.5, 0.99),
    (47.5, 8.5, 0.89),
    (48.5, 7.5, 0.65),
    (130.5, 2.5, 1.49),
    (129.5, 1.5, 1.19),
    (120.5, 0.5, 0.89),
    (124.5, 21.5, 1.74),
    (125.5, 21.5, 1.18),
    (132.5, 18.5, 1.36),
    (111.5, 20.5, 1.46),
    (97.5, 18.5, 1.43),
    (89.5, 7.5, 1.2),
    (79.5, 18.5, 1.29),
    (69.5, 21.5, 0.92),
    (57.5, 2.5, 1.28),
    (136.5, 2.5, 1.92),
    (138.5, 1.5, 1.54),
    (143.5, 2.5, 1.12),
    (136.5, 15.5, 2.22),
    (134.5, 16.5, 1.92),
    (133.5, 17.5, 1.51),
    (58.5, 2.5, 1.18),
    (51.5, 8.5, 0.72),
];

fn birch(root: Vec3, size: f32, angle: f32) -> Mat4 {
    Mat4::from_scale_rotation_translation(
        Vec3::new(size * 0.85, size * 0.85, size),
        Quat::from_rotation_z(angle) * Quat::from_rotation_y(0.072),
        root - Vec3::Z * 0.125,
    )
}

impl Trees {
    pub(super) fn grove(&self) -> impl Iterator<Item = Mat4> + '_ {
        self.birch.iter().copied().flatten().chain([
            birch(median(122.1, 0.52), 1.32, 1.03),
            birch(median(122.28, 0.57), 1.12, 4.35),
            birch(median(108.2, 0.50), 0.93, 3.3),
        ])
    }
}

struct Mesh<'a> {
    v: &'a mut Vec<u8>,
    i: &'a mut Vec<u8>,
    base: usize,
}
impl Mesh<'_> {
    fn face(&mut self, points: [Vec3; 4], color: Vec3, kind: f32) {
        let n = (points[1] - points[0])
            .cross(points[2] - points[0])
            .normalize();
        let j = ((self.v.len() - self.base) / 48) as u32;
        for p in points {
            self.v.extend_from_slice(bytemuck::bytes_of(&[
                p.x, p.y, p.z, n.x, n.y, n.z, color.x, color.y, color.z, 0.79, 0., kind,
            ]));
        }
        self.i
            .extend_from_slice(bytemuck::bytes_of(&[j, j + 1, j + 2, j, j + 2, j + 3]));
    }
    // Cut each kerb on the actual curve. Both end sections are
    // vertical, including on the sloping stretches beside the fork.
    fn kerb(&mut self, a: Vec3, b: Vec3, side: f32, tint: Vec3) {
        let section = |p: Vec3| {
            let e = Vec3::Y * side;
            [
                p + e * 0.113 - Vec3::Z * 0.33,
                p + e * 0.113,
                p - e * 0.101,
                p - e * 0.113 - Vec3::Z * 0.012,
                p - e * 0.113 - Vec3::Z * 0.33,
            ]
        };
        let u = section(a);
        let v = section(b);
        for j in 0..4 {
            self.face([u[j], v[j], v[j + 1], u[j + 1]], tint, 30.);
        }
        for q in [u, v] {
            self.face([q[0], q[1], q[2], q[4]], tint * 0.47, 30.);
        }
    }
    fn slab(&mut self, c: Vec3, size: Vec3, angle: f32, color: Vec3, kind: f32) {
        let mut u = Vec3::new(angle.cos(), angle.sin(), 0.) * size.x * 0.5;
        if kind == 30. && c.x > 40.7 && c.x < 52. {
            u.y += 0.0564 * u.x;
        }
        let v = Vec3::new(-angle.sin(), angle.cos(), 0.) * size.y * 0.5;
        let z = Vec3::Z * size.z;
        let top = [c - u - v, c + u - v, c + u + v, c - u + v];
        self.face(top, color, kind);
        for j in 0..4 {
            let a = top[j];
            let b = top[(j + 1) % 4];
            self.face([a - z, b - z, b, a], color, kind);
        }
        if c.z - size.z > 0.15 || c.z < 0. {
            let [a, b, c, d] = top;
            self.face([d - z, c - z, b - z, a - z], color * 0.82, kind);
        }
    }
}

// Each frond carries paired, tapered pinnae. Inner fronds stand upright,
// while outer fronds arch down to the moss. Kind 3 keeps the base still.
pub(super) fn fern(v: &mut Vec<u8>, i: &mut Vec<u8>) {
    let mut mesh = Mesh {
        base: v.len(),
        v,
        i,
    };
    for j in 0..10 {
        let a = 2.4 * j as f32;
        let radial = Vec3::new(a.cos(), a.sin(), 0.);
        let side = Vec3::Z.cross(radial);
        let spread = (j as f32 + 0.5) / 10.;
        let size = 0.83 + 0.16 * (a * 1.73).cos();
        let axis = |t: f32| {
            size * (radial * (0.11 + 0.42 * spread) * t * t
                + Vec3::Z * (0.74 * t - (0.21 + 0.43 * spread) * t * t))
        };
        let tint = Vec3::new(0.081, 0.115, 0.019) * (0.79 + 0.22 * a.sin());
        for k in 0..15 {
            let t = k as f32 / 15.;
            let p = axis(t);
            let q = axis(t + 1. / 15.);
            let r = side * 0.002 * (1. - 0.75 * t);
            mesh.face([p - r, q - r, q + r, p + r], tint * 1.25, 3.);
            if k < 3 {
                continue;
            }
            let dir = (q - p).normalize();
            let w = 0.106 * size * ((1. - t) * (t - 0.15)).sqrt() * 2.4;
            for s in [-1., 1.] {
                let start = p.lerp(q, 0.29 + 0.16 * s);
                let leaf =
                    w * (side * s + dir * 0.43 + Vec3::Z * (0.13 * (k as f32 + a).sin() - 0.14));
                let wide = dir * w * 0.105;
                super::rim::blades::<2>(
                    mesh.v,
                    mesh.i,
                    mesh.base,
                    [super::rim::Blade {
                        origin: start,
                        axis: leaf,
                        across: wide,
                        colour: tint * (0.66 + 0.68 * t + 0.09 * s),
                        phase: a + k as f32 + s,
                    }],
                );
            }
        }
    }
}

pub(super) fn build(v: &mut Vec<u8>, i: &mut Vec<u8>, lights: &mut super::path_lights::Lights) {
    let mut m = Mesh {
        base: v.len(),
        v,
        i,
    };
    let mut key = 629u32;
    let mut rand = || {
        key = key.wrapping_mul(1664525).wrapping_add(1013904223);
        (key >> 8) as f32 / 16777216.
    };
    let granite = Vec3::new(0.107, 0.099, 0.083);
    let oak = Vec3::new(0.181, 0.082, 0.034);
    let dark = Vec3::new(0.028, 0.024, 0.021);
    parking::build(&mut m);
    median_bed(&mut m);
    // Shadow gap and a warm linear fitting above the recessed entry.
    for side in [-1., 1.] {
        let strip = Vec3::new(31.98, 11.29 + side * 1.84, 2.848);
        for offset in [-0.92, 0., 0.92] {
            lights.add(strip + Vec3::X * offset, 4.);
        }
        m.slab(
            strip,
            Vec3::new(2.76, 0.028, 0.018),
            0.,
            Vec3::new(2.5, 1.44, 0.67),
            8.,
        );
    }
    // Low bronze edging gives the heath a clean edge at the paving.
    for side in [-1., 1.] {
        m.slab(
            Vec3::new(46.12, path(46.12) + side * 1.27, 0.115),
            Vec3::new(10.84, 0.035, 0.16),
            0.,
            dark,
            30.,
        );
    }
    // Slot drain and a darker stone threshold across the door.
    m.slab(
        Vec3::new(33.69, 11.29, 0.124),
        Vec3::new(0.085, 4.64, 0.025),
        0.,
        dark * 0.21,
        2.,
    );
    for k in 0..70 {
        m.slab(
            Vec3::new(33.69, 9. + k as f32 * 0.066, 0.126),
            Vec3::new(0.088, 0.012, 0.013),
            0.,
            dark,
            2.,
        );
    }
    // Staggered flamed granite apron, then a two-slab walk to the loop.
    for j in 0..17 {
        let x = 30.8 + 0.6 * j as f32;
        let mut y = 4.;
        while y < 18.49 {
            let end = (y + if j % 2 == 0 && y == 4. { 0.6_f32 } else { 1.2 }).min(18.5);
            m.slab(
                Vec3::new(x, (y + end) * 0.5, 0.125 - 0.002 * (x - 30.5)),
                Vec3::new(0.594, end - y - 0.006, 0.25),
                0.,
                granite * (0.82 + 0.28 * rand()),
                30.,
            );
            y = end;
        }
    }
    for j in 0..19 {
        let x = 41. + j as f32 * 0.59;
        let split = rand() * 0.5 - 0.25;
        for (a, b) in [(-1.25, split), (split, 1.25)] {
            m.slab(
                Vec3::new(x, path(x) + (a + b) * 0.5, 0.105 - 0.002 * (x - 41.)),
                Vec3::new(0.584, b - a - 0.006, 0.20),
                0.,
                granite * (0.67 + 0.31 * rand()),
                30.,
            );
        }
    }
    // Radially cut granite kerbs meet on the arc, with a 6 mm joint
    // and a small arris to catch the light above the tyre face.
    for j in 0..60 {
        let step = std::f32::consts::TAU / 60.;
        let a = Vec2::from_angle(j as f32 * step + 0.00067);
        let b = Vec2::from_angle((j + 1) as f32 * step - 0.00067);
        let height = 0.156 + rand() * 0.009;
        let tint = granite * (0.88 + 0.31 * rand());
        let p = |dir: Vec2, r: f32, z: f32| (Vec2::new(62., 13.) + dir * r).extend(z);
        let rows = [
            (4.33, -0.08),
            (4.33, height),
            (4.563, height),
            (4.575, height - 0.012),
            (4.575, -0.08),
        ];
        for pair in rows.windows(2) {
            let (r, z) = pair[0];
            let (u, h) = pair[1];
            m.face([p(a, r, z), p(b, r, z), p(b, u, h), p(a, u, h)], tint, 30.);
        }
        for d in [a, b] {
            m.face(
                [
                    p(d, 4.33, -0.08),
                    p(d, 4.33, height),
                    p(d, 4.563, height),
                    p(d, 4.575, -0.08),
                ],
                tint * 0.41,
                30.,
            );
        }
    }
    for (mut x, end, side) in [(72., 78., -1.), (72., 144., 1.), (126., 145., -1.)] {
        while x < end {
            let len = 0.49 + 0.36 * rand();
            let next = if end - x < len + 0.29 { end } else { x + len };
            let rise = 0.086 + rand() * 0.009;
            let point = |x: f32| {
                let (y, z) = if side < 0. && x >= 126. {
                    parking::ramp(x)
                } else {
                    road(x)
                };
                Vec3::new(x, y + side * 3.145, z + rise)
            };
            m.kerb(
                point(x + 0.003),
                point(next - 0.003),
                side,
                granite * (0.78 + rand() * 0.34),
            );
            x = next;
        }
    }
    // Threshold grille recessed between the reveals.
    m.slab(
        Vec3::new(31.72, 11.29, 0.128),
        Vec3::new(2.29, 2.54, 0.04),
        0.,
        dark,
        2.,
    );
    for j in 0..53 {
        m.slab(
            Vec3::new(30.62 + j as f32 * 0.042, 11.29, 0.132),
            Vec3::new(0.012, 2.53, 0.01),
            0.,
            granite * 0.52,
            2.,
        );
    }
    // Deep timber reveals and a thin shadow gap under the entrance hood.
    m.slab(
        Vec3::new(31.98, 11.29, 3.19),
        Vec3::new(2.94, 4.74, 0.25),
        0.,
        dark,
        1.,
    );
    for j in 0..44 {
        m.slab(
            Vec3::new(31.97, 9.14 + j as f32 * 0.1, 2.97),
            Vec3::new(2.82, 0.067, 0.11),
            0.,
            oak,
            1.,
        );
    }
    for side in [-1., 1.] {
        let y = 11.29 + side * 2.16;
        m.slab(
            Vec3::new(31.93, y, 3.),
            Vec3::new(2.84, 0.09, 3.01),
            0.,
            dark,
            1.,
        );
        for j in 0..22 {
            m.slab(
                Vec3::new(30.65 + 0.126 * j as f32, y, 2.99),
                Vec3::new(0.068, 0.34, 2.94),
                0.,
                oak * (0.83 + 0.32 * rand()),
                1.,
            );
        }
        m.slab(
            Vec3::new(33.37, y, 3.05),
            Vec3::new(0.15, 0.36, 3.00),
            0.,
            dark,
            1.,
        );
        m.slab(
            Vec3::new(33.451, y, 2.86),
            Vec3::new(0.016, 0.026, 2.48),
            0.,
            Vec3::new(2.2, 1.32, 0.53),
            8.,
        );
        // Shielded path lights face the walk and repeat the recessed bronze reveal.
        for x in [41.45, 45.9, 50.35] {
            let y = path(x) + side * 1.48;
            m.slab(
                Vec3::new(x, y, 0.71),
                Vec3::new(0.16, 0.13, 0.7),
                0.,
                dark,
                1.,
            );
            let emitter = Vec3::new(x, y - side * 0.067, 0.636);
            lights.add(emitter, side * 3.);
            m.slab(
                emitter,
                Vec3::new(0.119, 0.012, 0.082),
                0.,
                Vec3::new(2.4, 1.23, 0.43),
                8.,
            );
            m.slab(
                Vec3::new(x, y, 0.721),
                Vec3::new(0.184, 0.167, 0.046),
                0.,
                oak,
                1.,
            );
        }
        let y = 11.29 + side * 4.76;
        m.slab(
            Vec3::new(37., y, 0.47),
            Vec3::new(2.68, 0.59, 0.42),
            0.,
            granite * 0.42,
            22.,
        );
        for j in 0..7 {
            m.slab(
                Vec3::new(37., y + 0.092 * (j as f32 - 3.), 0.56),
                Vec3::new(2.82, 0.083, 0.079),
                0.,
                oak,
                1.,
            );
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn road_and_walk_stay_clear_around_planted_island() {
        for x in 41..52 {
            let x = x as f32;
            assert!(paved(Vec3::new(x, path(x), 0.)));
            assert!(!paved(Vec3::new(x, path(x) + 2., 0.)));
        }
        for x in 70..122 {
            let x = x as f32;
            assert!(paved(Vec3::new(x, road(x).0, 0.)));
        }
        assert!(!paved(Vec3::new(62., 13., 0.)));
        let mut ground = [[0f32; 12]; 3];
        ground[0][..3].copy_from_slice(&[62., 13., 1.82]);
        ground[1][..3].copy_from_slice(&[54., 13., 0.55]);
        ground[2][..3].copy_from_slice(&[24., 13., 0.22]);
        grade(bytemuck::cast_slice_mut(&mut ground));
        assert!((ground[0][2] - 0.87).abs() < 0.001);
        assert!((ground[1][2] - 0.05).abs() < 0.001);
        assert_eq!(ground[2][2], 0.22);
    }

    #[test]
    fn spruce_roots_stay_on_top_of_the_raised_median() {
        let mut trees = Trees::default();
        for (kind, x, y, _) in SPRUCE {
            if !(78.0..104.).contains(&x) || y > road(x).0 {
                continue;
            }
            let mut vertex = [0f32; 12];
            vertex[..3].copy_from_slice(&[x, y, -3.]);
            trees.sample(bytemuck::bytes_of(&vertex));
            let base = trees
                .for_height(kind)
                .find(|m| m.w_axis.x == x)
                .unwrap()
                .w_axis;
            let t = (y - median(x, 0.).y) / (median(x, 1.).y - median(x, 0.).y);
            assert!((0.0..1.).contains(&t));
            assert!((base.z + 0.04 - median(x, t).z).abs() < 0.001);
        }
    }

    #[test]
    fn graded_grid_stays_below_the_ramp_at_the_wall() {
        // A grid triangle spans up to one metre across and another
        // 0.18 m along the bend. Its low corner alone cannot hide it.
        for j in 78..126 {
            let x = j as f32 + 0.5;
            let (center, level) = parking::ramp(x);
            for k in -10..14 {
                let y = k as f32 + 0.5;
                if (y - center).abs() > 3.99 {
                    continue;
                }
                let mut v = [0f32; 12];
                v[..3].copy_from_slice(&[x, y, 4.]);
                grade(bytemuck::bytes_of_mut(&mut v));
                assert!(v[2] < level, "terrain at {x}, {y} breaches the ramp");
            }
        }
    }

    #[test]
    fn fork_kerbs_stay_out_of_both_lanes() {
        for j in 0..=480 {
            let x = 78. + 0.1 * j as f32;
            let left = median(x, 0.);
            let right = median(x, 1.);
            assert!(left.y + 0.6 < right.y);
            for i in 0..=12 {
                let p = median(x, i as f32 / 12.);
                assert!(p.y - parking::ramp(p.x).0 >= 3.1);
                assert!(road(p.x).0 - p.y >= 3.);
                assert!(p.is_finite());
            }
        }
    }

    #[test]
    fn woodland_continues_past_cached_grass_without_planting_clearings() {
        // A sloping patch crossing the old export edge.
        let mut patch = [[0f32; 12]; 4];
        for (v, (x, y)) in
            patch
                .iter_mut()
                .zip([(124., 29.), (130., 29.), (124., 32.), (130., 32.)])
        {
            v[..3].copy_from_slice(&[x, y, 2. + 0.2 * (x - 124.)]);
        }
        for mask in [0., 1.] {
            for v in &mut patch {
                v[10] = mask;
            }
            let mut grass = vec![];
            let mut floor = Meadow::default();
            borders(
                bytemuck::cast_slice(&patch),
                bytemuck::cast_slice(&[0u32, 1, 2, 2, 1, 3]),
                &mut grass,
                &mut vec![],
                &mut vec![],
                &mut floor,
            );
            assert_eq!(grass.is_empty(), mask == 0.);
            assert_eq!(floor.hummocks.is_empty(), mask == 0.);
            for (m, _, _) in grass.iter().chain(&floor.hummocks) {
                let p = m.w_axis;
                assert!((p.z - 2. - 0.2 * (p.x - 124.) + 0.012).abs() < 0.001);
            }
        }
    }

    #[test]
    fn entrance_batch_indices_are_local_and_normals_finite() {
        check_mesh(|v, i| build(v, i, &mut Default::default()));
        for mesh in [
            meadow::hairgrass,
            meadow::heath,
            meadow::hummocks,
            meadow::litter,
            fern,
        ] {
            check_mesh(mesh);
        }
    }

    fn check_mesh(mesh: fn(&mut Vec<u8>, &mut Vec<u8>)) {
        let mut verts = vec![0; 48];
        let mut indices = Vec::new();
        mesh(&mut verts, &mut indices);
        let count = (verts.len() - 48) / 48;
        assert!(count > 0);
        for i in indices.chunks_exact(4) {
            assert!((bytemuck::pod_read_unaligned::<u32>(i) as usize) < count);
        }
        for v in verts[48..].chunks_exact(48) {
            let n = Vec3::from_array(bytemuck::pod_read_unaligned(&v[12..24]));
            assert!(n.is_normalized());
        }
    }
}
