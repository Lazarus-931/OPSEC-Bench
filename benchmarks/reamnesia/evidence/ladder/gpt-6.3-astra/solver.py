import numpy as np
from scipy.spatial import cKDTree


def propose(t, axis, stats):
    if axis:
        t = t.swapaxes(1, 2)
    n, h, w, c = t.shape
    size = n * 2
    big = n > 10000

    def edge(k):
        return (
            np.stack((t[:, :, -1 - k], t[:, ::-1, k]), axis=1)
            .reshape(size, h, 3)
            .astype(np.float32)
        )

    a = edge(0)
    b = edge(1)
    g = a - b
    desc = a + 0.32 * g
    flat = np.ptp(a, axis=1).max(1)
    active = np.where((flat > 0) | (np.abs(g).max((1, 2)) > 0))[0]
    if not big:
        optimal = np.zeros(size, dtype=float)
        stats.append((a, optimal))
    if len(active) < 4:
        return []
    k = 6 if big else 19 if n > 1000 else min(size, 50)
    if n > 1000:
        d = 6 if big else min(12, h)
        while h % d:
            d -= 1
        x = desc.reshape(size, d, -1, 3).mean(2)
        lum = x.mean(2)
        chrom = x.mean(1)
        feat = np.column_stack([lum, (chrom[:, :2] - chrom[:, 2:]) * 0.55])
        if big:
            feat = feat[:, :7]
            keys = np.ascontiguousarray(feat[active]).view("V28").ravel()
            _, inv, counts = np.unique(keys, return_inverse=True, return_counts=True)
            active = active[counts[inv.ravel()] <= 12]
            if len(active) < 9:
                return []
        tree = cKDTree(feat[active], leafsize=20)
        idx = active[
            tree.query(
                np.column_stack([lum[:, ::-1], feat[:, d:]])[active],
                k=min(k, len(active)),
                eps=0.7 if big else 0.18,
            )[1]
        ]
    else:
        d = min(135, h)
        while h % d:
            d -= 1
        x = desc.reshape(size, d, -1, 3).mean(2)
        mat = x.reshape(size, -1)
        norm = (mat**2).sum(1)
        dist = norm[None, :] - 2 * x[active, ::-1].reshape(len(active), -1) @ mat.T
        idx = np.argpartition(dist, k - 1, axis=1)[:, :k]
    base = np.abs(g).mean((1, 2))
    results = []
    batch = max(5, 220000 // (k * h))
    for start in range(0, len(active), batch):
        i = active[start : start + batch, None]
        j = idx[start : start + batch]
        delta = a[j, ::-1] - a[i]
        loss = np.abs(delta).mean((2, 3))
        loss += 0.38 * (
            np.abs(delta - g[i]).mean((2, 3)) + np.abs(delta + g[j, ::-1]).mean((2, 3))
        )
        loss -= 0.21 * (base[i] + base[j])
        loss[i // 2 == j // 2] = 1e6
        order = np.argsort(loss, axis=1)
        costs = np.take_along_axis(loss, order, 1)
        candidates = np.take_along_axis(j, order, 1)
        if not big:
            optimal[i[:, 0]] = np.abs(a[candidates[:, 0], ::-1] - a[i[:, 0]]).mean(
                (1, 2)
            )
        m = min(1 if big else 4, k - 1, len(active) - 1)
        ref = costs[:, 1]
        tail = costs[:, min(costs.shape[1] - 1, 6)]
        for r in range(m):
            v = costs[:, r]
            eps = 0.018 + 1.0 / h
            margin = np.log((ref + eps) / (v + eps))
            rel = np.log((tail + eps) / (v + eps))
            score = margin + 0.28 * np.minimum(rel, 2.5)
            valid = np.where((score > 0.015) & (v < 500) & (tail < 500))[0]
            results.extend(
                zip(
                    i[valid, 0].tolist(),
                    candidates[valid, r].tolist(),
                    score[valid].tolist(),
                )
            )
    votes = {}
    for i, j, s in results:
        key = (i, j) if i < j else (j, i)
        votes[key] = votes.get(key, 0) + s
    return [(s, i, j, axis) for (i, j), s in votes.items()]


def solve(tiles, rows, cols):
    n = len(tiles)
    stats = []
    edges = propose(tiles, 0, stats) + propose(tiles, 1, stats)
    edges.sort(reverse=True)
    owner = list(range(n))
    pos = [(0, 0, 1)] * n
    groups = [{(0, 0): i} for i in range(n)]
    bounds = [(0, 0, 0, 0)] * n

    def join(i, j, ax):
        p, q = i // 2, j // 2
        u, v = owner[p], owner[q]
        if u == v:
            return
        if len(groups[u]) < len(groups[v]):
            p, q, u, v, i, j = q, p, v, u, j, i
        y, x, sg = pos[p]
        yy, xx, tg = pos[q]
        step = sg * (1 - 2 * (i % 2))
        m = -step * tg * (1 - 2 * (j % 2))
        dy = y + step * ax - m * yy
        dx = x + step * (1 - ax) - m * xx
        a, b, c, d = bounds[u]
        e, f, g, h = bounds[v]
        if m < 0:
            e, f, g, h = -f, -e, -h, -g
        a, b, c, d = min(a, e + dy), max(b, f + dy), min(c, g + dx), max(d, h + dx)
        if b - a >= rows or d - c >= cols:
            return
        one, two = groups[u], groups[v]
        for cy, cx in two:
            if (m * cy + dy, m * cx + dx) in one:
                return
        if n < 10000 and len(one) > 1:
            tested = 0
            for (cy, cx), tile in two.items():
                y, x = m * cy + dy, m * cx + dx
                for ry, rx, direction, axis in (
                    (y, x + 1, 1, 0),
                    (y, x - 1, -1, 0),
                    (y + 1, x, 1, 1),
                    (y - 1, x, -1, 1),
                ):
                    other = one.get((ry, rx))
                    if other is None or (other == p and tile == q):
                        continue
                    z = tile * 2 + (m * pos[tile][2] != direction)
                    r = other * 2 + (pos[other][2] == direction)
                    vals, best = stats[axis]
                    err = np.abs(vals[z] - vals[r, ::-1]).mean()
                    if err > 2.5 * max(best[z], best[r]) + 1.8:
                        return
                    tested += 1
                if tested >= 10:
                    break
        for (cy, cx), tile in two.items():
            y, x = m * cy + dy, m * cx + dx
            owner[tile] = u
            pos[tile] = (y, x, m * pos[tile][2])
            one[y, x] = tile
        groups[v] = None
        bounds[u] = a, b, c, d

    for s, i, j, ax in edges:
        if s > 0.85:
            join(i, j, ax)
    if n < 10000:
        for threshold in (0.4, 0.13, 0.0):
            votes = {}
            for s, i, j, ax in edges:
                p, q = i // 2, j // 2
                u, v = owner[p], owner[q]
                if u == v:
                    continue
                y, x, sg = pos[p]
                yy, xx, tg = pos[q]
                step = sg * (1 - 2 * (i % 2))
                m = -step * tg * (1 - 2 * (j % 2))
                dy = y + step * ax - m * yy
                dx = x + step * (1 - ax) - m * xx
                key = (u, v, m, dy, dx) if u < v else (v, u, m, -dy * m, -dx * m)
                if key in votes:
                    votes[key][0] += s
                else:
                    votes[key] = [s, i, j, ax]
            for s, i, j, ax in sorted(votes.values(), reverse=True):
                if s < threshold:
                    break
                join(i, j, ax)
    else:
        for s, i, j, ax in edges:
            if s <= 0.85:
                join(i, j, ax)
    board = np.zeros((rows, cols), dtype=int)
    free = (1 << n) - 1
    masks = {}
    rest = []

    def pack(items):
        nonlocal free
        if len(items) == 1:
            rest.append(items[0][2])
            return
        a = min(t[0] for t in items)
        b = max(t[0] for t in items)
        c = min(t[1] for t in items)
        d = max(t[1] for t in items)
        key = (b - a, d - c)
        if key not in masks:
            masks[key] = ((1 << (cols - d + c)) - 1) * (
                ((1 << (cols * (rows - b + a))) - 1) // ((1 << cols) - 1)
            )
        for sign in (1, -1):
            avail = masks[key]
            for y, x, t in items:
                avail &= free >> (
                    (y - a) * cols + x - c if sign == 1 else (b - y) * cols + d - x
                )
                if not avail:
                    break
            if avail:
                sy, sx = divmod((avail & -avail).bit_length() - 1, cols)
                for y, x, t in items:
                    yy = sy + (y - a if sign == 1 else b - y)
                    xx = sx + (x - c if sign == 1 else d - x)
                    board[yy, xx] = sign * t
                    free ^= 1 << (yy * cols + xx)
                return
        items.sort(key=lambda z: z[0] if b - a > d - c else z[1])
        k = len(items) // 2
        pack(items[:k])
        pack(items[k:])

    for group in sorted((g for g in groups if g), key=len, reverse=True):
        pack([(y, x, (t + 1) * pos[t][2]) for (y, x), t in group.items()])
    board[board == 0] = rest
    return board
