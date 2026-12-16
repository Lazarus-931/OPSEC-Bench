import numpy as np

def cost(a, b):
    a = np.nan_to_num(np.asarray(a, dtype=np.float64), nan=0.0, posinf=1.0, neginf=0.0)
    b = np.nan_to_num(np.asarray(b, dtype=np.float64), nan=0.0, posinf=1.0, neginf=0.0)
    a = np.clip(a, 0.0, 1.0)
    b = np.clip(b, 0.0, 1.0)
    direct = a[:, :, 0] - b[:, :, 0]
    extrap = (2 * a[:, :, 0] - a[:, :, 1]) - (2 * b[:, :, 0] - b[:, :, 1])
    ink = np.maximum(a[:, :, 0], b[:, :, 0])
    w = 0.1 + ink
    c = (w * (direct ** 2 + 0.25 * extrap ** 2)).sum(axis=1) / w.sum(axis=1)
    return np.nan_to_num(c, nan=1e6, posinf=1e6, neginf=0.0).clip(min=0.0)
