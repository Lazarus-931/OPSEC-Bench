import numpy as np
from scipy.spatial import cKDTree

def solve(tiles, rows, cols):
    n,h,w,_=tiles.shape
    def feature(edge,inner):
        length=edge.shape[1]
        ix=np.linspace(0,length-1,min(64 if n<1000 else 16 if n<10000 else 8,length)).astype(int)
        e=edge[:,ix].astype(np.float32)
        z=inner[:,ix].astype(np.float32)
        return (1.5*e-.5*z).reshape(n,-1)
    right=feature(tiles[:,:,-1],tiles[:,:,-2])
    left=feature(tiles[:,:,0],tiles[:,:,1])
    bottom=feature(tiles[:,-1,:],tiles[:,-2,:])
    top=feature(tiles[:,0,:],tiles[:,1,:])
    def reverse(a): return a.reshape(n,-1,3)[:,::-1,:].reshape(n,-1)
    candidates=[]
    for direction,(source,target,turned) in enumerate([(right,left,reverse(right)),(bottom,top,reverse(bottom))]):
        bank=np.concatenate((target,turned))
        bank, unique_idx=np.unique(bank,axis=0,return_index=True)
        if len(bank)<3: continue
        tree=cKDTree(bank,leafsize=24)
        dist,idx=tree.query(source,k=min(5,len(bank)),workers=1,eps=.35)
        idx=unique_idx[idx]
        dist=dist**2/source.shape[1]
        dist[idx%n==np.arange(n)[:,None]]=np.inf
        order=np.argsort(dist,axis=1)
        idx=np.take_along_axis(idx,order,axis=1)
        dist=np.take_along_axis(dist,order,axis=1)
        confidence=(dist[:,1]-dist[:,0])/(dist[:,1]+20)
        variation=np.std(source,axis=1)
        confidence+=.05*np.minimum(variation/30,1)
        for rank in range(2):
            good=np.isfinite(dist[:,rank]) & (variation>1)
            ii=np.flatnonzero(good)
            quality=confidence[ii] if rank==0 else -.1-dist[ii,rank]/10000
            candidates.extend(zip(quality.tolist(),ii.tolist(),(idx[ii,rank]%n).tolist(),(idx[ii,rank]//n).tolist(),[direction]*len(ii)))
    candidates.sort(reverse=True)
    parent=np.arange(n)
    x=np.zeros(n,dtype=np.int32); y=x.copy(); rot=np.zeros(n,dtype=np.int8)
    members={i:{(0,0):i} for i in range(n)}
    bounds=np.zeros((n,4),dtype=np.int32)
    def find(a):
        while parent[a]!=a:
            parent[a]=parent[parent[a]]; a=int(parent[a])
        return a
    for quality,i,j,r,d in candidates:
        a=find(i); b=find(j)
        if a==b: continue
        vx,vy=(1,0) if d==0 else (0,1)
        if len(members[a])<len(members[b]):
            a,b=b,a; i,j=j,i
            if r==0: vx=-vx; vy=-vy
        flip=int(rot[i])^int(rot[j])^r
        sign=-1 if flip else 1
        vi=-1 if rot[i] else 1
        dx=int(x[i])+vi*vx-sign*int(x[j]); dy=int(y[i])+vi*vy-sign*int(y[j])
        ax,ay,bx,by=map(int,bounds[a]); cx,cy,ex,ey=map(int,bounds[b])
        if flip: cx,cy,ex,ey=-ex,-ey,-cx,-cy
        nx=min(ax,cx+dx); ny=min(ay,cy+dy); mx=max(bx,ex+dx); my=max(by,ey+dy)
        if mx-nx>=cols or my-ny>=rows: continue
        ma=members[a]; mb=members[b]
        coords=[(sign*u+dx,sign*v+dy,k) for (u,v),k in mb.items()]
        if any((u,v) in ma for u,v,k in coords): continue
        for u,v,k in coords:
            ma[u,v]=k; x[k]=u; y[k]=v; rot[k]^=flip
        parent[b]=a; del members[b]; bounds[a]=(nx,ny,mx,my)
    board=np.zeros((rows,cols),dtype=np.int32)
    unplaced=[]
    for root,group in sorted(members.items(),key=lambda t:-len(t[1])):
        ax,ay,bx,by=map(int,bounds[root]); ww=bx-ax+1; hh=by-ay+1
        pts=list(group.items()); done=False
        if len(pts)>1:
            nr=rows-hh+1; nc=cols-ww+1
            total=nr*nc
            for attempt in range(min(total,256)):
                position=attempt if total<=256 else (attempt*104729)%total
                yy,xx=divmod(position,nc)
                if all(board[v-ay+yy,u-ax+xx]==0 for (u,v),k in pts):
                    for (u,v),k in pts: board[v-ay+yy,u-ax+xx]= (k+1)*(-1 if rot[k] else 1)
                    done=True; break
        if not done: unplaced.extend(k for _,k in pts)
    for pos,k in zip(np.argwhere(board==0),unplaced): board[tuple(pos)]=k+1
    return board
