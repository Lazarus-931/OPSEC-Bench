import numpy as np
def cost(a, b):
    a = np.clip(np.nan_to_num(np.asarray(a, dtype=np.float64)), 0.0, 1.0)
    b = np.clip(np.nan_to_num(np.asarray(b, dtype=np.float64)), 0.0, 1.0)
    seam = b[:, :, 0] - a[:, :, 0]
    left = a[:, :, 0] - a[:, :, 1]
    right = b[:, :, 1] - b[:, :, 0]
    error = seam**2 + 0.5 * ((seam - left)**2 + (seam - right)**2)
    return error.sum(axis=1) / max(a.shape[1], 1)
