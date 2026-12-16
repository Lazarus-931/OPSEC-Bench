import base64
import csv
import json
import unittest
import zlib
from contextlib import ExitStack
from pathlib import Path

import numpy as np

from opsec_bench.collection import pages
from opsec_bench.collection.bundle import BASE, assets
from opsec_bench.collection.evaluate import MODELS, ROOT, verify_programs
from opsec_bench.collection.publish import (
    ENTRIES,
    PAPERS,
    aggregate,
    combine,
    load,
    metadata,
)
from opsec_bench.commercial import cutters
from opsec_bench.size_ladder.core import REPEATS, decode


class CollectionTest(unittest.TestCase):
    def test_roster_and_papers(self):
        verify_programs()
        self.assertEqual(len(PAPERS), 10)
        self.assertEqual(len(set(MODELS)), 15)
        self.assertTrue({"claude-opus-5.5", "claude-fable-5.2", "mse"} <= set(MODELS))
        for name, data in zip(PAPERS, metadata()["papers"], strict=True):
            img = pages.sheet(name)
            self.assertEqual(img.shape, (2970, 2100, 3))
            self.assertTrue(Path(data["resampled"]).is_file())

    def test_paired_exports(self):
        with ExitStack() as stack:
            raw, _ = combine(stack)
        ordered = [
            raw[f"p{i}_c{j}_r{r}"]
            for i in range(len(PAPERS))
            for j in range(len(cutters.CUTS))
            for r in range(REPEATS)
        ]
        self.assertEqual(len(ordered), 240)
        self.assertEqual(len({r["sha256"] for r in ordered}), 240)
        summary = load(ROOT / "summary.json")
        for model in ENTRIES:
            self.assertEqual(aggregate(ordered, model), summary[model])
        with (ROOT / "scores.csv").open() as stream:
            records = list(csv.DictReader(stream))
        self.assertEqual(len(records), 3840)
        self.assertEqual(len({(r["solver"], r["input_sha256"]) for r in records}), 3840)
        data = {r["sha256"]: r["results"] for r in ordered}
        for r in records:
            s = data[r["input_sha256"]][r["solver"]]
            self.assertAlmostEqual(float(r["join_recall"]), s["joins"] / s["possible"])
            self.assertAlmostEqual(float(r["exact_rate"]), s["exact"] / s["distinct"])
        payload = json.loads(
            (ROOT / "index.js")
            .read_text()
            .removeprefix("const study=")
            .removesuffix(";\n")
        )
        self.assertEqual(
            payload, {**json.loads(json.dumps(metadata())), "summary": summary}
        )

    def test_published_images_are_first_draws(self):
        with ExitStack() as stack:
            _, archives = combine(stack)
            for p in range(10):
                code = (ROOT / f"page-{p}.js").read_text()
                cells = json.loads(
                    code.removeprefix(f"placements[{p}]=").removesuffix(";\n")
                )
                for c, cut in enumerate(cutters.CUTS):
                    rows, cols = cut.grid[::-1]
                    order = pages_order(p, c, rows * cols)
                    for m in MODELS:
                        answer = archives[p >= pages.FIRST_PAGE, m][f"p{p}_c{c}_r0"]
                        encoded = zlib.decompress(base64.b64decode(cells[c][m]))
                        preview = np.frombuffer(encoded, dtype="<i2").reshape(
                            rows, cols
                        )
                        np.testing.assert_array_equal(
                            preview, decode(answer, order, (rows, cols))
                        )

    def test_bundle_files(self):
        for f in assets():
            self.assertFalse(f.is_absolute() or ".." in f.parts)
            self.assertTrue((BASE / f).is_file(), str(f))
        html = (BASE / "compare.html").read_text()
        self.assertIn("<title>OpSec-Bench</title>", html)
        self.assertIn('href="https://github.com/Lazarus-931/OPSEC-Bench"', html)
        for link in ("replay.html", "#table", 'id="turn"', 'id="mixed"'):
            self.assertNotIn(link, html)


def pages_order(page, cut, size):
    from opsec_bench.size_ladder.core import deal

    return deal(
        np.empty((size, 1, 1, 1), dtype=np.uint8), page + pages.SEED_OFFSET, cut, 0
    )[1]
