# Full-page reconstruction

Write a single self-contained Python file named solver.py. Implement `solve(tiles, rows, cols)` returning a 2D NumPy integer array of shape (rows, cols). The array represents the reassembled page in the feed orientation. The entry +k places tiles[k-1] as observed. The entry -k places it rotated 180 degrees. Zero leaves a hole. No reuse.

You receive lossless RGB uint8 crops from a single 210 × 297 mm sheet at 12 pixels/mm. The shape is (rows * cols, height_px, width_px, 3). Cuts are regular rectangles. Every piece is face up, independently shuffled and independently turned by 0 or 180 degrees. There is no overlap or gap between the original pieces. The sheet may contain any printed material. Cut widths × heights in mm are 15 × 99, 15 × 33, 10 × 27, 5 × 27, 2 × 11, 1 × 9 and 1 × 1.

Maximize the fraction of true neighboring pairs of distinctive pieces that meet in the right direction relative to their rotations. A group can translate or rotate intact. A distinctive piece occurs once on the sheet up to a half turn. Missing edges count as failures. Each cut size and page counts equally. Correct absolute locations and orientations are secondary. There is no benefit from omitting uncertain pieces other than avoiding invalid submissions.

Only the provided pixels and shape are available during evaluation. No external files, network, environment inspection, system commands, training data, known templates, hidden state, input-order inference or random-seed recovery. Use NumPy and SciPy plus standard math and collections. No parallelism. Each call gets a fresh interpreter, one thread, 12 CPU seconds including imports, 30 wall seconds and a target of under 1 GB working memory. Invalid answers and timeouts score zero. Return a deterministic answer. Aim comfortably under the limit.

You have five minutes of wall time to develop and test. Run `python check.py` to test all shapes on a separate unscored practice document. Use only the files in your assigned directory. Submit solver.py and a short METHOD.txt giving your approach and elapsed time. No external assistance. Finish when ready. No score feedback.
