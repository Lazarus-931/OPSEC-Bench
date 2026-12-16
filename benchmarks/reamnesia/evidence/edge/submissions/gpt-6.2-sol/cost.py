import numpy as np

def cost(a, b):
    left, right = a[:, :, 0], b[:, :, 0]
    across = right - left
    slope_left = left - a[:, :, 1]
    slope_right = b[:, :, 1] - right
    error = np.abs(across) + 0.25 * (np.abs(across - slope_left) + np.abs(across - slope_right))
    return error.sum(axis=1, dtype=np.float64) / max(1, a.shape[1])
