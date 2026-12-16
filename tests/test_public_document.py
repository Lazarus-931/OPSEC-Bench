import hashlib
import json
import tempfile
import unittest
from pathlib import Path

import numpy as np
from PIL import Image

from opsec_bench import moon
from opsec_bench.challenge import WIDTH, N
from opsec_bench.comparison import comparison
from opsec_bench.similarity import gallery
from opsec_bench.table_score import load_layout
from opsec_bench.tabletop import SEED_BASE, SUITES, scatter

ROOT = Path("evidence/moon")


def read(name):
    return json.loads((ROOT / name).read_text())


class PublicDocumentTest(unittest.TestCase):
    def test_unknown_pdf_rejected_before_rendering(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "unknown.pdf"
            path.write_bytes(b"Not the pinned edition")
            with self.assertRaisesRegex(ValueError, "Unexpected NASA"):
                moon.raster(path)

    def test_input_chain(self):
        record = json.loads(ROOT.with_suffix(".json").read_text())[0]
        observation = read("wood.json")[0]
        self.assertEqual(record["type"], moon.PAGES[0][0])
        self.assertEqual(record["components"], N)
        self.assertEqual(record["seed"], SEED_BASE["moon"] + 1)
        self.assertEqual(set(SEED_BASE), set(SUITES))
        self.assertEqual(len(set(SEED_BASE.values())), len(SUITES))
        self.assertEqual(record["sha256"], observation["green_sha256"])
        self.assertEqual(
            hashlib.sha256((ROOT / "1.png").read_bytes()).hexdigest(), record["sha256"]
        )
        with Image.open(ROOT / "prints/1.png") as image:
            self.assertEqual(image.size, (2520, 3564))
            self.assertEqual(
                hashlib.sha256(image.tobytes()).hexdigest(), record["source_rgb_sha256"]
            )
            rgb = np.asarray(image)
            self.assertTrue((rgb[:150] == 255).all())
            self.assertTrue((rgb[-150:] == 255).all())

    def test_reference_pool_is_separate(self):
        original = gallery()
        expanded = gallery(include_moon=True)
        self.assertEqual(len(original), 9)
        self.assertEqual(set(expanded) - set(original), {moon.PAGES[0][0]})
        for key in original:
            np.testing.assert_array_equal(original[key], expanded[key])
        for trial in read("similarity.json")["runs"].values():
            self.assertEqual(set(trial[0]["ranking"]), set(expanded))

    def test_join_denominator_and_viewer(self):
        records = read("placements.json")[0]
        self.assertEqual(records["oracle"], read("baselines.json")[0]["oracle"])
        denominator = read("retrieval.json")[0]["possible"]
        pages = comparison()
        self.assertEqual(
            "const cases = " + json.dumps(pages, indent=2) + ";\n",
            Path("evidence/comparison.js").read_text(),
        )
        control, guided = pages[-1]["passes"]
        self.assertEqual(control[0], guided[0])
        for name, pair in zip(("control", "guided"), (control, guided)):
            joins = records[name]["10"]["neighbors"]
            self.assertEqual(joins["both_unique_possible"], denominator)
            self.assertEqual(joins["both_unique_correct"], pair[1]["correct"])
            self.assertEqual(pair[1]["path"], str(ROOT / name / "1"))

    def test_tentative_reading_joins_distant_pieces(self):
        row = read("wood.json")[0]
        centers = scatter(np.random.default_rng(row["seed"]))
        order, _ = load_layout(ROOT / "guided/1/answer.csv", centers)
        dest = np.array([(60, 118), (60, 119), (59, 119)])
        source = order[dest[:, 1] * WIDTH + dest[:, 0]]
        xy = np.column_stack((source % WIDTH, source // WIDTH))
        np.testing.assert_array_equal(xy, [[30, 45], [137, 224], [29, 46]])
        self.assertTrue((np.abs(np.diff(xy, axis=0)).sum(axis=1) > 1).all())
