import numpy as np
from scipy.spatial import cKDTree

def _edge(a, side, limit):
    if side == 0:
        x, y = a[:, :, -1, :], a[:, :, -2, :]
    elif side == 1:
        x, y = a[:, :, 0, :], a[:, :, 1, :]
    elif side == 2:
        x, y = a[:, -1, :, :], a[:, -2, :, :]
    else:
        x, y = a[:, 0, :, :], a[:, 1, :, :]
    length = x.shape[1]
    if length > limit:
        cuts = np.linspace(0, length, limit + 1).astype(np.int32)
        count = np.diff(cuts)[None, :, None]
        x = np.add.reduceat(x.astype(np.float32), cuts[:-1], axis=1) / count
        y = np.add.reduceat(y.astype(np.float32), cuts[:-1], axis=1) / count
    else:
        x = x.astype(np.float32)
        y = y.astype(np.float32)
    return (x + .4 * (x - y)).astype(np.float32)

def _features(x):
    g = x.mean(axis=2)
    m = min(12, g.shape[1])
    cuts = np.linspace(0, g.shape[1], m + 1).astype(np.int32)
    z = np.add.reduceat(g, cuts[:-1], axis=1)
    z /= np.diff(cuts)[None, :]
    col = x.mean(axis=1)
    return np.ascontiguousarray(np.column_stack(
        (z, (col[:, 0] - col[:, 1]) * 1.5,
         (col[:, 2] - col[:, 1]) * 1.5)), dtype=np.float32)

def _proposals(a, b, n, direction):
    fa, fb = _features(a), _features(b)
    # Constant, nearly white edges contain no positional evidence.
    active_a = np.min(a, axis=(1, 2)) < 247
    active_b = np.min(b, axis=(1, 2)) < 247
    ia = np.flatnonzero(active_a)
    ib = np.flatnonzero(active_b)
    if len(ia) == 0 or len(ib) < 2:
        return []
    k = min(12 if n > 2000 else 28, len(ib))
    tree = cKDTree(fb[ib], leafsize=24)
    best_id = np.full(2*n, -1, np.int32)
    best_val = np.full(2*n, 1e6, np.float32)
    second_val = np.full(2*n, 1e6, np.float32)
    second_id = np.full(2*n, -1, np.int32)
    for start in range(0, len(ia), 1024):
        ids = ia[start:start+1024]
        _, near = tree.query(fa[ids], k=k, eps=.25)
        if k == 1:
            near = near[:, None]
        cand = ib[near]
        diff = a[ids, None, :, :] - b[cand]
        scores = np.sqrt(np.mean(diff * diff, axis=(2, 3)))
        scores[cand % n == ids[:, None] % n] = 1e6
        order = np.argsort(scores, axis=1)
        rr = np.arange(len(ids))
        j = order[:, 0]
        best_id[ids] = cand[rr, j]
        best_val[ids] = scores[rr, j]
        if k > 1:
            j = order[:, 1]
            second_id[ids] = cand[rr, j]
            second_val[ids] = scores[rr, j]
    out = []
    for i in ia:
        j = int(best_id[i])
        v = float(best_val[i])
        s = float(second_val[i])
        if j < 0 or v > 100:
            continue
        q = (v + 2.5) / (s + 2.5) + .0025 * v
        if q < 1.22:
            out.append((q, int(i % n), int(j % n),
                        int(i // n), int(j // n), direction))
        j2 = int(second_id[i])
        if j2 >= 0 and s < 25:
            q2 = (s + 2.5) / (v + 2.5) + .0025 * s + .035
            if q2 < 1.16:
                out.append((q2, int(i % n), int(j2 % n),
                            int(i // n), int(j2 // n), direction))
    return out

def solve(tiles, rows, cols):
    n = len(tiles)
    if n == 0:
        return np.zeros((rows, cols), dtype=np.int32)
    limit = 256 if n < 100 else (96 if n < 1000 else 50)
    proposals = []
    for side, opposite, direction in ((0, 1, 0), (2, 3, 1)):
        if direction == 1 and rows == 1:
            continue
        e = _edge(tiles, side, limit)
        f = _edge(tiles, opposite, limit)
        a = np.concatenate((e, f[:, ::-1]), axis=0)
        b = np.concatenate((f, e[:, ::-1]), axis=0)
        proposals.extend(_proposals(a, b, n, direction))
        del a, b, e, f
    proposals.sort(key=lambda z: z[0])

    owner = np.arange(n, dtype=np.int32)
    py = np.zeros(n, dtype=np.int32)
    px = np.zeros(n, dtype=np.int32)
    rotation = np.zeros(n, dtype=np.int8)
    members = [[i] for i in range(n)]
    occupied = [{(0, 0)} for _ in range(n)]
    bounds = [[0, 0, 0, 0] for _ in range(n)]

    for quality, a, b, oa, ob, direction in proposals:
        ca, cb = int(owner[a]), int(owner[b])
        if ca == cb:
            continue
        dy, dx = ((0, 1) if direction == 0 else (1, 0))
        if len(members[ca]) < len(members[cb]):
            a, b = b, a
            oa, ob = ob, oa
            ca, cb = cb, ca
            dy, dx = -dy, -dx
        qa = int(rotation[a]) ^ oa
        flip = int(rotation[b]) ^ ob ^ qa
        sign = -1 if flip else 1
        sgna = -1 if qa else 1
        ty = int(py[a]) + sgna*dy - sign*int(py[b])
        tx = int(px[a]) + sgna*dx - sign*int(px[b])
        ay0, ay1, ax0, ax1 = bounds[ca]
        by0, by1, bx0, bx1 = bounds[cb]
        if flip:
            by0, by1 = -by1, -by0
            bx0, bx1 = -bx1, -bx0
        by0 += ty
        by1 += ty
        bx0 += tx
        bx1 += tx
        y0, y1 = min(ay0, by0), max(ay1, by1)
        x0, x1 = min(ax0, bx0), max(ax1, bx1)
        if y1-y0 >= rows or x1-x0 >= cols:
            continue
        occ = occupied[ca]
        transformed = []
        collision = False
        for v in members[cb]:
            yy = sign*int(py[v]) + ty
            xx = sign*int(px[v]) + tx
            if (yy, xx) in occ:
                collision = True
                break
            transformed.append((yy, xx))
        if collision:
            continue
        for v, (yy, xx) in zip(members[cb], transformed):
            py[v], px[v] = yy, xx
            rotation[v] ^= flip
            owner[v] = ca
        occ.update(transformed)
        members[ca].extend(members[cb])
        members[cb] = []
        occupied[cb] = None
        bounds[ca] = [y0, y1, x0, x1]
    del proposals, occupied

    groups = [i for i in range(n) if members[i]]
    groups.sort(key=lambda i: -len(members[i]))
    board = np.zeros((rows, cols), dtype=np.int32)
    free = np.ones((rows, cols), dtype=bool)
    pending = []
    for root in groups:
        vs = np.asarray(members[root], dtype=np.int32)
        if len(vs) == 1:
            pending.append(int(vs[0]))
            continue
        yy = py[vs].astype(np.int32)
        xx = px[vs].astype(np.int32)
        yy -= yy.min()
        xx -= xx.min()
        h, w = int(yy.max())+1, int(xx.max())+1
        placed = False
        # Try both half-turns; this changes no internal joins.
        for turn in range(2):
            if turn:
                yy = h-1-yy
                xx = w-1-xx
            anchor = int(np.argmin(yy*cols + xx))
            fy, fx = np.nonzero(free)
            cy = fy-int(yy[anchor])
            cx = fx-int(xx[anchor])
            valid = (cy >= 0) & (cx >= 0) & (cy+h <= rows) & (cx+w <= cols)
            cy, cx = cy[valid], cx[valid]
            found = -1
            # Small batches avoid constructing a page-by-component matrix.
            batch = max(1, min(256, 120000 // len(vs)))
            for start in range(0, len(cy), batch):
                sy = cy[start:start+batch]
                sx = cx[start:start+batch]
                ok = np.all(free[sy[:, None]+yy, sx[:, None]+xx], axis=1)
                if np.any(ok):
                    found = start + int(np.argmax(ok))
                    break
            if found >= 0:
                oy, ox = int(cy[found]), int(cx[found])
                values = (vs+1) * np.where((rotation[vs] ^ turn) != 0, -1, 1)
                board[oy+yy, ox+xx] = values
                free[oy+yy, ox+xx] = False
                placed = True
                break
        if not placed:
            pending.extend(int(v) for v in vs)
    spots = np.flatnonzero(free.ravel())
    if pending:
        ids = np.asarray(pending, dtype=np.int32)
        values = (ids+1) * np.where(rotation[ids] != 0, -1, 1)
        board.ravel()[spots[:len(ids)]] = values
    return board
