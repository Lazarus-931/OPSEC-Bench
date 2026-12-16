import numpy as np
from scipy.spatial import cKDTree


def _edges(a, axis):
    if axis == 0:
        p, q = a[:, :, -1], a[:, :, 0]
        u, v = a[:, :, -2], a[:, :, 1]
    else:
        p, q = a[:, -1, :], a[:, 0, :]
        u, v = a[:, -2, :], a[:, 1, :]
    n, l, c = p.shape
    e = np.empty((2*n, l, c), np.float32)
    g = np.empty_like(e)
    e[::2], e[1::2] = p, q[:, ::-1]
    g[::2], g[1::2] = p-u, (q-v)[:, ::-1]
    return e, g


def _features(e):
    n, l, _ = e.shape
    lum = e.mean(axis=2)
    m = min(l, 16)
    ix = np.arange(m)*l//m
    z = np.add.reduceat(lum, ix, axis=1)
    z /= np.diff(np.r_[ix, l])
    rgb = e.mean(axis=1)
    return np.ascontiguousarray(np.column_stack(
        (z, (rgb[:, 0]-rgb[:, 1])*.65, (rgb[:, 2]-rgb[:, 1])*.65)),
        dtype=np.float64)


def _proposals(a, axis):
    e, g = _edges(a, axis)
    ink = np.mean(np.abs(e), axis=(1, 2))
    peak = np.max(np.abs(e), axis=(1, 2))
    ids = np.flatnonzero((peak > 14) & (ink > .32))
    n = len(e)
    if len(ids) < 2:
        return None
    f = _features(e)
    tree = cKDTree(_features(e[:, ::-1])[ids], leafsize=20)
    k = min(len(ids), 24 if n < 3000 else (12 if n < 18000 else 8))
    best = np.full(n, np.inf, np.float32)
    second = best.copy()
    sources, targets, errors = [], [], []
    l = e.shape[1]
    batch = min(768, max(24, 800000//(k*l)))
    for st in range(0, len(ids), batch):
        s = ids[st:st+batch]
        _, ind = tree.query(f[s], k=k, eps=.8 if n > 16000 else .35)
        t = ids[ind] ^ 1
        d = e[s, None] - e[t ^ 1, ::-1]
        grad = g[s, None] - g[t ^ 1, ::-1]
        err = np.mean(np.abs(d), axis=(2, 3))
        # The two inward derivatives have opposite signs on a smooth join.
        bend = np.mean(np.abs(g[s, None] + g[t ^ 1, ::-1]), axis=(2, 3))
        rough = np.mean(np.abs(grad), axis=(2, 3))
        err = (err + .19*bend) / (2.7 + .49*(ink[s, None]+ink[t ^ 1]) + .10*rough)
        err[(s[:, None]//2) == (t//2)] = np.inf
        ii = np.argsort(err, axis=1)[:, :min(3,k)]
        vv = np.take_along_axis(err, ii, 1)
        tt = np.take_along_axis(t, ii, 1)
        best[s] = vv[:, 0]
        if k > 1:
            second[s] = vv[:, 1]
        sources.append(np.repeat(s, ii.shape[1]))
        targets.append(tt.ravel())
        errors.append(vv.ravel())
    s = np.concatenate(sources)
    t = np.concatenate(targets)
    v = np.concatenate(errors)
    ok = np.isfinite(v) & (v < 1.15)
    s, t, v = s[ok], t[ok], v[ok]
    rev = t ^ 1
    alt = np.minimum(second[s], second[rev])
    margin = np.clip((alt-v)/(alt.clip(.035, 4)), -.8, .95)
    margin[~np.isfinite(margin)] = .45
    regret = np.maximum(0, v - np.minimum(best[s], best[rev]))
    texture = np.minimum(ink[s], ink[rev])
    score = v + .72*regret - .25*margin + .12/(1+texture*.25)
    score += .10*(v > best[rev]+.025)
    if axis == 1 and a.shape[2] <= 19:
        score += .14 + .35/a.shape[2]
    return s, t, score, np.full(len(s), axis, np.int8)


def solve(tiles, rows, cols):
    n = len(tiles)
    # Keep the original tile numbers, but defer entirely white pieces.
    active = np.flatnonzero(np.min(tiles.reshape(n, -1), axis=1) < 249)
    out = np.zeros((rows, cols), dtype=np.int32)
    if len(active) == 0:
        out.flat[:] = np.arange(1, n+1)
        return out
    a = np.subtract(255, tiles[active], dtype=np.float32)
    data = []
    if cols > 1:
        p = _proposals(a, 0)
        if p is not None:
            data.append(p)
    if rows > 1:
        p = _proposals(a, 1)
        if p is not None:
            data.append(p)
    del a
    m = len(active)
    owner = list(range(m))
    xx = [0]*m
    yy = [0]*m
    turns = [0]*m
    groups = [{(0, 0): i} for i in range(m)]
    bounds = [(0, 0, 0, 0)]*m
    if data:
        ss, tt, costs, axes = [np.concatenate(v) for v in zip(*data)]
        order = np.argsort(costs, kind='stable')
        for j in order:
            s, t = int(ss[j]), int(tt[j])
            i, k = s >> 1, t >> 1
            u, v = owner[i], owner[k]
            if u == v:
                continue
            # Very weak alternatives are more harmful than leaving clusters separate.
            cost = costs[j]
            if cost > .81:
                break
            dx = 1-int(axes[j])
            dy = 1-dx
            if len(groups[u]) < len(groups[v]):
                u, v = v, u
                i, k = k, i
                s, t = t, s
                dx, dy = -dx, -dy
            r = turns[i] ^ (s & 1)
            flip = r ^ turns[k] ^ (t & 1)
            sign = 1-2*flip
            f = 1-2*r
            tx = xx[i] + f*dx - sign*xx[k]
            ty = yy[i] + f*dy - sign*yy[k]
            x0, y0, x1, y1 = bounds[v]
            if flip:
                x0, y0, x1, y1 = -x1, -y1, -x0, -y0
            X0, Y0, X1, Y1 = bounds[u]
            box = (min(X0, x0+tx), min(Y0, y0+ty),
                   max(X1, x1+tx), max(Y1, y1+ty))
            if box[2]-box[0] >= cols or box[3]-box[1] >= rows:
                continue
            big, small = groups[u], groups[v]
            if cost > .48 and min(len(big), len(small)) > 3:
                continue
            moved = []
            for (x, y), z in small.items():
                pos = (sign*x+tx, sign*y+ty)
                if pos in big:
                    break
                moved.append((pos, z))
            else:
                for pos, z in moved:
                    big[pos] = z
                    xx[z], yy[z] = pos
                    turns[z] ^= flip
                    owner[z] = u
                bounds[u] = box
                groups[v] = None

    roots = sorted((i for i in range(m) if groups[i]),
                   key=lambda i: -len(groups[i]))
    deferred = []
    for root in roots:
        group = groups[root]
        if len(group) == 1:
            deferred.extend(group.values())
            continue
        x0, y0, x1, y1 = bounds[root]
        w, h = x1-x0+1, y1-y0+1
        z = np.fromiter(group.values(), dtype=np.int32, count=len(group))
        x = np.array([xx[i]-x0 for i in z], dtype=np.int32)
        y = np.array([yy[i]-y0 for i in z], dtype=np.int32)
        vals = (active[z]+1)*np.array([1-2*turns[i] for i in z])
        nx, ny = cols-w+1, rows-h+1
        total = nx*ny
        placed = False
        if root == roots[0]:
            out[y+(ny-1)//2, x+(nx-1)//2] = vals
            continue
        # Probe a dispersed set of legal translations, in small vector batches.
        budget = min(total, max(36, min(500, 10000//len(z))))
        step = max(1, total//budget)
        start = (root*104729) % total
        indices = (start+step*np.arange(budget)) % total
        indices = np.r_[0, nx-1, (ny-1)*nx, total-1, indices]
        best_count = len(z)
        fallback = None
        for flip in (False, True):
            px, py = (w-1-x, h-1-y) if flip else (x, y)
            for st in range(0, len(indices), 24):
                q = indices[st:st+24]
                X = px[None, :] + (q % nx)[:, None]
                Y = py[None, :] + (q // nx)[:, None]
                occupied = out[Y, X] != 0
                counts = occupied.sum(axis=1)
                j = int(counts.argmin())
                if counts[j] < best_count:
                    best_count = counts[j]
                    fallback = (X[j], Y[j], ~occupied[j], flip)
                if best_count == 0:
                    placed = True
                    break
            if placed:
                break
        if fallback is None:
            deferred.extend(z)
        else:
            X, Y, keep, flip = fallback
            out[Y[keep], X[keep]] = vals[keep]*(-1 if flip else 1)
            deferred.extend(z[~keep])
    used_active = np.zeros(n, dtype=bool)
    used_active[active] = True
    fill = np.concatenate((active[np.asarray(deferred, dtype=np.intp)]+1,
                           np.flatnonzero(~used_active)+1))
    out[out == 0] = fill
    return out
