import numpy as np
from scipy.spatial import cKDTree

def solve(tiles, rows, cols):
    n,h,w,_=tiles.shape
    a=np.concatenate((tiles,tiles[:,::-1,::-1]),axis=0).astype(np.float32)
    edges=[]
    for side in range(4):
        if side==0: x=a[:,:,-1,:]
        elif side==1: x=a[:,:,0,:]
        elif side==2: x=a[:,-1,:,:]
        else: x=a[:,0,:,:]
        ix=np.linspace(0,x.shape[1]-1,min(16,x.shape[1])).astype(int)
        edges.append(x[:,ix,:].reshape(2*n,-1))
    candidates=[]
    for axis in range(2):
        e,f=edges[2*axis:2*axis+2]
        valid_e=np.flatnonzero(np.std(e,axis=1)>3)
        valid_f=np.flatnonzero(np.std(f,axis=1)>3)
        if not len(valid_f) or not len(valid_e): continue
        tree=cKDTree(f[valid_f])
        dist,inds=tree.query(e[valid_e],k=min(5,len(valid_f)),workers=1)
        for z,i in enumerate(valid_e):
            for d,j in zip(np.atleast_1d(dist[z]),np.atleast_1d(inds[z])):
                j=int(valid_f[j])
                if i%n==j%n: continue
                # Prefer distinctive joins over featureless white.
                texture=(np.std(e[i])+np.std(f[j]))/2
                score=float(d)/(1+texture**0.35)
                candidates.append((score,i,j,axis))
    candidates.sort()
    parent=list(range(n)); groups=[{(0,0):i+1} for i in range(n)]
    # per-tile location and orientation in its component
    loc=[(0,0,0) for _ in range(n)]
    def root(i):
        while parent[i]!=i:
            parent[i]=parent[parent[i]]; i=parent[i]
        return i
    for score,ii,jj,axis in candidates:
        i,j=ii%n,jj%n; ri,rj=root(i),root(j)
        if ri==rj: continue
        yi,xi,oi=loc[i]; yj,xj,oj=loc[j]
        # rotate component j to satisfy the oriented edge relation
        flip=oi^(ii//n)^oj^(jj//n)
        s=-1 if flip else 1
        dy,dx=((0,1) if axis==0 else (1,0))
        if oi^(ii//n): dy,dx=-dy,-dx
        ty,tx=yi+dy-s*yj,xi+dx-s*xj
        gi,gj=groups[ri],groups[rj]
        transformed=[(s*y+ty,s*x+tx, -v if flip else v) for (y,x),v in gj.items()]
        if any((y,x) in gi for y,x,v in transformed): continue
        ys=[p[0] for p in gi]+[p[0] for p in transformed]; xs=[p[1] for p in gi]+[p[1] for p in transformed]
        if max(ys)-min(ys)>=rows or max(xs)-min(xs)>=cols: continue
        for y,x,v in transformed:
            gi[y,x]=v; loc[abs(v)-1]=(y,x,int(v<0))
        parent[rj]=ri; groups[rj]={}
    out=np.zeros((rows,cols),dtype=int)
    # place largest groups first into unused space
    for g in sorted(groups,key=len,reverse=True):
        if not g: continue
        miny=min(y for y,x in g); minx=min(x for y,x in g)
        pts=[(y-miny,x-minx,v) for (y,x),v in g.items()]
        gh=max(y for y,x,v in pts)+1; gw=max(x for y,x,v in pts)+1
        placed=False
        for y0 in range(rows-gh+1):
            if placed: break
            for x0 in range(cols-gw+1):
                if all(out[y0+y,x0+x]==0 for y,x,v in pts):
                    for y,x,v in pts: out[y0+y,x0+x]=v
                    placed=True; break
    return out
