import ast
import json
import unittest
from pathlib import Path

import numpy as np

from opsec_bench.assemble import alternatives, groups, pack
from opsec_bench.audit_tools import recall
from opsec_bench.challenge import WIDTH, N
from opsec_bench.inventory import inventory
from opsec_bench.neighbors import strips
from opsec_bench.optics import extract
from opsec_bench.tool_report import report


class ObservationTest(unittest.TestCase):
    def test_no_private_imports(self):
        for name in ("optics", "neighbors", "inventory", "assemble"):
            source = Path(f"opsec_bench/{name}.py").read_text()
            for node in ast.walk(ast.parse(source)):
                if isinstance(node, ast.ImportFrom):
                    self.assertEqual(node.level, 0)
                    modules = [node.module]
                elif isinstance(node, ast.Import):
                    modules = [a.name for a in node.names]
                else:
                    continue
                for module in modules:
                    self.assertIn(
                        module.split(".")[0],
                        {
                            "argparse",
                            "functools",
                            "pathlib",
                            "csv",
                            "json",
                            "numpy",
                            "PIL",
                            "scipy",
                        },
                    )

    def test_only_pixels_and_unordered_headings(self):
        board = np.full((90, 100, 3), [112, 63, 35], dtype=np.uint8)
        y, x = np.mgrid[-8:9, -8:9]
        truth = [(65, 35, 43.5), (20, 60, -17.2)]
        for u, v, t in truth:
            axis = (x + 1j * y) * np.exp(-1j * np.radians(t))
            mask = np.maximum(abs(axis.real), abs(axis.imag)) < 6
            board[v + y[mask], u + x[mask]] = [245, 245, 245]
        centers, cw, tiles = extract(board)
        np.testing.assert_array_equal(centers, np.asarray(truth)[:, :2])
        self.assertTrue(np.all(tiles == 245))
        self.assertTrue(np.all(abs((cw + np.asarray(truth)[:, 2] + 45) % 90 - 45) < 10))
        with self.assertRaises(ValueError):
            extract(np.full_like(board, [110, 70, 40]))

    def test_internal_labels_are_opposite_sides_of_the_same_cut(self):
        tile = np.arange(144).reshape(1, 12, 12, 1).repeat(3, axis=-1)
        ids, edges = strips(tile, True)
        self.assertEqual(len(ids), 4)
        np.testing.assert_array_equal(edges[0, 0], tile[0, 6])
        np.testing.assert_array_equal(edges[2, 0, ::-1], tile[0, 5])

    def test_order_free_inventory(self):
        tiles = np.zeros((4, 12, 12, 3), np.uint8)
        tiles[1:3, :6] = 255
        a = inventory(tiles)
        self.assertEqual(inventory(np.rot90(tiles[::-1], axes=(1, 2))), a)
        self.assertEqual(a[0]["solid_squares"], 2)
        self.assertEqual(a[0]["through_runs_by_width_px"][5], 2)


class JoinTest(unittest.TestCase):
    def test_group_offsets_and_no_collision(self):
        parts = groups(4, [(1, 7), (5, 11), (1, 15)])
        self.assertEqual(len(parts), 1)
        self.assertEqual(set(parts[0]), {0, 1, 2})
        board, rot = pack(parts, width=3, height=1)
        np.testing.assert_array_equal(board, [[0, 1, 2]])
        self.assertTrue(np.all(rot == 0))

    def test_neighbor_coverage_is_undirected_and_uses_rotation(self):
        src = np.arange(N)
        turns = np.zeros(N, dtype=int)
        unique = np.ones(N, dtype=bool)
        turns[1] = 1
        links = np.array([1, 4, 2])
        reverse = np.array([[4], [1], [4 * WIDTH]])
        self.assertEqual(recall(links, reverse, src, turns, unique), 2)
        unique[1] = False
        self.assertEqual(recall(links, reverse, src, turns, unique), 1)
        reverse[-1] = 4 * WIDTH + 1
        self.assertEqual(recall(links, reverse, src, turns, unique), 0)


class RecordsTest(unittest.TestCase):
    def test_recomputed_report_matches_offline_viewer(self):
        scores = report()
        archived = Path("evidence/tools/scores.js").read_text()
        self.assertEqual(
            archived, "const experiments = " + json.dumps(scores, indent=2) + ";\n"
        )
        for name, denominator in (("main", 29918), ("records", 37287)):
            for row in scores[name]:
                self.assertEqual(row["possible"], denominator)
                self.assertLessEqual(row["total"], denominator)
                for point in row["points"]:
                    if "base" in point:
                        root = Path(point["base"])
                        self.assertTrue((root / "scored.png").is_file())
                        with (root / "answer.csv").open() as submission:
                            self.assertEqual(next(submission).strip(), "u,v,x,y,cw")
                            self.assertEqual(
                                sum(1 for line in submission if line.strip()),
                                point["placed"],
                            )

    def test_competition_preserves_edges_and_returns_no_hidden_positions(self):
        ids = np.arange(6) * 4
        partners = np.stack([np.roll(ids, i) for i in (1, 2, 3)], axis=1)
        scores = np.tile([1.0, 0.0, -1.0], (len(ids), 1))
        pairs = list(alternatives({"edge": ids, "other": partners, "learned": scores}))
        self.assertEqual(
            set(pairs), {(a, b) for a, row in zip(ids, partners) for b in row}
        )

    def test_renamed_input_manifest(self):
        images = json.loads(Path("evidence/wood.json").read_text())
        records = json.loads(Path("evidence/tools/rename_check.json").read_text())
        self.assertEqual(len(records), len(images))
        for row, image in zip(records, images):
            self.assertNotEqual(row["image"], row["renamed_to"])
            self.assertEqual(row["input_sha256"], image["sha256"])
            self.assertEqual(
                set(row["matched_sha256"]),
                {"lenses", "edges", "inventory", "groups/raw", "groups/learned"},
            )
