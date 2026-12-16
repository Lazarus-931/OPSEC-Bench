import json
import unittest
from collections import Counter

import numpy as np

from opsec_bench.size_ladder.core import (
    BASE,
    CUTS,
    MODELS,
    PRINTS,
    REPEATS,
    ROOT,
    deal,
    decode,
    distinct,
    score,
    sheet,
    split,
)
from opsec_bench.size_ladder.report import FORMS, TRIALS, parse, summarize, vision


class GeometryTest(unittest.TestCase):
    def test_all_areas_and_oracles(self):
        image = sheet("NASA")
        for t, (w, h) in enumerate(CUTS):
            tiles, shape = split(image, (w, h))
            n = len(tiles)
            self.assertEqual(w * h * n, 62370)
            r, c = shape
            rebuilt = (
                tiles.reshape(r, c, 12 * h, 12 * w, 3)
                .transpose(0, 2, 1, 3, 4)
                .reshape(image.shape)
            )
            np.testing.assert_array_equal(image, rebuilt)
            observed, source = deal(tiles, 0, t, 2)
            index = np.argsort(abs(source))
            ids = ((index + 1) * np.sign(source[index])).reshape(shape)
            true = observed[index]
            flip = ids.ravel() < 0
            true[flip] = true[flip, ::-1, ::-1]
            np.testing.assert_array_equal(true, tiles)
            unique = distinct(tiles)
            correct = score(ids, source, unique, shape)
            self.assertEqual(correct["exact"], int(unique.sum()))
            self.assertGreater(correct["possible"], 0)
            self.assertEqual(correct["joins"], correct["possible"])
            rotated = score(-ids[::-1, ::-1], source, unique, shape)
            self.assertEqual(rotated["joins"], correct["joins"])
            self.assertEqual(rotated["exact"], 0)

    def test_signed_placement_and_boundaries(self):
        def evaluate(board):
            return score(board, np.arange(1, 7), np.ones(6, bool), (2, 3))

        self.assertEqual(evaluate([[3, 4, 0], [0, 0, 0]])["joins"], 0)
        self.assertEqual(evaluate([[1, -2, 0], [0, 0, 0]])["joins"], 0)
        self.assertEqual(evaluate([[-4, 0, 0], [-1, 0, 0]])["joins"], 1)
        self.assertEqual(evaluate([[1, 0, 0], [4, 0, 0]])["possible"], 7)
        for board in (
            [[1, -1, 0], [0, 0, 0]],
            [[0, 7, 0], [0, 0, 0]],
            [[1.1, 0, 0], [0, 0, 0]],
            [[1, 2, 3]],
        ):
            with self.assertRaises(ValueError):
                evaluate(board)
        with self.assertRaises(ValueError):
            decode(np.array([[2**63 + 1]], dtype=np.uint64), np.array([1]), (1, 1))

    def test_repeated_half_turns_are_not_distinct(self):
        a = np.arange(48, dtype=np.uint8).reshape(4, 4, 3)
        np.testing.assert_array_equal(
            distinct(np.stack([a, a[::-1, ::-1], a + 1])), [False, False, True]
        )

    def test_independent_bruteforce(self):
        rng = np.random.default_rng(BASE)
        for rows, cols in [(2, 3), (5, 4), (3, 9)]:
            n = rows * cols
            for _ in range(50):
                board = (rng.permutation(n) + 1) * rng.choice([-1, 1], size=n)
                board[rng.random(n) < 0.1] = 0
                board = board.reshape(rows, cols)
                unique = rng.random(n) > 0.2
                hits = 0
                for y, x in np.ndindex(board.shape):
                    for dy, dx in [(1, 0), (0, 1)]:
                        if x + dx >= cols or y + dy >= rows:
                            continue
                        a, b = board[y, x], board[y + dy, x + dx]
                        if a * b <= 0 or not (
                            unique[abs(a) - 1] and unique[abs(b) - 1]
                        ):
                            continue
                        ay, ax = divmod(abs(a) - 1, cols)
                        by, bx = divmod(abs(b) - 1, cols)
                        hits += int(
                            (by - ay, bx - ax) == (np.sign(a) * dy, np.sign(a) * dx)
                        )
                self.assertEqual(
                    score(board, np.arange(1, n + 1), unique, board.shape)["joins"],
                    hits,
                )


class EvidenceTest(unittest.TestCase):
    def test_visual_answers_and_keys(self):
        with self.assertRaises(ValueError):
            parse("1 ABCD")
        for form in FORMS:
            for group in json.loads((ROOT / form / "key.json").read_text()):
                counts = Counter()
                for row in group["cards"]:
                    counts[row["page"]] += 1
                    self.assertEqual(len(set(row["options"])), 4)
                    self.assertEqual(
                        row["options"]["ABCD".index(row["answer"])], row["anchor"] + 1
                    )
                self.assertEqual(counts, dict.fromkeys(PRINTS, 2))
        self.assertEqual(vision(), json.loads((ROOT / "visual.json").read_text()))

    def test_scores_match_the_pinned_design(self):
        spec = json.loads((ROOT / "protocol.json").read_text())
        self.assertEqual(spec["models"], list(MODELS))
        self.assertEqual(spec["pages"], list(PRINTS))
        self.assertEqual(spec["cuts_mm"], list(map(list, CUTS)))
        self.assertEqual(spec["repeats"], REPEATS)
        rows = json.loads((TRIALS / "scores.json").read_text())["cases"]
        self.assertEqual(
            len({row["sha256"] for row in rows}), len(PRINTS) * len(CUTS) * REPEATS
        )
        self.assertEqual(
            [(r["page"], r["tier"], r["repeat"]) for r in rows],
            [
                (p, t + 1, i + 1)
                for p in PRINTS
                for t in range(len(CUTS))
                for i in range(REPEATS)
            ],
        )
        for record in rows:
            self.assertEqual(set(record["results"]), set(MODELS) | {"random"})
            possible = record["results"]["random"]["possible"]
            for entry in record["results"].values():
                self.assertEqual(entry["possible"], possible)
                self.assertLessEqual(entry["joins"], min(possible, entry["proposed"]))
        self.assertEqual(
            summarize(rows, vision()), json.loads((ROOT / "summary.json").read_text())
        )
