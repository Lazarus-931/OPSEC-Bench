import numpy as np
from scipy.spatial import cKDTree
from scipy.spatial.distance import cdist


def _features(x, bins):
    n, l = x.shape
    bins = min(bins, l)
    if bins == l:
        return x
    p = np.arange(bins + 1) * l // bins
    return np.add.reduceat(x, p[:-1], axis=1) / np.diff(p).astype(np.float32)


def _matches(a, b, c, d, n, axis):
    # a,b are the outside and inside samples of an outgoing edge.
    # c,d are the corresponding samples of an incoming edge.
    l = a.shape[1]
    ia = np.flatnonzero(np.maximum(a.max(1), b.max(1)) > 0.045)
    ib = np.flatnonzero(np.maximum(c.max(1), d.max(1)) > 0.045)
    if not len(ia) or not len(ib):
        return None

    x = a[ia]
    y = c[ib]
    m = len(ia)
    k = min(len(ib), 32 if n < 1000 else 18)
    if n < 500:
        # For long strips retain detailed information about ink positions.
        f = _features(x, min(180, l))
        g = _features(y, min(180, l))
        ds = cdist(f, g, 'cityblock')
        jj = np.argpartition(ds, k - 1, axis=1)[:, :k]
        del ds
    else:
        bins = min(l, 12 if n < 4000 else 9)
        f = _features(x, bins)
        g = _features(y, bins)
        # Partial extrapolation is useful for antialiased strokes.
        f = f + 0.17 * (f - _features(b[ia], bins))
        g = g + 0.17 * (g - _features(d[ib], bins))
        tree = cKDTree(g, leafsize=24)
        _, jj = tree.query(f, k=k, eps=0.45 if n > 4000 else 0.12)
        if k == 1:
            jj = jj[:, None]
        del tree, f, g

    ii = np.repeat(ia, k)
    jj = ib[jj.ravel()]
    good = (ii % n) != (jj % n)
    ii = ii[good]
    jj = jj[good]
    if not len(ii):
        return None

    cost = np.empty(len(ii), np.float32)
    step = max(128, 350000 // l)
    for q in range(0, len(ii), step):
        sl = slice(q, q + step)
        u, v = ii[sl], jj[sl]
        e, h = a[u], c[v]
        delta = h - e
        z = np.abs(delta)
        g1 = e - b[u]
        g2 = d[v] - h
        # Robust continuity of both intensity and first derivative.
        err = (0.67 * z + 0.165 * np.abs(delta - g1)
               + 0.165 * np.abs(delta - g2))
        score = err.sum(1)
        ink = (e + h).sum(1)
        cost[sl] = (score + 0.035) / (ink + 0.15) ** 0.48

    # Each physical seam can be proposed in either direction.
    revj = (jj + n) % (2 * n)
    revi = (ii + n) % (2 * n)
    flip = ii > revj
    u = np.where(flip, revj, ii)
    v = np.where(flip, revi, jj)
    code = u.astype(np.int64) * (2 * n) + v
    _, keep = np.unique(code, return_index=True)
    u, v, cost = u[keep], v[keep], cost[keep]
    w = (v + n) % (2 * n)

    best = np.full(2 * n, np.inf, np.float32)
    np.minimum.at(best, u, cost)
    np.minimum.at(best, w, cost)
    is1 = cost <= best[u] + 1.e-7
    is2 = cost <= best[w] + 1.e-7
    count = np.bincount(np.concatenate((u[is1], w[is2])),
                        minlength=2 * n)
    second = np.full(2 * n, np.inf, np.float32)
    np.minimum.at(second, u[~is1], cost[~is1])
    np.minimum.at(second, w[~is2], cost[~is2])
    ties = count > 1
    second[ties] = best[ties]
    second = np.minimum(second, best * 2.0 + 0.08)
    alt1 = np.where(is1, second[u], best[u])
    alt2 = np.where(is2, second[w], best[w])
    ratio1 = (alt1 + 0.015) / (cost + 0.015)
    ratio2 = (alt2 + 0.015) / (cost + 0.015)
    quality = np.sqrt(ratio1 * ratio2)
    quality += 0.16 * (is1 & is2)
    quality += 0.035 * (is1 | is2)
    # Absolute mismatch breaks ties and discourages accidental short joins.
    scale = np.sqrt(float(l))
    quality -= 0.36 * np.minimum(cost / scale, 2.0)
    quality += 0.045 * np.log(min(l, 150) / 15.0)
    strength = a[u].sum(1) + c[v].sum(1)
    quality -= 0.12 / (0.3 + strength)
    keep = (is1 | is2) & (quality > 0.79)
    return (quality[keep], u[keep], v[keep],
            np.full(np.count_nonzero(keep), axis, np.int8))


def _assemble(n, rows, cols, edges):
    # Coordinates and orientations are maintained explicitly, merging
    # the smaller rigid component into the larger one.
    parent = list(range(n))
    yy = [0] * n
    xx = [0] * n
    turn = [0] * n
    parts = [{(0, 0): i} for i in range(n)]
    bounds = [(0, 0, 0, 0)] * n

    if edges:
        score, us, vs, axes = [np.concatenate(z) for z in zip(*edges)]
        order = np.argsort(-score, kind='stable')
        for t in order:
            u, v = int(us[t]), int(vs[t])
            i, j = u % n, v % n
            p, q = parent[i], parent[j]
            if p == q:
                continue
            dy, dx = (1, 0) if axes[t] else (0, 1)
            ri, rj = int(u >= n), int(v >= n)
            if len(parts[p]) < len(parts[q]):
                i, j = j, i
                p, q = q, p
                ri, rj = rj, ri
                dy, dx = -dy, -dx
            sign = 1 if turn[i] == ri else -1
            rot = turn[i] ^ ri ^ turn[j] ^ rj
            s = 1 - 2 * rot
            ty = yy[i] + sign * dy - s * yy[j]
            tx = xx[i] + sign * dx - s * xx[j]
            a, b, c, d = bounds[p]
            e, f, g, h = bounds[q]
            if rot:
                e, f, g, h = -f, -e, -h, -g
            lo, hi = min(a, ty + e), max(b, ty + f)
            left, right = min(c, tx + g), max(d, tx + h)
            if hi - lo >= rows or right - left >= cols:
                continue
            target = parts[p]
            source = parts[q]
            if len(source) > 1 and score[t] < 0.94:
                continue
            if any((ty + s * y, tx + s * x) in target
                   for y, x in source):
                continue
            for (y, x), k in source.items():
                y, x = ty + s * y, tx + s * x
                yy[k], xx[k] = y, x
                turn[k] ^= rot
                parent[k] = p
                target[y, x] = k
            parts[q] = None
            bounds[p] = (lo, hi, left, right)

    groups = []
    singles = []
    for part in parts:
        if not part:
            continue
        if len(part) == 1:
            singles.append(next(iter(part.values())) + 1)
        else:
            groups.append([(y, x, -(i + 1) if turn[i] else i + 1)
                           for (y, x), i in part.items()])
    return groups, singles


def _pack(groups, singles, rows, cols):
    board = np.zeros((rows, cols), np.int32)
    flat = board.ravel()
    # Process fragments in descending size. When a fragment cannot fit,
    # split along a sparse cut rather than discarding its internal joins.
    buckets = {}
    for grp in groups:
        buckets.setdefault(len(grp), []).append(grp)
    largest = max(buckets, default=1)
    free = np.arange(rows * cols, dtype=np.int32)
    cursor = 0
    for size in range(largest, 1, -1):
        if size not in buckets:
            continue
        for grp in buckets.pop(size):
            arr = np.asarray(grp, dtype=np.int32)
            y, x, val = arr.T
            y = y - y.min()
            x = x - x.min()
            h, w = int(y.max()) + 1, int(x.max()) + 1
            placed = False
            if size > 12:
                free = np.flatnonzero(flat == 0)
                cursor = 0
            elif cursor >= len(free) or (cursor and cursor % 64 == 0):
                free = np.flatnonzero(flat == 0)
                cursor = 0
            for rev in range(2):
                if rev:
                    y, x, val = h - 1 - y, w - 1 - x, -val
                off = y * cols + x
                anchor = int(np.argmin(off))
                base = int(off[anchor])
                rel = off - base
                # Test small batches first; most shapes fit immediately.
                start = 0
                batch = 48
                while start < len(free):
                    cand = free[start:start + batch]
                    start += batch
                    batch = min(batch * 4, 4096)
                    cy = cand // cols - y[anchor]
                    cx = cand % cols - x[anchor]
                    valid = ((cy >= 0) & (cx >= 0) &
                             (cy <= rows - h) & (cx <= cols - w))
                    cand = cand[valid]
                    if not len(cand):
                        continue
                    if size <= 16:
                        ok = np.all(flat[cand[:, None] + rel] == 0, axis=1)
                        cand = cand[ok]
                    else:
                        # Widely separated probes reject collisions early.
                        probe = np.linspace(0, size - 1, min(16, size),
                                            dtype=np.int32)
                        for z in probe:
                            cand = cand[flat[cand + rel[z]] == 0]
                            if not len(cand):
                                break
                        if len(cand):
                            found = -1
                            for pos in cand:
                                if not np.any(flat[pos + rel]):
                                    found = pos
                                    break
                            cand = [] if found < 0 else [found]
                    if len(cand):
                        flat[cand[0] + rel] = val
                        placed = True
                        break
                if placed:
                    break
            cursor += 1
            if placed:
                continue
            if size == 2:
                singles.extend(arr[:, 2].tolist())
                continue
            # Choose a balanced cut with few crossed occupied edges.
            best = None
            for dim in (0, 1):
                coord = arr[:, dim]
                low, high = int(coord.min()), int(coord.max())
                if low == high:
                    continue
                hist = np.bincount(coord - low)
                cnt = np.cumsum(hist)[:-1]
                penalty = np.minimum(hist[:-1], hist[1:]).astype(float)
                penalty += 0.7 * np.abs(2 * cnt / size - 1)
                penalty += 0.03 * size / np.maximum(1, np.minimum(cnt, size - cnt))
                idx = int(np.argmin(penalty))
                item = (penalty[idx], dim, low + idx)
                if best is None or item < best:
                    best = item
            if best is None:
                singles.extend(arr[:, 2].tolist())
                continue
            _, dim, cut = best
            mask = arr[:, dim] <= cut
            for sub in (arr[mask], arr[~mask]):
                if len(sub) == 1:
                    singles.append(int(sub[0, 2]))
                elif len(sub):
                    buckets.setdefault(len(sub), []).append(sub)
    empty = np.flatnonzero(flat == 0)
    flat[empty] = np.asarray(singles, dtype=np.int32)
    return board


def solve(tiles, rows, cols):
    rows, cols = int(rows), int(cols)
    n = rows * cols
    if n == 1:
        return np.ones((1, 1), dtype=np.int32)

    # A nonlinear ink representation makes faint and saturated strokes
    # comparable without letting a broad dark region dominate a join.
    def ink(z):
        z = z.astype(np.float32)
        v = (255.0 - (0.28 * z[..., 0] + 0.52 * z[..., 1] +
                      0.20 * z[..., 2])) * (1.0 / 255.0)
        return np.sqrt(np.maximum(v, 0.0))

    edges = []
    for axis in range(2):
        if (axis == 0 and cols == 1) or (axis == 1 and rows == 1):
            continue
        if axis == 0:
            l0 = ink(tiles[:, :, 0, :])
            l1 = ink(tiles[:, :, 1, :])
            r0 = ink(tiles[:, :, -1, :])
            r1 = ink(tiles[:, :, -2, :])
        else:
            l0 = ink(tiles[:, 0, :, :])
            l1 = ink(tiles[:, 1, :, :])
            r0 = ink(tiles[:, -1, :, :])
            r1 = ink(tiles[:, -2, :, :])
        a = np.concatenate((r0, l0[:, ::-1]))
        b = np.concatenate((r1, l1[:, ::-1]))
        c = np.concatenate((l0, r0[:, ::-1]))
        d = np.concatenate((l1, r1[:, ::-1]))
        result = _matches(a, b, c, d, n, axis)
        if result is not None:
            edges.append(result)
        del a, b, c, d, l0, l1, r0, r1

    groups, singles = _assemble(n, rows, cols, edges)
    return _pack(groups, singles, rows, cols)
