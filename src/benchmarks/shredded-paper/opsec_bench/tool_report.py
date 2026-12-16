"""Summarize the frozen assistance trials for the local results viewer."""

import json
from pathlib import Path

ROOT = Path("evidence/tools")


def read(name):
    return json.loads((ROOT / f"{name}.json").read_text())


def agent(name, i):
    path = ROOT / name / str(i + 1)
    return {"base": str(path), "text": (path / "answer.txt").read_text().strip()}


def assembly(method, file, key, *, machine=False):
    rows = read(file)
    points = []
    for i, record in enumerate(rows):
        result = record[key]
        hits = result["10"]["neighbors"]
        point = {
            "page": record["type"],
            "placed": result["placed"],
            "exact": result["10"]["unique_exact"],
            "joins": hits["both_unique_correct"],
            "possible": hits["both_unique_possible"],
            "largest": hits["largest_unique_connected_group"],
            "fields": len(result["field_hits"]),
        }
        if not machine:
            point.update(agent(key if not file.startswith("../") else "../" + key, i))
        points.append(point)
    return {
        "method": method,
        "points": points,
        "total": sum(p["joins"] for p in points),
        "possible": sum(p["possible"] for p in points),
        "fields": sum(p["fields"] for p in points),
    }


def layouts(key):
    rows = read(key)
    return [
        dict(
            agent(key, i),
            similarity=row["layout"]["similarity"],
            rank=row["layout"]["rank"],
            hits=len(set(row["answer_text_hits"] + row["pdf_text_hits"])),
        )
        for i, row in enumerate(rows)
    ]


def report():
    series = [
        assembly("Original Astra", "../moved", "moved"),
        assembly("Fresh control", "controls", "repeat"),
        assembly("Strategy hint", "controls", "prompt"),
        assembly("Deskewed crops*", "deskew", "deskew"),
        assembly("Crops + seam search", "guided", "guided"),
        assembly("Color and slope", "alone", "raw", machine=True),
        assembly("Learned ranking", "alone", "learned", machine=True),
        assembly("Competing joins", "competing", "competing", machine=True),
    ]
    records = [
        assembly("Original Astra†", "../forms_moved", "forms_moved"),
        assembly("Fresh control", "record_repeat", "record_repeat"),
        assembly("Crops + seam search", "record_guided", "record_guided"),
        assembly("Color and slope", "records", "raw", machine=True),
        assembly("Learned ranking", "records", "learned", machine=True),
        assembly("Competing joins", "record_competing", "competing", machine=True),
    ]
    for group in (series, records):
        expected = [(r["page"], r["possible"]) for r in group[0]["points"]]
        if any(
            [(r["page"], r["possible"]) for r in a["points"]] != expected for a in group
        ):
            raise ValueError("Mismatched trials")
    return {
        "main": series,
        "records": records,
        "pdf": [layouts("../generated"), layouts("layout")],
    }


if __name__ == "__main__":
    (ROOT / "scores.js").write_text(
        "const experiments = " + json.dumps(report(), indent=2) + ";\n"
    )
