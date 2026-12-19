//! Low planting for the arrival garden. Share meshes across all the beds.
use super::{Mat4, Mesh, Quat, Vec3, instance};

#[derive(Default)]
pub(crate) struct Meadow {
    pub(crate) hairgrass: Vec<(Mat4, Vec3, Vec3)>,
    pub(crate) cover: Vec<(Mat4, Vec3, Vec3)>,
    pub(crate) heath: Vec<(Mat4, Vec3, Vec3)>,
}

impl Meadow {
    // Long patches across the slope. Leave breaks at low points for ferns.
    pub(super) fn plant(&mut self, root: Vec3, offset: f32, scale: f32, phase: f32) {
        let along = root.x + 0.29 * root.y;
        let band = (along * 0.98 + offset * 1.72).sin()
            + 0.73 * (root.y * 1.65 - 0.66 * root.x).cos()
            + 0.39 * (root.x * 3.1 + root.y * 2.4).sin();
        let heath = band < -0.53;
        if !heath && band < 0.63 {
            let mat = Mat4::from_scale_rotation_translation(
                Vec3::splat(1.37 * scale),
                Quat::from_rotation_z(phase),
                root - Vec3::Z * 0.014,
            );
            self.cover
                .push(instance(mat, Vec3::Z * 0.11, Vec3::splat(0.28)));
            return;
        }
        let size = scale * (0.79 + 0.21 * band.abs());
        let mat = Mat4::from_scale_rotation_translation(
            Vec3::splat(size),
            Quat::from_rotation_z(phase),
            root - Vec3::Z * 0.018,
        );
        let (batch, radius) = if heath {
            (&mut self.heath, 0.37)
        } else {
            (&mut self.hairgrass, 0.69)
        };
        batch.push(instance(mat, Vec3::Z * radius * 0.5, Vec3::splat(radius)));
    }
}

// Arch each flowering stem away from its clump. The seed head follows
// the same tangent and breaks into successively shorter side branches.
pub(crate) fn hairgrass(v: &mut Vec<u8>, i: &mut Vec<u8>) {
    let mut mesh = Mesh {
        base: v.len(),
        v,
        i,
    };
    for j in 0..25 {
        let a = j as f32 * 2.4;
        let out = Vec3::new(a.cos(), a.sin(), 0.);
        let side = Vec3::Z.cross(out);
        let spread = 0.23 + 0.29 * (0.5 + 0.5 * (a * 1.47).sin());
        let height = 0.59 + 0.13 * (a * 2.26).cos();
        let axis =
            |t: f32| out * (spread * t * t) + Vec3::Z * (height * t - spread * 0.86 * t * t * t);
        let straw = Vec3::new(0.47, 0.336, 0.162) * (0.86 + 0.25 * (a * 3.1).sin());
        let leaf = Vec3::new(0.12, 0.147, 0.032);
        let mut p = axis(0.);
        for step in 1..=7 {
            let t = step as f32 / 7.;
            let q = axis(t);
            let width = side * (0.0011 + 0.002 * (1. - t));
            mesh.face(
                [p - width, p + width, q + width, q - width],
                leaf.lerp(straw, t * t),
                10.,
            );
            if step >= 5 {
                for s in [-1., 1.] {
                    let tip = p
                        + (q - p) * 0.87
                        + side * s * (0.042 - 0.036 * t)
                        + out * (0.012 * (a * t).sin());
                    let wing = (out + side * s) * (0.0038 - 0.0023 * t);
                    mesh.face(
                        [
                            p - wing * 0.3,
                            p + wing * 0.3,
                            tip + wing * 0.43,
                            tip - wing * 0.43,
                        ],
                        straw * 1.25,
                        10.,
                    );
                }
            }
            p = q;
        }
    }
}

pub(crate) fn heath(v: &mut Vec<u8>, i: &mut Vec<u8>) {
    let mut mesh = Mesh {
        base: v.len(),
        v,
        i,
    };
    for j in 0..24 {
        let a = 2.4 * j as f32;
        let out = Vec3::new(a.cos(), a.sin(), 0.);
        let side = Vec3::Z.cross(out);
        let reach = 0.16 + 0.12 * (a * 3.64).cos();
        let high = 0.35 - 0.48 * reach + 0.054 * (a * 2.14).sin();
        let green = Vec3::new(0.048, 0.065, 0.022) * (0.88 + 0.36 * (a * 1.56).cos());
        let bloom = Vec3::new(0.184, 0.104, 0.145) * (1. + 0.33 * (a * 1.77).sin());
        let mut p = Vec3::ZERO;
        let sway = 0.08 * (a * 1.45).sin();
        for k in 1..=7 {
            let t = k as f32 / 7.;
            let q = out * (reach * t * (1.67 - 0.67 * t))
                + side * (sway * t * t)
                + Vec3::Z * (high * t);
            let bud = k >= 5 && j % 4 != 0;
            let half = side * (0.002 + 0.006 * (1. - t));
            mesh.face(
                [p - half, p + half, q + half * 0.62, q - half * 0.62],
                green * (0.52 + t),
                3.,
            );
            if bud {
                // Short alternating racemes narrow towards the growing tip.
                for b in 0..3 {
                    let phase = 2.4 * (k * 3 + b) as f32;
                    let radial = side * phase.cos() + out * phase.sin();
                    let base = p.lerp(q, b as f32 / 3.);
                    let r = (1.64 - t) * (0.9 + 0.22 * (phase + a).sin());
                    let tip = base + radial * (0.012 * r) + Vec3::Z * (0.016 * r);
                    let w = Vec3::Z.cross(radial) * (0.0062 * r);
                    mesh.face(
                        [base - w * 0.54, base + w * 0.54, tip + w, tip - w],
                        bloom * (0.82 + 0.41 * t + 0.19 * phase.cos()),
                        3.,
                    );
                }
            } else {
                let r = p + (side * if k % 2 == 0 { 1. } else { -1. } + Vec3::Z) * 0.032;
                let w = out * 0.011;
                mesh.face([p - w * 0.32, p + w * 0.32, r + w, r - w], green * 1.4, 3.);
            }
            p = q;
        }
    }
}
