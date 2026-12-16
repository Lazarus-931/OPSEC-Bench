"""Deskew square paper fragments in a single photograph. No document or scorer imports."""

import argparse
from functools import lru_cache
from pathlib import Path

import numpy as np
from PIL import Image
from scipy.ndimage import find_objects, label
from scipy.spatial import cKDTree

SIZE = 12
Y, X = np.mgrid[-8:9, -8:9]
PLANE = (X + 1j * Y).ravel()


def foreground(rgb):
    r, g, b = rgb.transpose(2, 0, 1)
    warm = r.astype(np.int16) - b
    return (
        (warm < 6)
        | (r >= 205)
        | ((r >= 150) & (warm > 50) & ((g.astype(np.int16) - b) * 6 < warm))
    )


@lru_cache
def shapes():
    angles = np.linspace(-45, 45, 9000, endpoint=False) + 0.005
    local = PLANE * np.exp(-1j * np.radians(angles[:, None]))
    masks = np.maximum(abs(local.real), abs(local.imag)) < SIZE / 2
    words = np.packbits(masks, axis=1)
    distinct, first, inverse = np.unique(
        words, axis=0, return_index=True, return_inverse=True
    )
    offset = (angles - angles[first[inverse]] + 45) % 90 - 45
    lo = np.zeros(len(first))
    hi = np.zeros(len(first))
    np.minimum.at(lo, inverse, offset)
    np.maximum.at(hi, inverse, offset)
    mid = angles[first] + (lo + hi) / 2
    return (
        {w.tobytes(): i for i, w in enumerate(distinct)},
        masks[first],
        mid,
        (hi - lo) / 2 + 0.005,
    )


def find_pieces(rgb):
    mask = foreground(rgb)
    regions, _ = label(mask)
    areas = np.bincount(regions.ravel())
    boxes = find_objects(regions)
    del regions
    xy = np.asarray(
        [
            [(x.start + x.stop - 1) // 2, (y.start + y.stop - 1) // 2]
            for i, (y, x) in enumerate(boxes, 1)
            if areas[i] >= 96
        ]
    )
    h, w = mask.shape
    if len(xy) == 0:
        raise ValueError("No square fragments detected")
    xy = xy[(xy.min(axis=1) >= 8) & (xy[:, 0] < w - 8) & (xy[:, 1] < h - 8)]
    dx, dy = X.ravel(), Y.ravel()
    lookup, templates, _, _ = shapes()
    bits = mask[xy[:, 1, None] + dy, xy[:, 0, None] + dx]
    ids = np.asarray(
        [lookup.get(row.tobytes(), -1) for row in np.packbits(bits, axis=1)]
    )
    for j in np.flatnonzero(ids < 0):
        u, v = xy[j]
        x, y = u + dx, v + dy
        valid = (x >= 8) & (y >= 8) & (x < w - 8) & (y < h - 8)
        candidates = np.stack([x[valid], y[valid]], axis=1)
        crops = mask[candidates[:, 1, None] + dy, candidates[:, 0, None] + dx]
        errors = np.count_nonzero(crops[:, None] != templates, axis=2)
        r, t = np.unravel_index(errors.argmin(), errors.shape)
        if errors[r, t] <= 20:
            ids[j] = t
            xy[j] = candidates[r]
    xy, ids = xy[ids >= 0], ids[ids >= 0]
    if len(xy) < 2 or cKDTree(xy).query(xy, k=2)[0][:, 1].min() < 17:
        raise ValueError("No separable square grid detected")
    order = np.lexsort((xy[:, 0], xy[:, 1]))
    return xy[order], ids[order]


@lru_cache
def regularizer():
    basis = np.eye(SIZE**2).reshape(SIZE, SIZE, -1)
    d = np.vstack([np.diff(basis, n=2, axis=i).reshape(-1, SIZE**2) for i in (0, 1)])
    return d.T @ d


@lru_cache(maxsize=128)
def camera(t, index):
    z = PLANE[shapes()[1][index]] * np.exp(-1j * np.radians(t))

    def weights(u):
        x = np.clip(u + (SIZE - 1) / 2, 0, SIZE - 1)
        return np.maximum(0, 1 - np.abs(x[:, None] - np.arange(SIZE)))

    a = (weights(z.imag)[:, :, None] * weights(z.real)[:, None, :]).reshape(len(z), -1)
    return a, np.linalg.solve(a.T @ a + 0.002 * regularizer(), a.T)


def extract(rgb):
    xy, ids = find_pieces(rgb)
    _, masks, mid, span = shapes()
    angles = mid[ids]
    tiles = np.empty((len(xy), SIZE**2, 3), np.uint8)
    for index in np.unique(ids):
        idx = np.flatnonzero(ids == index)
        x, y = xy[idx].T
        offsets = PLANE[masks[index]]
        sampled = rgb[
            y[:, None] + offsets.imag.astype(int), x[:, None] + offsets.real.astype(int)
        ]
        tiles[idx] = sampled[:, :1]
        variable = np.ptp(sampled, axis=1).max(1) > 0
        if not variable.any():
            continue
        idx = idx[variable]
        data = (
            sampled[variable].transpose(1, 0, 2).reshape(len(offsets), -1).astype(float)
        )
        best = np.full(len(idx), np.inf)
        for dt in np.linspace(-0.85, 0.85, 5):
            angle = mid[index] + dt * span[index]
            a, inv = camera(angle, index)
            recovered = inv @ data
            clipped = np.clip(recovered, 0, 255)
            err = (
                (
                    np.square(a @ clipped - data).sum(axis=0)
                    + 0.002 * (recovered * (regularizer() @ recovered)).sum(axis=0)
                )
                .reshape(-1, 3)
                .sum(axis=1)
            )
            use = err < best
            tiles[idx[use]] = np.rint(
                clipped.reshape(SIZE**2, -1, 3).transpose(1, 0, 2)[use]
            )
            angles[idx[use]] = angle
            best[use] = err[use]
    return xy, (-angles) % 360, tiles.reshape(-1, SIZE, SIZE, 3)


def observe(path, folder):
    folder.mkdir(parents=True, exist_ok=True)
    with Image.open(path) as f:
        xy, cw, tiles = extract(np.asarray(f.convert("RGB")))
    np.savez(folder / (path.stem + ".npz"), xy=xy, cw=cw, tiles=tiles)
    print(
        path.name,
        len(xy),
        int((np.ptp(tiles, axis=(1, 2)).max(axis=1) > 0).sum()),
        flush=True,
    )


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("input", type=Path)
    cli.add_argument("output", type=Path)
    args = cli.parse_args()
    for path in sorted(args.input.glob("*.png")):
        observe(path, args.output)
