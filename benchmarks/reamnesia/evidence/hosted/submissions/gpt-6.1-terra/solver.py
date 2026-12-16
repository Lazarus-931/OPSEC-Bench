import numpy as np
from scipy.spatial import cKDTree


def solve(tiles, rows, cols):
    n = rows * cols
    if n == 1:
        return np.array([[1]], dtype=np.int32)

    # Ink density, rather than brightness, makes blank margins easy to identify.
    ink = tiles[..., 0].astype(np.float32)
    ink *= 0.299
    ink += tiles[..., 1].astype(np.float32) * 0.587
    ink += tiles[..., 2].astype(np.float32) * 0.114
    ink *= -1.0 / 255.0
    ink += 1.0

    candidates = []

    def make_candidates(axis):
        if axis == 0:
            if cols == 1:
                return
            source = ink[:, :, -1]
            opposite = ink[:, :, 0]
            source_side = 1
            opposite_side = 0
        else:
            if rows == 1:
                return
            source = ink[:, -1, :]
            opposite = ink[:, 0, :]
            source_side = 3
            opposite_side = 2

        length = source.shape[1]
        target = np.concatenate((opposite, source[:, ::-1]), axis=0)
        source_power = np.mean(source * source, axis=1)
        target_power = np.mean(target * target, axis=1)
        src_ids = np.flatnonzero(source_power > 0.002)
        dst_ids = np.flatnonzero(target_power > 0.002)
        if len(src_ids) == 0 or len(dst_ids) == 0:
            return

        if length <= 12:
            bins = length
        elif n <= 500:
            bins = min(20, length)
        else:
            bins = min(9, length)
        cuts = np.linspace(0, length, bins + 1, dtype=np.int32)
        widths = np.diff(cuts).astype(np.float32)
        sf = np.add.reduceat(source, cuts[:-1], axis=1) / widths
        tf = np.add.reduceat(target, cuts[:-1], axis=1) / widths

        tree = cKDTree(tf[dst_ids], leafsize=16)
        if n <= 50:
            k = min(len(dst_ids), 2 * n)
        elif n <= 500:
            k = min(len(dst_ids), 20)
        else:
            k = min(len(dst_ids), 8)
        _, near = tree.query(sf[src_ids], k=k, eps=0.2)
        if k == 1:
            near = near[:, None]
        aa = np.repeat(src_ids, k)
        dd = dst_ids[np.asarray(near).reshape(-1)]
        bb = dd % n
        turn = dd // n
        good = aa != bb
        aa = aa[good]
        dd = dd[good]
        bb = bb[good]
        turn = turn[good]
        if len(aa) == 0:
            return

        cost = np.empty(len(aa), dtype=np.float32)
        chunk = max(256, min(12000, 1500000 // max(length, 1)))
        for start in range(0, len(aa), chunk):
            stop = min(len(aa), start + chunk)
            delta = source[aa[start:stop]] - target[dd[start:stop]]
            cost[start:stop] = np.mean(delta * delta, axis=1)

        power = (source_power[aa] + target_power[dd]) * 0.5
        similarity = 1.0 - cost / (power + 0.0001)
        ea = aa * 4 + source_side
        eb = bb * 4 + np.where(turn == 0, opposite_side, source_side)

        edge_ids = np.concatenate((ea, eb))
        edge_cost = np.concatenate((cost, cost))
        order = np.lexsort((edge_cost, edge_ids))
        sorted_ids = edge_ids[order]
        sorted_cost = edge_cost[order]
        first = np.empty(len(order), dtype=bool)
        first[0] = True
        first[1:] = sorted_ids[1:] != sorted_ids[:-1]
        starts = np.flatnonzero(first)
        best = np.full(4 * n, np.inf, dtype=np.float32)
        second = np.full(4 * n, np.inf, dtype=np.float32)
        unique_ids = sorted_ids[starts]
        best[unique_ids] = sorted_cost[starts]
        has_second = starts + 1 < len(order)
        s2 = starts[has_second] + 1
        same = sorted_ids[s2] == unique_ids[has_second]
        second[unique_ids[has_second][same]] = sorted_cost[s2[same]]
        second[~np.isfinite(second)] = 0.5

        margin_a = (second[ea] - cost) / (second[ea] + 0.0005)
        margin_b = (second[eb] - cost) / (second[eb] + 0.0005)
        strength = np.minimum(1.0, np.sqrt(power / 0.08))
        score = (similarity * np.sqrt(np.maximum(margin_a, 0) *
                                      np.maximum(margin_b, 0)) *
                 (0.35 + 0.65 * strength))
        keep = (similarity > 0.3) & (margin_a > 0.01) & (margin_b > 0.01) & (score > 0.015)
        if np.any(keep):
            candidates.append((aa[keep].astype(np.int32),
                               bb[keep].astype(np.int32),
                               turn[keep].astype(np.int8),
                               np.full(np.count_nonzero(keep), axis, dtype=np.int8),
                               score[keep]))

    make_candidates(0)
    make_candidates(1)
    del ink

    parent = np.arange(n, dtype=np.int32)
    sizes = np.ones(n, dtype=np.int32)
    rr = np.zeros(n, dtype=np.int32)
    cc = np.zeros(n, dtype=np.int32)
    orientation = np.zeros(n, dtype=np.int8)
    minr = np.zeros(n, dtype=np.int32)
    maxr = np.zeros(n, dtype=np.int32)
    minc = np.zeros(n, dtype=np.int32)
    maxc = np.zeros(n, dtype=np.int32)
    groups = [{(0, 0): i} for i in range(n)]

    def root(x):
        x = int(x)
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = int(parent[x])
        return x

    if candidates:
        a = np.concatenate([v[0] for v in candidates])
        b = np.concatenate([v[1] for v in candidates])
        turns = np.concatenate([v[2] for v in candidates])
        axes = np.concatenate([v[3] for v in candidates])
        scores = np.concatenate([v[4] for v in candidates])
        ordering = np.argsort(-scores, kind="stable")

        for j in ordering:
            x = int(a[j])
            y = int(b[j])
            rx = root(x)
            ry = root(y)
            if rx == ry:
                continue

            flip = int(orientation[x] ^ orientation[y] ^ turns[j])
            sign = -1 if flip else 1
            direction = -1 if orientation[x] else 1
            dr = direction if axes[j] == 1 else 0
            dc = direction if axes[j] == 0 else 0

            if sizes[rx] >= sizes[ry]:
                large, small = rx, ry
                tr = int(rr[x]) + dr - sign * int(rr[y])
                tc = int(cc[x]) + dc - sign * int(cc[y])
            else:
                large, small = ry, rx
                tr = int(rr[y]) - sign * (int(rr[x]) + dr)
                tc = int(cc[y]) - sign * (int(cc[x]) + dc)

            if sign == 1:
                sr0 = int(minr[small]) + tr
                sr1 = int(maxr[small]) + tr
                sc0 = int(minc[small]) + tc
                sc1 = int(maxc[small]) + tc
            else:
                sr0 = -int(maxr[small]) + tr
                sr1 = -int(minr[small]) + tr
                sc0 = -int(maxc[small]) + tc
                sc1 = -int(minc[small]) + tc
            nr0 = min(int(minr[large]), sr0)
            nr1 = max(int(maxr[large]), sr1)
            nc0 = min(int(minc[large]), sc0)
            nc1 = max(int(maxc[large]), sc1)
            if nr1 - nr0 >= rows or nc1 - nc0 >= cols:
                continue

            big = groups[large]
            little = groups[small]
            collision = False
            for r, c in little:
                if (sign * r + tr, sign * c + tc) in big:
                    collision = True
                    break
            if collision:
                continue

            for (r, c), tile in little.items():
                nr = sign * r + tr
                nc = sign * c + tc
                big[(nr, nc)] = tile
                rr[tile] = nr
                cc[tile] = nc
                if flip:
                    orientation[tile] ^= 1
            groups[small] = None
            parent[small] = large
            sizes[large] += sizes[small]
            minr[large], maxr[large] = nr0, nr1
            minc[large], maxc[large] = nc0, nc1

    board = np.zeros((rows, cols), dtype=np.int32)
    flat = board.ravel()
    roots = [i for i in range(n) if parent[i] == i and sizes[i] > 1]
    roots.sort(key=lambda i: -int(sizes[i]))
    placed = np.zeros(n, dtype=bool)

    for g in roots:
        items = list(groups[g].items())
        items.sort(key=lambda z: (z[0][0], z[0][1]))
        rbase, cbase = items[0][0]
        height = int(maxr[g] - minr[g] + 1)
        width = int(maxc[g] - minc[g] + 1)
        anchor_c = cbase - int(minc[g])

        free = np.flatnonzero(flat == 0)
        ar = free // cols
        ac = free % cols
        valid = (ar + height <= rows) & (ac >= anchor_c) & (ac - anchor_c + width <= cols)
        possible = free[valid]
        if len(possible) == 0:
            continue
        for (r, c), tile in items[1:]:
            offset = (r - rbase) * cols + c - cbase
            possible = possible[flat[possible + offset] == 0]
            if len(possible) == 0:
                break
        if len(possible) == 0:
            continue
        anchor = int(possible[0])
        for (r, c), tile in items:
            index = anchor + (r - rbase) * cols + c - cbase
            flat[index] = -(tile + 1) if orientation[tile] else tile + 1
            placed[tile] = True

    remaining = np.flatnonzero(~placed)
    free = np.flatnonzero(flat == 0)
    values = remaining.astype(np.int32) + 1
    values = np.where(orientation[remaining] != 0, -values, values)
    flat[free] = values
    return board
