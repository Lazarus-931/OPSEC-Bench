"""Image-only assembly baseline with configurable edge scores and collision checks."""

import argparse
import csv
from pathlib import Path

import numpy as np

DELTAS = (-1j, 1, 1j, -1)


def proposals(data, score):
    ids, others, s = data["edge"], data["other"], data[score]
    best = np.argsort(-s, axis=1, kind="stable")
    first = best[:, 0]
    r = np.arange(len(ids))
    top = s[r, first]
    alt = s[r, best[:, 1]]
    partners = others[r, first]
    lookup = np.searchsorted(ids, partners)
    mutual = partners[lookup] == ids
    strength = (top - alt) + 0.25 * top + mutual * 2
    order = np.argsort(-strength, kind="stable")
    return zip(ids[order].tolist(), partners[order].tolist())


def alternatives(data):
    """Include lower-ranked seams when the preferred partner has stronger alternatives."""
    ids, partners, score = data["edge"], data["other"], data["learned"]
    rows = np.arange(len(ids))[:, None]
    cols = np.searchsorted(ids, partners)
    key = (rows * len(ids) + cols).ravel()
    order = np.argsort(key)
    where = np.searchsorted(key[order], cols * len(ids) + rows).clip(max=len(order) - 1)
    opposite = order[where]
    reciprocal = key[opposite] == cols * len(ids) + rows
    reverse = np.where(reciprocal, score.ravel()[opposite], score - 3)
    combined = 0.5 * (score + reverse)
    top = np.argsort(-score, axis=1, kind="stable")[:, :2]
    first, second = np.take_along_axis(score, top, 1).T
    preferred = cols[rows, top[:, :1]][:, 0]
    alternative = np.where(cols == preferred[:, None], second[:, None], first[:, None])
    rival = np.where(rows == preferred[cols], second[cols], first[cols])
    confidence = combined - 0.42 * (alternative + rival)
    pick = np.argsort(-confidence, kind="stable")[:, :3]
    row, col = np.unravel_index(
        np.argsort(-confidence[rows, pick].ravel(), kind="stable"), pick.shape
    )
    chosen = pick[row, col]
    return zip(ids[row].tolist(), partners[row, chosen].tolist())


def groups(n, links, limit=180):
    """Each component has its own integer coordinate frame in complex image coordinates."""
    index = list(range(n))
    clusters = {}
    for a, b in links:
        p, e = divmod(a, 4)
        q, f = divmod(b, 4)
        i, j = index[p], index[q]
        if i == j:
            continue
        one = clusters.setdefault(i, {p: (0j, 0)})
        two = clusters.setdefault(j, {q: (0j, 0)})
        if len(one) + len(two) > limit:
            continue
        if len(one) < len(two):
            p, q, e, f, i, j, one, two = q, p, f, e, j, i, two, one
        first, k = one[p]
        second, l = two[q]
        side = (e + k) % 4
        turn = (side + 2 - f - l) % 4
        shift = first + DELTAS[side] - second * 1j**turn
        occupied = {z for z, _ in one.values()}
        moved = {u: (z * 1j**turn + shift, (t + turn) % 4) for u, (z, t) in two.items()}
        if any(z in occupied for z, _ in moved.values()):
            continue
        one.update(moved)
        del clusters[j]
        for u in moved:
            index[u] = i
    return sorted((c for c in clusters.values() if len(c) > 1), key=len, reverse=True)


def pack(components, width=210, height=297):
    board = np.full((height, width), -1)
    turn = np.zeros_like(board)
    boxes = []
    for group in components:
        data = list(group.values())
        x, y = np.asarray([(int(z.real), int(z.imag)) for z, _ in data]).T
        x -= x.min()
        y -= y.min()
        boxes.append(
            (
                y.max() + 1,
                x.max() + 1,
                np.array(list(group)),
                y,
                x,
                [k for _, k in data],
            )
        )
    top = left = line = 0
    for h, w, ids, y, x, t in sorted(boxes, key=lambda v: -v[0]):
        if left + w > width:
            top += line
            left = line = 0
        if top + h > height or w > width:
            continue
        board[top + y, left + x] = ids
        turn[top + y, left + x] = t
        left += w
        line = max(line, h)
    return board, turn


def export(path, board, turn, xy, cw):
    path.parent.mkdir(exist_ok=True, parents=True)
    with path.open("w", newline="") as f:
        rows = csv.writer(f, lineterminator="\n")
        rows.writerow(["u", "v", "x", "y", "cw"])
        for y, x in zip(*np.where(board >= 0)):
            j = board[y, x]
            rows.writerow([*xy[j], x, y, round((cw[j] + turn[y, x] * 90) % 360, 6)])


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("lenses", type=Path)
    cli.add_argument("edges", type=Path)
    cli.add_argument("output", type=Path)
    cli.add_argument(
        "--alternatives",
        action="store_true",
        help="Also test competing second and third choices",
    )
    args = cli.parse_args()
    for file in sorted(args.lenses.glob("*.npz")):
        with np.load(file) as info, np.load(args.edges / file.name) as data:
            for key in (
                ["raw", "learned", "competing"]
                if args.alternatives
                else ["raw", "learned"]
            ):
                links = (
                    alternatives(data) if key == "competing" else proposals(data, key)
                )
                pieces = groups(len(info["cw"]), links)
                board, turn = pack(pieces)
                export(
                    args.output / key / file.stem / "answer.csv",
                    board,
                    turn,
                    info["xy"],
                    info["cw"],
                )
                print(file.name, key, len(pieces), (board >= 0).sum(), flush=True)
