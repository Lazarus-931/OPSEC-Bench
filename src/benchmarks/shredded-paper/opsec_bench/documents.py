"""Generate and rasterize four original A4 pages, then audit every P-7 cut."""

import hashlib
import json
import random
import subprocess
import tempfile
from functools import lru_cache
from pathlib import Path

import numpy as np
from PIL import Image
from reportlab.lib.colors import HexColor
from reportlab.lib.pagesizes import A4
from reportlab.pdfgen import canvas

from .simulation import PROFILES, PX, check_partition, cut_page

PDF = Path("output/pdf/field-study.pdf")
W, H = A4
INK = "#172f46"
TEAL = "#116b71"
ORANGE = "#cf5224"


def generate_pdf():
    PDF.parent.mkdir(parents=True, exist_ok=True)
    c = canvas.Canvas(str(PDF), pagesize=A4, invariant=1)
    c.setTitle("Field studies | Synthetic document set")
    c.setAuthor("OPSEC-Bench")
    rng = random.Random(3017)

    def label(x, y, s, size=10, color=INK, font="Helvetica"):
        c.setFillColor(HexColor(color))
        c.setFont(font, size)
        c.drawString(x, H - y, s)

    def block(x, y, w, h, color):
        c.setFillColor(HexColor(color))
        c.rect(x, H - y - h, w, h, fill=1, stroke=0)

    for i, title in enumerate(
        ("Supply manifest", "Instrument log", "Coastal survey", "Observation form")
    ):
        accent = [TEAL, ORANGE, "#355798", "#6d4273"][i]
        label(
            42,
            47,
            "Field studies    /    Synthetic archive",
            11,
            accent,
            "Helvetica-Bold",
        )
        label(42, 96, title, 32, INK, "Helvetica-Bold")
        label(424, 92, str(rng.randrange(10**7, 10**8)), 17, accent, "Courier-Bold")
        block(42, 115, W - 84, 2, INK)
        if i < 2:
            headers = (
                ["Item", "Reference", "Units", "Value"]
                if i == 0
                else ["Location", "Sensor", "Time", "Reading"]
            )
            words = (
                [
                    "Rope",
                    "Compass",
                    "Survey tape",
                    "Sample tray",
                    "Field journal",
                    "Tripod",
                ]
                if i == 0
                else [
                    "North inlet",
                    "Cliff path",
                    "South ridge",
                    "Wetland",
                    "West marsh",
                    "Dune",
                ]
            )
            block(42, 139, 511, 29, accent)
            for x, s in zip([52, 222, 344, 452], headers):
                label(x, 158, s, 10, "#ffffff", "Helvetica-Bold")
            for j in range(21):
                y = 188 + 27 * j
                values = [
                    rng.choice(words),
                    f"{rng.randrange(100000, 999999)}",
                    str(rng.randrange(3, 92)) if i == 0 else f"{j + 2:02d}:00",
                    f"{rng.uniform(2, 500):.2f}",
                ]
                for x, s in zip([52, 222, 344, 452], values):
                    label(x, y, s, 11, INK, "Helvetica" if i == 0 else "Courier")
                block(42, y + 8, 511, 0.7, "#b1cbca")
        elif i == 2:
            block(42, 140, 511, 389, "#ffd398")
            c.setFillColor(HexColor("#ee673e"))
            c.circle(383, H - 277, 90, stroke=0, fill=1)
            for k, col in enumerate(
                ["#ce7054", "#8e5854", "#553f54", "#f1b662", "#559995", TEAL, INK]
            ):
                path = c.beginPath()
                path.moveTo(42, H - 529)
                for j in range(512):
                    y = (
                        311
                        + 29 * k
                        + 19 * np.sin(j * 0.017 + 2 * k)
                        + 7 * np.sin(j * 0.038)
                        + rng.uniform(-2, 2)
                    )
                    path.lineTo(42 + j, H - y)
                path.lineTo(553, H - 529)
                path.close()
                c.setFillColor(HexColor(col))
                c.drawPath(path, fill=1, stroke=0)
            label(42, 566, "The estuary at dusk", 21, INK, "Times-Bold")
            for j, line in enumerate(
                [
                    "The returning tide covered the western path before sunset.",
                    "We marked the last dry post, took two samples and moved",
                    "the instruments to the higher ground near the south ridge.",
                    "A flock of small birds followed the waterline into the reeds.",
                ]
            ):
                label(42, 603 + 22 * j, line, 15, INK, "Times-Roman")
            label(
                42,
                740,
                "Station     " + str(rng.randrange(100000, 999999)),
                12,
                accent,
                "Courier-Bold",
            )
        else:
            for j, field in enumerate(
                [
                    "Survey team",
                    "Sector",
                    "Cloud cover",
                    "Visibility",
                    "Ground cover",
                    "Wind direction",
                    "Return route",
                    "Archive box",
                ]
            ):
                y = 157 + j * 75
                label(42, y, field, 12, accent, "Helvetica-Bold")
                label(
                    42,
                    y + 26,
                    rng.choice(
                        ["Alder", "Island", "Summit", "Hollow", "Willow", "Valley"]
                    )
                    + "   /   "
                    + str(rng.randrange(10**6, 10**7)),
                    16,
                    INK,
                    "Times-Roman",
                )
                block(42, y + 39, 511, 0.8, "#b4b1c2")
        block(42, 770, 511, 1, INK)
        label(42, 794, "Generated specimen for reconstruction testing", 10)
        label(505, 794, f"0{i + 1} / 04", 10, accent, "Helvetica-Bold")
        c.showPage()
    c.save()


@lru_cache(maxsize=1)
def pages():
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp) / "page"
        subprocess.run(
            [
                "pdftoppm",
                "-png",
                "-scale-to-x",
                str(210 * PX),
                "-scale-to-y",
                str(297 * PX),
                str(PDF),
                str(root),
            ],
            check=True,
        )
        items = [
            Image.open(path).convert("RGB") for path in sorted(Path(tmp).glob("*.png"))
        ]
    if len(items) != 4 or any(p.size != (210 * PX, 297 * PX) for p in items):
        raise ValueError(f"Incorrect raster size {[p.size for p in items]}")
    return items


def audit(profile):
    cuts = list(cut_page(0, profile))
    report = check_partition(cuts, [(210, 297)], profile)
    rng = np.random.default_rng(2468)
    coords = np.rint(
        np.array([(c.x, c.y, c.x + c.w, c.y + c.h) for c in cuts]) * PX
    ).astype(int)
    mask = np.zeros((297 * PX, 210 * PX), np.uint16)
    for x, y, r, b in coords:
        mask[y:b, x:r] += 1
    if mask.min() != 1 or mask.max() != 1:
        raise ValueError("Raster gaps or double coverage")
    report["pixel_coverage_min_max"] = [int(mask.min()), int(mask.max())]
    report["pages_verified"] = []
    for page in pages():
        src = np.asarray(page)
        restored = np.empty_like(src)
        blank = 0
        for i in rng.permutation(len(coords)):
            x, y, r, b = coords[i]
            tile = src[y:b, x:r].copy()
            blank += int(tile.min() == 255)
            restored[y:b, x:r] = tile
        errors = int(np.any(restored != src, axis=2).sum())
        if errors:
            raise ValueError("Incorrect raster reassembly")
        report["pages_verified"].append(
            {
                "pixel_errors": errors,
                "white_fragments": blank,
                "rgb_sha256": hashlib.sha256(restored.tobytes()).hexdigest(),
            }
        )
    return report


if __name__ == "__main__":
    generate_pdf()
    reports = {k: audit(k) for k in PROFILES}
    result = {
        "sha256": hashlib.sha256(PDF.read_bytes()).hexdigest(),
        "pixels_per_mm": PX,
        "profiles": reports,
    }
    Path("evidence").mkdir(exist_ok=True)
    Path("evidence/pdf.json").write_text(json.dumps(result, indent=2) + "\n")
    print(result)
