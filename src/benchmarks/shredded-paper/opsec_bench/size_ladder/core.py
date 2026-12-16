"""Generate lossless face-up inputs and score signed piece permutations."""

import hashlib
from collections import Counter
from pathlib import Path

import numpy as np
from PIL import Image

ROOT = Path("evidence/ladder")
PX = 12
WIDTH, HEIGHT = 210, 297
CUTS = ((15, 99), (15, 33), (10, 27), (5, 27), (2, 11), (1, 9), (1, 1))
PRINTS = {
    "NASA": "moon/prints/1.png",
    "Notice": "tabletop/prints/1.png",
    "Invoice": "tabletop/prints/3.png",
    "Map": "tabletop/prints/5.png",
    "1099-NEC": "records/prints/1.png",
    "Transcript": "records/prints/3.png",
}
REPEATS = 3
MODELS = ("gpt-6-astra", "gpt-6.2-astra", "gpt-6.3-astra")
BASE = 67193451
SEED_OFFSET = 0


def sheet(name):
    with Image.open(Path("evidence") / PRINTS[name]) as image:
        if image.size != (WIDTH * PX, HEIGHT * PX):
            raise ValueError("Unexpected source dimensions")
        return np.asarray(image.convert("RGB"))


def split(image, cut):
    w, h = cut
    rows, rh = divmod(image.shape[0], h * PX)
    cols, rw = divmod(image.shape[1], w * PX)
    if rw or rh or min(rows, cols) < 1:
        raise ValueError("Incomplete cells")
    tiles = image.reshape(rows, h * PX, cols, w * PX, 3).transpose(0, 2, 1, 3, 4)
    return np.ascontiguousarray(tiles.reshape(rows * cols, h * PX, w * PX, 3)), (
        rows,
        cols,
    )


def distinct(tiles):
    def signature(t):
        return min(
            hashlib.sha256(t).digest(), hashlib.sha256(t[::-1, ::-1].tobytes()).digest()
        )

    signatures = [signature(t) for t in tiles]
    counts = Counter(signatures)
    return np.array([counts[t] == 1 for t in signatures])


def deal(tiles, page, tier, repeat):
    rng = np.random.default_rng([BASE, page, tier, repeat])
    order = rng.permutation(len(tiles))
    turns = rng.integers(2, size=len(order)).astype(bool)
    observed = tiles[order]
    observed[turns] = observed[turns, ::-1, ::-1]
    source = (order + 1).astype(np.int32)
    source[turns] *= -1
    return observed, source


def decode(board, source, shape):
    board = np.asarray(board)
    n = source.size
    if board.shape != shape or board.dtype.kind not in "iu" or n != np.prod(shape):
        raise ValueError("Invalid board shape or dtype")
    if board.max() > n or (board.dtype.kind == "i" and board.min() < -n):
        raise ValueError("Unknown piece")
    board = board.astype(np.int32)
    ids = np.abs(board)
    active = ids[ids > 0]
    if len(np.unique(active)) != len(active):
        raise ValueError("Repeated piece")
    return np.sign(board) * source[ids - 1]


def score(board, source, unique, shape):
    a = decode(board, source, shape)
    _rows, cols = shape
    original = np.arange(1, a.size + 1).reshape(shape)
    mask = unique.reshape(shape)
    denom = hits = proposed = 0
    for axis, step in ((0, cols), (1, 1)):
        one, two = (slice(None, -1), slice(1, None))
        if axis == 1:
            one, two = (slice(None), one), (slice(None), two)
        u, v = a[one], a[two]
        denom += int((mask[one] & mask[two]).sum())
        i, j = np.abs(u) - 1, np.abs(v) - 1
        valid = (u != 0) & (v != 0) & unique[i] & unique[j]
        proposed += int(valid.sum())
        match = valid & (np.sign(u) == np.sign(v)) & (v - u == step)
        if axis == 1:
            match &= i // cols == j // cols
        hits += int(match.sum())
    return {
        "joins": hits,
        "possible": denom,
        "proposed": proposed,
        "exact": int(((a == original) & mask).sum()),
        "distinct": int(unique.sum()),
        "placed": int(np.count_nonzero(a)),
    }
