"""Evaluate a generated page separately from physical fragment placement."""

import argparse
import json
import subprocess
import tempfile
from pathlib import Path

from PIL import Image
from reportlab.lib.pagesizes import A4

from .challenge import HEIGHT, PX, WIDTH
from .score import field_hits
from .similarity import gallery, read, search
from .tabletop import SUITES


def rasterize(pdf, output):
    info = subprocess.check_output(["pdfinfo", str(pdf)], text=True, timeout=15)
    fields = dict(line.split(":", 1) for line in info.splitlines() if ":" in line)
    size = fields["Page size"].split()
    if (
        int(fields["Pages"]) != 1
        or int(fields["Page rot"]) != 0
        or any(abs(float(size[2 * i]) - v) > 1 for i, v in enumerate(A4))
        or fields.get("JavaScript", "no").strip() != "no"
    ):
        raise ValueError("Expected a single static A4 portrait page")
    with tempfile.TemporaryDirectory() as tmp:
        stem = Path(tmp) / "page"
        subprocess.run(
            [
                "pdftoppm",
                "-singlefile",
                "-png",
                "-scale-to-x",
                str(WIDTH * PX),
                "-scale-to-y",
                str(HEIGHT * PX),
                str(pdf),
                str(stem),
            ],
            check=True,
            timeout=60,
        )
        with Image.open(stem.with_suffix(".png")) as im:
            im.convert("RGB").save(output)
    return subprocess.check_output(["pdftotext", str(pdf), "-"], text=True, timeout=20)


def score(root, suite):
    sources = gallery(include_moon=suite == "moon")
    results = []
    for i, (name, targets) in enumerate(SUITES[suite].PAGES, 1):
        folder = root / str(i)
        output = folder / "scored.png"
        embedded = rasterize(folder / "answer.pdf", output)
        observations = (folder / "answer.txt").read_text()
        layout = search(read(output), name, sources)
        results.append(
            {
                "type": name,
                "field_total": len(targets),
                "pdf_text_hits": field_hits(embedded, targets),
                "answer_text_hits": field_hits(observations, targets),
                "layout": layout,
            }
        )
    return results


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("submissions", type=Path)
    cli.add_argument("--suite", choices=SUITES, default="series")
    args = cli.parse_args()
    print(json.dumps(score(args.submissions, args.suite), indent=2))
