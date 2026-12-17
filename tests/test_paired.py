import unittest
from pathlib import Path

import numpy as np

from opsec_bench.paired.assemble import assemble, largest
from opsec_bench.paired.overlap import join_mask
from opsec_bench.paired.replay import RULES, function, reviewed
from opsec_bench.paired.search import distances, local, pooled, ranks, slide
from opsec_bench.paired.strips import neighbors, split_scan, staggered
from opsec_bench.paired.summarize import read


class PairedStudyTest(unittest.TestCase):
    def test_pair_scores_equal_original_rules(self):
        rng = np.random.default_rng(3)
        for size in (64, 128):
            x, y = rng.random((7, size, 2)), rng.random((5, size, 2))
            for spec, got in zip(RULES.values(), distances(x, y), strict=True):
                f = function(reviewed(*spec), "cost")
                truth = f(x.repeat(len(y), axis=0), np.tile(y, (len(x), 1, 1)))
                np.testing.assert_allclose(got.ravel(), truth, atol=1e-12, rtol=0)

    def test_ties_and_flips(self):
        np.testing.assert_array_equal(
            ranks(np.array([[1.0, 1.0, 1.2], [3.0, 0.0, 1.0]]), [0, 2]), [2, 2]
        )
        x = np.random.default_rng(5).random((5, 64, 2))
        y = np.roll(x, 1, axis=0)
        pairs = np.array([[0, 1], [4, 0]])
        self.assertTrue((pooled(x, y, pairs) == 1).all())
        y[2] = x[0, ::-1]
        x[3] = x[0, ::-1]
        self.assertTrue((pooled(x, y, pairs)[:, :, 0] == 2).all())
        self.assertTrue((local(x, y, pairs, np.zeros(5), False, 0) == 1).all())

    def test_slide(self):
        x = np.random.default_rng(10).random((1, 64, 2))
        y = np.roll(x, 4, axis=1)
        self.assertGreater(slide(x, y, 3)[0][0, 0], 0)
        self.assertEqual(slide(x, y, 4)[0][0, 0], 0)

    def test_stagger_uses_geometry_only(self):
        edge = np.tile([0, 14], (120, 1))
        bounds = [(70, edge), (10, edge + 15), (130, edge + 15), (70, edge + 55)]
        self.assertEqual(neighbors(bounds), [])
        data = np.zeros((4, 2, 2, 128, 2))
        self.assertEqual(staggered(bounds, data, 0)[1], [(0, 1)])
        self.assertEqual(staggered(bounds, data, 1)[1], [(0, 2)])

    def test_known_seam(self):
        array = np.zeros((160, 60))
        array[12:120, 11:31] = np.arange(100, 120)
        (sample,) = split_scan(array)
        np.testing.assert_array_equal(sample[0, :, 4, :], [[109, 108], [110, 111]])

    def test_inverted_locations(self):
        a = np.arange(1, 7).reshape(2, 3)
        distinctive = np.ones(6, bool)
        for example in [a, -a[::-1, ::-1]]:
            self.assertEqual(join_mask(example, distinctive).sum(), 7)
        distinctive[0] = False
        self.assertEqual(join_mask(a, distinctive).sum(), 5)

    def test_connected_groups(self):
        down = np.full((3, 3), 2.0)
        up = down.copy()
        down[1, 2] = 0.05
        up[0, 1] = 0.01
        edges = assemble([up, down])
        self.assertEqual(edges, {(0, 1, -1), (1, 2, 1)})
        self.assertEqual(largest(edges), 3)
        self.assertEqual(largest(set()), 0)

    def test_coverage(self):
        base = Path("evidence/paired")
        ranks_table = read(base / "rank.csv")
        shares = [
            r
            for r in ranks_table
            if r["condition"] == "pool" and r["dataset"].startswith("half")
        ]
        self.assertEqual(len(shares), 364)
        self.assertEqual(sum(int(r["joins"]) for r in shares), 8412)
        self.assertTrue(all(r["candidates"] == "15292" for r in shares))
        raw = [r for r in ranks_table if r["condition"] == "board"]
        self.assertEqual(len(raw), 109)
        self.assertEqual(sum(int(r["joins"]) for r in raw), 10044)
        self.assertEqual(len(read(base / "replay.csv")), 1200)
        self.assertEqual(len(read(base / "overlap.csv")), 240)
