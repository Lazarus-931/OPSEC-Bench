import numpy as np
def cost(a, b):
    edge = a[:, :, 0] - b[:, :, 0]
    slope = (a[:, :, 0] - a[:, :, 1]) - (b[:, :, 1] - b[:, :, 0])
    return np.mean(edge**2 + slope**2, axis=1).astype(float)
