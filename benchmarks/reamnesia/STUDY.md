# OpSec-Bench · Ten public papers

[Open the viewer](compare.html) · [Trial data](evidence/collection/scores.csv) · [Pre-run design](evidence/collection/PROTOCOL.md) · [Reproduction](README.md)

**How much does the matching rule contribute?** Gemini 4 Neon’s rule recovered 42.81% of eligible joins. The identical assembler using the mean squared difference of adjacent pixels recovered 41.94%. That is a gain of 0.87 percentage points. Claude Opus 5.5 and Claude Fable 5.2 differed by 0.064 percentage points. Neither of those small gaps establishes a general model ranking.

Each model supplied one small NumPy function. The harness supplied the candidate search, orientations, assembly and scoring. This isolates a narrower skill than the [full programs in the original study](GALLERY.md). There was no training or online reinforcement learning in this evaluation.

[Paired follow-up](PAIRED.md) compares the Astra 6.3 rule, a pixel control and a complete Astra program. It also tests published physical strip cutouts separately. These results do not change the leaderboard.

## Results

Each row averages 240 trials. The first four development papers account for 96. The six new papers account for 144. The split columns show join recall. Delta is the difference from the pixel control in percentage points. Exact measures absolute cell and rotation. Perfect counts trials placing every distinctive piece correctly.

| Model or control | First four | New six | All joins | Delta | Exact | Perfect |
|---|---:|---:|---:|---:|---:|---:|
| Gemini 4 Neon | 44.49% | 41.70% | 42.81% | +0.87 | 5.29% | 12 |
| GPT 6.3 Astra | 44.32% | 41.37% | 42.55% | +0.61 | 5.29% | 12 |
| Claude Opus 5.5 | 44.38% | 41.25% | 42.50% | +0.56 | 5.31% | 12 |
| GPT 6.1 Sol | 44.33% | 41.25% | 42.48% | +0.54 | 6.34% | 13 |
| GPT 6 Astra | 44.33% | 41.25% | 42.48% | +0.54 | 6.34% | 13 |
| DeepSeek V4.1 Flash 1214 | 44.33% | 41.25% | 42.48% | +0.54 | 6.34% | 13 |
| Claude Fable 5.2 | 44.26% | 41.22% | 42.44% | +0.49 | 3.91% | 9 |
| GPT 6.2 Sol | 44.26% | 41.18% | 42.41% | +0.47 | 4.43% | 9 |
| GPT 6.2 Astra | 44.26% | 41.05% | 42.34% | +0.39 | 5.07% | 10 |
| GPT 6.1 Terra | 43.06% | 39.78% | 41.09% | -0.85 | 4.13% | 9 |
| GPT 6 Sol | 42.71% | 39.67% | 40.88% | -1.06 | 4.48% | 9 |
| GPT 6 Luna | 39.32% | 34.11% | 36.20% | -5.75 | 4.04% | 9 |
| GPT 5.6 Luna | 39.32% | 34.11% | 36.20% | -5.75 | 4.04% | 9 |
| DeepSeek V4 Pro 0813 · empty | 0.00% | 0.00% | 0.00% | -41.94 | 0.00% | 0 |
| Pixel difference | 43.92% | 40.62% | 41.94% | +0.00 | 5.06% | 10 |
| Received order | 0.55% | 0.60% | 0.58% | -41.36 | 0.61% | 0 |

The first thirteen routes supplied their rules before this extension. We kept their four-page outputs and reran their frozen programs on the extra six. Opus 5.5 was added later with the same prompt and limits, then evaluated on all ten. The split is temporal for the original entrants. It is not a blinded holdout. Fable 5.2’s original working rule is included unchanged. DeepSeek V4 Pro reached 4,096 tokens with no visible code. Its single empty submission earns zero on all 240 trials. The other thirteen models and pixel control returned valid boards on every trial.

### Strips and crosscuts

The overall average hides a large difference between strips and crosscuts. These descriptive groups use the same saved trials. The P-7 rows are a subset of the crosscuts. Each percentage is mean join recall.

| Cut group | Trials per rule | Gemini 4 Neon | Pixel difference |
|---|---:|---:|---:|
| Strips | 60 | 98.25% | 97.43% |
| Crosscuts | 180 | 24.33% | 23.45% |
| P-7 only | 60 | 7.60% | 7.00% |

All perfect placements by model-written rules came from strips. Across 2,340 valid crosscut reconstructions (13 rules × 180 trials), none placed every distinctive piece in the correct cell and orientation. These trials reuse ten pages and one submission per model.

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

Each page contributes 24 trials. Under **Data** in the viewer, choose one paper and select a score to inspect the first draw. The [complete matrix](evidence/collection/summary.json) and CSV cover every model.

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

## What the pictures show

Try Form 1099-NEC at 3.9 × 40 mm. On the first shuffle, Gemini 4 Neon’s rule got 120 of 283 eligible joins right. Switch to **Pixel difference**. It got 121 on those same pieces. The only thing that changed was how the program scored each seam.

- **Shreds** lays out the first draw in input order, left to right and top to bottom. The assembler received an array of RGB tiles. We use the saved permutation and half-turns to display those tiles as one image. The signed tile IDs and original page are available to the viewer and scorer only.
- **What it saw** shows the exact text prompt and replays the first candidate pair in the first batch for this paper and cut. The model wrote code from text. Its function received arrays of edge darkness. We show the left piece’s two columns in reading order so the facing pixels sit in the middle. The values come from rerunning candidate selection on the verified input. The empty submission never evaluated a pair.
- **Original** uses the source pixels with the same resampling and boundary padding as the cut. The eight small diagrams show 18 × 24 mm windows centered on a cut. The full paper grid and piece count appear alongside the controls.
- **Verification** regenerates all 240 input hashes and checks all 3,840 rows. For the 80 displayed shuffles we also checked the RGB bytes read back from the Chromium canvas, tile by tile, against the recorded SHA-256 hashes. This checks the rendered inputs independently of the page's rank calculations.

The explanation of inputs and scoring follows the concrete task descriptions in [Gymnasium](https://gymnasium.farama.org/environments/classic_control/cart_pole/). The [PokéAgent leaderboard](https://pokeagent.github.io/leaderboard.html) informed the separation of overall scores from detailed results.

## Sources and scope

The [four original pages](COMMERCIAL.md#four-public-documents) include a void IRS form with fictional entries and an official fictional Social Security statement. Six further pages come from the U.S. Census Bureau, NIST, the U.S. Government Manual, USGS, the Federal Register and IRS. See the [source hashes and page numbers](evidence/collection/sources.json). The NIST illustration is from the [SI Measurement System Chart](https://www.nist.gov/pml/owm/si-measurement-system-chart). We preserved page content and fit each page to A4.

The USGS page credits Natural Earth, **[© OpenStreetMap contributors](https://www.openstreetmap.org/copyright)** and USGS. OpenStreetMap data is available under the [Open Database License](https://opendatacommons.org/licenses/odbl/1-0/). Only the first page of the USGS report is included. Third-party photos from other pages are excluded. See [NIST’s reuse policy](https://www.nist.gov/copyrights-disclaimers), [GovInfo’s policies](https://www.govinfo.gov/about/policies) and [17 USC §105](https://uscode.house.gov/quicksearch/get.plx?title=17&section=105). Agency marks appear in their documentary context. No affiliation or endorsement is implied. No blanket license over third-party materials is granted.

The pages are public and could have appeared in training. Clean scans, white padding and known grid geometry make this easier than recovering bent or overlapping scraps. No test used real private records or measured a physical shredder’s security.

The viewer bundles [DM Sans](https://fontsource.org/fonts/dm-sans) from @fontsource-variable/dm-sans 5.3.1 under the [SIL Open Font License](fonts/OFL.txt) and [Lobe Icons](icons/README.md). [Nano Banana 3](https://openrouter.ai/google/gemini-nano-banana-3) generated the wordmark. The separate $0.0388 artwork charge is excluded from benchmark inference costs.
