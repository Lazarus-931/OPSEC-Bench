import base64
import csv
import hashlib
import json
import unittest
import zlib
from contextlib import ExitStack
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np

from opsec_bench.collection import pages
from opsec_bench.collection.bundle import BASE, assets, website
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
from opsec_bench.size_ladder.core import REPEATS, deal, decode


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
            payload,
            {
                **json.loads(json.dumps(metadata())),
                "summary": summary,
                "prompt": Path("evidence/edge/TASK.md").read_text(),
            },
        )

    def test_perfect_reconstructions_by_cut_type(self):
        cuts = {cut.sku: cut for cut in cutters.CUTS}
        participants = set(MODELS) - {"mse"}
        with (ROOT / "scores.csv").open() as stream:
            trials = [
                r for r in csv.DictReader(stream)
                if r["solver"] in participants and r["status"] == "valid"
            ]
        crosscuts = [r for r in trials if cuts[r["sku"]].pitch is not None]
        self.assertEqual(len({r["solver"] for r in crosscuts}), 13)
        self.assertEqual(len(crosscuts), 2340)
        perfect = [r for r in trials if int(r["exact"]) == int(r["distinct"])]
        self.assertTrue(perfect)
        self.assertTrue(all(cuts[r["sku"]].pitch is None for r in perfect))

    def test_published_images_are_first_draws(self):
        with ExitStack() as stack:
            _, archives = combine(stack)
            for p in range(10):
                code = (ROOT / f"page-{p}.js").read_text()
                cells = json.loads(
                    code.removeprefix(f"placements[{p}]=").removesuffix(";\n")
                )
                sheet = pages.sheet(PAPERS[p])
                for c, cut in enumerate(cutters.CUTS):
                    rows, cols = cut.grid[::-1]
                    tiles, _ = pages.split(sheet, cut)
                    observed, order = deal(tiles, p + pages.SEED_OFFSET, c, 0)
                    self.assertEqual(
                        hashlib.sha256(observed).hexdigest(), cells[c]["sha256"]
                    )
                    received = zlib.decompress(base64.b64decode(cells[c]["random"]))
                    np.testing.assert_array_equal(np.frombuffer(received, "<i2"), order)
                    self.check_candidate(cells[c]["pair"], observed)
                    for m in MODELS:
                        answer = archives[p >= pages.FIRST_PAGE, m][f"p{p}_c{c}_r0"]
                        encoded = zlib.decompress(base64.b64decode(cells[c][m]))
                        preview = np.frombuffer(encoded, dtype="<i2").reshape(
                            rows, cols
                        )
                        np.testing.assert_array_equal(
                            preview, decode(answer, order, (rows, cols))
                        )

    def check_candidate(self, pair, observed):
        height = observed.shape[1]
        values = np.frombuffer(base64.b64decode(pair["pixels"]), "<f4").reshape(
            height, 4
        )
        self.assertGreater(pair["batch"], 0)
        oriented = np.concatenate((observed[:, :, -2:], observed[:, ::-1, 1::-1]))
        edges = 1 - oriented.mean(axis=-1, dtype=np.float32) / 255
        active = edges[edges.max(axis=(1, 2)) > 0]
        np.testing.assert_array_equal(values[:, :2], active[0])
        self.assertTrue(
            np.any(np.all(active[:, ::-1, ::-1] == values[:, 2:], axis=(1, 2)))
        )

    def test_bundle_files(self):
        for f in assets():
            self.assertFalse(f.is_absolute() or ".." in f.parts)
            self.assertTrue((BASE / f).is_file(), str(f))
        html = (BASE / "compare.html").read_text()
        self.assertIn("<title>OpSec-Bench</title>", html)
        self.assertIn('href="https://github.com/Lazarus-931/OPSEC-Bench"', html)
        self.assertIn('rel="canonical" href="https://opsec-bench.pages.dev/"', html)
        self.assertIn('id="shreds"', html)
        self.assertLess(html.index('id="leaderboard"'), html.index('id="viewer"'))
        self.assertLess(html.index('id="data"'), html.index('id="details"'))
        self.assertIn("<summary>Prompt</summary>", html)
        for link in (
            "Copy link",
            'id="basis"',
            "Model response",
            "API receipt",
            ">Valid</th>",
            "replay.html",
            "#table",
            'id="turn"',
            'id="mixed"',
        ):
            self.assertNotIn(link, html)

    def test_site_export_is_public_only(self):
        for item in metadata()["models"].values():
            self.assertLessEqual(set(item), {"name", "control", "empty", "family"})
        with TemporaryDirectory() as root:
            target = Path(root) / "site"
            website(target)
            with self.assertRaises(FileExistsError):
                website(target)
            self.assertEqual(
                (target / "index.html").read_bytes(),
                (BASE / "compare.html").read_bytes(),
            )
            self.assertTrue((target / "404.html").is_file())
            for path in target.rglob("*"):
                if path.is_file():
                    self.assertFalse(
                        {"edge", "submissions", "trials", ".git", ".wrangler"}
                        & set(path.relative_to(target).parts)
                    )
                    self.assertNotIn(path.suffix, {".json", ".py", ".npz"})
            for name in ("index.html", "collection.js", "evidence/collection/index.js"):
                data = (target / name).read_text()
                for private in (
                    "receipt.json",
                    "response.txt",
                    "requests.json",
                    "/submissions/",
                    "prompt_tokens",
                    "completion_tokens",
                ):
                    self.assertNotIn(private, data)
