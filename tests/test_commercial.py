import hashlib
import json
import unittest
from itertools import groupby
from math import prod

import numpy as np
from PIL import Image
from pypdf import PdfReader

from opsec_bench.commercial.cutters import (
    A4,
    CUTS,
    PRINTS,
    ROOT,
    SEED_OFFSET,
    pieces,
    sheet,
    split,
)
from opsec_bench.commercial.documents import SOURCES
from opsec_bench.commercial.mechanics import geometry
from opsec_bench.commercial.report import TRIALS, recount
from opsec_bench.size_ladder.core import MODELS, REPEATS, deal, decode, score
from opsec_bench.size_ladder.core import ROOT as ORIGINAL


class CutterTest(unittest.TestCase):
    def test_every_lane_tiles_the_sheet_in_both_phases(self):
        records = json.loads((ROOT / "mechanics.json").read_text())
        for cut, row in zip(CUTS, records, strict=True):
            self.assertEqual(row["sku"], cut.sku)
            for alternate in (False, True):
                self.assertEqual(
                    geometry(cut, alternate),
                    row["alternate" if alternate else "aligned"],
                )
                right = 0
                for left, lane in groupby(pieces(cut, alternate), lambda rect: rect[0]):
                    self.assertEqual(left, right)
                    bottom = 0
                    for x, y, w, h in lane:
                        self.assertEqual(y, bottom)
                        self.assertTrue(0 < w <= cut.width and 0 < h <= cut.steps[1])
                        bottom = y + h
                        right = x + w
                    self.assertEqual(bottom, A4[1])
                self.assertEqual(right, A4[0])
        self.assertEqual(
            [prod(c.grid) for c in CUTS], [18, 37, 222, 432, 2220, 7290, 12600, 25500]
        )
        self.assertEqual(records[-1]["alternate"]["count"], 25650)

    def test_shuffle_round_trip_and_white_padding(self):
        page = sheet(next(iter(PRINTS)))
        for i, cut in enumerate(CUTS):
            tiles, shape = split(page, cut)
            h, w = tiles.shape[1:3]
            self.assertEqual((w, h), cut.pixels)
            obs, key = deal(tiles, SEED_OFFSET, i, 0)
            inverse = np.argsort(abs(key))
            upright = obs[inverse]
            turn = key[inverse] < 0
            upright[turn] = upright[turn, ::-1, ::-1]
            joined = (
                upright.reshape(*shape, h, w, 3)
                .transpose(0, 2, 1, 3, 4)
                .reshape(shape[0] * h, shape[1] * w, 3)
            )
            target = page
            if cut.width == 780:
                with Image.open(ROOT / "resampled-0.png") as reference:
                    target = np.asarray(reference)
                    self.assertEqual(reference.width, 2154)
            self.assertTrue(np.array_equal(joined[:2970, : target.shape[1]], target))
            self.assertTrue((joined[2970:] == 255).all())
            self.assertTrue((joined[:, target.shape[1] :] == 255).all())

    def test_oracle_half_turn_and_gaps(self):
        for shape in ((1, 18), (3, 9), (27, 270)):
            n = prod(shape)
            truth = np.arange(1, n + 1).reshape(shape)
            mask = np.ones(n, dtype=bool)
            mask[0] = False
            source = np.arange(1, n + 1)
            for layout in (truth, -truth[::-1, ::-1], truth * (truth % 2), truth * 0):
                result = score(layout, source, mask, shape)
                self.assertEqual(
                    recount(layout, mask),
                    (result["joins"], result["possible"], result["exact"]),
                )
            result = score(-truth[::-1, ::-1], source, mask, shape)
            self.assertEqual(result["exact"], 0)
            self.assertEqual(result["joins"], result["possible"])
            with self.assertRaises(ValueError):
                decode(np.ones(shape, dtype=int), source, shape)


class CommercialEvidenceTest(unittest.TestCase):
    def test_pinned_documents_and_flattened_form(self):
        manifest = json.loads((ROOT / "references.json").read_text())
        for name, digest in manifest["fixtures"].items():
            self.assertEqual(
                hashlib.sha256((ROOT / "documents" / name).read_bytes()).hexdigest(),
                digest,
            )
        for name, (_, digest) in SOURCES.items():
            if name != "gao":
                self.assertEqual(
                    hashlib.sha256(
                        (ROOT / "originals" / f"{name}.pdf").read_bytes()
                    ).hexdigest(),
                    digest,
                )
        form = PdfReader(ROOT / "documents" / "void.pdf")
        self.assertEqual(len(form.pages), 1)
        self.assertFalse(form.get_fields())
        self.assertFalse(form.pages[0].get("/Annots"))
        text = form.pages[0].extract_text()
        for field in (
            "Piper Imaginary",
            "000-00-0000",
            "8,406.35",
            "NOT FOR FILING",
            "1099-NEC",
        ):
            self.assertIn(field, text)

    def test_all_inputs_and_failures_are_accounted_for(self):
        data = json.loads((TRIALS / "scores.json").read_text())
        prior = json.loads((ORIGINAL / "trials" / "scores.json").read_text())
        self.assertEqual(data["solvers"], prior["solvers"])
        summary = json.loads((ROOT / "summary.json").read_text())
        rows = data["cases"]
        expected = len(CUTS) * REPEATS * len(PRINTS)
        self.assertEqual(len(rows), expected)
        self.assertEqual(len({r["sha256"] for r in rows}), expected)
        for model in (*MODELS, "random"):
            results = [r["results"][model] for r in rows]
            for r in results:
                if r.get("status", "valid") != "valid":
                    self.assertEqual((r["placed"], r["joins"], r["exact"]), (0, 0, 0))
            for k, d in (("joins", "possible"), ("exact", "distinct")):
                rates = [r[k] / r[d] for r in results]
                self.assertAlmostEqual(
                    sum(rates) / expected, summary[model]["mean_" + k]
                )
