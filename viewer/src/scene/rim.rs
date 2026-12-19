use super::{Mat4, Vec3, instance};

// Candidate planting cells on the finished 1 m site grid. The cells
// exclude cuttings, paths, structures and water. Heights come from the
// terrain vertices in landscape.bin, including after a grade change.
const SPRUCE: &[(i32, i32, f32)] = &[
    // Keep the spruce skirt beyond the west rail of the running bridge.
    (-10, 37, 0.534),
    (-9, 37, 0.254),
    (-10, 40, 0.232),
    (-9, 43, 0.413),
    (-13, 46, 0.63),
    (-12, 52, 0.481),
    (-14, 58, 0.352),
    (-12, 64, 0.422),
    (-13, 70, 0.492),
    (5, 34, 0.28),
    (4, 37, 0.22),
    (2, 40, 0.44),
    (1, 43, 1.1),
    (4, 46, 0.829),
    (1, 49, 0.948),
    (2, 52, 0.785),
    (3, 61, 0.448),
    (-14, 80, 0.548),
    (-18, 85, 0.771),
    (-18, 105, 0.605),
    (-16, 115, 1.52),
    (-20, 115, 0.582),
    (-16, 135, 0.83),
];
const BUSH: &[(i32, i32, f32)] = &[
    (-10, 36, 1.71),
    (-9, 37, 1.8),
    (-8, 37, 0.84),
    (-10, 40, 1.58),
    (-9, 43, 1.81),
    (1, 40, 1.72),
    (2, 40, 1.1),
    (4, 37, 1.49),
];

const SAPLING: &[(i32, i32, f32)] = &[
    (-12, 28, 1.12),
    (-11, 31, 0.83),
    (-9, 40, 0.52),
    (-11, 43, 1.07),
    (4, 40, 1.15),
    (6, 34, 0.47),
];

#[derive(Default)]
pub(super) struct Rim {
    trees: [Option<Mat4>; SPRUCE.len()],
    pub(super) entrance: super::arrival::Trees,
    pub(super) shrubs: [Option<Mat4>; BUSH.len()],
    pub(super) saplings: [Option<Mat4>; SAPLING.len()],
    used: [[bool; 3]; 2],
}
impl Rim {
    pub(super) fn sample(&mut self, terrain: &[u8]) {
        for v in terrain.chunks_exact(48) {
            let [x, y, z]: [f32; 3] = bytemuck::pod_read_unaligned(&v[..12]);
            if !(-20.5..=6.5).contains(&x) || !(27.5..=136.5).contains(&y) || z < 0. {
                continue;
            }
            for (cells, slots, turn) in [
                (SPRUCE, self.trees.as_mut_slice(), 2.4),
                (BUSH, self.shrubs.as_mut_slice(), 1.73),
                (SAPLING, self.saplings.as_mut_slice(), 1.92),
            ] {
                for (j, &(a, b, scale)) in cells.iter().enumerate() {
                    if x == a as f32 + 0.5 && y == b as f32 + 0.5 {
                        slots[j] = Some(Mat4::from_scale_rotation_translation(
                            Vec3::splat(scale),
                            glam::Quat::from_rotation_z(j as f32 * turn),
                            Vec3::new(x, y, z - 0.04),
                        ));
                    }
                }
            }
        }
    }
    // site.crown emits a trunk radius of 0.012 times the height.
    // Match the same three spruce prototypes for main and reflected views,
    // once each even when a model is split into multiple quadrants.
    pub(super) fn extend(
        &mut self,
        kind: u32,
        stem: [f32; 12],
        mid: Vec3,
        half: Vec3,
        instances: &mut Vec<(Mat4, Vec3, Vec3)>,
    ) {
        let height = (stem[0] / 0.012).round() as usize;
        if stem[6] >= 0.12 || !(14..=16).contains(&height) {
            return;
        }
        let used = &mut self.used[(kind - 15) as usize][height - 14];
        if *used {
            return;
        }
        *used = true;
        instances.extend(
            self.entrance
                .for_height(height)
                .map(|m| instance(m, mid, half)),
        );
        instances.extend(
            self.trees
                .iter()
                .skip(height - 14)
                .step_by(3)
                .flatten()
                .map(|&m| instance(m, mid, half)),
        );
    }
}

// Arching shoots along the joints. Join each curled blade to a tapered
// stem with a short petiole. One mesh per colony, instanced.
pub(super) fn scrub_mesh<const TREE: bool, const BIRCH: bool, const STEPS: u32>(
    verts: &mut Vec<u8>,
    indices: &mut Vec<u8>,
) {
    let start = verts.len();
    let mut shoots = Vec::new();
    // Use the same ring at both ends of a joint, including bends where
    // crossing ribbons used to separate near the camera.
    let mut stem = |points: &[(Vec3, f32)], colour: Vec3, sides: u32| {
        let mut axis = (points[1].0 - points[0].0)
            .normalize()
            .any_orthonormal_vector();
        for (i, &(center, radius)) in points.iter().enumerate() {
            let prev = points[i.saturating_sub(1)].0;
            let next = points[(i + 1).min(points.len() - 1)].0;
            let tangent = (next - prev).normalize();
            let side = tangent.cross(axis).normalize();
            axis = side.cross(tangent);
            let base = ((verts.len() - start) / 48) as u32;
            for j in 0..sides {
                let (s, c) = (j as f32 * std::f32::consts::TAU / sides as f32).sin_cos();
                let n = axis * c + side * s;
                let p = center + n * radius;
                let col = colour * (0.84 + 0.27 * i as f32 / (points.len() - 1) as f32);
                let v = [
                    p.x, p.y, p.z, n.x, n.y, n.z, col.x, col.y, col.z, 0.76, 0., 3.,
                ];
                verts.extend_from_slice(bytemuck::bytes_of(&v));
                if i > 0 {
                    let u = base + j;
                    let v = base + (j + 1) % sides;
                    indices.extend_from_slice(bytemuck::bytes_of(&[
                        u - sides,
                        v - sides,
                        u,
                        u,
                        v - sides,
                        v,
                    ]));
                }
            }
        }
    };
    let trunk = |h: f32| Vec3::new(0.09 * h + 0.041 * (h * 2.1).sin(), 0.035 * h, h);
    if TREE {
        let bole: [_; 21] = std::array::from_fn(|k| {
            let h = k as f32 * 0.2;
            (trunk(h), 0.053 - 0.011 * h)
        });
        stem(&bole, Vec3::new(0.19, 0.155, 0.109), 8);
    }
    for j in 0..if TREE { 31 } else { 9 } {
        let a = 2.4 * j as f32;
        let dir = Vec3::new(a.cos(), a.sin(), 0.);
        let side = Vec3::Z.cross(dir);
        let root_h = if BIRCH {
            1.51 + j as f32 * 0.079 + 0.13 * (a * 0.74).sin()
        } else if TREE {
            0.6 + j as f32 * 0.108
        } else {
            0.
        };
        let anchor = trunk(root_h);
        let reach = if BIRCH {
            (1.19 - 0.45 * (root_h - 2.25).max(0.)) * (1. + 0.31 * (1.7 * a).cos())
        } else if TREE {
            (1.37 - 0.15 * root_h) * (1. + 0.37 * (1.7 * a).cos())
        } else {
            0.32 + 0.23 * (1.7 * a).cos()
        };
        let height = 0.46 + 0.25 * (2.3 * a).sin();
        let branch: [_; 13] = std::array::from_fn(|k| {
            let t = k as f32 / 12.;
            let tip = anchor
                + dir * (t * reach)
                + Vec3::Z * (height * t - if BIRCH { 0.51 } else { 0.74 } * reach * t * t * t)
                + side * (0.027 * (7. * t + a).sin() * (t * 12.).min(1.));
            let width = (0.0046 - 0.0034 * t) * if TREE { 2.1 } else { 1. };
            (tip, width)
        });
        stem(&branch, Vec3::new(0.082, 0.052, 0.024), 5);
        for (k, &(tip, _)) in branch.iter().enumerate().skip(3) {
            let t = k as f32 / 12.;
            let twig = if k % 2 == 0 { side } else { -side };
            let nodes: [_; 8] = std::array::from_fn(|l| {
                let f = l as f32 / 7.;
                let node =
                    tip + (twig * 0.41 + dir * 0.23) * f + Vec3::Z * (0.21 * f - 0.36 * f * f);
                (node, 0.003 - 0.002 * f)
            });
            if TREE {
                stem(&nodes, Vec3::new(0.078, 0.062, 0.018), 4);
            }
            for (l, &(node, _)) in nodes.iter().take(if TREE { 8 } else { 1 }).enumerate() {
                let b = k as f32 * 2.42 + a + 2.61 * l as f32;
                let leaf = dir * b.cos() + side * b.sin();
                let length = (0.084 + 0.023 * (3.1 * b).sin()) * if BIRCH { 0.89 } else { 1. };
                let axis = leaf * length + Vec3::Z * (0.041 * b.sin() + 0.009);
                let across =
                    Vec3::Z.cross(leaf) * length * 0.348 + Vec3::Z * (0.013 * (a + b).sin());
                let age = (3. * b).sin();
                let base = Vec3::new(
                    0.086 + 0.030 * age,
                    0.151 + 0.024 * age,
                    0.029 - 0.005 * age,
                ) * (0.62 + t * 0.43 + 0.22 * (1.71 * b).cos());
                let tip = node + axis * 0.124 + Vec3::Z * 0.005;
                if STEPS == 8 {
                    stem(
                        &[(node, 0.0011), (tip, 0.00062)],
                        Vec3::new(0.11, 0.10, 0.022),
                        3,
                    );
                }
                shoots.push(Blade {
                    origin: tip,
                    axis: axis * 0.91,
                    across: across * if STEPS == 4 { 1.06 } else { 1. },
                    colour: base,
                    phase: b,
                });
            }
        }
    }

    blades::<STEPS>(verts, indices, start, shoots);
}

pub(super) struct Blade {
    pub(super) origin: Vec3,
    pub(super) axis: Vec3,
    pub(super) across: Vec3,
    pub(super) colour: Vec3,
    pub(super) phase: f32,
}

// Each tussock has a common root. Short outer blades fall over the
// bank while the taller central leaves reach up through the litter.
pub(super) fn tussock(verts: &mut Vec<u8>, indices: &mut Vec<u8>) {
    let base = verts.len();
    for j in 0..24u32 {
        // Decorrelate length and lean from the golden-angle sequence.
        let key = j.wrapping_mul(0x9e3779b9).wrapping_add(17);
        let seed = (key ^ (key >> 16)).wrapping_mul(0x846ca68b);
        let a = 2.4 * j as f32;
        let out = Vec3::new(a.cos(), a.sin(), 0.);
        let side = Vec3::Z.cross(out);
        let spread = 1.24 * (seed >> 24) as f32 / 255.;
        let green = Vec3::new(0.104, 0.15, 0.035);
        let straw = Vec3::new(0.188, 0.145, 0.066);
        let color = if j % 6 == 0 { straw } else { green }
            * (0.65 + 0.65 * ((seed >> 8) & 255) as f32 / 255.);
        let length = 0.13 + 0.19 * ((seed >> 16) & 255) as f32 / 255.;
        let width = 0.002 + 0.0027 * (seed & 255) as f32 / 255.;
        // Straight inner blades need fewer segments than the arched fringe.
        let steps = if seed >> 24 < 155 { 2 } else { 3 };
        let offset = ((verts.len() - base) / 48) as u32;
        for k in 0..=steps {
            let t = k as f32 / steps as f32;
            let axis = out * (0.24 + 1.56 * t * spread) + Vec3::Z * (1. - 2.55 * t * t * spread);
            let point = length
                * (out * (0.24 * t + 0.78 * t * t * spread)
                    + Vec3::Z * (t - 0.85 * t * t * t * spread));
            let normal = axis.cross(side).normalize();
            for sign in [-1., 1.] {
                let u = sign * (1. - t * t);
                let p = point + side * (u * width);
                let n = (normal + side * (0.37 * u)).normalize();
                let rgb = color * (0.32 + 0.86 * t);
                let v = [p.x, p.y, p.z, n.x, n.y, n.z, rgb.x, rgb.y, rgb.z, u, t, 10.];
                verts.extend_from_slice(bytemuck::bytes_of(&v));
                if k == steps {
                    break;
                }
            }
        }
        for k in 0..2 * steps - 1 {
            let i = offset + k;
            let tri = if k % 2 == 0 {
                [i, i + 1, i + 2]
            } else {
                [i + 1, i, i + 2]
            };
            indices.extend_from_slice(bytemuck::cast_slice(&tri));
        }
    }
}

// Short branching evergreen shoots for shaded pockets in the arrival beds.
// A folded blade keeps a stable central rib even at three segments.
pub(super) fn groundcover(verts: &mut Vec<u8>, indices: &mut Vec<u8>) {
    let start = verts.len();
    let mut leaves = Vec::new();
    for j in 0..11 {
        let a = j as f32 * 2.4;
        let out = Vec3::new(a.cos(), a.sin(), 0.);
        let across = Vec3::Z.cross(out);
        let reach = 0.123 + 0.072 * (a * 2.3).cos();
        let high = 0.227 - reach * 0.51 + 0.025 * (a * 3.1).sin();
        let mut last = Vec3::ZERO;
        for k in 1..=6 {
            let t = k as f32 / 6.;
            let point = out * reach * t + Vec3::Z * high * t * (1.49 - 0.49 * t);
            let base = ((verts.len() - start) / 48) as u32;
            let n = across.cross(point - last).normalize();
            for q in [last, point] {
                for sign in [-1., 1.] {
                    let p = q + across * sign * 0.0017;
                    let v = [
                        p.x, p.y, p.z, n.x, n.y, n.z, 0.064, 0.041, 0.018, 0.79, 0., 3.,
                    ];
                    verts.extend_from_slice(bytemuck::bytes_of(&v));
                }
            }
            indices.extend_from_slice(bytemuck::bytes_of(&[
                base,
                base + 1,
                base + 2,
                base + 1,
                base + 3,
                base + 2,
            ]));
            last = point;
            let phase = a + 2.24 * k as f32;
            let dir = out * phase.cos() + across * phase.sin();
            let length = 0.054 + 0.013 * (phase * 2.61).sin();
            leaves.push(Blade {
                origin: point,
                axis: dir * length + Vec3::Z * (0.018 + 0.015 * phase.cos()),
                across: Vec3::Z.cross(dir) * length * 0.41 + Vec3::Z * 0.007 * phase.sin(),
                colour: Vec3::new(0.066, 0.126, 0.023) * (0.38 + 0.74 * t + 0.16 * (a * 3.).cos()),
                phase,
            });
        }
    }
    blades::<3>(verts, indices, start, leaves);
}

pub(super) fn plant_mesh(verts: &mut Vec<u8>, indices: &mut Vec<u8>) {
    // Anchor every leaf at the sampled root, even on sloping shelves.
    // Low, arching outer leaves drape over the edge of the shelf.
    let leaves = (0..12).map(|j| {
        let t = j as f32 / 12.;
        let phase = j as f32 * 2.399963;
        let (s, c) = phase.sin_cos();
        let d = Vec3::new(c, s, 0.);
        let size = 0.88 + 0.19 * (phase * 3.11).sin();
        let rise = 0.019 + 0.056 * t + 0.023 * (phase * 1.74).sin();
        let width = 0.021 + 0.007 * (phase * 1.87).cos();
        Blade {
            origin: Vec3::ZERO,
            axis: (d * (0.112 - 0.043 * t) + Vec3::Z * rise) * size,
            across: (Vec3::Z.cross(d) * width + Vec3::Z * (0.008 * c)) * size,
            colour: Vec3::new(0.085, 0.139, 0.024) * (0.55 + t * 0.47 + 0.19 * c),
            phase,
        }
    });
    blades::<6>(verts, indices, verts.len(), leaves);
}

pub(super) fn blades<const STEPS: u32>(
    verts: &mut Vec<u8>,
    indices: &mut Vec<u8>,
    start: usize,
    shoots: impl IntoIterator<Item = Blade>,
) {
    // A curved midrib supports two folded halves. Share a single vertex
    // at each end so the tapered tips never emit zero-area triangles.
    for Blade {
        origin,
        axis,
        across,
        colour,
        phase,
    } in shoots
    {
        let twist = across.length() * 0.4 * (phase * 1.6).cos();
        let fold = across.length() * (0.14 + 0.07 * phase.sin());
        let arch = if STEPS == 6 {
            0.024 + 0.011 * phase.cos()
        } else {
            0.009 + 0.004 * (phase * 2.3).sin()
        };
        let mut prev = [0; 3];
        for j in 0..=STEPS {
            let t = j as f32 / STEPS as f32;
            let (s, c) = (std::f32::consts::PI * t).sin_cos();
            let width = s.max(0.).powf(0.69) * (1.21 - 0.46 * t);
            let mid = origin + axis * t + Vec3::Z * (arch * s - 0.009 * t * t);
            let tangent = axis + Vec3::Z * (arch * std::f32::consts::PI * c - 0.018 * t);
            let edge = across + Vec3::Z * (twist * (t - 0.38));
            let first = ((verts.len() - start) / 48) as u32;
            let mut row = [first; 3];
            for (idx, sign) in [-1_f32, 0., 1.].into_iter().enumerate() {
                if sign != 0. && (j == 0 || j == STEPS) {
                    continue;
                }
                let u = sign * width * (1. + 0.074 * sign * (phase + 4. * t).sin());
                let p = mid + edge * u - Vec3::Z * (fold * u.abs());
                let n = (tangent + Vec3::Z * (twist * u))
                    .cross(edge - Vec3::Z * (1.65 * fold * u))
                    .normalize();
                let rgb = colour * (0.64 + 0.46 * t + 0.065 * u);
                let v = [p.x, p.y, p.z, n.x, n.y, n.z, rgb.x, rgb.y, rgb.z, u, t, 29.];
                row[idx] = ((verts.len() - start) / 48) as u32;
                verts.extend_from_slice(bytemuck::bytes_of(&v));
            }
            if j > 0 {
                for i in 0..2 {
                    let (a, b, c, d) = (prev[i], prev[i + 1], row[i], row[i + 1]);
                    if a != b {
                        indices.extend_from_slice(bytemuck::bytes_of(&[a, c, b]));
                    }
                    if c != d {
                        indices.extend_from_slice(bytemuck::bytes_of(&[b, c, d]));
                    }
                }
            }
            prev = row;
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn main_and_reflection_share_one_root_per_cell() {
        let mut rim = Rim::default();
        for &(x, y, _) in SPRUCE {
            let mut v = [0f32; 12];
            v[0] = x as f32 + 0.5;
            v[1] = y as f32 + 0.5;
            v[2] = 0.86;
            rim.sample(bytemuck::bytes_of(&v));
        }
        // Include a sample at the raised centre of the entrance island.
        let mut sample = [0f32; 12];
        sample[..3].copy_from_slice(&[61.5, 12.5, 0.86]);
        rim.entrance.sample(bytemuck::bytes_of(&sample));
        let mut roots = [vec![], vec![]];
        for (kind, batch) in [15, 16].into_iter().zip(&mut roots) {
            for height in [14, 15, 16, 14] {
                let mut stem = [0.; 12];
                stem[0] = height as f32 * 0.012;
                stem[6] = 0.091;
                rim.extend(kind, stem, Vec3::ZERO, Vec3::ONE, batch);
            }
            assert_eq!(batch.len(), SPRUCE.len() + 1);
            assert_eq!(
                batch
                    .iter()
                    .filter(|(m, _, _)| m.w_axis.x == 62. && m.w_axis.y == 13.)
                    .count(),
                1
            );
            for (m, _, _) in batch {
                assert!((m.w_axis.z - 0.82).abs() < 1e-5);
            }
        }
        assert_eq!(roots[0], roots[1]);
    }

    #[test]
    fn leaves_have_finite_normals_and_local_indices() {
        for mesh in [
            scrub_mesh::<true, false, 8>,
            scrub_mesh::<true, true, 8>,
            scrub_mesh::<true, true, 4>,
            scrub_mesh::<false, false, 8>,
            plant_mesh,
            groundcover,
        ] {
            let mut v = vec![0; 48];
            let mut i = vec![];
            mesh(&mut v, &mut i);
            let len = v.len() / 48 - 1;
            assert!(len > 0);
            assert_eq!(i.len() % 12, 0);
            assert!(
                i.chunks_exact(4)
                    .all(|b| (u32::from_le_bytes(b.try_into().unwrap()) as usize) < len)
            );
            for tri in i.chunks_exact(12) {
                let ids: [u32; 3] = bytemuck::pod_read_unaligned(tri);
                let pts = ids.map(|id| {
                    let offset = 48 + 48 * id as usize;
                    let a: [f32; 12] = bytemuck::pod_read_unaligned(&v[offset..offset + 48]);
                    a
                });
                if pts[0][11] != 29. {
                    continue;
                }
                let [a, b, c] = pts.map(|v| glam::Vec2::new(v[9], v[10]));
                assert!((b - a).perp_dot(c - a).abs() > 1e-6);
                let [a, b, c] = pts.map(|v| Vec3::from_slice(&v[..3]));
                assert!((b - a).cross(c - a).length_squared() > 1e-16);
            }
            for p in v[48..].chunks_exact(48) {
                let a: [f32; 12] = bytemuck::pod_read_unaligned(p);
                if a[11] == 29. {
                    assert!((0.0..=1.0).contains(&a[10]));
                    if a[10] == 0. {
                        assert_eq!(a[9], 0., "petiole must have zero roll weight");
                    }
                }
                assert!(a.into_iter().all(f32::is_finite));
                assert!(Vec3::from_slice(&a[3..]).is_normalized());
            }
        }
    }
}
