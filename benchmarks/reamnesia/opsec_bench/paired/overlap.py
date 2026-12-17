"""Count the same correct joins recovered by both methods, using inverse locations."""

import argparse
import csv
from contextlib import ExitStack
from pathlib import Path

import numpy as np

from ..collection import pages
from ..collection.publish import PAPERS, combine
from ..size_ladder.core import REPEATS, deal, decode, distinct
from .replay import ASTRA


def join_mask(board, unique):
    rows, cols = board.shape
    ids = np.abs(board.ravel()) - 1
    if not np.array_equal(np.sort(ids), np.arange(board.size)):
        raise ValueError("Expected complete signed permutations")
    location = np.argsort(ids)
    y, x = divmod(location, cols)
    turn = np.sign(board.ravel()[location])
    truth = np.arange(board.size).reshape(rows, cols)
    matches = []
    for a, b, dy, dx in [
        (truth[:, :-1], truth[:, 1:], 0, 1),
        (truth[:-1], truth[1:], 1, 0),
    ]:
        valid = unique[a] & unique[b]
        hits = (
            (turn[a] == turn[b])
            & ((y[b] - y[a]) == turn[a] * dy)
            & ((x[b] - x[a]) == turn[a] * dx)
        )
        matches.append(hits[valid])
    return np.concatenate(matches)


def overlap(output):
    with ExitStack() as stack, output.open("x") as stream:
        raw, archive = combine(stack)
        out = csv.writer(stream, lineterminator="\n")
        out.writerow(
            [
                "input_sha256",
                "possible",
                "both",
                "only_pixel",
                "only_astra",
                "neither",
                "identical_board",
            ]
        )
        for i, name in enumerate(PAPERS):
            scan = pages.sheet(name)
            for c, cut in enumerate(pages.CUTS):
                tiles, shape = pages.split(scan, cut)
                unique = distinct(tiles)
                for r in range(REPEATS):
                    key = f"p{i}_c{c}_r{r}"
                    _, order = deal(tiles, i + pages.SEED_OFFSET, c, r)
                    boards, masks = [], []
                    for solver in ("mse", ASTRA):
                        board = decode(
                            archive[i >= pages.FIRST_PAGE, solver][key], order, shape
                        )
                        mask = join_mask(board, unique)
                        expected = raw[key]["results"][solver]
                        if (mask.size, mask.sum()) != (
                            expected["possible"],
                            expected["joins"],
                        ):
                            raise ValueError(key)
                        masks.append(mask)
                        boards.append(board)
                    p, a = masks
                    out.writerow(
                        [
                            raw[key]["sha256"],
                            p.size,
                            (a & p).sum(),
                            (p & ~a).sum(),
                            (a & ~p).sum(),
                            (~(a | p)).sum(),
                            int(np.array_equal(*boards)),
                        ]
                    )


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("output", type=Path)
    overlap(cli.parse_args().output)
