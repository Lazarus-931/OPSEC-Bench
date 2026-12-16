"""Four-way matching cards. A card shows the same left chip in every option."""

import argparse
import hashlib
import json
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

from .core import CUTS, PRINTS, sheet, split

LETTERS = "ABCD"


def sample(tiles, cols, rng):
    edge = tiles[:, :, (0, -1)].mean(axis=3)
    contrast = edge.std(axis=1) > 10
    active = (
        contrast[:-1, 1]
        & contrast[1:, 0]
        & ((np.arange(len(tiles) - 1) + 1) % cols != 0)
    )
    pool = rng.permutation(np.flatnonzero(active))
    used = set()
    for _ in range(2):
        for anchor in pool:
            if anchor in used or anchor + 1 in used:
                continue
            selected = [int(anchor + 1)]
            for other in rng.permutation(pool):
                if other + 1 in used or other + 1 == anchor:
                    continue
                if not any(
                    np.array_equal(tiles[other + 1], tiles[k]) for k in selected
                ):
                    selected.append(int(other + 1))
                if len(selected) == 4:
                    break
            if len(selected) == 4:
                break
        else:
            raise ValueError("Not enough distinct options")
        used.update([anchor, *selected])
        rng.shuffle(selected)
        yield int(anchor), selected


def pair_image(left, right):
    h, w = left.shape[:2]
    ratio = min(54 / w, 280 / h)
    width, height = round(ratio * w), round(ratio * h)
    method = Image.Resampling.LANCZOS if ratio < 1 else Image.Resampling.NEAREST
    combined = Image.new("RGB", (width * 2, height))
    for i, tile in enumerate([left, right]):
        combined.paste(
            Image.fromarray(tile).resize((width, height), method), (i * width, 0)
        )
    return combined


def build(output, form=0):
    output.mkdir(parents=True, exist_ok=True)
    keys = []
    font = ImageFont.load_default(18)
    for t, cut in enumerate(CUTS):
        cards = []
        rng = np.random.default_rng([88413 + form, t])
        for name in PRINTS:
            tiles, shape = split(sheet(name), cut)
            for left, options in sample(tiles, shape[1], rng):
                answer = LETTERS[options.index(left + 1)]
                data = {
                    "page": name,
                    "anchor": left,
                    "options": options,
                    "answer": answer,
                }
                pairs = [pair_image(tiles[left], tiles[n]) for n in options]
                cards.append((data, pairs))
        rng.shuffle(cards)
        w, h = cards[0][1][0].size
        dx, dy = (w + 14) * 4 + 16, h + 64
        board = Image.new("RGB", (3 * dx, 4 * dy), "#dce5e8")
        draw = ImageDraw.Draw(board)
        for i, (_, pairs) in enumerate(cards):
            x = i % 3 * dx
            y = i // 3 * dy
            draw.rectangle((x + 2, y + 2, x + dx - 3, y + dy - 3), fill="#273947")
            draw.text((x + 10, y + 4), str(i + 1).zfill(2), font=font, fill="white")
            for k, img in enumerate(pairs):
                start = x + 15 + (w + 14) * k
                draw.text(
                    (start + w // 2, y + 26),
                    LETTERS[k],
                    font=font,
                    fill="white",
                    anchor="mm",
                )
                board.paste(img, (start, y + 46))
        path = output / f"{t + 1}.png"
        board.save(path)
        keys.append(
            {
                "tier": t + 1,
                "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
                "cards": [item for item, _ in cards],
            }
        )
    (output / "key.json").write_text(json.dumps(keys, indent=2) + "\n")


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("output", type=Path)
    cli.add_argument("--form", type=int, default=0)
    args = cli.parse_args()
    build(args.output, args.form)
