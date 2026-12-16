# Reamnesia · What survives the cut?

[Open the collection](compare.html) · [Document and cutter sources](COMMERCIAL.md#four-public-documents) · [Methods](#scoring-and-reproducibility) · [Reproduction environment](README.md#reproduce-the-experiments)

**A page can have every neighbor right and every piece in the wrong place.** In the [agent study](compare.html#agents), GPT 6.3 Astra reconstructed all 802 eligible joins on the first shuffle of the Declaration at 3.9 × 40 mm. It turned the whole page upside down. Exact placement was 0 of 432. The viewer shows both measures and the actual returned layout.

Each result measures a program on **four public pages × eight nominal commercial cuts × three shuffles**. Each model had one authoring attempt per condition. The same 96 arrays were used throughout. The API author saw only a text request. Its program subsequently received face-up pixels and the grid shape. The viewer lays out those arrays in received order. Only the reader sees the source page next to them.

## Findings

- **Full programs.** In the original [16k round](compare.html#api), GPT 6.2 Sol recovered 65.02% of joins and GPT 6.3 Astra recovered 64.59%. The order switches if the IRS page is omitted. Two routes could not be enrolled. The [10k round](compare.html#low) covered all 13 and is the opening view. GPT 6.3 Astra led at 69.32%.
- **Assistance.** Under a common [horizontal assembler](compare.html#assisted), Gemini 4 Neon reached 44.49%. A model-free pixel rule reached 43.92%. The gap was 0.57 percentage points. Most of the achieved recall was already available from the tool.
- **Error analysis.** A single change in scan direction moved GPT 6.2 Sol’s 10k program from 2.97% to 55.25% (18.58×). This was an [unranked analyst intervention](compare.html#direction) after seeing the score.
- **Limits.** Claude Fable 5.2, Gemini 4 Neon and both DeepSeek snapshots returned empty visible responses at both full-program limits. Three supplied working rules under assistance. Their empty full-program responses reveal a delivery failure under these budgets. They give no measure of how well an executable solution from them would have performed.

Each table ranks mean join recall within one condition. Exact placement has a separate column. Perfect counts are out of 96. A route with no visible code has one failed submission, which earns zero on all 96 inputs. Its receipt is linked. An HTTP rejection before generation is excluded. The baseline keeps both received order and rotations. In the viewer, select **This page by cut** for the complete document × size matrix, **By document** for page averages, or select a score to inspect the underlying scene.

## One response, 16,000 tokens

The [same prompt](evidence/hosted/TASK.md) requested a full Python solution. The first round requested medium reasoning effort and capped completion at 16,000 tokens including reasoning. No tools, practice inputs, corrections or feedback were provided. We obtained 11 of 13 responses. OpenRouter rejected the GPT 6 Astra and GPT 6.2 Astra requests with HTTP 402 even after concurrent requests settled. Both remained outside this table. We retained every returned response, including five empty ones.

| Submission | Valid / 96 | Joins | Exact | Perfect joins | Perfect exact | USD |
|---|---:|---:|---:|---:|---:|---:|
| [GPT 6.2 Sol](evidence/hosted/submissions/gpt-6.2-sol/solver.py) | 96 | 65.02% | 13.46% | 25 | 10 | 0.1286 |
| [GPT 6.3 Astra](evidence/hosted/submissions/gpt-6.3-astra/solver.py) | 96 | 64.59% | 9.63% | 30 | 6 | 0.4449 |
| [GPT 6.1 Sol](evidence/hosted/submissions/gpt-6.1-sol/solver.py) | 96 | 59.39% | 9.33% | 18 | 5 | 0.0970 |
| [GPT 6 Sol](evidence/hosted/submissions/gpt-6-sol/solver.py) | 66 | 32.20% | 0.07% | 1 | 0 | 0.0677 |
| [GPT 6.1 Terra](evidence/hosted/submissions/gpt-6.1-terra/solver.py) | 96 | 26.01% | 0.44% | 0 | 0 | 0.0413 |
| [GPT 5.6 Luna](evidence/hosted/submissions/gpt-5.6-luna/solver.py) | 58 | 20.74% | 0.14% | 0 | 0 | 0.0063 |
| [GPT 6 Luna](evidence/hosted/submissions/gpt-6-luna/receipt.json) · empty | 0 | 0.00% | 0.00% | 0 | 0 | 0.0081 |
| [DeepSeek V4.1 Flash 1214](evidence/hosted/submissions/deepseek-v4.1-flash-1214/receipt.json) · empty | 0 | 0.00% | 0.00% | 0 | 0 | 0.0080 |
| [Claude Fable 5.2](evidence/hosted/submissions/claude-fable-5.2/receipt.json) · empty | 0 | 0.00% | 0.00% | 0 | 0 | 0.6462 |
| [DeepSeek V4 Pro 0813](evidence/hosted/submissions/deepseek-v4-pro-0813/receipt.json) · empty | 0 | 0.00% | 0.00% | 0 | 0 | 0.0266 |
| [Gemini 4 Neon](evidence/hosted/submissions/gemini-4-neon/receipt.json) · empty | 0 | 0.00% | 0.00% | 0 | 0 | 0.2418 |
| Shuffled order | 96 | 0.55% | 0.54% | 0 | 0 | — |

[Design](evidence/hosted/PROTOCOL.md) · [Per-input CSV](evidence/hosted/scores.csv) · [All cells](evidence/hosted/summary.json) · [Boards and timing](evidence/hosted/trials) · [Requests](evidence/hosted/requests.json) · [Routing rejections](evidence/hosted/rejections.json)

The top two programs were close. Dropping the 1099 gives 69.07% for Sol and 69.21% for Astra. The remaining three leave-one-page-out comparisons favor Sol. These four pages are too few for a population ranking.

## One response, 10,000 tokens

After several empty responses, we gave all 13 routes a separate attempt at low effort. The prompt was unchanged. The smaller token cap kept the round within paid credit. Both effort and cap changed, and inference can vary from call to call. There was no best-of-two selection. This condition is exploratory.

| Submission | Valid / 96 | Joins | Exact | Perfect joins | Perfect exact | USD |
|---|---:|---:|---:|---:|---:|---:|
| [GPT 6.3 Astra](evidence/low/submissions/gpt-6.3-astra/solver.py) | 96 | 69.32% | 11.23% | 30 | 7 | 0.1618 |
| [GPT 6.1 Sol](evidence/low/submissions/gpt-6.1-sol/solver.py) | 92 | 61.14% | 10.12% | 24 | 6 | 0.0485 |
| [GPT 6 Astra](evidence/low/submissions/gpt-6-astra/solver.py) | 93 | 59.50% | 5.39% | 18 | 3 | 0.2963 |
| [GPT 6.2 Astra](evidence/low/submissions/gpt-6.2-astra/solver.py) | 87 | 57.39% | 15.04% | 28 | 9 | 0.0746 |
| [GPT 6.1 Terra](evidence/low/submissions/gpt-6.1-terra/solver.py) | 87 | 52.35% | 10.99% | 18 | 8 | 0.0179 |
| [GPT 6 Sol](evidence/low/submissions/gpt-6-sol/solver.py) | 62 | 15.92% | 0.79% | 0 | 0 | 0.0307 |
| [GPT 6.2 Sol](evidence/low/submissions/gpt-6.2-sol/solver.py) | 96 | 2.97% | 0.78% | 0 | 0 | 0.0315 |
| [GPT 6 Luna](evidence/low/submissions/gpt-6-luna/solver.py) | 2 | 1.29% | 0.00% | 0 | 0 | 0.0011 |
| [GPT 5.6 Luna](evidence/low/submissions/gpt-5.6-luna/solver.py) | 74 | 0.90% | 0.79% | 0 | 0 | 0.0033 |
| [Claude Fable 5.2](evidence/low/submissions/claude-fable-5.2/receipt.json) · empty | 0 | 0.00% | 0.00% | 0 | 0 | 0.4062 |
| [DeepSeek V4 Pro 0813](evidence/low/submissions/deepseek-v4-pro-0813/receipt.json) · empty | 0 | 0.00% | 0.00% | 0 | 0 | 0.0166 |
| [DeepSeek V4.1 Flash 1214](evidence/low/submissions/deepseek-v4.1-flash-1214/receipt.json) · empty | 0 | 0.00% | 0.00% | 0 | 0 | 0.0050 |
| [Gemini 4 Neon](evidence/low/submissions/gemini-4-neon/receipt.json) · empty | 0 | 0.00% | 0.00% | 0 | 0 | 0.1518 |
| Shuffled order | 96 | 0.55% | 0.54% | 0 | 0 | — |

[Design](evidence/low/PROTOCOL.md) · [Per-input CSV](evidence/low/scores.csv) · [All cells](evidence/low/summary.json) · [Boards and timing](evidence/low/trials) · [Requests](evidence/low/requests.json) · [Routing rejections](evidence/low/rejections.json)

GPT 6.2 Astra led exact placement at 15.04%, including its nine failed executions. Each document below averages 24 trials. The two finest cuts average 12 trials each. See the linked CSV for all eight cuts. Empty submissions are listed above.

| Join recall | Declaration | IRS | SSA | Tomato ruling | 1 × 5 mm | 0.7 × 3.5 mm |
|---|---:|---:|---:|---:|---:|---:|
| GPT 6.3 Astra | 79.26% | 51.78% | 65.40% | 80.83% | 35.21% | 23.28% |
| GPT 6.1 Sol | 71.29% | 55.62% | 55.51% | 62.13% | 25.34% | 10.57% |
| GPT 6 Astra | 70.39% | 41.33% | 51.27% | 75.01% | 28.53% | 17.69% |
| GPT 6.2 Astra | 64.14% | 48.31% | 54.01% | 63.12% | 22.38% | 2.83% |
| GPT 6.1 Terra | 56.58% | 48.28% | 43.77% | 60.76% | 17.69% | 2.20% |
| GPT 6 Sol | 19.82% | 10.10% | 9.38% | 24.36% | 0.00% | 0.00% |
| GPT 6.2 Sol | 4.82% | 0.20% | 0.43% | 6.44% | 0.40% | 0.29% |
| GPT 6 Luna | 2.94% | 0.00% | 0.00% | 2.22% | 0.00% | 0.00% |
| GPT 5.6 Luna | 0.85% | 0.95% | 0.30% | 1.48% | 0.00% | 0.00% |
| Shuffled order | 0.40% | 0.41% | 0.55% | 0.86% | 0.00% | 0.00% |

## Assisted reconstruction

The [shorter prompt](evidence/edge/TASK.md) asked each of the 13 models for a cost function on two already oriented edges. The contract allowed NumPy, low effort, one response and 4,096 tokens. This was an exploratory follow-up after the empty full-program submissions. Every model was given the same opportunity. None saw the control, candidates, source documents or correct neighbors.

The [assembler](opsec_bench/gallery/assembler.py) pools grayscale darkness into eight bins on each facing edge and uses an approximate nearest-neighbor search. It scores up to eight candidates per edge, ranks best matches relative to the runner-up, and joins compatible chains. It packs chains longest first, wrapping at row boundaries. It never optimizes the vertical joins. The [pixel control](evidence/edge/control.py) uses mean squared differences of the two outer columns. The algorithms share the same orientation handling, candidates and packing. The chosen matches may differ. On fine cuts this common tool imposes its own ceiling.

| Submission | Valid / 96 | Joins | Exact | Perfect joins | Perfect exact | USD |
|---|---:|---:|---:|---:|---:|---:|
| [Gemini 4 Neon](evidence/edge/submissions/gemini-4-neon/solver.py) | 96 | 44.49% | 6.77% | 19 | 6 | 0.0232 |
| [GPT 6 Astra](evidence/edge/submissions/gpt-6-astra/solver.py) | 96 | 44.33% | 9.49% | 22 | 9 | 0.0169 |
| [GPT 6.1 Sol](evidence/edge/submissions/gpt-6.1-sol/solver.py) | 96 | 44.33% | 9.49% | 22 | 9 | 0.0032 |
| [DeepSeek V4.1 Flash 1214](evidence/edge/submissions/deepseek-v4.1-flash-1214/solver.py) | 96 | 44.33% | 9.49% | 22 | 9 | 0.0008 |
| [GPT 6.3 Astra](evidence/edge/submissions/gpt-6.3-astra/solver.py) | 96 | 44.32% | 6.77% | 19 | 6 | 0.0066 |
| [GPT 6.2 Sol](evidence/edge/submissions/gpt-6.2-sol/solver.py) | 96 | 44.26% | 4.69% | 18 | 3 | 0.0017 |
| [Claude Fable 5.2](evidence/edge/submissions/claude-fable-5.2/solver.py) | 96 | 44.26% | 6.40% | 22 | 6 | 0.0183 |
| [GPT 6.2 Astra](evidence/edge/submissions/gpt-6.2-astra/solver.py) | 96 | 44.26% | 6.34% | 22 | 6 | 0.0066 |
| [GPT 6.1 Terra](evidence/edge/submissions/gpt-6.1-terra/solver.py) | 96 | 43.06% | 6.87% | 16 | 6 | 0.0019 |
| [GPT 6 Sol](evidence/edge/submissions/gpt-6-sol/solver.py) | 96 | 42.71% | 4.70% | 15 | 3 | 0.0025 |
| [GPT 6 Luna](evidence/edge/submissions/gpt-6-luna/solver.py) | 96 | 39.32% | 6.44% | 12 | 6 | 0.0002 |
| [GPT 5.6 Luna](evidence/edge/submissions/gpt-5.6-luna/solver.py) | 96 | 39.32% | 6.44% | 12 | 6 | 0.0008 |
| [DeepSeek V4 Pro 0813](evidence/edge/submissions/deepseek-v4-pro-0813/receipt.json) · empty | 0 | 0.00% | 0.00% | 0 | 0 | 0.0069 |
| [Pixel control](evidence/edge/submissions/mse/solver.py) | 96 | 43.92% | 6.25% | 22 | 6 | — |
| Shuffled order | 96 | 0.55% | 0.54% | 0 | 0 | — |

[Design](evidence/edge/PROTOCOL.md) · [Per-input CSV](evidence/edge/scores.csv) · [All cells](evidence/edge/summary.json) · [Boards and timing](evidence/edge/trials) · [Requests](evidence/edge/requests.json) · [Routing rejections](evidence/edge/rejections.json)

| Join recall | Declaration | IRS | SSA | Tomato ruling | 1 × 5 mm | 0.7 × 3.5 mm |
|---|---:|---:|---:|---:|---:|---:|
| Gemini 4 Neon | 45.36% | 40.81% | 42.27% | 49.51% | 11.99% | 5.02% |
| GPT 6 Astra | 45.15% | 41.19% | 42.02% | 48.97% | 11.70% | 4.88% |
| GPT 6.1 Sol | 45.15% | 41.19% | 42.02% | 48.97% | 11.70% | 4.88% |
| DeepSeek V4.1 Flash 1214 | 45.15% | 41.19% | 42.02% | 48.97% | 11.70% | 4.88% |
| GPT 6.3 Astra | 45.36% | 40.37% | 42.10% | 49.45% | 11.81% | 4.97% |
| GPT 6.2 Sol | 45.11% | 40.46% | 42.08% | 49.41% | 11.76% | 5.00% |
| Claude Fable 5.2 | 45.06% | 41.14% | 42.00% | 48.84% | 11.63% | 4.75% |
| GPT 6.2 Astra | 45.13% | 40.92% | 41.99% | 48.99% | 11.59% | 4.90% |
| GPT 6.1 Terra | 44.68% | 37.71% | 41.09% | 48.77% | 10.59% | 4.44% |
| GPT 6 Sol | 44.51% | 37.22% | 40.47% | 48.63% | 10.51% | 4.45% |
| GPT 6 Luna | 40.38% | 34.94% | 36.27% | 45.69% | 8.62% | 3.63% |
| GPT 5.6 Luna | 40.38% | 34.94% | 36.27% | 45.69% | 8.62% | 3.63% |
| Pixel control | 44.82% | 40.38% | 41.61% | 48.87% | 11.32% | 4.83% |
| Shuffled order | 0.40% | 0.41% | 0.55% | 0.86% | 0.00% | 0.00% |

Even a visibly better result in this condition can come from the supplied algorithm. The comparison changes the requested deliverable, tool, effort or budget. It cannot establish the benefit of an extra model turn. DeepSeek V4 Pro returned no visible code within all three caps.

## Timed GPT agents

All nine selectable GPT coding participants used the same [task](evidence/gallery/TASK.md), medium effort, a fresh conversation and a practice set from another document. They had a local interpreter and four minutes each starting with the launch script. The API roster used the corresponding nine standard GPT routes plus Gemini 4 Neon, Claude Fable 5.2, DeepSeek V4.1 Flash 1214 and DeepSeek V4 Pro 0813. Neon is counted once. Additional router aliases and higher-priced configurations outside this roster are excluded. A similar name does not establish identical backend snapshots.

| Submission | Valid / 96 | Joins | Exact | Perfect joins | Perfect exact |
|---|---:|---:|---:|---:|---:|
| [GPT 6.3 Astra](evidence/gallery/gpt-6.3-astra/solver.py) | 96 | 66.36% | 9.92% | 30 | 6 |
| [GPT 6.2 Sol](evidence/gallery/gpt-6.2-sol/solver.py) | 96 | 64.71% | 11.54% | 26 | 9 |
| [GPT 6.2 Astra](evidence/gallery/gpt-6.2-astra/solver.py) | 96 | 62.46% | 12.47% | 13 | 9 |
| [GPT 6.1 Sol](evidence/gallery/gpt-6.1-sol/solver.py) | 96 | 54.44% | 7.33% | 16 | 4 |
| [GPT 6 Astra](evidence/gallery/gpt-6-astra/solver.py) | 90 | 51.60% | 8.48% | 20 | 3 |
| [GPT 6 Sol](evidence/gallery/gpt-6-sol/solver.py) | 93 | 32.15% | 6.16% | 21 | 4 |
| [GPT 6 Luna](evidence/gallery/gpt-6-luna/solver.py) | 63 | 29.36% | 0.15% | 0 | 0 |
| [GPT 6.1 Terra](evidence/gallery/gpt-6.1-terra/solver.py) | 60 | 27.84% | 1.67% | 3 | 0 |
| [GPT 5.6 Luna](evidence/gallery/gpt-5.6-luna/solver.py) | 92 | 14.75% | 1.82% | 0 | 0 |
| Shuffled order | 96 | 0.55% | 0.54% | 0 | 0 |

[Design](evidence/gallery/PROTOCOL.md) · [Per-input CSV](evidence/gallery/scores.csv) · [All cells](evidence/gallery/summary.json) · [Boards and timing](evidence/gallery/trials)

GPT 6.3 Astra led mean joins. GPT 6.2 Astra led exact placement. GPT 6.2 Sol led both finest cuts. The [60 boards all programs completed](evidence/gallery/shared.json) favor easier configurations and are a secondary diagnostic.

## Unranked scan-direction check

The 10k GPT 6.2 Sol program encoded an edge for each of two rotations. Its facing-edge lookup toggled the orientation, leaving the scanlines running the opposite way. We reversed the facing vector for retrieval and the three distance computations. We committed the [test](evidence/direction/PROTOCOL.md) and [four changed lines](evidence/direction/direction.diff) before running the edit. No other coefficients, thresholds, packing, data or scoring rules changed.

All 96 inputs counted. Mean join recall went from 2.97% to 55.25% and exact placement from 0.78% to 9.63%. The edit returned 96 valid boards. The analyst identified the suspected error after the scored run. No model receives credit for this change. Selection after observing an unusually low baseline can produce large ratios.

[Before and after](compare.html#direction) · [Paired results](evidence/direction/scores.csv) · [Edited program](evidence/direction/reversed/solver.py)

## Scoring and reproducibility

**Inputs.** We used the same first page of the Declaration, fictional IRS 1099-NEC on the real form, historic SSA Wanda Worker sample and tomato tariff opinion as in the [transfer study](COMMERCIAL.md). See its source manifest, rights discussion, SKU table and mechanical references. The simulation covers nominal dimensions from 11.8 mm strips through 0.7 × 3.5 mm. These are lossless crops from A4 prints with aligned boundaries, edge padding and independent 0° or 180° rotations. The nominal raster density is ten pixels per millimetre. The 0.78 mm configuration uses horizontal resampling. No torn edges, occlusion, physical cutter calibration or camera capture enter this test. The earlier 3D drop, tabletop image, PDF recreation and RL experiments answer different questions.

**Counting.** A distinctive piece appears exactly once on the source sheet up to a half-turn, by byte equality. Scan noise can make nearly blank pieces unique. The numerator of join recall counts correct directed neighbors in their relative orientations anywhere on the output board. The denominator is all adjacent source pairs whose pieces are both distinctive. A group can translate or turn together. Exact placement counts distinctive pieces in their absolute cell and orientation, divided by all distinctive pieces. A hole cannot earn credit. Reused indices, malformed boards, execution errors and time limits score zero. An output can return a valid array with holes.

We average the 96 per-board fractions. Each document has weight 1/4, each cut 1/8 and each shuffle within a cell 1/3. Perfect counts require a fraction of one. The public roster, repeated shuffles and single authored program per condition restrict inference. We report [leave-one-page-out means](evidence/hosted/summary.json) for sensitivity. A conventional independent-trial confidence interval over 96 boards would overstate precision. The four pages are public development examples, possibly seen in training. Assess generalization with fresh programs and held-out documents.

**Execution audit.** The original API round produced 508 valid boards of 1,056. Five empty submissions accounted for 480 failures, with another 68 CPU-limit exits. The 10k round produced 689 valid boards of 1,248. Its failures included 384 from four empty submissions, 114 CPU-limit exits, 58 boards with repeated tile IDs and three wall-clock timeouts. The assisted run returned 1,248 valid boards of 1,344 including the pixel control. The empty submission accounted for the remaining 96. For the coding agents, 782 of 864 were valid and 82 hit the CPU limit. Empty completions have an empty response file, a newline as extracted source and a failed execution record. The `shared.json` files use null if there is no board valid across all entrants.

Each execution used a fresh process on macOS arm64, CPython 3.12.13, NumPy 2.5.5 and SciPy 1.18.1. The 12 CPU seconds include imports. Common math libraries were configured for one thread. The 1 GB target was advisory. The largest reported peak among valid runs was 885.52 MB. The host was shared, with overlapping batches and a 30-second wall limit. The three timeouts were all on the 1 × 5 mm tomato print. We [repeated those attempts serially](evidence/low/serial.json) without revising the official results. GPT 6 Luna hit the CPU limit. GPT 5.6 Luna finished twice with 2 and 5 joins of 20,311 and no exact hits. Substituting these outputs would raise its mean by less than 0.0004 percentage points.

**Collection and cost.** There were 37 returned OpenRouter completions and 39 HTTP 402 rejections before generation. Only failures without an answer were retried under the same request. The 16k, 10k and assisted rounds cost $1.7165, $1.2453 and $0.0897 respectively, for **$3.0515** using unrounded response usage. This excludes the local agent sessions and workstation resources. We bought no credit and used no RunPod instances. The [collector](opsec_bench/gallery/hosted.py) recorded requested and returned IDs, provider, usage, timestamps and hashes. Input and output tokenization can differ by provider. An effort request does not guarantee equal compute. Both DeepSeek routes [advertised low but omitted medium](evidence/low/efforts.json). Their treatment of a medium request is uncertain. [OpenRouter describes its credit check](https://openrouter.ai/blog/tutorials/llm-cost-per-customer/) and [reasoning controls](https://openrouter.ai/docs/guides/best-practices/reasoning-tokens). A length finish with no visible code does not reveal the reason for the missing code beyond the completion limit.

**Integrity.** We sent only the generic prompt to each API participant. We retained the visible response and removed only a single enclosing code fence if present and trailing whitespace, ending each program with a newline. Assisted code concatenates the rule with the fixed assembler. Its receipt hashes the extracted rule. Its trial hashes the combined program. We removed temporary directory prefixes from diagnostic messages. We saw no evidence of answer lookup, seed recovery or deliberate reward manipulation in these submissions. Printed borders, white padding and scan textures can help matching. See the [earlier integrity findings](COMMERCIAL.md#scoring-and-integrity) before comparing historical scores.

Each coding agent operated in a separate practice folder. The capture used local file timestamps and a 240-second cutoff. GPT 5.6 Luna reached the deadline with its program saved at 232.071 seconds. Its earlier method note describes two edge pixels but the submitted code uses one. GPT 6 Luna overlapped two practice checks despite the one-thread instruction. We stopped both after submission. No practice scores or test arrays were supplied. The evaluation processes used the same thread settings. Practice and test isolation relied on instructions, program review, a stripped environment and macOS network, write and checkout restrictions during scoring. These controls are insufficient to execute arbitrary untrusted code safely.

### Offline verification

Use the [pinned environment](README.md#reproduce-the-experiments) from the repository root. Replay reads stored arrays and does not execute participant code. The report commands rebuild viewer files, require the same input hashes as the commercial inventory, and recount metrics with a second implementation using inverse positions. The viewer reconstructs the actual layouts from signed piece identifiers, including failures and holes.

```sh
python -m unittest discover -s tests -p test_gallery.py
python -m opsec_bench.gallery.evaluate evidence/gallery/trials
python -m opsec_bench.gallery.report
python -m opsec_bench.gallery.api_study evidence/hosted/trials
python -m opsec_bench.gallery.api_study evidence/hosted/trials --report
python -m opsec_bench.gallery.api_study evidence/low/trials --low
python -m opsec_bench.gallery.api_study evidence/low/trials --low --report
python -m opsec_bench.gallery.api_study evidence/edge/trials --edge
python -m opsec_bench.gallery.api_study evidence/edge/trials --edge --report
python -m opsec_bench.gallery.direction
```

For a fresh local execution of a reviewed program, use a new directory. Timing and eligibility near limits can change on another machine.

```sh
python -m opsec_bench.gallery.api_study scratch/sol-replication --run gpt-6.2-sol
```

For future enrollment, the [collector](opsec_bench/gallery/hosted.py) estimates the response ceiling by default. Paid collection requires both an explicit budget and opt-in. Keep a new round separate from the archived evidence. Do not send answer keys, example solutions or these four originals to participants.
