"""Write interoperable per-attempt data and paired sensitivity summaries."""

import csv
from pathlib import Path
from statistics import mean

from ..commercial.cutters import CUTS
from ..size_ladder.evaluate import dump


def export(folder: Path, cases, models):
    shared = [
        r for r in cases if all(r["results"][m]["status"] == "valid" for m in models)
    ]
    sensitivity = {}
    for m in (*models, "random"):
        values = [r["results"][m] for r in shared]
        sensitivity[m] = {
            "joins": mean(x["joins"] / x["possible"] for x in values)
            if shared
            else None,
            "exact": mean(x["exact"] / x["distinct"] for x in values)
            if shared
            else None,
        }
    dump(
        folder / "shared.json",
        {"cases": [r["key"] for r in shared], "models": sensitivity},
    )
    with (folder / "scores.csv").open("w", newline="") as stream:
        writer = csv.writer(stream, lineterminator="\n")
        writer.writerow(
            [
                "solver",
                "document",
                "sku",
                "width_mm",
                "feed_mm",
                "pieces",
                "shuffle",
                "input_sha256",
                "status",
                "placed",
                "correct_joins",
                "eligible_joins",
                "join_recall",
                "exact",
                "distinct",
                "exact_rate",
            ]
        )
        for row in cases:
            cut = CUTS[row["tier"] - 1]
            for m in (*models, "random"):
                r = row["results"][m]
                writer.writerow(
                    [
                        m,
                        row["page"],
                        cut.sku,
                        cut.steps[0] / 1000,
                        cut.steps[1] / 1000,
                        cut.grid[0] * cut.grid[1],
                        row["repeat"],
                        row["sha256"],
                        r.get("status", "valid"),
                        r["placed"],
                        r["joins"],
                        r["possible"],
                        r["joins"] / r["possible"],
                        r["exact"],
                        r["distinct"],
                        r["exact"] / r["distinct"],
                    ]
                )
