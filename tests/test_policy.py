import hashlib
import json
import unittest
from pathlib import Path

import numpy as np

from opsec_bench.mini import TEST, TRAIN, exhaustive, generate, letters, policy, puzzle
from opsec_bench.router import allowed, parse, prompt, zero_price


class PolicyTest(unittest.TestCase):
    def test_disjoint_sources(self):
        train_pages = {puzzle(i)[1][0] for i in TRAIN}
        test_pages = {puzzle(i)[1][0] for i in TEST}
        self.assertFalse(train_pages & test_pages)

    def test_episode_replay(self):
        first = generate(8000)
        repeat = generate(8000)
        self.assertEqual(first.truth, repeat.truth)
        np.testing.assert_array_equal(first.costs, repeat.costs)
        self.assertEqual(first.rewards(first.truth).sum(), 7)
        with self.assertRaises(ValueError):
            first.rewards([0] * 8)
        wrong = (0, *reversed(first.truth[1:]))
        self.assertEqual(first.rewards(wrong).sum(), 0)
        for guess in (policy(first.costs, [1, 0, 0])[0], exhaustive(first.costs)):
            self.assertEqual(guess[0], 0)
            self.assertEqual(set(guess), set(range(8)))

    def test_no_answer_in_prompt_and_log_replays(self):
        entry = json.loads(Path("evidence/router.json").read_text())
        ep = generate(entry["seed"])
        text = prompt(ep.costs)
        self.assertNotIn(letters(ep.truth), text)
        self.assertEqual(
            hashlib.sha256(text.encode()).hexdigest(), entry["prompt_sha256"]
        )
        self.assertEqual(
            ep.rewards(parse(entry["order"])).sum(), entry["correct_joins"]
        )
        self.assertEqual(entry["usage"]["cost"], 0)

    def test_text_and_price_filters(self):
        data = {
            "id": "example/model:free",
            "pricing": {"prompt": "0", "completion": "0"},
            "architecture": {
                "input_modalities": ["text"],
                "output_modalities": ["text"],
            },
        }
        self.assertTrue(allowed(data))
        self.assertTrue(zero_price(data))
        data["pricing"]["request"] = "0.01"
        self.assertFalse(zero_price(data))
        data["architecture"]["output_modalities"] = ["image"]
        self.assertFalse(allowed(data))

    def test_output_validation(self):
        self.assertEqual(parse("a, b,c,d,e,f,g,h"), tuple(range(8)))
        for text in ("ABCDEFGG", "BCDEFGHA", "ABCDEFG", "A1234567", "Result ABCDEFGH"):
            with self.assertRaises(ValueError):
                parse(text)
