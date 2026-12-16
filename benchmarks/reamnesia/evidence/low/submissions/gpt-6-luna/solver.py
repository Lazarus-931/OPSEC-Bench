import numpy as np
from scipy.spatial import cKDTree

def solve(tiles, rows, cols):
    n, h, w, _ = tiles.shape
    m = rows * cols
    a = tiles.astype(np.float32)
    b = a[:, ::-1, ::-1, :]
    images = np.concatenate((a, b), axis=0)

    # State 2*i+f represents tile i with half-turn f.
    # Candidate lists are obtained independently for each edge direction.
    def descriptors(x, axis, side):
        if axis == 1:
            z = x[:, :, side:side+1, :]
        else:
            z = x[:, side:side+1, :, :]
        return z.reshape(len(x), -1)

    # Normalize by the number of edge samples. The tree is only used to
    # propose candidates; final scores use adjacent pixels at the seam.
    def candidate_lists(left, right, k=6):
        tree = cKDTree(right)
        _, ix = tree.query(left, k=min(k, len(right)), workers=1)
        if ix.ndim == 1:
            ix = ix[:, None]
        return ix

    # Horizontal and vertical seam descriptors.
    # States are grouped by their tile index so a tile cannot match itself.
    hr = descriptors(images, 1, w - 1)
    hl = descriptors(images, 1, 0)
    vr = descriptors(images, 0, h - 1)
    vl = descriptors(images, 0, 0)

    # Reduce descriptor dimensions for the fine-cut cases while retaining
    # variation along the edge.
    def reduce_edge(d, samples, keep=12):
        if samples <= keep:
            return d
        c = d.reshape(len(d), samples, 3)
        ix = np.linspace(0, samples - 1, keep).astype(int)
        return c[:, ix, :].reshape(len(d), -1)

    hr2 = reduce_edge(hr, h)
    hl2 = reduce_edge(hl, h)
    vr2 = reduce_edge(vr, w)
    vl2 = reduce_edge(vl, w)

    hc = candidate_lists(hr2, hl2)
    vc = candidate_lists(vr2, vl2)

    # Compatibility score for placing state j immediately to the right/below i.
    def hscore(i, j):
        x = images[i, :, -1, :]
        y = images[j, :, 0, :]
        return float(np.mean((x - y) ** 2))

    def vscore(i, j):
        x = images[i, -1, :, :]
        y = images[j, 0, :, :]
        return float(np.mean((x - y) ** 2))

    # Build a compact set of plausible directed joins.
    edges = []
    for i in range(2 * m):
        ti = i % m
        for q in hc[i]:
            j = int(q)
            if j % m != ti:
                edges.append((hscore(i, j), i, j, 0))
        for q in vc[i]:
            j = int(q)
            if j % m != ti:
                edges.append((vscore(i, j), i, j, 1))
    edges.sort(key=lambda e: e[0])

    board = np.zeros((rows, cols), dtype=np.int64)
    used = np.zeros(m, dtype=bool)
    state = np.full((rows, cols), -1, dtype=np.int32)

    # Seed with the best available join, then grow the board from its
    # neighboring cells by the strongest compatible proposed join.
    if edges:
        _, i, j, direction = edges[0]
        if direction == 0:
            r, c = 0, 0
            state[r, c], state[r, c + 1] = i, j
            used[i % m] = used[j % m] = True
        elif rows > 1:
            r, c = 0, 0
            state[r, c], state[r + 1, c] = i, j
            used[i % m] = used[j % m] = True

    if not used.any():
        state[0, 0] = 0
        used[0] = True

    # Greedy frontier placement; candidates are ranked by local seam error.
    for _ in range(m):
        best = None
        for r in range(rows):
            for c in range(cols):
                if state[r, c] < 0:
                    continue
                s = int(state[r, c])
                if c + 1 < cols and state[r, c + 1] < 0:
                    for j in hc[s]:
                        j = int(j)
                        if not used[j % m]:
                            z = (hscore(s, j), r, c + 1, j)
                            if best is None or z < best:
                                best = z
                if r + 1 < rows and state[r + 1, c] < 0:
                    for j in vc[s]:
                        j = int(j)
                        if not used[j % m]:
                            z = (vscore(s, j), r + 1, c, j)
                            if best is None or z < best:
                                best = z
        if best is None:
            p = np.argwhere(state < 0)
            if len(p) == 0:
                break
            r, c = map(int, p[0])
            t = int(np.flatnonzero(~used)[0])
            state[r, c] = 2 * t
            used[t] = True
        else:
            _, r, c, j = best
            state[r, c] = j
            used[j % m] = True

    out = np.zeros((rows, cols), dtype=np.int64)
    for r in range(rows):
        for c in range(cols):
            s = int(state[r, c])
            if s >= 0:
                t = s % m
                out[r, c] = (t + 1) if s < m else -(t + 1)
    return out
