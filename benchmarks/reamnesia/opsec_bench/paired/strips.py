"""Prepare anonymized edge profiles and a separate geometric reference."""

import argparse
import json
import subprocess
from collections import Counter
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np
from PIL import Image
from scipy import ndimage

LENGTH = 128
INSET = 4


def boundaries(rgba):
    mask = rgba[:, :, 3] > 127
    left = mask.argmax(axis=1)
    right = mask.shape[1] - 1 - mask[:, ::-1].argmax(axis=1)
    return np.stack([left, right], axis=1)


def profile(rgba, sides):
    rows = np.rint(np.linspace(0.05, 0.95, LENGTH) * (len(sides) - 1)).astype(int)
    cols = sides[rows]
    if np.any(cols[:, 1] - cols[:, 0] < 2 * INSET + 3):
        return None
    depth = np.array([[0, 1], [INSET, INSET + 1]])
    x = (
        cols.T[None, :, :, None]
        + np.array([1, -1])[None, :, None, None] * depth[:, None, None, :]
    )
    band = rgba[rows[:, None], x]
    if np.any(band[..., 3] < 128):
        return None
    return 1.0 - band[..., :3].mean(-1) / 255


def neighbors(bounds, other=None):
    """Use only spatial relations in the published layout, never edge colors."""
    n = len(bounds)
    gap = np.full((n, n), np.inf)
    if other is None:
        other = bounds
    mid = [np.median(x, axis=0) for _, x in bounds]
    right = [np.median(x, axis=0) for _, x in other]
    for i, (a, u) in enumerate(bounds):
        for j, (b, v) in enumerate(other):
            if i == j:
                continue
            start, stop = max(a, b), min(a + len(u), b + len(v))
            if (
                stop - start < 0.70 * max(len(u), len(v))
                or mid[i].mean() >= right[j].mean()
            ):
                continue
            short = min(mid[i][1] - mid[i][0] + 1, right[j][1] - right[j][0] + 1)
            if abs(mid[i][1] - right[j][0]) > short:
                continue
            x, y = u[start - a : stop - a], v[start - b : stop - b]
            separation = np.median(np.abs(y[:, 0] - x[:, 1] - 1))
            width = min(
                np.median(u[:, 1] - u[:, 0] + 1), np.median(v[:, 1] - v[:, 0] + 1)
            )
            if separation <= 0.40 * width:
                gap[i, j] = separation
    if not n:
        return []
    mutual = (
        (gap == gap.min(1, keepdims=True))
        & (gap == gap.min(0, keepdims=True))
        & np.isfinite(gap)
    )
    mutual &= (mutual.sum(1, keepdims=True) == 1) & (mutual.sum(0, keepdims=True) == 1)
    return list(zip(*np.where(mutual), strict=True))


def staggered(boxes, profiles, outgoing):
    halves = [[], []]
    for y, sides in boxes:
        m = len(sides) // 2
        halves[0].append((y, sides[:m]))
        halves[1].append((y + m, sides[m:]))
    indices = np.rint(np.linspace(0, 0.4 / 0.9 * (LENGTH - 1), LENGTH // 2)).astype(int)
    positions = [indices, LENGTH - 1 - indices[::-1]]
    selected = []
    for x in profiles:
        right = x[:, 1][:, positions[outgoing]]
        left = x[:, 0][:, positions[1 - outgoing]]
        selected.append(np.stack([left, right], axis=1))
    return selected, neighbors(halves[outgoing], halves[1 - outgoing])


def panels(folder, outgoing=None):
    catalog = json.loads((folder / "catalog.json").read_bytes())
    layout = {
        d["id"]: json.loads((folder / f"{d['id']}.json").read_bytes())["pieces"]
        for d in catalog
    }
    uses = Counter(p["key"] for pieces in layout.values() for p in pieces)
    if len(layout) != 182 or sum(uses.values()) != 11155 or len(uses) != 9911:
        raise ValueError("Unexpected catalog")
    print(
        "Placements, keys, repeated keys",
        sum(uses.values()),
        len(uses),
        sum(v > 1 for v in uses.values()),
        flush=True,
    )
    counts = Counter()
    for entry in catalog:
        pid = entry["id"]
        pieces = layout[pid]
        if len(pieces) != entry["count"]:
            raise ValueError(pid)
        rotate = sum(p["box"][2] > p["box"][3] for p in pieces) > len(pieces) / 2
        with Image.open(folder / f"{pid}-pieces.png") as image:
            sprite = np.asarray(image.convert("RGBA"))
        profiles, boxes = [], []
        for p in pieces:
            if uses[p["key"]] != 1:
                counts["repeated"] += 1
                continue
            x, y, w, h = p["box"]
            i, j = p["offset"]
            cut = sprite[j : j + h, i : i + w]
            if cut.shape[:2] != (h, w):
                raise ValueError(pid)
            if rotate:
                cut = np.rot90(cut)
                x, y = y, entry["width"] - (x + w)
                w, h = h, w
            if h < 3 * w:
                counts["aspect"] += 1
                continue
            sides = boundaries(cut)
            values = profile(cut, sides)
            if values is None:
                counts["missing"] += 1
                continue
            counts["used"] += 1
            profiles.append(values)
            boxes.append((y, sides + x))
        if outgoing is None:
            yield pid, profiles, neighbors(boxes)
        else:
            yield pid, *staggered(boxes, profiles, outgoing)
    print("Public cutouts", counts, flush=True)


def split_scan(scan):
    mask = scan > 95
    labels, _ = ndimage.label(mask, np.ones((3, 3), int))
    profiles = []
    for k, (ys, xs) in enumerate(ndimage.find_objects(labels), 1):
        h = ys.stop - ys.start
        w = xs.stop - xs.start
        if not (8 <= w <= 45 and 60 <= h <= 210 and h >= 3 * w):
            continue
        segment = labels[ys, xs] == k
        if segment.mean() < 0.55:
            continue
        rows = np.rint(np.linspace(0.1, 0.9, LENGTH) * (h - 1)).astype(int)
        center = w // 2
        if not segment[rows, center - 2 : center + 2].all():
            continue
        band = scan[ys, xs][rows, center - 2 : center + 2]
        profiles.append(np.stack([band[:, 1::-1], band[:, 2:]], axis=0)[None])
    return profiles


def scans(folder):
    with TemporaryDirectory() as temp:
        subprocess.run(
            ["pdfimages", "-png", str(folder / "EFTA00259587.pdf"), temp + "/board"],
            check=True,
        )
        files = sorted(Path(temp).glob("board-*.png"))
        if len(files) != 109:
            raise ValueError("Expected one embedded image for each of 109 pages")
        for page, f in enumerate(files, 1):
            with Image.open(f) as image:
                strips = split_scan(np.asarray(image.convert("RGB")).mean(-1))
            # The two halves of the same strip are the reference pair.
            yield (
                page,
                [1.0 - x / 255 for x in strips],
                [(k, k) for k in range(len(strips))],
            )


def save(dataset, path):
    keys, groups, features, pairs = [], [], [], []
    for key, profiles, links in dataset:
        keys.append(key)
        pairs.extend((a + len(groups), b + len(groups)) for a, b in links)
        groups.extend([key] * len(profiles))
        features.extend(profiles)
    x = np.asarray(features)
    if not np.isfinite(x).all() or len(set(keys)) != len(keys):
        raise ValueError("Bad features or groups")
    print(path.name, len(keys), x.shape, len(pairs), flush=True)
    np.savez(
        path,
        keys=keys,
        groups=groups,
        profiles=x,
        links=np.asarray(pairs, dtype=np.int64).reshape(-1, 2),
    )


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("folder", type=Path)
    args = cli.parse_args()
    save(panels(args.folder / "source"), args.folder / "panels.npz")
    for side in (0, 1):
        save(panels(args.folder / "source", side), args.folder / f"half{side}.npz")
    save(scans(args.folder / "source"), args.folder / "scans.npz")
