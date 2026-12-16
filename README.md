# OPSEC-Bench

Benchmarks for measuring what an agent can recover from incomplete evidence.

## [Reamnesia](benchmarks/reamnesia/)

How much of a shredded document can a model put back together? Reamnesia tests four public pages at eight commercial cutter dimensions, from 18 strips to 25,500 fragments. Each solver sees the same 96 shuffles.

[Study and disclosures](benchmarks/reamnesia/GALLERY.md) · [Offline viewer](benchmarks/reamnesia/compare.html) · [Commercial cutter sources](benchmarks/reamnesia/COMMERCIAL.md) · [Reproduction guide](benchmarks/reamnesia/README.md) · [Master plan](benchmarks/reamnesia/OPSEC-Bench.md)

In the 13-route OpenRouter follow-up, GPT 6.3 Astra led mean join recall at **69.32%**. GPT 6.2 Astra led exact placement at **15.04%**. Four responses reached the token limit without visible code. The separate assisted comparison uses a common assembler and a model-free pixel control.

Open `benchmarks/reamnesia/compare.html` locally after cloning. Choose a page, cut size and shuffle to compare real output boards. The timed coding agents, older transfer study, ideal grids, tabletop comparison and 3D replay remain available. These are development results on simulated cuts.

| Detail of the invoice input | Recreated PDF | Actual pieces rearranged |
|---|---|---|
| [![Invoice input](benchmarks/reamnesia/evidence/details/3.png)](benchmarks/reamnesia/evidence/details/3.png) | [![Generated invoice](benchmarks/reamnesia/evidence/generated/3/scored.png)](benchmarks/reamnesia/evidence/generated/3/answer.pdf) | [![Physical placement](benchmarks/reamnesia/evidence/moved/3/scored.png)](benchmarks/reamnesia/evidence/moved/3/scored.png) |

The repository root retains the original command paths and viewer links for existing users.
