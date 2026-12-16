"""Run only the wall-clock failures again serially without changing ranked scores."""

import argparse
import hashlib
import json
from pathlib import Path

from ..commercial import cutters
from ..size_ladder.core import deal, distinct
from ..size_ladder.evaluate import checked, dump, run
from .api_study import audit, check_cases


def repeat_timeouts(root):
    result = {}
    for path in sorted((root / "trials").glob("*/scores.json")):
        data = json.loads(path.read_text())
        check_cases(data)
        for case in data["cases"]:
            for model, score in case["results"].items():
                if score.get("status") != "timeout":
                    continue
                audit(model, root)
                program = (root / "submissions" / model / "solver.py").read_bytes()
                if hashlib.sha256(program).hexdigest() != data["solvers"][model]:
                    raise ValueError("Program changed")
                p = list(cutters.PRINTS).index(case["page"])
                t = case["tier"] - 1
                tiles, shape = cutters.split(
                    cutters.sheet(case["page"]), cutters.CUTS[t]
                )
                observed, source = deal(
                    tiles, p + cutters.SEED_OFFSET, t, case["repeat"] - 1
                )
                if hashlib.sha256(observed).hexdigest() != case["sha256"]:
                    raise ValueError("Input changed")
                board, record = run(program, observed, shape)
                metrics, _ = checked(board, source, distinct(tiles), shape, record)
                result.setdefault(case["key"], {})[model] = {
                    "timing": record,
                    "metrics": metrics,
                }
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    if args.output.exists():
        parser.error("Choose a new file")
    dump(args.output, repeat_timeouts(args.root))
