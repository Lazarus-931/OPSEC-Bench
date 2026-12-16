import numpy as np

def candidates(x, n, k, power):
    m,h = x.shape
    active = np.flatnonzero(power>.000001)
    size = len(active)
    if size<k+4:
        active = np.arange(m)
        size = m
    step = min(512,500000//h)
    width = min(size,5000 if m<=6000 else 1900 if m<=18000 else 1200)
    near = np.zeros((m,k),np.int32)
    query = x
    source = x[:,::-1].copy()
    norm = power
    order = active[np.argsort(power[active])]
    for start in range(0,size,step):
        i = order[start:start+step]
        s = max(0,min(size-width,start-(width-step)//2))
        j = order[s:s+width]
        d = query[i] @ source[j].T
        d *= -2
        d += norm[j]
        d += norm[i,None]
        if m<8000: d /= (norm[i,None]+norm[j]+.02)**.5
        idx = np.arange(len(i))
        d[i[:,None]%n==j[None,:]%n] = np.inf
        for p in range(k):
            z = d.argmin(1)
            near[i,p] = j[z]
            d[idx,z] = np.inf
    return near

def matches(a, axis):
    n,h,w,_ = a.shape
    b = np.concatenate((a[:,:,:3],a[:,::-1,::-1][:,:,:3]))
    f = (255-b).astype(np.float32)/255
    gray = f.mean(3)
    x = gray[:,:,0]*.86+gray[:,:,1]*.10+gray[:,:,2]*.04
    if n<1000:
        r = min(w,16)
        context = np.concatenate((a[:,:,:r],a[:,::-1,::-1][:,:,:r]))
        context = (255-context).mean((2,3),dtype=np.float32)/255
        x = .94*x+.06*context
    m = len(x)
    power = (x*x).sum(1)
    k = min(m-2, 50 if n<600 else 20 if n<4000 else 9)
    near = candidates(x,n,k,power)
    costs = np.full((m,k),10,np.float32)
    color = n < 4000 or np.mean(np.abs(f[:,:,:,0]-gray))>.006
    vals = f if color else gray[...,None]
    edge = vals[:,:,0].copy()
    grad = (edge-vals[:,:,1]).copy()
    ink = (np.sqrt(edge+.0025)-.05).mean((1,2))
    active = np.flatnonzero(power>.000001)
    step = max(1,200000//(k*h))
    for start in range(0,len(active),step):
        t = active[start:start+step]
        j = near[t]
        diff = edge[t,None]-edge[j,::-1]
        l = grad[t,None]
        r = grad[j,::-1]
        err = np.abs(diff)+.55*(np.abs(diff+l)+np.abs(diff-r))
        c = np.sqrt(err+.0025).mean((2,3))-.05
        if n<1000:
            c += .08*np.abs(context[t,None]-context[j,::-1]).mean(2)
        costs[t] = (c+.00012)/(.06+ink[t,None]+ink[j])**.65
    top = np.argpartition(costs,4,axis=1)[:,:4]
    top = top[np.arange(m)[:,None],np.argsort(np.take_along_axis(costs,top,1))]
    v = np.take_along_axis(costs,top,1)
    p = np.take_along_axis(near,top,1)
    ii = np.arange(m)[:,None]
    baseline = v[:,1,None]
    conf = 1-v/baseline
    rev = np.where(p[p,0]==ii,1-v/v[p,1],1-v/v[p,0])
    score = conf+rev
    score += .04*np.log1p(np.minimum(power[:,None],power[p]))
    score += .07*(p[p,0]==ii)
    score += .2*(1-v/v[:,3,None])
    sel = ((v[:,0,None]<v[:,3,None]) | (v[p,0]<v[p,3]))&(score>-.30)&(power[:,None]>.000001)&(power[p]>.000001)
    u,z = np.where(sel)
    j = p[u,z]
    left = np.where(j<n,-j-1,j-n+1)
    right = np.where(u<n,u+1,n-u-1)
    return list(zip(score[u,z].tolist(),left.tolist(),right.tolist(),[axis]*len(u)))

def solve(tiles,rows,cols):
    n = len(tiles)
    links = matches(tiles,1)
    if rows>1:
        links += matches(tiles.transpose(0,2,1,3),1j)
    links.sort(key=lambda edge: edge[0],reverse=True)
    seen = set()
    edges = []
    for score,i,j,step in links:
        key = (i,j,step) if abs(i)<abs(j) else (-j,-i,step)
        if key not in seen and abs(i)!=abs(j):
            seen.add(key)
            edges.append((score,i,j,step))
    groups = [{complex(0):i} for i in range(n+1)]
    owner = list(range(n+1))
    pos = [0j]*(n+1)
    bounds = [(0,0,0,0)]*(n+1)
    budget = 2400000
    for threshold in ([.65,.28,.125,-1.] if rows>1 else [-1.]):
        votes = {}
        links = []
        for e in edges:
            score,i,j,step = e
            u,v = owner[abs(i)],owner[abs(j)]
            if u==v: continue
            if threshold==.65 or rows==1 or min(len(groups[u]),len(groups[v]))==1:
                if score>=threshold: links.append(e)
                continue
            if u>v:
                u,v = v,u
                i,j = -j,-i
            x,y = pos[abs(i)],pos[abs(j)]
            orient = 1 if groups[u][x]==i else -1
            flip = orient if groups[v][y]==j else -orient
            shift = x+step*orient-y*flip
            key = u,v,flip,shift
            if key in votes:
                votes[key][0] += max(.0,.16+.65*score)
            else:
                votes[key] = list(e)
        for e in votes.values():
            if e[0]>=threshold: links.append(tuple(e))
        links.sort(key=lambda edge: edge[0],reverse=True)
        for score,i,j,step in links:
            u,v = owner[abs(i)],owner[abs(j)]
            if u==v: continue
            if len(groups[u])<len(groups[v]):
                u,v = v,u
                i,j = -j,-i
            a,b = groups[u],groups[v]
            if rows>1 and score<.115 and len(b)>4 and len(a)+len(b)>80:
                continue
            x,y = pos[abs(i)],pos[abs(j)]
            orient = 1 if a[x]==i else -1
            flip = orient if b[y]==j else -orient
            shift = x+step*orient-y*flip
            l,r,t,d = bounds[u]
            L,R,T,D = bounds[v]
            if flip<0: L,R,T,D = -R,-L,-D,-T
            l,r,t,d = min(l,L+shift.real),max(r,R+shift.real),min(t,T+shift.imag),max(d,D+shift.imag)
            if r-l>=cols or d-t>=rows: continue
            if len(b)>100 and budget<0: continue
            for q in b:
                if shift+flip*q in a: break
                budget -= 1
            else:
                for q,k in b.items():
                    loc = shift+flip*q
                    a[loc] = k*flip
                    pos[abs(k)] = loc
                    owner[abs(k)] = u
                groups[v] = None
                bounds[u] = l,r,t,d
    board = np.zeros((rows,cols),np.int32)
    free = [(1<<cols)-1]*rows
    remains = []
    def place(g):
        if len(g)==1:
            remains.extend(g.values())
            return
        l,r = int(min(q.real for q in g)),int(max(q.real for q in g))
        t,d = int(min(q.imag for q in g)),int(max(q.imag for q in g))
        masks = [0]*(d-t+1)
        for q in g:
            masks[int(q.imag)-t] |= 1<<(int(q.real)-l)
        for y in range(rows-d+t):
            ok = (1<<(cols-r+l))-1
            for h,mask in enumerate(masks):
                if not ok: break
                while mask and ok:
                    ok &= free[y+h] >> ((mask&-mask).bit_length()-1)
                    mask &= mask-1
            if ok:
                x = (ok&-ok).bit_length()-1
                for q,k in g.items():
                    board[y+int(q.imag)-t,x+int(q.real)-l] = k
                for h,mask in enumerate(masks):
                    free[y+h] ^= mask<<x
                return
        if len(g)<=2:
            remains.extend(g.values())
            return
        a,b = {},{}
        for q,k in g.items():
            first = 2*q.real<=r+l if r-l>d-t else 2*q.imag<=d+t
            (a if first else b)[q] = k
        place(a)
        place(b)
    for g in sorted((g for g in groups[1:] if g),key=len,reverse=True):
        place(g)
    board[board==0] = remains
    return board
