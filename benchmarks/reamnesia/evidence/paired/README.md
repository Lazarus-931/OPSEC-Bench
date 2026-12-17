# Paired reconstruction study

[Results](../../PAIRED.md) · [Plan](PLAN.md) · [Geometry amendment](AMENDMENT.md) · [Assembly follow-up](ASSEMBLY.md) · [Analysis code](../../opsec_bench/paired/)

Run from the root of the private OpSec-Bench checkout. Use the [ten-paper Python environment](../../requirements.txt) with Python 3.12 and Poppler's `pdfimages`. The benchmark code and original solver submissions at revision `f6daa90` are the source for this supplement. All steps use CPU. No API keys are needed. The replay executes only two reviewed short rules and one complete local program pinned by SHA-256, plus two fixed edits to the complete program.

## Reproduce the numbers without case materials

The output directory must be fresh. The source archive includes the existing simulation sheets and archived placements. The evidence CSVs are sufficient for reading and auditing results without the download.

```sh
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1
d=$(mktemp -d)
python -m unittest discover -s tests -p test_paired.py
python -m opsec_bench.paired.replay "$d/replay.csv"
python -m opsec_bench.paired.overlap "$d/overlap.csv"
cmp "$d/replay.csv" evidence/paired/replay.csv
cmp "$d/overlap.csv" evidence/paired/overlap.csv
```

The replay checks 480 published common-assembler scores and the first 96 previously scored 10k program boards against the original CSVs. All five methods share all 240 input digests. The complete program and its edits ran serially with no per-case timeout. The new runs measure offline quality and are excluded from the official leaderboard. Floating-point and nearest-neighbor results may vary by platform.

## Reproduce the case-material analysis

The optional download contains public case files, which may include sensitive personal information. Keep the download and intermediate data out of source control. All links are public. The study reads the [author’s catalog](https://thijs.net/epstein-files-unshredded/catalog.json), [public JShred](https://jmail.world/jshred) cutout atlases, panel JSON and pixel maps, and three PDF files mirrored by the publisher. It verifies 550 SHA-256 hashes and checks the correspondence of every mask. EFTA00259587 supplies the 109 scan images. EFTA00276772 and EFTA00276784 were inspected for context only. No inference requests use the materials.

```sh
python -m opsec_bench.paired.sources "$d/source" --download
python -m opsec_bench.paired.strips "$d"
python -m opsec_bench.paired.search "$d" "$d/rank.csv" panels half0 half1 scans
python -m opsec_bench.paired.shuffle_check "$d"
python -m opsec_bench.paired.assemble "$d" "$d/assembly.csv"
python -m opsec_bench.paired.summarize "$d" "$d/summary.json"
for item in rank.csv assembly.csv summary.json
do
  cmp "$d/$item" "evidence/paired/$item"
done
```

The shuffle check repeats the rankings after permuting the inputs, independently permuting mates inside each scan in the artificial control. A tie within 1e-10 receives the least favorable rank. Known-panel scoring excludes self-matches. In the artificial control the two halves from one component are distinct objects and can match. For panels the heading of the long axis was chosen from the majority of bounding boxes. The masks define two edge profiles. A neighbor must pass the gap screen in the amendment, a coarse median edge distance check within one width, and reciprocal nearest eligibility. Staggered profiles use the nearest available sample of the original 128 row profile. Reference eligibility is confined to the reviewed panels. It says nothing about omitted fragments. The pools include 7,647 strip faces, including distractors without a reference.

## Files

- `rank.csv` has one row per panel or scan and condition. The half0 and half1 subsets use opposite staggers over the same strip faces. Add their counts of joins and hits, never the panel sizes. Directed ranks have denominator twice the join count. Reciprocal ranks use the join count. The field `both` counts directed hits shared by both rules. The first plan's 11 near-aligned joins use the separate panels dataset.
- `assembly.csv` reports contacts, touched pieces and the largest connected group with reference support in each panel. Expected overlap uses uniform random reassignment of labels within the panel, conditional on predicted contacts at each offset. No layouts are stored.
- `replay.csv` contains integer counts for five methods on 240 inputs. Columns include counts of eligible, proposed and recovered joins and distinctive pieces placed exactly. Each program and control is defined in [replay.py](../../opsec_bench/paired/replay.py).
- `overlap.csv` counts recovered joins in common and checks equality of full signed placements. A second implementation uses inverse piece positions to verify recovered joins.
- `summary.json` holds all estimates and paired intervals. In X_to_Y comparisons the gap is Y minus X. Bounds are in percentage points. The first four and next six papers are separate summaries. Only the historical 16k comparison is read directly without executing that submission.
