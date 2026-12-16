"""Nominal cutter paths on an A4 sheet. All physical coordinates are micrometres."""

from dataclasses import dataclass
from itertools import pairwise

import numpy as np
from PIL import Image

from .documents import PAGES as PRINTS
from .documents import ROOT

A4 = 210000, 297000
SEED_OFFSET = 8000


@dataclass(frozen=True)
class Cutter:
    model: str
    sku: str
    level: int
    width: int
    pitch: int | None
    listing: str

    @property
    def steps(self):
        return self.width, self.pitch or A4[1]

    @property
    def grid(self):
        return tuple(-(-s // d) for s, d in zip(A4, self.steps, strict=True))

    @property
    def pixels(self):
        return tuple(round(d / 100) for d in self.steps)


def hsm(model, sku, level, width, pitch, item):
    link = "https://www.shreddingmachines.co.uk/shredders.asp?cat="
    path = model.replace(" ", "-") + (f"-P-{level}" if level >= 6 else "")
    return Cutter(
        "HSM " + model, sku, level, width, pitch, f"{link}HSM-{path}-Shredder&id={item}"
    )


CUTS = (
    hsm("Powerline FA 400.2", "1534144", 1, 11800, None, 2253),
    hsm("Powerline FA 400.2", "1513144", 2, 5800, None, 2254),
    hsm("Powerline FA 400.2", "1514144", 3, 5800, 50000, 2255),
    hsm("Powerline FA 400.2", "1515144", 4, 3900, 40000, 2256),
    hsm("Powerline FA 500.3", "1993114", 5, 1900, 15000, 2309),
    hsm("SECURIO B24", "1785111", 6, 780, 11000, 565),
    hsm("SECURIO B24", "1784111", 7, 1000, 5000, 566),
    Cutter(
        "Lion kiwami F6",
        "KIW-F6B",
        7,
        700,
        3500,
        "https://ec-shop.fielding.co.jp/shop/g/gEW-9117404/",
    ),
)


def pieces(cut, alternate=False):
    """Yield the actual clipped rectangles (x, y, w, h) in lane order."""
    width, length = A4
    w, h = cut.steps
    for lane, x in enumerate(range(0, width, w)):
        lead = h // 2 if alternate and lane % 2 and cut.pitch else h
        edges = [0, *range(lead, length, h), length]
        for y, end in pairwise(edges):
            yield x, y, min(w, width - x), end - y


def sheet(name):
    with Image.open(ROOT / "documents" / PRINTS[name]) as im:
        if im.size != (2100, 2970) or im.mode != "RGB":
            raise ValueError("Unexpected print")
        return np.array(im)


def split(image, cut):
    """Pack aligned cuts, including boundary fragments, into equal-size white slots."""
    if image.shape != (2970, 2100, 3) or image.dtype != np.uint8:
        raise ValueError("Expected a ten-sample/mm RGB print")
    w, h = cut.pixels
    cols, rows = cut.grid
    if cut.width != 100 * w:
        target = round(A4[0] * w / cut.width)
        image = np.asarray(
            Image.fromarray(image).resize((target, 2970), Image.Resampling.LANCZOS)
        )
    slots = np.full((rows * h, cols * w, 3), 255, dtype=np.uint8)
    slots[: image.shape[0], : image.shape[1]] = image
    table = slots.reshape(rows, h, cols, w, 3).transpose(0, 2, 1, 3, 4)
    return np.ascontiguousarray(table.reshape(rows * cols, h, w, 3)), (rows, cols)
