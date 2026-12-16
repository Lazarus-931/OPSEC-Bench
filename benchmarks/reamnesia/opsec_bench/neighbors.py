"""Rank seams from observed crops using color, slope, and synthetic internal cuts."""

import argparse
from pathlib import Path

import numpy as np
from scipy.spatial import cKDTree

K = 16


def strips(tiles, internal):
    selected = np.flatnonzero(np.ptp(tiles, axis=(1, 2)).max(1) > 10)
    if not len(selected):
        raise ValueError("No contrasting pieces")
    pixels = tiles[selected]
    y = slice(6, 9) if internal else slice(0, 3)
    edge = np.stack([np.rot90(pixels, k, (1, 2))[:, y] for k in range(4)], axis=1)
    idx = (4 * selected[:, None] + np.arange(4)).ravel()
    edge = edge.reshape(-1, 3, 12, 3).astype(np.float32)
    keep = np.ptp(edge[:, 0], axis=1).max(1) > 10
    if internal:
        keep &= keep.reshape(-1, 4)[:, [2, 3, 0, 1]].ravel()
    return idx[keep], edge[keep]


def descriptor(edge, facing):
    a, b, c = edge.transpose(1, 0, 2, 3)
    z = a + 0.34 * (a - b)
    slope = 0.20 * (a - b) + 0.055 * (b - c)
    return np.column_stack(
        (z.mean(2), 0.55 * (z[:, :, 0] - z[:, :, 2]), facing * slope.mean(2))
    )


def nearest(ids, edge):
    tree = cKDTree(descriptor(edge[:, :, ::-1], -1))
    d, nb = tree.query(descriptor(edge, 1), k=min(K + 4, len(edge)), eps=0.1)
    d[ids[:, None] // 4 == ids[nb] // 4] = np.inf
    order = np.argsort(d, kind="stable")[:, :K]
    return np.take_along_axis(nb, order, 1), np.take_along_axis(d, order, 1)


def characteristics(left, right):
    a, b, c = left.mean(3).transpose(1, 0, 2)
    x, y, z = right.mean(3).transpose(1, 0, 2)
    terms = []
    for diff in (
        a - x,
        a - x + 0.45 * (a - b + y - x),
        a - x + 0.20 * (a - b + y - x),
        a - b + x - y,
        b - c + y - z,
        a - b,
        y - x,
        b - y,
        c - z,
        a - 2 * b + c,
        x - 2 * y + z,
        a * 2 - b - x,
        x * 2 - y - a,
        np.diff(a - x, axis=1),
        np.diff(a - b + x - y, axis=1),
        (left[:, 0] - right[:, 0]).reshape(len(a), -1),
        left.min((1, 2)) - right.min((1, 2)),
        left.max((1, 2)) - right.max((1, 2)),
    ):
        ad = np.abs(diff)
        terms.extend(
            [ad.mean(1), ad.max(1), abs(diff.mean(1)), np.square(diff).mean(1)]
        )
    for border in (a, x):
        terms.extend(
            [border.min(1), border.max(1), np.abs(np.diff(border, axis=1)).sum(1)]
        )
    return np.log1p(np.stack(terms, 1))


def fit(tiles):
    """Train a seam classifier on the two sides of internal bisections of each chip."""
    ids, edges = strips(tiles, True)
    if len(ids) < 40:
        return None
    nb, _ = nearest(ids, edges)
    mate = np.searchsorted(ids, 4 * (ids // 4) + (ids + 2) % 4)
    pairs = np.column_stack([mate, nb[:, [0, 1, 4, 11]]])
    rows = np.repeat(np.arange(len(edges)), 5)
    features = characteristics(edges[rows], edges[pairs.ravel(), :, ::-1])
    mean = features.mean(0)
    scale = features.std(0) + 0.01
    features = (features - mean) / scale
    target = (np.arange(len(features)) % 5 == 0).astype(np.float32)[:, None]
    rng = np.random.default_rng(137)
    params = [
        rng.normal(0, 0.1, (features.shape[1], 40)).astype("f"),
        np.zeros(40, "f"),
        rng.normal(0, 0.1, (40, 1)).astype("f"),
        np.zeros(1, "f"),
    ]
    first = [0] * 4
    second = [0] * 4
    for _ in range(16):
        for batch in np.array_split(
            rng.permutation(len(rows)), max(1, len(rows) // 512)
        ):
            x = features[batch]
            w, b, v, t = params
            h = np.maximum(x @ w + b, 0)
            logit = h @ v + t
            error = 1 / (1 + np.exp(-logit.clip(-25, 25))) - target[batch]
            grad = (error @ v.T) * (h > 0)
            for i, g in enumerate((x.T @ grad, grad.sum(0), h.T @ error, error.sum(0))):
                first[i] = 0.9 * first[i] + 0.1 * g
                second[i] = 0.999 * second[i] + 0.001 * g * g
                params[i] -= 0.002 * first[i] / (np.sqrt(second[i]) + 1e-6)
    return mean, scale, *params


def candidates(tiles):
    model = fit(tiles)
    ids, edge = strips(tiles, False)
    if len(ids) < K + 4:
        raise ValueError("Not enough eligible edges")
    nb, d = nearest(ids, edge)
    scores = np.zeros_like(d, dtype=np.float32)
    if model is not None:
        mean, scale, w, b, v, t = model
        for idx in np.array_split(np.arange(len(ids)), len(ids) // 256 + 1):
            a = np.repeat(edge[idx], K, axis=0)
            r = edge[nb[idx].ravel(), :, ::-1]
            f = (characteristics(a, r) - mean) / scale
            scores[idx] = (np.maximum(f @ w + b, 0) @ v + t).reshape(-1, K)
    base = -3 * np.log1p(d / 10) - 0.01 * d
    learned = scores.clip(-12, 8) + base
    return {"edge": ids, "other": ids[nb], "cost": d, "raw": base, "learned": learned}


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("lenses", type=Path)
    cli.add_argument("out", type=Path)
    args = cli.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    for path in sorted(args.lenses.glob("*.npz")):
        with np.load(path, allow_pickle=False) as f:
            result = candidates(f["tiles"])
        np.savez(args.out / path.name, **result)
        print(path.name, len(result["edge"]), flush=True)
