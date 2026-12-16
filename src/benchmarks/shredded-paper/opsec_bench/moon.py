"""A landscape source printed sideways, preserving its aspect ratio on the A4 feed."""

import hashlib
import subprocess
import tempfile
from pathlib import Path

import numpy as np
from PIL import Image

from .challenge import HEIGHT, PX, WIDTH

PDF = Path("references/Moon_Lithograph_h.pdf")
SHA256 = "c69547390229a058a34ce9e5553382fd4b350310c4a98888b977925745b6a858"
PAGES = [("Earth's Moon", ["CHARLES CONRAD", "384,400 KM", "LG-2013-07-568-HQ"])]


def raster(path=PDF):
    if hashlib.sha256(path.read_bytes()).hexdigest() != SHA256:
        raise ValueError("Unexpected NASA source PDF")
    with tempfile.TemporaryDirectory() as tmp:
        stem = Path(tmp) / "moon"
        subprocess.run(
            [
                "pdftoppm",
                "-f",
                "2",
                "-l",
                "2",
                "-singlefile",
                "-png",
                "-scale-to-x",
                "-1",
                "-scale-to-y",
                str(WIDTH * PX),
                str(path),
                str(stem),
            ],
            check=True,
        )
        with Image.open(stem.with_suffix(".png")) as image:
            sheet = Image.new("RGB", (WIDTH * PX, HEIGHT * PX), "white")
            if image.height != sheet.width or image.width > sheet.height:
                raise ValueError("Unexpected landscape print dimensions")
            sheet.paste(
                image.transpose(Image.Transpose.ROTATE_270),
                (0, (sheet.height - image.width) // 2),
            )
            return np.asarray(sheet)
