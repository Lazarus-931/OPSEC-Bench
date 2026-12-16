"""Record a fresh six-degree-of-freedom drop of a single P-7 fragment."""

import json
from pathlib import Path

import numpy as np

from .simulation import drop

if __name__ == "__main__":
    _, _, _, frames = drop(1, 1, 1, np.random.default_rng(8162), record=True)
    data = [f[0] for f in frames]
    Path("evidence/frames.js").write_text(
        "const trajectory = " + json.dumps(data) + ";\n"
    )
    print(data[0], data[-1])
