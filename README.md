# OPSEC-Bench

Benchmarks for measuring what an agent can recover from incomplete evidence.

## [Reamnesia](benchmarks/reamnesia/)

How much of a shredded document can a model put back together? Three frozen Astra programs attempted four public pages at eight commercial cutter dimensions. Only 6 of 288 submissions placed every distinctive piece correctly. The best program recovered 63.65% of eligible joins on average, with 6.87% exact placement.

[Results and research disclosures](benchmarks/reamnesia/COMMERCIAL.md) · [Offline viewer](benchmarks/reamnesia/compare.html) · [Reproduction guide](benchmarks/reamnesia/README.md) · [Master plan](benchmarks/reamnesia/OPSEC-Bench.md)

Open `benchmarks/reamnesia/compare.html` locally after cloning. Choose a size, document and shuffle to inspect the input and all three outputs. The earlier ideal grids, tabletop comparison and 3D replay remain available. All published results are development experiments on simulated cuts.

| Detail of the invoice input | Recreated PDF | Actual pieces rearranged |
|---|---|---|
| [![Invoice input](benchmarks/reamnesia/evidence/details/3.png)](benchmarks/reamnesia/evidence/details/3.png) | [![Generated invoice](benchmarks/reamnesia/evidence/generated/3/scored.png)](benchmarks/reamnesia/evidence/generated/3/answer.pdf) | [![Physical placement](benchmarks/reamnesia/evidence/moved/3/scored.png)](benchmarks/reamnesia/evidence/moved/3/scored.png) |

The repository root retains the original command paths and viewer links for existing users.
