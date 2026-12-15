import json
import tempfile
import unittest
from pathlib import Path

import numpy as np

from opsec_bench.challenge import HEIGHT, WIDTH, N, rotate
from opsec_bench.score import Evaluator, adjacency, read_submission, unique_mask


class SubmissionTest(unittest.TestCase):
    def test_bad_submissions_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "answer.csv"
            for line in [
                "1,2,3,4",
                "1,-1,0,1",
                "1,210,1,0",
                "1,0,297,0",
                "62370,0,0,0",
                "0,0,0,0\n0,1,0,1",
                "1,0,0,0\n2,0,0,0",
                "0,1,2,1,extra",
                "a,b,c,d",
                "3,4",
            ]:
                p.write_text("id,x,y,cw\n" + line + "\n")
                with self.subTest(line=line), self.assertRaises(ValueError):
                    read_submission(p)
            p.write_text("id,x,y,cw\n0,0,0,3\n62369,209,296,2\n")
            ids, angles = read_submission(p)
            self.assertEqual(ids[-1], N - 1)
            self.assertEqual((angles[0], angles[-1]), (3, 2))
            self.assertEqual((ids < 0).sum(), N - 2)

    def test_rotation_canonicalization(self):
        tiles = np.arange(4 * 4 * 4 * 3, dtype=np.uint8).reshape(4, 4, 4, 3)
        tiles[3] = np.rot90(tiles[0])
        np.testing.assert_array_equal(unique_mask(tiles), [False, True, True, False])
        k = np.arange(4)
        np.testing.assert_array_equal(rotate(rotate(tiles, k), -k % 4), tiles)

    def test_local_join_rotation_invariance(self):
        unique = np.ones(N, bool)
        ids = np.full(N, -1, int)
        turns = np.zeros(N, int)
        for k, other in enumerate([WIDTH + 2, 1, WIDTH, 2 * WIDTH + 1]):
            ids[0], ids[1] = WIDTH + 1, other
            turns[:2] = k
            pair = adjacency(ids, turns, unique)
            self.assertEqual(pair["both_unique_correct"], 1)
            self.assertEqual(pair["largest_unique_connected_group"], 2)
            turns[1] = (k + 1) % 4
            self.assertEqual(adjacency(ids, turns, unique)["correct"], 0)

    def test_no_wraparound_at_page_edge(self):
        ids = np.full(N, -1, int)
        ids[:2] = [WIDTH - 1, WIDTH]
        self.assertEqual(
            adjacency(ids, np.zeros(N, int), np.ones(N, bool))["correct"], 0
        )


class CompletePageTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.judge = Evaluator()

    def test_endpoints(self):
        controls = self.judge.controls()
        self.assertEqual(
            controls, json.loads(Path("evidence/controls.json").read_text())
        )
        result = controls["oracle"]
        self.assertEqual(result["cell_and_orientation"], N)
        self.assertEqual(result["exact_pixels"], result["total_pixels"])
        self.assertEqual(result["neighbors"]["correct"], 2 * N - WIDTH - HEIGHT)
        self.assertEqual(result["neighbors"]["both_unique_possible"], 14974)

    def test_partial_empty(self):
        result = self.judge.score(np.full(N, -1, int), np.zeros(N, int))
        self.assertEqual(result["exact_pixels"], 0)
        self.assertEqual(result["neighbors"]["correct"], 0)
        self.assertEqual(result["neighbors"]["largest_unique_connected_group"], 0)

    def test_incorrect_global_rotation_loses_joins(self):
        order = self.judge.oracle
        result = self.judge.score(order, (self.judge.undo[order] + 1) % 4)
        self.assertEqual(result["cell_and_orientation"], 0)
        self.assertEqual(result["neighbors"]["correct"], 0)
