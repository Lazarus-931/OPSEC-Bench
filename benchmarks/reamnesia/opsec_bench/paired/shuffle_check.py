"""Verify order invariance, independently permuting the synthetic mates on each board."""

import argparse
import csv
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np

from .search import analyze


def permute(source, destination, control):
    rng = np.random.default_rng(8391)
    with np.load(source) as data:
        groups = data["groups"]
        features = data["profiles"]
        pairs = data["links"]
        keys = data["keys"]
    order = rng.permutation(len(features))
    other = order.copy()
    if control:
        for group in keys:
            members = np.flatnonzero(groups[order] == group)
            other[members] = rng.permutation(order[members])
    profiles = features[order].copy()
    profiles[:, :, 0 if control else 1] = features[other, :, 0 if control else 1]
    links = np.column_stack(
        (np.argsort(other)[pairs[:, 0]], np.argsort(order)[pairs[:, 1]])
    )
    np.savez(
        destination, groups=groups[order], profiles=profiles, links=links, keys=keys
    )


def check(folder):
    with (folder / "rank.csv").open() as stream:
        records = list(csv.DictReader(stream))
    with TemporaryDirectory() as temp:
        for dataset in ("panels", "scans", "half0", "half1"):
            filename = dataset + ".npz"
            permute(folder / filename, Path(temp) / filename, dataset == "scans")
            results = analyze(Path(temp), dataset)
            expected = [row for row in records if row["dataset"] == dataset]
            for row, want in zip(results, expected, strict=True):
                if {k: str(v) for k, v in row.items()} != want:
                    raise ValueError((dataset, row["condition"], row["group"]))
            print("Reproduced after permutation", dataset, len(expected), flush=True)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("folder", type=Path)
    check(cli.parse_args().folder)
