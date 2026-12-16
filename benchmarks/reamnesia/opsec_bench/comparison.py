"""Build a local, network-free comparison of blind submissions and measured scores."""

import json
from pathlib import Path

ROOT = Path("evidence")


def load(name):
    return json.loads((ROOT / f"{name}.json").read_text())


def comparison():
    sims = load("similarity")["runs"]
    pages = []

    def attempt(name, index, kind, *, prefix="", placements=None, layouts=sims):
        row = load(prefix + (placements or name))[index]
        folder = ROOT / prefix / name / str(index + 1)
        record = {
            "text": (folder / "answer.txt").read_text().strip(),
            "path": str(folder),
        }
        if kind == "pdf":
            layout = row["layout"]
            record["fields"] = len(set(row["answer_text_hits"] + row["pdf_text_hits"]))
        else:
            layout = layouts[name][index]
            stats = row[name]
            joins = stats["10"]["neighbors"]
            record.update(
                correct=joins["both_unique_correct"],
                total=joins["both_unique_possible"],
                fields=len(stats["field_hits"]),
            )
        return dict(
            record,
            similarity=layout["similarity"],
            rank=layout["rank"],
            interval=layout["random_95pct_range"],
        )

    for folder, pairs in (
        ("tabletop", [("generated", "moved"), ("redrawn", "more")]),
        ("records", [("forms_generated", "forms_moved")]),
    ):
        for index, row in enumerate(load(folder)):
            pages.append(
                {
                    "name": row["type"],
                    "source": str(ROOT / folder / "prints" / f"{index + 1}.png"),
                    "detail": str(ROOT / "details" / f"{len(pages) + 1}.png"),
                    "density": round(100 * row["ink_pixels"] / row["total_pixels"], 2),
                    "passes": [
                        [attempt(pdf, index, "pdf"), attempt(assembly, index, "csv")]
                        for pdf, assembly in pairs
                    ],
                }
            )
    row = load("moon")[0]
    layouts = load("moon/similarity")["runs"]
    drawing = attempt("draw", 0, "pdf", prefix="moon/")
    assemblies = [
        attempt(
            name, 0, "csv", prefix="moon/", placements="placements", layouts=layouts
        )
        for name in ("control", "guided")
    ]
    pages.append(
        {
            "name": "NASA · " + row["type"],
            "source": str(ROOT / "moon/prints/1.png"),
            "detail": str(ROOT / "moon/details/1.png"),
            "density": round(100 * row["ink_pixels"] / row["total_pixels"], 2),
            "passes": [[drawing, arm] for arm in assemblies],
            "landscape": True,
        }
    )
    return pages


if __name__ == "__main__":
    (ROOT / "comparison.js").write_text(
        "const cases = " + json.dumps(comparison(), indent=2) + ";\n"
    )
