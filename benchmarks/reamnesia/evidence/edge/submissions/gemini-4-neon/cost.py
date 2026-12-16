import numpy as np

def cost(a, b):
    a0, a1 = a[:, :, 0], a[:, :, 1]
    b0, b1 = b[:, :, 0], b[:, :, 1]
    pred_b = np.clip(2.0 * a0 - a1, 0.0, 1.0)
    pred_a = np.clip(2.0 * b0 - b1, 0.0, 1.0)
    err = np.abs(a0 - b0) + 0.5 * (np.abs(pred_b - b0) + np.abs(pred_a - a0))
    return np.mean(err, axis=1)
