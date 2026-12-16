"""Check the HSM table and operating manuals and pin visually reviewed diagrams."""

import hashlib
import re
import subprocess
from pathlib import Path

from ..size_ladder.evaluate import dump
from .cutters import CUTS, ROOT
from .documents import SOURCES

DEALER = "https://www.shreddingmachines.co.uk/manuals/"
MANUALS = {
    "uk": (
        "https://uk.hsm.eu/en/content/download/5452/file/UK_HSM-Product%20overview_OT_2026_W22392_view.pdf",
        "bc8beb9b4a1ba965e45fb39b9f786208659588b77746f7c2e4a4e802e673db64",
        [17, 44],
    ),
    "hsmfa4002pre": (
        DEALER + "hsmfa4002pre.pdf",
        "315494aa905ce84c5afaae62fb61e8afc48017e307b966436f074ad59d594494",
        [12],
    ),
    "hsmfa5003": (
        DEALER + "hsmfa5003.pdf",
        "f360134ade7c908b56d7fdafa053a34bb2c6c53c37ce5477a4d887071f4c3ff1",
        [14],
    ),
    "hsmsecuriob24": (
        DEALER + "hsmsecuriob24.pdf",
        "5b38c67039fc4797bf902628f3b57acc37b53a69c40c03fc35d4b03da00d3457",
        [16],
    ),
    "kiwami": (
        "https://www.lion-jimuki.co.jp/ja/support/s_product/manual-dl/S3a-1/main/0/teaserItems1/0/tableContents/00/multiFileUpload20/link/220704_kiwamiF6_F16-guide.pdf",
        "2ec1a6bc785302589e9fd9b05e915852a2d156b8a83eebe894ba6663770ea427",
        [15],
    ),
    "US20150115077A1": (
        "https://patentimages.storage.googleapis.com/45/a3/71/8a19baf8ab4e17/US20150115077A1.pdf",
        "56d61d4372dfc1a2b2a934c8a00a33830206a2681e864e02cb5c73053ef344aa",
        [5, 6, 22, 23, 24],
    ),
    "CN219024536U": (
        "https://patentimages.storage.googleapis.com/33/88/1c/70e590678f7a43/CN219024536U.pdf",
        "06b130c82d22c5d9a0c2bb4c6ea7fe727feee69bf28644c2ab727082e454e1f0",
        [6, 7, 10],
    ),
}


def verified_text(name, cache):
    url, digest, pages = MANUALS[name]
    path = cache / f"{name}.pdf"
    if not path.exists():
        payload = subprocess.check_output(["curl", "-fsSL", "--max-time", "120", url])
        if hashlib.sha256(payload).hexdigest() != digest:
            raise ValueError(f"Review changed source {url}")
        path.write_bytes(payload)
    if hashlib.sha256(path.read_bytes()).hexdigest() != digest:
        raise ValueError(f"Check cached source {name}")
    return {
        page: subprocess.check_output(
            ["pdftotext", "-layout", "-f", str(page), "-l", str(page), path, "-"],
            text=True,
        )
        for page in pages
    }


def verify(cache):
    cache.mkdir(exist_ok=True, parents=True)
    tables = {name: verified_text(name, cache) for name in MANUALS}
    entries = []
    for i, cut in enumerate(CUTS):
        name = (
            "hsmfa4002pre"
            if i < 4
            else "hsmfa5003"
            if i == 4
            else "hsmsecuriob24"
            if i < 7
            else "kiwami"
        )
        page = MANUALS[name][-1][0]
        catalog = 44 if i < 5 else 17
        if name != "kiwami":
            cells = [
                line for line in tables["uk"][catalog].splitlines() if cut.sku in line
            ]
            spec = f"{cut.width / 1000:g}" + (
                f"x{cut.pitch / 1000:g}" if cut.pitch else ""
            )
            regex = rf"(?<![.\d]){re.escape(spec)}(?![.\d])"
            if (
                len(cells) != 1
                or f"P-{cut.level}" not in cells[0]
                or re.fullmatch(
                    r"\s*"
                    + cut.sku
                    + r"\s+"
                    + re.escape(spec).replace("x", r"\s*x\s*")
                    + r"\s+.*",
                    cells[0],
                )
                is None
            ):
                raise ValueError(f"Review SKU {cut.sku} in UK catalog")
            dimensions = next(
                line
                for line in tables[name][page].splitlines()
                if "Cut size (mm)" in line
            )
            if not re.search(regex, re.sub(r"\s*x\s*", "x", dimensions)):
                raise ValueError(f"Review dimensions {spec} in {name}")
        else:
            if cut.steps != (700, 3500) or cut.level != 7:
                raise ValueError("Recheck visually transcribed F6 specifications")
            text = tables["US20150115077A1"][22]
            if not all(token in text for token in ("0079", "3.5 mm", "0.7")):
                raise ValueError("Recheck patent pitch and width")
        entries.append(
            {
                "sku": cut.sku,
                "manual": name,
                "page": page,
                "uk_catalog_page": catalog if name != "kiwami" else None,
                "listing": cut.listing,
                "width_um": cut.width,
                "cross_pitch_um": cut.pitch,
                "level": cut.level,
            }
        )
    return {
        "products": entries,
        "references": {
            name: {"url": url, "sha256": digest, "pdf_pages": pages}
            for name, (url, digest, pages) in MANUALS.items()
        },
        "publications": {
            name: {"url": url, "sha256": digest, "pdf_page": page}
            for (name, (url, digest)), page in zip(
                SOURCES.items(), [1, 3, 47, 4], strict=True
            )
        },
        "fixtures": {
            p.name: hashlib.sha256(p.read_bytes()).hexdigest()
            for p in sorted((ROOT / "documents").glob("*"))
            if p.suffix in (".png", ".pdf")
        },
    }


if __name__ == "__main__":
    dump(ROOT / "references.json", verify(Path("references/market")))
