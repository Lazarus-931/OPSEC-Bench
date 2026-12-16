"""Cross-check each answer, aggregate rates and publish compact local gallery data."""

import base64
import hashlib
import json
import zlib
from contextlib import ExitStack

import numpy as np

from ..commercial import cutters
from ..commercial.report import recount
from ..size_ladder.core import REPEATS, deal, decode, distinct
from ..size_ladder.evaluate import dump
from .evaluate import group_members
from .export import export
from .prepare import MODELS, ROOT

TRIALS = ROOT / "trials"


def aggregate(cases, model):
    """Compute equal-weight means, with a separate denominator for each board."""
    shape = (len(cutters.PRINTS), len(cutters.CUTS), REPEATS)
    outcomes = [r["results"][model] for r in cases]
    valid = np.array([r.get("status", "valid") == "valid" for r in outcomes]).reshape(
        shape
    )
    summary = {"valid": int(valid.sum()), "valid_cells": valid.sum(2).tolist()}
    for metric, total in (("joins", "possible"), ("exact", "distinct")):
        raw = np.array([r[metric] / r[total] for r in outcomes]).reshape(shape)
        summary[metric] = {
            "mean": float(raw.mean()),
            "sizes": raw.mean((0, 2)).tolist(),
            "pages": raw.mean((1, 2)).tolist(),
            "cells": raw.mean(2).tolist(),
            "perfect": int((raw == 1).sum()),
            "leave_one_page_out": [
                float(np.delete(raw, p, axis=0).mean()) for p in range(shape[0])
            ],
        }
    return summary


def combine(trials):
    reference = json.loads((cutters.ROOT / "trials" / "scores.json").read_text())[
        "cases"
    ]
    for row in reference:
        row["results"] = {"random": row["results"]["random"]}
    for group in range(1, 4):
        results = json.loads((trials / f"group-{group}" / "scores.json").read_text())
        if set(group_members(group)) != set(results["solvers"]):
            raise ValueError("Group differs from enrollment")
        for name, digest in results["solvers"].items():
            if (
                hashlib.sha256((ROOT / name / "solver.py").read_bytes()).hexdigest()
                != digest
            ):
                raise ValueError(f"Submission changed for {name}")
        for row, case in zip(reference, results["cases"], strict=True):
            if (
                row["key"] != case["key"]
                or row["sha256"] != case["sha256"]
                or case["results"]["random"] != row["results"]["random"]
            ):
                raise ValueError("Input mismatch")
            row["results"].update(case["results"])
    return reference


def encode(array):
    if np.max(np.abs(array)) > 32767:
        raise ValueError("Viewer needs wider indices")
    return base64.b64encode(zlib.compress(array.astype("<i2").tobytes(), 3)).decode()


def verify_and_render(
    cases, archives, destination, models=MODELS, variable="galleryBoards"
):
    for p, title in enumerate(cutters.PRINTS):
        pixels = cutters.sheet(title)
        preview = {}
        for t, cut in enumerate(cutters.CUTS):
            tiles, shape = cutters.split(pixels, cut)
            unique = distinct(tiles)
            for repeat in range(REPEATS):
                row = cases[(len(cutters.CUTS) * p + t) * REPEATS + repeat]
                key = f"p{p}_c{t}_r{repeat}"
                observed, source = deal(tiles, p + cutters.SEED_OFFSET, t, repeat)
                if (
                    key != row["key"]
                    or hashlib.sha256(observed).hexdigest() != row["sha256"]
                ):
                    raise ValueError(f"Changed input {key}")
                preview[key] = {}
                for model in (*models, "random"):
                    result = row["results"][model]
                    layout = (
                        source.reshape(shape)
                        if model == "random"
                        else decode(archives[model][key], source, shape)
                    )
                    if recount(layout, unique) != (
                        result["joins"],
                        result["possible"],
                        result["exact"],
                    ):
                        raise ValueError(f"Recount failed {model} {key}")
                    preview[key][model] = encode(layout)
        script = json.dumps(preview, separators=(",", ":"))
        (destination / f"page-{p}.js").write_text(f"{variable}[{p}]={script};\n")


def main():
    cases = combine(TRIALS)
    with ExitStack() as stack:
        archives = {
            name: stack.enter_context(
                np.load(TRIALS / f"group-{g}" / f"{name}.npz", allow_pickle=False)
            )
            for g in range(1, 4)
            for name in group_members(g)
        }
        verify_and_render(cases, archives, ROOT)
    summary = {m: aggregate(cases, m) for m in (*MODELS, "random")}
    export(ROOT, cases, MODELS)
    dump(ROOT / "summary.json", summary)
    data = {"models": MODELS, "summary": summary, "cases": cases}
    (ROOT / "index.js").write_text(
        "const galleryData=" + json.dumps(data, separators=(",", ":")) + ";\n"
    )
    for m in sorted(summary, key=lambda name: -summary[name]["joins"]["mean"]):
        result = summary[m]
        print(
            m,
            result["valid"],
            f"{result['joins']['mean']:.2%}",
            f"{result['exact']['mean']:.2%}",
        )


if __name__ == "__main__":
    main()
