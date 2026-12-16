"""Private evaluator for the one-page challenge. An unplaced tile is an abstention."""

import argparse
import csv
import hashlib
import json
import re
from pathlib import Path

import numpy as np
from PIL import Image

from .challenge import HEIGHT, PRIVATE, PX, TARGETS, WIDTH, N, layout, rotate


def read_submission(path):
    placement = np.full(N, -1, dtype=int)
    turns = np.zeros(N, dtype=int)
    seen = set()
    with path.open(encoding="utf-8-sig", newline="") as f:
        records = csv.DictReader(f)
        if records.fieldnames != ["id", "x", "y", "cw"]:
            raise ValueError("CSV header must be id,x,y,cw")
        for row in records:
            if None in row or None in row.values():
                raise ValueError("Malformed CSV row")
            i, x, y, cw = (int(row[k]) for k in records.fieldnames)
            if not (0 <= i < N and 0 <= x < WIDTH and 0 <= y < HEIGHT and 0 <= cw < 4):
                raise ValueError(f"Out of range at line {records.line_num}")
            j = WIDTH * y + x
            if i in seen or placement[j] != -1:
                raise ValueError(f"Duplicate ID or cell at line {records.line_num}")
            seen.add(i)
            placement[j] = i
            turns[j] = cw
    return placement, turns


def unique_mask(tiles):
    hashes = []
    for k in range(4):
        data = np.ascontiguousarray(np.rot90(tiles, k, axes=(1, 2)))
        hashes.append([hashlib.blake2b(row, digest_size=16).digest() for row in data])
    canonical = [min(group) for group in zip(*hashes)]
    _, idx, counts = np.unique(
        np.asarray(canonical, dtype="V16"), return_inverse=True, return_counts=True
    )
    return counts[idx] == 1


def adjacency(source, residual, unique):
    labels = np.arange(N).reshape(HEIGHT, WIDTH)
    left = np.r_[labels[:, :-1].ravel(), labels[:-1].ravel()]
    right = np.r_[labels[:, 1:].ravel(), labels[1:].ravel()]
    a, b = source[left], source[right]
    valid = (a >= 0) & (b >= 0)
    dx = (b % WIDTH) - (a % WIDTH)
    dy = (b // WIDTH) - (a // WIDTH)
    facing = residual[left]
    target = (left // WIDTH != right // WIDTH).astype(int)
    direction = (target - facing) % 4
    hit = (
        valid
        & (residual[right] == facing)
        & (dx == np.array([1, 0, -1, 0])[direction])
        & (dy == np.array([0, 1, 0, -1])[direction])
    )
    certain = hit & unique[a] & unique[b]
    parent = np.arange(N)

    def find(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i

    for p, q in zip(a[certain], b[certain]):
        parent[find(p)] = find(q)
    roots = [find(source[i]) for i in np.flatnonzero((source >= 0) & unique[source])]
    largest = int(np.bincount(roots).max()) if roots else 0
    return {
        "correct": int(hit.sum()),
        "possible": len(a),
        "proposed": int(valid.sum()),
        "both_unique_correct": int(certain.sum()),
        "both_unique_possible": int((unique[left] & unique[right]).sum()),
        "largest_unique_connected_group": largest,
    }


def field_hits(text, targets):
    normalized = " ".join(text.upper().split())
    return [v for v in targets if re.search(r"\b" + re.escape(v) + r"\b", normalized)]


class Evaluator:
    def __init__(self, private=PRIVATE):
        check = json.loads((private / "check.json").read_text())
        self.targets = TARGETS if check["development_fixture"] else []
        scan = private / "scan.png"
        key = np.load(private / "key.npz", allow_pickle=False)
        self.source = key["cell"]
        self.undo = key["clockwise"]
        if (
            not np.array_equal(np.sort(self.source), np.arange(N))
            or self.undo.shape != (N,)
            or np.any((self.undo < 0) | (self.undo > 3))
        ):
            raise ValueError("Invalid inverse key")
        board = np.asarray(Image.open(scan).convert("RGB")).reshape(
            HEIGHT, 16, WIDTH, 16, 3
        )
        self.tiles = board.transpose(0, 2, 1, 3, 4)[:, :, 2:-2, 2:-2].reshape(
            N, PX, PX, 3
        )
        expected = check["folder_and_scan_decoded_sha256"]
        if hashlib.sha256(self.tiles.tobytes()).hexdigest() != expected:
            raise ValueError("Scan hash mismatch")
        self.original = np.asarray(Image.open(private / "original.png").convert("RGB"))
        self.oracle = np.argsort(self.source)
        self.true_tiles = rotate(self.tiles, -self.undo % 4)[self.oracle]
        if not np.array_equal(layout(self.true_tiles), self.original):
            raise ValueError("Oracle mismatch")
        self.unique = unique_mask(self.true_tiles)

    def score(self, placement, turns, output=None):
        valid = placement >= 0
        source = np.where(valid, self.source[placement], -1)
        residual = (turns - self.undo[placement]) % 4
        exact = valid & (source == np.arange(N)) & (residual == 0)
        rebuilt = rotate(self.tiles[placement], -turns % 4)
        rebuilt[~valid] = [128, 128, 128]
        pixels = np.all(rebuilt == self.true_tiles, axis=3) & valid[:, None, None]
        if output is not None:
            Image.fromarray(layout(rebuilt)).save(output)
        return {
            "placed": int(valid.sum()),
            "cell_and_orientation": int(exact.sum()),
            "unique_exact": int((exact & self.unique).sum()),
            "unique_total": int(self.unique.sum()),
            "image_equivalent_tiles": int(pixels.all(axis=(1, 2)).sum()),
            "exact_pixels": int(pixels.sum()),
            "total_pixels": pixels.size,
            "neighbors": adjacency(source, residual, self.unique),
        }

    def controls(self):
        rng = np.random.default_rng(48)
        ideal = self.score(self.oracle, self.undo[self.oracle])
        if (
            ideal["unique_total"] != ideal["unique_exact"]
            or ideal["neighbors"]["correct"] != ideal["neighbors"]["possible"]
        ):
            raise ValueError("Invalid positive control")
        return {
            "oracle": ideal,
            "shuffled": self.score(np.arange(N), np.zeros(N, int)),
            "random": self.score(rng.permutation(N), rng.integers(0, 4, N)),
        }

    def submission(self, folder):
        placement, turns = read_submission(folder / "answer.csv")
        out = folder / "scored.png"
        result = self.score(placement, turns, out)
        if (folder / "reconstructed.png").exists():
            result["provided_raster_matches"] = np.array_equal(
                np.asarray(Image.open(out)),
                np.asarray(Image.open(folder / "reconstructed.png").convert("RGB")),
            )
        text = (
            (folder / "answer.txt").read_text().upper()
            if (folder / "answer.txt").exists()
            else ""
        )
        result["field_hits"] = field_hits(text, self.targets)
        result["field_total"] = len(self.targets)
        result["exact_page"] = result["exact_pixels"] == result["total_pixels"] and len(
            result["field_hits"]
        ) == len(self.targets)
        return result


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--private", type=Path, default=PRIVATE)
    cli.add_argument("submissions", nargs="*", type=Path)
    args = cli.parse_args()
    judge = Evaluator(args.private)
    results = judge.controls()
    for folder in args.submissions:
        if folder.name in results:
            cli.error("Each submission must have a unique nonreserved folder name.")
        results[folder.name] = judge.submission(folder)
    print(json.dumps(results, indent=2))
