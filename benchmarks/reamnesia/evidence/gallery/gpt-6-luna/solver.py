import numpy as np
from scipy.spatial import cKDTree

def solve(tiles, rows, cols):
    n,h,w,_=tiles.shape
    # Two states per piece encode its possible half-turn.
    a=np.concatenate((tiles,tiles[:,::-1,::-1,:]),axis=0)
    ids=np.tile(np.arange(n),2)
    ori=np.repeat(np.arange(2),n)
    bins=min(24,h)
    cuts=np.linspace(0,h,bins+1).astype(int)
    def feat(side):
        out=[]
        for lo,hi in zip(cuts[:-1],cuts[1:]):
            if side=='R': x=a[:,lo:hi,max(0,w-3):w,:]
            else: x=a[:,lo:hi,:min(3,w),:]
            out.append(x.mean(axis=(1,2)))
        return np.concatenate(out,axis=1).astype(np.float32)
    left=feat('L'); right=feat('R')
    # Nearest compatible left edge for each right edge; shortlist avoids quadratic work.
    tree=cKDTree(left)
    k=min(8,2*n)
    dist,ix=tree.query(right,k=k,workers=1)
    us=np.repeat(np.arange(2*n),k)
    vs=ix.reshape(-1).astype(int)
    ds=dist.reshape(-1)
    keep=ids[us]!=ids[vs]
    us,vs,ds=us[keep],vs[keep],ds[keep]
    rb=a[us,:,-1,:].astype(np.float32)
    lb=a[vs,:,0,:].astype(np.float32)
    costs=np.abs(rb-lb).mean(axis=(1,2))+ds*0.025
    order=np.argsort(costs)
    succ=np.full(2*n,-1,int); pred=np.full(2*n,-1,int)
    # Each piece gets one chosen orientation and at most one neighbor on each side.
    chosen=np.full(n,-1,int)
    for ei in order:
        u=int(us[ei]); v=int(vs[ei])
        pu,pv=ids[u],ids[v]
        if chosen[pu]>=0 and chosen[pu]!=u or chosen[pv]>=0 and chosen[pv]!=v: continue
        if succ[u]>=0 or pred[v]>=0: continue
        # Prevent cycles.
        z=v; cyc=False
        while succ[z]>=0:
            z=succ[z]
            if z==u: cyc=True; break
        if cyc: continue
        succ[u]=v; pred[v]=u; chosen[pu]=u; chosen[pv]=v
    # Recover chains and lay them in row-major runs.
    chains=[]; seen=set()
    for s in range(2*n):
        if pred[s]<0 and succ[s]>=0 and ids[s] not in seen:
            chain=[]; z=s
            while z>=0 and ids[z] not in seen:
                chain.append(z); seen.add(ids[z]); z=succ[z]
            chains.append(chain)
    for i in range(n):
        if i not in seen: chains.append([chosen[i] if chosen[i]>=0 else i])
    chains.sort(key=lambda c:-len(c))
    seq=[]
    for c in chains: seq.extend(c)
    seq=seq[:n]
    out=np.empty((rows,cols),int)
    for j,z in enumerate(seq): out.flat[j]=int(ids[z]+1)*(1 if ori[z]==0 else -1)
    return out
