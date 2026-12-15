"""Pair distinctive edge profiles using only a visible tabletop raster."""

import argparse
import csv
from pathlib import Path

import numpy as np
from PIL import Image
from scipy.ndimage import find_objects, label
from scipy.spatial import cKDTree

from .challenge import WIDTH, N
from .simulation import PX
from .tabletop import TABLE


def segment(image):
    mask = np.any(image != TABLE, axis=2)
    labels, count = label(mask)
    if count != N:
        raise ValueError("Requires individually visible pieces")
    centers = np.array(
        [
            [(x.start + x.stop - 1) // 2, (y.start + y.stop - 1) // 2]
            for y, x in find_objects(labels)
        ]
    )
    del labels
    dy, dx = np.mgrid[-8:9, -8:9].reshape(2, -1)
    moment = (dx + 1j * dy) ** 4
    heading = np.empty(count)
    for start in range(0, count, 1024):
        ix = slice(start, start + 1024)
        x, y = centers[ix].T
        pixels = mask[y[:, None] + dy, x[:, None] + dx]
        heading[ix] = np.angle(-np.sum(pixels * moment, axis=1)) / 4
    return centers, heading


def pair_edges(tiles):
    """Return disjoint reciprocal matches. A constant edge supplies no position cue."""
    rotated = [np.rot90(tiles, -k, axes=(1, 2)) for k in range(4)]
    left = np.concatenate([r[:, :, 0].mean(axis=-1) for r in rotated])
    right = np.concatenate([r[:, :, -1].mean(axis=-1) for r in rotated])
    li = np.flatnonzero(np.ptp(left, axis=1) > 24)
    ri = np.flatnonzero(np.ptp(right, axis=1) > 24)
    if not li.size or not ri.size:
        return []
    dist, other = cKDTree(left[li]).query(right[ri])
    _, reverse = cKDTree(right[ri]).query(left[li])
    used = set()
    pairs = []
    n = len(tiles)
    for idx in np.argsort(dist, kind="stable"):
        if reverse[other[idx]] != idx:
            continue
        a, b = ri[idx], li[other[idx]]
        if a % n == b % n or a % n in used or b % n in used:
            continue
        used.update([a % n, b % n])
        pairs.append((a, b))
    return pairs


def solve(image, output):
    centers, heading = segment(image)
    dy, dx = (np.mgrid[0:PX, 0:PX].reshape(2, -1) - (PX - 1) / 2) * 0.93
    samples = np.empty((N, PX * PX, 3), np.uint8)
    for start in range(0, N, 1024):
        ix = slice(start, start + 1024)
        c, s = np.cos(heading[ix, None]), np.sin(heading[ix, None])
        x, y = centers[ix].T
        u = x[:, None] + np.rint(dx * c - dy * s).astype(int)
        v = y[:, None] + np.rint(dx * s + dy * c).astype(int)
        samples[ix] = image[v, u]
    pairs = pair_edges(samples.reshape(N, PX, PX, 3))
    order = [p for pair in pairs for p in pair]
    used = {p % N for p in order}
    order.extend(i for i in range(N) if i not in used)
    output.mkdir(parents=True, exist_ok=True)
    with (output / "answer.csv").open("w", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(["u", "v", "x", "y", "cw"])
        for i, p in enumerate(order):
            rotation = (90 * (p // N) - np.degrees(heading[p % N])) % 360
            writer.writerow(
                [*centers[p % N], i % WIDTH, i // WIDTH, round(rotation, 6)]
            )
    return len(pairs)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("input", type=Path)
    cli.add_argument("output", type=Path)
    args = cli.parse_args()
    for path in sorted(args.input.glob("*.png")):
        with Image.open(path) as src:
            count = solve(np.asarray(src.convert("RGB")), args.output / path.stem)
        print(f"Page {path.stem} matched {count} pairs", flush=True)
