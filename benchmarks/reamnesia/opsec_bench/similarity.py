"""Search all development prints by ink layout and calibrate against cell permutations."""

import argparse
import json
from pathlib import Path

import numpy as np
from PIL import Image

from .challenge import HEIGHT, PX, WIDTH, N
from .tabletop import PRINT_FOLDERS, SUITES

ROOT = Path("evidence")
SEED = 49903
DRAWS = 999


def descriptor(image):
    """One scalar per square millimeter. Centering removes mean ink coverage."""
    ink = 255 - image.reshape(HEIGHT, PX, WIDTH, PX, 3).mean(axis=(1, 3, 4))
    vector = ink.ravel() - ink.mean()
    length = np.sqrt(np.sum(vector**2))
    if length == 0:
        raise ValueError("No spatial contrast")
    return vector / length


def read(path):
    with Image.open(path) as image:
        if image.size != (WIDTH * PX, HEIGHT * PX):
            raise ValueError(f"Wrong page size in {path}")
        return descriptor(np.asarray(image.convert("RGB")))


def gallery(*, include_moon=False):
    sources = {"Poster": read(ROOT / "challenge/original.png")}
    for suite, spec in SUITES.items():
        if suite == "moon" and not include_moon:
            continue
        folder = PRINT_FOLDERS[suite]
        for i, (name, _) in enumerate(spec.PAGES, 1):
            sources[name] = read(ROOT / folder / "prints" / f"{i}.png")
    return sources


def search(query, target, sources, draws=DRAWS):
    if target not in sources:
        raise ValueError("Unknown search target")
    scores = {k: float(np.sum(query * v)) for k, v in sources.items()}
    ranking = sorted(scores, key=scores.get, reverse=True)
    ref = sources[target]
    rng = np.random.default_rng(SEED)
    null = np.empty(draws)
    for i in range(draws):
        null[i] = np.sum(rng.permutation(query) * ref)
    lo, hi = np.quantile(null, [0.025, 0.975])
    return {
        "target": target,
        "rank": ranking.index(target) + 1,
        "nearest": ranking[0],
        "similarity": round(scores[target], 8),
        "random_mean": round(float(null.mean()), 8),
        "random_95pct_range": [round(float(lo), 8), round(float(hi), 8)],
        "random_at_least_observed": int((null >= scores[target]).sum()),
        "ranking": {k: round(scores[k], 8) for k in ranking},
    }


def compare(roots, suite=None):
    sources = gallery(include_moon=suite == "moon")
    result = {"seed": SEED, "permutations_per_query": DRAWS, "cells": N, "runs": {}}
    for root in roots:
        if root.name in result["runs"]:
            raise ValueError("Each submission needs a unique directory name")
        if suite is None and (root / "scored.png").exists():
            tasks = [("Poster", root)]
        else:
            folders = sorted(
                p for p in root.iterdir() if p.is_dir() and p.name.isdigit()
            )
            options = [suite] if suite else ["series", "records"]
            matches = [
                SUITES[k] for k in options if len(SUITES[k].PAGES) == len(folders)
            ]
            if len(matches) != 1:
                raise ValueError(
                    "Unknown submission suite. Set --suite for single-page trials."
                )
            spec = matches[0]
            tasks = [(row[0], root / str(i)) for i, row in enumerate(spec.PAGES, 1)]
        result["runs"][root.name] = [
            search(read(folder / "scored.png"), name, sources) for name, folder in tasks
        ]
    return result


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("submissions", nargs="+", type=Path)
    cli.add_argument("--suite", choices=SUITES)
    args = cli.parse_args()
    print(json.dumps(compare(args.submissions, args.suite), indent=2))
