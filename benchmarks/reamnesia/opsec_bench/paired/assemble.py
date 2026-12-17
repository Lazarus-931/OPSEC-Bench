"""Compare contact graphs after fitting staggered components without collisions."""

import argparse
import csv
from pathlib import Path

import numpy as np

from .search import METHODS, slide


def offers(scores):
    choices = {}
    if len(scores) < 2:
        return choices
    for reverse, table in enumerate((scores, scores.T)):
        for i, row in enumerate(table):
            first, second = np.partition(row, 1)[:2]
            if second <= first + 1e-10:
                continue
            j = int(row.argmin())
            key = (j, i) if reverse else (i, j)
            choices.setdefault(key, []).append(first / (second + 1e-12))
    return choices


def assemble(matrices):
    n = len(matrices[0])
    components = [{(0, 0): i} for i in range(n)]
    owners = list(range(n))
    positions = [(0, 0)] * n
    proposals = []
    for dy, table in zip((-1, 1), matrices, strict=True):
        np.fill_diagonal(table, np.inf)
        for (i, j), ratios in offers(table).items():
            proposals.append((-len(ratios), sum(ratios) / len(ratios), i, j, dy))
    for _, _, i, j, dy in sorted(proposals):
        a, b = owners[i], owners[j]
        if a == b:
            continue
        x, y = positions[i]
        u, v = positions[j]
        tx, ty = x + 1 - u, y + dy - v
        if len(components[b]) > len(components[a]):
            a, b = b, a
            tx, ty = -tx, -ty
        shifted = {(cx + tx, cy + ty): k for (cx, cy), k in components[b].items()}
        if not shifted.keys().isdisjoint(components[a]):
            continue
        components[a].update(shifted)
        components[b].clear()
        for pos, k in shifted.items():
            owners[k], positions[k] = a, pos
    contacts = set()
    for part in components:
        for (x, y), i in part.items():
            for dy in (-1, 1):
                j = part.get((x + 1, y + dy))
                if j is not None:
                    contacts.add((i, j, dy))
    return contacts


def largest(edges):
    graph = {}
    for a, b, _ in edges:
        graph.setdefault(a, set()).add(b)
        graph.setdefault(b, set()).add(a)
    best = 0
    while graph:
        stack = [next(iter(graph))]
        size = 0
        while stack:
            i = stack.pop()
            if i in graph:
                size += 1
                stack.extend(graph.pop(i))
        best = max(best, size)
    return best


def summarize(n, truth, predicted):
    hit = truth & predicted
    chance = sum(
        sum(z == d for _, _, z in predicted) * sum(z == d for _, _, z in truth)
        for d in (-1, 1)
    ) / max(1, n * (n - 1))
    return {
        "size": n,
        "reference": len(truth),
        "proposed": len(predicted),
        "expected": chance,
        "shared": len(hit),
        "in_contact": len({i for u, v, _ in predicted for i in (u, v)}),
        "supported": len({i for u, v, _ in hit for i in (u, v)}),
        "largest_shared": largest(hit),
        "largest_reference": largest(truth),
    }


def run(folder):
    with np.load(folder / "half0.npz") as a, np.load(folder / "half1.npz") as b:
        if not np.array_equal(a["groups"], b["groups"]):
            raise ValueError("Different piece pools")
        groups = a["groups"]
        panels = a["keys"]
        profiles = [a["profiles"], b["profiles"]]
        links = [a["links"], b["links"]]
    rng = np.random.default_rng(912)
    for key in panels:
        ids = rng.permutation(np.flatnonzero(groups == key))
        local = {v: i for i, v in enumerate(ids)}
        reference = {
            (local[u], local[v], d)
            for d, src in zip((-1, 1), links, strict=True)
            for u, v in src[groups[src[:, 0]] == key]
        }
        for condition, depth, radius in [
            ("panel", 0, 0),
            ("panel_inset", 1, 0),
            ("panel_slide", 1, 16),
        ]:
            scores = [
                slide(x[ids, depth, 1], x[ids, depth, 0], radius) for x in profiles
            ]
            for method, matrices in zip(
                METHODS, zip(*scores, strict=True), strict=True
            ):
                contacts = assemble(matrices)
                yield {
                    "panel": key,
                    "condition": condition,
                    "method": method,
                    **summarize(len(ids), reference, contacts),
                }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    with args.output.open("x") as out:
        writer = None
        for result in run(args.folder):
            if writer is None:
                writer = csv.DictWriter(
                    out, fieldnames=list(result), lineterminator="\n"
                )
                writer.writeheader()
            writer.writerow(result)
