import numpy as np
from scipy.spatial import cKDTree

def oriented(a, b):
    out = np.empty((2 * len(a),) + a.shape[1:], dtype=a.dtype)
    out[::2] = a
    out[1::2] = b[:, ::-1]
    return out

def candidates(edges, axis):
    outer, inner = edges
    a = oriented(outer[1], outer[0])
    b = oriented(inner[1], inner[0])
    n, length, _ = a.shape
    energy = np.mean(a*a, axis=(1,2))
    active = np.flatnonzero(energy > .000008)
    if len(active) < 2:
        return []
    x = a[active]
    y = b[active]
    pred = 1.24*x - .24*y
    gray = pred @ np.array([.28,.55,.17], dtype=np.float32)
    if length > 64:
        sample = np.arange(length, dtype=np.float32)
        centers = (np.arange(64,dtype=np.float32)+.5)*(length/64)-.5
        weights = np.maximum(0., 1-np.abs(sample[:,None]-centers)/(length/64))
        weights /= weights.sum(axis=0)
        coarse = gray @ weights
    else:
        coarse = gray
    chroma = np.stack((np.mean(pred[:,:,0]-pred[:,:,1],axis=1), np.mean(pred[:,:,2]-pred[:,:,1],axis=1)),axis=1)
    feat = np.column_stack((coarse / np.sqrt(coarse.shape[1]), chroma*.7))
    k = min(12 if len(active)>9000 else 16 if len(active)>4500 else 20, len(active))
    if len(active) <= 130:
        ix = np.broadcast_to(np.arange(len(active)), (len(active),len(active)))
    else:
        vals, vec = np.linalg.eigh(feat.T @ feat)
        dim = min(8 if len(active)>9000 else 10 if len(active)>3000 else 13, feat.shape[1])
        low = np.ascontiguousarray(feat @ vec[:, -dim:])
        unique, representatives, inverse = np.unique(low,axis=0,return_index=True,return_inverse=True)
        k = min(k, len(unique))
        if k < 2:
            return []
        tree = cKDTree(unique, leafsize=20)
        target = np.column_stack((coarse[representatives, ::-1] / np.sqrt(coarse.shape[1]), chroma[representatives]*.7))
        _, near = tree.query(target @ vec[:, -dim:], k=k, eps=1.6 if len(x)>9000 else .95 if len(x)>2500 else .35)
        ix = representatives[near[np.ravel(inverse)]]
    nbest = min(4, ix.shape[1])
    best = np.empty((len(active), nbest), dtype=np.int32)
    costs = np.empty((len(active), nbest), dtype=np.float32)
    block = max(1,min(128,1_000_000//(length*ix.shape[1])))
    for s in range(0,len(active),block):
        t = min(s+block,len(active))
        js = ix[s:t]
        aa = x[s:t,None]
        bb = x[js,::-1]
        d = aa - bb
        e = pred[s:t,None] - pred[js,::-1]
        err = np.mean(.55*e*e + .45*d*d, axis=(2,3))
        power = energy[active[s:t,None]] + energy[active[js]]
        err = err / (power + .00004)**.72
        err[(active[s:t,None]//2) == (active[js]//2)] = np.inf
        idx = np.argsort(err,axis=1,kind='stable')[:,:nbest]
        best[s:t] = np.take_along_axis(js,idx,axis=1)
        costs[s:t] = np.take_along_axis(err,idx,axis=1)
    result = []
    for rank in range(min(nbest,2)):
        if nbest < 2:
            break
        j = best[:,rank]
        reverse = best[j,:2] == np.arange(len(active))[:,None]
        rrank = 1 - reverse[:,0].astype(np.int32)
        c = costs[:,rank]
        valid = (np.arange(len(active)) < j) & np.isfinite(c) & reverse.any(axis=1)
        i = np.flatnonzero(valid)
        v = j[i]
        c = c[i]
        ra = rrank[i]
        alt1 = costs[i,1-rank]
        alt2 = costs[v,1-ra]
        ratio = np.sqrt(np.minimum(1.,(c+.000025)/(alt1+.000025))*np.minimum(1.,(c+.000025)/(alt2+.000025)))
        strength = np.minimum(1., (np.minimum(energy[active[i]],energy[active[v]])/.0003)**.19)
        quality = (.74*ratio + .26*(c/(c+.023))) / np.maximum(.4,strength)
        quality += .22*((rank+ra)>0)
        result.extend(zip(quality.tolist(), c.tolist(), active[i].tolist(), (active[v]^1).tolist(), [axis]*len(i)))
    return result

def supported_joins(joins):
    links = [{}, {}, {}, {}]
    for score, _, u, v, axis in joins:
        if score > 1.02:
            continue
        d = 2*axis
        for direction, src, dst in ((d,u,v),(d,v^1,u^1),(d+1,v,u),(d+1,u^1,v^1)):
            links[direction].setdefault(src,{})[dst] = score
    adjusted = []
    for score,cost,u,v,axis in joins:
        bonus = 0.
        if score < 1.15:
            cross = 2*(1-axis)
            straight = links[2*axis]
            for d in (cross,cross+1):
                sideways = links[d]
                end = sideways.get(v,{})
                support = 0.
                for a, sa in sideways.get(u,{}).items():
                    if a//2 in (u//2,v//2):
                        continue
                    for b, sb in straight.get(a,{}).items():
                        if b//2 in (u//2,v//2,a//2) or b not in end:
                            continue
                        support = max(support,.31-.11*(sa+sb+end[b]))
                bonus += support
        adjusted.append((score-bonus,cost,u,v,axis))
    return adjusted

def solve(tiles, rows, cols):
    n, h, w, _ = tiles.shape
    pix = (255-tiles).astype(np.float32) * np.float32(1/255)
    joins = candidates(((pix[:,:,0], pix[:,:,-1]), (pix[:,:,1], pix[:,:,-2])), 1)
    if rows > 1:
        extra = candidates(((pix[:,0],pix[:,-1]),(pix[:,1],pix[:,-2])),0)
        joins.extend(extra)
    del pix
    if rows > 1:
        joins = supported_joins(joins)
    joins.sort()
    owners = list(range(n))
    pos = [(0,0,0)]*n
    groups = {i:{(0,0):i} for i in range(n)}
    bounds = [(0,0,0,0)]*n
    for score, cost, u, v, dim in joins:
        if score > .97 or (score > .80 and cost > .095):
            continue
        i, j = u//2, v//2
        a, b = owners[i], owners[j]
        if a == b:
            continue
        if len(groups[a]) < len(groups[b]):
            a,b,i,j,u,v = b,a,j,i,v^1,u^1
        yi,xi,ri = pos[i]
        yj,xj,rj = pos[j]
        sign = 1-2*(ri^(u&1))
        flip = ri ^ (u&1) ^ rj ^ (v&1)
        mul = 1-2*flip
        ty = yi + (sign if dim == 0 else 0) - mul*yj
        tx = xi + (sign if dim == 1 else 0) - mul*xj
        ya, yb, xa, xb = bounds[a]
        yl, yh, xl, xh = bounds[b]
        if flip:
            yl,yh,xl,xh = -yh,-yl,-xh,-xl
        merged = min(ya,yl+ty),max(yb,yh+ty),min(xa,xl+tx),max(xb,xh+tx)
        if merged[1]-merged[0] >= rows or merged[3]-merged[2] >= cols:
            continue
        ga, gb = groups[a],groups[b]
        move = [(mul*y+ty,mul*x+tx,k) for (y,x),k in gb.items()]
        if any((y,x) in ga for y,x,k in move):
            continue
        for y,x,k in move:
            ga[y,x] = k
            owners[k] = a
            pos[k] = y,x,pos[k][2]^flip
        bounds[a] = merged
        del groups[b]
    result = np.zeros((rows,cols),dtype=int)
    for a, group in sorted(groups.items(),key=lambda pair:-len(pair[1])):
        if len(group)==1:
            continue
        yl,yh,xl,xh=bounds[a]
        yy = np.fromiter((y-yl for y,x in group),dtype=np.int32,count=len(group))
        xx = np.fromiter((x-xl for y,x in group),dtype=np.int32,count=len(group))
        ids = np.fromiter(((k+1)*(1-2*pos[k][2]) for k in group.values()),dtype=np.int32,count=len(group))
        sy,sx = rows-yh+yl,cols-xh+xl
        for flipped in (False,True):
            if flipped:
                yy,xx,ids = yh-yl-yy,xh-xl-xx,-ids
            allowed = np.ones((sy,sx),dtype=bool)
            for y,x in zip(yy,xx):
                allowed &= result[y:y+sy,x:x+sx] == 0
                if not allowed.any():
                    break
            available = np.flatnonzero(allowed)
            if len(available):
                index = available[0]
                oy,ox = divmod(int(index),sx)
                result[yy+oy,xx+ox] = ids
                break
    return result
