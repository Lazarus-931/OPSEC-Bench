"""Eight-square pilot, with the leftmost piece and orientation provided."""

import json
import sys
from dataclasses import dataclass
from itertools import pairwise, permutations
from pathlib import Path

import numpy as np
from PIL import Image, ImageFilter

from .documents import pages
from .simulation import PX, drop, face_up, project

LETTERS = "ABCDEFGH"
TRAIN = range(1000, 1128)
TEST = range(8000, 8032)
TAILS = np.array(list(permutations(range(1, 8))))
PATHS = np.column_stack([np.zeros(len(TAILS), dtype=int), TAILS])


def puzzle(seed):
    page_index = seed % 2 + (0 if seed in TRAIN else 2)
    source = pages()[page_index]
    rng = np.random.default_rng(21000 + seed)
    for _ in range(5000):
        x, y = rng.integers([0, 0], [203, 297]).tolist()
        patch = source.crop((x * PX, y * PX, (x + 8) * PX, (y + 1) * PX))
        rgb = np.asarray(patch).reshape(PX, 8, PX, 3)
        if (rgb.std(axis=(0, 2)).max(axis=1) > 10).sum() >= 6:
            return patch, (page_index + 1, x, y)
    raise RuntimeError("Could not select an ink-bearing row")


def scan(tile, rot, rng):
    side = 2 * PX
    view = project(tile, rot, side, PX)
    board = Image.new("RGB", view.size, "#fffdf4")
    board.paste(view, mask=view)
    board = board.filter(ImageFilter.GaussianBlur(0.65))
    flip = np.diag([1.0, -1.0])
    a = flip @ rot[:2, :2] @ flip
    b = side / 2 - a @ (np.array(tile.size) / 2) + rng.uniform(-0.6, 0.6, 2)
    rect = board.transform(
        tile.size,
        Image.Transform.AFFINE,
        np.column_stack([a, b]).flatten(),
        resample=Image.Resampling.BILINEAR,
    )
    pixels = np.asarray(rect, dtype=float)
    pixels += rng.normal(0, 3, pixels.shape)
    return Image.fromarray(np.uint8(np.clip(pixels, 0, 255)))


def distances(tiles):
    pixels = np.asarray([np.asarray(t) for t in tiles], dtype=float)

    def difference(k):
        edges = (
            pixels[:, :, -k:].mean(axis=2)[:, None]
            - pixels[:, :, :k].mean(axis=2)[None, :]
        )
        return np.abs(edges).mean(axis=(2, 3))

    return np.round(np.stack([difference(k) for k in (1, 2, 4)], axis=-1), 2)


@dataclass
class Episode:
    tiles: list
    costs: np.ndarray
    truth: tuple

    def rewards(self, order):
        if len(order) != 8 or order[0] != 0 or set(order) != set(range(8)):
            raise ValueError("invalid permutation")
        good = set(pairwise(self.truth))
        return np.array([float(edge in good) for edge in pairwise(order)])


def generate(seed):
    rng = np.random.default_rng(seed)
    im, _ = puzzle(seed)
    _, raw, _, _ = drop(1, 1, 8, rng, seconds=0.32)
    rot = face_up(raw)
    perm = np.r_[0, rng.permutation(np.arange(1, 8))]
    tiles = [
        scan(im.crop((i * PX, 0, (i + 1) * PX, PX)), rot[i], rng) for i in perm.tolist()
    ]
    return Episode(tiles, distances(tiles), tuple(int(i) for i in np.argsort(perm)))


def policy(costs, weights, rng=None):
    order = [0]
    grad = []
    unplaced = list(range(1, 8))
    while unplaced:
        f = -costs[order[-1], unplaced] / 10
        scores = f @ weights
        probs = np.exp(scores - scores.max())
        probs /= probs.sum()
        pick = int(
            np.argmax(scores) if rng is None else rng.choice(len(probs), p=probs)
        )
        grad.append(f[pick] - probs @ f)
        order.append(unplaced.pop(pick))
    return tuple(order), np.asarray(grad)


def train(episodes, seed, epochs=12):
    rng = np.random.default_rng(seed)
    weights = np.zeros(3)
    baseline = np.zeros(7)
    for _ in range(epochs):
        for j in rng.permutation(len(episodes)):
            ep = episodes[j]
            order, grad = policy(ep.costs, weights, rng)
            returns = np.cumsum(ep.rewards(order)[::-1])[::-1]
            weights += 0.08 * ((returns - baseline) @ grad)
            baseline = 0.97 * baseline + 0.03 * returns
    return weights


def exhaustive(costs):
    total = costs[PATHS[:, :-1], PATHS[:, 1:], 0].sum(axis=1)
    return tuple(PATHS[total.argmin()].tolist())


def letters(order):
    return "".join(LETTERS[i] for i in order)


def evaluate(target):
    target.mkdir(parents=True, exist_ok=True)
    train_set = [generate(i) for i in TRAIN]
    weights = {f"reinforce_{s}": train(train_set, s) for s in (71, 72, 73)}
    rows = []
    rng = np.random.default_rng(301)
    for seed in TEST:
        ep = generate(seed)
        outputs = {
            "random": (0, *rng.permutation(np.arange(1, 8))),
            "greedy": policy(ep.costs, [1, 0, 0])[0],
            "global_min_cost": exhaustive(ep.costs),
            **{k: policy(ep.costs, w)[0] for k, w in weights.items()},
            "oracle": ep.truth,
        }
        row = {
            k: {"order": letters(order), "correct": int(ep.rewards(order).sum())}
            for k, order in outputs.items()
        }
        rows.append({"seed": seed, "page_x_y": puzzle(seed)[1], "scores": row})
    totals = {
        k: {
            "correct_joins": sum(r["scores"][k]["correct"] for r in rows),
            "exact": sum(r["scores"][k]["correct"] == 7 for r in rows),
        }
        for k in outputs
    }
    result = {
        "train_n": len(TRAIN),
        "epochs": 12,
        "test_n": len(TEST),
        "joins": len(TEST) * 7,
        "weights": {k: w.tolist() for k, w in weights.items()},
        "totals": totals,
        "episodes": rows,
    }
    (target / "mini.json").write_text(json.dumps(result, indent=2) + "\n")
    print(totals, weights, flush=True)


if __name__ == "__main__":
    evaluate(Path(sys.argv[1] if len(sys.argv) > 1 else "evidence"))
