"""Check clipped paths and run a separate post-cut rigid-body sensitivity test."""

from collections import Counter
from math import prod

from ..simulation import DT, Cut, simulate
from ..size_ladder.evaluate import dump
from .cutters import A4, CUTS, ROOT, pieces


def geometry(cut, alternate):
    parts = list(pieces(cut, alternate))
    counts = Counter((w, h) for x, y, w, h in parts)
    area = sum(w * h * n for (w, h), n in counts.items())
    if area != prod(A4):
        raise ValueError("Paper area changed")
    return {
        "count": len(parts),
        "clipped": len(parts) - counts[cut.steps],
        "area_mm2": area // 1000000,
        "sizes_um": [
            {"w": w, "h": h, "count": n} for (w, h), n in sorted(counts.items())
        ],
    }


def drops(cutter):
    """Drop the same stratified set of 48 independent boxes per shape at two timesteps."""
    sizes = sorted(
        {
            (w, h)
            for alternate in (False, True)
            for x, y, w, h in pieces(cutter, alternate)
        }
    )
    trials = []
    for w, h in sizes:
        sample = [Cut(0, 0, 0, w / 1000, h / 1000)] * 48
        for dt in (DT, DT / 2):
            _, _, stats = simulate(sample, 81965, dt)
            trials.append(
                {"width_um": w, "length_um": h, "dt": dt, "n": len(sample), **stats}
            )
    return trials


def main():
    rows = []
    for cut in CUTS:
        entry = {
            "sku": cut.sku,
            "aligned": geometry(cut, False),
            "alternate": geometry(cut, True),
        }
        if cut.level == 7:
            entry["drops"] = drops(cut)
        rows.append(entry)
    dump(ROOT / "mechanics.json", rows)


if __name__ == "__main__":
    main()
