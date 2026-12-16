import numpy as np
from scipy.spatial import cKDTree
from scipy.signal import correlate2d, fftconvolve

def solve(tiles, rows, cols):
    n,h,w,_=tiles.shape
    gray=tiles.mean(axis=3,dtype=np.float32)
    left=gray[:,:,0]; right=gray[:,:,-1]
    top=gray[:,0,:]; bottom=gray[:,-1,:]
    def oriented(a,b):
        out=np.empty((2*n,a.shape[1]),np.float32)
        out[0::2]=a; out[1::2]=b[:,::-1]
        return out
    L=oriented(left,right); R=oriented(right,left)
    T=oriented(top,bottom); B=oriented(bottom,top)
    candidates=[]
    def matches(a,b,dx,dy):
        length=a.shape[1]
        dim=min(12 if n<5000 else 8,length)
        cuts=np.linspace(0,length,dim+1).astype(int)
        aa=np.stack([a[:,cuts[j]:cuts[j+1]].mean(1) for j in range(dim)],1)
        bb=np.stack([b[:,cuts[j]:cuts[j+1]].mean(1) for j in range(dim)],1)
        activea=np.flatnonzero(np.min(a,axis=1)<245)
        activeb=np.flatnonzero(np.min(b,axis=1)<245)
        if len(activea)==0 or len(activeb)<2:return
        tree=cKDTree(bb[activeb])
        _,inds=tree.query(aa[activea],k=min(5,len(activeb)),workers=1,eps=1.0)
        if inds.ndim==1:inds=inds[:,None]
        ids=activeb[inds]
        costs=np.empty(ids.shape,np.float32)
        for k in range(ids.shape[1]):
            dif=a[activea]-b[ids[:,k]]
            costs[:,k]=np.mean(dif*dif,axis=1)
            costs[activea//2==ids[:,k]//2,k]=1e10
        order=np.argsort(costs,axis=1)
        best=ids[np.arange(len(ids)),order[:,0]]
        c1=costs[np.arange(len(ids)),order[:,0]]
        c2=costs[np.arange(len(ids)),order[:,1]]
        confidence=(c2-c1)/(c2+30)
        for i,j,c,q in zip(activea,best,c1,confidence):
            if c<12000:
                candidates.append((float(q)/(1+float(c)/1800),int(i),int(j),dx,dy))
    matches(R,L,1,0)
    if rows>1: matches(B,T,0,1)
    candidates.sort(reverse=True)
    parent=np.arange(n)
    xpos=np.zeros(n,np.int32); ypos=np.zeros(n,np.int32); orient=np.zeros(n,np.int8)
    groups={i:{(0,0):i} for i in range(n)}
    bounds={i:(0,0,0,0) for i in range(n)}
    def root(i):
        while parent[i]!=i:
            parent[i]=parent[parent[i]];i=int(parent[i])
        return i
    for score,ai,bi,dx,dy in candidates:
        if score<0.015:break
        a=ai//2;b=bi//2;ra=root(a);rb=root(b)
        if ra==rb:continue
        if len(groups[ra])<len(groups[rb]):
            a,b=b,a;ai,bi=bi,ai;ra,rb=rb,ra;dx=-dx;dy=-dy
        flip=int(orient[a])^(ai&1)
        sign=-1 if flip else 1
        rot=flip^(bi&1)^int(orient[b])
        rs=-1 if rot else 1
        tx=int(xpos[a])+sign*dx-rs*int(xpos[b])
        ty=int(ypos[a])+sign*dy-rs*int(ypos[b])
        x0,y0,x1,y1=bounds[rb]
        nx0=min(rs*x0,rs*x1)+tx;nx1=max(rs*x0,rs*x1)+tx
        ny0=min(rs*y0,rs*y1)+ty;ny1=max(rs*y0,rs*y1)+ty
        ax0,ay0,ax1,ay1=bounds[ra]
        nb=(min(ax0,nx0),min(ay0,ny0),max(ax1,nx1),max(ay1,ny1))
        if nb[2]-nb[0]>=cols or nb[3]-nb[1]>=rows:continue
        ga=groups[ra];gb=groups[rb]
        moved=[(rs*x+tx,rs*y+ty,i) for (x,y),i in gb.items()]
        if any((x,y) in ga for x,y,i in moved):continue
        for x,y,i in moved:
            ga[x,y]=i;xpos[i]=x;ypos[i]=y;orient[i]^=rot
        parent[rb]=ra;del groups[rb];del bounds[rb];bounds[ra]=nb
    board=np.zeros((rows,cols),np.int32)
    occupied=[0]*rows
    remaining=[]
    for r,g in sorted(groups.items(),key=lambda kv:-len(kv[1])):
        if len(g)==1:
            remaining.extend(g.values());continue
        x0,y0,x1,y1=bounds[r];gh=y1-y0+1;gw=x1-x0+1
        points=[(x-x0,y-y0,i) for (x,y),i in g.items()]
        allowed=(1<<(cols-gw+1))-1
        location=None
        for yy in range(rows-gh+1):
            forbidden=0
            for x,y,i in points:
                forbidden|=occupied[yy+y]>>x
            free=allowed&~forbidden
            if free:
                xx=(free&-free).bit_length()-1
                location=(yy,xx);break
        if location is None:
            mask=np.zeros((gh,gw),np.float32)
            for x,y,i in points:mask[y,x]=1
            possible=np.rint(fftconvolve((board!=0).astype(np.float32),mask[::-1,::-1],mode='valid'))
            yy,xx=np.unravel_index(np.argmin(possible),possible.shape)
        else:yy,xx=location
        for x,y,i in points:
            by=yy+y;bx=xx+x
            if board[by,bx]==0:
                board[by,bx]=(i+1)*(-1 if orient[i] else 1)
                occupied[by]|=1<<int(bx)
            else:remaining.append(i)
    slots=np.argwhere(board==0)
    for (y,x),i in zip(slots,remaining):board[y,x]=(i+1)*(-1 if orient[i] else 1)
    return board
