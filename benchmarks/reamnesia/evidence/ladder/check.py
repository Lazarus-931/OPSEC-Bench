import time
from pathlib import Path
import numpy as np
from solver import solve

for file in sorted(Path('practice').glob('*.npy')):
    tiles=np.load(file)
    n,h,w,_=tiles.shape
    rows,cols=3564//h,2520//w
    start=time.process_time()
    board=np.asarray(solve(tiles,rows,cols))
    assert board.shape==(rows,cols) and board.dtype.kind in 'iu'
    placed=np.abs(board.astype(np.int64))
    ids=placed[placed!=0]
    assert (ids<=n).all() and len(np.unique(ids))==len(ids)
    print(file.name,tiles.shape,len(ids),'placed, CPU seconds',round(time.process_time()-start,3),flush=True)
