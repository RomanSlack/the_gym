"""Compare falls_low frames to the phone study. Lower is closer, zero is a feature match."""
import argparse
from pathlib import Path

import cv2 as cv
import numpy as np


# Coordinates on the 960 x 540 evaluation grid. Fix before tuning.
REGIONS = {
    "shade": (46, 124, 269, 350),
    "sun": (684, 104, 938, 344),
    "ledge": (714, 363, 908, 467),
    "pine": (238, 8, 403, 96),
    "sky": (408, 3, 615, 181),
    "fall": (407, 217, 563, 394),
    "spray": (368, 398, 595, 446),
    "pool": (190, 490, 794, 540),
}


def features(path):
    image = cv.imread(str(path))
    if image is None:
        raise FileNotFoundError(path)
    image = cv.resize(image, (960, 540), interpolation=cv.INTER_AREA)
    y = cv.cvtColor(image, cv.COLOR_BGR2GRAY).astype("f")
    lab = cv.cvtColor(image, cv.COLOR_BGR2LAB).astype("f")
    levels = [y] + [cv.GaussianBlur(y, (n, n), sigma) for n, sigma in
                    [(5, 0.98), (17, 3.6), (43, 9.0)]]
    rows = []
    for left, top, right, bottom in REGIONS.values():
        area = np.s_[top:bottom, left:right]
        bands = [np.mean(abs(a[area] - b[area])) for a, b in zip(levels, levels[1:])]
        patch = lab[area]
        chroma = patch[:, :, 1:]
        grid = cv.resize(patch, (4, 3), interpolation=cv.INTER_AREA)
        rows.append(np.r_[np.percentile(patch[:, :, 0], [7, 25, 50, 75, 93]),
                          chroma.mean((0, 1)), chroma.std((0, 1)), bands, grid[:, :, 0].ravel()])
    return np.array(rows)


def score(target, actual):
    # Weight tone distribution, colour, local contrast and spatial layout.
    # A pixel loss would penalize a moving droplet for changing position.
    error = abs(target - actual)
    return (0.39 * error[:, :5].mean(1) + 1.4 * error[:, 5:7].mean(1)
            + 0.67 * error[:, 7:9].mean(1) + 2.15 * error[:, 9:12].mean(1)
            + 0.26 * error[:, 12:].mean(1))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("reference", type=Path)
    parser.add_argument("frames", nargs="+", type=Path)
    args = parser.parse_args()
    cv.setNumThreads(1)
    reference = features(args.reference)
    print("mean", *REGIONS, "frame")
    for frame in args.frames:
        scores = score(reference, features(frame))
        print(*(f"{x:.2f}" for x in [scores.mean(), *scores]), frame.name)
