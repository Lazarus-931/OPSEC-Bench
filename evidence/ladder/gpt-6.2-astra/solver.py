import numpy as np
from scipy.spatial import cKDTree
from scipy.spatial.distance import cdist
from scipy.optimize import linear_sum_assignment

def features(t):
    n,l,z,c=t.shape
    bins=min(96 if n<1500 else 24,l)
    out=[]
    for depth in (0,1):
        v=t[:,:,depth].astype(np.float32)
        if l%bins==0:
            v=v.reshape(n,bins,l//bins,3).mean(2)
        else:
            v=np.stack([part.mean(1) for part in np.array_split(v,bins,axis=1)],axis=1)
        out.append(v)
    return out

def solve(tiles,rows,cols):
    n=len(tiles)
    edges=[]
    costs=[]
    neighbors=[]
    descriptors=[]
    for axis,raw in enumerate((tiles,tiles.transpose(0,2,1,3))):
        a,aa=features(raw)
        b,bb=features(raw[:,:,::-1])
        left=np.concatenate((a,b[:,::-1]))
        right=np.concatenate((b,a[:,::-1]))
        lin=np.concatenate((aa,bb[:,::-1]))
        rin=np.concatenate((bb,aa[:,::-1]))
        L=(left*1.35-lin*.35).reshape(2*n,-1)
        R=(right*1.35-rin*.35).reshape(2*n,-1)
        if n<1500:
            d=cdist(R,L,'cityblock')
            # Nearby ink supplies context where the cut itself is blank.
            contextual=[]
            for sl in (raw,raw[:,:,::-1]):
                depth=min(sl.shape[2],max(4,min(24,sl.shape[2]//5)))
                v=sl[:,:,:depth].mean(axis=2,dtype=np.float32)
                m=min(32,v.shape[1])
                contextual.append(np.stack([q.mean(1) for q in np.array_split(v,m,axis=1)],axis=1))
            v,w=contextual
            C=cdist(np.concatenate((w,v[:,::-1])).reshape(2*n,-1),
                    np.concatenate((v,w[:,::-1])).reshape(2*n,-1),'cityblock')
            d/=R.shape[1]
            d+=.15*C/(3*m)
            d+=.005
            for i in range(2*n):
                d[i,i%n]=d[i,i%n+n]=1e20
            # Normalize for the intrinsic difficulty of each boundary.
            ref=np.partition(d,3,axis=1)[:,3]+.8
            revrow=(np.arange(2*n)+n)%(2*n)
            costs.append(np.log1p(d/(ref[:,None]*ref[revrow][None,:])**.5).clip(0,5))
            ix=np.argpartition(d,3,axis=1)[:,:3]
            ds=np.take_along_axis(d,ix,axis=1)
        else:
            count=min(5 if n>20000 else 9,L.shape[1]//3)
            depth=min(raw.shape[2],8)
            def region(im):
                m=im[:,:,:depth].mean(axis=2,dtype=np.float32)
                return np.stack([q.mean(1) for q in np.array_split(m,min(8,m.shape[1]),axis=1)],axis=1)
            v,w=region(raw),region(raw[:,:,::-1])
            contextL=np.concatenate((v,w[:,::-1]))
            contextR=np.concatenate((w,v[:,::-1]))

            def small(m,context):
                v=m.reshape(2*n,-1,3).mean(2)
                a=[q.mean(1) for q in np.array_split(v,count,axis=1)]
                z=np.stack(a,axis=1)
                avg=context.mean(1)
                # Chroma and interior ink disambiguate nearly flat profiles.
                return np.column_stack((z,.35*avg[:,0]-.35*avg[:,2],.35*avg.mean(1)))
            key=small(L,contextL)
            u,ind,ct=np.unique(key,axis=0,return_index=True,return_counts=True)
            ds0,idx=cKDTree(u).query(small(R,contextR),k=min(6 if n>20000 else 18,len(u)),eps=.45)
            if len(u)<3:
                neighbors.append(np.arange(2*n))
                descriptors.append((R,L,np.ones(2*n)))
                continue
            ix=ind[idx]
            L=np.concatenate((L,.15*contextL.reshape(2*n,-1)),axis=1)
            R=np.concatenate((R,.15*contextR.reshape(2*n,-1)),axis=1)
            ds=np.zeros(ix.shape)
            for j in range(ix.shape[1]):
                ds[:,j]=np.abs(R-L[ix[:,j]]).sum(1)
            ds[ix%n==np.arange(2*n)[:,None]%n]=1e20
        order=np.argsort(ds,axis=1)
        ix=np.take_along_axis(ix,order,axis=1)
        ds=np.take_along_axis(ds,order,axis=1)
        target=ix[:,0]
        neighbors.append(target)
        if n>=1500:
            descriptors.append((R,L,ds[:,2]/R.shape[1]+1))

        ratio=(ds[:,0]+1)/(ds[:,1]+1)
        if n>=1500:
            ratio+=.7*(ct[np.take_along_axis(idx,order,axis=1)[:,0]]>1)
        rev=(target+n)%(2*n)
        mutual=(target[rev]==(np.arange(2*n)+n)%(2*n))
        score=ratio+.3*~mutual+.001*np.minimum(ds[:,0]/R.shape[1],100)
        for i in np.flatnonzero((score<1.27)&(np.arange(2*n)%n!=target%n)):
            edges.append((score[i],i,int(target[i]),axis))
    revind=(np.arange(2*n)+n)%(2*n)
    if len(neighbors)==2:
        quality=[]
        for axis in (0,1):
            side=neighbors[1-axis]
            back=revind[side[revind]]
            fwd=neighbors[axis]
            quality.append(.33*((fwd[side]==side[fwd]).astype(float)+(fwd[back]==back[fwd])))
        edges=[(q-quality[d][i],i,j,d) for q,i,j,d in edges]
    groups={}
    cache={}
    own=np.arange(n)
    def get(g):
        return groups.get(g,{int(g):(0,0,1)})
    for _,i,j,axis in sorted(edges):
        a,b=i%n,j%n
        ga,gb=own[a],own[b]
        if ga==gb: continue
        A,B=get(ga),get(gb)
        si=1 if i<n else -1
        sj=1 if j<n else -1
        direction=1
        if len(A)<len(B):
            A,B=B,A
            ga,gb=gb,ga
            a,b=b,a
            si,sj=sj,si
            direction=-1
        x,y,o=A[a]
        u,v,p=B[b]
        step=direction*o*si
        flip=o*si*sj*p
        dx=x+(axis==0)*step-flip*u
        dy=y+(axis==1)*step-flip*v
        if ga not in groups:
            groups[ga]=A
        # Cache occupied coordinates and extents for large components.
        occ,ext=cache.get(ga,({(0,0)},(0,0,0,0)))
        extb=cache.get(gb,(None,(0,0,0,0)))[1]
        xs=[dx+flip*extb[k] for k in (0,1)]
        ys=[dy+flip*extb[k] for k in (2,3)]
        e=(min(ext[0],*xs),max(ext[1],*xs),min(ext[2],*ys),max(ext[3],*ys))
        if e[1]-e[0]>=cols or e[3]-e[2]>=rows: continue
        mapped=[(dx+flip*u,dy+flip*v) for u,v,p in B.values()]
        if any(q in occ for q in mapped): continue
        for (k,(_,__,p)),(u,v) in zip(B.items(),mapped):
            own[k]=ga
            A[k]=(u,v,flip*p)
        occ.update(mapped)
        cache[ga]=occ,e
        cache.pop(gb,None)
        groups.pop(gb,None)
    board=np.zeros((rows,cols),int)
    for G in sorted(groups.values(),key=len,reverse=True):
        if len(G)<2: continue
        xy=np.array(list(G.values()))
        x,y,o=xy.T
        x=x-x.min()
        y=y-y.min()
        W,H=cols-x.max(),rows-y.max()
        if W<1 or H<1: continue
        least=len(G)
        placement=None
        for attempt in range(min(W*H,80 if n>1500 else W*H)):
            idx=(attempt*2654435761)%(W*H) if n>1500 else attempt
            X=x+idx%W
            Y=y+idx//W
            overlap=np.count_nonzero(board[Y,X])
            if overlap<least:
                placement=(Y,X)
                least=overlap
                if least==0: break
        if placement is not None:
            Y,X=placement
            keep=board[Y,X]==0
            board[Y[keep],X[keep]]=(np.array(list(G))[keep]+1)*o[keep]
    used=np.zeros(n+1,bool)
    used[np.abs(board)]=True
    board[board==0]=np.flatnonzero(~used[1:])+1
    if costs:
        board=refine(board,costs,n)
    else:
        board=sparse_refine(board,neighbors,descriptors,n)
    return board

def sparse_refine(board,neighbors,descriptors,n):
    h,w=board.shape
    b=np.where(board>0,board-1,n-1-board).ravel()
    rev=lambda i:(i+n)%(2*n)
    ids=np.arange(n)
    pos=np.empty(n,int)
    near=[]
    for k,step in enumerate((1,w,-1,-w)):
        y,x=np.divmod(ids,w)
        valid=(x+1<w,y+1<h,x>0,y>0)[k]
        near.append(np.where(valid,ids+step,n))
    rng=np.random.default_rng(1701)
    maps=neighbors+[rev(m[rev(np.arange(2*n))]) for m in neighbors]
    def value(location,tile):
        s=np.zeros(len(tile))
        for k,nb in enumerate(near):
            site=nb[location]
            v=b[np.minimum(site,n-1)]
            a,c=(tile,v) if k<2 else (v,tile)
            R,L,ref=descriptors[k%2]
            norm=np.sqrt(ref[a]*ref[rev(c)])
            diff=np.abs(R[a]-L[c]).mean(1)
            s+=np.where(site<n,np.log1p(diff/norm).clip(0,5),0)
        return s
    for _ in range(1 if n>20000 else 4):
        for k in rng.permutation(2 if n>20000 else 4):
            pos[b%n]=ids
            src=near[k][ids]
            valid=src<n
            to=src[valid]
            proposal=maps[k][b[valid]]
            old=pos[proposal%n]
            active=(old!=to)&(np.abs(old-to)!=1)&(np.abs(old-to)!=w)
            to,old,proposal=to[active],old[active],proposal[active]
            cost=value(to,proposal)
            c0=value(old,b[to])
            c1=value(old,rev(b[to]))
            gain=value(to,b[to])+value(old,b[old])-cost-np.minimum(c0,c1)
            swapped=np.where(c0<c1,b[to],rev(b[to]))
            lock=np.zeros(n+1,bool)
            for j in np.argsort(-gain):
                if gain[j]<=1e-5: break
                a,d=to[j],old[j]
                if lock[a] or lock[d]: continue
                b[a],b[d]=proposal[j],swapped[j]
                lock[a]=lock[d]=True
                for nb in near:
                    lock[nb[a]]=lock[nb[d]]=True
    return np.where(b<n,b+1,-(b-n+1)).reshape(h,w)

def refine(board,cost,n):
    b=np.where(board>0,board-1,n-1-board)
    h,w=b.shape
    cr,cd=cost
    yy,xx=np.indices(b.shape)
    rng=np.random.default_rng(715)
    def loss(q):
        return cr[q[:,:-1],q[:,1:]].sum()+cd[q[:-1],q[1:]].sum()
    def orient(q):
        return (q+n)%(2*n)
    def reassign(mask):
        ys,xs=np.nonzero(mask)
        ids=b[ys,xs]%n
        E=np.zeros((len(ids),2*len(ids)))
        choices=np.r_[ids,ids+n]
        for dy,dx,c,rev in ((1,0,cd,False),(-1,0,cd,True),(0,1,cr,False),(0,-1,cr,True)):
            y,x=ys+dy,xs+dx
            ok=(y>=0)&(x>=0)&(y<h)&(x<w)
            u=b[y[ok],x[ok],None]
            E[ok]+=c[u,choices] if rev else c[choices,u]
        A,B=np.hsplit(E,2)
        _,j=linear_sum_assignment(np.minimum(A,B))
        b[ys,xs]=ids[j]+n*(B[np.arange(len(j)),j]<A[np.arange(len(j)),j])
    def line_moves():
        nonlocal b
        for axis in (0,1):
            v=b if axis==0 else b.T
            c=cd if axis==0 else cr
            within=cr if axis==0 else cd
            # A cyclic shift can place a broken seam on the exterior.
            seams=c[v,np.roll(v,-1,axis=0)].sum(1)
            v[:]=np.roll(v,-(np.argmax(seams)+1),axis=0)
            for i in rng.permutation(len(v)):
                base=v[i].copy()
                best=v[i].copy()
                val=1e50
                for raw in (base,orient(base[::-1])):
                    options=np.stack([np.roll(raw,k) for k in range(len(raw))])
                    vals=within[options[:,:-1],options[:,1:]].sum(1)
                    if i: vals+=c[v[i-1],options].sum(1)
                    if i+1<len(v): vals+=c[options,v[i+1]].sum(1)
                    k=np.argmin(vals)
                    if vals[k]<val:
                        val=vals[k]
                        best=options[k]
                v[i]=best
    best=b.copy()
    bestloss=loss(b)
    for step in range(20):
        line_moves()
        reassign((xx+yy)%2==0)
        reassign((xx+yy)%2==1)
        score=loss(b)
        if score<bestloss-1e-8:
            best,bestloss=b.copy(),score
        elif step%3==2:
            b=best.copy()
            if step%2:
                axis=step%4//2
                v=b if axis==0 else b.T
                i,j=sorted(rng.choice(len(v),2,replace=False))
                v[i:j+1]=orient(v[i:j+1][::-1,::-1])
            else:
                mask=rng.random(b.shape)<.12
                b[mask]=rng.permutation(b[mask])
    return np.where(best<n,best+1,-(best-n+1))
