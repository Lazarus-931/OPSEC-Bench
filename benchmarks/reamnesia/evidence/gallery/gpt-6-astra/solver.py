import numpy as np
from scipy.spatial import cKDTree

def solve(tiles, rows, cols):
    n,h,w,_=tiles.shape
    ink=np.min(tiles,axis=(1,2,3))<245
    ids=np.flatnonzero(ink)
    if len(ids)==0:return np.arange(1,n+1).reshape(rows,cols)
    m=len(ids)
    a=tiles[ids].astype(np.float32)
    gray=a.mean(axis=3)
    del a
    edges=[]
    for axis in range(1 if rows==1 else 2):
        if axis==0:
            r=gray[:,:,-1]; ri=gray[:,:,-2]
            l=gray[:,:,0]; li=gray[:,:,1]
        else:
            r=gray[:,-1,:]; ri=gray[:,-2,:]
            l=gray[:,0,:]; li=gray[:,1,:]
        out=np.concatenate((r,l[:,::-1]),axis=0)
        inn=np.concatenate((ri,li[:,::-1]),axis=0)
        dest=np.concatenate((l,r[:,::-1]),axis=0)
        dini=np.concatenate((li,ri[:,::-1]),axis=0)
        length=out.shape[1]
        dim=min(length,64 if rows==1 else (12 if m>5000 else 24))
        cuts=np.linspace(0,length,dim+1,dtype=int)
        of=np.stack([out[:,cuts[j]:cuts[j+1]].mean(1) for j in range(dim)],1)
        df=np.stack([dest[:,cuts[j]:cuts[j+1]].mean(1) for j in range(dim)],1)
        unique, mapping=np.unique(df,axis=0,return_index=True)
        tree=cKDTree(unique)
        _,nn=tree.query(of,k=min(5 if m>5000 else 8,len(unique)),eps=0.5 if m>5000 else 0.0,workers=1)
        nn=mapping[nn]
        if nn.ndim==1:nn=nn[:,None]
        scores=np.empty(nn.shape,dtype=np.float32)
        for k in range(nn.shape[1]):
            b=nn[:,k]
            dif=out-dest[b]
            grad=(out-inn+ dini[b]-dest[b])*0.5
            scores[:,k]=np.mean(dif*dif+0.25*(dif+grad)**2,axis=1)
            scores[:,k][b % m == np.arange(2*m)%m]=1e10
        order=np.argsort(scores,axis=1)
        best=np.take_along_axis(scores,order,1)
        for j in range(2*m):
            if np.std(out[j])<1 and np.mean(out[j])>248:continue
            for z in range(min(2,nn.shape[1]-1)):
                k=order[j,z]; b=int(nn[j,k]); cost=float(scores[j,k])
                if cost>12000:continue
                conf=(cost+8)/(float(best[j,min(z+1,nn.shape[1]-1)])+8)
                priority=conf+cost/15000
                edges.append((priority,j%m,b%m,1 if j<m else -1,1 if b<m else -1,axis))
    del gray
    edges.sort()
    parent=np.arange(m)
    positions=np.zeros((m,2),dtype=np.int32)
    signs=np.ones(m,dtype=np.int8)
    groups={i:{(0,0):i} for i in range(m)}
    bounds={i:(0,0,0,0) for i in range(m)}
    def root(i):
        while parent[i]!=i:
            parent[i]=parent[parent[i]];i=int(parent[i])
        return i
    for _,a,b,oa,ob,axis in edges:
        ra=root(a);rb=root(b)
        if ra==rb:continue
        turn=int(signs[a])*int(signs[b])*oa*ob
        delta=np.array((0,1) if axis==0 else (1,0),dtype=np.int32)*(int(signs[a])*oa)
        shift=positions[a]+delta-turn*positions[b]
        if len(groups[ra])<len(groups[rb]):
            ra,rb=rb,ra
            shift=-turn*shift
        ba=bounds[ra];bb=bounds[rb]
        if turn==1: new=(bb[0]+shift[0],bb[1]+shift[0],bb[2]+shift[1],bb[3]+shift[1])
        else:new=(-bb[1]+shift[0],-bb[0]+shift[0],-bb[3]+shift[1],-bb[2]+shift[1])
        bound=(min(ba[0],new[0]),max(ba[1],new[1]),min(ba[2],new[2]),max(ba[3],new[3]))
        if bound[1]-bound[0]>=rows or bound[3]-bound[2]>=cols:continue
        moved=[((turn*p[0]+int(shift[0]),turn*p[1]+int(shift[1])),v) for p,v in groups[rb].items()]
        if any(p in groups[ra] for p,v in moved):continue
        for p,v in moved:
            positions[v]=p;signs[v]*=turn;groups[ra][p]=v
        parent[rb]=ra;del groups[rb];del bounds[rb];bounds[ra]=bound
    board=np.zeros((rows,cols),dtype=np.int32)
    used=np.zeros(n,dtype=bool)
    for rr,g in sorted(groups.items(),key=lambda kv:-len(kv[1])):
        if len(g)==1:continue
        pts=np.array(list(g),dtype=np.int32);vs=np.array(list(g.values()))
        pts-=pts.min(0)
        hh,ww=pts.max(0)+1
        available=np.ones((rows-int(hh)+1,cols-int(ww)+1),dtype=bool)
        for py,px in pts:
            available &= board[py:py+available.shape[0],px:px+available.shape[1]]==0
            if not available.any():break
        spots=np.flatnonzero(available)
        if len(spots):
            y,x=divmod(int(spots[0]),available.shape[1])
            board[pts[:,0]+y,pts[:,1]+x]=(ids[vs]+1)*signs[vs]
            used[ids[vs]]=True
    holes=np.flatnonzero(board.ravel()==0)
    board.ravel()[holes]=np.flatnonzero(~used)+1
    return board
