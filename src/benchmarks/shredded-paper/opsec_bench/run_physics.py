"""Produce inspectable physics evidence. No network or model calls."""

import hashlib
import json
import platform
import sys
from pathlib import Path

import mujoco
import numpy as np
import PIL

from . import simulation as sim


def evidence(target, seconds=sim.SECONDS):
    target.mkdir(parents=True, exist_ok=True)
    report = {
        "python": platform.python_version(),
        "platform": platform.machine(),
        "mujoco": mujoco.__version__,
        "numpy": np.__version__,
        "pillow": PIL.__version__,
        "dt_s": sim.DT,
        "duration_s": seconds,
        "flat_threshold": 0.999,
        "profiles": {},
    }
    profile, sizes, seed = "n2205", [(210, 297)], 516
    folder = target / profile
    folder.mkdir(exist_ok=True)
    cuts = list(sim.cut_page(0, profile))
    info = sim.check_partition(cuts, sizes, profile)
    info["seed"] = seed
    positions, rotations, info["settling"] = sim.simulate(cuts, seed, seconds=seconds)
    poses = np.column_stack([positions, rotations.reshape(-1, 9)])
    np.save(folder / "private_poses.npy", poses, allow_pickle=False)
    info["poses_sha256"] = hashlib.sha256(
        (folder / "private_poses.npy").read_bytes()
    ).hexdigest()
    orig = sim.DT
    ix = np.random.default_rng(seed + 1000).permutation(len(cuts))[:192]
    subset = [cuts[i] for i in ix]
    sample = {"n": len(subset), "seed": seed + 123, "sensitivity": {}}
    normals = []
    for dt in (orig, orig / 2):
        _, r, stats = sim.simulate(subset, seed + 123, dt=dt, seconds=seconds)
        normals.append(r[:, 2, 2])
        sample["sensitivity"][str(dt)] = stats
    a, b = normals
    common = (np.abs(a) > 0.999) & (np.abs(b) > 0.999)
    sample["flat_in_both"] = int(common.sum())
    sample["opposite_faces_when_flat"] = int(((a * b < 0) & common).sum())
    info["paired_sample"] = sample
    report["profiles"][profile] = info
    print(profile, info, flush=True)
    (target / "physics.json").write_text(json.dumps(report, indent=2) + "\n")


if __name__ == "__main__":
    evidence(
        Path(sys.argv[1] if len(sys.argv) > 1 else "evidence"),
        float(sys.argv[2]) if len(sys.argv) > 2 else sim.SECONDS,
    )
