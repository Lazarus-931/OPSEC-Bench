"""Pin the source PDFs and check the cited table entries with Poppler."""

import hashlib
import json
import re
import subprocess
from pathlib import Path

from .simulation import PROFILES

HDWR = "https://cdn.hdwrglobal.com/b2b/paperCUT-N2205/FILES/paperCUT-N2205_MANUAL_"
PDFS = {
    "HDWR-N2205": (
        HDWR + "EN_20240319.pdf",
        3,
        "6444c2abef0187b1b558570f94e2fc2fc46af7da1a397c8ece4fd46640190acf",
    ),
    "HDWR-N2205-PL": (
        HDWR + "PL_20240306.pdf",
        3,
        "127a2bc7229674ad26344de6724eb76517727e83d2921b0880152ad9830a9796",
    ),
    "ISO-21964-2-preview": (
        "https://cdn.standards.iteh.ai/samples/72200/446b080d7464421fb84b4627fa792b48/ISO-IEC-21964-2-2018.pdf",
        6,
        "f9820f63d0cb1983d28a547de8184d861998d00b2ea94aa05e82effdce9312fc",
    ),
    "US20080115647A1": (
        "https://patentimages.storage.googleapis.com/97/dc/15/9018863eb86964/US20080115647A1.pdf",
        17,
        "9ae260c7a9962215d7be61c425f5936069c34876089bade1ba97eb5c710e1fa0",
    ),
}


def check():
    rows = {}
    Path("references").mkdir(exist_ok=True)
    for name, (url, page, sha) in PDFS.items():
        path = Path("references") / (name + ".pdf")
        if not path.exists():
            payload = subprocess.check_output(
                [
                    "curl",
                    "--fail",
                    "--silent",
                    "--show-error",
                    "--location",
                    "--max-time",
                    "60",
                    url,
                ]
            )
            if hashlib.sha256(payload).hexdigest() != sha:
                raise ValueError(f"Review changed source {url}")
            path.write_bytes(payload)
        if hashlib.sha256(path.read_bytes()).hexdigest() != sha:
            raise ValueError(f"Review changed source {name}")
        contents = subprocess.check_output(
            ["pdftotext", "-layout", "-f", str(page), "-l", str(page), str(path), "-"],
            text=True,
        )
        row = {"url": url, "sha256": sha, "pdf_page": page}
        if name.startswith("HDWR"):
            match = re.search(r"(\d+) x (\d+) mm", contents)
            if not match or "P-7" not in contents or "230 mm" not in contents:
                raise ValueError("Check manufacturer specification")
            dims = tuple(map(int, match.groups()))
            if any(p[:2] != dims for p in PROFILES.values()):
                raise ValueError("Nominal cutter differs from manual")
            row.update(paper_level="P-7", nominal_mm=dims, entry_width_mm=230)
        elif name.startswith("ISO"):
            section = contents.split("P-6")[-1]
            if not all(
                v in section
                for v in (
                    "P-7",
                    "Particle size ≤ 5 mm2",
                    "Strip width ≤ 1 mm",
                    "shall not be ex-",
                    "ceeded.",
                )
            ):
                raise ValueError("Check P-7 table")
            row.update(max_regular_width_mm=1, max_area_mm2=5, oversize_allowed=False)
        else:
            if not all(
                v in contents
                for v in (
                    "0066",
                    "space between the cutting",
                    "distance between the teeth",
                )
            ):
                raise ValueError("Check patent section 0066")
            row.update(role="Mechanism hypothesis only")
        rows[name] = row
    return rows


if __name__ == "__main__":
    print(json.dumps(check(), indent=2))
