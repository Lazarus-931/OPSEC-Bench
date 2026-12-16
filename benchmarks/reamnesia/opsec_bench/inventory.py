"""Order-free color and line statistics for comparing hypotheses to visible chips."""

import argparse
import json
from pathlib import Path

import numpy as np


def palette(tiles, limit=48):
    pixels = tiles.astype(np.int32)
    bins = pixels[..., 0] * 65536 + pixels[..., 1] * 256 + pixels[..., 2]
    codes, counts = np.unique(bins, return_counts=True)
    selected = codes[np.argsort(-counts, kind="stable")[:limit]]
    return selected[counts[np.searchsorted(codes, selected)] >= 128]


def inventory(tiles):
    bins = tiles.astype(np.int32) @ np.array([65536, 256, 1], np.int32)
    counts = []
    ids = palette(tiles)
    presence = []
    for code in ids:
        matched = bins == code
        occupied = matched.any(axis=(1, 2))
        inside = matched.all(axis=(1, 2))
        presence.append(occupied)
        partial = matched[occupied & ~inside]
        horizontal = partial.all(axis=2).sum(1)
        vertical = partial.all(axis=1).sum(1)
        parallel = np.maximum(horizontal, vertical)
        hist = np.bincount(parallel, minlength=13)
        counts.append(
            {
                "rgb": f"#{code:06x}",
                "exact_pixel_area_mm2": round(float(matched.sum()) / 144, 2),
                "solid_squares": int(inside.sum()),
                "mixed_squares": len(partial),
                "through_runs_by_width_px": hist[1:12].tolist(),
            }
        )
    co = np.asarray(presence, np.int32)
    overlaps = co @ co.T
    for i, row in enumerate(counts):
        row["same_piece"] = {
            counts[j]["rgb"]: int(overlaps[i, j])
            for j in np.argsort(-overlaps[i])
            if i != j and overlaps[i, j] > 3
        }
    return counts


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("lenses", type=Path)
    cli.add_argument("out", type=Path)
    args = cli.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    for path in sorted(args.lenses.glob("*.npz")):
        with np.load(path) as data:
            report = inventory(data["tiles"])
        (args.out / (path.stem + ".json")).write_text(
            json.dumps(report, indent=2) + "\n"
        )
        print(path.name, len(report), flush=True)
