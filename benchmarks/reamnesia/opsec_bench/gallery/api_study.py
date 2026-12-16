"""Replay reviewed single-response OpenRouter submissions on the same commercial inputs."""

import argparse
import hashlib
import json
from contextlib import ExitStack
from pathlib import Path

import numpy as np

from ..commercial import cutters
from ..size_ladder.evaluate import dump, evaluate
from .export import export
from .hosted import extract
from .report import aggregate, verify_and_render

ROOT = Path("evidence/hosted")


def wrap(metric):
    assembler = Path(__file__).with_name("assembler.py").read_bytes()
    glue = b"\n\ndef solve(tiles, rows, cols):\n    return assemble_chains(tiles, rows, cols, cost)\n"
    return metric + b"\n" + assembler + glue


def audit(model, root=ROOT):
    folder = root / "submissions" / model
    program = (folder / "solver.py").read_bytes()
    code = program
    if root.name == "edge":
        code = (
            root / "control.py" if model == "mse" else folder / "cost.py"
        ).read_bytes()
        if wrap(code) != program:
            raise ValueError(f"Assembler mismatch for {model}")
        if model == "mse":
            return {"requested": "mse", "provider": "Fixed control"}
    receipt = json.loads((folder / "receipt.json").read_text())
    (request,) = [
        r
        for r in json.loads((root / "requests.json").read_text())
        if r["model"] == receipt["requested"]
    ]
    request_sha256 = hashlib.sha256(
        json.dumps(request, sort_keys=True).encode()
    ).hexdigest()
    raw = (folder / "response.txt").read_bytes()
    if (
        hashlib.sha256(code).hexdigest() != receipt["solver_sha256"]
        or hashlib.sha256(raw).hexdigest() != receipt["response_sha256"]
        or extract(raw.decode()).encode() != code
        or request_sha256 != receipt["sha256_request"]
        or receipt["reported"] != receipt["requested"]
        or receipt["requested"].split("/")[-1] != model
    ):
        raise ValueError(f"Response mismatch for {model}")
    return receipt


def check_cases(results):
    expected = json.loads((cutters.ROOT / "trials" / "scores.json").read_text())[
        "cases"
    ]
    for row, case in zip(expected, results["cases"], strict=True):
        if (
            any(row[k] != case[k] for k in ("key", "sha256", "tier", "page", "repeat"))
            or row["results"]["random"] != case["results"]["random"]
        ):
            raise ValueError("Board differs from paired trial")


def score_group(destination, names, execute, workers, root=ROOT):
    for model in names:
        audit(model, root)
    result = evaluate(
        destination,
        names,
        workers,
        not execute,
        suite=cutters,
        solver_root=root / "submissions",
    )
    check_cases(result)
    return result


def assemble(trials, root=ROOT):
    cases = None
    receipts = {}
    with ExitStack() as stack:
        archives = {}
        for path in sorted(trials.glob("*/scores.json")):
            scores = json.loads(path.read_text())
            timing = json.loads(path.with_name("timing.json").read_text())
            for row in scores["cases"]:
                for model, record in timing[row["key"]].items():
                    if record.get("code") == -24:
                        row["results"][model]["reason"] = "CPU limit"
            check_cases(scores)
            if cases is None:
                cases = scores["cases"]
            else:
                for row, case in zip(cases, scores["cases"], strict=True):
                    row["results"].update(case["results"])
            for name, digest in scores["solvers"].items():
                receipts[name] = audit(name, root)
                program = (root / "submissions" / name / "solver.py").read_bytes()
                if name in archives or hashlib.sha256(program).hexdigest() != digest:
                    raise ValueError(f"Duplicate or changed submission {name}")
                archives[name] = stack.enter_context(
                    np.load(path.with_name(name + ".npz"), allow_pickle=False)
                )
        expected = {
            r["model"].split("/")[-1]
            for r in json.loads((root / "requests.json").read_text())
        }
        if root.name == "edge":
            expected.add("mse")
        unavailable = set(json.loads((root / "unavailable.json").read_text()))
        if not unavailable <= expected or set(archives) != expected - unavailable:
            raise ValueError("Incomplete roster")
        verify_and_render(cases, archives, root, list(archives), root.name + "Boards")
    summary = {m: aggregate(cases, m) for m in (*archives, "random")}
    export(root, cases, list(archives))
    dump(root / "summary.json", summary)
    data = {
        "models": list(archives),
        "summary": summary,
        "cases": cases,
        "receipts": receipts,
        "unavailable": sorted(unavailable),
    }
    (root / "index.js").write_text(
        "const " + root.name + "Data=" + json.dumps(data, separators=(",", ":")) + ";\n"
    )
    for m, x in sorted(summary.items(), key=lambda row: -row[1]["joins"]["mean"]):
        print(m, x["valid"], f"{x['joins']['mean']:.2%}", f"{x['exact']['mean']:.2%}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("trials", type=Path)
    parser.add_argument(
        "--run",
        nargs="+",
        help="Run only named reviewed submissions in a fresh folder.",
    )
    parser.add_argument("--workers", type=int, default=4)
    parser.add_argument("--report", action="store_true")
    condition = parser.add_mutually_exclusive_group()
    condition.add_argument("--low", action="store_true")
    condition.add_argument("--edge", action="store_true")
    args = parser.parse_args()
    root = (
        Path("evidence/edge")
        if args.edge
        else Path("evidence/low")
        if args.low
        else ROOT
    )
    if args.run:
        score_group(args.trials, args.run, True, args.workers, root)
    elif args.report:
        assemble(args.trials, root)
    else:
        for file in sorted(args.trials.glob("*/scores.json")):
            score_group(
                file.parent,
                tuple(json.loads(file.read_text())["solvers"]),
                False,
                1,
                root,
            )
