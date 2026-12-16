import numpy as np

def cost(a, b):
    seam = b[:, :, 0] - a[:, :, 0]
    left = a[:, :, 0] - a[:, :, 1]
    right = b[:, :, 1] - b[:, :, 0]
    error = seam**2 + 0.25 * ((seam - left)**2 + (seam - right)**2)
    return error.sum(axis=1, dtype=np.float64) / max(1, a.shape[1])
