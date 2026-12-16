# Reconstruct a shuffled page

Write one self-contained solver.py defining solve(tiles, rows, cols). Input tiles is a uint8 NumPy RGB array shaped (rows*cols, height_px, width_px, 3). Return an integer array of shape (rows, cols) representing the reassembled page. Place tile k-1 with +k as received, or -k to rotate it 180 degrees. A zero leaves a hole. Never reuse a tile.

The sheet is A4 portrait. Lossless face-up crops are shuffled and independently turned by 0 or 180 degrees. Cuts align in a rectangular grid. Boundary scraps are padded with white at the right or bottom of a nominal tile before random turns. No overlap or missing pieces. The document can contain any printed material. These are the eight possible shapes, listed as rows, columns, tile height and width in pixels.

    1   18   2970 118
    1   37   2970  58
    6   37    500  58
    8   54    400  39
   20  111    150  19
   27  270    110   8
   60  210     50  10
   85  300     35   7

Maximize join recall. Among all true neighboring pairs of distinctive pieces, what fraction meet in the right relative direction with the right rotations anywhere on your board? A group can translate or turn by 180 degrees together. A distinctive piece occurs once in the source up to a half turn. Missing edges count against recall. Exact cell and rotation are secondary. Each size and page counts equally.

The solver may use NumPy and SciPy, standard math and collections, and the supplied pixels and shape only. No file access, environment inspection, network, system commands, external data, templates, hidden state, input-order inference, or seed recovery. Use a deterministic algorithm. One fresh interpreter per board, one thread, 12 CPU seconds including imports, 30 wall seconds and a target below 1 GB working memory. Invalid answers, errors and timeouts score zero. Aim comfortably under the limit.

Your development budget is 240 seconds after running begin.py. Write a working solver early. You may run check.py on separate practice data for validity and time only. Use only your assigned directory and the provided interpreter. Limit computation to one thread. Do not consult external resources or other users or agents. Write a short METHOD.txt describing the algorithm. Run touch DONE when finished. At the deadline the last saved solver is frozen automatically, even if you are still working. No test feedback or revisions.
