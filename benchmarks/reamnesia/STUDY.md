# OpSec-Bench · Ten public papers

[Open the viewer](compare.html) · [Trial data](evidence/collection/scores.csv) · [Pre-run design](evidence/collection/PROTOCOL.md) · [Reproduction](README.md)

**How much does the matching rule contribute?** Gemini 4 Neon’s rule recovered 42.81% of eligible joins. The identical assembler using the mean squared difference of adjacent pixels recovered 41.94%. That is a gain of 0.87 percentage points. Claude Opus 5.5 and Claude Fable 5.2 differed by 0.064 percentage points. Neither of those small gaps establishes a general model ranking.

Each model supplied one small NumPy function. The harness supplied the candidate search, orientations, assembly and scoring. This isolates a narrower skill than the [full programs in the original study](GALLERY.md). There was no training or online reinforcement learning in this evaluation.

## Results

Each row averages 240 trials. The first four development papers account for 96. The six new papers account for 144. The split columns show join recall. Delta is the difference from the pixel control in percentage points. Exact measures absolute cell and rotation. Perfect counts trials placing every distinctive piece correctly.

| Model or control | First four | New six | All joins | Delta | Exact | Perfect | Valid |
|---|---:|---:|---:|---:|---:|---:|---:|
| [Gemini 4 Neon](evidence/edge/submissions/gemini-4-neon/response.txt) | 44.49% | 41.70% | 42.81% | +0.87 | 5.29% | 12 | 240 |
| [GPT 6.3 Astra](evidence/edge/submissions/gpt-6.3-astra/response.txt) | 44.32% | 41.37% | 42.55% | +0.61 | 5.29% | 12 | 240 |
| [Claude Opus 5.5](evidence/collection/edge/submissions/claude-opus-5.5/response.txt) | 44.38% | 41.25% | 42.50% | +0.56 | 5.31% | 12 | 240 |
| [GPT 6.1 Sol](evidence/edge/submissions/gpt-6.1-sol/response.txt) | 44.33% | 41.25% | 42.48% | +0.54 | 6.34% | 13 | 240 |
| [GPT 6 Astra](evidence/edge/submissions/gpt-6-astra/response.txt) | 44.33% | 41.25% | 42.48% | +0.54 | 6.34% | 13 | 240 |
| [DeepSeek V4.1 Flash 1214](evidence/edge/submissions/deepseek-v4.1-flash-1214/response.txt) | 44.33% | 41.25% | 42.48% | +0.54 | 6.34% | 13 | 240 |
| [Claude Fable 5.2](evidence/edge/submissions/claude-fable-5.2/response.txt) | 44.26% | 41.22% | 42.44% | +0.49 | 3.91% | 9 | 240 |
| [GPT 6.2 Sol](evidence/edge/submissions/gpt-6.2-sol/response.txt) | 44.26% | 41.18% | 42.41% | +0.47 | 4.43% | 9 | 240 |
| [GPT 6.2 Astra](evidence/edge/submissions/gpt-6.2-astra/response.txt) | 44.26% | 41.05% | 42.34% | +0.39 | 5.07% | 10 | 240 |
| [GPT 6.1 Terra](evidence/edge/submissions/gpt-6.1-terra/response.txt) | 43.06% | 39.78% | 41.09% | -0.85 | 4.13% | 9 | 240 |
| [GPT 6 Sol](evidence/edge/submissions/gpt-6-sol/response.txt) | 42.71% | 39.67% | 40.88% | -1.06 | 4.48% | 9 | 240 |
| [GPT 6 Luna](evidence/edge/submissions/gpt-6-luna/response.txt) | 39.32% | 34.11% | 36.20% | -5.75 | 4.04% | 9 | 240 |
| [GPT 5.6 Luna](evidence/edge/submissions/gpt-5.6-luna/response.txt) | 39.32% | 34.11% | 36.20% | -5.75 | 4.04% | 9 | 240 |
| [DeepSeek V4 Pro 0813](evidence/edge/submissions/deepseek-v4-pro-0813/receipt.json) · empty | 0.00% | 0.00% | 0.00% | -41.94 | 0.00% | 0 | 0 |
| Pixel difference | 43.92% | 40.62% | 41.94% | +0.00 | 5.06% | 10 | 240 |
| Received order | 0.55% | 0.60% | 0.58% | -41.36 | 0.61% | 0 | 240 |

The first thirteen routes supplied their rules before this extension. We kept their four-page outputs and reran their frozen programs on the extra six. Opus 5.5 was added later with the same prompt and limits, then evaluated on all ten. The split is temporal for the original entrants. It is not a blinded holdout. Fable 5.2’s original working rule is included unchanged. DeepSeek V4 Pro reached 4,096 tokens with no visible code. Its single empty submission earns zero on all 240 trials. The other thirteen models and pixel control returned valid boards on every trial.

### By cut size

Each cell averages 30 trials. The assembler only searches horizontally. Strips have a single row, so the drop at the first crosscut also reflects a change in which directions can receive credit.

| Nominal cut | Pieces | Gemini 4 Neon | GPT 6.3 Astra | Opus 5.5 | Fable 5.2 | Pixel control |
|---|---:|---:|---:|---:|---:|---:|
| 11.8 mm strip | 18 | 97.45% | 97.45% | 96.27% | 96.27% | 96.47% |
| 5.8 mm strip | 37 | 99.04% | 98.41% | 99.04% | 98.72% | 98.40% |
| 5.8 × 50 mm | 222 | 44.80% | 44.48% | 44.46% | 44.78% | 43.89% |
| 3.9 × 40 mm | 432 | 41.49% | 41.11% | 41.59% | 41.42% | 41.06% |
| 1.9 × 15 mm | 2,220 | 26.11% | 25.81% | 25.68% | 25.79% | 24.60% |
| 0.78 × 11 mm | 7,290 | 18.41% | 18.16% | 18.03% | 18.04% | 17.12% |
| 1 × 5 mm | 12,600 | 10.79% | 10.61% | 10.59% | 10.37% | 9.97% |
| 0.7 × 3.5 mm | 25,500 | 4.41% | 4.36% | 4.31% | 4.08% | 4.04% |

### By document

Each page contributes 24 trials. Select **By cut size** in the viewer, choose one paper, and select a cell to inspect the first draw. The [complete matrix](evidence/collection/summary.json) and CSV cover every model.

| Source page | Gemini 4 Neon | GPT 6.3 Astra | Opus 5.5 | Fable 5.2 | Pixel control |
|---|---:|---:|---:|---:|---:|
| [Declaration of Independence](https://www.govinfo.gov/content/pkg/STATUTE-44/pdf/STATUTE-44-PgA1845.pdf#page=1) | 45.36% | 45.36% | 45.32% | 45.06% | 44.82% |
| [Form 1099-NEC](https://www.irs.gov/pub/irs-pdf/f1099nec.pdf#page=3) | 40.81% | 40.37% | 40.79% | 41.14% | 40.38% |
| [Social Security statement](https://www.govinfo.gov/content/pkg/GAOREPORTS-GAO-05-192/pdf/GAOREPORTS-GAO-05-192.pdf#page=47) | 42.27% | 42.10% | 42.09% | 42.00% | 41.61% |
| [Nix v. Hedden](https://www.govinfo.gov/content/pkg/USREPORTS-149/pdf/USREPORTS-149-304.pdf#page=4) | 49.51% | 49.45% | 49.30% | 48.84% | 48.87% |
| [Census questionnaire](https://www2.census.gov/programs-surveys/decennial/2020/technical-documentation/questionnaires-and-instructions/questionnaires/2020-informational-questionnaire-english_DI-Q1.pdf#page=2) | 40.07% | 39.77% | 39.87% | 40.46% | 39.42% |
| [SI measurement chart](https://nvlpubs.nist.gov/nistpubs/SpecialPublications/NIST.SP.304a-2017.pdf#page=1) | 52.73% | 52.70% | 52.83% | 51.55% | 51.24% |
| [U.S. Constitution](https://www.govinfo.gov/content/pkg/GOVMAN-2020-11-10/pdf/GOVMAN-2020-11-10-Constitution-of-the-United-States-3.pdf#page=1) | 35.42% | 35.03% | 35.49% | 35.81% | 35.21% |
| [Pacific Northwest earthquakes](https://pubs.usgs.gov/fs/2025/3050/fs20253050.pdf#page=1) | 46.69% | 46.14% | 44.22% | 44.31% | 43.76% |
| [Honey assessment rule](https://www.govinfo.gov/content/pkg/FR-2026-08-31/pdf/2026-17715.pdf#page=1) | 36.90% | 36.46% | 36.66% | 36.49% | 35.83% |
| [Form 1040](https://www.irs.gov/pub/irs-prior/f1040--2025.pdf#page=1) | 38.37% | 38.12% | 38.41% | 38.68% | 38.28% |

## What the benchmark measures

1. **Authoring.** Every route received the [same instruction](evidence/edge/TASK.md) to return a vectorized cost function on two facing edges. The model received no test documents, examples, tool calls or score feedback. One completion per route, low reasoning effort requested, 4,096 tokens including reasoning and no provider fallback. Timing and implementation can differ by provider. Requests are in the [original roster](evidence/edge/requests.json) and [Opus addition](evidence/collection/edge/requests.json). Billed usage across all 14 rule responses was $0.098382, including the original 13. HTTP 402 rejections without an answer were retried in the original round. No returned response was replaced.
2. **Assembly.** Each print is 2,100 × 2,970 RGB pixels. The [geometry](COMMERCIAL.md#how-close-are-the-simulated-cuts) clips the last lane and feed interval. Boundary chips receive white padding. The 0.78 mm configuration resamples the full width to 2,154 pixels. Each input has a fresh permutation and independent half-turns. The [assembler](opsec_bench/gallery/assembler.py) retrieves candidate neighbors from pooled edge darkness, uses the submitted rule to score them, builds horizontal chains and packs them in rows. The [control](evidence/edge/control.py) changes only that rule.
3. **Counting.** A piece is distinctive when its pixels appear only once up to a half-turn. Join recall divides correct directional neighbor pairs by all source adjacencies between distinctive pieces, including both axes. A group may move or rotate together. Exact placement divides correctly located and oriented pieces by all distinctive pieces. Missing links stay in the denominator. Invalid boards and timeouts score zero. A perfect exact score can still leave indistinguishable blank tiles misplaced.
4. **Aggregation.** Average per-board ratios, then weight all documents, cut sizes and draws equally. Repeats share content. The viewer always displays draw one. There is one program per model, with no independent reruns of model generation. Rankings use unrounded recall. GPT 6 Astra and GPT 6.1 Sol tied to numerical precision. Near-identical formulas can yield almost identical results. There are too few independent samples to infer general superiority.
5. **Verification.** Execution limits were 12 CPU seconds including imports, 30 seconds elapsed and one thread per process. The memory target was advisory. The verifier checks prompt, response, extracted rule, assembler and program hashes. It regenerates inputs, verifies pairings and recomputes scores directly and through inverse positions. Each stored preview is checked against its signed first-draw placement. Failing submissions remain explicit. No edited or repaired solver enters these results. The previous [scan-direction intervention](GALLERY.md#unranked-scan-direction-check) remains outside the ranking.

## Sources and scope

The [four original pages](COMMERCIAL.md#four-public-documents) include a void IRS form with fictional entries and an official fictional Social Security statement. Six further pages come from the U.S. Census Bureau, NIST, the U.S. Government Manual, USGS, the Federal Register and IRS. See the [source hashes and page numbers](evidence/collection/sources.json). The NIST illustration is from the [SI Measurement System Chart](https://www.nist.gov/pml/owm/si-measurement-system-chart). We preserved page content and fit each page to A4.

The USGS page credits Natural Earth, **[© OpenStreetMap contributors](https://www.openstreetmap.org/copyright)** and USGS. OpenStreetMap data is available under the [Open Database License](https://opendatacommons.org/licenses/odbl/1-0/). Only the first page of the USGS report is included. Third-party photos from other pages are excluded. See [NIST’s reuse policy](https://www.nist.gov/copyrights-disclaimers), [GovInfo’s policies](https://www.govinfo.gov/about/policies) and [17 USC §105](https://uscode.house.gov/quicksearch/get.plx?title=17&section=105). Agency marks appear in their documentary context. No affiliation or endorsement is implied. No blanket license over third-party materials is granted.

The pages are public and could have appeared in training. Clean scans, white padding and known grid geometry make this easier than recovering bent or overlapping scraps. No test used real private records or measured a physical shredder’s security.
