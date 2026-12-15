import hashlib
import json
import unittest
from pathlib import Path

import numpy as np

from opsec_bench.simulation import (
    PROFILES,
    Cut,
    check_partition,
    cut_page,
    drop,
    face_up,
    simulate,
)
from opsec_bench.validate import roller_events, validate


class GeometryTest(unittest.TestCase):
    def test_source_and_simulator_agree(self):
        refs = json.loads(Path("evidence/sources.json").read_text())
        for name in ("HDWR-N2205", "HDWR-N2205-PL"):
            self.assertEqual(refs[name]["paper_level"], "P-7")
            for w, h, _ in PROFILES.values():
                self.assertEqual([w, h], refs[name]["nominal_mm"])
                self.assertLessEqual(
                    w, refs["ISO-21964-2-preview"]["max_regular_width_mm"]
                )
                self.assertLessEqual(w * h, refs["ISO-21964-2-preview"]["max_area_mm2"])

    def test_sheet_totals_and_clipped_intervals(self):
        for name, n in [("n2205", 62370), ("stagger", 62538)]:
            cuts = list(cut_page(0, name))
            report = check_partition(cuts, [(210, 297)], name)
            self.assertEqual(report["area_mm2"], 62370)
            self.assertEqual(report["pieces"], n)
            self.assertEqual(report["max_area_mm2"], 1)
            self.assertTrue(all(0 < c.w <= 1 and 0 < c.h <= 1 for c in cuts))
        ends = [c.h for c in cut_page(0, "stagger", 2, 3) if c.x == 1]
        self.assertEqual(ends, [0.2, 1, 1, 0.8])

    def test_partition_detects_defects_even_when_total_area_matches(self):
        good = list(cut_page(0, "n2205", 2, 2))
        for bad in (
            good[:-1],
            good + good[:1],
            good[:3] + [good[1]],
            [Cut(0, 0, 0, 1.01, 1)],
            [Cut(0, 0, 0, 1, 5.01)],
            [Cut(0, 0, 0, 1, 2)],
            [Cut(-1, 0, 0, 1, 1)],
        ):
            with self.subTest(count=len(bad)), self.assertRaises(ValueError):
                check_partition(bad, [(2, 2)], "n2205")

    def test_discrete_feed(self):
        result = validate()
        for profile in result.values():
            for case in profile["synthetic_rotor_checks"]:
                self.assertLessEqual(case["max_disagreement_mm"], case["one_tick_mm"])
        with self.assertRaises(ValueError):
            roller_events(297, 0, "n2205", 80, 180, 0.1)

    def test_timestep_and_duration(self):
        for dt in (0.0002, 0.0001):
            _, rot, speed, history = drop(
                1, 1, 3, np.random.default_rng(19), record=True, seconds=0.04, dt=dt
            )
            self.assertEqual(len(history), 11)
            np.testing.assert_allclose(speed, 392.4, atol=1e-6)
            np.testing.assert_allclose(np.linalg.det(rot), 1)
            np.testing.assert_allclose(face_up(rot)[:, 2, 2], 1)
        with self.assertRaises(ValueError):
            drop(1, 1, 3, np.random.default_rng(19), seconds=0.12345)

    def test_saved_3d_run(self):
        poses = Path("evidence/n2205/private_poses.npy")
        run = json.loads(Path("evidence/physics.json").read_text())["profiles"]["n2205"]
        self.assertEqual(
            hashlib.sha256(poses.read_bytes()).hexdigest(), run["poses_sha256"]
        )
        raw = np.load(poses, allow_pickle=False)
        self.assertEqual(raw.shape, (62370, 12))
        self.assertTrue(np.isfinite(raw).all())
        np.testing.assert_allclose(
            np.linalg.det(raw[:, 3:].reshape(-1, 3, 3)), 1, atol=1e-8
        )
        xyz, r, _ = simulate(list(cut_page(0, "n2205", 1, 48)), run["seed"])
        np.testing.assert_allclose(
            raw[:48], np.column_stack([xyz, r.reshape(48, 9)]), atol=1e-7
        )
