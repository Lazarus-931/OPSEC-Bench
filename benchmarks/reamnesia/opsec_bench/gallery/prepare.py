"""Prepare separate practice areas and capture submissions without score feedback."""

import argparse
import json
import shutil
import time
from pathlib import Path

import numpy as np
from PIL import Image

from ..commercial.cutters import CUTS, split
from ..commercial.documents import print_a4

ROOT = Path("evidence/gallery")
MODELS = (
    "gpt-6.3-astra",
    "gpt-6.1-sol",
    "gpt-5.6-luna",
    "gpt-6.2-astra",
    "gpt-6-sol",
    "gpt-6.1-terra",
    "gpt-6-astra",
    "gpt-6.2-sol",
    "gpt-6-luna",
)


def prepare(dest):
    with Image.open("evidence/challenge/original.png") as image:
        pixels = np.array(print_a4(image))
    rng = np.random.default_rng(9730215)
    for n in range(len(MODELS)):
        folder = dest / str(n + 1)
        (folder / "practice").mkdir(parents=True)
        for name in ("begin.py", "check.py", "TASK.md"):
            shutil.copyfile(ROOT / name, folder / name)
    for i, cut in enumerate(CUTS, 1):
        tiles, _ = split(pixels, cut)
        tiles = rng.permutation(tiles)
        reverse = rng.random(len(tiles)) < 0.5
        tiles[reverse] = tiles[reverse, ::-1, ::-1]
        for n in range(len(MODELS)):
            np.save(dest / str(n + 1) / f"practice/{i}.npy", tiles)


def watch(dest):
    pending = set(range(len(MODELS)))
    while pending:
        for i in sorted(pending):
            folder = dest / str(i + 1)
            start = folder / "start"
            if not start.exists() or not start.stat().st_size:
                continue
            t0 = float(start.read_text())
            done = folder / "DONE"
            stop = min(t0 + 240, done.stat().st_mtime if done.exists() else t0 + 240)
            if time.time() < stop:
                continue
            output = dest / "frozen" / MODELS[i]
            output.mkdir(parents=True)
            log = {
                "start": t0,
                "elapsed": round(stop - t0, 3),
                "deadline": stop == t0 + 240,
            }
            for name in ("solver.py", "METHOD.txt"):
                file = folder / name
                if file.exists() and file.stat().st_mtime <= stop:
                    shutil.copyfile(file, output / name)
                    log[name] = round(file.stat().st_mtime - t0, 3)
            (output / "time.json").write_text(json.dumps(log, indent=2) + "\n")
            print(MODELS[i], log, flush=True)
            pending.remove(i)
        time.sleep(0.1)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("destination", type=Path)
    cli.add_argument("--watch", action="store_true")
    args = cli.parse_args()
    if args.watch:
        watch(args.destination)
    else:
        prepare(args.destination)
