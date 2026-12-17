"""Re-run both fixed rules and ablate one cost in the reviewed Astra program."""

import argparse
import csv
import hashlib
from pathlib import Path

from ..collection import pages
from ..collection.publish import PAPERS
from ..gallery.assembler import assemble_chains
from ..size_ladder.core import REPEATS, deal, distinct, score

ASTRA = "gpt-6.3-astra"
PROGRAM = Path("evidence/low/submissions") / ASTRA / "solver.py"
PROGRAM_HASH = "99cf03fa2bf6b6c7cf69f203c1ed0aed6197441011a47eb67fa8eda2f488bbd4"
RULES = {
    "pixel": (
        Path("evidence/edge/control.py"),
        "ed9b3257866b25361e61e363d9018307a472d8c17d5e5f3abf6a6160077e72f7",
    ),
    "astra": (
        Path("evidence/edge/submissions") / ASTRA / "cost.py",
        "4ffd71847ee326fad82567414384e4cb830322c92288de8ac5d713e144c27e58",
    ),
}


def reviewed(path, digest):
    data = path.read_bytes()
    if hashlib.sha256(data).hexdigest() != digest:
        raise ValueError(f"Unexpected program contents in {path}")
    return data.decode()


def function(source, name):
    scope = {}
    exec(compile(source, "<pinned solver>", "exec"), scope)  # noqa: S102 - only digest-pinned local code and the two fixed ablations
    return scope[name]


def programs():
    methods = {}
    for name, spec in RULES.items():
        rule = function(reviewed(*spec), "cost")
        methods[name] = lambda x, r, c, cost=rule: assemble_chains(x, r, c, cost)
    src = reviewed(PROGRAM, PROGRAM_HASH)
    methods["full"] = function(src, "solve")
    begin = src.index("        delta = h - e")
    end = src.index("    # Each physical seam", begin)
    swaps = {
        "raw_swap": "        cost[sl] = ((h - e) ** 2).mean(1)\n",
        "norm_swap": "        score = ((h - e) ** 2).sum(1)\n"
        + src[src.index("        ink = (e + h)", begin) : end],
    }
    for name, replacement in swaps.items():
        methods[name] = function(src[:begin] + replacement + src[end:], "solve")
    return methods


def archived(study):
    with Path("evidence", study, "scores.csv").open() as stream:
        return {
            (r["input_sha256"], r["solver"]): r
            for r in csv.DictReader(stream)
            if r["solver"] in {"mse", ASTRA}
        }


def replay(output):
    methods = programs()
    fixed, full = archived("collection"), archived("low")
    fields = [
        "document",
        "sku",
        "shuffle",
        "input_sha256",
        "method",
        "joins",
        "possible",
        "exact",
        "distinct",
        "placed",
        "proposed",
    ]
    with output.open("x") as stream:
        out = csv.DictWriter(stream, fieldnames=fields, lineterminator="\n")
        out.writeheader()
        for i, paper in enumerate(PAPERS):
            scan = pages.sheet(paper)
            for j, cut in enumerate(pages.CUTS):
                tiles, shape = pages.split(scan, cut)
                unique = distinct(tiles)
                for r in range(REPEATS):
                    obs, order = deal(tiles, i + pages.SEED_OFFSET, j, r)
                    digest = hashlib.sha256(obs).hexdigest()
                    obs.flags.writeable = False
                    for name, solve in methods.items():
                        result = score(solve(obs, *shape), order, unique, shape)
                        key = digest, "mse" if name == "pixel" else ASTRA
                        row = (
                            fixed[key]
                            if name in RULES
                            else full[key]
                            if name == "full" and i < 4
                            else None
                        )
                        if row:
                            check = [
                                int(row[k])
                                for k in (
                                    "correct_joins",
                                    "eligible_joins",
                                    "exact",
                                    "distinct",
                                )
                            ]
                            got = [
                                result[k]
                                for k in ("joins", "possible", "exact", "distinct")
                            ]
                            if got != check:
                                raise ValueError((name, paper, cut.sku, r, got, check))
                        out.writerow(
                            dict(
                                document=paper,
                                sku=cut.sku,
                                shuffle=r + 1,
                                input_sha256=digest,
                                method=name,
                                **result,
                            )
                        )
                stream.flush()
                print(i + 1, cut.sku, flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    replay(parser.parse_args().output)
