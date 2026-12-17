"""Summarize matched observations, resampling whole source groups."""

import argparse
import csv
import json
from collections import defaultdict
from pathlib import Path

import numpy as np

from ..collection.publish import PAPERS
from ..commercial.cutters import CUTS
from .replay import ASTRA

SEED = 20261217
DRAWS = 50000


def read(path):
    with path.open() as data:
        return list(csv.DictReader(data))


def interval(clusters):
    """Paired ratio difference in percentage points, bootstrap at cluster level."""
    rng = np.random.default_rng(SEED)
    obs = np.asarray([clusters[k] for k in sorted(clusters)], float)
    if len(obs) < 2:
        return {}
    estimates = []
    for start in range(0, DRAWS, 1000):
        index = rng.integers(len(obs), size=(min(1000, DRAWS - start), len(obs)))
        num, den = obs[index].sum(axis=1).T
        estimates.extend(100 * num / den)
    q = np.percentile(estimates, [2.5, 5, 95, 97.5]).tolist()
    return {"ci90": q[1:3], "ci95": [q[0], q[3]], "clusters": len(obs)}


def rank_summary(rows, catalog):
    family = {c["id"]: min(c["id"], c["flip"] or c["id"]) for c in catalog}
    sets = defaultdict(list)
    for row in rows:
        kind = row["dataset"]
        sets["stagger" if kind.startswith("half") else kind, row["condition"]].append(
            row
        )
    out = []
    for (dataset, condition), group in sets.items():
        totals = {
            field: sum(int(r[field]) for r in group) for field in list(group[0])[5:]
        }
        chance = 0
        groups = set()
        clusters = defaultdict(lambda: np.zeros(2))
        for row in group:
            n = 2 * int(row["joins"])
            if not n:
                continue
            i = int(row["group"])
            groups.add(i)
            chance += n / int(row["candidates"])
            cluster = i if dataset == "scans" else family[i]
            clusters[cluster] += [int(row["astra"]) - int(row["pixel"]), n]
        total = totals["joins"] * 2
        out.append(
            dict(
                dataset=dataset,
                condition=condition,
                groups=len(groups),
                directions=total,
                chance=chance / total,
                delta_pp=(totals["astra"] - totals["pixel"]) * 100 / total,
                **totals,
                **interval(clusters),
            )
        )
    return out


def series(records, metric):
    num, den = ("joins", "possible") if metric == "joins" else ("exact", "distinct")
    return np.array([int(r[num]) / int(r[den]) for r in records])


def comparison(left, right, metric):
    a, b = series(left, metric), series(right, metric)
    delta = b - a
    clusters = defaultdict(lambda: np.zeros(2))
    for row, d in zip(left, delta, strict=True):
        clusters[row["document"]] += [d, 1]
    return dict(
        first=float(a.mean()),
        second=float(b.mean()),
        delta_pp=float(100 * delta.mean()),
        wins_first=int((delta < 0).sum()),
        ties=int((delta == 0).sum()),
        wins_second=int((delta > 0).sum()),
        perfect_first=int((a == 1).sum()),
        perfect_second=int((b == 1).sum()),
        **interval(clusters),
    )


def bench_summary(rows, overlap):
    by_hash = defaultdict(dict)
    for row in rows:
        slot = by_hash[row["input_sha256"]]
        if row["method"] in slot:
            raise ValueError("Duplicate solver input")
        slot[row["method"]] = row
    if len(by_hash) != 240 or any(
        set(m) != {"pixel", "astra", "full", "raw_swap", "norm_swap"}
        for m in by_hash.values()
    ):
        raise ValueError("Missing paired rows")
    joins = {r["input_sha256"]: r for r in overlap}
    if set(joins) != set(by_hash) or len(overlap) != 240:
        raise ValueError("Mismatched inputs")
    for key, rr in by_hash.items():
        r = joins[key]
        for rule in ("pixel", "astra"):
            if int(rr[rule]["joins"]) != int(r["both"]) + int(r["only_" + rule]):
                raise ValueError(key)
    sets = defaultdict(list)
    for key, method in by_hash.items():
        row = method["pixel"]
        cut = next(x for x in CUTS if x.sku == row["sku"])
        labels = [
            "all",
            "first4" if row["document"] in PAPERS[:4] else "next6",
            "strips" if cut.pitch is None else "crosscuts",
            cut.sku,
            row["document"],
        ]
        if cut.level == 7:
            labels.append("p7")
        for label in labels:
            sets[label].append(key)
    overall = {}
    for label, keys in sets.items():
        scores = {name: [by_hash[k][name] for k in keys] for name in by_hash[keys[0]]}
        current = {
            "n": len(keys),
            "overlap": {
                k: sum(int(joins[h][k]) for h in keys) for k in list(overlap[0])[1:]
            },
        }
        for a, b in [
            ("pixel", "astra"),
            ("raw_swap", "full"),
            ("norm_swap", "full"),
            ("pixel", "full"),
        ]:
            current[a + "_to_" + b] = {
                m: comparison(scores[a], scores[b], m) for m in ("joins", "exact")
            }
        overall[label] = current
    history = read(Path("evidence/hosted/scores.csv"))
    old = [r for r in history if r["solver"] == ASTRA]
    if len(old) != 96 or {r["input_sha256"] for r in old} != set(sets["first4"]):
        raise ValueError("History does not match")
    overall["first4"]["archived16k"] = {
        metric: float(np.mean([float(r[metric]) for r in old]))
        for metric in ("join_recall", "exact_rate")
    }
    return overall


def assembly_summary(rows, catalog):
    family = {c["id"]: min(c["id"], c["flip"] or c["id"]) for c in catalog}
    outputs = []
    for condition in ("panel", "panel_inset", "panel_slide"):
        metrics = {}
        clusters = defaultdict(lambda: np.zeros(2))
        for method in ("pixel", "astra"):
            group = [
                r for r in rows if r["condition"] == condition and r["method"] == method
            ]
            if len(group) != len(family) or len({r["panel"] for r in group}) != len(
                family
            ):
                raise ValueError("Panel coverage mismatch")
            values = {
                k: sum(int(r[k]) for r in group)
                for k in (
                    "size",
                    "reference",
                    "proposed",
                    "shared",
                    "in_contact",
                    "supported",
                )
            }
            values["largest"] = max(int(r["largest_shared"]) for r in group)
            values["expected"] = sum(float(r["expected"]) for r in group)
            metrics[method] = values
            for row in group:
                if not int(row["reference"]):
                    continue
                cluster = family[int(row["panel"])]
                if method == "astra":
                    clusters[cluster] += [int(row["shared"]), int(row["reference"])]
                else:
                    clusters[cluster][0] -= int(row["shared"])
        outputs.append({"condition": condition, **metrics, **interval(clusters)})
    return outputs


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("folder", type=Path)
    cli.add_argument("output", type=Path)
    args = cli.parse_args()
    base = args.folder
    catalog = json.loads((base / "source/catalog.json").read_bytes())
    results = {
        "seed": SEED,
        "draws": DRAWS,
        "physical": rank_summary(
            read(base / "rank.csv"),
            catalog,
        ),
        "assembly": assembly_summary(read(base / "assembly.csv"), catalog),
        "digital": bench_summary(read(base / "replay.csv"), read(base / "overlap.csv")),
    }
    args.output.write_text(json.dumps(results, indent=2, allow_nan=False) + "\n")


if __name__ == "__main__":
    main()
