"""Replay the public helpers with renamed inputs in a fresh workspace."""

import argparse
import hashlib
import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def replay(inputs):
    expected = json.loads(Path("evidence/tools/rename_check.json").read_text())
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        (root / "input").mkdir()
        for row in expected:
            image = inputs / f"{row['image']}.png"
            if digest(image) != row["input_sha256"]:
                raise ValueError("Unexpected observation")
            shutil.copyfile(image, root / "input" / f"{row['renamed_to']}.png")
        for tool, arguments in [
            ("optics", ["input", "lenses"]),
            ("neighbors", ["lenses", "edges"]),
            ("inventory", ["lenses", "inventory"]),
            ("assemble", ["lenses", "edges", "groups"]),
        ]:
            script = tool + ".py"
            shutil.copyfile(Path(__file__).with_name(script), root / script)
            subprocess.run(
                [sys.executable, "-I", script, *arguments], cwd=root, check=True
            )
        for row in expected:
            stem = str(row["renamed_to"])
            for key, sha in row["matched_sha256"].items():
                if key.startswith("groups/"):
                    path = root / key / stem / "answer.csv"
                else:
                    path = (
                        root
                        / key
                        / (stem + (".json" if key == "inventory" else ".npz"))
                    )
                if digest(path) != sha:
                    raise ValueError(
                        f"Output differs from the pinned arm64 run: {key}, page {row['image']}"
                    )
    print("Matched all pinned public helper outputs")


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("inputs", type=Path)
    replay(cli.parse_args().inputs)
