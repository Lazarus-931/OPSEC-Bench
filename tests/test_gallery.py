import base64
import csv
import hashlib
import json
import unittest
import zlib
from pathlib import Path

import numpy as np

from opsec_bench.commercial import cutters
from opsec_bench.gallery.api_study import audit, check_cases
from opsec_bench.gallery.assembler import assemble_chains
from opsec_bench.gallery.hosted import extract, make_request
from opsec_bench.gallery.prepare import MODELS, ROOT
from opsec_bench.gallery.report import TRIALS, aggregate, combine, encode
from opsec_bench.size_ladder.core import deal, decode


class GalleryTest(unittest.TestCase):
    def test_paired_full_factorial(self):
        cases = combine(TRIALS)
        summary = json.loads((ROOT / "summary.json").read_text())
        self.assertEqual(len(cases), 96)
        self.assertEqual(len(set(MODELS)), 9)
        self.assertEqual(len({c["sha256"] for c in cases}), 96)
        for name in (*MODELS, "random"):
            self.assertEqual(aggregate(cases, name), summary[name])
            for metric in ("joins", "exact"):
                s = summary[name][metric]
                self.assertAlmostEqual(np.mean(s["cells"]), s["mean"])
                np.testing.assert_allclose(np.mean(s["cells"], axis=0), s["sizes"])
                np.testing.assert_allclose(np.mean(s["cells"], axis=1), s["pages"])
        for name in MODELS:
            timing = json.loads((ROOT / name / "time.json").read_text())
            self.assertLessEqual(timing["solver.py"], timing["elapsed"])
            self.assertLessEqual(timing["elapsed"], 240)
        with (ROOT / "scores.csv").open() as stream:
            self.assertEqual(len(list(csv.DictReader(stream))), 960)

    def test_preview_indices_represent_all_configurations(self):
        n = max(int(np.prod(c.grid)) for c in cutters.CUTS)
        ids = np.arange(-n, n + 1)
        raw = zlib.decompress(base64.b64decode(encode(ids)))
        np.testing.assert_array_equal(np.frombuffer(raw, "<i2"), ids)
        with self.assertRaises(ValueError):
            encode(np.array([32768]))

    def test_no_automatic_code_repair(self):
        bad = "def solve(x)\n"
        self.assertEqual(extract("```python\n" + bad + "```"), bad)
        self.assertEqual(extract(""), "\n")
        self.assertEqual(
            extract("prose\n```\nprint(0)\n```"), "prose\n```\nprint(0)\n```\n"
        )
        price = {"prompt": "0.000008", "completion": "0.00004"}
        request = make_request("provider/variant", price, "problem")
        self.assertEqual(
            request["provider"]["max_price"],
            {"prompt": 8, "completion": 40, "request": 0},
        )
        self.assertFalse(request["provider"]["allow_fallbacks"])
        self.assertEqual(request["max_tokens"], 16000)

    def test_same_task_has_no_evaluation_names(self):
        for path in [ROOT / "TASK.md", Path("evidence/hosted/TASK.md")]:
            prompt = path.read_text().lower()
            for word in [
                "declaration",
                "tomato",
                "1099",
                "wanda",
                "hedden",
                "independence",
                "seed_offset",
                "67193451",
            ]:
                self.assertNotIn(word, prompt)
            shapes = [
                list(map(int, line.split()))
                for line in prompt.splitlines()
                if line.strip() and line.strip()[0].isdigit()
            ]
            self.assertEqual(
                shapes, [[*c.grid[::-1], *c.pixels[::-1]] for c in cutters.CUTS]
            )

    def test_assembled_strips_use_turned_faces_once(self):
        rng = np.random.default_rng(41)
        tiles = rng.integers(0, 256, (18, 50, 10, 3), dtype=np.uint8)
        tiles[1:, :, 0] = tiles[:-1, :, -1]

        def metric(a, b):
            return np.mean((a[:, :, 0] - b[:, :, 0]) ** 2, axis=1)

        for repeat in range(3):
            observed, source = deal(tiles, 12, 5, repeat)
            board = assemble_chains(observed, 1, 18, metric)
            answer = decode(board, source, (1, 18)).ravel()
            target = np.arange(1, 19)
            self.assertTrue(
                np.array_equal(answer, target) or np.array_equal(answer, -target[::-1])
            )
        white = np.full_like(tiles, 255)
        np.testing.assert_array_equal(
            assemble_chains(white, 3, 6, metric), target.reshape(3, 6)
        )
        for value in (np.nan, -1.0, np.inf):
            with self.assertRaises(ValueError):
                assemble_chains(
                    tiles, 3, 6, lambda a, b, value=value: np.full(len(a), value)
                )

    def test_enrollment_and_collection(self):
        expected = {"openai/" + m for m in MODELS} | {
            "google/gemini-4-neon",
            "anthropic/claude-fable-5.2",
            "deepseek/deepseek-v4.1-flash-1214",
            "deepseek/deepseek-v4-pro-0813",
        }
        for name, tokens, effort in [
            ("hosted", 16000, "medium"),
            ("low", 10000, "low"),
            ("edge", 4096, "low"),
        ]:
            root = Path("evidence") / name
            records = json.loads((root / "requests.json").read_text())
            prompt = (
                root.parent / ("edge" if name == "edge" else "hosted") / "TASK.md"
            ).read_text()
            self.assertEqual(len(records), len(expected))
            self.assertEqual({r["model"] for r in records}, expected)
            hashes = {}
            for r in records:
                self.assertEqual(r["messages"], [{"role": "user", "content": prompt}])
                self.assertEqual(r["max_tokens"], tokens)
                self.assertEqual(r["reasoning"], {"effort": effort, "exclude": True})
                self.assertFalse(r["provider"]["allow_fallbacks"])
                hashes[r["model"]] = hashlib.sha256(
                    json.dumps(r, sort_keys=True).encode()
                ).hexdigest()
            rejected = set()
            for rejection in json.loads((root / "rejections.json").read_text()):
                self.assertEqual(rejection["status"], "http_error")
                self.assertEqual(rejection["code"], 402)
                self.assertEqual(
                    rejection["sha256_request"], hashes[rejection["requested"]]
                )
                rejected.add(rejection["requested"].split("/")[-1])
            missing = set(json.loads((root / "unavailable.json").read_text()))
            self.assertTrue(missing <= rejected)
            if name != "hosted":
                self.assertFalse(missing)
            available = {r.split("/")[-1] for r in expected} - missing
            if name == "edge":
                available.add("mse")
            self.assertEqual(
                available,
                {p.name for p in (root / "submissions").iterdir() if p.is_dir()},
            )
            for model in available:
                receipt = audit(model, root)
                if model != "mse":
                    self.assertEqual(receipt["status"], "returned")
                    if (
                        not (root / "submissions" / model / "response.txt")
                        .stat()
                        .st_size
                    ):
                        self.assertEqual(receipt["finish"], "length")

    def test_published_indices_and_downloads(self):
        for name in ("gallery", "hosted", "low", "edge"):
            root = Path("evidence") / name
            payload = (
                (root / "index.js")
                .read_text()
                .removeprefix("const " + name + "Data=")
                .removesuffix(";\n")
            )
            index = json.loads(payload)
            check_cases(index)
            summary = json.loads((root / "summary.json").read_text())
            self.assertEqual(summary, index["summary"])
            known = set()
            for scores in (root / "trials").glob("*/scores.json"):
                data = json.loads(scores.read_text())
                check_cases(data)
                self.assertFalse(known.intersection(data["solvers"]))
                known.update(data["solvers"])
                for row, shown in zip(data["cases"], index["cases"], strict=True):
                    for m, stats in row["results"].items():
                        self.assertEqual(
                            stats, {k: shown["results"][m][k] for k in stats}
                        )
            self.assertEqual(known, set(index["models"]))
            self.assertEqual(known | {"random"}, set(summary))
            for m in summary:
                self.assertEqual(aggregate(index["cases"], m), summary[m])
            with (root / "scores.csv").open() as stream:
                rows = list(csv.DictReader(stream))
            self.assertEqual(len(rows), 96 * len(summary))
            grouped = {r["sha256"]: r["results"] for r in index["cases"]}
            self.assertEqual(
                len({(r["input_sha256"], r["solver"]) for r in rows}), len(rows)
            )
            for row in rows:
                r = grouped[row["input_sha256"]][row["solver"]]
                self.assertEqual(row["status"], r.get("status", "valid"))
                self.assertAlmostEqual(
                    float(row["join_recall"]), r["joins"] / r["possible"]
                )
                self.assertAlmostEqual(
                    float(row["exact_rate"]), r["exact"] / r["distinct"]
                )
                if row["status"] != "valid":
                    self.assertEqual(r["placed"], 0)

    def test_diagnostic_stays_separate(self):
        from opsec_bench.gallery.direction import ORIGINAL, REVISION, revision

        root = Path("evidence/direction")
        score = json.loads((root / "summary.json").read_text())
        official = json.loads(Path("evidence/low/summary.json").read_text())
        self.assertEqual(score[ORIGINAL], official[ORIGINAL])
        self.assertNotIn(REVISION, official)
        self.assertEqual((root / REVISION / "solver.py").read_text(), revision()[1])
        data = json.loads((root / "trials" / "scores.json").read_text())
        check_cases(data)
        self.assertEqual(aggregate(data["cases"], REVISION), score[REVISION])
        timeouts = {
            (r["key"], m)
            for p in Path("evidence/low/trials").glob("*/scores.json")
            for r in json.loads(p.read_text())["cases"]
            for m, d in r["results"].items()
            if d.get("status") == "timeout"
        }
        serial = json.loads(Path("evidence/low/serial.json").read_text())
        self.assertEqual(
            timeouts, {(k, m) for k, group in serial.items() for m in group}
        )
