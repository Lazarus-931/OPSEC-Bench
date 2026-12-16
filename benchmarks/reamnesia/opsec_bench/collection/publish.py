"""Recount the frozen ten-sheet trial and export a static viewer and flat data."""

import base64
import hashlib
import json
from contextlib import ExitStack
from pathlib import Path
from statistics import mean

import numpy as np
from PIL import Image

from ..commercial import cutters
from ..commercial.report import recount
from ..gallery.api_study import audit
from ..gallery.assembler import _propose
from ..gallery.export import export
from ..gallery.report import encode
from ..size_ladder.core import REPEATS, deal, decode, distinct, score
from ..size_ladder.evaluate import dump
from . import pages
from .evaluate import (
    EDGE,
    MODELS,
    OPUS,
    ROOT,
    digest,
    folder,
    submission,
    verify_programs,
)

PAPERS = tuple(cutters.PRINTS) + tuple(pages.PRINTS)
BASES = ("mse", "random")
ENTRIES = (*MODELS, "random")
INITIAL = [
    (
        "declaration",
        "Declaration of Independence",
        "Statutes at Large",
        "Historical print, first page",
    ),
    (
        "f1099nec",
        "Form 1099-NEC",
        "Internal Revenue Service",
        "Fictional entries on a void form",
    ),
    (
        "gao",
        "Social Security statement",
        "Social Security Administration",
        "Wanda Worker, fictional example",
    ),
    ("tomato", "Nix v. Hedden", "U.S. Supreme Court", "1893 · Tomato tariff ruling"),
]
LABELS = {
    "claude-fable-5.2": "Claude Fable 5.2",
    "claude-opus-5.5": "Claude Opus 5.5",
    "gemini-4-neon": "Gemini 4 Neon",
    "deepseek-v4.1-flash-1214": "DeepSeek V4.1 Flash 1214",
    "deepseek-v4-pro-0813": "DeepSeek V4 Pro 0813",
    "mse": "Pixel difference",
    "random": "Received order",
}


def load(path):
    return json.loads(path.read_text())


def label(model):
    if model in LABELS:
        return LABELS[model]
    _, version, variant = model.split("-")
    return f"GPT {version} {variant.title()}"


def metadata():
    refs = load(cutters.ROOT / "references.json")["publications"]
    papers = [
        {
            "slug": key,
            "title": title,
            "publisher": publisher,
            "description": description,
            "url": refs[key]["url"],
            "page": refs[key]["pdf_page"],
        }
        for key, title, publisher, description in INITIAL
    ]
    papers.extend(pages.SOURCES)
    for i, doc in enumerate(papers):
        path = (
            (cutters.ROOT if i < pages.FIRST_PAGE else ROOT)
            / "documents"
            / (cutters.PRINTS | pages.PRINTS)[PAPERS[i]]
        )
        doc["file"] = str(path)
        doc["raster_sha256"] = hashlib.sha256(path.read_bytes()).hexdigest()
        doc["resampled"] = str(
            (cutters.ROOT if i < pages.FIRST_PAGE else ROOT) / f"resampled-{i}.png"
        )
    cuts = [
        {
            "sku": c.sku,
            "model": c.model,
            "level": c.level,
            "grid": c.grid,
            "pixels": c.pixels,
            "width": c.width / 1000,
            "pitch": c.pitch / 1000 if c.pitch else None,
        }
        for c in pages.CUTS
    ]
    models = {}
    for model in ENTRIES:
        item = {"name": label(model), "control": model in BASES}
        if model not in BASES:
            r = audit(model, folder(model))
            item.update(
                family=r["requested"].split("/")[0],
                empty=not (submission(model) / "response.txt").stat().st_size,
            )
        models[model] = item
    return {"papers": papers, "cuts": cuts, "models": models}


def combine(stack):
    paths = [
        *sorted((EDGE / "trials").glob("*/scores.json")),
        OPUS / "trials" / "opus" / "scores.json",
        ROOT / "trials" / "scores.json",
    ]
    archive = {}
    cases = {}
    hashes = {m: digest(m) for m in MODELS}
    for path in paths:
        block = load(path)
        extension = path.parent == ROOT / "trials"
        if (
            not block["solvers"]
            or len(block["cases"])
            != (len(pages.PRINTS) if extension else pages.FIRST_PAGE)
            * len(pages.CUTS)
            * REPEATS
        ):
            raise ValueError("Unexpected batch")
        for model, sha in block["solvers"].items():
            ref = (extension, model)
            if ref in archive or hashes[model] != sha:
                raise ValueError(f"Duplicate or changed solver {model}")
            archive[ref] = stack.enter_context(
                np.load(path.with_name(model + ".npz"), allow_pickle=False)
            )
        for entry in block["cases"]:
            key = entry["key"]
            results = entry.pop("results")
            base = results.pop("random")
            if set(results) != set(block["solvers"]):
                raise ValueError("Roster mismatch")
            target = cases.setdefault(key, {**entry, "results": {"random": base}})
            if (
                any(target[k] != v for k, v in entry.items())
                or target["results"]["random"] != base
                or results.keys() & target["results"].keys()
            ):
                raise ValueError("Duplicate result or input mismatch")
            target["results"].update(results)
    return cases, archive


def first_comparison(observed):
    """Replay the first comparison in the first batch, before any rule scores it."""

    class Captured(Exception):
        pass

    sample = {}

    def capture(a, b):
        pair = np.column_stack((a[0, :, ::-1], b[0])).astype("<f4")
        sample.update(batch=len(a), pixels=base64.b64encode(pair).decode("ascii"))
        raise Captured

    try:
        _propose(observed, capture)
    except Captured:
        return sample
    raise ValueError("No candidate edges on this sheet")


def recount_all(destination, docs):
    verify_programs()
    ordered = []
    with ExitStack() as stack:
        cases, archive = combine(stack)
        for i, name in enumerate(PAPERS):
            image = pages.sheet(name)
            layouts = []
            extra = i >= pages.FIRST_PAGE
            for j, cut in enumerate(pages.CUTS):
                tiles, shape = pages.split(image, cut)
                if cut.width != 100 * cut.pixels[0]:
                    w = round(cutters.A4[0] * cut.pixels[0] / cut.width)
                    resampled = Image.fromarray(image).resize(
                        (w, 2970), Image.Resampling.LANCZOS
                    )
                    if extra:
                        resampled.save(destination / Path(docs[i]["resampled"]).name)
                    else:
                        with Image.open(docs[i]["resampled"]) as saved:
                            np.testing.assert_array_equal(resampled, saved)
                unique = distinct(tiles)
                example = {}
                for r in range(REPEATS):
                    key = f"p{i}_c{j}_r{r}"
                    row = cases.pop(key)
                    observed, order = deal(tiles, i + pages.SEED_OFFSET, j, r)
                    if (row["page"], row["tier"], row["repeat"], row["sha256"]) != (
                        name,
                        j + 1,
                        r + 1,
                        hashlib.sha256(observed).hexdigest(),
                    ) or set(row["results"]) != set(ENTRIES):
                        raise ValueError(f"Unpaired board {key}")
                    if r == 0:
                        example["pair"] = first_comparison(observed)
                        example["sha256"] = row["sha256"]
                    for m in ENTRIES:
                        board = (
                            np.arange(1, order.size + 1).reshape(shape)
                            if m == "random"
                            else archive[extra, m][key]
                        )
                        layout = decode(board, order, shape)
                        result = row["results"][m]
                        if result.get("status", "valid") != "valid" and np.any(layout):
                            raise ValueError("Nonempty failed board")
                        measured = score(board, order, unique, shape)
                        if any(result[k] != v for k, v in measured.items()) or recount(
                            layout, unique
                        ) != (result["joins"], result["possible"], result["exact"]):
                            raise ValueError(f"Metric mismatch {m} {key}")
                        if r == 0:
                            example[m] = encode(layout)
                    ordered.append(row)
                layouts.append(example)
            (destination / f"page-{i}.js").write_text(
                f"placements[{i}]=" + json.dumps(layouts, separators=(",", ":")) + ";\n"
            )
            print("Verified", name, flush=True)
        if cases:
            raise ValueError("Extraneous boards")
    return ordered


def aggregate(cases, model):
    stats = [row["results"][model] for row in cases]
    n = len(pages.CUTS) * REPEATS
    split = pages.FIRST_PAGE * n
    cells = []
    for start in range(0, len(stats), REPEATS):
        part = stats[start : start + REPEATS]
        first = part[0]
        cells.append(
            {
                "joins": mean(r["joins"] / r["possible"] for r in part),
                "exact": mean(r["exact"] / r["distinct"] for r in part),
                "valid": sum(r.get("status", "valid") == "valid" for r in part),
                "example": [
                    first[k] for k in ("joins", "possible", "exact", "distinct")
                ],
                "status": first.get("status", "valid"),
            }
        )
    return {
        "joins": mean(c["joins"] for c in cells),
        "exact": mean(c["exact"] for c in cells),
        "valid": sum(c["valid"] for c in cells),
        "perfect": sum(r["exact"] == r["distinct"] for r in stats),
        "initial": mean(r["joins"] / r["possible"] for r in stats[:split]),
        "extension": mean(r["joins"] / r["possible"] for r in stats[split:]),
        "cells": cells,
    }


def main():
    data = metadata()
    cases = recount_all(ROOT, data["papers"])
    summary = {m: aggregate(cases, m) for m in ENTRIES}
    export(ROOT, cases, MODELS)
    data["summary"] = summary
    data["prompt"] = (EDGE / "TASK.md").read_text()
    dump(ROOT / "summary.json", summary)
    (ROOT / "index.js").write_text(
        "const study=" + json.dumps(data, separators=(",", ":")) + ";\n"
    )
    for m in sorted(summary, key=lambda k: -summary[k]["joins"]):
        x = summary[m]
        print(
            m,
            x["valid"],
            f"{x['joins']:.4%}",
            f"{x['exact']:.4%}",
            f"{x['initial']:.3%}",
            f"{x['extension']:.3%}",
        )


if __name__ == "__main__":
    main()
