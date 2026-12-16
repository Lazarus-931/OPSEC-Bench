import numpy as np
from scipy.spatial import cKDTree


def solve(tiles, rows, cols):
    n, h, w, _ = tiles.shape
    if n == 0:
        return np.zeros((rows, cols), dtype=np.int32)

    # Each oriented side has index 2*tile + rotation. Rotation 1 is 180 degrees.
    left = np.concatenate((tiles[:, :, 0, :], tiles[:, ::-1, -1, :]), axis=0)
    right = np.concatenate((tiles[:, :, -1, :], tiles[:, ::-1, 0, :]), axis=0)
    top = np.concatenate((tiles[:, 0, :, :], tiles[:, -1, ::-1, :]), axis=0)
    bottom = np.concatenate((tiles[:, -1, :, :], tiles[:, 0, ::-1, :]), axis=0)

    # Put the two rotations of each tile next to one another.
    def interleave(a):
        return a.reshape(2, n, *a.shape[1:]).transpose(
            1, 0, *range(2, a.ndim + 1)
        ).reshape(2 * n, *a.shape[1:])

    left, right, top, bottom = map(interleave, (left, right, top, bottom))

    if w > 1:
        left_in = interleave(np.concatenate(
            (tiles[:, :, 1, :], tiles[:, ::-1, -2, :]), axis=0))
        right_in = interleave(np.concatenate(
            (tiles[:, :, -2, :], tiles[:, ::-1, 1, :]), axis=0))
    else:
        left_in, right_in = left, right
    if h > 1:
        top_in = interleave(np.concatenate(
            (tiles[:, 1, :, :], tiles[:, -2, ::-1, :]), axis=0))
        bottom_in = interleave(np.concatenate(
            (tiles[:, -2, :, :], tiles[:, 1, ::-1, :]), axis=0))
    else:
        top_in, bottom_in = top, bottom

    del tiles
    candidates = []

    def make_candidates(source, target, source_in, target_in, direction):
        length = source.shape[1]
        bins = min(length, 12 if n < 1000 else 8)
        cuts = np.linspace(0, length, bins + 1).astype(int)
        cuts = np.maximum.accumulate(cuts)
        cuts[-1] = length

        def describe(edge):
            gray = (edge[:, :, 0].astype(np.float32) * .299
                    + edge[:, :, 1].astype(np.float32) * .587
                    + edge[:, :, 2].astype(np.float32) * .114)
            desc = np.stack([
                gray[:, cuts[j]:cuts[j + 1]].mean(axis=1)
                for j in range(bins)
            ], axis=1)
            active = np.ones(2 * n, dtype=bool)
            if n > 400:
                deviation = gray.std(axis=1)
                if n > 2000:
                    active = deviation > 5
                else:
                    active = (deviation > 4) | (gray.mean(axis=1) < 225)
            return desc, active

        sd, sa = describe(source)
        td, ta = describe(target)
        si = np.flatnonzero(sa)
        ti = np.flatnonzero(ta)
        if len(si) == 0 or len(ti) == 0:
            return
        k = min(6 if n < 2000 else 5, len(ti))
        tree = cKDTree(td[ti])
        _, neighbors = tree.query(sd[si], k=k, eps=.12)
        neighbors = np.asarray(neighbors).reshape(-1, k)
        aa = np.repeat(si, k)
        bb = ti[neighbors.ravel()]
        valid = (aa // 2 != bb // 2)
        aa, bb = aa[valid], bb[valid]
        if not len(aa):
            return

        # Evaluate actual border pixels; descriptors are only a search index.
        for start in range(0, len(aa), 12000):
            a = aa[start:start + 12000]
            b = bb[start:start + 12000]
            x = source[a].astype(np.int16)
            y = target[b].astype(np.int16)
            diff = np.abs(x - y).mean(axis=(1, 2))
            gx = x - source_in[a].astype(np.int16)
            gy = target_in[b].astype(np.int16) - y
            slope = np.abs(gx - gy).mean(axis=(1, 2))
            score = diff + .13 * slope
            # Prefer informative joins over equally close, nearly blank joins.
            contrast = np.minimum(sd[a].std(axis=1), td[b].std(axis=1))
            priority = score - .10 * contrast
            keep = (diff < 43) & (score < 53)
            if np.any(keep):
                candidates.append((
                    priority[keep].astype(np.float32),
                    a[keep].astype(np.int32),
                    b[keep].astype(np.int32),
                    np.full(np.count_nonzero(keep), direction, np.int8)
                ))

    make_candidates(right, left, right_in, left_in, 0)
    make_candidates(bottom, top, bottom_in, top_in, 1)
    del left, right, top, bottom, left_in, right_in, top_in, bottom_in

    parent = np.arange(n, dtype=np.int32)
    size = np.ones(n, dtype=np.int32)
    ox = np.zeros(n, dtype=np.int32)
    oy = np.zeros(n, dtype=np.int32)
    parity = np.zeros(n, dtype=np.int8)
    maps = {i: {(0, 0): i} for i in range(n)}
    bounds = {i: (0, 0, 0, 0) for i in range(n)}
    used = np.zeros((n, 4), dtype=bool)  # left, right, top, bottom

    def find(i):
        p = int(parent[i])
        if p != i:
            r = find(p)
            sign = -1 if parity[i] else 1
            ox[i] += sign * ox[p]
            oy[i] += sign * oy[p]
            parity[i] ^= parity[p]
            parent[i] = r
        return int(parent[i])

    if candidates:
        priorities = np.concatenate([c[0] for c in candidates])
        aa = np.concatenate([c[1] for c in candidates])
        bb = np.concatenate([c[2] for c in candidates])
        dirs = np.concatenate([c[3] for c in candidates])
        order = np.argsort(priorities, kind="stable")

        for idx in order:
            a = int(aa[idx])
            b = int(bb[idx])
            ia, ib = a // 2, b // 2
            ra, rb = a & 1, b & 1
            direction = int(dirs[idx])
            if direction == 0:
                side_a = 1 if ra == 0 else 0
                side_b = 0 if rb == 0 else 1
                dx, dy = 1, 0
            else:
                side_a = 3 if ra == 0 else 2
                side_b = 2 if rb == 0 else 3
                dx, dy = 0, 1
            if used[ia, side_a] or used[ib, side_b]:
                continue

            root_a = find(ia)
            root_b = find(ib)
            if root_a == root_b:
                continue

            # Coordinates in root_a's frame:
            # position(root_b) = sign(p)*position_in_b + (tx,ty).
            root_a_rotation = ra ^ int(parity[ia])
            p = root_a_rotation ^ rb ^ int(parity[ib])
            sa = -1 if root_a_rotation else 1
            sb = -1 if p else 1
            tx = int(ox[ia]) + sa * dx - sb * int(ox[ib])
            ty = int(oy[ia]) + sa * dy - sb * int(oy[ib])

            if size[root_a] < size[root_b]:
                root_a, root_b = root_b, root_a
                tx, ty = -sb * tx, -sb * ty

            ax0, ax1, ay0, ay1 = bounds[root_a]
            bx0, bx1, by0, by1 = bounds[root_b]
            if sb < 0:
                bx0, bx1 = -bx1, -bx0
                by0, by1 = -by1, -by0
            bx0 += tx
            bx1 += tx
            by0 += ty
            by1 += ty
            nx0, nx1 = min(ax0, bx0), max(ax1, bx1)
            ny0, ny1 = min(ay0, by0), max(ay1, by1)
            if nx1 - nx0 >= cols or ny1 - ny0 >= rows:
                continue

            large = maps[root_a]
            small = maps[root_b]
            transformed = {}
            collision = False
            for (x, y), tile in small.items():
                key = (sb * x + tx, sb * y + ty)
                if key in large:
                    collision = True
                    break
                transformed[key] = tile
            if collision:
                continue

            large.update(transformed)
            del maps[root_b]
            bounds[root_a] = (nx0, nx1, ny0, ny1)
            del bounds[root_b]
            parent[root_b] = root_a
            ox[root_b], oy[root_b] = tx, ty
            parity[root_b] = p
            size[root_a] += size[root_b]
            used[ia, side_a] = True
            used[ib, side_b] = True

    board = np.zeros((rows, cols), dtype=np.int32)
    groups = sorted(maps, key=lambda r: (-size[r], r))
    deferred = []

    for root in groups:
        members = maps[root]
        x0, x1, y0, y1 = bounds[root]
        width, height = x1 - x0 + 1, y1 - y0 + 1
        if width > cols or height > rows:
            deferred.extend(members.values())
            continue
        positions = [(x - x0, y - y0, tile)
                     for (x, y), tile in members.items()]
        placed = False
        for by in range(rows - height + 1):
            if placed:
                break
            for bx in range(cols - width + 1):
                if all(board[by + y, bx + x] == 0 for x, y, _ in positions):
                    for x, y, tile in positions:
                        find(tile)
                        board[by + y, bx + x] = (
                            -(tile + 1) if parity[tile] else tile + 1
                        )
                    placed = True
                    break
        if not placed:
            deferred.extend(members.values())

    if deferred:
        holes = np.flatnonzero(board.ravel() == 0)
        flat = board.ravel()
        for tile, cell in zip(deferred, holes):
            flat[cell] = tile + 1

    return board
