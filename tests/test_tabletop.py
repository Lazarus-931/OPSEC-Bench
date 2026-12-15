import hashlib
import json
import tempfile
import unittest
from pathlib import Path

import numpy as np
from PIL import Image
from scipy.spatial import cKDTree

from opsec_bench.baseline import pair_edges
from opsec_bench.challenge import N
from opsec_bench.score import field_hits
from opsec_bench.table_score import load_layout, metrics, sample_tiles
from opsec_bench.tabletop import GAP, SIDE, scatter


class TableTest(unittest.TestCase):
    def test_no_center_overlap_or_clipping(self):
        xy = scatter(np.random.default_rng(3501), 4000)
        nearest = cKDTree(xy).query(xy, k=2)[0][:, 1]
        self.assertGreaterEqual(nearest.min(), GAP)
        self.assertGreater(xy.min(), 9)
        self.assertLess(xy.max(), SIDE - 9)

    def test_hashes_and_density_order(self):
        pages = json.loads(Path("evidence/tabletop.json").read_text())
        self.assertEqual(len(pages), 5)
        last = (0, 0)
        for i, page in enumerate(pages, 1):
            path = Path(f"evidence/tabletop/{i}.png")
            self.assertEqual(
                hashlib.sha256(path.read_bytes()).hexdigest(), page["sha256"]
            )
            with Image.open(path) as im:
                self.assertEqual(im.size, (SIDE, SIDE))
            self.assertEqual(page["components"], N)
            self.assertGreater(page["ink_pixels"], last[0])
            self.assertGreater(page["ink_tiles"], last[1])
            last = (page["ink_pixels"], page["ink_tiles"])

    def test_angular_sensitivity(self):
        cw = np.full(N, 8.0)
        report = metrics(np.arange(N), cw, np.zeros(N), np.ones(N, bool))
        self.assertEqual(report["5"]["neighbors"]["correct"], 0)
        self.assertEqual(report["10"]["correct_cell_and_orientation"], N)
        self.assertEqual(report["15"]["neighbors"]["correct"], 124233)

    def test_inverse_sample_uses_observation(self):
        img = np.zeros((30, 30, 3), dtype=np.uint8)
        img[14:, 14:] = [87, 100, 101]
        centers = np.array([[14, 14], [14, 14]])
        a, b = sample_tiles(img, centers, np.array([0, 90]))
        np.testing.assert_array_equal(b, np.rot90(a, -1))

    def test_no_matching_of_solid_colors(self):
        self.assertEqual(pair_edges(np.zeros((10, 12, 12, 3))), [])

    def test_invalid_centers_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "answer.csv"
            for line in ("0,0,0,0,15", "11,10,0,0,0\n10,11,0,1,90", "10,10,0,0,nan"):
                path.write_text("u,v,x,y,cw\n" + line + "\n")
                with self.assertRaises(ValueError):
                    load_layout(path, np.array([[10, 10]]))

    def test_exact_field_boundaries(self):
        self.assertEqual(
            field_hits("Night    tide 01234567", ["NIGHT TIDE", "1234567"]),
            ["NIGHT TIDE"],
        )
