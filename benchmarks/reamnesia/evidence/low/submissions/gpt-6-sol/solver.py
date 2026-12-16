import numpy as np
from scipy.spatial import cKDTree


def solve(tiles, rows, cols):
    n, h, w, _ = tiles.shape
    if n == 0:
        return np.zeros((rows, cols), dtype=np.int32)

    # Work with a small number of regularly spaced pixels from each edge.
    a = np.asarray(tiles, dtype=np.uint8)
    ix = np.linspace(0, h - 1, min(12, h), dtype=np.int32)
    iy = np.linspace(0, w - 1, min(12, w), dtype=np.int32)

    left = a[:, ix, 0, :].copy()
    right = a[:, ix, -1, :].copy()
    top = a[:, 0, iy, :].copy()
    bottom = a[:, -1, iy, :].copy()

    # Index 2*i+o denotes tile i with orientation o.
    def oriented_edges(lo, hi):
        return (np.stack((lo, hi[:, ::-1]), axis=1).reshape(2 * n, -1, 3),
                np.stack((hi, lo[:, ::-1]), axis=1).reshape(2 * n, -1, 3))

    L, R = oriented_edges(left, right)
    T, B = oriented_edges(top, bottom)

    parent = np.arange(n, dtype=np.int32)
    members = [[i] for i in range(n)]
    positions = [{i: (0, 0, 0)} for i in range(n)]

    def root(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = int(parent[i])
        return i

    def candidates(source, target, direction, k=4):
        # A reduced feature is sufficient for searching; the full sampled edge
        # is used to rank the resulting candidates.
        take = np.linspace(0, source.shape[1] - 1,
                           min(8, source.shape[1]), dtype=np.int32)
        x = source[:, take].reshape(2 * n, -1).astype(np.float32)
        y = target[:, take].reshape(2 * n, -1).astype(np.float32)
        tree = cKDTree(y)
        _, neighbors = tree.query(x, k=min(k + 1, 2 * n))
        if neighbors.ndim == 1:
            neighbors = neighbors[:, None]

        out = []
        for u in range(2 * n):
            vlist = neighbors[u]
            valid = vlist[(vlist // 2) != (u // 2)]
            if not len(valid):
                continue
            diff = source[u].astype(np.int16) - target[valid].astype(np.int16)
            errors = np.mean(diff.astype(np.float32) ** 2, axis=(1, 2))
            order = np.argsort(errors)
            best = float(errors[order[0]])
            second = float(errors[order[1]]) if len(order) > 1 else best + 500.
            for rank in order[:min(3, len(order))]:
                v = int(valid[rank])
                score = float(errors[rank])
                # Clear, nonwhite edges carry substantially more information.
                edge = source[u].astype(np.float32)
                variation = float(np.mean(np.var(edge, axis=0)))
                darkness = float(np.mean(255.0 - edge))
                information = min(1.0, (variation + 3.0 * darkness) / 220.0)
                priority = score / (0.35 + information)
                if rank != order[0]:
                    priority += min(180.0, max(0.0, second - best)) * 0.35
                out.append((priority, score, u, v, direction))
        return out

    horizontal = candidates(R, L, 1)
    vertical = [] if rows == 1 else candidates(B, T, 0)

    def merge(edge, require_support=False):
        _, score, u, v, direction = edge
        i, oi = divmod(u, 2)
        j, oj = divmod(v, 2)
        ri, rj = root(i), root(j)
        if ri == rj:
            return False

        pi = positions[ri]
        pj = positions[rj]
        yi, xi, ai = pi[i]
        yj, xj, aj = pj[j]

        # Transform the second component into the first component's frame.
        flip = ai ^ oi ^ oj ^ aj
        s = -1 if flip else 1
        dy, dx = ((0, 1) if direction else (1, 0))
        if ai ^ oi:
            dy, dx = -dy, -dx
        ty = yi + dy - s * yj
        tx = xi + dx - s * xj

        transformed = {}
        for tile, (y, x, orientation) in pj.items():
            transformed[tile] = (s * y + ty, s * x + tx, orientation ^ flip)

        occupied = {(y, x) for y, x, _ in pi.values()}
        if any((y, x) in occupied for y, x, _ in transformed.values()):
            return False

        allcoords = [(y, x) for y, x, _ in pi.values()]
        allcoords.extend((y, x) for y, x, _ in transformed.values())
        ys, xs = zip(*allcoords)
        if max(ys) - min(ys) >= rows or max(xs) - min(xs) >= cols:
            return False

        if require_support:
            lookup = {(y, x): (tile, orientation)
                      for tile, (y, x, orientation) in pi.items()}
            contact = 0
            evidence = 0.0
            for tile, (y, x, orientation) in transformed.items():
                neighbor = lookup.get((y - 1, x))
                if neighbor is not None:
                    other, oo = neighbor
                    d = B[2 * other + oo].astype(np.int16) - T[2 * tile + orientation].astype(np.int16)
                    evidence += float(np.mean(d.astype(np.float32) ** 2))
                    contact += 1
                neighbor = lookup.get((y + 1, x))
                if neighbor is not None:
                    other, oo = neighbor
                    d = B[2 * tile + orientation].astype(np.int16) - T[2 * other + oo].astype(np.int16)
                    evidence += float(np.mean(d.astype(np.float32) ** 2))
                    contact += 1
            if contact > 1 and evidence / contact > max(1300.0, score * 2.2 + 100.0):
                return False

        pi.update(transformed)
        members[ri].extend(members[rj])
        parent[rj] = ri
        positions[rj] = {}
        members[rj] = []
        return True

    # Long vertical cut edges are generally much more discriminative than the
    # short edges between rows. Establish horizontal runs first.
    horizontal.sort(key=lambda e: e[0])
    for edge in horizontal:
        merge(edge)

    if vertical:
        vertical.sort(key=lambda e: e[0])
        for edge in vertical:
            merge(edge, require_support=True)

    components = [positions[i] for i in range(n) if parent[i] == i]
    components.sort(key=lambda p: -len(p))
    result = np.zeros((rows, cols), dtype=np.int32)

    for component in components:
        coords = list(component.values())
        miny = min(p[0] for p in coords)
        minx = min(p[1] for p in coords)
        maxy = max(p[0] for p in coords)
        maxx = max(p[1] for p in coords)
        ch, cw = maxy - miny + 1, maxx - minx + 1

        locations = []
        for y0 in range(rows - ch + 1):
            for x0 in range(cols - cw + 1):
                if all(result[y0 + y - miny, x0 + x - minx] == 0
                       for y, x, _ in coords):
                    locations.append((y0, x0))
                    break
            if locations:
                break
        if not locations:
            continue
        y0, x0 = locations[0]
        for tile, (y, x, orientation) in component.items():
            result[y0 + y - miny, x0 + x - minx] = (
                tile + 1 if orientation == 0 else -(tile + 1))

    # This also handles unusual geometries where a component cannot fit among
    # the already placed ones.
    used = np.abs(result[result != 0])
    free_tiles = np.setdiff1d(np.arange(1, n + 1, dtype=np.int32),
                              used, assume_unique=False)
    result[result == 0] = free_tiles[:np.count_nonzero(result == 0)]
    return result
