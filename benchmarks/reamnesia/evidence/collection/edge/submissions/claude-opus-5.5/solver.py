import numpy as np

def cost(a, b):
    a = np.nan_to_num(np.asarray(a, dtype=np.float64)); b = np.nan_to_num(np.asarray(b, dtype=np.float64))
    pl = 2 * a[:, :, 0] - a[:, :, 1]  # extrapolate left fragment one step right
    pr = 2 * b[:, :, 0] - b[:, :, 1]  # extrapolate right fragment one step left
    d = 0.5 * (np.abs(pl - b[:, :, 0]) + np.abs(pr - a[:, :, 0])) + 0.5 * np.abs(a[:, :, 0] - b[:, :, 0])
    w = 0.1 + np.maximum(a[:, :, 0], b[:, :, 0])  # emphasize ink regions
    c = (d * w).sum(1) / np.maximum(w.sum(1), 1e-9)
    return np.nan_to_num(np.maximum(c, 0.0), nan=1e6, posinf=1e6)

"""Fixed horizontal chain assembler for the assisted condition."""

import numpy as np
from scipy.spatial import cKDTree


def _propose(tiles, metric):
    n, height = tiles.shape[:2]
    bands = np.stack((tiles[:, :, -2:], tiles[:, ::-1, 1::-1]), axis=0)
    right = (
        1
        - bands.reshape(2 * n, height, 2, 3).mean(axis=-1, dtype=np.float32)[:, :, ::-1]
        / 255
    )
    active = np.flatnonzero(right.max(axis=(1, 2)) > 0)
    if active.size < 4:
        return []
    vectors = right[active, :, 0]
    features = np.column_stack(
        [
            block.mean(axis=1)
            for block in np.array_split(vectors, min(8, height), axis=1)
        ]
    )
    k = min(len(active), 10)
    indices = cKDTree(features[:, ::-1]).query(features, k=k, eps=0.25, workers=1)[1]
    candidates = active[indices]
    order = np.argsort(candidates % n == active[:, None] % n, axis=1, kind="stable")
    candidates = np.take_along_axis(candidates, order[:, : k - 2], axis=1)
    batch = max(1, 350000 // (height * (k - 2)))
    pairs = []
    for start in range(0, len(active), batch):
        rows = active[start : start + batch]
        cols = candidates[start : start + batch]
        a = np.repeat(right[rows], k - 2, axis=0)
        b = right[cols.ravel(), ::-1]
        values = np.asarray(metric(a, b))
        if (
            values.shape != (len(a),)
            or values.dtype.kind != "f"
            or not np.all(np.isfinite(values))
            or np.any(values < 0)
        ):
            raise ValueError("Invalid seam costs")
        costs = values.reshape(cols.shape)
        winners = np.argsort(costs, axis=1, kind="stable")[:, :2]
        best, second = np.take_along_axis(costs, winners, axis=1).T
        ratios = (best.astype(float) + 1e-12) / (second + 1e-12)
        for ratio, i, j in zip(
            ratios.tolist(),
            rows.tolist(),
            cols[np.arange(len(rows)), winners[:, 0]].tolist(),
            strict=True,
        ):
            if ratio < 1:
                pairs.append(
                    (
                        ratio,
                        i + 1 if i < n else n - i - 1,
                        -j - 1 if j < n else j - n + 1,
                    )
                )
    return sorted(pairs)


def _pack(proposals, rows, cols):
    n = rows * cols
    components = {i: [i] for i in range(1, n + 1)}
    owner = list(range(n + 1))
    for _, left, right in proposals:
        x, y = owner[abs(left)], owner[abs(right)]
        if x == y:
            continue
        a, b = components[x], components[y]
        if len(a) + len(b) > cols:
            continue
        if a[-1] != left:
            if a[0] != -left:
                continue
            a = [-i for i in reversed(a)]
        if b[0] != right:
            if b[-1] != -right:
                continue
            b = [-i for i in reversed(b)]
        key = min(x, y)
        del components[max(x, y)]
        components[key] = a + b
        for i in components[key]:
            owner[abs(i)] = key
    ranked = sorted(components, key=lambda i: (-len(components[i]), i))
    return np.array([i for k in ranked for i in components[k]], dtype=np.int32).reshape(
        rows, cols
    )


def assemble_chains(tiles, rows, cols, metric):
    return _pack(_propose(tiles, metric), rows, cols)


def solve(tiles, rows, cols):
    return assemble_chains(tiles, rows, cols, cost)
