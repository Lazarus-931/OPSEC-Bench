"""Replay the unranked facing-edge diagnostic, keeping both boards available."""

import argparse
import difflib
import json
from pathlib import Path

import numpy as np

from ..commercial import cutters
from ..size_ladder.evaluate import dump, evaluate
from .api_study import audit, check_cases
from .export import export
from .report import aggregate, verify_and_render

ROOT = Path("evidence/direction")
ORIGINAL = "gpt-6.2-sol"
REVISION = "reversed"
SOURCE = Path("evidence/low")


def revision():
    audit(ORIGINAL, SOURCE)
    before = (SOURCE / "submissions" / ORIGINAL / "solver.py").read_text()
    after = before.replace("cKDTree(f[ids]", "cKDTree(_features(e[:, ::-1])[ids]")
    after = after.replace("e[t ^ 1]", "e[t ^ 1, ::-1]").replace(
        "g[t ^ 1]", "g[t ^ 1, ::-1]"
    )
    return before, after


def prepare():
    before, after = revision()
    folder = ROOT / REVISION
    folder.mkdir()
    (folder / "solver.py").write_text(after)
    diff = difflib.unified_diff(
        before.splitlines(True),
        after.splitlines(True),
        fromfile="original",
        tofile="reversed",
    )
    (ROOT / "direction.diff").write_text("".join(diff))


def study(execute, workers):
    if (ROOT / REVISION / "solver.py").read_text() != revision()[1]:
        raise ValueError("Additional changes to the unranked test")
    results = evaluate(
        ROOT / "trials",
        (REVISION,),
        workers,
        not execute,
        suite=cutters,
        solver_root=ROOT,
    )
    check_cases(results)
    previous = SOURCE / "trials" / "b"
    prior = json.loads((previous / "scores.json").read_text())
    check_cases(prior)
    if prior["solvers"][ORIGINAL] != audit(ORIGINAL, SOURCE)["solver_sha256"]:
        raise ValueError("Original submission mismatch")
    cases = results["cases"]
    for row, base in zip(cases, prior["cases"], strict=True):
        row["results"][ORIGINAL] = base["results"][ORIGINAL]
    models = [ORIGINAL, REVISION]
    with (
        np.load(previous / f"{ORIGINAL}.npz", allow_pickle=False) as a,
        np.load(ROOT / "trials" / f"{REVISION}.npz", allow_pickle=False) as b,
    ):
        verify_and_render(
            cases, {ORIGINAL: a, REVISION: b}, ROOT, models, "directionBoards"
        )
    summary = {m: aggregate(cases, m) for m in (*models, "random")}
    export(ROOT, cases, models)
    dump(ROOT / "summary.json", summary)
    payload = {"summary": summary, "models": models, "cases": cases}
    (ROOT / "index.js").write_text(
        "const directionData=" + json.dumps(payload, separators=(",", ":")) + ";\n"
    )
    for m in models:
        print(
            m,
            summary[m]["valid"],
            summary[m]["joins"]["mean"],
            summary[m]["exact"]["mean"],
        )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--prepare", action="store_true")
    mode.add_argument("--run", action="store_true")
    parser.add_argument("--workers", type=int, default=1)
    args = parser.parse_args()
    if args.prepare:
        prepare()
    else:
        study(args.run, args.workers)
