import numpy as np
def cost(a, b):
    a = np.clip(np.nan_to_num(a.astype(np.float64)), 0.0, 1.0)
    b = np.clip(np.nan_to_num(b.astype(np.float64)), 0.0, 1.0)
    seam = b[:, :, 0] - a[:, :, 0]
    left = a[:, :, 0] - a[:, :, 1]
    right = b[:, :, 1] - b[:, :, 0]
    error = 0.5 * seam**2 + 0.25 * ((seam - left)**2 + (seam - right)**2)
    return error.sum(axis=1) / max(a.shape[1], 1)
