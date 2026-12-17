"""Check public cutout masks against the interactive atlas and its file hashes."""

import argparse
import hashlib
import json
import subprocess
from pathlib import Path
from time import sleep

import numpy as np
from PIL import Image

MANIFEST = Path("evidence/paired/sources.sha256")


def url(filename):
    if filename == "catalog.json":
        return "https://thijs.net/epstein-files-unshredded/catalog.json"
    if filename.endswith(".pdf"):
        return "https://assets.getkino.com/documents/" + filename
    return "https://jmail.world/jshred/batch-1/" + filename


def check_sources(directory, download):
    for line in MANIFEST.read_text().splitlines():
        digest, name = line.split()
        dest = directory / name
        if download and not dest.exists():
            directory.mkdir(parents=True, exist_ok=True)
            temp = dest.with_suffix(dest.suffix + ".partial")
            subprocess.run(
                [
                    "curl",
                    "--fail",
                    "--silent",
                    "--show-error",
                    "--max-time",
                    "120",
                    "--retry",
                    "2",
                    "-o",
                    str(temp),
                    url(name),
                ],
                check=True,
            )
            if hashlib.sha256(temp.read_bytes()).hexdigest() != digest:
                raise ValueError(name)
            temp.rename(dest)
            sleep(0.12)
        if hashlib.sha256(dest.read_bytes()).hexdigest() != digest:
            raise ValueError(name)


def check_masks(directory):
    entries = json.loads((directory / "catalog.json").read_bytes())
    total = 0
    mismatched = []
    for d in entries:
        pid = d["id"]
        with Image.open(directory / f"{pid}-map.png") as im:
            mapping = np.asarray(im.convert("RGB"))
        with Image.open(directory / f"{pid}-pieces.png") as im:
            mask = np.asarray(im.convert("RGBA"))[..., 3] > 127
        if mapping.shape[:2] != (d["height"], d["width"]):
            raise ValueError(pid)
        description = json.loads((directory / f"{pid}.json").read_bytes())
        if mask.shape != (description["height"], description["width"]):
            raise ValueError(pid)
        for p in description["pieces"]:
            page, number = map(int, p["key"].split("-"))
            x, y, w, h = p["box"]
            u, v = p["offset"]
            tile = mapping[y : y + h, x : x + w]
            inside = (tile[:, :, 0] == page) & (tile[:, :, 1] == number)
            if not np.array_equal(inside, mask[v : v + h, u : u + w]):
                mismatched.append(pid)
            total += 1
    print(
        len(entries),
        "panels",
        total,
        "masks",
        len(mismatched),
        "differences",
        len(set(mismatched)),
        "affected panels",
    )
    if mismatched:
        raise ValueError("Map disagreement")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    parser.add_argument("--download", action="store_true")
    args = parser.parse_args()
    check_sources(args.folder, args.download)
    check_masks(args.folder)
