"""Cross-check the analytical cutter against a discrete rotary feed model."""

import json
import math
from pathlib import Path

import numpy as np

from .simulation import PROFILES, check_partition, cut_page, drop


def roller_events(height, lane, profile, teeth, rpm, dt):
    _, interval, step = PROFILES[profile]
    rps = rpm / 60
    radius = teeth * interval / (2 * math.pi)
    feed_speed = 2 * math.pi * radius * rps
    if dt * feed_speed >= interval:
        raise ValueError("More than one tooth can cross the nip per tick")
    times = np.arange(math.ceil(height / (feed_speed * dt)) + 1) * dt
    rotations = times * rps
    phase = (lane * step / interval) % 1
    events = np.floor(rotations * teeth - phase + 1e-10)
    hits = np.flatnonzero(np.diff(events) > 0) + 1
    positions = times[hits] * feed_speed
    return positions[positions < height - 1e-9], dt * feed_speed


def validate():
    report = {}
    for name in PROFILES:
        cuts = list(cut_page(0, name))
        profile = check_partition(cuts, [(210, 297)], name)
        trials = []
        for teeth, rpm, dt in [(40, 60, 0.0001), (72, 110, 0.00005), (96, 90, 0.00005)]:
            num = 0
            error = 0
            expected = [[] for _ in range(210)]
            for c in cuts:
                if c.y > 0:
                    expected[int(c.x)].append(c.y)
            for lane, boundaries in enumerate(expected):
                positions, limit = roller_events(297, lane, name, teeth, rpm, dt)
                if len(positions) != len(boundaries):
                    raise ValueError("Cut count differs")
                num += len(boundaries)
                error = max(error, float(np.abs(positions - boundaries).max()))
            if error > limit + 1e-8:
                raise ValueError("Disagreement exceeds one tick")
            trials.append(
                {
                    "teeth": teeth,
                    "rpm": rpm,
                    "dt_s": dt,
                    "interior_crosscuts": num,
                    "max_disagreement_mm": round(error, 8),
                    "one_tick_mm": round(limit, 8),
                }
            )
        profile["synthetic_rotor_checks"] = trials
        _, r, v, _ = drop(1, 1, 16, np.random.default_rng(445), seconds=0.04)
        if not np.allclose(r @ r.transpose(0, 2, 1), np.eye(3), atol=1e-9):
            raise ValueError("Non-rigid transformation")
        profile["max_free_fall_speed_error_mm_s"] = float(
            np.max(np.abs(v - 9810 * 0.04))
        )
        if profile["max_free_fall_speed_error_mm_s"] > 1e-6:
            raise ValueError("Incorrect physical units")
        report[name] = profile
    return report


if __name__ == "__main__":
    result = validate()
    Path("evidence").mkdir(exist_ok=True)
    Path("evidence/kinematics.json").write_text(json.dumps(result, indent=2) + "\n")
    print(result)
