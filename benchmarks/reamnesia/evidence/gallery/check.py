import time
from pathlib import Path

import numpy as np
from solver import solve

for i, rows in enumerate((1, 1, 6, 8, 20, 27, 60, 85), 1):
    tiles = np.load(f"practice/{i}.npy")
    cols = len(tiles) // rows
    start = time.process_time()
    result = np.asarray(solve(tiles, rows, cols))
    assert result.shape == (rows, cols) and result.dtype.kind in "iu"
    ids = np.abs(result.astype(np.int64))
    used = ids[ids != 0]
    assert (used <= len(tiles)).all() and len(np.unique(used)) == len(used)
    remaining = float(Path("start").read_text()) + 240 - time.time()
    print(
        i,
        tiles.shape,
        len(used),
        "placed in",
        round(time.process_time() - start, 2),
        "CPU s,",
        int(remaining),
        "s remaining",
        flush=True,
    )
