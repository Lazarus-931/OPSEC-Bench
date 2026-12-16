"""Build scores and self-contained, browser-readable data for the size leaderboard."""

import base64
import hashlib
import json
import zlib

import numpy as np
from PIL import Image

from .core import CUTS, MODELS, PRINTS, REPEATS, ROOT, deal, decode, sheet, split
from .evaluate import dump
from .vision import LETTERS

FORMS = ("vision", "rep1", "rep2")
TRIALS = ROOT / "trials"


def parse(text):
    rows = ["".join(row.split()) for row in text.splitlines() if row.strip()]
    if len(rows) != len(CUTS):
        raise ValueError("Expected a response per sheet")
    for tier, row in enumerate(reversed(rows), 1):
        if len(row) != 13 or row[0] != str(tier) or set(row[1:]) - set(LETTERS):
            raise ValueError(f"Malformed answer at tier {tier}")
    return [row[1:] for row in reversed(rows)]


def seam_baseline(image):
    pixels = np.asarray(image, dtype=np.int16)
    dy, dx = pixels.shape[0] // 4, pixels.shape[1] // 3
    height = dy - 64
    pitch = (dx - 16) // 4
    w = pitch - 14
    answer = ""
    for i in range(12):
        y = i // 3 * dy + 46
        x = i % 3 * dx + 15
        pairs = np.stack(
            [
                pixels[y : y + height, x + k * pitch : x + k * pitch + w]
                for k in range(4)
            ]
        )
        left, right = np.split(pairs, 2, axis=2)
        if not np.all(left == left[0]) or len({p.tobytes() for p in right}) != 4:
            raise ValueError("Ambiguous or inconsistent answer panel")
        error = np.abs(left[:, :, -1] - right[:, :, 0]).sum((1, 2))
        answer += LETTERS[np.argmin(error)]
    return answer


def vision():
    entries = []
    for form in FORMS:
        directory = ROOT / form
        keys = json.loads((directory / "key.json").read_text())
        filename = "answers.txt" if form == "vision" else form + ".txt"
        answers = {m: parse((ROOT / m / filename).read_text()) for m in MODELS}
        for t, row in enumerate(keys):
            png = directory / f"{t + 1}.png"
            if row["sha256"] != hashlib.sha256(png.read_bytes()).hexdigest():
                raise ValueError("Modified stimulus")
            with Image.open(png) as image:
                baseline = seam_baseline(image)
            key = "".join(c["answer"] for c in row["cards"])
            choices = {m: answers[m][t] for m in MODELS}
            choices["edge"] = baseline
            entries.append(
                {
                    "form": form,
                    "tier": t + 1,
                    "key": key,
                    "responses": choices,
                    "scores": {
                        m: sum(x == y for x, y in zip(a, key, strict=True))
                        for m, a in choices.items()
                    },
                }
            )
    return entries


def summarize(rows, visual):
    def array(m, field, denom):
        return np.array(
            [r["results"][m][field] / r["results"][m][denom] for r in rows]
        ).reshape(len(PRINTS), len(CUTS), REPEATS)

    results = {}
    for m in (*MODELS, "random"):
        join = array(m, "joins", "possible")
        exact = array(m, "exact", "distinct")
        drop = [float(np.delete(join, i, axis=0).mean()) for i in range(len(PRINTS))]
        results[m] = {
            "mean": float(join.mean()),
            "joins": join.mean((0, 2)).tolist(),
            "exact": exact.mean((0, 2)).tolist(),
            "page_means": join.mean((1, 2)).tolist(),
            "shuffle_means": join.mean((0, 1)).tolist(),
            "omit_one_page": drop,
            "perfect_joins": int((join == 1).sum()),
            "perfect_absolute": int((exact == 1).sum()),
            "failed": sum(
                r["results"][m].get("status", "valid") != "valid" for r in rows
            ),
        }
    sight = {}
    for m in (*MODELS, "edge"):
        counts = np.array([entry["scores"][m] for entry in visual]).reshape(
            len(FORMS), len(CUTS)
        )
        sight[m] = {
            "count": int(counts.sum()),
            "by_form": counts.sum(1).tolist(),
            "hits": counts.sum(0).tolist(),
        }
    return {"placement": results, "vision": sight}


def encode(arr):
    return base64.b64encode(zlib.compress(arr.astype("<i4").tobytes())).decode()


def examples(repeat):
    boards = {m: np.load(TRIALS / f"{m}.npz", allow_pickle=False) for m in MODELS}
    result = []
    for p, page in enumerate(PRINTS):
        image = sheet(page)
        for t, cut in enumerate(CUTS):
            tiles, shape = split(image, cut)
            _, source = deal(tiles, p, t, repeat)
            key = f"p{p}_c{t}_r{repeat}"
            placements = {
                m: encode(decode(data[key], source, shape))
                for m, data in boards.items()
            }
            result.append({"key": key, "random": encode(source), **placements})
    for data in boards.values():
        data.close()
    return result


if __name__ == "__main__":
    rows = json.loads((TRIALS / "scores.json").read_text())["cases"]
    panels = vision()
    summary = summarize(rows, panels)
    dump(ROOT / "visual.json", panels)
    dump(ROOT / "summary.json", summary)
    data = {
        "cuts": CUTS,
        "pages": PRINTS,
        "models": MODELS,
        "summary": summary,
        "vision": panels,
        "rows": rows,
    }
    for repeat in range(REPEATS):
        output = ROOT / f"preview-{repeat + 1}.js"
        values = json.dumps(examples(repeat), indent=1)
        output.write_text(f"previews[{repeat}] = " + values + ";\n")
    (ROOT / "viewer.js").write_text(
        "const ladder = " + json.dumps(data, separators=(",", ":")) + ";\n"
    )
