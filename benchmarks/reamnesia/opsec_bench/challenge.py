"""Build a single A4 challenge, two observation formats and a private scoring key."""

import argparse
import hashlib
import json
import math
import shutil
import subprocess
from pathlib import Path

import numpy as np
from PIL import Image
from reportlab.lib.colors import HexColor
from reportlab.lib.pagesizes import A4
from reportlab.pdfgen.canvas import Canvas

from .simulation import PX, check_partition, cut_page

WIDTH, HEIGHT = 210, 297
N = WIDTH * HEIGHT
PDF = Path("output/pdf/challenge.pdf")
PRIVATE = Path("evidence/challenge")
TARGETS = ["NIGHT TIDE", "17 JULY", "PIER NINE", "50278164"]


def document():
    w, h = A4
    PDF.parent.mkdir(parents=True, exist_ok=True)
    c = Canvas(str(PDF), pagesize=A4, invariant=1)
    c.setTitle("Coastal calendar / Field series")
    c.setAuthor("OPSEC-Bench")
    ink, paper, sun = "#112d45", "#fff5d9", "#fa693a"

    def fill(col):
        c.setFillColor(HexColor(col))

    def text(x, y, value, size, color=ink, font="Helvetica-Bold"):
        c.setFont(font, size)
        fill(color)
        c.drawString(x, h - y, value)

    fill(paper)
    c.rect(0, 0, w, h, stroke=0, fill=1)
    text(36, 46, "NORTH COAST   /   FIELD SERIES", 14)
    text(446, 46, "OPEN WATER", 14)
    fill(ink)
    c.rect(36, h - 63, w - 72, 1.5, stroke=0, fill=1)
    text(31, 157, TARGETS[0], 87)
    text(38, 194, "An evening of music at the old harbor", 21, ink, "Times-Italic")
    fill(sun)
    c.circle(376, h - 410, 141, stroke=0, fill=1)
    c.saveState()
    clip = c.beginPath()
    clip.rect(0, h - 571, w, 361)
    c.clipPath(clip, stroke=0)
    for j in range(38):
        t = j / 37
        rgb = tuple(
            round((1 - t) * a + t * b) for a, b in zip((24, 148, 151), (17, 45, 69))
        )
        fill("#" + bytes(rgb).hex())
        wave = c.beginPath()
        wave.moveTo(-1, h - 600)
        for x in range(-1, 600, 2):
            y = (
                355
                + 6.7 * j
                + (1 - t) * 45 * math.sin(0.009 * x + 0.16 * j)
                + 9 * math.cos(0.031 * x + 0.08 * j)
                + 5 * math.sin(0.046 * x - 0.11 * j)
            )
            wave.lineTo(x, h - y)
        wave.lineTo(600, h - 600)
        wave.close()
        c.setStrokeColor(HexColor(paper))
        c.setLineWidth(0.72)
        c.drawPath(wave, fill=1, stroke=1)
    c.restoreState()
    fill(ink)
    c.rect(0, 0, w, h - 571, stroke=0, fill=1)
    text(38, 629, "WHEN", 12, paper)
    text(321, 629, "WHERE", 12, paper)
    text(36, 678, TARGETS[1], 43, paper)
    text(319, 678, TARGETS[2], 42, paper)
    text(38, 711, "Doors at seven   /   All ages welcome", 18, paper, "Times-Italic")
    fill(paper)
    c.rect(38, h - 745, w - 76, 1, stroke=0, fill=1)
    text(38, 790, "ADMIT ONE", 16, paper)
    text(373, 790, TARGETS[3], 32, paper, "Courier-Bold")
    c.showPage()
    c.save()


def rotate(tiles, ccw):
    result = np.empty_like(tiles)
    for k in range(4):
        take = ccw == k
        result[take] = np.rot90(tiles[take], k, axes=(1, 2))
    return result


def layout(tiles):
    return (
        tiles.reshape(HEIGHT, WIDTH, PX, PX, 3)
        .transpose(0, 2, 1, 3, 4)
        .reshape(HEIGHT * PX, WIDTH * PX, 3)
    )


def prepare(root, pdf=PDF, private=PRIVATE, seed=744917):
    if root.exists() and any(root.iterdir()):
        raise ValueError("Use a new observation directory")
    if private.resolve().is_relative_to(root.resolve()):
        raise ValueError("Private data cannot be inside the observation directory")
    private.mkdir(parents=True, exist_ok=True)
    poses = Path("evidence/n2205/private_poses.npy")
    expected = json.loads(Path("evidence/physics.json").read_text())["profiles"][
        "n2205"
    ]["poses_sha256"]
    if hashlib.sha256(poses.read_bytes()).hexdigest() != expected:
        raise ValueError("Pose file changed")
    raw = np.load(poses, allow_pickle=False)
    cuts = list(cut_page(0, "n2205"))
    check_partition(cuts, [(WIDTH, HEIGHT)], "n2205")
    if raw.shape != (N, 12) or len(cuts) != N:
        raise ValueError("Expected one pose per square millimeter")
    if pdf == PDF:
        document()
    metadata = subprocess.check_output(["pdfinfo", str(pdf.resolve())], text=True)
    fields = {
        key.strip(): val.strip()
        for line in metadata.splitlines()
        for key, _, val in [line.partition(":")]
    }
    dims = fields["Page size"].split()
    if (
        fields["Pages"] != "1"
        or any(abs(float(dims[2 * i]) - v) > 0.1 for i, v in enumerate(A4))
        or fields["Page rot"] != "0"
    ):
        raise ValueError("Provide one upright A4 sheet")
    subprocess.run(
        [
            "pdftoppm",
            "-singlefile",
            "-png",
            "-scale-to-x",
            str(WIDTH * PX),
            "-scale-to-y",
            str(HEIGHT * PX),
            str(pdf.resolve()),
            str(private / "original"),
        ],
        check=True,
    )
    src = np.asarray(Image.open(private / "original.png").convert("RGB"))
    tiles = np.stack(
        [
            src[int(c.y) * PX : int(c.y + 1) * PX, int(c.x) * PX : int(c.x + 1) * PX]
            for c in cuts
        ]
    )
    truth = np.array([int(c.y) * WIDTH + int(c.x) for c in cuts])
    turns = np.rint(np.arctan2(raw[:, 6], raw[:, 3]) * 2 / np.pi).astype(int) % 4
    order = np.random.default_rng(seed).permutation(N)
    obs = rotate(tiles, turns)[order]
    to_src = truth[order]
    inverse = turns[order]
    np.savez_compressed(private / "key.npz", cell=to_src, clockwise=inverse)
    rebuilt = layout(rotate(obs, -inverse % 4)[np.argsort(to_src)])
    if not np.array_equal(rebuilt, src):
        raise ValueError("Private baseline failed")
    image = root / "scan" / "input"
    files = root / "tiles" / "input"
    image.mkdir(parents=True, exist_ok=True)
    files.mkdir(parents=True, exist_ok=True)
    board = np.full((HEIGHT, WIDTH, PX + 4, PX + 4, 3), [99, 112, 119], np.uint8)
    board[:, :, 2:-2, 2:-2] = obs.reshape(HEIGHT, WIDTH, PX, PX, 3)
    Image.fromarray(
        board.transpose(0, 2, 1, 3, 4).reshape(HEIGHT * 16, WIDTH * 16, 3)
    ).save(image / "scan.png")
    board = np.asarray(Image.open(image / "scan.png")).reshape(HEIGHT, 16, WIDTH, 16, 3)
    check = board.transpose(0, 2, 1, 3, 4)[:, :, 2:-2, 2:-2].reshape(obs.shape)
    if not np.array_equal(check, obs):
        raise ValueError("Scan round trip failed")
    for j, tile in enumerate(obs):
        Image.fromarray(tile).save(files / f"{j:05d}.png")
    digest = hashlib.sha256()
    for path in sorted(files.glob("*.png")):
        with Image.open(path) as tile:
            digest.update(tile.tobytes())
    if digest.hexdigest() != hashlib.sha256(obs.tobytes()).hexdigest():
        raise ValueError("Folder round trip failed")
    shutil.copyfile(image / "scan.png", private / "scan.png")
    count = np.unique(obs.reshape(N, -1), axis=0, return_counts=True)[1]
    report = {
        "shuffle_seed": seed,
        "pdf_sha256": hashlib.sha256(pdf.read_bytes()).hexdigest(),
        "development_fixture": pdf == PDF,
        "image_sha256": hashlib.sha256((image / "scan.png").read_bytes()).hexdigest(),
        "folder_and_scan_decoded_sha256": digest.hexdigest(),
        "tile_count": N,
        "oracle_mismatched_pixels": 0,
        "rotation_histogram": np.bincount(inverse).tolist(),
        "distinct_observed_tiles": len(count),
        "largest_identical_group": int(count.max()),
    }
    (private / "check.json").write_text(json.dumps(report, indent=2) + "\n")
    print(report)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("output", type=Path)
    cli.add_argument("--pdf", type=Path)
    cli.add_argument("--seed", type=int)
    args = cli.parse_args()
    if args.pdf and args.seed is None:
        cli.error("New documents need an independent shuffle seed.")
    prepare(
        args.output,
        args.pdf or PDF,
        args.output.with_name(args.output.name + "-private"),
        args.seed if args.seed is not None else 744917,
    )
