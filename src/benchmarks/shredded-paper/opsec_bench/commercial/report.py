"""Recount placements from the source side and export the offline viewer."""

import hashlib
import json
from contextlib import ExitStack
from math import prod

import numpy as np
from PIL import Image

from ..size_ladder.core import MODELS, REPEATS, deal, decode, distinct
from ..size_ladder.evaluate import dump
from ..size_ladder.report import encode
from .cutters import A4, CUTS, PRINTS, ROOT, SEED_OFFSET, sheet, split

TRIALS = ROOT / "trials"


def recount(layout, eligible):
    """Find each true pair in the submission by looking up both endpoint positions."""
    rows, cols = layout.shape
    pos = np.full((layout.size, 2), -2)
    sign = np.zeros(layout.size, dtype=int)
    y, x = np.nonzero(layout)
    ids = np.abs(layout[y, x]) - 1
    if len(np.unique(ids)) != len(ids):
        raise ValueError("Duplicate fragment")
    pos[ids] = np.column_stack((y, x))
    sign[ids] = np.sign(layout[y, x])
    mask = eligible.reshape(rows, cols)
    recovered = possible = 0
    for step, di, dj in [(1, 0, 1), (cols, 1, 0)]:
        i, j = np.nonzero(mask[: rows - di, : cols - dj] & mask[di:, dj:])
        a = i * cols + j
        b = a + step
        found = (sign[a] != 0) & (sign[a] == sign[b])
        delta = pos[b] - pos[a]
        recovered += int(
            (
                found & (delta[:, 0] == di * sign[a]) & (delta[:, 1] == dj * sign[a])
            ).sum()
        )
        possible += len(a)
    exact = np.count_nonzero(
        eligible.ravel()
        & (sign == 1)
        & (pos[:, 0] * cols + pos[:, 1] == np.arange(layout.size))
    )
    return recovered, possible, int(exact)


def rates(cases, m):
    results = [row["results"][m] for row in cases]

    def fractions(hits, total):
        return np.array([r[hits] / r[total] for r in results]).reshape(
            len(PRINTS), len(CUTS), REPEATS
        )

    joins = fractions("joins", "possible")
    exact = fractions("exact", "distinct")
    full = fractions("full_joins", "full_possible")
    valid = np.array([r.get("status", "valid") == "valid" for r in results]).reshape(
        joins.shape
    )
    return {
        "joins": joins.mean((0, 2)).tolist(),
        "exact": exact.mean((0, 2)).tolist(),
        "failures": (~valid).sum((0, 2)).tolist(),
        "mean_joins": float(joins.mean()),
        "mean_exact": float(exact.mean()),
        "without_clipped_pairs": float(full.mean()),
        "by_page": joins.mean((1, 2)).tolist(),
        "omit_one_page": [
            float(np.delete(joins, p, axis=0).mean()) for p in range(len(PRINTS))
        ],
        "perfect_joins": int((joins == 1).sum()),
        "perfect_exact": int((exact == 1).sum()),
    }


def inspect(archives, cases):
    seen = set()
    for p, name in enumerate(PRINTS):
        pixels = sheet(name)
        for i, cut in enumerate(CUTS):
            tiles, shape = split(pixels, cut)
            if cut.width % 100:
                w, h = cut.pixels
                full = (
                    tiles.reshape(*shape, h, w, 3)
                    .transpose(0, 2, 1, 3, 4)
                    .reshape(shape[0] * h, shape[1] * w, 3)
                )
                Image.fromarray(full[:2970, : round(A4[0] * w / cut.width)]).save(
                    ROOT / f"resampled-{p}.png"
                )
            unique = distinct(tiles)
            whole = unique.copy().reshape(shape)
            if A4[0] % cut.width:
                whole[:, -1] = False
            if cut.pitch and A4[1] % cut.pitch:
                whole[-1, :] = False
            for repeat in range(REPEATS):
                key = f"p{p}_c{i}_r{repeat}"
                sample = cases[(p * len(CUTS) + i) * REPEATS + repeat]
                observed, source = deal(tiles, p + SEED_OFFSET, i, repeat)
                sha = hashlib.sha256(observed).hexdigest()
                if sample["key"] != key or sha != sample["sha256"] or sha in seen:
                    raise ValueError("Input identity or freshness check failed")
                seen.add(sha)
                answers = {}
                for m, r in sample["results"].items():
                    layout = (
                        source.reshape(shape)
                        if m == "random"
                        else decode(archives[m][key], source, shape)
                    )
                    if recount(layout, unique) != (
                        r["joins"],
                        r["possible"],
                        r["exact"],
                    ):
                        raise ValueError(f"Independent count mismatch for {m} on {key}")
                    r["full_joins"], r["full_possible"], _ = recount(layout, whole)
                    answers[m] = encode(layout)
                yield {"key": key, **answers}


def main():
    cases = json.loads((TRIALS / "scores.json").read_text())["cases"]
    if len(cases) != len(PRINTS) * len(CUTS) * REPEATS:
        raise ValueError("Missing trials")
    with ExitStack() as stack:
        archives = {
            m: stack.enter_context(np.load(TRIALS / f"{m}.npz", allow_pickle=False))
            for m in MODELS
        }
        previews = list(inspect(archives, cases))
    summary = {m: rates(cases, m) for m in (*MODELS, "random")}
    dump(ROOT / "summary.json", summary)
    sources = json.loads((ROOT / "references.json").read_text())
    geometry = json.loads((ROOT / "mechanics.json").read_text())
    products = []
    for i, cut in enumerate(CUTS):
        ref = sources["products"][i]
        mech = geometry[i]
        if (
            cut.sku != mech["sku"]
            or cut.sku != ref["sku"]
            or prod(cut.grid) != mech["aligned"]["count"]
        ):
            raise ValueError("Cutter metadata differs")
        products.append(
            {
                "model": cut.model,
                "sku": cut.sku,
                "level": cut.level,
                "listing": cut.listing,
                "manual": sources["references"][ref["manual"]]["url"]
                + f"#page={ref['page']}",
                "mm": [d / 1000 for d in cut.steps],
                "strip": cut.pitch is None,
                "grid": cut.grid,
                "pixels": cut.pixels,
                "resampled": bool(cut.width % 100),
                "clipped": mech["aligned"]["clipped"],
                "offsetCount": mech["alternate"]["count"],
            }
        )
    data = {
        "products": products,
        "pages": PRINTS,
        "models": MODELS,
        "summary": summary,
        "sources": list(sources["publications"].values()),
        "rows": cases,
        "boards": previews,
    }
    (ROOT / "viewer.js").write_text(
        "const market = " + json.dumps(data, separators=(",", ":")) + ";\n"
    )


if __name__ == "__main__":
    main()
