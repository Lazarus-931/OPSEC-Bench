import numpy as np
from scipy.spatial import cKDTree


def solve(tiles, rows, cols):
    n,h,w,_ = tiles.shape
    active = np.flatnonzero(np.any(tiles != 255, axis=(1,2,3)))
    out = np.zeros((rows,cols),np.int32)
    if not len(active):
        return np.arange(1,n+1).reshape(rows,cols)
    # Collapse exactly interchangeable pieces for the matching stage.
    seen = {}
    ids = []
    for i in active:
        a = tiles[i]
        key = hash(a.tobytes())
        if key in seen:
            continue
        seen[key] = True
        seen[hash(a[::-1,::-1].tobytes())] = True
        ids.append(i)
    ids = np.asarray(ids)
    m = len(ids)
    edges = []

    def side(axis, end):
        t = tiles if axis == 0 else tiles.transpose(0,2,1,3)
        length = t.shape[1]
        ix = -1 if end else 0
        jx = -2 if end else 1
        a = t[ids,:,ix].astype(np.float32)
        b = t[ids,:,jx].astype(np.float32)
        # grey and chromatic evidence
        def conv(x):
            return (x[:,:,0]*.30+x[:,:,1]*.54+x[:,:,2]*.16)
        g = conv(a)
        d = np.clip(g-conv(b),-80,80)
        l = min(length,128)
        if length>l:
            cuts = np.arange(l)*length//l
            def shrink(x):
                return np.add.reduceat(x,cuts,axis=1)/np.diff(np.r_[cuts,length]).astype('f')
        else:
            def shrink(x): return x
        signal = np.maximum(255-g, np.max(a,axis=2)-np.min(a,axis=2))
        info = np.sum(np.minimum(signal,100),axis=1)/length
        return [shrink(g), shrink(d), shrink(a[:,:,0]-a[:,:,2]),info]

    for ax in range(2):
        if (cols if ax==0 else rows)==1: continue
        lo,hi = side(ax,False),side(ax,True)
        def stack(a,b):
            return [np.concatenate((x,y[:,::-1] if y.ndim==2 else y)) for x,y in zip(a,b)]
        src,dst = stack(hi,lo),stack(lo,hi)
        ns = 2*m
        l = src[0].shape[1]
        def desc(v):
            # pool into a low-dimensional search key
            k=min(16,l)
            cuts=np.arange(k)*l//k
            x=v[0]+.35*v[1]+.14*v[2]
            return np.ascontiguousarray(np.add.reduceat(x,cuts,axis=1)/np.diff(np.r_[cuts,l]))
        valid=np.flatnonzero(dst[3]>.015)
        if len(valid)<2: continue
        tree=cKDTree(desc(dst)[valid],leafsize=12)
        q=desc(src)
        revbest=np.full(ns,np.inf)
        revnext=np.full(ns,np.inf)
        best=np.full(ns,np.inf)
        second=best.copy()
        target=np.zeros(ns,int)
        query=np.flatnonzero(src[3]>.015)
        K=min(len(valid), 32 if m<6000 else 10)
        for start in range(0,len(query),256):
            ii=query[start:start+256]
            _,jj=tree.query(q[ii],k=K,eps=.35 if m>1000 else 0)
            jj=valid[jj]
            aa=src[0][ii,None,:]-dst[0][jj]
            dd=aa+.5*(src[1][ii,None,:]-dst[1][jj])
            cost=(np.abs(aa)*.52+np.abs(dd)*.48+.16*np.abs(src[2][ii,None,:]-dst[2][jj])).mean(axis=2)
            cost[ii[:,None]%m==jj%m]=1e8
            order=np.argsort(cost,axis=1)
            ar=np.arange(len(ii))
            target[ii]=jj[ar,order[:,0]]
            best[ii]=cost[ar,order[:,0]]
            second[ii]=cost[ar,order[:,1]]
        for i in query:
            j=target[i]
            mutual=target[(j+m)%ns]==(i+m)%ns and best[(j+m)%ns]<1e7
            if mutual and i%m>j%m: continue
            v=(best[i]+.65)/(second[i]+.65)
            score=v+.095*np.log1p(best[i]) + (.0 if mutual else .55)
            edges.append((score,int(i),int(j),ax))

    # Merge rigid components in confidence order. Coordinates are kept
    # in each component's local frame, with the smaller map moved.
    parent=list(range(m))
    maps=[{(0,0):i} for i in range(m)]
    pos=[(0,0)]*m
    rot=[0]*m
    box=[(0,0,0,0)]*m
    for score,i,j,ax in sorted(edges):
        a,b=i%m,j%m
        A,B=parent[a],parent[b]
        if A==B: continue
        f=rot[a]^(i>=m)
        flip=f^rot[b]^(j>=m)
        s=-1 if flip else 1
        step=-1 if f else 1
        x,y=pos[a]; u,v=pos[b]
        dx=x+(step if ax else 0)-s*u
        dy=y+(0 if ax else step)-s*v
        if len(maps[A])<len(maps[B]):
            A,B=B,A
            dx,dy=-s*dx,-s*dy
        l,r,t,d=box[B]
        if flip: l,r,t,d=-r,-l,-d,-t
        L,R,T,D=box[A]
        bb=(min(L,l+dx),max(R,r+dx),min(T,t+dy),max(D,d+dy))
        if bb[1]-bb[0]>=rows or bb[3]-bb[2]>=cols: continue
        ma,mb=maps[A],maps[B]
        if any((s*x+dx,s*y+dy) in ma for x,y in mb): continue
        for (x,y),k in mb.items():
            p=(s*x+dx,s*y+dy)
            ma[p]=k
            parent[k]=A
            pos[k]=p
            rot[k]^=flip
        maps[B]=None
        box[A]=bb

    # Pack groups largest first, permitting holes inside bounding boxes.
    groups=sorted((i for i in range(m) if maps[i]),key=lambda i:-len(maps[i]))
    used=np.zeros(n,bool)
    for i in groups:
        if len(maps[i])==1: break
        l,r,t,d=box[i]
        ks=np.fromiter(maps[i].values(),int)
        xy=np.array(list(maps[i]))
        x,y=xy[:,0]-l,xy[:,1]-t
        a,b=rows-r+l,cols-d+t
        avail=np.ones((a,b),bool)
        # Reject occupied offsets using a few representative points first.
        for k in np.linspace(0,len(x)-1,min(12,len(x)),dtype=int):
            avail &= out[x[k]:x[k]+a,y[k]:y[k]+b]==0
        cand=np.flatnonzero(avail)
        for c in cand[:2000]:
            u,v=divmod(int(c),b)
            if not np.any(out[u+x,v+y]):
                out[u+x,v+y]=(ids[ks]+1)*np.array([1-2*rot[k] for k in ks])
                used[ids[ks]]=True
                break
    out[out==0]=np.flatnonzero(~used)+1
    return out
