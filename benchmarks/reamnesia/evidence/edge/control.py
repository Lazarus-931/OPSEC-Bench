import numpy as np


def cost(a, b):
    return np.mean((a[:, :, 0] - b[:, :, 0]) ** 2, axis=1)
