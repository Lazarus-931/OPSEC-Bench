import numpy as np
from scipy.spatial import cKDTree
from scipy.spatial.distance import cdist
from scipy.ndimage import uniform_filter1d


def _strip(a, vertical, depth):
    if vertical:
        a = a.transpose(0, 2, 1)
    n, h, w = a.shape
    d = min(w, depth)
    out = np.empty((2 * n, h, d), dtype=np.float32)
    out[0::2] = a[:, :, -d:][:, :, ::-1]
    out[1::2] = a[:, ::-1, :d]
    return out


def _smooth(a, width):
    return uniform_filter1d(a, size=width, axis=1, mode='nearest')


def _bins(a, count):
    h = a.shape[1]
    if count >= h:
        return a.copy()
    # Integrate over equal fractional intervals. This also makes the
    # representation invariant to the choice of the reading direction.
    cuts = np.linspace(0, h, count + 1)
    idx = cuts.astype(np.int32)
    frac = (cuts - idx).astype(np.float32)
    cs = np.empty((len(a), h + 1), dtype=np.float32)
    cs[:, 0] = 0
    np.cumsum(a, axis=1, out=cs[:, 1:])
    vals = cs[:, idx]
    vals += a[:, np.minimum(idx, h - 1)] * frac
    return np.diff(vals, axis=1) * np.float32(count / h)


def _features(gray, tiles, vertical, color, one):
    s = _strip(gray, vertical, 6)
    n, h, d = s.shape
    edge = s[:, :, 0]
    inner = s[:, :, 1]
    near = (edge * .53 + inner * .31 + s[:, :, 2] * .16)
    deep = s.mean(axis=2)
    if one:
        active = np.arange(n)
    else:
        # A completely blank cut carries no useful positional evidence.
        active = np.flatnonzero(
            (np.maximum(edge.max(axis=1), inner.max(axis=1)) > 3.5) |
            (near.max(axis=1) > 6)
        )
    if len(active) == 0:
        return None

    edge = np.ascontiguousarray(edge[active])
    inner = np.ascontiguousarray(inner[active])
    near = np.ascontiguousarray(near[active])
    deep = np.ascontiguousarray(deep[active])
    del s

    if h >= 80:
        sw, lw = 5, 13
    elif h >= 25:
        sw, lw = 3, 9
    else:
        sw, lw = 3, 5

    parts = [
        edge,
        (edge * 1.43 - inner * .43) * .61,
        _smooth(near, sw) * .57,
        _smooth(deep, lw) * .43,
    ]

    if h >= 200:
        nb = 18
    elif h >= 100:
        nb = 13
    elif h >= 40:
        nb = 10
    else:
        nb = min(8, h)

    projected = _bins(edge * .66 + near * .24 + deep * .10, nb)
    projections = [projected]
    if color:
        # Two independent chromatic differences supplement luminance.
        for channel in (0, 2):
            a = tiles[:, :, :, channel]
            if vertical:
                a = a.transpose(0, 2, 1)
            ch = np.empty((len(a) * 2, h), np.float32)
            ch[0::2] = a[:, :, -1]
            ch[1::2] = a[:, ::-1, 0]
            chrom = (255.0 - ch[active]) - edge
            parts.append(chrom * .37)
            projections.append(_bins(chrom, min(3, nb)) * .58)

    # Cap exact multiplicities, in particular solid-colored margins.
    if not one and len(active) > 1500:
        key = np.ascontiguousarray(
            np.concatenate((projected, _bins(near, min(5, nb))), axis=1)
        )
        key = key.view(np.dtype((np.void, key.dtype.itemsize * key.shape[1]))).ravel()
        order = np.argsort(key, kind='stable')
        keep = np.ones(len(order), dtype=bool)
        keep[4:] = key[order[4:]] != key[order[:-4]]
        if not keep.all():
            use = np.sort(order[keep])
            active = active[use]
            parts = [p[use] for p in parts]
            projections = [p[use] for p in projections]

    f = np.ascontiguousarray(np.concatenate(parts, axis=1), dtype=np.float32)
    r = np.ascontiguousarray(np.concatenate([p[:, ::-1] for p in parts], axis=1),
                             dtype=np.float32)
    x = np.ascontiguousarray(np.concatenate(projections, axis=1), dtype=np.float32)
    xr = np.ascontiguousarray(
        np.concatenate([p[:, ::-1] for p in projections], axis=1),
        dtype=np.float32
    )
    mass = np.abs(f).sum(axis=1) + np.float32(4.0 * h)
    return active, f, r, x, xr, mass, h


def _distances(f, r, x, xr, mass, active, h, full=False):
    m = len(active)
    if full or m <= 480:
        dist = cdist(f, r, metric='cityblock').astype(np.float32)
        ids = np.broadcast_to(np.arange(m, dtype=np.int32), (m, m))
    else:
        if m <= 1000:
            k = 170
        elif m <= 5000:
            k = 105 if h >= 20 else 64
        elif m <= 16000:
            k = 67 if h >= 20 else 40
        else:
            k = 39 if h >= 20 else 25
        k = min(k, m)
        tree = cKDTree(xr, leafsize=24, balanced_tree=True, compact_nodes=True)
        eps = .23 if m < 5000 else (.39 if m < 16000 else .55)
        ids = tree.query(x, k=k, eps=eps, workers=1)[1].astype(np.int32)
        dist = np.empty((m, k), np.float32)
        batch = max(1, 1700000 // (k * f.shape[1]))
        for start in range(0, m, batch):
            stop = min(m, start + batch)
            tmp = r[ids[start:stop]]
            np.subtract(tmp, f[start:stop, None, :], out=tmp)
            np.abs(tmp, out=tmp)
            np.sum(tmp, axis=2, out=dist[start:stop])

    dist += np.float32(h * 1.05)
    dist += np.float32(.004) * (mass[:, None] + mass[ids])
    dist[(active[:, None] >> 1) == (active[ids] >> 1)] = np.inf
    return ids, dist


def _line_solution(features, n):
    active, f, r, x, xr, mass, h = features
    ids, raw = _distances(f, r, x, xr, mass, active, h, True)
    # Introduce a virtual white tile so that choosing the two ends is
    # part of the same optimization as choosing the internal seams.
    m = 2 * n
    cost = np.empty((m + 2, m + 2), np.float64)
    cost[:m, :m] = np.log(raw.astype(np.float64))
    outside = np.log(mass.astype(np.float64) + h * .5)
    cost[m:, :m] = outside
    cost[:m, m:] = outside[:, None]
    cost[m:, m:] = np.inf
    cost = (cost + cost.T) * .5
    # Paths are represented by the index of their forward-facing end.
    dummy = m
    total = n + 1

    def value(path):
        return sum(cost[path[i - 1], path[i] ^ 1] for i in range(total))

    def improve(path):
        for _ in range(60):
            best = -1.e-10
            move = None
            for i in range(1, total):
                a = path[i - 1]
                b = path[i] ^ 1
                old = cost[a, b]
                for j in range(i, total):
                    c = path[j]
                    d = path[(j + 1) % total] ^ 1
                    delta = cost[a, c] + cost[b, d] - old - cost[c, d]
                    if delta < best:
                        best = delta
                        move = (i, j)
            if move is not None:
                i, j = move
                path[i:j + 1] = [v ^ 1 for v in path[i:j + 1][::-1]]
                continue

            best = -1.e-10
            move = None
            for i in range(1, total):
                a = path[i - 1]
                b = path[i] ^ 1
                c = path[i]
                d = path[(i + 1) % total] ^ 1
                base = cost[a, d] - cost[a, b] - cost[c, d]
                for j in range(total):
                    if j == i or j == i - 1:
                        continue
                    e = path[j]
                    g = path[(j + 1) % total] ^ 1
                    temp = base - cost[e, g]
                    for flip in (0, 1):
                        delta = temp + cost[e, b ^ flip] + cost[c ^ flip, g]
                        if delta < best:
                            best = delta
                            move = (i, j, flip)
            if move is None:
                break
            i, j, flip = move
            v = path.pop(i) ^ flip
            if j > i:
                j -= 1
            path.insert(j + 1, v)
        return path

    # A degree-constrained minimum-edge path provides the first start.
    links = [-1] * (m + 2)
    groups = list(range(total))
    edges = np.argsort(cost.ravel())
    left = total
    for e in edges:
        i, j = divmod(int(e), m + 2)
        if i >= j or links[i] != -1 or links[j] != -1:
            continue
        a, b = groups[i // 2], groups[j // 2]
        if a == b:
            continue
        links[i], links[j] = j, i
        groups = [a if g == b else g for g in groups]
        left -= 1
        if left == 1:
            break
    ends = [i for i, v in enumerate(links) if v == -1]
    links[ends[0]] = ends[1]
    links[ends[1]] = ends[0]
    path = [dummy]
    while len(path) < total:
        path.append(links[path[-1]] ^ 1)
    best_path = improve(path)
    best_val = value(best_path)

    # Other starts use nearest-neighbor walks from different endpoints.
    starts = np.argsort(outside)
    starts = np.concatenate((starts[:5], starts[len(starts) // 2::max(1, n // 3)]))
    for start in starts:
        path = [dummy, int(start)]
        used = np.zeros(m, bool)
        used[int(start) & ~1:(int(start) & ~1) + 2] = True
        while len(path) < total:
            scores = cost[path[-1], :m].copy()
            scores[used] = np.inf
            j = int(np.argmin(scores))
            path.append(j ^ 1)
            used[j & ~1:(j & ~1) + 2] = True
        path = improve(path)
        val = value(path)
        if val < best_val:
            best_val, best_path = val, path
    return np.array([((v >> 1) + 1) * (1 if not v & 1 else -1)
                     for v in best_path[1:]], dtype=np.int32)[None, :]


def _candidates(features, vertical, n):
    if features is None:
        return []
    active, f, r, x, xr, mass, h = features
    m = len(active)
    if m < 3:
        return []
    ids, dist = _distances(f, r, x, xr, mass, active, h)
    del f, r, x, xr

    # Normalize for the amount of ink at the two ends. This prevents
    # the nearest-neighbor search from being dominated by empty cuts.
    normal = np.power(mass, np.float32(-.285))
    dist *= normal[:, None]
    dist *= normal[ids]
    nk = min(15, dist.shape[1])
    pos = np.argpartition(dist, nk - 1, axis=1)[:, :nk]
    vals = np.take_along_axis(dist, pos, axis=1)
    order = np.argsort(vals, axis=1)
    pos = np.take_along_axis(pos, order, axis=1)
    vals = np.take_along_axis(vals, order, axis=1)
    nei = np.take_along_axis(ids, pos, axis=1)
    del dist, ids, pos, order

    # Ratios to several local order statistics measure uniqueness at
    # both ends of a prospective seam.
    finite = np.isfinite(vals)
    fallback = np.max(np.where(finite, vals, 0), axis=1)
    fallback = np.maximum(fallback, np.float32(1.e-8))
    safe = np.where(finite, vals, fallback[:, None])
    logs = np.log(np.maximum(safe, np.float32(1.e-8)))
    baseline = (logs[:, min(1, nk - 1)] +
                .42 * logs[:, min(5, nk - 1)] +
                .18 * logs[:, -1])
    limit = min(nk, 5 if n <= 2500 else (3 if n <= 7500 else 2))
    i = np.repeat(np.arange(m, dtype=np.int32), limit)
    j = nei[:, :limit].ravel()
    v = vals[:, :limit].ravel()
    ok = np.isfinite(v) & (i != j)
    i, j, v = i[ok], j[ok], v[ok]
    if not len(i):
        return []

    lv = np.log(np.maximum(v, np.float32(1.e-8)))
    qi = baseline[i] - 1.60 * lv
    qj = baseline[j] - 1.60 * lv
    raw = v / (normal[i] * normal[j])
    mismatch = raw / (mass[i] + mass[j])
    strength = (.57 * np.minimum(qi, qj) + .43 * np.maximum(qi, qj)
                + .19 * (.42 - mismatch))
    # Very short, low-contrast endpoint coincidences are less reliable.
    ink = np.minimum(mass[i], mass[j]) / h
    strength *= np.minimum(1., .58 + ink / 70.)
    if vertical:
        strength *= .93 if h >= 15 else .82
    else:
        strength *= 1.06
    a = active[i]
    b = active[j]
    lo = np.minimum(a, b)
    hi = np.maximum(a, b)
    ok = (strength > -.075) & ((lo >> 1) != (hi >> 1))
    lo, hi, strength = lo[ok], hi[ok], strength[ok]
    if not len(lo):
        return []

    key = lo.astype(np.int64) * (2 * n) + hi
    order = np.lexsort((-strength, key))
    unique = np.ones(len(order), bool)
    unique[1:] = key[order[1:]] != key[order[:-1]]
    take = order[unique]
    cap = int(n * (3.0 if n < 3000 else 1.75))
    if len(take) > cap:
        take = take[np.argpartition(-strength[take], cap - 1)[:cap]]

    aa = lo[take].tolist()
    bb = hi[take].tolist()
    ss = strength[take].tolist()
    return [(s, a >> 1, b >> 1, 1 - 2 * (a & 1),
             2 * (b & 1) - 1, vertical)
            for a, b, s in zip(aa, bb, ss)]


def _assemble(n, rows, cols, edges):
    stride = 4 * cols + 9
    owner = list(range(n))
    orient = [1] * n
    position = [0] * n
    cells = [{0: i} for i in range(n)]
    bounds = [(0, 0, 0, 0)] * n
    # Record the confidence of seams selected in the spanning forest.
    bonds = [[] for _ in range(n)]

    def relation(i, j, u, v, vertical):
        a = owner[i]
        b = owner[j]
        sign = orient[i] * u
        q = sign * orient[j] * v
        step = stride if vertical else 1
        delta = position[i] + sign * step - q * position[j]
        if a > b:
            return b, a, q, -q * delta
        return a, b, q, delta

    def merge(i, j, u, v, vertical, score):
        a = owner[i]
        b = owner[j]
        if a == b:
            return False
        sign = orient[i] * u
        q = sign * orient[j] * v
        delta = position[i] + sign * (stride if vertical else 1) - q * position[j]
        if len(cells[a]) < len(cells[b]):
            a, b = b, a
            delta = -q * delta
        dy = (delta + stride // 2) // stride
        dx = delta - dy * stride
        ax0, ax1, ay0, ay1 = bounds[a]
        bx0, bx1, by0, by1 = bounds[b]
        if q < 0:
            bx0, bx1 = -bx1, -bx0
            by0, by1 = -by1, -by0
        x0, x1 = min(ax0, bx0 + dx), max(ax1, bx1 + dx)
        y0, y1 = min(ay0, by0 + dy), max(ay1, by1 + dy)
        if x1 - x0 >= cols or y1 - y0 >= rows:
            return False

        ca, cb = cells[a], cells[b]
        for p in cb:
            if delta + q * p in ca:
                return False
        for p, t in cb.items():
            newp = delta + q * p
            ca[newp] = t
            owner[t] = a
            orient[t] *= q
            position[t] = newp
        bounds[a] = (x0, x1, y0, y1)
        cells[b] = None
        bonds[i].append((j, score))
        bonds[j].append((i, score))
        return True

    # Start with highly distinctive single seams, then allow several
    # weaker observations to vote for a common rigid transformation.
    pending = edges
    for threshold in (.80, .43, .235, .115, .045, .005):
        groups = {}
        singles = []
        for e in pending:
            s, i, j, u, v, vert = e
            a, b = owner[i], owner[j]
            if a == b:
                continue
            if len(cells[a]) == 1 and len(cells[b]) == 1:
                singles.append(e)
                continue
            sign = orient[i] * u
            if (position[i] + sign * (stride if vert else 1)) in cells[a]:
                continue
            signj = orient[j] * v
            if (position[j] - signj * (stride if vert else 1)) in cells[b]:
                continue
            key = relation(i, j, u, v, vert)
            old = groups.get(key)
            if old is None:
                groups[key] = [s, e, 0., 1]
            else:
                if s > old[0]:
                    old[2] += max(0., min(.65, old[0]) + .08)
                    old[0] = s
                    old[1] = e
                else:
                    old[2] += max(0., min(.65, s) + .08)
                old[3] += 1

        ready = []
        next_pending = []
        for e in singles:
            if e[0] >= threshold:
                ready.append((e[0], e))
            elif threshold > .005:
                next_pending.append(e)
        for s, e, extra, count in groups.values():
            score = s + .80 * extra + .085 * min(5, count - 1)
            if score >= threshold:
                ready.append((score, e))
            elif threshold > .005:
                # Keeping the strongest representative is sufficient:
                # all group members describe exactly the same placement.
                if count > 1:
                    e = (score,) + e[1:]
                next_pending.append(e)
        ready.sort(key=lambda p: p[0], reverse=True)
        for score, e in ready:
            _, i, j, u, v, vert = e
            if owner[i] != owner[j]:
                merge(i, j, u, v, vert, score)
        pending = next_pending
        if not pending:
            break

    pieces = []
    for a, comp in enumerate(cells):
        if not comp:
            continue
        x0, x1, y0, y1 = bounds[a]
        part = []
        for p, t in comp.items():
            y = (p + stride // 2) // stride
            x = p - y * stride
            part.append((y - y0, x - x0, (t + 1) * orient[t]))
        pieces.append(part)
    return pieces, bonds


def _normalize(part):
    y0 = min(p[0] for p in part)
    x0 = min(p[1] for p in part)
    return [(y - y0, x - x0, v) for y, x, v in part]


def _split(part, bonds):
    # Pick an inexpensive approximately balanced straight cut. In
    # particular this preserves long, well-supported horizontal strips.
    h = max(p[0] for p in part) + 1
    w = max(p[1] for p in part) + 1
    grid = {(y, x): abs(v) - 1 for y, x, v in part}
    row_cost = [0.] * h
    col_cost = [0.] * w
    row_count = [0] * h
    col_count = [0] * w
    for (y, x), t in grid.items():
        row_count[y] += 1
        col_count[x] += 1
        for yy, xx, costs, k, weight in (
            (y + 1, x, row_cost, y, 1.0),
            (y, x + 1, col_cost, x, 1.12)
        ):
            t2 = grid.get((yy, xx))
            if t2 is None:
                continue
            val = .38
            for t3, score in bonds[t]:
                if t3 == t2:
                    val += .4 + min(2., max(0., score))
                    break
            costs[k] += weight * val

    best = float('inf')
    axis, cut = 0, 0
    n = len(part)
    for a, counts, costs in ((0, row_count, row_cost),
                             (1, col_count, col_cost)):
        acc = 0
        for k in range(len(counts) - 1):
            acc += counts[k]
            if acc == 0 or acc == n:
                continue
            balance = min(acc, n - acc) / n
            score = (costs[k] + .1) / (balance + .08) ** .72
            if score < best:
                best, axis, cut = score, a, k
    p = [v for v in part if v[axis] <= cut]
    q = [v for v in part if v[axis] > cut]
    if not p or not q:
        p, q = part[:n // 2], part[n // 2:]
    return _normalize(p), _normalize(q)


def _pack(pieces, bonds, rows, cols):
    n = rows * cols
    result = np.zeros(n, dtype=np.int32)
    free = (1 << n) - 1
    # Every bit in a valid-origin mask is a possible top-left corner.
    masks = {}
    repeated = ((1 << n) - 1) // ((1 << cols) - 1)

    def origin_mask(h, w):
        key = (h, w)
        val = masks.get(key)
        if val is not None:
            return val
        val = repeated * ((1 << (cols - w + 1)) - 1)
        val &= (1 << ((rows - h + 1) * cols)) - 1
        masks[key] = val
        return val

    def find(part, h, w, flip):
        possible = origin_mask(h, w)
        if flip:
            end = (h - 1) * cols + w - 1
            for y, x, v in part:
                possible &= free >> (end - y * cols - x)
                if not possible:
                    return -1
        else:
            for y, x, v in part:
                possible &= free >> (y * cols + x)
                if not possible:
                    return -1
        return (possible & -possible).bit_length() - 1

    buckets = [[] for _ in range(n + 1)]
    singles = []
    largest = 1
    for part in pieces:
        k = len(part)
        if k == 1:
            singles.append(part[0][2])
        else:
            buckets[k].append(part)
            largest = max(largest, k)

    for k in range(largest, 1, -1):
        for part in buckets[k]:
            h = max(v[0] for v in part) + 1
            w = max(v[1] for v in part) + 1
            if k > 6:
                # Check widely separated offsets first for faster rejection.
                part.sort(key=lambda v: (v[0] * cols + v[1]))
                part = [part[0], part[-1]] + part[1:-1]
            first = find(part, h, w, False)
            reverse = find(part, h, w, True) if first != 0 else -1
            flip = reverse >= 0 and (first < 0 or reverse < first)
            anchor = reverse if flip else first
            if anchor < 0:
                a, b = _split(part, bonds)
                for sub in (a, b):
                    if len(sub) == 1:
                        singles.append(sub[0][2])
                    else:
                        buckets[len(sub)].append(sub)
                continue
            occupied = 0
            for y, x, v in part:
                if flip:
                    y, x, v = h - 1 - y, w - 1 - x, -v
                idx = anchor + y * cols + x
                result[idx] = v
                occupied |= 1 << idx
            free ^= occupied

    empty = np.flatnonzero(result == 0)
    if len(empty):
        result[empty] = np.asarray(singles, dtype=np.int32)
    return result.reshape(rows, cols)


def solve(tiles, rows, cols):
    rows, cols = int(rows), int(cols)
    n = rows * cols
    if n == 1:
        return np.ones((1, 1), dtype=np.int32)

    sample = tiles.reshape(-1, 3)[::83].astype(np.int16)
    color = bool(np.mean(np.max(sample, axis=1) - np.min(sample, axis=1) > 9) > .003)
    if color:
        gray = tiles[..., 0].astype(np.float32)
        gray *= np.float32(.299)
        gray += tiles[..., 1] * np.float32(.587)
        gray += tiles[..., 2] * np.float32(.114)
        np.subtract(255., gray, out=gray)
    else:
        gray = np.subtract(255., tiles[..., 1], dtype=np.float32)

    horizontal = _features(gray, tiles, False, color, rows == 1)
    if rows == 1:
        return _line_solution(horizontal, n)
    edges = _candidates(horizontal, False, n)
    del horizontal
    vertical = _features(gray, tiles, True, color, False)
    edges.extend(_candidates(vertical, True, n))
    del vertical, gray
    pieces, bonds = _assemble(n, rows, cols, edges)
    return _pack(pieces, bonds, rows, cols)
