import numpy as np
from scipy.spatial import cKDTree


def _pool(a, count):
    n = a.shape[1]
    if n <= count:
        return a
    cuts = np.linspace(0, n, count + 1).astype(np.int32)
    b = np.add.reduceat(a, cuts[:-1], axis=1)
    return b / np.diff(cuts)[None, :, None]


def _features(e, inner, count):
    z = _pool(e * 1.15 - inner * .15, count)
    gray = z[:, :, 0] * .299 + z[:, :, 1] * .587 + z[:, :, 2] * .114
    c = _pool(z, 3)
    chroma = np.concatenate((c[:, :, 0] - c[:, :, 1],
                             c[:, :, 2] - c[:, :, 1]), axis=1) * .28
    return np.ascontiguousarray(np.concatenate((gray, chroma), axis=1))


def _proposals(tiles, axis):
    n, h, w, _ = tiles.shape
    if axis == 1:
        a = tiles[:, :, -1, :].astype(np.float32)
        ai = tiles[:, :, -2, :].astype(np.float32)
        b = tiles[:, :, 0, :].astype(np.float32)
        bi = tiles[:, :, 1, :].astype(np.float32)
    else:
        a = tiles[:, -1, :, :].astype(np.float32)
        ai = tiles[:, -2, :, :].astype(np.float32)
        b = tiles[:, 0, :, :].astype(np.float32)
        bi = tiles[:, 1, :, :].astype(np.float32)

    a, ai, b, bi = [_pool(x, 64).astype(np.float32, copy=False)
                    for x in (a, ai, b, bi)]
    se = np.concatenate((a, b[:, ::-1]), axis=0)
    si = np.concatenate((ai, bi[:, ::-1]), axis=0)
    te = np.concatenate((b, a[:, ::-1]), axis=0)
    ti = np.concatenate((bi, ai[:, ::-1]), axis=0)

    active_s = np.mean(255 - np.minimum(se, si), axis=(1, 2)) > .7
    active_t = np.mean(255 - np.minimum(te, ti), axis=(1, 2)) > .7
    ss = np.flatnonzero(active_s)
    tt = np.flatnonzero(active_t)
    if len(ss) == 0 or len(tt) < 2:
        return []

    count = 24 if n < 600 else 12
    sf = _features(se[ss], si[ss], count)
    tf = _features(te[tt], ti[tt], count)
    tree = cKDTree(tf, leafsize=24)
    k = min(12 if n < 1000 else 6, len(tt))
    _, ix = tree.query(sf, k=k, eps=.12)
    if k == 1:
        ix = ix[:, None]
    targets = tt[ix]
    costs = np.empty(targets.shape, dtype=np.float32)

    length = se.shape[1]
    batch = max(128, min(2048, 700000 // (k * length * 3)))
    for start in range(0, len(ss), batch):
        end = min(start + batch, len(ss))
        s = ss[start:end]
        t = targets[start:end]
        ae = se[s, None]
        be = te[t]
        delta = np.abs(ae - be)
        grad = np.abs((ae - si[s, None]) + (be - ti[t]))
        costs[start:end] = np.mean(.8 * delta + .2 * grad, axis=(2, 3))
    costs[(targets % n) == (ss[:, None] % n)] = np.inf

    order = np.argsort(costs, axis=1)
    first = order[:, 0]
    best = costs[np.arange(len(ss)), first]
    second = costs[np.arange(len(ss)), order[:, 1]]
    chosen = targets[np.arange(len(ss)), first]

    flatc = costs.ravel()
    flatt = targets.ravel()
    tb = np.full(2 * n, np.inf, dtype=np.float32)
    np.minimum.at(tb, flatt, flatc)
    flatid = np.arange(len(flatc), dtype=np.int64)
    winner = np.full(2 * n, len(flatc), dtype=np.int64)
    good = np.isfinite(flatc) & (flatc == tb[flatt])
    np.minimum.at(winner, flatt[good], flatid[good])
    ts = np.full(2 * n, np.inf, dtype=np.float32)
    other = flatid != winner[flatt]
    np.minimum.at(ts, flatt[other], flatc[other])

    # The target's alternative must exclude the particular proposed match.
    ownid = np.arange(len(ss)) * k + first
    alternative = np.where(ownid == winner[chosen], ts[chosen], tb[chosen])
    second = np.where(np.isfinite(second), second, 255.)
    alternative = np.where(np.isfinite(alternative), alternative, 255.)
    with np.errstate(invalid="ignore", divide="ignore"):
        cs = (second - best) / (second + .001)
        ct = (alternative - best) / (alternative + .001)
        confidence = .75 * np.minimum(cs, ct) + .25 * np.maximum(cs, ct)
    confidence *= np.maximum(.05, 1.0 - best / 100.)
    keep = np.flatnonzero((confidence > .025) & (best < 75.) & np.isfinite(best))
    result = []
    for q in keep:
        s = int(ss[q])
        t = int(chosen[q])
        result.append((float(confidence[q]), s % n, s // n,
                       t % n, t // n, axis))
    return result


def solve(tiles, rows, cols):
    tiles = np.asarray(tiles)
    n = len(tiles)
    if n == 0:
        return np.zeros((rows, cols), dtype=np.int32)
    if n == 1:
        return np.ones((rows, cols), dtype=np.int32)

    edges = []
    if cols > 1:
        edges.extend(_proposals(tiles, 1))
    if rows > 1:
        edges.extend(_proposals(tiles, 0))
    edges.sort(key=lambda e: (-e[0], e[1], e[3], e[5], e[2], e[4]))

    owner = list(range(n))
    py = [0] * n
    px = [0] * n
    rotation = [0] * n
    groups = [{(0, 0): i} for i in range(n)]
    bounds = [(0, 0, 0, 0) for _ in range(n)]
    used = np.zeros((n, 4), dtype=np.bool_)

    for confidence, a, ar, b, br, axis in edges:
        ga, gb = owner[a], owner[b]
        if ga == gb:
            continue
        sa = ((1 if axis else 2) + 2 * ar) % 4
        sb = ((3 if axis else 0) + 2 * br) % 4
        if used[a, sa] or used[b, sb]:
            continue

        flip = rotation[a] ^ ar ^ rotation[b] ^ br
        sign = -1 if flip else 1
        direction = -1 if rotation[a] ^ ar else 1
        dy = direction if axis == 0 else 0
        dx = direction if axis == 1 else 0
        ty = py[a] + dy - sign * py[b]
        tx = px[a] + dx - sign * px[b]

        # Move the smaller coordinate map into the larger one.
        if len(groups[ga]) < len(groups[gb]):
            ga, gb = gb, ga
            ty, tx = -sign * ty, -sign * tx

        alo, ahi, alx, ahx = bounds[ga]
        blo, bhi, blx, bhx = bounds[gb]
        if sign == 1:
            blo, bhi = blo + ty, bhi + ty
            blx, bhx = blx + tx, bhx + tx
        else:
            blo, bhi = -bhi + ty, -blo + ty
            blx, bhx = -bhx + tx, -blx + tx
        lo, hi = min(alo, blo), max(ahi, bhi)
        lx, hx = min(alx, blx), max(ahx, bhx)
        if hi - lo >= rows or hx - lx >= cols:
            continue

        dest = groups[ga]
        source = groups[gb]
        moved = []
        collision = False
        for (y, x), tile in source.items():
            yy, xx = sign * y + ty, sign * x + tx
            if (yy, xx) in dest:
                collision = True
                break
            moved.append((yy, xx, tile))
        if collision:
            continue
        for yy, xx, tile in moved:
            dest[yy, xx] = tile
            owner[tile] = ga
            py[tile], px[tile] = yy, xx
            rotation[tile] ^= flip
        groups[gb] = None
        bounds[ga] = (lo, hi, lx, hx)
        used[a, sa] = True
        used[b, sb] = True

    board = np.zeros((rows, cols), dtype=np.int32)
    components = [g for g in groups if g is not None and len(g) > 1]
    components.sort(key=lambda g: (-len(g), min(g.values())))
    singles = [next(iter(g.values())) for g in groups
               if g is not None and len(g) == 1]

    def place(ids):
        ys = np.array([py[i] for i in ids], dtype=np.int32)
        xs = np.array([px[i] for i in ids], dtype=np.int32)
        ys -= ys.min()
        xs -= xs.min()
        bh, bw = int(ys.max()) + 1, int(xs.max()) + 1
        nr, nc = rows - bh + 1, cols - bw + 1
        if nr <= 0 or nc <= 0:
            return False
        values = np.array([-(i + 1) if rotation[i] else i + 1
                           for i in ids], dtype=np.int32)
        # Try both equivalent global orientations of the component.
        for turn in range(2):
            if turn:
                yy, xx = bh - 1 - ys, bw - 1 - xs
                vv = -values
            else:
                yy, xx, vv = ys, xs, values
            # Extreme points prune translations before the full shape is checked.
            order = np.argsort(yy * cols + xx)
            if len(order) > 2:
                order = np.concatenate((order[:1], order[-1:],
                                        order[1:-1]))
            valid = None
            cy = cx = None
            failed = False
            for j in order:
                y, x = int(yy[j]), int(xx[j])
                if cy is None:
                    layer = board[y:y + nr, x:x + nc] == 0
                    if valid is None:
                        valid = layer
                    else:
                        valid &= layer
                    count = int(np.count_nonzero(valid))
                    if count == 0:
                        failed = True
                        break
                    if count <= 192:
                        cy, cx = np.nonzero(valid)
                        valid = None
                else:
                    ok = board[cy + y, cx + x] == 0
                    cy, cx = cy[ok], cx[ok]
                    if len(cy) == 0:
                        failed = True
                        break
            if failed:
                continue
            if cy is None:
                positions = np.flatnonzero(valid)
                if not len(positions):
                    continue
                oy, ox = divmod(int(positions[0]), nc)
            else:
                oy, ox = int(cy[0]), int(cx[0])
            board[yy + oy, xx + ox] = vv
            return True
        return False

    # If a sparse shape cannot be packed, retain its spatial subassemblies.
    for group in components:
        stack = [list(group.values())]
        while stack:
            ids = stack.pop()
            if len(ids) == 1:
                singles.extend(ids)
                continue
            if place(ids):
                continue
            ymin = min(py[i] for i in ids)
            ymax = max(py[i] for i in ids)
            xmin = min(px[i] for i in ids)
            xmax = max(px[i] for i in ids)
            if (ymax - ymin) / max(1, rows) >= (xmax - xmin) / max(1, cols):
                ids.sort(key=lambda i: (py[i], px[i], i))
            else:
                ids.sort(key=lambda i: (px[i], py[i], i))
            cut = len(ids) // 2
            stack.append(ids[cut:])
            stack.append(ids[:cut])

    holes = np.flatnonzero(board.ravel() == 0)
    for p, i in zip(holes, singles):
        board.ravel()[p] = -(i + 1) if rotation[i] else i + 1
    return board
