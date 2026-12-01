"""Compiled DTW, matching the reference recurrence and retaining yard scale."""
import numpy as np
try:
 from numba import njit
except ImportError:
 def njit(*a,**kw):return lambda f:f

@njit(cache=True)
def _distance(a,b,band):
 n,m=len(a),len(b)
 if not n or not m:return np.inf
 radius=max(abs(n-m),int(max(n,m)*band))
 prev=np.full(m+1,np.inf);prev[0]=0.;counts=np.zeros(m+1,np.int64)
 for i in range(1,n+1):
  row=np.full(m+1,np.inf);nc=np.zeros(m+1,np.int64)
  for j in range(max(1,i-radius),min(m,i+radius)+1):
   best=prev[j];length=counts[j]
   if row[j-1]<best:best=row[j-1];length=nc[j-1]
   if prev[j-1]<best:best=prev[j-1];length=counts[j-1]
   cost=(a[i-1,0]-b[j-1,0])**2+(a[i-1,1]-b[j-1,1])**2
   row[j]=cost+best;nc[j]=length+1
  prev=row;counts=nc
 return np.sqrt(prev[m]/max(1,counts[m]))

def distance(a,b,band=.25):
 a=np.asarray(a,float);b=np.asarray(b,float)
 return float(_distance(np.ascontiguousarray(a[np.isfinite(a).all(1)]),np.ascontiguousarray(b[np.isfinite(b).all(1)]),band))
