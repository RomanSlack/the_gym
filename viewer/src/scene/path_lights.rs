// Outdoor fixtures share the storage binding with the four interior floors.
// One list per 8 m tile includes every source within reach of its edges.
use glam::{Vec3, Vec4};

#[derive(Default)]
pub(super) struct Lights(Vec<Vec4>);

impl Lights {
    pub(super) fn add(&mut self, center: Vec3, profile: f32) {
        self.0.push(center.extend(profile));
    }

    pub(super) fn collect(&mut self, bytes: &[u8], kind: u32) {
        let mut face = Vec::new();
        let mut plank: usize = 0;
        for (index, raw) in bytes.chunks_exact(48).enumerate() {
            let v: [f32; 12] = bytemuck::pod_read_unaligned(raw);
            let p = Vec3::new(v[0], v[1], v[2]);
            if v[11] == 8. {
                // site.py uses closed boxes for the walk and open bases for the loop.
                face.push(p);
                if face.len() == if kind == 41 { 36 } else { 30 } {
                    let center = face.iter().copied().sum::<Vec3>() / face.len() as f32;
                    self.0.push(center.extend(if kind == 41 { 1. } else { 0. }));
                    face.clear();
                }
            } else if v[11] == 46. {
                // Follow the actual curved handrails over the south gorge.
                let strip = v[10] > 1. && (30.0..35.0).contains(&p.y) && p.x.abs() < 12.;
                // Concealed downlights under alternating rails at the timber posts.
                // The top two triangles are emitted first for each plank.
                if plank.is_multiple_of(36 * if strip { 4 } else { 14 }) {
                    let corner = |i: usize| {
                        Vec3::from_array(bytemuck::pod_read_unaligned(&bytes[i * 48..i * 48 + 12]))
                    };
                    let right = corner(index + 5);
                    if strip {
                        for side in [0.04, 0.96] {
                            self.add(p.lerp(right, side) + Vec3::Z * 0.985, 5.);
                        }
                        plank += 1;
                        continue;
                    }
                    let side = if plank.is_multiple_of(36 * 28) {
                        0.06
                    } else {
                        0.94
                    };
                    self.0
                        .push((p.lerp(right, side) + Vec3::Z * 0.96).extend(2.));
                }
                plank += 1;
            }
        }
    }

    pub(super) fn append(self, cells: &mut Vec<u8>) {
        if self.0.is_empty() {
            return;
        }
        assert_eq!(cells.len(), 4 * 40 * 40 * 16 * 4);
        let tile = |p: Vec4| (p.truncate().truncate() / 8.).floor().as_ivec2();
        let first = tile(self.0[0]);
        let lo = self.0.iter().fold(first, |a, &p| a.min(tile(p))) - glam::IVec2::ONE;
        let hi = self.0.iter().fold(first, |a, &p| a.max(tile(p))) + glam::IVec2::ONE;
        let size = hi - lo + glam::IVec2::ONE;
        cells.extend_from_slice(bytemuck::bytes_of(&[lo.x, lo.y, size.x, size.y]));
        let mut tiles = vec![Vec::new(); (size.x * size.y) as usize];
        for light in self.0 {
            let t = tile(light) - lo;
            for y in t.y - 1..=t.y + 1 {
                for x in t.x - 1..=t.x + 1 {
                    tiles[(y * size.x + x) as usize].push(light);
                }
            }
        }
        let mut offset = (cells.len() / 4 + tiles.len() + 1) as u32;
        cells.extend_from_slice(&offset.to_le_bytes());
        for list in &tiles {
            offset += 4 * list.len() as u32;
            cells.extend_from_slice(&offset.to_le_bytes());
        }
        for light in tiles.into_iter().flatten() {
            cells.extend_from_slice(bytemuck::bytes_of(&light.to_array()));
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn outdoor_tiles_overlap_across_zero_and_preserve_interior_cells() {
        const START: usize = 102400;
        let mut data = vec![255; START * 4];
        let mut lights = Lights::default();
        lights.add(Vec3::new(-0.01, 7.99, 0.4), 0.);
        lights.add(Vec3::new(0.01, 8.01, 0.4), 1.);
        lights.append(&mut data);
        assert!(data[..START * 4].iter().all(|&b| b == 255));
        let words: Vec<u32> = data
            .chunks_exact(4)
            .map(bytemuck::pod_read_unaligned)
            .collect();
        assert_eq!(&words[START..START + 4], &[(-2i32) as u32, u32::MAX, 4, 4]);
        for i in [5, 6, 9, 10] {
            let addr = START + 4 + i;
            let first = words[addr] as usize;
            assert_eq!(words[addr + 1] as usize, first + 8);
            assert_eq!(words[first + 3], 0f32.to_bits());
            assert_eq!(words[first + 7], 1f32.to_bits());
        }
        assert_eq!(words[START + 4 + 16] as usize, words.len());
    }
}
