"""Run or replay a fixed group of reviewed programs on the commercial inputs."""

import argparse
import json
from pathlib import Path

from ..commercial import cutters
from ..size_ladder.evaluate import evaluate
from .prepare import MODELS, ROOT


def group_members(group):
    if group not in (1, 2, 3):
        raise ValueError("Unknown group")
    return MODELS[3 * (group - 1) : 3 * group]


def evaluate_group(group, output, execute, workers):
    scores = evaluate(
        output / f"group-{group}",
        group_members(group),
        workers,
        not execute,
        suite=cutters,
        solver_root=ROOT,
    )
    known = json.loads((cutters.ROOT / "trials" / "scores.json").read_text())["cases"]
    for original, case in zip(known, scores["cases"], strict=True):
        for field in ("key", "page", "repeat", "tier", "sha256"):
            if case[field] != original[field]:
                raise ValueError(f"Different {field} in {case['key']}")
        if original["results"]["random"] != case["results"]["random"]:
            raise ValueError("Baseline changed")
    return scores


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("output", type=Path)
    cli.add_argument("--group", type=int, choices=(1, 2, 3))
    cli.add_argument(
        "--run",
        action="store_true",
        help="Execute reviewed solver programs. Default replays stored answers.",
    )
    cli.add_argument("--workers", type=int, default=4)
    args = cli.parse_args()
    for group in [args.group] if args.group else [1, 2, 3]:
        results = evaluate_group(group, args.output, args.run, args.workers)
        for m in results["solvers"]:
            scores = [r["results"][m] for r in results["cases"]]
            print(
                m, sum(r["status"] == "valid" for r in scores), "valid of", len(scores)
            )
