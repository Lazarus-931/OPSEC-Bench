# Can pixel matching explain the Epstein file reconstructions?

**Pixel matching came close to the short Astra rule. Neither rule came close to rebuilding the reviewed panels.** In a separate experiment on ten documents with known answers, replacing the matching step inside Astra’s full program reduced mean join recovery by 4.47 percentage points. The small leaderboard gap describes one part of reconstruction.

## What was actually claimed?

In [Thijs Simonian’s account](https://thijs.net/posts/epstein-files-unshredded), the team started from 109 pages of scans, extracted 17,637 cutouts, and estimated 9,772 physical pieces. It reported placing 8,768 pieces, or **89.73% by count**, and released 182 reviewed panels in [JShred](https://jmail.world/jshred). A panel can be partial. The 89.73% calculation uses the project-wide count. The public panels and the full project have different scopes. Multiple agents could compare the two sides, consult earlier FBI reconstructions and use online information. We do not have the complete agent sessions, human decisions or a verified map of the original documents.

A piece can be placed anywhere. A stronger test asks whether it has the right neighbors. We tested that separately, using the released positions as a reference for the real strips and known originals for controlled cuts. **No accuracy comparison to 89.73% is valid.** That number counts claimed placements.

## 1. Matching real strip edges

From all 182 panels we read 11,155 displayed placements with 9,911 distinct source keys. We verified every cutout mask against the public location map. We excluded all 2,400 occurrences of the 1,156 repeated keys, 244 insufficiently elongated pieces and 864 with incomplete sampled profiles. The remaining 7,647 strip faces can include opposite sides of the same physical piece.

We identified 8,412 staggered neighbor contacts involving 6,660 faces across 132 panels. Each contact supplied two directions, for **16,824 choices**. The pool retained distractors even from panels with no qualifying contact. Each query in the pooled test searched 15,292 possible edges. Published coordinates defined the reference only. The scoring functions received grayscale profiles, with neither ID nor text as a separate feature.

The first two runs pooled the whole release. The last three supplied the correct panel and orientation. “Inset” moves four rendered pixels inward from the mask. “Sliding” also searches relative shifts of up to 16 of 64 samples. All gaps below are the Astra value minus the pixel value, in percentage points. Intervals describe the resampled gap.

| Search | Pixel first | Astra first | Gap | 95% interval | Random |
|---|---:|---:|---:|---:|---:|
| All panels, boundary | 51 (0.303%) | 56 (0.333%) | +0.030 | -0.015 to +0.076 | 0.0065% |
| All panels, inset | 240 (1.427%) | 279 (1.658%) | +0.232 | +0.080 to +0.426 | 0.0065% |
| Known panel, boundary | 456 (2.710%) | 497 (2.954%) | +0.244 | +0.073 to +0.436 | 1.4386% |
| Known panel, inset | 1,097 (6.520%) | 1,090 (6.479%) | -0.042 | -0.349 to +0.284 | 1.4386% |
| Known panel, inset and sliding | 931 (5.534%) | 907 (5.391%) | -0.143 | -0.358 to +0.070 | 1.4386% |

At the boundary, the rules agreed with the reference on the same 40 directed choices. Pixel alone added 11 and Astra alone added 16. Neither exceeded 0.34% agreement. Moving the sampling point inward helped both methods more than changing the rule. With panel and orientation supplied, pixel matching narrowly led in two variants. Both intervals span zero.

A reciprocal match requires both ends of a reference contact to choose each other first. Top five counts directed choices with the reference at rank five or better. A tie receives its worst possible rank.

| Search | Pixel top five | Astra top five | Pixel reciprocal | Astra reciprocal |
|---|---:|---:|---:|---:|
| All panels, boundary | 120 | 143 | 14 | 15 |
| All panels, inset | 460 | 524 | 82 | 96 |
| Known panel, boundary | 1,634 | 1,587 | 118 | 121 |
| Known panel, inset | 2,755 | 2,679 | 298 | 288 |
| Known panel, inset and sliding | 2,610 | 2,575 | 242 | 239 |

## 2. Can those choices form coherent groups?

For this follow-up both methods received panel membership, strip orientation and the staggered layout assumption. We merged compatible matches into groups, rejected overlaps and counted all resulting contacts. The denominator is 8,412 reference contacts. A missing agreement could reflect an incorrect prediction, reference error or a geometric exclusion. No document contents or layouts are redistributed.

| Assembly | Pixel contacts | Astra contacts | Gap | 95% interval | Largest group, pixel / Astra |
|---|---:|---:|---:|---:|---:|
| Boundary | 166 (1.97%) | 162 (1.93%) | -0.048 | -0.292 to +0.206 | 4 / 5 |
| Inset | 400 (4.76%) | 409 (4.86%) | +0.107 | -0.194 to +0.414 | 6 / 7 |
| Inset and sliding | 319 (3.79%) | 352 (4.18%) | +0.392 | +0.095 to +0.700 | 8 / 9 |

The inset run connected 7,441 faces for Pixel difference and 7,431 for the Astra rule. Only **734 and 746 faces**, respectively, touched even one reference-supported contact. Each method proposed over 9,000 contacts. The expected overlap after uniformly relabeling pieces within each panel was about 68 contacts for either method. Both beat random relabeling. Neither established a credible page reconstruction. The largest groups above count faces linked by shared contacts only.

## 3. A check with known answers

We independently extracted the embedded rasters from all 109 pages of [the source scan](https://epstein-data.com/pdf/EFTA00259587.pdf) using Poppler. A fixed threshold and shape filter selected 10,044 scan components. These can include repeated sides and segmentation errors. We cut each down the middle digitally, kept the original orientation and looked for each half’s partner among the halves on that same scan. These new internal seams have a known answer and avoid the damage on the actual cut edges.

Pixel difference recovered **18,645 of 20,088 directions (92.82%)**. The Astra rule recovered **18,902 (94.10%)**. The gap was +1.28 points, with a 95% board bootstrap interval of +0.93 to +1.67. Reciprocal matches were 8,897 and 9,064 of 10,044. Uniform guessing averaged 1.09%. Independently permuting the halves reproduced every board count. High performance on these clean synthetic seams does not transfer to the original physical seams.

## 4. Controlled replay on ten documents

All five programs saw the same 240 shuffled boards from ten documents, eight commercial cut dimensions and three shuffles. We paired inputs by SHA-256. Join recall measures the share of eligible neighbors that remain together in the correct relative orientation. A globally inverted sheet keeps its joins. Exact placement also requires the original cell and upright orientation. Each board has equal weight.

The common horizontal assembler used the published Pixel difference and short Astra rules. The separate 10k-token Astra submission searches in two directions and packs groups in two dimensions. We also ran two edits to that program. The raw swap replaces its final seam cost with mean squared error on its own transformed ink values. The normalized swap instead sums squared errors and retains its ink normalization and offsets. Both keep Astra’s candidate search, earlier feature processing and packing. Neither is a standalone pixel baseline.

| Program | All joins | Strips | Crosscuts | P-7 | Exact | Perfect boards |
|---|---:|---:|---:|---:|---:|---:|
| Pixel difference | 41.94% | 97.43% | 23.45% | 7.00% | 5.06% | 10 |
| Astra short rule | 42.55% | 97.93% | 24.09% | 7.49% | 5.29% | 12 |
| Full program, raw swap | 58.76% | 98.17% | 45.63% | 18.58% | 6.34% | 8 |
| Full program, normalized swap | 58.92% | 98.02% | 45.89% | 18.45% | 6.81% | 10 |
| Astra full program | 63.23% | 98.17% | 51.58% | 24.46% | 8.59% | 11 |

P-7 is a 60-board subset of the 180 crosscuts. The 60 strip boards have one row. Perfect means every distinctive piece is in the right cell and orientation. All three perfect crosscut runs by the full program came from the Declaration of Independence. Neither common-assembler rule achieved a perfect crosscut board.

**Equivalence check.** With the common assembler, Astra won 155 boards on joins, tied 54 and lost 31. Its lead was 0.606 points. The paired 95% interval was +0.194 to +1.110. A two-sided 90% interval of +0.248 to +1.023 just misses the illustrative ±1 point range. That margin came from the question after the leaderboard was known. We cannot conclude equivalence within it. Exact placement differed by +0.233 points, with a much wider 95% interval of −3.296 to +3.763.

**Same scores or same answers?** Only 30 of 240 signed boards were identical. Across 1,604,478 eligible join occurrences the common rules recovered 180,482 of the same joins. Pixel alone recovered 6,226 and Astra alone recovered 17,724. Pixel therefore found 91.06% of the joins Astra found. These pooled counts weight large boards more heavily than leaderboard means.

**Inside the full program.** The intact program gained 4.466 points over the raw swap (95% interval +1.66 to +7.44) and 4.308 over the normalized swap (+1.42 to +7.36). On strips the raw swap and original both rounded to 98.17%. On crosscuts the lead was 5.95 points. The intact program led the standalone baseline by 21.29 points. That last comparison changes several things together. The swaps also change the scale seen by the program’s fixed thresholds, so neither gap isolates a pure reasoning effect.

### Join recovery by cut

Each row averages 30 trials. Wins, ties and losses compare the short Astra rule with Pixel difference before rounding.

| Group | Pixel | Short rule | Raw swap | Norm. swap | Full | W / T / L |
|---|---:|---:|---:|---:|---:|---:|
| 11.8 mm strip | 96.47% | 97.45% | 97.25% | 97.65% | 97.84% | 3 / 26 / 1 |
| 5.8 mm strip | 98.40% | 98.41% | 99.09% | 98.40% | 98.50% | 3 / 21 / 6 |
| 5.8 × 50 mm | 43.89% | 44.48% | 83.10% | 84.76% | 83.29% | 18 / 6 / 6 |
| 3.9 × 40 mm | 41.06% | 41.11% | 75.06% | 75.06% | 80.53% | 16 / 0 / 14 |
| 1.9 × 15 mm | 24.60% | 25.81% | 47.39% | 47.25% | 57.49% | 29 / 0 / 1 |
| 0.78 × 11 mm | 17.12% | 18.16% | 31.08% | 31.35% | 39.26% | 30 / 0 / 0 |
| 1 × 5 mm | 9.97% | 10.61% | 22.13% | 22.21% | 28.91% | 29 / 1 / 0 |
| 0.7 × 3.5 mm | 4.04% | 4.36% | 15.02% | 14.69% | 20.02% | 27 / 0 / 3 |

### Join recovery by document

Each paper contributes 24 boards. The first four were existing development examples. On those same 96 hashes, the historical 16k Astra submission scored 64.59% and the historical 10k submission scored 69.32%. The latter program also ran on the six extra documents for this analysis. The two submissions came from different prompts and budgets. Neither represents the workflow in the original JShred project.

| Group | Pixel | Short rule | Raw swap | Norm. swap | Full | W / T / L |
|---|---:|---:|---:|---:|---:|---:|
| Declaration of Independence | 44.82% | 45.36% | 68.85% | 69.23% | 79.26% | 18 / 6 / 0 |
| 1099-NEC · fictional | 40.38% | 40.37% | 52.85% | 51.68% | 51.78% | 9 / 9 / 6 |
| SSA · Wanda Worker | 41.61% | 42.10% | 60.78% | 61.56% | 65.40% | 18 / 3 / 3 |
| Nix v. Hedden · tomatoes | 48.87% | 49.45% | 72.56% | 71.98% | 80.83% | 16 / 8 / 0 |
| Census questionnaire | 39.42% | 39.77% | 52.88% | 53.67% | 54.05% | 12 / 6 / 6 |
| SI measurement chart | 51.24% | 52.70% | 67.55% | 67.07% | 79.89% | 18 / 6 / 0 |
| U.S. Constitution | 35.21% | 35.03% | 44.54% | 43.47% | 44.29% | 14 / 4 / 6 |
| Pacific Northwest earthquakes | 43.76% | 46.14% | 64.62% | 65.40% | 72.30% | 21 / 3 / 0 |
| Honey assessment rule | 35.83% | 36.46% | 52.70% | 53.11% | 54.99% | 15 / 3 / 6 |
| Form 1040 | 38.28% | 38.12% | 50.33% | 52.05% | 49.50% | 14 / 6 / 4 |

## How to read these results

- **What the original project achieved.** Producing a reviewed archive with back-side checks and contextual verification is a larger task than comparing one pair of edges. The archive supplied the real test’s cutouts and reference positions. A high score would show agreement with those positions. A low score cannot disprove them.
- **What we held fixed.** Each pair of methods used identical candidate pools and edge sampling. Pixel difference is mean squared darkness difference. The short Astra rule adds a penalty for discontinuities in the local gradient to an absolute-difference score. The exhaustive physical test used mathematically equivalent double-precision formulas. The leaderboard replay used the archived functions directly. No prompt, text, person names, FBI solutions or web search results were supplied to these solvers.
- **What changed during analysis.** The [original plan](evidence/paired/PLAN.md) required 70% overlap of full edges. It left just 11 pairs and yielded zero pooled first choices for either rule out of 22 directions. We recorded a [geometry amendment](evidence/paired/AMENDMENT.md) before evaluating either rule on the panels. The main diagnostic now compares upper and lower half-edges, with at least 70% half overlap, gap no more than 40% of the narrower median width and reciprocal nearest boundaries. The [group assembly test](evidence/paired/ASSEMBLY.md) was added after seeing first-choice results. The analysis was not independently preregistered.
- **What the intervals mean.** We used 50,000 paired percentile bootstrap draws with seed 20261217, resampling ten documents, 109 scan pages, or 121 panel groups after linking declared front/back pairs with usable contacts. All associated observations travel together. Shared content between panels, shared distractors and uncertain layout labels limit interpretation. No correction for exploratory comparisons. One submitted program per condition cannot measure model-to-model sampling variability.
- **What we did not test.** No fresh model calls, training, newly photographed physical samples or agent workflow replication. We made public-source downloads and ran local CPU code. We neither fed answers to a model nor chose a best seed. Using already segmented and deskewed cutouts gives both rules assistance. The raw scans were used only for the artificial seam control. The [FBI lab report](https://epstein-data.com/pdf/EFTA00276772.pdf) also cautions that its own reconstruction is partial.
- **What would settle the stronger claim.** Freeze the full agents and a classical pipeline before testing on a new mixed batch with independently scanned originals, hidden identities and matched wall time, tools and human review. Score confirmed contacts, coverage, exact placements and recovered content separately. On this archive, independent adjudication of a blinded sample would be the next best check.

## Evidence and replay

[Board scores](evidence/paired/replay.csv) · [Shared joins](evidence/paired/overlap.csv) · [Edge ranks by group](evidence/paired/rank.csv) · [Assembly counts](evidence/paired/assembly.csv) · [All estimates](evidence/paired/summary.json) · [Input digests](evidence/paired/sources.sha256) · [Reproduction instructions](evidence/paired/README.md)

The public benchmark remains unchanged. No raw case materials, candidate identities, layouts or provider receipts are included in this supplement.
