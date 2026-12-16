import numpy as np
from scipy.spatial import cKDTree


def _features(a, bins):
    length = a.shape[1]
    bins = min(length, bins)
    cuts = (np.arange(bins + 1) * length // bins).astype(np.int32)
    g = a[:, :, 0] * 0.299 + a[:, :, 1] * 0.587 + a[:, :, 2] * 0.114
    f = np.add.reduceat(g, cuts[:-1], axis=1)
    f /= np.diff(cuts)[None, :]
    m = a.mean(axis=1)
    color = np.stack(((m[:, 0] - m[:, 1]) * 0.45,
                      (m[:, 2] - m[:, 1]) * 0.45), axis=1)
    return np.concatenate((f, color), axis=1)


def _edges(tiles, axis):
    n, h, w, _ = tiles.shape
    if axis == 0:
        e = np.concatenate((tiles[:, :, -1, :],
                            tiles[:, ::-1, 0, :]), axis=0).astype(np.float32)
        v = np.concatenate((tiles[:, :, max(0, w - 2), :],
                            tiles[:, ::-1, min(1, w - 1), :]), axis=0).astype(np.float32)
    else:
        e = np.concatenate((tiles[:, -1, :, :],
                            tiles[:, 0, ::-1, :]), axis=0).astype(np.float32)
        v = np.concatenate((tiles[:, max(0, h - 2), :, :],
                            tiles[:, min(1, h - 1), ::-1, :]), axis=0).astype(np.float32)

    variance = e.var(axis=1).mean(axis=1)
    activity = ((e - v) ** 2).mean(axis=(1, 2))
    valid = (variance > 3.0) | ((variance > 0.35) & (activity > 12.0))
    ids = np.flatnonzero(valid)
    if len(ids) < 2:
        return None
    projected = e + 0.35 * (e - v)
    del v
    bins = 64 if n < 100 else (24 if n < 4000 else 16)
    source_features = _features(projected[ids], bins)
    target_features = _features(projected[ids, ::-1], bins)
    quant = np.rint(target_features).astype(np.int16)
    uq, rep, counts = np.unique(quant, axis=0, return_index=True,
                                return_counts=True)
    if len(rep) < 2:
        return None
    tree = cKDTree(uq.astype(np.float32), leafsize=20)
    k = min(8 if n < 4000 else 5, len(rep))
    _, neighbors = tree.query(source_features, k=k, eps=0.15, workers=1)
    if k == 1:
        neighbors = neighbors[:, None]
    p = np.repeat(ids, k)
    q = ids[rep[neighbors.reshape(-1)]]
    multiplicity = counts[neighbors.reshape(-1)]
    keep = (p % n != q % n)
    p = p[keep]
    q = q[keep]
    multiplicity = multiplicity[keep]
    if not len(p):
        return None
    lo = np.minimum(p, q)
    hi = np.maximum(p, q)
    keys = lo.astype(np.int64) * (2 * n) + hi
    _, ix = np.unique(keys, return_index=True)
    p, q = lo[ix], hi[ix]
    multiplicity = multiplicity[ix]
    m = len(p)
    distance = np.empty(m, dtype=np.float32)
    chunk = max(128, min(4096, 250000 // e.shape[1]))
    for start in range(0, m, chunk):
        end = min(m, start + chunk)
        a, b = p[start:end], q[start:end]
        d = e[a] - e[b, ::-1]
        z = projected[a] - projected[b, ::-1]
        distance[start:end] = (
            0.65 * np.mean(d * d, axis=(1, 2)) +
            0.35 * np.mean(z * z, axis=(1, 2))
        )
    del e, projected, tree, source_features, target_features
    best = np.full(2 * n, np.inf, dtype=np.float32)
    np.minimum.at(best, p, distance)
    np.minimum.at(best, q, distance)
    index = np.arange(m, dtype=np.int32)
    winner = np.full(2 * n, m, dtype=np.int32)
    np.minimum.at(winner, p, np.where(distance <= best[p], index, m))
    np.minimum.at(winner, q, np.where(distance <= best[q], index, m))
    second = np.full(2 * n, np.inf, dtype=np.float32)
    np.minimum.at(second, p, np.where(index != winner[p], distance, np.inf))
    np.minimum.at(second, q, np.where(index != winner[q], distance, np.inf))
    altp = np.where(index == winner[p], second[p], best[p])
    altq = np.where(index == winner[q], second[q], best[q])
    # A lone candidate is not by itself strong evidence.
    scale = variance[p] + variance[q] + 100.0
    fallback = scale * 0.65 + 100.0
    altp = np.minimum(altp, fallback)
    altq = np.minimum(altq, fallback)
    rp = (distance + 4.0) / (altp + 4.0)
    rq = (distance + 4.0) / (altq + 4.0)
    normalized = distance / scale
    priority = (0.82 * np.maximum(rp, rq) +
                0.18 * np.minimum(rp, rq) +
                0.045 * np.minimum(normalized, 4.0))
    duplicate_floor = 0.99 + 0.025 * np.minimum(multiplicity - 1, 12)
    priority = np.where(multiplicity > 1,
                        np.maximum(priority, duplicate_floor), priority)
    keep = (priority < 1.24) & (normalized < 0.95)
    return (p[keep].astype(np.int32), q[keep].astype(np.int32),
            priority[keep].astype(np.float32),
            np.full(np.count_nonzero(keep), axis, dtype=np.int8))


def _pack(groups, xs, ys, orientations, rows, cols, n):
    board = np.zeros((rows, cols), dtype=np.int32)
    occupied = np.zeros((rows, cols), dtype=bool)
    roots = [i for i, g in enumerate(groups) if g is not None]
    roots.sort(key=lambda z: (-len(groups[z]), z))
    leftovers = []

    if rows == 1:
        cursor = 0
        for root in roots:
            members = list(groups[root].values())
            members.sort(key=lambda t: xs[t])
            for t in members:
                board[0, cursor] = -(t + 1) if orientations[t] else t + 1
                cursor += 1
        return board

    for root in roots:
        group = groups[root]
        if len(group) == 1:
            leftovers.extend(group.values())
            continue
        members = list(group.values())
        gx = np.array([xs[t] for t in members], dtype=np.int32)
        gy = np.array([ys[t] for t in members], dtype=np.int32)
        gx -= gx.min()
        gy -= gy.min()
        width = int(gx.max()) + 1
        height = int(gy.max()) + 1
        nr, nc = rows - height + 1, cols - width + 1
        if nr <= 0 or nc <= 0:
            leftovers.extend(members)
            continue

        # Find a collision-free translation, retaining the component intact.
        free = np.ones((nr, nc), dtype=bool)
        order = np.arange(len(members))
        if len(order) > 16:
            # Test spread-out points first for quicker rejection.
            order = np.concatenate((np.linspace(0, len(order) - 1, 16,
                                                dtype=np.int32),
                                    order))
        for j in order:
            yy, xx = int(gy[j]), int(gx[j])
            free &= ~occupied[yy:yy + nr, xx:xx + nc]
            if not free.any():
                break
        turn = 0
        if free.any():
            pos = int(np.argmax(free))
            by, bx = divmod(pos, nc)
        else:
            # A half-turn can exploit differently shaped holes.
            rx = width - 1 - gx
            ry = height - 1 - gy
            free.fill(True)
            for j in order:
                yy, xx = int(ry[j]), int(rx[j])
                free &= ~occupied[yy:yy + nr, xx:xx + nc]
                if not free.any():
                    break
            if free.any():
                turn = 1
                gx, gy = rx, ry
                pos = int(np.argmax(free))
                by, bx = divmod(pos, nc)
            else:
                # Preserve the greatest possible part rather than scattering
                # an entire component when exact packing is impossible.
                overlap = np.zeros((nr, nc), dtype=np.uint16)
                for xx, yy in zip(gx, gy):
                    overlap += occupied[yy:yy + nr, xx:xx + nc]
                pos = int(np.argmin(overlap))
                by, bx = divmod(pos, nc)
        for j, t in enumerate(members):
            y, x = by + int(gy[j]), bx + int(gx[j])
            if occupied[y, x]:
                leftovers.append(t)
            else:
                occupied[y, x] = True
                board[y, x] = -(t + 1) if orientations[t] ^ turn else t + 1

    empty_y, empty_x = np.where(~occupied)
    for t, y, x in zip(leftovers, empty_y, empty_x):
        board[y, x] = -(t + 1) if orientations[t] else t + 1
    return board


def solve(tiles, rows, cols):
    n = len(tiles)
    if n == 1:
        return np.array([[1]], dtype=np.int32)

    candidates = []
    if cols > 1:
        result = _edges(tiles, 0)
        if result is not None:
            candidates.append(result)
    if rows > 1:
        result = _edges(tiles, 1)
        if result is not None:
            candidates.append(result)

    groups = [{(0, 0): i} for i in range(n)]
    component = list(range(n))
    xs = [0] * n
    ys = [0] * n
    orientations = [0] * n
    minx = [0] * n
    maxx = [0] * n
    miny = [0] * n
    maxy = [0] * n
    if not candidates:
        return _pack(groups, xs, ys, orientations, rows, cols, n)

    pp = np.concatenate([c[0] for c in candidates])
    qq = np.concatenate([c[1] for c in candidates])
    priority = np.concatenate([c[2] for c in candidates])
    axes = np.concatenate([c[3] for c in candidates])
    del candidates
    order = np.argsort(priority, kind='stable')
    # The low-confidence tail mostly consists of repeated straight strokes.
    limit = min(len(order), max(12000, 10 * n))
    order = order[:limit]

    for ci in order:
        p = int(pp[ci])
        q = int(qq[ci])
        i = p if p < n else p - n
        j = q if q < n else q - n
        a = component[i]
        b = component[j]
        if a == b:
            continue
        source_turn = orientations[i] ^ int(p >= n)
        direction = -1 if source_turn else 1
        dx = direction if axes[ci] == 0 else 0
        dy = direction if axes[ci] == 1 else 0
        target_turn = source_turn ^ int(q < n)
        rotate = target_turn ^ orientations[j]
        sign = -1 if rotate else 1
        tx = xs[i] + dx - sign * xs[j]
        ty = ys[i] + dy - sign * ys[j]

        # Always move the smaller component.
        if len(groups[a]) < len(groups[b]):
            a, b = b, a
            tx = -sign * tx
            ty = -sign * ty

        if sign == 1:
            lx, hx = minx[b] + tx, maxx[b] + tx
            ly, hy = miny[b] + ty, maxy[b] + ty
        else:
            lx, hx = -maxx[b] + tx, -minx[b] + tx
            ly, hy = -maxy[b] + ty, -miny[b] + ty
        lx = min(lx, minx[a])
        hx = max(hx, maxx[a])
        ly = min(ly, miny[a])
        hy = max(hy, maxy[a])
        if hx - lx >= cols or hy - ly >= rows:
            continue

        big = groups[a]
        small = groups[b]
        moved = []
        collision = False
        for (y, x), tile in small.items():
            ny = sign * y + ty
            nx = sign * x + tx
            if (ny, nx) in big:
                collision = True
                break
            moved.append((ny, nx, tile))
        if collision:
            continue
        for ny, nx, tile in moved:
            big[(ny, nx)] = tile
            xs[tile] = nx
            ys[tile] = ny
            orientations[tile] ^= rotate
            component[tile] = a
        groups[b] = None
        minx[a], maxx[a] = lx, hx
        miny[a], maxy[a] = ly, hy

    return _pack(groups, xs, ys, orientations, rows, cols, n)
