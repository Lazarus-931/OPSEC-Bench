import numpy as np
from scipy.spatial import cKDTree


def solve(tiles, rows, cols):
    n = rows * cols
    h, w = tiles.shape[1:3]

    g = (0.299 * tiles[..., 0].astype(np.float32) +
         0.587 * tiles[..., 1].astype(np.float32) +
         0.114 * tiles[..., 2].astype(np.float32))

    ns = 2 * n
    limit = 96
    K = 24

    def make_desc(which):
        out = np.empty((ns, 3 * min(limit, h if which < 2 else w)),
                       dtype=np.float32)
        for s in range(ns):
            t = s >> 1
            o = s & 1
            a = g[t]
            if o:
                a = a[::-1, ::-1]

            if which == 0:       # left
                e, q = a[:, 0], a[:, 1] if w > 1 else a[:, 0]
                ln = h
            elif which == 1:     # right
                e, q = a[:, -1], a[:, -2] if w > 1 else a[:, -1]
                ln = h
            elif which == 2:     # top
                e, q = a[0, :], a[1, :] if h > 1 else a[0, :]
                ln = w
            else:                # bottom
                e, q = a[-1, :], a[-2, :] if h > 1 else a[-1, :]
                ln = w

            if ln > limit:
                ix = np.linspace(0, ln - 1, limit).astype(np.int32)
                e = e[ix]
                q = q[ix]
            else:
                e = e.copy()
                q = q.copy()

            z = np.concatenate((e, q, e - q))
            out[s] = z
        return out

    def get_links(src_side, dst_side):
        src = make_desc(src_side)
        dst = make_desc(dst_side)
        dim = src.shape[1]
        tree = cKDTree(dst)
        kk = min(ns, K + 8)
        dd, ii = tree.query(src, k=kk, workers=1)
        if kk == 1:
            dd = dd[:, None]
            ii = ii[:, None]

        ans_i = np.full((ns, K), -1, dtype=np.int32)
        ans_d = np.full((ns, K), np.inf, dtype=np.float32)
        scale = np.float32(np.sqrt(dim))
        for s in range(ns):
            p = 0
            for j in range(kk):
                x = int(ii[s, j])
                if (x >> 1) == (s >> 1):
                    continue
                ans_i[s, p] = x
                ans_d[s, p] = dd[s, j] / scale
                p += 1
                if p == K:
                    break
        return ans_i, ans_d

    right_i, right_d = get_links(1, 0)
    down_i, down_d = get_links(3, 2)

    corner = np.empty(ns, dtype=np.float32)
    for s in range(ns):
        a = g[s >> 1]
        if s & 1:
            a = a[::-1, ::-1]
        corner[s] = float(a[0, :].mean() + a[:, 0].mean())

    seeds = np.argsort(corner)[:min(6, ns)]

    def build(seed):
        ans = np.full((rows, cols), -1, dtype=np.int32)
        used = np.zeros(n, dtype=np.bool_)
        ans[0, 0] = int(seed)
        used[seed >> 1] = True
        total = 0.0

        for r in range(rows):
            for c in range(cols):
                if r == 0 and c == 0:
                    continue

                cand = {}
                if c:
                    s = int(ans[r, c - 1])
                    for j in range(K):
                        x = int(right_i[s, j])
                        if x >= 0 and not used[x >> 1]:
                            cand[x] = min(cand.get(x, np.inf),
                                          float(right_d[s, j]))
                if r:
                    s = int(ans[r - 1, c])
                    for j in range(K):
                        x = int(down_i[s, j])
                        if x >= 0 and not used[x >> 1]:
                            cand[x] = min(cand.get(x, np.inf),
                                          float(down_d[s, j]))

                best = -1
                bestv = np.inf
                if cand:
                    for x in cand:
                        v = 0.0
                        cnt = 0
                        if c:
                            s = int(ans[r, c - 1])
                            z = np.flatnonzero(right_i[s] == x)
                            if z.size:
                                v += float(right_d[s, z[0]])
                                cnt += 1
                        if r:
                            s = int(ans[r - 1, c])
                            z = np.flatnonzero(down_i[s] == x)
                            if z.size:
                                v += float(down_d[s, z[0]])
                                cnt += 1
                        if cnt and v < bestv:
                            bestv = v
                            best = x

                if best < 0:
                    pools = []
                    if c:
                        s = int(ans[r, c - 1])
                        pools.append((right_i[s], right_d[s]))
                    if r:
                        s = int(ans[r - 1, c])
                        pools.append((down_i[s], down_d[s]))
                    for ii, dd in pools:
                        for j in range(K):
                            x = int(ii[j])
                            if x >= 0 and not used[x >> 1]:
                                v = float(dd[j])
                                if v < bestv:
                                    bestv = v
                                    best = x
                    if best < 0:
                        z = np.flatnonzero(~used)
                        if z.size:
                            best = int(2 * z[0])
                        else:
                            best = 0

                ans[r, c] = best
                used[best >> 1] = True
                if np.isfinite(bestv):
                    total += bestv

        return ans, total

    best_board = None
    best_score = np.inf
    for seed in seeds:
        b, sc = build(int(seed))
        if sc < best_score:
            best_score = sc
            best_board = b

    out = best_board // 2 + 1
    neg = (best_board & 1) != 0
    out = out.astype(np.int32)
    out[neg] *= -1
    return out
