"""Render paired observations over the CC0 Poly Haven Wood Table texture."""

import argparse
import hashlib
import json
from pathlib import Path

import numpy as np
from PIL import Image

from .tabletop import SIDE, TABLE

TEXTURE = Path("evidence/assets/wood_table_diff_2k.jpg")
SHA = "abf40084777a3abdb8136ea8b643de40ec9bae4b36c865a0206badb1cacd07a7"


def wood_surface():
    if hashlib.sha256(TEXTURE.read_bytes()).hexdigest() != SHA:
        raise ValueError("Unexpected Wood Table texture")
    with Image.open(TEXTURE) as image:
        half = round(image.width * 0.28)
        x = image.width // 2
        region = image.crop((x - half, x - half, x + half, x + half))
        return np.asarray(region.resize((SIDE, SIDE), Image.Resampling.BILINEAR))


def generate(scene, output, details=None):
    output.mkdir(exist_ok=True, parents=True)
    records = json.loads(scene.with_suffix(".json").read_text())
    wood = wood_surface()
    for i, row in enumerate(records, 1):
        name = f"{i}.png"
        source = scene / name
        if hashlib.sha256(source.read_bytes()).hexdigest() != row["sha256"]:
            raise ValueError("Unexpected input")
        image = np.asarray(Image.open(source).convert("RGB"))
        mask = np.any(image != np.array(TABLE, np.uint8), axis=-1)
        if mask.sum() != row["visible_pixels"]:
            raise ValueError("Paper mask mismatch")
        rgb = wood.copy()
        rgb[mask] = image[mask]
        path = output / name
        Image.fromarray(rgb).save(path, compress_level=2)
        decoded = np.asarray(Image.open(path))
        if not np.array_equal(decoded[mask], image[mask]):
            raise ValueError("Paper pixels changed")
        if details:
            details.mkdir(exist_ok=True, parents=True)
            offset = 5 if len(records) == 3 else 0
            Image.fromarray(decoded[3200:3520, 3104:3616]).save(
                details / f"{offset + i}.png"
            )
        row["green_sha256"] = row["sha256"]
        row["sha256"] = hashlib.sha256(path.read_bytes()).hexdigest()
        row["surface"] = "wood_table"
        print(i, row["sha256"], flush=True)
    output.with_suffix(".json").write_text(json.dumps(records, indent=2) + "\n")


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("output", type=Path)
    cli.add_argument("--scene", type=Path, default=Path("evidence/tabletop"))
    cli.add_argument(
        "--details", type=Path, help="Directory for native resolution gallery crops"
    )
    args = cli.parse_args()
    generate(args.scene, args.output, args.details)
