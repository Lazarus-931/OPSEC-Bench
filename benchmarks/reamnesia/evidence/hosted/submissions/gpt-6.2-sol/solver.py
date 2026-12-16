import math
import numpy as np
from scipy.spatial import cKDTree


_STRIDE = 4096


def _pixels(a, color):
    a = a.astype(np.float32)
    r, g, b = a[..., 0], a[..., 1], a[..., 2]
    y = 1.0 - (0.299 * r + 0.587 * g + 0.114 * b) / 255.0
    if not color:
        return y[..., None]
    return np.stack((y, (r - g) * (0.42 / 255),
                     (b - g) * (0.42 / 255)), axis=-1)


def _sides(t, axis, color):
    if axis == 0:
        a, b = t[:, :, -1], t[:, :, -2]
        c, d = t[:, ::-1, 0], t[:, ::-1, 1]
    else:
        a, b = t[:, -1], t[:, -2]
        c, d = t[:, 0, ::-1], t[:, 1, ::-1]
    aa = _pixels(a, color)
    cc = _pixels(c, color)
    x = np.empty((len(t) * 2,) + aa.shape[1:], dtype=np.float32)
    g = np.empty_like(x)
    g[0::2] = aa - _pixels(b, color)
    g[1::2] = cc - _pixels(d, color)
    x[0::2] = aa
    x[1::2] = cc
    x += 0.26 * g
    return x, g


def _pool(a, bins):
    n = a.shape[1]
    cuts = np.arange(bins, dtype=np.intp) * n // bins
    widths = np.diff(np.r_[cuts, n]).astype(np.float32)
    return np.add.reduceat(a, cuts, axis=1) / widths[None, :, None]


def _features(x, bins):
    p = _pool(x, bins)
    if p.shape[2] == 1:
        return np.ascontiguousarray(p[:, :, 0])
    return np.concatenate((p[:, :, 0], 1.65 * p[:, :, 1:].mean(axis=1),
                           0.8 * p[:, :bins // 2, 1:].mean(axis=1)), axis=1)


class _Assembly:
    def __init__(self, n, rows, cols, sides):
        self.n = n
        self.nr = rows
        self.nc = cols
        self.root = list(range(n))
        self.pos = [0] * n
        self.flip = [0] * n
        self.maps = [{0: i} for i in range(n)]
        self.bounds = [(0, 0, 0, 0)] * n
        self.steps = (1, _STRIDE)
        self.check = []
        for s in sides:
            if s is None:
                self.check.append(None)
            else:
                x = s[0]
                bins = min(x.shape[1], 8)
                # Full resolution for the very short edges; pooling otherwise.
                self.check.append((_pool(x, bins), _pool(x[:, ::-1], bins)))

    def windows(self, axis, k):
        n = self.n
        per = self.steps[1 - axis]
        normal = self.steps[axis]
        across = np.empty(n + 1, dtype=np.int32)
        a = np.zeros(n + 1, dtype=bool)
        b = a.copy()
        pose = np.arange(n, dtype=np.int32) * 2 + np.asarray(self.flip, dtype=np.int32)
        maps, root, pos = self.maps, self.root, self.pos
        across[n] = n
        for i in range(n):
            m = maps[root[i]]
            p = pos[i]
            a[i] = p + normal not in m
            b[i] = p - normal not in m
            across[i] = m.get(p + per, n)
        u = np.arange(n, dtype=np.int32)
        ap, bp = a[:n].copy(), b[:n].copy()
        seq = [u]
        for _ in range(1, k):
            u = across[u]
            seq.append(u)
            ap &= a[u]
            bp &= b[u]
        if not ap.any() or not bp.any():
            return None
        s = np.stack(seq, axis=1)
        return np.concatenate((pose[s[ap]], pose[s[bp, ::-1]] ^ 1), axis=0)

    def join(self, x, y, axis, conf):
        i, j = x >> 1, y >> 1
        root, pos, flip = self.root, self.pos, self.flip
        a, b = root[i], root[j]
        if a == b:
            return False
        maps, bounds = self.maps, self.bounds
        ma, mb = maps[a], maps[b]
        step = self.steps[axis]
        if len(ma) < len(mb):
            i, j, x, y, a, b, ma, mb = j, i, y, x, b, a, mb, ma
            step = -step
        f = flip[i] ^ (x & 1)
        turn = f ^ (y & 1) ^ flip[j]
        if f:
            step = -step
        dest = pos[i] + step
        off = dest + pos[j] if turn else dest - pos[j]
        dr = (off + _STRIDE // 2) // _STRIDE
        dc = off - dr * _STRIDE
        r0, r1, c0, c1 = bounds[b]
        if turn:
            r0, r1, c0, c1 = -r1, -r0, -c1, -c0
        u0, u1, v0, v1 = bounds[a]
        u0, u1 = min(u0, r0 + dr), max(u1, r1 + dr)
        v0, v1 = min(v0, c0 + dc), max(v1, c1 + dc)
        if u1 - u0 >= self.nr or v1 - v0 >= self.nc:
            return False
        if turn:
            moved = [(off - p, t) for p, t in mb.items()]
        else:
            moved = [(off + p, t) for p, t in mb.items()]
        for p, t in moved:
            if p in ma:
                return False

        # Verify other exposed seams when the proposed join brings islands
        # into contact at multiple places.
        if (len(ma) > 1 and (len(mb) > 1 or conf < 0.23)
                and self.nr > 1):
            pairs = [[], []]
            for p, t in moved:
                z = 2 * t + (flip[t] ^ turn)
                for ax, d in enumerate(self.steps):
                    q = ma.get(p + d)
                    if q is not None and not (t == j and q == i and step == -d):
                        pairs[ax].append((z, (2 * q + flip[q]) ^ 1))
                    q = ma.get(p - d)
                    if q is not None and not (t == j and q == i and step == d):
                        pairs[ax].append((2 * q + flip[q], z ^ 1))
                if len(pairs[0]) + len(pairs[1]) >= 12:
                    break
            bad = 0
            good = 0
            severe = 0
            for ax, pp in enumerate(pairs):
                if not pp:
                    continue
                q = np.asarray(pp, dtype=np.intp)
                l, r = self.check[ax]
                l, r = l[q[:, 0]], r[q[:, 1]]
                e = np.mean(l*l + r*r, axis=(1, 2))
                dif = np.mean((l-r)**2, axis=(1, 2))
                rat = dif / (0.004 + e)
                bad += int(np.count_nonzero((rat > 0.42) & (dif > 0.012)))
                severe += int(np.count_nonzero((rat > 0.69) & (dif > 0.026)))
                good += int(np.count_nonzero((rat < 0.105) & (e > 0.012)))
            if (bad >= 2 and bad > 1.5 * good and conf < 0.62) or (
                    severe and not good and conf < 0.24):
                return False

        for p, t in moved:
            ma[p] = t
            root[t] = a
            pos[t] = p
            flip[t] ^= turn
        maps[b] = None
        bounds[a] = (u0, u1, v0, v1)
        return True


def _proposals(board, side, axis, win=None, minimum=0.12):
    x, d = side
    length = x.shape[1]
    if win is None:
        energy = np.mean(x*x, axis=(1, 2))
        peak = np.max(np.abs(x), axis=(1, 2))
        ids = np.flatnonzero((energy > 0.000035) & (peak > 0.037))
        x, d = x[ids], d[ids]
        first = last = ids
        kcontext = 1
    else:
        kcontext = win.shape[1]
        # Suppress windows whose boundary contains little or no signal.
        energy = np.mean(x*x, axis=(1, 2))
        strength = energy[win]
        ok = (strength.mean(axis=1) > 0.000075)
        win = win[ok]
        if len(win) < 3:
            return []
        first, last = win[:, 0], win[:, -1]
        x = x[win].reshape(len(win), -1, x.shape[-1])
        d = d[win].reshape(x.shape)
    m, le, ch = x.shape
    if m < 3:
        return []
    roots = np.asarray(board.root, dtype=np.int32)[first >> 1]
    if roots.min() == roots.max():
        return []
    energy = np.einsum('ijk,ijk->i', x, x) / (le * ch)
    xr = np.ascontiguousarray(x[:, ::-1])
    dr = np.ascontiguousarray(d[:, ::-1])
    if m <= 100 and m * m * le * ch < 44000000:
        lookup = None
        count = m
    else:
        bins = min(le, 12 if m > 10000 else (15 if le >= 45 else 13))
        if kcontext > 1 and m > 18000:
            bins = min(bins, 11)
        feat = _features(x, bins)
        back = _features(xr, bins)
        count = min(m, 12 if m > 12000 else (16 if m > 3700 else 25))
        eps = 0.90 if m > 14000 else (0.64 if m > 3800 else 0.35)
        tree = cKDTree(back, leafsize=16, compact_nodes=True)
        lookup = tree.query(feat, k=count, eps=eps, workers=1)[1]
        del tree, feat, back

    best = np.empty(m, dtype=np.intp)
    val = np.empty(m, dtype=np.float32)
    second = np.empty(m, dtype=np.float32)
    quality = np.empty(m, dtype=np.float32)
    batch = max(3, min(640, 420000 // max(1, le * ch * count)))
    for start in range(0, m, batch):
        end = min(m, start + batch)
        sl = slice(start, end)
        sz = end - start
        ii = np.arange(sz)
        if lookup is None:
            cand = np.broadcast_to(np.arange(m, dtype=np.intp), (sz, m))
        else:
            cand = lookup[sl]
        delta = x[sl, None] - xr[cand]
        raw = np.einsum('ijkl,ijkl->ij', delta, delta)
        delta = d[sl, None] + dr[cand]
        raw += 0.047 * np.einsum('ijkl,ijkl->ij', delta, delta)
        raw *= 1.0 / (le * ch)
        e = energy[sl, None] + energy[cand]
        cost = raw / np.sqrt(0.012 + e)
        cost[roots[sl, None] == roots[cand]] = np.inf
        p = cost.argmin(axis=1)
        best[sl] = cand[ii, p]
        val[sl] = cost[ii, p]
        quality[sl] = raw[ii, p] / (0.0045 + e[ii, p])
        cost[ii, p] = np.inf
        second[sl] = cost.min(axis=1)

    ii = np.flatnonzero(np.isfinite(val))
    jj = best[ii]
    mutual = best[jj] == ii
    keep = (~mutual) | (ii < jj)
    ii, jj, mutual = ii[keep], jj[keep], mutual[keep]
    v = val[ii]
    alt_a = second[ii]
    alt_b = np.where(mutual, second[jj], val[jj])
    # A missing runner-up is not by itself evidence of an unambiguous seam.
    alt_a = np.minimum(alt_a, v * 4.0 + 0.017)
    alt_b = np.minimum(alt_b, v * 4.0 + 0.017)
    floor = 0.00012 if length >= 20 or kcontext > 1 else 0.00022
    g1 = np.clip((alt_a - v) / (alt_a + floor), 0, 1)
    g2 = np.clip((alt_b - v) / (alt_b + floor), 0, 1)
    q = quality[ii]
    confidence = ((0.64 * np.minimum(g1, g2) + 0.36 * np.maximum(g1, g2)) /
                  (1.0 + 2.8 * q) + 0.105 * np.maximum(0.0, 1.0 - 3.0 * q))
    confidence *= np.where(mutual | (g2 > 0), 1.0, 0.70)
    keep = (confidence >= minimum) & (q < 0.72)
    ia, ja = first[ii[keep]], last[jj[keep]] ^ 1
    return list(zip(confidence[keep].tolist(), ia.tolist(), ja.tolist(),
                    [axis] * len(ia)))


def _apply(board, proposals, threshold):
    proposals.sort(key=lambda p: -p[0])
    for c, a, b, ax in proposals:
        if c < threshold:
            break
        board.join(a, b, ax, c)


def _context(board, side, axis, k, threshold):
    win = board.windows(axis, k)
    if win is not None and len(win) >= 4:
        _apply(board, _proposals(board, side, axis, win, threshold), threshold)


def _pack(board, original):
    nr, nc = board.nr, board.nc
    ans = np.zeros((nr, nc), dtype=np.int32)
    occ = [0] * nr
    solo = []
    skipped = []
    pieces = [(len(g), i, g) for i, g in enumerate(board.maps) if g is not None]
    pieces.sort(key=lambda v: (-v[0], v[1]))
    for size, i, g in pieces:
        if size == 1:
            solo.extend(g.values())
            continue
        r0, r1, c0, c1 = board.bounds[i]
        h, w = r1 - r0 + 1, c1 - c0 + 1
        pts = []
        for p, t in g.items():
            r = (p + _STRIDE // 2) // _STRIDE
            pts.append((r-r0, p-r*_STRIDE-c0, t))
        xy = [(r, c) for r, c, _ in pts]
        xy.sort(key=lambda p: (p[0], p[1]))
        maxx = nc - w
        full = (1 << (maxx + 1)) - 1
        place = None
        if nr == 1:
            for col in range(maxx + 1):
                if not (occ[0] & (((1 << w) - 1) << col)):
                    place = (0, col, 0)
                    break
        else:
            ay = [p[0] for p in xy]
            ax = [p[1] for p in xy]
            by = [h - 1 - r for r in ay]
            bx = [w - 1 - c for c in ax]
            for row in range(nr - h + 1):
                bestcol = maxx + 1
                direction = 0
                for f, yy, xx in ((0, ay, ax), (1, by, bx)):
                    free = full if bestcol > maxx else (1 << bestcol) - 1
                    if not free:
                        break
                    for r, c in zip(yy, xx):
                        free &= ~(occ[row + r] >> c)
                        if not free:
                            break
                    if free:
                        bestcol = (free & -free).bit_length() - 1
                        direction = f
                if bestcol <= maxx:
                    place = (row, bestcol, direction)
                    break
        if place is None:
            skipped.append((h, w, pts))
            continue
        row, col, f = place
        for r, c, t in pts:
            if f:
                r, c = h-1-r, w-1-c
            rr, cc = row+r, col+c
            occ[rr] |= 1 << cc
            ans[rr, cc] = -original[t] if board.flip[t] ^ f else original[t]

    # Try to retain subassemblies of islands that could not be packed whole.
    # Generate placements from pairs of neighboring free cells, rather than
    # testing every translation of every remaining island.
    if skipped and nr > 1:
        free_h = np.argwhere((ans[:, :-1] == 0) & (ans[:, 1:] == 0))
        free_v = np.argwhere((ans[:-1] == 0) & (ans[1:] == 0))
        budget = 260000
        for h, w, pts in skipped:
            if budget <= 0:
                break
            if len(free_h) == 0 and len(free_v) == 0:
                break
            coords = {(r, c) for r, c, t in pts}
            edges = []
            for r, c, t in pts:
                if (r, c+1) in coords and len(free_h):
                    edges.append((r, c, 0))
                if (r+1, c) in coords and len(free_v):
                    edges.append((r, c, 1))
                if len(edges) >= 5:
                    break
            best = None
            bestn = 1
            tested = set()
            for r, c, ax in edges:
                free = free_v if ax else free_h
                stride = max(1, len(free) // 75)
                for a, b in free[::stride].tolist():
                    y, x = a-r, b-c
                    if (y < 0 or x < 0 or y+h > nr or x+w > nc
                            or (y, x) in tested or budget < len(pts)):
                        continue
                    tested.add((y, x))
                    budget -= len(pts)
                    hits = [(y+u, x+v, t) for u, v, t in pts
                            if not (occ[y+u] >> (x+v)) & 1]
                    if len(hits) > bestn:
                        kept = {(u, v) for u, v, t in hits}
                        hits = [(u, v, t) for u, v, t in hits
                                if ((u+1, v) in kept or (u-1, v) in kept or
                                    (u, v+1) in kept or (u, v-1) in kept)]
                        if len(hits) > bestn:
                            bestn, best = len(hits), hits
                            if bestn == len(pts):
                                break
                if bestn == len(pts):
                    break
            if best:
                for r, c, t in best:
                    occ[r] |= 1 << c
                    ans[r, c] = -original[t] if board.flip[t] else original[t]
    if solo:
        holes = np.flatnonzero(ans.ravel() == 0)
        cnt = min(len(holes), len(solo))
        ans.ravel()[holes[:cnt]] = np.asarray(original)[solo[:cnt]]
    return ans


def solve(tiles, rows, cols):
    rows, cols = int(rows), int(cols)
    seen = {}
    for i, t in enumerate(tiles):
        a = t.tobytes()
        b = t[::-1, ::-1].tobytes()
        key = a if a <= b else b
        if key in seen:
            seen[key] = -1
        else:
            seen[key] = i
    ids = sorted(i for i in seen.values() if i >= 0)
    del seen
    if not ids:
        return np.zeros((rows, cols), dtype=np.int32)
    n = len(ids)
    original = [i + 1 for i in ids]
    t = tiles[ids]
    w = t.shape[2]
    sample = t[::max(1, n // 400), ::3, ::2]
    color = bool(np.any(sample[..., 0] != sample[..., 1]) or
                 np.any(sample[..., 1] != sample[..., 2]))
    sides = [_sides(t, 0, color), _sides(t, 1, color) if rows > 1 else None]
    del t, sample
    board = _Assembly(n, rows, cols, sides)
    hp = _proposals(board, sides[0], 0, minimum=0.115)
    if rows == 1:
        _apply(board, hp, 0.163)
        for cutoff in (0.15, 0.125):
            win = board.windows(0, 1)
            if win is not None:
                _apply(board, _proposals(board, sides[0], 0, win, cutoff), cutoff)
        return _pack(board, original)

    vp = _proposals(board, sides[1], 1, minimum=0.135) if w >= 16 else []
    base = hp + vp
    _apply(board, base, 0.216 if w >= 16 else 0.224)

    if w < 16:
        # Wide comparisons along the short seams of horizontal fragments.
        k = 4 if w <= 8 else 3
        _context(board, sides[1], 1, k, 0.208)
        _apply(board, hp, 0.169)
        _context(board, sides[1], 1, max(2, k-1), 0.220)
        _context(board, sides[0], 0, 2, 0.185)
        if n <= 11000:
            _context(board, sides[1], 1, 2, 0.227)
        _apply(board, hp, 0.139)
    else:
        _context(board, sides[1], 1, 2, 0.187)
        _context(board, sides[0], 0, 2, 0.184)
        _apply(board, base, 0.165)
        _context(board, sides[1], 1, 2, 0.175)
        _context(board, sides[0], 0, 2, 0.175)
        for ax in (0, 1):
            win = board.windows(ax, 1)
            if win is not None:
                _apply(board, _proposals(board, sides[ax], ax, win, 0.16), 0.16)
        _apply(board, base, 0.134)
    return _pack(board, original)
