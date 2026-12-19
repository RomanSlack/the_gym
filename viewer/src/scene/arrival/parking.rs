//! E2 drive, following site.features.garage_ramp and the WP-E wall opening.
use super::{Mesh, road};
use glam::Vec3;

const FLOOR: f32 = -6.01;
const STONE: Vec3 = Vec3::new(0.155, 0.148, 0.131);
const DARK: Vec3 = Vec3::new(0.032, 0.031, 0.029);
const LAMP: Vec3 = Vec3::new(2.9, 2.14, 1.32);
const ASH: Vec3 = Vec3::new(0.365, 0.214, 0.109);
const BRONZE: Vec3 = Vec3::new(0.086, 0.063, 0.041);
const PAINT: Vec3 = Vec3::new(0.42, 0.402, 0.365);

pub(super) fn ramp(x: f32) -> (f32, f32) {
    // Ease off the level garage slab over the first four metres.
    let d = (x - 60.).max(0.);
    let rise = if d < 4. { d * d / 8. } else { d - 2. };
    let y = if x < 100. {
        -1. + 0.16 * (x - 75.).max(0.)
    } else {
        3. + (x - 100.).min(28.) * 5. / 28.
    };
    (
        y,
        if x >= 128. {
            road(x).1
        } else {
            FLOOR + rise * (road(128.).1 - FLOOR) / 66.
        },
    )
}

pub(super) fn crest(x: f32, z: f32, side: f32) -> f32 {
    if x <= 77. {
        return -1.24;
    }
    let end = if side > 0. { 123. } else { 126. };
    let t = ((end - x) / 13.).clamp(0., 1.);
    z + 0.16 + (2.02 - z) * t * t * (3. - 2. * t)
}

// The backing remains visible deep inside the joints. Limit projection
// to 29.5 mm so the continuous kerb light stays clear of the split faces.
fn facing(m: &mut Mesh<'_>, side: f32) {
    let head = side == 0.;
    let normal = if head { Vec3::X } else { -side * Vec3::Y };
    let mut key = if head {
        371
    } else if side > 0. {
        905u32
    } else {
        124
    };
    let mut rand = || {
        key = key.wrapping_mul(1664525).wrapping_add(1013904223);
        (key >> 8) as f32 / 16777216.
    };
    let mut z = if head { -1.58 } else { FLOOR };
    let end = if head {
        3.75
    } else if side > 0. {
        123.
    } else {
        126.
    };
    while z < 1.96 {
        let mut high = z + 0.105 + 0.185 * rand();
        if high > 1.88 {
            high = 1.98;
        }
        let mut a = if head { -5.75 } else { 60. };
        while a < end {
            let stop = if head {
                end
            } else if a < 75. {
                75.
            } else if a < 77. {
                77.
            } else if a < 100. {
                100.
            } else {
                end
            };
            let mut b = a + 0.36 + rand() * 1.14;
            if b > stop - 0.23 {
                b = stop;
            }
            let point = |x: f32, h: f32| {
                if head {
                    return Vec3::new(78.75, x, h);
                }
                let (y, floor) = ramp(x);
                Vec3::new(x, y + side * 2.97, h.min(crest(x, floor, side)))
            };
            let left = a;
            a = b;
            if !head && high < ramp(left).1 {
                continue;
            }
            let back = [
                point(left, z),
                point(b, z),
                point(b, high),
                point(left, high),
            ];
            if back[2].z.min(back[3].z) < z + 0.045 {
                continue;
            }
            let tint = STONE * (0.59 + 0.205 * rand());
            let depth = 0.007 + 0.009 * rand();
            let front: [Vec3; 4] = std::array::from_fn(|j| {
                let dx = if j == 0 || j == 3 { 1. } else { -1. };
                let dz = if j < 2 { 1. } else { -1. };
                point(
                    back[j][if head { 1 } else { 0 }] + dx * (0.003 + 0.011 * rand()),
                    back[j].z + dz * (0.002 + 0.007 * rand()),
                ) + normal * (depth + 0.007 * rand())
            });
            // A shallow fractured ridge breaks up long highlights along the bed.
            let mid: [Vec3; 4] = std::array::from_fn(|j| {
                let bend = if j % 2 == 0 { Vec3::Z } else { Vec3::ZERO };
                front[j].lerp(front[(j + 1) % 4], 0.32 + 0.36 * rand())
                    + normal * (0.009 * rand() - 0.004)
                    + bend * (0.009 * rand() - 0.0045)
            });
            let centre = mid[0].lerp(mid[2], 0.28 + 0.44 * rand()) + normal * 0.002;
            for j in 0..4 {
                let k = (j + 1) % 4;
                m.face([front[j], mid[j], centre, mid[(j + 3) % 4]], tint, 35.);
                let root = (back[j] + back[k]) * 0.5;
                m.face([back[j], root, mid[j], front[j]], tint * 0.81, 35.);
                m.face([root, back[k], front[k], mid[j]], tint * 0.81, 35.);
            }
        }
        z = high;
    }
}

pub(super) fn build(m: &mut Mesh<'_>) {
    for side in [-1., 0., 1.] {
        facing(m, side);
    }
    for j in 0..136 {
        let x = 60. + j as f32 * 0.5;
        let (a, h) = ramp(x);
        let (b, k) = ramp(x + 0.5);
        let p = Vec3::new(x, a, h);
        let q = Vec3::new(x + 0.5, b, k);
        let width = Vec3::Y * 3.11;
        m.face([p - width, q - width, q + width, p + width], DARK, 34.);
        for side in [-1., 1.] {
            let e = Vec3::Y * side;
            let end = if side > 0. { 123. } else { 126. };
            if x >= end {
                continue;
            }
            let u = p + e * 2.97;
            let v = q + e * 2.97;
            let top = Vec3::new(u.x, u.y, crest(x, h, side));
            let next = Vec3::new(v.x, v.y, crest(x + 0.5, k, side));
            let lip = e * (0.43 + 1.35 * ((end - x) / 6.).clamp(0., 1.));
            let cap = e * 0.31;
            m.face(
                [u - 0.13 * Vec3::Z, v - 0.13 * Vec3::Z, next, top],
                STONE * 0.23,
                35.,
            );
            m.face([top, next, next + cap, top + cap], STONE * 0.58, 30.);
            m.face(
                [top + cap, next + cap, next + lip, top + lip],
                Vec3::new(0.063, 0.083, 0.028),
                31.,
            );
            m.face(
                [top + lip, next + lip, v + lip - Vec3::Z, u + lip - Vec3::Z],
                STONE * 0.56,
                35.,
            );
            if x + 0.5 >= end {
                m.face(
                    [v - Vec3::Z, v + lip - Vec3::Z, next + lip, next],
                    STONE,
                    35.,
                );
            }
            let kerb = e * 0.16;
            let lift = Vec3::Z * 0.125;
            m.face(
                [u - kerb, v - kerb, v - kerb + lift, u - kerb + lift],
                STONE,
                30.,
            );
            m.face(
                [u - kerb + lift, v - kerb + lift, v + lift, u + lift],
                STONE * 1.4,
                30.,
            );
            if x < 115. {
                for (offset, height, c, kind) in
                    [(0.51, 0.16, DARK, 2.), (0.49, 0.014, LAMP * 0.62, 8.)]
                {
                    let start = u - e * (if kind == 8. { 0.037 } else { 0.03 }) + Vec3::Z * offset;
                    let stop = start + v - u;
                    let dz = Vec3::Z * height;
                    m.face([start, stop, stop + dz, start + dz], c, kind);
                }
            }
        }
    }
    // Stone headwall and projecting bronze edge conceal the soil cover.
    m.slab(
        Vec3::new(78., -1., 1.98),
        Vec3::new(1.5, 9.5, 3.56),
        0.,
        STONE * 0.23,
        35.,
    );
    m.slab(
        Vec3::new(78.8, -1., -1.2),
        Vec3::new(1.38, 6.35, 0.40),
        0.,
        DARK,
        2.,
    );
    // Keep the headwall continuous. The light is tucked under the lintel.
    m.slab(
        Vec3::new(79.16, -1., -1.601),
        Vec3::new(0.035, 5.74, 0.014),
        0.,
        LAMP,
        8.,
    );
    // A continuous timber soffit returns under the stone lintel.
    for j in 0..43 {
        m.slab(
            Vec3::new(77.9, -3.94 + 0.14 * j as f32, -1.603),
            Vec3::new(2.39, 0.093, 0.039),
            0.,
            ASH,
            1.,
        );
    }
    for j in 0..11 {
        let x = 60.7 + 1.5 * j as f32;
        m.slab(
            Vec3::new(x, -1., -1.6),
            Vec3::new(0.065, 6., 0.045),
            0.,
            DARK,
            2.,
        );
    }
    for y in [-3., 1.] {
        m.slab(
            Vec3::new(69.5, y, -1.65),
            Vec3::new(18.9, 0.042, 0.019),
            0.,
            LAMP,
            8.,
        );
    }
    for j in 0..15 {
        m.slab(
            Vec3::new(
                79. + j as f32 * 0.029,
                -0.36,
                ramp(79. + j as f32 * 0.029).1 + 0.004,
            ),
            Vec3::new(0.016, 5.49, 0.014),
            0.,
            DARK * 0.18,
            2.,
        );
    }
    // Carry the inset kerb light into the south aisle with a shallow bend.
    for j in 0..24 {
        let point = |t: f32| {
            Vec3::new(
                60. - 8. * t,
                -3.79 - 2.78 * t * t * (3. - 2. * t),
                FLOOR + 0.004,
            )
        };
        let a = point(j as f32 / 24.);
        let b = point((j + 1) as f32 / 24.);
        m.face(
            [a, b, b - Vec3::Y * 0.026, a - Vec3::Y * 0.026],
            LAMP * 0.46,
            8.,
        );
    }
    hall(m);
}

fn hall(m: &mut Mesh<'_>) {
    // Keep the south drive through to the glass garage clear of the column row.
    for (y, dir) in [(-0.57, 1.), (10.61, -1.), (11.45, 1.)] {
        for j in 0..9 {
            let x = 32.56 + 2.56 * j as f32;
            m.slab(
                Vec3::new(x, y + dir * 2.49, FLOOR + 0.006),
                Vec3::new(0.054, 4.98, 0.012),
                0.,
                PAINT,
                2.,
            );
            if j < 8 {
                // One low chamfered granite stop between each pair of lines.
                let center = Vec3::new(x + 1.28, y + dir * 0.87, FLOOR);
                let a = Vec3::X * 0.83;
                let profile = [
                    (-0.093, 0.),
                    (-0.093, 0.047),
                    (-0.047, 0.088),
                    (0.047, 0.088),
                    (0.093, 0.047),
                    (0.093, 0.),
                ]
                .map(|(dy, z)| center + Vec3::new(0., dy, z));
                for span in profile.windows(2) {
                    let (p, q) = (span[0], span[1]);
                    m.face([p - a, p + a, q + a, q - a], STONE, 30.);
                }
                for end in [-a, a] {
                    for j in [1, 3] {
                        m.face(
                            [
                                profile[0] + end,
                                profile[j] + end,
                                profile[j + 1] + end,
                                profile[j + 2] + end,
                            ],
                            STONE,
                            30.,
                        );
                    }
                }
            }
        }
    }
    m.slab(
        Vec3::new(45., -6.82, FLOOR + 0.005),
        Vec3::new(26., 0.08, 0.01),
        0.,
        PAINT,
        2.,
    );
    for j in 0..5 {
        m.slab(
            Vec3::new(32. + 6.5 * j as f32, -8., FLOOR + 0.005),
            Vec3::new(0.08, 2.4, 0.01),
            0.,
            PAINT,
            2.,
        );
    }
    // Pedestrian spine along the west edge, returning through the existing
    // garage opening south of C-F12 to the reception lift and stairs.
    let stone = Vec3::new(0.31, 0.285, 0.25);
    for (x, y, w, d) in [
        (31.73, 10., 1.26, 22.9),
        (29.26, -1.96, 6.18, 0.97),
        (26.79, 6.31, 1.24, 15.57),
        (25., 14.3, 2.4, 1.15),
    ] {
        m.slab(
            Vec3::new(x, y, FLOOR + 0.009),
            Vec3::new(w, d, 0.016),
            0.,
            stone,
            30.,
        );
    }
    // The warm reveal turns the corner onto the pedestrian route.
    for j in 0..181 {
        let y = 0.03 + 0.128 * j as f32;
        if y > 5. && y < 17.6 {
            continue;
        }
        m.slab(
            Vec3::new(30.995, y, -1.72),
            Vec3::new(0.102, 0.079, 4.15),
            0.,
            ASH,
            1.,
        );
    }
    for y in [-6.17, -0.27] {
        m.slab(
            Vec3::new(30.91, y, -1.67),
            Vec3::new(0.21, 0.19, 4.34),
            0.,
            DARK,
            2.,
        );
        m.slab(
            Vec3::new(31.019, y, -1.84),
            Vec3::new(0.012, 0.018, 4.02),
            0.,
            LAMP,
            8.,
        );
    }
    // Short brass stair inlay at eye height, matching the lift pictograms upstairs.
    for step in 0..4 {
        let y = 0.72 + step as f32 * 0.095;
        let z = FLOOR + 1.42 + step as f32 * 0.081;
        m.slab(
            Vec3::new(31.06, y, z),
            Vec3::new(0.018, 0.118, 0.023),
            0.,
            PAINT,
            0.,
        );
        if step > 0 {
            m.slab(
                Vec3::new(31.06, y - 0.048, z),
                Vec3::new(0.018, 0.022, 0.082),
                0.,
                PAINT,
                0.,
            );
        }
    }
    // Narrow oak fins above a recessed stone plinth. Keep all four corners clear.
    for x in [38.7, 46.9, 55.1] {
        for y in [-1., 11.] {
            let c = Vec3::new(x, y, 0.);
            m.slab(
                c - Vec3::Z * 5.24,
                Vec3::new(0.56, 0.61, 0.77),
                0.,
                STONE * 0.91,
                30.,
            );
            m.slab(
                c - Vec3::Z * 5.22,
                Vec3::new(0.53, 0.58, 0.022),
                0.,
                BRONZE,
                0.,
            );
            m.slab(
                c - Vec3::Z * 1.57,
                Vec3::new(0.49, 0.54, 3.65),
                0.,
                DARK,
                2.,
            );
            for side in [-1., 1.] {
                for j in -3..=3 {
                    let offset = j as f32 * 0.073;
                    for (dx, dy, w, d) in [
                        (side * 0.261, offset, 0.042, 0.052),
                        (offset, side * 0.287, 0.052, 0.043),
                    ] {
                        m.slab(
                            c + Vec3::new(dx, dy, -1.70),
                            Vec3::new(w, d, 3.49),
                            0.,
                            ASH,
                            1.,
                        );
                    }
                }
            }
        }
    }
    // Dark acoustic lining and timber battens run along the bays.
    m.slab(
        Vec3::new(45.25, 7.25, -1.51),
        Vec3::new(29.45, 33.45, 0.10),
        0.,
        DARK,
        2.,
    );
    for j in 0..230 {
        let y = -9.37 + 0.145 * j as f32;
        m.slab(
            Vec3::new(45.25, y, -1.61),
            Vec3::new(29.4, 0.084, 0.108),
            0.,
            ASH * 0.78,
            1.,
        );
    }
    for j in 0..6 {
        let y = -6. + j as f32 * 5.4;
        m.slab(
            Vec3::new(45.25, y, -1.69),
            Vec3::new(29.36, 0.162, 0.056),
            0.,
            DARK,
            2.,
        );
        m.slab(
            Vec3::new(45.25, y, -1.747),
            Vec3::new(28.8, 0.038, 0.01),
            0.,
            LAMP * 1.75,
            8.,
        );
    }
    for side in [-1., 1.] {
        let y = 7.25 + side * 16.39;
        m.slab(
            Vec3::new(45.25, y, -5.83),
            Vec3::new(29., 0.14, 0.18),
            0.,
            DARK,
            2.,
        );
        m.slab(
            Vec3::new(45.25, y - side * 0.071, -5.855),
            Vec3::new(29., 0.015, 0.016),
            0.,
            LAMP * 0.6,
            8.,
        );
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn facing_clears_the_light_rail() {
        let mut v = Vec::new();
        let mut i = Vec::new();
        for side in [-1., 0., 1.] {
            v.clear();
            i.clear();
            facing(
                &mut Mesh {
                    v: &mut v,
                    i: &mut i,
                    base: 0,
                },
                side,
            );
            assert!(!i.is_empty());
            for vertex in v.chunks_exact(48) {
                let data: [f32; 12] = bytemuck::pod_read_unaligned(vertex);
                assert!(data.iter().all(|x| x.is_finite()));
                let depth = if side == 0. {
                    data[0] - 78.75
                } else {
                    2.97 - side * (data[1] - ramp(data[0]).0)
                };
                assert!((-0.00001..0.03).contains(&depth));
            }
        }
    }

    #[test]
    fn slab_and_ramp_meet_both_road_datums() {
        assert_eq!(ramp(60.), (-1., FLOOR));
        assert_eq!(ramp(75.).0, -1.);
        assert_eq!(ramp(100.).0, 3.);
        assert_eq!(ramp(128.), (8., road(128.).1));
        for j in 0..136 {
            let x = 60. + 0.5 * j as f32;
            let (y, z) = ramp(x);
            let (next, h) = ramp(x + 0.5);
            assert!((0.0..=0.12).contains(&((h - z) / 0.5_f32.hypot(next - y))));
            if x <= 79.5 {
                assert!(
                    -1.73 - z > 2.30,
                    "light rail intersects test envelope at {x}"
                );
            }
            if (78.0..123.).contains(&x) {
                assert!(road(x).0 - y > 6.0, "surface road meets trench at {x}");
            }
        }
    }
}
