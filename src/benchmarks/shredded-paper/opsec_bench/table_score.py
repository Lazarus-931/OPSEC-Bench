"""Score tabletop submissions without replacing observed pixels with source pixels."""

import argparse
import csv
import hashlib
import json
from pathlib import Path

import numpy as np
from PIL import Image
from scipy.spatial import cKDTree

from .challenge import HEIGHT, PX, WIDTH, N, layout
from .score import adjacency, field_hits, unique_mask
from .tabletop import SUITES, scatter

MAX_CENTER_ERROR = 2
ANGLE_LIMITS = (5, 10, 15)


def load_layout(path, centers):
    observed = []
    destination = []
    rotations = []
    with path.open(encoding="utf-8-sig", newline="") as f:
        records = csv.reader(f)
        if next(records, None) != ["u", "v", "x", "y", "cw"]:
            raise ValueError("Expected u,v,x,y,cw")
        for u, v, x, y, cw in records:
            if (
                not 0 <= int(x) < WIDTH
                or not 0 <= int(y) < HEIGHT
                or not 0 <= float(cw) <= 360
            ):
                raise ValueError("Invalid position or clockwise rotation")
            observed.append((float(u), float(v)))
            destination.append(int(y) * WIDTH + int(x))
            rotations.append(float(cw))
    order = np.full(N, -1, dtype=int)
    degrees = np.zeros(N, dtype=float)
    if observed:
        dist, src = cKDTree(centers).query(observed)
        if np.any(dist > MAX_CENTER_ERROR):
            raise ValueError("Unknown center")
        if len(set(src)) != len(src) or len(set(destination)) != len(destination):
            raise ValueError("Duplicate fragment or cell")
        order[destination] = src
        degrees[destination] = rotations
    return order, degrees


def sample_tiles(image, centers, degrees):
    """Inverse sample each proposed turn about its measured chip center."""
    dy, dx = np.mgrid[0:PX, 0:PX].reshape(2, -1) - (PX - 1) / 2
    out = np.empty((len(centers), PX * PX, 3), np.uint8)
    for start in range(0, len(centers), 2048):
        ix = slice(start, start + 2048)
        radians = np.radians(degrees[ix, None])
        c, s = np.cos(radians).round(12), np.sin(radians).round(12)
        x, y = centers[ix].T
        u = np.rint(c * dx + s * dy).astype(int) + x[:, None]
        v = np.rint(-s * dx + c * dy).astype(int) + y[:, None]
        out[ix] = image[v, u]
    return out.reshape(-1, PX, PX, 3)


def metrics(order, cw, truth_degrees, unique):
    valid = order >= 0
    residual = (truth_degrees[order] + cw) % 360
    turns = np.rint(residual / 90).astype(int)
    error = np.abs(residual - turns * 90)
    exact_cell = valid & (order == np.arange(N))
    results = {
        "placed": int(valid.sum()),
        "unique_total": int(unique.sum()),
        "correct_cell": int(exact_cell.sum()),
    }
    for limit in ANGLE_LIMITS:
        aligned = valid & (error <= limit)
        exact = aligned & exact_cell & (turns % 4 == 0)
        results[str(limit)] = {
            "aligned": int(aligned.sum()),
            "correct_cell_and_orientation": int(exact.sum()),
            "unique_exact": int((exact & unique).sum()),
            "neighbors": adjacency(np.where(aligned, order, -1), turns % 4, unique),
        }
    return results


def evaluate(page, record, scene, submissions, suite="series"):
    pages = SUITES[suite].PAGES
    if record["type"] != pages[page - 1][0]:
        raise ValueError("Wrong document type")
    png = scene / f"{page}.png"
    if hashlib.sha256(png.read_bytes()).hexdigest() != record["sha256"]:
        raise ValueError("Wrong observation")
    rng = np.random.default_rng(record["seed"])
    centers = scatter(rng)
    degrees = np.degrees(rng.uniform(-np.pi, np.pi, N))
    source = scene / "prints" / f"{page}.png"
    if not source.is_file():
        source = (
            Path("evidence")
            / ("tabletop" if suite == "series" else "records")
            / "prints"
        ) / f"{page}.png"
    original = np.asarray(Image.open(source).convert("RGB"))
    if hashlib.sha256(original.tobytes()).hexdigest() != record["source_rgb_sha256"]:
        raise ValueError("Source print changed")
    unique = unique_mask(
        original.reshape(HEIGHT, PX, WIDTH, PX, 3)
        .transpose(0, 2, 1, 3, 4)
        .reshape(N, PX, PX, 3)
    )
    oracle = metrics(np.arange(N), -degrees, degrees, unique)
    if oracle["10"]["neighbors"]["correct"] != 2 * N - HEIGHT - WIDTH:
        raise ValueError("Oracle did not recover all seams")
    result = {
        "type": record["type"],
        "oracle": oracle,
        "random": metrics(rng.permutation(N), rng.uniform(0, 360, N), degrees, unique),
    }
    image = np.asarray(Image.open(png).convert("RGB"))
    for root in submissions:
        folder = root / str(page)
        order, rotation = load_layout(folder / "answer.csv", centers)
        row = metrics(order, rotation, degrees, unique)
        text = (
            (folder / "answer.txt").read_text()
            if (folder / "answer.txt").exists()
            else ""
        )
        row["field_hits"] = field_hits(text, pages[page - 1][1])
        row["field_total"] = len(pages[page - 1][1])
        rebuilt = sample_tiles(image, centers[order], rotation)
        rebuilt[order < 0] = [128, 128, 128]
        Image.fromarray(layout(rebuilt)).save(folder / "scored.png")
        result[root.name] = row
    return result


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("submissions", type=Path, nargs="*")
    cli.add_argument("--scene", type=Path, default=Path("evidence/tabletop"))
    cli.add_argument("--suite", choices=SUITES, default="series")
    args = cli.parse_args()
    names = [s.name for s in args.submissions]
    if len(set(names)) != len(names) or set(names) & {"oracle", "type", "random"}:
        cli.error("Expected unique nonreserved submission directory names")
    cases = json.loads(args.scene.with_suffix(".json").read_text())
    if len(cases) != len(SUITES[args.suite].PAGES):
        raise ValueError("Missing tabletop cases")
    print(
        json.dumps(
            [
                evaluate(i, row, args.scene, args.submissions, args.suite)
                for i, row in enumerate(cases, 1)
            ],
            indent=2,
        )
    )
