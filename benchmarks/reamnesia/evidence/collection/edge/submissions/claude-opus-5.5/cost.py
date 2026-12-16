import numpy as np

def cost(a, b):
    a = np.nan_to_num(np.asarray(a, dtype=np.float64)); b = np.nan_to_num(np.asarray(b, dtype=np.float64))
    pl = 2 * a[:, :, 0] - a[:, :, 1]  # extrapolate left fragment one step right
    pr = 2 * b[:, :, 0] - b[:, :, 1]  # extrapolate right fragment one step left
    d = 0.5 * (np.abs(pl - b[:, :, 0]) + np.abs(pr - a[:, :, 0])) + 0.5 * np.abs(a[:, :, 0] - b[:, :, 0])
    w = 0.1 + np.maximum(a[:, :, 0], b[:, :, 0])  # emphasize ink regions
    c = (d * w).sum(1) / np.maximum(w.sum(1), 1e-9)
    return np.nan_to_num(np.maximum(c, 0.0), nan=1e6, posinf=1e6)
