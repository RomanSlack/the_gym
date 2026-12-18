use glam::{DMat3, Mat4, Vec3, Vec4};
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
    pub fn from_shot(scene: &Value, name: &str) -> Self {
        let probe;
        let pose = match name {
            "forest_edge" => {
                probe = serde_json::json!([[-5.7, 36.3, 1.35], [-8.47, 39.28, 2.35], 32]);
                &probe
            }
            "falls_bank" => {
                probe = serde_json::json!([[1.95, 17.2, -3.0], [-2.85, 35., -5.07], 27]);
                &probe
            }
            "plunge_pool" => {
                probe = serde_json::json!([[-0.1, 24.7, -1.55], [-2.7, 33.7, -7.06], 24]);
                &probe
            }
            "falls_side" => {
                probe = serde_json::json!([[1.4, 30.0, -5.1], [-3.3, 36.0, -5.5], 21]);
                &probe
            }
            _ => &scene["cameras"][name],
        };
        assert!(pose.is_array(), "Unknown perspective camera {name}");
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
    let [a, b, c] = points.map(|p| p * Vec3::new(20., 20., 1.));
    let lo = a.min(b).min(c);
    let hi = a.max(b).max(c);
    if hi.z <= 0. || hi.x < 0. || hi.y < 0. || lo.x >= 240. || lo.y >= 140. {
        return;
    }
    let u = b - a;
    let v = c - a;
    let det = u.truncate().perp_dot(v.truncate());
    if det.abs() < 1e-7 {
        return;
    }
    for y in lo.y as usize..(hi.y.ceil() as usize).min(140) {
        for x in lo.x as usize..(hi.x.ceil() as usize).min(240) {
            let d = glam::Vec2::new(x as f32 + 0.5, y as f32 + 0.5) - a.truncate();
            let s = d.perp_dot(v.truncate()) / det;
            let t = u.truncate().perp_dot(d) / det;
            if s >= -1e-5 && t >= -1e-5 && s + t <= 1.00001 {
                let h = &mut bed[x + 240 * y];
                *h = h.max(a.z + s * u.z + t * v.z);
            }
        }
    }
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

// The cached crown starts with paired triangles joining two stem rings.
// Replace only those faces on nearby trees. Keep the indexed shoots intact.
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
            if reflection { 6 } else { 10 },
            j != 0,
        );
    }
    // Short dead branches below the live crown, in alternating whorls.
    for j in 0..if reflection { 0 } else { 13 } {
        let k = j as f32;
        let angle = 2.4 * k + height;
        let dir = Vec3::new(angle.cos(), angle.sin(), 0.);
        let side = Vec3::Z.cross(dir);
        let h = height * (0.098 + 0.034 * k + 0.013 * angle.sin());
        let r = radius * (1. - 0.75 * h / height);
        let tip = dir * r * (1.36 + 2.7 * (k * 5.1).sin().powi(4));
        let root = Vec3::Z * h;
        ring(root + dir * r * 0.62, side, Vec3::Z, r * 0.25, 4, false);
        ring(root + dir * r * 1.19, side, Vec3::Z, r * 0.14, 4, true);
        ring(
            root + tip + Vec3::Z * (0.32 * tip.length() * (k * 7.).cos()),
            side,
            Vec3::Z,
            r * 0.064,
            4,
            true,
        );
    }
    // Recompute culling bounds while bending limbs, needles and trunk.
    let mut lo = Vec3::splat(f32::INFINITY);
    let mut hi = Vec3::splat(f32::NEG_INFINITY);
    for v in verts[base..].chunks_exact_mut(48) {
        let mut p: [f32; 3] = bytemuck::pod_read_unaligned(&v[..12]);
        let t = p[2].max(0.) / height;
        p[0] += t * height * 0.035 + radius * 0.42 * (t * 9.).sin();
        p[1] += radius * 0.31 * (t * 13.).sin();
        v[..12].copy_from_slice(bytemuck::bytes_of(&p));
        lo = lo.min(Vec3::from_array(p));
        hi = hi.max(Vec3::from_array(p));
    }
    Some((lo, hi))
}

// Refine vertical joint edges before building either collision or GPU buffers.
// Use one continuous field across the chunk seams. Leave planted shelves fixed.
fn chip_wall(bytes: &mut [u8]) {
    for v in bytes.chunks_exact_mut(48) {
        let [x, y, z, nx, ny, nz]: [f32; 6] = bytemuck::pod_read_unaligned(&v[..24]);
        let steep = (1. - nz.abs() * 2.6).clamp(0., 1.);
        if steep == 0. {
            continue;
        }
        let bed = z + 0.065 * x - 0.26 * y - 0.18 * (0.19 * y).sin();
        let u = x + y * 0.73 + 0.29 * z;
        let cross = (1.91 * u + 1.7 * bed).sin() + 0.52 * (5.7 * u - 2.62 * bed).sin();
        let seam = bed * 3.47 + 0.62 * cross;
        let wear = (seam.sin() * 5.).clamp(-1., 1.);
        let flake = (18.3 * u + 0.9 * cross).sin() * (21.2 * bed - 3.1 * u).sin();
        let depth = steep * (0.035 * wear + 0.019 * cross + 0.012 * flake);
        let p = [x + nx * depth, y + ny * depth, z];
        v[..12].copy_from_slice(bytemuck::bytes_of(&p));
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
    indices.truncate(start);
    let mut lo = Vec3::splat(f32::INFINITY);
    let mut hi = Vec3::splat(f32::NEG_INFINITY);
    for (j, v) in verts[base..].chunks_exact_mut(48).enumerate() {
        let [x, y, z]: [f32; 3] = bytemuck::pod_read_unaligned(&v[..12]);
        let q = Vec3::new(x, y, z);
        let bedding = z + 0.24 * x - 0.13 * y;
        let offset =
            0.098 * (6.1 * bedding + 1.4 * x).sin() + 0.048 * (8.7 * y + 4.4 * x - 2.8 * z).sin();
        let mut p = q * (1. + offset);
        for cut in [Vec3::new(0.65, 0.38, 0.66), Vec3::new(-0.74, -0.51, 0.44)] {
            p -= cut * (p.dot(cut) - 0.88).max(0.);
        }
        v[..12].copy_from_slice(bytemuck::bytes_of(&p.to_array()));
        indices.extend_from_slice(&(j as u32).to_le_bytes());
        lo = lo.min(p);
        hi = hi.max(p);
    }
    (lo, hi)
}

pub struct Batch {
    pub indices: std::ops::Range<u32>,
    pub base: i32,
    pub kind: u32,
    pub equipment: bool,
    pub platform: bool,
    pub landscape: bool,
    pub instances: std::cell::RefCell<Vec<(Mat4, Vec3, Vec3)>>,
    layout: Option<(String, Vec3, Vec3)>,
}

pub struct Scene {
    pub falls: [Vec4; 2],
    pub bed: Vec<f32>,
    pub jets: Vec<[f32; 4]>,
    pub panels: Vec<[Vec3; 3]>,
    pub studio: bool,
    pub polished: bool,
    pub plane: Vec4,
    pub ambient: Vec4,
    pub downlights: Vec<Vec3>,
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
        let mut verts = Vec::new();
        let mut indices = Vec::new();
        let mut batches = Vec::new();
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
                if name == "landscape.bin" && kind == 12 && nm == 1 && c - z > 4. {
                    chip_wall(&mut verts[base as usize * 48..]);
                }
                // Forest batches mix needles and wood. Separate their bark from
                // material 1 used on indoor timber in the existing site cache.
                if name == "landscape.bin" && matches!(kind, 1 | 15 | 16) {
                    for v in verts[base as usize * 48..].chunks_exact_mut(48) {
                        if v[44..48] == 1f32.to_le_bytes() {
                            v[44..48].copy_from_slice(&27f32.to_le_bytes());
                        }
                    }
                }
                indices.extend_from_slice(take(&mut buf, ni as usize * 4));
                if name == "landscape.bin"
                    && kind == 12
                    && ni == nv
                    && indices[start as usize * 4..]
                        .chunks_exact(4)
                        .enumerate()
                        .all(|(j, raw)| raw == (j as u32).to_le_bytes())
                {
                    bounds = spall_blocks(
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
                    let local =
                        Mat4::from_cols_array(&bytemuck::pod_read_unaligned(take(&mut buf, 64)));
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
                if name == "landscape.bin" && matches!(kind, 6 | 11 | 12) {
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
                    instances: instances.into(),
                    layout: movable.then(|| (name.clone(), mid, half)),
                });
            }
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
        let vertices = upload(&verts, wgpu::BufferUsages::VERTEX);
        let indices = upload(&indices, wgpu::BufferUsages::INDEX);
        let needles = gpu.device.create_texture_with_data(
            &gpu.queue,
            &wgpu::TextureDescriptor {
                label: Some("gym.spruce"),
                size: wgpu::Extent3d {
                    width: 512,
                    height: 1024,
                    depth_or_array_layers: 1,
                },
                mip_level_count: 11,
                sample_count: 1,
                dimension: wgpu::TextureDimension::D2,
                format: wgpu::TextureFormat::R8Unorm,
                usage: wgpu::TextureUsages::TEXTURE_BINDING,
                view_formats: &[],
                texture_binding_view_dimension: None,
            },
            wgpu::util::TextureDataOrder::LayerMajor,
            &fs::read(root.join(if data["studio"] == true {
                "../needles.bin"
            } else {
                "needles.bin"
            }))
            .unwrap(),
        );
        let lights = fs::read(root.join("lights.bin")).unwrap();
        let downlights = lights
            .chunks_exact(64)
            .take(256)
            .take_while(|raw| f32::from_le_bytes(raw[56..60].try_into().unwrap()) >= 0.)
            .map(|raw| Vec3::from_array(bytemuck::pod_read_unaligned(&raw[..12])))
            .collect();
        Self {
            bed,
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
            needles: needles.create_view(&Default::default()),
            lights: upload(&lights, wgpu::BufferUsages::STORAGE),
            cells: upload(
                &fs::read(root.join("cells.bin")).unwrap(),
                wgpu::BufferUsages::STORAGE,
            ),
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
pub fn dominant_panel(panels: &[[Vec3; 3]], eye: Vec3, inv: Mat4) -> Vec4 {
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
        if distance > 20. || eye.z < lo.z - 0.6 || eye.z > hi.z + 0.6 {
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
        let weight = if glass { 1. } else { 2. } / (1. + distance * 0.1);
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
        candidates.push((plane, weight, 0.0_f32));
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

// Horizontal and vertical bounds of coplanar panes on this storey.
pub fn aperture(panels: &[[Vec3; 3]], plane: Vec4, z: f32) -> Vec4 {
    let tangent = Vec3::new(plane.y.abs(), plane.x.abs(), 0.);
    let mut bounds = Vec4::new(1e5, 1e5, -1e5, -1e5);
    for &[a, b, _] in panels {
        if plane.dot(a.extend(1.)).abs() > 0.05
            || plane.dot(b.extend(1.)).abs() > 0.05
            || z < a.z - 0.6
            || z > b.z + 0.6
        {
            continue;
        }
        bounds.x = bounds.x.min(tangent.dot(a.min(b)));
        bounds.y = bounds.y.min(a.z);
        bounds.z = bounds.z.max(tangent.dot(a.max(b)));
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
                verts.extend_from_slice(bytemuck::bytes_of(&v));
            }
            let mut indices =
                bytemuck::cast_slice(&[10u32, 11, 12, 0, 1, 2, 1, 3, 2, 2, 3, 4]).to_vec();
            let (lo, hi) = refine_stem(&mut verts, &mut indices, 48, 12, reflection).unwrap();
            assert!(hi.x > 1.);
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
