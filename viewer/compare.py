"""Image diagnostics for the GymNation camera. Evaluation only, never used by the viewer."""
import argparse
from pathlib import Path
from PIL import Image
import numpy as np
from scipy.ndimage import gaussian_filter

GALLERY = Path(__file__).resolve().parents[1]/"gallery/2026-12-17"
# Fixed regions on the 980 x 552 annotation grid.
REGIONS = {"whole":(0,0,980,552), "ceiling":(0,0,467,150),
           "marquee":(473,110,751,176), "back":(15,178,273,246),
           "cables":(532,170,960,302), "presses":(410,260,950,380),
           "floor":(8,417,146,540), "aisle":(549,364,708,474),
           "bench":(226,389,550,548), "pad":(376,414,454,437)}


def read(path):
    return np.asarray(Image.open(path).convert("RGB").resize(size,Image.Resampling.LANCZOS),float)


def measure(reference, image):
    target = gaussian_filter(reference,(6,6,0))
    blurred = gaussian_filter(image,(6,6,0))
    for key,(a,b,c,d) in regions.items():
        region = np.s_[b:d,a:c]
        rgb = image[region]
        luma=rgb@[.2126,.7152,.0722]
        yield key, *rgb.mean((0,1)), luma.std(), np.abs(np.diff(luma)).mean(), np.abs(target[region]-blurred[region]).mean()


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--hotel",action="store_true")
    parser.add_argument("images",nargs="+")
    args=parser.parse_args()
    size=(980,611) if args.hotel else (980,552)
    regions=REGIONS if not args.hotel else {"whole":(0,0,*size),"floor":(324,435,604,601),
        "ceiling":(16,0,442,162),"window":(685,237,887,299),"press":(79,262,281,462),
        "bike":(640,386,910,587),"aisle":(642,354,812,440)}
    reference=GALLERY/("shangri-la-photo-2010.jpg" if args.hotel else "gymnation-photo-2024.jpg")
    ref=read(reference)
    for name in [reference,*args.images]:
        print(Path(name).name,"  R     G     B    std  detail  blurred MAE")
        for key,*values in measure(ref,read(name)):
            print(f"{key:9}",*(f"{v:5.1f}" for v in values))
