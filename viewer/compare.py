"""Image diagnostics for the GymNation camera. Evaluation only, never used by the viewer."""
import sys
from pathlib import Path
from PIL import Image
import numpy as np
from scipy.ndimage import gaussian_filter

REFERENCE = Path(__file__).resolve().parents[1]/"construction/out/live/calibration/reference.jpg"
# Fixed regions on the 980 x 552 annotation grid.
REGIONS = {"whole":(0,0,980,552), "ceiling":(0,0,467,150),
           "marquee":(473,110,751,176), "back":(15,178,273,246),
           "cables":(532,170,960,302), "presses":(410,260,950,380),
           "floor":(8,417,146,540), "aisle":(549,364,708,474),
           "bench":(226,389,550,548), "pad":(376,414,454,437)}


def read(path):
    return np.asarray(Image.open(path).convert("RGB").resize((980,552),Image.Resampling.LANCZOS),float)


def measure(reference, image):
    target = gaussian_filter(reference,(6,6,0))
    blurred = gaussian_filter(image,(6,6,0))
    for key,(a,b,c,d) in REGIONS.items():
        region = np.s_[b:d,a:c]
        rgb = image[region]
        luma=rgb@[.2126,.7152,.0722]
        yield key, *rgb.mean((0,1)), luma.std(), np.abs(np.diff(luma)).mean(), np.abs(target[region]-blurred[region]).mean()


if __name__=="__main__":
    ref=read(REFERENCE)
    for name in [REFERENCE,*sys.argv[1:]]:
        print(Path(name).name,"  R     G     B    std  detail  blurred MAE")
        for key,*values in measure(ref,read(name)):
            print(f"{key:9}",*(f"{v:5.1f}" for v in values))
