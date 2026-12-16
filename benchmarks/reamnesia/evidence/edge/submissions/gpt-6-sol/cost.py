import numpy as np

def cost(a, b):
    left, left_inner = a[:, :, 0], a[:, :, 1]
    right, right_inner = b[:, :, 0], b[:, :, 1]
    seam = np.abs(left - right)
    slope = np.abs((left - left_inner) - (right_inner - right))
    return np.nan_to_num(np.mean(seam + 0.5 * slope, axis=1),
                         nan=1.0, posinf=1.0, neginf=1.0)
