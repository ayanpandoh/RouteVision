"""Controlled coordinate corruptions for diagnostics, never synthetic training labels."""
import copy
import numpy as np
from .trajectory import normalize,feature_dict

def transform_records(records,mode,seed=42):
    rng=np.random.default_rng(seed);out=[]
    for r in records:
        n=dict(r);g=r['frame'].copy();L=len(g)
        if mode=='jitter':g[['x','y']]=g[['x','y']]+rng.normal(0,.25,(L,2))
        elif mode=='missing':
            keep=rng.random(L)>.15;keep[[0,len(g)//2,-1]]=True;g=g.iloc[np.flatnonzero(keep)]
        elif mode=='low_fps':g=g.iloc[np.unique(np.r_[np.arange(0,L,3),np.linspace(0,L-1,min(3,L)).astype(int)])]
        elif mode=='occlusion':
            start=L//3;g=g.drop(g.index[start:start+min(6,L//4)])
        elif mode.startswith('partial_'):g=g.iloc[:max(3,int(L*int(mode.split('_')[1])/100))]
        else:raise ValueError('Unknown corruption')
        n['trajectory']=normalize(g,r['trajectory'].direction)
        n['features'],n['cuts']=feature_dict(n['trajectory']);n['frame']=g;out.append(n)
    return out
