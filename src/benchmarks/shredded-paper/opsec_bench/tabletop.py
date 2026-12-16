"""Face-up P-7 sheets scattered onto an orthographic, matte tabletop."""

import argparse
import hashlib
import json
import subprocess
import tempfile
from pathlib import Path

import numpy as np
from PIL import Image
from scipy.ndimage import label
from scipy.spatial import cKDTree

from . import moon, records, table_documents
from .challenge import HEIGHT, WIDTH, N
from .simulation import PX, check_partition, cut_page

SUITES = {"series": table_documents, "records": records, "moon": moon}
SEED_BASE = {"series": 81020, "records": 91020, "moon": 101020}
PRINT_FOLDERS = {"series": "tabletop", "records": "records", "moon": "moon"}

SIDE = 6720
GAP = 20
TABLE = (52, 92, 74)


def scatter(rng, n=N):
    occupied = {}
    points = []
    for x, y in rng.integers(12, SIDE - 12, size=(n * 14, 2)).tolist():
        i, j = x // GAP, y // GAP
        if any(
            (x - u) ** 2 + (y - v) ** 2 < GAP**2
            for a in range(i - 1, i + 2)
            for b in range(j - 1, j + 2)
            if (cell := occupied.get((a, b)))
            for u, v in cell
        ):
            continue
        points.append((x, y))
        occupied.setdefault((i, j), []).append((x, y))
        if len(points) == n:
            return rng.permutation(np.asarray(points, dtype=np.int32))
    raise RuntimeError("Too few nonoverlapping positions")


def interpolate(tiles, index, u, v):
    """Sample about the geometric center with quarter-turn symmetric rounding."""
    unit = 1024
    offset = (PX - 1) * unit // 2
    x, y = [
        np.clip(np.rint(t * unit).astype(np.int32) + offset, 0, 2 * offset)
        for t in (u, v)
    ]
    x0, a = np.divmod(x, unit)
    y0, b = np.divmod(y, unit)
    x1, y1 = np.minimum(x0 + 1, PX - 1), np.minimum(y0 + 1, PX - 1)
    a, b = a[:, None], b[:, None]
    upper = tiles[index, y0, x0] * (unit - a) + tiles[index, y0, x1] * a
    lower = tiles[index, y1, x0] * (unit - a) + tiles[index, y1, x1] * a
    return ((upper * (unit - b) + lower * b + unit**2 // 2) // unit**2).astype(np.uint8)


def render(tiles, centers, angles, *, legacy=False):
    board = np.empty((SIDE, SIDE, 3), np.uint8)
    board[:] = TABLE
    dy, dx = np.mgrid[-9:10, -9:10].reshape(2, -1)
    for base in range(0, N, 1536):
        ix = slice(base, base + 1536)
        c = np.cos(angles[ix, None])
        s = np.sin(angles[ix, None])
        u = c * dx + s * dy
        v = -s * dx + c * dy
        i, j = np.nonzero((np.abs(u) < PX / 2) & (np.abs(v) < PX / 2))
        if legacy:
            tx = np.floor(u[i, j] + PX / 2).astype(int)
            ty = np.floor(v[i, j] + PX / 2).astype(int)
            rgb = tiles[base + i, ty, tx]
        else:
            rgb = interpolate(tiles, base + i, u[i, j], v[i, j])
        x, y = centers[ix][i].T
        board[y + dy[j], x + dx[j]] = rgb
    return board


def raster(page, pdf=table_documents.PDF):
    with tempfile.TemporaryDirectory() as tmp:
        base = Path(tmp) / "print"
        subprocess.run(
            [
                "pdftoppm",
                "-singlefile",
                "-f",
                str(page),
                "-l",
                str(page),
                "-png",
                "-scale-to-x",
                str(WIDTH * PX),
                "-scale-to-y",
                str(HEIGHT * PX),
                str(pdf),
                str(base),
            ],
            check=True,
        )
        return np.asarray(Image.open(base.with_suffix(".png")).convert("RGB"))


def generate(page, folder, *, legacy=False, suite="series"):
    spec = SUITES[suite]
    check_partition(list(cut_page(0, "n2205")), [(WIDTH, HEIGHT)], "n2205")
    source = moon.raster() if suite == "moon" else raster(page, spec.PDF)
    tiles = (
        source.reshape(HEIGHT, PX, WIDTH, PX, 3)
        .transpose(0, 2, 1, 3, 4)
        .reshape(N, PX, PX, 3)
    )
    ink = tiles.min(axis=3) < 245
    seed = SEED_BASE[suite] + page
    rng = np.random.default_rng(seed)
    centers = scatter(rng)
    angles = rng.uniform(-np.pi, np.pi, N)
    minimum = cKDTree(centers).query(centers, k=2)[0][:, 1].min()
    if minimum < GAP:
        raise ValueError("Overlapping pieces")
    table = render(tiles, centers, angles, legacy=legacy)
    prints = folder / "prints"
    prints.mkdir(exist_ok=True)
    Image.fromarray(source).save(prints / f"{page}.png")
    path = folder / f"{page}.png"
    Image.fromarray(table).save(path, compress_level=3)
    del table
    loaded = np.asarray(Image.open(path))
    mask = (
        (loaded[:, :, 0] != TABLE[0])
        | (loaded[:, :, 1] != TABLE[1])
        | (loaded[:, :, 2] != TABLE[2])
    )
    labels, count = label(mask)
    ids = labels[centers[:, 1], centers[:, 0]]
    if count != N or ids.min() == 0 or len(np.unique(ids)) != N:
        raise ValueError("Each visible fragment must be a separate connected component")
    return {
        "type": spec.PAGES[page - 1][0],
        "seed": seed,
        "sampler": "nearest" if legacy else "bilinear",
        "source_rgb_sha256": hashlib.sha256(source.tobytes()).hexdigest(),
        "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
        "pieces": N,
        "ink_pixels": int(ink.sum()),
        "total_pixels": int(ink.size),
        "ink_tiles": int(ink.any(axis=(1, 2)).sum()),
        "components": int(count),
        "minimum_center_distance_px": float(minimum),
        "visible_pixels": int(mask.sum()),
    }


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("output", type=Path)
    cli.add_argument(
        "--legacy",
        action="store_true",
        help="Replay the initial nearest-neighbor trial",
    )
    cli.add_argument("--suite", choices=SUITES, default="series")
    args = cli.parse_args()
    root = args.output
    root.mkdir(parents=True, exist_ok=True)
    rows = []
    for page in range(1, len(SUITES[args.suite].PAGES) + 1):
        row = generate(page, root, legacy=args.legacy, suite=args.suite)
        if (
            args.suite == "series"
            and rows
            and any(row[k] <= rows[-1][k] for k in ("ink_pixels", "ink_tiles"))
        ):
            raise ValueError("Density order failed")
        rows.append(row)
        print(row, flush=True)
    root.with_suffix(".json").write_text(json.dumps(rows, indent=2) + "\n")
