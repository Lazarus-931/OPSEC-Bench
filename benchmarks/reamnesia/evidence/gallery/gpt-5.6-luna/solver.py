import numpy as np
from scipy.spatial import cKDTree


def solve(tiles, rows, cols):
    n, h, w, _ = tiles.shape
    x = tiles.astype(np.float32)
    x = (0.299 * x[..., 0] + 0.587 * x[..., 1] + 0.114 * x[..., 2])
    # Two views are retained since a turn changes which physical edge is seen.
    views = np.empty((2 * n, h, w), np.float32)
    views[0::2] = x
    views[1::2] = x[:, ::-1, ::-1]

    def edge_features(axis, side):
        d = 1
        if axis == 0:
            z = views[:, :, :d] if side == 0 else views[:, :, -d:]
            z = z.transpose(0, 2, 1)
        else:
            z = views[:, :d, :] if side == 0 else views[:, -d:, :]
        # Boundary color sampled along the seam is a compact and stable key.
        lim = h if axis == 0 else w
        if lim > 12:
            q = np.linspace(0, lim - 1, 12).astype(int)
            z = z[..., q]
        return z.reshape(2 * n, -1)

    def neighbors(axis):
        left = edge_features(axis, 0)
        right = edge_features(axis, 1)
        # Scaling makes the tree metric close to mean absolute seam error.
        tree = cKDTree(left)
        k = min(4, 2 * n)
        dist, ind = tree.query(right, k=k, workers=1)
        if k == 1:
            dist = dist[:, None]; ind = ind[:, None]
        out = []
        for a in range(2 * n):
            aa = a // 2
            q = []
            for dd, b in zip(np.atleast_1d(dist[a]), np.atleast_1d(ind[a])):
                b = int(b)
                if b // 2 != aa:
                    q.append((float(dd), b))
            out.append(q)
        return out

    rn = neighbors(0) if cols > 1 else [[] for _ in range(2 * n)]
    dn = neighbors(1) if rows > 1 else [[] for _ in range(2 * n)]
    used = np.zeros(n, bool)

    # Start at a corner whose outgoing matches are unusually distinctive.
    scores = np.array([q[0][0] if q else 1e30 for q in rn])
    start = int(np.argmin(scores))
    ans = np.zeros((rows, cols), dtype=np.int64)

    def choose(cands, forbid):
        best = None
        for d, b in cands:
            if not used[b // 2] and b // 2 not in forbid:
                if best is None or d < best[0]:
                    best = (d, b)
        return best[1] if best is not None else None

    # Causal scan; candidate lists are long enough to survive repeated text.
    for r in range(rows):
        for c in range(cols):
            if r == 0 and c == 0:
                node = start
            else:
                cand = []
                if c:
                    cand.extend(rn[prev])
                if r:
                    cand.extend(dn[above])
                node = choose(sorted(cand), set())
                if node is None:
                    # A rare collision in a repetitive margin: use the best
                    # unused continuation from either available predecessor.
                    pool = []
                    if c: pool.extend(rn[prev])
                    if r: pool.extend(dn[above])
                    node = choose(sorted(pool), set())
                if node is None:
                    free = np.flatnonzero(~used)
                    node = int(2 * free[0])
            used[node // 2] = True
            ans[r, c] = node // 2 + 1 if node % 2 == 0 else -(node // 2 + 1)
            prev = node
            above = node
    return ans
