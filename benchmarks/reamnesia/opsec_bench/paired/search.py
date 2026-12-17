"""Rank candidate mates without passing the reference to the distance function."""

import argparse
import csv
from pathlib import Path

import numpy as np
from scipy.spatial.distance import cdist

METHODS = ("pixel", "astra")


def distances(outgoing, incoming):
    length = outgoing.shape[1]
    x, y = outgoing[..., 0], incoming[..., 0]
    x1, y1 = outgoing[..., 1], incoming[..., 1]
    pixel = cdist(x, y, "sqeuclidean") / length
    error = cdist(x, y, "cityblock")
    error += 0.5 * cdist(2 * x - x1, y, "cityblock")
    error += 0.5 * cdist(x, 2 * y - y1, "cityblock")
    return pixel, error / length


def slide(x, y, radius):
    best = distances(x, y)
    for shift in range(1, radius + 1):
        for a, b in ((x[:, shift:], y[:, :-shift]), (x[:, :-shift], y[:, shift:])):
            for z, score in zip(best, distances(a, b), strict=True):
                np.minimum(z, score, out=z)
    return best


def ranks(matrix, targets):
    ids = np.arange(len(targets))
    cost = matrix[ids, targets]
    if not np.isfinite(cost).all():
        raise ValueError("Ineligible reference")
    # Worst rank in a tie gives no top-1 credit for an arbitrary choice.
    rank = (matrix <= cost[:, None] + 1e-10).sum(1)
    return rank


def pooled(x, y, pairs):
    n = len(x)
    bank = np.concatenate([x, y[:, ::-1]])
    a, b = pairs.T
    q = np.concatenate([a, b + n])
    expected = np.concatenate([b + n, a])
    result = np.empty((2, len(q)), int)
    for start in range(0, len(q), 96):
        sl = slice(start, start + 96)
        ids = q[sl]
        rows = np.arange(len(ids))
        for k, score in enumerate(distances(bank[ids], bank[:, ::-1])):
            score[rows, ids % n] = np.inf
            score[rows, ids % n + n] = np.inf
            result[k, sl] = ranks(score, expected[sl])
    return result.reshape(2, 2, len(pairs))


def local(x, y, pairs, groups, control, radius):
    out = np.empty((2, 2, len(pairs)), int)
    for key in np.unique(groups):
        pieces = np.flatnonzero(groups == key)
        chosen = np.flatnonzero(groups[pairs[:, 0]] == key)
        if not len(chosen):
            continue
        a, b = np.searchsorted(pieces, pairs[chosen]).T
        for k, score in enumerate(slide(x[pieces], y[pieces], radius)):
            if not control:
                np.fill_diagonal(score, np.inf)
            out[k, 0, chosen] = ranks(score[a], b)
            out[k, 1, chosen] = ranks(score.T[b], a)
    return out


def summarize(result):
    hit = result == 1
    out = {"joins": result.shape[-1], "both": int((hit[0] & hit[1]).sum())}
    for k, name in enumerate(METHODS):
        out[name] = int(hit[k].sum())
        out[name + "_top5"] = int((result[k] <= 5).sum())
        out[name + "_mutual"] = int(hit[k].all(axis=0).sum())
    return out


def analyze(base, dataset):
    with np.load(base / (dataset + ".npz")) as data:
        groups, keys, features, pairs = [
            data[k] for k in ("groups", "keys", "profiles", "links")
        ]
    if not (groups[pairs[:, 0]] == groups[pairs[:, 1]]).all():
        raise ValueError("Cross-panel reference")
    control = dataset == "scans"
    tests = (
        [("board", 0, False)]
        if control
        else [
            ("pool", 0, False),
            ("pool_inset", 1, False),
            ("panel", 0, False),
            ("panel_inset", 1, False),
            ("panel_slide", 1, True),
        ]
    )
    for condition, depth, sliding in tests:
        x, y = features[:, depth, 1], features[:, depth, 0]
        if control:
            x, y = y, x
        global_search = condition.startswith("pool")
        if global_search:
            result = pooled(x, y, pairs)
        else:
            radius = x.shape[1] // 4 if sliding else 0
            result = local(x, y, pairs, groups, control, radius)
        print(dataset, condition, summarize(result), flush=True)
        for key in keys:
            mask = groups[pairs[:, 0]] == key
            size = np.count_nonzero(groups == key)
            candidates = (
                2 * (len(groups) - 1)
                if global_search
                else max(0, size - int(not control))
            )
            yield dict(
                dataset=dataset,
                condition=condition,
                group=key,
                size=size,
                candidates=candidates,
                **summarize(result[:, :, mask]),
            )


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("folder", type=Path)
    cli.add_argument("output", type=Path)
    cli.add_argument("sets", nargs="+", choices=["panels", "half0", "half1", "scans"])
    args = cli.parse_args()
    writer = None
    with args.output.open("x") as stream:
        for dataset in args.sets:
            for row in analyze(args.folder, dataset):
                if writer is None:
                    writer = csv.DictWriter(
                        stream, fieldnames=list(row), lineterminator="\n"
                    )
                    writer.writeheader()
                writer.writerow(row)
            stream.flush()


if __name__ == "__main__":
    main()
