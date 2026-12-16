import numpy as np

def cost(a, b):
    x, y = a[:, :, 0], b[:, :, 0]
    mismatch = np.abs(x - y)
    gradient = np.abs((x - a[:, :, 1]) - (b[:, :, 1] - y))
    n = max(a.shape[1], 1)
    ink = np.minimum(x, y).sum(axis=1) / n
    return (mismatch + 0.35 * gradient).sum(axis=1) / n + 0.1 / (1 + 4 * ink)
