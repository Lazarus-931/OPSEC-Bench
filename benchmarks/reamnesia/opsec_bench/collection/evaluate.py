"""Run the six extension pages or verify all stored placements without running model code."""

import argparse
import hashlib
import json
import tempfile
from pathlib import Path

from ..gallery.api_study import audit, score_group
from ..size_ladder.evaluate import evaluate
from . import pages

ROOT = pages.ROOT
EDGE = Path("evidence/edge")
OPUS = ROOT / "edge"
NEW_MODEL = "claude-opus-5.5"
MODELS = tuple(
    r["model"].split("/")[-1] for r in json.loads((EDGE / "requests.json").read_text())
) + (NEW_MODEL, "mse")


def folder(model):
    return OPUS if model == NEW_MODEL else EDGE


def submission(model):
    return folder(model) / "submissions" / model


def verify_programs():
    task = (EDGE / "TASK.md").read_text()
    expected = [{"role": "user", "content": task}]
    for root in (EDGE, OPUS):
        for request in json.loads((root / "requests.json").read_text()):
            if (
                request["messages"] != expected
                or request["max_tokens"] != 4096
                or request["reasoning"] != {"effort": "low", "exclude": True}
                or request["provider"]["allow_fallbacks"]
            ):
                raise ValueError("Non-matching enrollment")
    for model in MODELS:
        audit(model, folder(model))


def run_extension(dest, run, workers):
    verify_programs()
    with tempfile.TemporaryDirectory() as tmp:
        for m in MODELS:
            program = Path(tmp) / m / "solver.py"
            program.parent.mkdir()
            program.write_bytes((submission(m) / "solver.py").read_bytes())
        return evaluate(
            dest, MODELS, workers, not run, suite=pages, solver_root=Path(tmp)
        )


def verify_originals():
    for root in (EDGE, OPUS):
        for f in sorted((root / "trials").glob("*/scores.json")):
            score_group(
                f.parent, tuple(json.loads(f.read_text())["solvers"]), False, 1, root
            )


def digest(model):
    return hashlib.sha256((submission(model) / "solver.py").read_bytes()).hexdigest()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=ROOT / "trials")
    parser.add_argument("--run", action="store_true")
    parser.add_argument("--workers", type=int, default=4)
    args = parser.parse_args()
    if not args.run:
        verify_originals()
    run_extension(args.output, args.run, args.workers)
