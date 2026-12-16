"""Build an offline viewer from an explicit allowlist without any API calls."""

import argparse
import hashlib
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

from .evaluate import ROOT
from .publish import metadata

BASE = Path("benchmarks/reamnesia")


def assets():
    files = {
        Path(p)
        for p in (
            "compare.html",
            "collection.css",
            "collection.js",
            "mark.svg",
            "fonts/OFL.txt",
            "fonts/dm-sans-latin-wght-normal.woff2",
            "opsec-bench.jpg",
            "icons/README.md",
            "icons/LICENSE",
            "icons/claude-color.svg",
            "icons/deepseek-color.svg",
            "icons/gemini-color.svg",
            "icons/openai.svg",
            "evidence/commercial/documents/void.pdf",
        )
    }
    files.update(
        ROOT / p
        for p in (
            "index.js",
            "scores.csv",
        )
    )
    data = metadata()
    for i, doc in enumerate(data["papers"]):
        files.update((Path(doc["file"]), Path(doc["resampled"]), ROOT / f"page-{i}.js"))
    return sorted(files)


def website(destination):
    """Write a fresh static site without the private research archive."""
    destination.mkdir(parents=True, exist_ok=False)
    for path in assets():
        target = destination / ("index.html" if path.name == "compare.html" else path)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes((BASE / path).read_bytes())
    (destination / "404.html").write_text(
        '<!doctype html><title>Page unavailable</title><a href="/">Back to OpSec-Bench</a>\n'
    )
    (destination / "_headers").write_text(
        "/*\n"
        "  X-Content-Type-Options: nosniff\n"
        "  Referrer-Policy: no-referrer\n"
        "  Content-Security-Policy: default-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; object-src 'none'; frame-ancestors 'none'; base-uri 'none'\n"
    )


def package(destination):
    destination.parent.mkdir(exist_ok=True, parents=True)
    with ZipFile(destination, "x") as bundle:

        def write(name, content):
            entry = ZipInfo("OpSec-Bench/" + name)
            entry.external_attr = 0o100644 << 16
            bundle.writestr(entry, content, compress_type=ZIP_DEFLATED, compresslevel=5)

        manifest = []
        for path in assets():
            content = (BASE / path).read_bytes()
            manifest.append(hashlib.sha256(content).hexdigest() + "  " + str(path))
            write(str(path), content)
        write("SHA256SUMS", ("\n".join(manifest) + "\n").encode())
        write(
            "README.txt",
            b"Extract the entire folder and open compare.html in a modern browser. The viewer works offline. Links to original sources require a network connection.\n",
        )


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("output", type=Path)
    cli.add_argument(
        "--site", action="store_true", help="Write a directory for Cloudflare Pages"
    )
    args = cli.parse_args()
    if args.site:
        website(args.output)
    else:
        package(args.output)
