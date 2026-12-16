"""Private audit after freezing the observation tools. Results never enter the solver."""

import argparse
import json
from pathlib import Path

import numpy as np
from PIL import Image
from scipy.spatial import cKDTree

from .challenge import HEIGHT, PX, WIDTH, N
from .score import unique_mask
from .tabletop import scatter


def recall(edge, other, source, turns, unique):
    piece, side = np.divmod(edge, 4)
    a = source[piece]
    direction = (side - turns[piece]) % 4
    y, x = np.divmod(a, WIDTH)
    y = y + np.array([-1, 0, 1, 0])[direction]
    x = x + np.array([0, 1, 0, -1])[direction]
    inside = (y >= 0) & (y < HEIGHT) & (x >= 0) & (x < WIDTH)
    b = np.clip(y * WIDTH + x, 0, N - 1)
    mask = inside & unique[a] & unique[b]
    opposite = np.argsort(source)[b]
    needed = opposite * 4 + (direction + 2 + turns[opposite]) % 4
    key = np.minimum(a, b) * N + np.maximum(a, b)
    valid = mask & (other == needed[:, None]).any(1)
    return len(np.unique(key[valid]))


def audit(row, observations, candidates, original):
    xy = observations["xy"]
    rng = np.random.default_rng(row["seed"])
    dist, source = cKDTree(scatter(rng)).query(xy)
    if len(np.unique(source)) != N or len(xy) != N or dist.max() > 2:
        raise ValueError("Expected one estimate per fragment")
    degrees = np.degrees(rng.uniform(-np.pi, np.pi, N))[source] + observations["cw"]
    turns = np.rint(degrees / 90).astype(int)
    err = np.abs(degrees - turns * 90)
    if err.max() > 10:
        raise ValueError("Review missed orientation before scoring recall")
    record = {
        "type": row["type"],
        "centers": len(source),
        "exact_centers": int((dist == 0).sum()),
        "max_angle_error": round(float(err.max()), 6),
        "p95_angle_error": round(float(np.quantile(err, 0.95)), 6),
    }
    tiles = (
        original.reshape(HEIGHT, PX, WIDTH, PX, 3)
        .transpose(0, 2, 1, 3, 4)
        .reshape(N, PX, PX, 3)
    )
    unique = unique_mask(tiles)
    u = unique.reshape(HEIGHT, WIDTH)
    record["possible"] = int((u[:-1] & u[1:]).sum() + (u[:, :-1] & u[:, 1:]).sum())
    if candidates is not None:
        edges = candidates["edge"]
        record["queries"] = len(edges)
        for name in ("raw", "learned"):
            order = np.argsort(-candidates[name], axis=1, kind="stable")
            others = np.take_along_axis(candidates["other"], order, axis=1)
            record[name] = {
                str(k): recall(edges, others[:, :k], source, turns, unique)
                for k in (1, 4, 16)
            }
    return record


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("lenses", type=Path)
    cli.add_argument("--edges", type=Path)
    cli.add_argument("--suite", choices=("wood", "docwood", "moon"), default="wood")
    args = cli.parse_args()
    prints = {"wood": "tabletop", "docwood": "records", "moon": "moon"}[args.suite]
    manifest = "moon/wood" if args.suite == "moon" else args.suite
    rows = json.loads(Path(f"evidence/{manifest}.json").read_text())
    results = []
    for i, row in enumerate(rows, 1):
        with np.load(args.lenses / f"{i}.npz") as observations:
            candidates = None
            if args.edges:
                with np.load(args.edges / f"{i}.npz") as data:
                    candidates = dict(data)
            with Image.open(f"evidence/{prints}/prints/{i}.png") as f:
                results.append(audit(row, observations, candidates, np.asarray(f)))
    print(json.dumps(results, indent=2))
