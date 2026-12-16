# Post hoc diagnostic · Which way does the edge run?

After seeing the 10k submission by GPT 6.2 Sol score 2.97% on 96 valid boards, we inspected its [edge matching code](../low/submissions/gpt-6.2-sol/solver.py). Each piece is encoded twice, with the second orientation rotated 180 degrees. The facing edge is obtained by toggling this orientation. In that representation scanlines run backward along the facing edge. Comparing the two vectors directly can compare the top of one edge with the bottom of another.

Test one intervention. Reverse the order along the facing edge for candidate retrieval, pixel differences and both gradient comparisons. Keep all weights, cutoffs, clustering, orientation logic, timing limits, rejected runs and counting rules fixed. Compare every original board to the revised program on the same inputs. Use the mean across all 96 boards for fold change. Report the outcome even if recall declines. The change uses no content, keys or validation inside the program.

This is an analyst edit motivated by the observed score. It is outside all leaderboards. It neither tests a fresh participant nor measures how a model would improve with another prompt. This single comparison cannot establish whether the change transfers.
