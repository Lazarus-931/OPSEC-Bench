# OpSec-Bench

How much of a document can a model recover from its cut edges? Fourteen models were asked to write an edge-matching rule. A common assembler tested each submission on ten public pages, from 18 strips to 25,500 fragments.

[Live benchmark](https://opsec-bench.pages.dev/) · [Results and limitations](benchmarks/reamnesia/STUDY.md) · [All trials (CSV)](benchmarks/reamnesia/evidence/collection/scores.csv) · [Reproduce the study](benchmarks/reamnesia/README.md) · [Research plan](benchmarks/reamnesia/OPSEC-Bench.md)

[![OpSec-Bench showing the leaderboard, shuffled Declaration of Independence and the reconstruction](benchmarks/reamnesia/preview.png)](benchmarks/reamnesia/compare.html)

## Explore

[Open the live viewer](https://opsec-bench.pages.dev/) or clone the repository and open **[compare.html](compare.html)** in a modern browser. The viewer runs from disk without installation or credentials. Pick a rule on the left and a paper and cut size on the right. **Shreds** shows exactly what the assembler received. Switch to **Original** to compare the reconstruction with the source. Click either image to zoom.

**What it saw** opens the exact text prompt and a replay of the first pair of edges passed to the matching function. The models received text alone. **Data** contains the full score matrix. **Details** explains the experiment. Each example shows the first of three shuffles, and all three contribute to the score.

## What we measured

| Rule | Join recall | Exact placement |
|---|---:|---:|
| Gemini 4 Neon | 42.81% | 5.29% |
| GPT 6.3 Astra | 42.55% | 5.29% |
| Claude Opus 5.5 | 42.50% | 5.31% |
| Claude Fable 5.2 | 42.44% | 3.91% |
| Pixel difference control | 41.94% | 5.06% |
| Received order | 0.58% | 0.61% |

The four rules and two controls shown here produced valid boards on all 240 trials each. [All 14 entries](benchmarks/reamnesia/STUDY.md#results) include the empty DeepSeek V4 Pro response. The best rule gained 0.87 percentage points over the pixel control. The assembler supplies most of the recovery. This is a development study of clean digital fragments and one response per model.

## Verify

Use Python 3.12 from the repository root. Offline verification checks the archived responses, inputs, placements and scores without calling a model or executing a submitted solver.

```sh
python3.12 -m venv .venv
. .venv/bin/activate
python -m pip install -r benchmarks/reamnesia/requirements.txt
python -m unittest discover -s tests -p test_collection.py
python -m opsec_bench.collection.evaluate
```

The [benchmark directory](benchmarks/reamnesia/) includes sources, cut mechanics, scoring rules, a viewer packaging command and the [earlier full-program study](benchmarks/reamnesia/GALLERY.md). The earlier results use different assistance and authoring budgets. They are kept separate from this comparison.
