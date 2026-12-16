import numpy as np
def cost(a, b):
    a0, a1 = a[:, :, 0], a[:, :, 1]
    b0, b1 = b[:, :, 0], b[:, :, 1]
    seam = (b0 - a0) ** 2
    left_slope = a0 - a1
    right_slope = b1 - b0
    curvature = (left_slope - (b0 - a0)) ** 2 + (right_slope - (b0 - a0)) ** 2
    c = np.mean(seam + 0.5 * curvature, axis=1)
    return np.nan_to_num(c, nan=1e6, posinf=1e6, neginf=0.0).astype(np.float64)
