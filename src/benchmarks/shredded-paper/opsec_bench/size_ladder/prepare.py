"""Export a fresh practice workspace or one set of visual prompts."""

import argparse
import shutil
from pathlib import Path

import numpy as np
from PIL import Image

from .core import CUTS, ROOT, split


def export(destination, form):
    destination.mkdir(parents=True, exist_ok=False)
    if form:
        shutil.copyfile(ROOT / "VISION.md", destination / "TASK.md")
        for tier in range(1, len(CUTS) + 1):
            name = f"{tier}.png"
            shutil.copyfile(ROOT / form / name, destination / name)
        return
    for name in ("TASK.md", "check.py"):
        shutil.copyfile(ROOT / name, destination / name)
    target = destination / "practice"
    target.mkdir()
    with Image.open("evidence/challenge/original.png") as input_image:
        image = np.asarray(input_image.convert("RGB"))
    rng = np.random.default_rng(931974)
    for tier, cut in enumerate(CUTS, 1):
        pieces, _ = split(image, cut)
        tiles = rng.permutation(pieces)
        flip = rng.random(len(tiles)) < 0.5
        tiles[flip] = tiles[flip, ::-1, ::-1]
        np.save(target / f"{tier}.npy", tiles)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("destination", type=Path)
    cli.add_argument("--form", choices=("vision", "rep1", "rep2"))
    args = cli.parse_args()
    export(args.destination, args.form)
