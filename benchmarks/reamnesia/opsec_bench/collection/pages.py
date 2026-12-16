"""Render the six additional public sheets with the commercial study's print settings."""

import argparse
import hashlib
import json
import subprocess
import tempfile
from pathlib import Path

import numpy as np
from PIL import Image

from ..commercial import cutters
from ..commercial.documents import print_a4

ROOT = Path("evidence/collection")
SOURCES = json.loads((ROOT / "sources.json").read_text())
PRINTS = {record["title"]: record["slug"] + ".png" for record in SOURCES}
FIRST_PAGE = len(cutters.PRINTS)
SEED_OFFSET = cutters.SEED_OFFSET
CUTS = cutters.CUTS
split = cutters.split


def sheet(name):
    if name in cutters.PRINTS:
        return cutters.sheet(name)
    with Image.open(ROOT / "documents" / PRINTS[name]) as image:
        if image.size != (2100, 2970) or image.mode != "RGB":
            raise ValueError("Unexpected page format")
        return np.array(image)


def render(cache, output):
    cache.mkdir(parents=True, exist_ok=True)
    output.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as temp:
        for item in SOURCES:
            name, page = item["slug"], str(item["page"])
            source = cache / (name + ".pdf")
            if not source.exists():
                subprocess.run(
                    ["curl", "-fsSL", "--max-time", "120", item["url"], "-o", source],
                    check=True,
                )
            if hashlib.sha256(source.read_bytes()).hexdigest() != item["sha256"]:
                raise ValueError(f"Source PDF changed for {name}")
            base = Path(temp) / name
            subprocess.run(
                [
                    "pdftoppm",
                    "-f",
                    page,
                    "-l",
                    page,
                    "-singlefile",
                    "-png",
                    "-scale-to",
                    "3564",
                    source,
                    base,
                ],
                check=True,
            )
            with Image.open(base.with_suffix(".png")) as image:
                print_a4(image).save(output / (name + ".png"))
            print(name, flush=True)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("output", type=Path)
    cli.add_argument("--cache", type=Path, default=Path("references/collection"))
    args = cli.parse_args()
    render(args.cache, args.output)
