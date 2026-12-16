import numpy as np
from scipy.spatial import cKDTree

def solve(tiles, rows, cols):
    n,h,w,_=tiles.shape
    a=tiles.astype(np.float32)
    # Oriented boundary traces, with the same traversal on opposing sides.
    traces=[]
    for ori in range(2):
        t=a if ori==0 else a[:,::-1,::-1,:]
        traces.append((t[:,:,0,:],t[:,:,-1,:],t[:,0,:,:],t[:,-1,:,:]))
    # side order left, right, top, bottom
    side=[np.stack([x[s] for x in traces]) for s in range(4)]
    # scale to one-dimensional boundary samples
    candidates=[]
    for d,src_side,dst_side in ((0,1,0),(1,3,2)):
        x=side[src_side].reshape(2*n,-1,3)
        y=side[dst_side].reshape(2*n,-1,3)
        m=x.shape[1]
        bins=np.array_split(np.arange(m),min(6,m))
        def feat(z):
            return np.concatenate([z[:,b,:].mean(axis=1) for b in bins],axis=1)
        fx=feat(x); fy=feat(y)
        # Compress color curves for a quick candidate search.
        rng=np.random.default_rng(7123+d)
        proj=rng.normal(size=(fx.shape[1],8)).astype(np.float32)
        px=fx@proj; py=fy@proj
        tree=cKDTree(py)
        _,ix=tree.query(px,k=min(8,2*n),workers=1)
        ix=np.atleast_2d(ix)
        if ix.shape[0]!=2*n: ix=ix.T
        src=np.repeat(np.arange(2*n),ix.shape[1]); dst=ix.ravel()
        ok=src%n!=dst%n
        src=src[ok]; dst=dst[ok]
        delta=x[src]-y[dst]
        cost=np.mean(delta*delta,axis=(1,2))
        # Favor edges with variation, since white-only joins carry little information.
        texture=(np.var(x[src],axis=(1,2))+np.var(y[dst],axis=(1,2)))/2
        rank=cost/(texture+100)
        for s,t,c,r,tex in zip(src,dst,cost,rank,texture):
            if c<3500 and tex>120:
                candidates.append((float(r),float(c),int(s%n),int(s//n),int(t%n),int(t//n),d))
    candidates.sort()
    parent=np.arange(n); siz=np.ones(n,dtype=np.int32)
    # Absolute orientation and coordinates relative to a component root.
    pos=np.zeros((n,2),dtype=np.int32); rot=np.zeros(n,dtype=np.int8)
    def find(i):
        if parent[i]==i:return i
        p=parent[i]; q=find(int(p))
        if p!=q:
            sign=1 if rot[p]==0 else -1
            pos[i]=pos[p]+sign*pos[i]
            rot[i]^=rot[p]
            parent[i]=q
        return q
    used=np.zeros((n,4),dtype=bool)
    for score,c,i,oi,j,oj,d in candidates:
        # Port index in the unrotated tile.
        pi= (1 if d==0 else 3) if oi==0 else (0 if d==0 else 2)
        pj= (0 if d==0 else 2) if oj==0 else (1 if d==0 else 3)
        if used[i,pi] or used[j,pj]:continue
        ri=find(i); rj=find(j)
        if ri==rj:continue
        # relation: orientation(j) xor orientation(i) = oi xor oj
        # root j coordinate in root i's frame
        ai=rot[i]^oi; aj=rot[j]^oj
        rel=oi^oj
        # target j = i + direction in the proposed frame, mapped to root i frame
        step=np.array((0,1) if d==0 else (1,0),dtype=np.int32)
        if ai:step=-step
        # j's local origin rotated into root i frame
        transform=rot[i]^rel^rot[j]
        offset=pos[i]+step-( -pos[j] if transform else pos[j])
        # attach rj to ri, unless size suggests reverse (reverse formula)
        if siz[ri]>=siz[rj]:
            parent[rj]=ri; pos[rj]=offset; rot[rj]=transform; siz[ri]+=siz[rj]
        else:
            parent[ri]=rj
            rot[ri]=transform
            pos[ri]=(-offset if transform==0 else offset)
            siz[rj]+=siz[ri]
        used[i,pi]=used[j,pj]=True
    for i in range(n):find(i)
    groups={}
    for i,r in enumerate(parent):groups.setdefault(int(r),[]).append(i)
    out=np.zeros((rows,cols),dtype=np.int32)
    occupied=np.zeros((rows,cols),dtype=bool)
    free=np.arange(rows*cols)
    for ids in sorted(groups.values(),key=len,reverse=True):
        if len(ids)==1:
            if len(free):
                cell=int(free[0]);free=free[1:]
                out.ravel()[cell]=ids[0]+1
                occupied.ravel()[cell]=True
            continue
        p=pos[ids].copy(); p-=p.min(axis=0)
        height,width=p.max(axis=0)+1
        if height>rows or width>cols:continue
        placed=False
        for turn in (0,1):
            pp=p if turn==0 else np.stack((height-1-p[:,0],width-1-p[:,1]),axis=1)
            for cell in free:
                r0=int(cell//cols);c0=int(cell%cols)
                if r0+height>rows or c0+width>cols:continue
                rr=pp[:,0]+r0;cc=pp[:,1]+c0
                if not occupied[rr,cc].any():
                    out[rr,cc]=np.where(rot[ids]^turn, -(np.array(ids)+1),np.array(ids)+1)
                    occupied[rr,cc]=True
                    free=free[~np.isin(free,rr*cols+cc)]
                    placed=True;break
            if placed:break
    remaining=np.flatnonzero(~occupied)
    leftovers=np.where(~np.isin(np.arange(n),np.abs(out.ravel())-1))[0]
    for flat,i in zip(remaining,leftovers):out.ravel()[flat]=i+1
    return out
