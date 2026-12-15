import hashlib
import json
import unittest
from pathlib import Path

import numpy as np
from PIL import Image

from opsec_bench.similarity import search
from opsec_bench.tabletop import SUITES, interpolate
from opsec_bench.wood import SHA, TEXTURE


class CaptureTest(unittest.TestCase):
    def test_quarter_turn_does_not_reveal_original_orientation(self):
        rng = np.random.default_rng(334)
        tiles = rng.integers(256, size=(4, 12, 12, 3), dtype=np.uint8)
        index = rng.integers(4, size=10000)
        u, v = rng.uniform(-6, 6, size=(2, len(index)))
        u[:10] = v[:10] = 0
        ref = interpolate(tiles, index, u, v)
        for _ in range(3):
            tiles = np.rot90(tiles, -1, axes=(1, 2))
            u, v = -v, u
            np.testing.assert_array_equal(ref, interpolate(tiles, index, u, v))

    def test_paired_surfaces_and_prints(self):
        self.assertEqual(hashlib.sha256(TEXTURE.read_bytes()).hexdigest(), SHA)
        for folder, wood, spec in [
            ("tabletop", "wood", SUITES["series"]),
            ("records", "docwood", SUITES["records"]),
        ]:
            original = json.loads(Path(f"evidence/{folder}.json").read_text())
            alternate = json.loads(Path(f"evidence/{wood}.json").read_text())
            self.assertEqual(len(original), len(spec.PAGES))
            for i, (row, paired) in enumerate(zip(original, alternate, strict=True), 1):
                self.assertEqual(row["type"], spec.PAGES[i - 1][0])
                self.assertEqual(row["sampler"], "bilinear")
                self.assertEqual(row["sha256"], paired["green_sha256"])
                self.assertNotEqual(row["sha256"], paired["sha256"])
                self.assertEqual(row["seed"], paired["seed"])
                with Image.open(f"evidence/{folder}/prints/{i}.png") as im:
                    self.assertEqual(
                        hashlib.sha256(im.tobytes()).hexdigest(),
                        row["source_rgb_sha256"],
                    )


class SearchTest(unittest.TestCase):
    def test_identity_and_null(self):
        vector = np.linspace(-1, 1, 600)
        vector /= np.linalg.norm(vector)
        sources = {"true": vector, "distractor": -vector}
        result = search(vector, "true", sources, draws=60)
        self.assertEqual(result["rank"], 1)
        self.assertEqual(result["similarity"], 1)
        self.assertEqual(result["random_at_least_observed"], 0)
        self.assertTrue(abs(result["random_mean"]) < 0.03)
        self.assertEqual(search(-vector, "true", sources, draws=60)["rank"], 2)
