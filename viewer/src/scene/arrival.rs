// East entrance coordinates follow model/building.json and the entrance study.
use super::instance;
mod parking;
use glam::{Mat4, Quat, Vec2, Vec3};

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
pub(super) struct Trees([Option<Mat4>; SPRUCE.len()]);
impl Trees {
    pub(super) fn sample(&mut self, terrain: &[u8]) {
        for v in terrain.chunks_exact(48) {
            let [x, y, z]: [f32; 3] = bytemuck::pod_read_unaligned(&v[..12]);
            if !(44.0..94.).contains(&x) || !(5.0..21.).contains(&y) {
                continue;
            }
            for (slot, &(_, a, b, size)) in self.0.iter_mut().zip(&SPRUCE) {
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
        self.0
            .iter()
            .zip(SPRUCE)
            .filter_map(move |(&tree, (id, ..))| if id == h { tree } else { None })
    }
}

fn road(x: f32) -> (f32, f32) {
    let turn = (x - 88.5).max(0.);
    (
        13. - 0.101 * turn
            + 5.0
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
        let (top, blend) = if (126.0..145.).contains(&x) && y > center - 4.1 && y < cy + 3.4 {
            let blend = ((side - 2.8) / 0.9).clamp(0., 1.);
            (level + (h - level) * blend, 1.)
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
            let shoulder = (d - 3.03).max(0.);
            (h + shoulder * 0.68, ((6. - d) / 1.6).min((154. - x) / 9.))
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
        || ((77.5..144.).contains(&p.x) && (p.y - parking::ramp(p.x).0).abs() < 4.15)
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
) {
    for face in faces.chunks_exact(12) {
        let ids: [u32; 3] = bytemuck::pod_read_unaligned(face);
        let [a, b, c] = ids.map(|i| {
            let off = i as usize * 48;
            Vec3::from_array(bytemuck::pod_read_unaligned(&ground[off..off + 12]))
        });
        let mid = (a + b + c) / 3.;
        if !(31.0..148.).contains(&mid.x) || !(-9.0..26.).contains(&mid.y) {
            continue;
        }
        let mut key =
            a.x.to_bits().rotate_left(13) ^ b.y.to_bits() ^ ids[2].wrapping_mul(0x9e3779b9);
        let mut sample = || {
            key = key.wrapping_mul(1664525).wrapping_add(1013904223);
            (key >> 8) as f32 / 16777216.
        };
        let area = (b - a).cross(c - a).z.abs() * 0.5;
        for _ in 0..(area * 18. + sample()) as usize {
            let p = a.lerp(b, sample()).lerp(c, 1. - sample().sqrt());
            if paved(p)
                || p.z < 0.
                || p.x < 31.
                || p.x > 76. && p.y < parking::ramp(p.x).0 + 4.9 && p.y > parking::ramp(p.x).0 - 4.9
            {
                continue;
            }
            let r = (p.x - 62.).hypot(p.y - 13.);
            let verge = if p.x > 71. {
                (p.y - road(p.x).0).abs() - 3.2
            } else if p.x > 51. {
                r - 10.5
            } else {
                (p.y - path(p.x)).abs() - 1.25
            };
            let patch =
                0.5 + 0.24 * (p.x * 1.8 + p.y * 2.1).sin() + 0.26 * (p.x * 3.3 - p.y * 1.7).cos();
            let island = r < 4.3;
            if sample()
                > if island {
                    0.59 * patch
                } else {
                    (1.15 - 0.148 * verge).clamp(0., 1.) * (0.16 + 1.38 * patch)
                }
            {
                continue;
            }
            let size =
                (0.64 + 1.56 * sample()) * (0.49 + 0.91 * patch) * if island { 0.48 } else { 1. };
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

// Root low ferns in the strips of soil retained behind the trench coping.
pub(super) fn verge(ferns: &mut Vec<(Mat4, Vec3, Vec3)>) {
    for j in 0..126 {
        let x = 126.25 + 0.14 * j as f32;
        let (_, h) = road(x);
        let t = (j as f32 * 1.71).sin();
        let pos = Vec3::new(x, 4.36 + t * 0.31, h - 0.066);
        let m = Mat4::from_scale_rotation_translation(
            Vec3::splat(0.96 + 0.43 * t),
            Quat::from_rotation_z(j as f32 * 2.4),
            pos,
        );
        ferns.push(instance(m, Vec3::ZERO, Vec3::splat(0.56)));
    }
    for j in 0..206 {
        let x = 77.8 + 0.198 * j as f32;
        let (y, z) = parking::ramp(x);
        for side in [-1., 1.] {
            let top = parking::crest(x, z, side);
            let t = 0.5 + 0.5 * (j as f32 * 2.4 + side).sin();
            let pos = Vec3::new(x, y + side * (3.41 + 0.59 * t), top - 0.047);
            let m = Mat4::from_scale_rotation_translation(
                Vec3::splat(0.74 + 0.67 * t),
                Quat::from_rotation_z(j as f32 * 1.6 + side),
                pos,
            );
            ferns.push(instance(m, Vec3::ZERO, Vec3::splat(0.56)));
        }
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
    ]
    .into_iter()
    .skip(index)
    .step_by(8)
    .map(|(x, y, z, w, d, h)| {
        Mat4::from_scale_rotation_translation(
            Vec3::new(w, d, h),
            Quat::from_rotation_z(x * 2.73),
            Vec3::new(x, y, z),
        )
    })
}

pub(super) fn grove() -> impl Iterator<Item = Mat4> {
    [
        (42.5, 7.5, 0.39, 0.86),
        (43.5, 6.5, 0.52, 0.64),
        (41.5, 15.5, 0.09, 0.96),
        (42.5, 16.5, 0.49, 0.68),
        (49.5, 16.5, 0.08, 0.7),
        (48.5, 8.5, 0.08, 0.81),
    ]
    .into_iter()
    .map(|(x, y, z, h)| {
        Mat4::from_scale_rotation_translation(
            Vec3::new(h * 1.24, h * 1.24, h),
            Quat::from_rotation_z(y * 2.),
            Vec3::new(x, y, z),
        )
    })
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
    // Split stones have a broken arris and a recessed, darker bed joint.
    fn block(&mut self, c: Vec3, len: f32, tint: Vec3, rand: &mut impl FnMut() -> f32) {
        let mut last = [Vec3::ZERO; 8];
        for (h, inset, shade) in [
            (-0.19, 0.026, 0.23),
            (-0.134, 0., 0.73),
            (-0.036, 0., 1.),
            (0., 0.025, 0.88),
        ] {
            let mut ring = [Vec3::ZERO; 8];
            for (i, p) in ring.iter_mut().enumerate() {
                let cut = 0.02 + 0.05 * rand();
                let x = len * 0.5 - inset - rand() * 0.013;
                let y = 0.20 - inset - rand() * 0.035;
                let (u, w) = match i {
                    0 => (-x + cut, -y),
                    1 => (x - cut, -y),
                    2 => (x, -y + cut),
                    3 => (x, y - cut),
                    4 => (x - cut, y),
                    5 => (-x + cut, y),
                    6 => (-x, y - cut),
                    _ => (-x, -y + cut),
                };
                *p = c + Vec3::new(u, w + road(c.x + u).0 - road(c.x).0, h + 0.018 * rand());
            }
            if h > -0.19 {
                for j in 0..8 {
                    let k = (j + 1) % 8;
                    self.face([last[j], last[k], ring[k], ring[j]], tint * shade, 31.);
                }
            }
            last = ring;
        }
        for j in [1, 3, 5] {
            self.face([last[0], last[j], last[j + 1], last[j + 2]], tint, 31.);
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
                let mid = start + leaf * 0.38 + Vec3::Z * 0.009;
                mesh.face(
                    [start, mid - wide, start + leaf, mid + wide],
                    tint * (0.54 + 0.62 * t + 0.09 * s),
                    3.,
                );
            }
        }
    }
}

pub(super) fn build(v: &mut Vec<u8>, i: &mut Vec<u8>) {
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
    // Shadow gap and a warm linear fitting above the recessed entry.
    for side in [-1., 1.] {
        m.slab(
            Vec3::new(31.98, 11.29 + side * 1.84, 2.848),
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
    for j in 0..64 {
        let a = std::f32::consts::TAU * j as f32 / 64.;
        let xy = Vec2::new(62., 13.) + Vec2::from_angle(a) * 4.45;
        m.slab(
            xy.extend(0.176),
            Vec3::new(0.25, 0.435, 0.25),
            a,
            granite * 0.71,
            30.,
        );
    }
    for side in [-1., 1.] {
        for row in 0..3 {
            let mut x = 72.0;
            while x < if side < 0. { 117. } else { 141. } {
                let len = 0.29 + rand() * 0.64;
                let (y, h) = road(x + len * 0.5);
                let top = h + 0.135 * (row + 1) as f32 + 0.036 * rand();
                m.block(
                    Vec3::new(x + len * 0.5, y + side * (3.16 + 0.055 * rand()), top),
                    len,
                    granite * (0.23 + rand() * 0.48),
                    &mut rand,
                );
                x += len;
            }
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
            m.slab(
                Vec3::new(x, y - side * 0.067, 0.636),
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
    fn entrance_batch_indices_are_local_and_normals_finite() {
        let mut verts = vec![0; 48];
        let mut indices = Vec::new();
        build(&mut verts, &mut indices);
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
