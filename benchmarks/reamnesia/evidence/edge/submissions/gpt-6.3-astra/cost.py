import numpy as np

def cost(a, b):
    x, y = a[:, :, 0], b[:, :, 0]
    d = y - x
    left = x - a[:, :, 1]
    right = b[:, :, 1] - y
    error = np.abs(d) + 0.5 * (np.abs(d - left) + np.abs(d - right))
    return np.sum(error, axis=1, dtype=np.float64) / max(1, a.shape[1])
