import numpy as np
def cost(a, b):
    a, b = np.asarray(a, dtype=np.float64), np.asarray(b, dtype=np.float64)
    edge = a[:, :, 0] - b[:, :, 0]
    slope = (a[:, :, 0] - a[:, :, 1]) - (b[:, :, 1] - b[:, :, 0])
    return np.nan_to_num(np.mean(edge * edge + slope * slope, axis=1), nan=np.inf, posinf=np.finfo(float).max, neginf=0.0)
