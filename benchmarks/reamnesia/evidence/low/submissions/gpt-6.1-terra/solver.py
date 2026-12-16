import numpy as np
from scipy.spatial import cKDTree


def solve(tiles, rows, cols):
    n, h, w, _ = tiles.shape
    if n == 0:
        return np.zeros((rows, cols), dtype=np.int32)

    # Integer luminance, with white represented by zero.
    t = tiles.astype(np.uint16)
    ink = (255 - ((77 * t[..., 0] + 150 * t[..., 1] +
                   29 * t[..., 2]) >> 8)).astype(np.float32) / 255.0
    del t

    parent = np.arange(n, dtype=np.int32)
    size = np.ones(n, dtype=np.int32)
    px = np.zeros(n, dtype=np.int32)
    py = np.zeros(n, dtype=np.int32)
    ori = np.zeros(n, dtype=np.int8)
    members = {i: [i] for i in range(n)}
    occupied = {i: {(0, 0)} for i in range(n)}

    def root(a):
        while parent[a] != a:
            parent[a] = parent[parent[a]]
            a = int(parent[a])
        return a

    edges = []

    def make_candidates(first, second, inner_first, inner_second, dx, dy):
        length = first.shape[1]
        # Both possible orientations of every tile.
        a = np.concatenate((first, second[:, ::-1]), axis=0)
        b = np.concatenate((second, first[:, ::-1]), axis=0)
        ai = np.concatenate((inner_first, inner_second[:, ::-1]), axis=0)
        bi = np.concatenate((inner_second, inner_first[:, ::-1]), axis=0)

        # Average consecutive pixels rather than sampling individual pixels.
        bins = min(length, 24)
        cuts = np.linspace(0, length, bins + 1, dtype=np.int32)
        af = np.empty((2 * n, bins), dtype=np.float32)
        bf = np.empty_like(af)
        for j in range(bins):
            af[:, j] = a[:, cuts[j]:cuts[j + 1]].mean(axis=1)
            bf[:, j] = b[:, cuts[j]:cuts[j + 1]].mean(axis=1)

        active_a = np.flatnonzero(af.mean(axis=1) > 0.012)
        active_b = np.flatnonzero(bf.mean(axis=1) > 0.012)
        if not len(active_a) or not len(active_b):
            return

        tree = cKDTree(bf[active_b], leafsize=24, compact_nodes=True)
        k = min(8 if n > 2000 else 24, len(active_b))
        _, ind = tree.query(af[active_a], k=k, eps=0.7 if n > 2000 else 0.15)
        if k == 1:
            ind = ind[:, None]

        # Work in batches to keep the temporary boundary arrays small.
        batch = max(16, min(512, 200000 // max(1, length * k)))
        for start in range(0, len(active_a), batch):
            ids = active_a[start:start + batch]
            js = active_b[ind[start:start + batch]]
            aa = a[ids, None, :]
            bb = b[js]
            ia = ai[ids, None, :]
            ib = bi[js]
            seam = bb - aa
            mismatch = np.mean(np.abs(seam), axis=2)
            strength = (np.mean(aa, axis=2) + np.mean(bb, axis=2)) * 0.5
            gradient = ((aa - ia) + (ib - bb)) * 0.5
            continuation = np.mean(np.abs(seam - gradient), axis=2)
            score = (mismatch + 0.20 * continuation) / (strength + 0.045)
            score[js % n == ids[:, None] % n] = 10.0

            order = np.argsort(score, axis=1)
            for q, i in enumerate(ids):
                best = int(order[q, 0])
                s = float(score[q, best])
                if s > 0.78:
                    continue
                second_score = float(score[q, order[q, 1]]) if k > 1 else 1.0
                # Identical edge profiles carry little evidence by themselves.
                ambiguity = max(0.0, 0.12 - (second_score - s))
                rank = s + 0.65 * ambiguity
                j = int(js[q, best])
                edges.append((rank, int(i % n), j % n,
                              int(i // n), j // n, dx, dy))

    make_candidates(ink[:, :, -1], ink[:, :, 0],
                    ink[:, :, max(0, w - 2)], ink[:, :, min(1, w - 1)],
                    1, 0)
    make_candidates(ink[:, -1, :], ink[:, 0, :],
                    ink[:, max(0, h - 2), :], ink[:, min(1, h - 1), :],
                    0, 1)
    del ink
    edges.sort()

    bounds = {i: (0, 0, 0, 0) for i in range(n)}

    for _, a, b, sa, sb, dx, dy in edges:
        ra, rb = root(a), root(b)
        if ra == rb:
            continue

        # Reverse the constraint if that makes the smaller component move.
        if size[ra] < size[rb]:
            a, b = b, a
            sa, sb = sb, sa
            ra, rb = rb, ra
            dx, dy = -dx, -dy

        direction = -1 if (int(ori[a]) ^ sa) else 1
        flip = int(ori[a]) ^ int(ori[b]) ^ sa ^ sb
        sign = -1 if flip else 1
        tx = int(px[a]) + direction * dx - sign * int(px[b])
        ty = int(py[a]) + direction * dy - sign * int(py[b])

        ax0, ax1, ay0, ay1 = bounds[ra]
        bx0, bx1, by0, by1 = bounds[rb]
        if flip:
            bx0, bx1 = -bx1, -bx0
            by0, by1 = -by1, -by0
        bx0 += tx
        bx1 += tx
        by0 += ty
        by1 += ty
        new_bounds = (min(ax0, bx0), max(ax1, bx1),
                      min(ay0, by0), max(ay1, by1))
        if new_bounds[1] - new_bounds[0] >= cols or new_bounds[3] - new_bounds[2] >= rows:
            continue

        dest = occupied[ra]
        moved = members[rb]
        collision = False
        for v in moved:
            pos = (sign * int(px[v]) + tx, sign * int(py[v]) + ty)
            if pos in dest:
                collision = True
                break
        if collision:
            continue
        for v in moved:
            px[v] = sign * int(px[v]) + tx
            py[v] = sign * int(py[v]) + ty
            ori[v] ^= flip
            dest.add((int(px[v]), int(py[v])))
        members[ra].extend(moved)
        parent[rb] = ra
        size[ra] += size[rb]
        bounds[ra] = new_bounds
        del members[rb]
        del occupied[rb]
        del bounds[rb]

    board = np.zeros((rows, cols), dtype=np.int32)
    components = sorted(members.items(), key=lambda item: -len(item[1]))
    leftovers = []

    for r, group in components:
        if len(group) == 1:
            leftovers.extend(group)
            continue
        x0, x1, y0, y1 = bounds[r]
        xs = np.asarray([int(px[v]) - x0 for v in group], dtype=np.int32)
        ys = np.asarray([int(py[v]) - y0 for v in group], dtype=np.int32)
        bh, bw = y1 - y0 + 1, x1 - x0 + 1
        placed = False
        # Anchor the component at free cells, limiting work on fragmented boards.
        for yy in range(rows - bh + 1):
            if placed:
                break
            for xx in range(cols - bw + 1):
                if board[yy, xx] != 0:
                    continue
                if np.any(board[yy + ys, xx + xs]):
                    continue
                vals = np.asarray([(-v - 1 if ori[v] else v + 1)
                                   for v in group], dtype=np.int32)
                board[yy + ys, xx + xs] = vals
                placed = True
                break
        if not placed:
            leftovers.extend(group)

    free = np.flatnonzero(board.ravel() == 0)
    flat = board.ravel()
    for pos, v in zip(free, leftovers):
        flat[pos] = -v - 1 if ori[v] else v + 1
    return board
