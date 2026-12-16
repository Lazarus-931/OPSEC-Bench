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
            "opsec-bench.svg",
            "STUDY.md",
            "COMMERCIAL.md",
            "evidence/commercial/documents/void.pdf",
            "evidence/edge/TASK.md",
            "evidence/edge/control.py",
        )
    }
    files.update(
        ROOT / p
        for p in (
            "index.js",
            "PROTOCOL.md",
            "scores.csv",
            "sources.json",
            "summary.json",
        )
    )
    data = metadata()
    for i, doc in enumerate(data["papers"]):
        files.update((Path(doc["file"]), Path(doc["resampled"]), ROOT / f"page-{i}.js"))
    for entry in data["models"].values():
        if not entry["control"]:
            files.update(
                Path(entry["path"]) / p for p in ("receipt.json", "response.txt")
            )
    return sorted(files)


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
            b"Extract the entire folder and open compare.html in a modern browser. The viewer works offline. External references and links in research notes may require the full repository or a network connection.\n",
        )


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("output", type=Path)
    package(cli.parse_args().output)
