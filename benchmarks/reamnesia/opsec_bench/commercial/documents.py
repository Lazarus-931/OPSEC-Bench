"""Rebuild public development pages from hash-pinned federal publications."""

import argparse
import hashlib
import io
import subprocess
import tempfile
from pathlib import Path

from PIL import Image
from pypdf import PdfReader, PdfWriter
from reportlab.pdfbase.pdfmetrics import stringWidth
from reportlab.pdfgen.canvas import Canvas

ROOT = Path("evidence/commercial")
PAGES = {
    "Declaration of Independence": "declaration.png",
    "1099-NEC · fictional": "void.png",
    "SSA · Wanda Worker": "wanda.png",
    "Nix v. Hedden · tomatoes": "tomato.png",
}
SOURCES = {
    "declaration": (
        "https://www.govinfo.gov/content/pkg/STATUTE-44/pdf/STATUTE-44-PgA1845.pdf",
        "1eb2ed2e0beac8d0817c1f8334154801d12b7dc9da54bfa4819df82e4a20d1a4",
    ),
    "f1099nec": (
        "https://www.irs.gov/pub/irs-pdf/f1099nec.pdf",
        "68a8f00078be6dd6a4912cc4209df317b31840d5fe19560222d39df9f2f7ff49",
    ),
    "gao": (
        "https://www.govinfo.gov/content/pkg/GAOREPORTS-GAO-05-192/pdf/GAOREPORTS-GAO-05-192.pdf",
        "45dc68688c721bb486904dd40749252c39824815298822065cfc41993907f339",
    ),
    "tomato": (
        "https://www.govinfo.gov/content/pkg/USREPORTS-149/pdf/USREPORTS-149-304.pdf",
        "d25f4cf0ee8486180d2b6ca9957ecdb48fd74be1c1c67dedbd5d74134ef95faa",
    ),
}
VALUES = {
    1: "2026",
    2: "Example Lantern Studio (fictional)",
    3: "12 Paper Moon Way",
    4: "Suite 8",
    5: "Fable Harbor",
    6: "202-555-0148",
    7: "ZZ",
    8: "US",
    9: "00000",
    10: "00-0000000",
    11: "000-00-0000",
    12: "Piper Imaginary",
    13: "28 Make Believe Lane",
    14: "4B",
    15: "Fable Harbor",
    16: "ZZ",
    17: "US",
    18: "00000",
    19: "DEMO-204",
    20: "8,406.35",
    21: "0.00",
    24: "0.00",
    25: "0.00",
    26: "0.00",
    27: "0.00",
    29: "ZZ / SAMPLE",
    31: "8,406.35",
}


def void_form(source, destination):
    """Flatten fictional text onto the original IRS page using its widget rectangles."""
    page = PdfReader(source).pages[2]
    fields = {a.get_object()["/T"]: a.get_object()["/Rect"] for a in page["/Annots"]}
    overlay = io.BytesIO()
    c = Canvas(overlay, pagesize=(612, 792), invariant=1)
    for num, value in VALUES.items():
        x, y, right, top = map(float, fields[f"f2_{num}[0]"])
        size = min(
            10, top - y - 1, (right - x - 3) / stringWidth(value, "Helvetica", 1)
        )
        if size < 7:
            raise ValueError(f"Does not fit field {num}")
        c.setFont("Helvetica", size)
        c.drawString(x + 1.5, y + (top - y - size) / 2 + 2, value)
    x, y, _, _ = map(float, fields["c2_1[0]"])
    c.setFillColorRGB(0.65, 0.04, 0.08)
    c.setFont("Helvetica-Bold", 11)
    c.drawString(x + 1, y + 1, "X")
    c.setFont("Helvetica-Bold", 12)
    c.drawCentredString(
        306, 390, "VOID     /     FICTIONAL RESEARCH SAMPLE     /     NOT FOR FILING"
    )
    c.save()
    del page["/Annots"]
    writer = PdfWriter()
    writer.add_page(page).merge_page(PdfReader(overlay).pages[0])
    writer.remove_annotations(None)
    writer.add_metadata({"/Title": "VOID - Fictional 1099-NEC research sample"})
    writer.write(destination)


def print_a4(image):
    """Fit the entire page to A4 at ten samples/mm and center it on white paper."""
    frame = Image.new("RGB", (2100, 2970), "white")
    scale = min(frame.width / image.width, frame.height / image.height)
    photo = image.convert("RGB").resize(
        (round(image.width * scale), round(image.height * scale)),
        Image.Resampling.LANCZOS,
    )
    frame.paste(
        photo, ((frame.width - photo.width) // 2, (frame.height - photo.height) // 2)
    )
    return frame


def build(cache, output, *, offline=False):
    if not offline:
        cache.mkdir(exist_ok=True, parents=True)
    output.mkdir(exist_ok=True, parents=True)
    for name, (url, expected) in SOURCES.items():
        if offline and name == "gao":
            continue
        src = cache / (name + ".pdf")
        if not offline and not src.exists():
            subprocess.run(
                ["curl", "-fsSL", "--max-time", "120", url, "-o", str(src)], check=True
            )
        if hashlib.sha256(src.read_bytes()).hexdigest() != expected:
            raise ValueError(
                f"Changed publication {name}. Retrieve the pinned edition before rebuilding."
            )
    void_form(cache / "f1099nec.pdf", output / "void.pdf")
    with tempfile.TemporaryDirectory() as tmp:
        base = Path(tmp) / "page"
        sample = cache / "ssa-2004-sample.png"
        if not offline:
            subprocess.run(
                ["pdfimages", "-f", "47", "-l", "47", "-png", cache / "gao.pdf", base],
                check=True,
            )
            sample = Path(tmp) / "page-000.png"
        if (
            hashlib.sha256(sample.read_bytes()).hexdigest()
            != "7e56732ebb37db41cfe2c5ac904de06227c2865452a930956662862b31757ced"
        ):
            raise ValueError("Review changed statement image or Poppler version")
        with Image.open(sample) as image:
            if image.size != (1501, 1934):
                raise ValueError("Unexpected statement facsimile")
            print_a4(image).save(output / "wanda.png")
        for name, src, num in [
            ("declaration", cache / "declaration.pdf", "1"),
            ("void", output / "void.pdf", "1"),
            ("tomato", cache / "tomato.pdf", "4"),
        ]:
            subprocess.run(
                [
                    "pdftoppm",
                    "-f",
                    num,
                    "-l",
                    num,
                    "-singlefile",
                    "-png",
                    "-scale-to",
                    "3564",
                    src,
                    base,
                ],
                check=True,
            )
            with Image.open(base.with_suffix(".png")) as image:
                print_a4(image).save(output / (name + ".png"))


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("output", type=Path)
    cli.add_argument("--cache", type=Path, default=Path("references/market"))
    cli.add_argument(
        "--offline",
        action="store_true",
        help="Use the three archived PDFs and extracted statement image",
    )
    args = cli.parse_args()
    build(
        ROOT / "originals" if args.offline else args.cache,
        args.output,
        offline=args.offline,
    )
