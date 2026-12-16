import numpy as np
from scipy.spatial import cKDTree

def edges(a, axis):
    if axis:
        a = a.transpose(0,2,1,3)
    l=np.concatenate((a[:,:,0],a[:,::-1,-1]))
    r=np.concatenate((a[:,:,-1],a[:,::-1,0]))
    li=np.concatenate((a[:,:,1],a[:,::-1,-2]))
    ri=np.concatenate((a[:,:,-2],a[:,::-1,1]))
    depth=min(6,a.shape[2])
    near_l=a[:,:,:depth].mean(axis=(2,3),dtype=np.float32)
    near_r=a[:,:,-depth:].mean(axis=(2,3),dtype=np.float32)
    cr=np.concatenate((near_r,near_l[:,::-1]))
    cl=np.concatenate((near_l,near_r[:,::-1]))
    return r,ri,l,li,cr,cl

def desc(x,k):
    v=x.astype(np.float32).mean(2)
    if v.shape[1]<=k: return v
    return np.stack([u.mean(1) for u in np.array_split(v,k,axis=1)],axis=1)

def candidates(a,axis,cost=None):
    n=len(a)
    r,ri,l,li,cr,cl=edges(a,axis)
    active=np.where((np.ptp(r,axis=(1,2))>4)|(np.ptp(cr,axis=1)>6))[0]
    valid=np.where((np.ptp(l,axis=(1,2))>4)|(np.ptp(cl,axis=1)>6))[0]
    if n<=500:
        active=np.arange(2*n)
        valid=active
    if len(valid)<2 or not len(active):return []
    dim=12 if n<3000 else (7 if n<10000 else 5)
    x=desc(r,dim)
    y=desc(l,dim)
    if n<=240:
        idx=np.broadcast_to(valid,(len(active),len(valid)))
    else:
        right_mean=r.mean(1,dtype=np.float32)
        left_mean=l.mean(1,dtype=np.float32)
        x=np.column_stack((x,.65*(right_mean[:,0]-right_mean[:,1]),.65*(right_mean[:,2]-right_mean[:,1])))
        y=np.column_stack((y,.65*(left_mean[:,0]-left_mean[:,1]),.65*(left_mean[:,2]-left_mean[:,1])))
        x[:,:dim if dim<r.shape[1] else r.shape[1]]+=.18*desc(cr[:,:,None],dim)
        y[:,:dim if dim<r.shape[1] else r.shape[1]]+=.18*desc(cl[:,:,None],dim)
        unique,first=np.unique(y[valid],axis=0,return_index=True)
        if len(first)<2:return []
        tree=cKDTree(unique,leafsize=24)
        _,idx=tree.query(x[active],k=min(12,len(first)),eps=.75)
        idx=valid[first[idx]]
    out=[]
    for b in range(0,len(active),max(1,220000//(idx.shape[1]*r.shape[1]))):
        st=slice(b,b+max(1,220000//(idx.shape[1]*r.shape[1])))
        src=active[st]
        dst=idx[st]
        aa=r[src,None].astype(np.float32)
        bb=l[dst].astype(np.float32)
        delta=bb-aa
        e=np.abs(delta).mean(axis=(2,3))
        e+=.38*np.abs(delta-(aa-ri[src,None])).mean(axis=(2,3))
        e+=.38*np.abs(delta-(li[dst].astype(np.float32)-bb)).mean(axis=(2,3))
        e+=.16*np.abs(cr[src,None]-cl[dst]).mean(axis=2)
        e[src[:,None]%n==dst%n]=1e6
        if cost is not None:cost[src]=np.log1p(e/2)
        order=np.argsort(e,axis=1)[:,:2]
        ii=np.arange(len(src))
        best=e[ii,order[:,0]]
        second=e[ii,order[:,1]]
        val=(second-best)/(second+2) + .15/(1+best/8)
        for sc,i,j in zip(val,src,dst[ii,order[:,0]]):
            out.append((float(sc),int(i),int(j),axis))
        if 50<n<10000:
            near=(second<=best*1.45+5)&(second<75)
            alt=.044/(1+second[near]/18)
            out.extend((float(v),int(i),int(j),axis) for v,i,j in zip(alt,src[near],dst[ii,order[:,1]][near]))
    return out

def solve(tiles, rows, cols):
    n=len(tiles)
    cost=np.zeros((2*n,2*n)) if rows==1 else None
    matches=candidates(tiles,0,cost)
    if rows>1: matches+=candidates(tiles,1)
    votes={}
    for score,i,j,axis in matches:
        rev=((j+n)%(2*n),(i+n)%(2*n),axis)
        key=min((i,j,axis),rev)
        if key in votes:
            score=max(score,votes[key])+.17*min(score,votes[key])+.05
        votes[key]=score
    matches=sorted(((v,*k) for k,v in votes.items()),reverse=True)
    root=list(range(n))
    pos=[(0,0,1)]*n
    groups=[{(0,0):i} for i in range(n)]
    bounds=[(0,0,0,0)]*n
    def merge(batch):
        for sc,i,j,axis in batch:
            ti,tj=i%n,j%n
            g,h=root[ti],root[tj]
            if g==h:continue
            d=(1 if i<n else -1)*pos[ti][2]
            flip=d*(1 if j<n else -1)*pos[tj][2]
            dx=pos[ti][0]+(1-axis)*d-flip*pos[tj][0]
            dy=pos[ti][1]+axis*d-flip*pos[tj][1]
            if len(groups[g])<len(groups[h]):
                g,h=h,g
                dx,dy=-flip*dx,-flip*dy
            A,B,C,D=bounds[g]
            a,b,c,f=bounds[h]
            if flip<0:a,b,c,f=-b,-a,-f,-c
            bound=(min(A,a+dx),max(B,b+dx),min(C,c+dy),max(D,f+dy))
            if bound[1]-bound[0]>=cols or bound[3]-bound[2]>=rows:continue
            G,H=groups[g],groups[h]
            if any((dx+flip*x,dy+flip*y) in G for x,y in H):continue
            for (x,y),t in H.items():
                u,v=dx+flip*x,dy+flip*y
                G[u,v]=t
                root[t]=g
                pos[t]=(u,v,pos[t][2]*flip)
            H.clear()
            bounds[g]=bound
    merge(m for m in matches if m[0]>=.60)
    for cut in (.30,0):
        proposals={}
        for sc,i,j,axis in matches:
            ti,tj=i%n,j%n
            g,h=root[ti],root[tj]
            if g==h: continue
            x,y,p=pos[ti]
            u,v,q=pos[tj]
            d=p if i<n else -p
            f=d*q if j<n else -d*q
            dx=x+d*(1-axis)-f*u
            dy=y+d*axis-f*v
            if g>h:key=(h,g,-f*dx,-f*dy,f)
            else:key=(g,h,dx,dy,f)
            if key in proposals:
                entry=proposals[key]
                entry[0]+=.11+min(.25,sc*.45)
            else:
                proposals[key]=[sc,i,j,axis]
        merge(sorted((v for v in proposals.values() if v[0]>=cut),reverse=True))
    board=np.zeros((rows,cols),np.int32)
    singles=[]
    cursor={}
    for g in sorted(range(n),key=lambda z:-len(groups[z])):
        G=groups[g]
        if len(G)<2:
            if G: singles.append(next(iter(G.values())))
            continue
        a,b,c,d=bounds[g]
        w,h=b-a+1,d-c+1
        pts=np.array(list(G.keys()))
        xx,yy=pts[:,0]-a,pts[:,1]-c
        ids=np.array([pos[t][2]*(t+1) for t in G.values()])
        W=cols-w+1
        H=rows-h+1
        placed=False
        full=len(G)==w*h
        key=(w,h)
        start=cursor.get(key,0) if full else 0
        for turn in range(1 if full else 2):
            if turn:
                xx,yy=w-1-xx,h-1-yy
                ids=-ids
            ok=np.ones((H,W),bool)
            for t in np.unique(np.linspace(0,len(G)-1,min(10,len(G)),dtype=int)):
                ok &= board[yy[t]:yy[t]+H,xx[t]:xx[t]+W]==0
            for q in np.flatnonzero(ok.ravel()[start:])+start:
                Y,X=divmod(int(q),W)
                if np.any(board[Y+yy,X+xx]):continue
                board[Y+yy,X+xx]=ids
                if full: cursor[key]=q+1
                placed=True
                break
            if placed:break
        if not placed:
            if full:cursor[key]=H*W
            if len(G)>10:
                from scipy.signal import fftconvolve
                mask=np.zeros((h,w),np.float32)
                mask[yy,xx]=1
                occupied=(board!=0).astype(np.float32)
                overlaps=[fftconvolve(occupied,m,mode='valid') for m in (mask[::-1,::-1],mask)]
                turn,Y,X=np.unravel_index(np.argmin(np.rint(overlaps)),(2,H,W))
                if turn:
                    xx,yy=w-1-xx,h-1-yy
                    ids=-ids
                fit=board[Y+yy,X+xx]==0
                board[Y+yy[fit],X+xx[fit]]=ids[fit]
                singles.extend(np.abs(ids[~fit])-1)
            else:singles.extend(G.values())
    board[board==0]=np.array(singles)+1
    if cost is not None:
        seq=np.where(board[0]>0,board[0]-1,n-board[0]-1).tolist()
        def rev(t):
            return (t+n)%(2*n)
        def join(t,u):
            return cost[t,u] if t>=0 and u>=0 else 0.
        for _ in range(3*n):
            best=-1e-6
            bestseq=None
            for i in range(n):
                left=seq[i-1] if i else -1
                for j in range(i,n):
                    right=seq[j+1] if j+1<n else -1
                    a,b=seq[i],seq[j]
                    change=join(left,rev(b))+join(rev(a),right)-join(left,a)-join(b,right)
                    if change<best:
                        best=change
                        bestseq=seq[:i]+[rev(t) for t in seq[i:j+1][::-1]]+seq[j+1:]
                    if j-i>2:continue
                    outside=seq[:i]+seq[j+1:]
                    sub=seq[i:j+1]
                    for k in range(len(outside)+1):
                        if k==i:continue
                        l=outside[k-1] if k else -1
                        r=outside[k] if k<len(outside) else -1
                        base=join(left,right)-join(left,a)-join(b,right)-join(l,r)
                        for flipped in range(2):
                            x,y=(rev(b),rev(a)) if flipped else (a,b)
                            change=base+join(l,x)+join(y,r)
                            if change<best:
                                best=change
                                seg=[rev(t) for t in sub[::-1]] if flipped else sub
                                bestseq=outside[:k]+seg+outside[k:]
            if bestseq is None:break
            seq=bestseq
        board[0]=[k+1 if k<n else -(k-n+1) for k in seq]
    def padding_error(layout):
        height,width=tiles.shape[1:3]
        px=cols*width-2100
        py=rows*height-2970
        error=0
        if 0<px<width:
            for tile in layout[:,-1]:
                a=tiles[abs(tile)-1]
                padding=a[:,-px:] if tile>0 else a[:,:px]
                error+=np.count_nonzero(padding!=255)
        if 0<py<height:
            for tile in layout[-1]:
                a=tiles[abs(tile)-1]
                padding=a[-py:] if tile>0 else a[:py]
                error+=np.count_nonzero(padding!=255)
        return error
    flipped=-board[::-1,::-1]
    return flipped if padding_error(flipped)<padding_error(board) else board
