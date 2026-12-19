//! E2 drive, following site.features.garage_ramp and the WP-E wall opening.
use super::{Mesh, road};
use glam::Vec3;

const FLOOR: f32 = -6.01;
const STONE: Vec3 = Vec3::new(0.155, 0.148, 0.131);
const DARK: Vec3 = Vec3::new(0.032, 0.031, 0.029);
const LAMP: Vec3 = Vec3::new(5., 3.65, 2.1);
const PAINT: Vec3 = Vec3::new(0.73, 0.65, 0.49);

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

// A square P on the approach and a smaller one at the portal.
// Sign coordinates run across the face as seen driving west.
fn sign(m: &mut Mesh<'_>, x: f32, y: f32, z: f32, s: f32) {
    let mut bar = |u: f32, h: f32, w: f32, t: f32, depth: f32, c: Vec3, k: f32| {
        m.slab(
            Vec3::new(x + depth, y + s * u, z + s * (h + t * 0.5)),
            Vec3::new(0.034, s * w, s * t),
            0.,
            c,
            k,
        )
    };
    bar(0., 0., 1., 1., 0., DARK, 2.);
    for (u, h, w, t) in [
        (-0.16, 0., 0.085, 0.64),
        (0.027, 0.28, 0.31, 0.08),
        (0.027, -0.025, 0.31, 0.08),
        (0.19, 0.125, 0.08, 0.28),
    ] {
        bar(u, h, w, t, 0.037, LAMP, 8.);
    }
}

pub(super) fn crest(x: f32, z: f32, side: f32) -> f32 {
    if x <= 77. {
        return -1.24;
    }
    let end = if side > 0. { 123. } else { 126. };
    let t = ((end - x) / 13.).clamp(0., 1.);
    z + 0.16 + (2.02 - z) * t * t * (3. - 2. * t)
}

pub(super) fn build(m: &mut Mesh<'_>) {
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
                STONE,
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
                for (offset, height, c, kind) in [(0.51, 0.16, DARK, 2.), (0.49, 0.032, LAMP, 8.)] {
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
        STONE,
        35.,
    );
    m.slab(
        Vec3::new(78.8, -1., -1.2),
        Vec3::new(1.38, 6.35, 0.40),
        0.,
        DARK,
        2.,
    );
    for j in 0..43 {
        let y = -3.94 + j as f32 * 0.14;
        m.slab(
            Vec3::new(78.92, y, -0.29),
            Vec3::new(0.35, 0.079, 0.92),
            0.,
            Vec3::new(0.23, 0.107, 0.041),
            1.,
        );
    }
    sign(m, 79.14, -1., -0.74, 0.86);
    m.slab(
        Vec3::new(117., 10.28, 3.32),
        Vec3::new(0.28, 1.45, 2.8),
        0.,
        DARK,
        2.,
    );
    sign(m, 117.17, 10.28, 2.58, 1.15);
    for j in 0..10 {
        m.slab(
            Vec3::new(117.16, 9.66 + 0.137 * j as f32, 1.95),
            Vec3::new(0.09, 0.078, 1.03),
            0.,
            Vec3::new(0.19, 0.073, 0.021),
            1.,
        );
    }
    for j in 0..12 {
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
            Vec3::new(18.9, 0.13, 0.04),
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
    // Reflective chevrons on the first column turn drivers toward the clear aisle.
    sign(m, 55.52, -1., -3.87, 1.02);
    for j in 0..3 {
        let y = -1.42 + j as f32 * 0.36;
        for side in [-1., 1.] {
            let a = Vec3::new(55.53, y, -4.91);
            let b = a + Vec3::new(0., 0.27, side * 0.25);
            m.face([a, b, b + Vec3::Y * 0.14, a + Vec3::Y * 0.14], LAMP, 8.);
        }
    }
    m.slab(
        Vec3::new(55.46, -1., -3.23),
        Vec3::new(0.095, 1.46, 2.15),
        0.,
        DARK,
        2.,
    );
    hall(m);
}

fn hall(m: &mut Mesh<'_>) {
    // Keep the south drive through to the glass garage clear of the column row.
    for (y, dir) in [(-0.57, 1.), (10.61, -1.), (11.45, 1.)] {
        for j in 0..9 {
            let x = 32.56 + 2.56 * j as f32;
            m.slab(
                Vec3::new(x, y + dir * 2.49, FLOOR + 0.006),
                Vec3::new(0.083, 4.98, 0.012),
                0.,
                PAINT,
                2.,
            );
            if j < 8 {
                for off in [0.62, 1.94] {
                    m.slab(
                        Vec3::new(x + off, y + dir * 0.87, FLOOR + 0.11),
                        Vec3::new(0.63, 0.18, 0.11),
                        0.,
                        DARK,
                        2.,
                    );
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
    let ochre = Vec3::new(0.57, 0.33, 0.103);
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
            ochre,
            2.,
        );
    }
    let timber = Vec3::new(0.29, 0.128, 0.046);
    for j in 0..36 {
        m.slab(
            Vec3::new(31.05, 0.02 + 0.124 * j as f32, -1.57),
            Vec3::new(0.16, 0.08, 4.43),
            0.,
            timber,
            1.,
        );
    }
    for y in [-6.12, -0.25] {
        m.slab(
            Vec3::new(30.96, y, -1.54),
            Vec3::new(0.26, 0.38, 4.46),
            0.,
            DARK,
            2.,
        );
        m.slab(
            Vec3::new(31.10, y, -1.72),
            Vec3::new(0.025, 0.041, 4.1),
            0.,
            LAMP,
            8.,
        );
    }
    // Recessed arrow and stair pictogram facing the parking rows.
    m.slab(
        Vec3::new(31.17, 2.05, -3.31),
        Vec3::new(0.09, 2.3, 1.25),
        0.,
        DARK,
        2.,
    );
    for j in 0..4 {
        m.slab(
            Vec3::new(31.23, 2.14 + j as f32 * 0.21, -4.2 + j as f32 * 0.19),
            Vec3::new(0.026, 0.22, 0.083),
            0.,
            LAMP,
            8.,
        );
    }
    m.slab(
        Vec3::new(31.23, 1.57, -3.86),
        Vec3::new(0.026, 0.72, 0.083),
        0.,
        LAMP,
        8.,
    );
    for side in [-1., 1.] {
        let a = Vec3::new(31.24, 1.12, -3.9);
        let b = a + Vec3::new(0., 0.33, side * 0.33);
        m.face([a, b, b + Vec3::Y * 0.12, a + Vec3::Y * 0.12], LAMP, 8.);
    }
    for x in [38.7, 46.9, 55.1] {
        for y in [-1., 11.] {
            m.slab(
                Vec3::new(x, y, -4.63),
                Vec3::new(0.66, 0.66, 1.38),
                0.,
                DARK,
                2.,
            );
            for z in [-4.62, -4.47] {
                m.slab(
                    Vec3::new(x, y, z),
                    Vec3::new(0.68, 0.68, 0.072),
                    0.,
                    Vec3::new(0.73, 0.31, 0.068),
                    2.,
                );
            }
        }
    }
    for j in 0..6 {
        let y = -6. + j as f32 * 5.4;
        m.slab(
            Vec3::new(45.25, y, -1.51),
            Vec3::new(29., 0.21, 0.39),
            0.,
            DARK,
            2.,
        );
        for k in 0..5 {
            let x = 33.65 + 5.8 * k as f32;
            m.slab(
                Vec3::new(x, y, -1.91),
                Vec3::new(4.9, 0.124, 0.047),
                0.,
                LAMP,
                8.,
            );
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;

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
