import numpy as np
from scipy.spatial import cKDTree

def solve(tiles, rows, cols):
    n, h, w, _ = tiles.shape
    x = tiles.astype(np.float32)
    gray = x[..., 0] * .299 + x[..., 1] * .587 + x[..., 2] * .114

    sy = min(h, 32)
    yy = np.linspace(0, h - 1, sy).round().astype(int)

    def desc(a, side):
        if side == 0:
            z = a[yy, :min(3, w)]
        elif side == 1:
            z = a[yy, max(0, w - min(3, w)):]
        elif side == 2:
            z = a[:min(3, h), :]
            z = z[:, np.linspace(0, w - 1, min(w, 24)).round().astype(int)]
        else:
            z = a[max(0, h - min(3, h)):, :]
            z = z[:, np.linspace(0, w - 1, min(w, 24)).round().astype(int)]
        if side < 2:
            z = z.mean(axis=1)
        else:
            z = z.mean(axis=0)
        return z.reshape(-1)

    # State 0 is as received, state 1 is turned through 180 degrees.
    d = np.empty((2, n, 4, max(sy, min(w, 24))), np.float32)
    for q in range(2):
        for i in range(n):
            a = gray[i] if q == 0 else gray[i, ::-1, ::-1]
            for s in range(4):
                v = desc(a, s)
                d[q, i, s, :len(v)] = v
                if len(v) < d.shape[-1]:
                    d[q, i, s, len(v):] = 255.0

    trees = {}
    for q in range(2):
        for s in range(4):
            trees[q, s] = cKDTree(d[q, :, s])

    # Weighted union-find for coordinates.
    par = np.arange(n)
    sz = np.ones(n, dtype=np.int32)
    wx = np.zeros(n, dtype=np.int32)
    wy = np.zeros(n, dtype=np.int32)

    def find(a):
        if par[a] == a:
            return a, 0, 0
        p = par[a]
        r, dx, dy = find(p)
        wx[a] += dx
        wy[a] += dy
        par[a] = r
        return r, wx[a], wy[a]

    def unite(a, b, dx, dy):
        ra, ax, ay = find(a)
        rb, bx, by = find(b)
        if ra == rb:
            return (bx - ax == dx and by - ay == dy)
        # position(b)-position(a) must equal (dx,dy)
        if sz[ra] < sz[rb]:
            par[ra] = rb
            wx[ra] = bx - ax - dx
            wy[ra] = by - ay - dy
            sz[rb] += sz[ra]
        else:
            par[rb] = ra
            wx[rb] = dx + ax - bx
            wy[rb] = dy + ay - by
            sz[ra] += sz[rb]
        return True

    candidates = []
    k = min(8, n)
    # Horizontal and vertical joins, with all possible actual orientations.
    for q1 in range(2):
        for s1, s2, delta in ((1, 0, (1, 0)), (3, 2, (0, 1))):
            for i in range(n):
                dist, ind = trees[1-q1, s2].query(d[q1, i, s1], k=k)
                dist = np.atleast_1d(dist)
                ind = np.atleast_1d(ind)
                for z, j in zip(dist, ind):
                    if i != j:
                        candidates.append((float(z), i, int(j), q1, 1-q1,
                                           delta[0], delta[1], s1, s2))
    candidates.sort(key=lambda z: z[0])

    state = np.full(n, -1, np.int8)
    used = [set() for _ in range(n)]
    for cost, a, b, qa, qb, dx, dy, sa, sb in candidates:
        if state[a] >= 0 and state[a] != qa:
            continue
        if state[b] >= 0 and state[b] != qb:
            continue
        if sa in used[a] or sb in used[b]:
            continue
        if not unite(a, b, dx, dy):
            continue
        state[a] = qa
        state[b] = qb
        used[a].add(sa)
        used[b].add(sb)

    # Establish coordinates from the weighted forest.
    pos = np.zeros((n, 2), np.int32)
    for i in range(n):
        _, dx, dy = find(i)
        pos[i] = (dx, dy)

    out = np.zeros((rows, cols), dtype=np.int32)
    filled = set()
    for i in range(n):
        r, c = int(pos[i, 1]), int(pos[i, 0])
        if 0 <= r < rows and 0 <= c < cols and (r, c) not in filled:
            out[r, c] = (i + 1) if state[i] != 1 else -(i + 1)
            filled.add((r, c))

    # Put any disconnected or conflicting pieces into remaining cells.
    rem = [(r, c) for r in range(rows) for c in range(cols)
           if out[r, c] == 0]
    unused = [i for i in range(n) if not np.any(out == i + 1) and
              not np.any(out == -(i + 1))]
    for (r, c), i in zip(rem, unused):
        out[r, c] = (i + 1) if state[i] != 1 else -(i + 1)
    return out
