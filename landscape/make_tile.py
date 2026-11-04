"""Make a generated top-down ground photo tileable + derive a height map.
  python3 landscape/make_tile.py SRC OUT_PREFIX [size]
writes OUT_PREFIX_col.jpg (seamless) and OUT_PREFIX_h.png (luminance high-pass, 16-bit-ish 8-bit grey).
Method: the photo blended with itself rolled by half; the rolled copy (seam-free at the borders) takes over near the
edges, the original keeps the middle (where the rolled copy's own seams lie)."""
import sys
import numpy as np
from PIL import Image, ImageFilter

src, out = sys.argv[1], sys.argv[2]
size = int(sys.argv[3]) if len(sys.argv) > 3 else 2048
im = np.asarray(Image.open(src).convert("RGB").resize((size, size), Image.LANCZOS), np.float32)
rolled = np.roll(im, (size // 2, size // 2), (0, 1))
d = np.minimum(np.arange(size), np.arange(size)[::-1]) / (size * 0.22)          # distance to the edge, in feather widths
w1 = np.clip(d, 0, 1); w1 = w1 * w1 * (3 - 2 * w1)
w = np.minimum.outer(w1, w1)[..., None]
col = im * w + rolled * (1 - w)
Image.fromarray(np.clip(col, 0, 255).astype(np.uint8)).save(out + "_col.jpg", quality=93)
g = Image.fromarray(np.clip(col.mean(2), 0, 255).astype(np.uint8))
lo = np.asarray(g.filter(ImageFilter.GaussianBlur(size / 40)), np.float32)
hp = np.asarray(g, np.float32) - lo
h = np.clip(128 + hp * 1.2, 0, 255).astype(np.uint8)
Image.fromarray(h).save(out + "_h.png")
print("wrote", out + "_col.jpg", out + "_h.png")
