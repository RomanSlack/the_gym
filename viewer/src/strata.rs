//! Convex outcrops in the upper plunge reach. Distances are metres.
use glam::Vec3;

// Each joint clips the faces left by earlier cuts. Use the same polygon
// for the visible mesh, the shadow passes and the particle collision bed.
fn faces(planes: &[(Vec3, f32)], mut emit: impl FnMut(&[Vec3], Vec3)) {
    for (i, &(axis, d)) in planes.iter().enumerate() {
        let n = axis.normalize();
        let centre = axis * (d / axis.length_squared());
        let x = n.any_orthonormal_vector() * 32.;
        let y = n.cross(x);
        let mut face = vec![
            centre - x - y,
            centre + x - y,
            centre + x + y,
            centre - x + y,
        ];
        let mut next = Vec::new();
        for (j, &(a, h)) in planes.iter().enumerate() {
            if i == j || face.is_empty() {
                continue;
            }
            next.clear();
            let mut p = *face.last().unwrap();
            let mut u = a.dot(p) - h;
            for &q in &face {
                let v = a.dot(q) - h;
                if (u <= 0.) != (v <= 0.) {
                    next.push(p.lerp(q, u / (u - v)));
                }
                if v <= 0. {
                    next.push(q);
                }
                p = q;
                u = v;
            }
            std::mem::swap(&mut face, &mut next);
        }
        if face.len() >= 3 {
            emit(&face, n);
        }
    }
}

fn sample(key: u32) -> f32 {
    let x = key.wrapping_mul(747796405).wrapping_add(2891336453);
    let y = ((x >> ((x >> 28) + 4)) ^ x).wrapping_mul(277803737);
    ((y >> 22) ^ y) as f32 / 4294967296.
}

fn mass(centre: Vec3, cuts: &[(Vec3, f32)], gain: f32, emit: &mut impl FnMut(&[Vec3], Vec3, f32)) {
    faces(cuts, |face, n| {
        let points: Vec<_> = face.iter().map(|p| centre + *p).collect();
        emit(&points, n, gain);
    });
}

// Break an exposed face along oblique joints. Each piece retreats
// independently into the intact bed. Never displace a vertex by noise.
fn fracture(
    centre: Vec3,
    cuts: &mut Vec<(Vec3, f32)>,
    key: u32,
    depth: u32,
    gain: f32,
    emit: &mut impl FnMut(&[Vec3], Vec3, f32),
) {
    let (normal, limit) = cuts[0];
    let direction = normal.normalize();
    let mut min = Vec3::splat(f32::INFINITY);
    let mut max = -min;
    let mut corners = Vec::new();
    faces(cuts, |face, n| {
        if n.dot(direction) > 0.9999 {
            corners.extend_from_slice(face);
        }
        for &p in face {
            min = min.min(p);
            max = max.max(p);
        }
    });
    let span = max - min;
    let size = span.max_element();
    if size <= 0. {
        return;
    }
    if corners.is_empty() || depth == 0 || size < 0.27 || (depth < 4 && sample(key) < 0.14) {
        // Clip the exposed tips where three or more planes meet.
        let count = cuts.len();
        // Spall long edges between the exposed facets. Keep the
        // original planes over their interiors and all contact surfaces.
        for j in 0..corners.len() {
            let a = corners[j];
            let b = corners[(j + 1) % corners.len()];
            let length = a.distance(b);
            if length < 0.17 {
                continue;
            }
            let mut edge = direction;
            for &(axis, h) in &cuts[1..count] {
                if (axis.dot(a) - h).abs() < 0.0001 && (axis.dot(b) - h).abs() < 0.0001 {
                    edge += axis.normalize() * (0.43 + 1.12 * sample(key + j as u32 + 7));
                }
            }
            if edge.dot(direction) > 0.12 && edge.cross(direction).length_squared() > 0.04 {
                let loss = (0.012 + 0.066 * sample(key + j as u32 + 19)) * length.min(1.);
                let cut = edge.normalize()
                    + (b - a) / length * (0.052 * (sample(key + j as u32 + 21) - 0.5));
                cuts.push((cut, cut.dot((a + b) * 0.5) - loss));
            }
        }
        for (j, p) in corners.into_iter().enumerate() {
            let mut edge = Vec3::ZERO;
            for &(a, h) in &cuts[..count] {
                if (a.dot(p) - h).abs() < 0.0001 {
                    edge += a.normalize();
                }
            }
            let depth = (0.017 + 0.10 * sample(key.wrapping_add(j as u32))) * size.min(1.);
            cuts.push((edge, edge.dot(p) - depth * edge.length()));
        }
        // A cross joint may be exposed even when the front is buried.
        // Shave one end of long ridges. The extra plane lies between
        // its two neighbours and runs out along their common edge.
        let mut flakes = Vec::new();
        faces(cuts, |face, n| {
            if n.dot(direction) < 0.22 {
                return;
            }
            let mut a = *face.last().unwrap();
            for &b in face {
                let len = a.distance(b);
                if len > 0.38 {
                    for (j, &(axis, limit)) in cuts.iter().enumerate() {
                        let adj = axis.normalize();
                        let cos = adj.dot(n);
                        if !(-0.27..0.83).contains(&cos)
                            || (axis.dot(a) - limit).abs() > 0.0001
                            || (axis.dot(b) - limit).abs() > 0.0001
                        {
                            continue;
                        }
                        let seed = key.wrapping_add(79 * j as u32);
                        let depth = (0.007 + 0.029 * sample(seed)) * len.min(1.);
                        let run = len * (0.48 + 0.62 * sample(seed.wrapping_add(1)));
                        let weight = 0.39 + 1.37 * sample(seed.wrapping_add(2));
                        let cut = (n + weight * adj).normalize() + (a - b) * (depth / (len * run));
                        flakes.push((cut, cut.dot(a) - depth));
                        break;
                    }
                }
                a = b;
            }
        });
        cuts.extend(flakes);
        mass(centre, cuts, gain, emit);
        cuts.truncate(count);
        return;
    }
    let axis = if span.z == size {
        Vec3::new(0.62, -0.21, 1.)
    } else if span.x == size {
        Vec3::new(1., 0.19, -0.26)
    } else {
        Vec3::new(0.33, 1., -0.145)
    };
    let axis = axis
        + Vec3::new(
            sample(key + 1) - 0.5,
            sample(key + 2) - 0.5,
            sample(key + 3) - 0.5,
        ) * 0.94;
    let offset = axis.dot((min + max) * 0.5) + size * 0.54 * (sample(key + 4) - 0.5);
    let len = cuts.len();
    for (i, side) in [-1., 1.].into_iter().enumerate() {
        let seed = key.wrapping_mul(17).wrapping_add(9 * i as u32 + 47);
        let retreat = 0.046 * size.min(1.7) * sample(seed + 5).powi(2);
        let chip = 0.083 * size.min(2.) * sample(seed + 6);
        let bevel = 0.35 + 0.87 * sample(seed + 7);
        let tilt = axis * (0.09 * (sample(seed + 9) - 0.5));
        cuts[0] = (normal + tilt, limit - retreat + tilt.dot((min + max) * 0.5));
        cuts.push((axis * side, offset * side));
        cuts.push((
            normal + axis * (bevel * side),
            limit - retreat + offset * side * bevel - chip,
        ));
        fracture(
            centre,
            cuts,
            seed,
            depth - 1,
            gain * (0.97 + 0.06 * sample(seed + 8)),
            emit,
        );
        cuts.truncate(len);
    }
    cuts[0] = (normal, limit);
}

pub fn banks(origin: Vec3, mut emit: impl FnMut(&[Vec3], Vec3, f32)) {
    let dip = Vec3::new(0.62, -0.21, 1.);
    for (side, sign) in [-1., 1.].into_iter().enumerate() {
        let seed = side as u32 * 10000;
        let mut start = -14.;
        for i in 0..13 {
            if start > 6. {
                break;
            }
            let key = seed + 256 * i;
            let end = start + 1.25 + 1.78 * sample(key);
            let along = (start + end) * 0.5;
            let half = (end - start) * 0.5;
            start = end;
            let centre = origin + Vec3::new(6. + sign * 5.94 - 0.215 * (along - 2.), along, 4.);
            let joint = Vec3::new(
                0.33 + 0.32 * (sample(key + 210) - 0.5),
                1.,
                -0.145 + 0.23 * (sample(key + 211) - 0.5),
            );
            let dip = dip
                + Vec3::new(
                    0.29 * (sample(key + 201) - 0.5),
                    0.27 * (sample(key + 202) - 0.5),
                    0.,
                );
            let inward = Vec3::new(-sign, -0.215 * sign, 0.);
            let head = ((along + 1.) / 5.).clamp(0., 1.);
            let reach = (if side == 0 { 1.18 } else { -0.39 })
                + 0.99 * sample(key + 1)
                + head * if side == 0 { 1.2 } else { 1.79 };
            let top = 2.38 + 1.89 * sample(key + 2) + 1.8 * head;
            let mut low = -8.;
            for j in 0..12 {
                let k = key + 16 * j + 4;
                let high = low + 0.58 + sample(k).powi(2) * if low > -2.8 { 10.8 } else { 4.8 };
                let plane = inward
                    + Vec3::new(
                        0.,
                        0.51 * (sample(k + 1) - 0.5),
                        -0.045 + 0.25 * sample(k + 2),
                    );
                let front = reach + 0.69 * (sample(k + 3) - 0.5);
                let gap = 0.007 + 0.016 * sample(k + 4);
                let mut cuts = vec![
                    (plane, front),
                    (
                        plane - joint * 0.84,
                        front + half * 0.84 - 0.13 - 0.52 * sample(k + 9),
                    ),
                    (
                        plane + joint * 0.43,
                        front + half * 0.43 - 0.32 * sample(k + 10),
                    ),
                    (-inward, 2.1),
                    (joint, half - gap),
                    (-joint, half - 0.012),
                    (dip, high - 0.018),
                    (-dip, -low),
                    (Vec3::Z + inward * 0.28, top),
                    (-Vec3::Z, 5.25),
                    (
                        plane + joint * 0.71 + dip * 0.21,
                        front + 0.71 * half + 0.21 * high - 0.69 * sample(k + 5),
                    ),
                    (
                        plane - joint * 0.50 - dip * 0.24,
                        front + 0.50 * half - 0.24 * low - 0.54 * sample(k + 6),
                    ),
                    (plane + dip * 0.8, front + 0.8 * high - 0.28 * sample(k + 7)),
                ];
                // Near the left shoulder the cross joint is the exposed
                // face. Let that face retreat instead of the buried side.
                if side == 0 && along > -1.45 {
                    cuts.swap(0, 1);
                    cuts.push((
                        plane + joint * 0.36 - dip * 0.12,
                        front + 0.36 * half - 0.12 * low - 0.42,
                    ));
                    cuts.push((
                        plane - joint * 0.37 + dip * 0.12,
                        front + half * 0.37 + high.min(3.) * 0.12 - 0.33,
                    ));
                }
                fracture(
                    centre,
                    &mut cuts,
                    k + 40000,
                    7,
                    0.83 + 0.31 * sample(k + 8),
                    &mut emit,
                );
                low = high;
                if high > 8. {
                    break;
                }
            }
        }
    }
    // Broken ribs of the same dipping bed emerge at the waterline.
    // Ends are cross joints, not a second set of horizontal courses.
    for (i, (x, y, height, half, width, slope)) in [
        (2.6, -7.8, 1.18, 1.21, 2.3, 0.77),
        (3.1, -6.1, 0.72, 0.42, 1.8, 0.85),
        (2.9, -2.5, 1.29, 0.88, 2.2, 0.68),
        (3.3, -1.1, 1.68, 0.67, 2.9, 0.81),
        (3.4, 0.1, 1.42, 0.62, 1.95, 0.59),
        (3.0, 1.8, 2.18, 1.12, 2.02, 0.83),
        (2.5, 3.7, 3.62, 1.02, 2.08, 0.69),
        (3.18, 5.2, 5.81, 0.81, 1.51, 0.82),
        (10.4, -4.8, 0.25, 0.87, 0.72, -0.23),
        (10.0, -3.0, 0.49, 0.58, 0.83, -0.41),
        (9.8, 1.5, 0.69, 1.35, 1.63, -0.37),
        (9.5, 3.7, 1.09, 0.93, 1.37, -0.29),
        (2.48, 2.9, 3.26, 0.48, 1.86, 1.07),
        (2.97, 4.1, 4.64, 0.64, 1.07, 0.92),
    ]
    .into_iter()
    .enumerate()
    {
        let k = 30000 + i as u32 * 8;
        let top = Vec3::new(slope, -0.21, 1.);
        let end = Vec3::new(slope.signum(), -0.14, 0.38);
        let joint = Vec3::new(0.33, 1., -0.145);
        let mut cuts = vec![
            (top, 0.),
            (-Vec3::Z, height + 1.),
            (Vec3::Z, (6.2_f32 - height).min(1.72)),
            (end, width),
            // Dive under the centre of the pool before the main jet.
            (
                Vec3::new(slope.signum(), -0.035, 0.38),
                (6. - x) * slope.signum() - 0.79 + 0.035 * y - 0.38 * height,
            ),
            (-end, 3.3),
            (joint, half),
            (-joint, half),
            (end - joint * 0.79, width + half * 0.79 - 0.81 * sample(k)),
            (top - joint * 0.85, half * 0.85 - 0.43 * sample(k + 1)),
            (top + end * 1.8, width * 1.8 - 0.61 * sample(k + 2)),
            (top + joint * 0.42, half * 0.42 - 0.21 * sample(k + 3)),
        ];
        fracture(
            origin + Vec3::new(x, y, height),
            &mut cuts,
            k,
            8,
            0.76 + 0.21 * sample(k + 4),
            &mut emit,
        );
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn clipped_cube_has_outward_faces_and_correct_volume() {
        let mut planes: Vec<_> = [Vec3::X, Vec3::Y, Vec3::Z]
            .into_iter()
            .flat_map(|n| [(n, 1.), (-n, 1.)])
            .collect();
        planes.push((Vec3::ONE, 2.));
        let mut volume = 0.;
        faces(&planes, |face, n| {
            for i in 2..face.len() {
                let area = (face[i - 1] - face[0]).cross(face[i] - face[0]);
                assert!(n.dot(area) > 0.);
                volume += area.dot(face[0]) / 6.;
            }
        });
        assert!((volume - (8. - 1. / 6.)).abs() < 0.0001);
    }

    #[test]
    fn bank_faces_are_planar_and_finite() {
        let mut count = 0;
        banks(Vec3::ZERO, |face, n, gain| {
            assert!(n.is_normalized() && gain > 0.);
            for &p in face {
                assert!(p.is_finite());
                assert!(n.dot(p - face[0]).abs() < 0.0001);
            }
            count += 1;
        });
        assert!(count > 100);
    }
}
